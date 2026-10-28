# Annx — requirement status and test report

Status of every MVP requirement in the specification (`docs/specification/05-functional-requirements.md`) in the
Annx prototype after increment 10 (2026-10-27). Phase 2, Future and Unassigned requirements are listed at the end and
were not built.

**Done** = built and covered by automated tests. **Partly** = built with a stated limit. **Not built** = not in the
prototype. "PD-nn" = a provisional default (plan §10) used because the specification leaves the rule open; each was
approved for the prototype and must be confirmed before production.

## 1. Test evidence (final run)

| Suite | Result | Command |
|---|---|---|
| Annx backend (pytest) | 212 passed | `backend: python -m pytest annx/tests` |
| LifeAnnx backend (pytest) | 159 passed — unchanged throughout | `backend: python -m pytest` |
| annx-web (Vitest) | 49 passed; typecheck clean; build OK | `annx-web: npm run typecheck && npm test && npm run build` |
| End-to-end (Playwright) | 1 passed, run twice | `e2e: npx playwright test -c annx.config.ts` |
| Lint (ruff) | clean | `backend: python -m ruff check annx` |

Each increment's checks and browser verification are in [02-increment-log.md](02-increment-log.md).

## 2. MVP requirements

| ID | Requirement (short) | Status | Evidence / limit |
|---|---|---|---|
| LA-ACC-01 | Manual sign-in with partner code, user ID, password | **Partly** | Ebix LifeAnnx sign-in with email and password, server sessions, lockout (test_auth, e2e sign-in.spec); the email identifies the user, no partner code field. Updated 2026-10-28 |
| LA-ACC-02 | Password reset by emailed link | **Done** | One-time 24-hour link (test_auth); the email is simulated (written as a notification). Updated 2026-10-28 |
| LA-ACC-03 | Password policy | **Done** | Length, character classes, last six not reused (test_auth, login.test). Updated 2026-10-28 |
| LA-ACC-04 | SSO / pass-through sign-in, MFA | **Partly** | OIDC SSO with PKCE built and tested against a fake provider; no provider configured yet; no MFA. Updated 2026-10-28 |
| LA-ACC-05 | Idle timeout; wizard entries saved | **Done** | Sessions end after 20 idle minutes or 8 hours (test_auth); every wizard section saves on its own; unsaved edits are asked about before they are lost (unsaved.test, e2e phase1.spec). Updated 2026-10-28 |
| LA-ACC-06 | Business-unit hierarchy, unlimited levels | **Done** | test_organization |
| LA-ACC-07 | Roles from actions, per unit or across units | **Done** | test_organization |
| LA-ACC-08 | Authorization in the API and in the database (row-level security) | **Partly** | Enforced in the API by action, unit and partner, tested for every module; no database row-level security |
| LA-ACC-09 | User and role administration | **Done** | test_organization |
| LA-ACC-10 | Separate accounts per environment; no unmasked production data | **Partly** | Development/test databases only, enforced by a guard; synthetic data; one account set |
| LA-SOB-01 | Scoped, filterable, sortable case list | **Done** | test_transactions (PD-22) |
| LA-SOB-02 | Actions by role and status | **Done** | test_transactions, test_review |
| LA-SOB-03 | Column settings persist | **Done** | test_transactions, web tests |
| LA-TXN-01 | Only offered products listed | **Done** | test_shelf, test_transactions, e2e |
| LA-TXN-02 | Wizard sections | **Done** | Synthetic field set (PD-21); test_transactions, e2e |
| LA-TXN-03 | Questions shown and required by conditions | **Done** | test_suitability, test_transactions (PD-20); carrier questions are Phase 2 |
| LA-TXN-04 | One carrier's fixed and indexed products | **Done** | test_products |
| LA-TXN-05 | Editable while Pending and after a decline | **Done** | test_transactions, test_review |
| LA-TXN-06 | Delete Pending | **Done** | test_transactions |
| LA-TXN-08 | Progress saved up to the last screen | **Done** | test_transactions, e2e |
| LA-VAL-01 | Carrier rules, restrictions, suitability in order | **Done** | test_validation (plus completeness, PD-23) |
| LA-VAL-02 | Code, source, field link, message | **Done** | test_validation, web tests |
| LA-VAL-03 | Errors block, warnings do not | **Done** | test_validation, test_review |
| LA-VAL-04 | Pass/fail, score, review stop | **Done** | test_validation |
| LA-VAL-05 | AutoFail and thresholds route to review | **Done** | test_suitability, test_validation, test_review (PD-02, PD-03) |
| LA-VAL-06 | Warning answers for reviewer attention | **Done** | test_validation |
| LA-VAL-07 | Documents on a pass | **Done** | test_validation, e2e |
| LA-VAL-08 | Each validation logged | **Done** | test_validation, test_audit |
| LA-SUB-01 | Submit only after a pass | **Done** | test_review (PD-05) |
| LA-SUB-02 | Unique confirmation number | **Done** | test_review (PD-06) |
| LA-SUB-03 | Submission locks editing | **Done** | test_review |
| LA-SUB-04 | Review, signature or transmission; next step | **Partly** | Review and transmission done; signature step not built (Q-05) |
| LA-REV-01 | Review queue | **Done** | test_review |
| LA-REV-02 | Routing by score and stop conditions | **Done** | test_review |
| LA-REV-03 | Reviewer sees the case read-only | **Done** | test_review, browser |
| LA-REV-04 | Approve, decline, close; comments ≤ 8,000 | **Done** | test_review (PD-24) |
| LA-REV-05 | Decline back to the rep; approve proceeds | **Done** | test_review |
| LA-REV-06 | Decisions logged | **Done** | test_review, test_audit |
| LA-REV-07 | One review stop | **Done** | test_suitability |
| LA-DOC-01 | Pre-filled application PDF | **Done** | test_validation (prototype layout; carrier forms are Phase 2) |
| LA-DOC-02 | Transaction detail report | **Done** | test_validation |
| LA-DOC-03 | Suitability and disclosure PDFs | **Done** | test_validation |
| LA-DOC-04 | Attachments with completion status | **Done** | test_validation (PD-08, PD-23) |
| LA-PRD-01…09 | Carrier profile onboarding, statuses, promotion, blocking profile, history | **Done** | test_products (PD-09, PD-13…15) |
| LA-SHF-01…03 | Shelf per environment and unit, automatic or manual, approval date and user | **Done** | test_shelf (PD-16, PD-17) |
| LA-RST-01…06 | Restriction levels, types, versions, effective view, history and export, applied at selection and validation | **Done** | test_shelf, test_validation (PD-04, PD-12, PD-18) |
| LA-QST-05…09 | Suitability questions, scores and flags, groups, history, review stop | **Done** | test_suitability |
| LA-TRN-01 | Transmission by file | **Done (simulated)** | test_transmission, e2e (PD-10, PD-26) |
| LA-TRN-04 | Reject files; rejected business visible | **Done (simulated)** | test_transmission (PD-07); correction path open (G-13) |
| LA-TRN-05 | Transmission and file processing as jobs | **Partly** | Run inside the request in the prototype |
| LA-NTF-01 | Review emails | **Done** | test_review (outbox only, PD-11, PD-25) |
| LA-NTF-02 | Change alerts | **Done** | test_review (PD-25) |
| LA-NTF-03 | Pending-review alerts | **Done** | test_review (raised when the dashboard is read; a scheduler would run it) |
| LA-AUD-01 | Every change and decision audited | **Done** | test_audit and the audit-chain test of every module |
| LA-AUD-02 | Export for a period | **Done** | test_audit |
| LA-AUD-03 | Hash chain verified; tampering located | **Done** | test_audit |
| LA-AUD-04 | Append-only | **Done** | test_audit (no write endpoint) |
| LA-AI-01 | NIGO explanation | **Done** | test_ai, e2e (offline provider, PD-27) |
| LA-AI-02 | Documentation review, no verdict | **Done** | test_ai |
| LA-AI-06 | Labelled; accept or dismiss with reason | **Done** | test_ai, e2e |
| LA-AI-07 | Asynchronous job, polled | **Partly** | In-process background task; no durable job queue |
| LA-AI-08 | Minimum, masked data | **Done** | test_ai |
| LA-AI-09 | Answers checked; rule-based fallback | **Done** | test_ai |
| LA-AI-10 | Works with AI off | **Done** | test_ai |
| LA-AI-11 | Test set per AI function | **Done** | test_ai (6 hostile answers plus normal cases); no real model was evaluated |
| LA-AI-12 | Versioned prompts recorded | **Done** | test_ai |
| LA-ADM-01 | Platform operator runs processing and transmission | **Partly** | Transmission and reject import; environment management and reports not built |
| LA-ADM-02 | Idempotency key on every write | **Partly** | On create transaction and submit only |

