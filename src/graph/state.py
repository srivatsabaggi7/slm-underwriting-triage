"""LangGraph UnderwritingGraphState contract."""

from __future__ import annotations

import operator
from typing import Annotated, Any, Optional, TypedDict

from src.schemas.submission import Disposition, FinalStatus


class UnderwritingGraphState(TypedDict):
    """Typed state flowing through the 4-stage cyclic LangGraph workflow."""

    submission_id: str
    bundle_sha256: str
    raw_email_text: str
    attachment_paths: list[str]
    is_hitl_resume: bool

    ingestion_attempts: int
    parsed_markdown: str
    detected_forms: list[str]
    char_density_per_page: list[float]
    ingestion_valid: bool

    extraction_attempts: int
    rag_context: dict[str, Any]
    degraded_rag_mode: bool
    extracted_cope: Optional[dict[str, Any]]
    extracted_payload_sha256: Optional[str]
    extraction_valid: bool

    triage_snapshot_sha256: Optional[str]
    disposition: Optional[Disposition]
    triggered_rules: list[dict[str, Any]]
    guideline_citations: list[str]
    broker_checklist: list[str]

    verifier_attempts: int
    verifier_passed: bool
    verifier_flags: list[str]
    final_status: FinalStatus

    error_logs: Annotated[list[dict[str, Any]], operator.add]
    telemetry: Annotated[list[dict[str, Any]], operator.add]


def make_initial_state(
    *,
    submission_id: str,
    raw_email_text: str = "",
    attachment_paths: list[str] | None = None,
    bundle_sha256: str = "",
    is_hitl_resume: bool = False,
    extracted_cope: dict[str, Any] | None = None,
    extracted_payload_sha256: str | None = None,
) -> UnderwritingGraphState:
    """Create a well-formed initial UnderwritingGraphState."""
    return {
        "submission_id": submission_id,
        "bundle_sha256": bundle_sha256,
        "raw_email_text": raw_email_text,
        "attachment_paths": list(attachment_paths or []),
        "is_hitl_resume": is_hitl_resume,
        "ingestion_attempts": 1 if is_hitl_resume else 0,
        "parsed_markdown": "",
        "detected_forms": [],
        "char_density_per_page": [],
        "ingestion_valid": is_hitl_resume,
        "extraction_attempts": 1 if is_hitl_resume else 0,
        "rag_context": {},
        "degraded_rag_mode": False,
        "extracted_cope": extracted_cope,
        "extracted_payload_sha256": extracted_payload_sha256,
        "extraction_valid": is_hitl_resume,
        "triage_snapshot_sha256": None,
        "disposition": None,
        "triggered_rules": [],
        "guideline_citations": [],
        "broker_checklist": [],
        "verifier_attempts": 0,
        "verifier_passed": False,
        "verifier_flags": [],
        "final_status": "PENDING",
        "error_logs": [],
        "telemetry": [],
    }
