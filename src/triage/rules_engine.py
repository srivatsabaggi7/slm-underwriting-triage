"""100% pure Python deterministic underwriting triage priority rules engine."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Mapping

from src.schemas.audit import RuleTrace
from src.schemas.submission import (
    MANDATORY_COPE_AND_VALUATION_FIELDS,
    CommercialPropertySubmission,
    Disposition,
)
from src.triage.checklist import generate_broker_checklist

COASTAL_FLOOD_ZONES = frozenset({"A", "AE", "V", "VE"})
DEFAULT_REFERENCE_YEAR = 2026


@dataclass(frozen=True)
class TriageResult:
    """Deterministic output of the Stage 3 underwriting rules engine."""

    disposition: Disposition
    triggered_rules: list[RuleTrace] = field(default_factory=list)
    broker_checklist: list[str] = field(default_factory=list)


def _to_dict(submission: CommercialPropertySubmission | Mapping[str, Any]) -> dict[str, Any]:
    if isinstance(submission, CommercialPropertySubmission):
        return submission.model_dump()
    return dict(submission)


def _parse_date(value: Any) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    if isinstance(value, str):
        return date.fromisoformat(value[:10])
    return None


def evaluate_triage(
    submission: CommercialPropertySubmission | Mapping[str, Any],
    *,
    ingestion_attempts: int = 1,
    extraction_attempts: int = 1,
    submission_date: date | None = None,
    reference_year: int = DEFAULT_REFERENCE_YEAR,
) -> TriageResult:
    """Evaluate Commercial Property submission strictly in Priority 1 -> 5 order.

    100% deterministic Python logic with zero LLM involvement.
    """
    data = _to_dict(submission)
    eval_date = submission_date or date.today()
    traces: list[RuleTrace] = []

    hazard_grade = data.get("hazard_grade")
    vacancy_pct = data.get("vacancy_pct")
    tiv = data.get("total_insured_value")
    iso_class = data.get("iso_construction_class")
    sprinklered = data.get("sprinklered")

    # ------------------------------------------------------------------
    # Priority 1: DECLINE
    # ------------------------------------------------------------------
    p1_matches: list[RuleTrace] = []

    r_prohibited = hazard_grade == "Prohibited"
    p1_matches.append(
        RuleTrace(
            rule_id="RULE-DEC-001",
            priority=1,
            disposition="DECLINE",
            matched=r_prohibited,
            description="Occupancy hazard grade is Prohibited.",
            actual_values={"hazard_grade": hazard_grade},
        )
    )

    r_vacancy = vacancy_pct is not None and float(vacancy_pct) > 40.0
    p1_matches.append(
        RuleTrace(
            rule_id="RULE-DEC-002",
            priority=1,
            disposition="DECLINE",
            matched=r_vacancy,
            description="Vacancy percentage exceeds 40.0% maximum appetite threshold.",
            actual_values={"vacancy_pct": vacancy_pct},
        )
    )

    r_tiv_cap = tiv is not None and float(tiv) > 100_000_000.0
    p1_matches.append(
        RuleTrace(
            rule_id="RULE-DEC-003",
            priority=1,
            disposition="DECLINE",
            matched=r_tiv_cap,
            description="Total Insured Value exceeds $100,000,000 single-risk treaty capacity.",
            actual_values={"total_insured_value": tiv},
        )
    )

    r_frame_unsprinklered = (
        iso_class == 1
        and sprinklered == "None"
        and tiv is not None
        and float(tiv) > 5_000_000.0
    )
    p1_matches.append(
        RuleTrace(
            rule_id="RULE-DEC-004",
            priority=1,
            disposition="DECLINE",
            matched=r_frame_unsprinklered,
            description="ISO Class 1 Frame unsprinklered building with TIV > $5,000,000.",
            actual_values={
                "iso_construction_class": iso_class,
                "sprinklered": sprinklered,
                "total_insured_value": tiv,
            },
        )
    )

    traces.extend(p1_matches)
    if any(t.matched for t in p1_matches):
        return TriageResult(
            disposition="DECLINE",
            triggered_rules=[t for t in traces if t.matched],
        )

    # ------------------------------------------------------------------
    # Priority 2: INCOMPLETE_SUBMISSION
    # ------------------------------------------------------------------
    has_acord_140 = bool(data.get("has_acord_140", False))
    has_loss_runs = bool(data.get("has_loss_runs", False))
    loss_years = data.get("loss_run_years_covered")
    missing_mandatory = [
        f for f in MANDATORY_COPE_AND_VALUATION_FIELDS if data.get(f) is None
    ]

    r_docs_incomplete = (
        (not has_acord_140)
        or (not has_loss_runs)
        or (loss_years is None or int(loss_years) < 3)
    )
    traces.append(
        RuleTrace(
            rule_id="RULE-INC-001",
            priority=2,
            disposition="INCOMPLETE_SUBMISSION",
            matched=r_docs_incomplete,
            description="Missing ACORD 140, Loss Runs, or fewer than 3 years of loss history.",
            actual_values={
                "has_acord_140": has_acord_140,
                "has_loss_runs": has_loss_runs,
                "loss_run_years_covered": loss_years,
            },
        )
    )

    r_fields_missing = len(missing_mandatory) > 0
    traces.append(
        RuleTrace(
            rule_id="RULE-INC-002",
            priority=2,
            disposition="INCOMPLETE_SUBMISSION",
            matched=r_fields_missing,
            description="One or more mandatory COPE or valuation fields are missing.",
            actual_values={"missing_fields": missing_mandatory},
        )
    )

    if r_docs_incomplete or r_fields_missing:
        return TriageResult(
            disposition="INCOMPLETE_SUBMISSION",
            triggered_rules=[t for t in traces if t.matched],
            broker_checklist=generate_broker_checklist(data),
        )

    # ------------------------------------------------------------------
    # Priority 3: SENIOR_REFERRAL
    # ------------------------------------------------------------------
    assert tiv is not None and iso_class is not None
    tiv_val = float(tiv)
    claims_count = int(data["claims_count_5yr"])
    incurred_losses = float(data["incurred_losses_5yr"])
    wind_hail = str(data["wind_hail_tier"])
    flood_zone = str(data["flood_zone"]).strip().upper()
    year_built = int(data["year_built"])
    roof_year = data.get("roof_last_updated_year")
    currency_code = str(data.get("currency_code", "USD")).strip().upper()
    effective_date = _parse_date(data.get("effective_date"))

    p3_matches: list[RuleTrace] = []

    r_high_tiv = 25_000_000.0 <= tiv_val <= 100_000_000.0
    p3_matches.append(
        RuleTrace(
            rule_id="RULE-REF-001",
            priority=3,
            disposition="SENIOR_REFERRAL",
            matched=r_high_tiv,
            description="TIV between $25,000,000 and $100,000,000 requires senior authority.",
            actual_values={"total_insured_value": tiv_val},
        )
    )

    r_loss_history = claims_count >= 3 or incurred_losses > 250_000.0
    p3_matches.append(
        RuleTrace(
            rule_id="RULE-REF-002",
            priority=3,
            disposition="SENIOR_REFERRAL",
            matched=r_loss_history,
            description="Adverse 5-year loss experience (>= 3 claims or > $250,000 incurred).",
            actual_values={
                "claims_count_5yr": claims_count,
                "incurred_losses_5yr": incurred_losses,
            },
        )
    )

    r_cat_exposure = wind_hail == "Tier_1_Coastal" or flood_zone in COASTAL_FLOOD_ZONES
    p3_matches.append(
        RuleTrace(
            rule_id="RULE-REF-003",
            priority=3,
            disposition="SENIOR_REFERRAL",
            matched=r_cat_exposure,
            description="Catastrophe exposure: Tier 1 Coastal wind/hail or SFHA flood zone (A/AE/V/VE).",
            actual_values={"wind_hail_tier": wind_hail, "flood_zone": flood_zone},
        )
    )

    r_aging_roof = year_built < 1980 and (
        roof_year is None or (reference_year - int(roof_year)) > 20
    )
    p3_matches.append(
        RuleTrace(
            rule_id="RULE-REF-004",
            priority=3,
            disposition="SENIOR_REFERRAL",
            matched=r_aging_roof,
            description="Pre-1980 building with unverified or >20-year-old roof.",
            actual_values={
                "year_built": year_built,
                "roof_last_updated_year": roof_year,
                "reference_year": reference_year,
            },
        )
    )

    r_backdated_or_fx = currency_code != "USD" or (
        effective_date is not None and effective_date < eval_date
    )
    p3_matches.append(
        RuleTrace(
            rule_id="RULE-REF-005",
            priority=3,
            disposition="SENIOR_REFERRAL",
            matched=r_backdated_or_fx,
            description="Non-USD currency or backdated effective date prior to submission date.",
            actual_values={
                "currency_code": currency_code,
                "effective_date": str(effective_date) if effective_date else None,
                "submission_date": str(eval_date),
            },
        )
    )

    traces.extend(p3_matches)
    if any(t.matched for t in p3_matches):
        return TriageResult(
            disposition="SENIOR_REFERRAL",
            triggered_rules=[t for t in traces if t.matched],
        )

    # ------------------------------------------------------------------
    # Priority 5: AUTO_QUOTE (strict straight-through fast-track check)
    # ------------------------------------------------------------------
    clean_first_pass = ingestion_attempts == 1 and extraction_attempts == 1
    auto_quote_eligible = (
        clean_first_pass
        and tiv_val < 5_000_000.0
        and int(iso_class) >= 4
        and sprinklered == "Full"
        and claims_count == 0
        and incurred_losses == 0.0
        and wind_hail == "Inland"
        and flood_zone == "X"
    )

    if auto_quote_eligible:
        auto_trace = RuleTrace(
            rule_id="RULE-AUTO-001",
            priority=5,
            disposition="AUTO_QUOTE",
            matched=True,
            description=(
                "Clean first-pass extraction, TIV < $5M, ISO Class >= 4, Full sprinklers, "
                "zero 5yr claims/losses, Inland wind/hail, Flood Zone X."
            ),
            actual_values={
                "ingestion_attempts": ingestion_attempts,
                "extraction_attempts": extraction_attempts,
                "total_insured_value": tiv_val,
                "iso_construction_class": iso_class,
                "sprinklered": sprinklered,
                "claims_count_5yr": claims_count,
                "incurred_losses_5yr": incurred_losses,
                "wind_hail_tier": wind_hail,
                "flood_zone": flood_zone,
            },
        )
        return TriageResult(disposition="AUTO_QUOTE", triggered_rules=[auto_trace])

    # ------------------------------------------------------------------
    # Priority 4: STANDARD_QUEUE
    # ------------------------------------------------------------------
    std_trace = RuleTrace(
        rule_id="RULE-STD-001",
        priority=4,
        disposition="STANDARD_QUEUE",
        matched=True,
        description=(
            "Complete in-appetite submission routed to standard underwriter queue "
            "(outside straight-through Auto-Quote criteria)."
        ),
        actual_values={
            "ingestion_attempts": ingestion_attempts,
            "extraction_attempts": extraction_attempts,
            "total_insured_value": tiv_val,
            "iso_construction_class": iso_class,
            "sprinklered": sprinklered,
            "claims_count_5yr": claims_count,
            "incurred_losses_5yr": incurred_losses,
            "wind_hail_tier": wind_hail,
            "flood_zone": flood_zone,
        },
    )
    return TriageResult(disposition="STANDARD_QUEUE", triggered_rules=[std_trace])
