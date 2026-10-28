"""Organization service: business units, roles composed of actions, users and role assignments.

Every change is tenant-scoped and written to the hash-chained audit log in the same transaction.
"""

from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.catalog import ACTION_BY_CODE
from annx.organization.models import BusinessUnit, Role, RoleAction, UserProfile, UserRole
from annx.platform import access as business_access
from annx.platform.access import Business
from app.core.db import get_scoped
from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity import service as identity
from app.modules.identity.models import User
from app.modules.identity.permissions import Role as LifeAnnxRole

ADMIN_ACTION = "organization.manage"
ALL_UNITS = "All business units"


def _audit(db: Session, p: AnnxPrincipal, action: str, entity_type: str, entity_id: str, payload: dict) -> None:
    audit.record(db, tenant_id=p.tenant_id, action=action, entity_type=entity_type, entity_id=entity_id,
                 payload=payload, actor_id=p.user_id)


# ---------------------------------------------------------------------------- business units


def units(db: Session, tenant_id: str) -> list[dict]:
    """All units in tree order with depth and path."""
    rows = list(db.scalars(select(BusinessUnit).where(BusinessUnit.tenant_id == tenant_id)))
    by_parent: dict[str | None, list[BusinessUnit]] = {}
    for u in rows:
        by_parent.setdefault(u.parent_id, []).append(u)
    out: list[dict] = []

    def walk(parent: str | None, depth: int, prefix: str) -> None:
        for u in sorted(by_parent.get(parent, []), key=lambda x: x.name):
            path = f"{prefix} / {u.name}" if prefix else u.name
            out.append({"id": u.id, "name": u.name, "code": u.code, "parent_id": u.parent_id, "depth": depth,
                        "path": path})
            walk(u.id, depth + 1, path)

    walk(None, 0, "")
    return out


def unit_names(db: Session, tenant_id: str) -> dict[str, str]:
    return dict(db.execute(select(BusinessUnit.id, BusinessUnit.name).where(BusinessUnit.tenant_id == tenant_id)).all())


def create_root_unit(db: Session, tenant_id: str, name: str, code: str) -> BusinessUnit:
    """Seed-only: the partner's top unit."""
    if db.scalar(select(BusinessUnit).where(BusinessUnit.tenant_id == tenant_id, BusinessUnit.parent_id.is_(None))):
        raise ConflictError("this partner already has a top business unit")
    unit = BusinessUnit(tenant_id=tenant_id, name=name, code=code)
    db.add(unit)
    db.flush()
    return unit


def create_unit(db: Session, p: AnnxPrincipal, name: str, code: str, parent_id: str) -> BusinessUnit:
    parent = get_scoped(db, BusinessUnit, parent_id, p.tenant_id)
    if db.scalar(select(BusinessUnit).where(BusinessUnit.tenant_id == p.tenant_id, BusinessUnit.code == code)):
        raise ConflictError(f"business unit code {code} already exists")
    unit = BusinessUnit(tenant_id=p.tenant_id, name=name.strip(), code=code, parent_id=parent.id)
    db.add(unit)
    db.flush()
    _audit(db, p, "annx.business_unit.created", "business_unit", unit.id,
           {"name": unit.name, "code": code, "parent_id": parent.id})
    return unit


def update_unit(db: Session, p: AnnxPrincipal, unit_id: str, name: str | None, parent_id: str | None) -> BusinessUnit:
    unit = get_scoped(db, BusinessUnit, unit_id, p.tenant_id)
    changes: dict = {}
    if name is not None and name.strip() != unit.name:
        changes["name"] = {"from": unit.name, "to": name.strip()}
        unit.name = name.strip()
    if parent_id is not None and parent_id != unit.parent_id:
        if unit.parent_id is None:
            raise ValidationFailed("the top business unit cannot be moved")
        new_parent = get_scoped(db, BusinessUnit, parent_id, p.tenant_id)
        if new_parent.id in p.subtree(unit.id):
            raise ValidationFailed("a business unit cannot be moved under itself or one of its own units")
        changes["parent_id"] = {"from": unit.parent_id, "to": new_parent.id}
        unit.parent_id = new_parent.id
    if changes:
        _audit(db, p, "annx.business_unit.updated", "business_unit", unit.id, changes)
    return unit


# ---------------------------------------------------------------------------- roles


