import csv
import io
import json
from datetime import date

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, get_annx_principal, require_action
from annx.shelf import restrictions as rst
from annx.shelf import service
from annx.shelf.models import Restriction
from annx.shelf.schemas import (
    ActivationOut,
    ActivationRequest,
    AutoActivateRequest,
    CandidateOut,
    EffectiveOut,
    EffectiveRuleOut,
    RestrictionCatalogOut,
    RestrictionChange,
    RestrictionCreate,
    RestrictionEnd,
    RestrictionOut,
    RestrictionSummary,
    SelectionOut,
    ShelfEntryOut,
    ShelfOut,
)
from app.core.db import utcnow
from app.core.deps import get_db
from app.core.errors import PermissionDenied

router = APIRouter(tags=["shelf and restrictions"])
shelf_admin = require_action("shelf.manage")
compliance = require_action("restriction.manage")
AUTOMATIC = "System (automatic)"


def selector(p: AnnxPrincipal = Depends(get_annx_principal)) -> AnnxPrincipal:
    if not any(p.can(a) for a in service.SELECTION_ACTIONS):
        raise PermissionDenied("product selection requires creating transactions or managing the shelf")
    return p


def _activations(db: Session, p: AnnxPrincipal, rows: list) -> list[ActivationOut]:
    names = service.user_names(db, p.tenant_id, {r.approved_by for r in rows})
    units = service.unit_names(db, p.tenant_id)
    return [ActivationOut(id=r.id, environment=r.environment, carrier_code=r.carrier_code,
                          carrier_product_code=r.carrier_product_code, business_unit_id=r.business_unit_id,
                          business_unit_name=units.get(r.business_unit_id) if r.business_unit_id else None,
                          state=r.state, mode=r.mode, approved_by=r.approved_by,
                          approved_by_name=names.get(r.approved_by, AUTOMATIC) if r.approved_by else AUTOMATIC,
                          approved_at=r.created_at, note=r.note) for r in rows]


# ---------------------------------------------------------------------------- shelf


@router.get("/shelf", response_model=ShelfOut)
def get_shelf(environment: str = Query("test"), p: AnnxPrincipal = Depends(shelf_admin),
              db: Session = Depends(get_db)) -> ShelfOut:
    entries = service.shelf(db, p, environment)
    db.commit()  # automatic activations and due carrier schedules applied while reading
    out = []
    for e in entries:
        firm = _activations(db, p, [e.firm])[0] if e.firm else None
        out.append(ShelfEntryOut(carrier_code=e.carrier_code, carrier_name=e.carrier_name,
                                 carrier_product_code=e.carrier_product_code, name=e.name, product_type=e.product_type,
                                 version=e.version, carrier_available=e.carrier_available,
                                 firm_state=e.firm.state if e.firm else "off", firm=firm,
                                 units=_activations(db, p, e.units)))
    return ShelfOut(environment=environment, auto_activate=service.auto_activate(db, p.tenant_id, environment),
                    products=out)


@router.put("/shelf/products/{carrier_code}/{product_code}/activation", response_model=ActivationOut)
def set_activation(carrier_code: str, product_code: str, body: ActivationRequest,
                   p: AnnxPrincipal = Depends(shelf_admin), db: Session = Depends(get_db)) -> ActivationOut:
    row = service.set_activation(db, p, body.environment, carrier_code, product_code, body.business_unit_id,
                                 body.state, body.note)
    db.commit()
    return _activations(db, p, [row])[0]


@router.put("/shelf/settings", response_model=AutoActivateRequest)
def set_settings(body: AutoActivateRequest, p: AnnxPrincipal = Depends(shelf_admin),
                 db: Session = Depends(get_db)) -> AutoActivateRequest:
    service.set_auto_activate(db, p, body.environment, body.auto_activate)
    db.commit()
    return body


@router.get("/shelf/history", response_model=list[ActivationOut])
def shelf_history(environment: str | None = Query(None), carrier: str | None = Query(None),
                  product: str | None = Query(None), p: AnnxPrincipal = Depends(shelf_admin),
                  db: Session = Depends(get_db)) -> list[ActivationOut]:
    return _activations(db, p, service.history(db, p.tenant_id, environment, carrier, product))


@router.get("/product-selection", response_model=SelectionOut)
def product_selection(state: str, transaction_type: str = Query("new_business"), environment: str = Query("test"),
                      business_unit_id: str | None = Query(None), carrier: str | None = Query(None),
                      p: AnnxPrincipal = Depends(selector), db: Session = Depends(get_db)) -> SelectionOut:
    on = utcnow().date()
    found = service.selection(db, p, env=environment, state=state, transaction_type=transaction_type,
                              unit_id=business_unit_id, carrier=carrier, on=on)
    db.commit()
    unit_id = business_unit_id or p.home_unit_id or ""
    return SelectionOut(
        environment=environment, state=state, transaction_type=transaction_type, business_unit_id=unit_id,
        business_unit_name=service.unit_names(db, p.tenant_id).get(unit_id, ""), on=on,
        products=[CandidateOut(carrier_code=c.available.carrier_code, carrier_name=c.available.carrier_name,
                               carrier_product_code=c.available.profile.carrier_product_code,
                               version=c.available.profile.version, name=c.available.profile.name,
                               product_type=c.available.profile.product_type, offered=not c.reasons,
                               reasons=c.reasons) for c in found])


# ---------------------------------------------------------------------------- restrictions


