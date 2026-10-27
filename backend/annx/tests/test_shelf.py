"""Increment 3: distributor shelf, restrictions and product selection (LA-SHF-01…03, LA-RST-01…06; US-04, US-13,
US-14; BR-SHF-01…03, BR-TXN-01, BR-RST-01…05)."""

import csv
import io
from datetime import date, timedelta

import pytest

from annx.identity import load_principal
from annx.shelf import restrictions as rst
from annx.tests.conftest import auth
from app.core.db import utcnow
from app.modules.audit import service as audit
from app.modules.identity.service import principal_for

API = "/api/annx/v1"
TODAY = utcnow().date()


def _shelf(client, env="test", who="product_admin"):
    r = client.get(f"{API}/shelf", params={"environment": env}, headers=auth(who))
    assert r.status_code == 200, r.text
    return r.json()


def _entry(shelf, product):
    return next(e for e in shelf["products"] if e["carrier_product_code"] == product)


def _set(client, product, state, env="test", unit=None, who="product_admin", carrier="EAC01"):
    return client.put(f"{API}/shelf/products/{carrier}/{product}/activation",
                      json={"environment": env, "business_unit_id": unit, "state": state, "note": "test"},
                      headers=auth(who))


def _select(client, state="CA", txn="new_business", who="rep", env="test", unit=None):
    params = {"state": state, "transaction_type": txn, "environment": env}
    if unit:
        params["business_unit_id"] = unit
    r = client.get(f"{API}/product-selection", params=params, headers=auth(who))
    assert r.status_code == 200, r.text
    return {p["carrier_product_code"]: p for p in r.json()["products"]}


def _offered(selection):
    return sorted(code for code, p in selection.items() if p["offered"])


def _unit(seed, code):
    return seed.units[f"SRS01:{code}"].id


def _carrier_products(client, env):
    return {p["carrier_product_code"]: p for p in
            client.get(f"{API}/product-profiles", params={"environment": env}, headers=auth("carrier_analyst")).json()}


def _promote_and_activate(client, product):
    """Carrier side: promote a test product to preprod and activate it there with its distributor profile."""
    r = client.post(f"{API}/product-profiles/{_carrier_products(client, 'test')[product]['id']}/promote",
                    headers=auth("carrier_analyst"))
    assert r.status_code == 201, r.text
    for d in client.get(f"{API}/distributor-profiles", params={"environment": "preprod"},
                        headers=auth("carrier_analyst")).json():
        if d["code"] == "DP-SRS" and d["status"] == "ready":
            client.post(f"{API}/distributor-profiles/{d['id']}/activate", headers=auth("carrier_analyst"))
    r = client.post(f"{API}/product-profiles/{r.json()['id']}/activate", json={}, headers=auth("carrier_analyst"))
    assert r.json()["status"] == "active"


# ---------------------------------------------------------------- shelf (LA-SHF, US-13)


def test_seeded_shelf(client):
    shelf = _shelf(client)
    assert shelf["auto_activate"] is False
    codes = [e["carrier_product_code"] for e in shelf["products"]]
    assert codes == ["EAC-FIA-10", "EAC-FIA-7", "EAC-MYGA-5"]  # Bank Edition binds only to Harborview
    fia7 = _entry(shelf, "EAC-FIA-7")
    assert fia7["carrier_available"] and fia7["version"] == "2026.1" and fia7["firm_state"] == "on"
    assert fia7["firm"]["approved_by_name"] == "Taylor Brooks" and fia7["firm"]["mode"] == "manual"
    assert fia7["firm"]["approved_at"]
    myga = _entry(shelf, "EAC-MYGA-5")
    assert [(u["business_unit_name"], u["state"]) for u in myga["units"]] == [("Denver Branch", "off")]


def test_on_in_test_is_not_on_in_preprod(client):
    """AC-SHF-01 / BR-SHF-01: activation is per environment."""
    _promote_and_activate(client, "EAC-FIA-7")
    pre = _entry(_shelf(client, "preprod"), "EAC-FIA-7")
    assert pre["carrier_available"] and pre["firm_state"] == "off" and pre["firm"] is None
    sel = _select(client, env="preprod")
    assert not sel["EAC-FIA-7"]["offered"]
    assert "not switched on for Boston Branch in preprod" in sel["EAC-FIA-7"]["reasons"]
    assert _set(client, "EAC-FIA-7", "on", env="preprod").status_code == 200
    assert _select(client, env="preprod")["EAC-FIA-7"]["offered"]
    assert _entry(_shelf(client, "test"), "EAC-FIA-7")["firm"]["note"] == "selling agreement signed"


