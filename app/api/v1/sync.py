from datetime import datetime
from typing import Optional

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user
from app.database.session import get_db
from app.models.sync_event import SyncEvent
from app.models.user import User
from app.schemas.sync import SyncEventResponse

router = APIRouter(prefix="/sync", tags=["Sync"])


@router.get("/events", response_model=list[SyncEventResponse])
def get_missed_events(
    since: Optional[datetime] = Query(
        default=None,
        description="ISO timestamp of the last successfully synced event. "
        "Returns everything that happened after it.",
    ),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """
    REST fallback for catching up after being offline, used in addition to
    (or instead of) the WebSocket `since` replay — handy for a page load
    before the socket has connected.
    """
    query = db.query(SyncEvent).filter(SyncEvent.user_id == current_user.id)
    if since:
        query = query.filter(SyncEvent.created_at > since)
    return query.order_by(SyncEvent.created_at.asc()).limit(500).all()
