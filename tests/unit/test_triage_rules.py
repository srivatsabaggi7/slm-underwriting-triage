"""TDD-TRI-001..018: Deterministic underwriting triage priority rules tests."""

from __future__ import annotations

from datetime import date

from src.triage.rules_engine import evaluate_triage

EVAL_DATE = date(2026, 12, 13)


def test_tdd_tri_001_decline_prohibited_hazard(valid_cope_payload: dict) -> None:
    """TDD-TRI-001: Prohibited occupancy hazard triggers Priority 1 DECLINE."""
    payload = {**valid_cope_payload, "hazard_grade": "Prohibited"}
    res = evaluate_triage(payload, submission_date=EVAL_DATE)
    assert res.disposition == "DECLINE"
    assert any(r.rule_id == "RULE-DEC-001" for r in res.triggered_rules)


def test_tdd_tri_002_decline_vacancy_above_40(valid_cope_payload: dict) -> None:
    """TDD-TRI-002: Vacancy > 40% triggers Priority 1 DECLINE; 40.0% exact does not."""
    declined = evaluate_triage({**valid_cope_payload, "vacancy_pct": 40.1}, submission_date=EVAL_DATE)
    assert declined.disposition == "DECLINE"
    assert any(r.rule_id == "RULE-DEC-002" for r in declined.triggered_rules)

    allowed = evaluate_triage({**valid_cope_payload, "vacancy_pct": 40.0}, submission_date=EVAL_DATE)
    assert allowed.disposition != "DECLINE"


def test_tdd_tri_003_decline_tiv_above_100m(valid_cope_payload: dict) -> None:
    """TDD-TRI-003: TIV > $100M triggers Priority 1 DECLINE."""
    res = evaluate_triage(
        {**valid_cope_payload, "total_insured_value": 100_000_001.0},
        submission_date=EVAL_DATE,
    )
    assert res.disposition == "DECLINE"
    assert any(r.rule_id == "RULE-DEC-003" for r in res.triggered_rules)


def test_tdd_tri_004_decline_iso1_unsprinklered_over_5m(valid_cope_payload: dict) -> None:
    """TDD-TRI-004: ISO Class 1 Frame unsprinklered > $5M TIV triggers Priority 1 DECLINE."""
    res = evaluate_triage(
        {
            **valid_cope_payload,
            "iso_construction_class": 1,
            "sprinklered": "None",
            "total_insured_value": 5_000_001.0,
        },
        submission_date=EVAL_DATE,
    )
    assert res.disposition == "DECLINE"
    assert any(r.rule_id == "RULE-DEC-004" for r in res.triggered_rules)


def test_tdd_tri_005_decline_overrides_incomplete_and_referral(valid_cope_payload: dict) -> None:
    """TDD-TRI-005: Priority 1 DECLINE strictly overrides Priority 2 & Priority 3."""
    payload = {
        **valid_cope_payload,
        "hazard_grade": "Prohibited",
        "has_acord_140": False,
        "wind_hail_tier": "Tier_1_Coastal",
    }
    res = evaluate_triage(payload, submission_date=EVAL_DATE)
    assert res.disposition == "DECLINE"


def test_tdd_tri_006_incomplete_missing_acord_140(valid_cope_payload: dict) -> None:
    """TDD-TRI-006: Missing ACORD 140 triggers INCOMPLETE_SUBMISSION with checklist."""
    res = evaluate_triage(
        {**valid_cope_payload, "has_acord_140": False},
        submission_date=EVAL_DATE,
    )
    assert res.disposition == "INCOMPLETE_SUBMISSION"
    assert any("ACORD 140" in item for item in res.broker_checklist)


def test_tdd_tri_007_incomplete_missing_or_short_loss_runs(valid_cope_payload: dict) -> None:
    """TDD-TRI-007: Missing loss runs or < 3 years coverage triggers INCOMPLETE_SUBMISSION."""
    no_runs = evaluate_triage(
        {**valid_cope_payload, "has_loss_runs": False, "loss_run_years_covered": 0},
        submission_date=EVAL_DATE,
    )
    assert no_runs.disposition == "INCOMPLETE_SUBMISSION"

    two_yrs = evaluate_triage(
        {**valid_cope_payload, "has_loss_runs": True, "loss_run_years_covered": 2},
        submission_date=EVAL_DATE,
    )
    assert two_yrs.disposition == "INCOMPLETE_SUBMISSION"
    assert any("2 year(s)" in item for item in two_yrs.broker_checklist)


