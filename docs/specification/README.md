# LifeAnnx — Business Requirements and Workflow Specification

**Version** 0.4 (draft for business review) · **Date** 2026-10-27 · **Product** LifeAnnx

| Version | Date | Change |
|---|---|---|
| 0.1 | 2026-10-27 | First draft from SPEC and ADD |
| 0.2 | 2026-10-27 | DEC-01 decided: LifeAnnx is the order-entry platform described in SPEC. ADD-only business capabilities moved out of scope; ADD architecture constraints kept |
| 0.3 | 2026-10-27 | DEC-03 (partly) decided: profile promotion, profile status history, suitability and disclosure PDFs, attachments and reject handling moved into the MVP; G-13 now blocks MVP; new gap G-31 (purge rules) |
| 0.4 | 2026-10-27 | AnnuityNet4 Baseline identified as the AnnuityNet guide and found identical to SPEC (G-01 resolved, A-01 confirmed). Data model checked against the diagram source: transaction state model confirmed (A-03); three relationships corrected in 07 §1.6 (A-04) |

This specification turns the LifeAnnx source documents into implementation-ready business requirements for the
LifeAnnx annuity application. It is written so that a delivery team or an AI coding agent can design and build the
application without losing documented business behaviour, and without inventing behaviour that the sources do not
define.

> **No code is specified here.** Data shapes, endpoints and diagrams are business-level; technical design follows
> once the open decisions in [10 · Gaps, assumptions, risks and questions](10-gaps-assumptions-risks-questions.md)
> are settled. **Product scope is decided (DEC-01, 2026-10-27): LifeAnnx is the annuity order-entry platform
> described in the Platform Specification.**

## Product naming

- **LifeAnnx** is the Life Insurance platform; **Annx** is the Annuity business platform. Both run on the unified
  Ebix LifeAnnx platform. All screens, code, APIs and data use these names.
- **AnnuityNet** and **LifeSpeed** are legacy product names, owned by Zinnia since its 2024 purchase of Ebix's North
  American life and annuity assets. They appear in these documents only where they identify a source document or
  record a decision about one (for example *Annx Platform Specification (AnnuityNet4 Baseline)*, G-01, A-01). Those
  references are kept as written so the provenance stays accurate, and they are **flagged for legal review**
  (freedom to operate). Do not use the legacy names for LifeAnnx or Annx.

## Documents in this specification

| # | Document | What it answers |
|---|---|---|
| 01 | [Sources, conventions and scope](01-sources-and-scope.md) | Which documents were used, how every statement is labelled, what LifeAnnx owns, the scope decision (DEC-01) |
| 02 | [Business capability map](02-capability-map.md) | Every capability, its origin (existing / new / AI) and release |
| 03 | [Annuity lifecycle and process flows](03-lifecycle-and-process-flows.md) | U.S. annuity lifecycle coverage, end-to-end flows with entry and exit conditions |
| 04 | [Users, roles and permissions](04-roles-and-permissions.md) | Actors, personas, action catalogue, permissions matrix, scoping rules |
| 05 | [Functional requirements and acceptance criteria](05-functional-requirements.md) | Numbered requirements with Given/When/Then criteria |
| 06 | [Business rules, validations and exceptions](06-business-rules-and-exceptions.md) | Deterministic rules, validation behaviour, exception scenarios |
| 07 | [Data and state models](07-data-and-state-models.md) | Business entities, state machines, glossary |
| 08 | [Modules, dependencies and integrations](08-modules-and-integrations.md) | Module dependency map, external systems, non-functional and security requirements |
| 09 | [Traceability matrix](09-traceability-matrix.md) | Requirement → source (section, page) and source → requirement coverage |
| 10 | [Gaps, assumptions, risks and questions](10-gaps-assumptions-risks-questions.md) | What is missing, what is assumed, what must be decided |
| 11 | [Release prioritization](11-prioritization.md) | MVP, Phase 2 and Future scope with exit criteria |

## How to use this specification

1. Read **01** first: the labels (`[Core]`, `[Proposed]`, `[ADD]`, `[TBD]`, `[Gap]`, `[Derived]`) tell you whether a
   statement is documented existing behaviour, a documented proposal, or something not yet defined.
2. Build only what is labelled for the target release in **11**. Treat `[TBD]` and `[Gap]` items as **do not
   implement** until the linked question in **10** is answered.
3. Every requirement in **05** and every rule in **06** carries a source reference. If you need behaviour that has no
   source, raise a question; do not fill it in.
4. AI features are always separate requirements (prefix `LA-AI-`) and never decide anything. See the guardrails in
   **06** (BR-AI-01 to BR-AI-09).

## Key facts at a glance

- **What LifeAnnx is (DEC-01):** a shared annuity order-entry platform between carriers and distributors, as
  described in the Platform Specification. Carriers publish products, rules and forms; distributors decide what their reps may sell and how it is
  reviewed; reps capture transactions in wizards that are validated, reviewed and transmitted to carriers.
- **Core principle:** rules decide, AI assists, people approve. Every decision is rule-based, human-approved and
  auditable.
- **MVP:** one carrier, one distributor, fixed and indexed annuity new applications from product choice to
  transmission, one review stop, two AI assists (NIGO explanation, suitability documentation review).
- **Out of MVP:** policy administration, underwriting, illustrations, commission payment, consumer self-service, life
  products, variable annuities, maintenance transactions.
- **Biggest open items:** transaction status names after submission (DEC-04); DTCC/NSCC and carrier file specifications (Q-03, Q-06); reject handling now in MVP but undefined
  (G-13); restriction precedence and suitability scoring (G-27, G-28).
