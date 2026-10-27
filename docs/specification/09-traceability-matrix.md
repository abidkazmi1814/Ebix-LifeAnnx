# 09 · Traceability matrix

Sections 2–4 were generated mechanically from the requirement tables in [05](05-functional-requirements.md);
when 05 changes, update them to match. Coverage check at generation: **all 21 SPEC functional requirements
(FR-01…FR-21) and all 20 SPEC user stories (US-01…US-20) trace to at least one LifeAnnx requirement.**

## 1. Source document coverage

### 1.1 SPEC (LifeAnnx Platform Specification v1.0) section → this specification

| SPEC section | Page(s) | Covered in |
|---|---|---|
| §1 Purpose and scope; content markings | 1 | 01 §1–2 (labelling conventions) |
| §2 Business overview: actors | 1 | 04 §2 |
| §2 Core flows 1–7 | 1–2 | 03 PF-01…PF-17; 02 CAP-1…CAP-11 |
| §3.1 Level 0 context | 2 | 08 §3 (INT-01…INT-07) |
| §3.2 Level 1 processes and stores | 3 | 08 §1–2 (modules M1–M12, dependency map) |
| §3.3 Level 2 capture, validation, review | 4–5 | 03 PF-08…PF-13; 06 BR-VAL, BR-SUB, BR-REV |
| §3.4 Level 2 carrier product onboarding | 5–6 | 03 PF-02; 06 BR-PRD |
| §3.5 State models (transaction, profile) | 6–7 | 07 §2.1–2.2 |
| §4 PRD: vision, goals G1–G4, non-goals, personas | 7–8 | 01 §3; 04 §2; 11 §4 (goals) |
| §4 Functional requirements FR-01…FR-21 | 8–9 | 05 (section 3 below) |
| §5 User stories US-01…US-20 | 9–11 | 05 acceptance criteria (section 4 below) |
| §6 MVP scope, Phase 2, Later, exit criteria | 11 | 11 |
| §7 Architecture and decisions | 11–13 | 08 §1, §2, §6 |
| §8 Database design | 13–15 | 07 §1 |
| §9 APIs, validate and submit examples, integration interfaces | 15–16 | 05 (LA-SOB-01, LA-VAL-04, LA-SUB-04, LA-ADM-02); 06 §3; 08 §3, NFR-03 |
| §10 Security requirements | 16–17 | 05 LA-ACC; 06 BR-ACC; 08 §5 SEC-01…SEC-10 |
| §11 AI workflow and guardrails | 17–18 | 05 LA-AI; 06 BR-AI; 03 PF-18 |
| §12 Open questions (6) | 18 | 10 Q-01…Q-06 |

### 1.2 ADD (Architecture Decision Document) section → this specification

| ADD section | Covered in | Treatment |
|---|---|---|
| §1 Executive summary; decisions D1–D8 | 01 §4; 08 §6 | Scope statements **superseded by DEC-01** (F-01 revises ADD); D1–D8 recorded as architecture constraints pending approval (DEC-02) |
| §2 Confirmed information, assumptions, recommendations | 10 A-, Q- items | ADD assumptions carried as assumptions, not requirements |
| §3 System boundaries; data in/out | 01 §4–5; 02 CAP-A | Boundaries **superseded by DEC-01**; ADD-only capabilities recorded as out of scope |
| §4 Architecture pattern, high-level and component design | 08 §1–2, §6 | Pattern consistent with SPEC §7; module list follows SPEC |
| §5 Data flow diagrams (L0, L1, L2 AI) | 03 PF-18; 02 CAP-A.6 | AI flow consistent with SPEC §11; knowledge base out of scope (DEC-01) |
| §6 Data model | 07 (SPEC model used) | ADD case model **superseded by DEC-01**; SPEC transaction model adopted |
| §7 API and integration architecture; reliability rules | 05 LA-ADD; 08 §3 | ADD endpoints superseded by SPEC §9 (DEC-01); integration mechanics reusable for SPEC files, subject to DEC-02 |
| §8 AI services and workflow; model gateway | 05 LA-AI, LA-ADD-05…07; 08 ARCH-03 | Two MVP functions match SPEC; status summary and copilot out of scope (DEC-01) |
| §9 Technology stack | 08 §6 | Pending approval |
| §10 Deployment architecture | 08 NFR-10, ARCH-06 | Recovery targets recorded |
| §11 Security and compliance | 08 §5; 07 §3 | Consistent with SPEC §10; 7-year retention ADD-only (Q-30) |
| §12 Requirements, testing, acceptance (ARC-01…ARC-07) | 08 NFR-04…NFR-10 | Recorded as `[ADD]` targets |
| §13 Repository structure | — | Implementation detail; out of scope for business requirements |
| §14 Roadmap, dependencies, risks | 10 R- items; 11 | Risks carried into 10 |
| §15 Unresolved questions | 10 Q-31…Q-40 | Carried verbatim in substance |

