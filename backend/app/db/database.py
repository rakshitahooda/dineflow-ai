import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Generator, Optional

from app.core.config import settings

SAMPLE_MENU_ITEMS = [
    {
        "name": "Paneer Tikka",
        "description": "Char-grilled cottage cheese cubes marinated in spiced hung yogurt and herbs",
        "category": "Starters",
        "price_paise": 28000,
        "is_available": 1,
    },
    {
        "name": "Chicken Malai Tikka",
        "description": "Tender chicken pieces marinated in fresh cream, mild spices, and cashews",
        "category": "Starters",
        "price_paise": 34000,
        "is_available": 1,
    },
    {
        "name": "Crispy Corn Pepper Fry",
        "description": "Crisp golden sweet corn tossed with freshly cracked black pepper and green onions",
        "category": "Starters",
        "price_paise": 22000,
        "is_available": 1,
    },
    {
        "name": "Butter Chicken",
        "description": "Classic tandoori shredded chicken simmered in rich velvety tomato-butter gravy",
        "category": "Main Course",
        "price_paise": 38000,
        "is_available": 1,
    },
    {
        "name": "Paneer Butter Masala",
        "description": "Fresh cottage cheese simmered in a mildly spiced, creamy tomato and cashew sauce",
        "category": "Main Course",
        "price_paise": 32000,
        "is_available": 1,
    },
    {
        "name": "Dal Makhani",
        "description": "Whole black lentils slow-cooked overnight with churned butter and aromatic spices",
        "category": "Main Course",
        "price_paise": 26000,
        "is_available": 1,
    },
    {
        "name": "Garlic Naan",
        "description": "Clay oven leavened flatbread brushed with garlic butter and fresh coriander",
        "category": "Breads",
        "price_paise": 8000,
        "is_available": 1,
    },
    {
        "name": "Butter Tandoori Roti",
        "description": "Whole wheat bread baked in traditional tandoor, topped with butter",
        "category": "Breads",
        "price_paise": 4500,
        "is_available": 1,
    },
    {
        "name": "Masala Chai",
        "description": "Hand-brewed Assam tea infused with cardamom, ginger, cloves, and milk",
        "category": "Beverages",
        "price_paise": 6000,
        "is_available": 1,
    },
    {
        "name": "Mango Lassi",
        "description": "Chilled traditional yogurt drink blended with sweet Alphonso mango pulp",
        "category": "Beverages",
        "price_paise": 12000,
        "is_available": 1,
    },
    {
        "name": "Gulab Jamun",
        "description": "Soft fried milk solids dumplings soaked in fragrant rose and cardamom syrup",
        "category": "Desserts",
        "price_paise": 10000,
        "is_available": 1,
    },
    {
        "name": "Rasmalai",
        "description": "Delicate poached cottage cheese patties steeped in saffron-cardamom flavored milk",
        "category": "Desserts",
        "price_paise": 14000,
        "is_available": 1,
    },
]


def resolve_db_path(db_path: Optional[str] = None) -> Path:
    """Resolve database path relative to settings or caller."""
    raw_path = db_path if db_path is not None else settings.database_path
    path = Path(raw_path)
    if not path.is_absolute():
        # Place relative db in project backend directory
        backend_dir = Path(__file__).resolve().parent.parent.parent
        path = backend_dir / raw_path
    return path


@contextmanager
def get_db_connection(db_path: Optional[str] = None) -> Generator[sqlite3.Connection, None, None]:
    """Safe SQLite connection context manager with row factory and foreign keys."""
    resolved = resolve_db_path(db_path)
    # Ensure parent directory exists
    resolved.parent.mkdir(parents=True, exist_ok=True)

    conn = sqlite3.connect(str(resolved), check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db(db_path: Optional[str] = None) -> None:
    """Initialize database tables and indexes."""
    with get_db_connection(db_path) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS menu_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                category TEXT NOT NULL,
                price_paise INTEGER NOT NULL CHECK (price_paise > 0),
                is_available INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_menu_category ON menu_items(category);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_number TEXT NOT NULL UNIQUE,
                table_number TEXT,
                customer_name TEXT,
                status TEXT NOT NULL CHECK (status IN ('Pending', 'Preparing', 'Ready', 'Served', 'Paid')),
                subtotal_paise INTEGER NOT NULL CHECK (subtotal_paise >= 0),
                tax_paise INTEGER NOT NULL CHECK (tax_paise >= 0),
                total_paise INTEGER NOT NULL CHECK (total_paise >= 0),
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_orders_status ON orders(status);"
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_orders_created_at ON orders(created_at);"
        )

        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                order_id INTEGER NOT NULL,
                menu_item_id INTEGER,
                item_name_snapshot TEXT NOT NULL,
                unit_price_paise INTEGER NOT NULL CHECK (unit_price_paise > 0),
                quantity INTEGER NOT NULL CHECK (quantity > 0),
                line_total_paise INTEGER NOT NULL CHECK (line_total_paise > 0),
                special_instructions TEXT,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (menu_item_id) REFERENCES menu_items(id) ON DELETE SET NULL
            );
            """
        )
        conn.execute(
            "CREATE INDEX IF NOT EXISTS idx_order_items_order_id ON order_items(order_id);"
        )


        # Additive Phase 8 migration: never replaces existing menu/order tables.
        conn.execute("""
            CREATE TABLE IF NOT EXISTS inventory_items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                name_key TEXT NOT NULL UNIQUE,
                unit TEXT NOT NULL CHECK (unit IN ('kg', 'g', 'L', 'ml', 'pcs')),
                quantity_milli INTEGER NOT NULL CHECK (quantity_milli >= 0),
                reorder_milli INTEGER NOT NULL CHECK (reorder_milli >= 0),
                version INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS inventory_movements (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                item_id INTEGER NOT NULL REFERENCES inventory_items(id),
                kind TEXT NOT NULL CHECK (kind IN ('opening', 'receive', 'use', 'waste', 'count')),
                delta_milli INTEGER NOT NULL,
                balance_milli INTEGER NOT NULL CHECK (balance_milli >= 0),
                reason TEXT NOT NULL,
                request_id TEXT UNIQUE,
                request_payload TEXT,
                created_at TEXT NOT NULL
            );
        """)
        conn.execute("CREATE INDEX IF NOT EXISTS idx_inventory_movements_item ON inventory_movements(item_id, id);")


def seed_sample_menu(db_path: Optional[str] = None) -> int:
    """Seed sample Indian restaurant menu items if table is empty. Returns number of items seeded."""
    with get_db_connection(db_path) as conn:
        cursor = conn.execute("SELECT COUNT(*) AS count FROM menu_items;")
        row = cursor.fetchone()
        if row and row["count"] > 0:
            return 0

        now = datetime.now(timezone.utc).isoformat()
        seeded_count = 0
        for item in SAMPLE_MENU_ITEMS:
            conn.execute(
                """
                INSERT INTO menu_items (name, description, category, price_paise, is_available, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    item["name"],
                    item["description"],
                    item["category"],
                    item["price_paise"],
                    item["is_available"],
                    now,
                    now,
                ),
            )
            seeded_count += 1

        return seeded_count