def _validate_actions(p: AnnxPrincipal, actions: list[str]) -> list[str]:
    unknown = sorted(a for a in set(actions) if a not in ACTION_BY_CODE)
    if unknown:
        raise ValidationFailed(f"unknown actions {unknown}")
    wrong = sorted(a for a in set(actions) if p.partner_type not in ACTION_BY_CODE[a].partner_types)
    if wrong:
        raise ValidationFailed(f"actions {wrong} are not available to {p.partner_type} partners")
    return sorted(set(actions))


def role_actions(db: Session, tenant_id: str) -> dict[str, list[str]]:
    out: dict[str, list[str]] = {}
    for role_id, action in db.execute(select(RoleAction.role_id, RoleAction.action)
                                      .where(RoleAction.tenant_id == tenant_id)):
        out.setdefault(role_id, []).append(action)
    return {k: sorted(v) for k, v in out.items()}


def roles(db: Session, tenant_id: str) -> list[dict]:
    acts = role_actions(db, tenant_id)
    counts = dict(db.execute(select(UserRole.role_id, func.count()).where(UserRole.tenant_id == tenant_id)
                             .group_by(UserRole.role_id)).all())
    return [
        {"id": r.id, "name": r.name, "description": r.description, "actions": acts.get(r.id, []),
         "assignments": counts.get(r.id, 0)}
        for r in db.scalars(select(Role).where(Role.tenant_id == tenant_id).order_by(Role.name))
    ]


def create_role(db: Session, p: AnnxPrincipal, name: str, description: str, actions: list[str],
                audit_it: bool = True) -> Role:
    actions = _validate_actions(p, actions)
    if db.scalar(select(Role).where(Role.tenant_id == p.tenant_id, func.lower(Role.name) == name.strip().lower())):
        raise ConflictError(f"a role named {name!r} already exists")
    role = Role(tenant_id=p.tenant_id, name=name.strip(), description=description.strip())
    db.add(role)
    db.flush()
    for a in actions:
        db.add(RoleAction(tenant_id=p.tenant_id, role_id=role.id, action=a))
    db.flush()
    if audit_it:
        _audit(db, p, "annx.role.created", "role", role.id, {"name": role.name, "actions": actions})
    return role


def _admin_holders_after(db: Session, tenant_id: str, *, without_assignment: str | None = None,
                         role_id: str | None = None, role_actions_after: list[str] | None = None) -> int:
    """How many assignments would still grant organization.manage after a change (lock-out safeguard)."""
    acts = role_actions(db, tenant_id)
    if role_id is not None and role_actions_after is not None:
        acts[role_id] = role_actions_after
    count = 0
    for a in db.scalars(select(UserRole).where(UserRole.tenant_id == tenant_id)):
        if a.id != without_assignment and ADMIN_ACTION in acts.get(a.role_id, []):
            count += 1
    return count


def update_role(db: Session, p: AnnxPrincipal, role_id: str, description: str | None,
                actions: list[str] | None) -> Role:
    role = get_scoped(db, Role, role_id, p.tenant_id)
    changes: dict = {}
    if description is not None and description.strip() != role.description:
        changes["description"] = {"from": role.description, "to": description.strip()}
        role.description = description.strip()
    if actions is not None:
        new = _validate_actions(p, actions)
        old = role_actions(db, p.tenant_id).get(role.id, [])
        if new != old:
            # Prototype safeguard (not a SPEC rule): never leave the partner without anyone who can administer it.
            if ADMIN_ACTION in old and ADMIN_ACTION not in new and \
                    _admin_holders_after(db, p.tenant_id, role_id=role.id, role_actions_after=new) == 0:
                raise ConflictError("this change would leave nobody able to administer users and roles")
            for ra in db.scalars(select(RoleAction).where(RoleAction.tenant_id == p.tenant_id,
                                                          RoleAction.role_id == role.id)):
                db.delete(ra)
            db.flush()
            for a in new:
                db.add(RoleAction(tenant_id=p.tenant_id, role_id=role.id, action=a))
            changes["actions"] = {"added": sorted(set(new) - set(old)), "removed": sorted(set(old) - set(new))}
    db.flush()
    if changes:
        _audit(db, p, "annx.role.updated", "role", role.id, {"name": role.name, **changes})
    return role


# ---------------------------------------------------------------------------- users and assignments


