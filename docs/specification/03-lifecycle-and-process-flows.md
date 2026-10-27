# 03 · Annuity lifecycle and process flows

## 1. U.S. annuity lifecycle coverage

The table maps the standard U.S. annuity business lifecycle to what the sources support. **Supported** means the
sources define the behaviour; **Partial** means some of the stage is defined; **Not supported** means the stage is a
non-goal or absent. Nothing here assumes legacy behaviour that the sources do not describe.

| ID | Lifecycle stage | Coverage | What LifeAnnx does (source) | What is not covered | Release |
|---|---|---|---|---|---|
| LC-01 | Product discovery and illustration | **Not supported** (illustration) · **Partial** (product selection) | Rep selects state, carrier and product; only sellable products are listed (SPEC US-04, §3.3 step 4.1) | Illustrations are a non-goal (SPEC §4). Product comparison, discovery or recommendation tools are not described (G-10) | MVP (selection only) |
| LC-02 | Advisor and distributor onboarding | **Partial** | Distributor partner configures users, roles, business-unit hierarchy, product shelf, restrictions and questions (SPEC §2, FR-02, FR-12–FR-17); producer and splits captured on the application (FR-04); split data can arrive with SSO (SPEC §3.1) | Producer licensing, appointment and annuity-training checks are not in SPEC (ADD §15 asks which licensing source feeds a "can-sell" rule). Advisor contracting/onboarding workflow is not described (G-11) | MVP (organization set-up) |
| LC-03 | Client information and suitability data collection | **Supported** | Parties, payments, allocations, options, carrier questions and distributor suitability questions with scores and flags (SPEC §3.3 steps 4.2–4.3, FR-04, FR-16) | Suitability question content is configured by each distributor, not defined by the sources | MVP |
| LC-04 | Application preparation and submission | **Supported** | Wizard, validation, documents, submission with confirmation number (SPEC FR-04–FR-06, FR-08) | Signature step and e-signature provider `[TBD]` (SPEC §12) | MVP |
| LC-05 | Carrier requirements and document collection | **Partial** | Generated application, suitability and disclosure PDFs; attachments with completion status (SPEC FR-08) | Post-submission carrier requirements (outstanding requirements, NIGO returns from the carrier) are not described in SPEC; ADD's requirement tracking from status files is out of scope (DEC-01) (G-12) | MVP (documents) |
| LC-06 | Compliance checks and suitability review | **Supported** | Firm restrictions and suitability scoring on validation; routing to review stop; reviewer approves, declines or closes; AI documentation review (SPEC FR-05, FR-07, FR-16, FR-20) | State-specific best-interest standards are not modelled; distributor configures its own questions | MVP |
| LC-07 | Carrier processing, underwriting and outstanding requirements | **Partial** | Transmission to carrier via DTCC/NSCC; inbound rejects (SPEC §3.1, §9) | Underwriting is a non-goal (SPEC §4). Carrier processing statuses after transmission and reject handling are not defined (G-13, Q-02) | MVP (transmission) |
| LC-08 | Application status tracking and case management | **Partial** | Status of Business case list by hierarchy and role (SPEC FR-03); transaction state model (SPEC §3.5) | Status names after submission are a working model `[TBD]` (SPEC §3.5, §12). ADD's case timeline and service levels are out of scope (DEC-01) | MVP |
| LC-09 | Policy issuance, delivery and post-issue servicing | **Not supported** (issuance, delivery) · **Partial** (in-force data) | In-force contracts and positions loaded from positions and valuations files (SPEC §8); subsequent premium from in-force list (FR-09) | Issuance confirmation, policy delivery and delivery receipts are not described (G-14) | Phase 2 (in-force data) |
| LC-10 | Amendments, transactions and ongoing administration | **Not supported** (defined) | Maintenance transactions are named but `[TBD]` (SPEC FR-10, §12); policy administration is a non-goal (SPEC §4) | Which maintenance transactions are required is an open question (Q-01) | Future |

## 2. End-to-end overview

