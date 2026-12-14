from dataclasses import dataclass
from typing import List, Optional


@dataclass(frozen=True)
class CalculatedLineItem:
    """Calculated financial metrics for a single order line item."""

    menu_item_id: int
    item_name_snapshot: str
    unit_price_paise: int
    quantity: int
    line_total_paise: int
    special_instructions: Optional[str] = None


@dataclass(frozen=True)
class BillBreakdown:
    """Deterministic financial breakdown for an entire order."""

    subtotal_paise: int
    gst_rate_percent: int
    tax_paise: int
    total_paise: int
    line_items: List[CalculatedLineItem]


class BillingEngine:
    """Deterministic billing engine operating strictly on integer paise without floating-point math."""

    def __init__(self, gst_rate_percent: int = 5):
        if gst_rate_percent < 0:
            raise ValueError("GST rate percentage cannot be negative.")
        if gst_rate_percent > 100:
            raise ValueError("GST rate percentage cannot exceed 100%.")
        self.gst_rate_percent = gst_rate_percent

    @staticmethod
    def calculate_line_total(unit_price_paise: int, quantity: int) -> int:
        """Calculate line total: unit_price_paise * quantity."""
        if unit_price_paise < 0:
            raise ValueError("Unit price in paise cannot be negative.")
        if quantity <= 0:
            raise ValueError("Quantity must be a positive integer greater than zero.")
        return unit_price_paise * quantity

    def calculate_tax(self, subtotal_paise: int) -> int:
        """
        Calculate tax in paise using deterministic integer-safe half-up rounding.
        Formula: (subtotal_paise * gst_rate_percent + 50) // 100
        """
        if subtotal_paise < 0:
            raise ValueError("Subtotal in paise cannot be negative.")
        if subtotal_paise == 0 or self.gst_rate_percent == 0:
            return 0
        return (subtotal_paise * self.gst_rate_percent + 50) // 100

    def compute_bill(self, items: List[CalculatedLineItem]) -> BillBreakdown:
        """Compute complete bill breakdown from calculated line items."""
        subtotal_paise = sum(item.line_total_paise for item in items)
        tax_paise = self.calculate_tax(subtotal_paise)
        total_paise = subtotal_paise + tax_paise

        return BillBreakdown(
            subtotal_paise=subtotal_paise,
            gst_rate_percent=self.gst_rate_percent,
            tax_paise=tax_paise,
            total_paise=total_paise,
            line_items=items,
        )
