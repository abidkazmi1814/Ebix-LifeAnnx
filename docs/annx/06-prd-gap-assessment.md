# LifeAnnx PRD Gap Assessment

Reference: LifeAnnx DFD & PRD v0.1 (draft, 28 Oct 2026) · Codebase: main @ 46985b1 · Assessed: 28 Oct 2026 · Environment: development only · No code changed.

Published page (same content, filterable matrix): https://claude.ai/artifact/EvYc54nb6HyxJwAmj3DPdx

## 1. Summary

The PRD describes a generic, authenticated "new application" workflow: sign in, a record workspace, product selection, a multi-step form, validation, submission to a downstream processing service with outcome handling, a separate management (configuration) tool, and audit. It was reconstructed from sampled frames of a 69.5-minute walkthrough video, and it marks most requirements as proposed or to be confirmed.

Measured against the current Ebix LifeAnnx platform, the core journey exists and is tested **for the Annuity business (Annx)**: sign-in, workspace, product selection from active configuration, a guided multi-step application, server-side validation, idempotent submission, review, a simulated transmission with carrier rejects, configuration tools and a hash-chained audit trail. **The Life business (LifeAnnx) has no new-application capture screen**; its cases arrive through a partner integration or the API, and its product types are a fixed list rather than configuration.

The largest gaps are not screens but platform capabilities: a real downstream processing integration (today simulated), correlation IDs and observability, an explicit integration-failure outcome and recovery path, MFA and a configured SSO provider, and the non-functional baseline (TLS, encryption at rest, backup and recovery, accessibility and performance evidence). Several PRD items cannot be graded until the product owner answers which line of business the PRD describes and what the "Life/AC Management Tool" manages.

No screen was found that is shown but not connected to working functionality. The nearest case is the "Sign in with SSO" button: the SSO flow is built and tested against a fake provider, but the button stays disabled, with an explanation, until a real provider is configured (INT-01).

| Status | Requirements |
|---|---|
| Traced | 90 |
| Implemented | 38 |
| Partial | 39 |
| UI only | 0 |
| Missing | 9 |
| Inconsistent | 2 |
| Needs decision | 2 |
| P0 items not yet implemented | 7 |

## 2. Scope, method and status definitions

**Assessed application.** The unified Ebix LifeAnnx platform as it runs today on one sign-in: the **Life** business (the existing LifeAnnx case modules in `backend/app` and `frontend/src`, hosted at `/admin/lifeannx` and `/api/v1`) and the **Annuity** business (Annx in `backend/annx` and `annx-web`, at `/admin/annx` and `/api/annx/v1`). Each requirement is mapped to whichever business implements it.

**Evidence.** Code inspection of routes, components, APIs, models and migrations, plus the automated suites that were executed on this codebase: Annx backend 257 passed, LifeAnnx backend 159, annx-web 69, LifeAnnx web 18, Annx end-to-end 5 (five runs under load), LifeAnnx end-to-end 1. Browser checks were done during the unified-platform increments. A requirement is never marked Implemented without a named test or code location.

- **Implemented** built, wired end to end, and covered by an automated test.
- **Partial** built with a stated limit, or built for one business only.
- **UI only** visible in the interface but not functionally connected.
- **Missing** not built.
- **Inconsistent** built, but differs from what the PRD states.
- **Needs decision** cannot be graded until the product owner clarifies the PRD.

**Priority.** **P0** blocks the core journey, security or data integrity · **P1** needed before a pilot · **P2** improves quality or operations · **P3** later or optional.

**IDs.** FR and AC IDs are the PRD's own. The PRD leaves business rules, the status model, data dictionary, DFD elements, integrations, non-functional requirements, edge cases and analytics unnumbered; they are numbered here (BR, SM, DD, DFD, INT, NFR, EC, AN) in the PRD's order so they can be traced.

## 3. Ambiguities for the product owner

These block a final grade or a build decision. Nothing in this assessment assumes an answer. Answers received are marked resolved.

