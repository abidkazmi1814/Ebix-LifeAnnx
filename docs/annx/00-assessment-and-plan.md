# Annx — Phase 1 assessment and implementation plan

**Product:** Annx, an annuity business prototype within the LifeAnnx product family · **Date:** 2026-10-27 ·
**Status:** for approval — no Annx code has been written.

Annx is a standalone, locally runnable prototype of the annuity order-entry workflow. It stays separate from the
LifeAnnx application until it is tested, validated and explicitly approved for integration.

---

## 1. What was inspected (verified, not assumed)

| Area | Finding | Evidence |
|---|---|---|
| Repository | Monorepo `D:\Cloude\LifeAnnx`: `backend/`, `frontend/`, `e2e/`, `docs/`, Docker, CI, Makefile. Git initialised but **no commits**; everything untracked | `git status`, `git log` |
| Backend | Python 3.12.10, FastAPI 0.162, SQLAlchemy 2.1, Pydantic 2.14; modular monolith with modules `identity`, `audit`, `cases`, `rules`, `review`, `ai`, `integrations` | `backend/app/modules/*` |
| API | 44 operations on 36 paths under `/api/v1` (me, users, cases, rule-sets, bi-reviews, ai/jobs, integrations, audit) | OpenAPI document |
| Database | 16 tables: `tenants, users, api_keys, audit_events, cases, case_events, requirements, tasks, rule_sets, rules, rule_runs, bi_reviews, ai_jobs, import_batches, inbound_events, dead_letters`. Every business table has `tenant_id`; lookups go through `get_scoped(…, tenant_id)` | `backend/app` models |
| Schema management | **No migrations** — tables are created at startup (`create_all`) | `app/core/db.py`, README "Not yet built" |
| Database instances | (1) SQLite `backend/lifeannx.db` — local dev, 2 tenants, 11 users, 0 cases. (2) Postgres 16 dev volume `lifeannx_pgdata` from docker compose — **containers currently stopped**. **No production database exists anywhere.** An unrelated container `smcc-postgres` (port 5433) is running; it belongs to another project and will not be touched | `sqlite3`, `docker ps`, `docker volume ls` |
| Authentication | Development bearer API keys (stored as SHA-256), behind an `AuthProvider` interface intended for SSO later | `app/modules/identity` |
| Authorization | Four fixed roles (advisor, case_manager, reviewer, admin) → permission sets; advisors scoped to own cases; cross-tenant access returns 404 | `identity/permissions.py`, tests |
| Audit | Per-tenant hash-chained audit log with verify and CSV export | `app/modules/audit` |
| Rules engine | Deterministic JSON-logic subset, versioned rule sets, four-eyes activation | `app/modules/rules/engine.py` |
| AI | Model gateway (anthropic / offline / off), masking, versioned prompts, output validator, retry then rule-based fallback, async jobs, accept/dismiss | `app/modules/ai` |
| Frontend | React 18.3, TypeScript 5.6, Vite 5.4, React Router 6.28, plain CSS with design tokens (light/dark), components `Card, Badge, StatusBadge, SeverityBadge, ErrorBanner, Empty, useLoad, useAction, FindingsList, AIOutputCard, Timeline` | `frontend/src` |
| Tests (run today) | Backend **159 passed** (SQLite); frontend **18 passed** (Vitest). Postgres run and Playwright smoke passed yesterday; not re-run today | `pytest`, `vitest` output |
| Running services | User's own uvicorn on port 8000 (PID 62312, old code) — will not be touched. Ports 8100 and 5273 free | `netstat` |
| Existing Annx / AnnuityNet code | **None.** Only mentions are in `docs/specification` | `grep` |

## 2. Business reference

The file *Annx Platform Specification (AnnuityNet4 Baseline)* (.md, .pdf, .docx) is the **same document** as the
*LifeAnnx Platform Specification* Draft v1.0 analysed yesterday: identical text (the only differences are diagram
text and page-break artefacts). The Markdown copy contains the **full diagram source**.

Consequences:

- The business workflow specification already exists: [`docs/specification`](../specification/README.md) v0.3,
  with DEC-01 (LifeAnnx is the order-entry platform) and DEC-03 (MVP additions) applied. Annx implements it; it does
  not need a second business analysis.
- Gap G-01 changes: the AnnuityNet baseline is now confirmed to be this document, so "Existing" in the
  specification means "in the AnnuityNet4 baseline". No separate legacy guide is outstanding.
