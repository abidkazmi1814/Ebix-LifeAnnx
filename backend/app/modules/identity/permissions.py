from dataclasses import dataclass
from enum import StrEnum


class Role(StrEnum):
    ADVISOR = "advisor"
    CASE_MANAGER = "case_manager"
    REVIEWER = "reviewer"
    ADMIN = "admin"


class Perm(StrEnum):
    CASE_READ = "case:read"  # advisors are further limited to their own cases
    CASE_READ_ALL = "case:read_all"
    CASE_EDIT = "case:edit"
    CASE_SUBMIT = "case:submit"
    CASE_SUBMIT_OVERRIDE = "case:submit_override"
    TASK_MANAGE = "task:manage"
    RULES_RUN = "rules:run"
    RULESET_VIEW = "ruleset:view"
    RULESET_MANAGE = "ruleset:manage"
    REVIEW_EDIT = "review:edit"
    REVIEW_DECIDE = "review:decide"
    AI_REQUEST = "ai:request"
    AI_DISPOSE = "ai:dispose"
    INTEGRATION_WRITE = "integration:write"
    AUDIT_READ = "audit:read"
    USER_READ = "user:read"


_A, _CM, _R, _AD = Role.ADVISOR, Role.CASE_MANAGER, Role.REVIEWER, Role.ADMIN

ROLE_PERMISSIONS: dict[Role, frozenset[Perm]] = {
    _A: frozenset(
        {
            Perm.CASE_READ, Perm.CASE_EDIT, Perm.CASE_SUBMIT, Perm.TASK_MANAGE, Perm.RULES_RUN,
            Perm.REVIEW_EDIT, Perm.AI_REQUEST, Perm.AI_DISPOSE,
        }
    ),
    _CM: frozenset(
        {
            Perm.CASE_READ, Perm.CASE_READ_ALL, Perm.CASE_EDIT, Perm.CASE_SUBMIT, Perm.CASE_SUBMIT_OVERRIDE,
            Perm.TASK_MANAGE, Perm.RULES_RUN, Perm.RULESET_VIEW, Perm.REVIEW_EDIT, Perm.AI_REQUEST,
            Perm.AI_DISPOSE,
        }
    ),
    _R: frozenset(
        {
            Perm.CASE_READ, Perm.CASE_READ_ALL, Perm.RULES_RUN, Perm.RULESET_VIEW, Perm.REVIEW_DECIDE,
            Perm.AI_REQUEST, Perm.AI_DISPOSE, Perm.AUDIT_READ,
        }
    ),
    # Administrators hold every permission (user decision 2026-10-28: full administrative access for inspection,
    # QA and support). Separation of duties still applies to them in the services: a rule set is activated by a
    # different admin than its creator (four-eyes), and nobody decides a review they submitted.
    _AD: frozenset(Perm),
}


@dataclass(frozen=True)
class Principal:
    tenant_id: str
    user_id: str
    role: Role
    name: str

    def has(self, perm: Perm) -> bool:
        return perm in ROLE_PERMISSIONS[self.role]

    @property
    def is_advisor(self) -> bool:
        return self.role == Role.ADVISOR
