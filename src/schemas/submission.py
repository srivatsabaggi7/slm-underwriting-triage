"""Contract-first Pydantic v2 domain schema for Commercial Property submissions."""

from __future__ import annotations

import hashlib
import json
import re
from datetime import date
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

HazardGrade = Literal["Low", "Moderate", "High", "Prohibited"]
SprinklerStatus = Literal["Full", "Partial", "None"]
WildfireTier = Literal["Low", "Moderate", "High"]
WindHailTier = Literal["Tier_1_Coastal", "Tier_2", "Inland"]
Disposition = Literal[
    "AUTO_QUOTE",
    "STANDARD_QUEUE",
    "SENIOR_REFERRAL",
    "INCOMPLETE_SUBMISSION",
    "DECLINE",
]
FinalStatus = Literal["PENDING", "RELEASED", "HITL_EXCEPTION"]

MANDATORY_COPE_AND_VALUATION_FIELDS: tuple[str, ...] = (
    "applicant_name",
    "broker_name",
    "effective_date",
    "policy_period_months",
    "currency_code",
    "iso_construction_class",
    "year_built",
    "square_footage",
    "stories",
    "naics_code",
    "occupancy_description",
    "hazard_grade",
    "vacancy_pct",
    "sprinklered",
    "central_station_fire_alarm",
    "ppc_score",
    "hydrant_distance_ft",
    "state_code",
    "flood_zone",
    "wildfire_risk_tier",
    "wind_hail_tier",
    "adjacent_hazard",
    "building_limit",
    "bpp_contents_limit",
    "business_income_limit",
    "total_insured_value",
    "deductible",
    "claims_count_5yr",
    "incurred_losses_5yr",
)


class CommercialPropertySubmission(BaseModel):
    """Canonical Commercial Property (P&C) COPE & valuation submission contract."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    # Metadata
    applicant_name: str = Field(min_length=1, max_length=256)
    broker_name: str = Field(min_length=1, max_length=256)
    effective_date: date
    policy_period_months: int = Field(ge=1, le=36)
    currency_code: str = Field(default="USD", min_length=3, max_length=3)

    # Document Completeness
    has_acord_140: bool
    has_sov: bool
    has_loss_runs: bool
    loss_run_years_covered: int = Field(ge=0, le=20)

    # Construction (C)
    iso_construction_class: int = Field(ge=1, le=6)
    year_built: int = Field(ge=1700, le=2026)
    roof_last_updated_year: Optional[int] = Field(default=None, ge=1700, le=2026)
    square_footage: int = Field(ge=0)
    stories: int = Field(ge=1, le=200)

    # Occupancy (O)
    naics_code: str = Field(pattern=r"^\d{6}$")
    occupancy_description: str = Field(min_length=1, max_length=512)
    hazard_grade: HazardGrade
    vacancy_pct: float = Field(ge=0.0, le=100.0)

    # Protection (P)
    sprinklered: SprinklerStatus
    central_station_fire_alarm: bool
    ppc_score: int = Field(ge=1, le=10)
    hydrant_distance_ft: int = Field(ge=0, le=50000)

    # Exposure (E)
    state_code: str = Field(pattern=r"^[A-Z]{2}$")
    flood_zone: str = Field(min_length=1, max_length=16)
    wildfire_risk_tier: WildfireTier
    wind_hail_tier: WindHailTier
    adjacent_hazard: bool

    # Valuation and Losses
    building_limit: float = Field(ge=0.0)
    bpp_contents_limit: float = Field(ge=0.0)
    business_income_limit: float = Field(ge=0.0)
    total_insured_value: float = Field(ge=0.0)
    deductible: float = Field(ge=0.0)
    claims_count_5yr: Optional[int] = Field(default=None, ge=0)
    incurred_losses_5yr: Optional[float] = Field(default=None, ge=0.0)

    @field_validator("currency_code", "state_code", mode="before")
    @classmethod
    def _uppercase_code(cls, value: str) -> str:
        if isinstance(value, str):
            return value.strip().upper()
        return value

    @field_validator("flood_zone", mode="before")
    @classmethod
    def _normalize_flood_zone(cls, value: str) -> str:
        if isinstance(value, str):
            cleaned = re.sub(
                r"^(?:FLOOD\s+ZONE|ZONE)\s+", "", value.strip(), flags=re.IGNORECASE
            )
            return cleaned.strip().upper()
        return value

    @model_validator(mode="after")
    def _validate_temporal_consistency(self) -> "CommercialPropertySubmission":
        if (
            self.roof_last_updated_year is not None
            and self.roof_last_updated_year < self.year_built
        ):
            raise ValueError(
                f"roof_last_updated_year ({self.roof_last_updated_year}) cannot precede "
                f"year_built ({self.year_built})"
            )
        return self

    def canonical_sha256(self) -> str:
        """Compute deterministic SHA-256 fingerprint of the validated payload."""
        canonical_json = json.dumps(
            self.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
        )
        return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def compute_payload_sha256(payload: dict) -> str:
    """Compute canonical SHA-256 hash of a serialized submission dictionary."""
    canonical_json = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()
