# Ebix LifeAnnx — unified platform acceptance (plan U4)

Status: **all 10 acceptance criteria met in the development environment** (2026-10-28). Nothing is committed,
merged or deployed. Production systems and data were not touched.

Scope: the unified platform built in U1–U3 inside the separately testable Annx app (backend `backend/annx`, web
`annx-web`), on the development database `annx_dev.db`. LifeAnnx's own code (`backend/app`, `frontend`) has no
changes and no new files (checked with `git status` and `git diff` against the last commit); its server on port 8000
was not touched.

## Criteria and evidence

| # | Criterion | Evidence (all executed) |
|---|---|---|
| 1 | An Admin can log in through the existing authentication system. | e2e `platform.spec.ts`: a QA administrator signs in with email and password on the Ebix LifeAnnx sign-in page and gets a server session (`annx_s_…`). Backend `test_platform`: password login gives one session for both businesses. e2e `sign-in.spec.ts`: wrong password refused, sign-out ends the session on the server. No second authentication system. |
| 2 | The Business Selection page displays both LifeAnnx and Annx. | e2e: `/admin/business-selection` shows "Select Your Business" with the Life Insurance — LifeAnnx and Annuity — Annx cards and their real counts. Web tests: both cards, counts, Executive Overview card. Browser (U2/U3, your account): both cards with counts. |
| 3 | Selecting LifeAnnx opens the correct existing life insurance dashboard. | e2e: the Life card opens `/admin/lifeannx` (Life Insurance dashboard, life cases only), then case LA-1042 opens in the existing LifeAnnx case page. Backend: life dashboard counts life cases only, legacy annuity cases listed apart (D-1). Browser (U3): figures, legacy label for AN-2088. |
| 4 | Selecting Annx opens the annuity dashboard. | e2e: switching to Annuity opens `/admin/annx` with the Annx dashboard. Web tests. Browser: Annx dashboard for your account (U2) and for a reviewer (U4). |
| 5 | Authorized users can switch between dashboards without signing in again. | e2e: Life → Annuity → Life → Executive Overview with the same session token, never back at the sign-in page. Web tests: switching makes no sign-in call. Backend: one session opens both APIs. |
| 6 | Unauthorized users cannot access protected dashboards. | e2e: a life-only user sees "No access to Annuity" and the annuity API answers 403; an annuity-only user sees "No access to Life Insurance" and the life API answers 403; signed out, every page goes to sign-in. Backend: every Annx API requires annuity access and every LifeAnnx API life access (403), revocation takes effect at once and is audited. Web tests: a page of a missing business never calls its API. Browser (U4): annuity-only reviewer refused Life. |
| 7 | Existing LifeAnnx workflows continue to work. | LifeAnnx backend tests 159 passed, LifeAnnx web tests 18 passed, LifeAnnx end-to-end test passed — all unchanged. In the unified app: e2e runs a NIGO readiness check on LA-1042; backend runs a readiness check and an AI explanation on a life case, and LifeAnnx demo users and tenant isolation behave as before. |
| 8 | Annx workflows remain separated from life insurance business rules. | Backend `test_acceptance`: no Annx business module imports LifeAnnx's life business (cases, rule sets, rules, reviews, integrations); retiring every life rule set and deleting its rules leaves Annx validation results identical; life readiness findings come only from life rules, and an annuity application is unknown to the life API. Note: Annx reuses LifeAnnx's generic expression engine (`app.modules.rules.engine`), not its rules. |
| 9 | Existing database records and integrations remain intact. | Backend `test_acceptance`: with both businesses' data, upgrading 0011 → 0013 leaves every existing row of all 39 tables exactly as it was, and downgrading restores the same state; all audit chains verify after both businesses are used; the LifeAnnx integration (partner case upsert, idempotent; import list) works in the unified app and refuses annuity-only users. Dev database: of 485 rows before U1, 483 identical; the 2 differences are sign-in bookkeeping (last sign-in time; a session marked ended). All 6 audit chains in `annx_dev.db` verify. |
| 10 | Automated tests, regression tests, and local browser verification provide evidence. | See the run results below. |

## Run results (final, 2026-10-28)

| Suite | Result |
|---|---|
| Annx backend (`python -m pytest annx`) | 257 passed |
| LifeAnnx backend (`python -m pytest tests`) | 159 passed (unchanged) |
| annx-web (`npx vitest run`) | 69 passed; typecheck clean; build OK |
| LifeAnnx web (`frontend`, `npx vitest run`) | 18 passed (unchanged) |
| Annx end-to-end (`npx playwright test -c annx.config.ts`) | 5 passed, 3 runs in a row under load; after the locator fix 5 of 5 runs under load |
| LifeAnnx end-to-end (`npx playwright test`) | 1 passed |
| Lint (`ruff check annx app`) | clean |
| Local browser | your account (U2, U3): selection, Life dashboard, case, switch, Executive Overview; LifeAnnx demo user: life only, legacy label, refused Annuity; annuity-only reviewer (U4): Annx dashboard, refused Life, overview with Annuity only; no console errors in fresh tabs |

## Fixed during U4

- **Attachments shown as missing after an upload (pre-existing, increment 6).** A list refresh started by the
  previous save could arrive after the upload's answer and overwrite it. The Annx attachments panel now ignores an
  out-of-date refresh (LifeAnnx's shared `useLoad` is unchanged). A new web test reproduces the order of events;
  it fails on the old code and passes on the new.
- **End-to-end locator (test only, approved).** In `workflow.spec.ts` the operator step
  `getByRole("link", { name: "Transmission" })` also matched the dashboard tile "Awaiting transmission" once the
  dashboard had loaded, so a run could fail on timing (2 of 9 runs under load). It now uses `exact: true`; afterwards
  the Annx end-to-end set passed 5 of 5 runs while the backend suite loaded the machine.

## Open points

- LifeAnnx pages do not send an expired session back to the sign-in page by themselves (their own client has no such
  hook); signing out and in again fixes it.
- SSO needs the identity provider details; the official logo file is still to be added.
- Integration into production LifeAnnx needs the decisions in `03-integration-plan.md` and your explicit approval.
