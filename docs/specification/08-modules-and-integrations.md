# 08 · Modules, dependencies and integrations

## 1. Business modules

Modules follow SPEC §7 (p.11–12): a modular monolith whose module boundaries match the business flows, plus
asynchronous workers for slow work. Each module maps to the processes in SPEC §3.2 (P1–P8) and owns the data stores
(D1–D6) shown there.

| Module | Business responsibility | Processes (SPEC §3.2) | Owns data | Requirements |
|---|---|---|---|---|
| M1 Identity and hierarchy | Sign-in, sessions, partners, business units, users, roles and actions | P1 Manage access and hierarchy | D1 Users, roles, business units | LA-ACC |
| M2 Products, profiles and forms | Profile messages, product and distributor profiles, activation, promotion, forms | P2 Load and activate product profiles | D2 Products, profiles, forms | LA-PRD, LA-SHF, LA-DOC-05 |
| M3 Restrictions, questions and mappings | Restrictions, carrier and distributor questions, groups, review stops, named items, mappings | P3 Configure rules and questions | D3 Restrictions, questions, mappings | LA-RST, LA-QST, LA-MAP |
| M4 Rules engine | Evaluate carrier product rules, firm restrictions and suitability scoring; system of decision | P5 Validate | (reads D2, D3) | LA-VAL |
| M5 Transactions and Status of Business | Transaction capture, wizard, submission, confirmation numbers, case list | P4 Capture transaction | D4 Transactions and documents | LA-TXN, LA-SUB, LA-SOB |
| M6 Review workflow | Routing to review stops, review queue, decisions | P6 Review | (D4) | LA-REV |
| M7 Document generation | Pre-filled application, suitability and disclosure PDFs, transaction detail report, attachments | P5 step 5.4 | (D4, object storage) | LA-DOC |
| M8 Transmission and file exchange (worker) | Outbound application and subsequent-premium files; inbound positions, valuations and rejects | P7 Transmit and track | D5 In-force contracts | LA-TRN |
| M9 Emails and alerts | Review-stop emails; change and pending-review alerts | P8 Report and notify | Notifications | LA-NTF |
| M10 Reports and audit | Standard reports and exports; hash-chained audit log | P8 Report and notify | D6 History and audit | LA-RPT, LA-AUD |
| M11 Profile message processor (worker) | Parse and validate uploaded profile messages | P2 steps 2.2–2.3 | (D2) | LA-PRD-02…04 |
| M12 AI worker and model gateway (worker) | AI jobs: minimise and mask data, versioned prompts, call model, validate output, fallback | Attaches to P2, P3, P5, P6 | AI jobs and outputs | LA-AI |

## 2. Module dependency map

```mermaid
flowchart LR
  M1[M1 Identity and hierarchy]
  M2[M2 Products, profiles, forms]
  M3[M3 Restrictions, questions, mappings]
  M4[M4 Rules engine]
  M5[M5 Transactions and Status of Business]
  M6[M6 Review workflow]
  M7[M7 Document generation]
  M8[M8 Transmission and file exchange]
  M9[M9 Emails and alerts]
  M10[M10 Reports and audit]
  M11[M11 Profile message processor]
  M12[M12 AI worker and model gateway]

  M11 --> M2
  M2 -->|products, rules| M5
  M3 -->|restrictions, questions| M5
  M5 -->|validate| M4
  M4 -->|reads carrier rules| M2
  M4 -->|reads firm rules| M3
  M4 -->|errors, warnings, score| M5
  M5 -->|pass| M7
  M5 -->|review stop| M6
  M6 -->|declined| M5
  M6 -->|approved| M8
  M5 -->|no stop| M8
  M8 -->|positions, prefill| M5
  M6 --> M9
  M2 & M3 --> M9
  M1 -->|scope, roles| M5 & M6 & M10
  M12 -.reads results.-> M4 & M6 & M2 & M3
  M1 & M2 & M3 & M4 & M5 & M6 & M8 & M12 -->|events| M10
```

