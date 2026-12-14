import json
import logging
import re
from typing import Any, Dict, List, Optional, Set
import httpx

from app.core.config import settings
from app.models.menu import MenuItem
from app.schemas.assistant import (
    ChatMessage,
    DraftItem,
    InterpretRequest,
    LLMInterpretationOutput,
    OrderDraftResponse,
)
from app.services.billing import BillingEngine, CalculatedLineItem
from app.services.menu_service import MenuService

logger = logging.getLogger(__name__)

NUMBER_WORDS = {
    "one": 1,
    "two": 2,
    "three": 3,
    "four": 4,
    "five": 5,
    "six": 6,
    "seven": 7,
    "eight": 8,
    "nine": 9,
    "ten": 10,
}


class AIAssistantError(Exception):
    """Base exception for AI assistant operations."""
    pass


class AIAssistantUnavailableError(AIAssistantError):
    """Raised when the Ollama daemon is unreachable."""
    pass


class AIAssistantTimeoutError(AIAssistantError):
    """Raised when an Ollama request times out."""
    pass


class AIAssistantMalformedResponseError(AIAssistantError):
    """Raised when Ollama returns non-JSON or invalid response schema."""
    pass


class OllamaClient:
    """HTTP client interacting with local Ollama daemon."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        model: Optional[str] = None,
        timeout_seconds: Optional[float] = None,
        http_client: Optional[httpx.Client] = None,
    ):
        self.base_url = (base_url or settings.ollama_base_url).rstrip("/")
        self.model = model or settings.ollama_model
        self.timeout_seconds = timeout_seconds or settings.ollama_timeout_seconds
        self._http_client = http_client

    def chat(self, messages: List[Dict[str, str]], stream: bool = False, format: str = "json") -> Dict[str, Any]:
        """Send chat messages to Ollama and return JSON decoded response content."""
        url = f"{self.base_url}/api/chat"
        payload = {
            "model": self.model,
            "messages": messages,
            "stream": stream,
            "format": format,
            "options": {
                "temperature": 0.1,  # Low temperature for deterministic classification
            },
        }

        timeout = httpx.Timeout(
            connect=5.0,
            read=self.timeout_seconds,
            write=5.0,
            pool=5.0,
        )

        try:
            if self._http_client:
                resp = self._http_client.post(url, json=payload, timeout=timeout)
            else:
                with httpx.Client(timeout=timeout) as client:
                    resp = client.post(url, json=payload)

            if resp.status_code != 200:
                raise AIAssistantError(
                    f"Ollama returned HTTP {resp.status_code}: {resp.text}"
                )

            data = resp.json()
            raw_content = data.get("message", {}).get("content", "")

            try:
                parsed_json = json.loads(raw_content)
                return parsed_json
            except (json.JSONDecodeError, TypeError) as e:
                raise AIAssistantMalformedResponseError(
                    f"Failed to parse model JSON: {raw_content}"
                ) from e

        except (httpx.ConnectError, httpx.ConnectTimeout) as e:
            logger.warning("Ollama connection failed: %s", e)
            raise AIAssistantUnavailableError(
                f"Ollama daemon unreachable at {self.base_url}. Please ensure Ollama is running."
            ) from e
        except (httpx.ReadTimeout, httpx.TimeoutException) as e:
            logger.warning("Ollama request timed out after %s seconds", self.timeout_seconds)
            raise AIAssistantTimeoutError(
                f"Ollama request timed out after {self.timeout_seconds} seconds."
            ) from e


class AIAssistantService:
    """Service interpreting natural-language ordering requests and returning validated order drafts."""

    def __init__(
        self,
        menu_service: Optional[MenuService] = None,
        billing_engine: Optional[BillingEngine] = None,
        ollama_client: Optional[OllamaClient] = None,
    ):
        self.menu_service = menu_service or MenuService()
        self.billing_engine = billing_engine or BillingEngine(gst_rate_percent=settings.gst_rate_percent)
        self.ollama_client = ollama_client or OllamaClient()

    @staticmethod
    def build_system_prompt(menu_items: List[MenuItem]) -> str:
        """Construct system instructions embedding current database menu catalog and few-shot examples."""
        menu_lines = []
        for item in menu_items:
            status_str = "Available" if item.is_available else "UNAVAILABLE"
            menu_lines.append(
                f"- ID: {item.id} | Name: {item.name} | Category: {item.category} | Status: {status_str}"
            )
        catalog_text = "\n".join(menu_lines)

        return (
            "You are the intelligent ordering receptionist for DineFlow Restaurant.\n"
            "Your objective is to interpret customer ordering requests into structured order items.\n\n"
            "OFFICIAL RESTAURANT MENU CATALOG:\n"
            f"{catalog_text}\n\n"
            "STRICT EXTRACTION RULES:\n"
            "1. Match dishes only to menu items in the official catalog above.\n"
            "2. Extract quantities for EVERY dish mentioned. Spelled-out number words ('one', 'two', 'three', 'four', etc.) MUST be converted to integer numbers (1, 2, 3, 4, etc.). NEVER default to 1 if a quantity was specified.\n"
            "3. If no quantity is specified for an item, default quantity to 1.\n"
            "4. Scope of special instructions:\n"
            "   - Attach 'special_instructions' ONLY to the specific item named in the instruction (e.g., 'Make the naan extra crispy' applies ONLY to Garlic Naan; Butter Chicken special_instructions MUST be null).\n"
            "   - NEVER copy or leak instructions to other items.\n"
            "   - If the instruction says 'both' or 'all', apply to all relevant items.\n"
            "   - If an item has no special instructions, set 'special_instructions': null.\n"
            "5. If an item is NOT in the catalog, add its name to 'unrecognized_items'.\n"
            "6. Output ONLY valid JSON matching the format below.\n\n"
            "EXAMPLE 1:\n"
            'Customer: "I want two butter chicken and three garlic naan. Make the naan extra crispy."\n'
            "JSON:\n"
            "{\n"
            '  "recognized_items": [\n'
            '    {"menu_item_id": 4, "name": "Butter Chicken", "quantity": 2, "special_instructions": null},\n'
            '    {"menu_item_id": 7, "name": "Garlic Naan", "quantity": 3, "special_instructions": "extra crispy"}\n'
            '  ],\n'
            '  "unrecognized_items": [],\n'
            '  "needs_clarification": false,\n'
            '  "clarification_prompt": null,\n'
            '  "reply": "I have drafted 2 Butter Chicken and 3 Garlic Naan (extra crispy)."\n'
            "}\n\n"
            "EXAMPLE 2:\n"
            'Customer: "Give me one paneer tikka and four garlic naan. Make both extra spicy."\n'
            "JSON:\n"
            "{\n"
            '  "recognized_items": [\n'
            '    {"menu_item_id": 1, "name": "Paneer Tikka", "quantity": 1, "special_instructions": "extra spicy"},\n'
            '    {"menu_item_id": 7, "name": "Garlic Naan", "quantity": 4, "special_instructions": "extra spicy"}\n'
            '  ],\n'
            '  "unrecognized_items": [],\n'
            '  "needs_clarification": false,\n'
            '  "clarification_prompt": null,\n'
            '  "reply": "I have drafted 1 Paneer Tikka (extra spicy) and 4 Garlic Naan (extra spicy)."\n'
            "}\n\n"
            "EXAMPLE 3:\n"
            'Customer: "I want paneer tikka and garlic naan."\n'
            "JSON:\n"
            "{\n"
            '  "recognized_items": [\n'
            '    {"menu_item_id": 1, "name": "Paneer Tikka", "quantity": 1, "special_instructions": null},\n'
            '    {"menu_item_id": 7, "name": "Garlic Naan", "quantity": 1, "special_instructions": null}\n'
            '  ],\n'
            '  "unrecognized_items": [],\n'
            '  "needs_clarification": false,\n'
            '  "clarification_prompt": null,\n'
            '  "reply": "I have drafted 1 Paneer Tikka and 1 Garlic Naan (1 each). Please let me know if you would like different quantities."\n'
            "}"
        )

    @staticmethod
    def _sanitize_instruction_scope(
        consolidated: Dict[int, Dict[str, Any]], raw_message: str
    ) -> None:
        """
        Detect and sanitize instruction cross-contamination between items.
        If an instruction specifies a distinct dish noun that belongs to another item in the order
        and does not indicate global scope ('both', 'all'), remove it from the wrong item.
        """
        msg_lower = raw_message.lower()
        is_global = any(w in msg_lower for w in ["both", "all", "everything"])

        # Map distinct dish tokens to their IDs
        dish_tokens: Dict[int, Set[str]] = {}
        for item_id, data in consolidated.items():
            name_parts = {w.lower() for w in data["item"].name.split() if len(w) > 3}
            dish_tokens[item_id] = name_parts

        for item_id, data in consolidated.items():
            instr = data.get("special_instructions")
            if not instr or is_global:
                continue

            instr_lower = instr.lower()
            current_tokens = dish_tokens.get(item_id, set())

            # Check if this instruction explicitly names a different dish in the order
            for other_id, other_tokens in dish_tokens.items():
                if other_id == item_id:
                    continue
                # If instruction contains other dish token and not current dish token
                if any(t in instr_lower for t in other_tokens) and not any(t in instr_lower for t in current_tokens):
                    # Misassigned instruction: clear it from current item
                    data["special_instructions"] = None
                    # If other item did not have an instruction, transfer it
                    if not consolidated[other_id].get("special_instructions"):
                        consolidated[other_id]["special_instructions"] = instr
                    break

    @staticmethod
    def _cross_check_text_quantities(
        raw_message: str, consolidated: Dict[int, Dict[str, Any]]
    ) -> None:
        """
        Cross-check quantities extracted by the LLM against explicit number words in customer text.
        If customer text explicitly states a number word (e.g. 'two butter chicken') and the LLM
        erroneously defaulted to 1, correct the quantity to the stated number.
        """
        msg_lower = raw_message.lower()
        for item_id, data in consolidated.items():
            db_item = data["item"]
            dish_name_lower = db_item.name.lower()

            # Check for patterns like "two butter chicken" or "2 butter chicken"
            # or partial main noun e.g. "two naan"
            nouns = [dish_name_lower]
            last_word = dish_name_lower.split()[-1]
            if len(last_word) > 3:
                nouns.append(last_word)

            for noun in nouns:
                pattern = rf"\b(one|two|three|four|five|six|seven|eight|nine|ten|\d+)\s+(?:orders?\s+of\s+|plates?\s+of\s+|servings?\s+of\s+)?{re.escape(noun)}\b"
                match = re.search(pattern, msg_lower)
                if match:
                    raw_num = match.group(1)
                    if raw_num.isdigit():
                        stated_qty = int(raw_num)
                    else:
                        stated_qty = NUMBER_WORDS.get(raw_num, 1)

                    if stated_qty > 0 and data["quantity"] == 1 and stated_qty != 1:
                        logger.info(
                            "Correcting quantity for %s from 1 to %d based on explicit customer text",
                            db_item.name,
                            stated_qty,
                        )
                        data["quantity"] = stated_qty
                    break

    def interpret_order(self, request: InterpretRequest) -> OrderDraftResponse:
        """
        Process customer message, consult Ollama, and construct a 100% Python-validated order draft.
        Does NOT insert any order records into the database.
        """
        menu_items = self.menu_service.list_items()
        menu_by_id = {item.id: item for item in menu_items}
        menu_by_name_lower = {item.name.lower().strip(): item for item in menu_items}

        system_prompt = self.build_system_prompt(menu_items)

        # Assemble prompt turns
        messages: List[Dict[str, str]] = [{"role": "system", "content": system_prompt}]
        for prev in request.conversation_context:
            messages.append({"role": prev.role, "content": prev.content})
        messages.append({"role": "user", "content": request.message})

        # Query local LLM
        try:
            raw_output = self.ollama_client.chat(messages)
            llm_result = LLMInterpretationOutput.model_validate(raw_output)
        except (AIAssistantUnavailableError, AIAssistantTimeoutError):
            raise
        except (AIAssistantMalformedResponseError, Exception) as exc:
            logger.warning("Falling back from LLM parsing failure: %s", exc)
            return OrderDraftResponse(
                customer_message=request.message,
                reply="I'm having trouble understanding your request. Could you please specify which dishes you'd like?",
                needs_clarification=True,
                clarification_prompt="Could not interpret request clearly. Please name items from our menu.",
            )

        # --- Independent Python Business Validation ---
        validated_items: List[DraftItem] = []
        unavailable_items: List[str] = []
        unrecognized_items: List[str] = list(llm_result.unrecognized_items)

        # Map to consolidate duplicates if LLM returned duplicate IDs
        consolidated: Dict[int, Dict[str, Any]] = {}

        for rec in llm_result.recognized_items:
            db_item: Optional[MenuItem] = None

            # 1. Match by returned ID if valid
            if rec.menu_item_id is not None and rec.menu_item_id in menu_by_id:
                db_item = menu_by_id[rec.menu_item_id]
            # 2. Fallback match by name
            elif rec.name:
                cleaned_name = rec.name.lower().strip()
                if cleaned_name in menu_by_name_lower:
                    db_item = menu_by_name_lower[cleaned_name]

            if not db_item:
                # Fabricated or unmatched item ID
                name_str = rec.name or f"Unknown Item (ID: {rec.menu_item_id})"
                if name_str not in unrecognized_items:
                    unrecognized_items.append(name_str)
                continue

            # Check availability independently
            if not db_item.is_available:
                if db_item.name not in unavailable_items:
                    unavailable_items.append(db_item.name)
                continue

            qty = max(1, int(rec.quantity or 1))

            if db_item.id in consolidated:
                consolidated[db_item.id]["quantity"] += qty
                if rec.special_instructions and not consolidated[db_item.id]["special_instructions"]:
                    consolidated[db_item.id]["special_instructions"] = rec.special_instructions
            else:
                consolidated[db_item.id] = {
                    "item": db_item,
                    "quantity": qty,
                    "special_instructions": rec.special_instructions,
                }

        # Secondary Python validation safeguards
        self._cross_check_text_quantities(request.message, consolidated)
        self._sanitize_instruction_scope(consolidated, request.message)

        # Detect any catalog dishes explicitly named in customer message but omitted by model
        omitted_dishes: List[str] = []
        msg_lower = request.message.lower()
        for menu_it in menu_items:
            if menu_it.id not in consolidated and menu_it.name.lower() in msg_lower:
                if menu_it.is_available:
                    omitted_dishes.append(menu_it.name)

        # Calculate line totals deterministically using Python billing engine
        calculated_lines: List[CalculatedLineItem] = []
        for entry in consolidated.values():
            db_item = entry["item"]
            qty = entry["quantity"]
            instr = entry["special_instructions"]
            line_total = self.billing_engine.calculate_line_total(db_item.price_paise, qty)

            calculated_lines.append(
                CalculatedLineItem(
                    menu_item_id=db_item.id,
                    item_name_snapshot=db_item.name,
                    unit_price_paise=db_item.price_paise,
                    quantity=qty,
                    line_total_paise=line_total,
                    special_instructions=instr,
                )
            )

            validated_items.append(
                DraftItem(
                    menu_item_id=db_item.id,
                    name=db_item.name,
                    quantity=qty,
                    unit_price_paise=db_item.price_paise,
                    line_total_paise=line_total,
                    special_instructions=instr,
                    is_available=True,
                )
            )

        # Compute bill
        bill = self.billing_engine.compute_bill(calculated_lines)

        # Determine clarification status
        needs_clarification = (
            llm_result.needs_clarification
            or bool(unrecognized_items)
            or bool(unavailable_items)
            or bool(omitted_dishes)
            or (not validated_items and bool(request.message))
        )

        clarification_prompt = llm_result.clarification_prompt
        if omitted_dishes and not clarification_prompt:
            clarification_prompt = f"Did you also want to include {', '.join(omitted_dishes)} in your order?"
        elif unavailable_items and not clarification_prompt:
            clarification_prompt = f"The following items are currently sold out: {', '.join(unavailable_items)}. Would you like an alternative?"
        elif unrecognized_items and not clarification_prompt:
            clarification_prompt = f"We could not find these items on our menu: {', '.join(unrecognized_items)}. Please select from our menu."

        # Construct reply
        reply = llm_result.reply
        if not reply:
            if validated_items:
                summary = ", ".join(f"{it.quantity}x {it.name}" for it in validated_items)
                reply = f"I've added {summary} to your order draft."
            elif unavailable_items:
                reply = f"Sorry, {', '.join(unavailable_items)} is currently unavailable."
            else:
                reply = "I couldn't identify any menu items from your message. What would you like to order?"

        return OrderDraftResponse(
            customer_message=request.message,
            reply=reply,
            items=validated_items,
            subtotal_paise=bill.subtotal_paise,
            tax_paise=bill.tax_paise,
            total_paise=bill.total_paise,
            needs_clarification=needs_clarification,
            clarification_prompt=clarification_prompt,
            unrecognized_items=unrecognized_items,
            unavailable_items=unavailable_items,
        )
