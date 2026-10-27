from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.cases.models import ProductType


class CaseUpsert(BaseModel):
    """Partner (e.g. e-app vendor) case payload. The partner reference in the URL is the idempotency key."""

    product_type: ProductType
    product_name: str = ""
    carrier_name: str = ""
    advisor_email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=320)
    case_number: str | None = Field(default=None, max_length=40)
    app_data: dict = Field(default_factory=dict)


class CaseUpsertOut(BaseModel):
    case_id: str
    case_number: str
    partner_ref: str
    created: bool
    changed_sections: list[str]
    data_version: int


class DeadLetterOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    batch_id: str
    row_number: int
    raw: dict
    error: str
    resolved: bool
    created_at: datetime


class ImportResultOut(BaseModel):
    batch_id: str
    filename: str
    rows_total: int
    applied: int
    duplicates: int
    dead_lettered: int
    dead_letters: list[DeadLetterOut]


class ImportBatchOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    rows_total: int
    applied: int
    duplicates: int
    dead_lettered: int
    created_by: str
    created_at: datetime
