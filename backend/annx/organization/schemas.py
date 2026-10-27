from pydantic import BaseModel, Field


class ActionOut(BaseModel):
    code: str
    spec_id: str
    label: str
    area: str
    allowed: bool  # whether roles of the caller's partner type may include it


class UnitOut(BaseModel):
    id: str
    name: str
    code: str
    parent_id: str | None
    depth: int
    path: str  # "Root / Region / Branch"


class UnitCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    code: str = Field(pattern=r"^[A-Z0-9][A-Z0-9_-]{0,31}$")
    parent_id: str


class UnitUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=200)
    parent_id: str | None = None


class RoleOut(BaseModel):
    id: str
    name: str
    description: str
    actions: list[str]
    assignments: int


class RoleCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    description: str = Field(default="", max_length=300)
    actions: list[str] = Field(min_length=1)


class RoleUpdate(BaseModel):
    description: str | None = Field(default=None, max_length=300)
    actions: list[str] | None = Field(default=None, min_length=1)


class AssignmentOut(BaseModel):
    id: str
    role_id: str
    role_name: str
    business_unit_id: str | None
    business_unit_name: str  # "All business units" when unit is null


class UserOut(BaseModel):
    id: str
    name: str
    email: str
    persona: str
    home_unit_id: str | None
    home_unit_name: str | None
    active: bool
    assignments: list[AssignmentOut]


class UserCreate(BaseModel):
    name: str = Field(min_length=2, max_length=200)
    email: str = Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=320)
    persona: str = Field(default="", max_length=100)
    home_unit_id: str | None = None


class UserCreated(UserOut):
    api_key: str  # shown once; development key


class AssignmentCreate(BaseModel):
    role_id: str
    business_unit_id: str | None = None  # null = all business units


class GrantOut(BaseModel):
    action: str
    business_unit_id: str | None


class MeOut(BaseModel):
    tenant_id: str
    partner_name: str
    partner_type: str
    partner_code: str
    user_id: str
    name: str
    persona: str
    home_unit_id: str | None
    home_unit_name: str | None
    actions: list[str]
    grants: list[GrantOut]