- The diagram source confirms or corrects reconstructions I made from the PDF (to apply in increment 0):

| Item | Specification said | Diagram source says | Action |
|---|---|---|---|
| Transaction state model (07 §2.1) | Reconstructed transitions | Same transitions; only `Transmitted` is drawn as terminal | Confirm A-03; drop added terminal arrows |
| Who employs users | `BUSINESS_UNIT employs APP_USER` | `PARTNER employs APP_USER` | Correct 07 §1.6 |
| Question mapping | `NAMED_ITEM mapped_by QUESTION_MAPPING` | `QUESTION mapped_by QUESTION_MAPPING` | Correct 07 §1.6 |
| Forms | `PRODUCT_PROFILE }o--o{ FORM_DEFINITION` | `PRODUCT_PROFILE ||--o{ FORM_DEFINITION` | Correct 07 §1.6 |
| Product selection | Restrictions apply at selection (`[Derived]`) | Diagram shows restrictions (D3) feeding step 4.1 | Confirm BR-TXN-01 |
| In-force prefill | In-force data prefills subsequent premium | Diagram shows D5 feeding capture (P4) | Confirm |

## 3. Workflow coverage for the requested Annx areas

Status is taken from the specification; nothing unsupported is invented. **Documented** = in the baseline;
**Proposed** = enhancement the baseline proposes; **Not in baseline** = would be a new, labelled enhancement and
needs your decision.

| Requested area | Status | Annx prototype treatment | Spec reference |
|---|---|---|---|
| Annuity products and carrier management | Documented | Carrier profile upload, validation, deployment, activation (now or scheduled), promotion, status history; distributor shelf | PF-02, PF-03; LA-PRD, LA-SHF |
| Advisors, distributors, client management | Documented (organization, users, roles, hierarchy; parties on the application) · **Not in baseline** (client records as a separate CRM, advisor licensing) | Partners, business units, users, roles from actions; parties captured on transactions | PF-01; LA-ACC; G-11 |
| Application creation, preparation, submission | Documented | Wizard, save progress, validate, documents, submit with confirmation number | PF-08–PF-10 |
| Suitability and compliance reviews | Documented | Scored suitability questions, AutoFail/Warning, review stop, approve/decline/close, AI documentation review | PF-06, PF-11; LA-QST, LA-REV, LA-AI-02 |
| Document collection, outstanding requirements | Documented (generated documents, attachments with completion status) · **Not in baseline** (carrier outstanding requirements) | Documents and attachments; carrier requirements shown as not supported | LA-DOC; G-12 |
| Case assignments, status transitions, task management | Documented (status transitions, review routing) · **Not in baseline** (case assignment, task management) | State machine and review queue; tasks only if you approve them as an enhancement (decision D-A3) | 07 §2.1; LA-REV |
| Carrier processing and application tracking | Documented (transmission, rejects, Status of Business) · Behaviour of rejects undefined (G-13) | Simulated DTCC file output; simulated reject import with provisional handling (PD-07) | PF-13; LA-TRN |
| Policy issuance and servicing | **Not in baseline** (issuance, delivery); subsequent premium is Phase 2; maintenance `[TBD]` | Not built in the first prototype; shown as out of scope | LC-09, LC-10 |
| Reporting, audit history, dashboards | Documented (reports Phase 2; audit MVP) · Dashboard **not in baseline** as such | Audit view/verify/export; a dashboard built only from documented data (counts by status, review queue, rejects), labelled as a prototype view | LA-AUD, LA-RPT |

## 4. Proposed architecture (approved option: separate app, shared core)

```mermaid
flowchart LR
  subgraph Repo[LifeAnnx monorepo]
    subgraph LA[LifeAnnx app - unchanged]
      LAB[backend/app]
      LAF[frontend]
    end
    subgraph AX[Annx prototype - new]
      AXB[backend/annx - FastAPI app, port 8100]
      AXF[annx-web - React app, port 5273]
    end
    CORE[Shared LifeAnnx core: app.core db and errors, identity auth, audit chain, rules engine, AI gateway]
  end
  AXB --> CORE
  LAB --> CORE
  AXF -. reuses design tokens and UI components .-> LAF
  AXB --> DB[(Annx dev database: annx_dev - SQLite file or database on the dev Postgres)]
  LAB --> LDB[(LifeAnnx dev database - untouched)]
```

