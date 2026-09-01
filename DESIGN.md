# Alma Leads — System Design & Engineering Decisions

*Lead intake and attorney triage system*
*Assessment constraint: end-to-end implementation and documentation in approximately 5 hours.*

## 1. Executive summary

Alma Leads is a small lead-intake and triage application for an immigration law firm. A prospect can submit first name, last name, email, and a resume through a public form. The system persists the lead, sends a confirmation to the prospect and a notification to an attorney, and exposes an authenticated internal UI where attorneys can review leads and move them from `PENDING` to `REACHED_OUT` after contact.

The five-hour timebox shaped the architecture. I optimized for a complete, correct vertical slice and spent complexity only where failure would be costly: untrusted file uploads, authentication, database transaction boundaries, email reliability, and state transitions. I deliberately kept deployment, distributed infrastructure, and broader workflow features out of scope, but put small interfaces around storage and email so those choices can evolve without rewriting the domain logic.

## 2. Requirements and constraints

**Functional requirements**

- Public form for first name, last name, email, and resume/CV.
- Persist every submitted lead.
- Send one email to the prospect and one to an attorney after submission.
- Authenticated internal lead list and lead detail view.
- Resume download for authenticated users.
- Lead state starts as `PENDING` and can be manually changed to `REACHED_OUT`.

**Technology constraints**

- FastAPI backend.
- Next.js frontend.
- PostgreSQL persistence.
- File storage for resumes.
- Email-service integration.
- Production-style repository organization.

**Five-hour design principle**

The objective was not to reproduce a large production platform in miniature. The objective was to make the critical path production-minded while minimizing infrastructure that would not materially improve the assessment flow.

I used three rules:

1. **Protect irreversible or security-sensitive boundaries.** File uploads, authentication, transactional writes, and state changes get explicit validation and concurrency handling.
2. **Prefer interfaces over infrastructure.** `StorageBackend` and `EmailProvider` allow a simple local implementation now and a managed implementation later.
3. **Cut operational complexity, not correctness.** No Redis, worker fleet, object-store deployment, refresh-token system, or search service within the timebox.

## 3. High-level architecture

```mermaid
flowchart LR
    P[Prospect Browser] --> N[Next.js Web App]
    A[Attorney Browser] --> N
    N --> API[FastAPI API]
    API --> DB[(PostgreSQL)]
    API --> S[StorageBackend]
    API --> O[Durable Email Outbox]
    O --> DB
    O --> E[EmailProvider]
```

**Component responsibilities**

*Next.js web application*

- Public lead form and thank-you flow.
- Login page, lead list, lead detail, resume link, and state action.
- Route middleware protects internal pages.
- Same-origin route handlers proxy most API calls so the auth cookie remains first-party. The multipart file upload can post directly to the API origin.

*FastAPI API*

- Request validation and authorization.
- Lead business rules and transaction boundaries.
- Resume validation and storage orchestration.
- Authentication and session cookie issuance.
- State transition enforcement.
- Durable email outbox creation and post-commit draining.

*PostgreSQL*

- `users`, `leads`, state transition history, and email outbox.
- The implementation uses hosted PostgreSQL (Supabase in the completed build); no domain logic depends on the provider.

*StorageBackend*

- Local disk for the assessment so the application is easy to run.
- Server-generated object keys prevent path traversal.
- The interface is intentionally compatible with a future S3/R2 implementation.

*EmailProvider*

- File-backed provider for zero-dependency local execution.
- SMTP provider for real delivery; Mailtrap can be used for a safe demo inbox.

## 4. Repository and backend layering

The backend uses:

```
routers → services → repositories → models
```

- **Routers:** HTTP-only concerns — parse, authorize, call a service, serialize.
- **Services:** business rules and transaction boundaries.
- **Repositories:** database queries and row-locking details.
- **Models:** persistence representation.

This separation is intentionally modest. It avoids querying the database directly from routes and keeps transaction-sensitive behavior testable without introducing a large framework or unnecessary abstraction hierarchy.

## 5. API design

| Method | Endpoint | Auth | Purpose |
|---|---|---|---|
| POST | `/api/v1/leads` | Public | Create a lead from multipart form data |
| GET | `/api/v1/leads` | Yes | List leads with limit/offset and optional state filter |
| GET | `/api/v1/leads/{id}` | Yes | Lead detail plus transition history |
| PATCH | `/api/v1/leads/{id}/state` | Yes | Move a lead to an allowed state |
| GET | `/api/v1/leads/{id}/resume` | Yes | Stream the stored resume |
| POST | `/api/v1/auth/login` | Public | Authenticate and set HTTP-only cookie |
| POST | `/api/v1/auth/logout` | Yes | Clear the session cookie |
| GET | `/api/v1/auth/me` | Yes | Return current internal user |
| GET | `/healthz` | Public | Lightweight liveness check |

The public lead-creation response returns only the lead ID and state rather than echoing submitted PII.

## 6. Data model and index rationale