def _restrictions(db: Session, p: AnnxPrincipal, rows: list[Restriction]) -> list[RestrictionOut]:
    names = service.user_names(db, p.tenant_id, {r.created_by for r in rows})
    return [RestrictionOut(id=r.id, series_id=r.series_id, version=r.version, name=r.name, level=r.level,
                           restriction_type=r.restriction_type, target_carrier_code=r.target_carrier_code,
                           target_product_code=r.target_product_code, values=r.values,
                           effective_date=r.effective_date, ended=r.ended, note=r.note, created_by=r.created_by,
                           created_by_name=names.get(r.created_by or "", "System"), created_at=r.created_at)
            for r in rows]


@router.get("/restrictions/catalog", response_model=RestrictionCatalogOut)
def restriction_catalog(p: AnnxPrincipal = Depends(compliance)) -> RestrictionCatalogOut:
    return RestrictionCatalogOut(levels=[lv.value for lv in rst.LEVEL_ORDER], types=list(rst.RESTRICTION_TYPES),
                                 transaction_types=list(rst.TRANSACTION_TYPES), owner_types=list(rst.OWNER_TYPES),
                                 plan_types=list(rst.PLAN_TYPES), payment_methods=list(rst.PAYMENT_METHODS))


@router.get("/restrictions", response_model=list[RestrictionSummary])
def list_restrictions(on: date | None = Query(None), p: AnnxPrincipal = Depends(compliance),
                      db: Session = Depends(get_db)) -> list[RestrictionSummary]:
    on = on or utcnow().date()
    by_series: dict[str, list[Restriction]] = {}
    for r in rst.versions(db, p.tenant_id):
        by_series.setdefault(r.series_id, []).append(r)
    out = []
    for rows in by_series.values():
        latest = rows[-1]
        current = rst.version_on(rows, on)
        out.append(RestrictionSummary(**_restrictions(db, p, [latest])[0].model_dump(), status=rst.status_on(rows, on),
                                      in_force_version=current.version if current and not current.ended else None,
                                      versions=len(rows)))
    order = {lv: i for i, lv in enumerate(rst.LEVEL_ORDER)}
    return sorted(out, key=lambda r: (order[r.level], r.target_carrier_code or "", r.target_product_code or "",
                                      r.name))


@router.post("/restrictions", response_model=RestrictionOut, status_code=201)
def create_restriction(body: RestrictionCreate, p: AnnxPrincipal = Depends(compliance),
                       db: Session = Depends(get_db)) -> RestrictionOut:
    r = rst.create(db, p, **body.model_dump())
    db.commit()
    return _restrictions(db, p, [r])[0]


@router.get("/restrictions/effective", response_model=EffectiveOut)
def effective_rule(carrier: str | None = Query(None), product: str | None = Query(None),
                   on: date | None = Query(None), p: AnnxPrincipal = Depends(compliance),
                   db: Session = Depends(get_db)) -> EffectiveOut:
    on = on or utcnow().date()
    rules = rst.effective(db, p.tenant_id, carrier, product, on)
    return EffectiveOut(carrier_code=carrier, carrier_product_code=product, on=on, rules=[
        EffectiveRuleOut(restriction_type=r.restriction_type, party=r.party, value=r.value, conflict=r.conflict,
                         sources=_restrictions(db, p, r.sources)) for r in rules])


@router.get("/restrictions/export")
def export_restrictions(p: AnnxPrincipal = Depends(compliance), db: Session = Depends(get_db)) -> Response:
    """Every version of every restriction (LA-RST-05) as CSV."""
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["series_id", "version", "name", "level", "restriction_type", "carrier", "product", "values",
                "effective_date", "ended", "note", "changed_by", "changed_at"])
    for r in _restrictions(db, p, rst.versions(db, p.tenant_id)):
        w.writerow([r.series_id, r.version, r.name, r.level, r.restriction_type, r.target_carrier_code or "",
                    r.target_product_code or "", json.dumps(r.values, sort_keys=True), r.effective_date.isoformat(),
                    "yes" if r.ended else "no", r.note, r.created_by_name, r.created_at.isoformat()])
    return Response(buf.getvalue(), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="restrictions-{utcnow().date()}.csv"'})


@router.get("/restrictions/{series_id}/history", response_model=list[RestrictionOut])
def restriction_history(series_id: str, p: AnnxPrincipal = Depends(compliance),
                        db: Session = Depends(get_db)) -> list[RestrictionOut]:
    rst.latest_version(db, p.tenant_id, series_id)  # 404 for another firm's restriction
    return _restrictions(db, p, rst.versions(db, p.tenant_id, series_id))


@router.put("/restrictions/{series_id}", response_model=RestrictionOut)
def change_restriction(series_id: str, body: RestrictionChange, p: AnnxPrincipal = Depends(compliance),
                       db: Session = Depends(get_db)) -> RestrictionOut:
    r = rst.change(db, p, series_id, **body.model_dump())
    db.commit()
    return _restrictions(db, p, [r])[0]


@router.post("/restrictions/{series_id}/end", response_model=RestrictionOut)
def end_restriction(series_id: str, body: RestrictionEnd, p: AnnxPrincipal = Depends(compliance),
                    db: Session = Depends(get_db)) -> RestrictionOut:
    r = rst.end(db, p, series_id, **body.model_dump())
    db.commit()
    return _restrictions(db, p, [r])[0]
