import io
from xml.sax.saxutils import escape
from datetime import datetime
from typing import List, Optional

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from app.models.order import Order, OrderItem


def format_paise_to_inr(paise: int) -> str:
    """Format integer paise into Indian Rupee string (e.g. 28000 -> Rs. 280.00)."""
    rupees = paise / 100.0
    return f"Rs. {rupees:,.2f}"


def format_order_datetime(iso_timestamp: str) -> str:
    """Format ISO timestamp into human-readable date and time."""
    try:
        # Handles timestamps with and without Z/offset
        clean_ts = iso_timestamp.replace("Z", "+00:00")
        dt = datetime.fromisoformat(clean_ts)
        return dt.strftime("%d %b %Y, %I:%M %p UTC")
    except Exception:
        return iso_timestamp


class InvoiceService:
    """Service generating authoritative PDF invoices from persisted restaurant orders."""

    @staticmethod
    def generate_invoice_pdf(order: Order) -> bytes:
        """
        Generate a downloadable PDF invoice for an existing order.
        Strictly uses persisted order snapshots and authoritative amounts.
        Does not query current menu prices or recompute historical billing.
        """
        buffer = io.BytesIO()
        doc = SimpleDocTemplate(
            buffer,
            pagesize=letter,
            leftMargin=36,
            rightMargin=36,
            topMargin=36,
            bottomMargin=36,
        )

        styles = getSampleStyleSheet()

        # Custom typography styles
        brand_plum = colors.HexColor("#241A32")
        brand_plum_light = colors.HexColor("#3D2D54")
        brand_gold = colors.HexColor("#C5A059")
        brand_cream = colors.HexColor("#FAF8F5")
        text_dark = colors.HexColor("#1E1E1E")
        text_muted = colors.HexColor("#555555")
        border_color = colors.HexColor("#E0D8CE")

        style_restaurant_name = ParagraphStyle(
            "RestaurantName",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=18,
            leading=22,
            textColor=brand_plum,
        )

        style_subtitle = ParagraphStyle(
            "RestaurantSubtitle",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=text_muted,
        )

        style_invoice_heading = ParagraphStyle(
            "InvoiceHeading",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=13,
            leading=16,
            alignment=2,  # Right-aligned
            textColor=brand_plum,
        )

        style_order_number = ParagraphStyle(
            "OrderNumberBadge",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9.5,
            leading=12,
            alignment=2,  # Right-aligned
            textColor=brand_gold,
        )

        style_meta_label = ParagraphStyle(
            "MetaLabel",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8,
            leading=10,
            textColor=text_muted,
        )

        style_meta_value = ParagraphStyle(
            "MetaValue",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=text_dark,
        )

        style_th = ParagraphStyle(
            "TableHeader",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=8.5,
            leading=11,
            textColor=colors.white,
        )

        style_td = ParagraphStyle(
            "TableCell",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            textColor=text_dark,
        )

        style_td_instruction = ParagraphStyle(
            "TableInstruction",
            parent=styles["Normal"],
            fontName="Helvetica-Oblique",
            fontSize=7.5,
            leading=9.5,
            textColor=brand_plum_light,
        )

        style_td_right = ParagraphStyle(
            "TableCellRight",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8.5,
            leading=11,
            alignment=2,
            textColor=text_dark,
        )

        style_total_label = ParagraphStyle(
            "TotalLabel",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=9,
            leading=12,
            alignment=2,
            textColor=brand_plum,
        )

        style_total_value = ParagraphStyle(
            "TotalValue",
            parent=styles["Normal"],
            fontName="Helvetica-Bold",
            fontSize=10.5,
            leading=13,
            alignment=2,
            textColor=brand_plum,
        )

        style_footer = ParagraphStyle(
            "InvoiceFooter",
            parent=styles["Normal"],
            fontName="Helvetica",
            fontSize=8,
            leading=10.5,
            alignment=1,  # Centered
            textColor=text_muted,
        )

        elements = []

        # 1. Header: Brand and Invoice Title
        header_table_data = [
            [
                Paragraph("<b>DINEFLOW RESTAURANT</b>", style_restaurant_name),
                Paragraph("<b>TAX INVOICE / RECEIPT</b>", style_invoice_heading),
            ],
            [
                Paragraph("Authentic Indian Kitchen • Deterministic Billing Engine", style_subtitle),
                Paragraph(f"Order #{escape(order.order_number)}", style_order_number),
            ],
        ]
        header_table = Table(header_table_data, colWidths=[320, 220])
        header_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 2),
                    ("TOPPADDING", (0, 0), (-1, -1), 0),
                    ("LEFTPADDING", (0, 0), (-1, -1), 0),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 0),
                ]
            )
        )
        elements.append(header_table)
        elements.append(Spacer(1, 10))

        # Thin brand gold line
        elements.append(HRFlowable(width="100%", thickness=1.5, color=brand_gold, spaceAfter=10))

        # 2. Order Metadata Box
        table_ident = order.table_number.strip() if order.table_number and order.table_number.strip() else "Takeout / Direct"
        customer_ident = order.customer_name.strip() if order.customer_name and order.customer_name.strip() else "Guest / Walk-in"
        created_time_str = format_order_datetime(order.created_at)
        status_value = order.status.value if hasattr(order.status, "value") else str(order.status)

        meta_data = [
            [
                Paragraph("DATE & TIME", style_meta_label),
                Paragraph("TABLE NUMBER", style_meta_label),
                Paragraph("CUSTOMER NAME", style_meta_label),
                Paragraph("ORDER STATUS", style_meta_label),
            ],
            [
                Paragraph(escape(created_time_str), style_meta_value),
                Paragraph(escape(table_ident), style_meta_value),
                Paragraph(escape(customer_ident), style_meta_value),
                Paragraph(f"<b>{escape(status_value)}</b>", style_meta_value),
            ],
        ]
        meta_table = Table(meta_data, colWidths=[150, 120, 150, 120])
        meta_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, -1), brand_cream),
                    ("BOX", (0, 0), (-1, -1), 0.5, border_color),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, border_color),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(meta_table)
        elements.append(Spacer(1, 14))

        # 3. Itemized Snapshot Table
        items_header = [
            Paragraph("Item Description", style_th),
            Paragraph("Qty", style_th),
            Paragraph("Unit Price", style_th),
            Paragraph("Line Total", style_th),
        ]
        items_rows = [items_header]

        for item in order.items:
            # Item Name and optional special cooking notes
            desc_elements = [f"<b>{escape(item.item_name_snapshot)}</b>"]
            if item.special_instructions and item.special_instructions.strip():
                desc_elements.append(f"<font color='#555555'><i>Note: {escape(item.special_instructions.strip())}</i></font>")
            desc_para = Paragraph("<br/>".join(desc_elements), style_td)

            qty_para = Paragraph(str(item.quantity), style_td)
            unit_price_para = Paragraph(format_paise_to_inr(item.unit_price_paise), style_td_right)
            line_total_para = Paragraph(f"<b>{format_paise_to_inr(item.line_total_paise)}</b>", style_td_right)

            items_rows.append([desc_para, qty_para, unit_price_para, line_total_para])

        items_table = Table(items_rows, colWidths=[310, 45, 95, 90])
        items_table.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), brand_plum),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOX", (0, 0), (-1, -1), 0.5, border_color),
                    ("INNERGRID", (0, 0), (-1, -1), 0.5, border_color),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                    ("LEFTPADDING", (0, 0), (-1, -1), 8),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                ]
            )
        )
        elements.append(items_table)
        elements.append(Spacer(1, 10))

        # 4. Authoritative Financial Breakdown Box
        # Strictly use order.subtotal_paise, order.tax_paise, order.total_paise
        totals_data = [
            [
                "",
                Paragraph("Items Subtotal:", style_total_label),
                Paragraph(format_paise_to_inr(order.subtotal_paise), style_td_right),
            ],
            [
                "",
                Paragraph("Verified GST (5%):", style_total_label),
                Paragraph(format_paise_to_inr(order.tax_paise), style_td_right),
            ],
            [
                "",
                Paragraph("<b>FINAL TOTAL BILL:</b>", style_total_label),
                Paragraph(f"<b>{format_paise_to_inr(order.total_paise)}</b>", style_total_value),
            ],
        ]
        totals_table = Table(totals_data, colWidths=[280, 160, 100])
        totals_table.setStyle(
            TableStyle(
                [
                    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                    ("TOPPADDING", (0, 0), (-1, -1), 3),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
                    ("LEFTPADDING", (0, 0), (-1, -1), 4),
                    ("RIGHTPADDING", (0, 0), (-1, -1), 8),
                    ("LINEABOVE", (1, 2), (2, 2), 1, brand_plum),
                ]
            )
        )
        elements.append(totals_table)
        elements.append(Spacer(1, 25))

        # 5. Footer & Authenticity Notice
        elements.append(HRFlowable(width="100%", thickness=0.5, color=border_color, spaceAfter=8))
        elements.append(
            Paragraph(
                "Thank you for dining with DineFlow Restaurant!<br/>"
                "All items, rates, and taxes are snapshot-verified by DineFlow deterministic billing engine.",
                style_footer,
            )
        )

        doc.build(elements)
        buffer.seek(0)
        return buffer.getvalue()
