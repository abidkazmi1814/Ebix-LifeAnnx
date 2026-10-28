"""Sign-in: email/password, sessions, lockout, password reset and change, OpenID Connect SSO (LA-ACC-01…05).

The tests provision a QA account through the same service the admin command uses, with a generated password; no real
password and no real identity provider is used. SSO runs against a stand-in OpenID Connect provider served by an
httpx mock transport.
"""

import base64
import json
import secrets
import time
from datetime import timedelta
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from sqlalchemy import select, update

from annx.auth import passwords
from annx.auth import service as auth
from annx.auth.models import LoginSession, UserAuth
from annx.config import AnnxSettings
from annx.main import create_app
from annx.review.models import Notification
from app.core.db import utcnow
from app.modules.audit import service as audit
from app.modules.identity.models import User

API = "/api/annx/v1"
EMAIL = "qa.user@ebix.example"


def _pw() -> str:
    return "Qa!" + secrets.token_urlsafe(9) + "7a"  # meets the policy, different every run


@pytest.fixture
def account(db, seed):
    """A firm administrator at Summit given password and SSO sign-in, as the admin command would."""
    user = db.scalar(select(User).where(User.email == "sam.okafor@srs.example"))
    user.email = EMAIL
    password = _pw()
    auth.provision(db, user, password=password, password_enabled=True, sso_enabled=True)
    db.commit()
    return {"user_id": user.id, "password": password, "tenant_id": user.tenant_id}


def _login(client, password, email=EMAIL):
    return client.post(f"{API}/auth/login", json={"email": email, "password": password})


def _bearer(token):
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------- password sign-in


def test_login_gives_a_working_session(client, account, db):
    r = _login(client, account["password"])
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["token"].startswith("annx_s_") and out["method"] == "password" and out["idle_minutes"] == 20
    me = client.get(f"{API}/me", headers=_bearer(out["token"]))
    assert me.status_code == 200 and me.json()["name"] == "Sam Okafor"
    assert client.get(f"{API}/business-units", headers=_bearer(out["token"])).status_code == 200  # same rights
    stored = db.scalar(select(UserAuth).where(UserAuth.email == EMAIL))
    assert stored.password_hash.startswith("scrypt$") and account["password"] not in stored.password_hash
    assert out["token"] not in json.dumps([s.token_hash for s in db.scalars(select(LoginSession))])


def test_email_is_case_insensitive_and_errors_reveal_nothing(client, account):
    assert _login(client, account["password"], EMAIL.upper()).status_code == 200
    wrong = _login(client, "Wrong!pass1")
    unknown = _login(client, "Wrong!pass1", "nobody@ebix.example")
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json()["error"]["message"] == unknown.json()["error"]["message"] == auth.BAD_CREDENTIALS


def test_lockout_after_repeated_failures(client, account, db):
    for _ in range(4):
        assert _login(client, "Wrong!pass1").json()["error"]["message"] == auth.BAD_CREDENTIALS
    assert _login(client, "Wrong!pass1").json()["error"]["message"] == auth.LOCKED
    assert _login(client, account["password"]).json()["error"]["message"] == auth.LOCKED  # even the right one
    db.execute(update(UserAuth).where(UserAuth.email == EMAIL).values(locked_until=utcnow() - timedelta(seconds=1)))
    db.commit()
    assert _login(client, account["password"]).status_code == 200


def test_sso_only_account_cannot_use_a_password(client, account, db):
    db.execute(update(UserAuth).where(UserAuth.email == EMAIL).values(password_enabled=False))
    db.commit()
    assert _login(client, account["password"]).status_code == 401


# ---------------------------------------------------------------- sessions


def test_logout_ends_the_session(client, account):
    token = _login(client, account["password"]).json()["token"]
    assert client.post(f"{API}/auth/logout", headers=_bearer(token)).status_code == 204
    assert client.get(f"{API}/me", headers=_bearer(token)).status_code == 401


def test_idle_and_absolute_expiry(client, account, db):
    token = _login(client, account["password"]).json()["token"]
    db.execute(update(LoginSession).values(last_seen_at=utcnow() - timedelta(minutes=21)))
    db.commit()
    assert client.get(f"{API}/me", headers=_bearer(token)).status_code == 401
    assert db.scalar(select(LoginSession.ended_reason)) == "idle"
    token = _login(client, account["password"]).json()["token"]
    db.execute(update(LoginSession).where(LoginSession.revoked_at.is_(None))
               .values(expires_at=utcnow() - timedelta(seconds=1)))
    db.commit()
    assert client.get(f"{API}/me", headers=_bearer(token)).status_code == 401


def test_protected_apis_need_a_valid_token(client):
    assert client.get(f"{API}/me").status_code == 401
    assert client.get(f"{API}/me", headers=_bearer("annx_s_madeup")).status_code == 401
    assert client.get(f"{API}/transactions", headers=_bearer("annx_s_madeup")).status_code == 401
    assert client.get(f"{API}/me", headers=_bearer("annx_dev_rep")).status_code == 200  # dev keys still work


