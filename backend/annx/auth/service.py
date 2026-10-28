"""Email/password sign-in, sessions, password reset and provisioning (LA-ACC-01…03, -05; SPEC FR-01, §10).

Sessions are bearer tokens accepted by the same LifeAnnx authentication hook the development keys use
(`app.state.auth_provider`), so every protected API checks them the same way. A session ends after the idle timeout
(20 minutes by default — the distributor baseline in LA-ACC-05), after its absolute lifetime (8 hours), at sign-out,
or when the password changes. Failed passwords lock the account for a while. Messages never reveal whether an email
exists.
"""

import hashlib
import secrets
from dataclasses import dataclass
from datetime import timedelta

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from annx.auth import passwords
from annx.auth.models import LoginSession, PasswordHistory, PasswordReset, UserAuth
from annx.config import AnnxSettings
from annx.review.models import Notification
from app.core.db import utcnow
from app.core.errors import AuthenticationError, ConflictError, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity.models import User
from app.modules.identity.permissions import Principal
from app.modules.identity.service import ApiKeyAuthProvider, principal_for

SESSION_PREFIX = "annx_s_"
RESET_HOURS = 24
BAD_CREDENTIALS = "The email or password is incorrect."
LOCKED = "Too many failed attempts. Try again later or reset your password."


