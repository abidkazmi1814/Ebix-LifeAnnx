"""Increment 2: carrier product onboarding (LA-PRD-01…09; US-11, US-12; BR-PRD-01…05)."""

import copy
import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from sqlalchemy import select

from annx.identity import load_principal
from annx.products import service
from annx.products.models import ProductProfile, ProfileStatus
from annx.tests.conftest import auth
from app.modules.audit import service as audit
from app.modules.audit.models import AuditEvent
from app.modules.identity.service import principal_for

API = "/api/annx/v1"
SAMPLES = Path(__file__).parents[1] / "samples"
VALID = json.loads((SAMPLES / "profile_message_eac_2026.json").read_text())
WITH_ERRORS = (SAMPLES / "profile_message_with_errors.json").read_bytes()


def _upload(client, data, who="carrier_analyst", name="msg.json"):
    raw = data if isinstance(data, bytes) else json.dumps(data).encode()
    return client.post(f"{API}/profile-messages", files={"file": (name, raw, "application/json")}, headers=auth(who))


def _products(client, who="carrier_analyst", **params):
    return {(p["carrier_product_code"], p["environment"]): p
            for p in client.get(f"{API}/product-profiles", params=params, headers=auth(who)).json()}


def _new_version(data, version="2026.2"):
    """The sample message with new versions, so it can be loaded again next to the seeded one."""
    d = copy.deepcopy(data)
    for p in d["product_profiles"]:
        p["version"] = version
    for p in d["distributor_profiles"]:
        p["version"] = version
    return d


# ---------------------------------------------------------------- seeded onboarding state


def test_seeded_catalogue(client):
    prods = _products(client)
    assert prods[("EAC-FIA-7", "test")]["status"] == "active"
    assert prods[("EAC-FIA-10", "test")]["status"] == "active"
    assert prods[("EAC-MYGA-5", "test")]["status"] == "active"
    bank = prods[("EAC-FIA-7B", "test")]
    assert bank["status"] == "scheduled"
    # US-12: the reason is shown, not hidden
    assert [b["code"] for b in bank["blocking_profiles"]] == ["DP-HVF"]
    assert bank["blocking_profiles"][0]["status"] == "ready"


# ---------------------------------------------------------------- upload, statuses, validation (US-11)


def test_message_status_sequence_and_profile_errors(client):
    r = _upload(client, WITH_ERRORS, name="with_errors.json")
    assert r.status_code == 201
    msg = r.json()
    assert [h["to_status"] for h in msg["history"]] == ["new", "in_process", "accepted"]
    assert msg["summary"] == {"distributor_profiles": 1, "product_profiles": 2, "valid": 1, "invalid": 2}
    dist = msg["distributor_profiles"][0]
    assert dist["status"] == "invalid" and "NOPE01" in dist["validation_errors"][0]["message"]
    by_code = {p["carrier_product_code"]: p for p in msg["product_profiles"]}
    va = by_code["EAC-VA-1"]
    assert va["status"] == "invalid"
    fields = {e["field"] for e in va["validation_errors"]}
    assert {"product_type", "states_available", "issue_age", "premium", "rules[0].logic",
            "distributor_profiles"} <= fields
    assert any("unknown operator 'regex'" in e["message"] for e in va["validation_errors"])
    # a product may bind to an already-deployed distributor profile (DP-SRS from the seeded message)
    myga3 = by_code["EAC-MYGA-3"]
    assert myga3["status"] == "ready" and [d["code"] for d in myga3["distributor_profiles"]] == ["DP-SRS"]


@pytest.mark.parametrize(
    "raw,needle",
    [
        (b"{not json", "not valid JSON"),
        (json.dumps({"message_type": "acord.whatever"}).encode(), "message_type"),
        (json.dumps({**VALID, "carrier_code": "XYZ01"}).encode(), "does not match your partner code"),
        (json.dumps({**VALID, "environment": "prod"}).encode(), "loaded into test"),
        (json.dumps({**VALID, "distributor_profiles": [], "product_profiles": []}).encode(), "no profiles"),
    ],
)
def test_unreadable_messages_fail(client, raw, needle):
    msg = _upload(client, raw).json()
    assert msg["status"] == "failed"
    assert [h["to_status"] for h in msg["history"]] == ["new", "in_process", "failed"]
    assert needle in json.dumps(msg["errors"])
    assert msg["product_profiles"] == [] and msg["distributor_profiles"] == []


