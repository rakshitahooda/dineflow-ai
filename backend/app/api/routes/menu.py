from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response, status

from app.schemas.menu import MenuItemCreate, MenuItemResponse, MenuItemUpdate
from app.services.menu_service import MenuService

router = APIRouter(prefix="/api/menu", tags=["Menu"])


def get_menu_service() -> MenuService:
    """Dependency provider for MenuService."""
    return MenuService()


@router.get(
    "",
    response_model=List[MenuItemResponse],
    summary="List menu items",
    description="Retrieve all restaurant menu items, with optional category filtering.",
)
def list_menu_items(
    category: Optional[str] = Query(None, description="Filter items by category (e.g. Starters, Main Course)"),
    service: MenuService = Depends(get_menu_service),
) -> List[MenuItemResponse]:
    items = service.list_items(category=category)
    return [MenuItemResponse.model_validate(item) for item in items]


@router.get(
    "/{item_id}",
    response_model=MenuItemResponse,
    summary="Get menu item by ID",
    description="Retrieve a single menu item by its primary identifier.",
)
def get_menu_item(
    item_id: int,
    service: MenuService = Depends(get_menu_service),
) -> MenuItemResponse:
    item = service.get_item(item_id)
    if not item:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Menu item with ID {item_id} not found.",
        )
    return MenuItemResponse.model_validate(item)


@router.post(
    "",
    response_model=MenuItemResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create menu item",
    description="Add a new menu item to the catalog with strictly validated attributes.",
)
def create_menu_item(
    payload: MenuItemCreate,
    service: MenuService = Depends(get_menu_service),
) -> MenuItemResponse:
    created = service.create_item(payload)
    return MenuItemResponse.model_validate(created)


@router.patch(
    "/{item_id}",
    response_model=MenuItemResponse,
    summary="Update menu item",
    description="Update one or more editable fields of an existing menu item.",
)
def update_menu_item(
    item_id: int,
    payload: MenuItemUpdate,
    service: MenuService = Depends(get_menu_service),
) -> MenuItemResponse:
    updated = service.update_item(item_id, payload)
    if not updated:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Menu item with ID {item_id} not found.",
        )
    return MenuItemResponse.model_validate(updated)


@router.delete(
    "/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete menu item",
    description="Remove an existing menu item from the catalog.",
)
def delete_menu_item(
    item_id: int,
    service: MenuService = Depends(get_menu_service),
) -> Response:
    deleted = service.delete_item(item_id)
    if not deleted:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Menu item with ID {item_id} not found.",
        )
    return Response(status_code=status.HTTP_204_NO_CONTENT)
