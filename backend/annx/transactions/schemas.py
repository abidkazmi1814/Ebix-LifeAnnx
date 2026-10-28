from datetime import datetime

from pydantic import BaseModel, Field

from annx.suitability.schemas import OptionIO


class TxCreate(BaseModel):
    state: str = Field(pattern=r"^[A-Z]{2}$")
    carrier_code: str
    product_code: str
    transaction_type: str = "new_business"
    environment: str = "test"


class TxSummary(BaseModel):
    id: str
    status: str
    transaction_type: str
    environment: str
    state: str
    carrier_code: str
    carrier_product_code: str
    product_name: str
    product_type: str
    product_version: str
    owner_name: str
    premium: float | None
    confirmation_number: str | None
    rep_user_id: str
    rep_name: str
    business_unit_id: str
    business_unit_name: str
    last_section: str
    data_version: int
    created_at: datetime
    updated_at: datetime
    submitted_at: datetime | None = None
    returned: bool = False  # declined at review and back with the rep
    transmitted_at: datetime | None = None
    rejected_at: datetime | None = None  # PD-07: "Rejected by carrier" flag; status stays transmitted
    reject_code: str | None = None
    reject_reason: str | None = None
    actions: list[str]


class ProductFacts(BaseModel):
    riders: list[str]
    allocations: list[dict]
    issue_age: dict | None
    premium: dict | None


class TxDetail(TxSummary):
    updated_by_name: str | None = None  # latest change; another firm's operator shows as "Another organization"
    data: dict
    sections: list[dict]  # [{id, label, saved}]
    product: ProductFacts


class SectionSave(BaseModel):
    section: str
    value: dict
    expected_version: int | None = None


class EventOut(BaseModel):
    kind: str
    detail: dict
    actor_id: str | None
    actor_name: str
    created_at: datetime


class AttemptOut(BaseModel):
    kind: str
    outcome: str
    reference: str | None
    detail: str | None
    correlation_id: str | None
    actor_name: str
    created_at: datetime


class TxQuestion(BaseModel):
    code: str
    group: str
    text: str
    help_text: str
    kind: str
    options: list[OptionIO]
    shown: bool
    required: bool


class TxQuestions(BaseModel):
    questions: list[TxQuestion]
    facts: dict