def test_valid_profiles_go_through_every_status(client):
    msg = _upload(client, _new_version(VALID)).json()
    assert msg["summary"]["valid"] == 6 and msg["summary"]["invalid"] == 0
    prod = msg["product_profiles"][0]
    detail = client.get(f"{API}/product-profiles/{prod['id']}", headers=auth("carrier_analyst")).json()
    assert [h["to_status"] for h in detail["history"]] == [
        "new", "validation_in_process", "valid", "deploying", "ready"]
    assert detail["definition"]["rules"][0]["code"] == "PROD-AGE-MAX"


def test_same_version_cannot_be_loaded_twice(client):
    msg = _upload(client, VALID).json()  # the seed already loaded version 2026.1
    assert msg["summary"]["invalid"] == 6
    assert all("already exists" in p["validation_errors"][-1]["message"]
               for p in msg["product_profiles"] + msg["distributor_profiles"])


def test_file_is_kept_with_hash(client, db, seed):
    r = _upload(client, _new_version(VALID), name="eac_2026_2.json").json()
    from annx.products.models import ProfileMessage
    stored = db.get(ProfileMessage, r["id"])
    assert stored.filename == "eac_2026_2.json" and json.loads(stored.content)["carrier_code"] == "EAC01"
    assert len(stored.sha256) == 64


# ---------------------------------------------------------------- activation and scheduling (BR-PRD-02, US-12)


def test_activation_waits_for_linked_distributor_profile(client):
    prods = _products(client)
    bank = prods[("EAC-FIA-7B", "test")]
    dists = {d["code"]: d for d in client.get(f"{API}/distributor-profiles", headers=auth("carrier_analyst")).json()}
    r = client.post(f"{API}/distributor-profiles/{dists['DP-HVF']['id']}/activate", headers=auth("carrier_analyst"))
    assert r.status_code == 200 and r.json()["status"] == "active"
    after = client.get(f"{API}/product-profiles/{bank['id']}", headers=auth("carrier_analyst")).json()
    assert after["status"] == "active" and after["blocking_profiles"] == []
    assert after["history"][-1]["note"] == "date reached, linked profile active"


def test_future_activation_date(db, seed):
    analyst = load_principal(db, principal_for(seed.users["annx_dev_carrier_analyst"]))
    msg = service.process_message(db, analyst, "v2.json", json.dumps(_new_version(VALID)).encode())
    dists, prods = service.message_profiles(db, msg)
    myga = next(p for p in prods if p.carrier_product_code == "EAC-MYGA-5")
    dp_srs = next(d for d in dists if d.code == "DP-SRS")  # version 2026.2, bound to this message's products
    today = date(2026, 10, 27)
    service.activate_product(db, analyst, myga.id, today + timedelta(days=5), now=today)
    assert myga.status == ProfileStatus.SCHEDULED and myga.scheduled_activation == date(2026, 11, 1)
    # date reached but the linked distributor profile is only Ready: the product keeps waiting (BR-PRD-02)
    assert service.apply_schedule(db, analyst.tenant_id, today + timedelta(days=6)) == 0
    service.activate_distributor(db, analyst, dp_srs.id, now=today)
    assert myga.status == ProfileStatus.SCHEDULED  # linked profile active, but the date is not reached yet
    assert service.apply_schedule(db, analyst.tenant_id, today + timedelta(days=4)) == 0
    assert service.apply_schedule(db, analyst.tenant_id, today + timedelta(days=5)) == 1
    assert myga.status == ProfileStatus.ACTIVE


