from typing import List, Optional
from pydantic import BaseModel, Field, field_validator

from app.models.order import OrderStatus


class OrderItemCreate(BaseModel):
    """Schema for requesting a menu item within an order creation payload."""

    menu_item_id: int = Field(..., gt=0, description="ID of the menu item to order")
    quantity: int = Field(..., gt=0, description="Positive integer quantity")
    special_instructions: Optional[str] = Field(None, max_length=255, description="Optional special cooking or allergy notes")


class OrderCreate(BaseModel):
    """Schema for placing a new restaurant order."""

    table_number: Optional[str] = Field(None, max_length=20, description="Table identifier (e.g. 'T-4', 'Bar-1')")
    customer_name: Optional[str] = Field(None, max_length=100, description="Customer or guest name")
    items: List[OrderItemCreate] = Field(..., min_length=1, description="List of items and quantities")

    @field_validator("items")
    @classmethod
    def validate_items(cls, items: List[OrderItemCreate]) -> List[OrderItemCreate]:
        if not items:
            raise ValueError("Order must contain at least one item.")
        seen_ids = set()
        for item in items:
            if item.menu_item_id in seen_ids:
                raise ValueError(
                    f"Duplicate menu item ID {item.menu_item_id} found in order. Please consolidate quantities."
                )
            seen_ids.add(item.menu_item_id)
        return items

    @field_validator("table_number", "customer_name")
    @classmethod
    def clean_optional_strings(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            s = v.strip()
            return s if s else None
        return None


class OrderStatusUpdate(BaseModel):
    """Schema for transitioning an order's status."""

    status: OrderStatus = Field(..., description="Target status for the order")


class OrderItemResponse(BaseModel):
    """Schema representing an order line item in responses."""

    id: int
    order_id: int
    menu_item_id: Optional[int]
    item_name_snapshot: str
    unit_price_paise: int
    quantity: int
    line_total_paise: int
    special_instructions: Optional[str] = None

    model_config = {"from_attributes": True}


class OrderResponse(BaseModel):
    """Schema representing an entire order and its line items."""

    id: int
    order_number: str
    table_number: Optional[str] = None
    customer_name: Optional[str] = None
    status: OrderStatus
    subtotal_paise: int
    tax_paise: int
    total_paise: int
    created_at: str
    updated_at: str
    items: List[OrderItemResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}
