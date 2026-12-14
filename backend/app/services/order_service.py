from datetime import datetime, timezone
from typing import List, Optional
import uuid

from app.core.config import settings
from app.db.database import get_db_connection
from app.models.menu import MenuItem
from app.models.order import (
    ALLOWED_STATUS_TRANSITIONS,
    Order,
    OrderItem,
    OrderStatus,
)
from app.schemas.order import OrderCreate
from app.services.billing import BillingEngine, CalculatedLineItem


class OrderError(Exception):
    """Base exception for order service errors."""
    pass


class MenuItemNotFoundError(OrderError):
    """Raised when an order references a non-existent menu item."""

    def __init__(self, menu_item_id: int):
        super().__init__(f"Menu item with ID {menu_item_id} does not exist.")
        self.menu_item_id = menu_item_id


class MenuItemUnavailableError(OrderError):
    """Raised when an order references a menu item that is marked unavailable."""

    def __init__(self, menu_item_id: int, name: str):
        super().__init__(f"Menu item '{name}' (ID: {menu_item_id}) is currently unavailable.")
        self.menu_item_id = menu_item_id
        self.name = name


class OrderNotFoundError(OrderError):
    """Raised when a requested order ID is not found."""

    def __init__(self, order_id: int):
        super().__init__(f"Order with ID {order_id} not found.")
        self.order_id = order_id


class InvalidStatusTransitionError(OrderError):
    """Raised when attempting an unauthorized order status transition."""

    def __init__(self, current_status: OrderStatus, target_status: OrderStatus):
        super().__init__(
            f"Cannot transition order status from '{current_status.value}' to '{target_status.value}'. "
            f"Allowed transitions from '{current_status.value}': "
            f"{[s.value for s in ALLOWED_STATUS_TRANSITIONS.get(current_status, set())]}."
        )
        self.current_status = current_status
        self.target_status = target_status


