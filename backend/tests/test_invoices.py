import io
import pytest
from fastapi.testclient import TestClient
import pypdf

from app.models.order import OrderStatus


def _setup_test_order(client: TestClient) -> dict:
    """Helper to seed menu items and place a test order."""
    r1 = client.post(
        "/api/menu",
        json={"name": "Paneer Tikka", "category": "Starters", "price_paise": 28000, "is_available": True},
    )
    r2 = client.post(
        "/api/menu",
        json={"name": "Garlic Naan", "category": "Breads", "price_paise": 8000, "is_available": True},
    )
    tikka_id = r1.json()["id"]
    naan_id = r2.json()["id"]

    order_payload = {
        "table_number": "Table 4",
        "customer_name": "Rohan Gupta",
        "items": [
            {"menu_item_id": tikka_id, "quantity": 2, "special_instructions": "Less spicy"},
            {"menu_item_id": naan_id, "quantity": 3, "special_instructions": "Extra butter"},
        ],
    }
    res = client.post("/api/orders", json=order_payload)
    assert res.status_code == 201
    return res.json()


def test_invoice_download_success(client: TestClient):
    """Test generating and downloading invoice PDF for an existing order."""
    created_order = _setup_test_order(client)
    order_id = created_order["id"]
    order_number = created_order["order_number"]

    response = client.get(f"/api/orders/{order_id}/invoice")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/pdf"
    assert f'filename="invoice-{order_number}.pdf"' in response.headers["content-disposition"]
    assert response.headers["content-disposition"].startswith("attachment;")

    pdf_bytes = response.content
    assert pdf_bytes.startswith(b"%PDF-")
    assert len(pdf_bytes) > 1000

    # Extract and verify PDF contents with pypdf
    reader = pypdf.PdfReader(io.BytesIO(pdf_bytes))
    assert len(reader.pages) >= 1
    extracted_text = reader.pages[0].extract_text()

    # Verify header & metadata
    assert "DINEFLOW RESTAURANT" in extracted_text
    assert "TAX INVOICE / RECEIPT" in extracted_text
    assert order_number in extracted_text
    assert "Table 4" in extracted_text
    assert "Rohan Gupta" in extracted_text
    assert "Pending" in extracted_text

    # Verify line items snapshots & instructions
    assert "Paneer Tikka" in extracted_text
    assert "Less spicy" in extracted_text
    assert "Garlic Naan" in extracted_text
    assert "Extra butter" in extracted_text

    # Verify monetary values in rupees (28000 -> 280.00, 56000 -> 560.00, 8000 -> 80.00, 24000 -> 240.00)
    assert "Rs. 280.00" in extracted_text
    assert "Rs. 560.00" in extracted_text
    assert "Rs. 80.00" in extracted_text
    assert "Rs. 240.00" in extracted_text

    # Verify authoritative subtotal, 5% tax, and total
    # Subtotal = 56000 + 24000 = 80000 -> Rs. 800.00
    # Tax = 4000 -> Rs. 40.00
    # Total = 84000 -> Rs. 840.00
    assert "Rs. 800.00" in extracted_text
    assert "Rs. 40.00" in extracted_text
    assert "Rs. 840.00" in extracted_text


def test_invoice_download_missing_order_returns_404(client: TestClient):
    """Test that requesting an invoice for a non-existent order returns HTTP 404."""
    response = client.get("/api/orders/99999/invoice")
    assert response.status_code == 404
    data = response.json()
    assert "Order with ID 99999 not found" in data["detail"]


def test_invoice_uses_persisted_snapshot_not_modified_menu_price(client: TestClient):
    """
    Test that the invoice strictly preserves the historical order snapshot
    even if the menu item price subsequently changes in the database.
    """
    r1 = client.post(
        "/api/menu",
        json={"name": "Special Biryani", "category": "Main Course", "price_paise": 35000, "is_available": True},
    )
    dish_id = r1.json()["id"]

    order_res = client.post(
        "/api/orders",
        json={"table_number": "T-1", "items": [{"menu_item_id": dish_id, "quantity": 1}]},
    )
    order_id = order_res.json()["id"]

    # Now update the menu item price from 35000 to 99000 paise
    patch_res = client.patch(f"/api/menu/{dish_id}", json={"price_paise": 99000})
    assert patch_res.status_code == 200

    # Retrieve the invoice
    invoice_res = client.get(f"/api/orders/{order_id}/invoice")
    assert invoice_res.status_code == 200

    reader = pypdf.PdfReader(io.BytesIO(invoice_res.content))
    extracted = reader.pages[0].extract_text()

    # Must preserve historical snapshot Rs. 350.00, NOT the new Rs. 990.00
    assert "Rs. 350.00" in extracted
    assert "Rs. 990.00" not in extracted


def test_invoice_handles_optional_fields_safely(client: TestClient):
    """Test invoice generation when table_number and customer_name are null."""
    r = client.post(
        "/api/menu",
        json={"name": "Masala Chai", "category": "Beverages", "price_paise": 6000, "is_available": True},
    )
    dish_id = r.json()["id"]

    order_res = client.post(
        "/api/orders",
        json={"table_number": None, "customer_name": None, "items": [{"menu_item_id": dish_id, "quantity": 2}]},
    )
    order_id = order_res.json()["id"]

    invoice_res = client.get(f"/api/orders/{order_id}/invoice")
    assert invoice_res.status_code == 200

    reader = pypdf.PdfReader(io.BytesIO(invoice_res.content))
    extracted = reader.pages[0].extract_text()

    # Fallback placeholders must be present
    assert "Takeout / Direct" in extracted
    assert "Guest / Walk-in" in extracted
    assert "Masala Chai" in extracted
    assert "Rs. 120.00" in extracted
