from unittest.mock import patch
import pytest
from fastapi.testclient import TestClient

from app.db.database import get_db_connection
from app.services.ai_service import (
    AIAssistantService,
    AIAssistantTimeoutError,
    AIAssistantUnavailableError,
    OllamaClient,
)


def _setup_dishes(client: TestClient):
    """Seed test dishes and return their IDs."""
    r1 = client.post(
        "/api/menu",
        json={"name": "Paneer Tikka", "category": "Starters", "price_paise": 28000, "is_available": True},
    )
    r2 = client.post(
        "/api/menu",
        json={"name": "Garlic Naan", "category": "Breads", "price_paise": 8000, "is_available": True},
    )
    r3 = client.post(
        "/api/menu",
        json={"name": "Seasonal Fish", "category": "Main Course", "price_paise": 45000, "is_available": False},
    )
    return r1.json()["id"], r2.json()["id"], r3.json()["id"]


def test_successful_ollama_interpretation(client: TestClient):
    """Test standard natural language ordering with multiple items and special instructions."""
    tikka_id, naan_id, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 2, "special_instructions": "No onions"},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 1, "special_instructions": None},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "I've drafted 2 Paneer Tikka (No onions) and 1 Garlic Naan for you.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={
                "message": "I want two paneer tikka and one garlic naan. No onions on tikka.",
                "conversation_context": [],
            },
        )

    assert response.status_code == 200
    data = response.json()

    assert data["needs_clarification"] is False
    assert len(data["items"]) == 2
    assert "no onions" in data["reply"].lower()

    # Verify line items & Python billing calculations
    item1 = data["items"][0]
    assert item1["menu_item_id"] == tikka_id
    assert item1["name"] == "Paneer Tikka"
    assert item1["quantity"] == 2
    assert item1["unit_price_paise"] == 28000
    assert item1["line_total_paise"] == 56000
    assert item1["special_instructions"] == "No onions"

    item2 = data["items"][1]
    assert item2["menu_item_id"] == naan_id
    assert item2["name"] == "Garlic Naan"
    assert item2["quantity"] == 1
    assert item2["unit_price_paise"] == 8000
    assert item2["line_total_paise"] == 8000

    # Subtotal = 56000 + 8000 = 64000
    assert data["subtotal_paise"] == 64000
    # 5% GST = (64000 * 5 + 50) // 100 = 3200
    assert data["tax_paise"] == 3200
    assert data["total_paise"] == 67200


def test_special_instructions_captured(client: TestClient):
    """Test that custom prep instructions are accurately associated with items."""
    tikka_id, _, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1, "special_instructions": "Make it extra spicy and crispy"},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "Added Paneer Tikka (extra spicy and crispy).",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Paneer tikka, make it extra spicy and crispy please"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["items"][0]["special_instructions"] == "Make it extra spicy and crispy"


def test_unknown_menu_item_handling(client: TestClient):
    """Test that ordering items not on the menu sets needs_clarification and lists unrecognized items."""
    _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [],
        "unrecognized_items": ["Dragon Roll Sushi"],
        "needs_clarification": True,
        "clarification_prompt": "We do not serve sushi. Would you like a starter like Paneer Tikka?",
        "reply": "Sorry, Dragon Roll Sushi is not on our menu.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Can I get a Dragon Roll Sushi?"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["needs_clarification"] is True
    assert "Dragon Roll Sushi" in data["unrecognized_items"]
    assert len(data["items"]) == 0
    assert data["total_paise"] == 0


def test_unavailable_menu_item_handling(client: TestClient):
    """Test that items marked is_available=False in DB are excluded from draft and flagged."""
    _, _, unavailable_id = _setup_dishes(client)

    # Even if LLM recognizes the ID, Python must independently verify availability from DB!
    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": unavailable_id, "name": "Seasonal Fish", "quantity": 1},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "Added Seasonal Fish.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "I would like the Seasonal Fish"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["needs_clarification"] is True
    assert "Seasonal Fish" in data["unavailable_items"]
    assert len(data["items"]) == 0
    assert data["total_paise"] == 0


