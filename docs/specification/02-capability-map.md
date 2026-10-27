# 02 · Business capability map

Release column follows SPEC §6 (p.11). "Unassigned" means the capability is required by SPEC but SPEC §6 does not
place it in a release; each one is listed in 10 (question Q-20) for a decision. Labels are explained in
[01 §2](01-sources-and-scope.md#2-labelling-conventions).

```mermaid
flowchart TB
  subgraph SETUP[Set up before any sale]
    C1[CAP-1 Access and organization]
    C2[CAP-2 Carrier product onboarding]
    C3[CAP-3 Distributor shelf and rules]
  end
  subgraph SELL[Sell each transaction]
    C4[CAP-4 Transaction capture]
    C5[CAP-5 Validation and submission]
    C6[CAP-6 Review and supervision]
    C7[CAP-7 Documents]
    C8[CAP-8 Transmission and in-force data]
  end
  subgraph GOVERN[Report and govern]
    C9[CAP-9 Status of Business]
    C10[CAP-10 Reports and notifications]
    C11[CAP-11 Audit and governance]
  end
  C12[CAP-12 AI assistance - proposed]
  C13[CAP-13 Environments and platform operations]
  C1 --> C4
  C2 --> C3 --> C4 --> C5 --> C6 --> C8
  C5 --> C7
  C4 & C5 & C6 & C8 --> C9
  C9 --> C10
  C5 -.explains.-> C12
  C6 -.documentation review.-> C12
  C2 & C3 -.config assistants.-> C12
  C13 --> C2 & C3
```

*Plain English:* access, carrier products and distributor rules are set up first; each sale is captured, validated,
reviewed and transmitted; status, reports and the audit log read everything. AI attaches to validation, review and
configuration but never decides. (SPEC §3.2, p.3; §11, p.17.)

## CAP-1 Access and organization

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-1.1 | Manual sign-in with partner code, user ID and password; password reset by emailed link | Existing | `[Core]` | SPEC FR-01, §10 | MVP |
| CAP-1.2 | SSO (SAML) and pass-through authentication | Existing | `[Core]` | SPEC FR-01, US-01, §10 | MVP |
| CAP-1.3 | OIDC SSO and MFA by default; manual login only where SSO is unavailable | New | `[Proposed]` | SPEC §10 | MVP (security floor) |
| CAP-1.4 | Session idle timeout configurable per firm; wizard progress saving | Existing | `[Core]` | SPEC FR-01, §10 | MVP |
| CAP-1.5 | Business-unit hierarchy with unlimited levels | Existing | `[Core]` | SPEC FR-02 | MVP |
| CAP-1.6 | Roles composed of actions; one role across units or a role per unit | Existing | `[Core]` | SPEC FR-02, US-02 | MVP |
| CAP-1.7 | User, role and business-unit administration | Existing | `[Core]` | SPEC §2 flow 7, §9 | MVP |
| CAP-1.8 | Authorization enforced in API and database (row-level security by partner) | New | `[Proposed]` | SPEC §10 | MVP |

## CAP-2 Carrier product onboarding

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-2.1 | Upload profile message file (product and distributor profiles) | Existing | `[Core]` | SPEC §3.4, FR-11, US-11 | MVP |
| CAP-2.2 | Parse message into product and distributor profiles | Existing | `[Core]` | SPEC §3.4 step 2.2 | MVP |
| CAP-2.3 | Validate schema and business rules; show message and profile status with error counts | Existing | `[Core]` | SPEC §3.4 step 2.3, US-11 | MVP |
| CAP-2.4 | Deploy and bind product profiles to distributor profiles | Existing | `[Core]` | SPEC §3.4 step 2.4 | MVP |
| CAP-2.5 | Activate now or on a schedule; show what blocks activation | Existing | `[Core]` | SPEC §3.4 step 2.5, US-12 | MVP |
| CAP-2.6 | Promote profiles to the next environment | Existing | `[Core]` | SPEC §3.4 step 2.6, FR-11 | MVP (DEC-03) |
| CAP-2.7 | Profile status history and purge rules | Existing | `[Core]` (purge rules undefined — G-31) | SPEC FR-11 | MVP (DEC-03) — status history; purge rules once defined |
| CAP-2.8 | Forms: upload form fragments and form definitions; schedule and activate | Existing | `[Core]` | SPEC FR-14 | Phase 2 |
| CAP-2.9 | Carrier questions: fields on/off and required; custom questions with conditions; environment sync | Existing | `[Core]` | SPEC FR-15 | Phase 2 |
| CAP-2.10 | Carrier test sites | Existing | `[Core]` (mentioned only) | SPEC §2 actors, §10 | Unassigned |

## CAP-3 Distributor shelf and rules

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-3.1 | Switch products on or off per environment and correspondent, automatically or manually | Existing | `[Core]` | SPEC FR-12, US-13 | MVP |
| CAP-3.2 | Restrictions: availability by transaction type and state; cross-product, carrier and product restrictions | Existing | `[Core]` | SPEC FR-13, US-14 | MVP |
| CAP-3.3 | Effective-restriction view with inherited levels; restriction history and export | Existing | `[Core]` | SPEC FR-13, US-14, §9 | MVP |
| CAP-3.4 | Distributor suitability questions: conditions, answer scores, AutoFail and Warning flags, groups, history | Existing | `[Core]` | SPEC FR-16, US-17 | MVP |
| CAP-3.5 | Review stops: one stop (MVP); multiple stops | Existing | `[Core]` | SPEC §2 flow 2, §6 | MVP (one) · Phase 2 (multiple) |
| CAP-3.6 | Approve or decline carrier question changes; optional auto-approval | Existing | `[Core]` | SPEC FR-15, US-15 | Phase 2 |
| CAP-3.7 | Map carrier questions to distributor named items | Existing | `[Core]` | SPEC FR-17, US-16 | Phase 2 |

## CAP-4 Transaction capture

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-4.1 | Select state, carrier, transaction type and product (only sellable products listed) | Existing | `[Core]` | SPEC §3.3 step 4.1, US-04 | MVP |
| CAP-4.2 | New-application wizard (plan, features, parties, payments including 1035 and replacement, allocations and programs, payout, authorizations, client questions, producer and splits) | Existing | `[Core]` | SPEC FR-04, §3.3 steps 4.2–4.3 | MVP (one carrier's fixed and indexed annuities) |
| CAP-4.3 | Answer carrier and firm questions with display and required conditions | Existing | `[Core]` | SPEC §3.3 step 4.3, §8 | MVP |
| CAP-4.4 | Subsequent (additional) premium from the in-force contract list, prefilled | Existing | `[Core]` | SPEC FR-09, US-19 | Phase 2 |
| CAP-4.5 | Maintenance transactions on in-force contracts | Existing | `[TBD]` | SPEC FR-10, §12 | Future |
| CAP-4.6 | Variable annuities; life products | New | `[Core]` scope note | SPEC §6 | Future |

## CAP-5 Validation and submission

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-5.1 | Apply carrier product rules (from product profiles) | Existing | `[Core]` | SPEC §3.3 step 5.1, FR-05 | MVP |
| CAP-5.2 | Apply firm restrictions | Existing | `[Core]` | SPEC §3.3 step 5.2, FR-05 | MVP |
| CAP-5.3 | Score suitability and check stop conditions | Existing | `[Core]` | SPEC §3.3 step 5.3, FR-16, US-17 | MVP |
| CAP-5.4 | Errors and warnings with field link and source | Existing | `[Core]` | SPEC FR-05, US-05, §9 | MVP |
| CAP-5.5 | Submission with unique confirmation number, edit lock and workflow routing (review, signature or transmission) | Existing | `[Core]` | SPEC FR-06, US-07, §3.3 step 7.1 | MVP (signature step `[TBD]`) |

## CAP-6 Review and supervision

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-6.1 | Route cases to a review stop by suitability score and conditions | Existing | `[Core]` | SPEC FR-07, US-08, US-17 | MVP |
| CAP-6.2 | Review queue; read-only case view | Existing | `[Core]` | SPEC FR-07, §9 | MVP |
| CAP-6.3 | Approve, decline or close with comments (≤ 8,000 characters) | Existing | `[Core]` | SPEC FR-07, US-10 | MVP |
| CAP-6.4 | Declined cases return to the rep for editing | Existing | `[Core]` | SPEC §2 flow 5, US-10 | MVP |

## CAP-7 Documents

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-7.1 | Pre-filled application PDF | Existing | `[Core]` | SPEC FR-08 | MVP |
| CAP-7.2 | Transaction detail report | Existing | `[Core]` | SPEC FR-08 | MVP |
| CAP-7.3 | Pre-filled suitability and disclosure PDFs | Existing | `[Core]` | SPEC FR-08 | MVP (DEC-03) |
| CAP-7.4 | Attachments with completion status | Existing | `[Core]` | SPEC FR-08, §9 | MVP (DEC-03) |
| CAP-7.5 | E-signature | — | `[TBD]` | SPEC §12 | Unassigned |

## CAP-8 Transmission and in-force data

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-8.1 | Transmit applications (and subsequent premiums) to carriers through DTCC/NSCC file exchange | Existing | `[Core]` | SPEC §2, §3.1, §3.3 step 7.1, §9 | MVP (applications) · Phase 2 (subsequent premium) |
| CAP-8.2 | Receive positions and valuations into the in-force contract store | Existing | `[Core]` | SPEC §3.1, §8 | Phase 2 (needed for CAP-4.4) |
| CAP-8.3 | Receive rejects and make rejected business visible | Existing | `[Core]` (handling undefined — G-13) | SPEC §3.1 | MVP (DEC-03) |

## CAP-9 Status of Business

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-9.1 | Filterable, sortable case list limited by hierarchy and role; persistent column settings | Existing | `[Core]` | SPEC FR-03, US-03 | MVP |
| CAP-9.2 | Actions offered by role and status | Existing | `[Core]` | SPEC FR-03 | MVP |

## CAP-10 Reports and notifications

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-10.1 | Operations and compliance-threshold reports with export | Existing | `[Core]` | SPEC FR-18, US-18 | Phase 2 |
| CAP-10.2 | Management, carrier and question reports | Existing | `[Core]` | SPEC FR-18 | Unassigned |
| CAP-10.3 | Custom reports | Existing | `[Core]` | SPEC FR-18 | Future |
| CAP-10.4 | Review-stop emails (arrival, approval, decline) | Existing | `[Core]` | SPEC §2 flow 6, FR-19, US-08 | MVP |
| CAP-10.5 | Alerts: product, question and restriction changes; pending reviews | Existing | `[Core]` | SPEC §2 flow 6, FR-19 | MVP |

## CAP-11 Audit and governance

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-11.1 | Change history per configuration area (restrictions, questions) | Existing | `[Core]` | SPEC §10 baseline | MVP |
| CAP-11.2 | Single hash-chained audit log of configuration changes, transaction actions, AI outputs and decisions; export and integrity verification | New | `[Proposed]` | SPEC FR-21, US-20, §8, §10 | MVP |

## CAP-12 AI assistance (all proposed; none decide)

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-12.1 | NIGO explanation of validation results (fix list, owner, draft client note) | AI | `[Proposed]` | SPEC FR-20, US-06, §11 | MVP |
| CAP-12.2 | Suitability documentation review (quality rating, gaps, questions; no verdict) | AI | `[Proposed]` | SPEC FR-20, US-09, §11 | MVP |
| CAP-12.3 | Profile error explainer and activation dependency check | AI | `[Proposed]` | SPEC FR-20, US-11, US-12, §11 | Phase 2 |
| CAP-12.4 | Restriction drafter and conflict check | AI | `[Proposed]` | SPEC FR-20, US-14, §11 | Phase 2 |
| CAP-12.5 | Semantic question mapper with confidence | AI | `[Proposed]` | SPEC FR-20, US-16, §11 | Phase 2 |
| CAP-12.6 | Conversational analytics; in-force insights | AI | `[Proposed]` (named only) | SPEC §6 | Future |

## CAP-13 Environments and platform operations

| ID | Capability | Origin | Evidence | Source | Release |
|---|---|---|---|---|---|
| CAP-13.1 | Test, pre-production and production environments | Existing | `[Core]` | SPEC §10 | MVP |
| CAP-13.2 | Versioned change sets promoted between environments by approval (replaces separate promote, upload, sync and re-activation steps) | New | `[Proposed]` | SPEC §7 decisions table | Unassigned |
| CAP-13.3 | Platform operator runs environments, message processing, transmission and reports | Existing | `[Core]` | SPEC §2 actors | MVP |

## ADD-sourced capabilities — out of scope (DEC-01)

DEC-01 (2026-10-27) adopted SPEC's product scope. These capabilities appear only in ADD and are **out of scope**.
They are kept for reference; any of them needs a change request to come back. CAP-A.7 relates to the open lifecycle
gap G-11 (producer licensing), which remains a question.

| ID | Capability | Origin | Evidence | Source | Conflict with SPEC |
|---|---|---|---|---|---|
| CAP-A.1 | Readiness check on cases received from an external e-app/order-entry platform; readiness score; fix tasks | New | `[ADD]` | ADD §1, §3, §7 | SPEC performs validation inside its own order entry |
| CAP-A.2 | Case timeline merged from carrier new-business and transfer-network status files; requirements with service levels | New | `[ADD]` | ADD §3, §6, §7 | SPEC tracks status of its own transactions only; no requirement tracking |
| CAP-A.3 | Best-interest record with completeness checks, reviewer decision with override reason, PDF evidence pack | New | `[ADD]` | ADD §3, §7 | SPEC reviews suitability through distributor questions and review stops |
| CAP-A.4 | AI status summary and client update draft | AI | `[ADD]` | ADD §8 | Not in SPEC |
| CAP-A.5 | Read-only case copilot with cited records | AI | `[ADD]` | ADD §1, §8 | Not in SPEC |
| CAP-A.6 | Knowledge base of rule text and firm supervisory policy (retrieval) | AI | `[ADD]` | ADD §5 L2, §8 | Not in SPEC |
| CAP-A.7 | Producer licensing and appointment data feed ("can-sell" rule) | New | `[ADD]` | ADD §3, §15 | SPEC has no licensing capability |
| CAP-A.8 | Document intelligence (extraction with confidence) | AI | `[ADD]` Release 2 | ADD §3 | Not in SPEC |
| CAP-A.9 | Policy-servicing request intake and validation | New | `[ADD]` Release 2 | ADD §3 | SPEC: maintenance `[TBD]`, policy admin non-goal |