class OrderService:
    """Service managing restaurant orders, lifecycle transitions, and atomic billing."""

    def __init__(self, db_path: Optional[str] = None, gst_rate_percent: Optional[int] = None):
        self.db_path = db_path
        rate = gst_rate_percent if gst_rate_percent is not None else settings.gst_rate_percent
        self.billing_engine = BillingEngine(gst_rate_percent=rate)

    @staticmethod
    def _generate_order_number() -> str:
        """Generate a unique human-friendly order identifier."""
        date_str = datetime.now(timezone.utc).strftime("%Y%m%d")
        random_suffix = uuid.uuid4().hex[:6].upper()
        return f"ORD-{date_str}-{random_suffix}"

    def get_order(self, order_id: int) -> Optional[Order]:
        """Retrieve an order and its associated order items by order ID."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT id, order_number, table_number, customer_name, status,
                       subtotal_paise, tax_paise, total_paise, created_at, updated_at
                FROM orders
                WHERE id = ?;
                """,
                (order_id,),
            )
            order_row = cursor.fetchone()
            if not order_row:
                return None

            items_cursor = conn.execute(
                """
                SELECT id, order_id, menu_item_id, item_name_snapshot, unit_price_paise,
                       quantity, line_total_paise, special_instructions
                FROM order_items
                WHERE order_id = ?
                ORDER BY id ASC;
                """,
                (order_id,),
            )
            item_rows = items_cursor.fetchall()
            items = [OrderItem.from_row(row) for row in item_rows]
            return Order.from_row(order_row, items=items)

    def list_orders(self, status: Optional[OrderStatus] = None) -> List[Order]:
        """List orders, optionally filtered by status, ordered by created_at descending."""
        with get_db_connection(self.db_path) as conn:
            if status:
                cursor = conn.execute(
                    """
                    SELECT id, order_number, table_number, customer_name, status,
                           subtotal_paise, tax_paise, total_paise, created_at, updated_at
                    FROM orders
                    WHERE status = ?
                    ORDER BY id DESC;
                    """,
                    (status.value,),
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT id, order_number, table_number, customer_name, status,
                           subtotal_paise, tax_paise, total_paise, created_at, updated_at
                    FROM orders
                    ORDER BY id DESC;
                    """
                )
            order_rows = cursor.fetchall()

            orders: List[Order] = []
            for row in order_rows:
                items_cursor = conn.execute(
                    """
                    SELECT id, order_id, menu_item_id, item_name_snapshot, unit_price_paise,
                           quantity, line_total_paise, special_instructions
                    FROM order_items
                    WHERE order_id = ?
                    ORDER BY id ASC;
                    """,
                    (row["id"],),
                )
                items = [OrderItem.from_row(item_row) for item_row in items_cursor.fetchall()]
                orders.append(Order.from_row(row, items=items))

            return orders

    def create_order(self, data: OrderCreate) -> Order:
        """
        Create a new order and persist its line items atomically inside a single SQLite transaction.
        If validation or insertion fails for any item, all changes are rolled back.
        """
        now = datetime.now(timezone.utc).isoformat()
        order_number = self._generate_order_number()

        with get_db_connection(self.db_path) as conn:
            # 1. Fetch, validate, and snapshot each menu item inside the transaction
            calculated_lines: List[CalculatedLineItem] = []
            for requested in data.items:
                cursor = conn.execute(
                    """
                    SELECT id, name, description, category, price_paise, is_available, created_at, updated_at
                    FROM menu_items
                    WHERE id = ?;
                    """,
                    (requested.menu_item_id,),
                )
                menu_row = cursor.fetchone()
                if not menu_row:
                    raise MenuItemNotFoundError(requested.menu_item_id)

                menu_item = MenuItem.from_row(menu_row)
                if not menu_item.is_available:
                    raise MenuItemUnavailableError(menu_item.id, menu_item.name)

                line_total = self.billing_engine.calculate_line_total(
                    unit_price_paise=menu_item.price_paise,
                    quantity=requested.quantity,
                )
                calculated_lines.append(
                    CalculatedLineItem(
                        menu_item_id=menu_item.id,
                        item_name_snapshot=menu_item.name,
                        unit_price_paise=menu_item.price_paise,
                        quantity=requested.quantity,
                        line_total_paise=line_total,
                        special_instructions=requested.special_instructions,
                    )
                )

            # 2. Compute deterministic billing
            bill = self.billing_engine.compute_bill(calculated_lines)

            # 3. Insert parent order
            order_cursor = conn.execute(
                """
                INSERT INTO orders (
                    order_number, table_number, customer_name, status,
                    subtotal_paise, tax_paise, total_paise, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    order_number,
                    data.table_number,
                    data.customer_name,
                    OrderStatus.PENDING.value,
                    bill.subtotal_paise,
                    bill.tax_paise,
                    bill.total_paise,
                    now,
                    now,
                ),
            )
            order_id = order_cursor.lastrowid

            # 4. Insert each order item
            for line in bill.line_items:
                conn.execute(
                    """
                    INSERT INTO order_items (
                        order_id, menu_item_id, item_name_snapshot, unit_price_paise,
                        quantity, line_total_paise, special_instructions
                    ) VALUES (?, ?, ?, ?, ?, ?, ?);
                    """,
                    (
                        order_id,
                        line.menu_item_id,
                        line.item_name_snapshot,
                        line.unit_price_paise,
                        line.quantity,
                        line.line_total_paise,
                        line.special_instructions,
                    ),
                )

        # After clean transaction exit, retrieve and return the persisted order
        persisted = self.get_order(order_id)
        if not persisted:
            raise RuntimeError(f"Failed to load newly created order with ID {order_id}")
        return persisted

    def update_order_status(self, order_id: int, new_status: OrderStatus) -> Order:
        """
        Transition order lifecycle status.
        Enforces: Pending -> Preparing -> Ready -> Served -> Paid.
        Raises InvalidStatusTransitionError (HTTP 409) if the transition is illegal.
        """
        existing = self.get_order(order_id)
        if not existing:
            raise OrderNotFoundError(order_id)

        allowed = ALLOWED_STATUS_TRANSITIONS.get(existing.status, set())
        if new_status not in allowed:
            raise InvalidStatusTransitionError(existing.status, new_status)

        now = datetime.now(timezone.utc).isoformat()
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                UPDATE orders
                SET status = ?, updated_at = ?
                WHERE id = ? AND status = ?;
                """,
                (new_status.value, now, order_id, existing.status.value),
            )
            if cursor.rowcount == 0:
                current = self.get_order(order_id)
                if not current:
                    raise OrderNotFoundError(order_id)
                raise InvalidStatusTransitionError(current.status, new_status)

        updated = self.get_order(order_id)
        if not updated:
            raise RuntimeError(f"Failed to reload updated order with ID {order_id}")
        return updated
