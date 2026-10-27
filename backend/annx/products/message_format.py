"""Synthetic carrier profile message format (prototype default PD-09).

SPEC §9 says carrier profile messages are ACORD-format product and distributor profiles, with the exact file
specification still to be confirmed (Q-03). Annx therefore uses this clearly labelled JSON stand-in. Only the
envelope and field types are checked here; business rules are checked per profile in products.validation.
"""

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

MESSAGE_TYPE = "annx.profile_message.v1"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Range(_Strict):
    min: float
    max: float


class CarrierRule(_Strict):
    """A carrier product rule, evaluated at validation (increment 6) by the deterministic rules engine."""

    code: str
    severity: Literal["blocker", "warning"]
    field: str
    message: str
    logic: dict


class Allocation(_Strict):
    code: str
    name: str


class DistributorProfileIn(_Strict):
    code: str = Field(min_length=2, max_length=40)
    version: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=200)
    distributor_partner_code: str


class ProductProfileIn(_Strict):
    carrier_product_code: str = Field(min_length=2, max_length=40)
    version: str = Field(min_length=1, max_length=20)
    name: str = Field(min_length=2, max_length=200)
    product_type: str
    states_available: list[str]
    issue_age: Range
    premium: Range
    surrender_period_years: float
    riders: list[str] = Field(default_factory=list)
    allocations: list[Allocation] = Field(default_factory=list)
    rules: list[CarrierRule] = Field(default_factory=list)
    distributor_profiles: list[str] = Field(description="Codes of distributor profiles this product binds to")


class ProfileMessageIn(_Strict):
    message_type: Literal["annx.profile_message.v1"]
    carrier_code: str
    environment: str
    distributor_profiles: list[DistributorProfileIn] = Field(default_factory=list)
    product_profiles: list[ProductProfileIn] = Field(default_factory=list)
