# 06 · Business rules, validations and exceptions

All business rules are **deterministic** and evaluated by the rules engine or the workflow; none is evaluated by AI
(BR-AI-01). Each rule cites its source. Where a source names a rule without defining it fully, the missing part is
recorded as a gap instead of being filled in.

## 1. Where rules come from

| Rule family | Owner | Where it lives | Source |
|---|---|---|---|
| Carrier product rules | Carrier | Product profiles loaded from profile messages | SPEC §3.3 step 5.1, §7 ("carrier rules loaded from profiles") |
| Firm restrictions | Distributor | Restriction configuration (levels, types, values, effective dates) | SPEC FR-13, §7 ("firm rules from configuration"), §8 |
| Suitability rules | Distributor | Distributor questions, answer scores, AutoFail/Warning flags, group thresholds, review stops | SPEC FR-16, US-17 |
| Workflow rules | Distributor / platform | Submission, routing, review, transmission | SPEC FR-06, FR-07, §3.5 |

The **content** of carrier product rules and firm restrictions is data supplied by carriers and distributors; the
sources do not, and should not, define a fixed list. The example codes in SPEC §9 (`PROD-AGE-MAX`,
`FIRM-L-SHARE-80`, `SUIT-Q12-WARN`) illustrate the result format only.

Rules are versioned data, give the same answer every time, and can be tested before activation (SPEC §7).

## 2. Business rules

### Access

| ID | Rule | Source |
|---|---|---|
| BR-ACC-01 | A valid SSO or pass-through token opens LifeAnnx without a login screen, on the case list or the requested new application | SPEC US-01 |
| BR-ACC-02 | An invalid token is refused and the attempt is logged | SPEC US-01 |
| BR-ACC-03 | Password reset links are valid for 24 hours and usable once | SPEC §10 |
| BR-ACC-04 | Passwords: minimum 8 characters with a number, a special character, a letter and an uppercase letter; the last 6 passwords cannot be reused; expiry is client-defined | SPEC §10 |
| BR-ACC-05 | Idle timeout is configurable per firm (baseline 20 minutes for distributor users, 60 minutes on carrier test sites); wizard entries up to the last screen are saved | SPEC FR-01, §10 |
| BR-ACC-06 | A user whose role lacks an action sees no control for it and the API rejects the action with 403 | SPEC US-02 |

### Carrier product onboarding

| ID | Rule | Source |
|---|---|---|
| BR-PRD-01 | A profile message moves New → In process → Accepted or Failed | SPEC US-11 |
| BR-PRD-02 | A product profile becomes Active only when a linked distributor profile is Active; a scheduled activation waits, indefinitely if necessary, until then | SPEC §3.4, §3.5 |
| BR-PRD-03 | Only Valid profiles are deployed; Invalid profiles show their errors and error count | SPEC §3.4, US-11 |
| BR-PRD-04 | Profiles follow the profile state model in [07 §2.2](07-data-and-state-models.md) | SPEC §3.5 |
| BR-PRD-05 | A profile that is unlinked or retired becomes Inactive | SPEC §3.5 |

### Product shelf and product selection

| ID | Rule | Source |
|---|---|---|
| BR-SHF-01 | Product activation is per environment and per correspondent; switching a product on in test does not switch it on in production | SPEC FR-12, US-13 |
| BR-SHF-02 | Every activation change records the approval date and user | SPEC US-13 |
| BR-SHF-03 | Activation can be automatic or manual (conditions for automatic activation undefined — G-24) | SPEC FR-12 |
| BR-TXN-01 | A product is offered to a rep only if it is (a) active for the environment and correspondent, (b) allowed by the carrier profile for the chosen state and transaction type, and (c) allowed by the firm's restrictions | SPEC US-04, FR-12, FR-13, §3.3 |

### Restrictions

| ID | Rule | Source |
|---|---|---|
| BR-RST-01 | Restriction levels: availability (by transaction type and state), cross-product, carrier, product | SPEC FR-13 |
| BR-RST-02 | Restriction types include owner type, plan, payment, ages, riders, programs, e-signature | SPEC FR-13 |
| BR-RST-03 | Every restriction is versioned with an effective date | SPEC §8 |
| BR-RST-04 | The effective restriction for a product combines the levels it inherits; the effective rule is shown with those levels. **How levels combine or which wins on conflict is not defined** (G-27) | SPEC US-14 |
| BR-RST-05 | Every restriction change is recorded in history | SPEC FR-13, US-14, §10 |
| BR-RST-06 | An AI-drafted restriction is saved only after the administrator approves it | SPEC US-14 |

### Questions, suitability and mapping

