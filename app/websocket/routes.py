"""
WebSocket endpoint clients connect to for realtime sync.

Connect with:
    wss://<host>/ws?token=<ACCESS_TOKEN>&device_id=<DEVICE_ID>&since=<ISO_TIMESTAMP optional>

Behaviour:
1. Authenticate using the same JWT access token used for REST calls.
2. Register the connection in the ConnectionManager under (user_id, device_id).
3. If `since` is provided, immediately replay any SyncEvents created after
   that timestamp (covers changes made while this device was offline).
4. Keep the socket open, listening for client pings; all real updates are
   pushed server -> client (this socket is not used for client -> server
   mutations; those go through the normal REST endpoints, which then
   broadcast via this channel).
5. On disconnect (including network loss), the connection is cleaned up;
   the device's own refresh-token/session in the DB is untouched, so it can
   simply reconnect and catch up via `since` again.
"""
from datetime import datetime

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Query
from sqlalchemy.orm import Session

from app.auth.dependencies import get_current_user_ws
from app.database.session import SessionLocal
from app.models.sync_event import SyncEvent
from app.utils.logger import get_logger
from app.websocket.manager import manager

router = APIRouter()
logger = get_logger(__name__)


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(...),
    device_id: str = Query(...),
    since: str | None = Query(default=None),
):
    db: Session = SessionLocal()
    try:
        try:
            user = get_current_user_ws(token, db)
        except Exception:
            await websocket.close(code=4401)
            return

        await manager.connect(user.id, device_id, websocket)

        # Replay missed events since the client's last known timestamp.
        if since:
            try:
                since_dt = datetime.fromisoformat(since)
                missed = (
                    db.query(SyncEvent)
                    .filter(SyncEvent.user_id == user.id, SyncEvent.created_at > since_dt)
                    .order_by(SyncEvent.created_at.asc())
                    .all()
                )
                for event in missed:
                    await websocket.send_json(
                        {
                            "type": event.event_type,
                            "data": event.payload or {},
                            "timestamp": event.created_at.isoformat(),
                            "backlog": True,
                        }
                    )
            except ValueError:
                logger.warning(f"Invalid 'since' timestamp from client: {since}")

        await websocket.send_json(
            {
                "type": "connection.ack",
                "data": {"device_id": device_id, "active_devices": manager.active_device_count(user.id)},
                "timestamp": datetime.utcnow().isoformat(),
            }
        )

        try:
            while True:
                # We don't require clients to send anything, but reading
                # keeps the connection alive and lets us detect disconnects.
                # Clients may send "ping" and we reply "pong" as a heartbeat.
                msg = await websocket.receive_text()
                if msg == "ping":
                    await websocket.send_text("pong")
        except WebSocketDisconnect:
            manager.disconnect(user.id, device_id, websocket)
    finally:
        db.close()