def test_cannot_switch_on_a_product_the_carrier_does_not_offer(client):
    r = _set(client, "EAC-FIA-7B", "on")
    assert r.status_code == 409 and "not available to your firm" in r.json()["error"]["message"]
    assert _set(client, "EAC-FIA-7", "on").status_code == 409  # already on
    assert _set(client, "EAC-FIA-7", "inherit").status_code == 422  # firm-wide is on or off


def test_business_unit_settings_nearest_wins(client, seed):
    """PD-16: a unit follows the nearest setting above it."""
    assert _offered(_select(client, who="rep")) == ["EAC-FIA-10", "EAC-FIA-7", "EAC-MYGA-5"]
    den = _select(client, who="rep2")
    assert not den["EAC-MYGA-5"]["offered"]
    assert den["EAC-MYGA-5"]["reasons"] == ["not switched on for Denver Branch in test"]
    assert _set(client, "EAC-MYGA-5", "inherit", unit=_unit(seed, "DEN")).status_code == 200
    assert _select(client, who="rep2")["EAC-MYGA-5"]["offered"]

    assert _set(client, "EAC-FIA-7", "off").status_code == 200
    assert _set(client, "EAC-FIA-7", "on", unit=_unit(seed, "EAST")).status_code == 200
    assert _select(client, who="rep")["EAC-FIA-7"]["offered"]  # Boston is under Eastern Region
    assert not _select(client, who="rep2")["EAC-FIA-7"]["offered"]


def test_history_records_approval_date_and_user(client, seed):
    """BR-SHF-02 / US-13."""
    _set(client, "EAC-FIA-10", "off")
    _set(client, "EAC-FIA-10", "on", unit=_unit(seed, "NYC"))
    r = client.get(f"{API}/shelf/history", params={"environment": "test", "product": "EAC-FIA-10"},
                   headers=auth("product_admin"))
    rows = r.json()
    assert [(x["state"], x["business_unit_name"]) for x in rows] == [
        ("on", "New York Branch"), ("off", None), ("on", None)]
    assert all(x["approved_by_name"] == "Taylor Brooks" and x["approved_at"] for x in rows)


def test_shelf_permissions(client, seed):
    assert client.get(f"{API}/shelf", headers=auth("rep")).status_code == 403
    assert client.get(f"{API}/shelf", headers=auth("carrier_analyst")).status_code == 403
    assert _set(client, "EAC-FIA-7", "off", who="compliance").status_code == 403
    assert _shelf(client, who="harbor_admin")["products"] == []  # Harborview's selling agreement is not active

    # the operations analyst gets the product-administrator role in Eastern Region only
    users = {u["email"]: u for u in client.get(f"{API}/users", headers=auth("firm_admin")).json()}
    roles = {r["name"]: r for r in client.get(f"{API}/roles", headers=auth("firm_admin")).json()}
    r = client.post(f"{API}/users/{users['riley.adams@srs.example']['id']}/roles",
                    json={"role_id": roles["Distributor product administrator"]["id"],
                          "business_unit_id": _unit(seed, "EAST")}, headers=auth("firm_admin"))
    assert r.status_code in (200, 201), r.text
    assert _set(client, "EAC-FIA-7", "off", who="ops").status_code == 403  # firm-wide needs all units
    assert _set(client, "EAC-FIA-7", "off", who="ops", unit=_unit(seed, "DEN")).status_code == 403
    assert _set(client, "EAC-FIA-7", "off", who="ops", unit=_unit(seed, "BOS")).status_code == 200


def test_automatic_activation(client):
    """PD-17: newly available products are switched on by the system; a firm 'off' is respected."""
    _promote_and_activate(client, "EAC-FIA-10")
    assert _entry(_shelf(client, "preprod"), "EAC-FIA-10")["firm_state"] == "off"
    r = client.put(f"{API}/shelf/settings", json={"environment": "preprod", "auto_activate": True},
                   headers=auth("product_admin"))
    assert r.status_code == 200
    shelf = _shelf(client, "preprod")
    assert shelf["auto_activate"] is True
    firm = _entry(shelf, "EAC-FIA-10")["firm"]
    assert (firm["state"], firm["mode"], firm["approved_by_name"]) == ("on", "automatic", "System (automatic)")
    assert _set(client, "EAC-FIA-10", "off", env="preprod").status_code == 200
    assert _entry(_shelf(client, "preprod"), "EAC-FIA-10")["firm_state"] == "off"
    _promote_and_activate(client, "EAC-FIA-7")  # a new product arrives → switched on automatically
    assert _entry(_shelf(client, "preprod"), "EAC-FIA-7")["firm"]["mode"] == "automatic"
    assert _shelf(client, "test")["auto_activate"] is False


