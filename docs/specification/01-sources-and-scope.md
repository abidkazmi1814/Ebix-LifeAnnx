# 01 · Sources, conventions and scope

## 1. Source register

| ID | Document | Version / date | Status of use |
|---|---|---|---|
| **SPEC** | *LifeAnnx Platform Specification* (PDF, 18 pages) | Draft v1.0, 2026-10-26 | **Primary source.** Read in full. Cited as `SPEC §section, p.page`. |
| **ADD** | *LifeAnnX Architecture Decision Document* (.docx) | Draft for approval, 2026-10-26 | **Secondary source.** Read in full. Cited as `ADD §section`. |
| **SPEC-MD** | *Annx Platform Specification (AnnuityNet4 Baseline)* (.md; .pdf and .docx copies) | Draft v1.0, 2026-10-26 | **Same document as SPEC** (identical text), identified by the business owner as the AnnuityNet guide. Its Markdown copy supplies the diagram source used to check 07. |
| — | *LifeAnnX PRD v0.1* (referenced by ADD for NIGO-01…ADM-05, AI-01…AI-11 and the AI-08 thresholds) | — | **Not provided.** Those requirement IDs cannot be traced. See gap G-02. |
| — | *LifeAnnX prototype v2* (referenced by ADD §2) | — | Not provided. |

Other files in the author's download folder were not used, at the business owner's direction. The "AnnuityNet4
Baseline" file was added as SPEC-MD on 2026-10-27, when it was identified as the AnnuityNet guide.

### How the two sources relate

