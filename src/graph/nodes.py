"""LangGraph node implementations with bounded 3-retry loops and telemetry."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, Callable, Optional

from src.core.config import Settings, get_settings
from src.core.logging import get_logger, set_submission_context
from src.core.telemetry import track_stage_timing
from src.extraction.slm_client import SLMExtractionClient
from src.extraction.validator import validate_extraction
from src.graph.state import UnderwritingGraphState
from src.ingestion.parser import ParseMode, parse_submission_bundle
from src.ingestion.validator import validate_ingestion
from src.rag.qdrant_store import HybridKnowledgeStore, get_knowledge_store
from src.schemas.audit import StageError
from src.schemas.submission import compute_payload_sha256
from src.triage.rules_engine import evaluate_triage
from src.verifier.release_gate import verify_and_gate

logger = get_logger(__name__)

EventCallback = Callable[[str, str, dict[str, Any]], None]


@dataclass
class GraphDependencies:
    """Injected runtime dependencies for deterministic testing and production wiring."""

    settings: Settings | None = None
    knowledge_store: HybridKnowledgeStore | None = None
    slm_client: SLMExtractionClient | None = None
    event_callback: Optional[EventCallback] = None
    submission_date: Optional[date] = None


def _emit(
    deps: GraphDependencies,
    submission_id: str,
    event_type: str,
    payload: dict[str, Any],
) -> None:
    if deps.event_callback is not None:
        deps.event_callback(submission_id, event_type, payload)


def make_nodes(deps: GraphDependencies) -> dict[str, Callable[[UnderwritingGraphState], dict[str, Any]]]:
    """Build node callables bound to the supplied GraphDependencies."""
    cfg = deps.settings or get_settings()
    store = deps.knowledge_store or get_knowledge_store()
    slm = deps.slm_client or SLMExtractionClient(settings=cfg)

    def stage1_ingest_and_validate(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        attempt = state.get("ingestion_attempts", 0) + 1
        mode: ParseMode = "standard" if attempt == 1 else "fallback_layout"

        with track_stage_timing("stage1_ingest", attempt=attempt) as tel:
            bundle = parse_submission_bundle(
                state.get("raw_email_text", ""),
                state.get("attachment_paths", []),
                mode=mode,
            )
            ok, errors = validate_ingestion(
                bundle,
                attachment_paths=state.get("attachment_paths", []),
                attempt=attempt,
                min_char_density=cfg.min_page_char_density,
            )
            tel.status = "ok" if ok else "retry_or_fail"
            tel.metadata = {
                "mode": mode,
                "detected_forms": bundle.detected_forms,
                "page_count": len(bundle.char_density_per_page),
            }

        event_name = "STAGE_1_INGESTED" if ok else "STAGE_1_VALIDATION_FAILED"
        _emit(
            deps,
            sub_id,
            event_name,
            {
                "attempt": attempt,
                "valid": ok,
                "detected_forms": bundle.detected_forms,
                "errors": [e.model_dump(mode="json") for e in errors],
            },
        )

        return {
            "bundle_sha256": bundle.bundle_sha256,
            "ingestion_attempts": attempt,
            "parsed_markdown": bundle.parsed_markdown,
            "detected_forms": bundle.detected_forms,
            "char_density_per_page": bundle.char_density_per_page,
            "ingestion_valid": ok,
            "error_logs": [e.model_dump(mode="json") for e in errors],
            "telemetry": [tel.to_dict()],
        }

    def stage2_extract_and_validate(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        attempt = state.get("extraction_attempts", 0) + 1
        parsed_md = state.get("parsed_markdown", "")

        rag_ctx, degraded_rag = store.search_extraction_context(parsed_md[:1500])
        prev_errors = [
            StageError(**err)
            for err in state.get("error_logs", [])
            if err.get("stage") == "stage2_extract"
        ]

        with track_stage_timing("stage2_extract", attempt=attempt) as tel:
            try:
                slm_res = slm.extract_submission(
                    parsed_md,
                    rag_context=rag_ctx,
                    previous_errors=prev_errors or None,
                )
                tel.model_used = slm_res.model_used
                tel.input_tokens = slm_res.input_tokens
                tel.output_tokens = slm_res.output_tokens
                tel.total_tokens = slm_res.total_tokens

                ok, model_obj, payload_sha, errors = validate_extraction(
                    slm_res.payload,
                    parsed_md,
                    attempt=attempt,
                    tiv_tolerance_usd=cfg.tiv_tolerance_usd,
                    reference_year=cfg.reference_year,
                )
                extracted_dict = model_obj.model_dump(mode="json") if model_obj else None
            except Exception as exc:
                ok = False
                extracted_dict = None
                payload_sha = None
                errors = [
                    StageError(
                        stage="stage2_extract",
                        attempt=attempt,
                        error_code="SLM_INVOCATION_ERROR",
                        message=str(exc),
                    )
                ]
            tel.status = "ok" if ok else "retry_or_fail"
            tel.metadata = {"degraded_rag_mode": degraded_rag}

        event_name = "STAGE_2_EXTRACTED" if ok else "STAGE_2_VALIDATION_FAILED"
        _emit(
            deps,
            sub_id,
            event_name,
            {
                "attempt": attempt,
                "valid": ok,
                "model_used": tel.model_used,
                "degraded_rag_mode": degraded_rag,
                "errors": [e.model_dump(mode="json") for e in errors],
            },
        )

        return {
            "extraction_attempts": attempt,
            "rag_context": rag_ctx,
            "degraded_rag_mode": degraded_rag,
            "extracted_cope": extracted_dict,
            "extracted_payload_sha256": payload_sha,
            "extraction_valid": ok,
            "error_logs": [e.model_dump(mode="json") for e in errors],
            "telemetry": [tel.to_dict()],
        }

    def stage3_triage_rules(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        extracted_cope = state.get("extracted_cope") or {}

        with track_stage_timing("stage3_triage", attempt=1, model_used="deterministic_python") as tel:
            snapshot_sha = compute_payload_sha256(extracted_cope) if extracted_cope else None
            triage_res = evaluate_triage(
                extracted_cope,
                ingestion_attempts=max(1, state.get("ingestion_attempts", 1)),
                extraction_attempts=max(1, state.get("extraction_attempts", 1)),
                submission_date=deps.submission_date,
                reference_year=cfg.reference_year,
            )
            tel.metadata = {"disposition": triage_res.disposition}

        rules_json = [r.model_dump(mode="json") for r in triage_res.triggered_rules]
        _emit(
            deps,
            sub_id,
            "STAGE_3_TRIAGED",
            {
                "disposition": triage_res.disposition,
                "triggered_rules": rules_json,
                "broker_checklist": triage_res.broker_checklist,
            },
        )

        return {
            "triage_snapshot_sha256": snapshot_sha,
            "disposition": triage_res.disposition,
            "triggered_rules": rules_json,
            "broker_checklist": triage_res.broker_checklist,
            "telemetry": [tel.to_dict()],
        }

    def stage4_verifier_gate(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        attempt = state.get("verifier_attempts", 0) + 1

        with track_stage_timing("stage4_verifier", attempt=attempt, model_used="deterministic_gate") as tel:
            ver_res = verify_and_gate(
                extracted_cope=state.get("extracted_cope"),
                extracted_payload_sha256=state.get("extracted_payload_sha256"),
                triage_snapshot_sha256=state.get("triage_snapshot_sha256"),
                disposition=state.get("disposition"),
                triggered_rules=state.get("triggered_rules", []),
                broker_checklist=state.get("broker_checklist", []),
                ingestion_attempts=max(1, state.get("ingestion_attempts", 1)),
                extraction_attempts=max(1, state.get("extraction_attempts", 1)),
                verifier_attempt=attempt,
                knowledge_store=store,
            )
            tel.status = "ok" if ver_res.passed else "retry_or_fail"
            tel.metadata = {
                "final_disposition": ver_res.disposition,
                "verifier_flags": ver_res.verifier_flags,
            }

        return {
            "verifier_attempts": attempt,
            "verifier_passed": ver_res.passed,
            "disposition": ver_res.disposition,
            "triggered_rules": ver_res.triggered_rules,
            "guideline_citations": ver_res.guideline_citations,
            "verifier_flags": ver_res.verifier_flags,
            "degraded_rag_mode": bool(state.get("degraded_rag_mode") or ver_res.degraded_rag_mode),
            "error_logs": [e.model_dump(mode="json") for e in ver_res.errors],
            "telemetry": [tel.to_dict()],
        }

    def hitl_alert_node(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        logger.warning(
            "Submission routed to HITL exception queue after exhausting retries",
            extra={
                "ingestion_attempts": state.get("ingestion_attempts"),
                "extraction_attempts": state.get("extraction_attempts"),
                "verifier_attempts": state.get("verifier_attempts"),
            },
        )
        _emit(
            deps,
            sub_id,
            "HITL_EXCEPTION",
            {
                "final_status": "HITL_EXCEPTION",
                "error_logs": state.get("error_logs", []),
            },
        )
        return {"final_status": "HITL_EXCEPTION"}

    def persist_and_release(state: UnderwritingGraphState) -> dict[str, Any]:
        sub_id = state["submission_id"]
        set_submission_context(sub_id)
        _emit(
            deps,
            sub_id,
            "STAGE_4_RELEASED",
            {
                "final_status": "RELEASED",
                "disposition": state.get("disposition"),
                "verifier_flags": state.get("verifier_flags", []),
                "guideline_citations": state.get("guideline_citations", []),
            },
        )
        return {"final_status": "RELEASED"}

    return {
        "stage1_ingest_and_validate": stage1_ingest_and_validate,
        "stage2_extract_and_validate": stage2_extract_and_validate,
        "stage3_triage_rules": stage3_triage_rules,
        "stage4_verifier_gate": stage4_verifier_gate,
        "hitl_alert_node": hitl_alert_node,
        "persist_and_release": persist_and_release,
    }