def users(db: Session, tenant_id: str) -> list[dict]:
    names = unit_names(db, tenant_id)
    role_names = dict(db.execute(select(Role.id, Role.name).where(Role.tenant_id == tenant_id)).all())
    profiles = {u.user_id: u for u in db.scalars(select(UserProfile).where(UserProfile.tenant_id == tenant_id))}
    assignments: dict[str, list[dict]] = {}
    for a in db.scalars(select(UserRole).where(UserRole.tenant_id == tenant_id)):
        assignments.setdefault(a.user_id, []).append({
            "id": a.id, "role_id": a.role_id, "role_name": role_names.get(a.role_id, ""),
            "business_unit_id": a.business_unit_id,
            "business_unit_name": names.get(a.business_unit_id, "") if a.business_unit_id else ALL_UNITS,
        })
    out = []
    for u in db.scalars(select(User).where(User.tenant_id == tenant_id).order_by(User.name)):
        prof = profiles.get(u.id)
        home = prof.home_unit_id if prof else None
        out.append({
            "id": u.id, "name": u.name, "email": u.email, "persona": prof.persona if prof else "",
            "home_unit_id": home, "home_unit_name": names.get(home) if home else None, "active": u.active,
            "assignments": sorted(assignments.get(u.id, []), key=lambda a: (a["role_name"], a["business_unit_name"])),
        })
    return out


def set_profile(db: Session, tenant_id: str, user_id: str, persona: str, home_unit_id: str | None) -> UserProfile:
    if home_unit_id:
        get_scoped(db, BusinessUnit, home_unit_id, tenant_id)
    prof = db.scalar(select(UserProfile).where(UserProfile.tenant_id == tenant_id, UserProfile.user_id == user_id))
    if prof is None:
        prof = UserProfile(tenant_id=tenant_id, user_id=user_id)
        db.add(prof)
    prof.persona, prof.home_unit_id = persona.strip(), home_unit_id
    db.flush()
    return prof


def create_user(db: Session, p: AnnxPrincipal, name: str, email: str, persona: str,
                home_unit_id: str | None) -> tuple[User, str]:
    if identity.find_user_by_email(db, p.tenant_id, email):
        raise ConflictError(f"a user with email {email} already exists")
    # The shared LifeAnnx users table requires one of its roles; Annx ignores it and authorizes only by Annx roles.
    user = identity.create_user(db, p.tenant_id, email, name.strip(), LifeAnnxRole.ADVISOR)
    set_profile(db, p.tenant_id, user.id, persona, home_unit_id)
    key = identity.issue_api_key(db, user, label="annx-dev")
    _audit(db, p, "annx.user.created", "user", user.id,
           {"email": user.email, "persona": persona, "home_unit_id": home_unit_id})
    business_access.grant(db, p.tenant_id, user.id, Business.ANNUITY, granted_by=p.user_id)  # users made in Annx
    return user, key


def assign_role(db: Session, p: AnnxPrincipal, user_id: str, role_id: str, unit_id: str | None) -> UserRole:
    user = get_scoped(db, User, user_id, p.tenant_id)
    role = get_scoped(db, Role, role_id, p.tenant_id)
    if unit_id is not None:
        get_scoped(db, BusinessUnit, unit_id, p.tenant_id)
    dup = db.scalar(select(UserRole).where(
        UserRole.tenant_id == p.tenant_id, UserRole.user_id == user.id, UserRole.role_id == role.id,
        UserRole.business_unit_id.is_(None) if unit_id is None else UserRole.business_unit_id == unit_id,
    ))
    if dup:
        raise ConflictError("the user already holds this role in this business unit")
    assignment = UserRole(tenant_id=p.tenant_id, user_id=user.id, role_id=role.id, business_unit_id=unit_id)
    db.add(assignment)
    try:
        db.flush()
    except IntegrityError as exc:  # concurrent duplicate
        raise ConflictError("the user already holds this role in this business unit") from exc
    _audit(db, p, "annx.user_role.assigned", "user", user.id,
           {"role": role.name, "business_unit_id": unit_id, "assignment_id": assignment.id})
    return assignment


def remove_assignment(db: Session, p: AnnxPrincipal, user_id: str, assignment_id: str) -> None:
    assignment = get_scoped(db, UserRole, assignment_id, p.tenant_id)
    if assignment.user_id != user_id:
        raise NotFoundError("Role assignment not found")
    if ADMIN_ACTION in role_actions(db, p.tenant_id).get(assignment.role_id, []) and \
            _admin_holders_after(db, p.tenant_id, without_assignment=assignment.id) == 0:
        # Prototype safeguard (not a SPEC rule).
        raise ConflictError("this change would leave nobody able to administer users and roles")
    role = get_scoped(db, Role, assignment.role_id, p.tenant_id)
    db.delete(assignment)
    db.flush()
    _audit(db, p, "annx.user_role.removed", "user", user_id,
           {"role": role.name, "business_unit_id": assignment.business_unit_id, "assignment_id": assignment_id})
