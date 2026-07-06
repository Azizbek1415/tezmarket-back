# Realtime Sync Backend

Production-ready FastAPI backend: JWT auth (access + rotating refresh, multi-device),
PostgreSQL + SQLAlchemy + Alembic, and WebSocket-based realtime sync so every
device logged into the same account sees changes instantly — no refresh needed.

This is backend-only. It does not touch or assume any particular frontend markup;
it exposes a REST API + one WebSocket endpoint that any HTML/CSS/vanilla-JS
frontend can call with `fetch`/`XMLHttpRequest` and a native `WebSocket`.

## 1. Quick start (Docker)

```bash
cp .env.example .env
# edit .env: set JWT_SECRET_KEY (openssl rand -hex 32) and POSTGRES_PASSWORD,
# and keep DATABASE_URL's password in sync with POSTGRES_PASSWORD.

docker compose up --build
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- ReDoc: http://localhost:8000/redoc
- Health: http://localhost:8000/health

Migrations run automatically on container start (`alembic upgrade head`).

## 2. Local (non-Docker) setup

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env   # point DATABASE_URL at a local Postgres instance
alembic upgrade head
uvicorn app.main:app --reload
```

## 3. Project layout

```
backend/
├── app/
│   ├── main.py            FastAPI app, CORS, middleware, router wiring
│   ├── core/config.py     Env-driven settings (pydantic-settings)
│   ├── database/          Engine, session, declarative Base
│   ├── models/            SQLAlchemy models (User, RefreshToken, Item, SyncEvent)
│   ├── schemas/           Pydantic request/response models
│   ├── auth/              Password hashing, JWT encode/decode, current-user deps
│   ├── services/          Business logic (auth, user, item, sync)
│   ├── api/v1/            REST routers (auth, users, items, sync)
│   ├── websocket/         ConnectionManager + /ws route
│   ├── middleware/        Request logging + global error handlers
│   └── utils/             Logger, custom exceptions
├── migrations/            Alembic (env.py + versions/0001_initial.py)
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── .env.example
```

## 4. Data model

- **users** — auth + profile fields in one table (email, hashed_password,
  full_name, avatar_url, bio, phone).
- **refresh_tokens** — one row per device: `user_id`, `device_id`,
  `token_hash` (SHA-256 of the token, never the raw token), `created_at`,
  `expires_at`, `last_used_at`, `revoked`. Unique constraint on
  `(user_id, device_id)`.
- **items** — placeholder generic user-owned entity (swap/extend for your
  actual domain: notes, tasks, records, etc.) with soft delete
  (`is_deleted`) so history/sync events stay meaningful.
- **sync_events** — append-only log of every mutation (`item.created`,
  `item.updated`, `item.deleted`, `profile.updated`, ...), used to replay
  missed updates to a device that reconnects after being offline.

No frontend files were provided, so `items` is intentionally generic —
rename the model/table/fields and the matching schema/service/router to
match your actual data (tasks, notes, whatever your existing frontend
renders). The auth, session, and realtime-sync plumbing around it is
domain-agnostic and does not need to change.

## 5. Authentication model

- **Access token**: short-lived JWT (15 min default), sent as
  `Authorization: Bearer <token>` on every REST call.
- **Refresh token**: long-lived JWT (30 days default), one per device,
  stored **hashed** in `refresh_tokens`. Rotated on every use — the old
  token cannot be reused. Reuse of an already-rotated token revokes that
  device's session defensively (standard refresh-token-theft mitigation).
- Logging in on a new device **never** revokes other devices — each
  device has its own row.
- `POST /api/v1/auth/logout` revokes only the current device.
- `POST /api/v1/auth/logout-all` revokes every device for the account.

### Auth endpoints

| Method | Path                        | Description                                   |
|--------|-----------------------------|------------------------------------------------|
| POST   | `/api/v1/auth/register`     | Create account, returns tokens for that device |
| POST   | `/api/v1/auth/login`        | `{email, password, device_id, device_name?}`   |
| POST   | `/api/v1/auth/refresh`      | `{refresh_token, device_id}` → rotated tokens  |
| POST   | `/api/v1/auth/logout`       | `{refresh_token, device_id}` → this device only|
| POST   | `/api/v1/auth/logout-all`   | Bearer auth → revokes all devices              |
| GET    | `/api/v1/auth/devices`      | Bearer auth → list active sessions             |

The client is responsible for generating and persisting a stable
`device_id` (e.g. a UUID saved to localStorage on first load) and sending
it on login/refresh/logout/WebSocket-connect.

## 6. Realtime sync — how the frontend should use it

1. After login, open a WebSocket:
   ```js
   const ws = new WebSocket(
     `wss://your-api-host/ws?token=${accessToken}&device_id=${deviceId}&since=${lastSyncIso}`
   );
   ws.onmessage = (evt) => {
     const { type, data, timestamp, backlog } = JSON.parse(evt.data);
     // type is e.g. "item.created" / "item.updated" / "item.deleted" / "profile.updated"
     // update local UI state directly from `data` — no refetch needed.
     // `backlog: true` marks events replayed from before this connection (missed while offline).
   };
   ```
2. Send `X-Device-Id: <deviceId>` on every mutating REST call
   (POST/PUT/DELETE). The backend uses it to skip echoing the event back to
   the device that made the change (it already knows, from the REST
   response) while broadcasting to every other connected device instantly.
3. Reconnect handling: on `ws.onclose`, retry with backoff. Pass `since`
   (the timestamp of the last event you successfully processed) so the
   server replays anything you missed while disconnected.
4. Fallback / initial load: `GET /api/v1/sync/events?since=<iso>` returns
   the same missed-event log over REST, useful before the socket connects
   or if you prefer polling as a backup channel.
5. Heartbeat: the client can send the text `"ping"`; the server replies
   `"pong"` — useful for detecting a half-open connection and forcing a
   reconnect. If nothing is sent, the socket still works and updates
   continue to be pushed by the server.

### Scaling beyond one process

`ConnectionManager` (in `app/websocket/manager.py`) holds connections in
memory, which is correct for a single backend process/container. If you
scale to multiple instances behind a load balancer, replace its internal
store with a shared pub/sub (Redis Pub/Sub, or Postgres `LISTEN/NOTIFY`)
so a mutation handled by instance A can reach a device connected to
instance B. The public methods (`connect`, `disconnect`,
`broadcast_to_user`) are the intended integration seam — nothing else in
the codebase needs to change.

## 7. Error format

All errors return:
```json
{ "error": { "code": "SOME_CODE", "message": "Human readable message" } }
```

## 8. What you'll likely want to customize

- Replace/extend the `Item` model + `/api/v1/items` router with your real
  domain entities (repeat the same pattern: model → schema → service →
  router, always ending mutations with `emit_sync_event(...)`).
- Tighten `ALLOWED_ORIGINS` in `.env` to your real frontend origin(s)
  before going to production (currently permissive for local dev).
- Consider adding rate limiting (e.g. slowapi) on `/auth/login` and
  `/auth/register` in production.