def test_retired_carrier_product_leaves_selection(client):
    pid = _carrier_products(client, "test")["EAC-FIA-7"]["id"]
    client.post(f"{API}/product-profiles/{pid}/retire", headers=auth("carrier_analyst"))
    fia7 = _entry(_shelf(client), "EAC-FIA-7")
    assert fia7["carrier_available"] is False and fia7["firm_state"] == "on"  # firm setting kept
    assert "EAC-FIA-7" not in _select(client)


# ---------------------------------------------------------------- product selection (US-04, BR-TXN-01)


def test_selection_by_state_and_transaction_type(client):
    assert _offered(_select(client, "CA")) == ["EAC-FIA-10", "EAC-FIA-7", "EAC-MYGA-5"]
    ny = _select(client, "NY")
    assert _offered(ny) == ["EAC-MYGA-5"]
    assert ny["EAC-FIA-7"]["reasons"] == ["the carrier does not offer it in NY"]
    mt = _select(client, "MT")
    assert _offered(mt) == []
    assert "new business is not available in MT (No new business in Montana)" in mt["EAC-FIA-7"]["reasons"]
    sp = _select(client, "CA", "subsequent_premium")
    assert _offered(sp) == ["EAC-FIA-10", "EAC-FIA-7"]
    assert sp["EAC-MYGA-5"]["reasons"] == [
        "subsequent premium is not available in CA (Steady Rate 5 is single premium)"]
    assert _offered(_select(client, "MT", "subsequent_premium")) == ["EAC-FIA-10", "EAC-FIA-7"]


def test_selection_checks(client, seed):
    r = client.get(f"{API}/product-selection", params={"state": "ZZ"}, headers=auth("rep"))
    assert r.status_code == 422
    r = client.get(f"{API}/product-selection", params={"state": "CA", "transaction_type": "loan"}, headers=auth("rep"))
    assert r.status_code == 422
    assert client.get(f"{API}/product-selection", params={"state": "CA"},
                      headers=auth("carrier_analyst")).status_code == 403
    # a rep in Boston cannot preview Denver; the product administrator can preview any unit
    assert client.get(f"{API}/product-selection", params={"state": "CA", "business_unit_id": _unit(seed, "DEN")},
                      headers=auth("rep")).status_code == 403
    den = _select(client, who="product_admin", unit=_unit(seed, "DEN"))
    assert not den["EAC-MYGA-5"]["offered"]


# ---------------------------------------------------------------- restrictions (LA-RST, US-14)


def _restrictions(client, who="compliance", **params):
    return {r["name"]: r for r in client.get(f"{API}/restrictions", params=params, headers=auth(who)).json()}


def _create(client, who="compliance", **body):
    payload = {"name": "Test restriction", "effective_date": TODAY.isoformat(), **body}
    return client.post(f"{API}/restrictions", json=payload, headers=auth(who))


def test_catalog_and_seeded_restrictions(client):
    cat = client.get(f"{API}/restrictions/catalog", headers=auth("compliance")).json()
    assert cat["levels"] == ["cross_product", "carrier", "product", "availability"]
    assert set(cat["types"]) >= {"owner_type", "plan", "payment", "ages", "riders", "programs", "e_signature"}
    rows = _restrictions(client)
    assert [r["level"] for r in rows.values()] == ["cross_product", "carrier", "product", "availability",
                                                   "availability"]
    age = rows["Firm maximum owner age"]
    assert age["status"] == "change_scheduled" and age["in_force_version"] == 1 and age["versions"] == 2
    assert age["values"] == {"party": "owner", "max": 80}  # latest version, effective in 30 days
    future = _restrictions(client, on=(TODAY + timedelta(days=30)).isoformat())["Firm maximum owner age"]
    assert future["status"] == "in_force" and future["in_force_version"] == 2


