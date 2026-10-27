"""Printable HTML rendering of an evidence pack. Every value is HTML-escaped."""

import json
from html import escape
from typing import Any


def _v(value: Any) -> str:
    if value is None or value == "":
        return "<span class='muted'>—</span>"
    if isinstance(value, bool):
        return "Yes" if value else "No"
    if isinstance(value, (dict, list)):
        return f"<pre>{escape(json.dumps(value, indent=2, default=str))}</pre>"
    return escape(str(value))


def _table(rows: dict) -> str:
    body = "".join(f"<tr><th>{escape(str(k))}</th><td>{_v(v)}</td></tr>" for k, v in rows.items())
    return f"<table>{body}</table>"


def render(pack: dict) -> str:
    checks = pack.get("completeness_checks") or {}
    check_rows = "".join(
        f"<tr class='{'pass' if r['passed'] else 'fail'}'><td>{escape(r['code'])}</td><td>{escape(r['severity'])}</td>"
        f"<td>{'Pass' if r['passed'] else 'Open'}</td><td>{escape(r['message'])}</td></tr>"
        for r in checks.get("results", [])
    )
    ai_blocks = "".join(
        f"<div class='ai'><div class='ai-label'>{escape(o['label'])}</div>"
        f"<p><b>Task:</b> {escape(str(o.get('task')))} · <b>Model:</b> {escape(str(o.get('model')))} · "
        f"<b>Template:</b> {escape(str(o.get('template_version')))}</p>"
        f"<p><b>Disposition:</b> {escape(str(o.get('disposition') or 'pending'))}"
        f"{' — ' + escape(str(o.get('disposition_reason'))) if o.get('disposition_reason') else ''}</p>"
        f"{_v(o.get('result'))}</div>"
        for o in pack.get("ai_outputs", [])
    ) or "<p class='muted'>No AI outputs were generated for this review.</p>"
    history = "".join(
        f"<tr><td>{h['seq']}</td><td>{escape(h['at'])}</td><td>{escape(h['action'])}</td>"
        f"<td>{escape(str(h['actor'] or 'system'))}</td><td class='hash'>{escape(h['hash'][:16])}…</td></tr>"
        for h in pack.get("history", [])
    )
    doc = pack["documentation"]
    alts = "".join(
        f"<li>{escape(a.get('description', ''))} — <i>not selected because:</i> "
        f"{escape(a.get('reason_not_selected', ''))}</li>"
        for a in doc.get("alternatives", [])
    ) or "<li class='muted'>None recorded</li>"
    return f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8"><title>Evidence pack {escape(pack['case']['case_number'])}</title>
<style>
body{{font:14px/1.45 system-ui,sans-serif;max-width:900px;margin:24px auto;padding:0 16px;color:#1b1f24}}
h1{{font-size:22px}} h2{{font-size:16px;margin-top:28px;border-bottom:1px solid #ddd;padding-bottom:4px}}
table{{border-collapse:collapse;width:100%}}
th,td{{text-align:left;vertical-align:top;padding:4px 8px;border-bottom:1px solid #eee}}
th{{width:30%;color:#555;font-weight:600}} pre{{margin:0;white-space:pre-wrap;font-size:12px}}
.muted{{color:#888}} .fail td:nth-child(3){{color:#b42318;font-weight:600}} .pass td:nth-child(3){{color:#067647}}
.ai{{border:1px dashed #7a5af8;border-radius:6px;padding:8px 12px;margin:8px 0;background:#f9f8ff}}
.ai-label{{font-weight:700;color:#5925dc;font-size:12px;text-transform:uppercase}} .hash{{font-family:monospace}}
.statement{{margin-top:24px;font-size:12px;color:#555}}
</style></head><body>
<h1>Best-interest evidence pack — {escape(pack['case']['case_number'])}</h1>
<p class="muted">Generated {escape(pack['generated_at'])}</p>
<h2>Case</h2>{_table(pack['case'])}
<h2>Review status and decision</h2>{_table(pack['review'])}
<h2>Consumer profile</h2>{_table(doc.get('consumer_profile') or {})}
<h2>Recommendation</h2>{_table(doc.get('recommendation') or {})}
<h2>Rationale</h2><p>{_v(doc.get('rationale'))}</p>
<h2>Alternatives considered</h2><ul>{alts}</ul>
<h2>Disclosures</h2>{_table(doc.get('disclosures') or {})}
<h2>Replacement</h2>{_table(doc.get('replacement') or {})}
<h2>Completeness checks ({escape(str(checks.get('checks_version', 'not run')))})</h2>
<table><tr><th>Code</th><th>Severity</th><th>Result</th><th>Detail</th></tr>{check_rows}</table>
<h2>AI-generated content</h2>{ai_blocks}
<h2>Audit history</h2>
<table><tr><th>#</th><th>When</th><th>Action</th><th>By</th><th>Hash</th></tr>{history}</table>
<p class="statement">{escape(pack['statement'])}</p>
</body></html>"""
