"""Full administrator access (user decision 2026-10-28): administrators hold every permission; every other role keeps
exactly the permissions it had; separation of duties still applies to administrators (see test_rules_api four-eyes
and test_review own-review tests)."""

from app.modules.identity.permissions import ROLE_PERMISSIONS, Perm, Role

API = "/api/v1"

# The permissions of the other roles before the change, kept on purpose: full admin access must not widen them.
BEFORE = {
    Role.ADVISOR: {"case:read", "case:edit", "case:submit", "task:manage", "rules:run", "review:edit", "ai:request",
                   "ai:dispose"},
    Role.CASE_MANAGER: {"case:read", "case:read_all", "case:edit", "case:submit", "case:submit_override",
                        "task:manage", "rules:run", "ruleset:view", "review:edit", "ai:request", "ai:dispose"},
    Role.REVIEWER: {"case:read", "case:read_all", "rules:run", "ruleset:view", "review:decide", "ai:request",
                    "ai:dispose", "audit:read"},
}


def test_administrators_hold_every_permission():
    assert ROLE_PERMISSIONS[Role.ADMIN] == frozenset(Perm)


def test_other_roles_keep_exactly_their_permissions():
    for role, perms in BEFORE.items():
        assert {p.value for p in ROLE_PERMISSIONS[role]} == perms, role


def test_the_screens_see_the_same_permissions_the_server_enforces(client):
    me = client.get(f"{API}/me", headers={"Authorization": "Bearer lax_dev_summit_admin"}).json()
    assert me["role"] == "admin" and set(me["permissions"]) == {p.value for p in Perm}
    advisor = client.get(f"{API}/me", headers={"Authorization": "Bearer lax_dev_summit_advisor"}).json()
    assert set(advisor["permissions"]) == BEFORE[Role.ADVISOR]
