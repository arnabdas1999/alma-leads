## Coding-agent usage

**Tools.** Built end-to-end with **Claude Code** (Sonnet 5) as the primary
agent, working directly in this repo across the build order in
`PROJECT_BRIEF.md`. For frontend verification, I also had it drive a real
headless **Chromium session via Playwright** (`chromium-cli` wasn't available
on this Windows machine, so it fell back to scripting Playwright directly) —
type-checking a Next.js app proves it compiles, not that it works.

**Delegated vs. hand-written.** Essentially all code — the FastAPI backend
(config, models/migrations, auth, the public submission pipeline with
streaming upload validation, the email outbox, the state machine, the test
suite) and the Next.js frontend (routes, the auth-proxy route handlers,
components, design tokens) — is agent-generated. I didn't hand-type
application code; my role was reviewing every diff, directing specific
decisions (switching the database provider from the originally-planned Neon
to Supabase mid-build, picking Mailtrap for a real SMTP demo, choosing
Python 3.13 over the machine's newer default to avoid dependency wheel
issues), and doing manual verification myself — running real migrations
against the live database, exercising the API with `curl`, and walking the
UI by hand in a browser — rather than trusting a green test suite alone.

**Wrong code, caught and fixed.** While verifying the frontend, I had the
agent drive a full browser session instead of stopping at `tsc --noEmit` /
`next build`. Clicking "Sign out" looked correct every time — the browser
landed on `/login` — but the browser console showed a 500 from the sign-out
API route during that walkthrough. Root cause: the Next.js route handler
proxying auth calls to FastAPI always attached a body to its outgoing
response, but the backend's logout endpoint returns HTTP 204, and the Fetch
spec forbids any body — even an empty one — on a 204/205/304 response. The
handler crashed *before* it could forward the backend's cookie-clearing
`Set-Cookie` header, so the session cookie was silently never cleared, even
though the UI appeared to sign out successfully. This wouldn't have shown up
in any type-check or build — only in checking actual browser console errors
during a real walkthrough. Fixed by special-casing null-body HTTP statuses
to pass `null` explicitly, then re-verified by confirming a direct
navigation to `/leads` after sign-out now correctly redirects to `/login`,
proving the cookie was actually gone. (Two other real bugs — an
Alembic/configparser crash on a URL-encoded database password, and an async
SQLAlchemy `MissingGreenlet` from a server-computed column read after
commit — are logged in full below.)

**Prompt logs.** Full step-by-step prompts, outcomes, and notes for all 8
build steps are in [`docs/agent-log.md`](docs/agent-log.md).

**Attribution.** Every commit carries a trailer:
`Agent-Assisted: generated, reviewed and edited by hand`.