def test_retire_and_deactivate_cascade(client):
    prods = _products(client)
    fia7 = prods[("EAC-FIA-7", "test")]
    r = client.post(f"{API}/product-profiles/{fia7['id']}/retire", headers=auth("carrier_analyst"))
    assert r.json()["status"] == "inactive" and r.json()["history"][-1]["note"] == "retired"
    assert client.post(f"{API}/product-profiles/{fia7['id']}/activate", json={},
                       headers=auth("carrier_analyst")).status_code == 409
    dists = {d["code"]: d for d in client.get(f"{API}/distributor-profiles", headers=auth("carrier_analyst")).json()}
    client.post(f"{API}/distributor-profiles/{dists['DP-SRS']['id']}/deactivate", headers=auth("carrier_analyst"))
    prods = _products(client)
    assert prods[("EAC-MYGA-5", "test")]["status"] == "inactive"  # only linked to DP-SRS
    assert prods[("EAC-FIA-10", "test")]["status"] == "inactive"  # DP-HVF is not active either


def test_invalid_profile_cannot_be_activated(client):
    msg = _upload(client, WITH_ERRORS).json()
    va = next(p for p in msg["product_profiles"] if p["carrier_product_code"] == "EAC-VA-1")
    assert client.post(f"{API}/product-profiles/{va['id']}/activate", json={},
                       headers=auth("carrier_analyst")).status_code == 409


# ---------------------------------------------------------------- promotion


def test_promote_through_environments(client):
    fia10 = _products(client)[("EAC-FIA-10", "test")]
    r = client.post(f"{API}/product-profiles/{fia10['id']}/promote", headers=auth("carrier_analyst"))
    assert r.status_code == 201
    pre = r.json()
    assert pre["environment"] == "preprod" and pre["status"] == "ready" and pre["promoted_from_id"] == fia10["id"]
    assert sorted(d["code"] for d in pre["distributor_profiles"]) == ["DP-HVF", "DP-SRS"]
    assert all(d["status"] == "ready" for d in pre["distributor_profiles"])  # activated separately per environment
    # promoting again into the same environment is refused
    assert client.post(f"{API}/product-profiles/{fia10['id']}/promote",
                       headers=auth("carrier_analyst")).status_code == 409
    prod = client.post(f"{API}/product-profiles/{pre['id']}/promote", headers=auth("carrier_analyst")).json()
    assert prod["environment"] == "prod"
    assert client.post(f"{API}/product-profiles/{prod['id']}/promote",
                       headers=auth("carrier_analyst")).status_code == 409  # last environment
    # test stays active; preprod is not active until activated there (compare US-13)
    assert _products(client)[("EAC-FIA-10", "test")]["status"] == "active"
    assert _products(client)[("EAC-FIA-10", "preprod")]["status"] == "ready"


# ---------------------------------------------------------------- permissions, isolation, audit


@pytest.mark.parametrize("who", ["rep", "firm_admin", "forms_admin", "operator"])
def test_only_carrier_product_roles(client, who):
    assert _upload(client, VALID, who=who).status_code == 403
    assert client.get(f"{API}/product-profiles", headers=auth(who)).status_code == 403


def test_carrier_data_is_isolated(client, db, seed):
    prod = _products(client)[("EAC-FIA-7", "test")]
    # another partner cannot see or act on the carrier's profiles even with the right actions
    other = seed.tenants["annx-summit"].id
    assert db.scalar(select(ProductProfile).where(ProductProfile.tenant_id == other)) is None
    assert client.post(f"{API}/product-profiles/{prod['id']}/retire",
                       headers=auth("firm_admin")).status_code == 403


def test_onboarding_is_audited(client, db, seed):
    _upload(client, WITH_ERRORS)
    carrier = seed.tenants["annx-carrier"].id
    actions = set(db.scalars(select(AuditEvent.action).where(AuditEvent.tenant_id == carrier)))
    assert {"annx.profile_message.accepted", "annx.distributor_profile.activated",
            "annx.product_profile.activation_requested"} <= actions
    assert audit.verify_chain(db, carrier).ok