*Plain English:* identity scopes everything; products and restrictions feed transaction capture; the rules engine
reads both to validate; passing cases get documents and either go to review or straight to transmission; declined
cases go back; inbound positions prefill subsequent premiums; every module writes to the audit log; AI only reads
results. (Derived from SPEC §3.2 Level 1 flows and §7.)

### Dependency rules

| ID | Rule | Source |
|---|---|---|
| DEP-01 | Validation always goes through the rules engine, which reads product profiles and firm configuration | SPEC §7 |
| DEP-02 | The AI layer only reads results and drafts; it cannot alter decisions | SPEC §7, §11 |
| DEP-03 | Slow work (profile message processing, AI calls, file transmission) runs in workers | SPEC §7 |
| DEP-04 | Every module writes to the audit log | SPEC §7 |
| DEP-05 | Modules use each other only through service interfaces, not each other's tables `[ADD]` | ADD §6, §13 |

### Build order implied by dependencies `[Derived]`

1. M1 Identity and hierarchy, M10 audit.
2. M2 Products and M11 profile processor (product onboarding is needed before anything can be sold).
3. M3 Restrictions and questions.
4. M4 Rules engine.
5. M5 Transactions and Status of Business, M7 documents.
6. M6 Review, M9 notifications.
7. M8 Transmission.
8. M12 AI functions (MVP two), then reports (M10).

## 3. Integration and external-system requirements

All integrations are **file-based in the MVP**; APIs come later. Exact file specifications are to be confirmed with
partners and **none are assumed** (SPEC §7, §9).

| ID | System | Direction | Data | Mechanism | Release | Status / open items | Source |
|---|---|---|---|---|---|---|---|
| INT-01 | Carrier (product team) | Inbound | Profile messages: product and distributor profiles | File upload (ACORD format) | MVP | File format version unknown (Q-03) | SPEC §2, §3.4, §9 |
| INT-02 | DTCC/NSCC | Outbound | Application and subsequent-premium data | File exchange | MVP (applications), Phase 2 (subsequent premium) | Direct or through a partner connection (Q-06); file specs to confirm | SPEC §2, §3.1, §9 |
| INT-03 | DTCC/NSCC | Inbound | Positions and valuations | File exchange | Phase 2 | File specs to confirm | SPEC §3.1, §8, §9 |
| INT-04 | DTCC/NSCC | Inbound | Rejects | File exchange | MVP (DEC-03) | Handling undefined — G-13 must be answered before build | SPEC §3.1, §9 |
| INT-05 | Distributor identity system | Inbound | SSO or pass-through identity, user and split data | SAML (OIDC proposed); proprietary pass-through | MVP | Pass-through token format; which split data arrives (G-29) | SPEC §3.1, §10 |
| INT-06 | Email | Outbound | Review-stop emails; alerts | Email service | MVP | Provider not specified | SPEC FR-19 |
| INT-07 | AI model provider | Outbound / inbound | Masked minimum context; structured answers | Model gateway; "Claude via approved provider" | MVP | Provider choice open (ADD D4: Amazon Bedrock recommended); zero-retention terms required | SPEC §7, §10; ADD §1 D4 |
| INT-08 | E-signature provider | Outbound / inbound | Documents for signature | — | Unassigned | In scope at all? (Q-05) | SPEC §12 |
| INT-09 | Object storage | Internal | Profile message files, generated documents, attachments | — | MVP | — | SPEC §7, §8 |
| INT-10 | Job queue | Internal | AI, profile processing and transmission jobs | — | MVP | — | SPEC §7 |

ADD-only integrations are **out of scope** (DEC-01): inbound e-app/order-entry case data, carrier new-business status
and NIGO returns, licensing and appointment data, and transfer-network status (ADD §3). ADD's integration
*mechanics* — SFTP drop, schema validation, mapping to a canonical model, dead-letter queue and idempotent processing
(ADD §7) — may still be used as the technical design for INT-01 to INT-04, subject to DEC-02.

## 4. Non-functional requirements

