"""Generated documents (SPEC FR-08, §3.3 step 5.4; LA-DOC-01…03; LA-VAL-07).

On a passing validation: the pre-filled application, the transaction detail report, and the pre-filled suitability
and disclosure forms. Their layout is the prototype's own — carrier form definitions are Phase 2 (LA-DOC-05) — and
every page says the data is synthetic.
"""

import hashlib

from sqlalchemy.orm import Session

from annx.products.models import ProductProfile
from annx.suitability import service as suitability
from annx.transactions.models import Transaction
from annx.validation import pdf
from annx.validation.models import Document, ValidationRun

FOOTER = "Annx prototype - synthetic data - not a carrier form"
KINDS = {
    "application": "Pre-filled application",
    "transaction_detail": "Transaction detail report",
    "suitability": "Suitability form",
    "disclosure": "Disclosure",
}


def _label(code: object) -> str:
    return str(code).replace("_", " ") if code not in (None, "") else "-"


def _person(title: str, p: dict) -> list[tuple[str, str]]:
    if not p:
        return []
    return [("h", title),
            ("kv", f"Name: {p.get('first_name', '')} {p.get('last_name', '')}"),
            ("kv", f"Date of birth: {p.get('dob') or '-'}   Tax ID: ***-**-{p.get('tax_id_last4') or '----'}"),
            ("kv", f"Residence state: {p.get('state') or '-'}   Email: {p.get('email') or '-'}")]


def _application(tx: Transaction, prof: ProductProfile) -> list[tuple[str, str]]:
    d = tx.data or {}
    plan, parties, pay = d.get("plan") or {}, d.get("parties") or {}, d.get("payments") or {}
    product = f"{tx.carrier_code} {tx.carrier_product_code} {tx.product_name} v{tx.product_version}"
    out = [("kv", f"Carrier product: {product}"),
           ("kv", f"State: {tx.state}   Transaction: {_label(tx.transaction_type)}"),
           ("h", "Plan"), ("kv", f"Plan type: {_label(plan.get('plan_type'))}   Owner type: "
                                 f"{_label(plan.get('owner_type'))}"),
           ("kv", f"Riders: {', '.join((d.get('features') or {}).get('riders') or []) or 'none'}")]
    out += _person("Owner", parties.get("owner") or {})
    out += _person("Joint owner", parties.get("joint_owner") or {})
    if not parties.get("annuitant_same_as_owner", True):
        out += _person("Annuitant", parties.get("annuitant") or {})
    out.append(("h", "Beneficiaries"))
    out += [("kv", f"{b.get('kind', 'primary')}: {b.get('name')} ({_label(b.get('relationship'))}) {b.get('percent')}%")
            for b in parties.get("beneficiaries") or []]
    out += [("h", "Payment"), ("kv", f"Premium: ${pay.get('premium') or 0:,.2f}   Method: {_label(pay.get('method'))}"),
            ("kv", f"Replacement: {'yes' if pay.get('is_replacement') else 'no'}")]
    out += [("kv", f"Exchange/replaced: {x.get('company')} policy {x.get('policy_number')} "
                   f"${x.get('amount') or 0:,.2f}") for x in pay.get("exchanges") or []]
    names = {a["code"]: a["name"] for a in (prof.definition or {}).get("allocations", [])}
    alloc = d.get("allocations") or {}
    out.append(("h", "Allocations"))
    out += [("kv", f"{a['percent']}%  {names.get(a['code'], a['code'])}") for a in alloc.get("allocations") or []]
    out.append(("kv", f"Programs: {', '.join(_label(x) for x in alloc.get('programs') or []) or 'none'}"))
    payout, auth = d.get("payout") or {}, d.get("authorizations") or {}
    out += [("h", "Payout"), ("kv", f"Option: {_label(payout.get('payout_option'))}   Annuity date: "
                                    f"{payout.get('annuity_date') or '-'}"),
            ("h", "Authorizations"),
            ("kv", f"E-signature: {'yes' if auth.get('e_signature') else 'no'}   Disclosure acknowledged: "
                   f"{'yes' if auth.get('disclosure_acknowledged') else 'no'}   "
                   f"Signed: {auth.get('signed_date') or '-'}"),
            ("h", "Producers")]
    out += [("kv", f"{p.get('name')} {p.get('rep_code') or ''} split {p.get('split_percent')}%")
            for p in (d.get("producers") or {}).get("producers") or []]
    return out


