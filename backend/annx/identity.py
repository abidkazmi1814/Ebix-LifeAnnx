"""Annx principal: LifeAnnx bearer-key authentication (reused) plus Annx partner, roles and business-unit scope.

Authorization is by action (SPEC FR-02): a user holds roles, each composed of actions, either across all business
units or in one unit — which then covers that unit and every unit below it (SPEC FR-03 "limited by hierarchy").
"""

from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.organization.models import BusinessUnit, PartnerProfile, RoleAction, UserProfile, UserRole
from app.core.deps import get_db
from app.core.errors import PermissionDenied
from app.modules.identity.deps import get_principal
from app.modules.identity.permissions import Principal


@dataclass(frozen=True)
class Grant:
    action: str
    unit_id: str | None  # None = all business units


@dataclass(frozen=True)
class AnnxPrincipal:
    tenant_id: str
    user_id: str
    name: str
    partner_type: str
    partner_code: str
    persona: str = ""
    home_unit_id: str | None = None
    grants: tuple[Grant, ...] = ()
    children: dict[str, list[str]] = field(default_factory=dict, compare=False)

    @property
    def actions(self) -> list[str]:
        return sorted({g.action for g in self.grants})

    def subtree(self, unit_id: str) -> set[str]:
        out, stack = set(), [unit_id]
        while stack:
            u = stack.pop()
            if u not in out:
                out.add(u)
                stack.extend(self.children.get(u, []))
        return out

    def units_for(self, action: str) -> set[str] | None:
        """Business units where the action is allowed; None means every unit; empty set means nowhere."""
        units: set[str] = set()
        for g in self.grants:
            if g.action != action:
                continue
            if g.unit_id is None:
                return None
            units |= self.subtree(g.unit_id)
        return units

    def can(self, action: str, unit_id: str | None = None) -> bool:
        scope = self.units_for(action)
        if scope is None:
            return True
        return bool(scope) if unit_id is None else unit_id in scope


def load_principal(db: Session, principal: Principal) -> AnnxPrincipal:
    profile = db.scalar(select(PartnerProfile).where(PartnerProfile.tenant_id == principal.tenant_id))
    if profile is None:
        # A LifeAnnx tenant that was never set up as an Annx partner cannot use Annx.
        raise PermissionDenied("this organization is not set up as an Annx partner")
    tid = principal.tenant_id
    user_profile = db.scalar(select(UserProfile).where(UserProfile.tenant_id == tid,
                                                       UserProfile.user_id == principal.user_id))
    rows = db.execute(
        select(RoleAction.action, UserRole.business_unit_id)
        .join(UserRole, (UserRole.role_id == RoleAction.role_id) & (UserRole.tenant_id == RoleAction.tenant_id))
        .where(UserRole.tenant_id == tid, UserRole.user_id == principal.user_id)
    ).all()
    children: dict[str, list[str]] = defaultdict(list)
    for uid, parent in db.execute(select(BusinessUnit.id, BusinessUnit.parent_id).where(BusinessUnit.tenant_id == tid)):
        if parent:
            children[parent].append(uid)
    return AnnxPrincipal(
        tenant_id=tid,
        user_id=principal.user_id,
        name=principal.name,
        partner_type=profile.partner_type,
        partner_code=profile.partner_code,
        persona=user_profile.persona if user_profile else "",
        home_unit_id=user_profile.home_unit_id if user_profile else None,
        grants=tuple(sorted({Grant(a, u) for a, u in rows}, key=lambda g: (g.action, g.unit_id or ""))),
        children=dict(children),
    )


def get_annx_principal(
    principal: Principal = Depends(get_principal), db: Session = Depends(get_db)
) -> AnnxPrincipal:
    return load_principal(db, principal)


def require_action(action: str) -> Callable[..., AnnxPrincipal]:
    """Dependency: the user must hold the action in at least one business unit (unit checks happen per record)."""

    def _dep(principal: AnnxPrincipal = Depends(get_annx_principal)) -> AnnxPrincipal:
        if not principal.can(action):
            raise PermissionDenied(f"this action requires the '{action}' permission")
        return principal

    return _dep
