"""Action catalogue and default role templates.

Source: docs/specification/04-roles-and-permissions.md §3 (actions ACT-01…ACT-26) and §4 (default templates).
SPEC names only "edit transaction"; the rest of the catalogue is [Derived] there. The catalogue is version-controlled
code rather than a table: actions are platform-defined, and firms compose roles from them (SPEC FR-02).

Templates grant every "●" (stated in a source) and "○" (proposed default) cell of the matrix; "?" cells are not
granted. Firms may change any role after seeding.
"""

from dataclasses import dataclass

CARRIER, DISTRIBUTOR, PLATFORM = "carrier", "distributor", "platform"
ALL_TYPES = frozenset({CARRIER, DISTRIBUTOR, PLATFORM})


@dataclass(frozen=True)
class Action:
    code: str
    spec_id: str
    label: str
    area: str
    partner_types: frozenset[str]  # partner types whose roles may include it [Derived: who performs it in SPEC §2]


ACTIONS: list[Action] = [
    Action("status_of_business.view", "ACT-01", "View Status of Business", "Transactions", frozenset({DISTRIBUTOR})),
    Action("transaction.create", "ACT-02", "Create transaction", "Transactions", frozenset({DISTRIBUTOR})),
    Action("transaction.edit", "ACT-03", "Edit transaction", "Transactions", frozenset({DISTRIBUTOR})),
    Action("transaction.delete", "ACT-04", "Delete transaction", "Transactions", frozenset({DISTRIBUTOR})),
    Action("transaction.validate", "ACT-05", "Validate transaction", "Transactions", frozenset({DISTRIBUTOR})),
    Action("transaction.submit", "ACT-06", "Submit transaction", "Transactions", frozenset({DISTRIBUTOR})),
    Action("subsequent_premium.start", "ACT-07", "Start subsequent premium", "Transactions", frozenset({DISTRIBUTOR})),
    Action("attachment.manage", "ACT-08", "Manage attachments", "Transactions", frozenset({DISTRIBUTOR})),
    Action("review.queue", "ACT-09", "Review queue", "Review", frozenset({DISTRIBUTOR})),
    Action("review.decide", "ACT-10", "Review decision", "Review", frozenset({DISTRIBUTOR})),
    Action("profile.upload", "ACT-11", "Upload profile message", "Products", frozenset({CARRIER})),
    Action("profile.activate", "ACT-12", "Activate product profile", "Products", frozenset({CARRIER})),
    Action("profile.promote", "ACT-13", "Promote profile", "Products", frozenset({CARRIER})),
    Action("carrier_question.manage", "ACT-14", "Manage carrier questions", "Products", frozenset({CARRIER})),
    Action("forms.manage", "ACT-15", "Manage forms", "Products", frozenset({CARRIER})),
    Action("shelf.manage", "ACT-16", "Manage product shelf", "Configuration", frozenset({DISTRIBUTOR})),
    Action("restriction.manage", "ACT-17", "Manage restrictions", "Configuration", frozenset({DISTRIBUTOR})),
    Action("suitability.manage", "ACT-18", "Manage suitability questions and review stops", "Configuration",
           frozenset({DISTRIBUTOR})),
    Action("carrier_question.approve", "ACT-19", "Approve carrier question changes", "Configuration",
           frozenset({DISTRIBUTOR})),
    Action("mapping.manage", "ACT-20", "Manage question mappings", "Configuration", frozenset({DISTRIBUTOR})),
    Action("organization.manage", "ACT-21", "Administer users and hierarchy", "Administration", ALL_TYPES),
    Action("report.run", "ACT-22", "Run reports", "Administration", ALL_TYPES),
    Action("audit.view", "ACT-23", "Audit", "Administration", ALL_TYPES),
    Action("ai.request", "ACT-24", "Request AI assistance", "AI", ALL_TYPES),
    Action("ai.dispose", "ACT-25", "Accept or dismiss AI output", "AI", ALL_TYPES),
    Action("platform.operate", "ACT-26", "Operate platform", "Administration", frozenset({PLATFORM})),
]
ACTION_BY_CODE = {a.code: a for a in ACTIONS}


@dataclass(frozen=True)
class RoleTemplate:
    name: str
    partner_type: str
    actions: tuple[str, ...]
    description: str


ROLE_TEMPLATES: list[RoleTemplate] = [
    RoleTemplate("Sales rep", DISTRIBUTOR, (
        "status_of_business.view", "transaction.create", "transaction.edit", "transaction.delete",
        "transaction.validate", "transaction.submit", "subsequent_premium.start", "attachment.manage", "ai.request",
        "ai.dispose"), "Enters new applications and additional premiums; validates and submits"),
    RoleTemplate("Reviewer", DISTRIBUTOR, (
        "status_of_business.view", "review.queue", "review.decide", "ai.request", "ai.dispose"),
        "Reviews transactions at review stops; approves, declines or closes"),
    RoleTemplate("Firm administrator", DISTRIBUTOR, (
        "status_of_business.view", "shelf.manage", "restriction.manage", "suitability.manage",
        "carrier_question.approve", "mapping.manage", "organization.manage", "report.run", "audit.view"),
        "Manages users, roles, business units, products and configuration for the firm"),
    RoleTemplate("Distributor product administrator", DISTRIBUTOR, (
        "shelf.manage", "carrier_question.approve", "mapping.manage", "ai.request", "ai.dispose"),
        "Switches products on per environment; approves carrier question changes; confirms mappings"),
    RoleTemplate("Compliance administrator", DISTRIBUTOR, (
        "status_of_business.view", "restriction.manage", "suitability.manage", "report.run", "audit.view",
        "ai.request", "ai.dispose"), "Sets restrictions and scored suitability questions"),
    RoleTemplate("Operations analyst", DISTRIBUTOR, ("status_of_business.view", "report.run"),
                 "Runs pending and transmitted business reports"),
    RoleTemplate("Auditor", DISTRIBUTOR, ("audit.view",), "Exports the complete history of decisions"),
    RoleTemplate("Carrier product analyst", CARRIER, (
        "profile.upload", "profile.activate", "profile.promote", "carrier_question.manage", "ai.request",
        "ai.dispose"), "Loads product profiles, reads validation errors, schedules activation"),
    RoleTemplate("Carrier forms administrator", CARRIER, ("forms.manage",), "Uploads and activates forms"),
    RoleTemplate("Carrier administrator", CARRIER, ("organization.manage", "audit.view"),
                 "Manages the carrier's users, roles and business units [Derived]"),
    RoleTemplate("Platform operator", PLATFORM, ("organization.manage", "report.run", "audit.view",
                                                 "platform.operate"),
                 "Runs the platform, environments, message processing, transmission and reports"),
]
