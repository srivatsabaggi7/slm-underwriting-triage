"""Deterministic Stage 2 validation: schema, TIV math, NAICS, span grounding, temporal checks."""

from __future__ import annotations

import re
from typing import Any

from pydantic import ValidationError

from src.rag.seed_data import naics_code_exists
from src.schemas.audit import StageError
from src.schemas.submission import CommercialPropertySubmission, compute_payload_sha256

_NUM_TOKEN_RE = re.compile(
    r"(?<!\d)(?:\$\s*)?(\d{1,3}(?:,\d{3})+|\d+)(?:\.(\d+))?\s*(mm|m|k|million|thousand)?\b",
    re.IGNORECASE,
)
_ZERO_CLAIMS_PHRASE_RE = re.compile(
    r"\b(?:no\s+claims?|zero\s+(?:claims?|losses?)|loss[-\s]?free|none\s+reported)\b",
    re.IGNORECASE,
)

_UNIT_MULTIPLIERS: dict[str, float] = {
    "k": 1_000.0,
    "thousand": 1_000.0,
    "m": 1_000_000.0,
    "mm": 1_000_000.0,
    "million": 1_000_000.0,
}


def extract_currency_normalized_numbers(text: str) -> list[float]:
    """Extract numeric and currency-shorthand values ($4.5M, $500K, 1,250,000.00) from text."""
    values: list[float] = []
    for match in _NUM_TOKEN_RE.finditer(text):
        whole = match.group(1).replace(",", "")
        frac = match.group(2)
        unit = (match.group(3) or "").lower()
        num_str = f"{whole}.{frac}" if frac is not None else whole
        try:
            val = float(num_str)
        except ValueError:
            continue
        if unit in _UNIT_MULTIPLIERS:
            val *= _UNIT_MULTIPLIERS[unit]
        values.append(val)
    return values


def _is_number_grounded(target: float, source_numbers: list[float], tol: float = 1.0) -> bool:
    return any(abs(target - num) <= tol for num in source_numbers)


