import sqlite3
import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db_connection
from app.models.order import OrderStatus
from app.schemas.order import OrderCreate, OrderItemCreate
from app.services.billing import BillingEngine, CalculatedLineItem
from app.services.order_service import (
    InvalidStatusTransitionError,
    MenuItemNotFoundError,
    MenuItemUnavailableError,
    OrderService,
)


def _create_sample_dish(client: TestClient, name="Biryani", price_paise=30000, is_available=True) -> int:
    """Helper to create a menu item and return its ID."""
    resp = client.post(
        "/api/menu",
        json={
            "name": name,
            "category": "Main Course",
            "price_paise": price_paise,
            "is_available": is_available,
        },
    )
    assert resp.status_code == 201
    return resp.json()["id"]


# --- Billing Engine Unit Tests ---

def test_billing_engine_line_total():
    """Verify integer-only line total computation."""
    engine = BillingEngine(gst_rate_percent=5)
    # ₹350.00 x 3 = ₹1050.00
    assert engine.calculate_line_total(35000, 3) == 105000

    with pytest.raises(ValueError, match="Quantity must be a positive integer"):
        engine.calculate_line_total(35000, 0)
    with pytest.raises(ValueError, match="Quantity must be a positive integer"):
        engine.calculate_line_total(35000, -1)
    with pytest.raises(ValueError, match="Unit price in paise cannot be negative"):
        engine.calculate_line_total(-100, 2)


def test_billing_engine_tax_rounding():
    """Verify deterministic half-up rounding in pure integer arithmetic."""
    engine = BillingEngine(gst_rate_percent=5)

    # Subtotal 1000 paise (₹10.00): 5% is exactly 50 paise
    assert engine.calculate_tax(1000) == 50

    # Subtotal 1010 paise: 5% is 50.5 paise -> rounds UP to 51 paise
    assert engine.calculate_tax(1010) == 51

    # Subtotal 1009 paise: 5% is 50.45 paise -> rounds DOWN to 50 paise
    assert engine.calculate_tax(1009) == 50

    # Zero subtotal
    assert engine.calculate_tax(0) == 0


def test_billing_engine_grand_total():
    """Verify complete bill computation."""
    engine = BillingEngine(gst_rate_percent=5)
    lines = [
        CalculatedLineItem(menu_item_id=1, item_name_snapshot="Item A", unit_price_paise=20000, quantity=2, line_total_paise=40000),
        CalculatedLineItem(menu_item_id=2, item_name_snapshot="Item B", unit_price_paise=15000, quantity=1, line_total_paise=15000),
    ]
    bill = engine.compute_bill(lines)
    assert bill.subtotal_paise == 55000  # ₹550.00
    # 5% of 55000 = (55000 * 5 + 50) // 100 = 2750 paise (₹27.50)
    assert bill.tax_paise == 2750
    assert bill.total_paise == 57750  # ₹577.50


# --- Order Creation & Validation Tests ---

def test_successful_order_creation(client: TestClient):
    """Test creating an order with single and multiple items via POST /api/orders."""
    dish1_id = _create_sample_dish(client, name="Paneer Tikka", price_paise=25000)
    dish2_id = _create_sample_dish(client, name="Butter Naan", price_paise=5000)

    payload = {
        "table_number": "T-12",
        "customer_name": "Rohan Sharma",
        "items": [
            {"menu_item_id": dish1_id, "quantity": 2, "special_instructions": "Less spicy"},
            {"menu_item_id": dish2_id, "quantity": 3},
        ],
    }

    response = client.post("/api/orders", json=payload)
    assert response.status_code == 201
    order = response.json()

    assert order["id"] is not None
    assert order["order_number"].startswith("ORD-")
    assert order["table_number"] == "T-12"
    assert order["customer_name"] == "Rohan Sharma"
    assert order["status"] == "Pending"

    # Line totals: (25000 * 2) = 50000; (5000 * 3) = 15000 -> Subtotal = 65000
    assert order["subtotal_paise"] == 65000
    # 5% GST on 65000 = (65000 * 5 + 50) // 100 = 3250
    assert order["tax_paise"] == 3250
    assert order["total_paise"] == 68250

    assert len(order["items"]) == 2
    item1 = order["items"][0]
    assert item1["item_name_snapshot"] == "Paneer Tikka"
    assert item1["unit_price_paise"] == 25000
    assert item1["quantity"] == 2
    assert item1["line_total_paise"] == 50000
    assert item1["special_instructions"] == "Less spicy"


