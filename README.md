# Alma Leads

A lead intake and triage system for an immigration law firm.

- **Public side** (`/`): an unauthenticated form where a prospect submits their
  name, email, and resume. On submission, a confirmation email goes to the
  prospect and a notification goes to an attorney.
- **Internal side** (`/login`, `/leads`): an auth-guarded dashboard listing
  every lead, with a detail view, resume download, and a "mark as reached
  out" action.

Backend: FastAPI + PostgreSQL (async SQLAlchemy + Alembic). Frontend:
Next.js (App Router) + TypeScript + Tailwind. See `DESIGN.md` for
architecture and the reasoning behind the major choices.

This guide is written for **Windows / PowerShell**.

---

## Prerequisites

- **Python 3.13.** If your machine's default `python` resolves to a newer
  version (3.14+ risks missing prebuilt wheels for a couple of dependencies),
  use the `py` launcher to target 3.13 explicitly — the commands below do
  this. Check what's installed with `py -0p`.
- **Node.js 18+** and npm (this was built against Node 24).
- **A hosted Postgres project** — [Neon](https://neon.tech) or
  [Supabase](https://supabase.com) both work; you need two connection
  strings (a pooled one and a direct one). Free tier is enough.
- *(Optional, for real email sending)* An SMTP provider. The app defaults to
  writing emails to disk (no external service needed) — see
  [Email](#email-file-vs-smtp) below if you want real SMTP delivery.

---

## 1. Clone and configure the backend

```powershell
cd api
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
```

Copy the example env file and fill in real values:

```powershell
Copy-Item .env.example .env
```

Open `api\.env` and set at minimum:

| Variable | What it is |
|---|---|
| `DATABASE_URL` | Pooled connection string from your Postgres provider, with `postgresql+asyncpg://` as the scheme |
| `DATABASE_MIGRATION_URL` | Direct (non-pooled) connection string, same scheme |
| `JWT_SECRET` | Any random string, 32+ characters |
| `ATTORNEY_NOTIFICATION_EMAIL` | Where the "new lead" notification email is addressed |
| `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` | Credentials for the seeded ADMIN account |
| `SEED_ATTORNEY_EMAIL` / `SEED_ATTORNEY_PASSWORD` | Credentials for the seeded ATTORNEY account |

Everything else has a sensible default (see the comments in `.env.example`).
If your database password contains special characters (`@`, `:`, `/`, `#`),
URL-encode them in the connection string.

Run the migrations, then seed the two accounts:

```powershell
alembic upgrade head
python scripts\seed.py
```

`scripts\seed.py` is idempotent — safe to re-run.

Start the API:

```powershell
uvicorn app.main:app --reload
```

Check it's up: **http://localhost:8000/healthz** should return
`{"status":"ok"}`. Interactive API docs are at **http://localhost:8000/docs**.

---

## 2. Configure and run the frontend

In a **second terminal**:

```powershell
cd web
npm install
Copy-Item .env.local.example .env.local
npm run dev
```

`.env.local` just needs `NEXT_PUBLIC_API_BASE_URL` pointing at the API
(defaults to `http://localhost:8000`, which is correct if you started the
API as above).

Open **http://localhost:3000**.

---

## 3. Try it

1. **Submit a lead** — go to `http://localhost:3000/`, fill in a name and
   email, and attach a real `.pdf`, `.doc`, or `.docx` file (the backend
   sniffs the file's actual content, not just its extension — a renamed
   `.txt` will be rejected). Submit; you land on `/thank-you`.
2. **Check the email** — by default, two rendered emails (prospect
   confirmation + attorney notification) are written to `api\var\emails\`
   as `.html` files. Open one in a browser.
3. **Check the file** — the uploaded resume is under
   `api\var\uploads\leads\{uuid}\`, renamed server-side.
4. **Log in** — go to `http://localhost:3000/login` with the
   `SEED_ADMIN_EMAIL` / `SEED_ADMIN_PASSWORD` (or attorney) credentials from
   your `.env`.
5. **View and act on leads** — `/leads` lists everything, with a state
   filter. Click into a lead to see its resume, transition history, and a
   "Mark as reached out" button.

---

## Email: file vs. SMTP

`EMAIL_PROVIDER` in `api\.env` selects the implementation:

- **`file`** (default) — writes rendered `.html` emails to
  `EMAIL_FILE_PATH` (`./var/emails` by default). No external service, no
  credentials needed.
- **`smtp`** — sends real SMTP. Works against a local catcher like
  [Mailpit](https://github.com/axllent/mailpit) (no auth needed — just set
  `SMTP_HOST`/`SMTP_PORT`) or a real provider such as
  [Mailtrap](https://mailtrap.io) (free sandbox inbox, good for testing
  without risk of emailing a real person) or Gmail with an
  [app password](https://myaccount.google.com/apppasswords). For a real
  provider, also set:

  ```
  SMTP_USERNAME=...
  SMTP_PASSWORD=...
  SMTP_START_TLS=true     # port 587 (most providers, incl. Gmail/Mailtrap)
  # or SMTP_USE_TLS=true  # port 465 (implicit TLS)
  ```

  Restart the API after changing `.env` — settings are read once at
  startup.

---

## Running tests

```powershell
cd api
.\.venv\Scripts\Activate.ps1
pytest
```

Every test runs inside a transaction that's rolled back afterward, so the
suite is safe to run against your real database — it never leaves data
behind. Lint with `ruff check app/ tests/ scripts/`.

Frontend checks:

```powershell
cd web
npx tsc --noEmit
npm run build
```

---

## Project layout

```
api/    FastAPI backend — app/{core,db,models,schemas,repositories,services,api}
web/    Next.js frontend — src/{app,components,lib}
docs/agent-log.md   Coding-agent prompt/outcome log
DESIGN.md            Architecture and design-decision writeup
AGENTS.md            Coding-agent usage summary
```
