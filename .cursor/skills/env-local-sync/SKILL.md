---
name: env-local-sync
description: >-
  Keeps the developer's real `.env` aligned with `.env.example` whenever new
  environment variables are introduced. Use when adding or changing env vars,
  updating configuration, Docker Compose environment, or when the user mentions
  `.env`, local secrets, `POSTGRES_*`, or BOT_TOKEN.
---

# Env local sync (CRM Feeder)

## Rule

Whenever **a new environment variable** is added to the project (code, `docker-compose.yml`, docs, or `.env.example`):

1. **Document** it in **`.env.example`** (comment + example value or placeholder).
2. **Add the same key to the real `.env`** in the repo root with the **same example values** for non-secrets (e.g. `POSTGRES_PORT`, `POSTGRES_HOST`) or a clear placeholder for secrets (e.g. `BOT_TOKEN=`).
3. **Never remove or overwrite** existing secret values in `.env` when updating; only append or merge missing keys.

## Database

The app builds the SQLAlchemy URL from **`POSTGRES_USER`**, **`POSTGRES_PASSWORD`**, **`POSTGRES_DB`**, **`POSTGRES_HOST`**, **`POSTGRES_PORT`** — there is **no** `DATABASE_URL` in code and no hardcoded DB defaults. Copy all `POSTGRES_*` lines from `.env.example` into `.env` and adjust host (`localhost` on host, Compose overrides `POSTGRES_HOST=db` for the `api` container).

## Secrets

- Do **not** commit `.env` (it is gitignored).
- Do **not** paste real tokens into skills or public docs; use `.env.example` placeholders only.

## Checklist (agent)

- [ ] New var added to `.env.example` with comment
- [ ] New var added to developer `.env` with example values (or empty for user-filled secrets) without clobbering existing lines
- [ ] README or AGENT entry updated if the change affects setup commands
