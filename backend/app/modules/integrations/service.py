"""Pilot integrations: idempotent case upsert and CSV status-event import.

No real carrier or vendor APIs are called. Partners push data to LifeAnnx; the carrier remains the
system of record, and LifeAnnx mirrors status for operations visibility.
"""

import csv
import hashlib
import io
import json
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.errors import ConflictError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.cases import service as cases
from app.modules.cases.models import EDITABLE_STATUSES, Case, CaseStatus, RequirementStatus
from app.modules.cases.schemas import CaseCreate
from app.modules.identity import service as identity
from app.modules.identity.permissions import Perm, Principal, Role
from app.modules.integrations.models import DeadLetter, ImportBatch, InboundEvent
from app.modules.integrations.schemas import CaseUpsert

SOURCE = "import"
MAX_ROWS = 10_000
EVENT_TYPES = ("status", "nigo_return", "requirement_opened", "requirement_received", "transfer", "issued")
CSV_COLUMNS = ["event_id", "partner_ref", "event_type", "occurred_at", "status", "requirement_code",
               "description", "sla_days", "detail"]
TERMINAL = {CaseStatus.ISSUED, CaseStatus.DECLINED, CaseStatus.WITHDRAWN}

# Carrier status text → LifeAnnx status. Carriers word these differently; unknown values are dead-lettered.
STATUS_MAP = {
    "submitted": CaseStatus.SUBMITTED,
    "received": CaseStatus.SUBMITTED,
    "in_underwriting": CaseStatus.IN_UNDERWRITING,
    "underwriting": CaseStatus.IN_UNDERWRITING,
    "pending": CaseStatus.IN_UNDERWRITING,
    "approved": CaseStatus.APPROVED,
    "approved_as_applied": CaseStatus.APPROVED,
    "declined": CaseStatus.DECLINED,
    "withdrawn": CaseStatus.WITHDRAWN,
    "incomplete": CaseStatus.WITHDRAWN,
}


def _require(principal: Principal) -> None:
    if not principal.has(Perm.INTEGRATION_WRITE):
        raise PermissionDenied("integration access requires the admin role")


# ---------------------------------------------------------------------------- case upsert


def upsert_case(db: Session, principal: Principal, partner_ref: str, data: CaseUpsert) -> tuple[Case, bool, list[str]]:
    """Create or update the case for `partner_ref`. Sending the same payload twice changes nothing."""
    _require(principal)
    advisor = identity.find_user_by_email(db, principal.tenant_id, data.advisor_email)
    if advisor is None or advisor.role != Role.ADVISOR.value:
        raise ValidationFailed(f"no advisor with email {data.advisor_email} in this tenant")

    case = cases.find_by_partner_ref(db, principal.tenant_id, partner_ref)
    if case is None:
        case = cases.create_case(
            db, principal.tenant_id,
            CaseCreate(case_number=data.case_number, partner_ref=partner_ref, product_type=data.product_type,
                       product_name=data.product_name, carrier_name=data.carrier_name, app_data=data.app_data),
            advisor_user_id=advisor.id, actor_id=principal.user_id, source=SOURCE,
        )
        _audit_upsert(db, principal, case, partner_ref, created=True, changed=["*"])
        return case, True, []

    if case.product_type != data.product_type.value:
        raise ConflictError("product_type cannot change for an existing partner_ref")
    if case.advisor_user_id != advisor.id:
        raise ConflictError("advisor cannot change through the integration; reassign the case in LifeAnnx")
    if data.case_number and data.case_number != case.case_number:
        raise ConflictError("case_number cannot change for an existing partner_ref")

    pending = _changes(case, data)
    if pending and CaseStatus(case.status) not in EDITABLE_STATUSES:
        raise ConflictError(f"case is {case.status}; partner updates are only accepted for draft or NIGO cases")
    changed = cases.apply_case_data(
        db, case, app_data=data.app_data, product_name=data.product_name, carrier_name=data.carrier_name,
        source=SOURCE, actor_id=principal.user_id,
    ) if pending else []
    _audit_upsert(db, principal, case, partner_ref, created=False, changed=changed)
    return case, False, changed


