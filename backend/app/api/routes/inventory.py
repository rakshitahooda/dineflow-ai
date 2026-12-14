from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from app.schemas.inventory import ItemCreate, ItemUpdate, ItemResponse, StockAdjustment, MovementResponse
from app.services.inventory_service import InventoryService, InventoryConflict

router = APIRouter(prefix='/api/inventory', tags=['Inventory'])

def get_inventory_service() -> InventoryService:
    return InventoryService()

def perform(operation):
    try:
        result = operation()
    except InventoryConflict as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if result is None:
        raise HTTPException(status_code=404, detail='Inventory item not found.')
    return result

@router.get('', response_model=List[ItemResponse])
def list_items(service: InventoryService = Depends(get_inventory_service)):
    return service.list_items()

@router.post('', response_model=ItemResponse, status_code=201)
def create_item(payload: ItemCreate, service: InventoryService = Depends(get_inventory_service)):
    return perform(lambda: service.create(payload))

@router.patch('/{item_id}', response_model=ItemResponse)
def update_item(item_id: int, payload: ItemUpdate, service: InventoryService = Depends(get_inventory_service)):
    return perform(lambda: service.update(item_id, payload))

@router.post('/{item_id}/adjustments', response_model=ItemResponse)
def adjust_item(item_id: int, payload: StockAdjustment, service: InventoryService = Depends(get_inventory_service)):
    return perform(lambda: service.adjust(item_id, payload))

@router.get('/{item_id}/movements', response_model=List[MovementResponse])
def list_movements(item_id: int, before: Optional[int] = Query(None, ge=1), limit: int = Query(50, ge=1, le=100), service: InventoryService = Depends(get_inventory_service)):
    return perform(lambda: service.history(item_id, before, limit))
