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
