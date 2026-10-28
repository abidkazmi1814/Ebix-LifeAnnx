"""Simulated transmission and reject import (SPEC §3.1, §3.3 step 7.1, §9; LA-TRN-01, -04, -05; BR-TRN-01;
PD-07, PD-10, PD-26).

PD-26 (prototype default):
  - The platform operator runs a transmission batch (the simulated DTCC cycle). Every Submitted new-business case
    of every distributor is included: one file per distributor and carrier, written to <outbox_dir>/dtcc and kept in
    the database. The cases become Transmitted. The batch runs inside the request (SPEC §7 puts it in a job).
  - Files use a synthetic JSON format, `annx.dtcc_application.v1`; only the last four digits of tax IDs exist.
  - Reject files use `annx.dtcc_reject.v1`. Each record names the distributor code and confirmation number; it is
    applied to a Transmitted case only (PD-07: the case stays Transmitted, flagged "Rejected by carrier", the reject is
    on the timeline and dashboard, and the rep is emailed). A record that cannot be applied is listed on the file.
  - How a rejected case is corrected is not defined (G-13); the case stays locked.
"""

import hashlib
import json
from collections import defaultdict
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import select
from sqlalchemy.orm import Session

from annx.identity import AnnxPrincipal
from annx.organization.models import PartnerProfile
from annx.review import notifications
from annx.transactions import service as transactions
from annx.transactions.models import AttemptKind, Transaction, TxStatus, TxType
from annx.transmission.models import InboundFile, OutboundFile, Reject
from app.core.db import new_id, utcnow
from app.core.errors import NotFoundError, PermissionDenied, ValidationFailed
from app.modules.audit import service as audit
from app.modules.identity.models import User

APPLICATION_FORMAT = "annx.dtcc_application.v1"
REJECT_FORMAT = "annx.dtcc_reject.v1"
MAX_REJECT_FILE = 1024 * 1024


def _require_operator(p: AnnxPrincipal) -> None:
    if not p.can("platform.operate"):
        raise PermissionDenied("transmission is run by the platform operator ('platform.operate')")


def _partner_codes(db: Session) -> dict[str, str]:
    return dict(db.execute(select(PartnerProfile.tenant_id, PartnerProfile.partner_code)).all())


def _record(tx: Transaction) -> dict:
    """One application in the outbound file: what the carrier needs, nothing more."""
    d = tx.data or {}
    owner = (d.get("parties") or {}).get("owner") or {}
    pay = d.get("payments") or {}
    return {
        "confirmation_number": tx.confirmation_number,
        "transaction_type": tx.transaction_type,
        "product": {"code": tx.carrier_product_code, "version": tx.product_version},
        "state": tx.state,
        "plan_type": (d.get("plan") or {}).get("plan_type"),
        "owner": {"first_name": owner.get("first_name"), "last_name": owner.get("last_name"), "dob": owner.get("dob"),
                  "tax_id_last4": owner.get("tax_id_last4")},
        "premium": pay.get("premium"),
        "payment_method": pay.get("method"),
        "exchanges": pay.get("exchanges") or [],
        "allocations": (d.get("allocations") or {}).get("allocations") or [],
        "riders": (d.get("features") or {}).get("riders") or [],
        "producers": [{"name": x.get("name"), "rep_code": x.get("rep_code"), "split_percent": x.get("split_percent")}
                      for x in (d.get("producers") or {}).get("producers") or []],
        "signed_date": (d.get("authorizations") or {}).get("signed_date"),
    }


