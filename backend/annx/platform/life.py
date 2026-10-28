"""New life cases from a configurable life product catalogue (PRD gap assessment, Phase 3: FR-005, FR-006, FR-007,
BR-03, BR-05, BR-06, BR-09, AC-03, AC-04; module M1).

LifeAnnx's own code is not changed. Cases are created and edited through LifeAnnx's case service (the same logic as
`POST /api/v1/cases` and `PATCH /api/v1/cases/{id}`: numbering, events, permissions and audit stay LifeAnnx's).
This module adds what that API does not do:

- the product must be an active entry of the organization's life catalogue (checked on the server, BR-03);
- each application section is checked for types and formats before it is saved (BR-05); whether the application is
  complete is still decided by the LifeAnnx readiness check (NIGO rules), as for every life case;
- a stale save is refused (version check, EC-08) and a repeated create returns the same case (Idempotency-Key);
- the catalogue is versioned: a change makes a new version and retires the old one, so cases keep the product they
  were created with (BR-09); every catalogue change and every created case is audited.

Not collected on purpose (data minimization, PRD NFR privacy): full SSN and bank account numbers. None of the
readiness rules need them; whether a later carrier submission does is a product-owner question.
"""

import re
from datetime import date
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, ValidationError, field_validator
from sqlalchemy import ForeignKey, String, UniqueConstraint, func, select
from sqlalchemy.orm import Mapped, Session, mapped_column

from annx.products.validation import US_STATES
from app.core.db import Base, TenantScoped, utcnow
from app.core.errors import ConflictError, NotFoundError, ValidationFailed
from app.modules.audit import service as audit
from app.modules.cases import service as cases
from app.modules.cases.models import Case, ProductType, product_line
from app.modules.cases.schemas import CaseCreate, CaseUpdate
from app.modules.identity.models import User
from app.modules.identity.permissions import Principal, Role

LIFE_TYPES = [t.value for t in ProductType if product_line(t) == "life"]
ILLUSTRATED = {ProductType.UL.value, ProductType.IUL.value, ProductType.VUL.value}  # ILLUS-VER applies
CODE = re.compile(r"^[A-Z0-9][A-Z0-9-]{1,39}$")


class ProductStatus(StrEnum):
    ACTIVE = "active"
    RETIRED = "retired"


