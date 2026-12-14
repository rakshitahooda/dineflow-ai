import sqlite3
from dataclasses import dataclass
from typing import Any, Mapping, Optional


@dataclass
class MenuItem:
    """Domain model representing a restaurant menu item."""

    id: int
    name: str
    description: Optional[str]
    category: str
    price_paise: int
    is_available: bool
    created_at: str
    updated_at: str

    @classmethod
    def from_row(cls, row: sqlite3.Row | Mapping[str, Any]) -> "MenuItem":
        """Instantiate domain model from SQLite Row or dictionary."""
        return cls(
            id=int(row["id"]),
            name=str(row["name"]),
            description=row["description"] if row["description"] is not None else None,
            category=str(row["category"]),
            price_paise=int(row["price_paise"]),
            is_available=bool(row["is_available"]),
            created_at=str(row["created_at"]),
            updated_at=str(row["updated_at"]),
        )