**`users`**

Stores internal `ADMIN` and `ATTORNEY` accounts with a case-insensitive unique email, Argon2 password hash, active flag, and timestamps.

**`leads`**

Stores prospect details, current state, resume metadata, SHA-256, storage key, and timestamps.

Indexes:

- `(state, created_at DESC)` supports the primary internal workflow: recent leads, optionally filtered by state.
- `(email)` supports operational lookup without forcing email uniqueness; the same prospect may submit more than once.

**`lead_state_transitions`**

Append-only history containing `from_state`, `to_state`, actor, optional note, and timestamp. Lead creation records `NULL → PENDING`, producing a complete workflow history from the first write.

**`outbox_messages`**

Durable email work with template, recipient, JSON payload, attempts, delivery state, last error, sent timestamp, and a unique idempotency key.

Index `(status, created_at)` supports efficient retrieval of pending work.

## 7. Public lead-submission flow

```mermaid
sequenceDiagram
    actor Prospect
    participant Web as Next.js
    participant API as FastAPI
    participant Store as StorageBackend
    participant DB as PostgreSQL
    participant Outbox as Outbox Drain
    participant Mail as EmailProvider

    Prospect->>Web: Submit contact details + resume
    Web->>API: POST /api/v1/leads (multipart)
    API->>API: Validate fields / abuse controls
    API->>API: Stream + validate resume + SHA-256
    API->>Store: Persist under generated key
    API->>DB: BEGIN
    API->>DB: Lead + initial transition + 2 outbox rows
    API->>DB: COMMIT
    API-->>Web: 201 {id, state}
    API->>Outbox: Trigger post-commit drain
    Outbox->>DB: Claim pending rows
    Outbox->>Mail: Send 2 emails
    Outbox->>DB: SENT / retry / DEAD
```

The key rule is that the lead, initial state history, and both email intents are committed atomically. Email network calls are not part of the request transaction.

## 8. Public upload threat model

The public endpoint accepts both untrusted text and an untrusted binary file, so it received disproportionate attention within the timebox.

| Threat | Mitigation |
|---|---|
| Memory exhaustion / oversized uploads | Stream upload to a temporary file and enforce the 5 MB limit while streaming |
| Path traversal | Never use the client filename as a storage path; generate `leads/{uuid}/{uuid}.{ext}` server-side |
| Extension spoofing | Allow only `.pdf`, `.doc`, `.docx` and sniff magic bytes / content signature |
| Arbitrary content-type claims | Compare detected content with the declared type and extension |
| Spam / automated submissions | Honeypot plus IP rate limiting |
| PII leakage | Public response does not echo submitted names, email, or filename |
| Unauthorized resume access | Resume retrieval is authenticated and streamed through the API |
| Weak input normalization | Name length limits and Unicode normalization; email validation |
| Secret leakage | Environment-driven configuration validated at startup |

Not implemented in five hours: malware/AV scanning. In production, uploaded files would be quarantined and scanned before becoming downloadable.

## 9. Email reliability: transactional outbox vs. inline send

**Choice: transactional outbox**

On submission, the service writes four logical facts in one database transaction:

1. Lead row
2. `NULL → PENDING` transition
3. Prospect confirmation outbox message
4. Attorney notification outbox message

Actual email delivery happens only after the transaction commits.

**Why**

- A mail-provider outage must not lose a lead.
- The prospect should not receive a failure merely because SMTP is temporarily unavailable.
- Email must not be sent for a transaction that later rolls back.
- Retries and terminal failures are visible in durable state.

The drainer claims work with `FOR UPDATE SKIP LOCKED`, increments attempt counts, records errors, and marks messages `DEAD` after the retry limit.

**Alternative considered: send inline in the request**

Inline email is shorter to code, but couples the user-facing write path to an external network service. It also creates ambiguous retry behavior if the email succeeds but the HTTP request times out, or vice versa. The outbox adds a small amount of code but removes that failure coupling.

**Five-hour compromise**

The assessment uses a FastAPI background task to drain the outbox rather than a dedicated worker service. This preserves the durable boundary while avoiding worker deployment and queue infrastructure. A production system would run the drainer independently.

## 10. Authentication: HTTP-only JWT cookie vs. localStorage

**Choice: short-lived JWT in an HTTP-only cookie**

- Passwords are hashed with Argon2id.
- Login creates an eight-hour JWT.
- The JWT is stored in an HTTP-only, `SameSite=Lax` cookie.
- `Secure` is configurable so local HTTP development works and production HTTPS can enforce it.
- Login failures use the same message for an unknown user and a wrong password.

**Why not localStorage**

A token in localStorage is directly readable by JavaScript, so an XSS bug can exfiltrate it. An HTTP-only cookie is not available to normal browser JavaScript and is a stronger default for this same-site admin application.

**Five-hour compromise**

There is no refresh-token rotation or server-side session store. The short-lived single token is enough for the exercise and keeps session mechanics easy to audit.

