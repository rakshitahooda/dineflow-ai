import sqlite3
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, List, Mapping, Optional


class OrderStatus(str, Enum):
    """Lifecycle states for a customer order."""

    PENDING = "Pending"
    PREPARING = "Preparing"
    READY = "Ready"
    SERVED = "Served"
    PAID = "Paid"


# Strict workflow transitions: Pending -> Preparing -> Ready -> Served -> Paid
ALLOWED_STATUS_TRANSITIONS = {
    OrderStatus.PENDING: {OrderStatus.PREPARING},
    OrderStatus.PREPARING: {OrderStatus.READY},
    OrderStatus.READY: {OrderStatus.SERVED},
    OrderStatus.SERVED: {OrderStatus.PAID},
    OrderStatus.PAID: set(),
}


@dataclass
class OrderItem:
    """Domain model representing a single line item within an order."""

    id: int
    order_id: int
    menu_item_id: Optional[int]
    item_name_snapshot: str
    unit_price_paise: int
    quantity: int
    line_total_paise: int
    special_instructions: Optional[str] = None

    @classmethod
    def from_row(cls, row: sqlite3.Row | Mapping[str, Any]) -> "OrderItem":
        return cls(
            id=int(row["id"]),
            order_id=int(row["order_id"]),
            menu_item_id=int(row["menu_item_id"]) if row["menu_item_id"] is not None else None,
            item_name_snapshot=str(row["item_name_snapshot"]),
            unit_price_paise=int(row["unit_price_paise"]),
            quantity=int(row["quantity"]),
            line_total_paise=int(row["line_total_paise"]),
            special_instructions=str(row["special_instructions"]) if row["special_instructions"] is not None else None,
        )


@dataclass
class Order:
    """Domain model representing a customer order and its current lifecycle state."""

    id: int
    order_number: str
    table_number: Optional[str]
    customer_name: Optional[str]
    status: OrderStatus
    subtotal_paise: int
    tax_paise: int
    total_paise: int
    created_at: str
    updated_at: str
    items: List[OrderItem] = field(default_factory=list)

    @classmethod
    def from_row(
        cls,
        row: sqlite3.Row | Mapping[str, Any],
        items: Optional[List[OrderItem]] = None,
    ) -> "Order":
        return cls(
            id=int(row["id"]),
            order_number=str(row["order_number"]),
            table_number=str(row["table_number"]) if row["table_number"] is not None else None,
            customer_name=str(row["customer_name"]) if row["customer_name"] is not None else None,
            status=OrderStatus(str(row["status"])),
            subtotal_paise=int(row["subtotal_paise"]),
            tax_paise=int(row["tax_paise"]),
            total_paise=int(row["total_paise"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
            items=items or [],
        )
