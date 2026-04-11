# CRM Feeder — Architecture

High-level data flow from Telegram through the API to PostgreSQL, then (later) jobs and LLM output.

## Current state (Phase A + B)

```mermaid
flowchart LR
  Telegram[Telegram] --> Webhook[FastAPI_webhook]
  Webhook --> PG[(PostgreSQL)]
  Webhook --> Q[Redis_RQ]
  PG --> Close[close_conversation]
  Close --> Q
  Q --> W[RQ_worker]
  W --> Stub[post_close_stub]
```

| Component | Role |
|-----------|------|
| **Telegram** | Sends updates to the registered HTTPS webhook URL. |
| **`POST /webhook/{token}`** | Validates `token` against `BOT_TOKEN`, parses `TgUpdate`, ignores bot-originated messages; **idempotent** on `update_id` (retries do not duplicate rows). |
| **PostgreSQL** | `Conversation` (per chat, open/closed), `Message` rows, `ProcessedWebhookUpdate` for idempotency. |
| **`close_conversation`** | Marks conversation closed; logs transcript; enqueues **RQ** job `process_closed_conversation` when **`REDIS_URL`** is set (no-op otherwise). LLM structured notes = Phase C. |
| **Redis + RQ** | Queue `conversations`; worker runs `app.worker_tasks.process_closed_conversation` (retries configured on enqueue). |
| **`GET /health`** | Liveness + count of **open** conversations (`active_sessions` field name unchanged). |
| **`GET /sessions`** | Debug: open conversations and message history from the DB. |

**Runtime:** `uvicorn app.main:app` or Docker Compose (`api` + `db` + `redis` + `worker`, port 8000, `BOT_TOKEN` and `POSTGRES_*` in `.env`; optional **`REDIS_URL`** — unset disables enqueue). Migrations: `alembic upgrade head` (API container runs this on start). Helper scripts register the webhook via `scripts/register_webhook.py`.

## Target state (phases A–E)

```mermaid
flowchart TB
  TG[Telegram] --> WH[Webhook]
  WH --> DB[(PostgreSQL)]
  WH --> Q[Job_queue_Redis]
  Q --> W[Worker]
  W --> LLM[LLM_provider]
  LLM --> Notes[(CRM_notes_/_structured_output)]
  DB --> W
```

- **Phase A:** Webhook writes `Conversation` / `Message` rows; close updates status without deleting messages.
- **Phase B:** Enqueue work on close; worker processes off the critical webhook path.
- **Phases C–D:** Worker calls LLM with transcript + **context profile**; validate with Pydantic; store structured notes tied to `conversation_id`.
- **Phase E:** Voice messages become transcript `Message` rows through the same pipeline.

## LLM pipeline (conceptual)

```mermaid
flowchart TB
  Transcript[Ordered_transcript]
  Profile[Context_profile]
  Prompt[Prompt_template]
  Transcript --> Prompt
  Profile --> Prompt
  Prompt --> LLM[LLM_provider]
  LLM --> Validate[Pydantic_validate]
  Validate --> Store[(Stored_notes)]
```

1. Normalize thread to chronological lines (speaker, timestamp, text).
2. Bind a context profile (tenant/campaign rules).
3. Call LLM with fixed system instruction + user payload (transcript + profile highlights).
4. Validate response with Pydantic; on failure, retry with repair prompt or log and flag.

## Repository map

| Path | Purpose |
|------|---------|
| `app/main.py` | FastAPI app, webhook, health |
| `app/models.py`, `app/persistence.py`, `app/db.py` | SQLModel tables and DB access |
| `alembic/` | Schema migrations (PostgreSQL) |
| `scripts/register_webhook.py` | Point Telegram at your public URL |
| `docker-compose.yml` | `api` + `db` + `redis` + `worker` |
