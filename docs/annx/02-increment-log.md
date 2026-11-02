# Annx — increment log

What each increment delivered, with the evidence recorded at the time. Plan: [00-assessment-and-plan.md](00-assessment-and-plan.md).

## Increment 0 — Foundation (2026-10-27)

- Annx backend app (`backend/annx`, port 8100, `/api/annx/v1`), web app (`annx-web`, port 5273).
- Development-database guard (app, migrations, CLI); no production mode.
- Alembic migration **0001**: reused LifeAnnx core tables (`tenants`, `users`, `api_keys`, `audit_events`) created from
  the LifeAnnx models + `annx_partner_profile`.
- Synthetic seed: 4 partners (distributor, carrier, platform, second distributor), 13 users.
- Sign-in with development keys; `/me`, `/healthz`.
- Specification corrections (D-A4): spec v0.4.

**Evidence:** Annx backend 27 passed; annx-web 6 passed, typecheck clean, build OK; LifeAnnx backend 159 passed;
browser: sign-in and environment card verified.

## Increment 1 — Organization (2026-10-27)

Specification coverage: LA-ACC-06 (business-unit hierarchy), LA-ACC-07 (roles from actions, per unit or across
units), LA-ACC-09 (user administration), US-02 (no action → no control, API 403), scoping basis for US-03.

- Migration **0002**: `annx_business_unit` (self-referencing, unlimited levels), `annx_role`, `annx_role_action`,
  `annx_user_role` (role per business unit or across all units), `annx_user_profile` (persona, home unit).
- Action catalogue ACT-01…ACT-26 (spec 04 §3) as version-controlled code; each action limited to the partner types
  that perform it.
- Default role templates from the spec 04 §4 matrix (stated and proposed-default cells; "?" cells not granted),
  seeded per partner type; firms can change them.
- Principal: grants = (action, business unit or all). A grant in a unit covers that unit and every unit below it;
  never upward.
- API: `GET /me` (actions, grants, persona, home unit), `GET /actions`, `GET/POST/PATCH /business-units`,
  `GET/POST/PUT /roles`, `GET/POST /users`, `POST/DELETE /users/{id}/roles`.
- Rules enforced: unknown actions and actions of another partner type are refused; role names unique per partner
  (case-insensitive); unit codes unique per partner; the top unit cannot move; no unit can move under itself; every
  change audited in the hash chain.
- **Prototype safeguard (not a SPEC rule):** a change that would leave a partner with nobody holding
  `organization.manage` is refused (prevents lock-out).
- Web: role-based navigation (Organization only with `organization.manage`); Organization page with Business units,
  Roles (role editor grouped by area; unavailable actions disabled) and Users (create user — key shown once; assign
  role at a unit or all units; remove assignment); Home "My access" card showing each action and where it applies.
- Seed: Summit hierarchy (Summit Ridge Securities → Eastern Region → Boston, New York; Western Region → Denver);
  carrier, platform and Harborview hierarchies; role templates; users assigned (rep at Boston, rep2 at Denver,
  operations analyst at Eastern Region, others across all units).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 49 passed (22 new: catalogue, templates, tree order, downward-only scope, `/me`, unit create/move/cycle, roles and partner-type limits, immediate rights change, user create/assign/remove, lock-out safeguard, 403 for five non-admin personas, partner isolation, audit chain, idempotent seed) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 11 tests passed (navigation gating, role editor); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0001 → 0002 in place; seed added the organization to existing partners without duplicates |
| Browser | firm admin: Organization page, added "Hartford Branch" under Eastern Region, roles and users listed; sales rep: no Organization link, `/organization` redirects home, 10 actions shown |

**Found and fixed while verifying:** the unit-code input pattern was not a valid regular expression under the
browser's `v` flag (unescaped `-` in a character class); fixed and re-checked.

## Increment 2 — Carrier product onboarding (2026-10-27)

Specification coverage: LA-PRD-01 (upload), LA-PRD-02 (message statuses), LA-PRD-03 (parse), LA-PRD-04 (validate,
Valid/Invalid with error count), LA-PRD-05 (deploy and bind), LA-PRD-06 (activate now or scheduled; active only with
an active linked distributor profile), LA-PRD-07 (promote), LA-PRD-08 (blocking profile shown), LA-PRD-09 (status
history, file kept); US-11, US-12; BR-PRD-01…05; profile state model (SPEC §3.5).

- Migration **0003**: `annx_profile_message` (file content and SHA-256 kept in place of object storage),
  `annx_product_profile`, `annx_distributor_profile` (per environment, versioned), `annx_profile_link`,
  `annx_profile_status_history` (every transition with actor, note and position; nothing purged — G-31).
- **Synthetic message format (PD-09):** `annx.profile_message.v1` JSON stands in for the ACORD file
  (`backend/annx/samples/`). Carrier product rules travel in the profile as JSON-logic; unknown operators are refused
  at upload by the LifeAnnx rules-engine validator. They are evaluated against transactions in increment 6.
- **Processing:** New → In process → Accepted / Failed; each profile New → Validation in process → Valid / Invalid →
  Deploying → Ready. Runs inside the upload request in the prototype (SPEC §7 puts it in a worker); every
  intermediate status is still recorded.
- **Business-rule checks per profile:** MVP product types only (fixed and indexed: `fia`, `myga`); valid US states;
  issue-age and premium ranges [Derived]; rule codes unique and well-formed; rule logic valid; at least one distributor
  profile bound, and every bound profile valid (from the same message or already deployed); distributor partner code
  exists; a version cannot be loaded twice in the same environment [Derived].
- **Activation (BR-PRD-02):** activate now or on a date. Without an active linked distributor profile the product
  waits as Scheduled (PD-14) and shows the blocking profiles (US-12). Activating a distributor profile releases
  waiting products whose date has arrived. Deactivating a distributor profile makes products left without an active
  link Inactive ("unlinked"). Retire → Inactive. Due schedules are applied whenever profiles are read or activated.
- **Promotion (PD-15):** test → pre-production → production; copies are Ready and activated per environment.
- **New provisional defaults:** PD-13, PD-14, PD-15 (added to the plan, §10).
- **Seed:** the carrier analyst loads `profile_message_eac_2026.json`: DP-SRS active; Horizon Index 7, Horizon
  Index 10 and Steady Rate 5 active in test; Horizon Index 7 Bank Edition binds only to Harborview's DP-HVF (left
  Ready), so it waits as Scheduled and shows DP-HVF as blocking — the US-12 demonstration.
- **Web:** "Products" (shown to users with `profile.upload` or `profile.activate`) with Product profiles (environment
  filter, detail with blocking banner, Activate now / Schedule / Retire / Promote, definition, carrier rules, status
  history), Distributor profiles (activate / deactivate) and Profile messages (upload, list, US-11 result view).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 70 passed (21 new: seeded catalogue and US-12 blocking; message status sequence; per-profile errors with fields; 5 kinds of unusable file → Failed; every profile status in order; duplicate version refused; file and hash kept; activation waits for a linked profile and releases on its activation; future date honoured only once reached and linked; retire; deactivation cascade; invalid profile cannot be activated; promotion test → preprod → prod and refusals; 403 for four non-carrier personas; isolation; audit chain) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 17 tests passed (US-11 result view, action availability, Products navigation); build OK. One earlier run reported an unhandled worker error with a test file missing; it did not reproduce in four further runs |
| Lint | ruff clean |
| Dev database | upgraded 0002 → 0003 in place; seed added the onboarding demo |
| Browser (fresh tab, no console errors) | carrier analyst: Bank Edition shows "Blocking: DP-HVF v1 (ready, HVF01)", actions and six-step history; uploaded a file with errors through the UI → "new → in process → accepted", product Invalid with 6 field-level errors |

## Increment 3 — Distributor shelf and restrictions (2026-10-27)