def test_tdd_tri_008_incomplete_missing_mandatory_valuation_field(valid_cope_payload: dict) -> None:
    """TDD-TRI-008: None in mandatory COPE/valuation field triggers INCOMPLETE_SUBMISSION."""
    payload = {**valid_cope_payload, "claims_count_5yr": None}
    res = evaluate_triage(payload, submission_date=EVAL_DATE)
    assert res.disposition == "INCOMPLETE_SUBMISSION"
    assert any("claims_count_5yr" in item for item in res.broker_checklist)


def test_tdd_tri_009_incomplete_overrides_senior_referral(valid_cope_payload: dict) -> None:
    """TDD-TRI-009: Priority 2 INCOMPLETE_SUBMISSION overrides Priority 3 SENIOR_REFERRAL."""
    payload = {
        **valid_cope_payload,
        "has_loss_runs": False,
        "loss_run_years_covered": 0,
        "wind_hail_tier": "Tier_1_Coastal",
    }
    res = evaluate_triage(payload, submission_date=EVAL_DATE)
    assert res.disposition == "INCOMPLETE_SUBMISSION"


def test_tdd_tri_010_referral_tiv_25m_to_100m(valid_cope_payload: dict) -> None:
    """TDD-TRI-010: TIV in [$25M, $100M] triggers SENIOR_REFERRAL."""
    res_25m = evaluate_triage(
        {**valid_cope_payload, "total_insured_value": 25_000_000.0},
        submission_date=EVAL_DATE,
    )
    assert res_25m.disposition == "SENIOR_REFERRAL"
    assert any(r.rule_id == "RULE-REF-001" for r in res_25m.triggered_rules)

    res_100m = evaluate_triage(
        {**valid_cope_payload, "total_insured_value": 100_000_000.0},
        submission_date=EVAL_DATE,
    )
    assert res_100m.disposition == "SENIOR_REFERRAL"


def test_tdd_tri_011_referral_claims_or_incurred_losses(valid_cope_payload: dict) -> None:
    """TDD-TRI-011: >= 3 claims or > $250k incurred losses triggers SENIOR_REFERRAL."""
    by_count = evaluate_triage(
        {**valid_cope_payload, "claims_count_5yr": 3, "incurred_losses_5yr": 15_000.0},
        submission_date=EVAL_DATE,
    )
    assert by_count.disposition == "SENIOR_REFERRAL"

    by_amount = evaluate_triage(
        {**valid_cope_payload, "claims_count_5yr": 1, "incurred_losses_5yr": 250_001.0},
        submission_date=EVAL_DATE,
    )
    assert by_amount.disposition == "SENIOR_REFERRAL"


def test_tdd_tri_012_referral_coastal_wind_or_sfha_flood(valid_cope_payload: dict) -> None:
    """TDD-TRI-012: Tier_1_Coastal or Flood Zone in {A, AE, V, VE} triggers SENIOR_REFERRAL."""
    coastal = evaluate_triage(
        {**valid_cope_payload, "wind_hail_tier": "Tier_1_Coastal"},
        submission_date=EVAL_DATE,
    )
    assert coastal.disposition == "SENIOR_REFERRAL"

    for zone in ("A", "AE", "V", "VE"):
        flood = evaluate_triage(
            {**valid_cope_payload, "flood_zone": zone},
            submission_date=EVAL_DATE,
        )
        assert flood.disposition == "SENIOR_REFERRAL"