def test_fabricated_menu_id_rejected_by_python(client: TestClient):
    """Test that non-existent or fabricated menu IDs returned by the model are rejected."""
    _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": 999999, "name": "Phantom Dish", "quantity": 2},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "Added Phantom Dish.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Give me two phantom dishes"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["needs_clarification"] is True
    assert len(data["items"]) == 0
    assert any("Phantom Dish" in u for u in data["unrecognized_items"])


def test_malformed_model_json_fallback(client: TestClient):
    """Test graceful handling when the LLM returns invalid JSON or gibberish."""
    _setup_dishes(client)

    # Patch chat to return a dict that does not match schema or raise JSON decode error
    with patch.object(OllamaClient, "chat", side_effect=Exception("Broken JSON")):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Hello I want food"},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["needs_clarification"] is True
    assert len(data["items"]) == 0
    assert "trouble understanding" in data["reply"].lower()


def test_ollama_unavailable_returns_503(client: TestClient):
    """Test that connection failure to Ollama returns HTTP 503 with helpful detail."""
    with patch.object(
        OllamaClient,
        "chat",
        side_effect=AIAssistantUnavailableError("Ollama daemon unreachable at http://127.0.0.1:11434"),
    ):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Two paneer tikka"},
        )

    assert response.status_code == 503
    assert "unreachable" in response.json()["detail"].lower()


def test_ollama_timeout_returns_504(client: TestClient):
    """Test that timeout talking to Ollama returns HTTP 504."""
    with patch.object(
        OllamaClient,
        "chat",
        side_effect=AIAssistantTimeoutError("Ollama request timed out after 30.0 seconds."),
    ):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Two paneer tikka"},
        )

    assert response.status_code == 504
    assert "timed out" in response.json()["detail"].lower()


def test_conversation_context_handling(client: TestClient):
    """Test that multi-turn context preserves previously ordered items."""
    tikka_id, naan_id, _ = _setup_dishes(client)

    # Customer previously ordered Paneer Tikka, now adds Garlic Naan
    context = [
        {"role": "user", "content": "I want two paneer tikka"},
        {"role": "assistant", "content": "I've drafted 2 Paneer Tikka. Anything else?"},
    ]

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 2},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 1},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "Added 1 Garlic Naan to your 2 Paneer Tikka.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json) as mock_chat:
        response = client.post(
            "/api/assistant/interpret",
            json={
                "message": "Add one garlic naan",
                "conversation_context": context,
            },
        )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 2
    names = [it["name"] for it in data["items"]]
    assert "Paneer Tikka" in names
    assert "Garlic Naan" in names

    # Verify conversation history was sent in the messages list to Ollama
    call_args = mock_chat.call_args[0][0]
    # Expect system, user turn 1, assistant turn 1, user turn 2
    assert len(call_args) == 4
    assert call_args[1]["content"] == "I want two paneer tikka"
    assert call_args[2]["content"] == "I've drafted 2 Paneer Tikka. Anything else?"
    assert call_args[3]["content"] == "Add one garlic naan"


def test_interpretation_endpoint_creates_no_database_order(client: TestClient, test_db_path: str):
    """Verify that calling the interpretation endpoint never creates order records in SQLite."""
    tikka_id, _, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [{"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 2}],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "Drafted 2 Paneer Tikka.",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Two paneer tikka"},
        )

    assert response.status_code == 200

    # Query database directly to confirm orders and order_items tables are empty
    with get_db_connection(test_db_path) as conn:
        order_count = conn.execute("SELECT COUNT(*) AS c FROM orders;").fetchone()["c"]
        item_count = conn.execute("SELECT COUNT(*) AS c FROM order_items;").fetchone()["c"]

        assert order_count == 0, "Interpretation endpoint must not create order records"
        assert item_count == 0, "Interpretation endpoint must not create order items"