| ID | Rule | Source |
|---|---|---|
| BR-QST-01 | A carrier question change reaches reps only after distributor approval, unless auto-approval is on | SPEC FR-15, US-15 |
| BR-QST-02 | Auto-approved changes are logged | SPEC US-15 |
| BR-QST-03 | A question is shown when its display condition holds and is required when its required condition holds | SPEC §8 (display_condition, required_condition), FR-15, FR-16 |
| BR-SUI-01 | Each answer option can carry a score | SPEC FR-16 |
| BR-SUI-02 | An answer flagged **AutoFail** forces the case to review | SPEC US-17 |
| BR-SUI-03 | When a question group's score passes its threshold, the case is routed to the review stop. **Whether "passes" means above or at-or-above is not stated** (US-08 says "above the threshold") — Q-28 | SPEC US-08, US-17 |
| BR-SUI-04 | An answer flagged **Warning** produces a warning for reviewer attention and does not block submission `[Derived]` | SPEC FR-16, §9 example, US-05 |
| BR-SUI-05 | Validation returns a suitability score. **How answer scores aggregate (sum, per group, maximum) and how the case-level score relates to group thresholds is not defined** (G-28) | SPEC §9, US-08 |
| BR-MAP-01 | One named item per carrier question per carrier | SPEC US-16 |
| BR-MAP-02 | No mapping takes effect until an administrator confirms it | SPEC US-16 |
| BR-MAP-03 | Answers are stored under named items so carrier and firm questions mapped to the same named item share the answer | SPEC §8 |

### Transactions, validation and submission

