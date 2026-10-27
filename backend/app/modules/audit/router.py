from datetime import datetime

from fastapi import APIRouter, Depends, Query
from fastapi.responses import Response
from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.modules.audit import service
from app.modules.identity.deps import require
from app.modules.identity.permissions import Perm, Principal

router = APIRouter(prefix="/audit", tags=["audit"])


class AuditEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    seq: int
    created_at: datetime
    actor_kind: str
    actor_id: str | None
    action: str
    entity_type: str
    entity_id: str | None
    payload: dict
    prev_hash: str
    hash: str


class VerifyOut(BaseModel):
    ok: bool
    events_checked: int
    first_bad_seq: int | None
    reason: str | None


@router.get("", response_model=list[AuditEventOut])
def list_audit(
    entity_id: str | None = None,
    action: str | None = None,
    limit: int = Query(200, le=1000),
    offset: int = 0,
    principal: Principal = Depends(require(Perm.AUDIT_READ)),
    db: Session = Depends(get_db),
) -> list:
    return service.list_events(db, principal.tenant_id, entity_id=entity_id, action=action, limit=limit, offset=offset)


@router.get("/verify", response_model=VerifyOut)
def verify(principal: Principal = Depends(require(Perm.AUDIT_READ)), db: Session = Depends(get_db)) -> VerifyOut:
    r = service.verify_chain(db, principal.tenant_id)
    return VerifyOut(ok=r.ok, events_checked=r.events_checked, first_bad_seq=r.first_bad_seq, reason=r.reason)


@router.get("/export.csv")
def export(principal: Principal = Depends(require(Perm.AUDIT_READ)), db: Session = Depends(get_db)) -> Response:
    return Response(
        content=service.export_csv(db, principal.tenant_id),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=lifeannx-audit.csv"},
    )
