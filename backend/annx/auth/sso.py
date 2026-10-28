"""Corporate SSO with OpenID Connect: authorization code flow with PKCE, state and nonce (LA-ACC-04).

Configured only through server-side settings (ANNX_SSO_ISSUER, _CLIENT_ID, _CLIENT_SECRET); with no issuer, SSO is
reported as not configured and nothing is attempted. The provider's discovery document gives the endpoints.

The ID token is received directly from the provider's token endpoint over TLS, authenticated with the client secret,
so — as OpenID Connect Core §3.1.3.7 allows for this flow — its signature is not re-checked here (that would need an
extra cryptography package); its issuer, audience, expiry and nonce are checked. The user must already be provisioned
with SSO allowed; the email claim must be verified (where the provider sends `email_verified`) and match.
"""

import base64
import hashlib
import json
import secrets
import time
from datetime import timedelta
from urllib.parse import urlencode

import httpx
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from annx.auth import service
from annx.auth.models import SsoRequest, UserAuth
from annx.config import AnnxSettings
from app.core.db import utcnow
from app.core.errors import AuthenticationError, ConflictError
from app.modules.identity.models import User

REQUEST_MINUTES = 10
_discovery_cache: dict[str, tuple[float, dict]] = {}


def configured(settings: AnnxSettings) -> bool:
    return bool(settings.sso_issuer and settings.sso_client_id and settings.sso_client_secret)


def redirect_uri(settings: AnnxSettings) -> str:
    return f"{settings.web_url.rstrip('/')}/api/annx/v1/auth/sso/callback"


def discovery(settings: AnnxSettings, client: httpx.Client) -> dict:
    issuer = settings.sso_issuer.rstrip("/")
    cached = _discovery_cache.get(issuer)
    if cached and cached[0] > time.time():
        return cached[1]
    if not issuer.startswith("https://") and not issuer.startswith(("http://localhost", "http://127.0.0.1")):
        raise ConflictError("the SSO issuer must use https")
    doc = client.get(f"{issuer}/.well-known/openid-configuration", timeout=10).raise_for_status().json()
    _discovery_cache[issuer] = (time.time() + 3600, doc)
    return doc


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def start(db: Session, settings: AnnxSettings, client: httpx.Client) -> str:
    """Return the identity provider URL to send the browser to."""
    if not configured(settings):
        raise ConflictError("SSO is not configured for this environment")
    doc = discovery(settings, client)
    state, nonce, verifier = secrets.token_urlsafe(32), secrets.token_urlsafe(32), secrets.token_urlsafe(64)
    db.execute(delete(SsoRequest).where(SsoRequest.created_at < utcnow() - timedelta(minutes=REQUEST_MINUTES)))
    db.add(SsoRequest(state=state, nonce=nonce, code_verifier=verifier, created_at=utcnow()))
    db.flush()
    params = {"response_type": "code", "client_id": settings.sso_client_id, "redirect_uri": redirect_uri(settings),
              "scope": settings.sso_scopes, "state": state, "nonce": nonce,
              "code_challenge": _b64(hashlib.sha256(verifier.encode()).digest()), "code_challenge_method": "S256"}
    return f"{doc['authorization_endpoint']}?{urlencode(params)}"


def _claims(id_token: str) -> dict:
    try:
        payload = id_token.split(".")[1]
        return json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
    except (IndexError, ValueError) as exc:
        raise AuthenticationError("the identity provider returned an unreadable ID token") from exc


def finish(db: Session, settings: AnnxSettings, client: httpx.Client, code: str, state: str) -> service.NewSession:
    """The callback: check state, exchange the code, check the ID token, find the provisioned user, start a session."""
    if not configured(settings):
        raise ConflictError("SSO is not configured for this environment")
    req = db.get(SsoRequest, state)
    if req is None or req.used_at is not None or req.created_at < utcnow() - timedelta(minutes=REQUEST_MINUTES):
        raise AuthenticationError("This sign-in attempt expired. Start again.")
    req.used_at = utcnow()
    db.flush()
    doc = discovery(settings, client)
    resp = client.post(doc["token_endpoint"], timeout=15, data={
        "grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri(settings),
        "client_id": settings.sso_client_id, "client_secret": settings.sso_client_secret,
        "code_verifier": req.code_verifier})
    if resp.status_code != 200 or "id_token" not in resp.json():
        raise AuthenticationError("The identity provider did not complete the sign-in.")
    claims = _claims(resp.json()["id_token"])
    aud = claims.get("aud")
    audiences = aud if isinstance(aud, list) else [aud]
    if claims.get("iss", "").rstrip("/") != doc.get("issuer", settings.sso_issuer).rstrip("/"):
        raise AuthenticationError("The ID token comes from an unexpected issuer.")
    if settings.sso_client_id not in audiences:
        raise AuthenticationError("The ID token was issued for another application.")
    if claims.get("exp", 0) < time.time() or claims.get("nonce") != req.nonce:
        raise AuthenticationError("The ID token is expired or does not belong to this sign-in.")
    email = (claims.get("email") or claims.get("preferred_username") or "").strip().lower()
    if claims.get("email_verified") is False:
        raise AuthenticationError("Your identity provider has not verified your email address.")
    auth = db.scalar(select(UserAuth).where(UserAuth.email == email)) if email else None
    subject = f"{claims.get('iss')}|{claims.get('sub')}"
    if auth is None or not auth.sso_enabled or (auth.sso_subject and auth.sso_subject != subject):
        service._audit(db, auth.tenant_id if auth else _any_tenant(db), "annx.auth.sign_in_failed",
                       auth.user_id if auth else None, {"method": "sso", "reason": "not provisioned for SSO"})
        db.commit()
        raise AuthenticationError("Your account is not set up for SSO sign-in here. Contact your administrator.")
    user = db.get(User, auth.user_id)
    if user is None or not user.active:
        raise AuthenticationError("Your account is not active.")
    auth.sso_subject = auth.sso_subject or subject  # link on first use
    auth.last_login_at = now = utcnow()
    session = service.start_session(db, settings, user, "sso")
    service._audit(db, auth.tenant_id, "annx.auth.signed_in", user.id, {"method": "sso", "at": now.isoformat()})
    return session


def _any_tenant(db: Session) -> str:
    """Failed SSO for an unknown email still leaves a trace, in the platform operator's chain."""
    from annx.organization.models import PartnerProfile

    t = db.scalar(select(PartnerProfile.tenant_id).where(PartnerProfile.partner_type == "platform"))
    return t or db.scalar(select(PartnerProfile.tenant_id)) or ""
