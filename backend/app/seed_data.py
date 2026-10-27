"""Fictional sample cases. People, carriers, SSNs (999- prefix, never issued) and accounts are invented.

Expected readiness findings (asserted in tests/test_rules_engine.py):
  LA-1042  term life     6 blockers: SIG-AGENT HIPAA-AUTH AGE-DOB BENE-100 HEALTH-DTL PROD-APPT
  AN-2088  FIA via 1035  3 blockers: ANN-TRAIN REPL-NOTICE SURR-ACK; 1 warning: BI-RATIONALE
  LA-1055  IUL           1 warning: ILLUS-VER
  HV-3001  term life     (second tenant) 1 blocker: HIPAA-AUTH
"""

SAMPLE_CASES: list[dict] = [
    {
        "tenant": "summit",
        "advisor_key": "lax_dev_summit_advisor",
        "case_number": "LA-1042",
        "partner_ref": "EAPP-77310",
        "product_type": "term_life",
        "product_name": "Level Term 20 (fictional)",
        "carrier_name": "Example Mutual Life (fictional)",
        "app_data": {
            "insured": {
                "name": "Dana Whitfield",
                "dob": "1980-03-15",
                "stated_age": 44,
                "ssn": "999-01-2345",
                "state": "OH",
                "email": "dana.whitfield@example.com",
                "phone": "555-0142",
            },
            "owner": {"same_as_insured": True},
            "application": {"signed_date": "2026-09-30", "face_amount": 750000, "term_years": 20},
            "signatures": {"agent": False, "insured": True, "owner": True},
            "forms": {"hipaa_authorization": False, "eft_authorization": True},
            "beneficiaries": {
                "primary": [
                    {"name": "Chris Whitfield", "relationship": "spouse", "share_pct": 60},
                    {"name": "Sam Whitfield", "relationship": "child", "share_pct": 30},
                ],
                "contingent": [],
            },
            "health": {
                "questions": [
                    {"id": "H1", "text": "Tobacco or nicotine use in the last 12 months?", "answer": "No"},
                    {"id": "H4", "text": "Treated for a heart condition in the last 10 years?", "answer": "Yes",
                     "details": ""},
                ]
            },
            "producer": {"npn": "90000001", "appointed": False, "annuity_training_complete": True},
            "replacement": {"is_replacement": False},
            "payment": {"method": "eft", "account_number": "000123456789", "routing_number": "011000015"},
            "notes": "Client prefers evening calls; spouse handles paperwork.",
        },
        "requirements": [
            {"code": "APS", "description": "Attending physician statement", "sla_days": 14, "opened_days_ago": 20},
            {"code": "PARAMED", "description": "Paramedical exam", "sla_days": 10, "opened_days_ago": 18,
             "received_days_ago": 9},
        ],
    },
    {
        "tenant": "summit",
        "advisor_key": "lax_dev_summit_advisor2",
        "case_number": "AN-2088",
        "partner_ref": "EAPP-77422",
        "product_type": "fia",
        "product_name": "Horizon Index 10 FIA (fictional)",
        "carrier_name": "Example Annuity Company (fictional)",
        "app_data": {
            "owner": {
                "name": "Pat Delgado",
                "dob": "1959-07-02",
                "ssn": "999-02-3456",
                "state": "AZ",
                "email": "pat.delgado@example.com",
                "phone": "555-0177",
            },
            "annuitant": {"same_as_owner": True},
            "application": {"signed_date": "2026-10-12", "premium": 250000, "tax_status": "non_qualified"},
            "signatures": {"agent": True, "owner": True},
            "forms": {"replacement_notice": False, "surrender_charge_ack": False, "transfer_form": True},
            "beneficiaries": {
                "primary": [{"name": "Lee Delgado", "relationship": "spouse", "share_pct": 100}],
                "contingent": [],
            },
            "producer": {"npn": "90000002", "appointed": True, "annuity_training_complete": False},
            "replacement": {
                "is_replacement": True,
                "type": "1035",
                "existing_carrier": "Prior Life & Annuity (fictional)",
                "existing_account_number": "PLA-55102938",
                "existing_surrender_charge_pct": 2,
            },
            "product": {"surrender_period_years": 10},
            "payment": {"method": "1035_transfer"},
            "best_interest": {"rationale": "Client wants growth with principal protection."},
            "notes": "Owner mentioned possible home purchase in a few years.",
        },
        "requirements": [
            {"code": "1035-PAPERWORK", "description": "1035 transfer paperwork from prior carrier", "sla_days": 10,
             "opened_days_ago": 3},
        ],
    },
    {
        "tenant": "summit",
        "advisor_key": "lax_dev_summit_advisor",
        "case_number": "LA-1055",
        "partner_ref": "EAPP-77501",
        "product_type": "iul",
        "product_name": "Summit Index UL (fictional)",
        "carrier_name": "Example Mutual Life (fictional)",
        "app_data": {
            "insured": {
                "name": "Robin Castillo",
                "dob": "1985-11-20",
                "stated_age": 40,
                "ssn": "999-03-4567",
                "state": "TX",
                "email": "robin.castillo@example.com",
                "phone": "555-0199",
            },
            "owner": {"same_as_insured": True},
            "application": {"signed_date": "2026-10-05", "face_amount": 1000000},
            "signatures": {"agent": True, "insured": True, "owner": True},
            "forms": {"hipaa_authorization": True, "eft_authorization": True, "illustration_version": "2025.4"},
            "product": {"current_illustration_version": "2026.2"},
            "beneficiaries": {
                "primary": [{"name": "Morgan Castillo", "relationship": "spouse", "share_pct": 100}],
                "contingent": [],
            },
            "health": {
                "questions": [
                    {"id": "H1", "text": "Tobacco or nicotine use in the last 12 months?", "answer": "No"},
                    {"id": "H4", "text": "Treated for a heart condition in the last 10 years?", "answer": "No"},
                ]
            },
            "producer": {"npn": "90000001", "appointed": True, "annuity_training_complete": True},
            "replacement": {"is_replacement": False},
            "payment": {"method": "eft", "account_number": "000987654321", "routing_number": "011000015"},
        },
        "requirements": [
            {"code": "INSPECTION", "description": "Personal history interview", "sla_days": 10, "opened_days_ago": 12},
        ],
    },
    {
        "tenant": "harbor",
        "advisor_key": "lax_dev_harbor_advisor",
        "case_number": "HV-3001",
        "partner_ref": "HV-EAPP-1001",
        "product_type": "term_life",
        "product_name": "Term 30 (fictional)",
        "carrier_name": "Example Mutual Life (fictional)",
        "app_data": {
            "insured": {
                "name": "Jesse Morgan",
                "dob": "1990-05-05",
                "stated_age": 36,
                "ssn": "999-04-5678",
                "state": "WA",
                "email": "jesse.morgan@example.com",
                "phone": "555-0123",
            },
            "owner": {"same_as_insured": True},
            "application": {"signed_date": "2026-10-01", "face_amount": 500000, "term_years": 30},
            "signatures": {"agent": True, "insured": True, "owner": True},
            "forms": {"hipaa_authorization": False, "eft_authorization": True},
            "beneficiaries": {"primary": [{"name": "Alex Morgan", "share_pct": 100}], "contingent": []},
            "health": {"questions": [{"id": "H1", "text": "Tobacco use?", "answer": "No"}]},
            "producer": {"npn": "90000010", "appointed": True, "annuity_training_complete": True},
            "replacement": {"is_replacement": False},
            "payment": {"method": "eft", "account_number": "000555111222", "routing_number": "011000015"},
        },
        "requirements": [],
    },
]