## 2. Requirement → source (forward traceability)

| Requirement | Origin | Evidence | Release | Source | Acceptance criteria | Process flow | Rules |
|---|---|---|---|---|---|---|---|
| LA-ACC-01 | Existing | `[Core]` | MVP | SPEC FR-01, §10 | AC-ACC-01 | PF-01 | BR-ACC |
| LA-ACC-02 | Existing | `[Core]` | MVP | SPEC FR-01, §10 | AC-ACC-02 | PF-01 | BR-ACC |
| LA-ACC-03 | Existing + New | `[Core]` + `[Proposed]` | MVP | SPEC §10 | AC-ACC-03 | PF-01 | BR-ACC |
| LA-ACC-04 | Existing + New | `[Core]` + `[Proposed]` | MVP | SPEC FR-01, US-01, §10 | AC-ACC-04a, AC-ACC-04b | PF-01 | BR-ACC |
| LA-ACC-05 | Existing + New | `[Core]` + `[Proposed]` | MVP | SPEC FR-01, §10 | AC-ACC-05 | PF-01 | BR-ACC |
| LA-ACC-06 | Existing | `[Core]` | MVP | SPEC FR-02, §9 | — | PF-01 | BR-ACC |
| LA-ACC-07 | Existing | `[Core]` | MVP | SPEC FR-02, US-02 | AC-ACC-07 | PF-01 | BR-ACC |
| LA-ACC-08 | New | `[Proposed]` | MVP | SPEC §10 | AC-ACC-08 | PF-01 | BR-ACC |
| LA-ACC-09 | Existing | `[Core]` | MVP | SPEC §2 flow 7, §9 | — | PF-01 | BR-ACC |
| LA-ACC-10 | New | `[Proposed]` | MVP | SPEC §10 | — | PF-01 | BR-ACC |
| LA-SOB-01 | Existing | `[Core]` | MVP | SPEC FR-03, US-03, §9 | AC-SOB-01 | PF-08 | SC-01 |
| LA-SOB-02 | Existing | `[Core]` | MVP | SPEC FR-03 | AC-SOB-02 | PF-08 | SC-01 |
| LA-SOB-03 | Existing | `[Core]` | MVP | SPEC US-03 | — | PF-08 | SC-01 |
| LA-TXN-01 | Existing | `[Core]` | MVP | SPEC §3.3 step 4.1, US-04, FR-12, FR-13 | AC-TXN-01 | PF-08, PF-14 | BR-TXN |
| LA-TXN-02 | Existing | `[Core]` | MVP | SPEC FR-04 | AC-TXN-02 | PF-08, PF-14 | BR-TXN |
| LA-TXN-03 | Existing | `[Core]` | MVP | SPEC §3.3 step 4.3, §8 QUESTION | AC-TXN-03 | PF-08, PF-14 | BR-TXN |
| LA-TXN-04 | Existing | `[Core]` | MVP | SPEC §6 | — | PF-08, PF-14 | BR-TXN |
| LA-TXN-05 | Existing | `[Core]` | MVP | SPEC FR-06, US-10, §3.5 | AC-TXN-05 | PF-08, PF-14 | BR-TXN |
| LA-TXN-06 | Existing | `[Core]` (state model only) | MVP | SPEC §3.5 | — | PF-08, PF-14 | BR-TXN |
| LA-TXN-07 | Existing | `[Core]` | Phase 2 | SPEC FR-09, US-19 | AC-TXN-07 | PF-08, PF-14 | BR-TXN |
| LA-TXN-08 | Existing | `[Core]` | MVP | SPEC §10 | — | PF-08, PF-14 | BR-TXN |
| LA-TXN-09 | Existing | `[TBD]` | Future | SPEC FR-10, §12 — **do not implement** | — | PF-08, PF-14 | BR-TXN |
| LA-VAL-01 | Existing | `[Core]` | MVP | SPEC FR-05, §3.3 steps 5.1–5.3, §7 | — | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-02 | Existing | `[Core]` | MVP | SPEC FR-05, US-05, §9 example | AC-VAL-02 | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-03 | Existing | `[Core]` | MVP | SPEC US-05 | AC-VAL-03 | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-04 | Existing | `[Core]` | MVP | SPEC §9 example | — | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-05 | Existing | `[Core]` | MVP | SPEC US-17, FR-16 | AC-VAL-05a, AC-VAL-05b | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-06 | Existing | `[Derived]` from FR-16 and §9 example `SUIT-Q12-WARN` | MVP | SPEC FR-16, §9 | — | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-07 | Existing | `[Core]` | MVP | SPEC §3.3 step 5.4 | — | PF-09 | BR-VAL, BR-SUI |
| LA-VAL-08 | New | `[Proposed]` | MVP | SPEC §11 sequence, FR-21 | — | PF-09 | BR-VAL, BR-SUI |
| LA-SUB-01 | Existing | `[Core]` | MVP | SPEC FR-06, US-07 | AC-SUB-01 | PF-10 | BR-SUB |
| LA-SUB-02 | Existing | `[Core]` | MVP | SPEC FR-06, US-07 | AC-SUB-02 | PF-10 | BR-SUB |
| LA-SUB-03 | Existing | `[Core]` | MVP | SPEC FR-06 | AC-SUB-03 | PF-10 | BR-SUB |
| LA-SUB-04 | Existing | `[Core]` (signature step `[TBD]`) | MVP | SPEC FR-06, US-07, §9 example | — | PF-10 | BR-SUB |
| LA-REV-01 | Existing | `[Core]` | MVP | SPEC §9, FR-07 | — | PF-11 | BR-REV |
| LA-REV-02 | Existing | `[Core]` | MVP | SPEC FR-07, US-08, US-17 | AC-REV-02 | PF-11 | BR-REV |
| LA-REV-03 | Existing | `[Core]` | MVP | SPEC FR-07, §2 flow 5 | — | PF-11 | BR-REV |
| LA-REV-04 | Existing | `[Core]` | MVP | SPEC FR-07 | AC-REV-04 | PF-11 | BR-REV |
| LA-REV-05 | Existing | `[Core]` | MVP | SPEC US-10, §2 flow 5 | AC-REV-05 | PF-11 | BR-REV |
| LA-REV-06 | New | `[Proposed]` | MVP | SPEC US-10, FR-21 | AC-REV-06 | PF-11 | BR-REV |
| LA-REV-07 | Existing | `[Core]` | MVP / Phase 2 | SPEC §6, §12 | — | PF-11 | BR-REV |
| LA-DOC-01 | Existing | `[Core]` | MVP | SPEC FR-08, §6 | AC-DOC-01 | PF-09 | BR-VAL-06 |
| LA-DOC-02 | Existing | `[Core]` | MVP | SPEC FR-08, §6 | — | PF-09 | BR-VAL-06 |
| LA-DOC-03 | Existing | `[Core]` | MVP (DEC-03) | SPEC FR-08 | — | PF-09 | BR-VAL-06 |
| LA-DOC-04 | Existing | `[Core]` | MVP (DEC-03) | SPEC FR-08, §9 | AC-DOC-04 | PF-09 | BR-VAL-06 |
| LA-DOC-05 | Existing | `[Core]` | Phase 2 | SPEC FR-14 | — | PF-09 | BR-VAL-06 |
| LA-PRD-01 | Existing | `[Core]` | MVP | SPEC FR-11, §3.4, §9 | — | PF-02 | BR-PRD |
| LA-PRD-02 | Existing | `[Core]` | MVP | SPEC US-11 | AC-PRD-02 | PF-02 | BR-PRD |
| LA-PRD-03 | Existing | `[Core]` | MVP | SPEC §3.4 step 2.2 | — | PF-02 | BR-PRD |
| LA-PRD-04 | Existing | `[Core]` | MVP | SPEC §3.4 step 2.3, US-11 | — | PF-02 | BR-PRD |
| LA-PRD-05 | Existing | `[Core]` | MVP | SPEC §3.4 step 2.4 | — | PF-02 | BR-PRD |
| LA-PRD-06 | Existing | `[Core]` | MVP | SPEC §3.4 step 2.5, §3.5 | AC-PRD-06 | PF-02 | BR-PRD |
| LA-PRD-07 | Existing | `[Core]` | MVP (DEC-03) | SPEC FR-11, §3.4 step 2.6 | — | PF-02 | BR-PRD |
| LA-PRD-08 | Existing | `[Core]` | MVP | SPEC US-12 | AC-PRD-08 | PF-02 | BR-PRD |
| LA-PRD-09 | Existing | `[Core]` (purge rules undefined — G-31) | MVP (DEC-03) | SPEC FR-11, §8 | — | PF-02 | BR-PRD |
| LA-SHF-01 | Existing | `[Core]` | MVP | SPEC FR-12 | AC-SHF-01 | PF-03 | BR-SHF |
| LA-SHF-02 | Existing | `[Core]` (meaning of "automatic" undefined — G-24) | MVP | SPEC FR-12 | — | PF-03 | BR-SHF |
| LA-SHF-03 | Existing | `[Core]` | MVP | SPEC US-13 | — | PF-03 | BR-SHF |
| LA-RST-01 | Existing | `[Core]` | MVP | SPEC FR-13, §2 flow 2 | — | PF-04 | BR-RST |
| LA-RST-02 | Existing | `[Core]` | MVP | SPEC FR-13 | — | PF-04 | BR-RST |
| LA-RST-03 | Existing | `[Core]` | MVP | SPEC §8 | — | PF-04 | BR-RST |
| LA-RST-04 | Existing | `[Core]` | MVP | SPEC US-14, §9 | AC-RST-04 | PF-04 | BR-RST |
| LA-RST-05 | Existing | `[Core]` | MVP | SPEC FR-13, US-14, §10 | — | PF-04 | BR-RST |
| LA-RST-06 | Existing | `[Core]` | MVP | SPEC §3.3, US-04 | AC-RST-06 | PF-04 | BR-RST |
| LA-QST-01 | Existing | `[Core]` | Phase 2 | SPEC FR-15 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-02 | Existing | `[Core]` | Phase 2 | SPEC US-15 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-03 | Existing | `[Core]` | Phase 2 | SPEC FR-15, US-15 | AC-QST-03 | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-04 | Existing | `[Core]` | Phase 2 | SPEC FR-15 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-05 | Existing | `[Core]` | MVP | SPEC FR-16, §8 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-06 | Existing | `[Core]` | MVP | SPEC FR-16 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-07 | Existing | `[Core]` | MVP | SPEC FR-16, US-17 | AC-QST-07 | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-08 | Existing | `[Core]` | MVP | SPEC FR-16 | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-QST-09 | Existing | `[Core]` | MVP | SPEC §2 flow 2, §8 review_stop | — | PF-05, PF-06 | BR-QST, BR-SUI |
| LA-MAP-01 | Existing | `[Core]` | Phase 2 | SPEC FR-17 | — | PF-07 | BR-MAP |
| LA-MAP-02 | Existing | `[Core]` | Phase 2 | SPEC US-16 | AC-MAP-02 | PF-07 | BR-MAP |
| LA-MAP-03 | Existing | `[Core]` | Phase 2 | SPEC §8 | AC-MAP-03 | PF-07 | BR-MAP |
| LA-TRN-01 | Existing | `[Core]` | MVP | SPEC §2, §3.1, §3.3 step 7.1, §6 exit criteria, §9 | AC-TRN-01 | PF-13 | BR-TRN |
| LA-TRN-02 | Existing | `[Core]` | Phase 2 | SPEC §3.1, §9 | — | PF-13 | BR-TRN |
| LA-TRN-03 | Existing | `[Core]` | Phase 2 | SPEC §3.1, §8 | — | PF-13 | BR-TRN |
| LA-TRN-04 | Existing | `[Core]` (handling undefined — G-13) | MVP (DEC-03) | SPEC §3.1 | — | PF-13 | BR-TRN |
| LA-TRN-05 | New | `[Proposed]` | MVP | SPEC §7, §9 | — | PF-13 | BR-TRN |
| LA-RPT-01 | Existing | `[Core]` | Phase 2 | SPEC FR-18, US-18, §9 | — | PF-16 | — |
| LA-RPT-02 | Existing | `[Core]` | Phase 2 | SPEC FR-18, US-18, §6 | AC-RPT-02 | PF-16 | — |
| LA-RPT-03 | Existing | `[Core]` | Phase 2 | SPEC FR-18, §6 | — | PF-16 | — |
| LA-RPT-04 | Existing | `[Core]` | Unassigned | SPEC FR-18 | — | PF-16 | — |
| LA-RPT-05 | Existing | `[Core]` | Future | SPEC FR-18, §6 | — | PF-16 | — |
| LA-NTF-01 | Existing | `[Core]` | MVP | SPEC §2 flow 6, FR-19, US-08 | AC-NTF-01 | PF-16 | BR-NTF |
| LA-NTF-02 | Existing | `[Core]` | MVP | SPEC §2 flow 6, FR-19 | — | PF-16 | BR-NTF |
| LA-NTF-03 | Existing | `[Core]` | MVP | SPEC FR-19 | — | PF-16 | BR-NTF |
| LA-AUD-01 | New | `[Proposed]` | MVP | SPEC FR-21, US-20 | — | PF-17 | BR-AUD |
| LA-AUD-02 | New | `[Proposed]` | MVP | SPEC US-20, §9 | AC-AUD-02 | PF-17 | BR-AUD |
| LA-AUD-03 | New | `[Proposed]` | MVP | SPEC US-20, §8, §9, §10 | AC-AUD-03 | PF-17 | BR-AUD |
| LA-AUD-04 | New | `[Proposed]` | MVP | SPEC §8 | — | PF-17 | BR-AUD |
| LA-AI-01 | AI | `[Proposed]` | MVP | SPEC FR-20, US-06, §11 | AC-AI-01 | PF-18 | BR-AI |
| LA-AI-02 | AI | `[Proposed]` | MVP | SPEC FR-20, US-09, §11 | AC-AI-02 | PF-18 | BR-AI |
| LA-AI-03 | AI | `[Proposed]` | Phase 2 | SPEC FR-20, US-11, §11 | AC-AI-03 | PF-18 | BR-AI |
| LA-AI-04 | AI | `[Proposed]` | Phase 2 | SPEC FR-20, US-14, §11 | AC-AI-04 | PF-18 | BR-AI |
| LA-AI-05 | AI | `[Proposed]` | Phase 2 | SPEC FR-20, US-16, §11 | AC-AI-05 | PF-18 | BR-AI |
| LA-AI-06 | AI | `[Proposed]` | MVP | SPEC US-06, §6 exit criteria, §11 | AC-AI-06 | PF-18 | BR-AI |
| LA-AI-07 | AI | `[Proposed]` | MVP | SPEC §9 | — | PF-18 | BR-AI |
| LA-AI-08 | AI | `[Proposed]` | MVP | SPEC §10, §11 | — | PF-18 | BR-AI |
| LA-AI-09 | AI | `[Proposed]` | MVP | SPEC §11 | AC-AI-09 | PF-18 | BR-AI |
| LA-AI-10 | AI | `[Proposed]` | MVP | SPEC §6 exit criteria, §11 | — | PF-18 | BR-AI |
| LA-AI-11 | AI | `[Proposed]` | MVP | SPEC §11 | — | PF-18 | BR-AI |
| LA-AI-12 | AI | `[Proposed]` | MVP | SPEC §11 sequence ("versioned prompt") | — | PF-18 | BR-AI |
| LA-ADM-01 | Existing | `[Core]` (operator tooling undefined) | MVP | SPEC §2 | — | — | — |
| LA-ADM-02 | New | `[Proposed]` | MVP | SPEC §9 | — | — | BR-SUB-05 |
| LA-ADM-03 | New | `[Proposed]` | Unassigned | SPEC §7 | — | — | — |
| LA-ADD-01 | — | `[ADD]` | Out of scope (DEC-01) | ADD §7, integration pattern | — | — | — |
| LA-ADD-02 | — | `[ADD]` | Out of scope (DEC-01) | ADD §7, ARC-01 | — | — | — |
| LA-ADD-03 | — | `[ADD]` | Out of scope (DEC-01) | ADD §3, §6, §7 | — | — | — |
| LA-ADD-04 | — | `[ADD]` | Out of scope (DEC-01) | ADD §3, §7 | — | — | — |
| LA-ADD-05 | — | `[ADD]` | Out of scope (DEC-01) | ADD §8 | — | — | — |
| LA-ADD-06 | — | `[ADD]` | Out of scope (DEC-01) | ADD §1, §8 | — | — | — |
| LA-ADD-07 | — | `[ADD]` | Out of scope (DEC-01) | ADD §5, §8 | — | — | — |
| LA-ADD-08 | — | `[ADD]` | Out of scope (DEC-01) | ADD §7 (`POST /ai-outputs/{id}/actions`: accept, edit or dismiss) | — | — | — |
| LA-ADD-09 | — | `[ADD]` | Out of scope (DEC-01) | ADD §3, §15 | — | — | — |
| LA-ADD-10 | — | `[ADD]` | Out of scope (DEC-01) | ADD §7 | — | — | — |