def validate_extraction(
    raw_payload: dict[str, Any],
    parsed_markdown: str,
    *,
    attempt: int = 1,
    tiv_tolerance_usd: float = 1.0,
    reference_year: int = 2026,
    naics_lookup_fn: Any = naics_code_exists,
) -> tuple[bool, CommercialPropertySubmission | None, str | None, list[StageError]]:
    """Run all 5 deterministic Stage 2 validators against extracted SLM output."""
    errors: list[StageError] = []

    # 1. Pydantic schema bounds & temporal validator inside model
    try:
        sub = CommercialPropertySubmission.model_validate(raw_payload)
    except ValidationError as exc:
        for err in exc.errors():
            loc = ".".join(str(p) for p in err.get("loc", ()))
            errors.append(
                StageError(
                    stage="stage2_extract",
                    attempt=attempt,
                    error_code="SCHEMA_VALIDATION_ERROR",
                    message=err.get("msg", "Invalid field value"),
                    field_path=loc or None,
                )
            )
        return False, None, None, errors

    # 1b. Strict > 0 checks (kept out of Pydantic Field(gt=0) so google-genai Schema has no exclusiveMinimum)
    if sub.square_footage <= 0:
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="SCHEMA_VALIDATION_ERROR",
                message="Input should be greater than 0",
                field_path="square_footage",
            )
        )
    if sub.total_insured_value <= 0.0:
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="SCHEMA_VALIDATION_ERROR",
                message="Input should be greater than 0",
                field_path="total_insured_value",
            )
        )

    # 2. Cross-field TIV math
    component_sum = sub.building_limit + sub.bpp_contents_limit + sub.business_income_limit
    tiv_diff = abs(component_sum - sub.total_insured_value)
    if tiv_diff > tiv_tolerance_usd:
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="TIV_MATH_MISMATCH",
                message=(
                    f"building_limit ({sub.building_limit}) + bpp_contents_limit "
                    f"({sub.bpp_contents_limit}) + business_income_limit "
                    f"({sub.business_income_limit}) = {component_sum}, which differs from "
                    f"total_insured_value ({sub.total_insured_value}) by {tiv_diff:.2f} (> {tiv_tolerance_usd})."
                ),
                field_path="total_insured_value",
            )
        )

    # 3. NAICS code existence check
    if not naics_lookup_fn(sub.naics_code):
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="INVALID_NAICS_CODE",
                message=f"NAICS code '{sub.naics_code}' was not found in the grounded NAICS catalog.",
                field_path="naics_code",
            )
        )

    # 4. Span grounding of numeric limits & claims in source text
    source_numbers = extract_currency_normalized_numbers(parsed_markdown)
    positive_numeric_fields = (
        ("building_limit", sub.building_limit),
        ("bpp_contents_limit", sub.bpp_contents_limit),
        ("business_income_limit", sub.business_income_limit),
        ("total_insured_value", sub.total_insured_value),
        ("deductible", sub.deductible),
    )
    for field_name, val in positive_numeric_fields:
        if val > 0 and not _is_number_grounded(val, source_numbers, tol=tiv_tolerance_usd):
            errors.append(
                StageError(
                    stage="stage2_extract",
                    attempt=attempt,
                    error_code="UNGROUNDED_NUMERIC_SPAN",
                    message=(
                        f"Extracted {field_name}={val} could not be grounded in source document text."
                    ),
                    field_path=field_name,
                )
            )

    if sub.claims_count_5yr is not None:
        if sub.claims_count_5yr > 0:
            if not _is_number_grounded(float(sub.claims_count_5yr), source_numbers, tol=0.0):
                errors.append(
                    StageError(
                        stage="stage2_extract",
                        attempt=attempt,
                        error_code="UNGROUNDED_NUMERIC_SPAN",
                        message=(
                            f"Extracted claims_count_5yr={sub.claims_count_5yr} "
                            "could not be grounded in source document text."
                        ),
                        field_path="claims_count_5yr",
                    )
                )
        else:
            has_zero_evidence = _is_number_grounded(0.0, source_numbers, tol=0.0) or bool(
                _ZERO_CLAIMS_PHRASE_RE.search(parsed_markdown)
            )
            if not has_zero_evidence:
                errors.append(
                    StageError(
                        stage="stage2_extract",
                        attempt=attempt,
                        error_code="UNGROUNDED_NUMERIC_SPAN",
                        message=(
                            "Extracted claims_count_5yr=0 lacks explicit zero-claim or "
                            "loss-free evidence in source document text."
                        ),
                        field_path="claims_count_5yr",
                    )
                )

    if sub.incurred_losses_5yr is not None and sub.incurred_losses_5yr > 0:
        if not _is_number_grounded(sub.incurred_losses_5yr, source_numbers, tol=tiv_tolerance_usd):
            errors.append(
                StageError(
                    stage="stage2_extract",
                    attempt=attempt,
                    error_code="UNGROUNDED_NUMERIC_SPAN",
                    message=(
                        f"Extracted incurred_losses_5yr={sub.incurred_losses_5yr} "
                        "could not be grounded in source document text."
                    ),
                    field_path="incurred_losses_5yr",
                )
            )

    # 5. Temporal consistency against reference year
    if sub.year_built > reference_year:
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="TEMPORAL_INCONSISTENCY",
                message=f"year_built ({sub.year_built}) exceeds reference year {reference_year}.",
                field_path="year_built",
            )
        )
    if sub.roof_last_updated_year is not None and sub.roof_last_updated_year > reference_year:
        errors.append(
            StageError(
                stage="stage2_extract",
                attempt=attempt,
                error_code="TEMPORAL_INCONSISTENCY",
                message=(
                    f"roof_last_updated_year ({sub.roof_last_updated_year}) "
                    f"exceeds reference year {reference_year}."
                ),
                field_path="roof_last_updated_year",
            )
        )

    if errors:
        return False, None, None, errors

    payload_sha = compute_payload_sha256(sub.model_dump(mode="json"))
    return True, sub, payload_sha, []
