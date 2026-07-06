"""
Tracks active WebSocket connections in memory, keyed by user_id, so that any
mutation made by one device can be broadcast instantly to every other active
device of the same account.

This is process-local. If you horizontally scale the backend to multiple
processes/containers, replace the in-memory dict with a pub/sub backbone
(e.g. Redis Pub/Sub or Postgres LISTEN/NOTIFY) so broadcasts reach
connections held by *other* processes too. The public API of this class
(`connect`, `disconnect`, `broadcast_to_user`) is intentionally the seam
where that swap would happen.
"""
import json
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, Optional
from uuid import UUID

from fastapi import WebSocket

from app.utils.logger import get_logger

logger = get_logger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        # user_id -> { device_id -> WebSocket }
        self._connections: dict[UUID, dict[str, WebSocket]] = defaultdict(dict)

    async def connect(self, user_id: UUID, device_id: str, websocket: WebSocket) -> None:
        await websocket.accept()
        # If the same device opens a second socket, replace the old one.
        existing = self._connections[user_id].get(device_id)
        if existing is not None and existing is not websocket:
            try:
                await existing.close()
            except Exception:
                pass
        self._connections[user_id][device_id] = websocket
        logger.info(f"WS connected user={user_id} device={device_id}")

    def disconnect(self, user_id: UUID, device_id: str, websocket: WebSocket) -> None:
        conns = self._connections.get(user_id)
        if conns and conns.get(device_id) is websocket:
            del conns[device_id]
            if not conns:
                del self._connections[user_id]
        logger.info(f"WS disconnected user={user_id} device={device_id}")

    def active_device_count(self, user_id: UUID) -> int:
        return len(self._connections.get(user_id, {}))

    async def broadcast_to_user(
        self,
        user_id: UUID,
        event_type: str,
        data: Optional[dict[str, Any]] = None,
        exclude_device_id: Optional[str] = None,
    ) -> None:
        conns = self._connections.get(user_id)
        if not conns:
            return

        message = json.dumps(
            {
                "type": event_type,
                "data": data or {},
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            default=str,
        )

        dead_devices = []
        for device_id, ws in conns.items():
            if exclude_device_id and device_id == exclude_device_id:
                continue
            try:
                await ws.send_text(message)
            except Exception:
                dead_devices.append(device_id)

        for device_id in dead_devices:
            conns.pop(device_id, None)


# Single process-wide instance used across the app.
manager = ConnectionManager()
