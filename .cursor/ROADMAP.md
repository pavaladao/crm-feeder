# CRM Feeder — Roadmap

**Current phase:** Phase B complete (Redis + RQ worker, post-close enqueue). Next: **Phase C** — LLM structured notes.

**Related docs:** [ARCHITECTURE.md](ARCHITECTURE.md) · [AGENT.md](AGENT.md)

---

## Baseline (complete)

- [x] FastAPI webhook at `POST /webhook/{token}`
- [x] PostgreSQL persistence (`Conversation`, `Message`); superseded in-memory `sessions`
- [x] Messages accumulated per open conversation; `/close`, `/end`, `/stop` mark closed and log transcript
- [x] `close_conversation` logs transcript; seam reserved for LLM (Phase C)
- [x] `GET /health`, `GET /sessions`; Docker Compose for API + Postgres + Redis + worker

---

## Phase A — Persist conversations (text only)

- [x] Replace in-memory dicts with durable storage (PostgreSQL, SQLModel, Alembic)
- [x] Models: `Conversation`, `Message` (optional `raw_json` for Telegram metadata), `ProcessedWebhookUpdate`
- [x] Append messages on each webhook; on close, mark conversation closed (do not delete messages)
- [x] Idempotent webhook handling (`update_id` stored before acknowledging)

---

## Phase B — Job queue for heavy work (LLM later)

- [x] Respond quickly with `{"ok": true}`; post-close work runs asynchronously (RQ worker)
- [x] **RQ** + **Redis** in Compose; `app/queue_client.py`, `app/worker_tasks.py`, `worker` service
- [x] Retries on enqueue (`Retry(max=3, …)`); logs include RQ **job id** and **conversation_id**

---

## Phase C — LLM: notes and feedback from a closed conversation

- [ ] Structured outputs (summary, action items, risks, sentiment, seller feedback) via Pydantic schema
- [ ] Module (e.g. `app/llm/`) taking ordered messages + context profile
- [ ] Store LLM output in DB linked to `conversation_id`

---

## Phase D — Context profiles when business context changes

- [ ] Profiles (YAML or DB): industry, tone, priorities, `must_extract`, compliance notes
- [ ] Render system + user prompts from template + profile + transcript
- [ ] Version prompts (`prompt_version` for comparisons)

---

## Phase E — Voice (later)

- [ ] Telegram voice: download via Bot API, transcribe (Whisper API or local)
- [ ] `Message` with `kind=text|voice`, optional `audio_file_id` / duration

---

## Decisions to revisit

- **LLM provider:** Prefer a small interface; Ollama for local dev, OpenAI-compatible for prod.
- **Multi-tenancy:** Multiple businesses on one bot → add `tenant_id` early; one bot per business → simpler profiles.
