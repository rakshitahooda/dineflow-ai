from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.assistant import InterpretRequest, OrderDraftResponse
from app.services.ai_service import (
    AIAssistantError,
    AIAssistantService,
    AIAssistantTimeoutError,
    AIAssistantUnavailableError,
)

router = APIRouter(prefix="/api/assistant", tags=["Assistant"])


def get_assistant_service() -> AIAssistantService:
    """Dependency provider for AIAssistantService."""
    return AIAssistantService()


@router.post(
    "/interpret",
    response_model=OrderDraftResponse,
    status_code=status.HTTP_200_OK,
    summary="Interpret natural language order request",
    description=(
        "Translates customer ordering speech/text into a validated structured order draft. "
        "Does NOT create an order in the database. Prices, taxes, and availability are verified by Python."
    ),
)
def interpret_order_request(
    payload: InterpretRequest,
    service: AIAssistantService = Depends(get_assistant_service),
) -> OrderDraftResponse:
    try:
        draft = service.interpret_order(payload)
        return draft
    except AIAssistantUnavailableError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        )
    except AIAssistantTimeoutError as e:
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=str(e),
        )
    except AIAssistantError as e:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="AI assistant service encountered an unexpected error processing your request.",
        )