# --- Phase 4.1 Regression & Reliability Tests ---

def test_regression_live_failure_exact_request(client: TestClient):
    """
    Regression test for the exact live failure:
    'I want two butter chicken and three garlic naan. Make the naan extra crispy.'
    Must extract Butter Chicken (qty 2, instructions None) and Garlic Naan (qty 3, instructions 'extra crispy').
    """
    r_butter = client.post("/api/menu", json={"name": "Butter Chicken", "category": "Main Course", "price_paise": 38000})
    r_naan = client.post("/api/menu", json={"name": "Garlic Naan", "category": "Breads", "price_paise": 8000})
    butter_id = r_butter.json()["id"]
    naan_id = r_naan.json()["id"]

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": butter_id, "name": "Butter Chicken", "quantity": 2, "special_instructions": None},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 3, "special_instructions": "extra crispy"},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
        "reply": "I have drafted 2 Butter Chicken and 3 Garlic Naan (extra crispy).",
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "I want two butter chicken and three garlic naan. Make the naan extra crispy."},
        )

    assert response.status_code == 200
    data = response.json()
    items_by_name = {it["name"]: it for it in data["items"]}

    assert items_by_name["Butter Chicken"]["quantity"] == 2
    assert items_by_name["Butter Chicken"]["special_instructions"] is None

    assert items_by_name["Garlic Naan"]["quantity"] == 3
    assert items_by_name["Garlic Naan"]["special_instructions"] == "extra crispy"

    # Subtotal: (38000 * 2) + (8000 * 3) = 76000 + 24000 = 100000 paise (₹1000.00)
    assert data["subtotal_paise"] == 100000
    assert data["tax_paise"] == 5000
    assert data["total_paise"] == 105000


def test_regression_two_items_with_different_quantities(client: TestClient):
    """Test extracting multiple items with different quantities (e.g., 1 and 4)."""
    tikka_id, naan_id, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1, "special_instructions": None},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 4, "special_instructions": None},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Give me one paneer tikka and four garlic naan."},
        )

    assert response.status_code == 200
    data = response.json()
    items_by_name = {it["name"]: it for it in data["items"]}
    assert items_by_name["Paneer Tikka"]["quantity"] == 1
    assert items_by_name["Garlic Naan"]["quantity"] == 4


def test_regression_item_specific_special_instructions_sanitization(client: TestClient):
    """
    Test Python validation defense: if the LLM erroneously leaks 'extra crispy' onto Butter Chicken,
    Python's _sanitize_instruction_scope detects that 'naan' belongs to Garlic Naan and removes it from Butter Chicken.
    """
    r_butter = client.post("/api/menu", json={"name": "Butter Chicken", "category": "Main Course", "price_paise": 38000})
    r_naan = client.post("/api/menu", json={"name": "Garlic Naan", "category": "Breads", "price_paise": 8000})
    butter_id = r_butter.json()["id"]
    naan_id = r_naan.json()["id"]

    # Simulated buggy LLM output where 'naan extra crispy' is attached to both items
    leaky_llm_json = {
        "recognized_items": [
            {"menu_item_id": butter_id, "name": "Butter Chicken", "quantity": 2, "special_instructions": "naan extra crispy"},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 3, "special_instructions": "naan extra crispy"},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
        "clarification_prompt": None,
    }

    with patch.object(OllamaClient, "chat", return_value=leaky_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "I want two butter chicken and three garlic naan. Make the naan extra crispy."},
        )

    assert response.status_code == 200
    data = response.json()
    items_by_name = {it["name"]: it for it in data["items"]}

    # Python sanitized Butter Chicken instructions to None
    assert items_by_name["Butter Chicken"]["special_instructions"] is None
    # Garlic Naan retained instruction
    assert items_by_name["Garlic Naan"]["special_instructions"] is not None