| ID | Requirement | Evidence | Source |
|---|---|---|---|
| NFR-01 | Rules are versioned data; same answer every time; testable before activation | `[Proposed]` | SPEC §7 |
| NFR-02 | Environments: test, pre-production, production; versioned change sets promoted by approval | `[Core]` + `[Proposed]` | SPEC §7, §10 |
| NFR-03 | REST under `/api/v1`, JSON, versioned by URL; every write accepts an idempotency key; AI and file processing are asynchronous jobs | `[Proposed]` | SPEC §9 |
| NFR-04 | Readiness/validation latency p95 < 3 s for up to 150 rules | `[ADD]` | ADD ARC-01 |
| NFR-05 | AI job completion p95 < 15 s; rule-based fallback if > 30 s | `[ADD]` | ADD ARC-02 |
| NFR-06 | Availability 99.5 % in pilot; 99.9 % at general release | `[ADD]` | ADD ARC-03 |
| NFR-07 | Zero cross-tenant reads in automated row-level-security tests | `[ADD]` | ADD ARC-04 |
| NFR-08 | Any finding or AI output reconstructable from stored rule version, template version and inputs | `[ADD]` | ADD ARC-05 |
| NFR-09 | 50,000 cases a year per tenant; 200 concurrent users | `[ADD]` | ADD ARC-06 (pilot volume is an ADD assumption) |
| NFR-10 | Recovery: RPO 15 minutes, RTO 4 hours | `[ADD]` | ADD ARC-07 |
| NFR-11 | Desktop browsers; U.S.-based business users; no consumer access in MVP | `[ADD]` (assumption) | ADD §2 |

## 5. Security requirements

| ID | Requirement | Baseline vs LifeAnnx | Source |
|---|---|---|---|
| SEC-01 | SAML or OIDC SSO with MFA by default; manual login only where SSO is unavailable | Baseline: partner code login, SSO and pass-through. LifeAnnx: MFA default | SPEC §10 |
| SEC-02 | Password policy per BR-ACC-03/04, aligned to NIST where clients agree | Baseline kept | SPEC §10 |
| SEC-03 | Session timeout configurable per firm; progress saving kept | Baseline: 20 / 60 minutes | SPEC §10 |
| SEC-04 | Authorization by role and action; visibility by business-unit hierarchy; enforced in API and database (row-level security by partner) | Baseline: rights by role and hierarchy | SPEC §10 |
| SEC-05 | Separate accounts per environment; production data never copied down unmasked | Baseline: three environments | SPEC §10 |
| SEC-06 | TLS 1.2+; encryption at rest; field encryption for tax IDs and account numbers; U.S. data residency | New | SPEC §10 |
| SEC-07 | Single hash-chained audit log for all actions, exportable | Baseline: per-area change history | SPEC §10 |
| SEC-08 | AI: masked minimum data; zero-retention provider terms; prompt-injection defences; outputs validated and labelled; AI cannot take decisions | New | SPEC §10 |
| SEC-09 | SOC 2 Type II; annual penetration test; vulnerability scanning in CI; alignment with GLBA and state insurance data security laws (confirm with counsel) | New | SPEC §10 |
| SEC-10 | MVP exit: security review and penetration test passed | New | SPEC §6 |

## 6. Architecture constraints carried from the sources

| ID | Constraint | Status | Source |
|---|---|---|---|
| ARCH-01 | Modular monolith with asynchronous workers | Recommended (SPEC) · D1 pending approval (ADD) | SPEC §7; ADD D1 |
| ARCH-02 | Rules as versioned data; carrier rules from profiles, firm rules from configuration; in-house evaluator | Recommended | SPEC §7; ADD D7 |
| ARCH-03 | AI in a separate worker behind a model gateway; masked inputs; validated, cited outputs; provider swappable | Recommended | SPEC §7; ADD §8 |
| ARCH-04 | File-based DTCC/NSCC exchange and carrier message upload first; APIs later | Recommended | SPEC §7; ADD D8 |
| ARCH-05 | PostgreSQL with object storage and a job queue | Recommended | SPEC §7 diagram; ADD §9 |
| ARCH-06 | Cloud (AWS recommended), backend language (Python recommended), model access (Claude via Bedrock recommended), tenancy, vector search | **Pending approval** (ADD D2–D6) | ADD §1 |