def test_order_creation_quantity_validation(client: TestClient):
    """Test that zero or negative quantities are rejected with HTTP 422."""
    dish_id = _create_sample_dish(client, name="Chai", price_paise=4000)

    # Zero quantity
    resp_zero = client.post(
        "/api/orders",
        json={"items": [{"menu_item_id": dish_id, "quantity": 0}]},
    )
    assert resp_zero.status_code == 422

    # Negative quantity
    resp_neg = client.post(
        "/api/orders",
        json={"items": [{"menu_item_id": dish_id, "quantity": -2}]},
    )
    assert resp_neg.status_code == 422

    # Empty items list
    resp_empty = client.post(
        "/api/orders",
        json={"items": []},
    )
    assert resp_empty.status_code == 422


def test_order_creation_rejects_duplicate_items(client: TestClient):
    """Test that duplicate menu item IDs in an order request are rejected."""
    dish_id = _create_sample_dish(client, name="Coffee", price_paise=6000)

    resp = client.post(
        "/api/orders",
        json={
            "items": [
                {"menu_item_id": dish_id, "quantity": 1},
                {"menu_item_id": dish_id, "quantity": 2},
            ]
        },
    )
    assert resp.status_code == 422
    assert "duplicate menu item" in str(resp.json()["detail"]).lower()


def test_order_creation_missing_menu_item(client: TestClient):
    """Test that ordering a non-existent menu item returns HTTP 404."""
    resp = client.post(
        "/api/orders",
        json={"items": [{"menu_item_id": 99999, "quantity": 1}]},
    )
    assert resp.status_code == 404
    assert "does not exist" in resp.json()["detail"].lower()


def test_order_creation_unavailable_menu_item(client: TestClient):
    """Test that ordering an unavailable menu item returns HTTP 400."""
    dish_id = _create_sample_dish(client, name="Seasonal Crab", price_paise=80000, is_available=False)

    resp = client.post(
        "/api/orders",
        json={"items": [{"menu_item_id": dish_id, "quantity": 1}]},
    )
    assert resp.status_code == 400
    assert "unavailable" in resp.json()["detail"].lower()


# --- Historical Snapshot Tests ---

def test_historical_price_snapshot_preserved(client: TestClient):
    """Test that editing or deleting a menu item does not alter historical order details."""
    dish_id = _create_sample_dish(client, name="Vintage Wine", price_paise=50000)

    # 1. Place order
    order_resp = client.post(
        "/api/orders",
        json={"items": [{"menu_item_id": dish_id, "quantity": 2}]},
    )
    assert order_resp.status_code == 201
    order_id = order_resp.json()["id"]

    # 2. Modify original menu item price and name
    patch_resp = client.patch(
        f"/api/menu/{dish_id}",
        json={"name": "Super Vintage Wine", "price_paise": 99000},
    )
    assert patch_resp.status_code == 200

    # 3. Retrieve historical order and assert snapshot values remain intact
    get_order_resp = client.get(f"/api/orders/{order_id}")
    assert get_order_resp.status_code == 200
    order_data = get_order_resp.json()

    assert order_data["subtotal_paise"] == 100000  # 50000 * 2
    item = order_data["items"][0]
    assert item["item_name_snapshot"] == "Vintage Wine"  # Unchanged
    assert item["unit_price_paise"] == 50000             # Unchanged
    assert item["line_total_paise"] == 100000            # Unchanged

    # 4. Delete the menu item entirely
    del_resp = client.delete(f"/api/menu/{dish_id}")
    assert del_resp.status_code == 204

    # 5. Order still retrieves cleanly (menu_item_id is set to null, snapshots preserved)
    get_after_del = client.get(f"/api/orders/{order_id}")
    assert get_after_del.status_code == 200
    persisted_item = get_after_del.json()["items"][0]
    assert persisted_item["item_name_snapshot"] == "Vintage Wine"
    assert persisted_item["unit_price_paise"] == 50000