def _eq(path: str, value: object) -> dict:
    return {"==": [{"var": path}, value]}


NIGO_RULE_SET = {
    "name": "NIGO core",
    "description": "Core in-good-order checks for life and annuity new business (fictional, illustrative).",
    "rules": [
        {
            "code": "SIG-AGENT", "severity": "blocker", "field": "signatures.agent", "applies_to": ["*"],
            "logic": _eq("signatures.agent", True),
            "message": "Agent/producer signature is missing.",
            "fix": "Have the writing agent sign the application and agent report.", "owner": "advisor",
        },
        {
            "code": "HIPAA-AUTH", "severity": "blocker", "field": "forms.hipaa_authorization", "applies_to": ["life"],
            "logic": _eq("forms.hipaa_authorization", True),
            "message": "HIPAA authorization is not signed.",
            "fix": "Obtain the proposed insured's signed HIPAA authorization.", "owner": "advisor",
        },
        {
            "code": "AGE-DOB", "severity": "blocker", "field": "insured.stated_age", "applies_to": ["life"],
            "logic": {"==": [
                {"var": "insured.stated_age"},
                {"age_on": [{"var": "insured.dob"}, {"var": "application.signed_date"}]},
            ]},
            "message": "Stated age does not match date of birth on the application signed date.",
            "fix": "Confirm date of birth with the client and correct the stated age (age last birthday).",
            "owner": "advisor",
        },
        {
            "code": "BENE-100", "severity": "blocker", "field": "beneficiaries.primary", "applies_to": ["*"],
            "logic": {"==": [{"sum": [{"var": "beneficiaries.primary.*.share_pct"}]}, 100]},
            "message": "Primary beneficiary shares do not total 100%.",
            "fix": "Correct the primary beneficiary percentages so they total exactly 100%.", "owner": "advisor",
        },
        {
            "code": "HEALTH-DTL", "severity": "blocker", "field": "health.questions", "applies_to": ["life"],
            "logic": _eq("derived.health_yes_missing_details", 0),
            "message": "A health question answered \"Yes\" has no details.",
            "fix": "Complete the details section (condition, dates, treatment, physician) for every \"Yes\" answer.",
            "owner": "advisor",
        },
        {
            "code": "PROD-APPT", "severity": "blocker", "field": "producer.appointed", "applies_to": ["*"],
            "logic": _eq("producer.appointed", True),
            "message": "Producer is not appointed with the carrier.",
            "fix": "Submit the carrier appointment request and confirm the appointment before submission.",
            "owner": "case_manager",
        },
        {
            "code": "ANN-TRAIN", "severity": "blocker", "field": "producer.annuity_training_complete",
            "applies_to": ["annuity"],
            "logic": _eq("producer.annuity_training_complete", True),
            "message": "Producer annuity training is not on file.",
            "fix": "Complete the required annuity best-interest and product training and upload certificates.",
            "owner": "advisor",
        },
        {
            "code": "REPL-NOTICE", "severity": "blocker", "field": "forms.replacement_notice", "applies_to": ["*"],
            "when": _eq("replacement.is_replacement", True),
            "logic": _eq("forms.replacement_notice", True),
            "message": "Replacement is indicated but the state replacement notice is missing.",
            "fix": "Complete and sign the state replacement notice and include the comparison form.",
            "owner": "advisor",
        },
        {
            "code": "BI-RATIONALE", "severity": "warning", "field": "best_interest.rationale",
            "applies_to": ["annuity"],
            "logic": {">=": [{"var": "derived.bi_rationale_words"}, 40]},
            "message": "Best-interest rationale is missing or shorter than 40 words.",
            "fix": "Document why this recommendation fits the client's profile, objectives and alternatives.",
            "owner": "advisor",
        },
        {
            "code": "SURR-ACK", "severity": "blocker", "field": "forms.surrender_charge_ack",
            "applies_to": ["annuity"],
            "logic": _eq("forms.surrender_charge_ack", True),
            "message": "Surrender-charge acknowledgement is not signed.",
            "fix": "Have the owner sign the surrender-charge schedule acknowledgement.", "owner": "advisor",
        },
        {
            "code": "ILLUS-VER", "severity": "warning", "field": "forms.illustration_version",
            "applies_to": ["iul", "ul", "vul"],
            "logic": {"==": [{"var": "forms.illustration_version"}, {"var": "product.current_illustration_version"}]},
            "message": "Signed illustration is not the carrier's current illustration version.",
            "fix": "Run and have the client sign an illustration on the current software version.",
            "owner": "advisor",
        },
        {
            "code": "EFT-AUTH", "severity": "blocker", "field": "forms.eft_authorization", "applies_to": ["*"],
            "when": _eq("payment.method", "eft"),
            "logic": _eq("forms.eft_authorization", True),
            "message": "EFT is the payment method but the EFT authorization is missing.",
            "fix": "Obtain the signed EFT/bank draft authorization with a voided check.", "owner": "advisor",
        },
    ],
}