Specification coverage: LA-SHF-01 (on/off per environment and correspondent), LA-SHF-02 (automatic or manual),
LA-SHF-03 (approval date and user), LA-RST-01…05 (levels, types, versions with effective dates, effective view with
inherited levels, history and export), LA-RST-06 (applied at product selection now; the validation hook is built and
tested, and is wired into validation in increment 6), LA-TXN-01 / US-04 (product selection), US-13, US-14 (AI drafting
stays Phase 2); BR-SHF-01…03, BR-TXN-01, BR-RST-01…05.

- Migration **0004**: `annx_product_activation`, `annx_shelf_setting`, `annx_restriction`. All append-only: a change
  adds a row, so the rows are the history.
- **Shelf:** a carrier product is available to a firm when the carrier's product profile is Active in that environment
  and linked to an Active distributor profile with the firm's partner code. The firm switches it on or off per
  environment, firm-wide or per business unit (PD-16), and can turn on automatic activation per environment (PD-17).
  A product cannot be switched on before the carrier offers it. Firm-wide changes need `shelf.manage` across all
  units; unit changes need it in that unit.
- **Restrictions:** four levels and eight types with structured values (PD-18). Every change (including ending one)
  is a new version with an effective date of today or later. The effective rule for a product combines every level in
  force on a date: allowed lists intersect, exclusions add up, the tightest age range wins (PD-04). A combination
  that allows nothing is shown as a conflict. Firm-wide `restriction.manage` is required to change restrictions.
- **Product selection (US-04, BR-TXN-01):** for a business unit, state and transaction type, each available product
  is offered or not, with the reasons: not switched on for the unit, the carrier does not offer it in the state
  (PD-19 for transaction types), or a restriction blocks it.
- **API:** `GET /shelf`, `PUT /shelf/products/{carrier}/{product}/activation`, `PUT /shelf/settings`,
  `GET /shelf/history`, `GET /product-selection`, `GET /restrictions/catalog`, `GET/POST /restrictions`,
  `PUT /restrictions/{id}`, `POST /restrictions/{id}/end`, `GET /restrictions/{id}/history`,
  `GET /restrictions/effective`, `GET /restrictions/export` (CSV). The plan's `/products…` shelf paths became
  `/shelf/…`, so they are not confused with the carrier's `/product-profiles`.
- **Seed (Summit):** the product administrator switches on Horizon Index 7, Horizon Index 10 and Steady Rate 5 in
  test and keeps Steady Rate 5 off for Denver Branch. The compliance administrator sets a firm owner age of 85
  (changing to 80 in 30 days), allowed qualified plans for EAC, an owner age of 75 for Horizon Index 10, single
  premium only for Steady Rate 5, and no new business in Montana.
- **Web:** "Shelf" (with `shelf.manage`): products with firm-wide and unit settings, switch on/off, automatic
  activation, per-unit setting with history, selection preview, change history. "Restrictions" (with
  `restriction.manage`): list with status, create with a value editor per type, new version, end, version history,
  effective rule with inherited levels, CSV export.
- **New provisional defaults:** PD-16, PD-17, PD-18, PD-19 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 95 passed (25 new: seeded shelf; per-environment activation (AC-SHF-01); unavailable product refused; nearest business-unit setting wins; history with approver and time; shelf permissions incl. a unit-scoped administrator; automatic activation and respect for "off"; retired carrier product leaves selection; selection by state and transaction type with reasons; selection checks and unit scope; catalogue and statuses; effective rule with inherited levels (AC-RST-04); version, end and history; 7 refused definitions; restriction permissions and isolation; CSV export of every version; future restriction not applied before its date (AC-RST-06); combination and transaction checks incl. conflict; audit chain) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 23 tests passed (6 new: navigation, value descriptions, query helper, selection result, effective rule); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0003 → 0004 in place; seed added the shelf and restrictions |
| Browser (no console errors) | product administrator: shelf shows three products on, Steady Rate 5 off for Denver Branch; Denver preview for CA new business offers Horizon Index 7 and 10, and gives "not switched on for Denver Branch in test" for Steady Rate 5. Compliance administrator: five restrictions with statuses (owner age "change scheduled"); effective rule for Horizon Index 10 shows owner age ≤ 75 from the cross-product and product levels, plans from the carrier level, and the Montana block |

## Increment 4 — Suitability questions and review stop (2026-10-27)

Specification coverage: LA-QST-05 (custom questions with display and required conditions and answer options),
LA-QST-06 (scores, AutoFail and Warning), LA-QST-07 (groups with thresholds), LA-QST-08 (history), LA-QST-09 (review
stop), LA-REV-07 (one stop in the MVP); US-17; BR-SUI-01…05. Scoring and routing are the same functions validation
will call in increment 6 (LA-VAL-04, LA-VAL-05); the review queue itself is increment 7.

- Migration **0005**: `annx_question_group` (threshold), `annx_question` (answer options with score and flag kept
  as a list on the question, in place of the planned separate `annx_answer_option` table), `annx_review_stop`,
  `annx_config_history` (a full snapshot after every change).
- **Configuration rules:** codes are fixed once created (answers are stored against them); every change raises the
  version and is recorded with who, when and why; nothing is deleted — questions, groups and stops are retired and
  can be reactivated. A question others depend on in a condition cannot be retired. Only one review stop can be
  active. Changes need `suitability.manage` across all business units.
- **Scoring (pure engine):** group score = sum of chosen answers (PD-02); a group routes the case when its score is
  above its threshold (PD-03); an AutoFail answer forces review (BR-SUI-02); a Warning answer is listed for the
  reviewer and never routes on its own (BR-SUI-04); hidden questions are skipped (PD-20); missing required answers,
  unknown answers and two answers to a one-answer question are reported. The result gives the score per group, the
  case score, the flags, whether review is required, the stop, and the reasons in words.
- **API:** `GET /suitability/config`, `POST /question-groups`, `PATCH /question-groups/{id}`, `POST /questions`,
  `PATCH /questions/{id}`, `GET/POST /review-stops`, `PATCH /review-stops/{id}`, `GET /suitability/history`,
  `POST /suitability/evaluate` (scores without saving). Reps and reviewers can read the configuration; the wizard
  and review screens will need it.
- **Seed (Summit):** review stop "Principal suitability review"; group "Investor profile" (threshold 5): risk
  tolerance, time horizon (Within 3 years = Warning), share of liquid net worth (over 50% = Warning), and a
  trusted-contact question shown only when the owner is 75 or older; group "Replacement" (threshold 2): "replaces an
  existing policy?" and a follow-up "surrender charge?" shown only after "yes", where "yes" is AutoFail.
- **Web:** "Suitability" (with `suitability.manage`): groups with threshold editing and retire; questions with
  scores and flags, add and edit (answer options table, display condition); review stop; a try-out that scores
  answers live and greys out hidden questions; configuration history.
- **New provisional default:** PD-20 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 120 passed (25 new: seeded configuration and who may read it; low answers do not route; threshold is exclusive (5 of 5 does not route, 7 does); AutoFail forces review (AC-VAL-05a) and the follow-up question appears and becomes required; Warning never routes alone; age condition and hidden answers ignored; unknown and double answers; evaluate permissions; multi-answer question, versions and history snapshots; threshold change, no-threshold and group retirement; 9 refused question definitions; condition error names the problem; dependent question blocks retirement; one active stop; permissions and partner isolation; audit chain; condition parser) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 28 tests passed (5 new: navigation, condition text, answer flags, score result with and without review); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0004 → 0005 in place; seed added the questions and stop |
| Browser | compliance administrator: groups, questions, scores and flags shown; try-out with "replaces a policy = yes" and "surrender charge = yes" gives case score 5, "review required · Principal suitability review" with both reasons, and greys out the trusted-contact question for a 65-year-old owner. Harborview's administrator sees none of Summit's questions. Sales rep: no Suitability link; `/suitability` returns to Home. Fresh tab: no console errors (an earlier tab showed hot-reload errors from files being written mid-session) |

## Increment 5 — Application wizard and Status of Business (2026-10-27)

