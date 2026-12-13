"""TDD-EXT-001..004: Pydantic v2 domain schema validation tests."""

from __future__ import annotations

import json
from datetime import date

import pytest
from google.genai import types
from pydantic import ValidationError

from src.schemas.submission import CommercialPropertySubmission


def test_tdd_ext_001_valid_submission_roundtrip(valid_cope_payload: dict) -> None:
    """TDD-EXT-001: Valid COPE & valuation payload instantiates cleanly and hashes deterministically."""
    sub = CommercialPropertySubmission(**valid_cope_payload)
    assert sub.applicant_name == "Midwest Precision Logistics LLC"
    assert sub.currency_code == "USD"
    assert sub.state_code == "OH"
    assert len(sub.canonical_sha256()) == 64
    assert sub.canonical_sha256() == CommercialPropertySubmission(**valid_cope_payload).canonical_sha256()


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("iso_construction_class", 0),
        ("iso_construction_class", 7),
        ("vacancy_pct", -1.0),
        ("vacancy_pct", 101.0),
        ("ppc_score", 0),
        ("ppc_score", 11),
        ("year_built", 1650),
        ("year_built", 2030),
        ("square_footage", -1),
        ("stories", 0),
        ("total_insured_value", -1.0),
        ("building_limit", -500.0),
        ("deductible", -1.0),
    ],
)
def test_tdd_ext_002_numeric_bounds_enforced(
    valid_cope_payload: dict, field: str, bad_value: object
) -> None:
    """TDD-EXT-002: Numeric field bounds reject out-of-range COPE and valuation inputs."""
    payload = dict(valid_cope_payload)
    payload[field] = bad_value
    with pytest.raises(ValidationError):
        CommercialPropertySubmission(**payload)


@pytest.mark.parametrize(
    "field,bad_value",
    [
        ("naics_code", "49311"),
        ("naics_code", "49311A"),
        ("state_code", "OHIO"),
        ("hazard_grade", "Extreme"),
        ("sprinklered", "PartialOnly"),
        ("wind_hail_tier", "Coastal"),
        ("wildfire_risk_tier", "Severe"),
    ],
)
def test_tdd_ext_003_pattern_and_literal_constraints(
    valid_cope_payload: dict, field: str, bad_value: object
) -> None:
    """TDD-EXT-003: NAICS pattern, state code, and Literal enums reject invalid values."""
    payload = dict(valid_cope_payload)
    payload[field] = bad_value
    with pytest.raises(ValidationError):
        CommercialPropertySubmission(**payload)


def test_tdd_ext_004_temporal_roof_consistency_and_normalization(
    valid_cope_payload: dict,
) -> None:
    """TDD-EXT-004: Roof update year cannot precede year_built; codes normalize to uppercase."""
    bad = dict(valid_cope_payload)
    bad["year_built"] = 2010
    bad["roof_last_updated_year"] = 2005
    with pytest.raises(ValidationError, match="roof_last_updated_year"):
        CommercialPropertySubmission(**bad)

    norm = dict(valid_cope_payload)
    norm["currency_code"] = " cad "
    norm["state_code"] = "tx"
    norm["flood_zone"] = "ae"
    norm["effective_date"] = date(2027, 2, 1)
    sub = CommercialPropertySubmission(**norm)
    assert sub.currency_code == "CAD"
    assert sub.state_code == "TX"
    assert sub.flood_zone == "AE"


def test_tdd_ext_004b_google_genai_schema_has_no_exclusive_minimum() -> None:
    """CommercialPropertySubmission JSON schema avoids exclusiveMinimum for google-genai."""
    schema_str = json.dumps(CommercialPropertySubmission.model_json_schema())
    assert "exclusiveMinimum" not in schema_str
    cfg = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=CommercialPropertySubmission,
    )
    assert cfg.response_schema is CommercialPropertySubmission


@pytest.mark.parametrize(
    "raw_zone,expected_zone",
    [
        ("Flood Zone X", "X"),
        ("zone ae", "AE"),
        ("X", "X"),
    ],
)
def test_tdd_ext_004c_flood_zone_prefix_normalization(
    valid_cope_payload: dict, raw_zone: str, expected_zone: str
) -> None:
    """flood_zone strips leading 'Flood Zone'/'Zone' prefixes and uppercases FEMA code."""
    sub = CommercialPropertySubmission(**{**valid_cope_payload, "flood_zone": raw_zone})
    assert sub.flood_zone == expected_zone
