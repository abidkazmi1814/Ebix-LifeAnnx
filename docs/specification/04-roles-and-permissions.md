# 04 · Users, roles and permissions

## 1. Authorization model (documented)

- **Roles are built from actions.** A firm administrator composes roles from a catalogue of actions; a user can hold
  one role across business units or a different role per business unit (SPEC FR-02, US-02; §8 tables ROLE, ACTION,
  USER_ROLE).
- **Visibility follows the business-unit hierarchy** (unlimited levels). A user sees only cases in their scope
  (SPEC FR-02, FR-03, US-03; §10 "visibility by business-unit hierarchy").
- **Enforcement is server-side.** A role without an action shows no control for it **and** the API rejects the
  request with HTTP 403 (US-02). Authorization is enforced in the API and in the database by partner row-level
  security (SPEC §10, `[Proposed]`).
- **Partner isolation.** Every partner-owned table carries `partner_id` (SPEC §8). Partners are carriers or
  distributors.
- **Actions shown by role and status.** The case list and case view offer only the actions the user's role allows
  for the transaction's current status (SPEC FR-03).

Because roles are configurable, the matrix in section 4 is a set of **default role templates**, not fixed roles.
The action catalogue itself is not enumerated in the sources (only "edit transaction" is named, US-02); the
catalogue below is `[Derived]` from the functional requirements and must be confirmed (G-20).

## 2. Actors and personas

| Actor / persona | Organization | Responsibilities in the sources | Source |
|---|---|---|---|
| **Sales rep** | Distributor | Licensed representative; enters new applications, additional premiums and maintenance transactions; validates and submits; requests AI NIGO explanation | SPEC §2, §4 personas, US-03–US-07, US-19 |
| **Sales assistant** | Distributor | Listed as a persona only; responsibilities and rights not defined | SPEC §4 personas · G-18 |
| **Reviewer** | Distributor | Reviews transactions at suitability or work stops; approves, declines or closes; requests AI documentation review | SPEC §2, US-08–US-10 |
| **Firm administrator / workspace administrator** | Distributor (also carrier, `[Derived]`) | Manages users, roles, business units, products and configuration for the firm | SPEC §2, US-02 |
| **Distributor product administrator** | Distributor | Switches products on per environment; approves carrier question changes; confirms question mappings | SPEC §4 personas, US-13, US-15, US-16 |
| **Compliance administrator** | Distributor | Sets restrictions; configures scored suitability questions with stop flags; approves AI-drafted restrictions | SPEC US-14, US-17 |
| **Operations analyst** | Distributor (`[Derived]`) | Runs pending and transmitted business reports | SPEC §4 personas, US-18 |
| **Auditor** | Distributor or platform (`[Gap]`) | Exports the complete history of decisions | SPEC US-20 |
| **Carrier product and implementation analyst** | Carrier | Loads product profiles, reads validation errors, schedules activation, tests on carrier test sites | SPEC §2, §4 personas, US-11, US-12 |
| **Carrier forms administrator** | Carrier | Persona listed; forms upload is FR-14 | SPEC §4 personas, FR-14 |
| **Platform operator (LifeAnnx)** | LifeAnnx | Runs the platform, environments, message processing, transmission and reports | SPEC §2 |
| **DTCC / NSCC** | External | Exchanges application, subsequent-premium and position data | SPEC §2 |
| **Distributor identity system** | External | Provides SSO or pass-through identity, user and split data | SPEC §3.1 |

### Roles named in the request mapped to source actors