Specification coverage: LA-TXN-01 (start only from an offered product), LA-TXN-02 (wizard sections), LA-TXN-03
(client questions shown and required by their conditions), LA-TXN-04 (one carrier's fixed and indexed products),
LA-TXN-05 (editable only while Pending), LA-TXN-06 (delete Pending), LA-TXN-08 (progress saved per section);
LA-SOB-01 (scoped, filterable, sortable list), LA-SOB-02 (actions by role and status), LA-SOB-03 (column settings
persist); US-03, US-04; BR-TXN-01…05; EX-12 (idempotent create). Validation, submission and the confirmation number
are increments 6 and 7. Additional premiums (LA-TXN-07) and carrier questions (LA-QST-01) are Phase 2.

- Migration **0006**: `annx_transaction` (sections as one JSON document — PD-21 — with owner name and premium copied
  to columns for search and sort; `data_version` raised by each save), `annx_tx_event` (timeline), `annx_user_setting`.
- **Start (US-04):** state + product chosen from the products offered to the rep's business unit (increment 3's
  selection); anything not offered is refused with the reason. New business only. A repeated request with the same
  `Idempotency-Key` returns the same transaction. The rep is pre-filled as producer with a 100% split.
- **Save progress:** each section is saved on its own; shape errors name the field (`parties.owner.dob`); riders and
  allocations must belong to the product; an optional `expected_version` refuses a save over a newer one; saving the
  same content does not create a new version. Every save is on the timeline.
- **Client questions:** the server works out which of the firm's questions are shown and required from the
  transaction's saved facts (owner age, product, state, premium, plan) and answers.
- **Lock and delete:** only Pending transactions can be edited or deleted; deleting marks the transaction Deleted
  and keeps it.
- **Status of Business:** scope by business unit (PD-22); filters for status, rep, created date range and free text
  (owner, product, confirmation number); sorting by owner, product, state, premium, status, created, last change;
  each row carries the actions allowed (view / edit / delete); column choice saved per user.
- **API:** `GET/POST /transactions`, `GET/PATCH/DELETE /transactions/{id}`, `GET /transactions/{id}/timeline`,
  `GET /transactions/{id}/questions`, `GET/PUT /me/settings/{key}`.
- **Seed:** Alex Rivera (Boston) — Maria Delgado, Horizon Index 7, CA, five sections filled; Henry Osei (age 77),
  Steady Rate 5, TX; one deleted application. Jordan Lee (Denver) — Grace Whitfield, Horizon Index 10, CO.
- **Web:** "Status of Business" (with View Status of Business or Create transaction) with filters, sortable headers
  and a column chooser; "New application" (state → offered products → start); the wizard with a step list (✓ for
  saved sections), one form per section, save / save and continue, read-only view when editing is not allowed,
  delete, and the timeline.
- **Changed earlier tests:** three navigation tests expected a sales rep to see only Home; they now expect Home and
  Status of Business.
