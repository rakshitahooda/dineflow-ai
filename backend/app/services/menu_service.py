from datetime import datetime, timezone
from typing import Any, List, Optional

from app.db.database import get_db_connection
from app.models.menu import MenuItem
from app.schemas.menu import MenuItemCreate, MenuItemUpdate


class MenuService:
    """Service encapsulating menu item data access and business logic."""

    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path

    def list_items(self, category: Optional[str] = None) -> List[MenuItem]:
        """List all menu items, optionally filtered by category."""
        with get_db_connection(self.db_path) as conn:
            if category:
                cursor = conn.execute(
                    """
                    SELECT id, name, description, category, price_paise, is_available, created_at, updated_at
                    FROM menu_items
                    WHERE LOWER(category) = LOWER(?)
                    ORDER BY id ASC;
                    """,
                    (category.strip(),),
                )
            else:
                cursor = conn.execute(
                    """
                    SELECT id, name, description, category, price_paise, is_available, created_at, updated_at
                    FROM menu_items
                    ORDER BY id ASC;
                    """
                )
            rows = cursor.fetchall()
            return [MenuItem.from_row(row) for row in rows]

    def get_item(self, item_id: int) -> Optional[MenuItem]:
        """Retrieve a specific menu item by its primary key ID."""
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                SELECT id, name, description, category, price_paise, is_available, created_at, updated_at
                FROM menu_items
                WHERE id = ?;
                """,
                (item_id,),
            )
            row = cursor.fetchone()
            if not row:
                return None
            return MenuItem.from_row(row)

    def create_item(self, data: MenuItemCreate) -> MenuItem:
        """Create and persist a new menu item."""
        now = datetime.now(timezone.utc).isoformat()
        with get_db_connection(self.db_path) as conn:
            cursor = conn.execute(
                """
                INSERT INTO menu_items (
                    name, description, category, price_paise, is_available, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?);
                """,
                (
                    data.name,
                    data.description,
                    data.category,
                    data.price_paise,
                    1 if data.is_available else 0,
                    now,
                    now,
                ),
            )
            new_id = cursor.lastrowid

        item = self.get_item(new_id)
        if not item:
            raise RuntimeError(f"Failed to retrieve newly created menu item with ID {new_id}")
        return item

    def update_item(self, item_id: int, data: MenuItemUpdate) -> Optional[MenuItem]:
        """Update supported fields of an existing menu item."""
        existing = self.get_item(item_id)
        if not existing:
            return None

        update_dict = data.model_dump(exclude_unset=True)
        if not update_dict:
            return existing

        now = datetime.now(timezone.utc).isoformat()
        columns: List[str] = []
        values: List[Any] = []

        for field, value in update_dict.items():
            if field == "is_available":
                columns.append("is_available = ?")
                values.append(1 if value else 0)
            else:
                columns.append(f"{field} = ?")
                values.append(value)

        columns.append("updated_at = ?")
        values.append(now)

        values.append(item_id)
        sql = f"UPDATE menu_items SET {', '.join(columns)} WHERE id = ?;"

        with get_db_connection(self.db_path) as conn:
            conn.execute(sql, tuple(values))

        return self.get_item(item_id)

    def delete_item(self, item_id: int) -> bool:
        """Delete an existing menu item. Returns True if deleted, False if item was not found."""
        existing = self.get_item(item_id)
        if not existing:
            return False

        with get_db_connection(self.db_path) as conn:
            conn.execute("DELETE FROM menu_items WHERE id = ?;", (item_id,))
        return True
