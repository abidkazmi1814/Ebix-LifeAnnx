from datetime import date, datetime

from pydantic import BaseModel, Field


class ActivationOut(BaseModel):
    id: str
    environment: str
    carrier_code: str
    carrier_product_code: str
    business_unit_id: str | None
    business_unit_name: str | None
    state: str
    mode: str
    approved_by: str | None
    approved_by_name: str  # "System (automatic)" when no user approved it
    approved_at: datetime
    note: str


class ShelfEntryOut(BaseModel):
    carrier_code: str
    carrier_name: str
    carrier_product_code: str
    name: str
    product_type: str
    version: str | None
    carrier_available: bool
    firm_state: str  # on | off ("off" also when never set)
    firm: ActivationOut | None
    units: list[ActivationOut]


class ShelfOut(BaseModel):
    environment: str
    auto_activate: bool
    products: list[ShelfEntryOut]


class ActivationRequest(BaseModel):
    environment: str
    business_unit_id: str | None = None  # None = firm-wide
    state: str
    note: str = Field("", max_length=300)


class AutoActivateRequest(BaseModel):
    environment: str
    auto_activate: bool


class CandidateOut(BaseModel):
    carrier_code: str
    carrier_name: str
    carrier_product_code: str
    version: str
    name: str
    product_type: str
    offered: bool
    reasons: list[str]


class SelectionOut(BaseModel):
    environment: str
    state: str
    transaction_type: str
    business_unit_id: str
    business_unit_name: str
    on: date
    products: list[CandidateOut]


class RestrictionOut(BaseModel):
    id: str
    series_id: str
    version: int
    name: str
    level: str
    restriction_type: str
    target_carrier_code: str | None
    target_product_code: str | None
    values: dict
    effective_date: date
    ended: bool
    note: str
    created_by: str | None
    created_by_name: str
    created_at: datetime


class RestrictionSummary(RestrictionOut):
    status: str  # in_force | scheduled | change_scheduled | ended (on the given date)
    in_force_version: int | None
    versions: int


class RestrictionCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    level: str
    restriction_type: str
    target_carrier_code: str | None = None
    target_product_code: str | None = None
    values: dict
    effective_date: date
    note: str = Field("", max_length=300)


class RestrictionChange(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    values: dict
    effective_date: date
    note: str = Field("", max_length=300)


class RestrictionEnd(BaseModel):
    effective_date: date
    note: str = Field("", max_length=300)


class EffectiveRuleOut(BaseModel):
    restriction_type: str
    party: str | None
    value: dict
    conflict: str | None
    sources: list[RestrictionOut]


class EffectiveOut(BaseModel):
    carrier_code: str | None
    carrier_product_code: str | None
    on: date
    rules: list[EffectiveRuleOut]


class RestrictionCatalogOut(BaseModel):
    levels: list[str]
    types: list[str]
    transaction_types: list[str]
    owner_types: list[str]
    plan_types: list[str]
    payment_methods: list[str]
