from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.cases.models import ProductType
from app.modules.rules.engine import RuleLogicError, validate_logic

APPLIES_TO_VALUES = {"*", "life", "annuity", *(p.value for p in ProductType)}


class RuleIn(BaseModel):
    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9-]{1,31}$")
    severity: Literal["blocker", "warning", "info"]
    field: str = Field(min_length=1, max_length=120)
    applies_to: list[str] = Field(default_factory=lambda: ["*"], min_length=1)
    when: dict | None = None
    logic: dict
    message: str = Field(min_length=3, max_length=300)
    fix: str = Field(min_length=3, max_length=500)
    owner: Literal["advisor", "case_manager"]

    @field_validator("applies_to")
    @classmethod
    def _applies_to(cls, v: list[str]) -> list[str]:
        unknown = set(v) - APPLIES_TO_VALUES
        if unknown:
            raise ValueError(f"unknown applies_to values {sorted(unknown)}")
        return v

    @field_validator("logic", "when")
    @classmethod
    def _logic(cls, v: dict | None) -> dict | None:
        if v is not None:
            try:
                validate_logic(v)
            except RuleLogicError as exc:
                raise ValueError(str(exc)) from exc
        return v


class RuleSetCreate(BaseModel):
    name: str = Field(min_length=3, max_length=100)
    description: str = ""
    rules: list[RuleIn] = Field(min_length=1)

    @field_validator("rules")
    @classmethod
    def _unique_codes(cls, v: list[RuleIn]) -> list[RuleIn]:
        codes = [r.code for r in v]
        dupes = sorted({c for c in codes if codes.count(c) > 1})
        if dupes:
            raise ValueError(f"duplicate rule codes {dupes}")
        return v


class RuleOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    severity: str
    field: str
    applies_to: list[str]
    when: dict | None
    logic: dict
    message: str
    fix: str
    owner: str


class RuleSetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    name: str
    version: int
    description: str
    status: str
    created_by: str
    created_at: datetime
    activated_by: str | None
    activated_at: datetime | None
    retired_at: datetime | None
    rule_count: int = 0


class RuleSetDetailOut(RuleSetOut):
    rules: list[RuleOut]


class FindingOut(BaseModel):
    rule_code: str
    rule_version: int
    rule_set_id: str
    severity: str
    field: str
    message: str
    fix: str
    owner: str


class RunOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    data_version: int
    engine_version: str
    input_hash: str
    rule_sets: list[dict]
    score: int
    blockers: int
    warnings: int
    findings: list[FindingOut]
    passed: list[str]
    not_applicable: list[str]
    trigger: str
    created_by: str | None
    created_at: datetime
    is_current: bool = True