class LifeProduct(TenantScoped, Base):
    __tablename__ = "annx_life_product"
    __table_args__ = (UniqueConstraint("tenant_id", "code", "version"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    code: Mapped[str] = mapped_column(String(40))
    version: Mapped[int] = mapped_column(default=1)
    name: Mapped[str] = mapped_column(String(200))
    carrier_name: Mapped[str] = mapped_column(String(200))
    product_type: Mapped[str] = mapped_column(String(16))
    illustration_version: Mapped[str | None] = mapped_column(String(40), default=None)  # UL, IUL, VUL
    status: Mapped[str] = mapped_column(String(16), default=ProductStatus.ACTIVE.value)
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)
    retired_at: Mapped[date | None] = mapped_column(default=None)


class LifeCaseOrigin(TenantScoped, Base):
    """Which catalogue product and version a case was created from, and the create request's key."""

    __tablename__ = "annx_life_case_origin"
    __table_args__ = (UniqueConstraint("tenant_id", "idempotency_key"),)

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    case_id: Mapped[str] = mapped_column(ForeignKey("cases.id"), unique=True)
    product_id: Mapped[str] = mapped_column(ForeignKey("annx_life_product.id"))
    product_code: Mapped[str] = mapped_column(String(40))
    product_version: Mapped[int] = mapped_column()
    idempotency_key: Mapped[str | None] = mapped_column(String(80), default=None)
    created_by: Mapped[str | None] = mapped_column(String(36), default=None)


# ---------------------------------------------------------------------------- catalogue


class ProductFields(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    carrier_name: str = Field(min_length=2, max_length=200)
    product_type: str
    illustration_version: str | None = Field(default=None, max_length=40)

    @field_validator("product_type")
    @classmethod
    def _life_type(cls, v: str) -> str:
        if v not in LIFE_TYPES:
            raise ValueError(f"must be a life product type: {', '.join(LIFE_TYPES)}")
        return v


def _audit(db: Session, p: Principal, action: str, entity_type: str, entity_id: str, payload: dict) -> None:
    audit.record(db, tenant_id=p.tenant_id, action=action, entity_type=entity_type, entity_id=entity_id,
                 payload=payload, actor_id=p.user_id, actor_kind="user")


def products(db: Session, tenant_id: str, include_retired: bool = False) -> list[LifeProduct]:
    q = select(LifeProduct).where(LifeProduct.tenant_id == tenant_id)
    if not include_retired:
        q = q.where(LifeProduct.status == ProductStatus.ACTIVE)
    return list(db.scalars(q.order_by(LifeProduct.name, LifeProduct.version)))


def _active(db: Session, tenant_id: str, code: str) -> LifeProduct | None:
    return db.scalar(select(LifeProduct).where(LifeProduct.tenant_id == tenant_id, LifeProduct.code == code,
                                               LifeProduct.status == ProductStatus.ACTIVE))


def _illustration(fields: ProductFields) -> str | None:
    if fields.product_type not in ILLUSTRATED:
        return None
    if not fields.illustration_version:
        raise ValidationFailed("illustration_version is required for UL, IUL and VUL products",
                               {"field": "illustration_version"})
    return fields.illustration_version.strip()


def create_product(db: Session, p: Principal, code: str, fields: ProductFields) -> LifeProduct:
    code = code.strip().upper()
    if not CODE.match(code):
        raise ValidationFailed("code: 2–40 capital letters, digits or hyphens", {"field": "code"})
    if db.scalar(select(LifeProduct.id).where(LifeProduct.tenant_id == p.tenant_id, LifeProduct.code == code)):
        raise ConflictError(f"a life product with code {code} already exists")
    product = LifeProduct(tenant_id=p.tenant_id, code=code, version=1, name=fields.name.strip(),
                          carrier_name=fields.carrier_name.strip(), product_type=fields.product_type,
                          illustration_version=_illustration(fields), created_by=p.user_id)
    db.add(product)
    db.flush()
    _audit(db, p, "platform.life_product.created", "life_product", product.id,
           {"code": code, "version": 1, **fields.model_dump()})
    return product


def revise_product(db: Session, p: Principal, code: str, fields: ProductFields) -> LifeProduct:
    current = _active(db, p.tenant_id, code)
    if current is None:
        raise NotFoundError("no active life product with that code")
    new = dict(name=fields.name.strip(), carrier_name=fields.carrier_name.strip(), product_type=fields.product_type,
               illustration_version=_illustration(fields))
    if all(getattr(current, k) == v for k, v in new.items()):
        raise ConflictError("nothing changed")
    current.status, current.retired_at = ProductStatus.RETIRED, utcnow().date()
    product = LifeProduct(tenant_id=p.tenant_id, code=code, version=current.version + 1, created_by=p.user_id, **new)
    db.add(product)
    db.flush()
    _audit(db, p, "platform.life_product.revised", "life_product", product.id,
           {"code": code, "version": product.version, "replaces_version": current.version, **new})
    return product


def retire_product(db: Session, p: Principal, code: str) -> LifeProduct:
    current = _active(db, p.tenant_id, code)
    if current is None:
        raise NotFoundError("no active life product with that code")
    current.status, current.retired_at = ProductStatus.RETIRED, utcnow().date()
    db.flush()
    _audit(db, p, "platform.life_product.retired", "life_product", current.id,
           {"code": code, "version": current.version})
    return current


# ---------------------------------------------------------------------------- new case


def advisors(db: Session, tenant_id: str) -> list[User]:
    return list(db.scalars(select(User).where(User.tenant_id == tenant_id, User.role == Role.ADVISOR,
                                              User.active.is_(True)).order_by(User.name)))


def create_case(db: Session, p: Principal, product_code: str, advisor_user_id: str | None,
                idempotency_key: str | None) -> tuple[Case, LifeCaseOrigin, bool]:
    if idempotency_key:  # a repeated request has its effect once (BR-06)
        origin = db.scalar(select(LifeCaseOrigin).where(LifeCaseOrigin.tenant_id == p.tenant_id,
                                                        LifeCaseOrigin.idempotency_key == idempotency_key))
        if origin is not None:
            if origin.created_by != p.user_id:
                raise ConflictError("this idempotency key was used by another user")
            return cases.get_case_for(db, p, origin.case_id), origin, False
    product = _active(db, p.tenant_id, product_code)
    if product is None:
        raise ValidationFailed(f"{product_code} is not an active life product of your organization",
                               {"field": "product_code"})
    app_data = {"product": {"current_illustration_version": product.illustration_version}} \
        if product.illustration_version else {}
    # LifeAnnx's own create: permission (case:edit), advisor rules, case number, events, audit.
    case = cases.create_case_for(db, p, CaseCreate(product_type=product.product_type, product_name=product.name,
                                                   carrier_name=product.carrier_name,
                                                   advisor_user_id=advisor_user_id, app_data=app_data))
    origin = LifeCaseOrigin(tenant_id=p.tenant_id, case_id=case.id, product_id=product.id, product_code=product.code,
                            product_version=product.version, idempotency_key=idempotency_key, created_by=p.user_id)
    db.add(origin)
    db.flush()
    _audit(db, p, "platform.life_case.created", "case", case.id,
           {"case_number": case.case_number, "product_code": product.code, "product_version": product.version})
    return case, origin, True


def origin_of(db: Session, tenant_id: str, case_id: str) -> LifeCaseOrigin | None:
    return db.scalar(select(LifeCaseOrigin).where(LifeCaseOrigin.tenant_id == tenant_id,
                                                  LifeCaseOrigin.case_id == case_id))


def case_count(db: Session, tenant_id: str) -> int:
    return db.scalar(select(func.count()).select_from(LifeCaseOrigin).where(LifeCaseOrigin.tenant_id == tenant_id))


# ---------------------------------------------------------------------------- application sections (formats only)

class _Section(BaseModel):
    model_config = {"extra": "forbid"}


class Insured(_Section):
    name: str = Field(min_length=1, max_length=200)
    dob: date | None = None
    stated_age: int | None = Field(default=None, ge=0, le=120)
    state: str | None = None
    email: str | None = Field(default=None, max_length=200, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
    phone: str | None = Field(default=None, max_length=30, pattern=r"^[0-9+()\-. ]{7,30}$")

    @field_validator("dob")
    @classmethod
    def _past(cls, v: date | None) -> date | None:
        if v and v >= date.today():
            raise ValueError("must be in the past")
        return v

    @field_validator("state")
    @classmethod
    def _state(cls, v: str | None) -> str | None:
        if v is not None and v.upper() not in US_STATES:
            raise ValueError("must be a US state code, e.g. OH")
        return v.upper() if v else v


class Owner(_Section):
    same_as_insured: bool = True
    name: str | None = Field(default=None, max_length=200)


class Application(_Section):
    signed_date: date | None = None
    face_amount: int | None = Field(default=None, gt=0, le=1_000_000_000)
    term_years: int | None = Field(default=None, ge=1, le=40)


class Beneficiary(_Section):
    name: str = Field(min_length=1, max_length=200)
    relationship: str | None = Field(default=None, max_length=40)
    share_pct: float = Field(ge=0, le=100)


class Beneficiaries(_Section):
    primary: list[Beneficiary] = Field(default_factory=list, max_length=20)
    contingent: list[Beneficiary] = Field(default_factory=list, max_length=20)


class HealthAnswer(_Section):
    id: str = Field(max_length=10)
    text: str = Field(max_length=300)
    answer: Literal["Yes", "No"] | None = None
    details: str | None = Field(default=None, max_length=2000)


class Health(_Section):
    questions: list[HealthAnswer] = Field(default_factory=list, max_length=50)


class Producer(_Section):
    npn: str | None = Field(default=None, pattern=r"^[0-9]{1,10}$")
    appointed: bool = False


class Replacement(_Section):
    is_replacement: bool = False


class Payment(_Section):
    method: Literal["eft", "check"] | None = None


class Signatures(_Section):
    agent: bool = False
    insured: bool = False
    owner: bool = False


class Forms(_Section):
    hipaa_authorization: bool = False
    eft_authorization: bool = False
    replacement_notice: bool = False
    illustration_version: str | None = Field(default=None, max_length=40)


SECTIONS: dict[str, type[_Section]] = {
    "insured": Insured, "owner": Owner, "application": Application, "beneficiaries": Beneficiaries,
    "health": Health, "producer": Producer, "replacement": Replacement, "payment": Payment,
    "signatures": Signatures, "forms": Forms,
}


def save_section(db: Session, p: Principal, case_id: str, section: str, value: dict,
                 expected_version: int | None) -> Case:
    model = SECTIONS.get(section)
    if model is None:
        raise ValidationFailed(f"unknown section {section!r}; sections: {', '.join(SECTIONS)}")
    try:
        clean = model.model_validate(value).model_dump(mode="json", exclude_none=True)
    except ValidationError as exc:
        fields = {".".join(str(x) for x in e["loc"]): e["msg"] for e in exc.errors()}
        raise ValidationFailed(f"{section}: " + "; ".join(f"{k} {v}" for k, v in fields.items()),
                               {"section": section, "fields": fields}) from None
    case = cases.get_case_for(db, p, case_id)
    if product_line(case.product_type) != "life":
        raise ConflictError("this screen captures life cases; legacy annuity cases keep their own data")
    if expected_version is not None and expected_version != case.data_version:  # EC-08
        raise ConflictError("this case was changed by someone else; reload it before saving")
    # LifeAnnx's own update: permission, editable status, section replace, event and audit (section names only).
    cases.update_case_for(db, p, case, CaseUpdate(app_data={section: clean}))
    return case
