"""Increment 1: business-unit hierarchy, roles composed of actions, assignments and scoping (SPEC FR-02, US-02/03)."""

import pytest
from sqlalchemy import select

from annx.identity import AnnxPrincipal, Grant, load_principal
from annx.organization.catalog import ACTION_BY_CODE, ACTIONS, ROLE_TEMPLATES
from annx.seed import seed_all
from annx.tests.conftest import auth
from app.modules.audit import service as audit
from app.modules.audit.models import AuditEvent
from app.modules.identity.service import principal_for

API = "/api/annx/v1"


def _units(client, who="firm_admin"):
    return {u["code"]: u for u in client.get(f"{API}/business-units", headers=auth(who)).json()}


def _roles(client, who="firm_admin"):
    return {r["name"]: r for r in client.get(f"{API}/roles", headers=auth(who)).json()}


def _users(client, who="firm_admin"):
    return {u["email"]: u for u in client.get(f"{API}/users", headers=auth(who)).json()}


# ---------------------------------------------------------------- catalogue and templates


def test_catalogue_covers_spec_actions_once():
    assert [a.spec_id for a in ACTIONS] == [f"ACT-{i:02d}" for i in range(1, 27)]
    assert len(ACTION_BY_CODE) == 26


def test_templates_only_use_actions_of_their_partner_type():
    for t in ROLE_TEMPLATES:
        for a in t.actions:
            assert t.partner_type in ACTION_BY_CODE[a].partner_types, (t.name, a)


def test_reviewer_template_has_no_edit_right():
    reviewer = next(t for t in ROLE_TEMPLATES if t.name == "Reviewer")
    assert "transaction.edit" not in reviewer.actions  # US-02 example


# ---------------------------------------------------------------- hierarchy and scope


def test_hierarchy_is_listed_in_tree_order(client):
    units = list(_units(client).values())
    assert [(u["code"], u["depth"]) for u in units] == [
        ("SRS", 0), ("EAST", 1), ("BOS", 2), ("NYC", 2), ("WEST", 1), ("DEN", 2)]
    assert units[2]["path"] == "Summit Ridge Securities / Eastern Region / Boston Branch"


def test_scope_follows_hierarchy_downward(db, seed):
    ops = load_principal(db, principal_for(seed.users["annx_dev_ops"]))  # Operations analyst at EAST
    units = {k.split(":")[1]: u.id for k, u in seed.units.items() if k.startswith("SRS01:")}
    scope = ops.units_for("status_of_business.view")
    assert scope == {units["EAST"], units["BOS"], units["NYC"]}
    assert ops.can("status_of_business.view", units["BOS"])
    assert not ops.can("status_of_business.view", units["DEN"])
    assert not ops.can("status_of_business.view", units["SRS"])  # not upward
    reviewer = load_principal(db, principal_for(seed.users["annx_dev_reviewer"]))  # all units
    assert reviewer.units_for("status_of_business.view") is None
    assert reviewer.can("status_of_business.view", units["DEN"])


def test_principal_without_action_has_empty_scope():
    p = AnnxPrincipal(tenant_id="t", user_id="u", name="n", partner_type="distributor", partner_code="X",
                      grants=(Grant("report.run", None),))
    assert p.units_for("transaction.edit") == set()
    assert not p.can("transaction.edit")


def test_me_returns_actions_grants_and_home_unit(client):
    me = client.get(f"{API}/me", headers=auth("rep")).json()
    assert me["persona"] == "Sales rep" and me["home_unit_name"] == "Boston Branch"
    assert "transaction.edit" in me["actions"] and "review.decide" not in me["actions"]
    assert all(g["business_unit_id"] == me["home_unit_id"] for g in me["grants"])
    reviewer = client.get(f"{API}/me", headers=auth("reviewer")).json()
    assert "transaction.edit" not in reviewer["actions"]
    assert all(g["business_unit_id"] is None for g in reviewer["grants"])


