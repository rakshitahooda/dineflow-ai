from typing import Optional
from pydantic import BaseModel, Field, field_validator


class MenuItemBase(BaseModel):
    """Base fields shared across menu item operations."""

    name: str = Field(..., min_length=1, max_length=120, description="Name of the dish or drink")
    description: Optional[str] = Field(None, max_length=500, description="Detailed description or ingredients")
    category: str = Field(..., min_length=1, max_length=60, description="Menu category (e.g. Starters, Main Course, Breads, Beverages, Desserts)")
    price_paise: int = Field(..., gt=0, description="Price in paise (e.g., 25000 = ₹250.00). Must be positive integer.")
    is_available: bool = Field(default=True, description="Availability status for ordering")

    @field_validator("name", "category")
    @classmethod
    def validate_non_empty_str(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Field cannot be empty or contain only whitespace.")
        return trimmed


class MenuItemCreate(MenuItemBase):
    """Schema for creating a new menu item."""

    pass


class MenuItemUpdate(BaseModel):
    """Schema for partially updating an existing menu item."""

    name: Optional[str] = Field(None, min_length=1, max_length=120)
    description: Optional[str] = Field(None, max_length=500)
    category: Optional[str] = Field(None, min_length=1, max_length=60)
    price_paise: Optional[int] = Field(None, gt=0, description="Price in paise, must be > 0")
    is_available: Optional[bool] = None

    @field_validator("name", "category")
    @classmethod
    def validate_non_empty_str_if_present(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            trimmed = v.strip()
            if not trimmed:
                raise ValueError("Field cannot be empty or contain only whitespace.")
            return trimmed
        return v


class MenuItemResponse(BaseModel):
    """Schema for returning a menu item."""

    id: int
    name: str
    description: Optional[str] = None
    category: str
    price_paise: int
    is_available: bool
    created_at: str
    updated_at: str

    model_config = {"from_attributes": True}