| Concern | Proposal |
|---|---|
| Backend | New package `backend/annx/` with its own `create_app()` mounted at **`/api/annx/v1`** on **port 8100**. Imports LifeAnnx core read-only: `app.core` (database base, UTC timestamps, errors), identity (`users`, `api_keys`, bearer auth provider), audit (hash chain), rules engine, AI gateway. **No file under `backend/app` changes.** |
| Frontend | New Vite app `annx-web/` on **port 5273**, proxying `/api/annx` to 8100. Reuses LifeAnnx design tokens and UI components by importing them from `frontend/src` (read-only). `frontend/` does not change. |
| Database | Separate **development** database `annx_dev`: SQLite file `backend/annx_dev.db` by default, or a database named `annx_dev` on the existing docker-compose Postgres 16. It holds the **same LifeAnnx core tables** (tenants, users, api_keys, audit_events, ai_jobs — created from the LifeAnnx models, so the schema is equivalent) plus Annx tables prefixed `annx_`. It is a development copy, not a replacement for any LifeAnnx database. The existing `lifeannx.db` and `lifeannx_pgdata` data are not modified. |
| Migrations | Alembic, scoped to the Annx database only: incremental, reversible migrations (`upgrade` and `downgrade`) per increment. The LifeAnnx app keeps `create_all` until a separate decision |
| Tenancy and auth | Every Annx table carries `tenant_id` (= LifeAnnx tenant = SPEC "partner"); a new `annx_partner_profile` marks a tenant as carrier or distributor. Dev bearer keys as in LifeAnnx; roles composed of actions (`annx_role`, `annx_action`, `annx_user_role` per business unit) |
| Audit | Every configuration change, transaction action, AI output and decision written to the shared hash-chained audit log |
| Data | Synthetic seed data only (fictional carrier, distributor, products, people) |
| Production safety | No production systems exist; configuration refuses to start Annx against a database URL that is not explicitly marked development (`ANNX_ENV=dev` plus a database-name allow-list) |

## 5. Data model (Annx tables, first prototype)

Based on SPEC §8 and [07](../specification/07-data-and-state-models.md). All tables: `id`, `tenant_id`,
`created_at`.

| Group | Tables |
|---|---|
| Organization | `annx_partner_profile` (tenant → carrier/distributor), `annx_business_unit` (self-referencing hierarchy), `annx_action`, `annx_role`, `annx_role_action`, `annx_user_role` (user, role, business unit or all) |
| Products | `annx_profile_message`, `annx_product_profile` (code, version, status, scheduled activation, product rules), `annx_distributor_profile`, `annx_profile_link`, `annx_profile_status_history`, `annx_product_activation` (distributor, environment, correspondent, approved by/at) |
| Configuration | `annx_restriction` (level, type, values, effective date, version), `annx_question`, `annx_answer_option` (score, AutoFail/Warning flag), `annx_question_group` (threshold), `annx_review_stop` |
| Transactions | `annx_transaction` (type, status, confirmation number, rep, business unit, product, environment, data version, suitability score), `annx_tx_party`, `annx_tx_payment` (incl. 1035/replacement), `annx_tx_allocation`, `annx_tx_answer`, `annx_validation_run`, `annx_review_decision`, `annx_attachment`, `annx_document`, `annx_tx_event` (timeline) |
| Simulated integrations | `annx_outbound_file` (DTCC application file), `annx_inbound_file` + `annx_reject`, `annx_notification` (email outbox) |

## 6. API (prefix `/api/annx/v1`, following SPEC §9)