def test_create_and_move_business_units(client):
    units = _units(client)
    r = client.post(f"{API}/business-units", json={"name": "Hartford Branch", "code": "HFD",
                                                   "parent_id": units["EAST"]["id"]}, headers=auth("firm_admin"))
    assert r.status_code == 201 and r.json()["path"].endswith("Eastern Region / Hartford Branch")
    hfd = r.json()["id"]
    assert client.post(f"{API}/business-units", json={"name": "Dup", "code": "HFD", "parent_id": units["SRS"]["id"]},
                       headers=auth("firm_admin")).status_code == 409
    r = client.patch(f"{API}/business-units/{hfd}", json={"parent_id": units["WEST"]["id"]},
                     headers=auth("firm_admin"))
    assert r.status_code == 200 and r.json()["path"].endswith("Western Region / Hartford Branch")
    # cycles and moving the top unit are refused
    assert client.patch(f"{API}/business-units/{units['EAST']['id']}", json={"parent_id": units["BOS"]["id"]},
                        headers=auth("firm_admin")).status_code == 422
    assert client.patch(f"{API}/business-units/{units['SRS']['id']}", json={"parent_id": units["EAST"]["id"]},
                        headers=auth("firm_admin")).status_code == 422
    assert client.post(f"{API}/business-units", json={"name": "Bad code", "code": "bad code",
                                                      "parent_id": units["SRS"]["id"]},
                       headers=auth("firm_admin")).status_code == 422


# ---------------------------------------------------------------- roles composed of actions


def test_roles_from_actions_and_partner_type_limits(client):
    r = client.post(f"{API}/roles", json={"name": "Sales assistant", "description": "Prepares applications",
                                          "actions": ["status_of_business.view", "transaction.create",
                                                      "transaction.edit"]}, headers=auth("firm_admin"))
    assert r.status_code == 201 and r.json()["actions"] == ["status_of_business.view", "transaction.create",
                                                            "transaction.edit"]
    bad = client.post(f"{API}/roles", json={"name": "Uploader", "actions": ["profile.upload"]},
                      headers=auth("firm_admin"))
    assert bad.status_code == 422 and "not available to distributor" in bad.text
    unknown = client.post(f"{API}/roles", json={"name": "Unknown", "actions": ["nope"]}, headers=auth("firm_admin"))
    assert unknown.status_code == 422 and "unknown actions" in unknown.text
    assert client.post(f"{API}/roles", json={"name": "sales assistant", "actions": ["report.run"]},
                       headers=auth("firm_admin")).status_code == 409  # case-insensitive name


def test_role_update_changes_rights_immediately(client):
    roles = _roles(client)
    reviewer = roles["Reviewer"]
    r = client.put(f"{API}/roles/{reviewer['id']}", json={"actions": [*reviewer["actions"], "report.run"]},
                   headers=auth("firm_admin"))
    assert "report.run" in r.json()["actions"]
    assert "report.run" in client.get(f"{API}/me", headers=auth("reviewer")).json()["actions"]


def test_actions_endpoint_marks_partner_type(client):
    dist = {a["code"]: a["allowed"] for a in client.get(f"{API}/actions", headers=auth("rep")).json()}
    carrier = {a["code"]: a["allowed"] for a in client.get(f"{API}/actions", headers=auth("carrier_analyst")).json()}
    assert dist["transaction.create"] and not dist["profile.upload"]
    assert carrier["profile.upload"] and not carrier["transaction.create"]


# ---------------------------------------------------------------- users and assignments


