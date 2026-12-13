"""Audit trail, validation error, rule trace, and release bundle schemas."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from pydantic import BaseModel, Field

from src.schemas.submission import Disposition, FinalStatus


class StageError(BaseModel):
    """Structured error captured inside a bounded 3-attempt validation loop."""

    stage: str
    attempt: int = Field(ge=1, le=3)
    error_code: str
    message: str
    field_path: Optional[str] = None
    timestamp: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))


class RuleTrace(BaseModel):
    """Deterministic audit record of an underwriting rule evaluation."""

    rule_id: str
    priority: int = Field(ge=1, le=5)
    disposition: Disposition
    matched: bool
    description: str
    actual_values: dict[str, Any] = Field(default_factory=dict)


class AuditBundle(BaseModel):
    """Complete immutable underwriting audit bundle persisted upon release or HITL."""

    submission_id: str
    bundle_sha256: str
    extracted_payload_sha256: Optional[str] = None
    triage_snapshot_sha256: Optional[str] = None
    disposition: Optional[Disposition] = None
    triggered_rules: list[RuleTrace] = Field(default_factory=list)
    guideline_citations: list[str] = Field(default_factory=list)
    broker_checklist: list[str] = Field(default_factory=list)
    verifier_passed: bool = False
    verifier_flags: list[str] = Field(default_factory=list)
    final_status: FinalStatus = "PENDING"
    error_logs: list[StageError] = Field(default_factory=list)
    telemetry: list[dict[str, Any]] = Field(default_factory=list)
