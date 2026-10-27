# 07 · Data and state models

Business-level data model from SPEC §8 (p.13–15). Attributes listed are the ones the source shows; others are left
for design. Relationships and state models were first reconstructed from the PDF's diagram labels and then **checked
against the diagram source** in the Markdown copy of the same document (*Annx Platform Specification (AnnuityNet4
Baseline).md*, v0.4 of this specification). Three relationships were corrected; the transaction state model was
confirmed.

## 1. Business entities

### 1.1 Partners, identity and organization

| Entity | Purpose | Documented attributes / notes | Source |
|---|---|---|---|
| PARTNER | A carrier or a distributor (broker-dealer, bank, correspondent) using LifeAnnx | Tenant boundary: every partner-owned table carries `partner_id` | SPEC §2, §8 |
| BUSINESS_UNIT | Node in a partner's hierarchy; unlimited levels; parent of other business units | — | SPEC FR-02, §8 |
| APP_USER | A person using LifeAnnx; belongs to a partner | — | SPEC §8 |
| ROLE | A named set of actions | — | SPEC FR-02, §8 |
| ACTION | A permission that can be granted through roles | Catalogue not enumerated (G-20) | SPEC FR-02, §8 |
| USER_ROLE | Assignment of a role to a user, across units or per business unit | "role per business unit supported" | SPEC FR-02, §8 |

### 1.2 Products and carrier configuration

| Entity | Purpose | Documented attributes / notes | Source |
|---|---|---|---|
| PROFILE_MESSAGE | A carrier-uploaded file containing product and distributor profiles | Status New / In process / Accepted / Failed; message file kept in object storage; status history kept | SPEC §3.4, US-11, §8 |
| PRODUCT_PROFILE | Carrier definition of a product and its rules | `id`, `carrier_product_code`, `version`, `status`, `scheduled_activation`; links to distributor profiles | SPEC §8 |
| DISTRIBUTOR_PROFILE | Carrier definition of the selling agreement / distributor relationship; must be active for a linked product to be active | — | SPEC §2 ("selling-agreement profiles"), §3.4, §8 |
| PRODUCT_ACTIVATION | A product switched on for a distributor in an environment and correspondent | Approval date and user (US-13) | SPEC FR-12, §8 |
| FORM_DEFINITION, FORM_FRAGMENT | Carrier forms used for generated documents | Uploaded, scheduled and activated (Phase 2) | SPEC FR-14, §8 |

### 1.3 Distributor configuration

| Entity | Purpose | Documented attributes / notes | Source |
|---|---|---|---|
| RESTRICTION | A firm limit at a level | `id`, `partner_id`, `level`, `restriction_type`, `values` (structured), `effective_date`; versioned; history | SPEC FR-13, §8 |
| QUESTION | A carrier or distributor question | `id`, `partner_id`, `owner_type` (carrier or distributor), `answer_type`, `display_condition`, `required_condition` (structured conditions); versioned | SPEC §8 |
| ANSWER_OPTION | Allowed answer for a question | Score; AutoFail / Warning flag (from FR-16) | SPEC FR-16, §8 |
| QUESTION_GROUP | Group of suitability questions | Score threshold (from US-17) | SPEC FR-16, §8 |
| NAMED_ITEM | Shared data element under which answers are stored | One per carrier question per carrier (mapping rule) | SPEC FR-17, US-16, §8 |
| QUESTION_MAPPING | Link from a carrier question to a named item | Confirmed by an administrator | SPEC FR-17, §8 |
| REVIEW_STOP | A point where cases wait for a reviewer | One in MVP; multiple in Phase 2 | SPEC §2, §6, §8 |

All configuration rows are versioned with an effective date (SPEC §8).

### 1.4 Transactions

| Entity | Purpose | Documented attributes / notes | Source |
|---|---|---|---|
| TRANSACTION | A new application, subsequent premium or (later) maintenance transaction | `id`, `partner_id`, `type`, `status`, `confirmation_number`, `rep_user_id`, `suitability_score`; belongs to a product profile, a business unit and a rep; a contract funds subsequent-premium transactions ("funds_subpay") | SPEC §8 |
| TX_PARTY | Parties on the transaction (owner, annuitant, beneficiaries…) | Personal identifiers field-encrypted; party roles not enumerated (G-19) | SPEC §8, §10 |
| TX_PAYMENT | Payments, including 1035 exchange and replacement funding | — | SPEC FR-04, §8 |
| TX_ALLOCATION | Allocations and programs | — | SPEC FR-04, §8 |
| TX_RIDER | Riders / features | — | SPEC FR-04, §8 |
| TX_ANSWER | Answers to carrier and firm questions, stored under named items | — | SPEC §8 |
| VALIDATION_RESULT | Errors and warnings from a validation run | Code, source, field, message (SPEC §9) | SPEC §8, §9 |
| REVIEW_DECISION | Approve / decline / close by a reviewer | Time, reviewer, comment ≤ 8,000 characters | SPEC FR-07, US-10, §8 |
| COMMENT | Comments on the transaction | — | SPEC §8 |
| ATTACHMENT | Uploaded supporting documents | Completion status | SPEC FR-08, §8 |
| DOCUMENT | Generated PDFs and reports | Pre-filled application, suitability, disclosure, transaction detail report | SPEC FR-08, §8 |