def test_create_user_assign_and_remove_role(client):
    units = _units(client)
    r = client.post(f"{API}/users", json={"name": "Robin Park", "email": "robin.park@srs.example",
                                          "persona": "Sales assistant", "home_unit_id": units["NYC"]["id"]},
                    headers=auth("firm_admin"))
    assert r.status_code == 201 and r.json()["api_key"].startswith("lax_")
    user, key = r.json(), r.json()["api_key"]
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {key}"}).json()["actions"] == []
    role = _roles(client)["Sales rep"]
    r = client.post(f"{API}/users/{user['id']}/roles", json={"role_id": role["id"],
                                                             "business_unit_id": units["NYC"]["id"]},
                    headers=auth("firm_admin"))
    assert r.status_code == 201 and r.json()["assignments"][0]["business_unit_name"] == "New York Branch"
    assert client.post(f"{API}/users/{user['id']}/roles", json={"role_id": role["id"],
                                                                "business_unit_id": units["NYC"]["id"]},
                       headers=auth("firm_admin")).status_code == 409
    me = client.get(f"{API}/me", headers={"Authorization": f"Bearer {key}"}).json()
    assert "transaction.create" in me["actions"]
    assignment = r.json()["assignments"][0]["id"]
    assert client.delete(f"{API}/users/{user['id']}/roles/{assignment}",
                         headers=auth("firm_admin")).status_code == 204
    assert client.get(f"{API}/me", headers={"Authorization": f"Bearer {key}"}).json()["actions"] == []
    assert client.post(f"{API}/users", json={"name": "Dup", "email": "ROBIN.PARK@srs.example"},
                       headers=auth("firm_admin")).status_code == 409


def test_lockout_safeguard(client):
    users = _users(client)
    admin = users["sam.okafor@srs.example"]
    only = admin["assignments"][0]
    r = client.delete(f"{API}/users/{admin['id']}/roles/{only['id']}", headers=auth("firm_admin"))
    assert r.status_code == 409 and "nobody able to administer" in r.text
    roles = _roles(client)
    fa = roles["Firm administrator"]
    without_admin = [a for a in fa["actions"] if a != "organization.manage"]
    r = client.put(f"{API}/roles/{fa['id']}", json={"actions": without_admin}, headers=auth("firm_admin"))
    assert r.status_code == 409


# ---------------------------------------------------------------- authorization (US-02) and isolation


@pytest.mark.parametrize("who", ["rep", "reviewer", "ops", "auditor", "compliance"])
def test_non_admins_cannot_administer(client, who):
    units = _units(client)
    assert client.get(f"{API}/roles", headers=auth(who)).status_code == 403
    assert client.get(f"{API}/users", headers=auth(who)).status_code == 403
    r = client.post(f"{API}/business-units", json={"name": "X branch", "code": "XB", "parent_id": units["SRS"]["id"]},
                    headers=auth(who))
    assert r.status_code == 403 and "organization.manage" in r.text


def test_partners_are_isolated(client):
    summit = _units(client)
    harbor = _units(client, "harbor_admin")
    assert set(harbor) == {"HVF", "MAIN"}
    assert client.patch(f"{API}/business-units/{summit['BOS']['id']}", json={"name": "Hacked"},
                        headers=auth("harbor_admin")).status_code == 404
    summit_role = _roles(client)["Sales rep"]
    assert client.put(f"{API}/roles/{summit_role['id']}", json={"actions": ["report.run"]},
                      headers=auth("harbor_admin")).status_code == 404
    harbor_user = _users(client, "harbor_admin")["pat.morgan@hvf.example"]
    assert client.post(f"{API}/users/{harbor_user['id']}/roles", json={"role_id": summit_role["id"]},
                       headers=auth("firm_admin")).status_code == 404
    assert set(_users(client, "harbor_admin")) == {"pat.morgan@hvf.example", "jesse.lane@hvf.example"}


def test_every_partner_has_an_administrator(client):
    for who in ("firm_admin", "carrier_analyst", "operator", "harbor_admin"):
        assert "organization.manage" in client.get(f"{API}/me", headers=auth(who)).json()["actions"], who


# ---------------------------------------------------------------- audit and seed


def test_changes_are_audited(client, db, seed):
    units = _units(client)
    body = {"name": "Austin Branch", "code": "AUS", "parent_id": units["WEST"]["id"]}
    client.post(f"{API}/business-units", json=body, headers=auth("firm_admin"))
    client.post(f"{API}/roles", json={"name": "Read only", "actions": ["status_of_business.view"]},
                headers=auth("firm_admin"))
    actions = set(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == seed.tenants["annx-summit"].id)))
    assert {"annx.business_unit.created", "annx.role.created", "annx.role.seeded"} <= actions
    assert audit.verify_chain(db, seed.tenants["annx-summit"].id).ok


def test_seed_twice_adds_nothing(database, seed):
    with database.sessionmaker() as s:
        assert seed_all(s).created is False