def run_transmission(db: Session, p: AnnxPrincipal, outbox_dir: str) -> list[OutboundFile]:
    """Send every Submitted case: one file per distributor and carrier; the cases become Transmitted."""
    _require_operator(p)
    codes = _partner_codes(db)
    pending = list(db.scalars(select(Transaction).where(Transaction.status == TxStatus.SUBMITTED,
                                                        Transaction.transaction_type == TxType.NEW_BUSINESS)
                              .order_by(Transaction.submitted_at)))
    batches: dict[tuple[str, str], list[Transaction]] = defaultdict(list)
    for tx in pending:
        batches[(tx.tenant_id, tx.carrier_code)].append(tx)
    now, run_id = utcnow(), new_id()
    folder = Path(outbox_dir) / "dtcc"
    folder.mkdir(parents=True, exist_ok=True)
    files = []
    for n, ((tenant_id, carrier), txs) in enumerate(sorted(batches.items()), 1):
        distributor = codes.get(tenant_id, "?")
        filename = f"DTCC-APP-{distributor}-{carrier}-{now:%Y%m%d-%H%M%S}-{n:02d}.json"
        content = json.dumps({"file_type": APPLICATION_FORMAT, "simulated": True, "created_at": now.isoformat(),
                              "sender": distributor, "receiver": carrier, "run_id": run_id,
                              "records": [_record(t) for t in txs]}, indent=2, sort_keys=True)
        path = folder / filename
        path.write_text(content, encoding="utf-8")
        f = OutboundFile(tenant_id=tenant_id, run_id=run_id, filename=filename, carrier_code=carrier,
                         distributor_code=distributor, record_count=len(txs), content=content,
                         sha256=hashlib.sha256(content.encode()).hexdigest(), path=str(path.resolve()),
                         created_by=p.user_id or None)
        db.add(f)
        db.flush()
        for tx in txs:  # BR-TRN-01
            tx.status, tx.transmitted_at, tx.outbound_file_id, tx.updated_at = TxStatus.TRANSMITTED, now, f.id, now
            transactions._event(db, tx, "transmitted", p.user_id, {"file": filename, "carrier": carrier})
            transactions.record_attempt(db, tx, AttemptKind.TRANSMISSION, "transmitted", p.user_id,
                                        reference=filename, detail=f"sent to {carrier} (simulated)")
        audit.record(db, tenant_id=tenant_id, action="annx.transmission.sent", entity_type="outbound_file",
                     entity_id=f.id, payload={"file": filename, "sha256": f.sha256, "records": len(txs),
                                              "confirmation_numbers": [t.confirmation_number for t in txs],
                                              "operator": p.partner_code},
                     actor_kind="system")
        files.append(f)
    db.flush()
    return files


def outbound_files(db: Session, p: AnnxPrincipal) -> list[OutboundFile]:
    """The operator sees every file; a distributor sees its own (with 'report.run' or Status of Business)."""
    q = select(OutboundFile)
    if not p.can("platform.operate"):
        if not (p.can("report.run") or p.can("status_of_business.view")):
            raise PermissionDenied("outbound files need 'report.run' or 'status_of_business.view'")
        q = q.where(OutboundFile.tenant_id == p.tenant_id)
    return list(db.scalars(q.order_by(OutboundFile.created_at.desc(), OutboundFile.filename)))


def outbound_file(db: Session, p: AnnxPrincipal, file_id: str) -> OutboundFile:
    for f in outbound_files(db, p):
        if f.id == file_id:
            return f
    raise NotFoundError("outbound file not found")


# ---------------------------------------------------------------------------- rejects


class _RejectRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    distributor_code: str
    confirmation_number: str
    reason_code: str = Field(min_length=1, max_length=20)
    reason: str = Field(min_length=1, max_length=500)


class _RejectFile(BaseModel):
    model_config = ConfigDict(extra="forbid")
    file_type: str
    carrier_code: str
    records: list[_RejectRecord] = Field(min_length=1)


def sample_reject(f: OutboundFile) -> dict:
    """A reject file for the first record of an outbound file — for trying the import (synthetic)."""
    first = json.loads(f.content)["records"][0]
    return {"file_type": REJECT_FORMAT, "carrier_code": f.carrier_code, "records": [
        {"distributor_code": f.distributor_code, "confirmation_number": first["confirmation_number"],
         "reason_code": "NIGO-14", "reason": "Signature date does not match the replacement form (simulated)"}]}


