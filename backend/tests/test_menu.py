import hashlib
import sqlite3
from pathlib import Path
import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db_connection, init_db, seed_sample_menu
from app.schemas.menu import MenuItemCreate
from app.services.menu_service import MenuService

backend_dir = Path(__file__).resolve().parent.parent


def test_database_initialization(tmp_path):
    """Test that database tables and indexes are created properly and seeding is idempotent."""
    custom_db = str(tmp_path / "custom_init.db")
    init_db(custom_db)

    # Verify table existence in sqlite_master
    with get_db_connection(custom_db) as conn:
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name='menu_items';"
        )
        assert cursor.fetchone() is not None

        # Verify index existence
        cursor = conn.execute(
            "SELECT name FROM sqlite_master WHERE type='index' AND name='idx_menu_category';"
        )
        assert cursor.fetchone() is not None

    # First seeding inserts sample items
    first_seed = seed_sample_menu(custom_db)
    assert first_seed > 0

    # Second seeding should do nothing (no duplicate inserts)
    second_seed = seed_sample_menu(custom_db)
    assert second_seed == 0


def test_menu_creation(client: TestClient):
    """Test creating a new menu item via POST /api/menu."""
    payload = {
        "name": "Paneer Tikka",
        "description": "Char-grilled spicy cottage cheese cubes",
        "category": "Starters",
        "price_paise": 28000,
        "is_available": True,
    }
    response = client.post("/api/menu", json=payload)
    assert response.status_code == 201
    data = response.json()
    assert data["id"] is not None
    assert data["name"] == "Paneer Tikka"
    assert data["description"] == "Char-grilled spicy cottage cheese cubes"
    assert data["category"] == "Starters"
    assert data["price_paise"] == 28000
    assert data["is_available"] is True
    assert "created_at" in data
    assert "updated_at" in data


def test_listing_menu_items(client: TestClient):
    """Test retrieving all menu items via GET /api/menu."""
    client.post(
        "/api/menu",
        json={"name": "Samosa", "category": "Starters", "price_paise": 5000},
    )
    client.post(
        "/api/menu",
        json={"name": "Masala Dosa", "category": "Main Course", "price_paise": 14000},
    )

    response = client.get("/api/menu")
    assert response.status_code == 200
    items = response.json()
    assert len(items) >= 2
    names = [item["name"] for item in items]
    assert "Samosa" in names
    assert "Masala Dosa" in names


def test_category_filtering(client: TestClient):
    """Test filtering menu items by category with case-insensitivity."""
    client.post(
        "/api/menu",
        json={"name": "Veg Spring Roll", "category": "Starters", "price_paise": 18000},
    )
    client.post(
        "/api/menu",
        json={"name": "Dal Tadka", "category": "Main Course", "price_paise": 22000},
    )
    client.post(
        "/api/menu",
        json={"name": "Sweet Lassi", "category": "Beverages", "price_paise": 8000},
    )

    # Filter with exact category
    resp_starters = client.get("/api/menu?category=Starters")
    assert resp_starters.status_code == 200
    starters = resp_starters.json()
    assert len(starters) == 1
    assert starters[0]["name"] == "Veg Spring Roll"

    # Filter with lowercase category
    resp_beverages = client.get("/api/menu?category=beverages")
    assert resp_beverages.status_code == 200
    beverages = resp_beverages.json()
    assert len(beverages) == 1
    assert beverages[0]["name"] == "Sweet Lassi"

    # Filter with non-existent category
    resp_empty = client.get("/api/menu?category=NonExistent")
    assert resp_empty.status_code == 200
    assert resp_empty.json() == []


def test_retrieving_an_item(client: TestClient):
    """Test retrieving a single menu item by ID."""
    create_resp = client.post(
        "/api/menu",
        json={"name": "Gulab Jamun", "category": "Desserts", "price_paise": 9000},
    )
    item_id = create_resp.json()["id"]

    response = client.get(f"/api/menu/{item_id}")
    assert response.status_code == 200
    data = response.json()
    assert data["id"] == item_id
    assert data["name"] == "Gulab Jamun"
    assert data["price_paise"] == 9000


def test_missing_item_handling(client: TestClient):
    """Test that non-existent IDs return HTTP 404 for GET, PATCH, and DELETE."""
    non_existent_id = 999999

    get_resp = client.get(f"/api/menu/{non_existent_id}")
    assert get_resp.status_code == 404
    assert "not found" in get_resp.json()["detail"].lower()

    patch_resp = client.patch(
        f"/api/menu/{non_existent_id}", json={"name": "Ghost Item"}
    )
    assert patch_resp.status_code == 404
    assert "not found" in patch_resp.json()["detail"].lower()

    delete_resp = client.delete(f"/api/menu/{non_existent_id}")
    assert delete_resp.status_code == 404
    assert "not found" in delete_resp.json()["detail"].lower()


def test_updating_an_item(client: TestClient):
    """Test updating supported fields of a menu item via PATCH /api/menu/{id}."""
    create_resp = client.post(
        "/api/menu",
        json={
            "name": "Cold Coffee",
            "description": "Standard coffee",
            "category": "Beverages",
            "price_paise": 11000,
            "is_available": True,
        },
    )
    item_id = create_resp.json()["id"]

    patch_payload = {
        "name": "Cold Coffee with Ice Cream",
        "description": "Blended cold coffee topped with vanilla bean ice cream",
        "price_paise": 16000,
        "is_available": False,
    }
    patch_resp = client.patch(f"/api/menu/{item_id}", json=patch_payload)
    assert patch_resp.status_code == 200
    updated = patch_resp.json()
    assert updated["id"] == item_id
    assert updated["name"] == "Cold Coffee with Ice Cream"
    assert updated["description"] == "Blended cold coffee topped with vanilla bean ice cream"
    assert updated["price_paise"] == 16000
    assert updated["is_available"] is False
    assert updated["category"] == "Beverages"  # Unchanged


