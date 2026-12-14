from typing import List, Literal, Optional
from pydantic import BaseModel, Field, field_validator


class ChatMessage(BaseModel):
    """Single message in a conversational interaction."""

    role: Literal["user", "assistant", "system"] = Field(..., description="Role of the message sender")
    content: str = Field(..., min_length=1, description="Textual content of the message")


class InterpretRequest(BaseModel):
    """Customer input payload for natural language order interpretation."""

    message: str = Field(..., min_length=1, description="Natural language order request or inquiry")
    conversation_context: List[ChatMessage] = Field(
        default_factory=list,
        description="Prior conversation turn history for multi-turn clarification",
    )

    @field_validator("message")
    @classmethod
    def strip_whitespace(cls, v: str) -> str:
        trimmed = v.strip()
        if not trimmed:
            raise ValueError("Message cannot be empty or only whitespace.")
        return trimmed


class DraftItem(BaseModel):
    """Validated menu item in an order draft, with prices verified by Python."""

    menu_item_id: int
    name: str
    quantity: int
    unit_price_paise: int
    line_total_paise: int
    special_instructions: Optional[str] = None
    is_available: bool = True


class OrderDraftResponse(BaseModel):
    """Structured order draft returned to the client. Does NOT create an order in the database."""

    customer_message: str
    reply: str
    items: List[DraftItem] = Field(default_factory=list)
    subtotal_paise: int = 0
    tax_paise: int = 0
    total_paise: int = 0
    needs_clarification: bool = False
    clarification_prompt: Optional[str] = None
    unrecognized_items: List[str] = Field(default_factory=list)
    unavailable_items: List[str] = Field(default_factory=list)


# --- Raw Schema for parsing Ollama JSON responses ---

class LLMRecognizedItem(BaseModel):
    """Item structure as parsed directly from LLM JSON output."""

    menu_item_id: Optional[int] = None
    name: Optional[str] = None
    quantity: int = 1
    special_instructions: Optional[str] = None


class LLMInterpretationOutput(BaseModel):
    """Strict JSON schema expected from Ollama."""

    recognized_items: List[LLMRecognizedItem] = Field(default_factory=list)
    unrecognized_items: List[str] = Field(default_factory=list)
    needs_clarification: bool = False
    clarification_prompt: Optional[str] = None
    reply: Optional[str] = None
