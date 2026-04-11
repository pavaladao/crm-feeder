# Agent entry — CRM Feeder

Use this file as the **single entry** for AI-assisted work on this repository.

## Read order

1. **[README.md](../README.md)** — layout, setup, run commands, env vars, endpoints.
2. **[ARCHITECTURE.md](ARCHITECTURE.md)** — data flow, current vs target stack, LLM pipeline concept.
3. **[ROADMAP.md](ROADMAP.md)** — phases A–E, what is done vs next, open decisions.

Skim relevant skills when the task matches: **`.cursor/skills/env-local-sync/SKILL.md`** when adding or changing environment variables; other skills under the user’s Cursor skills path when relevant (e.g. migrations, hooks).

## Constraints

- **Git:** Default branch is **`main`**; upstream **https://github.com/pavaladao/crm-feeder**.
- **Docker:** `docker compose up` from repo root; API listens on **8000**; `BOT_TOKEN` must match the bot and the path segment in `/webhook/{token}`. Compose includes **PostgreSQL**, **Redis**, and an **RQ worker**; set **`POSTGRES_*`** and **`REDIS_URL`** in `.env` for `api`/`worker` (see `.env.example`; Compose does not substitute defaults — values must come from `.env`). Empty `REDIS_URL` in app code disables enqueue when not using Compose. The `api` service sets `POSTGRES_HOST=db`; on the host use `POSTGRES_HOST=localhost`.
- **docker-compose.yml:** Do **not** use shell-style default substitution (e.g. `${VAR:-default}`). Pass through **`${VAR}`** only and document required values in **`.env.example`** / README.
- **Local run:** `alembic upgrade head` then `uvicorn app.main:app --reload --port 8000` after `pip install -r requirements.txt` and `.env` from `.env.example` when present (PostgreSQL must match the `POSTGRES_*` credentials).
- **Secrets:** Never commit tokens; use environment / `.env` (gitignored).

## Tests

- **Framework:** pytest + httpx `AsyncClient` or Starlette `TestClient` for FastAPI (per roadmap).
- **Location:** `tests/` at repo root.
- **Kinds:** unit (prompt building, Pydantic models); API (webhook happy path, invalid token); optional integration with Compose profile `test` + Postgres.

## Feature workflow

Follow **[.cursor/rules](rules/)**: document/skills alignment where applicable, then **plan → tests → implement**, minimal diffs unless the roadmap phase requires broader changes.
