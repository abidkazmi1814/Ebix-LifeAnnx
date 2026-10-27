# 10 · Gaps, assumptions, risks and unresolved questions

Everything here is **unresolved**. Items marked *blocking* must be answered before the dependent requirements are
designed or built. Nothing in this list has been filled in by assumption elsewhere in the specification.

## 1. Decisions required

| ID | Decision | Options / notes | Blocks | Owner |
|---|---|---|---|---|
| **DEC-01** ✅ *decided 2026-10-27* | Product scope | **Option A: LifeAnnx is the annuity order-entry platform described in SPEC.** ADD-only business capabilities are out of scope; ADD architecture constraints apply subject to DEC-02. See [01 §4](01-sources-and-scope.md#4-scope-conflict-between-spec-and-add--decision-dec-01-decided) | — (unblocked) | Business owner |
| DEC-02 | Approve ADD decisions D1–D8 (pattern, cloud, language, model access, tenancy, vector search, rules engine, pilot integrations) | ADD §1 recommendations | Technical design | Architecture board |
| DEC-03 ◐ *partly decided 2026-10-27* | Release for capabilities SPEC requires but does not schedule (Q-20) | **Decided — MVP:** profile promotion (LA-PRD-07), profile status history (LA-PRD-09), pre-filled suitability and disclosure PDFs (LA-DOC-03), attachments with completion status (LA-DOC-04), reject handling (LA-TRN-04). **Still open:** management, carrier and question reports (LA-RPT-04), environment change sets (LA-ADM-03), carrier test sites (CAP-2.10), signature step (PF-12, depends on Q-05) | Release plan for the open items | Business owner |
| DEC-04 | Transaction status names and states after submission (Q-02) | Working model in 07 §2.1 | Status of Business, reports, transmission | Product owner with pilot partners |

### Follow-up actions from decisions

| ID | Action | From | Owner |
|---|---|---|---|
| F-01 | Revise the Architecture Decision Document so its scope matches DEC-01: remove "does not own e-application and order entry" (ADD §1), the readiness-check-only intake and "never writes back to carrier systems" (ADD §3), the case-centric data model (ADD §6), the case-centric API list (ADD §7) and the MVP module list (ADD §1) | DEC-01 | Architecture owner |
| F-02 | Plan the rework of the existing LifeAnnx codebase toward the SPEC transaction model (see [11 §5](11-prioritization.md#5-implementation-context-existing-lifeannx-codebase)) | DEC-01 | Delivery lead |

## 2. Gaps (needed for the annuity lifecycle, absent from the sources)

| ID | Gap | Impact | Related |
|---|---|---|---|
| G-01 ✅ *resolved 2026-10-27* | ~~The AnnuityNet functionality guide was not provided.~~ The business owner identified *Annx Platform Specification (AnnuityNet4 Baseline)* as the AnnuityNet guide; it is the same document as SPEC (identical text, plus diagram source). "Existing" therefore means "in the AnnuityNet4 baseline" | — | A-01 |
| G-02 | The LifeAnnX PRD v0.1 (requirement IDs NIGO-01…ADM-05, AI-01…AI-11 and AI-08 evaluation thresholds) was not provided | ADD's requirement references cannot be traced; AI quality thresholds unknown | ADD §12 |
| G-10 | Product discovery, comparison and illustration: illustration is a non-goal; no discovery or comparison capability is described | Reps need product information from elsewhere | LC-01 |
| G-11 | Producer licensing, appointment and annuity-training checks and advisor onboarding/contracting are not described in SPEC | Cannot validate the rep can sell the product in the state | LC-02; ADD §3, Q-35 |
| G-12 | Post-submission carrier requirements (outstanding requirements, carrier NIGO returns) are not described in SPEC | No requirement tracking after transmission | LC-05; ADD CAP-A.2 |
| **G-13** *blocking for MVP (DEC-03)* | Reject-file handling, transmission failure handling, and carrier processing statuses after transmission | Reject handling is now MVP scope but its behaviour is undefined; rejected business may go unnoticed | LC-07; EX-13, EX-18; INT-04; LA-TRN-04 |
| G-14 | Policy issuance, delivery and delivery receipts are not described | Lifecycle ends at transmission (except in-force data) | LC-09 |
| G-15 | Sign-in lock-out after repeated failures | Security baseline incomplete | EX-17 |
| G-16 | Effect of product deactivation, restriction or question changes on Pending or in-review transactions | In-flight business may be sold under outdated rules, or blocked | EX-14 |
| G-17 | What happens when a distributor declines a carrier question change | Carrier requirements may not be met | EX-15 |
| G-18 | Sales assistant persona has no defined responsibilities or rights | Role templates incomplete | 04 §2 |
| G-19 | Field-level content of each wizard section, party roles, and form-level validations are not listed (they come from carrier profiles and forms) | Wizard cannot be designed without the pilot carrier's profiles | LA-TXN-02; Q-03 |
| G-20 | The action catalogue is not enumerated (only "edit transaction" is named) | 04 §3 is derived | 04 |
| G-21 | Carrier users' access to distributor transactions, status and reports | Carrier views undefined | 04 §4 |
| G-22 | How IMO/FMO organizations fit the partner and business-unit model | IMO/FMO operations teams cannot be configured with certainty | 04 §2 |
| G-23 | Reviewer segregation (a reviewer reviewing their own case; supervisory hierarchy) | Supervisory control gap | SC-06 |
| G-24 | Meaning of "automatic" product activation | Shelf behaviour unclear | LA-SHF-02 |
| G-25 | Recipients, channels and timing for approval/decline emails and change alerts | Notifications cannot be designed | LA-NTF |
| G-26 | Report definitions (columns, filters, calculations) | Reports cannot be built | LA-RPT |
| G-27 | How restriction levels combine and which wins on conflict | Wrong products could be offered or blocked | BR-RST-04 |
| G-28 | How suitability answer scores aggregate and relate to group thresholds and the case score | Routing to review cannot be implemented deterministically | BR-SUI-05 |
| G-29 | Pass-through token format and which split data arrives with SSO | SSO integration cannot be designed | INT-05 |
| G-30 | Whether LifeAnnx ships baseline state regulatory content (for example replacement forms, best-interest disclosures) or relies entirely on carrier and distributor configuration | Compliance coverage unclear | LC-06 |
| G-31 | Profile purge rules (what is purged, when, and whether purged profiles stay in status history and audit) are named in SPEC FR-11 but not defined | Status history is MVP (DEC-03); purging cannot be built | LA-PRD-09; CAP-2.7 |

## 3. Assumptions (to be confirmed)

| ID | Assumption | Basis | If wrong |
|---|---|---|---|
| A-01 | ~~SPEC *Core* items represent the legacy (AnnuityNet) baseline~~ — **confirmed**: the AnnuityNet4 baseline is SPEC itself (G-01) | Business owner, 2026-10-27 | — |
| A-02 | ~~SPEC defines the functional baseline until DEC-01 is decided~~ — **confirmed by DEC-01 (2026-10-27)**; no longer an assumption | DEC-01 | — |
| A-03 | ~~Transaction state transitions in 07 §2.1 are reconstructed correctly~~ — **confirmed** against the diagram source | SPEC §3.5 diagram source | — |
| A-04 | ~~Entity relationships in 07 §1.6 are read correctly~~ — **checked against the diagram source; three relationships corrected** (07 §1.6) | SPEC §8 diagram source | — |
| A-05 | Default role templates in 04 §4 reflect persona responsibilities | SPEC §2, §4, §5 | Templates change; model (roles from actions) does not |
| A-06 | Example codes and values in SPEC §9 are illustrative only | SPEC §9 presents them as examples | — |
| A-07 | AI parts of US-11 and US-14 are Phase 2 while their non-AI parts are MVP | SPEC §6 and §11 place profile error explanation and restriction drafting in Phase 2 | MVP scope grows (Q-27) |
| A-08 | Pilot: one carrier and one distributor, about 50,000 cases a year | ADD §2 (assumption, "not yet agreed with partners") | Sizing changes |
| A-09 | Pilot partners can exchange data as files | ADD §2 (not yet validated) | Integration approach changes |
| A-10 | U.S.-based business users on desktop browsers; no consumer access | ADD §2; SPEC §4 non-goals | UX and security scope change |
| A-11 | Data stays in U.S. regions | SPEC §10; ADD §2 | Hosting changes |

## 4. Risks

| ID | Risk | Likelihood / impact | Mitigation |
|---|---|---|---|
| R-01 | ~~The two sources describe different products; building before DEC-01 risks building the wrong one~~ — **closed by DEC-01.** Residual risk: until ADD is revised (F-01), readers of ADD may still work to the old scope | Low / Medium | F-01 |
| R-02 | ~~Legacy behaviour not captured because the AnnuityNet guide is missing~~ — **closed**: the guide is SPEC (G-01) | — | — |
| R-03 | DTCC/NSCC and carrier profile file specifications unknown (Q-03, Q-06) | High / High | Engage pilot carrier and DTCC connection owner at start |
| R-04 | Transaction status model unconfirmed (Q-02) | Medium / Medium | Confirm with pilot partners before building Status of Business and reports |
| R-05 | Suitability scoring and restriction precedence undefined (G-27, G-28) — risk of mis-routing reviews or offering disallowed products | Medium / High | Confirm rules with distributor compliance; build rule test sets |
| R-06 | AI in suitability workflows needs counsel review and acceptance in written supervisory procedures | Medium / High | Counsel review before pilot (ADD §14 dependency) |
| R-07 | Pilot partner data late or inconsistent | Medium / High | Synthetic data for build; early data request (ADD §14) |
| R-08 | AI quality below threshold | Medium / Medium | Rule-based fallback; narrower prompts (ADD §14) |
| R-09 | Carrier security review takes months | Medium / High | Start questionnaire early; SOC 2 readiness (ADD §14) |
| R-10 | Model or provider change | Low / Medium | Model gateway and evaluation suite (ADD §14) |
| R-11 | Team unfamiliar with chosen stack | Medium / Medium | Decide D3 on team skills (ADD §14) |
| R-12 | The existing LifeAnnx codebase was built to an earlier brief (case-centric NIGO and best-interest review, life and annuity cases). After DEC-01 its case, review and integration modules do not match the SPEC transaction model | High / Medium | F-02; keep the audit, rules-engine and AI-gateway modules, rework or retire the rest (see [11 §5](11-prioritization.md#5-implementation-context-existing-lifeannx-codebase)) |

## 5. Unresolved business questions

### From SPEC §12 (p.18)

| ID | Question |
|---|---|
| Q-01 | Which maintenance transactions must LifeAnnx support? |
| Q-02 | What are the exact transaction status names after submission (under review, awaiting signature, transmitted)? |
| Q-03 | Which pilot carrier will supply product profiles and forms, and in which file format version? |
| Q-04 | Does the pilot distributor need multiple review stops in the MVP, or is one suitability stop enough? |
| Q-05 | Which e-signature provider, if any, is in scope for the MVP? |
| Q-06 | Will DTCC/NSCC file exchange run directly or through an existing partner connection? |

### Raised by this analysis

| ID | Question |
|---|---|
| Q-20 | ~~In which release are the unscheduled SPEC requirements delivered?~~ **Partly answered by DEC-03 (2026-10-27):** promotion, status history, suitability and disclosure PDFs, attachments and reject handling are MVP. **Still open:** management, carrier and question reports (FR-18), environment change sets (SPEC §7), carrier test sites, signature step (Q-05). |
| Q-21 | What is the business difference between a reviewer **declining** and **closing** a case, and is the rep notified on close? |
| Q-22 | SPEC FR-12 activates products "per environment and correspondent"; SPEC §9 says "per environment and business unit". Which is correct, and how do correspondents relate to partners and business units? |
| Q-23 | Must a transaction be re-validated if it is edited after a passing validation and before submission? |
| Q-24 | Is there a required confirmation-number format (SPEC §9 example: `AX-2026-000418`)? |
| Q-25 | Which attachments are required, and does an incomplete attachment block submission? |
| Q-26 | Which date governs restriction effective dates: validation, signature or submission date? |
| Q-27 | Confirm that the AI parts of US-11 and US-14 are Phase 2 although the stories are in the MVP list. |
| Q-28 | Does a group score "pass" its threshold when it is above it, or at-or-above? |
| Q-29 | How is an Invalid profile corrected (new version, re-upload), and can an Inactive profile be re-activated? |
| Q-30 | What retention period and legal-hold rules apply to transactions, documents, AI outputs and audit records? (ADD recommends 7 years for audit.) |

### From ADD §15

| ID | Question |
|---|---|
| Q-31 | Which cloud and backend language does the Ebix delivery organization support and staff? (D2, D3) |
| Q-32 | Is Amazon Bedrock approved for client data, or must the model provider be different? (D4) |
| Q-33 | Will pilot partners accept a shared multi-tenant database, or require dedicated instances? (D5) |
| Q-34 | ~~What file formats can the pilot carrier and distributor export for cases, status and NIGO returns? (D8)~~ — **superseded by DEC-01**: LifeAnnx does not import cases from another platform; the file questions that remain are Q-03 (carrier profile messages) and Q-06 (DTCC/NSCC) |
| Q-35 | Which licensing data source feeds the can-sell rule? |
| Q-36 | ~~Does the pilot include life cases (and therefore health information), or annuities only?~~ — **answered by DEC-01 for the MVP**: annuities only (fixed and indexed, one carrier); life products are "Later" (SPEC §4, §6) |
| Q-37 | What retention period and legal-hold rules apply to evidence packs and audit records? (see Q-30) |
| Q-38 | Who in the client organizations owns rule content and approves rule changes? |
| Q-39 | Does the distributor's compliance team accept AI-assisted best-interest (suitability) review in its supervisory procedures? |
| Q-40 | How will Ebix take LifeAnnx to market in the U.S. (direct or partner), and does that change hosting or contracting requirements? |
