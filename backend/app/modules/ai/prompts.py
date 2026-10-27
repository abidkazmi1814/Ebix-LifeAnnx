"""Versioned prompt templates, output schemas and the deterministic rule-based renderer.

Changing a system prompt or schema means bumping the template version: every AI output stores the
version it was produced with.
"""

import json
from dataclasses import dataclass

AI_LABEL = "AI-generated draft. Assistive only: a person must accept or dismiss it. It decides nothing."
FALLBACK_LABEL = "Rule-based text (AI unavailable or its answer failed validation). Generated from the rule results."

GUARDRAILS = """You assist operations staff at a life insurance and annuity distributor.
Hard rules:
- You explain, draft or flag. You never decide. Pass/fail, scores and routing come from deterministic rules
  that have already run; never change, dispute or re-score them.
- Never say a product is suitable, appropriate or in the client's best interest, and never say anything is
  approved, declined or will be issued. Those are human and carrier decisions.
- Mention only the rule or check codes given in the input. Never invent codes, requirements, regulations,
  carrier names or facts that are not in the input.
- Personal data has been replaced with placeholders such as [CLIENT] or [REDACTED]. Keep the placeholders;
  never guess the real values.
- Cite your sources: list the codes your answer relies on in "sources".
- Reply with JSON only, matching the provided schema."""


@dataclass(frozen=True)
class Template:
    task: str
    version: str
    instructions: str
    schema: dict


def _str_list() -> dict:
    return {"type": "array", "items": {"type": "string"}}


TEMPLATES: dict[str, Template] = {
    "nigo_explain": Template(
        task="nigo_explain",
        version="nigo_explain.v1",
        instructions=(
            "Explain each readiness finding in plain language for a case manager: why it matters to the carrier "
            "and exactly what to collect or correct. Return one entry per finding, in the same order, using its "
            "rule_code. Keep each explanation under 60 words."
        ),
        schema={
            "type": "object",
            "properties": {
                "summary": {"type": "string"},
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "rule_code": {"type": "string"},
                            "explanation": {"type": "string"},
                            "suggested_fix": {"type": "string"},
                        },
                        "required": ["rule_code", "explanation", "suggested_fix"],
                        "additionalProperties": False,
                    },
                },
                "sources": _str_list(),
            },
            "required": ["summary", "findings", "sources"],
            "additionalProperties": False,
        },
    ),
    "agent_message": Template(
        task="agent_message",
        version="agent_message.v1",
        instructions=(
            "Draft a short, courteous message from the case manager to the writing agent listing what is needed "
            "to put the case in good order. Cover every finding, blockers first, one bullet each. Refer to the "
            "client only as \"your client\". List every rule code you covered in covered_rule_codes."
        ),
        schema={
            "type": "object",
            "properties": {
                "subject": {"type": "string"},
                "body": {"type": "string"},
                "covered_rule_codes": _str_list(),
                "sources": _str_list(),
            },
            "required": ["subject", "body", "covered_rule_codes", "sources"],
            "additionalProperties": False,
        },
    ),
    "bi_quality_review": Template(
        task="bi_quality_review",
        version="bi_quality_review.v1",
        instructions=(
            "Review the QUALITY OF DOCUMENTATION of this annuity best-interest record for a compliance reviewer. "
            "Rate it Strong, Adequate or Weak. List documentation gaps (every failed check must appear as a gap "
            "with its check_code; use check_code \"GENERAL\" for other observations) and questions the reviewer "
            "could ask the advisor. Do not assess whether the product fits the client."
        ),
        schema={
            "type": "object",
            "properties": {
                "quality": {"type": "string", "enum": ["Strong", "Adequate", "Weak"]},
                "summary": {"type": "string"},
                "gaps": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {"check_code": {"type": "string"}, "description": {"type": "string"}},
                        "required": ["check_code", "description"],
                        "additionalProperties": False,
                    },
                },
                "reviewer_questions": _str_list(),
                "sources": _str_list(),
            },
            "required": ["quality", "summary", "gaps", "reviewer_questions", "sources"],
            "additionalProperties": False,
        },
    ),
}

TASKS = tuple(TEMPLATES)


def system_prompt(task: str) -> str:
    t = TEMPLATES[task]
    return f"{GUARDRAILS}\n\nTask ({t.version}):\n{t.instructions}"


def user_prompt(payload: dict) -> str:
    return "Input (JSON):\n" + json.dumps(payload, indent=2, sort_keys=True, default=str)


# ----------------------------------------------------------------------------- rule-based renderer


def render_rule_based(task: str, ctx: dict) -> dict:
    """Deterministic output built only from the rule results. Used by the offline provider and as fallback."""
    if task == "nigo_explain":
        findings = ctx.get("findings", [])
        blockers = [f for f in findings if f["severity"] == "blocker"]
        warnings = [f for f in findings if f["severity"] == "warning"]
        summary = (
            f"Readiness score {ctx.get('score')}: {len(blockers)} blocker(s) and {len(warnings)} warning(s). "
            + ("Blockers must be cleared before submission." if blockers else "No blockers are open.")
        )
        return {
            "summary": summary,
            "findings": [
                {
                    "rule_code": f["rule_code"],
                    "explanation": f"{f['message']} ({f['severity']}, field {f['field']}, owner {f['owner']}).",
                    "suggested_fix": f["fix"],
                }
                for f in findings
            ],
            "sources": [f["rule_code"] for f in findings],
        }
    if task == "agent_message":
        findings = ctx.get("findings", [])
        lines = [f"- [{f['rule_code']}] {f['message']} {f['fix']}" for f in findings]
        body = (
            "Hello,\n\nCase {num} needs the following before it can be submitted in good order:\n\n{items}\n\n"
            "Please send the corrected items or reply with any questions.\n\nThank you."
        ).format(num=ctx.get("case_number"), items="\n".join(lines) if lines else "- Nothing outstanding.")
        codes = [f["rule_code"] for f in findings]
        return {
            "subject": f"Items needed for case {ctx.get('case_number')}",
            "body": body,
            "covered_rule_codes": codes,
            "sources": codes,
        }
    if task == "bi_quality_review":
        failed = [c for c in ctx.get("check_results", []) if not c["passed"]]
        blockers = [c for c in failed if c["severity"] == "blocker"]
        quality = "Weak" if len(blockers) >= 2 else "Adequate" if failed else "Strong"
        return {
            "quality": quality,
            "summary": f"{len(failed)} documentation check(s) open ({len(blockers)} blocker(s)).",
            "gaps": [{"check_code": c["code"], "description": c["message"]} for c in failed],
            "reviewer_questions": [f"How will the advisor address {c['code']}: {c['message']}" for c in failed],
            "sources": [c["code"] for c in failed] or [c["code"] for c in ctx.get("check_results", [])],
        }
    raise ValueError(f"unknown task {task}")
