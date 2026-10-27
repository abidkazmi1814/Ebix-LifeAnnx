from app.modules.identity import service as identity
from app.modules.identity.permissions import Perm, Role
from tests.conftest import auth


def test_missing_token_is_401(client):
    r = client.get("/api/v1/me")
    assert r.status_code == 401
    assert r.headers["WWW-Authenticate"] == "Bearer"


def test_wrong_scheme_and_bad_key_are_401(client):
    assert client.get("/api/v1/me", headers={"Authorization": "Basic abc"}).status_code == 401
    assert client.get("/api/v1/me", headers={"Authorization": "Bearer nope"}).status_code == 401


def test_me_returns_principal(client):
    r = client.get("/api/v1/me", headers=auth("summit_advisor"))
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Alex Rivera"
    assert body["role"] == "advisor"
    assert "case:read_all" not in body["permissions"]


def test_revoked_key_is_rejected(client, db, seed):
    user = seed.users["lax_dev_summit_cm"]
    token = identity.issue_api_key(db, user)
    db.commit()
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 200
    from sqlalchemy import select

    from app.modules.identity.models import ApiKey

    key = db.scalar(select(ApiKey).where(ApiKey.key_hash == identity.hash_key(token)))
    identity.revoke_api_key(db, user.tenant_id, key.id)
    db.commit()
    assert client.get("/api/v1/me", headers={"Authorization": f"Bearer {token}"}).status_code == 401


def test_keys_are_stored_hashed(db):
    from sqlalchemy import select

    from app.modules.identity.models import ApiKey

    hashes = list(db.scalars(select(ApiKey.key_hash)))
    assert hashes and all(len(h) == 64 and not h.startswith("lax_") for h in hashes)


def test_permission_denied_is_403(client):
    assert client.get("/api/v1/users", headers=auth("summit_advisor")).status_code == 403
    r = client.get("/api/v1/users", headers=auth("summit_admin"))
    assert r.status_code == 200
    # Users list is tenant-scoped.
    assert all(u["email"].endswith("@summit.example") for u in r.json())


def test_role_matrix_core_rules():
    from app.modules.identity.permissions import ROLE_PERMISSIONS

    assert Perm.CASE_SUBMIT_OVERRIDE in ROLE_PERMISSIONS[Role.CASE_MANAGER]
    assert Perm.CASE_SUBMIT_OVERRIDE not in ROLE_PERMISSIONS[Role.ADVISOR]
    assert Perm.REVIEW_DECIDE in ROLE_PERMISSIONS[Role.REVIEWER]
    assert Perm.REVIEW_DECIDE not in ROLE_PERMISSIONS[Role.CASE_MANAGER]
    assert Perm.RULESET_MANAGE in ROLE_PERMISSIONS[Role.ADMIN]
    assert Perm.CASE_READ_ALL not in ROLE_PERMISSIONS[Role.ADVISOR]