def test_tdd_tri_013_referral_pre1980_and_old_or_missing_roof(valid_cope_payload: dict) -> None:
    """TDD-TRI-013: Pre-1980 building with None or >20yr old roof triggers SENIOR_REFERRAL."""
    missing_roof = evaluate_triage(
        {**valid_cope_payload, "year_built": 1975, "roof_last_updated_year": None},
        submission_date=EVAL_DATE,
        reference_year=2026,
    )
    assert missing_roof.disposition == "SENIOR_REFERRAL"

    old_roof = evaluate_triage(
        {**valid_cope_payload, "year_built": 1975, "roof_last_updated_year": 2005},
        submission_date=EVAL_DATE,
        reference_year=2026,
    )
    assert old_roof.disposition == "SENIOR_REFERRAL"

    recent_roof = evaluate_triage(
        {**valid_cope_payload, "year_built": 1975, "roof_last_updated_year": 2006},
        submission_date=EVAL_DATE,
        reference_year=2026,
    )
    assert recent_roof.disposition != "SENIOR_REFERRAL"


def test_tdd_tri_014_referral_non_usd_or_backdated_effective_date(valid_cope_payload: dict) -> None:
    """TDD-TRI-014: Non-USD currency or effective_date < submission_date triggers SENIOR_REFERRAL."""
    non_usd = evaluate_triage(
        {**valid_cope_payload, "currency_code": "CAD"},
        submission_date=EVAL_DATE,
    )
    assert non_usd.disposition == "SENIOR_REFERRAL"

    backdated = evaluate_triage(
        {**valid_cope_payload, "effective_date": date(2026, 12, 1)},
        submission_date=EVAL_DATE,
    )
    assert backdated.disposition == "SENIOR_REFERRAL"


def test_tdd_tri_015_standard_queue_mid_tiv_or_minor_claims(valid_cope_payload: dict) -> None:
    """TDD-TRI-015: Complete in-appetite submission with TIV 5M..25M or 1-2 claims goes to STANDARD_QUEUE."""
    mid_tiv = evaluate_triage(
        {**valid_cope_payload, "total_insured_value": 12_000_000.0},
        submission_date=EVAL_DATE,
    )
    assert mid_tiv.disposition == "STANDARD_QUEUE"

    two_claims = evaluate_triage(
        {**valid_cope_payload, "claims_count_5yr": 2, "incurred_losses_5yr": 45_000.0},
        submission_date=EVAL_DATE,
    )
    assert two_claims.disposition == "STANDARD_QUEUE"


def test_tdd_tri_016_auto_quote_happy_path(valid_cope_payload: dict) -> None:
    """TDD-TRI-016: Clean first-pass submission meeting all Priority 5 gates gets AUTO_QUOTE."""
    res = evaluate_triage(
        valid_cope_payload,
        ingestion_attempts=1,
        extraction_attempts=1,
        submission_date=EVAL_DATE,
    )
    assert res.disposition == "AUTO_QUOTE"
    assert res.triggered_rules[0].rule_id == "RULE-AUTO-001"


def test_tdd_tri_017_auto_quote_blocked_by_retry_attempt_gt_1(valid_cope_payload: dict) -> None:
    """TDD-TRI-017: Retry attempts > 1 downgrade AUTO_QUOTE eligibility to STANDARD_QUEUE."""
    res_ing = evaluate_triage(
        valid_cope_payload,
        ingestion_attempts=2,
        extraction_attempts=1,
        submission_date=EVAL_DATE,
    )
    assert res_ing.disposition == "STANDARD_QUEUE"

    res_ext = evaluate_triage(
        valid_cope_payload,
        ingestion_attempts=1,
        extraction_attempts=2,
        submission_date=EVAL_DATE,
    )
    assert res_ext.disposition == "STANDARD_QUEUE"


def test_tdd_tri_018_auto_quote_blocked_by_iso_class_or_sprinkler_or_tier2(
    valid_cope_payload: dict,
) -> None:
    """TDD-TRI-018: ISO < 4, non-Full sprinkler, or Tier_2 wind routes to STANDARD_QUEUE."""
    assert (
        evaluate_triage(
            {**valid_cope_payload, "iso_construction_class": 3},
            submission_date=EVAL_DATE,
        ).disposition
        == "STANDARD_QUEUE"
    )
    assert (
        evaluate_triage(
            {**valid_cope_payload, "sprinklered": "Partial"},
            submission_date=EVAL_DATE,
        ).disposition
        == "STANDARD_QUEUE"
    )
    assert (
        evaluate_triage(
            {**valid_cope_payload, "wind_hail_tier": "Tier_2"},
            submission_date=EVAL_DATE,
        ).disposition
        == "STANDARD_QUEUE"
    )
