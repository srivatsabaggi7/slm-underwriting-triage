"""Shared test fixtures for unit, integration, edge-case, and BDD suites."""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest


@pytest.fixture
def valid_cope_payload() -> dict[str, Any]:
    """Return a baseline clean, AUTO_QUOTE-eligible Commercial Property submission dict."""
    return {
        "applicant_name": "Midwest Precision Logistics LLC",
        "broker_name": "Aon Commercial Risk",
        "effective_date": date(2027, 1, 15),
        "policy_period_months": 12,
        "currency_code": "USD",
        "has_acord_140": True,
        "has_sov": True,
        "has_loss_runs": True,
        "loss_run_years_covered": 5,
        "iso_construction_class": 5,
        "year_built": 2018,
        "roof_last_updated_year": 2022,
        "square_footage": 45000,
        "stories": 2,
        "naics_code": "493110",
        "occupancy_description": "General Warehousing and Storage",
        "hazard_grade": "Low",
        "vacancy_pct": 5.0,
        "sprinklered": "Full",
        "central_station_fire_alarm": True,
        "ppc_score": 3,
        "hydrant_distance_ft": 250,
        "state_code": "OH",
        "flood_zone": "X",
        "wildfire_risk_tier": "Low",
        "wind_hail_tier": "Inland",
        "adjacent_hazard": False,
        "building_limit": 2_500_000.0,
        "bpp_contents_limit": 1_000_000.0,
        "business_income_limit": 500_000.0,
        "total_insured_value": 4_000_000.0,
        "deductible": 10_000.0,
        "claims_count_5yr": 0,
        "incurred_losses_5yr": 0.0,
    }
