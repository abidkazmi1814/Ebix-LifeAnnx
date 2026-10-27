from fastapi import APIRouter, Depends, Query, Request, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal, require_action
from annx.products import service
from annx.products.models import ProductProfile, ProfileLink, ProfileMessage
from annx.products.schemas import (
    ActivateRequest,
    DistributorProfileOut,
    HistoryOut,
    MessageDetail,
    MessageOut,
    ProductProfileDetail,
    ProductProfileOut,
    ProfileRef,
)
from app.core.db import get_scoped
from app.core.deps import get_db
from app.core.errors import ValidationFailed

router = APIRouter(tags=["products"])
uploader = require_action("profile.upload")
activator = require_action("profile.activate")
promoter = require_action("profile.promote")


def _ref(d) -> ProfileRef:  # noqa: ANN001
    return ProfileRef(id=d.id, code=d.code, version=d.version, status=d.status,
                      distributor_partner_code=d.distributor_partner_code)


def _product_out(db: Session, prod: ProductProfile) -> ProductProfileOut:
    return ProductProfileOut.model_validate(prod).model_copy(update={
        "distributor_profiles": [_ref(d) for d in service.linked_distributors(db, prod)],
        "blocking_profiles": [_ref(d) for d in service.blocking_profiles(db, prod)],
    })


def _product_detail(db: Session, prod: ProductProfile) -> ProductProfileDetail:
    out = _product_out(db, prod)
    return ProductProfileDetail(**out.model_dump(), definition=prod.definition,
                                history=[HistoryOut.model_validate(h) for h in service.history(db, prod.tenant_id,
                                                                                               prod.id)])


def _message_detail(db: Session, msg: ProfileMessage) -> MessageDetail:
    dist, prods = service.message_profiles(db, msg)
    return MessageDetail(
        **MessageOut.model_validate(msg).model_dump(),
        history=[HistoryOut.model_validate(h) for h in service.history(db, msg.tenant_id, msg.id)],
        distributor_profiles=[DistributorProfileOut.model_validate(d) for d in dist],
        product_profiles=[_product_out(db, p) for p in prods],
    )


@router.post("/profile-messages", response_model=MessageDetail, status_code=201)
async def upload_message(request: Request, file: UploadFile | None = None, p: AnnxPrincipal = Depends(uploader),
                         db: Session = Depends(get_db)) -> MessageDetail:
    """Accepts multipart/form-data (field `file`) or a raw JSON body."""
    if file is not None:
        raw, name = await file.read(service.MAX_FILE_BYTES + 1), file.filename or "message.json"
    else:
        raw, name = await request.body(), request.headers.get("X-Filename", "message.json")
    if not raw.strip():
        raise ValidationFailed("empty file")
    msg = service.process_message(db, p, name, raw)
    db.commit()
    return _message_detail(db, msg)


@router.get("/profile-messages", response_model=list[MessageOut])
def list_messages(p: AnnxPrincipal = Depends(uploader), db: Session = Depends(get_db)) -> list:
    return service.messages(db, p.tenant_id)


@router.get("/profile-messages/{message_id}", response_model=MessageDetail)
def get_message(message_id: str, p: AnnxPrincipal = Depends(uploader), db: Session = Depends(get_db)) -> MessageDetail:
    return _message_detail(db, get_scoped(db, ProfileMessage, message_id, p.tenant_id))


@router.get("/product-profiles", response_model=list[ProductProfileOut])
def list_products(environment: str | None = Query(None), status: str | None = Query(None),
                  p: AnnxPrincipal = Depends(activator), db: Session = Depends(get_db)) -> list:
    if service.apply_schedule(db, p.tenant_id, actor=p):
        db.commit()
    return [_product_out(db, prod) for prod in service.product_profiles(db, p.tenant_id, environment, status)]


@router.get("/product-profiles/{product_id}", response_model=ProductProfileDetail)
def get_product(product_id: str, p: AnnxPrincipal = Depends(activator),
                db: Session = Depends(get_db)) -> ProductProfileDetail:
    if service.apply_schedule(db, p.tenant_id, actor=p):
        db.commit()
    return _product_detail(db, get_scoped(db, ProductProfile, product_id, p.tenant_id))


@router.post("/product-profiles/{product_id}/activate", response_model=ProductProfileDetail)
def activate(product_id: str, body: ActivateRequest, p: AnnxPrincipal = Depends(activator),
             db: Session = Depends(get_db)) -> ProductProfileDetail:
    prod = service.activate_product(db, p, product_id, body.activation_date)
    db.commit()
    return _product_detail(db, prod)


@router.post("/product-profiles/{product_id}/retire", response_model=ProductProfileDetail)
def retire(product_id: str, p: AnnxPrincipal = Depends(activator),
           db: Session = Depends(get_db)) -> ProductProfileDetail:
    prod = service.retire_product(db, p, product_id)
    db.commit()
    return _product_detail(db, prod)


@router.post("/product-profiles/{product_id}/promote", response_model=ProductProfileDetail, status_code=201)
def promote(product_id: str, p: AnnxPrincipal = Depends(promoter),
            db: Session = Depends(get_db)) -> ProductProfileDetail:
    prod = service.promote_product(db, p, product_id)
    db.commit()
    return _product_detail(db, prod)


@router.get("/distributor-profiles", response_model=list[DistributorProfileOut])
def list_distributor_profiles(environment: str | None = Query(None), p: AnnxPrincipal = Depends(activator),
                              db: Session = Depends(get_db)) -> list:
    counts = dict(db.execute(select(ProfileLink.distributor_profile_id, func.count())
                             .where(ProfileLink.tenant_id == p.tenant_id)
                             .group_by(ProfileLink.distributor_profile_id)).all())
    return [DistributorProfileOut.model_validate(d).model_copy(update={"linked_products": counts.get(d.id, 0)})
            for d in service.distributor_profiles(db, p.tenant_id, environment)]


@router.post("/distributor-profiles/{profile_id}/activate", response_model=DistributorProfileOut)
def activate_distributor(profile_id: str, p: AnnxPrincipal = Depends(activator),
                         db: Session = Depends(get_db)) -> object:
    prof = service.activate_distributor(db, p, profile_id)
    db.commit()
    return prof


@router.post("/distributor-profiles/{profile_id}/deactivate", response_model=DistributorProfileOut)
def deactivate_distributor(profile_id: str, p: AnnxPrincipal = Depends(activator),
                           db: Session = Depends(get_db)) -> object:
    prof = service.deactivate_distributor(db, p, profile_id)
    db.commit()
    return prof
