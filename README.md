# CRM Bot — Phase 1: Telegram webhook

## Repository

- **Default branch:** `main` (the remote `master` branch was removed; use `main` for clones and PRs).
- **GitHub:** https://github.com/pavaladao/crm-feeder

## Layout

| Path | Description |
|------|-------------|
| `app/main.py` | FastAPI — Telegram webhook |
| `app/models.py` | SQLModel tables (`Conversation`, `Message`, `ProcessedWebhookUpdate`) |
| `app/db.py` | SQLAlchemy engine and `get_session` dependency |
| `app/persistence.py` | DB helpers (append message, close conversation, idempotency) |
| `app/queue_client.py` | RQ enqueue for post-close jobs (no-op if `REDIS_URL` unset) |
| `app/worker_tasks.py` | RQ job functions (run by `worker` / `rq worker`) |
| `alembic/` | Migrations (PostgreSQL) |
| `scripts/register_webhook.py` | Registers the public URL with Telegram (run once) |
| `scripts/start-dev.ps1` | Windows: `docker compose up` + ngrok on port 8000 |
| `scripts/start-dev.sh` | Git Bash / WSL / macOS / Linux: same flow |

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
# edit .env: BOT_TOKEN, POSTGRES_*, optional REDIS_URL for background jobs (see .env.example)
```

## Database (PostgreSQL)

Production and Docker use **PostgreSQL**. Apply migrations before serving the app:

```bash
# Example: only Postgres from Compose, API on host
docker compose up -d db
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

Or run the full stack (API runs `alembic upgrade head` on container start; **Redis** + **worker** process the post-close job queue):

```bash
docker compose up -d --build
```

Services: `api`, `db`, `redis`, `worker`. Set **`REDIS_URL`** in `.env` for Compose (e.g. `redis://redis:6379/0` — no defaults in `docker-compose.yml`). The API enqueues to Redis when a conversation closes. For **uvicorn on the host** only, you can leave **`REDIS_URL`** empty to disable enqueue (jobs disabled).

## Run the API locally (no Docker)

Requires a reachable PostgreSQL and all `POSTGRES_*` variables set in `.env` (same DB as credentials), then:

```bash
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

## Docker + ngrok in one step

With [ngrok](https://ngrok.com/download) on your `PATH` and Docker installed:

**PowerShell (Windows):**

```powershell
.\scripts\start-dev.ps1
```

**Bash (WSL / Git Bash / Linux / macOS):**

```bash
chmod +x scripts/start-dev.sh
./scripts/start-dev.sh
```

The script starts the API with `docker compose up -d --build` and runs ngrok on `http 8000`. Copy the `https` URL from ngrok to register the webhook.

## Docker only (no helper script)

```bash
docker compose up -d --build
# in another terminal:
ngrok http 8000
```

## Register the webhook with Telegram (run once)

```bash
python scripts/register_webhook.py https://abc123.ngrok-free.app
```

## Useful endpoints

| Method | Route | Description |
|--------|------|-------------|
| POST | `/webhook/{token}` | Receives Telegram updates (`token` must match `BOT_TOKEN`) |
| GET | `/health` | Status + count of **open** conversations |
| GET | `/sessions` | Open conversations and message history (debug) |

## Test in Telegram

1. Create a group with seller and customer
2. Add the bot to the group
3. Send messages — they are stored in PostgreSQL
4. Send `/close`, `/end`, or `/stop` — marks the conversation closed and logs the full transcript (LLM step is still TODO)

## Next steps

- [x] Persist conversations in PostgreSQL (see `alembic/`, `app/models.py`)
- [x] Redis + RQ worker; post-close job enqueued on `/close` (stub in `app/worker_tasks.py`; LLM in a later phase)
- [ ] Call Ollama when a session closes
- [ ] Detect session timeout (no message for 30 minutes)

## Tests

```bash
pytest
```

API tests use an in-memory SQLite database via dependency overrides (`tests/conftest.py`).
