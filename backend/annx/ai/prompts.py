"""Versioned prompts, output schemas and the deterministic rule-based renderer for Annx AI tasks (LA-AI-12).

Changing a system prompt or a schema means bumping the template version; every output stores the version it was
produced with. The rule-based renderer is what the offline provider returns and what replaces any AI answer that is
unavailable or fails validation (LA-AI-09, LA-AI-10).
"""

import json
from dataclasses import dataclass

AI_LABEL = "AI-generated draft. Assistive only: a person must accept or dismiss it. It decides nothing."
FALLBACK_LABEL = "Rule-based text (AI unavailable or its answer failed validation), generated from the rule results."

GUARDRAILS = """You assist annuity sales and review staff at a broker-dealer.
Hard rules:
- You explain, draft or flag. You never decide. Validation results, suitability scores and review routing come from
  deterministic rules that have already run; never change, dispute or re-score them.
- Never say a product or case is suitable, unsuitable, appropriate or in the client's best interest, and never say
  anything is approved, declined or will be issued. Those are human and carrier decisions.
- Mention only the codes given in the input. Never invent codes, requirements, regulations or facts.
- Personal data has been replaced with placeholders such as [CLIENT] or [REDACTED]. Keep them; never guess values.
- List the codes your answer relies on in "sources".
- Reply with JSON only, matching the provided schema."""

OWNERS = ["rep", "client", "carrier", "compliance"]
QUALITY = ["Strong", "Adequate", "Weak"]


@dataclass(frozen=True)
class Template:
    task: str
    version: str
    instructions: str
    schema: dict


def _strings() -> dict:
    return {"type": "array", "items": {"type": "string"}}


TEMPLATES: dict[str, Template] = {
    "nigo_explanation": Template(
        task="nigo_explanation",
        version="nigo_explanation.v1",
        instructions=(
            "The rep's application failed or warned at validation. For every result, in the same order and with its "
            "code, explain in plain language why it matters and the exact fix, and say who owns the fix "
            "(rep, client, carrier or compliance). Then draft a short, polite note the rep could send the client "
            "asking only for what the client must provide. Keep each explanation under 50 words."),
        schema={"type": "object", "additionalProperties": False,
                "required": ["summary", "items", "client_note", "sources"],
                "properties": {
                    "summary": {"type": "string"},
                    "items": {"type": "array", "items": {
                        "type": "object", "additionalProperties": False,
                        "required": ["code", "explanation", "fix", "owner"],
                        "properties": {"code": {"type": "string"}, "explanation": {"type": "string"},
                                       "fix": {"type": "string"}, "owner": {"type": "string", "enum": OWNERS}}}},
                    "client_note": {"type": "string"},
                    "sources": _strings()}},
    ),
    "documentation_review": Template(
        task="documentation_review",
        version="documentation_review.v1",
        instructions=(
            "A reviewer is looking at a case routed to the suitability review stop. Rate how well the file documents "
            "the recommendation (Strong, Adequate or Weak), list each documentation gap using the check codes given, "
            "and suggest questions the reviewer could ask the rep. Do not judge whether the product suits the "
            "client; only whether the file explains it."),
        schema={"type": "object", "additionalProperties": False,
                "required": ["quality", "summary", "gaps", "reviewer_questions", "sources"],
                "properties": {
                    "quality": {"type": "string", "enum": QUALITY},
                    "summary": {"type": "string"},
                    "gaps": {"type": "array", "items": {
                        "type": "object", "additionalProperties": False, "required": ["code", "description"],
                        "properties": {"code": {"type": "string"}, "description": {"type": "string"}}}},
                    "reviewer_questions": _strings(),
                    "sources": _strings()}},
    ),
}
TASKS = tuple(TEMPLATES)


def system_prompt(task: str) -> str:
    t = TEMPLATES[task]
    return f"{GUARDRAILS}\n\nTask ({t.version}):\n{t.instructions}"


def user_prompt(payload: dict) -> str:
    return "Input (JSON):\n" + json.dumps(payload, indent=2, sort_keys=True, default=str)


# ---------------------------------------------------------------------------- rule-based renderer

CLIENT_SECTIONS = {"parties", "payments", "questions", "authorizations", "attachments"}


def owner_of(result: dict) -> str:
    if result["source"] == "firm_restriction":
        return "compliance"
    return "client" if result["section"] in CLIENT_SECTIONS else "rep"


def render_rule_based(task: str, ctx: dict) -> dict:
    """Built only from the rule results in `ctx`, so it is always correct and complete."""
    if task == "nigo_explanation":
        results = ctx.get("results", [])
        errors = [r for r in results if r["kind"] == "error"]
        items = [{"code": r["code"],
                  "explanation": f"{r['message']} ({r['kind']} from {r['source'].replace('_', ' ')}, "
                                 f"field {r['field']}).",
                  "fix": (f"Correct {r['field']} and validate again." if r["kind"] == "error"
                          else f"Check {r['field']}; warnings do not block submission."),
                  "owner": owner_of(r)} for r in results]
        client_items = [r["message"] for r in results if owner_of(r) == "client"]
        note = ("Dear [CLIENT],\n\nTo complete your annuity application we need:\n"
                + "\n".join(f"- {m}" for m in client_items)
                + "\n\nThank you.") if client_items else "No information is needed from the client."
        return {"summary": f"{len(errors)} error(s) and {len(results) - len(errors)} warning(s) to address."
                           + (" Errors must be fixed before submitting." if errors else ""),
                "items": items, "client_note": note, "sources": [r["code"] for r in results]}
    if task == "documentation_review":
        failed = [c for c in ctx.get("checks", []) if not c["passed"]]
        quality = "Weak" if len(failed) >= 3 else "Adequate" if failed else "Strong"
        return {"quality": quality,
                "summary": f"{len(failed)} documentation check(s) need attention.",
                "gaps": [{"code": c["code"], "description": c["message"]} for c in failed],
                "reviewer_questions": [c["question"] for c in failed],
                "sources": [c["code"] for c in failed] or [c["code"] for c in ctx.get("checks", [])]}
    raise ValueError(f"unknown task {task}")
