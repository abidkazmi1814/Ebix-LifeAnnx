from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.modules.cases.models import CaseStatus, ProductType, RequirementStatus, TaskStatus


class CaseCreate(BaseModel):
    case_number: str | None = Field(default=None, max_length=40)
    partner_ref: str | None = Field(default=None, max_length=100)
    product_type: ProductType
    product_name: str = ""
    carrier_name: str = ""
    advisor_user_id: str | None = None  # defaults to the caller when the caller is an advisor
    app_data: dict = Field(default_factory=dict)


class CaseUpdate(BaseModel):
    product_name: str | None = None
    carrier_name: str | None = None
    # Top-level sections in app_data are replaced as a whole (e.g. "beneficiaries", "forms").
    app_data: dict | None = None


class CaseSummaryOut(BaseModel):
    id: str
    case_number: str
    partner_ref: str | None
    product_type: str
    product_line: str
    product_name: str
    carrier_name: str
    status: str
    carrier_status: str | None
    advisor_user_id: str
    advisor_name: str
    client_name: str
    open_requirements: int
    overdue_requirements: int
    open_tasks: int
    updated_at: datetime


class CaseOut(CaseSummaryOut):
    app_data: dict
    data_version: int
    submitted_at: datetime | None
    submitted_by: str | None
    submit_override_reason: str | None
    created_at: datetime


class CaseEventOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    type: str
    source: str
    summary: str
    detail: dict
    actor_id: str | None
    occurred_at: datetime


class RequirementCreate(BaseModel):
    code: str = Field(max_length=48)
    description: str = Field(max_length=300)
    sla_days: int = Field(default=10, ge=1, le=365)


class RequirementUpdate(BaseModel):
    status: RequirementStatus


class RequirementOut(BaseModel):
    id: str
    code: str
    description: str
    status: str
    source: str
    opened_at: datetime
    sla_days: int
    due_at: datetime
    received_at: datetime | None
    overdue: bool
    days_open: int


class TaskCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    detail: str = ""
    owner_role: str = "case_manager"
    assignee_user_id: str | None = None


class TaskUpdate(BaseModel):
    status: TaskStatus | None = None
    assignee_user_id: str | None = None


class TaskOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    case_id: str
    title: str
    detail: str
    source: str
    rule_code: str | None
    rule_version: int | None
    field: str | None
    severity: str | None
    owner_role: str
    assignee_user_id: str | None
    status: str
    created_at: datetime
    completed_at: datetime | None


class TasksFromFindingsOut(BaseModel):
    created: list[TaskOut]
    skipped_existing: list[str]


class SubmitRequest(BaseModel):
    override_reason: str | None = Field(default=None, max_length=2000)


class SubmitOut(BaseModel):
    case_id: str
    status: CaseStatus
    submitted_at: datetime
    readiness_run_id: str
    score: int
    open_blockers: list[str]
    overridden: bool