```mermaid
flowchart LR
  subgraph Setup
    PF02[PF-02 Carrier product onboarding] --> PF03[PF-03 Product activation]
    PF03 --> PF04[PF-04 Restrictions]
    PF05[PF-05 Carrier question approval]:::p2 --> PF07[PF-07 Question mapping]:::p2
    PF06[PF-06 Suitability questions and review stop]
  end
  subgraph Sell
    PF08[PF-08 New application capture] --> PF09[PF-09 Validate]
    PF09 -- errors --> PF08
    PF09 -- pass --> PF10[PF-10 Submit]
    PF10 -- review stop --> PF11[PF-11 Review]
    PF11 -- declined --> PF08
    PF10 -- signature step --> PF12[PF-12 Signature - TBD]:::tbd
    PF10 -- no stop --> PF13[PF-13 Transmit and track]
    PF11 -- approved --> PF13
    PF14[PF-14 Subsequent premium]:::p2 --> PF09
  end
  PF01[PF-01 Sign-in] --> Setup & Sell
  Sell --> PF16[PF-16 Reports and notifications]
  Setup & Sell --> PF17[PF-17 Audit]
  classDef p2 stroke-dasharray: 4 3
  classDef tbd stroke-dasharray: 1 3
```

*Plain English:* carriers load products and distributors configure what can be sold before any sale. Each sale is
captured, validated (failures go back to the rep), submitted, optionally reviewed (declines go back to the rep) and
transmitted. Dashed boxes are Phase 2 or not yet defined. (SPEC §3.2, p.3; §3.3, p.4–5.)

## 3. Process flows

Each flow lists its **entry condition** (what must be true to start), **exit conditions** (how it ends), steps, and
the rules (06) and requirements (05) it relies on. Steps that the sources do not define are marked `[Gap]` and must
not be implemented by assumption.

### PF-01 Sign-in and session

