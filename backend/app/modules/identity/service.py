"""Identity service: tenants, users, dev API keys and authentication.

Authentication sits behind the AuthProvider protocol so an SSO/OIDC provider can replace
the development API keys without touching the rest of the code.
"""

import hashlib
import secrets
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.db import get_scoped, new_id, utcnow
from app.core.errors import ValidationFailed
from app.modules.identity.models import ApiKey, Tenant, User
from app.modules.identity.permissions import Principal, Role

KEY_PREFIX = "lax_"


def hash_key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def create_tenant(db: Session, slug: str, name: str) -> Tenant:
    tenant_id = new_id()
    tenant = Tenant(id=tenant_id, tenant_id=tenant_id, slug=slug, name=name)
    db.add(tenant)
    db.flush()
    return tenant


def create_user(db: Session, tenant_id: str, email: str, name: str, role: Role | str) -> User:
    try:
        role = Role(role)
    except ValueError as exc:
        raise ValidationFailed(f"unknown role {role!r}") from exc
    user = User(tenant_id=tenant_id, email=email.lower(), name=name, role=role.value)
    db.add(user)
    db.flush()
    return user


def issue_api_key(db: Session, user: User, token: str | None = None, label: str = "dev") -> str:
    """Create a key and return the plaintext once. `token` lets dev seeds use fixed, documented keys."""
    token = token or KEY_PREFIX + secrets.token_urlsafe(32)
    db.add(
        ApiKey(tenant_id=user.tenant_id, user_id=user.id, prefix=token[:12], key_hash=hash_key(token), label=label)
    )
    db.flush()
    return token


def principal_for(user: User) -> Principal:
    return Principal(tenant_id=user.tenant_id, user_id=user.id, role=Role(user.role), name=user.name)


def get_user(db: Session, tenant_id: str, user_id: str) -> User:
    return get_scoped(db, User, user_id, tenant_id)


def list_users(db: Session, tenant_id: str, role: Role | None = None) -> list[User]:
    q = select(User).where(User.tenant_id == tenant_id).order_by(User.name)
    if role:
        q = q.where(User.role == role.value)
    return list(db.scalars(q))


def find_user_by_email(db: Session, tenant_id: str, email: str) -> User | None:
    return db.scalar(select(User).where(User.tenant_id == tenant_id, User.email == email.lower()))


def user_names(db: Session, tenant_id: str, user_ids: set[str]) -> dict[str, str]:
    if not user_ids:
        return {}
    rows = db.execute(select(User.id, User.name).where(User.tenant_id == tenant_id, User.id.in_(user_ids)))
    return {uid: name for uid, name in rows}


def get_tenant(db: Session, tenant_id: str) -> Tenant:
    return get_scoped(db, Tenant, tenant_id, tenant_id)


class AuthProvider(Protocol):
    def authenticate(self, db: Session, bearer_token: str) -> Principal | None: ...


class ApiKeyAuthProvider:
    def authenticate(self, db: Session, bearer_token: str) -> Principal | None:
        key = db.scalar(select(ApiKey).where(ApiKey.key_hash == hash_key(bearer_token)))
        if key is None or key.revoked_at is not None:
            return None
        user = db.scalar(select(User).where(User.id == key.user_id, User.tenant_id == key.tenant_id))
        if user is None or not user.active:
            return None
        return principal_for(user)


def revoke_api_key(db: Session, tenant_id: str, key_id: str) -> None:
    key = get_scoped(db, ApiKey, key_id, tenant_id)
    key.revoked_at = utcnow()
