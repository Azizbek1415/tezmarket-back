from typing import Optional
from uuid import UUID

from fastapi import APIRouter, Depends, Header, status
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.user import User
from app.schemas.item import ItemCreateRequest, ItemUpdateRequest, ItemResponse
from app.schemas.auth import MessageResponse
from app.services import item_service

router = APIRouter(prefix="/items", tags=["Items"])


@router.get("", response_model=list[ItemResponse])
def list_items(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return item_service.list_items(db, current_user.id)


@router.get("/{item_id}", response_model=ItemResponse)
def get_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return item_service.get_item(db, current_user.id, item_id)


@router.post("", response_model=ItemResponse, status_code=status.HTTP_201_CREATED)
async def create_item(
    payload: ItemCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_device_id: Optional[str] = Header(default=None),
):
    """Creates an item and instantly broadcasts it to every other active device."""
    return await item_service.create_item(db, current_user.id, payload, x_device_id)


@router.put("/{item_id}", response_model=ItemResponse)
async def update_item(
    item_id: UUID,
    payload: ItemUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_device_id: Optional[str] = Header(default=None),
):
    return await item_service.update_item(db, current_user.id, item_id, payload, x_device_id)


@router.delete("/{item_id}", response_model=MessageResponse)
async def delete_item(
    item_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    x_device_id: Optional[str] = Header(default=None),
):
    await item_service.delete_item(db, current_user.id, item_id, x_device_id)
    return MessageResponse(message="Item deleted")
