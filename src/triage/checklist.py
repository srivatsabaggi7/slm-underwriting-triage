"""Actionable broker follow-up checklist generator for incomplete submissions."""

from __future__ import annotations

from typing import Any

from src.schemas.submission import MANDATORY_COPE_AND_VALUATION_FIELDS


def generate_broker_checklist(data: dict[str, Any]) -> list[str]:
    """Build a deterministic checklist of missing documents or COPE/valuation fields."""
    checklist: list[str] = []

    if not data.get("has_acord_140", False):
        checklist.append(
            "Provide signed ACORD 140 Commercial Property Section application."
        )
    if not data.get("has_sov", False):
        checklist.append(
            "Provide current Statement of Values (SOV) detailing building, BPP, and BI limits."
        )

    has_loss_runs = bool(data.get("has_loss_runs", False))
    loss_years = data.get("loss_run_years_covered")
    if not has_loss_runs:
        checklist.append(
            "Provide currently valued carrier-issued Loss Runs covering at least 3 years (5 years preferred)."
        )
    elif loss_years is None or int(loss_years) < 3:
        checklist.append(
            f"Provide extended Loss Runs: only {loss_years or 0} year(s) supplied; minimum 3 years required."
        )

    missing_fields = [
        field
        for field in MANDATORY_COPE_AND_VALUATION_FIELDS
        if data.get(field) is None
    ]
    if missing_fields:
        checklist.append(
            "Supply missing mandatory COPE/valuation fields: "
            + ", ".join(missing_fields)
            + "."
        )

    return checklist