def test_config(client):
    c = client.get(f"{API}/auth/config").json()
    assert c == {"password": True, "sso": False, "sso_provider_name": "Corporate SSO", "idle_minutes": 20,
                 "developer_keys": True}


# ---------------------------------------------------------------- passwords


def test_policy():
    assert passwords.policy_problems("short") == ["at least 8 characters", "an upper-case letter", "a number",
                                                  "a special character"]
    assert passwords.policy_problems("Valid!pass9") == []


def test_forgot_and_reset(client, account, db):
    r = client.post(f"{API}/auth/password/forgot", json={"email": EMAIL})
    assert r.status_code == 202
    same = client.post(f"{API}/auth/password/forgot", json={"email": "nobody@ebix.example"})
    assert same.json() == r.json()  # no account enumeration
    old_session = _login(client, account["password"]).json()["token"]
    note = db.scalar(select(Notification).where(Notification.kind == "password_reset"))
    token = note.body.split("token=")[1].split()[0]
    assert "reset-password?token=" in note.body and note.recipient_email == EMAIL
    weak = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": "weakpass"})
    assert weak.status_code == 422 and "upper-case" in weak.json()["error"]["message"]
    same_pw = client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": account["password"]})
    assert same_pw.status_code == 422 and "last 6" in same_pw.json()["error"]["message"]
    new = _pw()
    assert client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": new}).status_code == 204
    assert client.post(f"{API}/auth/password/reset", json={"token": token, "new_password": _pw()}).status_code == 409
    assert client.get(f"{API}/me", headers=_bearer(old_session)).status_code == 401  # sessions ended
    assert _login(client, account["password"]).status_code == 401 and _login(client, new).status_code == 200


def test_expired_reset_link(client, account, db):
    auth.request_reset(db, client.app.state.settings, EMAIL)
    db.commit()
    from annx.auth.models import PasswordReset

    db.execute(update(PasswordReset).values(expires_at=utcnow() - timedelta(minutes=1)))
    db.commit()
    token = db.scalar(select(Notification.body).where(Notification.kind == "password_reset")).split("token=")[1]
    r = client.post(f"{API}/auth/password/reset", json={"token": token.split()[0], "new_password": _pw()})
    assert r.status_code == 409


def test_change_password(client, account):
    token = _login(client, account["password"]).json()["token"]
    bad = client.post(f"{API}/auth/password/change", headers=_bearer(token),
                      json={"current_password": "Nope!1234", "new_password": _pw()})
    assert bad.status_code == 401
    new = _pw()
    r = client.post(f"{API}/auth/password/change", headers=_bearer(token),
                    json={"current_password": account["password"], "new_password": new})
    assert r.status_code == 204 and _login(client, new).status_code == 200


def test_provisioning_rules(db, seed):
    rep = db.scalar(select(User).where(User.email == "alex.rivera@srs.example"))
    with pytest.raises(Exception, match="password is required"):
        auth.provision(db, rep, password=None, password_enabled=True, sso_enabled=False)
    other = db.scalar(select(User).where(User.email == "jordan.lee@srs.example"))
    auth.provision(db, rep, password=None, password_enabled=False, sso_enabled=True)
    other.email = "Alex.Rivera@srs.example"
    with pytest.raises(Exception, match="already signs in"):
        auth.provision(db, other, password=None, password_enabled=False, sso_enabled=True)


# ---------------------------------------------------------------- SSO (OpenID Connect)

ISSUER = "https://idp.example.test"
CLIENT_ID = "lifeannx-qa"


def _id_token(claims: dict) -> str:
    enc = lambda d: base64.urlsafe_b64encode(json.dumps(d).encode()).rstrip(b"=").decode()  # noqa: E731
    return f"{enc({'alg': 'RS256'})}.{enc(claims)}.sig"


class FakeIdP:
    """A stand-in OpenID Connect provider: discovery and token endpoints."""

    def __init__(self) -> None:
        self.claims: dict = {}
        self.token_requests: list[dict] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        if request.url.path == "/.well-known/openid-configuration":
            return httpx.Response(200, json={"issuer": ISSUER, "authorization_endpoint": f"{ISSUER}/authorize",
                                             "token_endpoint": f"{ISSUER}/token"})
        if request.url.path == "/token":
            form = parse_qs(request.content.decode())
            self.token_requests.append(form)
            return httpx.Response(200, json={"id_token": _id_token(self.claims), "access_token": "x"})
        return httpx.Response(404)


