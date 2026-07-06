"""
Central place every mutating service calls after committing a change.

It does two things, in order:
1. Persists a SyncEvent row (durable log used for reconnect/offline replay).
2. Broadcasts the same event live to any currently-connected devices of the
   same user via the WebSocket ConnectionManager.

Keeping this in one place guarantees the DB log and the live broadcast never
drift apart.
"""
from typing import Any, Optional
from uuid import UUID

from sqlalchemy.orm import Session

from app.models.sync_event import SyncEvent
from app.websocket.manager import manager


async def emit_sync_event(
    db: Session,
    user_id: UUID,
    event_type: str,
    payload: dict[str, Any],
    entity_id: Optional[str] = None,
    source_device_id: Optional[str] = None,
    exclude_sender: bool = True,
) -> SyncEvent:
    event = SyncEvent(
        user_id=user_id,
        event_type=event_type,
        entity_id=entity_id,
        source_device_id=source_device_id,
        payload=payload,
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    await manager.broadcast_to_user(
        user_id=user_id,
        event_type=event_type,
        data=payload,
        exclude_device_id=source_device_id if exclude_sender else None,
    )
    return event