## 3. SPEC functional requirement → LifeAnnx requirements (backward traceability)

| SPEC FR | LifeAnnx requirements |
|---|---|
| FR-01 | LA-ACC-01, LA-ACC-02, LA-ACC-04, LA-ACC-05 |
| FR-02 | LA-ACC-06, LA-ACC-07 |
| FR-03 | LA-SOB-01, LA-SOB-02 |
| FR-04 | LA-TXN-02 |
| FR-05 | LA-VAL-01, LA-VAL-02 |
| FR-06 | LA-TXN-05, LA-SUB-01, LA-SUB-02, LA-SUB-03, LA-SUB-04 |
| FR-07 | LA-REV-01, LA-REV-02, LA-REV-03, LA-REV-04 |
| FR-08 | LA-DOC-01, LA-DOC-02, LA-DOC-03, LA-DOC-04 |
| FR-09 | LA-TXN-07 |
| FR-10 | LA-TXN-09 |
| FR-11 | LA-PRD-01, LA-PRD-07, LA-PRD-09 |
| FR-12 | LA-TXN-01, LA-SHF-01, LA-SHF-02 |
| FR-13 | LA-TXN-01, LA-RST-01, LA-RST-02, LA-RST-05 |
| FR-14 | LA-DOC-05 |
| FR-15 | LA-QST-01, LA-QST-03, LA-QST-04 |
| FR-16 | LA-VAL-05, LA-VAL-06, LA-QST-05, LA-QST-06, LA-QST-07, LA-QST-08 |
| FR-17 | LA-MAP-01 |
| FR-18 | LA-RPT-01, LA-RPT-02, LA-RPT-03, LA-RPT-04, LA-RPT-05 |
| FR-19 | LA-NTF-01, LA-NTF-02, LA-NTF-03 |
| FR-20 | LA-AI-01, LA-AI-02, LA-AI-03, LA-AI-04, LA-AI-05 |
| FR-21 | LA-VAL-08, LA-REV-06, LA-AUD-01 |