| ID | Rule | Source |
|---|---|---|
| BR-TXN-02 | A new transaction starts Pending and is editable while Pending | SPEC §3.5 |
| BR-TXN-03 | After submission a transaction is locked unless it is declined at review | SPEC FR-06 |
| BR-TXN-04 | Only a Pending transaction can be deleted `[Derived from state model]` | SPEC §3.5 |
| BR-TXN-05 | Wizard progress is saved up to the last screen | SPEC §10 |
| BR-TXN-06 | A subsequent premium can be started only on a contract in the rep's book | SPEC US-19 |
| BR-VAL-01 | Validation applies carrier product rules, then firm restrictions, then suitability scoring and stop conditions | SPEC §3.3 steps 5.1–5.3 |
| BR-VAL-02 | Every validation result has code, source (`carrier_profile`, `firm_restriction`, `suitability`), field and message; the field is linked in the UI | SPEC US-05, §9 |
| BR-VAL-03 | Errors block submission; warnings do not | SPEC US-05 |
| BR-VAL-04 | Carrier rules are read from product profiles; firm rules from configuration | SPEC §7 |
| BR-VAL-05 | Same data and same rule versions give the same result | SPEC §7 |
| BR-VAL-06 | Forms and documents are generated only when validation passes | SPEC §3.3 step 5.4 |
| BR-VAL-07 | Each validation result is logged | SPEC §11 |
| BR-SUB-01 | Submission requires a passing validation with no open errors | SPEC FR-06, US-07 |
| BR-SUB-02 | Submission assigns a unique confirmation number | SPEC FR-06 |
| BR-SUB-03 | Submission locks editing | SPEC FR-06 |
| BR-SUB-04 | After submission the case goes to review if a review stop is required; otherwise to signature (if the firm's workflow has one — `[TBD]`) or to transmission | SPEC FR-06, US-07, §3.5 |
| BR-SUB-05 | Every write request accepts an idempotency key so a repeated request does not repeat its effect | SPEC §9 |

### Review and transmission

| ID | Rule | Source |
|---|---|---|
| BR-REV-01 | Reviewers see the case read-only | SPEC FR-07 |
| BR-REV-02 | Review outcomes are approve, decline or close | SPEC FR-07 |
| BR-REV-03 | Review comments are limited to 8,000 characters | SPEC FR-07 |
| BR-REV-04 | Decline returns the case to Pending, editable by the rep, with the reviewer's comment | SPEC US-10, §2 flow 5, §3.5 |
| BR-REV-05 | Approve moves the case on to transmission | SPEC US-10, §3.5 |
| BR-REV-06 | Every decision is logged with time and reviewer | SPEC US-10 |
| BR-TRN-01 | Transmission happens after approval, or directly after submission when no review stop applies | SPEC §3.3, §3.5 |
| BR-TRN-02 | Integrations are file-based in the MVP; exact file specifications are to be confirmed with partners and none are assumed | SPEC §7, §9 |
| BR-TRN-03 | In-force contracts and positions are loaded from positions and valuations files | SPEC §8 |

### Notifications and audit

| ID | Rule | Source |
|---|---|---|
| BR-NTF-01 | When a case arrives at a review stop, the reviewer receives an arrival email | SPEC US-08 |
| BR-NTF-02 | Approval and decline emails are sent; alerts are raised for product, question and restriction changes and pending reviews | SPEC §2 flow 6, FR-19 |
| BR-AUD-01 | Every configuration change, transaction action, AI output and decision is written to the audit log with user and time | SPEC FR-21, US-20 |
| BR-AUD-02 | The audit log is append-only and hash-chained | SPEC §8, §10 |
| BR-AUD-03 | The audit log can be exported for a period and verified | SPEC US-20, §9 |

### AI guardrails

| ID | Rule | Source |
|---|---|---|
| BR-AI-01 | AI never decides validation, suitability, review outcome, activation or access | SPEC §11 |
| BR-AI-02 | AI outputs cite rule codes or fields | SPEC §11 |
| BR-AI-03 | AI outputs are labelled AI-generated | SPEC US-06, §6 exit criteria |
| BR-AI-04 | Every AI output must be accepted, or dismissed with a reason | SPEC US-06, §6 exit criteria |
| BR-AI-05 | AI never changes rule or validation results | SPEC US-06 |
| BR-AI-06 | Every workflow runs fully with AI switched off | SPEC §6 exit criteria, §11 |
| BR-AI-07 | Only the minimum, masked data goes to the model, under zero-retention provider terms, with prompt-injection defences | SPEC §10, §11 |
| BR-AI-08 | AI answers are validated (schema, cited rules exist) before display; failures fall back to rule-based text; every AI function passes its test set before release | SPEC §11 |
| BR-AI-09 | The suitability documentation review never states that a case is suitable or unsuitable | SPEC US-09 |

## 3. Validation behaviour

**Result structure** (SPEC §9 example, p.16):

| Element | Meaning |
|---|---|
| `passed` | True when there are no errors |
| `errors[]` | Blocking results: `code`, `source`, `field`, `message` |
| `warnings[]` | Non-blocking results, same fields |
| `suitability_score` | Score from suitability answers (aggregation G-28) |
| `review_stop_required` | Whether submission will route the case to a review stop |

**Validation result sources:** `carrier_profile`, `firm_restriction`, `suitability` (SPEC §9).

**Form-level validations** inside the wizard (data types, formats, required fields) come from carrier profiles, forms
and question conditions; the sources list none individually (G-19).

## 4. Exception scenarios

| ID | Scenario | Expected behaviour | Source / status |
|---|---|---|---|
| EX-01 | Validation returns errors | Submit blocked; each error links to its field; rep fixes and re-validates; optional AI NIGO explanation | SPEC US-05, US-06 |
| EX-02 | Only warnings | Submit allowed; warnings visible to reviewer `[Derived]` | SPEC US-05 |
| EX-03 | AutoFail answer | Case forced to review | SPEC US-17 |
| EX-04 | Reviewer declines | Case returns Pending with comment; rep edits, re-validates, re-submits | SPEC US-10, §3.5 |
| EX-05 | Reviewer closes | Case Closed; business meaning and any notification undefined | SPEC FR-07 · Q-21 |
| EX-06 | Profile message fails | Message Failed; profile errors listed with counts; carrier fixes and re-uploads | SPEC US-11 |
| EX-07 | Scheduled product not active | Blocking distributor profile shown | SPEC US-12 |
| EX-08 | Invalid SSO / pass-through token | Access refused and logged | SPEC US-01 |
| EX-09 | Idle timeout during wizard | Session ends; entries up to the last screen saved | SPEC §10 |
| EX-10 | AI unavailable, switched off, or answer fails validation | Rule-based text shown; workflow continues | SPEC §11 |
| EX-11 | Role lacks an action | Control hidden; API returns 403 | SPEC US-02 |
| EX-12 | Repeated write request (same idempotency key) | Effect applied once | SPEC §9 |
| EX-13 | Reject file received from DTCC/NSCC | **Not defined** — status, notification and correction path | `[Gap]` G-13 |
| EX-14 | Product switched off, restriction changed or question changed while a transaction is Pending or under review | **Not defined** — whether the transaction is re-validated, blocked or grandfathered | `[Gap]` G-16 |
| EX-15 | Carrier question change declined by distributor | **Not defined** — what reps see and whether carrier requirements are still met | `[Gap]` G-17 |
| EX-16 | Transaction edited after a passing validation | **Not defined** — whether re-validation is required before submit | `[Gap]` Q-23 |
| EX-17 | Repeated failed manual sign-ins | **Not defined** — lock-out policy | `[Gap]` G-15 |
| EX-18 | Transmission fails (file not delivered) | **Not defined** — retry, alert and status | `[Gap]` G-13 |
| EX-19 | Attachments incomplete at submission | **Not defined** — whether submission is blocked | `[Gap]` Q-25 |
