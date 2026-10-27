from pydantic import BaseModel, ConfigDict

from app.modules.identity.permissions import ROLE_PERMISSIONS, Principal


class MeOut(BaseModel):
    tenant_id: str
    tenant_name: str
    user_id: str
    name: str
    role: str
    permissions: list[str]

    @classmethod
    def build(cls, p: Principal, tenant_name: str) -> "MeOut":
        return cls(
            tenant_id=p.tenant_id,
            tenant_name=tenant_name,
            user_id=p.user_id,
            name=p.name,
            role=p.role.value,
            permissions=sorted(perm.value for perm in ROLE_PERMISSIONS[p.role]),
        )


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    email: str
    name: str
    role: str
    active: bool