| Area | Endpoints |
|---|---|
| Identity | `GET /me`, `GET/POST /business-units`, `GET/POST /roles`, `GET /users` |
| Dashboard | `GET /dashboard` |
| Status of Business | `GET /transactions?status=&rep=&from=&to=&q=` |
| Transactions | `POST /transactions`, `GET/PATCH/DELETE /transactions/{id}`, `GET /transactions/{id}/timeline` |
| Validation and submission | `POST /transactions/{id}/validate`, `POST /transactions/{id}/submit` |
| Review | `GET /review-queue`, `POST /transactions/{id}/decisions` |
| Documents | `GET /transactions/{id}/documents`, `GET /documents/{id}`, `POST /transactions/{id}/attachments` |
| Products | `POST /profile-messages`, `GET /profile-messages[/{id}]`, `POST /product-profiles/{id}/activate`, `POST /product-profiles/{id}/promote` |
| Shelf | `GET /products?environment=`, `PUT /products/{id}/activation` |
| Restrictions | `GET/POST /restrictions`, `GET /restrictions/effective?product=`, `GET /restrictions/export` |
| Questions | `GET/POST /questions`, `GET/POST /review-stops` |
| Transmission (simulated) | `GET /outbound-files`, `POST /inbound-files` (reject upload) |
| Notifications (simulated) | `GET /notifications` |
| AI | `POST /transactions/{id}/ai/nigo-explanation`, `POST /transactions/{id}/ai/suitability-review`, `GET /jobs/{id}`, `POST /ai-outputs/{id}/actions` |
| Audit | `GET /audit`, `GET /audit/verify`, `GET /audit/export` |

## 7. Screens and navigation

| Screen | Roles | Purpose |
|---|---|---|
| Sign in | All | Pick a synthetic demo user (dev key) |
| Dashboard | All (content by role) | Counts by status, my pending work, review queue size, recent rejects, product activations pending |
| Status of Business | Rep, reviewer, admins | Search, filter, sort; columns persist; actions by role and status |
| New application wizard | Rep | Steps: state/carrier/product → plan and features → parties → payments (1035/replacement) → allocations → payout → authorizations → questions → producer and splits → review and validate |
| Transaction detail | Rep, reviewer | Summary, validation results with field links, documents and attachments, timeline, AI explanation, submit |
| Review queue and review | Reviewer | Read-only case, AI documentation review, approve/decline/close with comment |
| Product onboarding | Carrier analyst | Upload profile message, statuses, errors, activate/schedule/promote, blocking profile |
| Product shelf | Distributor product admin | On/off per environment and correspondent, approval date and user |
| Restrictions | Compliance admin | Create, effective view with inherited levels, history, export |
| Suitability questions and review stop | Compliance admin | Questions, answers with scores and flags, groups and thresholds |
| Transmission and rejects (simulated) | Operations, platform operator | Outbound files, reject upload |
| Notifications outbox (simulated) | Admins | Emails that would have been sent |
| Audit | Auditor, admins | View, verify, export |
| Organization | Firm admin | Business units, roles from actions, user assignments |

## 8. Build increments (each ends with tests and a check-in)

| # | Increment | Specification coverage |
|---|---|---|
| 0 | Scaffold Annx backend and web apps, dev-database guard, Alembic, seed, sign-in; apply the 07 corrections | LA-ACC (dev keys), NFR-03 |
| 1 | Organization: partners, business-unit hierarchy, roles from actions, scoping | LA-ACC-06, -07, -09; US-02, US-03 |
| 2 | Carrier product onboarding (synthetic JSON profile message format) | LA-PRD-01…09; US-11, US-12 |
| 3 | Distributor shelf and restrictions | LA-SHF, LA-RST; US-04, US-13, US-14 |
| 4 | Suitability questions, groups, review stop | LA-QST-05…09; US-17 |
| 5 | Transaction wizard, Status of Business, save progress, delete | LA-TXN, LA-SOB; US-03, US-04 |
| 6 | Validation, documents (pre-filled application, transaction detail report, suitability and disclosure PDFs), attachments | LA-VAL, LA-DOC-01…04; US-05 |
| 7 | Submission, review queue and decisions, email outbox, alerts, dashboard | LA-SUB, LA-REV, LA-NTF; US-07, US-08, US-10 |
| 8 | Simulated transmission and reject import | LA-TRN-01, -04, -05 |
| 9 | AI: NIGO explanation, suitability documentation review (offline provider by default) | LA-AI-01, -02, -06…12; US-06, US-09 |
| 10 | Audit screens, Playwright end-to-end test of the primary workflow, README, test report, integration plan | LA-AUD; US-20; deliverables 6–9 |

Phase 2 items (subsequent premium, carrier question approval, mapping, forms upload, reports) are not in the first
prototype.

## 9. Decisions needed before increment 0

