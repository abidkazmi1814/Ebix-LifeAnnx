from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class _Section(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ConsumerProfile(_Section):
    age: int | None = Field(default=None, ge=0, le=120)
    annual_income: float | None = Field(default=None, ge=0)
    net_worth: float | None = None
    liquid_net_worth: float | None = None
    liquidity_needs: float | None = Field(default=None, ge=0, description="Cash the client must keep available")
    investment_objective: Literal["growth", "income", "preservation", "accumulation", "legacy"] | None = None
    risk_tolerance: Literal["conservative", "moderate", "aggressive"] | None = None
    time_horizon_years: float | None = Field(default=None, ge=0)
    tax_status: Literal["qualified", "non_qualified"] | None = None
    financial_experience: Literal["none", "limited", "moderate", "extensive"] | None = None
    existing_annuities: float | None = Field(default=None, ge=0)
    source_of_funds: str | None = None


class Recommendation(_Section):
    product_type: str | None = None
    product_name: str | None = None
    carrier_name: str | None = None
    premium: float | None = Field(default=None, ge=0)
    surrender_period_years: float | None = Field(default=None, ge=0)
    riders: list[str] = Field(default_factory=list)
    annual_fees_pct: float | None = Field(default=None, ge=0)


class Alternative(_Section):
    description: str = Field(min_length=1, max_length=500)
    reason_not_selected: str = Field(default="", max_length=1000)


class Disclosures(_Section):
    buyers_guide: bool = False
    product_disclosure: bool = False
    surrender_charges: bool = False
    producer_relationship_and_compensation: bool = False


class ReplacementInfo(_Section):
    is_replacement: bool = False
    type: Literal["1035", "internal", "external", "none"] | None = None
    comparison_completed: bool = False
    existing_surrender_charge: float | None = None
    benefits_lost: str | None = None
    comparison_notes: str | None = None


class ReviewUpdate(BaseModel):
    consumer_profile: ConsumerProfile | None = None
    recommendation: Recommendation | None = None
    rationale: str | None = Field(default=None, max_length=10000)
    alternatives: list[Alternative] | None = None
    disclosures: Disclosures | None = None
    replacement: ReplacementInfo | None = None


class CheckResult(BaseModel):
    code: str
    title: str
    severity: Literal["blocker", "warning"]
    passed: bool
    message: str
    field: str


class CheckRun(BaseModel):
    checks_version: str
    data_version: int
    checked_at: datetime
    results: list[CheckResult]
    open_blockers: list[str]
    open_warnings: list[str]


class ReviewOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    status: str
    consumer_profile: dict
    recommendation: dict
    rationale: str
    alternatives: list
    disclosures: dict
    replacement: dict
    data_version: int
    check_results: dict
    created_by: str | None
    created_at: datetime
    updated_at: datetime
    submitted_by: str | None
    submitted_at: datetime | None
    decided_by: str | None
    decided_at: datetime | None
    decision_reason: str | None
    override_reason: str | None


class ReviewQueueItem(BaseModel):
    id: str
    case_id: str
    case_number: str
    advisor_name: str
    product_name: str
    status: str
    submitted_at: datetime | None
    open_blockers: int


class DecisionRequest(BaseModel):
    action: Literal["approve", "return", "close"]
    reason: str | None = Field(default=None, max_length=4000)
    override_reason: str | None = Field(default=None, max_length=4000)