def _detail(tx: Transaction, run: ValidationRun) -> list[tuple[str, str]]:
    out = [("kv", f"Transaction: {tx.id}"), ("kv", f"Status: {_label(tx.status)}   Data version: {tx.data_version}"),
           ("kv", f"Validated on: {run.validated_on}   Result: {'passed' if run.passed else 'failed'}"),
           ("kv", f"Suitability score: {run.suitability_score}   Review required: "
                  f"{'yes' if run.review_required else 'no'}")]
    for reason in run.review.get("reasons", []):
        out.append(("p", f"- {reason}"))
    out.append(("h", f"Warnings ({len(run.warnings)})"))
    out += [("p", f"[{w['source']}] {w['code']} {w['field']}: {w['message']}") for w in run.warnings] or [("p", "None")]
    out.append(("h", "Rule versions used"))
    rv = run.rule_versions
    out += [("p", f"Product profile {rv['product_profile']['version']}: {', '.join(rv['product_profile']['rules'])}"),
            ("p", f"Restrictions in force: {len(rv['restrictions'])}"),
            ("p", f"Questions: {', '.join(rv['questions'])}"), ("p", f"Facts hash: {run.facts_hash}")]
    return out


def _suitability(db: Session, tx: Transaction, run: ValidationRun) -> list[tuple[str, str]]:
    answers = ((tx.data or {}).get("questions") or {}).get("answers") or {}
    out = [("kv", f"Client: {tx.owner_name}   Product: {tx.carrier_product_code} {tx.product_name}"),
           ("kv", f"Suitability score: {run.suitability_score}")]
    for q in suitability.questions(db, tx.tenant_id, include_retired=False):
        if q.code not in answers:
            continue
        chosen = answers[q.code] if isinstance(answers[q.code], list) else [answers[q.code]]
        labels = [o["label"] for o in q.options if o["code"] in chosen]
        out += [("p", q.text), ("kv", f"   Answer: {', '.join(labels)}")]
    out += [("h", "Representative's attestation"),
            ("p", "I have reviewed the client's financial situation and objectives and believe this annuity is "
                  "suitable. Signature: ______________________   Date: __________")]
    return out


def _disclosure(tx: Transaction, prof: ProductProfile) -> list[tuple[str, str]]:
    d = prof.definition or {}
    ages = d.get("issue_age") or {}
    return [("kv", f"Product: {tx.product_name} ({tx.product_type.upper()})"),
            ("kv", f"Surrender period: {d.get('surrender_period_years', '-')} years"),
            ("kv", f"Issue ages: {ages.get('min', '-')} to {ages.get('max', '-')}"),
            ("p", "This is an annuity contract, not a bank deposit. Withdrawals during the surrender period may be "
                  "subject to surrender charges. Guarantees depend on the claims-paying ability of the issuing "
                  "carrier. Index-linked crediting does not participate directly in any market or index."),
            ("p", "Client acknowledgment: ______________________   Date: __________")]


def generate(db: Session, tx: Transaction, run: ValidationRun, prof: ProductProfile) -> list[Document]:
    bodies = {
        "application": _application(tx, prof),
        "transaction_detail": _detail(tx, run),
        "suitability": _suitability(db, tx, run),
        "disclosure": _disclosure(tx, prof),
    }
    out = []
    for kind, blocks in bodies.items():
        content = pdf.build(f"{KINDS[kind]} - {tx.owner_name or tx.carrier_product_code}", blocks,
                            f"{FOOTER} - {tx.id[:8]} v{tx.data_version}")
        doc = Document(tenant_id=tx.tenant_id, transaction_id=tx.id, validation_run_id=run.id, kind=kind,
                       data_version=tx.data_version, filename=f"{kind}-{tx.id[:8]}-v{tx.data_version}.pdf",
                       content=content, sha256=hashlib.sha256(content).hexdigest(), size=len(content))
        db.add(doc)
        out.append(doc)
    db.flush()
    return out
