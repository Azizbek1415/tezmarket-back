from datetime import datetime
from typing import Any, Optional
from uuid import UUID

from pydantic import BaseModel


class SyncEventResponse(BaseModel):
    id: UUID
    event_type: str
    entity_id: Optional[str] = None
    source_device_id: Optional[str] = None
    payload: Optional[dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class WebSocketMessage(BaseModel):
    """Shape of every message pushed to clients over the WebSocket."""
    type: str  # e.g. "item.created", "item.updated", "item.deleted", "profile.updated", "sync.backlog", "connection.ack"
    data: Optional[dict[str, Any]] = None
    timestamp: datetime
