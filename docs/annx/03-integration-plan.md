# Annx — plan for integration into LifeAnnx

**Status: proposal for decision. Nothing in this plan has been done.** The Annx prototype stays separate until the
business confirms the provisional defaults and you explicitly approve integration (plan §1, strict rules).

## 1. Where things stand

| | LifeAnnx (existing app) | Annx (prototype) |
|---|---|---|
| Purpose | The original case-centric MVP (ADD brief), which DEC-01 placed out of scope | The order-entry platform the specification describes (DEC-01) |
| Code | `backend/app` (API `/api/v1`, port 8000), `frontend/` (5173 / 8080 in Docker) | `backend/annx` (API `/api/annx/v1`, port 8100), `annx-web/` (5273) |
| Database | `lifeannx.db` / Postgres `lifeannx`; schema made by `create_all` at start-up | `annx_dev.db` / Postgres `annx_dev`; schema made only by 10 reversible Alembic migrations |
| Shared | — | Uses LifeAnnx's core read-only: database base and types, errors, users and API keys, bearer authentication, the audit hash chain, the rules engine, AI masking, provider and verdict patterns, UI components and styles. **No file under `backend/app` or `frontend/` was changed** |
| Tests | 159 backend, frontend, LifeAnnx e2e | 212 backend, 49 web, 1 end-to-end |

Because Annx already runs on LifeAnnx's own tenants, users, keys and audit tables (created from the LifeAnnx models),
the two can be joined without converting data formats.

## 2. Decisions needed before any integration work

| # | Decision | Options | Recommendation |
|---|---|---|---|
| I-1 | Confirm the provisional defaults | Accept, change, or replace each of PD-01…PD-27 with the business owners | Review them in one session with product, compliance and operations; record outcomes as DEC-nn in the specification |
| I-2 | What happens to LifeAnnx's case modules (cases, readiness rules, best-interest review, integrations) | (a) retire them, (b) keep them beside Annx, (c) fold useful parts into Annx | (a) or (c): DEC-01 put the case-centric scope out; keep their tests until removal is approved |
| I-3 | One application or two | (a) mount Annx inside the LifeAnnx API and web app, (b) keep two deployables | (a): one sign-in, one audit chain view, one deployment |
| I-4 | Schema management | (a) Alembic for everything, (b) keep `create_all` for LifeAnnx | (a): production needs reviewed, reversible migrations; Annx's ten are the starting point |
| I-5 | API paths | Keep `/api/annx/v1`, or move to `/api/v1/...` | Keep `/api/annx/v1` during transition, add `/api/v1` aliases later |

## 3. Proposed steps (each one a separate change, reviewed and approved)

1. **Freeze and tag.** Tag the current state; run every suite (LifeAnnx and Annx) and keep the report.
2. **Adopt Alembic for LifeAnnx.** Add a baseline migration that matches today's LifeAnnx schema exactly (verified by
   comparing the generated schema with `create_all`), so existing databases are stamped, not rebuilt. Replace the
   start-up `create_all` with a schema-version check, as Annx does. *Gate:* LifeAnnx tests pass on SQLite and Postgres.
3. **Join the migration histories.** Make Annx's migrations a branch that depends on the LifeAnnx baseline (Annx's 0001
   currently creates the core tables itself; it becomes a no-op on a LifeAnnx database). *Gate:* upgrade and
   downgrade on a copy of a LifeAnnx development database with data.
4. **Mount the Annx API in the LifeAnnx app** (`include_router` under `/api/annx/v1`), sharing one settings object and
   one database; remove the separate Annx start-up path only after this works. Replace the development-database guard
   with the normal environment configuration. *Gate:* both test suites run against the one app.
5. **Merge the web apps.** Move `annx-web/src/pages` into `frontend/` routes behind the same role-based navigation;
   drop the `@lifeannx` alias. *Gate:* both web test suites and both end-to-end tests pass.
6. **Production hardening** (not prototype work; each needs its own design): SSO/MFA sign-in (LA-ACC-01…05), database
   row-level security (LA-ACC-08), durable job queue and scheduler for AI, transmission and alerts (LA-AI-07,
   LA-TRN-05, LA-NTF-03), real email, object storage for files, field encryption, idempotency on every write
   (LA-ADM-02), DTCC connectivity (Q-06), carrier profile format (Q-03), signature step (Q-05), reject correction path
   (G-13), and a real-model evaluation before setting `ANNX_AI_PROVIDER=anthropic`.
7. **Retire or fold** LifeAnnx's case modules per I-2, with their own migration and approval.

## 4. Risks and how to contain them

| Risk | Containment |
|---|---|
| Provisional defaults shipped as if they were confirmed rules | Step 1 gate: no integration until I-1 is closed; defaults are labelled in code and screens |
| Baseline migration differs from real LifeAnnx databases | Compare schemas automatically; test on copies of real development databases first |
| Two audit chains per tenant after joining | They already share one table and chain per tenant; verify the chain before and after each step |
| Shared-core changes break Annx | Annx imports only listed modules; both suites run on every change |
| Data loss | No data conversion is needed; every migration is reversible and tested up and down on seeded data |

## 5. Rollback

Every step is a separate change with a reversible migration. Until step 4 is approved, Annx can be removed by deleting
`backend/annx`, `annx-web`, `e2e/annx*` and the `annx_*` tables, with no effect on LifeAnnx.
