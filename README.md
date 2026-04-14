# CRM Feeder

CRM Feeder ingests messaging conversations, persists them, and (in later phases) runs a **Conversation Intelligence Pipeline** to produce validated sales insights and CRM output.

## Product specification (scaled system)

The full multi-tenant pipeline—platform adapters, cleaning and PII masking, relevance classification, participant ID, enrichment, RAG, a single LLM insight pass, validation, CRM dispatch, and a learning loop—is specified in **`.cursor/UPDATE.md`**. Use that document as the authoritative blueprint when implementing new stages, models, or APIs. The **implementation order** at the end of that file defines the preferred build sequence.

**Current repository state:** Telegram webhook, PostgreSQL persistence, Redis + **RQ** worker on conversation close (see [ARCHITECTURE.md](.cursor/ARCHITECTURE.md)). The spec targets **Celery + Redis** for pipeline jobs and additional services (embeddings, vector store, Anthropic, Whisper); migrating the worker story is part of scaling toward the spec.

## Repository

- **Default branch:** `main` (the remote `master` branch was removed; use `main` for clones and PRs).
- **GitHub:** https://github.com/pavaladao/crm-feeder

## Layout

| Path | Description |
|------|-------------|
| `.cursor/UPDATE.md` | **Product spec** — pipeline stages, data models, APIs, env vars, tests (authoritative for the scaled product) |
| `app/main.py` | FastAPI — Telegram webhook |
| `app/adapters/` | `TelegramAdapter` → `NormalizedMessage` (UPDATE §5) |
| `app/models/` | SQLModel tables (`tables.py`); pipeline dataclasses (UPDATE §4) |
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

Future pipeline-related environment variables (Anthropic, embeddings, Chroma, Whisper, etc.) are listed in **`.cursor/UPDATE.md` §17**; add them to `.env` / `.env.example` when those features are implemented (see **`.cursor/skills/env-local-sync/SKILL.md`**).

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

See **[`.cursor/ROADMAP.md`](.cursor/ROADMAP.md)** for phased work toward **`.cursor/UPDATE.md`**.

## Tests

```bash
pytest
```

API tests use an in-memory SQLite database via dependency overrides (`tests/conftest.py`).