@pytest.fixture
def sso_client(settings, database, seed, account):
    sso_settings = AnnxSettings(env="test", database_url=settings.database_url, outbox_dir=settings.outbox_dir,
                                sso_issuer=ISSUER, sso_client_id=CLIENT_ID, sso_client_secret="test-secret",
                                sso_provider_name="Ebix Microsoft Entra ID")
    from fastapi.testclient import TestClient

    idp = FakeIdP()
    with TestClient(create_app(sso_settings, database), follow_redirects=False) as c:
        c.app.state.http = httpx.Client(transport=httpx.MockTransport(idp))
        yield c, idp


def _start(c):
    r = c.get(f"{API}/auth/sso/start")
    assert r.status_code == 302
    q = parse_qs(urlparse(r.headers["location"]).query)
    return r.headers["location"], {k: v[0] for k, v in q.items()}


def test_sso_start_redirects_with_pkce_state_and_nonce(sso_client):
    c, _ = sso_client
    assert c.get(f"{API}/auth/config").json()["sso"] is True
    location, q = _start(c)
    assert location.startswith(f"{ISSUER}/authorize?")
    assert q["client_id"] == CLIENT_ID and q["response_type"] == "code" and q["code_challenge_method"] == "S256"
    assert q["redirect_uri"] == "http://localhost:5273/api/annx/v1/auth/sso/callback"
    assert len(q["state"]) > 30 and len(q["nonce"]) > 30 and "test-secret" not in location


def test_sso_callback_signs_in_the_provisioned_user(sso_client, db):
    c, idp = sso_client
    _, q = _start(c)
    idp.claims = {"iss": ISSUER, "aud": CLIENT_ID, "exp": time.time() + 300, "nonce": q["nonce"], "sub": "abc",
                  "email": EMAIL.upper(), "email_verified": True}
    r = c.get(f"{API}/auth/sso/callback", params={"code": "the-code", "state": q["state"]})
    assert r.status_code == 302 and r.headers["location"].startswith("http://localhost:5273/sso/complete#token=")
    token = r.headers["location"].split("#token=")[1].split("&")[0]
    assert c.get(f"{API}/me", headers=_bearer(token)).json()["name"] == "Sam Okafor"
    assert idp.token_requests[0]["code_verifier"] and idp.token_requests[0]["client_secret"] == ["test-secret"]
    assert db.scalar(select(UserAuth.sso_subject).where(UserAuth.email == EMAIL)) == f"{ISSUER}|abc"
    again = c.get(f"{API}/auth/sso/callback", params={"code": "the-code", "state": q["state"]})
    assert "expired" in again.headers["location"]  # a state is used once


@pytest.mark.parametrize(("change", "message"), [
    ({"aud": "someone-else"}, "another application"),
    ({"iss": "https://evil.example"}, "unexpected issuer"),
    ({"nonce": "wrong"}, "does not belong"),
    ({"exp": 1}, "expired"),
    ({"email": "nobody@ebix.example"}, "not set up for SSO"),
    ({"email_verified": False}, "not verified"),
])
def test_sso_rejects_bad_tokens(sso_client, change, message):
    c, idp = sso_client
    _, q = _start(c)
    idp.claims = {"iss": ISSUER, "aud": CLIENT_ID, "exp": time.time() + 300, "nonce": q["nonce"], "sub": "abc",
                  "email": EMAIL, "email_verified": True, **change}
    r = c.get(f"{API}/auth/sso/callback", params={"code": "c", "state": q["state"]})
    assert r.status_code == 302 and "/login?sso_error=" in r.headers["location"]
    assert message.replace(" ", "%20") in r.headers["location"]


def test_sso_not_allowed_for_password_only_account(sso_client, db):
    c, idp = sso_client
    db.execute(update(UserAuth).where(UserAuth.email == EMAIL).values(sso_enabled=False))
    db.commit()
    _, q = _start(c)
    idp.claims = {"iss": ISSUER, "aud": CLIENT_ID, "exp": time.time() + 300, "nonce": q["nonce"], "sub": "s",
                  "email": EMAIL}
    assert "not%20set%20up%20for%20SSO" in c.get(f"{API}/auth/sso/callback",
                                                   params={"code": "c", "state": q["state"]}).headers["location"]


def test_sso_not_configured(client):
    r = client.get(f"{API}/auth/sso/start", follow_redirects=False)
    assert r.status_code == 302 and "SSO%20is%20not%20configured" in r.headers["location"]


def test_sign_in_is_audited(client, account, db):
    token = _login(client, account["password"]).json()["token"]
    _login(client, "Wrong!pass1")
    client.post(f"{API}/auth/logout", headers=_bearer(token))
    from app.modules.audit.models import AuditEvent

    actions = list(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == account["tenant_id"],
                                                              AuditEvent.action.like("annx.auth.%"))))
    assert {"annx.auth.provisioned", "annx.auth.signed_in", "annx.auth.sign_in_failed",
            "annx.auth.signed_out"} <= set(actions)
    payloads = json.dumps([e.payload for e in db.scalars(select(AuditEvent))])
    assert account["password"] not in payloads and token not in payloads
    assert audit.verify_chain(db, account["tenant_id"]).ok