## 11. Resume storage: storage abstraction vs. database blobs

**Choice: local `StorageBackend` for the assessment, object storage in production**

The current implementation writes to local disk because it is reliable, fast to build, and makes a clean clone runnable without cloud-storage credentials. Business logic depends on a storage interface, not filesystem calls.

**Why not database blobs**

Storing large binaries in PostgreSQL would simplify the number of systems but increase database size, backup volume, and I/O pressure while mixing relational records with file lifecycle concerns.

**Production evolution**

Swap the local backend for private S3/R2 objects. Keep only metadata and the object key in PostgreSQL. Add malware scanning and short-lived signed access or authenticated proxying.

## 12. Lead state model: explicit state machine vs. boolean flag

**Choice: table-driven state machine**

```
PENDING → REACHED_OUT
```

Even with two states, the transition is modeled explicitly rather than as `reached_out = true/false`.

**Benefits:**

- Illegal transitions return `409 Conflict`.
- State rules live in one place.
- Additional future states do not require redefining a boolean.
- Every change can be paired with an append-only transition record.

The lead row is loaded `FOR UPDATE` before a transition, preventing two concurrent attorneys from applying conflicting changes against the same state.

## 13. Error handling and observability

The API uses structured JSON logging and a correlation ID per request. Domain errors are mapped to RFC 9457-style `application/problem+json` responses, and unexpected exceptions do not expose stack traces to clients.

This is a small amount of production hygiene that materially improves debugging without requiring a logging platform during the assessment.

## 14. Frontend design

The UI is intentionally restrained and operational:

- `/` — focused public form with client-side file checks and clear server-error mapping.
- `/thank-you` — explicit success state.
- `/login` — minimal internal authentication form.
- `/leads` — compact table with state filter and status pills.
- `/leads/[id]` — prospect details, resume download, state history, and the reached-out action.

The public and internal flows are visually distinct but use the same small token set. I avoided a component library because the interface only needs a handful of primitives and the five-hour budget favored direct control over setup overhead.

## 15. Testing and verification strategy

The test plan targets the boundaries most likely to fail or cause security issues:

- Valid submission creates lead, initial transition, and two outbox rows.
- Oversized file returns 413.
- Executable disguised as an allowed extension is rejected.
- Path traversal cannot escape the upload directory.
- Rate limit activates.
- Unauthenticated lead access returns 401.
- Wrong-password and unknown-user login responses match.
- Valid state transition works.
- Repeated/illegal transition returns 409.
- Outbox reaches `DEAD` after max attempts.

Tests use a rolled-back database transaction and fake storage/email providers so they do not leave application data behind. The frontend is type-checked and production-built, and the final workflow is also exercised in a real browser because compilation alone does not validate cookies, redirects, forms, and browser runtime behavior.

## 16. Decisions shaped specifically by the five-hour timebox

| Area | Built now | Intentionally deferred |
|---|---|---|
| Database | Hosted PostgreSQL + Alembic | Multi-region / replicas / backup automation |
| Rate limiting | In-process limiter | Redis / gateway-level distributed limiting |
| Resume storage | Local disk behind interface | S3/R2 deployment + malware scanning |
| Email | Durable DB outbox + background drain + SMTP provider | Dedicated worker fleet / queue service |
| Auth | HTTP-only JWT cookie | Refresh rotation / server-side sessions / SSO |
| Pagination | limit/offset | Cursor pagination |
| Search | State filtering | Full-text search |
| Workflow | `PENDING → REACHED_OUT` | Assignment, queues, richer case-management states |
| Testing | API tests + build/type checks + browser walkthrough | Full Playwright regression suite |
| Deployment | Local execution | Cloud deployment, IaC, dashboards, alerting |

These are deliberate scope cuts, not claims that the deferred capabilities are unnecessary.

## 17. What I would do next

In production, in roughly this order:

1. Move resumes to private S3/R2 and add malware scanning/quarantine.
2. Run outbox processing as a dedicated worker with scheduled retries and operational alerts.
3. Move rate limiting to Redis or the edge/API gateway for multi-instance correctness.
4. Add CSRF hardening as required by the final deployment topology and strengthen session management.
5. Add metrics/tracing for submission rate, upload failures, email latency/failures, and state-transition errors.
6. Add cursor pagination and search when lead volume justifies them.
7. Add attorney assignment/ownership and richer workflow states if operational requirements expand.
8. Add end-to-end browser regression tests and deployment automation.
9. Define retention/deletion rules for resumes and applicant PII.

## 18. Closing rationale

The architecture is intentionally conservative. The five-hour constraint favored a small number of well-defined components and explicit invariants over breadth. The application can be run locally with minimal dependencies, while the seams around persistence, storage, email, authentication, and workflow make the path to a production deployment clear.

The most important decisions are therefore not the number of services used, but where reliability boundaries were placed: commit the lead before depending on email, never trust an uploaded filename or declared file type, keep authentication tokens out of JavaScript, and make workflow transitions explicit and auditable.
