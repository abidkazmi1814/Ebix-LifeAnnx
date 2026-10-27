from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.modules.identity import service
from app.modules.identity.deps import get_principal, require
from app.modules.identity.permissions import Perm, Principal
from app.modules.identity.schemas import MeOut, UserOut

router = APIRouter(tags=["identity"])


@router.get("/me", response_model=MeOut)
def me(principal: Principal = Depends(get_principal), db: Session = Depends(get_db)) -> MeOut:
    tenant = service.get_tenant(db, principal.tenant_id)
    return MeOut.build(principal, tenant.name)


@router.get("/users", response_model=list[UserOut])
def users(principal: Principal = Depends(require(Perm.USER_READ)), db: Session = Depends(get_db)) -> list:
    return service.list_users(db, principal.tenant_id)