| Item | Detail |
|---|---|
| Actors | Any user; distributor identity system |
| Entry | User opens LifeAnnx (directly, or from the firm's portal with an SSO / pass-through token) |
| Steps | 1. If a valid SSO or pass-through token is present, establish the session and land on the case list or the requested new application without a login screen (US-01). 2. Otherwise show manual login: partner code, user ID, password (FR-01). 3. Password reset by emailed link (BR-ACC-03). 4. Apply the firm's idle timeout; save wizard progress (BR-ACC-05). |
| Exit — success | Authenticated session scoped to the user's partner, business units and role actions |
| Exit — failure | Invalid token: access refused and logged (US-01). Invalid credentials: refused `[Derived]`; lock-out rules `[Gap]` (G-15) |
| Rules / reqs | BR-ACC-01…06 · LA-ACC-01…10 |
| Source | SPEC §2 flow 7, FR-01, US-01, §10 · Release MVP |

### PF-02 Carrier product onboarding

```mermaid
flowchart LR
  U[2.1 Upload message file] --> P[2.2 Parse into product and distributor profiles]
  P --> V[2.3 Validate schema and business rules]
  V -- invalid --> X["Profile Invalid: errors listed, carrier fixes and re-uploads"]
  V -- valid --> D[2.4 Deploy and bind to distributor profiles]
  D --> A[2.5 Activate now or on schedule]
  A -- needs active linked profile --> W["Wait and show blocking distributor profile"]
  A --> PR[2.6 Promote to next environment]
```

| Item | Detail |
|---|---|
| Actors | Carrier product and implementation analyst; platform operator (message processing) |
| Entry | Carrier has a profile message file (ACORD-format product and distributor profiles, version to be confirmed — Q-03) and upload rights in the target environment |
| Steps | 1. Upload message (status New). 2. Processing parses it into product and distributor profiles (status In process). 3. Validate schema and business rules; each profile shows Valid/Invalid with an error count; message ends Accepted or Failed (US-11). 4. Deploy valid profiles and bind product profiles to distributor profiles. 5. Activate now, or set an activation date (Scheduled). 6. Promote to the next environment (test → pre-production → production). |
| Exit — success | Product profile Active in the environment (requires an active linked distributor profile, BR-PRD-02) |
| Exit — alternate | Message Failed or profile Invalid → carrier corrects and re-uploads. Scheduled activation waits indefinitely while no linked distributor profile is active; LifeAnnx shows the blocking profile (US-12). Profile unlinked or retired → Inactive |
| Rules / reqs | BR-PRD-01…05 · LA-PRD-01…09 · AI: LA-AI-03 (Phase 2) |
| Source | SPEC §2 flow 1, §3.4 p.5–6, §3.5 p.7, FR-11, US-11, US-12 · Release MVP (promotion added by DEC-03) |

### PF-03 Distributor product activation (shelf)

| Item | Detail |
|---|---|
| Actors | Distributor product administrator |
| Entry | Product profile is deployed for the distributor in the environment |
| Steps | 1. View products available to the distributor. 2. Switch a product on or off for an environment and correspondent — manually, or automatically per configuration (FR-12). 3. Record approval date and user (US-13). |
| Exit — success | Product sellable in that environment and correspondent only (BR-SHF-01) |
| Exit — alternate | Product switched off → no longer offered in product selection (BR-TXN-01). Effect on in-progress transactions `[Gap]` (G-16) |
| Rules / reqs | BR-SHF-01…03 · LA-SHF-01…03 |
| Source | SPEC §2 flow 2, FR-12, US-13, §9 Shelf · Release MVP |

### PF-04 Restriction configuration

| Item | Detail |
|---|---|
| Actors | Compliance administrator / distributor administrator; AI restriction drafter (Phase 2) |
| Entry | Administrator holds restriction-management rights |
| Steps | 1. Choose level: availability (by transaction type and state), cross-product, carrier or product (FR-13). 2. Enter restriction type and values (for example owner type, plan, payment, ages, riders, programs, e-signature) with an effective date (SPEC §8 RESTRICTION). 3. Save; history records the change (US-14). 4. View the effective rule with inherited levels (US-14, `GET /restrictions/effective`). 5. Phase 2: AI may draft a restriction from a policy sentence; saved only after the administrator approves (US-14, §11). |
| Exit — success | Restriction effective from its date; applied at product selection and validation |
| Exit — alternate | Draft discarded; AI draft dismissed with reason |
| Rules / reqs | BR-RST-01…05 · LA-RST-01…05 · LA-AI-04 |
| Source | SPEC §2 flow 2, FR-13, US-14, §8, §9, §11 · Release MVP (AI drafting Phase 2) |

### PF-05 Carrier question change approval (Phase 2)

| Item | Detail |
|---|---|
| Actors | Carrier analyst (changes questions); distributor administrator (approves) |
| Entry | Carrier changes a carrier question (fields on/off, required, custom question with conditions) (FR-15) |
| Steps | 1. Distributor sees the difference. 2. Approves or declines. 3. With auto-approval on, the change applies automatically and is logged (US-15). 4. Environment sync of approved questions (FR-15). |
| Exit — success | Approved change visible to reps |
| Exit — alternate | Declined change: effect on carrier requirements `[Gap]` (G-17) |
| Rules / reqs | BR-QST-01…03 · LA-QST-01…04 |
| Source | SPEC §2 flow 2, FR-15, US-15 · Release Phase 2 |

### PF-06 Distributor suitability questions and review stop

| Item | Detail |
|---|---|
| Actors | Compliance administrator |
| Entry | Distributor requires firm suitability questions |
| Steps | 1. Create questions with display and required conditions, answer options and scores (FR-16, SPEC §8). 2. Flag answers AutoFail or Warning. 3. Group questions; set group score thresholds. 4. Configure the review stop that receives routed cases (SPEC §2 flow 2; one stop in MVP). 5. History is kept. |
| Exit — success | Questions shown in the wizard; scoring and stop conditions applied at validation |
| Rules / reqs | BR-SUI-01…05 · LA-QST-05…08 |
| Source | SPEC §2 flow 2, FR-16, US-17, §8 · Release MVP |

### PF-07 Question mapping to named items (Phase 2)

| Item | Detail |
|---|---|
| Actors | Distributor administrator; AI semantic mapper |
| Entry | A new carrier question arrives |
| Steps | 1. AI suggests matching named items with confidence (US-16). 2. Administrator confirms or rejects each suggestion; nothing maps until confirmed. 3. One named item per carrier question per carrier (BR-MAP-01). 4. Answers are then stored under the named item so carrier and firm questions share data (SPEC §8). |
| Exit — success | Mapping saved; duplicate questions avoided for the rep (FR-17) |
| Rules / reqs | BR-MAP-01…03 · LA-MAP-01…03 · LA-AI-05 |
| Source | SPEC §2 flow 2, FR-17, US-16, §8, §11 · Release Phase 2 |

### PF-08 New application capture

```mermaid
flowchart LR
  S[4.1 Select state, carrier, product] --> E[4.2 Enter parties, payments, allocations, options]
  E --> Q[4.3 Answer carrier and firm questions]
  Q --> V[PF-09 Validate]
```

| Item | Detail |
|---|---|
| Actors | Sales rep (sales assistant: rights not defined, G-18) |
| Entry | Rep is signed in with create-transaction rights; at least one product is active and allowed for the state and transaction type |
| Steps | 1. Choose state, carrier and transaction type; pick from the products allowed by carrier profile and firm restrictions (US-04). 2. Complete wizard sections: plan, features, parties, payments (including 1035 exchange and replacement), allocations and programs, payout, authorizations, client questions, producer and splits (FR-04). 3. Answer carrier and firm questions (displayed and required according to their conditions). 4. Progress is saved up to the last screen (SPEC §10). Transaction status: Pending. |
| Exit — success | Rep runs Validate (PF-09) |
| Exit — alternate | Rep leaves: Pending transaction kept. Rep deletes the Pending transaction → Deleted (SPEC §3.5) |
| Field-level content | The fields inside each wizard section come from the carrier's product profile and forms; the sources do not list them (G-19) |
| Rules / reqs | BR-TXN-01…06 · LA-TXN-01…08 |
| Source | SPEC §2 flow 3, §3.3 p.4, FR-04, US-04 · Release MVP |

### PF-09 Validate

```mermaid
flowchart LR
  T[Pending transaction] --> R1[5.1 Carrier product rules]
  R1 --> R2[5.2 Firm restrictions]
  R2 --> R3[5.3 Suitability score and stop conditions]
  R3 -- errors --> BACK[Back to rep with errors and warnings]
  R3 -- pass --> DOCS[5.4 Generate forms and documents]
  DOCS --> READY["Ready to submit, review stop requirement known"]
```

| Item | Detail |
|---|---|
| Actors | Sales rep; rules engine; AI NIGO explanation (on request) |
| Entry | Transaction in Pending status |
| Steps | 1. Apply carrier product rules loaded from profiles. 2. Apply firm restrictions. 3. Score suitability answers; check stop conditions (AutoFail, group thresholds). 4. Return errors and warnings, each naming its field with a link and its source (carrier rule, firm restriction or suitability), plus the suitability score and whether a review stop is required (SPEC §9). 5. If no errors: generate forms and documents. 6. Log the validation result (SPEC §11). 7. Optional: rep asks for an AI NIGO explanation (LA-AI-01). |
| Exit — pass | No errors (warnings allowed) → Submit enabled |
| Exit — fail | One or more errors → rep edits and re-validates; Submit blocked (US-05) |
| Rules / reqs | BR-VAL-01…07, BR-SUI-01…05 · LA-VAL-01…08 · LA-AI-01 |
| Source | SPEC §2 flow 4, §3.3 p.4–5, FR-05, US-05, US-17, §9 · Release MVP |

### PF-10 Submit

| Item | Detail |
|---|---|
| Actors | Sales rep |
| Entry | Latest validation passed with no open errors |
| Steps | 1. Rep submits. 2. LifeAnnx assigns a unique confirmation number. 3. Editing locks. 4. Case moves to review, signature or transmission according to the firm's workflow; the response names the next step (SPEC §9). 5. Notifications per PF-16. |
| Exit — review | Review stop required → Under review (PF-11) |
| Exit — signature | Firm workflow requires signature → signature step `[TBD]` (PF-12) |
| Exit — transmit | No review stop → transmission (PF-13) |
| Rules / reqs | BR-SUB-01…05 · LA-SUB-01…04, LA-ADM-02 |
| Source | SPEC §2 flow 4, FR-06, US-07, §3.3 step 7.1, §9 · Release MVP |

### PF-11 Review

| Item | Detail |
|---|---|
| Actors | Reviewer; AI suitability documentation review (on request) |
| Entry | Submitted case routed to a review stop because the suitability score passed the threshold or a stop condition applies (US-08, US-17) |
| Steps | 1. Case appears in the reviewer's queue; arrival email sent (US-08). 2. Reviewer opens the case read-only. 3. Optional: request AI documentation review — quality rating, gaps and questions, no suitable/unsuitable verdict; stored with the case (US-09). 4. Reviewer approves, declines or closes, with comments up to 8,000 characters (FR-07). 5. Decision logged with time and reviewer (US-10). |
| Exit — approved | Case proceeds (to transmission, PF-13) |
| Exit — declined | Case returns to the rep, editable, with the reviewer's comment (US-10); rep edits, re-validates and re-submits |
| Exit — closed | Case closed; no further processing. Meaning of "close" versus "decline" for the business is not defined (Q-21) |
| Rules / reqs | BR-REV-01…06 · LA-REV-01…07 · LA-AI-02 |
| Source | SPEC §2 flow 5, §3.3 steps 6.1–6.2, FR-07, US-08–US-10 · Release MVP (one stop) |

### PF-12 Signature `[TBD]`

SPEC FR-06 and US-07 say a submitted case may move to **signature**; SPEC §12 asks which e-signature provider, if
any, is in scope. No signature behaviour is defined. **Do not implement** until Q-05 is answered.

### PF-13 Transmit and track

| Item | Detail |
|---|---|
| Actors | Platform (transmission worker); platform operator; DTCC/NSCC |
| Entry | Case approved at review, or submitted with no review stop (and no signature step) |
| Steps | 1. Build the outbound application file (or subsequent-premium file in Phase 2). 2. Send through DTCC/NSCC file exchange (directly or through a partner connection — Q-06). 3. Update status to Transmitted. 4. Receive inbound rejects and positions/valuations files. |
| Exit — success | Transmitted |
| Exit — reject | Reject received: handling (status, notification, rep correction) `[Gap]` (G-13) |
| File formats | Not specified; to be confirmed with partners (SPEC §9: "none are assumed here") |
| Rules / reqs | BR-TRN-01…03 · LA-TRN-01…05 · INT-02…INT-04 |
| Source | SPEC §2, §3.1, §3.2 P7, §9 · Release MVP (applications) |

### PF-14 Subsequent premium (Phase 2)

| Item | Detail |
|---|---|
| Actors | Sales rep |
| Entry | Contract is in the rep's book in the in-force contract store (loaded from positions and valuations files) |
| Steps | 1. Rep starts an additional premium from the in-force contract list. 2. Contract, owner and producer data are prefilled (US-19). 3. Rep completes the premium details. 4. Validate (PF-09), submit (PF-10), review if required (PF-11), transmit as a subsequent-premium file (PF-13). |
| Exit | As PF-10/PF-13 |
| Rules / reqs | LA-TXN-07 · INT-02, INT-03 |
| Source | SPEC §2 flow 3, FR-09, US-19, §8 · Release Phase 2 |

### PF-15 Maintenance transactions `[TBD]`

Named in SPEC (FR-10, §2 flow 3) as "To be defined"; SPEC §12 asks which maintenance transactions are required.
**No behaviour is defined. Do not implement.** (Q-01.)

### PF-16 Reports and notifications

| Item | Detail |
|---|---|
| Actors | Operations analyst, managers, compliance, carrier users; reviewers and reps (notifications) |
| Triggers | Review-stop arrival, approval and decline (emails); product, question and restriction changes and pending reviews (alerts) |
| Steps (reports) | Run a named report for a date range and business unit; results match case data; export to spreadsheet/CSV (US-18, SPEC §9) |
| Exit | Report delivered or exported; notification sent |
| Rules / reqs | BR-NTF-01…02 · LA-RPT-01…04 · LA-NTF-01…03 |
| Source | SPEC §2 flow 6, FR-18, FR-19, US-08, US-18 · Release MVP (emails, alerts), Phase 2 (operations and compliance reports) |

### PF-17 Audit export and verification

| Item | Detail |
|---|---|
| Actors | Auditor; administrator |
| Entry | User has audit rights |
| Steps | 1. Export the audit log for a period: every configuration change, submission, AI output and review decision with user and time (US-20). 2. Verify the hash chain; tampering is detectable. |
| Exit | Export file; verification result |
| Rules / reqs | BR-AUD-01…03 · LA-AUD-01…04 |
| Source | SPEC FR-21, US-20, §8, §9, §10 · Release MVP |

### PF-18 AI assistance (generic flow for every AI function)

```mermaid
sequenceDiagram
  participant U as User
  participant API as LifeAnnx
  participant R as Rules engine
  participant W as AI worker
  participant G as Model gateway
  participant A as Audit log
  U->>API: Deterministic step (validate, review, configure)
  API->>R: Rules decide
  R-->>API: Results
  API->>A: Log result
  API-->>U: Results shown immediately
  U->>API: Ask for AI assistance
  API->>W: Asynchronous job
  W->>W: Minimum fields, mask personal data, versioned prompt
  W->>G: Request
  G-->>W: Structured answer
  W->>W: Check schema and that every cited rule exists
  W->>A: Log AI output or rule-based fallback
  W-->>U: Labeled draft
  U->>API: Accept, or dismiss with reason
  API->>A: Log user action
```

*Plain English:* the rules always answer first and the user sees that answer straight away. Only if asked does the AI
explain or draft, in the background, with personal data removed. The answer is checked before display, replaced by
rule text if it fails, and the user's accept or dismiss is recorded. (SPEC §11, p.18.)
