# Agent log

Prompts as sent to the agent, with outcome and notes. See `AGENTS.md` for the
half-page summary this log backs.

---

## Step 1 — Scaffold and config

**Prompt (paraphrased from session):** "I am working on this project as part
of my assessment for alma legal tech. Follow the instructions in
PROJECT_BRIEF.md and start implementing the project as per the plan."

**Outcome:** Accepted, with edits.

**Notes:**
- Agent proposed Python 3.13 (via `py -3.13`) over the machine's default 3.14
  to reduce wheel-availability risk for `asyncpg`/`argon2-cffi`/
  `python-magic-bin`. Verified in practice: all deps installed with prebuilt
  wheels on 3.13, no compilation needed.
- Generated: `api/pyproject.toml`, `app/core/config.py` (pydantic-settings,
  fails fast on missing secrets), `app/core/logging.py` (structlog JSON),
  `app/core/middleware.py` (correlation-id), `app/core/errors.py` (DomainError
  hierarchy + RFC 9457 problem+json handlers), `app/db/session.py` +
  `app/db/base.py`, `app/main.py` (app factory + lifespan), `.env.example`.
- Caught and fixed by hand during review: `app/core/errors.py` initially used
  `status.HTTP_422_UNPROCESSABLE_ENTITY` / `HTTP_413_REQUEST_ENTITY_TOO_LARGE`,
  both deprecated aliases in the installed Starlette version, surfaced as
  `StarletteDeprecationWarning` at import time. Swapped for the current names
  (`HTTP_422_UNPROCESSABLE_CONTENT`, `HTTP_413_CONTENT_TOO_LARGE`).
- Added `SEED_ATTORNEY_EMAIL`/`SEED_ATTORNEY_PASSWORD` and `SMTP_HOST`/
  `SMTP_PORT`/`ENVIRONMENT` to `.env.example` beyond the brief's §10 list,
  since the seed script (Step 3) needs both a seeded ADMIN and ATTORNEY, and
  `SMTPProvider` (Step 5) needs somewhere to point.
- Verified manually: `uvicorn app.main:app` boots against a dummy local
  `.env` (not committed) and `/healthz` returns 200 with an `X-Request-ID`
  response header; deleting `.env` and importing `get_settings()` raises
  `pydantic.ValidationError` listing every missing required field, confirming
  the app refuses to boot without secrets; `ruff check app/` passes clean.