# --- Order Retrieval & Status Lifecycle Tests ---

def test_order_retrieval_and_filtering(client: TestClient):
    """Test listing orders and filtering by status."""
    dish_id = _create_sample_dish(client, name="Dosa", price_paise=12000)

    # Create 2 orders
    o1 = client.post("/api/orders", json={"table_number": "T-1", "items": [{"menu_item_id": dish_id, "quantity": 1}]}).json()
    o2 = client.post("/api/orders", json={"table_number": "T-2", "items": [{"menu_item_id": dish_id, "quantity": 2}]}).json()

    # Move o2 to Preparing
    patch_resp = client.patch(f"/api/orders/{o2['id']}/status", json={"status": "Preparing"})
    assert patch_resp.status_code == 200

    # Filter by Pending
    pending_resp = client.get("/api/orders?status=Pending")
    assert pending_resp.status_code == 200
    pending_orders = pending_resp.json()
    assert any(o["id"] == o1["id"] for o in pending_orders)
    assert not any(o["id"] == o2["id"] for o in pending_orders)

    # Filter by Preparing
    prep_resp = client.get("/api/orders?status=Preparing")
    assert prep_resp.status_code == 200
    prep_orders = prep_resp.json()
    assert any(o["id"] == o2["id"] for o in prep_orders)
    assert not any(o["id"] == o1["id"] for o in prep_orders)


def test_valid_order_status_transitions(client: TestClient):
    """Test full valid lifecycle: Pending -> Preparing -> Ready -> Served -> Paid."""
    dish_id = _create_sample_dish(client, name="Idli", price_paise=8000)
    order_id = client.post("/api/orders", json={"items": [{"menu_item_id": dish_id, "quantity": 1}]}).json()["id"]

    transitions = [
        ("Preparing", 200),
        ("Ready", 200),
        ("Served", 200),
        ("Paid", 200),
    ]

    for target_status, expected_code in transitions:
        resp = client.patch(f"/api/orders/{order_id}/status", json={"status": target_status})
        assert resp.status_code == expected_code
        assert resp.json()["status"] == target_status


def test_invalid_order_status_transitions(client: TestClient):
    """Test that unauthorized transitions are rejected with HTTP 409 Conflict."""
    dish_id = _create_sample_dish(client, name="Vada", price_paise=7000)
    order_id = client.post("/api/orders", json={"items": [{"menu_item_id": dish_id, "quantity": 1}]}).json()["id"]

    # Cannot jump from Pending directly to Paid
    resp_jump = client.patch(f"/api/orders/{order_id}/status", json={"status": "Paid"})
    assert resp_jump.status_code == 409
    assert "cannot transition" in resp_jump.json()["detail"].lower()

    # Move to Preparing
    client.patch(f"/api/orders/{order_id}/status", json={"status": "Preparing"})

    # Cannot transition backwards from Preparing to Pending
    resp_back = client.patch(f"/api/orders/{order_id}/status", json={"status": "Pending"})
    assert resp_back.status_code == 409

    # Advance to Paid
    client.patch(f"/api/orders/{order_id}/status", json={"status": "Ready"})
    client.patch(f"/api/orders/{order_id}/status", json={"status": "Served"})
    client.patch(f"/api/orders/{order_id}/status", json={"status": "Paid"})

    # Cannot transition anywhere after Paid
    resp_after_paid = client.patch(f"/api/orders/{order_id}/status", json={"status": "Pending"})
    assert resp_after_paid.status_code == 409


def test_order_status_update_missing_order(client: TestClient):
    """Test updating status of non-existent order returns HTTP 404."""
    resp = client.patch("/api/orders/999999/status", json={"status": "Preparing"})
    assert resp.status_code == 404


# --- Transaction Integrity & Atomicity Tests ---