def test_deleting_an_item(client: TestClient):
    """Test deleting a menu item via DELETE /api/menu/{id}."""
    create_resp = client.post(
        "/api/menu",
        json={"name": "Ephemeral Dish", "category": "Starters", "price_paise": 15000},
    )
    item_id = create_resp.json()["id"]

    del_resp = client.delete(f"/api/menu/{item_id}")
    assert del_resp.status_code == 204
    assert del_resp.text == ""

    # Verify item is gone
    get_resp = client.get(f"/api/menu/{item_id}")
    assert get_resp.status_code == 404


def test_input_validation(client: TestClient):
    """Test validation constraints on menu item fields."""
    # Negative price
    resp = client.post(
        "/api/menu",
        json={"name": "Bad Price", "category": "Starters", "price_paise": -500},
    )
    assert resp.status_code == 422

    # Zero price
    resp = client.post(
        "/api/menu",
        json={"name": "Zero Price", "category": "Starters", "price_paise": 0},
    )
    assert resp.status_code == 422

    # Empty / whitespace name
    resp = client.post(
        "/api/menu",
        json={"name": "   ", "category": "Starters", "price_paise": 10000},
    )
    assert resp.status_code == 422

    # Empty / whitespace category
    resp = client.post(
        "/api/menu",
        json={"name": "Valid Name", "category": "  \t  ", "price_paise": 10000},
    )
    assert resp.status_code == 422

    # PATCH with invalid negative price
    create_resp = client.post(
        "/api/menu",
        json={"name": "Valid Dish", "category": "Starters", "price_paise": 10000},
    )
    item_id = create_resp.json()["id"]

    patch_resp = client.patch(f"/api/menu/{item_id}", json={"price_paise": -100})
    assert patch_resp.status_code == 422


def test_persistence_across_connections(test_db_path: str):
    """Test that inserted items persist across separate database connections and instances."""
    service1 = MenuService(db_path=test_db_path)
    created = service1.create_item(
        MenuItemCreate(
            name="Tandoori Mushroom",
            category="Starters",
            price_paise=26000,
            is_available=True,
        )
    )

    # Open completely new service instance
    service2 = MenuService(db_path=test_db_path)
    persisted = service2.get_item(created.id)
    assert persisted is not None
    assert persisted.name == "Tandoori Mushroom"
    assert persisted.price_paise == 26000

    # Query with raw SQLite connection independently
    conn = sqlite3.connect(test_db_path)
    cursor = conn.cursor()
    cursor.execute("SELECT name, price_paise FROM menu_items WHERE id = ?", (created.id,))
    row = cursor.fetchone()
    conn.close()

    assert row is not None
    assert row[0] == "Tandoori Mushroom"
    assert row[1] == 26000


def test_transaction_rollback_on_error(test_db_path: str):
    """Test that database transactions are rolled back when an error occurs inside the context manager."""
    service = MenuService(db_path=test_db_path)
    initial_count = len(service.list_items())

    with pytest.raises(RuntimeError, match="Simulated failure"):
        with get_db_connection(test_db_path) as conn:
            conn.execute(
                """
                INSERT INTO menu_items (name, category, price_paise, is_available, created_at, updated_at)
                VALUES ('Uncommitted Dish', 'Starters', 10000, 1, '2026-01-01', '2026-01-01');
                """
            )
            # Raise an unexpected error before exiting the context manager
            raise RuntimeError("Simulated failure during write")

    # Verify that the uncommitted dish was rolled back
    after_count = len(service.list_items())
    assert after_count == initial_count


def test_patch_preserves_unmodified_fields(client: TestClient):
    """Test that PATCH updates only the specified field and preserves all other existing fields."""
    create_resp = client.post(
        "/api/menu",
        json={
            "name": "Original Butter Chicken",
            "description": "Original aromatic tomato gravy with butter",
            "category": "Main Course",
            "price_paise": 38000,
            "is_available": True,
        },
    )
    item_id = create_resp.json()["id"]

    # Update only the name
    patch_resp = client.patch(f"/api/menu/{item_id}", json={"name": "Special Butter Chicken"})
    assert patch_resp.status_code == 200
    patched = patch_resp.json()

    assert patched["id"] == item_id
    assert patched["name"] == "Special Butter Chicken"
    assert patched["description"] == "Original aromatic tomato gravy with butter"
    assert patched["category"] == "Main Course"
    assert patched["price_paise"] == 38000
    assert patched["is_available"] is True


def test_dev_database_remains_untouched_during_tests(verify_dev_database_unmodified_session: dict):
    """Verify that settings isolation preserves development database immutability during the test suite."""
    backend_db = backend_dir / "dineflow.db"
    if verify_dev_database_unmodified_session["exists"]:
        assert backend_db.exists(), "Development database backend/dineflow.db should not be deleted by tests"
        current_bytes = backend_db.read_bytes()
        current_hash = hashlib.sha256(current_bytes).hexdigest()
        assert len(current_bytes) == verify_dev_database_unmodified_session["size"], "Database file size changed during test run"
        assert current_hash == verify_dev_database_unmodified_session["hash"], "Database contents modified during test suite"
    else:
        assert not backend_db.exists(), "Development database backend/dineflow.db should not be created by tests"

