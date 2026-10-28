"""Sign-in: password credentials, sessions, password resets and SSO requests (LA-ACC-01…05). Migration 0011.

Nothing secret is stored in clear: passwords are scrypt hashes; session and reset tokens are SHA-256 hashes; the SSO
code verifier lives only until the callback.
"""

from datetime import datetime

from sqlalchemy import ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base, TenantScoped


class UserAuth(TenantScoped, Base):
    """How a user may sign in. One row per user; the email is unique across all partners (it is the login name)."""

    __tablename__ = "annx_user_auth"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), unique=True)
    email: Mapped[str] = mapped_column(String(320), unique=True)  # stored lower-case
    password_enabled: Mapped[bool] = mapped_column(default=False)
    sso_enabled: Mapped[bool] = mapped_column(default=False)
    password_hash: Mapped[str | None] = mapped_column(String(300), default=None)
    password_set_at: Mapped[datetime | None] = mapped_column(default=None)
    failed_count: Mapped[int] = mapped_column(default=0)
    locked_until: Mapped[datetime | None] = mapped_column(default=None)
    sso_subject: Mapped[str | None] = mapped_column(String(255), default=None)  # issuer|sub once linked
    last_login_at: Mapped[datetime | None] = mapped_column(default=None)


class PasswordHistory(TenantScoped, Base):
    """Previous password hashes, so the last six cannot be reused (LA-ACC-03)."""

    __tablename__ = "annx_password_history"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    password_hash: Mapped[str] = mapped_column(String(300))


class LoginSession(TenantScoped, Base):
    """A signed-in session. The bearer token is never stored, only its SHA-256."""

    __tablename__ = "annx_session"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    method: Mapped[str] = mapped_column(String(10))  # password | sso
    expires_at: Mapped[datetime] = mapped_column()  # absolute end
    last_seen_at: Mapped[datetime] = mapped_column()  # for the idle timeout
    revoked_at: Mapped[datetime | None] = mapped_column(default=None)
    ended_reason: Mapped[str] = mapped_column(String(20), default="")


class PasswordReset(TenantScoped, Base):
    """A one-time reset link, valid 24 hours (LA-ACC-02)."""

    __tablename__ = "annx_password_reset"

    tenant_id: Mapped[str] = mapped_column(ForeignKey("tenants.id"), index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True)
    expires_at: Mapped[datetime] = mapped_column()
    used_at: Mapped[datetime | None] = mapped_column(default=None)


class SsoRequest(Base):
    """An SSO sign-in in progress: state, nonce and PKCE verifier until the identity provider calls back."""

    __tablename__ = "annx_sso_request"

    state: Mapped[str] = mapped_column(String(64), primary_key=True)
    nonce: Mapped[str] = mapped_column(String(64))
    code_verifier: Mapped[str] = mapped_column(String(128))
    created_at: Mapped[datetime] = mapped_column()
    used_at: Mapped[datetime | None] = mapped_column(default=None)
