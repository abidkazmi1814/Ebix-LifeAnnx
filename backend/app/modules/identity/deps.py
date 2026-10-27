from collections.abc import Callable

from fastapi import Depends, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.core.deps import get_db
from app.core.errors import AuthenticationError, PermissionDenied
from app.modules.identity.permissions import Perm, Principal
from app.modules.identity.service import ApiKeyAuthProvider, AuthProvider

_default_provider = ApiKeyAuthProvider()
# Declares the bearer scheme in OpenAPI so /docs has an "Authorize" button; validation happens below.
_bearer = HTTPBearer(auto_error=False, description="Development API key, e.g. lax_dev_summit_cm")


def get_auth_provider(request: Request) -> AuthProvider:
    return getattr(request.app.state, "auth_provider", _default_provider)


def get_principal(
    request: Request,
    db: Session = Depends(get_db),
    provider: AuthProvider = Depends(get_auth_provider),
    _: HTTPAuthorizationCredentials | None = Depends(_bearer),
) -> Principal:
    header = request.headers.get("Authorization", "")
    scheme, _, token = header.partition(" ")
    if scheme.lower() != "bearer" or not token.strip():
        raise AuthenticationError("missing bearer token")
    principal = provider.authenticate(db, token.strip())
    if principal is None:
        raise AuthenticationError("invalid or revoked API key")
    return principal


def require(*perms: Perm) -> Callable[..., Principal]:
    def _dep(principal: Principal = Depends(get_principal)) -> Principal:
        missing = [p for p in perms if not principal.has(p)]
        if missing:
            raise PermissionDenied(f"role '{principal.role}' lacks permission {missing[0].value}")
        return principal

    return _dep