| ID | Decision | Recommendation |
|---|---|---|
| D-A1 | Approve the architecture in section 4 (ports 8100/5273, `/api/annx/v1`, `annx_dev` database, Alembic for Annx only, read-only reuse of LifeAnnx core and UI) | Approve |
| D-A2 | Approve the provisional defaults in section 10 for undefined business rules — each configurable and labelled "prototype default" in the UI and docs | Approve |
| D-A3 | Case assignment and task management are not in the baseline. Build them as a labelled proposed enhancement, or leave them out | Leave out of the first prototype; revisit after testing |
| D-A4 | Apply the diagram-based corrections in section 2 to `docs/specification` | Approve (small, factual) |

## 10. Provisional defaults for undefined rules (D-A2)

These let the prototype run end to end. Each maps to an open item in the specification and must be confirmed before
production.

| ID | Open item | Prototype default |
|---|---|---|
| PD-01 | Status names after submission (DEC-04, Q-02) | Working model: Pending, Submitted, Under review, Transmitted, Closed, Deleted |
| PD-02 | Suitability score aggregation (G-28) | Group score = sum of chosen answers' scores; case score = sum of group scores |
| PD-03 | Threshold comparison (Q-28) | Route to review when a group score is **above** its threshold (US-08 wording) |
| PD-04 | Restriction precedence (G-27) | Cumulative: every applicable restriction at every level applies; the most restrictive result wins |
| PD-05 | Re-validation after edit (Q-23) | Any edit after validation requires validating again before submit |
| PD-06 | Confirmation number format (Q-24) | `AX-YYYY-NNNNNN`, as in the SPEC §9 example |
| PD-07 | Reject handling (G-13) | Reject is recorded on the transaction, shown on the timeline and dashboard, and the rep is notified; status stays Transmitted with a "Rejected by carrier" flag |
| PD-08 | Required attachments (Q-25) | Defined per product; an incomplete required attachment is a validation warning, not a blocker |
| PD-09 | Carrier profile message format (Q-03) | Synthetic JSON file standing in for ACORD; clearly labelled simulated |
| PD-10 | DTCC/NSCC files (Q-06) | Outbound file written to a local folder and listed in the app; no network calls |
| PD-11 | SSO (LA-ACC-04) and email (LA-NTF) | Dev bearer keys; emails stored in an outbox table, never sent |
| PD-12 | Restriction effective date (Q-26) | Date the transaction is validated |
| PD-13 | When a profile message is "Failed" vs "Accepted" (US-11 does not say) — *added in increment 2* | **Failed** when the file cannot be used at all (not JSON, wrong format or carrier code, not loaded into test, no profiles). Otherwise **Accepted**, with each profile Valid or Invalid; only valid profiles deploy |
| PD-14 | "Activate now" when no linked distributor profile is active — *added in increment 2* | The product becomes Scheduled for today and waits; the blocking profiles are shown (US-12); it activates automatically when a linked distributor profile is activated |
| PD-15 | Where carriers upload and how promotion copies profiles — *added in increment 2* | Messages load into **test** only. Promotion copies a deployed product profile and the distributor profiles it binds to into the next environment as **Ready**; each environment is activated separately (compare US-13) |
| PD-16 | Meaning of "correspondent" for activation (Q-22) — *added in increment 3* | Correspondent = business unit. A product is switched on or off per environment, firm-wide or for one business unit; a unit follows the nearest setting above it ("inherit" removes its own); nothing set means off. Switched by carrier product code — the carrier's active version is offered |
| PD-17 | Meaning of "automatic" activation (G-24) — *added in increment 3* | A per-environment firm setting, off by default. When on, a carrier product that becomes available and that the firm has never set is switched on firm-wide by the system ("System (automatic)" in history); a product the firm switched off stays off |
| PD-18 | Restriction values and targets (FR-13 names levels and types only) — *added in increment 3* | Availability restrictions block listed transaction types in listed states, for all products, one carrier or one product. Owner type, plan and payment list what is allowed; ages give a party with minimum and/or maximum; riders and programs list what is excluded; e-signature is allowed or not. Level and target are fixed per restriction; a change adds a version, effective today or later |
| PD-19 | Transaction types a carrier product allows — *added in increment 3* | The synthetic profile format carries none, so both MVP transaction types (new business, subsequent premium) are allowed by the carrier; firms narrow them with availability restrictions |
| PD-20 | How display and required conditions interact with scoring (FR-16 names the conditions only) — *added in increment 4* | Questions are taken in order (group, then question). A question hidden by its display condition is neither required nor scored, and any answer to it is ignored. A condition may use transaction facts (owner and annuitant age, state, premium, plan, product and transaction type) and answers to questions asked before it, checked when the question is saved |
| PD-21 | Wizard section fields (G-19: they come from the pilot carrier's profiles and forms) — *added in increment 5* | A synthetic field set per section (plan, features, parties, payments incl. 1035 exchanges and replacement, allocations and programs, payout, authorizations, client questions, producer and splits), stored as one JSON document on the transaction. Saving checks only shape and the product's rider and allocation codes, so progress can be saved at any point; completeness is checked at validation. Only the last four digits of a tax ID are collected. Product and state are fixed when the application is started |
| PD-22 | Who sees which transactions in Status of Business (FR-03 "limited by hierarchy and role") — *added in increment 5* | A user sees the transactions of the business units where they hold "View Status of Business" (that unit and below), and always their own. A sales rep holds it at their branch, so a rep sees the branch's cases. Alternative to confirm: reps see only their own cases. Edit and delete use the same unit scope and are offered only while Pending |
| PD-23 | Form-level checks and required attachments (G-19, Q-25: the sources list none) — *added in increment 6* | Validation adds a fourth source, `application`, for completeness: required entries (plan, owner, payment, payout option, signature date, disclosure), totals of 100% (beneficiaries per kind, allocations, producer splits), replacement and exchange details, no future signature date. A carrier rule whose data is not entered yet is skipped (the missing entry is reported instead). Required attachments follow the application: client identification always; replacement form when replacing; transfer paperwork for a 1035 exchange, transfer or rollover; certificate of trust for a trust owner. A missing one is a warning (PD-08) |
| PD-24 | Review details the sources leave open (Q-21 and around) — *added in increment 7* | A decline or close needs a comment; approve may have none. Nobody can decide a case they wrote or submitted. A declined case must be validated again before resubmitting, and keeps its confirmation number. Approved and not-reviewed cases wait as Submitted for transmission (increment 8). Close ends the case; the rep is told |
| PD-25 | Who receives notifications and when (G-25) — *added in increment 7* | Arrival email: everyone who can work the review queue for the case's business unit. Approve, decline and close emails: the rep who submitted. Product-shelf, restriction and client-question change alerts: everyone in the firm who can create transactions (not the person who made the change). Pending-review alert: the stop's reviewers once a case has waited 24 hours, then once a day. All go to the in-app outbox (PD-11) |
| PD-26 | How the simulated DTCC exchange runs (Q-06, G-13) — *added in increment 8* | The platform operator runs a transmission batch: every Submitted new-business case of every distributor goes into one synthetic JSON file (`annx.dtcc_application.v1`) per distributor and carrier, written to `<outbox_dir>/dtcc` and kept in the app; the cases become Transmitted at once (no acknowledgement file). Reject files (`annx.dtcc_reject.v1`) are uploaded by the operator; each record names the distributor code and confirmation number and is applied only to a Transmitted case not already rejected; anything else is listed as a problem on the file. Transmission failure (EX-18) and the correction path after a reject (G-13) are not simulated |
| PD-27 | What the AI functions use and how they behave (SPEC §11 describes them only in outline) — *added in increment 9* | Provider `offline` (deterministic, no network) by default; `off` and `anthropic` are settings. The NIGO explanation covers every error and warning of the latest validation, names an owner per fix (client for party, payment, question, authorization and attachment items; compliance for firm restrictions; rep otherwise) and drafts a client note. The documentation review rates the file Strong, Adequate or Weak against a fixed checklist — DOC-AUTOFAIL, DOC-WARNING-ANSWERS, DOC-ATTACHMENTS, DOC-REPLACEMENT, DOC-SENIOR — and asks the reviewer's questions; it gives no verdict. Accepting or dismissing an output is recorded but blocks nothing; the job runs after the request returns and the screen polls it |

## 11. Risks

| Risk | Mitigation |
|---|---|
| Provisional defaults are mistaken for confirmed rules | Labelled in UI and docs; listed in the test report |
| Shared-core imports couple Annx to LifeAnnx internals | Import only service functions and models listed in section 4; contract tests in Annx |
| Two apps on one machine confuse ports or databases | Distinct ports, API prefix and database; startup guard; README |
| Prototype scope grows into Phase 2 | Increments limited to section 8; Phase 2 listed as out of scope |
| SQLite differs from Postgres | Run the Annx test suite on both, as LifeAnnx does |