- **New provisional defaults:** PD-21, PD-22 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 144 passed (24 new: scope by hierarchy for rep, other branch, region, firm and other partner; filters, date range, sort and bad sort; actions by role; out-of-scope looks missing; create from an offered product with timeline; 4 refusals (state not offered by carrier, restriction, unit switched off, not on the firm's shelf); additional premium and non-rep refused; idempotent create; section saves, versions and no-op save; 6 shape errors with field names; product codes and version conflict; submitted transaction locked; delete; questions shown from age and earlier answers; column settings per user; audit chain) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 33 tests passed (5 new: column defaults and order, sort toggle, clearing fields, section save, read-only section); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0005 → 0006 in place; seed added the transactions |
| Browser (no console errors) | sales rep: Status of Business shows the two Boston cases; New application in CA lists the three offered products; started Horizon Index 10, saved Plan → ✓ and moved to Features, timeline "saved plan", values kept after reload; Henry Osei's client questions include the trusted-contact question (owner 77) and hide the surrender-charge follow-up |

## Increment 6 — Validation, documents and attachments (2026-10-27)

Specification coverage: LA-VAL-01 (carrier rules, firm restrictions, suitability, in order), LA-VAL-02 (code, source,
field with a link, message), LA-VAL-03 (errors block, warnings do not), LA-VAL-04 (pass/fail, score, review stop),
LA-VAL-05 (AutoFail and thresholds), LA-VAL-06 (Warning answers), LA-VAL-07 (documents on a pass), LA-VAL-08 (each run
logged); LA-RST-06 (restrictions at validation); LA-DOC-01…04; US-05, US-17 (AC-VAL-02, -03, -05a, -09); BR-VAL-01…07.
Submission itself is increment 7; the screen already says whether Submit would be allowed.

- Migration **0007**: `annx_validation_run` (result, rule versions used, facts hash, validation date),
  `annx_document` (PDF, SHA-256), `annx_attachment` (file, SHA-256, requirement; removed files kept).
- **Validation:** completeness of the application (new source `application`, PD-23), then the product profile's
  carrier rules (fields mapped to the wizard, e.g. `owner.dob` → `parties.owner.dob`), then firm restrictions in
  force on the validation date (PD-12), then suitability (missing answers are errors; Warning and AutoFail answers are
  warnings; score, review stop and reasons). Missing required attachments are warnings (PD-08). Each run records the
  rule versions (product profile, restriction versions, question and group versions, review stop) and a hash of the
  facts; the same data and rules give the same result. Validation needs `transaction.validate` in the case's unit
  and a Pending case.
- **Submit readiness (PD-05):** ready only when the latest run passed and the data has not changed since.
- **Documents:** on a pass, four PDFs — pre-filled application, transaction detail report, suitability form,
  disclosure — marked as synthetic, not carrier forms (carrier form definitions are Phase 2). Earlier versions are
  kept. PDFs are written by a small built-in writer (`annx/validation/pdf.py`) so no package had to be installed.
- **Attachments:** requirements derived from the application (PD-23) with complete/missing status; PDF, PNG or JPEG
  up to 5 MB, content checked against its type; only while Pending, with `attachment.manage`.
- **API:** `POST /transactions/{id}/validate`, `GET /transactions/{id}/validation`, `GET /transactions/{id}/validations`,
  `GET /documents/{id}`, `GET/POST /transactions/{id}/attachments`, `GET/DELETE /attachments/{id}`. Case actions now
  include `validate` and `attach`.
- **Seed:** Maria Delgado's application completed, client ID and transfer paperwork attached, validated → passed,
  score 3, no review, four documents. Henry Osei's validated while incomplete → failed with field-level errors.
- **Web:** on the application page, a Validation card (Validate; passed/failed; score and review stop; reasons;
  errors and warnings with source and a link that opens the section; Submit readiness; documents) and an Attachments
  card (requirements with status, upload, open, remove).
- **Changed earlier test:** the case-actions test now also expects `validate` and `attach` for the rep.
- **Found and fixed while testing:** transfer paperwork was required whenever a replaced policy was listed, even when
  the premium was paid by check; it now follows the payment method only.
- **New provisional default:** PD-23 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 163 passed (19 new: seeded pass and fail; four valid PDFs with checksum and scope; complete application passes; sources in order with linked fields (carrier age and premium, firm age and plan, suitability); warnings do not block; AutoFail → review required with stop, replacement entries and attachment; threshold routing; restriction effective tomorrow not applied; determinism and run history; change after validation blocks Submit and marks documents not current; permissions and Pending only; attachment requirements and completion, download, remove; 4 refused uploads; attachment permissions, size and status; timeline and audit chain; PDF paging and escaping) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 35 tests passed (2 new: errors with source and section link, ready to submit with review stop); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0006 → 0007 in place; seed added the validations, documents and attachments |
| Browser (fresh tab, no console errors) | Henry Osei: failed, 18 errors with sources, "Not ready to submit"; the `payments.premium` link opened the Payments section. Maria Delgado: passed, score 3, "Ready to submit", four documents, both attachments complete; the application PDF downloads (200, application/pdf, `%PDF-1.4` … `%%EOF`) and renders with the client's details |
| Not verified in the browser pane | Opening a document in a new tab: the pane did not open the new tab (it appears to block pop-ups). The download itself was checked as above |

## Increment 7 — Submission, review, notifications, dashboard (2026-10-27)

Specification coverage: LA-SUB-01…04 (submit after a pass, confirmation number, lock, next step), LA-REV-01…07
(queue, routing, read-only, approve/decline/close with ≤ 8,000-character comments, decline back to the rep, every
decision logged, one stop), LA-NTF-01…03 (review emails, change alerts, pending-review alerts); US-07, US-08, US-10;
BR-SUB-01…05, BR-REV-01…06, BR-NTF-01, -02; AC-SUB-01…03, AC-REV-02, -04, -05, -06, AC-VAL-05b. The signature step
is not built (Q-05). Transmission is increment 8.

- Migration **0008**: submission columns on `annx_transaction` (submitted at/by, validation run, review stop, last
  return) and a unique index on the confirmation number; `annx_review_decision`; `annx_notification` (outbox).
- **Submit:** needs `transaction.submit`, a Pending case and a passing validation of the current data (and, after a
  decline, a new validation). Assigns `AX-YYYY-NNNNNN` (PD-06), locks the case, and routes it: to the review stop
  when validation said review is required (Under review, next step `suitability_review`), otherwise Submitted (next
  step `transmission`). A repeated request with the same Idempotency-Key has its effect once. The Submit button is
  shown only when submission is allowed.
- **Review:** queue of cases at the stop in the reviewer's units, oldest first, with score, reasons and warning count.
  Reviewers can open cases in their units read-only. Approve → Submitted; decline → Pending with the comment,
  editable; close → Closed (PD-24). Comments are limited to 8,000 characters; decline and close need one; nobody
  decides their own case. Each decision records reviewer, time, comment and the validation run it was based on.
- **Notifications (PD-11, PD-25):** the outbox holds emails and alerts; a header link shows the unread count; a
  notifications page lists them and marks them read. Change alerts come from the shelf, restrictions and client
  questions. Pending-review alerts are raised when the dashboard is read (a scheduler would do this in production).
- **Dashboard (prototype view):** by role — my pending applications, cases back from review, review queue size and
  oldest case, products available but switched off, scheduled carrier products, unread notifications, counts by
  status in scope; rejects arrive with increment 8.
- **API:** `POST /transactions/{id}/submit`, `GET /review-queue`, `POST/GET /transactions/{id}/decisions`,
  `GET /notifications`, `POST /notifications/{id}/read`, `POST /notifications/read-all`, `GET /dashboard`. Case
  actions now include `submit` and `decide`.
- **Seed:** Evelyn Park (Steady Rate 5, CA, replacement with a surrender charge) completed, attached, validated and
  submitted → `AX-YYYY-000001`, waiting in Morgan Chen's queue with an arrival email. Maria Delgado stays validated
  and ready to submit.
- **Found and fixed while building:** (1) the first version of migration 0008 rebuilt the transaction table to add
  the constraint, which fails on SQLite once other tables point at it (downgrade on seeded data); it now adds columns
  and a unique index without a rebuild, and up/down was checked on a seeded database. (2) The once-a-day limit on
  pending-review alerts compared real timestamps with the simulated clock; reminders are now counted from submission.
- **Changed earlier tests:** the increment-5 scope and filter tests now include the seeded Evelyn Park case; the
  case-actions test expects `submit`.
- **New provisional defaults:** PD-24, PD-25 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 178 passed (15 new: seeded queue and arrival email; submit without review (number, lock, next step, timeline); idempotent submit; refusals (failed, not validated, changed since, permission, scope); unique numbers; submit with review and arrival email to reviewers only; approve; decline back to the rep, revalidation required, resubmit keeps the number; close; decision checks (comment needed, bad outcome, 8,001 characters, non-reviewers, already decided); own case refused; change alerts and read state; pending-review alerts after 24 h and once a day; dashboard by role; audit chain) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 39 tests passed (4 new: review navigation, status banner, decision list, dashboard tiles); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0007 → 0008 in place; seed added the review case |
| Browser (fresh tabs, no console errors) | rep: dashboard tiles and counts; Maria Delgado → Submit → "Submitted · AX-2026-000002 · awaiting transmission", Validate and Submit gone. Reviewer: bell shows 1 unread; queue shows Evelyn Park with the AutoFail and both group reasons; case read-only with the decision form; declined with a comment → Pending, decision logged. Rep: decline email with the comment in Notifications; case editable, "Not ready to submit: the case came back from review…" |

## Increment 8 — Simulated transmission and rejects (2026-10-27)

Specification coverage: LA-TRN-01 (approved or not-review-stopped applications transmitted by file), LA-TRN-04
(reject files received; rejected business visible), LA-TRN-05 (transmission and file processing as batch work — run
inside the request in the prototype); BR-TRN-01; INT-02, INT-04; PD-07, PD-10. Subsequent premiums (LA-TRN-02) and
positions/valuations (LA-TRN-03) are Phase 2.

- Migration **0009**: transmission and reject fields on `annx_transaction` (added without a table rebuild);
  `annx_outbound_file`, `annx_inbound_file`, `annx_reject`.
- **Transmission (PD-26):** "Run transmission" (platform operator, `platform.operate`) writes one synthetic
  `annx.dtcc_application.v1` file per distributor and carrier to `<outbox_dir>/dtcc` (default
  `backend/annx_outbox/dtcc`, git-ignored; new setting `ANNX_OUTBOX_DIR`) and keeps it with its SHA-256. Only
  Submitted cases are sent; a case at review goes after approval. Each case becomes Transmitted, with the file on its
  timeline. Owner data in the file is name, date of birth and the last four digits of the tax ID only.
- **Rejects (PD-07):** the operator uploads an `annx.dtcc_reject.v1` file (or uses "Simulate a reject" on an
  outbound file). A matched record flags the case "Rejected by carrier" with code and reason, keeps it Transmitted
  and locked, adds it to the timeline, emails the rep, and shows it on the dashboard. Records that cannot be applied
  (unknown case, wrong carrier, not transmitted, already rejected) are listed on the file; an unreadable file is kept
  as Failed with the reason.
- **Visibility:** the operator sees all files; a distributor with `report.run` or Status of Business sees its own
  outbound files. Status of Business shows the reject flag and can filter to rejected cases; the case page shows a
  reject banner; dashboards list recent rejects (in scope) and, for the operator, cases awaiting transmission.
- **API:** `POST /transmission/runs`, `GET /transmission/outbound`, `GET /transmission/outbound/{id}`,
  `GET /transmission/outbound/{id}/sample-reject`, `POST/GET /transmission/inbound`; `GET /transactions?rejected=`.
- **No seed change:** run the transmission from the Transmission page to create files.
- **Changed earlier test fixture:** the test settings now give each test its own outbox folder.
- **Found and fixed while testing:** an unusable reject file was recorded with pydantic's generic first line
  ("1 validation error…"); it now names the field and the problem (e.g. `records: List should have at least 1 item`).
- **New provisional default:** PD-26 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 188 passed (10 new: run writes the file to the local folder, content and minimal owner data, case Transmitted and locked, second run sends nothing; only Submitted cases sent, review case after approval; who may run and see files; reject flags the case, keeps it Transmitted, timeline, rep email, dashboard and filter; records that cannot be applied; 3 unusable files kept as Failed; upload permissions; audit chains of the firm and the platform) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 43 tests passed (4 new: Transmission navigation, import result with problems, reject banner, dashboard rejects); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0008 → 0009 in place |
| Browser (no console errors) | operator: dashboard "1 awaiting transmission"; Run transmission → "1 case(s) transmitted in 1 file(s)", file `DTCC-APP-SRS01-EAC01-…-01.json` listed and present in `backend/annx_outbox/dtcc` (git status confirms it is ignored); Simulate a reject → "processed, 1 reject(s) applied". Rep: dashboard tile and list "AX-2026-000002 Maria Delgado NIGO-14 …"; case banner "Rejected by carrier"; timeline transmitted → rejected_by_carrier; Status of Business filter "rejected by carrier only" lists Maria Delgado with the flag (the filter checkboxes were set from the page script because the pane was not drawing for clicks) |
| Noted, not changed | Timeline entries by the platform operator show "System": the operator belongs to the platform partner, and names are looked up within the firm |

## Increment 9 — AI assistance (2026-10-27)

Specification coverage: LA-AI-01 (NIGO explanation), LA-AI-02 (suitability documentation review), LA-AI-06 (labelled;
accept, or dismiss with a reason; logged), LA-AI-07 (background job, client polls), LA-AI-08 (minimum, masked data),
LA-AI-09 (schema and cited codes checked; retry once, then rule-based text), LA-AI-10 (works with AI off), LA-AI-11
(test set), LA-AI-12 (versioned prompts recorded on each output); US-06, US-09; BR-AI-01…09; AC-AI-01, -02, -06,
-09. Profile explanation, restriction drafting and question mapping (LA-AI-03…05) are Phase 2.

- Migration **0010**: `annx_ai_output` (task, status, output, label, provider, model, prompt version and hash, hash of
  the masked input, attempts, errors, who asked, disposition with reason, who and when).
- **Reused from LifeAnnx, read-only:** personal-data masking, the Claude provider class, the verdict-language
  patterns. **Annx's own:** prompts and schemas (`nigo_explanation.v1`, `documentation_review.v1`), the gateway and
  answer checks (the code pattern allows underscores, which Annx codes use), offline and off providers, the service.
  No file under `backend/app` changed.
- **NIGO explanation (US-06):** for the latest validation's errors and warnings — one item per result, in order,
  with explanation, fix and owner, plus a draft client note with placeholders. The validation run is untouched
  (BR-AI-05). Refused when there is nothing to explain.
- **Documentation review (US-09):** for a case at the review stop, asked by a reviewer — quality rating, gaps from the
  DOC-* checklist, questions for the rep; no suitable/unsuitable verdict (an answer containing one is rejected).
- **Safety:** only the fields each task needs are sent; insurer names are replaced as whole phrases with
  `[COMPANY]`, then people's names, dates, identifiers and emails are masked. An answer that is not valid JSON, misses
  fields, mentions an unknown code, does not cover every result, or uses verdict language is retried once and then
  replaced by rule-based text (labelled as such). With `ANNX_AI_PROVIDER=off` every request returns rule-based text
  and the workflow (validate, submit) carries on.
- **New settings:** `ANNX_AI_PROVIDER` (offline | off | anthropic), `ANNX_ANTHROPIC_API_KEY`, model, effort, timeout and
  max tokens. No test or check in this increment called a real model.
- **API:** `POST /transactions/{id}/ai/nigo-explanation`, `POST /transactions/{id}/ai/suitability-review` (both 202,
  Queued), `GET /ai-outputs/{id}`, `GET /transactions/{id}/ai-outputs`, `POST /ai-outputs/{id}/actions`.
- **Web:** on the case page, "Explain the validation results (AI)" for the rep while Pending and "Suitability
  documentation review (AI)" for the reviewer while Under review: Ask AI, polling, the labelled answer with sources,
  Accept / Dismiss with a reason, the recorded decision, earlier answers kept.
- **Found and fixed while verifying:** (1) masking hid the word "annuity" in question text because the replaced
  insurer's name ("Bayside Annuity (fictional)") was scrubbed word by word; insurer names are now replaced as whole
  phrases, with a test. (2) The case timeline did not refresh after AI actions; it now does.
- **New provisional default:** PD-27 (added to the plan, §10).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 205 passed (17 new: explanation covers every result in order with owners, sources and a masked client note, validation unchanged; only minimum masked data sent; nothing to explain; test set of 6 broken or hostile answers → retry then rule-based text; valid model answer used after a provider error; AI off → rule-based text and submission still works; documentation review gaps, questions, no verdict, masking, stored with the case; review asked only by the reviewer and only at review; verdict answer rejected; accept / dismiss rules and timeline; permissions and scope; code pattern) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 46 tests passed (3 new: AI label, sources, accept/dismiss; rule-based label and recorded decision; review without verdict); build OK |
| Lint | ruff clean |
| Dev database | upgraded 0009 → 0010 in place |
| Browser | rep, Henry Osei: Ask AI → "AI-generated" answer, 18 errors and 1 warning each with owner and fix; dismissed with a reason → recorded. Reviewer, Evelyn Park (resubmitted to review for this check): documentation review "Adequate", gaps DOC-AUTOFAIL and DOC-WARNING-ANSWERS, two questions, question text intact after the masking fix; accepted → recorded, timeline updated, the approve/decline/close form unchanged. Fresh tab: no console errors (an older tab showed hot-reload errors and proxy errors from the API restart) |

## Increment 10 — Audit, end-to-end test, integration plan (2026-10-27)

Specification coverage: LA-AUD-01…04; US-20; AC-AUD-02, -03; AC-TRN-01 (end to end). Deliverables: audit screens,
Playwright end-to-end test, setup guide update, requirement status and test report, integration plan.

- **Audit (no migration):** reuses the LifeAnnx hash-chained audit log read-only. New `GET /audit` (filters: period,
  action prefix, person; paging; user names), `GET /audit/verify` (recomputes the chain and locates the first changed
  or missing event), `GET /audit/export` (CSV for a period with user, time, payload, previous hash and hash; the
  first line states the result of verifying the whole chain; the export is itself audited). No endpoint changes or
  deletes events. Requires `audit.view`; each partner sees only its own chain.
- **Web:** "Audit" (with `audit.view`): filters, events newest first with payload and hashes on click, Verify chain,
  Export period (CSV).
- **End-to-end test** (`e2e/annx.config.ts`, `e2e/annx-tests/workflow.spec.ts`): a rep chooses a product, validates
  (fails), asks AI and accepts the explanation, completes every wizard section, attaches the client ID, validates
  (passes, documents generated), submits (confirmation number); the platform operator runs the transmission; the rep
  sees the case Transmitted with the full timeline. It starts its own API and web server on ports 8110 / 5290 with
  a temporary `annx_e2e_*.db` and outbox folder, and stops them afterwards. The existing LifeAnnx e2e files were not
  changed.
- **Docs:** `01-local-setup.md` (new settings, end-to-end command, five-minute walkthrough), `03-integration-plan.md`
  (proposal only — decisions I-1…I-5, seven gated steps, risks, rollback), `04-requirements-status.md` (every MVP
  requirement with status and evidence; 87 MVP requirements: 75 Done, 8 Partly, 4 Not built).
- **Found and fixed by the end-to-end test:** moving to another wizard section while a save was still in progress
  sent the next save with an out-of-date version, which the server rightly refused as a conflict, so entries were
  lost. Section buttons are now disabled while a save is in progress (and the test waits for each save).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 212 passed (7 new: every kind of action exported with user and time; filters, order, paging, bad period; a changed event located; a removed event located; append-only and permissions; partner isolation; the export audits itself) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 49 tests passed (3 new: Audit navigation, chain intact, chain broken with location); build OK |
| End-to-end | 1 passed, run twice (25 s); afterwards nothing listens on 8110 / 5290; the running servers (8000, 8100, 5273) untouched |
| Lint | ruff clean |
| Browser (no console errors) | auditor: Verify chain → "All 59 events verified"; events newest first with names; filter "annx.review" → the decline and the review-stop creation |

## Unified platform U1 — One sign-in, two businesses: backend and database (2026-10-28)

Request: "Ebix LifeAnnx — Unified Life Insurance and Annuity Platform". Decisions D-1…D-4 approved with the
recommended answers. U1 covers the server side only; the selection page and switcher (U2), dashboards and Executive
Overview (U3) and the acceptance check (U4) follow.

- **One app, one database, one sign-in:** the Annx app now also serves the existing LifeAnnx life-insurance modules
  (identity, cases, rules, review, AI, integrations, audit) unchanged at `/api/v1`, next to Annx at `/api/annx/v1`,
  on the same database and the same sign-in (no second authentication system). LifeAnnx's own code, database and
  server are unchanged.
- **Migrations:** `0012` creates the LifeAnnx domain tables from LifeAnnx's own models; `0013` adds
  `annx_business_access` (user, business: life / annuity) and gives annuity access to every existing Annx user.
- **Business access enforced on the server:** every Annx API except sign-in and "who am I" requires annuity access;
  every LifeAnnx API requires life access (403 otherwise). Inside each business its own permissions still apply.
  Grants and revocations are audited. New `GET /api/annx/v1/platform/me` (name, organization, businesses).
- **Grants (D-3):** users created in Annx (admin screen or `auth provision`) get annuity. New command
  `python -m annx auth grant --email … --business life,annuity [--revoke] [--tenant …]`.
- **Seed (D-1, D-2):** LifeAnnx's own seed runs in the unified database (its demo users get life only); its life sample
  cases LA-1042 and LA-1055 (not the annuity case AN-2088) are also seeded into Summit Ridge Securities with the
  matching advisor, plus the NIGO rule set created and approved by two firm administrators.
- **Changed existing tests:** two foundation tests asserted the old separation (LifeAnnx keys absent → 401;
  `/api/v1` not mounted → 404); they now assert refusal by business access (403).
- **Fixed in the uncommitted sign-in code:** `auth reset-link` and `auth unlock` failed because the provision check
  read an option those commands do not have.
- **Note:** each Annx test now also seeds the LifeAnnx data, so the suite takes about 17 minutes (was much shorter).

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 247 passed (11 new: seeded businesses; platform/me; annuity-only refused life; life-only refused annuity; revoke effective at once and audited; Annx-created users get annuity; one session opens both and sees only the firm's life cases; life cases seeded into the firm; life readiness check and AI job in the unified app; LifeAnnx demo users and tenant isolation unchanged; CLI grant/revoke) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| Lint | ruff clean |
| Dev database | backed up to `annx_dev.before-u1.db`; upgraded 0011 → 0013; seed re-run (idempotent); abid.kazmi@ebix.com granted life and annuity |
| Running API (8100, restarted) | annuity-only key: annuity 200, life 403; life-only key: life 200, annuity 403; abid session: platform/me lists life and annuity, annuity 200, life cases LA-1042 and LA-1055, logout 204 then 401. LifeAnnx server on 8000 untouched |
| annx-web | not changed in U1; not re-run |

## Unified platform U2 — Business selection, switcher, hosted LifeAnnx pages, guards (2026-10-28)

Web only (annx-web); no backend or database change. LifeAnnx's own web app and files are unchanged.

- **Sign-in identity:** after sign-in the web app asks `GET /platform/me` (name, organization, businesses) and asks
  the Annx profile (`/me`) only when the user has the annuity business, so users with life only can sign in too.
- **Routes:** `/` sends a user with two businesses to `/admin/business-selection`, a user with one straight to it
  (`/admin/lifeannx` or `/admin/annx`), and a user with none to `/admin/no-access`. The Annx pages keep their paths
  (`/transactions`, `/review`, …); their Home moved from `/` to `/admin/annx`.
- **Business selection:** "Welcome to Ebix LifeAnnx" — "Select Your Business", one card per business the user has
  (Life Insurance — LifeAnnx, Annuity — Annx). Executive Overview comes with U3.
- **Header switcher:** All · Life Insurance · Annuity for users with both; one click switches, same session, no new
  sign-in. The menu next to it is the menu of the business being worked in (Annx menu by Annx actions; LifeAnnx
  menu by LifeAnnx permissions, as in LifeAnnx's own header). Users with one business see its name only.
- **Hosted LifeAnnx pages:** cases, case detail, best-interest reviews, rules, audit and integrations from
  `frontend/src`, imported read-only and used unchanged under `/admin/lifeannx/…`. They get the platform session
  through LifeAnnx's own session provider; their links to `/cases/…` and `/reviews/…` open inside the life business.
  The dev server now also forwards `/api/v1` to the Annx API.
- **Guards:** a page of a business the user does not have shows "No access to …" instead of the page, and its API
  is never called (the server refuses it as well, U1). Sign-out clears the session for both businesses.
- **Changed existing tests:** two sign-in tests answer the new `/platform/me` call. (The navigation tests needed no
  change: they do not check the Home address.)
- **Found while testing:** an intermittent unhandled error came from the new test's own stub (it answered a case
  detail with an empty list); the stub now answers "not found". After a header change, a user with one business
  saw the other business's name on its "No access" page; it now names their own business.
- **Not yet (U3):** dashboards per business (life cases only; LifeAnnx annuity cases labelled legacy, D-1) and the
  Executive Overview (D-4). LifeAnnx pages do not send an expired session back to the sign-in page by themselves
  (their own client has no such hook); signing out and in again fixes it.

**Evidence:**

| Check | Result |
|---|---|
| annx-web | typecheck clean; 63 tests passed (8 new: selection with both cards; open each business and switch without signing in; life-only user lands in Life and is refused Annuity without the Annx profile being asked; annuity-only user refused Life without any life API call; LifeAnnx links stay inside Life; sign-out clears both; landing rules; business of a page); passed in 6 repeated runs; build OK |
| LifeAnnx web tests | 18 passed (unchanged) |
| End-to-end | 3 passed (sign-in, sign-out, password and SSO pages; rep workflow to transmission); test servers stopped afterwards |
| Backend | not changed in U2 (U1: Annx 247, LifeAnnx 159 passed) |
| Browser (fresh tab, no console errors) | abid (both): `/` → Select Your Business with both cards → Life Insurance: LA-1042, LA-1055; case LA-1042 opened inside Life; menu Cases, Best-interest reviews, Rules, Audit, Integrations → switcher Annuity: Annx Home and dashboard, Status of Business, without signing in again. `lax_dev_summit_cm` (life only): lands on Life cases; `/transactions` → "No access to Annuity". The verification session was ended afterwards |

## Unified platform U3 — Business dashboards and Executive Overview (2026-10-28)

- **Backend (read-only, no migration):** `GET /api/annx/v1/platform/life-dashboard` (life access and LifeAnnx
  `case:read`) and `GET /api/annx/v1/platform/overview` (any signed-in user; one section per business the user has,
  null otherwise). Every figure reuses its business's own visibility: LifeAnnx's case list for life (an advisor
  counts only their own cases) and Annx's search, review queue and reject list for annuity. Unlike the Annx
  dashboard, the overview creates no review-reminder notifications.
- **Life Insurance dashboard** (`/admin/lifeannx`, D-1): life cases only — tiles (life cases, open and overdue
  requirements, cases with overdue requirements, open tasks), counts by status, "Needs attention" (overdue) and
  "Recently updated" tables linking into the LifeAnnx case pages, and LifeAnnx's annuity cases listed apart and
  labelled **legacy**, not counted. "Dashboard" is the first item of the life menu; Cases and the other LifeAnnx
  pages are unchanged.
- **Annuity dashboard** (`/admin/annx`): the existing Annx Home, unchanged.
- **Executive Overview** (`/admin/executive-overview`, D-4): counts only, side by side per business, each with
  "Open dashboard". Linked from the selection page (card) and the header switcher ("Overview") for users with both
  businesses.
- **Selection cards** now show two real counts each and "Open … Dashboard" buttons, as in the approved plan.
- **Changed existing tests:** the U2 web tests now expect Life to open on its dashboard instead of the case list.
- **Found, not fixed (pre-existing, needs your decision):** the end-to-end workflow failed 2 of 3 runs while the
  backend suite was loading the machine, and passed 3 of 3 when idle. Cause: the Annx attachments panel loads
  through LifeAnnx's shared `useLoad`, which does not discard an out-of-date response; a refresh started by the
  previous save can arrive after the upload's answer and show the requirement as "missing" again (the file is stored;
  a reload shows it). Code unchanged since the last commit; not caused by U1–U3.

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 251 passed (4 new: life dashboard counts life only and lists AN-2088 as legacy; advisor sees only own cases, annuity-only user refused; overview has a section per business; overview counts match the Annx dashboard and add no notifications) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 67 tests passed (4 new: card counts and Executive Overview card; life dashboard figures and legacy label; overview counts only; one-business overview); 3 repeated runs; build OK |
| LifeAnnx web tests | 18 passed (unchanged) |
| End-to-end | 3 passed in 3 runs on an idle machine; 2 of 3 runs failed under load (attachments race above) |
| Lint | ruff clean |
| Browser (fresh tab, no console errors) | abid: selection cards "2 Life cases · 2 Overdue requirements" and "7 Annuity applications · 1 Waiting for review", Executive Overview card → Life dashboard (2 life cases, LA-1042/LA-1055 linked into the case pages) → Executive Overview (Life 2 · 2 · 0 · 0 legacy; Annuity 7 · 1 · 1, pending 5 · under review 1 · transmitted 1). `lax_dev_summit_cm`: life dashboard with AN-2088 under "Legacy annuity cases". The verification session was ended afterwards |

## Unified platform U4 — Acceptance verification, attachments fix (2026-10-28)

Report: [`05-unified-platform-acceptance.md`](05-unified-platform-acceptance.md) — every acceptance criterion with
the evidence that was actually executed.

- **Attachments fix (approved):** the Annx attachments panel keeps the newest answer — an out-of-date refresh after
  a save no longer shows an uploaded requirement as missing. LifeAnnx's shared `useLoad` is unchanged. New web test
  `attachments.test.tsx` reproduces the order of events (fails on the old code, passes now).
- **New end-to-end test** `e2e/annx-tests/platform.spec.ts`: an administrator signs in with a password, sees both
  businesses, opens Life (dashboard, case, readiness check) and Annuity, switches and opens the Executive Overview on
  one session; life-only and annuity-only users are refused the other business in the browser and through the API.
  The e2e set-up provisions a QA administrator with both businesses in its throwaway database.
- **New backend tests** `test_acceptance.py` (AC-8, AC-9): no life-business imports in Annx business modules; life
  rule changes leave Annx validation identical; life findings only from life rules; migrations 0012/0013 leave every
  existing row unchanged and are reversible; audit chains intact after both businesses are used; LifeAnnx
  integrations work in the unified app.
- **Dev database check (read-only):** 483 of 485 rows from before U1 identical, the 2 others are sign-in bookkeeping;
  all 6 audit chains verify.
- **Not fixed (needs a decision):** `workflow.spec.ts` operator locator `{ name: "Transmission" }` also matches the
  dashboard tile "Awaiting transmission"; proposed `exact: true`.
- A session for your account could not be created for the browser walkthrough this time (the permission check
  refused it); the walkthrough used developer keys, and the e2e test covers the administrator's password sign-in.

**Evidence:** Annx backend 257 passed · LifeAnnx backend 159 passed · annx-web 69 passed, typecheck and build OK ·
LifeAnnx web 18 passed · Annx e2e 5 passed in 3 runs under load · LifeAnnx e2e 1 passed · ruff clean · browser
(annuity-only reviewer: Annx dashboard, Life refused, overview Annuity only; no console errors).

**Follow-up (approved):** the `workflow.spec.ts` operator locator now uses `{ name: "Transmission", exact: true }`.
Annx end-to-end set afterwards: 5 passed in each of 5 runs while the Annx backend suite loaded the machine.

## PRD Phase 1 — Additive hardening (2026-10-28)

From the PRD gap assessment ([06-prd-gap-assessment.md](06-prd-gap-assessment.md)), roadmap Phase 1: the items that
need no product-owner decision. Phases 2–6 wait for the answers to the assessment's open questions.

- **Correlation IDs and request logs** (`annx/observability.py`; DD-03, NFR-07, BR-10): every response carries
  `X-Correlation-ID` (a safe caller value is kept, otherwise a new one); one JSON log line per request (method, path,
  status, duration; no bodies, query strings or personal data); an unexpected error returns a generic message with
  the reference and no internals. Before this, nothing configured the annx loggers, so info lines were dropped.
- **Submission attempts** (migration 0014, `annx_submission_attempt`; BR-07, AC-08): every submit (accepted, sent to
  review, repeated), transmission and carrier reject is recorded with its outcome, reference, actor and correlation
  ID; `GET /transactions/{id}/attempts`; a "Submission attempts" card in the application. Refused submissions are
  rolled back and appear only in the request log.
- **Latest editor** (migration 0014, `annx_transaction.updated_by`; DD-02): set wherever the timeline records a
  change; shown as "Last change by". Existing rows stay empty until their next change.
- **Shelf re-check at validation** (EC-07): a product the firm switched off for the application's business unit
  after the draft started now gives the error SHELF-OFF, so the case cannot be submitted.
- **Unsaved-change protection** (FR-009, EC-04): moving to another step with unsaved edits asks Save and go /
  Discard changes / Stay here; refresh or close triggers the browser's leave warning. In-app links outside the wizard
  (header menu) are not guarded (the router in use has no navigation blocker).
- **Session end on the hosted LifeAnnx pages** (EC-01): a 401 from `/api/v1` ends the platform session and returns
  to sign-in with "Your session ended" (LifeAnnx's own client is unchanged; the platform watches its responses).
- **Docs:** `04-requirements-status.md` corrected for sign-in (78 Done, 9 Partly, 0 Not built).
- **Changed existing test:** `test_acceptance` compared whole rows across the migrations; with the new empty column
  it now compares the columns that existed before and asserts `updated_by` is the only new column.
- **Not explained:** in the first loaded regression batch, two Annx end-to-end runs had a test-worker crash (Windows
  0xC0000409) and one web run had 2 unhandled errors; neither was captured, and neither recurred in later runs.

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 266 passed (9 new: correlation header, safe and unsafe caller IDs, JSON log line without query values, safe 500 with reference; attempts for submit, transmission and reject; repeated submit; attempt visibility; latest editor; shelf switch-off caught and cleared) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 71 passed (2 new: unsaved-change reporting; life-page 401 returns to sign-in); build OK |
| LifeAnnx web tests | 18 passed (unchanged) |
| End-to-end | Annx 8 passed (3 new: unsaved-change prompt, attempts with the submitting request's reference, life page returns to sign-in), 3 runs in a row under load; LifeAnnx 1 passed |
| Lint | ruff clean |
| Dev database | backed up to `annx_dev.before-phase1.db`; upgraded 0013 → 0014; API on 8100 restarted (header and JSON log lines confirmed); port 8000 untouched |
| Browser | rep on Henry Osei: changed Plan type, clicked Parties → prompt shown; Discard → nothing saved (version 3 unchanged); no console errors |

## PRD Phase 3 — New life case from a configurable catalogue (2026-10-28)

Decision from the user: the PRD's New Application journey covers life business too. Gap assessment module M1
(FR-005, FR-006, FR-007, BR-03, BR-05, BR-06, BR-09, AC-03, AC-04; also EC-08 for screens using the new flow).
LifeAnnx's own code is unchanged.

- **Life product catalogue** (migration 0015, `annx_life_product`): code, versioned name, carrier, life product type
  and, for UL/IUL/VUL, the current illustration version. A change makes a new version and retires the old one; retire
  removes a product from new cases; every change is audited. Managed by LifeAnnx administrators (the role that
  manages rule sets, `ruleset:manage`) on the new **Products** page. Seeded with the three life products the LifeAnnx
  sample cases already name (Level Term 20, Term 30, Summit Index UL) for each organization with life business.
- **New case** (`POST /api/annx/v1/platform/life-cases`, Idempotency-Key): the product must be an active catalogue
  entry (checked on the server); the case is created by LifeAnnx's own case service (same permissions, case number,
  events and audit as `POST /api/v1/cases`), so advisors create their own cases and case managers choose the advisor
  (`GET /platform/life-advisors`); administrators cannot create cases, as in LifeAnnx. The catalogue product and
  version are recorded (`annx_life_case_origin`); IUL/UL/VUL cases get the product's current illustration version.
- **Guided application** (`/admin/lifeannx/cases/{id}/application`): seven steps (insured and owner; policy and
  payment; beneficiaries; health; producer and replacement; signatures and forms; review) writing exactly the
  sections the LifeAnnx NIGO rules read. Each section is checked for types and formats on the server
  (`PUT /platform/life-cases/{id}/sections/{section}`), saved through LifeAnnx's own case update, refused when stale
  (version), and field errors are shown next to the step. Completeness stays with the LifeAnnx readiness check.
  Unsaved-change prompt as in the annuity wizard. "Continue application" links on the Life dashboard for draft and
  NIGO cases.
- **Provisional, for the product owner (PD-28):** the health questions are the two from the LifeAnnx sample case
  (H1 tobacco, H4 heart condition) until the official set is given; payment methods offered are EFT and check; the
  full SSN and bank account numbers are not collected (no readiness rule needs them).
- **Not changed:** `POST /api/v1/cases` and the partner integration still work as before.

**Evidence:**

| Check | Result |
|---|---|
| Annx backend tests | 275 passed (9 new: catalogue seeded and life-only; catalogue validation, versioning, retire and audit; advisor creates from an active product; repeated create returns the same case; inactive products and LifeAnnx create rules; illustration version carried; section formats checked and saved through LifeAnnx; scope, status and legacy annuity cases respected; a fully captured case passes the LifeAnnx readiness check with no blockers) |
| LifeAnnx backend tests | 159 passed (unchanged) |
| annx-web | typecheck clean; 78 passed (7 new: product choice and single create; case manager chooses the advisor; section saves with version; server field errors shown; unsaved-change prompt; read-only after submission; catalogue form); build OK |
| LifeAnnx web tests | 18 passed (unchanged) |
| End-to-end | Annx 9 passed (1 new: advisor creates from the catalogue, a wrong state is refused, all steps saved, readiness check on the case shows 0 blockers), 3 runs in a row under load; LifeAnnx 1 passed |
| Lint | ruff clean |
| Dev database | backed up to `annx_dev.before-phase3.db`; upgraded 0014 → 0015; seed re-run (3 products in annx-summit, summit, harbor); API on 8100 restarted; port 8000 untouched |
| Browser (no console errors) | advisor: New life case lists the three products; LifeAnnx administrator: Products page with change and retire |

## Required entries and the Validate gate (2026-10-28)

User decision (replaces PD-23 for the wizard): required fields are marked, users see what is missing or invalid while
they fill the steps, and Validate does not run until every required entry is there. Saving a partly filled step still
works, so drafts are kept.

- **One rule set, from the server:** `engine.required_fields` lists the entries `engine.completeness` requires, with
  the same conditions (joint owner, separate annuitant, replacement or exchange, payout option, product allocations);
  the firm's required client questions are added from the suitability evaluation. A parametrised test checks that the
  two can never drift apart. `GET /transactions/{id}/completeness` reports required, missing and (for drafts) invalid
  entries; `POST` checks the unsaved draft of one section while the user types, saving nothing.
- **Validate gate:** `POST /transactions/{id}/validate` is refused (422, "Complete the required information first",
  with the missing list) and records no run while anything required is missing. Carrier rules, firm restrictions and
  suitability results still come from Validate, which needs complete data.
- **Wizard:** a red * on every required field (with "(required)" for screen readers); the message under the field;
  "Still needed in this step" above the form; the count of missing items next to each step; save errors shown at
  their field; Validate off with "Complete the required information first (n)" and a link to each item's step.
- **Fixed:** the Parties step had no joint-owner inputs although a joint owner type requires them, so those
  validation errors could not be corrected; the inputs now appear when the plan's owner type is joint. A saved
  application holding null for a person crashed the new fields (found in the browser on Henry Osei); fixed and covered
  by a test.
- **Changed existing tests:** three validation tests validated incomplete applications on purpose; they now complete
  the required entries (sources, determinism) or expect the refusal (replacement case). The end-to-end workflow now
  checks that Validate is off for a new application, then fails validation on a carrier rule (premium below the
  minimum) for the AI explanation, before continuing as before.

**Evidence:** Annx backend 295 passed (20 new in test_required_fields, 14 of them the drift guard); LifeAnnx backend 159;
annx-web 81 at that point (3 new); LifeAnnx web 18; Annx end-to-end 9 passed 3 runs in a row under load; LifeAnnx
end-to-end 1; browser: Henry Osei shows step counts (Parties 6, Payments 3, …), marks, messages, joint-owner fields
and Validate off with 18 items.

## Create new application on the Life dashboard (2026-10-28)

- The Life Insurance dashboard header has a **Create new application** button on the right: same place, shared
  `btn btn-primary` style and `Link` navigation as "New application" on the annuity Status of Business page. It opens
  the life workflow (`/admin/lifeannx/new`, New life case) and is shown only to LifeAnnx roles that may create cases
  (`case:edit`: advisors, case managers), as the annuity button is shown only with `transaction.create`. No new
  component; dashboard figures, tables and links unchanged.
- **Files:** `annx-web/src/platform/LifeDashboard.tsx`; tests in `annx-web/src/platform/life-capture.test.tsx` and
  `e2e/annx-tests/life-capture.spec.ts` (the life journey now starts from this button).

**Evidence:** annx-web 83 passed (2 new: button in the header with the shared style, opens the life route and not
`/transactions/new`, dashboard still shown; hidden for roles without case:edit); Annx end-to-end 9 passed (the life
journey clicks the button, lands on New life case, and completes a case with 0 readiness blockers); LifeAnnx web 18,
LifeAnnx end-to-end 1; browser on the local app: flush right in the header at 1366 px, wraps under the title at
375 px with no sideways scroll, click opens New life case, not shown to a LifeAnnx administrator.

## Full administrator access (2026-10-28)

User decisions: administrators get every life permission through LifeAnnx's own role table (one model for the
server and the screens); separation of duties still binds administrators; annuity carrier and platform screens stay
behind organization boundaries and are tested with separate QA administrator accounts.

- **Inspection:** the LifeAnnx administrator lacked 7 of 16 permissions (case edit, submit, submit override, review
  edit, review decide, AI request, AI dispose), so the server refused those actions and the screens hid their buttons
  (for example Create new application, Submit case). Server checks and the screens' permission list both read
  `ROLE_PERMISSIONS`. On the annuity side the administrator account already holds all 20 actions a distributor can
  have; the 6 others are carrier or platform actions (organization boundaries, not role restrictions).
- **Change (LifeAnnx code, approved):** `ROLE_PERMISSIONS[admin] = frozenset(Perm)` in
  `backend/app/modules/identity/permissions.py`. Other roles are unchanged.
- **Kept:** four-eyes rule-set activation (a different admin activates) and no deciding a review you submitted; the
  life-case rule that someone other than the advisor names the advisor; organization and tenant isolation; business
  access per user; authentication. No secrets are shown.
- **Tests changed:** LifeAnnx `test_ai_api` (an admin may now request AI) and `test_review` (an admin may decide a
  review), Annx `test_life_capture` (an admin creates a life case once an advisor is named; a reviewer is refused).
  New: LifeAnnx `test_admin_access` (admin holds every permission; advisor, case manager and reviewer keep exactly
  their previous sets; `/api/v1/me` lists all 16 for an admin) and a test that an admin cannot decide a review they
  submitted.
- **Not done yet (waiting for approval and a password choice):** QA administrator accounts in the carrier and
  platform organizations.
- **Note:** the standalone LifeAnnx server on port 8000 runs the same code and gets the change at its next restart;
  it was not restarted.

**Evidence:** LifeAnnx backend 163 passed (4 new); Annx backend 295 passed; annx-web 83; LifeAnnx web 18; Annx
end-to-end 9; LifeAnnx end-to-end 1; live API on 8100: `/api/v1/me` for an admin lists 16 permissions; browser (local
app, LifeAnnx administrator): Create new application on the dashboard, menu with New case and Products, Submit case
on a case page, no console errors.