def _changes(case: Case, data: CaseUpsert) -> bool:
    if data.product_name != case.product_name or data.carrier_name != case.carrier_name:
        return True
    return any((case.app_data or {}).get(k) != v for k, v in data.app_data.items())


def _audit_upsert(
    db: Session, principal: Principal, case: Case, ref: str, *, created: bool, changed: list[str]
) -> None:
    audit.record(
        db, tenant_id=case.tenant_id, action="integration.case_upserted", entity_type="case", entity_id=case.id,
        payload={"partner_ref": ref, "created": created, "changed_sections": changed},
        actor_id=principal.user_id, actor_kind="integration",
    )


# ---------------------------------------------------------------------------- CSV import


class RowError(ValueError):
    pass


def _clean(row: dict) -> dict:
    return {k.strip().lower(): (v or "").strip() for k, v in row.items() if k}


def _parse_time(value: str) -> datetime:
    if not value:
        raise RowError("occurred_at is required")
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError as exc:
        raise RowError(f"occurred_at '{value}' is not an ISO-8601 date/time") from exc
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def dedupe_key(row: dict) -> str:
    """Partner event id when supplied; otherwise a hash of the meaningful fields."""
    if row.get("event_id"):
        return f"id:{row['event_id']}"
    basis = json.dumps({k: row.get(k, "") for k in CSV_COLUMNS if k != "event_id"}, sort_keys=True)
    return "h:" + hashlib.sha256(basis.encode()).hexdigest()


def _apply(db: Session, principal: Principal, row: dict) -> tuple[Case, str]:
    event_type = row.get("event_type", "")
    if event_type not in EVENT_TYPES:
        raise RowError(f"unknown event_type '{event_type}' (expected one of {', '.join(EVENT_TYPES)})")
    if not row.get("partner_ref"):
        raise RowError("partner_ref is required")
    case = cases.find_by_partner_ref(db, principal.tenant_id, row["partner_ref"])
    if case is None:
        raise RowError(f"no case with partner_ref '{row['partner_ref']}'")
    at = _parse_time(row.get("occurred_at", ""))
    actor = principal.user_id
    detail = {"description": row.get("description") or None, "detail": row.get("detail") or None,
              "event_id": row.get("event_id") or None}

    if event_type in ("status", "nigo_return", "issued") and CaseStatus(case.status) in TERMINAL:
        raise RowError(f"case is already {case.status}; {event_type} event not applied")

    if event_type == "status":
        raw = row.get("status", "")
        mapped = STATUS_MAP.get(raw.lower().replace(" ", "_"))
        if mapped is None:
            raise RowError(f"unknown carrier status '{raw}'")
        cases.set_status(db, case, mapped, source=SOURCE, actor_id=actor, carrier_status=raw, occurred_at=at,
                         detail=detail)
    elif event_type == "nigo_return":
        cases.set_status(db, case, CaseStatus.NIGO, source=SOURCE, actor_id=actor, carrier_status="NIGO",
                         occurred_at=at, detail=detail)
    elif event_type == "issued":
        cases.set_status(db, case, CaseStatus.ISSUED, source=SOURCE, actor_id=actor, carrier_status="Issued",
                         occurred_at=at, detail=detail)
    elif event_type == "requirement_opened":
        code = row.get("requirement_code", "")
        if not code:
            raise RowError("requirement_code is required for requirement_opened")
        if cases.find_open_requirement(db, case, code) is None:
            try:
                sla = int(row.get("sla_days") or 10)
            except ValueError as exc:
                raise RowError(f"sla_days '{row.get('sla_days')}' is not a number") from exc
            if not 1 <= sla <= 365:
                raise RowError("sla_days must be between 1 and 365")
            cases.open_requirement(db, case, code=code, description=row.get("description") or code, sla_days=sla,
                                   source=SOURCE, actor_id=actor, opened_at=at)
    elif event_type == "requirement_received":
        code = row.get("requirement_code", "")
        req = cases.find_open_requirement(db, case, code) if code else None
        if req is None:
            raise RowError(f"no open requirement '{code}' on this case")
        cases.set_requirement_status(db, case, req, RequirementStatus.RECEIVED, source=SOURCE, actor_id=actor, at=at)
    elif event_type == "transfer":
        cases.add_event(db, case, "transfer", SOURCE,
                        f"Transfer/exchange update: {row.get('description') or row.get('status') or 'received'}",
                        detail=detail, actor_id=actor, occurred_at=at)
    return case, event_type


