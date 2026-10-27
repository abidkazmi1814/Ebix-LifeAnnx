import pytest
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit.models import AuditEvent
from app.modules.cases import service as cases
from app.modules.cases.models import CaseStatus, Task
from app.modules.identity.service import principal_for
from tests.conftest import auth

API = "/api/v1/cases"


def _case_id(client, number, who="summit_cm"):
    rows = client.get(API, params={"q": number}, headers=auth(who)).json()
    return next(r["id"] for r in rows if r["case_number"] == number)


def _principal(seed, key):
    return principal_for(seed.users[f"lax_dev_{key}"])


# ---------------------------------------------------------------- scoping


def test_advisor_sees_only_own_cases(client):
    alex = {r["case_number"] for r in client.get(API, headers=auth("summit_advisor")).json()}
    jordan = {r["case_number"] for r in client.get(API, headers=auth("summit_advisor2")).json()}
    cm = {r["case_number"] for r in client.get(API, headers=auth("summit_cm")).json()}
    assert alex == {"LA-1042", "LA-1055"}
    assert jordan == {"AN-2088"}
    assert cm == {"LA-1042", "LA-1055", "AN-2088"}


def test_advisor_gets_404_for_another_advisors_case(client):
    an = _case_id(client, "AN-2088")
    for path in ("", "/timeline", "/requirements", "/tasks"):
        assert client.get(f"{API}/{an}{path}", headers=auth("summit_advisor")).status_code == 404
    assert client.get(f"{API}/{an}", headers=auth("summit_advisor2")).status_code == 200


def test_cross_tenant_access_is_404(client):
    la = _case_id(client, "LA-1042")
    for who in ("harbor_cm", "harbor_admin", "harbor_reviewer"):
        assert client.get(f"{API}/{la}", headers=auth(who)).status_code == 404
        assert client.get(f"{API}/{la}/timeline", headers=auth(who)).status_code == 404
    r = client.patch(f"{API}/{la}", json={"app_data": {"notes": "x"}}, headers=auth("harbor_cm"))
    assert r.status_code == 404
    harbor = {r["case_number"] for r in client.get(API, headers=auth("harbor_cm")).json()}
    assert harbor == {"HV-3001"}


# ---------------------------------------------------------------- detail, timeline, requirements


def test_case_detail_and_summary_counts(client):
    la = _case_id(client, "LA-1042")
    body = client.get(f"{API}/{la}", headers=auth("summit_advisor")).json()
    assert body["product_line"] == "life"
    assert body["client_name"] == "Dana Whitfield"
    assert body["advisor_name"] == "Alex Rivera"
    assert body["open_requirements"] == 1 and body["overdue_requirements"] == 1
    assert body["app_data"]["insured"]["dob"] == "1980-03-15"


def test_requirement_sla_and_overdue_flags(client):
    la = _case_id(client, "LA-1042")
    reqs = {r["code"]: r for r in client.get(f"{API}/{la}/requirements", headers=auth("summit_cm")).json()}
    assert reqs["APS"]["status"] == "open" and reqs["APS"]["overdue"] is True and reqs["APS"]["days_open"] == 20
    assert reqs["PARAMED"]["status"] == "received" and reqs["PARAMED"]["overdue"] is False
    an = _case_id(client, "AN-2088")
    (transfer,) = client.get(f"{API}/{an}/requirements", headers=auth("summit_cm")).json()
    assert transfer["overdue"] is False


def test_requirement_lifecycle_and_permissions(client):
    la = _case_id(client, "LA-1055")
    body = {"code": "MVR", "description": "Motor vehicle report", "sla_days": 5}
    assert client.post(f"{API}/{la}/requirements", json=body, headers=auth("summit_advisor")).status_code == 403
    r = client.post(f"{API}/{la}/requirements", json=body, headers=auth("summit_cm"))
    assert r.status_code == 201 and r.json()["overdue"] is False
    rid = r.json()["id"]
    r = client.patch(f"{API}/{la}/requirements/{rid}", json={"status": "received"}, headers=auth("summit_cm"))
    assert r.status_code == 200 and r.json()["received_at"] is not None