## 4. SPEC user story → requirements and acceptance criteria

| SPEC user story | LifeAnnx requirements and acceptance criteria |
|---|---|
| US-01 | LA-ACC-04, AC-ACC-04a, AC-ACC-04b |
| US-02 | LA-ACC-07, AC-ACC-07 |
| US-03 | LA-SOB-01, LA-SOB-03, AC-SOB-01 |
| US-04 | LA-TXN-01, LA-RST-06, AC-TXN-01 |
| US-05 | LA-VAL-02, LA-VAL-03, AC-VAL-02, AC-VAL-03 |
| US-06 | LA-AI-01, LA-AI-06, AC-AI-01 |
| US-07 | LA-SUB-01, LA-SUB-02, LA-SUB-04, AC-SUB-01 |
| US-08 | LA-REV-02, LA-NTF-01, AC-REV-02, AC-NTF-01 |
| US-09 | LA-AI-02, AC-AI-02 |
| US-10 | LA-TXN-05, LA-REV-05, LA-REV-06, AC-REV-05, AC-REV-06 |
| US-11 | LA-PRD-02, LA-PRD-04, LA-AI-03, AC-PRD-02, AC-AI-03 |
| US-12 | LA-PRD-08, AC-PRD-08 |
| US-13 | LA-SHF-03, AC-SHF-01 |
| US-14 | LA-RST-04, LA-RST-05, LA-AI-04, AC-RST-04, AC-AI-04 |
| US-15 | LA-QST-02, LA-QST-03, AC-QST-03 |
| US-16 | LA-MAP-02, LA-AI-05, AC-MAP-02, AC-AI-05 |
| US-17 | LA-VAL-05, LA-REV-02, LA-QST-07, AC-VAL-05a, AC-VAL-05b, AC-QST-07 |
| US-18 | LA-RPT-01, LA-RPT-02, AC-RPT-02 |
| US-19 | LA-TXN-07, AC-TXN-07 |
| US-20 | LA-AUD-01, LA-AUD-02, LA-AUD-03, AC-AUD-02 |