def import_rejects(db: Session, p: AnnxPrincipal, filename: str, raw: bytes) -> InboundFile:
    _require_operator(p)
    if len(raw) > MAX_REJECT_FILE:
        raise ValidationFailed("reject files are limited to 1 MB")
    text = raw.decode("utf-8", errors="replace")
    inbound = InboundFile(tenant_id=p.tenant_id, filename=filename[:200] or "rejects.json", content=text,
                          sha256=hashlib.sha256(raw).hexdigest(), status="processed", matched=0, problems=[],
                          uploaded_by=p.user_id or None)
    db.add(inbound)
    db.flush()
    try:
        parsed = _RejectFile.model_validate(json.loads(text))
        if parsed.file_type != REJECT_FORMAT:
            raise ValueError(f"file_type must be {REJECT_FORMAT}")
    except ValidationError as exc:
        inbound.status = "failed"
        inbound.problems = [{"record": None, "message": f"{'.'.join(str(x) for x in e['loc']) or 'file'}: {e['msg']}"}
                            for e in exc.errors()[:20]]
        db.flush()
        _audit_inbound(db, p, inbound)
        return inbound
    except (json.JSONDecodeError, ValueError) as exc:
        inbound.status, inbound.problems = "failed", [{"record": None, "message": str(exc).splitlines()[0][:300]}]
        db.flush()
        _audit_inbound(db, p, inbound)
        return inbound

    tenants = {code: t for t, code in _partner_codes(db).items()}
    problems = []
    for i, rec in enumerate(parsed.records):
        tenant_id = tenants.get(rec.distributor_code)
        tx = tenant_id and db.scalar(select(Transaction).where(
            Transaction.tenant_id == tenant_id, Transaction.confirmation_number == rec.confirmation_number))
        if not tx:
            problems.append({"record": i, "message": f"no case {rec.confirmation_number} for {rec.distributor_code}"})
            continue
        if tx.carrier_code != parsed.carrier_code:
            message = f"{rec.confirmation_number} was not sent to {parsed.carrier_code}"
            problems.append({"record": i, "message": message})
            continue
        if tx.status != TxStatus.TRANSMITTED:
            problems.append({"record": i, "message": f"{rec.confirmation_number} is {tx.status}, not transmitted"})
            continue
        if tx.rejected_at is not None:
            problems.append({"record": i, "message": f"{rec.confirmation_number} is already rejected"})
            continue
        apply_reject(db, p, tx, inbound, rec.reason_code, rec.reason)
        inbound.matched += 1
    inbound.problems = problems
    db.flush()
    _audit_inbound(db, p, inbound)
    return inbound


def apply_reject(db: Session, p: AnnxPrincipal, tx: Transaction, inbound: InboundFile, code: str,
                 reason: str) -> Reject:
    """PD-07: flag the case, keep it Transmitted, put the reject on the timeline and email the rep."""
    now = utcnow()
    r = Reject(tenant_id=tx.tenant_id, transaction_id=tx.id, inbound_file_id=inbound.id, reason_code=code,
               reason=reason)
    db.add(r)
    tx.rejected_at, tx.reject_code, tx.reject_reason, tx.updated_at = now, code, reason, now
    db.flush()
    transactions._event(db, tx, "rejected_by_carrier", p.user_id, {"code": code, "reason": reason,
                                                                   "file": inbound.filename})
    transactions.record_attempt(db, tx, AttemptKind.CARRIER_REJECT, "rejected", p.user_id, reference=code,
                                detail=f"{reason} (file {inbound.filename})")
    audit.record(db, tenant_id=tx.tenant_id, action="annx.transaction.rejected_by_carrier", entity_type="transaction",
                 entity_id=tx.id, payload={"confirmation_number": tx.confirmation_number, "code": code,
                                           "reason": reason, "inbound_file": inbound.id}, actor_kind="system")
    rep = db.get(User, tx.submitted_by or tx.rep_user_id)
    notifications.notify(db, tx.tenant_id, [rep] if rep else [], channel="email", kind="carrier_reject",
                         transaction_id=tx.id,
                         subject=f"Rejected by carrier: {tx.confirmation_number} {tx.owner_name}",
                         body=f"{tx.carrier_code} rejected {tx.carrier_product_code} ({code}): {reason}")
    return r


def _audit_inbound(db: Session, p: AnnxPrincipal, inbound: InboundFile) -> None:
    audit.record(db, tenant_id=p.tenant_id, action="annx.transmission.rejects_imported", entity_type="inbound_file",
                 entity_id=inbound.id, payload={"file": inbound.filename, "sha256": inbound.sha256,
                                                "status": inbound.status, "matched": inbound.matched,
                                                "problems": inbound.problems},
                 actor_id=p.user_id or None, actor_kind="user")


def inbound_files(db: Session, p: AnnxPrincipal) -> list[InboundFile]:
    _require_operator(p)
    return list(db.scalars(select(InboundFile).where(InboundFile.tenant_id == p.tenant_id)
                           .order_by(InboundFile.created_at.desc())))


def recent_rejects(db: Session, p: AnnxPrincipal, limit: int = 10) -> list[Transaction]:
    """Rejected cases the user can see (dashboard)."""
    q = select(Transaction).where(Transaction.rejected_at.is_not(None))
    if not p.can("platform.operate"):
        q = q.where(Transaction.tenant_id == p.tenant_id)
    txs = list(db.scalars(q.order_by(Transaction.rejected_at.desc()).limit(200)))
    if not p.can("platform.operate"):
        txs = [t for t in txs if transactions.can_view(p, t)]
    return txs[:limit]