def test_effective_rule_with_inherited_levels(client):
    """US-14 / AC-RST-04, PD-04: every level applies; the most restrictive wins."""
    r = client.get(f"{API}/restrictions/effective", params={"carrier": "EAC01", "product": "EAC-FIA-10"},
                   headers=auth("compliance")).json()
    rules = {x["restriction_type"]: x for x in r["rules"]}
    assert rules["ages"]["value"] == {"party": "owner", "max": 75}
    assert [(s["level"], s["values"]["max"]) for s in rules["ages"]["sources"]] == [("cross_product", 85),
                                                                                    ("product", 75)]
    assert rules["plan"]["value"] == {"allowed": ["non_qualified", "roth_ira", "traditional_ira"]}
    assert rules["plan"]["sources"][0]["level"] == "carrier"
    assert [s["name"] for s in rules["availability"]["sources"]] == ["No new business in Montana"]
    fia7 = client.get(f"{API}/restrictions/effective", params={"carrier": "EAC01", "product": "EAC-FIA-7",
                                                               "on": (TODAY + timedelta(days=31)).isoformat()},
                      headers=auth("compliance")).json()
    assert {x["restriction_type"]: x for x in fia7["rules"]}["ages"]["value"]["max"] == 80
    firm = client.get(f"{API}/restrictions/effective", headers=auth("compliance")).json()
    assert {x["restriction_type"] for x in firm["rules"]} == {"ages", "availability"}  # no carrier or product


def test_versions_history_and_end(client):
    r = _create(client, name="No trusts", level="cross_product", restriction_type="owner_type",
                values={"allowed": ["individual", "joint"]}, note="first")
    assert r.status_code == 201, r.text
    sid = r.json()["series_id"]
    later = (TODAY + timedelta(days=10)).isoformat()
    r = client.put(f"{API}/restrictions/{sid}", json={"values": {"allowed": ["individual", "joint", "trust"]},
                                                      "effective_date": later, "note": "trusts allowed"},
                   headers=auth("compliance"))
    assert r.json()["version"] == 2
    r = client.post(f"{API}/restrictions/{sid}/end", json={"effective_date": (TODAY + timedelta(days=20)).isoformat()},
                    headers=auth("compliance"))
    assert r.json()["version"] == 3 and r.json()["ended"]
    hist = client.get(f"{API}/restrictions/{sid}/history", headers=auth("compliance")).json()
    assert [(h["version"], h["ended"], h["created_by_name"]) for h in hist] == [
        (1, False, "Casey Nguyen"), (2, False, "Casey Nguyen"), (3, True, "Casey Nguyen")]
    assert _restrictions(client)["No trusts"]["status"] == "change_scheduled"
    assert _restrictions(client, on=(TODAY + timedelta(days=20)).isoformat())["No trusts"]["status"] == "ended"
    assert client.post(f"{API}/restrictions/{sid}/end", json={"effective_date": later},
                       headers=auth("compliance")).status_code == 409
    assert client.put(f"{API}/restrictions/{sid}", json={"values": {"allowed": ["joint"]}, "effective_date": later},
                      headers=auth("compliance")).status_code == 409


@pytest.mark.parametrize(("body", "message"), [
    ({"level": "cross_product", "restriction_type": "availability",
      "values": {"transaction_types": ["new_business"], "states": ["CA"]}}, "availability level"),
    ({"level": "cross_product", "restriction_type": "plan", "target_carrier_code": "EAC01",
      "values": {"allowed": ["roth_ira"]}}, "every product"),
    ({"level": "carrier", "restriction_type": "plan", "target_carrier_code": "NOPE",
      "values": {"allowed": ["roth_ira"]}}, "no carrier"),
    ({"level": "product", "restriction_type": "plan", "target_carrier_code": "EAC01", "target_product_code": "X-1",
      "values": {"allowed": ["roth_ira"]}}, "has no product"),
    ({"level": "cross_product", "restriction_type": "owner_type", "values": {"allowed": ["robot"]}},
     "invalid restriction values"),
    ({"level": "cross_product", "restriction_type": "ages", "values": {"party": "owner", "min": 90, "max": 80}},
     "invalid restriction values"),
    ({"level": "cross_product", "restriction_type": "ages", "values": {"party": "owner", "max": 80},
      "effective_date": (TODAY - timedelta(days=1)).isoformat()}, "in the past"),
])
def test_restriction_checks(client, body, message):
    r = _create(client, **body)
    assert r.status_code == 422, r.text
    assert message in r.json()["error"]["message"]


def test_restriction_permissions_and_isolation(client):
    assert client.get(f"{API}/restrictions", headers=auth("rep")).status_code == 403
    assert _create(client, who="product_admin", level="cross_product", restriction_type="e_signature",
                   values={"allowed": False}).status_code == 403
    assert client.get(f"{API}/restrictions", headers=auth("harbor_admin")).json() == []
    sid = _restrictions(client)["Firm maximum owner age"]["series_id"]
    assert client.get(f"{API}/restrictions/{sid}/history", headers=auth("harbor_admin")).status_code == 404
    assert client.put(f"{API}/restrictions/{sid}", json={"values": {"party": "owner", "max": 1},
                                                         "effective_date": TODAY.isoformat()},
                      headers=auth("harbor_admin")).status_code == 404