1. **Which product is this? Resolved 28 Oct 2026:** the system in the PRD's context diagram is **LifeAnnx** (the diagram's earlier label is replaced by LifeAnnx), so the PRD describes this platform. What the name stands for (the PRD's own open question 1) remains open.
2. **Which line of business does "New Application" cover?** The visible journey (product choice, multi-step form, validation, submission, processing error) matches the Annuity order-entry flow already built. The Life business has no capture screen. If the PRD means life new business, a life capture module is a P0 gap; if it means annuity, it is largely met.
3. **What does the "Life/AC Management Tool" manage?** Today's configuration tools are Products (carrier profiles), Shelf, Restrictions, Suitability, Organization and Rules. The PRD's tool may be one of these or a new entity.
4. **Which status model wins?** The PRD proposes Draft · Validation Failed · Ready to Submit · Submitted · Processing · Completed · Failed · Cancelled. Annx uses the approved AnnuityNet-based model (pending, submitted, under review, transmitted, closed, deleted, plus a rejected flag; PD-01). LifeAnnx uses its own case statuses. Renaming would change approved behaviour; a display mapping would not.
5. **Must validation block moving between steps?** FR-008 says "before allowing progression or submission". Today users may move freely between saved sections and validation blocks only submission.
6. **Autosave, unsaved-change warnings, resume-later and concurrent edits** (PRD question 11): decide the expected behaviour.
7. **Downstream processing:** the protocol, payload schema, authentication, timeouts, retry policy and error catalogue (PRD section 12). Today the transmission is simulated as a batch file.
8. **Identity:** local login, SSO or both, and whether MFA is required.
9. **Recovery after a carrier rejection:** correct and resubmit the same application, or start a new one. Today a rejected case stays Transmitted with a flag (PD-07).
10. **Which document wins when they conflict:** this PRD v0.1, the business specification v0.4 (`docs/specification`), or the approved prototype decisions (PD-01 to PD-27, D-1 to D-4)?
11. **Standards to meet:** retention, privacy, accessibility (WCAG 2.2 AA is "subject to compliance requirements"), performance (3 s is "proposed"), availability, RPO and RTO.

## 4. Requirement traceability matrix

### Functional requirements (PRD section 6)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| FR-001 | Authorized user enters credentials and submits a login request. | Sign-in page /login (annx-web pages/login); POST /api/annx/v1/auth/login | Implemented | None for local login. Login method (local, SSO, both) still open in the PRD. | Entry to every journey. | P0 | None. | Identity decision (question 8). | Exists: test_auth (24), e2e sign-in.spec and platform.spec. |
| FR-002 | Secure session after login; clear error on failure. | Server sessions annx_s_… stored as SHA-256 hashes; idle 20 min, absolute 8 h; lockout after 5 failures; generic error text | Implemented | Hosted LifeAnnx pages do not return to sign-in when the session expires (tracked as EC-01). | Session security. | P0 | None for this row. | — | Exists: test_auth (expiry, lockout, sign-out revocation), e2e sign-in.spec. |
| FR-003 | Workspace with record list and actions by permission. | Selection page; Annuity: Status of Business; Life: life dashboard and case list; menus by action/permission | Implemented | Column set and toolbar actions are to be confirmed by the PRD. | Daily work entry point. | P1 | Confirm columns and actions with the product owner. | Question 4 (field inventory). | Exists: nav.test, platform.test, e2e platform.spec. |
| FR-004 | Tabular record list; select a record for action. | Annuity: Status of Business table with chosen columns saved per user; Life: Cases table | Implemented | PRD columns and row actions unconfirmed. | Findability. | P2 | Adjust columns after confirmation. | Question 4. | Exists: transactions.test, e2e workflow.spec. |
| FR-005 | Authorized user starts a new application from the workspace. | Annuity: New application → POST /api/annx/v1/transactions (Idempotency-Key). Life: no screen; POST /api/v1/cases and partner upsert exist | Partial | Life business has no new-application screen. | If the PRD targets life, the core journey is missing for life. | P0 | Life capture screen on the existing create API (module M1), only if confirmed. | Question 2; FR-006 life catalogue. | Annuity exists (test_transactions, e2e workflow). New: Playwright life capture creates a draft with a stable ID. |
| FR-006 | Valid product choices; selection stored on the draft. | Annuity: products from carrier profiles switched on in the firm shelf for the state; transaction pins product_profile_id and product_version. Life: product type from a fixed server list | Partial | Life product choices are a fixed list, not configuration. | Product changes for life need code changes. | P1 | Configurable life product catalogue (annx_life_product) if M1 is confirmed. | Question 2. | Annuity exists (test_shelf, test_transactions). New: life catalogue tests. |
| FR-007 | Logical steps with progress and back/continue navigation. | Annuity wizard: numbered steps, ✓ when saved, Save and continue, any saved step can be reopened, resume at last section. Life: none | Partial | No explicit Back button (the step list serves); no guided form for life. | Usability of long applications. | P2 | Add Back next to Save and continue if wanted; life steps with M1. | Question 2. | Exists: e2e workflow.spec. New: keyboard navigation through steps. |
| FR-008 | Validate required fields, formats and conditional rules before progression or submission. | Server validation engine (carrier, firm restriction, suitability rules) with field and section links; submission refused until validation passes. Life: NIGO readiness rules | Inconsistent | Validation blocks submission, not progression between steps. | PRD wording may expect step blocking. | P1 | Step-level checks only if the product owner wants them (question 5). | Question 5; rule catalogue. | Exists: test_validation (sources, determinism, warnings). New if decided: step gate tests. |
| FR-009 | Preserve data between steps; define draft save behavior. | Each section saved on the server; data_version; resume at last section; drafts listed as pending | Partial | Unsaved edits in the current step are lost without a warning on section switch, refresh or leave; no autosave. | Lost data and rework. | P1 | Unsaved-change guard or autosave (module M5). | Question 6. | Exists: test_transactions, e2e. New: Vitest guard test; Playwright refresh test. |
| FR-010 | Send a complete application to the processing component and show the outcome. | Annuity: submit → review stop or submitted → operator transmission writes a DTCC-style file to a local outbox → transmitted; reject import. Life: case submit; carrier status by import | Partial | Destination is simulated; no real processing API. | Cannot go live without the real integration. | P0 | Downstream adapter, contract, jobs and retries (module M2). | Downstream specs (question 7). | Simulation exists (test_transmission, e2e workflow). New: contract tests with mock and sandbox. |
| FR-011 | Distinguish success, in progress, validation failure, and system/integration failure. | Validation panel (failed/passed); statuses pending, submitted, under review, transmitted, closed; rejected flag; inbound file failed status | Partial | No outcome for a failed transmission attempt; a failed run is only an HTTP error. | Users and operators cannot see or retry integration failures. | P1 | Integration-failure state with retry (modules M2, M3). | Status model decision (question 4). | New: tests for timeout, server error and malformed responses. |
| FR-012 | Readable error summary, keep safe input, offer retry or correction. | Validation errors with source and link to the section; saved input kept; declined at review → back to the rep to fix and resubmit | Partial | No correct-and-resubmit path after a carrier rejection (PD-07); no retry of a failed transmission. | Rejected business has no in-system recovery. | P1 | Resubmit after rejection (module M6) and transmission retry (M2). | Question 9. | Exists: test_review (return and resubmit). New: reject → correct → resubmit test. |
| FR-013 | Management tool: start a new configurable record with dropdowns and fields. | Products, Shelf, Restrictions, Suitability, Organization (Annx); Rules (LifeAnnx) | Needs decision | The PRD's entity is unknown. | Risk of building a duplicate tool. | P2 | Decide after question 3. | Question 3. | Existing tools tested (test_products, test_shelf, test_suitability, LifeAnnx rules). |
| FR-014 | Validate configuration; prevent incomplete or conflicting configuration. | Carrier profile validation with messages; restrictions report levels that allow nothing; rule logic validated; LifeAnnx rule sets need a second admin to activate | Implemented | Applies to existing tools; the PRD tool's rules are unknown. | Bad configuration reaching users. | P2 | None for existing tools. | Question 3. | Exists: test_products, test_shelf, test_suitability, LifeAnnx rules tests. |
| FR-015 | Find records with filters or search. | Annuity: search, rep, dates, statuses, rejected only, saved columns. Life: search by case number or partner reference (API also filters status and product) | Implemented | Life screen does not expose the status and product filters the API has. | Minor for life. | P3 | Add life filters to the screen if wanted. | — | Exists: test_transactions (filters), LifeAnnx case tests. |
| FR-016 | Audit create, update, submit, status-change and admin actions with actor and time. | Hash-chained append-only audit for both businesses; Annx audit screen with filters, verify and CSV export; LifeAnnx audit page | Implemented | Events have no correlation ID or explicit outcome field (DD-05). | Support tracing. | P1 | Add correlation and outcome to the payload (Phase 1). | M4. | Exists: test_audit, test_acceptance (chains intact). |
| FR-017 | Role-based access to records, actions and configuration. | Annx actions per business unit and firm; LifeAnnx roles with own-case scope; per-user business access on every API | Implemented | Enforced in the API, not by database row-level security. | Defence in depth. | P2 | Optional row-level security when moving to Postgres. | Database platform decision. | Exists: permission tests in every module, test_platform, e2e platform.spec. |
| FR-018 | Show progress on long requests; prevent duplicate submission. | Buttons disabled while busy; Idempotency-Key on create and submit with a unique index; status guards | Implemented | Life case create through POST /cases has no key (the partner upsert is idempotent). | Duplicates only through direct API use. | P3 | Optional key on life create with M1. | — | Exists: test_review (repeated submit), test_transactions (repeated create). |

### Business rules (PRD section 11)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| BR-01 | Only authenticated users access protected data. | Bearer session or development key on every API; signed-out pages go to sign-in | Implemented | — | — | P0 | None. | — | Exists: test_foundation, e2e platform.spec (signed out → /login). |
| BR-02 | Authorize by role and by ownership or organizational scope. | Business units and firm scope (Annx); own cases for advisors (LifeAnnx); business access | Implemented | — | — | P0 | None. | — | Exists: scope tests in each module. |
| BR-03 | Product choices from active configuration, not hard-coded client values. | Annuity: shelf and carrier profiles. Life: fixed server list | Partial | Life list is code, not configuration. | Life product changes need releases. | P1 | Life catalogue with M1. | Question 2. | New: life catalogue tests. |
| BR-04 | Required and conditional fields driven by product configuration where feasible. | Products drive states, premium limits, allocations and rules; field list and required flags coded in WizardSections and the engine | Partial | Field requirements are not configured per product. | New product variants may need code. | P2 | Field configuration (module M10) if confirmed. | Question 4. | New: per-product field tests. |
| BR-05 | Validate on the server even with client checks. | All validation runs in the API | Implemented | — | — | P0 | None. | — | Exists: test_validation via API calls. |
| BR-06 | No duplicate applications on double click or retry after timeout. | Idempotency keys on create and submit (annuity); idempotent partner upsert (life) | Implemented | Concurrent duplicate requests are not tested. | Rare duplicates. | P2 | Add a concurrency test. | — | Exists: repeated-key tests. New: parallel request test. |
| BR-07 | Stable application ID; correlate submission attempts with downstream responses. | UUID plus confirmation number AX-YYYY-NNNNNN; outbound file on the transaction; rejects matched by confirmation number | Partial | No per-attempt record or correlation ID. | Hard to reconcile failures. | P1 | annx_submission_attempt and correlation IDs (M4). | — | New: attempts recorded for each submit and transmission. |
| BR-08 | Record status transitions and who or what caused them. | Transaction history events with actor; LifeAnnx case events; audit | Implemented | — | — | P1 | None. | — | Exists: test_transactions (timeline), test_transmission. |
| BR-09 | Version configuration; changes do not alter submitted records. | Carrier profiles versioned with effective dates; transaction pins product version; validation records rule versions; restrictions end-dated, not edited; LifeAnnx rule set versions | Implemented | — | — | P1 | None. | — | Exists: test_products, test_validation (rule_versions), test_shelf. |
| BR-10 | Errors give the next action without credentials, personal data or stack traces. | Domain errors return code and message; unexpected errors return a plain 500 | Partial | No support reference (correlation ID) on errors. | Support cannot trace a user's error. | P1 | Correlation reference in error bodies (M4). | — | New: forced-failure test asserts no trace and a reference. |

### Status model (PRD section 10)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| SM-01 | Draft, Validation Failed, Ready to Submit, Submitted, Processing, Completed, Failed, Cancelled. | Annx: pending, submitted, under review, transmitted, closed, deleted, rejected flag; validation state shown apart. LifeAnnx: draft, submitted, in underwriting, NIGO, approved, issued, declined, withdrawn | Inconsistent | Names and states differ; no Processing or Failed state for integration. | Reports and users may expect PRD terms. | P1 | Agree a mapping; add display labels first; add a failure state with M2 (module M3). | Question 4. | New: mapping tests per status; UI labels. |

### Data dictionary (PRD section 9)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| DD-01 | application_id, product_id, status, submission_reference. | Transaction UUID, product_profile_id and product_version, status, confirmation_number, outbound_file_id | Implemented | Life product reference is a type, not an ID. | — | P2 | With M1. | Question 2. | Exists: model and tests. |
| DD-02 | created_by/created_at, updated_by/updated_at. | rep and created_at; updated_at; editor only in history events | Partial | No updated_by on the record. | Audit questions need the history. | P3 | Add updated_by column. | — | New: column set on every save. |
| DD-03 | correlation_id linking logs and integration events. | None | Missing | Not stored or logged. | Tracing across systems impossible. | P1 | Correlation middleware and storage (M4). | — | New: ID present in response, log, audit and attempt. |
| DD-04 | configuration_id and version. | Profile versions; rule set versions; restriction effective dates | Implemented | — | — | P2 | None. | — | Exists. |
| DD-05 | Audit event: event_id, actor_id, action, entity_id, timestamp. | audit_events with seq, hash chain, actor, action, entity, time, payload | Implemented | No outcome or correlation field. | — | P2 | Payload keys (no schema change). | — | Exists: test_audit. |

### Data flow diagram processes and stores (PRD section 8)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| DFD-P1 | 1.0 Authenticate user with the identity provider. | Local password and OIDC SSO | Partial | SSO provider not configured; no MFA. | — | P1 | Configure provider; MFA (M7). | Question 8. | Exists: fake identity provider tests. |
| DFD-P2 | 2.0 Load workspace and retrieve records (D1). | Selection page, dashboards, record lists | Implemented | — | — | P1 | None. | — | Exists. |
| DFD-P3 | 3.0 Create draft and select product (D2). | Annuity create with product from shelf | Partial | Life absent. | See FR-005. | P0 | M1 if confirmed. | Question 2. | See FR-005. |
| DFD-P4 | 4.0 Capture and validate data; errors to user; save draft. | Annuity wizard and validation | Implemented | Step blocking and unsaved warning (FR-008, FR-009). | — | P1 | See FR-008, FR-009. | Questions 5–6. | Exists. |
| DFD-P5 | 5.0 Submit and orchestrate processing with the downstream service. | Simulated transmission | Partial | Real downstream missing. | See FR-010. | P0 | M2. | Question 7. | See FR-010. |
| DFD-P6 | 6.0 Update status, display outcome, write audit. | Transmitted status, reject import, timeline, audit | Partial | No failure outcome for attempts. | See FR-011. | P1 | M2, M3. | Question 4. | See FR-011. |
| DFD-P7 | 7.0 Load existing configuration and dropdown options (D2). | Configuration tools load from the database | Implemented | PRD tool entity unknown. | — | P2 | — | Question 3. | Exists. |
| DFD-P8 | 8.0 Validate configuration. | See FR-014 | Implemented | — | — | P2 | — | — | See FR-014. |
| DFD-P9 | 9.0 Save configuration and audit it. | Configuration changes audited | Implemented | — | — | P2 | — | — | Exists: audit tests in products, shelf, suitability. |
| DFD-D1 | D1 Business records. | annx_transaction (+ history, documents, attachments); cases, requirements, tasks | Implemented | Retention owner unknown. | — | P2 | Retention rules (NFR-02). | Question 10. | Exists. |
| DFD-D2 | D2 Product and workflow configuration. | Carrier profiles, shelf, restrictions, suitability, rule sets | Partial | Form field configuration not stored (BR-04). | — | P2 | M10 if confirmed. | — | — |
| DFD-D3 | D3 Audit events. | audit_events, hash-chained per organization | Implemented | — | — | P1 | — | — | Exists. |
| DFD-D4 | D4 Identity and role mapping. | users, annx_user_auth, annx_session, roles and assignments, annx_business_access | Implemented | External identity reference only via SSO email match. | — | P2 | Store the provider subject when SSO is configured. | Question 8. | Exists: test_auth, test_platform. |

### Integrations (PRD section 12)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| INT-01 | Identity provider: SSO or local, MFA, logout, timeout, password policy, provisioning. | Local login with policy, lockout, reset, history; OIDC SSO built; provisioning by CLI | Partial | No provider configured; no MFA; no self-service provisioning. | Enterprise sign-in not ready. | P1 | Provider details; MFA (M7). | Question 8; provider credentials. | Exists: test_auth. New: MFA tests. |
| INT-02 | Processing endpoint: protocol, schema, auth, timeouts, retry, idempotency, error mapping. | Simulated batch file and reject import | Missing | No real endpoint or contract. | Go-live blocker. | P0 | M2. | Question 7; vendor specs. | New: contract tests. |
| INT-03 | Configuration source. | Database, carrier profile upload | Implemented | Source of truth to confirm. | — | P2 | — | — | Exists: test_products. |
| INT-04 | Notification service (optional). | In-app notifications; email written as simulated messages | Partial | No real email delivery. | Reps miss alerts outside the app. | P2 | Mail provider if confirmed. | Decision on notifications. | Exists: test_review notifications. |
| INT-05 | Document service (optional). | PDF generation (pre-filled application, disclosures) and attachments | Implemented | Scope to confirm. | — | P3 | — | Question 6 of PRD (documents in scope). | Exists: test_validation (documents are PDFs). |

### Non-functional requirements (PRD section 13)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| NFR-01 | Security: TLS, encryption at rest, secrets, least privilege, server authorization, sessions. | Server authorization and sessions yes; secrets in ignored env files; local HTTP and SQLite | Partial | No TLS or encryption at rest configured. | Required before any shared environment. | P0 | Deployment configuration (Phase 6). | Hosting decision. | New: TLS and header checks in a staging environment. |
| NFR-02 | Privacy: minimum data, masking, access, retention, deletion. | Tax ID last four digits only; AI input masking; synthetic data | Partial | No retention or deletion rules. | Compliance exposure. | P1 | Retention policy and deletion job. | Question 10. | New: retention job tests. |
| NFR-03 | Performance: 3 s screen loads at agreed load (proposed). | — | Missing | Not measured. | Unknown. | P2 | Performance tests. | Target agreed. | New: k6 or Locust. |
| NFR-04 | Reliability: no silent data loss; safe, observable retries. | Saved sections; idempotent submit; transmission runs inside the request | Partial | No durable job queue or observable retries. | Lost or stuck processing. | P1 | annx_outbound_job (M2). | Question 7. | New: retry tests. |
| NFR-05 | Accessibility: WCAG 2.2 AA (target). | Labelled controls; keyboard focus styles | Missing | No audit or automated checks. | Possible non-compliance. | P2 | axe checks and a manual audit. | Question 10. | New: axe in Playwright. |
| NFR-06 | Compatibility: agreed browsers and widths. | Chromium end-to-end tests | Partial | Other browsers and phone width untested. | — | P2 | Playwright projects for more browsers. | Browser matrix agreed. | New. |
| NFR-07 | Observability: structured logs, correlation IDs, metrics, alerts. | Standard logging | Missing | All four missing. | Slow incident handling. | P1 | M4. | — | New. |
| NFR-08 | Auditability: searchable, attributable, no sensitive raw payloads in logs. | Audit search, filters, export; payloads hold names and codes, not full tax IDs | Implemented | — | — | P2 | — | — | Exists: test_audit. |
| NFR-09 | Maintainability: configuration-driven, documented APIs, automated tests. | OpenAPI at /docs; 509 automated tests across suites; docs/annx | Implemented | Field configuration (BR-04). | — | P3 | — | — | Exists. |
| NFR-10 | Recovery: backup, RPO, RTO, restore tests. | — | Missing | Not defined. | Data loss risk in any shared environment. | P1 | Backup and restore procedure with a drill. | Hosting decision. | New: restore drill. |

### Error, empty and edge cases (PRD section 14)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| EC-01 | Invalid credentials; expired or revoked session; unauthorized action. | Generic sign-in error, lockout, sign-in page on expiry (Annx pages), 403 everywhere | Partial | Hosted LifeAnnx pages stay on screen with errors after expiry. | Confusing for life users. | P1 | Session-expiry handling for hosted life pages. | — | Exists: test_auth. New: Playwright expiry on a life page. |
| EC-02 | No records; no matches; data service unavailable. | Empty states; error banner on failed loads | Implemented | — | — | P3 | — | — | Exists: component tests. |
| EC-03 | Missing required field, bad format, invalid dropdown value, conflicting configuration. | Server validation and 422 on bad values; restriction conflict detection | Implemented | — | — | P1 | — | — | Exists: test_validation, test_shelf. |
| EC-04 | Navigate back or refresh while editing. | Saved sections survive; unsaved edits lost | Partial | No warning. | Rework. | P1 | M5. | Question 6. | New. |
| EC-05 | Double submit; timeout after the downstream accepted. | Idempotent submit; downstream simulated | Partial | No reconciliation after a downstream timeout. | Possible duplicates at the carrier. | P1 | M2 reconciliation. | Question 7. | New: contract tests. |
| EC-06 | Downstream rejection, server error, malformed or no response. | Reject import; malformed files marked failed with problems | Partial | No handling for server error or no response. | — | P1 | M2. | Question 7. | Exists: test_transmission (malformed files). New: timeouts. |
| EC-07 | Configuration becomes inactive while a draft exists. | Restrictions re-checked at validation | Partial | No re-check found for a product switched off on the shelf after the draft started; no test. | A switched-off product could be submitted. | P1 | Shelf availability finding in validation (M13). | — | New: switch off, validate, expect an error. |
| EC-08 | Two users edit the same record. | Annx refuses stale saves (409); LifeAnnx updates last-write-wins | Partial | Life updates unprotected. | Silent overwrite of life data. | P2 | expected_version on life updates (needs approval to change LifeAnnx). | — | Exists for annuity. New for life. |
| EC-09 | Partial save or database failure; tell the user whether changes were saved. | One transaction per request; Saved time and version shown; error banner | Partial | No forced-failure test. | — | P2 | Add a test. | — | New: forced database error test. |
| EC-10 | Long-running request pending; user closes the browser and returns. | Statuses persist and show in Status of Business; AI jobs polled | Implemented | — | — | P3 | — | — | Exists: e2e workflow (operator, then rep sees status). |

### Analytics and monitoring (PRD section 16)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| AN-01 | Counts created, submitted, completed, failed, cancelled. | Dashboard status counts; Executive Overview | Partial | No funnel over time; no failed state. | — | P2 | Funnel endpoint (M8). | SM-01. | New. |
| AN-02 | Validation failure rates by step and field, without values. | — | Missing | Not collected. | Cannot target form fixes. | P2 | Aggregate from validation runs. | — | New. |
| AN-03 | Processing latency, error, timeout and retry rates. | — | Missing | Not collected. | — | P2 | With M2 and M4. | M2. | New. |
| AN-04 | Draft abandonment and median time to completion. | — | Missing | Not collected. | — | P3 | From history events. | — | New. |
| AN-05 | Configuration create and update events. | Audit events | Partial | No report. | — | P3 | Audit filter view exists; add a summary. | — | Exists: audit filters. |
| AN-06 | Correlation ID and searchable event history for support. | Audit search; transaction timeline | Partial | No correlation ID. | — | P1 | M4. | — | New. |

### Acceptance criteria (PRD section 15)

| PRD ID | Requirement | Existing module or screen | Status | Identified gap | Business impact | Priority | Required changes | Dependencies | Test and acceptance criteria |
|---|---|---|---|---|---|---|---|---|---|
| AC-01 | Valid credentials → authorized workspace. | Sign-in → selection page or the only business | Implemented | — | — | P0 | — | — | Exists: e2e platform.spec, sign-in.spec. |
| AC-02 | Invalid credentials → denied with a safe message. | Generic message; lockout | Implemented | — | — | P0 | — | — | Exists: test_auth, e2e sign-in.spec. |
| AC-03 | Start a new application → draft with a stable ID. | Annuity yes; life no screen | Partial | Life. | See FR-005. | P0 | M1 if confirmed. | Question 2. | Exists for annuity. |
| AC-04 | Product selection → applicable configured fields and options. | Allocations, limits and rules from the product profile | Partial | Field set not configured per product. | — | P2 | M10 if confirmed. | Question 4. | Exists: test_transactions (allocations). |
| AC-05 | Missing or invalid fields → field errors; invalid data not submitted. | Field-linked errors on validation; submit refused | Partial | Errors appear on validation, not on continue. | — | P1 | Per question 5. | Question 5. | Exists: test_validation. |
| AC-06 | Navigating between steps keeps entered data. | Saved sections | Implemented | Unsaved edits in the open step (FR-009). | — | P1 | M5. | — | Exists: e2e workflow. |
| AC-07 | Valid submit → submission event and meaningful status. | History event, confirmation number, status banner | Implemented | — | — | P0 | — | — | Exists: test_review, e2e workflow. |
| AC-08 | Timeout or retry → no duplicate downstream processing. | Idempotent submit; transmission sends each case once | Partial | Downstream reconciliation untested (simulated). | — | P1 | M2. | Question 7. | Exists: repeated-key test. New: contract tests. |
| AC-09 | Downstream failure → actionable error; record recoverable. | Reject flag, timeline, email | Partial | No recovery path; no failure state. | — | P1 | M3, M6. | Questions 4 and 9. | New. |
| AC-10 | Unauthorized restricted action or record → server denies. | 403 for actions, scopes and businesses | Implemented | — | — | P0 | — | — | Exists: module tests, test_platform, e2e platform.spec. |
| AC-11 | Critical event → audit entry with actor, time, entity, outcome. | Audit with actor, time, entity, action | Partial | No explicit outcome field. | — | P2 | Payload key. | — | Exists: test_audit. |
| AC-12 | Admin saves valid configuration → persisted and audited. | Existing configuration tools | Needs decision | PRD tool entity unknown; existing tools meet it. | — | P2 | Decide after question 3. | Question 3. | Exists for existing tools. |

## 5. Missing and partially implemented modules

| # | Module | Status | What exists today | What is missing | Traces to |
|---|---|---|---|---|---|
| M1 | Life new-business application capture | **Needs decision** | `POST /api/v1/cases` and the partner upsert `PUT /api/v1/integrations/cases/{ref}`; case list, detail, readiness checks, reviews | A "new case" screen, a configurable life product catalogue, guided capture steps. Required only if the PRD targets life (question 2) | FR-005, FR-006, FR-007, BR-03, AC-03, AC-04 |
| M2 | Downstream processing integration | **Partial** | Simulated transmission: operator runs a batch, a DTCC-style file is written to a local outbox, carrier reject files are imported and matched | A real adapter and contract, timeouts, retry policy, asynchronous jobs, reconciliation after timeout, callback or polling, contract tests | FR-010, FR-011, INT-02, EC-05, EC-06, AC-08, DFD-P5 |
| M3 | Outcome and status model alignment | **Inconsistent** | Annx statuses with a rejected flag; validation state shown separately; LifeAnnx case statuses | An agreed mapping to the PRD states, an explicit integration-failure state with retry, display labels | SM-01, FR-011, AC-09 |
| M4 | Correlation and observability | **Missing** | Standard Python logging; audit trail; dashboard counts | Correlation ID per request and per submission attempt, structured logs, latency and error metrics, alerts | DD-03, NFR-07, AN-03, AN-06, BR-07 |
| M5 | Draft safety in the wizard | **Partial** | Each section saved on the server, ✓ per saved step, resume at the last section, version conflict refused (409) | Warning or autosave for unsaved edits when switching section, refreshing or leaving; optional step-level blocking (question 5) | FR-009, EC-04, AC-06 |
| M6 | Recovery after carrier rejection | **Partial** | Rejected cases flagged, on the timeline, on the dashboard, rep emailed (simulated) | A correct-and-resubmit path once the rule is decided (question 9) | FR-012, AC-09 |
| M7 | Identity hardening | **Partial** | Password sign-in with policy, lockout, reset and history; OIDC SSO with PKCE built but no provider configured | MFA; provider configuration; LifeAnnx pages hosted in the platform do not return to sign-in when a session expires | INT-01, EC-01, FR-002 |
| M8 | Operational analytics | **Missing** | Role dashboards and the Executive Overview (counts) | Funnel (created, submitted, completed, failed, cancelled), validation failures by step and field, abandonment, time to complete | AN-01 to AN-05 |
| M9 | Non-functional baseline | **Missing** | Development databases with a guard; secrets in ignored env files; automated tests | TLS, encryption at rest, backup and restore with RPO/RTO, retention rules, accessibility audit, performance tests, browser matrix | NFR-01 to NFR-06, NFR-10 |
| M10 | Product-configured form fields | **Partial** | Carrier profiles drive products, states, premium limits, allocations and rules | Field list and required/conditional flags per product are coded in the wizard and engine, not configured | BR-04, AC-04, D2 |
| M11 | Management tool for the PRD's entity | **Needs decision** | Products, Shelf, Restrictions, Suitability, Organization (Annx); Rules with four-eyes activation (LifeAnnx) | Unknown until the entity is named (question 3) | FR-013, AC-12, DFD-P7 to P9 |
| M12 | Concurrency control on life cases | **Partial** | Annx refuses stale saves (409); LifeAnnx submission checks the readiness check is current | LifeAnnx case updates are last-write-wins. Changing this touches LifeAnnx code, which has been kept unchanged so far | EC-08 |
| M13 | Shelf switch-off re-check on drafts | **Partial** | Restrictions are re-evaluated at validation (`test_future_restriction_not_applied`) | No validation rule found that re-checks a product the firm switched off after the draft started; no test | EC-07 |

## 6. Prioritized implementation roadmap

Phases are ordered from lowest risk to highest. Each phase is additive and leaves current behaviour and data unchanged unless a product-owner decision says otherwise. LifeAnnx code (`backend/app`, `frontend`) stays unchanged except where a phase says so, and only with your approval.

### Phase 0 · Decisions and baseline

- **Modules and features:** Product-owner answers (section 3); status mapping decision; scope of life capture; update the stale requirement status document.
- **Frontend:** None.
- **Backend / API:** None.
- **Database migrations:** None.
- **Dependencies and risks:** Waiting on answers delays later phases.
- **Security:** —
- **Testing:** Review of decisions only.
- **Completion criteria:** Signed decisions for questions 1–11; 04-requirements-status.md corrected.

### Phase 1 · Additive hardening (P1, no behaviour change)

- **Modules and features:** Correlation IDs; structured logs; submission attempts; updated_by; shelf re-check on validation (M13); unsaved-change guard (M5); session expiry on hosted life pages.
- **Frontend:** Unsaved-change guard in the wizard; return to sign-in from life pages on 401.
- **Backend / API:** Correlation middleware and header; attempts endpoint; validation finding for switched-off products.
- **Database migrations:** annx_submission_attempt; annx_transaction.updated_by (both additive).
- **Dependencies and risks:** Shelf re-check can turn some drafts invalid at their next validation; announce it.
- **Security:** Correlation IDs must not carry personal data.
- **Testing:** New unit, API and Playwright tests; full regression; e2e under load.
- **Completion criteria:** Every response carries a correlation ID found in logs and audit; switched-off products fail validation; no unsaved edit lost without a warning.

### Phase 2 · Outcomes and identity (P1)

- **Modules and features:** Status display mapping (M3); integration-failure state; carrier-reject recovery (M6); MFA and SSO provider (M7).
- **Frontend:** Status labels; failure banner with retry; resubmit action; MFA enrolment and challenge.
- **Backend / API:** Resubmit endpoint; MFA endpoints; SSO configuration.
- **Database migrations:** annx_user_mfa.
- **Dependencies and risks:** Changing status meaning affects reports; use display labels first.
- **Security:** MFA secrets encrypted; recovery codes hashed; rate limits on challenges.
- **Testing:** MFA and SSO tests with the fake provider; reject-resubmit test; regression.
- **Completion criteria:** Every PRD outcome state is shown; a rejected case can be corrected and resubmitted; MFA required where configured.

### Phase 3 · Life capture (only if confirmed, P0 then)

- **Modules and features:** Life new-application screen and configurable life product catalogue (M1); optional life concurrency (M12).
- **Frontend:** Life new case and guided steps under /admin/lifeannx.
- **Backend / API:** life-products endpoint; reuse POST /api/v1/cases; expected_version on PATCH (LifeAnnx change, approval needed).
- **Database migrations:** annx_life_product.
- **Dependencies and risks:** Touches the life business; keep LifeAnnx code unchanged unless approved.
- **Security:** Same life access gate; field-level permissions per LifeAnnx role.
- **Testing:** API and Playwright life journey; LifeAnnx 159 tests unchanged.
- **Completion criteria:** A life user starts a case from configured products and completes the steps; LifeAnnx suites still pass.

### Phase 4 · Downstream integration (P0 for go-live)

- **Modules and features:** Real processing adapter, contract, durable jobs, retries, timeouts, reconciliation, callback or polling (M2).
- **Frontend:** Attempt history; retry for operators.
- **Backend / API:** Adapter interface (simulation kept as the test double); callback endpoint if asynchronous.
- **Database migrations:** annx_outbound_job; annx_downstream_endpoint.
- **Dependencies and risks:** Vendor specs unknown; external availability.
- **Security:** Mutual TLS or signed requests as the vendor requires; secrets in server configuration only.
- **Testing:** Contract tests: success, reject, 5xx, malformed, no response, timeout, retry, duplicate; sandbox tests.
- **Completion criteria:** All contract scenarios pass; no duplicate processing in timeout tests.

### Phase 5 · Management tool and configured fields (P2)

- **Modules and features:** PRD management entity (M11) and product-configured field rules (M10).
- **Frontend:** Configuration screens in the existing style.
- **Backend / API:** CRUD with validation and versioning.
- **Database migrations:** annx_form_field_config and the entity's table.
- **Dependencies and risks:** Duplicate tooling if the entity overlaps an existing tool.
- **Security:** Admin-only actions; four-eyes for activation, as for rule sets.
- **Testing:** Validation, versioning, audit and permission tests.
- **Completion criteria:** Configuration saved, versioned, audited; forms follow it.

### Phase 6 · Pilot readiness (P0/P1 before any shared environment)

- **Modules and features:** TLS, encryption at rest, backup and restore, retention, accessibility, performance, browser matrix, analytics (M8, M9), runbook.
- **Frontend:** Accessibility fixes; analytics view.
- **Backend / API:** Funnel endpoint.
- **Database migrations:** Postgres with encryption at rest; retention job.
- **Dependencies and risks:** Environment and hosting decisions.
- **Security:** Threat model; dependency scanning; security headers.
- **Testing:** axe, k6/Locust, cross-browser runs, restore drill, UAT.
- **Completion criteria:** Agreed targets met; restore drill passed; no open critical or high defects.

## 7. Proposed database and API change inventory

Proposals only; none are built. Migrations continue the Annx sequence after 0013 and are additive and reversible, checked the same way as `test_acceptance.py` (every existing row unchanged after upgrade and downgrade). The shared LifeAnnx tables, including `audit_events`, are not altered: new audit facts go in the event payload.

### Database

| Change | Kind | Purpose | Phase | Traces to |
|---|---|---|---|---|
| annx_submission_attempt | New table | One row per submit or transmission attempt: transaction, idempotency key, correlation ID, attempted at, outcome, downstream reference, error code | 1–4 | BR-07, DD-03, AC-08 |
| annx_transaction.updated_by | New nullable column | Latest editor on the record (today only in the history) | 1 | DD-02 |
| audit_events.payload | No schema change | Add correlation_id and outcome keys to new events | 1 | AC-11, DD-05 |
| annx_user_mfa | New table | MFA enrolment: encrypted secret, enrolled at, hashed recovery codes | 2 | INT-01 |
| annx_outbound_job | New table | Durable queue for transmissions and retries with attempt count, next attempt, last error | 4 | INT-02, NFR-04 |
| annx_downstream_endpoint | New table | Endpoint, protocol and timeout per carrier and environment; secrets kept in server configuration, not the table | 4 | INT-02 |
| annx_life_product | New table (if M1 confirmed) | Configurable life product catalogue with versions and effective dates; `cases.product_type` stays as is | 3 | FR-006, BR-03 |
| annx_form_field_config | New table (if M10 confirmed) | Required and conditional flags per product and section, versioned | 5 | BR-04, AC-04 |

### API

| Endpoint or behaviour | Change | Purpose | Phase |
|---|---|---|---|
| All responses | Add `X-Correlation-ID` (accept or create; return; log; record in audit payload and safe error bodies) | Support tracing, safe error references | 1 |
| GET /api/annx/v1/transactions/{id}/attempts | New | Submission and transmission attempts with outcomes | 1 |
| GET /api/annx/v1/transactions/{id}/validation | Add a shelf-availability finding | Catch a product switched off after the draft started | 1 |
| POST /api/annx/v1/auth/mfa/enroll, /verify | New | MFA enrolment and challenge in the sign-in flow | 2 |
| POST /api/annx/v1/transactions/{id}/resubmit | New (after decision 9) | Correct and resubmit after a carrier rejection | 2 |
| GET /api/annx/v1/platform/life-products | New (if M1) | Life product choices from configuration | 3 |
| POST /api/v1/cases | Unchanged; used by a new life capture screen | Reuse the existing LifeAnnx create | 3 |
| PATCH /api/v1/cases/{id} | Optional `expected_version` (LifeAnnx code change, needs approval) | Refuse stale life updates | 3 |
| Downstream adapter (internal) | New interface replacing the simulation, with the simulation kept as the test double | Real processing with timeouts, retries and reconciliation | 4 |
| POST /api/annx/v1/transmission/callback | New (if the downstream model is asynchronous) | Receive outcomes and references | 4 |
| GET /api/annx/v1/platform/analytics/funnel | New | Counts and timings from history and audit, without sensitive values | 6 |

## 8. Test plan

| Area | What is tested | How | Exists today |
|---|---|---|---|
| Functional | AC-01 to AC-12 for each business in scope; every FR row's acceptance test in the matrix | pytest API tests, Vitest component tests, Playwright journeys | Most annuity rows; life capture absent |
| Authorization | Every endpoint × role × business × organization: allowed and denied, including record IDs from another firm (IDOR) | Generated pytest matrix from the route table | Per-module tests and business-access tests; no generated full matrix |
| Authentication and session | Wrong password, lockout, reset, password history, idle and absolute expiry, sign-out revocation, SSO state and nonce, MFA | pytest with a fake identity provider; Playwright | All but MFA and hosted-life-page expiry |
| Validation | Required, format, conditional and product rules; server-side refusal of invalid data even when the client is bypassed | pytest against the API directly | Yes (annuity engine, LifeAnnx rules) |
| Idempotency and duplicates | Double create, double submit, retry after timeout, concurrent submits | pytest with repeated keys and parallel requests | Create and submit keys tested; concurrency and timeout not |
| Integration contract | Success, rejection, server error, malformed response, no response, timeout, retry, duplicate, late callback | Contract tests against a mock downstream (httpx MockTransport), then a vendor sandbox | Simulated file only |
| Data integrity and migrations | Every migration up and down leaves existing rows unchanged; audit chains verify | Snapshot tests as in `test_acceptance.py` | Yes for 0012–0013 |
| Audit | Each critical event has actor, time, entity, outcome and correlation ID; append-only; export | pytest per event type | Actor, time, entity yes; outcome and correlation no |
| Error handling | No stack traces, credentials or personal data in errors; correlation reference shown | pytest forcing failures; log inspection | Domain errors yes; correlation no |
| Accessibility | WCAG 2.2 AA on sign-in, selection, workspaces, wizard, configuration | axe-core in Playwright plus a manual keyboard and screen-reader pass | No |
| Performance | Workspace and form screens within the agreed target (3 s proposed) at agreed load | k6 or Locust against a production-like database | No |
| Compatibility | Agreed browsers and widths | Playwright projects for Chromium, Firefox, WebKit; phone width | Chromium only |
| Regression | All existing suites on every change | Annx 257, LifeAnnx 159, annx-web 69, LifeAnnx web 18, Annx e2e 5, LifeAnnx e2e 1; end-to-end also under load | Yes |
| Recovery | Backup, restore, RPO and RTO | Scheduled restore drill into a test environment | No |
| UAT | Business sign-off of the journeys and wording | Scripted sessions with product owner and users | No |

## 9. Recommended implementation order

1. **Get the product-owner decisions first** (section 3, especially questions 1–4 and 7). They decide whether M1, M3, M10 and M11 exist at all, and building before them risks duplicate modules.
2. **Correct the record:** update `docs/annx/04-requirements-status.md`, which still lists sign-in as not built.
3. **Phase 1, additive hardening** that changes no behaviour: correlation IDs, structured logs, submission attempts, the shelf re-check on validation, unsaved-change protection, and session expiry on the hosted life pages.
4. **Phase 2, outcomes and identity:** the agreed status mapping (display first, no data rename), the integration-failure state, carrier-reject recovery, MFA and the SSO provider.
5. **Phase 4 design in parallel, build after specs arrive:** the downstream contract. Keep the simulation as the test double so nothing breaks while the real adapter is built.
6. **Phase 3 only if confirmed:** life capture and its product catalogue, reusing the existing LifeAnnx create API.
7. **Phase 5:** the management tool for the PRD's entity and product-configured fields.
8. **Phase 6 before any pilot:** TLS, encryption at rest, backup and restore, accessibility, performance, browser matrix, analytics and the support runbook.

Every phase ends with the full regression run, including the end-to-end tests under load, and a check-in with you before the next phase starts. Nothing is deployed and no production system or data is touched.
