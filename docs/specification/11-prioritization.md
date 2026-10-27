# 11 · Release prioritization

Release placement follows SPEC §6 (p.11). **MVP** proves one end-to-end annuity new-application path with one carrier
and one distributor plus the two AI assists with the clearest value. **Phase 2** adds operational capabilities.
**Future** holds advanced automation, AI and products SPEC places "Later". Items SPEC requires but does not schedule
are listed separately for decision DEC-03 — they are **not** silently placed in a release.

Product scope is confirmed by DEC-01 (2026-10-27): LifeAnnx is the annuity order-entry platform described in SPEC.

## 1. MVP — core business workflow

**Scope statement (SPEC §6):** SSO and manual sign-in; hierarchy and roles; case list; new-application wizard for one
carrier's fixed and indexed annuity products; validation (carrier rules, firm restrictions, suitability scoring);
submission with confirmation number; one review stop; review actions; documents (pre-filled application, transaction
detail report); product profile upload and activation; product activation and restrictions; distributor suitability
questions; review emails and alerts; audit log; AI NIGO explanation; AI suitability documentation review.
User stories US-01…US-14, US-17, US-20.

| Area | Requirements |
|---|---|
| Access and organization | LA-ACC-01…LA-ACC-10 |
| Status of Business | LA-SOB-01…LA-SOB-03 |
| Transaction capture | LA-TXN-01…LA-TXN-06, LA-TXN-08 |
| Validation | LA-VAL-01…LA-VAL-08 |
| Submission | LA-SUB-01…LA-SUB-04 (signature step excluded until Q-05) |
| Review | LA-REV-01…LA-REV-06; LA-REV-07 (one stop) |
| Documents | LA-DOC-01, LA-DOC-02; LA-DOC-03, LA-DOC-04 (added by DEC-03) |
| Product onboarding | LA-PRD-01…LA-PRD-06, LA-PRD-08; LA-PRD-07, LA-PRD-09 (added by DEC-03; no purging until G-31) |
| Product shelf | LA-SHF-01…LA-SHF-03 |
| Restrictions | LA-RST-01…LA-RST-06 |
| Suitability questions and review stop | LA-QST-05…LA-QST-09 |
| Transmission | LA-TRN-01, LA-TRN-05; LA-TRN-04 reject handling (added by DEC-03; behaviour per G-13) |
| Notifications | LA-NTF-01…LA-NTF-03 |
| Audit | LA-AUD-01…LA-AUD-04 |
| AI (MVP functions and guardrails) | LA-AI-01, LA-AI-02, LA-AI-06…LA-AI-12 |
| Platform | LA-ADM-01, LA-ADM-02 |

**MVP exit criteria (SPEC §6):**

1. A pilot rep completes a new application from product choice to transmission without leaving LifeAnnx.
2. Validation results match the pilot carrier's expected rules on an agreed test set of cases.
3. Every AI output is cited, labelled and requires accept or dismiss; workflows still run with AI switched off.
4. Reviewer decisions, configuration changes and AI outputs appear in the audit export.
5. Security review and penetration test passed.

**MVP scope additions (DEC-03, 2026-10-27):** profile promotion, profile status history, pre-filled suitability and
disclosure PDFs, attachments with completion status, and reject handling — because the MVP exit criteria need a
complete application package and more than one environment, and rejected business must be visible.

**MVP prerequisites (from 10):** DEC-02 (architecture approvals); DEC-04 / Q-02 (status names); Q-03 (pilot carrier
profiles and file version); Q-04 (one review stop enough); Q-06 (DTCC/NSCC connection); G-13 (reject and
transmission-failure handling); G-19 (wizard fields from the pilot carrier); G-27 (restriction precedence); G-28
(suitability scoring); Q-25 (which attachments are required and whether they block submission).

## 2. Phase 2 — additional operational capabilities

**Scope statement (SPEC §6):** carrier question management and distributor approval; AI question mapping; forms
upload; additional premium with in-force prefill; operations and compliance reports; AI restriction drafting and
profile error explanation; multiple review stops. User stories US-15, US-16, US-18, US-19.