### 1.5 In-force and governance

| Entity | Purpose | Documented attributes / notes | Source |
|---|---|---|---|
| CONTRACT | In-force contract copy | Loaded from positions and valuations files; carrier is system of record | SPEC §8 |
| CONTRACT_POSITION | Position and valuation data for a contract | Loaded from files | SPEC §8 |
| AUDIT_RECORD | One audited action | Hash-chained, append-only | SPEC §8, §10 |
| AI_JOB | An asynchronous AI request | — | SPEC §8, §9 |
| AI_OUTPUT | Result of an AI job and the human's accept/dismiss action | Append-only; labelled; stored with the case | SPEC §8, US-09 |
| NOTIFICATION | Emails and alerts sent | Append-only | SPEC §8 |

### 1.6 Entity relationships

```mermaid
erDiagram
  PARTNER ||--o{ BUSINESS_UNIT : has
  BUSINESS_UNIT ||--o{ BUSINESS_UNIT : parent_of
  PARTNER ||--o{ APP_USER : employs
  APP_USER ||--o{ USER_ROLE : holds
  ROLE ||--o{ USER_ROLE : granted
  ROLE }o--o{ ACTION : includes
  PARTNER ||--o{ PROFILE_MESSAGE : uploads
  PROFILE_MESSAGE ||--o{ PRODUCT_PROFILE : contains
  PROFILE_MESSAGE ||--o{ DISTRIBUTOR_PROFILE : contains
  PRODUCT_PROFILE }o--o{ DISTRIBUTOR_PROFILE : links
  PRODUCT_PROFILE ||--o{ PRODUCT_ACTIVATION : activated_as
  PRODUCT_PROFILE ||--o{ FORM_DEFINITION : uses
  FORM_DEFINITION ||--o{ FORM_FRAGMENT : has
  PARTNER ||--o{ RESTRICTION : sets
  PARTNER ||--o{ QUESTION : owns
  QUESTION ||--o{ ANSWER_OPTION : offers
  QUESTION }o--|| NAMED_ITEM : stores_as
  QUESTION ||--o{ QUESTION_MAPPING : mapped_by
  PARTNER ||--o{ TRANSACTION : owns
  TRANSACTION }o--|| PRODUCT_PROFILE : for
  TRANSACTION }o--|| BUSINESS_UNIT : in
  CONTRACT ||--o{ TRANSACTION : funds_subpay
  TRANSACTION ||--o{ TX_PARTY : has
  TRANSACTION ||--o{ TX_PAYMENT : has
  TRANSACTION ||--o{ TX_ANSWER : has
  TRANSACTION ||--o{ VALIDATION_RESULT : has
  TRANSACTION ||--o{ REVIEW_DECISION : has
  TRANSACTION ||--o{ DOCUMENT : has
  TRANSACTION ||--o{ AI_OUTPUT : has
  CONTRACT ||--o{ CONTRACT_POSITION : has
  PARTNER ||--o{ AUDIT_RECORD : logs
```

Relationships and cardinalities match the diagram source (SPEC §8). Corrected in v0.4: users are employed by the partner (not the business unit); question mappings belong to the question; a product profile uses many form definitions; a contract funds subsequent-premium transactions.

## 2. State models

### 2.1 Transaction lifecycle (working model — SPEC §3.5, p.6)

SPEC states: "Exact status names after submission are [To be defined]; the states above are a working model to
confirm." The transitions below match the diagram source; only Transmitted is drawn as terminal there.

```mermaid
stateDiagram-v2
  [*] --> Pending: create
  Pending --> Pending: edit / validate fails
  Pending --> Submitted: validate passes, submit
  Pending --> Deleted: delete
  Submitted --> UnderReview: review stop configured
  Submitted --> Transmitted: no review stop
  UnderReview --> Pending: declined
  UnderReview --> Transmitted: approved
  UnderReview --> Closed: closed
  Transmitted --> [*]
```

