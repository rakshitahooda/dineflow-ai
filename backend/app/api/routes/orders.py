from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, Request, status

from app.models.order import OrderStatus
from app.core.security import grant_order, allow_order
from app.schemas.order import OrderCreate, OrderResponse, OrderStatusUpdate
from app.services.invoice_service import InvoiceService
from app.services.order_service import (
    InvalidStatusTransitionError,
    MenuItemNotFoundError,
    MenuItemUnavailableError,
    OrderNotFoundError,
    OrderService,
)

router = APIRouter(prefix="/api/orders", tags=["Orders"])


def get_order_service() -> OrderService:
    """Dependency provider for OrderService."""
    return OrderService()


@router.post(
    "",
    response_model=OrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create restaurant order",
    description="Validate items, calculate deterministic taxes and totals, and create an order atomically.",
)
def create_order(
    payload: OrderCreate,
    request: Request,
    response: Response,
    service: OrderService = Depends(get_order_service),
) -> OrderResponse:
    try:
        order = service.create_order(payload)
        grant_order(request, response, order.id)
        return OrderResponse.model_validate(order)
    except MenuItemNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except MenuItemUnavailableError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(e))


@router.get(
    "",
    response_model=List[OrderResponse],
    summary="List orders",
    description="Retrieve restaurant orders with optional lifecycle status filtering.",
)
def list_orders(
    order_status: Optional[OrderStatus] = Query(None, alias="status", description="Filter orders by status"),
    service: OrderService = Depends(get_order_service),
) -> List[OrderResponse]:
    orders = service.list_orders(status=order_status)
    return [OrderResponse.model_validate(o) for o in orders]


@router.get(
    "/{order_id}",
    response_model=OrderResponse,
    summary="Get order by ID",
    description="Retrieve complete details for a specific order including snapshot line items.",
)
def get_order(
    order_id: int,
    request: Request,
    service: OrderService = Depends(get_order_service),
) -> OrderResponse:
    allow_order(request, order_id)
    order = service.get_order(order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found.",
        )
    return OrderResponse.model_validate(order)


@router.get(
    "/{order_id}/invoice",
    summary="Download order invoice PDF",
    description="Generate and download a deterministic PDF invoice for an existing order using persisted snapshot data.",
    responses={
        200: {
            "content": {"application/pdf": {}},
            "description": "Downloadable PDF invoice file.",
        },
        404: {
            "description": "Order not found.",
        },
    },
)
def get_order_invoice(
    order_id: int,
    request: Request,
    service: OrderService = Depends(get_order_service),
) -> Response:
    allow_order(request, order_id)
    order = service.get_order(order_id)
    if not order:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order with ID {order_id} not found.",
        )

    pdf_bytes = InvoiceService.generate_invoice_pdf(order)
    filename = f"invoice-{order.order_number}.pdf"

    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Content-Length": str(len(pdf_bytes)),
        },
    )


@router.patch(
    "/{order_id}/status",
    response_model=OrderResponse,
    summary="Update order lifecycle status",
    description="Advance order through state machine (Pending -> Preparing -> Ready -> Served -> Paid). Invalid transitions return HTTP 409.",
)
def update_order_status(
    order_id: int,
    payload: OrderStatusUpdate,
    service: OrderService = Depends(get_order_service),
) -> OrderResponse:
    try:
        updated = service.update_order_status(order_id, payload.status)
        return OrderResponse.model_validate(updated)
    except OrderNotFoundError as e:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(e))
    except InvalidStatusTransitionError as e:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(e))
