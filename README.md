# LifeAnnx

AI-assisted operations for U.S. life insurance and annuity distribution (IMOs, BGAs, broker-dealers) and carriers.
LifeAnnx helps teams get cases **in good order the first time**, document **annuity best-interest reviews** faster,
and see **case status in one place**. It does not replace e-app, illustration, underwriting or policy administration
systems — carriers remain the system of record.

> **Rules decide, AI assists, people approve.** Pass/fail, scores and routing come only from versioned, deterministic
> rules. AI only explains, drafts or flags; every AI output cites its sources, is labeled, and must be accepted or
> dismissed (with a reason) by a person. Every rule run, AI output and decision is written to a hash-chained audit log.

All people, carriers, policies and identifiers in this repository are **fictional**.

---

## Contents

- [Run it](#run-it) · [Demo users](#demo-users) · [Test it](#test-it) · [Configuration](#configuration)
- [Architecture](#architecture) · [API](#api) · [Seed data](#seed-data) · [AI design](#ai-design)
- [Assumptions](#assumptions) · [Not yet built](#not-yet-built)

## Run it

Requirements: **Python 3.12**, **Node 22+** (tested with 24), and optionally **Docker** (for Postgres / compose).

### Option A — local (SQLite, no Docker)

```bash
# 1. Backend
cd backend
python3.12 -m venv .venv                # Windows: py -3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"       # Windows: .venv\Scripts\pip install -e ".[dev]"
.venv/bin/python -m app.seed            # creates lifeannx.db and prints the demo API keys
.venv/bin/python -m uvicorn app.main:create_app --factory --port 8000

# 2. Frontend (second terminal)
cd frontend
npm install
npm run dev                              # http://localhost:5173 (proxies /api to :8000)
```

| What | URL |
|---|---|
| Web app | http://localhost:5173 |
| API | http://localhost:8000/api/v1 |
| API docs (Swagger) | http://localhost:8000/docs — click **Authorize** and paste a demo key |

Stop each server with `Ctrl+C`. Delete `backend/lifeannx.db` to start from a clean database (there are no migrations
yet; see [Not yet built](#not-yet-built)).

### Option B — Docker (Postgres 16 + API + web)

```bash
docker compose up --build                # web: http://localhost:8080 · API: http://localhost:8000
docker compose down                      # stop (add -v to delete the database volume)
```

The API seeds the fictional data on startup. Ports 5432, 8000 and 8080 must be free.

### Make

`make help` lists shortcuts (`install`, `seed`, `api`, `web`, `test`, `test-backend-pg`, `lint`, `build`, `e2e`, `up`,
`down`). On Windows use Git Bash with `make` installed, or the raw commands above.

## Demo users

Development bearer keys (seeded; never use them outside a laptop). Sign in on the web app by picking a user, or send
`Authorization: Bearer <key>` to the API.

| Tenant | Role | User | Key |
|---|---|---|---|
| Summit Ridge Brokerage | advisor | Alex Rivera | `lax_dev_summit_advisor` |
| Summit Ridge Brokerage | advisor | Jordan Lee | `lax_dev_summit_advisor2` |
| Summit Ridge Brokerage | case manager | Priya Shah | `lax_dev_summit_cm` |
| Summit Ridge Brokerage | reviewer | Morgan Chen | `lax_dev_summit_reviewer` |
| Summit Ridge Brokerage | admin | Sam Okafor | `lax_dev_summit_admin` |
| Summit Ridge Brokerage | admin | Taylor Brooks | `lax_dev_summit_admin2` |
| Harborview Financial | advisor / case manager / reviewer / admin / admin | Casey Nguyen / Riley Adams / Drew Patel / Jamie Ortiz / Avery Kim | `lax_dev_harbor_advisor`, `_cm`, `_reviewer`, `_admin`, `_admin2` |

```bash
curl -H "Authorization: Bearer lax_dev_summit_cm" http://localhost:8000/api/v1/cases
```

## Test it

| Suite | Command | Expected |
|---|---|---|
| Backend, SQLite | `cd backend && .venv/bin/python -m pytest` | 159 passed |
| Backend, Postgres | `docker compose up -d db` then `LIFEANNX_TEST_DATABASE_URL=postgresql+psycopg://lifeannx:lifeannx@localhost:5432/lifeannx pytest` (from `backend/`) | 159 passed (tables are dropped and recreated per test — use a throwaway database) |
| Lint | `ruff check .` (backend) · `npm run typecheck` (frontend) | clean |
| Frontend | `cd frontend && npm test` | 18 passed |
| Frontend build | `cd frontend && npm run build` | `dist/` built |
| E2E smoke | `cd e2e && npm install && npx playwright install chromium && npx playwright test` | 1 passed |

The Playwright test starts its own API (a fresh temporary SQLite file, seeded, offline AI) on port 8010 and Vite on
port 5180, then runs: sign in → run readiness check → AI explanation → accept → best-interest AI review. Ports 8010
and 5180 must be free.

What the backend suite covers:

- **Rules engine** — each sample case returns exactly its expected rule codes; results are deterministic; unknown or
  malformed operators are rejected at save time and evaluation time; operator semantics; score formula.
- **AI** — masking; validator rejects invented codes, missing coverage, verdict language and bad JSON; a bad provider
  is retried once then falls back; provider outage, missing key and AI switched off still complete the workflow;
  recorded prompts contain no client name, DOB, SSN, email, phone or account number; a rogue provider cannot change
  rule results; request shape for the Anthropic provider (SDK stubbed).
- **API** — authentication (missing/invalid/revoked keys), advisor scoping (other advisors' cases are 404),
  cross-tenant access is 404, submit gate and override permissions, task dedupe, review override rule, evidence pack
  labels AI content and escapes HTML.
- **Platform** — upsert and CSV import idempotency, dead letters, audit chain detects edited/deleted/re-hashed events,
  four-eyes rule-set activation.

CI (`.github/workflows/ci.yml`) runs lint, backend tests on SQLite **and** Postgres 16, frontend typecheck/tests/build,
and the Playwright smoke test.

## Configuration

Environment variables (or a `.env` file in `backend/`; see `.env.example`):

| Variable | Default | Meaning |
|---|---|---|
| `LIFEANNX_DATABASE_URL` | `sqlite:///./lifeannx.db` | SQLAlchemy URL. Postgres: `postgresql+psycopg://user:pass@host:5432/db` |
| `LIFEANNX_SEED_ON_STARTUP` | `false` | Load fictional seed data at startup (idempotent) |
| `LIFEANNX_AUTO_CREATE_SCHEMA` | `true` | Create tables at startup (MVP; no migrations yet) |
| `LIFEANNX_AI_PROVIDER` | `offline` | `anthropic` (Claude), `offline` (deterministic, no network) or `off` (always rule-based fallback) |
| `ANTHROPIC_API_KEY` | — | Required when the provider is `anthropic`. If missing, AI jobs fall back to rule-based text |
| `LIFEANNX_ANTHROPIC_MODEL` | `claude-opus-5-5` | Claude model ID (e.g. `claude-sonnet-5-5` for lower cost) |
| `LIFEANNX_AI_EFFORT` | `medium` | Claude effort: `low` · `medium` · `high` · `xhigh` · `max` |
| `LIFEANNX_AI_TIMEOUT_SECONDS` | `120` | Per-request timeout to the model API |
| `LIFEANNX_AI_MAX_TOKENS` | `16000` | Output cap per AI request |
| `LIFEANNX_AI_JOBS_INLINE` | `false` | Run AI jobs inside the request (tests/demos) instead of the background worker |
| `LIFEANNX_CORS_ORIGINS` | `["http://localhost:5173", …]` | Only needed if the web app is served from another origin |
| `LIFEANNX_TEST_DATABASE_URL` | in-memory SQLite | Database used by `pytest` |
| `LIFEANNX_API_URL` | `http://127.0.0.1:8000` | Where the Vite dev server proxies `/api` |

With `LIFEANNX_AI_PROVIDER=anthropic`, requests use the Messages API with JSON-schema structured output and
Anthropic's server-side refusal fallback (`fallbacks: "default"`); a refusal by both models falls back to rule-based
text. The SDK's own retries are disabled — the gateway retries once.

## Architecture

Modular monolith. Backend: Python 3.12, FastAPI, SQLAlchemy 2, Pydantic 2. Frontend: React 18 + TypeScript + Vite.

```
backend/app/
  core/        config, database (tenant-scoped base, UTC timestamps), errors
  modules/
    identity/      tenants, users, roles → permissions, dev API keys (AuthProvider interface for SSO later)
    audit/         per-tenant hash chain, verify, CSV export
    cases/         cases, timeline, requirements (SLA/overdue), tasks (deduped), submit gate
    rules/         JSON-logic engine, versioned rule sets, four-eyes activation, readiness checks
    review/        best-interest review, completeness checks, reviewer decisions, evidence pack
    ai/            masking, prompt templates, validator, providers, gateway, async jobs
    integrations/  partner case upsert, CSV status-event import, dead letters
  seed.py, seed_data.py   fictional data
frontend/src/   api client, auth, components (FindingsList, AIOutputCard, …), pages
e2e/            Playwright smoke test
```

- Modules call each other only through `service.py` functions. Routers are the composition layer
  (e.g. the submit endpoint asks `rules` for a readiness snapshot and hands it to `cases`).
- Every table has `tenant_id`; every lookup goes through `get_scoped(..., tenant_id)`. Another tenant's record and an
  advisor's view of another advisor's case both return **404**. Wrong role returns **403**.
- Roles: `advisor` (own cases), `case_manager` (all cases, submit overrides), `reviewer` (best-interest decisions,
  audit), `admin` (rules, integrations, audit).
- Audit events are written in the same transaction as the change they describe.

## API

All under `/api/v1`, bearer API key. Interactive docs at `/docs`.

| Area | Endpoints |
|---|---|
| Identity | `GET /me` · `GET /users` |
| Cases | `GET/POST /cases` · `GET/PATCH /cases/{id}` · `GET /cases/{id}/timeline` · `GET/POST /cases/{id}/requirements` · `PATCH /cases/{id}/requirements/{rid}` · `GET/POST /cases/{id}/tasks` · `PATCH /cases/{id}/tasks/{tid}` |
| Readiness | `POST /cases/{id}/readiness-checks` · `GET /cases/{id}/readiness-checks[/latest]` · `POST /cases/{id}/tasks/from-findings` · `POST /cases/{id}/submit` |
| Rule sets | `GET/POST /rule-sets` · `GET /rule-sets/{id}` · `POST /rule-sets/{id}/activate` |
| Best interest | `POST/GET /cases/{id}/bi-review` · `GET /bi-reviews` · `GET/PUT /bi-reviews/{id}` · `POST /bi-reviews/{id}/check` · `POST /bi-reviews/{id}/submit` · `POST /bi-reviews/{id}/decision` · `GET /bi-reviews/{id}/evidence-pack[?format=html]` |
| AI | `POST /ai/jobs` → `{job_id}` · `GET /jobs/{id}` · `GET /cases/{id}/ai-jobs` · `POST /jobs/{id}/accept` · `POST /jobs/{id}/dismiss` |
| Integrations | `PUT /integrations/cases/{partner_ref}` · `POST /integrations/status-events/import` · `GET /integrations/dead-letters` · `GET /integrations/imports` |
| Audit | `GET /audit` · `GET /audit/verify` · `GET /audit/export.csv` |

Readiness score = `max(0, 100 − 18 × blockers − 6 × warnings)`. Errors use `{"error": {"code", "message", "details"}}`;
a blocked submission returns **409** with `details.open_blockers`.

## Seed data

| Case | Tenant / advisor | Product | Expected findings | Score |
|---|---|---|---|---|
| LA-1042 | Summit / Alex Rivera | Term life | 6 blockers: SIG-AGENT, HIPAA-AUTH, AGE-DOB, BENE-100, HEALTH-DTL, PROD-APPT | 0 |
| AN-2088 | Summit / Jordan Lee | FIA via 1035 | 3 blockers: ANN-TRAIN, REPL-NOTICE, SURR-ACK · 1 warning: BI-RATIONALE | 40 |
| LA-1055 | Summit / Alex Rivera | IUL | 1 warning: ILLUS-VER | 94 |
| HV-3001 | Harbor / Casey Nguyen | Term life | 1 blocker: HIPAA-AUTH | 82 |

The active rule set **NIGO core v1** has 12 rules (the 12th, EFT-AUTH, passes on every sample case). It is created by
one admin and activated by another. AN-2088 also has a best-interest review waiting for the reviewer with three open
documentation blockers. `backend/samples/status_events_sample.csv` demonstrates the status import (5 applied,
1 duplicate, 2 dead letters).

## AI design

1. **Minimal input** — each task sends only the fields it needs (NIGO tasks: finding codes/messages/fixes, product type,
   score; best-interest review: a fixed list of profile and recommendation fields). No application data, notes or
   identifiers.
2. **Masking** — sensitive keys (SSN, DOB, email, phone, names, notes, account/routing numbers) are redacted, and free
   text is scrubbed for SSNs, emails, phones, dates, account numbers and the case's own client/beneficiary names.
3. **Versioned prompts** — `nigo_explain.v1`, `agent_message.v1`, `bi_quality_review.v1`, each with a JSON schema.
4. **Validation** — answers must be JSON with the expected fields, cover every finding / failed check, cite only
   existing codes and contain no verdict language ("suitable", "best interest", "approved", "declined", "will be
   issued", …).
5. **Retry once, then fall back** to rule-based text, labeled as such. The workflow never blocks on AI.
6. **Logged** — provider, model, template version, attempts, latency, prompt hash and input field list are on the job
   and in the audit log.
7. **Human disposition** — accept, or dismiss with a reason (≥ 5 characters). AI never changes rule results, case
   status or reviews.

## Assumptions

Flagged for confirmation; none of these are regulatory advice.

- No real carrier or vendor APIs are called. "Submit" marks a case in good order in LifeAnnx only.
- `age_on` is age at last birthday (carriers using age-nearest-birthday need a different rule).
- Derived facts computed in engine code (versioned with the engine): count of health "Yes" answers without details,
  and best-interest rationale word count. Only primary beneficiary shares must total 100 %.
- Best-interest thresholds (liquidity after premium ≥ stated needs; concentration warning above 50 % of net worth;
  rationale ≥ 40 words; four required disclosures) are illustrative defaults reflecting the NAIC model regulation in
  general terms; state variations (e.g. NY Reg 187) are not modeled.
- Requirement SLAs count calendar days. Carrier status wording is mapped by a fixed table; unknown values are
  dead-lettered. Status events cannot reopen an issued, declined or withdrawn case. Partner updates are accepted only
  while a case is draft or NIGO.
- AI jobs run on an in-process thread pool backed by the `ai_jobs` table (resumed on restart).

## Not yet built

- Database migrations (Alembic) — tables are created at startup.
- SSO/OIDC, user and API-key management UI, key rotation; rate limiting.
- Rule-set authoring UI (rule sets are created via the API); rule simulation against historical cases.
- Editing application data in the web app (the API supports `PATCH /cases/{id}`).
- PDF evidence pack (JSON + printable HTML today), document upload/OCR, e-signature.
- Real carrier/vendor connectors (ACORD/DTCC, e-app, illustration systems), webhooks, SFTP; dead-letter replay UI.
- Business-day SLA calendars, notifications/email, assignment queues and workload views.
- Reporting/analytics dashboards; NIGO trend analysis.
- Production hardening: separate AI worker process/queue, structured logging/metrics/tracing, secrets management,
  encryption at rest for personal data, data retention policies, load testing.
- State-specific best-interest variations; replacement comparison form generation.