def test_regression_one_item_with_no_special_instructions(client: TestClient):
    """Test that an order where only 1 item has instructions leaves other items' instructions as null."""
    tikka_id, naan_id, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1, "special_instructions": "mild spice"},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 2, "special_instructions": None},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "One mild spice paneer tikka and two garlic naan."},
        )

    assert response.status_code == 200
    items_by_name = {it["name"]: it for it in response.json()["items"]}
    assert items_by_name["Paneer Tikka"]["special_instructions"] == "mild spice"
    assert items_by_name["Garlic Naan"]["special_instructions"] is None


def test_regression_instructions_applying_to_multiple_items(client: TestClient):
    """Test that instructions with global scope ('both', 'all') correctly apply to all items."""
    tikka_id, naan_id, _ = _setup_dishes(client)

    mock_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1, "special_instructions": "extra spicy"},
            {"menu_item_id": naan_id, "name": "Garlic Naan", "quantity": 4, "special_instructions": "extra spicy"},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
    }

    with patch.object(OllamaClient, "chat", return_value=mock_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "Give me one paneer tikka and four garlic naan. Make both extra spicy."},
        )

    assert response.status_code == 200
    items_by_name = {it["name"]: it for it in response.json()["items"]}
    assert items_by_name["Paneer Tikka"]["special_instructions"] == "extra spicy"
    assert items_by_name["Garlic Naan"]["special_instructions"] == "extra spicy"


def test_regression_missing_quantity_extraction_corrected(client: TestClient):
    """
    Test Python validation defense: if customer says 'two butter chicken' but the LLM
    erroneously defaulted quantity to 1, Python's cross-check detects the word number and corrects it to 2.
    """
    r_butter = client.post("/api/menu", json={"name": "Butter Chicken", "category": "Main Course", "price_paise": 38000})
    butter_id = r_butter.json()["id"]

    # Simulated buggy LLM output where quantity defaulted to 1 despite customer saying 'two'
    buggy_llm_json = {
        "recognized_items": [
            {"menu_item_id": butter_id, "name": "Butter Chicken", "quantity": 1},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
    }

    with patch.object(OllamaClient, "chat", return_value=buggy_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "I want two butter chicken please."},
        )

    assert response.status_code == 200
    item = response.json()["items"][0]
    # Python corrected quantity from 1 to 2
    assert item["quantity"] == 2
    assert item["line_total_paise"] == 76000


def test_regression_omitted_item_in_model_triggers_clarification(client: TestClient):
    """
    Test Python validation defense: if customer requests two catalog items, but the model
    omits one, Python detects the presence of the second catalog dish in text and asks for clarification.
    """
    tikka_id, _, _ = _setup_dishes(client)

    # Model returned only Paneer Tikka, completely dropping Garlic Naan
    partial_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
    }

    with patch.object(OllamaClient, "chat", return_value=partial_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "I want one paneer tikka and garlic naan."},
        )

    assert response.status_code == 200
    data = response.json()
    assert data["needs_clarification"] is True
    assert "Garlic Naan" in data["clarification_prompt"]


def test_regression_duplicate_menu_item_matches_consolidated(client: TestClient):
    """Test that multiple recognized entries for the same item are consolidated into a single entry with summed quantity."""
    tikka_id, _, _ = _setup_dishes(client)

    duplicate_llm_json = {
        "recognized_items": [
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 1, "special_instructions": "spicy"},
            {"menu_item_id": tikka_id, "name": "Paneer Tikka", "quantity": 2, "special_instructions": None},
        ],
        "unrecognized_items": [],
        "needs_clarification": False,
    }

    with patch.object(OllamaClient, "chat", return_value=duplicate_llm_json):
        response = client.post(
            "/api/assistant/interpret",
            json={"message": "One spicy paneer tikka and two more paneer tikka."},
        )

    assert response.status_code == 200
    data = response.json()
    assert len(data["items"]) == 1
    assert data["items"][0]["quantity"] == 3
    assert data["items"][0]["line_total_paise"] == 84000  # 28000 * 3