def test_timeline_has_sources(client):
    la = _case_id(client, "LA-1042")
    client.patch(f"{API}/{la}", json={"app_data": {"notes": "Called client"}}, headers=auth("summit_advisor"))
    events = client.get(f"{API}/{la}/timeline", headers=auth("summit_advisor")).json()
    sources = {e["source"] for e in events}
    assert {"system", "user"} <= sources
    assert events[0]["type"] == "case.updated"  # newest first


# ---------------------------------------------------------------- create / edit


def test_create_case_rules(client, seed):
    alex_id = seed.users["lax_dev_summit_advisor"].id
    jordan_id = seed.users["lax_dev_summit_advisor2"].id
    cm_id = seed.users["lax_dev_summit_cm"].id
    r = client.post(API, json={"product_type": "term_life"}, headers=auth("summit_advisor"))
    assert r.status_code == 201 and r.json()["advisor_user_id"] == alex_id and r.json()["case_number"].startswith("LX-")
    r = client.post(API, json={"product_type": "fia", "advisor_user_id": jordan_id}, headers=auth("summit_advisor"))
    assert r.status_code == 403
    assert client.post(API, json={"product_type": "fia"}, headers=auth("summit_cm")).status_code == 422
    r = client.post(API, json={"product_type": "fia", "advisor_user_id": cm_id}, headers=auth("summit_cm"))
    assert r.status_code == 422
    r = client.post(API, json={"product_type": "fia", "case_number": "LA-1042", "advisor_user_id": jordan_id},
                    headers=auth("summit_cm"))
    assert r.status_code == 409
    assert client.post(API, json={"product_type": "nope"}, headers=auth("summit_advisor")).status_code == 422
    assert client.post(API, json={"product_type": "fia"}, headers=auth("summit_reviewer")).status_code == 403


def test_update_bumps_version_and_audits_section_names_only(client, db):
    la = _case_id(client, "LA-1042")
    before = client.get(f"{API}/{la}", headers=auth("summit_advisor")).json()["data_version"]
    patch = {"signatures": {"agent": True, "insured": True, "owner": True}}
    r = client.patch(f"{API}/{la}", json={"app_data": patch}, headers=auth("summit_advisor"))
    assert r.status_code == 200
    assert r.json()["data_version"] == before + 1
    assert r.json()["app_data"]["signatures"]["agent"] is True
    assert r.json()["app_data"]["insured"]["name"] == "Dana Whitfield"  # other sections untouched
    # No-op patch does not bump the version.
    r = client.patch(f"{API}/{la}", json={"app_data": patch}, headers=auth("summit_advisor"))
    assert r.json()["data_version"] == before + 1
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "case.updated", AuditEvent.entity_id == la)).one()
    assert ev.payload["sections"] == ["app_data.signatures"]
    assert "Dana" not in str(ev.payload)


def test_cannot_edit_submitted_case(client, db, seed):
    case = seed.cases["LA-1055"]
    case = cases.get_case(db, case.tenant_id, case.id)
    cases.set_status(db, case, CaseStatus.SUBMITTED, source="system")
    db.commit()
    r = client.patch(f"{API}/{case.id}", json={"app_data": {"notes": "late"}}, headers=auth("summit_advisor"))
    assert r.status_code == 409


# ---------------------------------------------------------------- submit gate (service level; API tests in rules)


def _snapshot(case, blockers, version=None):
    return cases.ReadinessSnapshot(run_id="run-1", score=100 - 18 * len(blockers), blocker_codes=blockers,
                                   data_version=version if version is not None else case.data_version)


def test_submit_blocked_without_override(db, seed):
    case = cases.get_case(db, seed.cases["LA-1042"].tenant_id, seed.cases["LA-1042"].id)
    with pytest.raises(ConflictError) as exc:
        cases.submit_case(db, _principal(seed, "summit_advisor"), case, _snapshot(case, ["SIG-AGENT"]), None)
    assert exc.value.details["open_blockers"] == ["SIG-AGENT"]
    assert case.status == "draft"


