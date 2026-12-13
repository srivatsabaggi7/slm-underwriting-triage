"""Stage 4 deterministic verifier: SHA-256 reconciliation, retry floor, and citations."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from src.rag.qdrant_store import HybridKnowledgeStore, get_knowledge_store
from src.schemas.audit import RuleTrace, StageError
from src.schemas.submission import Disposition, compute_payload_sha256


@dataclass
class VerifierResult:
    """Result returned by Stage 4 Verifier & Release Gate."""

    passed: bool
    disposition: Disposition | None
    triggered_rules: list[dict[str, Any]] = field(default_factory=list)
    guideline_citations: list[str] = field(default_factory=list)
    verifier_flags: list[str] = field(default_factory=list)
    errors: list[StageError] = field(default_factory=list)
    degraded_rag_mode: bool = False


def verify_and_gate(
    *,
    extracted_cope: dict[str, Any] | None,
    extracted_payload_sha256: str | None,
    triage_snapshot_sha256: str | None,
    disposition: Disposition | None,
    triggered_rules: list[dict[str, Any]],
    broker_checklist: list[str],
    ingestion_attempts: int,
    extraction_attempts: int,
    verifier_attempt: int = 1,
    knowledge_store: HybridKnowledgeStore | None = None,
) -> VerifierResult:
    """Enforce release gate integrity before committing final disposition."""
    errors: list[StageError] = []
    flags: list[str] = []
    rules = [dict(r) for r in triggered_rules]
    effective_disposition = disposition

    # 1. Payload presence & cryptographic SHA-256 reconciliation
    if not extracted_cope or not extracted_payload_sha256 or not triage_snapshot_sha256:
        errors.append(
            StageError(
                stage="stage4_verifier",
                attempt=verifier_attempt,
                error_code="MISSING_PAYLOAD_OR_HASH",
                message="Extracted COPE payload or SHA-256 hashes are missing at release gate.",
            )
        )
    else:
        recomputed_sha = compute_payload_sha256(extracted_cope)
        if (
            triage_snapshot_sha256 != extracted_payload_sha256
            or recomputed_sha != extracted_payload_sha256
        ):
            errors.append(
                StageError(
                    stage="stage4_verifier",
                    attempt=verifier_attempt,
                    error_code="SHA256_MISMATCH",
                    message=(
                        "Payload hash drift detected between Stage 2 extraction and Stage 3 triage "
                        f"(extracted={extracted_payload_sha256}, triage={triage_snapshot_sha256}, "
                        f"recomputed={recomputed_sha})."
                    ),
                )
            )

    # 2. Audit trace completeness
    if effective_disposition is None:
        errors.append(
            StageError(
                stage="stage4_verifier",
                attempt=verifier_attempt,
                error_code="MISSING_DISPOSITION",
                message="Stage 3 triage disposition is missing.",
            )
        )
    if not rules:
        errors.append(
            StageError(
                stage="stage4_verifier",
                attempt=verifier_attempt,
                error_code="EMPTY_RULE_TRACE",
                message="Audit trace must contain at least one evaluated rule.",
            )
        )
    if effective_disposition == "INCOMPLETE_SUBMISSION" and not broker_checklist:
        errors.append(
            StageError(
                stage="stage4_verifier",
                attempt=verifier_attempt,
                error_code="MISSING_BROKER_CHECKLIST",
                message="INCOMPLETE_SUBMISSION disposition requires an actionable broker checklist.",
            )
        )

    if errors:
        return VerifierResult(
            passed=False,
            disposition=effective_disposition,
            triggered_rules=rules,
            verifier_flags=flags,
            errors=errors,
        )

    # 3. Retry Authority Floor: downgrade AUTO_QUOTE if retries occurred
    if effective_disposition == "AUTO_QUOTE" and (
        ingestion_attempts > 1 or extraction_attempts > 1
    ):
        effective_disposition = "STANDARD_QUEUE"
        flags.append("RETRY_AUTHORITY_FLOOR_DOWNGRADE")
        floor_trace = RuleTrace(
            rule_id="RULE-VER-FLOOR-001",
            priority=4,
            disposition="STANDARD_QUEUE",
            matched=True,
            description=(
                "Stage 4 Retry Authority Floor downgraded AUTO_QUOTE to STANDARD_QUEUE "
                f"(ingestion_attempts={ingestion_attempts}, extraction_attempts={extraction_attempts})."
            ),
            actual_values={
                "ingestion_attempts": ingestion_attempts,
                "extraction_attempts": extraction_attempts,
            },
        )
        rules.append(floor_trace.model_dump(mode="json"))

    # 4. Attach Underwriting Manual citations for SENIOR_REFERRAL and DECLINE (and AUTO_QUOTE)
    citations: list[str] = []
    degraded_rag = False
    if effective_disposition in {"SENIOR_REFERRAL", "DECLINE", "AUTO_QUOTE"}:
        store = knowledge_store or get_knowledge_store()
        rule_ids = [str(r.get("rule_id")) for r in rules if r.get("rule_id")]
        citations, degraded_rag = store.fetch_manual_citations(rule_ids)
        if effective_disposition in {"SENIOR_REFERRAL", "DECLINE"} and not citations:
            flags.append("NO_MANUAL_CITATION_MATCHED")

    return VerifierResult(
        passed=True,
        disposition=effective_disposition,
        triggered_rules=rules,
        guideline_citations=citations,
        verifier_flags=flags,
        errors=[],
        degraded_rag_mode=degraded_rag,
    )