| Requested role | Source actor(s) | Coverage |
|---|---|---|
| Advisors | Sales rep | Covered |
| Distributors | Distributor partner (broker-dealer, bank, correspondent) and its administrators | Covered |
| IMO/FMO operations teams | Not named in SPEC (ADD's "IMO, BGA and broker-dealer case managers" role belongs to the out-of-scope ADD product, DEC-01). Closest SPEC personas: operations analyst, sales assistant | **Gap G-22** — how an IMO/FMO fits the partner and business-unit model (for example as a correspondent or a business unit) is not defined |
| Carrier users | Carrier product and implementation analyst, carrier forms administrator (ADD's carrier new-business processors are out of scope, DEC-01) | Partly covered; carrier visibility of distributor transactions is not defined (G-21) |
| Compliance reviewers | Reviewer; compliance administrator | Covered |
| Administrators | Firm/workspace administrator; distributor product administrator; platform operator | Covered |

## 3. Action catalogue `[Derived]`

| ID | Action | Grants | Requirement |
|---|---|---|---|
| ACT-01 | View Status of Business | See case list and case details within business-unit scope | LA-SOB-01 |
| ACT-02 | Create transaction | Start a new application | LA-TXN-01 |
| ACT-03 | Edit transaction | Change a Pending (or declined) transaction — named in US-02 | LA-TXN-05 |
| ACT-04 | Delete transaction | Delete a Pending transaction | LA-TXN-06 |
| ACT-05 | Validate transaction | Run validation | LA-VAL-01 |
| ACT-06 | Submit transaction | Submit after a passing validation | LA-SUB-01 |
| ACT-07 | Start subsequent premium | Start an additional premium from the in-force list (Phase 2) | LA-TXN-07 |
| ACT-08 | Manage attachments | Upload attachments; view documents | LA-DOC-04 |
| ACT-09 | Review queue | See the review queue for assigned stops | LA-REV-01 |
| ACT-10 | Review decision | Approve, decline or close with comments | LA-REV-03 |
| ACT-11 | Upload profile message | Upload and process carrier profile messages | LA-PRD-01 |
| ACT-12 | Activate product profile | Activate now or schedule | LA-PRD-06 |
| ACT-13 | Promote profile | Promote to the next environment | LA-PRD-07 |
| ACT-14 | Manage carrier questions | Carrier-side question fields and custom questions (Phase 2) | LA-QST-01 |
| ACT-15 | Manage forms | Upload, schedule and activate forms (Phase 2) | LA-DOC-05 |
| ACT-16 | Manage product shelf | Switch products on/off per environment and correspondent | LA-SHF-01 |
| ACT-17 | Manage restrictions | Create and change restrictions; view history; export | LA-RST-01 |
| ACT-18 | Manage suitability questions and review stops | Distributor questions, scores, flags, groups, stops | LA-QST-05 |
| ACT-19 | Approve carrier question changes | Approve or decline; set auto-approval (Phase 2) | LA-QST-03 |
| ACT-20 | Manage question mappings | Confirm or remove named-item mappings (Phase 2) | LA-MAP-01 |
| ACT-21 | Administer users and hierarchy | Users, roles, business units, firm settings (idle timeout) | LA-ACC-06…09 |
| ACT-22 | Run reports | Run and export reports | LA-RPT-01 |
| ACT-23 | Audit | View, export and verify the audit log | LA-AUD-02 |
| ACT-24 | Request AI assistance | Ask for any AI function the user's other rights cover | LA-AI-01…05 |
| ACT-25 | Accept or dismiss AI output | Record disposition of an AI output | LA-AI-06 |
| ACT-26 | Operate platform | Monitor message processing and transmission (platform operator only) | LA-ADM-01 |

## 4. Default role templates (permissions matrix)

Legend: **●** responsibility stated in a source (cited in section 2) · **○** proposed default needed for that
responsibility `[Derived]` — confirm · **—** not granted by default · **?** not defined in the sources.

| Action | Sales rep | Sales assistant | Reviewer | Firm admin | Distributor product admin | Compliance admin | Operations analyst | Auditor | Carrier analyst | Carrier forms admin | Platform operator |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ACT-01 Status of Business | ● | ? | ○ | ○ | — | ○ | ○ | — | ? | — | ○ |
| ACT-02 Create transaction | ● | ? | — | — | — | — | — | — | — | — | — |
| ACT-03 Edit transaction | ● | ? | — (US-02) | — | — | — | — | — | — | — | — |
| ACT-04 Delete transaction | ○ | ? | — | — | — | — | — | — | — | — | — |
| ACT-05 Validate | ● | ? | — | — | — | — | — | — | — | — | — |
| ACT-06 Submit | ● | ? | — | — | — | — | — | — | — | — | — |
| ACT-07 Subsequent premium | ● | ? | — | — | — | — | — | — | — | — | — |
| ACT-08 Attachments | ○ | ? | ○ (view) | — | — | — | — | — | — | — | — |
| ACT-09 Review queue | — | — | ● | — | — | — | — | — | — | — | — |
| ACT-10 Review decision | — | — | ● | — | — | — | — | — | — | — | — |
| ACT-11 Upload profile message | — | — | — | — | — | — | — | — | ● | — | ○ |
| ACT-12 Activate profile | — | — | — | — | — | — | — | — | ● | — | ? |
| ACT-13 Promote profile | — | — | — | — | — | — | — | — | ○ | — | ? |
| ACT-14 Carrier questions | — | — | — | — | — | — | — | — | ○ | — | — |
| ACT-15 Forms | — | — | — | — | — | — | — | — | — | ● | — |
| ACT-16 Product shelf | — | — | — | ○ | ● | — | — | — | — | — | — |
| ACT-17 Restrictions | — | — | — | ○ | — | ● | — | — | — | — | — |
| ACT-18 Suitability questions and stops | — | — | — | ○ | — | ● | — | — | — | — | — |
| ACT-19 Approve carrier question changes | — | — | — | ○ | ● | — | — | — | — | — | — |
| ACT-20 Question mappings | — | — | — | ○ | ● | — | — | — | — | — | — |
| ACT-21 Users and hierarchy | — | — | — | ● | — | — | — | — | — | — | ○ |
| ACT-22 Reports | — | — | — | ○ | — | ○ | ● | — | ? | — | ● |
| ACT-23 Audit | — | — | — | ○ | — | ○ | — | ● | — | — | ○ |
| ACT-24 Request AI | ● (NIGO) | ? | ● (review) | — | ● (mapping) | ● (restrictions) | — | — | ● (profile errors) | — | — |
| ACT-25 Accept/dismiss AI | ● | ? | ● | — | ● | ● | — | — | ● | — | — |
| ACT-26 Operate platform | — | — | — | — | — | — | — | — | — | — | ● |

Notes:

1. Firm administrators manage "users, roles, business units, products and configuration" (SPEC §2); whether that
   includes compliance-owned restrictions and questions by default is a firm decision — hence ○.
2. US-02's example ("give reviewers only review rights") is the basis for reviewers having no edit action.
3. Carrier users' access to distributor transactions, reports and status is not defined (G-21) — hence ?.

## 5. Scoping and segregation rules

| ID | Rule | Source |
|---|---|---|
| SC-01 | A user sees only transactions in business units within their scope; scope follows the hierarchy downward `[Derived: direction of inheritance to confirm]` | SPEC FR-03, US-03, §10 |
| SC-02 | Partner data is isolated by `partner_id`; one partner never reads another partner's rows | SPEC §8, §10 |
| SC-03 | A user may hold different roles in different business units | SPEC FR-02 |
| SC-04 | Product activation is per environment and per correspondent | SPEC FR-12 |
| SC-05 | Environments are separate; separate accounts per environment | SPEC §10 |
| SC-06 | Whether a reviewer may review a case they submitted, and whether the submitting rep's manager reviews it, is not defined | G-23 |