EXPECTED_FINDINGS = {
    "LA-1042": {
        "blocker": ["AGE-DOB", "BENE-100", "HEALTH-DTL", "HIPAA-AUTH", "PROD-APPT", "SIG-AGENT"],
        "warning": [],
    },
    "AN-2088": {"blocker": ["ANN-TRAIN", "REPL-NOTICE", "SURR-ACK"], "warning": ["BI-RATIONALE"]},
    "LA-1055": {"blocker": [], "warning": ["ILLUS-VER"]},
    "HV-3001": {"blocker": ["HIPAA-AUTH"], "warning": []},
}

# Best-interest review for AN-2088, submitted to the reviewer with documentation gaps.
# Expected open checks: BI-RATIONALE, BI-SURRENDER-HORIZON, BI-DISCLOSURES (blockers); all others pass.
AN_2088_REVIEW = {
    "consumer_profile": {
        "age": 67,
        "annual_income": 85000,
        "net_worth": 900000,
        "liquid_net_worth": 420000,
        "liquidity_needs": 60000,
        "investment_objective": "preservation",
        "risk_tolerance": "conservative",
        "time_horizon_years": 7,
        "tax_status": "non_qualified",
        "financial_experience": "moderate",
        "existing_annuities": 250000,
        "source_of_funds": "1035 exchange from existing deferred annuity",
    },
    "recommendation": {
        "product_type": "fia",
        "product_name": "Horizon Index 10 FIA (fictional)",
        "carrier_name": "Example Annuity Company (fictional)",
        "premium": 250000,
        "surrender_period_years": 10,
        "riders": [],
        "annual_fees_pct": 0,
    },
    "rationale": "Client wants growth with principal protection.",
    "alternatives": [
        {"description": "Keep the existing deferred annuity", "reason_not_selected": "Lower cap rates and the "
         "client wants index-linked growth; existing surrender charge is 2%."},
    ],
    "disclosures": {
        "buyers_guide": True,
        "product_disclosure": True,
        "surrender_charges": True,
        "producer_relationship_and_compensation": False,
    },
    "replacement": {
        "is_replacement": True,
        "type": "1035",
        "comparison_completed": True,
        "existing_surrender_charge": 2,
        "benefits_lost": "No living benefit rider on the existing contract; no benefits lost.",
    },
}