def _hash(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _audit(db: Session, tenant_id: str, action: str, user_id: str | None, payload: dict) -> None:
    audit.record(db, tenant_id=tenant_id, action=action, entity_type="sign_in", entity_id=user_id,
                 payload=payload, actor_id=user_id, actor_kind="user" if user_id else "system")


def find(db: Session, email: str) -> UserAuth | None:
    return db.scalar(select(UserAuth).where(UserAuth.email == email.strip().lower()))


# ---------------------------------------------------------------------------- sessions


@dataclass
class NewSession:
    token: str
    expires_at: str
    idle_minutes: int
    method: str


def start_session(db: Session, settings: AnnxSettings, user: User, method: str) -> NewSession:
    token = SESSION_PREFIX + secrets.token_urlsafe(32)
    now = utcnow()
    expires = now + timedelta(hours=settings.session_max_hours)
    db.add(LoginSession(tenant_id=user.tenant_id, user_id=user.id, token_hash=_hash(token), method=method,
                        expires_at=expires, last_seen_at=now))
    db.flush()
    return NewSession(token, expires.isoformat(), settings.session_idle_minutes, method)


def end_session(db: Session, token: str, reason: str = "signed_out") -> bool:
    s = db.scalar(select(LoginSession).where(LoginSession.token_hash == _hash(token)))
    if s is None or s.revoked_at is not None:
        return False
    s.revoked_at, s.ended_reason = utcnow(), reason
    db.flush()
    _audit(db, s.tenant_id, "annx.auth.signed_out", s.user_id, {"method": s.method, "reason": reason})
    return True


def end_all_sessions(db: Session, user_id: str, reason: str) -> None:
    db.execute(update(LoginSession).where(LoginSession.user_id == user_id, LoginSession.revoked_at.is_(None))
               .values(revoked_at=utcnow(), ended_reason=reason))


class SessionAuthProvider:
    """Sessions first, then the existing development keys (reused unchanged)."""

    def __init__(self, settings: AnnxSettings) -> None:
        self.settings = settings
        self.keys = ApiKeyAuthProvider()

    def authenticate(self, db: Session, bearer_token: str) -> Principal | None:
        if not bearer_token.startswith(SESSION_PREFIX):
            return self.keys.authenticate(db, bearer_token)
        s = db.scalar(select(LoginSession).where(LoginSession.token_hash == _hash(bearer_token)))
        if s is None or s.revoked_at is not None:
            return None
        now = utcnow()
        idle_limit = s.last_seen_at + timedelta(minutes=self.settings.session_idle_minutes)
        if now > s.expires_at or now > idle_limit:
            s.revoked_at, s.ended_reason = now, "expired" if now > s.expires_at else "idle"
            db.commit()
            return None
        user = db.get(User, s.user_id)
        if user is None or not user.active:
            return None
        if (now - s.last_seen_at).total_seconds() > 30:  # refresh the idle clock, without a write per request
            s.last_seen_at = now
            db.commit()
        return principal_for(user)


# ---------------------------------------------------------------------------- password sign-in


def login(db: Session, settings: AnnxSettings, email: str, password: str) -> NewSession:
    auth = find(db, email)
    now = utcnow()
    if auth is None or not auth.password_enabled or auth.password_hash is None:
        passwords.verify_password(password, passwords.DUMMY_HASH)  # same work either way
        raise AuthenticationError(BAD_CREDENTIALS)
    if auth.locked_until and auth.locked_until > now:
        raise AuthenticationError(LOCKED)
    user = db.get(User, auth.user_id)
    if not passwords.verify_password(password, auth.password_hash) or user is None or not user.active:
        auth.failed_count += 1
        locked = auth.failed_count >= settings.login_max_failures
        if locked:
            auth.locked_until, auth.failed_count = now + timedelta(minutes=settings.login_lock_minutes), 0
        _audit(db, auth.tenant_id, "annx.auth.sign_in_failed", auth.user_id, {"method": "password",
                                                                              "locked": locked})
        db.commit()
        raise AuthenticationError(LOCKED if locked else BAD_CREDENTIALS)
    auth.failed_count, auth.locked_until, auth.last_login_at = 0, None, now
    session = start_session(db, settings, user, "password")
    _audit(db, auth.tenant_id, "annx.auth.signed_in", user.id, {"method": "password"})
    return session


# ---------------------------------------------------------------------------- passwords


def _set_password(db: Session, auth: UserAuth, new_password: str) -> None:
    problems = passwords.policy_problems(new_password)
    if problems:
        raise ValidationFailed("The password needs " + ", ".join(problems) + ".", {"problems": problems})
    recent = list(db.scalars(select(PasswordHistory.password_hash).where(PasswordHistory.user_id == auth.user_id)
                             .order_by(PasswordHistory.created_at.desc()).limit(passwords.HISTORY)))
    if any(passwords.verify_password(new_password, h) for h in [auth.password_hash, *recent] if h):
        raise ValidationFailed(f"Choose a password you have not used in your last {passwords.HISTORY} passwords.")
    if auth.password_hash:
        db.add(PasswordHistory(tenant_id=auth.tenant_id, user_id=auth.user_id, password_hash=auth.password_hash))
    auth.password_hash, auth.password_set_at = passwords.hash_password(new_password), utcnow()
    auth.failed_count, auth.locked_until = 0, None
    db.flush()


def change_password(db: Session, user_id: str, current: str, new: str) -> None:
    auth = db.scalar(select(UserAuth).where(UserAuth.user_id == user_id))
    if auth is None or not auth.password_enabled or not passwords.verify_password(current, auth.password_hash):
        raise AuthenticationError("The current password is incorrect.")
    _set_password(db, auth, new)
    end_all_sessions(db, user_id, "password_changed")
    _audit(db, auth.tenant_id, "annx.auth.password_changed", user_id, {})


def request_reset(db: Session, settings: AnnxSettings, email: str) -> None:
    """LA-ACC-02: a one-time link valid 24 hours, sent to the outbox (PD-11). Silent when the email is unknown."""
    auth = find(db, email)
    if auth is None or not auth.password_enabled:
        return
    user = db.get(User, auth.user_id)
    if user is None or not user.active:
        return
    token = secrets.token_urlsafe(32)
    db.add(PasswordReset(tenant_id=auth.tenant_id, user_id=auth.user_id, token_hash=_hash(token),
                         expires_at=utcnow() + timedelta(hours=RESET_HOURS)))
    link = f"{settings.web_url.rstrip('/')}/reset-password?token={token}"
    db.add(Notification(tenant_id=auth.tenant_id, recipient_id=user.id, recipient_email=user.email, channel="email",
                        kind="password_reset", subject="Reset your Ebix LifeAnnx password",
                        body=f"Use this link within {RESET_HOURS} hours to choose a new password: {link}\n"
                             "If you did not ask for this, ignore this message."))
    db.flush()
    _audit(db, auth.tenant_id, "annx.auth.reset_requested", user.id, {})


def reset_password(db: Session, token: str, new_password: str) -> None:
    r = db.scalar(select(PasswordReset).where(PasswordReset.token_hash == _hash(token)))
    if r is None or r.used_at is not None or r.expires_at < utcnow():
        raise ConflictError("This reset link is not valid any more. Ask for a new one.")
    auth = db.scalar(select(UserAuth).where(UserAuth.user_id == r.user_id))
    if auth is None or not auth.password_enabled:
        raise ConflictError("This reset link is not valid any more. Ask for a new one.")
    _set_password(db, auth, new_password)
    r.used_at = utcnow()
    end_all_sessions(db, r.user_id, "password_reset")
    _audit(db, auth.tenant_id, "annx.auth.password_reset", r.user_id, {})


# ---------------------------------------------------------------------------- provisioning (admin process)


def provision(db: Session, user: User, *, password: str | None, password_enabled: bool, sso_enabled: bool) -> UserAuth:
    """Give an existing user sign-in methods. The password, if any, comes from the caller (environment variable or
    hidden prompt) and is stored only as a hash."""
    email = user.email.strip().lower()
    clash = db.scalar(select(UserAuth).where(UserAuth.email == email, UserAuth.user_id != user.id))
    if clash is not None:
        raise ConflictError(f"{email} already signs in as another user")
    auth = db.scalar(select(UserAuth).where(UserAuth.user_id == user.id))
    if auth is None:
        auth = UserAuth(tenant_id=user.tenant_id, user_id=user.id, email=email, failed_count=0)
        db.add(auth)
    auth.password_enabled, auth.sso_enabled = password_enabled, sso_enabled
    if password_enabled:
        if password:
            _set_password(db, auth, password)
        elif not auth.password_hash:
            raise ValidationFailed("a password is required to enable password sign-in")
    db.flush()
    _audit(db, user.tenant_id, "annx.auth.provisioned", user.id,
           {"password": password_enabled, "sso": sso_enabled, "password_set": bool(password)})
    return auth