| State | Meaning | Who acts | Editable |
|---|---|---|---|
| Pending | Being captured or corrected | Sales rep | Yes |
| Submitted | Confirmation number assigned; routing | System | No |
| UnderReview | Waiting at a review stop | Reviewer | No |
| Transmitted | Sent to the carrier | System / carrier | No |
| Closed | Closed by a reviewer | — | No |
| Deleted | Pending transaction deleted | — | No |

Not represented in the working model (Q-02): a **signature** state (SPEC FR-06, US-07), an **approved but not yet
transmitted** state, **rejected by carrier** (SPEC §3.1 rejects), and any post-transmission carrier statuses. The
API example in SPEC §9 uses `under_review` with `next_step: suitability_review`.

### 2.2 Product and distributor profile lifecycle (SPEC §3.5, p.7)

```mermaid
stateDiagram-v2
  [*] --> New
  New --> ValidationInProcess
  ValidationInProcess --> Valid
  ValidationInProcess --> Invalid
  Valid --> Deploying
  Deploying --> Ready
  Ready --> Scheduled: activation date set
  Ready --> Active: activate, linked profile active
  Scheduled --> Active: date reached, linked profile active
  Active --> Inactive: unlinked or retired
```

*Plain English:* profiles move from New through validation and deployment to Ready, then Active; Inactive covers
retirement and unlinking. (SPEC §3.5.) What happens to an Invalid profile (corrected by re-upload as a new version
`[Derived]`) and whether Inactive can return to Active are not stated (Q-29).

### 2.3 Profile message lifecycle (SPEC US-11)

`New → In process → Accepted | Failed`

### 2.4 AI output lifecycle (SPEC §11)

`Requested (job queued) → Generated (validated) or Fallback (rule-based text) → Accepted | Dismissed (with reason)`

## 3. Data protection notes

| Data | Treatment | Source |
|---|---|---|
| Tax IDs and account numbers | Field-level encryption in addition to encryption at rest | SPEC §8, §10 |
| All data | TLS 1.2+ in transit; encryption at rest; U.S. data residency | SPEC §10 |
| Production data | Never copied to lower environments unmasked | SPEC §10 |
| Data sent to AI | Minimum fields, personal data masked | SPEC §10, §11 |
| Retention | Not defined in SPEC; ADD recommends 7 years for audit records, per client policy | ADD §11 · Q-30 |

## 4. Glossary

| Term | Meaning in LifeAnnx | Source |
|---|---|---|
| Carrier partner | Annuity manufacturer that supplies product and selling-agreement profiles, forms and carrier questions | SPEC §2 |
| Distributor partner | Broker-dealer, bank or correspondent that sells and services products and controls activation, restrictions, suitability questions, review stops, users and hierarchy | SPEC §2 |
| Correspondent | A distributor type; product activation is per correspondent. Exact relationship to partner and business unit not defined (Q-22) | SPEC §2, FR-12 |
| Profile message | Carrier upload containing product and distributor profiles (ACORD format) | SPEC §3.4, §9 |
| Product profile | Carrier's product definition and rules, versioned | SPEC §8 |
| Distributor profile | Carrier's selling-agreement definition for a distributor; must be active for linked products to activate | SPEC §2, §3.4 |
| Shelf | The set of products a distributor has switched on per environment | SPEC §9 |
| Restriction | A firm-defined limit at availability, cross-product, carrier or product level | SPEC FR-13 |
| Carrier question / distributor question | Question owned by the carrier or by the distributor | SPEC FR-15, FR-16, §8 |
| Named item | Shared data element under which answers are stored so questions do not repeat | SPEC FR-17, §8 |
| AutoFail | Answer flag that forces review | SPEC FR-16, US-17 |
| Warning flag | Answer flag that raises a warning for reviewer attention | SPEC FR-16, §9 |
| Review stop | A point in the workflow where a case waits for a reviewer (suitability or work stop) | SPEC §2 |
| Confirmation number | Unique number assigned at submission | SPEC FR-06 |
| Status of Business | The case list | SPEC FR-03 |
| Subsequent / additional premium | Additional money paid into an in-force contract | SPEC FR-09 |
| Maintenance transaction | Change to an in-force contract — `[TBD]` | SPEC FR-10 |
| In-force contract | Issued contract loaded from DTCC/NSCC positions and valuations | SPEC §8 |
| NIGO | Not in good order: a case with errors that would be returned by the carrier | SPEC §4 vision, FR-20 |
| Environment | Test, pre-production or production | SPEC §10 |
| DTCC / NSCC | Industry network for application, subsequent-premium and position data exchange | SPEC §2 |