- SPEC marks its content as **Core** ("standard platform workflow, delivered with deterministic rules"),
  **[Proposed]** ("an AI enhancement or new capability") and **[To be defined]** ("named but not yet specified, so no
  behavior is assumed") — SPEC §1, p.1. SPEC §4 says the platform is "built on a proven order-entry model (product
  profiles, firm restrictions, wizards, review stops)".
- ADD describes the architecture and also states product scope, users, AI functions and non-functional targets.
- SPEC §7 says its architecture is "consistent with the LifeAnnx Architecture Decision Document", but the two
  documents describe **different product scopes**. Decision DEC-01 adopted SPEC's scope (section 4 below).

## 2. Labelling conventions

Every capability, requirement and rule in this specification carries one **origin** label and one **evidence**
label.

### Origin — what kind of thing it is

| Origin | Meaning |
|---|---|
| **Existing** | Documented baseline order-entry functionality: SPEC items marked *Core*. Assumed to represent the legacy (AnnuityNet) platform behaviour that LifeAnnx carries forward — **to be verified against the AnnuityNet guide** (assumption A-01). |
| **New** | A non-AI capability that the sources propose for LifeAnnx and that is not part of the baseline (for example a single hash-chained audit log, SPEC §4 FR-21 "Proposed"). |
| **AI** | A proposed AI enhancement. Never decides, never changes rule results, always ends in a human action. |

### Evidence — how well it is supported

| Label | Meaning | Implementation rule |
|---|---|---|
| `[Core]` | SPEC states it as Core behaviour | Build as specified |
| `[Proposed]` | SPEC states it as [Proposed] | Build as specified, in the stated release |
| `[ADD]` | Only ADD states it (design proposal or recommendation; ADD §2 says non-confirmed items "must be validated before it becomes a requirement") | Architecture and non-functional items: apply, subject to DEC-02. Business capabilities: out of scope per DEC-01 |
| `[TBD]` | SPEC names it as "To be defined" | Do not implement; placeholder only |
| `[Gap]` | Needed for the annuity lifecycle but absent from all sources | Do not implement; question raised |
| `[Derived]` | Our wording of something logically required by a documented item (for example a testable restatement) | Build, but confirm wording in review |

Where SPEC or ADD gives an **illustrative example** (for example the rule codes `PROD-AGE-MAX` and
`FIRM-L-SHARE-80` in SPEC §9, p.16), it is treated as an example of format, **not** as a business rule.

### ID scheme

| Prefix | Used for | Document |
|---|---|---|
| `CAP-` | Capability | 02 |
| `LC-` | Lifecycle stage | 03 |
| `PF-` | Process flow | 03 |
| `ACT-` | Permission action | 04 |
| `LA-<AREA>-nn` | Functional requirement (areas: ACC, SOB, TXN, VAL, SUB, REV, DOC, PRD, SHF, RST, QST, MAP, TRN, RPT, NTF, AUD, AI, ADM) | 05 |
| `BR-` | Business rule | 06 |
| `EX-` | Exception scenario | 06 |
| `NFR-`, `SEC-` | Non-functional and security requirement | 08 |
| `INT-` | Integration | 08 |
| `G-`, `A-`, `R-`, `Q-`, `DEC-` | Gap, assumption, risk, question, decision | 10 |

Source IDs are kept verbatim where they exist: SPEC functional requirements `FR-01…FR-21`, user stories
`US-01…US-20`, ADD decisions `D1…D8` and non-functional targets `ARC-01…ARC-07`.

## 3. Product scope (SPEC, adopted by DEC-01)

**LifeAnnx is an AI-assisted annuity order-entry platform shared by carriers and distributors** (SPEC §1, p.1).

| In scope (MVP or later) | Explicitly out of scope / non-goals |
|---|---|
| Access, business-unit hierarchy, action-based roles | Policy administration (SPEC §4 non-goals) |
| Carrier product onboarding: profile messages, validation, deployment, activation, promotion | Underwriting (SPEC §4) |
| Distributor configuration: product activation, restrictions, forms, carrier and distributor questions, mapping, review stops | Illustrations (SPEC §4) |
| Transaction capture: new application; subsequent premium (Phase 2); maintenance `[TBD]` | Commission payment (SPEC §4) |
| Validation, submission with confirmation number, review | Consumer self-service (SPEC §4) |
| Documents: pre-filled application, suitability and disclosure PDFs, transaction detail report, attachments | Life products — MVP non-goal; "Later" in SPEC §6 |
| Transmission to and data from DTCC/NSCC (file-based in MVP) | Variable annuities — "Later" in SPEC §6 |
| Status of Business (case list), reports, notifications | Real-time carrier APIs — files first, APIs later (SPEC §7) |
| Hash-chained audit log | |
| AI: NIGO explanation, suitability documentation review (MVP); configuration assistants (Phase 2) | |

## 4. Scope conflict between SPEC and ADD — decision DEC-01 (decided)

> **DEC-01 decided 2026-10-27 by the business owner: Option A.** LifeAnnx is the annuity order-entry platform
> described in the Platform Specification (SPEC). SPEC defines the product scope; where ADD states a different scope,
> SPEC prevails.

| Topic | SPEC says (adopted) | ADD says (superseded on scope) |
|---|---|---|
| What LifeAnnx is | "an AI-assisted annuity order-entry platform" (§1); reps capture transactions in wizards that are validated, reviewed and transmitted to carriers (§2) | "What LifeAnnX does not own: policy administration, **e-application and order entry**, illustrations, underwriting decisions, commission payment and money movement" (§1); application intake is a "readiness check" only and "E-app / order-entry platform owns data entry and submission" (§3) |
| MVP modules | Order-entry flow plus AI NIGO explanation and suitability review (§6) | NIGO Intelligence, Best-Interest Review Assistant, Case Workspace and Timeline, read-only case copilot, admin and AI governance (§1) |
| Writes to carriers | Transmits orders to DTCC/NSCC (§2, §3.1) | "It never writes back to carrier systems in the MVP" (§3) |
| Life products | MVP non-goal (§4) | Open question whether pilot includes life cases (§15) |
| Users | Carrier and distributor partners, reps, reviewers, firm admins, platform operator (§2) | Advisors, IMO/BGA/broker-dealer case managers, compliance reviewers, carrier new-business processors, operations leaders, administrators (§3) |
| Tenancy term | Partner (`partner_id`) — carrier or distributor (§8) | Tenant (`tenant_id`) (§6) |

**Consequences of DEC-01**

- **Product scope** is SPEC's: LifeAnnx captures, validates, reviews and transmits annuity transactions, with the
  release plan in SPEC §6. Every requirement in 05 except the `LA-ADD-` list is in scope for its stated release.
- **ADD's scope statements are superseded** — in particular "LifeAnnX does not own … e-application and order entry"
  (ADD §1), the readiness-check-only intake and "never writes back to carrier systems" (ADD §3), the case-centric data
  model (ADD §6) and its MVP module list (ADD §1). ADD needs revising to match (follow-up F-01 in 10).
- **ADD's architecture choices that do not conflict with SPEC still apply** as technical constraints, subject to the
  ADD D1–D8 approvals (DEC-02): modular monolith, asynchronous workers, rules as data, model gateway, file-based
  integration first, hash-chained audit, security controls and non-functional targets. They stay labelled `[ADD]`
  in 08.
- **ADD-only business capabilities are out of scope** (case timeline from carrier status files, requirement tracking
  with service levels, fix tasks from findings, best-interest record with evidence pack, status summary, read-only
  case copilot, knowledge-base retrieval, licensing feed). They remain listed in 02 (CAP-A) and 05 (`LA-ADD-`) for
  reference only; any of them needs a new change request to come back into scope.
- **Life products** stay out of the MVP and are "Later" (SPEC §4, §6); this answers Q-36 for the MVP.

Options that were considered (for the record):

| Option | Meaning | Outcome |
|---|---|---|
| **A — Order-entry platform (SPEC)** | LifeAnnx captures, validates, reviews and transmits transactions | **Chosen** |
| B — Intelligence layer (ADD) | LifeAnnx reads cases from existing e-app/order-entry platforms and adds NIGO checks, review and timelines | Not chosen |
| C — Both, sequenced | Intelligence layer first, order entry later (or the reverse) | Not chosen |

## 5. System boundaries (SPEC baseline)

| LifeAnnx owns | Delegated to | Source |
|---|---|---|
| Product shelf configuration (activation, restrictions, questions, mappings, review stops) | Carrier owns product definitions, supplied as profiles | SPEC §2, §3.4 |
| Transaction capture, validation, submission, review | — | SPEC §2 flows 3–5 |
| Generated documents and attachments | E-signature provider, if any `[TBD]` (SPEC §12) | SPEC FR-08 |
| Transmission files and status tracking | DTCC/NSCC network; carrier processes the business | SPEC §3.1, §9 |
| In-force contract copy loaded from positions and valuations files | Carrier remains contract system of record | SPEC §8 |
| Identity within LifeAnnx (roles, hierarchy) | Distributor identity system provides SSO / pass-through identity, user and split data | SPEC §3.1 |
| Audit log | — | SPEC FR-21 |
| AI assistance | AI model provider via model gateway | SPEC §7, §11 |

Not owned in any source: underwriting decisions, policy issuance, policy delivery, commission, money movement
(SPEC §4; ADD §1).