def test_order_creation_transaction_rollback_on_failure(test_db_path: str):
    """
    Test that if an error occurs when adding any item to an order,
    the entire transaction is rolled back and no partial order or items remain.
    """
    service = OrderService(db_path=test_db_path)

    # Insert one valid dish into DB
    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
            VALUES ('Valid Dish', 'Starters', 20000, 1, '2026-01-01', '2026-01-01');
            """
        )
        valid_id = cursor.lastrowid

    # Request containing 1 valid item and 1 invalid item (id: 88888)
    order_payload = OrderCreate(
        items=[
            OrderItemCreate(menu_item_id=valid_id, quantity=1),
            OrderItemCreate(menu_item_id=88888, quantity=1),
        ]
    )

    with pytest.raises(MenuItemNotFoundError):
        service.create_order(order_payload)

    # Verify zero orders were created
    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute("SELECT COUNT(*) AS count FROM orders;")
        assert cursor.fetchone()["count"] == 0

        cursor = conn.execute("SELECT COUNT(*) AS count FROM order_items;")
        assert cursor.fetchone()["count"] == 0


def test_order_persistence_across_connections(test_db_path: str):
    """Test that created orders and line items persist across independent connections."""
    service1 = OrderService(db_path=test_db_path)

    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
            VALUES ('Persist Dish', 'Starters', 15000, 1, '2026-01-01', '2026-01-01');
            """
        )
        dish_id = cursor.lastrowid

    created_order = service1.create_order(
        OrderCreate(
            table_number="T-99",
            customer_name="Priya Patel",
            items=[OrderItemCreate(menu_item_id=dish_id, quantity=3)],
        )
    )

    # Read using a completely separate service instance and connection
    service2 = OrderService(db_path=test_db_path)
    fetched = service2.get_order(created_order.id)
    assert fetched is not None
    assert fetched.table_number == "T-99"
    assert fetched.customer_name == "Priya Patel"
    assert fetched.subtotal_paise == 45000
    assert len(fetched.items) == 1
    assert fetched.items[0].item_name_snapshot == "Persist Dish"
    assert fetched.items[0].quantity == 3

    # Query with raw sqlite3 to double-check disk persistence
    conn = sqlite3.connect(test_db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT order_number, total_paise FROM orders WHERE id = ?", (created_order.id,))
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert row[0] == created_order.order_number
    assert row[1] == created_order.total_paise


def test_historical_order_preservation_database_level(test_db_path: str):
    """
    Verify that deleting a menu item triggers ON DELETE SET NULL on order_items,
    preserving the item_name_snapshot, unit_price_paise, quantity, and line_total_paise.
    """
    service = OrderService(db_path=test_db_path)

    # 1. Insert dish
    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
            VALUES ('Special Kebab', 'Starters', 32000, 1, '2026-01-01', '2026-01-01');
            """
        )
        dish_id = cursor.lastrowid

    # 2. Place order
    order = service.create_order(
        OrderCreate(
            table_number="T-10",
            items=[OrderItemCreate(menu_item_id=dish_id, quantity=2, special_instructions="No onions")],
        )
    )

    # 3. Delete the dish from menu_items directly
    with get_db_connection(test_db_path) as conn:
        conn.execute("DELETE FROM menu_items WHERE id = ?;", (dish_id,))

    # 4. Direct SQL inspection of order_items
    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            SELECT menu_item_id, item_name_snapshot, unit_price_paise, quantity, line_total_paise, special_instructions
            FROM order_items
            WHERE order_id = ?;
            """,
            (order.id,),
        )
        row = cursor.fetchone()

        assert row is not None
        assert row["menu_item_id"] is None  # Foreign key set to NULL
        assert row["item_name_snapshot"] == "Special Kebab"
        assert row["unit_price_paise"] == 32000
        assert row["quantity"] == 2
        assert row["line_total_paise"] == 64000
        assert row["special_instructions"] == "No onions"


