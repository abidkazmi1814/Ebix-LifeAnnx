# 05 · Functional requirements and acceptance criteria

**Columns:** *Origin* — Existing / New / AI (see [01 §2](01-sources-and-scope.md#2-labelling-conventions));
*Evidence* — `[Core]`, `[Proposed]`, `[TBD]`, `[Derived]`; *Priority* — as stated in SPEC §4 (Must / Should /
Later); *Release* — SPEC §6 (MVP, Phase 2, Future, or Unassigned → Q-20).

**Acceptance criteria** use Given / When / Then. Criteria quoted or paraphrased from a SPEC user story cite it
(`US-nn`). Criteria marked `[Derived]` restate the source requirement in testable form and must be confirmed in
business review. No acceptance criterion introduces a business value (limit, threshold, format) that the sources do
not state.

---

## LA-ACC · Access and organization

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-ACC-01 | Users sign in manually with partner code, user ID and password | Existing | `[Core]` | Must | MVP | SPEC FR-01, §10 |
| LA-ACC-02 | Users reset passwords through an emailed link that is valid for 24 hours and usable once | Existing | `[Core]` | Must | MVP | SPEC FR-01, §10 |
| LA-ACC-03 | Passwords: at least 8 characters including a number, a special character, a letter and an uppercase letter; no reuse of the last 6; expiry defined by the client. LifeAnnx keeps this policy, aligned to current NIST guidance (length over forced rotation) where clients agree | Existing + New | `[Core]` + `[Proposed]` | — | MVP | SPEC §10 |
| LA-ACC-04 | Users sign in through SSO (SAML; OIDC proposed) or pass-through authentication (proprietary or SAML format); MFA is the default; manual login only where SSO is unavailable | Existing + New | `[Core]` + `[Proposed]` | Must | MVP | SPEC FR-01, US-01, §10 |
| LA-ACC-05 | Idle sessions end after a firm-configurable timeout (baseline: distributor users 20 minutes, carrier test sites 60 minutes); wizard entries up to the last screen are saved | Existing + New | `[Core]` + `[Proposed]` | Must | MVP | SPEC FR-01, §10 |
| LA-ACC-06 | Administrators maintain a business-unit hierarchy with unlimited levels | Existing | `[Core]` | Must | MVP | SPEC FR-02, §9 |
| LA-ACC-07 | Administrators compose roles from actions and assign one role across business units or a role per business unit | Existing | `[Core]` | Must | MVP | SPEC FR-02, US-02 |
| LA-ACC-08 | Authorization is enforced in the API and in the database (row-level security by partner) | New | `[Proposed]` | — | MVP | SPEC §10 |
| LA-ACC-09 | Administrators create and maintain users and their role assignments | Existing | `[Core]` | Must | MVP | SPEC §2 flow 7, §9 |
| LA-ACC-10 | Each environment has separate accounts; production data is never copied to lower environments unmasked | New | `[Proposed]` | — | MVP | SPEC §10 |

**Acceptance criteria**

- **AC-ACC-01** `[Derived]` Given a valid partner code, user ID and password, when the user signs in, then a session is created scoped to that partner, the user's business units and role actions.
- **AC-ACC-02** `[Derived]` Given a reset link older than 24 hours or already used, when it is opened, then the reset is refused.
- **AC-ACC-03** `[Derived]` Given a new password that breaks a policy rule or matches one of the last 6, when it is saved, then it is rejected with the rule it breaks.
- **AC-ACC-04a** (US-01) Given a valid SSO or pass-through token, when the user opens LifeAnnx, then they land on the case list or the requested new application without a login screen.
- **AC-ACC-04b** (US-01) Given an invalid token, then access is refused and the attempt is logged.
- **AC-ACC-05** `[Derived]` Given a firm timeout of *n* minutes, when a user is idle for *n* minutes, then the session ends and wizard entries made before the timeout are still present at next sign-in.
- **AC-ACC-07** (US-02) Given a role without "edit transaction", when its user opens a case, then no edit action is shown and the API rejects edits with 403.
- **AC-ACC-08** `[Derived]` Given a user of partner A, when they request any record owned by partner B, then no data is returned.

## LA-SOB · Status of Business (case list)

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-SOB-01 | A filterable, sortable case list shows only cases within the user's hierarchy and role scope; filters include status, rep, date range and free text | Existing | `[Core]` | Must | MVP | SPEC FR-03, US-03, §9 |
| LA-SOB-02 | Each case offers only the actions allowed by the user's role and the case status | Existing | `[Core]` | Must | MVP | SPEC FR-03 |
| LA-SOB-03 | The user's column settings persist | Existing | `[Core]` | Must | MVP | SPEC US-03 |

**Acceptance criteria**

- **AC-SOB-01** (US-03) Given the hierarchy, when a rep opens the case list, then only cases in their scope appear; filters and sorting apply without page reload; column settings persist.
- **AC-SOB-02** `[Derived]` Given a Submitted case, when a rep views it, then no edit action is offered.

## LA-TXN · Transaction capture

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-TXN-01 | The rep selects state, carrier and transaction type; only products that are active and allowed by the carrier profile and firm restrictions are listed | Existing | `[Core]` | Must | MVP | SPEC §3.3 step 4.1, US-04, FR-12, FR-13 |
| LA-TXN-02 | A new-application wizard covers: state/carrier/product, plan, features, parties, payments (including 1035 exchange and replacement), allocations and programs, payout, authorizations, client questions, producer and splits | Existing | `[Core]` | Must | MVP | SPEC FR-04 |
| LA-TXN-03 | Carrier and firm questions are shown and required according to their display and required conditions | Existing | `[Core]` | Must | MVP | SPEC §3.3 step 4.3, §8 QUESTION |
| LA-TXN-04 | MVP product scope: one carrier's fixed and indexed annuity products | Existing | `[Core]` | — | MVP | SPEC §6 |
| LA-TXN-05 | A transaction is editable while Pending and after a review decline; editing is locked after submission otherwise | Existing | `[Core]` | Must | MVP | SPEC FR-06, US-10, §3.5 |
| LA-TXN-06 | A Pending transaction can be deleted | Existing | `[Core]` (state model only) | — | MVP | SPEC §3.5 |
| LA-TXN-07 | An additional (subsequent) premium wizard starts from the in-force contract list and prefills contract, owner and producer data | Existing | `[Core]` | Should | Phase 2 | SPEC FR-09, US-19 |
| LA-TXN-08 | Wizard progress is saved up to the last screen | Existing | `[Core]` | — | MVP | SPEC §10 |
| LA-TXN-09 | Maintenance transactions on in-force contracts | Existing | `[TBD]` | Later | Future | SPEC FR-10, §12 — **do not implement** |

**Acceptance criteria**

- **AC-TXN-01** (US-04) Given state, carrier and transaction type, when the rep picks a product, then only active products allowed by the carrier profile and firm restrictions are listed.
- **AC-TXN-02** `[Derived]` Given an MVP product, when the rep opens the wizard, then every section listed in LA-TXN-02 that the product profile uses is available. (Section field content comes from the carrier profile and forms — G-19.)
- **AC-TXN-03** `[Derived]` Given a question whose display condition is false, then it is not shown; given its required condition is true, then validation reports it if unanswered.
- **AC-TXN-05** `[Derived]` Given a Submitted case not declined at review, when anyone attempts to edit it, then the edit is refused.
- **AC-TXN-07** (US-19) Given a contract in the rep's book, when they start an additional premium, then contract, owner and producer data are prefilled.

## LA-VAL · Validation

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-VAL-01 | Validate applies, in order, carrier product rules (loaded from product profiles), firm restrictions, and suitability scoring with stop conditions | Existing | `[Core]` | Must | MVP | SPEC FR-05, §3.3 steps 5.1–5.3, §7 |
| LA-VAL-02 | Each error and warning has a code, a source (carrier profile, firm restriction or suitability), a field with a link to it, and a message | Existing | `[Core]` | Must | MVP | SPEC FR-05, US-05, §9 example |
| LA-VAL-03 | Errors block submission; warnings do not | Existing | `[Core]` | Must | MVP | SPEC US-05 |
| LA-VAL-04 | The result includes pass/fail, the suitability score and whether a review stop is required | Existing | `[Core]` | Must | MVP | SPEC §9 example |
| LA-VAL-05 | An answer flagged AutoFail forces review; a question-group score that passes its threshold routes the case to the review stop | Existing | `[Core]` | Must | MVP | SPEC US-17, FR-16 |
| LA-VAL-06 | An answer flagged Warning produces a warning for reviewer attention | Existing | `[Derived]` from FR-16 and §9 example `SUIT-Q12-WARN` | Must | MVP | SPEC FR-16, §9 |
| LA-VAL-07 | When validation passes, forms and documents are generated | Existing | `[Core]` | Must | MVP | SPEC §3.3 step 5.4 |
| LA-VAL-08 | Each validation result is logged | New | `[Proposed]` | Must | MVP | SPEC §11 sequence, FR-21 |

**Acceptance criteria**

- **AC-VAL-02** (US-05) When the rep validates, then each error and warning names the field, links to it and states its source (carrier rule or firm rule).
- **AC-VAL-03** (US-05) Given at least one error, then Submit is unavailable; given only warnings, then Submit is available.
- **AC-VAL-05a** (US-17) Given an answer with AutoFail, when the rep validates, then the case is marked review-required.
- **AC-VAL-05b** (US-17) Given a group score that passes its threshold, when the case is submitted, then it is routed to the review stop.
- **AC-VAL-09** `[Derived]` (determinism, SPEC §7 "same answer every time") Given the same transaction data and the same active rule versions, when validation runs twice, then the results are identical.

## LA-SUB · Submission

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-SUB-01 | Submission is allowed only after a validation pass with no open errors | Existing | `[Core]` | Must | MVP | SPEC FR-06, US-07 |
| LA-SUB-02 | Submission assigns a unique confirmation number, shown to the rep | Existing | `[Core]` | Must | MVP | SPEC FR-06, US-07 |
| LA-SUB-03 | Submission locks editing (unless later declined at review) | Existing | `[Core]` | Must | MVP | SPEC FR-06 |
| LA-SUB-04 | The case moves to review, signature or transmission according to the firm's workflow; the response states the new status and next step | Existing | `[Core]` (signature step `[TBD]`) | Must | MVP | SPEC FR-06, US-07, §9 example |

**Acceptance criteria**

- **AC-SUB-01** (US-07) Given no open errors, when the rep submits, then a unique confirmation number is shown, the case locks, and it moves to review, signature or transmission per firm workflow.
- **AC-SUB-02** `[Derived]` Given the latest validation has errors, or the transaction changed since it was validated, when the rep submits, then submission is refused. (Whether a change after validation requires re-validation is not stated — Q-23.)
- **AC-SUB-03** `[Derived]` Given two submissions, then their confirmation numbers differ. Number format is not specified (Q-24).

## LA-REV · Review

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-REV-01 | Reviewers have a review queue of cases at their stop | Existing | `[Core]` | Must | MVP | SPEC §9, FR-07 |
| LA-REV-02 | Cases are routed to a review stop by suitability score and stop conditions | Existing | `[Core]` | Must | MVP | SPEC FR-07, US-08, US-17 |
| LA-REV-03 | Reviewers see the case read-only | Existing | `[Core]` | Must | MVP | SPEC FR-07, §2 flow 5 |
| LA-REV-04 | Reviewers approve, decline or close with comments of up to 8,000 characters | Existing | `[Core]` | Must | MVP | SPEC FR-07 |
| LA-REV-05 | A decline returns the case to the rep, editable, with the reviewer's comment; an approval lets it proceed | Existing | `[Core]` | Must | MVP | SPEC US-10, §2 flow 5 |
| LA-REV-06 | Every decision is logged with time and reviewer | New | `[Proposed]` | Must | MVP | SPEC US-10, FR-21 |
| LA-REV-07 | One review stop in MVP; multiple review stops in Phase 2 | Existing | `[Core]` | Must | MVP / Phase 2 | SPEC §6, §12 |

**Acceptance criteria**

- **AC-REV-02** (US-08) Given a suitability score above the threshold or a stop condition, when the case is submitted, then it appears in the reviewer's queue and the reviewer receives the arrival email.
- **AC-REV-04** `[Derived]` Given a comment longer than 8,000 characters, when the reviewer saves the decision, then it is rejected.
- **AC-REV-05** (US-10) When the reviewer declines, then the case returns to the rep editable with the comment; when the reviewer approves, then it proceeds.
- **AC-REV-06** (US-10) Every decision is logged with time and reviewer.

## LA-DOC · Documents and forms

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-DOC-01 | Generate a pre-filled application PDF | Existing | `[Core]` | Must | MVP | SPEC FR-08, §6 |
| LA-DOC-02 | Generate a transaction detail report | Existing | `[Core]` | Must | MVP | SPEC FR-08, §6 |
| LA-DOC-03 | Generate pre-filled suitability and disclosure PDFs | Existing | `[Core]` | Must | MVP (DEC-03) | SPEC FR-08 |
| LA-DOC-04 | Upload attachments and track their completion status | Existing | `[Core]` | Must | MVP (DEC-03) | SPEC FR-08, §9 |
| LA-DOC-05 | Carrier forms administrators upload form fragments and form definitions, schedule and activate them | Existing | `[Core]` | Should | Phase 2 | SPEC FR-14 |

**Acceptance criteria**

- **AC-DOC-01** `[Derived]` Given a transaction that passed validation, then a pre-filled application PDF and a transaction detail report are available on the case.
- **AC-DOC-04** `[Derived]` Given required attachments, then the case shows each attachment's completion status. (Which attachments are required, and whether incomplete attachments block submission, is not stated — Q-25.)

## LA-PRD · Carrier product onboarding

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-PRD-01 | Carrier users upload a profile message file containing product and distributor profiles (ACORD format; version to confirm) | Existing | `[Core]` | Must | MVP | SPEC FR-11, §3.4, §9 |
| LA-PRD-02 | A message shows status New → In process → Accepted or Failed | Existing | `[Core]` | Must | MVP | SPEC US-11 |
| LA-PRD-03 | The message is parsed into product and distributor profiles | Existing | `[Core]` | Must | MVP | SPEC §3.4 step 2.2 |
| LA-PRD-04 | Each profile is validated against schema and business rules and shows Valid or Invalid with its error count | Existing | `[Core]` | Must | MVP | SPEC §3.4 step 2.3, US-11 |
| LA-PRD-05 | Valid profiles are deployed and product profiles bound to distributor profiles | Existing | `[Core]` | Must | MVP | SPEC §3.4 step 2.4 |
| LA-PRD-06 | Product profiles are activated now or on a scheduled date; a product profile becomes active only when a linked distributor profile is active | Existing | `[Core]` | Must | MVP | SPEC §3.4 step 2.5, §3.5 |
| LA-PRD-07 | Profiles are promoted to the next environment | Existing | `[Core]` | Must | MVP (DEC-03) | SPEC FR-11, §3.4 step 2.6 |
| LA-PRD-08 | For a scheduled product that is not active, LifeAnnx shows the blocking distributor profile | Existing | `[Core]` | Must | MVP | SPEC US-12 |
| LA-PRD-09 | Profile status history is kept and the message file is kept in object storage. Purge rules apply but are not defined: **build no purging until G-31 is answered** | Existing | `[Core]` (purge rules undefined — G-31) | Must | MVP (DEC-03) | SPEC FR-11, §8 |

**Acceptance criteria**

- **AC-PRD-02** (US-11) When the carrier analyst uploads a message, then it shows statuses New → In process → Accepted or Failed, and each profile shows Valid/Invalid with error count.
- **AC-PRD-06** `[Derived]` Given a product profile whose linked distributor profile is not active, when its activation date arrives, then it stays Scheduled.
- **AC-PRD-08** (US-12) Given a product scheduled without an active linked distributor profile, when the analyst views it, then LifeAnnx shows the blocking profile and does not hide the reason.

## LA-SHF · Distributor product shelf

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-SHF-01 | Distributor product administrators switch products on or off per environment and correspondent | Existing | `[Core]` | Must | MVP | SPEC FR-12 |
| LA-SHF-02 | Activation can be automatic or manual | Existing | `[Core]` (meaning of "automatic" undefined — G-24) | Must | MVP | SPEC FR-12 |
| LA-SHF-03 | Each activation change records approval date and user | Existing | `[Core]` | Must | MVP | SPEC US-13 |

**Acceptance criteria**

- **AC-SHF-01** (US-13) When the administrator switches a product on in test, then it is not on in production until switched on there; the change shows approval date and user.

## LA-RST · Restrictions

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-RST-01 | Restrictions exist at these levels: availability (by transaction type and state), cross-product, carrier, product | Existing | `[Core]` | Must | MVP | SPEC FR-13, §2 flow 2 |
| LA-RST-02 | Restriction types include owner type, plan, payment, ages, riders, programs and e-signature | Existing | `[Core]` | Must | MVP | SPEC FR-13 |
| LA-RST-03 | Every restriction row is versioned with an effective date | Existing | `[Core]` | Must | MVP | SPEC §8 |
| LA-RST-04 | An effective-rule view shows the restriction with its inherited levels for a product | Existing | `[Core]` | Must | MVP | SPEC US-14, §9 |
| LA-RST-05 | Restriction history is recorded and exportable | Existing | `[Core]` | Must | MVP | SPEC FR-13, US-14, §10 |
| LA-RST-06 | Restrictions apply at product selection and at validation | Existing | `[Core]` | Must | MVP | SPEC §3.3, US-04 |

**Acceptance criteria**

- **AC-RST-04** (US-14) When the compliance administrator adds a product restriction (for example maximum owner age), then the effective rule is shown with inherited levels, and history records the change.
- **AC-RST-06** `[Derived]` Given a restriction effective from a date, when a transaction is validated before that date, then the restriction does not apply. (Which date governs — validation, signature or submission — is not stated; Q-26.)

## LA-QST · Questions and review stops

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-QST-01 | Carrier questions: fields switched on/off and required; custom questions with conditions | Existing | `[Core]` | Should | Phase 2 | SPEC FR-15 |
| LA-QST-02 | Distributors see the difference when a carrier changes a question | Existing | `[Core]` | Should | Phase 2 | SPEC US-15 |
| LA-QST-03 | Distributors approve or decline carrier question changes; with auto-approval on, changes apply automatically and are logged | Existing | `[Core]` | Should | Phase 2 | SPEC FR-15, US-15 |
| LA-QST-04 | Approved questions are synchronised between environments | Existing | `[Core]` | Should | Phase 2 | SPEC FR-15 |
| LA-QST-05 | Distributors create custom suitability questions with display and required conditions and answer options | Existing | `[Core]` | Must | MVP | SPEC FR-16, §8 |
| LA-QST-06 | Answers carry scores and AutoFail or Warning flags | Existing | `[Core]` | Must | MVP | SPEC FR-16 |
| LA-QST-07 | Questions are organised in groups with score thresholds | Existing | `[Core]` | Must | MVP | SPEC FR-16, US-17 |
| LA-QST-08 | Question history is kept | Existing | `[Core]` | Must | MVP | SPEC FR-16 |
| LA-QST-09 | A review stop receives cases routed by suitability score and conditions | Existing | `[Core]` | Must | MVP | SPEC §2 flow 2, §8 review_stop |

**Acceptance criteria**

- **AC-QST-03** (US-15) When a carrier changes a question, then the distributor sees the difference and approves or declines; with auto-approval on, the change applies automatically and is logged.
- **AC-QST-07** (US-17) When an answer has AutoFail, then validation forces review; when a group score passes its threshold, then the case is routed to the review stop.

## LA-MAP · Question mapping

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-MAP-01 | Distributors map carrier questions to distributor named items to avoid duplicate questions | Existing | `[Core]` | Should | Phase 2 | SPEC FR-17 |
| LA-MAP-02 | One named item per carrier question per carrier | Existing | `[Core]` | Should | Phase 2 | SPEC US-16 |
| LA-MAP-03 | Answers are stored under named items so carrier and firm questions share data | Existing | `[Core]` | Should | Phase 2 | SPEC §8 |

**Acceptance criteria**

- **AC-MAP-02** (US-16) Nothing maps until the administrator confirms; one named item per carrier question per carrier.
- **AC-MAP-03** `[Derived]` Given a carrier question mapped to a named item that a firm question also uses, when the rep answers one, then the other shows the same answer and is not asked twice.

## LA-TRN · Transmission and in-force data

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-TRN-01 | Approved (or not review-stopped) applications are transmitted to the carrier through DTCC/NSCC file exchange | Existing | `[Core]` | Must | MVP | SPEC §2, §3.1, §3.3 step 7.1, §6 exit criteria, §9 |
| LA-TRN-02 | Subsequent-premium transactions are transmitted the same way | Existing | `[Core]` | Should | Phase 2 | SPEC §3.1, §9 |
| LA-TRN-03 | Positions and valuations files load the in-force contract store | Existing | `[Core]` | Should | Phase 2 | SPEC §3.1, §8 |
| LA-TRN-04 | Reject files are received and rejected business is visible. How a reject is handled (status, notification, correction path) is not defined: **G-13 must be answered before MVP build** | Existing | `[Core]` (handling undefined — G-13) | — | MVP (DEC-03) | SPEC §3.1 |
| LA-TRN-05 | Transmission and file processing run as asynchronous jobs | New | `[Proposed]` | Must | MVP | SPEC §7, §9 |

**Acceptance criteria**

- **AC-TRN-01** `[Derived]` (SPEC §6 exit criterion) A pilot rep completes a new application from product choice to transmission without leaving LifeAnnx.

## LA-RPT · Reports

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-RPT-01 | Named reports run for a date range and business unit and export to spreadsheet (CSV) | Existing | `[Core]` | Should | Phase 2 | SPEC FR-18, US-18, §9 |
| LA-RPT-02 | Operations reports, including pending and transmitted business | Existing | `[Core]` | Should | Phase 2 | SPEC FR-18, US-18, §6 |
| LA-RPT-03 | Compliance-threshold reports | Existing | `[Core]` | Should | Phase 2 | SPEC FR-18, §6 |
| LA-RPT-04 | Management, carrier and question reports | Existing | `[Core]` | Should | Unassigned | SPEC FR-18 |
| LA-RPT-05 | Custom reports | Existing | `[Core]` | Should | Future | SPEC FR-18, §6 |

**Acceptance criteria**

- **AC-RPT-02** (US-18) When an operations analyst runs a report for a date range and business unit, then results match case data and export to spreadsheet.

Report columns and definitions are not given in the sources (G-26).

## LA-NTF · Notifications

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-NTF-01 | Emails at review stops: arrival, approval and decline | Existing | `[Core]` | Must | MVP | SPEC §2 flow 6, FR-19, US-08 |
| LA-NTF-02 | Alerts for product, question and restriction changes | Existing | `[Core]` | Must | MVP | SPEC §2 flow 6, FR-19 |
| LA-NTF-03 | Alerts for pending reviews | Existing | `[Core]` | Must | MVP | SPEC FR-19 |

**Acceptance criteria**

- **AC-NTF-01** (US-08) When a case is routed to a review stop, then the reviewer receives the arrival email.
- Recipients of approval/decline emails and of change alerts, alert channels and timing are not defined (G-25).

## LA-AUD · Audit

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-AUD-01 | Every configuration change, transaction action, AI output and decision creates an audit record with user and time | New | `[Proposed]` | Must | MVP | SPEC FR-21, US-20 |
| LA-AUD-02 | Auditors export the audit log for a period | New | `[Proposed]` | Must | MVP | SPEC US-20, §9 |
| LA-AUD-03 | The audit log is hash-chained and can be verified; tampering is detectable | New | `[Proposed]` | Must | MVP | SPEC US-20, §8, §9, §10 |
| LA-AUD-04 | Audit records are append-only | New | `[Proposed]` | Must | MVP | SPEC §8 |

**Acceptance criteria**

- **AC-AUD-02** (US-20) When an auditor exports the audit log for a period, then it lists every configuration change, submission, AI output and review decision with user and time, and tampering is detectable.
- **AC-AUD-03** `[Derived]` Given any audit record altered or removed outside LifeAnnx, when the chain is verified, then verification fails and identifies where.

## LA-AI · AI assistance (all `[Proposed]`; none decide)

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-AI-01 | **NIGO explanation:** from validation results, a plain-language fix list with one fix per result citing its rule, the owner of each fix, and a draft note for the client | AI | `[Proposed]` | Must | MVP | SPEC FR-20, US-06, §11 |
| LA-AI-02 | **Suitability documentation review:** for a case at review, a quality rating, documentation gaps and reviewer questions; never a suitable/unsuitable verdict; stored with the case | AI | `[Proposed]` | Must | MVP | SPEC FR-20, US-09, §11 |
| LA-AI-03 | **Profile error explainer and dependency check:** plain-language explanation of each profile validation error and of stalled activations | AI | `[Proposed]` | — | Phase 2 | SPEC FR-20, US-11, §11 |
| LA-AI-04 | **Restriction drafter and conflict check:** draft a restriction from a policy sentence; saved only after the administrator approves | AI | `[Proposed]` | — | Phase 2 | SPEC FR-20, US-14, §11 |
| LA-AI-05 | **Semantic question mapper:** suggest named items for a new carrier question, with confidence; nothing maps until confirmed | AI | `[Proposed]` | — | Phase 2 | SPEC FR-20, US-16, §11 |
| LA-AI-06 | Every AI output is labelled AI-generated and must be accepted, or dismissed with a reason; the action is logged | AI | `[Proposed]` | Must | MVP | SPEC US-06, §6 exit criteria, §11 |
| LA-AI-07 | AI runs as asynchronous jobs; the client polls a job for its result | AI | `[Proposed]` | Must | MVP | SPEC §9 |
| LA-AI-08 | Only the minimum fields are sent to the model, with personal data masked | AI | `[Proposed]` | Must | MVP | SPEC §10, §11 |
| LA-AI-09 | Each answer is checked for schema and that every cited rule exists; failures fall back to rule-based text | AI | `[Proposed]` | Must | MVP | SPEC §11 |
| LA-AI-10 | Workflows run fully with AI switched off | AI | `[Proposed]` | Must | MVP | SPEC §6 exit criteria, §11 |
| LA-AI-11 | Every AI function has a test set and passes it before release | AI | `[Proposed]` | Must | MVP | SPEC §11 |
| LA-AI-12 | Prompts are versioned; each output records the prompt version used | AI | `[Proposed]` | Must | MVP | SPEC §11 sequence ("versioned prompt") |

**Acceptance criteria**

- **AC-AI-01** (US-06) Given validation results, when the rep asks for an explanation, then AI returns one fix per result citing its rule, labelled AI-generated; it never changes the results; the rep accepts or dismisses it with a reason.
- **AC-AI-02** (US-09) When a reviewer requests a review, then AI returns a quality rating, gaps and questions; it contains no suitable/unsuitable verdict; the result is stored with the case.
- **AC-AI-03** (US-11) When a profile has validation errors, then AI can explain each error in plain language (Phase 2 — see note).
- **AC-AI-04** (US-14) AI may draft a restriction from a policy sentence; it is saved only after the administrator approves.
- **AC-AI-05** (US-16) When a carrier question arrives, then AI suggests matching named items with confidence; nothing maps until the administrator confirms.
- **AC-AI-06** (SPEC §6 exit criteria) Every AI output is cited, labelled and requires accept or dismiss; workflows still run with AI switched off.
- **AC-AI-09** `[Derived]` Given an AI answer that cites a rule code not present in the results or configuration, then it is rejected and rule-based text is shown instead.

**Note:** US-11 and US-14 are in the MVP story list (SPEC §6), but their AI parts (profile error explanation,
restriction drafting) are Phase 2 in SPEC §6 and §11. This specification schedules the non-AI parts in MVP and the AI
parts in Phase 2 (Q-27).

## LA-ADM · Platform

| ID | Requirement | Origin | Evidence | Priority | Release | Source |
|---|---|---|---|---|---|---|
| LA-ADM-01 | The platform operator runs environments, message processing, transmission and reports | Existing | `[Core]` (operator tooling undefined) | — | MVP | SPEC §2 |
| LA-ADM-02 | Every write request accepts an idempotency key | New | `[Proposed]` | — | MVP | SPEC §9 |
| LA-ADM-03 | Configuration changes move between environments as versioned change sets promoted by approval | New | `[Proposed]` | — | Unassigned | SPEC §7 |

## ADD-sourced proposals — out of scope (DEC-01)

These come only from ADD. DEC-01 (2026-10-27) adopted SPEC's product scope, so they are **out of scope** and must
not be built. They are recorded for reference; any of them needs a change request to come back into scope. Their ADD functional IDs (NIGO-01…ADM-05, AI-01…AI-11) live in the PRD, which was not provided (G-02).

| ID | Proposal | Source |
|---|---|---|
| LA-ADD-01 | Create or upsert cases from intake data received from an external e-app/order-entry platform, keyed by partner reference | ADD §7, integration pattern |
| LA-ADD-02 | Readiness check with readiness score (p95 < 3 s for up to 150 rules) and fix tasks from findings | ADD §7, ARC-01 |
| LA-ADD-03 | Merged case timeline with sources; requirements with service levels from carrier status and transfer files | ADD §3, §6, §7 |
| LA-ADD-04 | Best-interest record: completeness checks, AI review, reviewer decision with optional override reason, PDF evidence pack | ADD §3, §7 |
| LA-ADD-05 | AI status summary and client update draft | ADD §8 |
| LA-ADD-06 | Read-only case copilot answering questions with cited records | ADD §1, §8 |
| LA-ADD-07 | Knowledge base of rule text and firm supervisory policy for retrieval | ADD §5, §8 |
| LA-ADD-08 | AI output "edit" action in addition to accept and dismiss | ADD §7 (`POST /ai-outputs/{id}/actions`: accept, edit or dismiss) |
| LA-ADD-09 | Producer licensing and appointment data feed for a "can-sell" rule | ADD §3, §15 |
| LA-ADD-10 | Dead-letter queue for invalid or unmapped inbound records | ADD §7 |