| Area | Requirements |
|---|---|
| Carrier questions and approval | LA-QST-01…LA-QST-04 |
| Question mapping | LA-MAP-01…LA-MAP-03 |
| Forms | LA-DOC-05 |
| Subsequent premium and in-force data | LA-TXN-07, LA-TRN-02, LA-TRN-03 |
| Reports | LA-RPT-01…LA-RPT-03 |
| Multiple review stops | LA-REV-07 (multiple) |
| AI configuration assistants | LA-AI-03, LA-AI-04, LA-AI-05 |

## 3. Future — advanced automation, AI and products

| Item | Requirements / source |
|---|---|
| Maintenance transactions `[TBD]` | LA-TXN-09 · SPEC FR-10, Q-01 |
| Variable annuities and life products | SPEC §6 "Later" |
| Custom reports | LA-RPT-05 |
| Conversational analytics `[Proposed]` | SPEC §6 (named only; no requirements) |
| In-force insights `[Proposed]` | SPEC §6 (named only; no requirements) |

ADD-sourced proposals (`LA-ADD-01…10`, CAP-A.1…A.9) are **out of scope** (DEC-01) and are not part of any release.
Any of them needs a change request to be reconsidered.

## 4. Required but still unscheduled (DEC-03 open part / Q-20)

DEC-03 (2026-10-27) moved LA-PRD-07, LA-PRD-09, LA-DOC-03, LA-DOC-04 and LA-TRN-04 into the MVP (section 1). These
remain without a release:

| Requirement | What it is | Source |
|---|---|---|
| LA-RPT-04 | Management, carrier and question reports | SPEC FR-18 (Should) |
| LA-ADM-03 | Versioned change sets promoted by approval | SPEC §7 |
| CAP-2.10 | Carrier test sites | SPEC §2, §10 |
| PF-12 | Signature step / e-signature | SPEC FR-06, §12 (Q-05) |

## 5. Implementation context: existing LifeAnnx codebase

*Informational — not a requirement.* The repository already contains an MVP built to an earlier brief (case-centric
NIGO intelligence, best-interest review, case workspace, CSV status import). That brief matches the out-of-scope ADD
product, so after DEC-01 only part of it carries forward (follow-up F-02):

| Existing module | Fit with this specification | After DEC-01 |
|---|---|---|
| Audit (hash-chained, verify, export) | Strong | **Keep.** Meets LA-AUD-01…04 in substance |
| Rules engine (versioned JSON-logic rules, four-eyes activation) | Strong foundation | **Keep and extend:** restriction levels and inheritance (G-27), carrier rules from profiles, suitability scoring (G-28) |
| AI gateway (masking, versioned prompts, output validation, retry and fallback, async jobs, accept/dismiss) | Strong | **Keep.** Meets LA-AI-06…12; re-target the two MVP functions to validation results (LA-AI-01) and review (LA-AI-02) |
| Identity (tenants, four fixed roles, API keys) | Partial | **Rework:** partners (carrier/distributor), business-unit hierarchy, roles from actions, SSO/pass-through |
| Cases, case list and scoping | Partial | **Rework** into transactions with confirmation numbers and the 07 §2.1 state model; the scoped case list can seed Status of Business |
| Tasks, requirements with service levels, timeline | Out of scope (ADD) | **Retire** (or keep only what a later change request brings back) |
| Best-interest review and evidence pack | Out of scope (ADD) | **Retire / replace** with SPEC review stops (distributor questions, approve/decline/close) |
| Integrations (partner case upsert, CSV status import) | Out of scope (ADD) | **Replace** with profile message upload and DTCC/NSCC files; dedupe and dead-letter mechanics are reusable |
| Not present | — | **Build:** wizard, product profiles and shelf, restrictions, questions and mappings, submission, transmission, documents (PDF), reports, notifications |

## 6. Business goals and how they will be measured

| Goal (SPEC §4) | Measure | Baseline |
|---|---|---|
| G1 Raise first-pass in-good-order submissions | Share of transactions transmitted without carrier reject or review decline on first submission `[Derived measure]` | To be measured in pilot |
| G2 Reduce time to configure products, restrictions and questions for a new carrier product | Elapsed time from profile upload to product active on the shelf `[Derived measure]` | Not stated |
| G3 Reduce reviewer time per suitability review without lowering quality | Time from arrival at review stop to decision; decline/close rate `[Derived measure]` | Not stated |
| G4 Keep every decision rule-based, human-approved and auditable | 100 % of decisions and AI outputs present in the audit export with user and time | MVP exit criterion 4 |