def test_rollback_when_order_item_insertion_fails(test_db_path: str):
    """
    Verify that if an error occurs during the insertion of order items (after the parent order
    has already been inserted), the entire transaction rolls back cleanly without leaving orphan orders.
    """
    service = OrderService(db_path=test_db_path)

    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
            VALUES ('Dish One', 'Starters', 10000, 1, '2026-01-01', '2026-01-01');
            """
        )
        dish_id = cursor.lastrowid

    # Subclass billing engine temporarily to yield an invalid line item that violates check constraint (quantity <= 0)
    class BrokenBillingEngine(BillingEngine):
        def compute_bill(self, items):
            bill = super().compute_bill(items)
            # Create an illegal line item with quantity 0 to trigger SQLite CHECK (quantity > 0)
            broken_line = CalculatedLineItem(
                menu_item_id=dish_id,
                item_name_snapshot="Dish One",
                unit_price_paise=10000,
                quantity=0,  # Will fail DB constraint: CHECK (quantity > 0)
                line_total_paise=10000,
            )
            return type(bill)(
                subtotal_paise=bill.subtotal_paise,
                gst_rate_percent=bill.gst_rate_percent,
                tax_paise=bill.tax_paise,
                total_paise=bill.total_paise,
                line_items=[broken_line],
            )

    service.billing_engine = BrokenBillingEngine()

    payload = OrderCreate(items=[OrderItemCreate(menu_item_id=dish_id, quantity=1)])

    with pytest.raises(sqlite3.IntegrityError):
        service.create_order(payload)

    # Verify parent order was rolled back and 0 orders exist
    with get_db_connection(test_db_path) as conn:
        assert conn.execute("SELECT COUNT(*) AS c FROM orders;").fetchone()["c"] == 0
        assert conn.execute("SELECT COUNT(*) AS c FROM order_items;").fetchone()["c"] == 0


def test_billing_engine_rounding_edge_cases_and_large_values():
    """Verify GST calculations with 0%, 18%, small subtotal, and large monetary amounts."""
    # 0% GST (tax-exempt)
    engine_zero = BillingEngine(gst_rate_percent=0)
    assert engine_zero.calculate_tax(15000) == 0

    # 18% GST with half-up rounding:
    # 25 paise * 18% = 4.5 paise -> rounds UP to 5 paise
    engine_18 = BillingEngine(gst_rate_percent=18)
    assert engine_18.calculate_tax(25) == 5

    # 1 paise with 5% GST: 0.05 paise -> rounds DOWN to 0 paise
    engine_5 = BillingEngine(gst_rate_percent=5)
    assert engine_5.calculate_tax(1) == 0

    # Large values: 50,000 units of a ₹2,500.00 (250,000 paise) luxury catering package
    # Subtotal: 50,000 * 250,000 = 12,500,000,000 paise (₹12.5 crore)
    large_line_total = engine_5.calculate_line_total(250000, 50000)
    assert large_line_total == 12500000000
    large_tax = engine_5.calculate_tax(large_line_total)
    # 5% of 12,500,000,000 = 625,000,000 paise
    assert large_tax == 625000000
    assert large_line_total + large_tax == 13125000000


def test_billing_engine_invalid_gst_config():
    """Verify that negative or exorbitant (>100%) GST configurations are rejected."""
    with pytest.raises(ValueError, match="cannot be negative"):
        BillingEngine(gst_rate_percent=-1)

    with pytest.raises(ValueError, match="cannot exceed 100%"):
        BillingEngine(gst_rate_percent=105)


def test_concurrent_status_update_conflict(test_db_path: str):
    """
    Verify that if an order status is modified by another worker concurrently,
    the update detects the state change and raises InvalidStatusTransitionError.
    """
    service = OrderService(db_path=test_db_path)

    with get_db_connection(test_db_path) as conn:
        cursor = conn.execute(
            """
            INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
            VALUES ('Item Concurrent', 'Starters', 10000, 1, '2026-01-01', '2026-01-01');
            """
        )
        dish_id = cursor.lastrowid

    order = service.create_order(
        OrderCreate(items=[OrderItemCreate(menu_item_id=dish_id, quantity=1)])
    )
    assert order.status == OrderStatus.PENDING

    # Simulate another worker concurrently advancing the order status to Preparing
    with get_db_connection(test_db_path) as conn:
        conn.execute("UPDATE orders SET status = 'Preparing' WHERE id = ?;", (order.id,))

    # Now this worker attempts to transition from what it believed was Pending to Preparing
    # Since the status is already Preparing in the DB, attempting Pending -> Preparing fails
    # and transitions from Preparing -> Preparing are not in ALLOWED_STATUS_TRANSITIONS
    with pytest.raises(InvalidStatusTransitionError) as exc_info:
        service.update_order_status(order.id, OrderStatus.PREPARING)

    assert "Preparing" in str(exc_info.value)