def test_export_contains_every_version(client):
    r = client.get(f"{API}/restrictions/export", headers=auth("compliance"))
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/csv")
    rows = list(csv.DictReader(io.StringIO(r.text)))
    assert len(rows) == 6  # five restrictions, one with a second version
    age = [x for x in rows if x["name"] == "Firm maximum owner age"]
    assert [x["version"] for x in age] == ["1", "2"] and age[0]["changed_by"] == "Casey Nguyen"


# ---------------------------------------------------------------- rules applied at validation (LA-RST-06)


def test_future_restriction_does_not_apply_before_its_date(db, seed):
    """AC-RST-06 with PD-12: the date compared is the validation date."""
    tid = seed.tenants["annx-summit"].id
    facts = {"owner_age": 82}
    assert rst.check(rst.effective(db, tid, "EAC01", "EAC-FIA-7", TODAY), facts) == []
    later = rst.check(rst.effective(db, tid, "EAC01", "EAC-FIA-7", TODAY + timedelta(days=30)), facts)
    assert [v.message for v in later] == ["owner age 82 is outside 0–80"]
    assert rst.check(rst.effective(db, tid, "EAC01", "EAC-FIA-10", TODAY), facts)[0].message == \
        "owner age 82 is outside 0–75"


def test_combination_and_transaction_checks(db, seed):
    tid = seed.tenants["annx-summit"].id
    officer = load_principal(db, principal_for(seed.users["annx_dev_compliance"]))
    on = date(2030, 1, 1)
    for name, level, rtype, values, carrier, product in [
        ("Plans firm", "cross_product", "plan", {"allowed": ["non_qualified", "roth_ira"]}, None, None),
        ("Riders firm", "cross_product", "riders", {"excluded": ["GMWB"]}, None, None),
        ("Riders EAC", "carrier", "riders", {"excluded": ["Enhanced death benefit (fictional)"]}, "EAC01", None),
        ("Payment", "product", "payment", {"allowed": ["check", "wire"]}, "EAC01", "EAC-FIA-7"),
        ("E-sign", "carrier", "e_signature", {"allowed": False}, "EAC01", None),
        ("Programs", "cross_product", "programs", {"excluded": ["systematic_withdrawal"]}, None, None),
        ("Annuitant min", "product", "ages", {"party": "annuitant", "min": 18}, "EAC01", "EAC-FIA-7"),
    ]:
        rst.create(db, officer, name=name, level=level, restriction_type=rtype, values=values,
                   target_carrier_code=carrier, target_product_code=product, effective_date=on, today=on)
    rules = {(r.restriction_type, r.party): r for r in rst.effective(db, tid, "EAC01", "EAC-FIA-7", on)}
    assert rules[("plan", None)].value == {"allowed": ["non_qualified", "roth_ira"]}  # carrier ∩ firm
    assert rules[("riders", None)].value["excluded"] == ["Enhanced death benefit (fictional)", "GMWB"]
    violations = rst.check(list(rules.values()), {
        "plan": "traditional_ira", "owner_type": "trust", "payment_methods": ["check", "exchange_1035"],
        "riders": ["GMWB"], "programs": ["systematic_withdrawal"], "e_signature": True, "annuitant_age": 16,
        "owner_age": 70, "state": "CA", "transaction_type": "new_business"})
    assert {v.restriction_type for v in violations} == {"plan", "payment", "riders", "programs", "e_signature",
                                                        "ages"}
    # a level that allows nothing in common is shown as a conflict, not hidden
    rst.create(db, officer, name="Only SEP", level="product", restriction_type="plan", values={"allowed": ["sep_ira"]},
               target_carrier_code="EAC01", target_product_code="EAC-FIA-7", effective_date=on, today=on)
    plan = next(r for r in rst.effective(db, tid, "EAC01", "EAC-FIA-7", on) if r.restriction_type == "plan")
    assert plan.value == {"allowed": []} and plan.conflict


def test_audit_chain_after_shelf_and_restriction_changes(client, db, seed):
    _set(client, "EAC-FIA-7", "off")
    _create(client, level="cross_product", restriction_type="e_signature", values={"allowed": False})
    tid = seed.tenants["annx-summit"].id
    assert audit.verify_chain(db, tid).ok