def import_status_csv(db: Session, principal: Principal, content: str, filename: str = "") -> tuple[ImportBatch,
                                                                                                    list[DeadLetter]]:
    _require(principal)
    reader = csv.DictReader(io.StringIO(content.lstrip("﻿")))
    if not reader.fieldnames or not {"partner_ref", "event_type", "occurred_at"} <= {
        f.strip().lower() for f in reader.fieldnames if f
    }:
        raise ValidationFailed("CSV must have a header row with at least partner_ref, event_type, occurred_at",
                               {"expected_columns": CSV_COLUMNS})
    rows = list(reader)
    if len(rows) > MAX_ROWS:
        raise ValidationFailed(f"at most {MAX_ROWS} rows per file")

    batch = ImportBatch(tenant_id=principal.tenant_id, filename=filename[:255], rows_total=len(rows),
                        created_by=principal.user_id)
    db.add(batch)
    db.flush()
    seen = set(db.scalars(select(InboundEvent.dedupe_key).where(InboundEvent.tenant_id == principal.tenant_id)))
    dead: list[DeadLetter] = []

    for number, raw in enumerate(rows, start=2):  # row 1 is the header
        row = _clean(raw)
        key = dedupe_key(row)
        if key in seen:
            batch.duplicates += 1
            continue
        savepoint = db.begin_nested()
        try:
            case, event_type = _apply(db, principal, row)
            db.add(InboundEvent(tenant_id=principal.tenant_id, batch_id=batch.id, dedupe_key=key, case_id=case.id,
                                event_type=event_type, payload=row))
            db.flush()
            savepoint.commit()
            seen.add(key)
            batch.applied += 1
        except (RowError, IntegrityError) as exc:
            savepoint.rollback()
            if isinstance(exc, IntegrityError):  # concurrent import applied the same event first
                batch.duplicates += 1
                continue
            letter = DeadLetter(tenant_id=principal.tenant_id, batch_id=batch.id, row_number=number, raw=row,
                                error=str(exc))
            db.add(letter)
            dead.append(letter)
            batch.dead_lettered += 1
    db.flush()
    audit.record(
        db, tenant_id=principal.tenant_id, action="integration.status_import", entity_type="import_batch",
        entity_id=batch.id,
        payload={"filename": filename, "rows_total": batch.rows_total, "applied": batch.applied,
                 "duplicates": batch.duplicates, "dead_lettered": batch.dead_lettered},
        actor_id=principal.user_id, actor_kind="integration",
    )
    return batch, dead


def list_dead_letters(db: Session, principal: Principal, include_resolved: bool = False) -> list[DeadLetter]:
    _require(principal)
    q = select(DeadLetter).where(DeadLetter.tenant_id == principal.tenant_id)
    if not include_resolved:
        q = q.where(DeadLetter.resolved.is_(False))
    return list(db.scalars(q.order_by(DeadLetter.created_at.desc(), DeadLetter.row_number)))


def list_batches(db: Session, principal: Principal) -> list[ImportBatch]:
    _require(principal)
    return list(db.scalars(select(ImportBatch).where(ImportBatch.tenant_id == principal.tenant_id)
                           .order_by(ImportBatch.created_at.desc())))