def test_only_case_manager_can_override(db, seed):
    case = cases.get_case(db, seed.cases["LA-1042"].tenant_id, seed.cases["LA-1042"].id)
    snap = _snapshot(case, ["SIG-AGENT"])
    with pytest.raises(PermissionDenied):
        cases.submit_case(db, _principal(seed, "summit_advisor"), case, snap, "Carrier confirmed by phone")
    with pytest.raises(PermissionDenied):
        cases.submit_case(db, _principal(seed, "summit_reviewer"), case, snap, "Carrier confirmed by phone")
    with pytest.raises(ValidationFailed):
        cases.submit_case(db, _principal(seed, "summit_cm"), case, snap, "ok")
    overridden = cases.submit_case(db, _principal(seed, "summit_cm"), case, snap, "Carrier confirmed by phone")
    db.commit()
    assert overridden and case.status == "submitted"
    assert case.submit_override_reason == "Carrier confirmed by phone"
    ev = db.scalars(select(AuditEvent).where(AuditEvent.action == "case.submitted_with_override")).one()
    assert ev.payload["open_blockers"] == ["SIG-AGENT"]


def test_submit_clean_and_stale_and_twice(db, seed):
    case = cases.get_case(db, seed.cases["LA-1055"].tenant_id, seed.cases["LA-1055"].id)
    advisor = _principal(seed, "summit_advisor")
    with pytest.raises(ConflictError, match="stale"):
        cases.submit_case(db, advisor, case, _snapshot(case, [], version=case.data_version - 1), None)
    assert cases.submit_case(db, advisor, case, _snapshot(case, []), "ignored when clean") is False
    assert case.submit_override_reason is None
    with pytest.raises(ConflictError):
        cases.submit_case(db, advisor, case, _snapshot(case, []), None)


# ---------------------------------------------------------------- tasks


def _findings():
    return [
        cases.FindingRef("SIG-AGENT", 1, "blocker", "signatures.agent", "Agent signature missing",
                         "Have the agent sign", "advisor"),
        cases.FindingRef("PROD-APPT", 1, "blocker", "producer.appointed", "Producer not appointed",
                         "Start appointment", "case_manager"),
        cases.FindingRef("INFO-1", 1, "info", "x", "fyi", "", "advisor"),
    ]


def test_tasks_from_findings_dedupe(db, seed):
    case = cases.get_case(db, seed.cases["LA-1042"].tenant_id, seed.cases["LA-1042"].id)
    cm = _principal(seed, "summit_cm")
    created, skipped = cases.create_tasks_from_findings(db, cm, case, _findings())
    assert [t.rule_code for t in created] == ["SIG-AGENT", "PROD-APPT"]  # info findings are not tasks
    assert created[0].assignee_user_id == case.advisor_user_id and created[1].assignee_user_id is None
    created2, skipped2 = cases.create_tasks_from_findings(db, cm, case, _findings())
    assert created2 == [] and skipped2 == ["SIG-AGENT", "PROD-APPT"]
    db.commit()
    assert len(cases.list_tasks(db, case)) == 2


def test_completed_task_allows_new_one_and_db_enforces_dedupe(db, seed):
    case = cases.get_case(db, seed.cases["LA-1042"].tenant_id, seed.cases["LA-1042"].id)
    cm = _principal(seed, "summit_cm")
    (task, _), _ = cases.create_tasks_from_findings(db, cm, case, _findings()[:2])
    cases.update_task(db, cm, case, task.id, cases.TaskUpdate(status="done"))
    created, _ = cases.create_tasks_from_findings(db, cm, case, _findings()[:1])
    assert len(created) == 1
    db.commit()
    db.add(Task(tenant_id=case.tenant_id, case_id=case.id, title="dup", dedupe_key=created[0].dedupe_key))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()


def test_task_api(client):
    la = _case_id(client, "LA-1042")
    r = client.post(f"{API}/{la}/tasks", json={"title": "Call client re: heart treatment"},
                    headers=auth("summit_advisor"))
    assert r.status_code == 201
    tid = r.json()["id"]
    assert client.post(f"{API}/{la}/tasks", json={"title": "x" * 5}, headers=auth("summit_reviewer")).status_code == 403
    r = client.patch(f"{API}/{la}/tasks/{tid}", json={"status": "done"}, headers=auth("summit_advisor"))
    assert r.status_code == 200 and r.json()["completed_at"]
    r = client.patch(f"{API}/{la}/tasks/{tid}", json={"status": "open"}, headers=auth("summit_advisor"))
    assert r.status_code == 409
    an = _case_id(client, "AN-2088")
    r = client.patch(f"{API}/{an}/tasks/{tid}", json={"status": "done"}, headers=auth("summit_cm"))
    assert r.status_code == 404