**Summary (updated 2026-10-28, after the sign-in work and PRD Phase 1):** 87 MVP requirements (68 lines; four lines
group LA-PRD, LA-SHF, LA-RST and LA-QST) — **78 Done** (two of them simulated: LA-TRN-01, -04), **9 Partly**,
**0 Not built**. Until 2026-10-28 this read 75 Done, 8 Partly, 4 Not built (sign-in and passwords, held by PD-11).

## 3. Not built: Phase 2, Future, Unassigned

LA-TXN-07 (additional premium wizard), LA-TXN-09 (maintenance — do not implement), LA-DOC-05 (carrier forms),
LA-QST-01…04 (carrier questions), LA-MAP-01…03 (question mapping), LA-TRN-02, -03 (subsequent premium transmission,
positions and valuations), LA-RPT-01…05 (reports), LA-AI-03…05 (profile, restriction and mapping AI), LA-ADM-03
(environment change sets).

## 4. Open items to settle before production

- Confirm or replace each provisional default PD-01…PD-27 with the business (plan §10); each maps to an open question
  or gap in the specification (Q- and G- numbers).
- Still undefined by the specification and only simulated: reject correction path and transmission failure (G-13),
  signature step (Q-05), DTCC file format (Q-06), carrier profile format (Q-03), wizard field content (G-19).
- Production concerns outside the prototype: real sign-in (SSO/MFA), database row-level security, durable job queue
  and scheduler, real email, object storage for files, field encryption of personal data, a real-model evaluation of
  the AI test set before enabling `anthropic`.
