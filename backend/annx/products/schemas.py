from datetime import date, datetime

from pydantic import BaseModel, ConfigDict


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    from_status: str | None
    to_status: str
    actor_id: str | None
    note: str
    created_at: datetime


class ProfileRef(BaseModel):
    id: str
    code: str
    version: str
    status: str
    distributor_partner_code: str


class DistributorProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    environment: str
    code: str
    version: str
    name: str
    distributor_partner_code: str
    status: str
    validation_errors: list
    activated_at: datetime | None
    promoted_from_id: str | None
    linked_products: int = 0


class ProductProfileOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    environment: str
    carrier_product_code: str
    version: str
    name: str
    product_type: str
    status: str
    validation_errors: list
    scheduled_activation: date | None
    activated_at: datetime | None
    promoted_from_id: str | None
    message_id: str | None
    distributor_profiles: list[ProfileRef] = []
    blocking_profiles: list[ProfileRef] = []


class ProductProfileDetail(ProductProfileOut):
    definition: dict
    history: list[HistoryOut]


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    filename: str
    environment: str | None
    status: str
    sha256: str
    uploaded_by: str
    errors: list
    summary: dict
    created_at: datetime


class MessageDetail(MessageOut):
    history: list[HistoryOut]
    distributor_profiles: list[DistributorProfileOut]
    product_profiles: list[ProductProfileOut]


class ActivateRequest(BaseModel):
    activation_date: date | None = None  # none or a past date = activate now
