from uuid import UUID

from sqlalchemy.orm import Session

from app.models.item import Item
from app.schemas.item import ItemCreateRequest, ItemUpdateRequest
from app.services.sync_service import emit_sync_event
from app.utils.exceptions import NotFoundError


def list_items(db: Session, user_id: UUID) -> list[Item]:
    return (
        db.query(Item)
        .filter(Item.user_id == user_id, Item.is_deleted.is_(False))
        .order_by(Item.updated_at.desc())
        .all()
    )


def get_item(db: Session, user_id: UUID, item_id: UUID) -> Item:
    item = (
        db.query(Item)
        .filter(Item.id == item_id, Item.user_id == user_id, Item.is_deleted.is_(False))
        .first()
    )
    if not item:
        raise NotFoundError("Item not found")
    return item


async def create_item(
    db: Session, user_id: UUID, payload: ItemCreateRequest, source_device_id: str | None
) -> Item:
    item = Item(user_id=user_id, **payload.model_dump())
    db.add(item)
    db.commit()
    db.refresh(item)

    await emit_sync_event(
        db=db,
        user_id=user_id,
        event_type="item.created",
        payload=_serialize(item),
        entity_id=str(item.id),
        source_device_id=source_device_id,
    )
    return item


async def update_item(
    db: Session,
    user_id: UUID,
    item_id: UUID,
    payload: ItemUpdateRequest,
    source_device_id: str | None,
) -> Item:
    item = get_item(db, user_id, item_id)

    update_data = payload.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(item, field, value)

    db.commit()
    db.refresh(item)

    await emit_sync_event(
        db=db,
        user_id=user_id,
        event_type="item.updated",
        payload=_serialize(item),
        entity_id=str(item.id),
        source_device_id=source_device_id,
    )
    return item


async def delete_item(
    db: Session, user_id: UUID, item_id: UUID, source_device_id: str | None
) -> None:
    item = get_item(db, user_id, item_id)

    # Soft delete keeps the row (and its history) around; the frontend just
    # stops seeing it in list results.
    item.is_deleted = True
    db.commit()

    await emit_sync_event(
        db=db,
        user_id=user_id,
        event_type="item.deleted",
        payload={"id": str(item.id)},
        entity_id=str(item.id),
        source_device_id=source_device_id,
    )


def _serialize(item: Item) -> dict:
    return {
        "id": str(item.id),
        "title": item.title,
        "content": item.content,
        "status": item.status,
        "extra_data": item.extra_data,
        "is_deleted": item.is_deleted,
        "created_at": item.created_at.isoformat(),
        "updated_at": item.updated_at.isoformat(),
    }
