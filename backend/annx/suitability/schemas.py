from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class OptionIO(BaseModel):
    code: str
    label: str
    score: int = 0
    flag: str = "none"


class QuestionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    group_id: str
    code: str
    text: str
    help_text: str
    kind: str
    options: list[OptionIO]
    required: bool
    display_condition: dict | None
    required_condition: dict | None
    position: int
    active: bool
    version: int


class GroupOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    threshold: int | None
    position: int
    active: bool
    version: int
    questions: list[QuestionOut] = []


class StopOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    code: str
    name: str
    description: str
    active: bool
    version: int


class ConfigOut(BaseModel):
    groups: list[GroupOut]
    review_stops: list[StopOut]
    facts: dict[str, str]  # facts conditions may use
    rules: dict[str, str]  # the prototype defaults that apply


class GroupCreate(BaseModel):
    code: str
    name: str = Field(min_length=2, max_length=200)
    threshold: int | None = None
    position: int | None = None
    note: str = Field("", max_length=300)


class GroupUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    threshold: int | None = None
    clear_threshold: bool = False
    position: int | None = None
    active: bool | None = None
    note: str = Field("", max_length=300)


class QuestionCreate(BaseModel):
    group_id: str
    code: str
    text: str = Field(min_length=3, max_length=500)
    help_text: str = Field("", max_length=500)
    kind: str = "single_choice"
    options: list[OptionIO]
    required: bool = True
    display_condition: dict | None = None
    required_condition: dict | None = None
    position: int | None = None
    note: str = Field("", max_length=300)


class QuestionUpdate(BaseModel):
    """Only the fields sent are changed; send null for a condition to remove it."""

    group_id: str | None = None
    text: str | None = Field(None, min_length=3, max_length=500)
    help_text: str | None = Field(None, max_length=500)
    kind: str | None = None
    options: list[OptionIO] | None = None
    required: bool | None = None
    display_condition: dict | None = None
    required_condition: dict | None = None
    position: int | None = None
    active: bool | None = None
    note: str = Field("", max_length=300)


class StopCreate(BaseModel):
    code: str
    name: str = Field(min_length=2, max_length=200)
    description: str = Field("", max_length=500)
    note: str = Field("", max_length=300)


class StopUpdate(BaseModel):
    name: str | None = Field(None, min_length=2, max_length=200)
    description: str | None = Field(None, max_length=500)
    active: bool | None = None
    note: str = Field("", max_length=300)


class HistoryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    entity_type: str
    entity_id: str
    version: int
    action: str
    snapshot: dict
    changed_by: str | None
    changed_by_name: str = ""
    note: str
    created_at: datetime


class EvaluateRequest(BaseModel):
    facts: dict = {}
    answers: dict[str, str | list[str]] = {}


class GroupScore(BaseModel):
    code: str
    name: str
    score: int
    threshold: int | None
    routes: bool


class FlaggedOut(BaseModel):
    question_code: str
    question: str
    answer: str
    flag: str


class IssueOut(BaseModel):
    question_code: str
    message: str


class EvaluateOut(BaseModel):
    score: int
    groups: list[GroupScore]
    auto_fail: list[FlaggedOut]
    warnings: list[FlaggedOut]
    errors: list[IssueOut]
    shown: list[str]
    review_required: bool
    review_stop: StopOut | None
    reasons: list[str]
