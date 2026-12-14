from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field, field_validator

Quantity = Annotated[Decimal, Field(ge=0, le=999999999, max_digits=12, decimal_places=3)]
Unit = Literal['kg', 'g', 'L', 'ml', 'pcs']

class ItemCreate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    name: str = Field(min_length=1, max_length=100)
    unit: Unit
    quantity: Quantity = Decimal('0')
    reorder_level: Quantity = Decimal('0')

    @field_validator('name')
    @classmethod
    def clean_name(cls, value: str) -> str:
        value = ' '.join(value.split())
        if not value:
            raise ValueError('Enter an item name.')
        return value

class ItemUpdate(BaseModel):
    model_config = ConfigDict(extra='forbid')
    reorder_level: Quantity
    expected_version: int = Field(ge=1)

class StockAdjustment(BaseModel):
    model_config = ConfigDict(extra='forbid')
    kind: Literal['receive', 'use', 'waste', 'count']
    quantity: Quantity
    reason: str = Field(min_length=1, max_length=300)
    expected_version: int = Field(ge=1)
    request_id: UUID

    @field_validator('reason')
    @classmethod
    def clean_reason(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError('A reason is required for the stock log.')
        return value

class ItemResponse(BaseModel):
    id: int
    name: str
    unit: Unit
    quantity: Decimal
    reorder_level: Decimal
    status: Literal['healthy', 'low', 'out']
    version: int
    created_at: str
    updated_at: str

class MovementResponse(BaseModel):
    id: int
    item_id: int
    kind: str
    delta: Decimal
    balance: Decimal
    reason: str
    created_at: str
