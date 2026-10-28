"""PRD gap assessment, Phase 1 (additive hardening): correlation IDs and request logs, submission attempts,
latest editor, and the shelf re-check at validation (DD-02, DD-03, BR-07, BR-10, NFR-07, EC-07)."""

import json
import logging

from fastapi.testclient import TestClient

from annx import observability
from annx.main import create_app
from annx.tests.conftest import auth
from annx.tests.test_shelf import _set
from annx.tests.test_transmission import _run, _submit_maria, _upload
from annx.tests.test_validation import _complete, _validate

API = "/api/annx/v1"


class _Lines(logging.Handler):
    def __init__(self) -> None:
        super().__init__()
        self.lines: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.lines.append(record.getMessage())


# ---------------------------------------------------------------- correlation IDs and request logs


def test_every_response_has_a_correlation_id(client):
    first = client.get("/healthz").headers[observability.HEADER]
    second = client.get(f"{API}/me", headers=auth("rep")).headers[observability.HEADER]
    assert len(first) == 32 and first != second
    assert client.get(f"{API}/me").headers[observability.HEADER]  # also on errors (401)


def test_a_safe_caller_id_is_kept_and_an_unsafe_one_replaced(client):
    kept = client.get("/healthz", headers={observability.HEADER: "portal-req-0001"})
    assert kept.headers[observability.HEADER] == "portal-req-0001"
    unsafe = client.get("/healthz", headers={observability.HEADER: "<script>alert(1)</script>"})
    assert unsafe.headers[observability.HEADER] != "<script>alert(1)</script>"
    assert len(unsafe.headers[observability.HEADER]) == 32


def test_one_json_log_line_per_request_without_query_or_body(client):
    lines = _Lines()
    observability.log.addHandler(lines)
    try:
        r = client.get(f"{API}/transactions", params={"q": "Delgado"}, headers=auth("rep"))
    finally:
        observability.log.removeHandler(lines)
    entry = json.loads(lines.lines[-1])
    assert entry == {"event": "request", "correlation_id": r.headers[observability.HEADER], "method": "GET",
                     "path": f"{API}/transactions", "status": 200, "duration_ms": entry["duration_ms"]}
    assert "Delgado" not in lines.lines[-1]


def test_unexpected_error_gives_a_reference_and_no_internals(settings, database, seed):
    app = create_app(settings, database)

    @app.get("/boom")
    def boom() -> dict:
        raise RuntimeError("secret connection string and stack details")

    with TestClient(app) as c:
        r = c.get("/boom")
    cid = r.headers[observability.HEADER]
    assert r.status_code == 500
    assert r.json()["error"] == {"code": "internal_error", "details": {"correlation_id": cid},
                                 "message": f"Something went wrong on our side. If it keeps happening, quote "
                                            f"reference {cid}."}
    assert "secret" not in r.text and "Traceback" not in r.text


# ---------------------------------------------------------------- submission attempts and latest editor


def test_submit_transmit_and_reject_are_recorded_as_attempts(client):
    tx_id, number = _submit_maria(client)
    submit_cid = client.get(f"{API}/transactions/{tx_id}/attempts", headers=auth("rep")).json()[0]["correlation_id"]
    files = _run(client).json()["files"]
    sample = client.get(f"{API}/transmission/outbound/{files[0]['id']}/sample-reject", headers=auth("operator")).json()
    assert _upload(client, sample).status_code == 201

    rows = client.get(f"{API}/transactions/{tx_id}/attempts", headers=auth("rep")).json()
    assert [(a["kind"], a["outcome"]) for a in rows] == [
        ("submit", "accepted"), ("transmission", "transmitted"), ("carrier_reject", "rejected")]
    assert rows[0]["reference"] == number and rows[0]["actor_name"] == "Alex Rivera" and len(submit_cid) == 32
    assert rows[1]["reference"] == files[0]["filename"] and rows[1]["actor_name"] == "System"  # another firm
    assert len({a["correlation_id"] for a in rows}) == 3  # one request each


def test_repeated_submit_is_recorded_once_more_as_repeated(client):
    tx_id = _complete(client)
    _validate(client, tx_id)
    key = {"Idempotency-Key": "submit-phase1-1"}
    for _ in range(2):
        assert client.post(f"{API}/transactions/{tx_id}/submit", headers={**auth("rep"), **key}).status_code == 200
    rows = client.get(f"{API}/transactions/{tx_id}/attempts", headers=auth("rep")).json()
    assert [a["outcome"] for a in rows] == ["accepted", "repeated"]
    assert {a["correlation_id"] for a in rows} != {None}


def test_attempts_follow_transaction_visibility(client):
    tx_id, _ = _submit_maria(client)
    assert client.get(f"{API}/transactions/{tx_id}/attempts", headers=auth("harbor_rep")).status_code == 404
    assert client.get(f"{API}/transactions/{tx_id}/attempts", headers=auth("carrier_analyst")).status_code == 403


def test_latest_editor_is_kept_on_the_transaction(client):
    tx_id = _complete(client)
    assert client.get(f"{API}/transactions/{tx_id}", headers=auth("rep")).json()["updated_by_name"] == "Alex Rivera"


# ---------------------------------------------------------------- shelf re-check (EC-07)


def test_validation_catches_a_product_switched_off_after_the_draft_started(client):
    tx_id = _complete(client)
    assert _validate(client, tx_id)["latest"]["passed"]
    assert _set(client, "EAC-FIA-7", "off").status_code == 200  # firm-wide, after the draft was started
    after = _validate(client, tx_id)["latest"]
    off = [e for e in after["errors"] if e["code"] == "SHELF-OFF"]
    assert not after["passed"] and len(off) == 1
    assert off[0]["source"] == "firm_restriction" and "switched it off" in off[0]["message"]
    assert client.post(f"{API}/transactions/{tx_id}/submit", headers=auth("rep")).status_code == 409
    assert _set(client, "EAC-FIA-7", "on").status_code == 200
    assert _validate(client, tx_id)["latest"]["passed"]
