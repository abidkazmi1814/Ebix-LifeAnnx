from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.organization import service
from annx.organization.catalog import ACTIONS
from annx.organization.schemas import (
    ActionOut,
    AssignmentCreate,
    GrantOut,
    MeOut,
    RoleCreate,
    RoleOut,
    RoleUpdate,
    UnitCreate,
    UnitOut,
    UnitUpdate,
    UserCreate,
    UserCreated,
    UserOut,
)
from app.core.deps import get_db
from app.modules.identity import service as identity

router = APIRouter(tags=["organization"])
# `/me` is mounted on its own so the platform can gate the rest of Annx by business access (plan U1).
me_router = APIRouter(tags=["organization"])
admin = require_action(service.ADMIN_ACTION)


@me_router.get("/me", response_model=MeOut)
def me(p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> MeOut:
    names = service.unit_names(db, p.tenant_id)
    return MeOut(
        tenant_id=p.tenant_id, partner_name=identity.get_tenant(db, p.tenant_id).name, partner_type=p.partner_type,
        partner_code=p.partner_code, user_id=p.user_id, name=p.name, persona=p.persona, home_unit_id=p.home_unit_id,
        home_unit_name=names.get(p.home_unit_id) if p.home_unit_id else None, actions=p.actions,
        grants=[GrantOut(action=g.action, business_unit_id=g.unit_id) for g in p.grants],
    )


@router.get("/actions", response_model=list[ActionOut])
def actions(p: AnnxPrincipal = Depends(get_annx_principal)) -> list[ActionOut]:
    return [ActionOut(code=a.code, spec_id=a.spec_id, label=a.label, area=a.area,
                      allowed=p.partner_type in a.partner_types) for a in ACTIONS]


@router.get("/business-units", response_model=list[UnitOut])
def business_units(p: AnnxPrincipal = Depends(get_annx_principal), db: Session = Depends(get_db)) -> list[dict]:
    return service.units(db, p.tenant_id)


@router.post("/business-units", response_model=UnitOut, status_code=201)
def create_unit(body: UnitCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> dict:
    unit = service.create_unit(db, p, body.name, body.code, body.parent_id)
    db.commit()
    return next(u for u in service.units(db, p.tenant_id) if u["id"] == unit.id)


@router.patch("/business-units/{unit_id}", response_model=UnitOut)
def update_unit(unit_id: str, body: UnitUpdate, p: AnnxPrincipal = Depends(admin),
                db: Session = Depends(get_db)) -> dict:
    service.update_unit(db, p, unit_id, body.name, body.parent_id)
    db.commit()
    return next(u for u in service.units(db, p.tenant_id) if u["id"] == unit_id)


@router.get("/roles", response_model=list[RoleOut])
def roles(p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> list[dict]:
    return service.roles(db, p.tenant_id)


@router.post("/roles", response_model=RoleOut, status_code=201)
def create_role(body: RoleCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> dict:
    role = service.create_role(db, p, body.name, body.description, body.actions)
    db.commit()
    return next(r for r in service.roles(db, p.tenant_id) if r["id"] == role.id)


@router.put("/roles/{role_id}", response_model=RoleOut)
def update_role(role_id: str, body: RoleUpdate, p: AnnxPrincipal = Depends(admin),
                db: Session = Depends(get_db)) -> dict:
    service.update_role(db, p, role_id, body.description, body.actions)
    db.commit()
    return next(r for r in service.roles(db, p.tenant_id) if r["id"] == role_id)


@router.get("/users", response_model=list[UserOut])
def users(p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> list[dict]:
    return service.users(db, p.tenant_id)


@router.post("/users", response_model=UserCreated, status_code=201)
def create_user(body: UserCreate, p: AnnxPrincipal = Depends(admin), db: Session = Depends(get_db)) -> dict:
    user, key = service.create_user(db, p, body.name, body.email, body.persona, body.home_unit_id)
    db.commit()
    return {**next(u for u in service.users(db, p.tenant_id) if u["id"] == user.id), "api_key": key}


@router.post("/users/{user_id}/roles", response_model=UserOut, status_code=201)
def assign_role(user_id: str, body: AssignmentCreate, p: AnnxPrincipal = Depends(admin),
                db: Session = Depends(get_db)) -> dict:
    service.assign_role(db, p, user_id, body.role_id, body.business_unit_id)
    db.commit()
    return next(u for u in service.users(db, p.tenant_id) if u["id"] == user_id)


@router.delete("/users/{user_id}/roles/{assignment_id}", status_code=204)
def remove_assignment(user_id: str, assignment_id: str, p: AnnxPrincipal = Depends(admin),
                      db: Session = Depends(get_db)) -> Response:
    service.remove_assignment(db, p, user_id, assignment_id)
    db.commit()
    return Response(status_code=204)
