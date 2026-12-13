"""TDD-VER-001..004: Stage 4 Verifier Gate & LangGraph bounded retry/HITL workflow tests."""

from __future__ import annotations

from datetime import date
from pathlib import Path
from unittest.mock import MagicMock

import pymupdf
from langgraph.checkpoint.memory import MemorySaver

from src.core.config import Settings
from src.extraction.slm_client import SLMExtractionResult
from src.graph.nodes import GraphDependencies
from src.graph.state import make_initial_state
from src.graph.workflow import build_underwriting_graph
from src.rag.qdrant_store import HybridKnowledgeStore
from src.schemas.submission import compute_payload_sha256
from src.verifier.release_gate import verify_and_gate


def _make_valid_pdf(path: Path, text: str) -> Path:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), text)
    doc.save(str(path))
    doc.close()
    return path


def _offline_store() -> HybridKnowledgeStore:
    bad_client = MagicMock()
    bad_client.collection_exists.side_effect = ConnectionError("offline")
    return HybridKnowledgeStore(client=bad_client)


def test_tdd_ver_001_sha256_mismatch_blocks_release(valid_cope_payload: dict) -> None:
    """TDD-VER-001: Hash drift between Stage 2 and Stage 3 fails Stage 4 verifier gate."""
    sha = compute_payload_sha256(valid_cope_payload)
    res = verify_and_gate(
        extracted_cope=valid_cope_payload,
        extracted_payload_sha256=sha,
        triage_snapshot_sha256="0" * 64,
        disposition="AUTO_QUOTE",
        triggered_rules=[{"rule_id": "RULE-AUTO-001"}],
        broker_checklist=[],
        ingestion_attempts=1,
        extraction_attempts=1,
        knowledge_store=_offline_store(),
    )
    assert res.passed is False
    assert any(e.error_code == "SHA256_MISMATCH" for e in res.errors)


def test_tdd_ver_002_retry_authority_floor_downgrades_auto_quote(
    valid_cope_payload: dict,
) -> None:
    """TDD-VER-002: Stage 4 downgrades AUTO_QUOTE to STANDARD_QUEUE if any retry > 1."""
    sha = compute_payload_sha256(valid_cope_payload)
    res = verify_and_gate(
        extracted_cope=valid_cope_payload,
        extracted_payload_sha256=sha,
        triage_snapshot_sha256=sha,
        disposition="AUTO_QUOTE",
        triggered_rules=[{"rule_id": "RULE-AUTO-001"}],
        broker_checklist=[],
        ingestion_attempts=1,
        extraction_attempts=2,
        knowledge_store=_offline_store(),
    )
    assert res.passed is True
    assert res.disposition == "STANDARD_QUEUE"
    assert "RETRY_AUTHORITY_FLOOR_DOWNGRADE" in res.verifier_flags


def test_tdd_ver_003_attaches_manual_citations_for_referral_and_decline(
    valid_cope_payload: dict,
) -> None:
    """TDD-VER-003: SENIOR_REFERRAL and DECLINE receive underwriting manual citations."""
    sha = compute_payload_sha256(valid_cope_payload)
    ref_res = verify_and_gate(
        extracted_cope=valid_cope_payload,
        extracted_payload_sha256=sha,
        triage_snapshot_sha256=sha,
        disposition="SENIOR_REFERRAL",
        triggered_rules=[{"rule_id": "RULE-REF-003"}],
        broker_checklist=[],
        ingestion_attempts=1,
        extraction_attempts=1,
        knowledge_store=_offline_store(),
    )
    assert ref_res.passed is True
    assert any("UW-MAN-4.3" in c for c in ref_res.guideline_citations)

    dec_res = verify_and_gate(
        extracted_cope=valid_cope_payload,
        extracted_payload_sha256=sha,
        triage_snapshot_sha256=sha,
        disposition="DECLINE",
        triggered_rules=[{"rule_id": "RULE-DEC-002"}],
        broker_checklist=[],
        ingestion_attempts=1,
        extraction_attempts=1,
        knowledge_store=_offline_store(),
    )
    assert dec_res.passed is True
    assert any("UW-MAN-3.2" in c for c in dec_res.guideline_citations)


def test_tdd_ver_004_incomplete_without_checklist_fails_audit_completeness(
    valid_cope_payload: dict,
) -> None:
    """TDD-VER-004: INCOMPLETE_SUBMISSION with empty broker checklist fails Stage 4."""
    sha = compute_payload_sha256(valid_cope_payload)
    res = verify_and_gate(
        extracted_cope=valid_cope_payload,
        extracted_payload_sha256=sha,
        triage_snapshot_sha256=sha,
        disposition="INCOMPLETE_SUBMISSION",
        triggered_rules=[{"rule_id": "RULE-INC-001"}],
        broker_checklist=[],
        ingestion_attempts=1,
        extraction_attempts=1,
        knowledge_store=_offline_store(),
    )
    assert res.passed is False
    assert any(e.error_code == "MISSING_BROKER_CHECKLIST" for e in res.errors)


def test_langgraph_self_correction_retry_downgrades_auto_quote(
    tmp_path: Path, valid_cope_payload: dict
) -> None:
    """LangGraph Stage 2 fails attempt 1 (TIV mismatch), self-corrects attempt 2 -> STANDARD_QUEUE."""
    pdf_text = "\n".join(
        [
            "ACORD 140 COMMERCIAL PROPERTY APPLICATION",
            "Applicant: Midwest Precision Logistics LLC | Broker: Aon Commercial Risk",
            "Building Limit: $2,500,000 | BPP: $1,000,000 | Business Income: $500,000",
            "Total Insured Value: $4,000,000 | Deductible: $10,000 | 0 claims $0 incurred",
        ]
    )
    pdf_path = _make_valid_pdf(tmp_path / "acord140.pdf", pdf_text)

    bad_payload = {**valid_cope_payload, "effective_date": "2027-01-15", "total_insured_value": 4_999_999.0}
    good_payload = {**valid_cope_payload, "effective_date": "2027-01-15"}

    mock_slm = MagicMock()
    mock_slm.extract_submission.side_effect = [
        SLMExtractionResult(payload=bad_payload, model_used="gemma-4-31b-it", total_tokens=150),
        SLMExtractionResult(payload=good_payload, model_used="gemma-4-31b-it", total_tokens=160),
    ]

    events: list[str] = []
    deps = GraphDependencies(
        settings=Settings(LANGSMITH_TRACING=False),
        knowledge_store=_offline_store(),
        slm_client=mock_slm,
        event_callback=lambda _sid, evt, _d: events.append(evt),
        submission_date=date(2026, 12, 13),
    )
    graph = build_underwriting_graph(dependencies=deps, checkpointer=MemorySaver())
    init = make_initial_state(
        submission_id="sub-retry-1",
        raw_email_text="Please quote",
        attachment_paths=[str(pdf_path)],
    )
    out = graph.invoke(init, {"configurable": {"thread_id": "sub-retry-1"}})

    assert out["extraction_attempts"] == 2
    assert out["final_status"] == "RELEASED"
    assert out["disposition"] == "STANDARD_QUEUE"
    assert "STAGE_2_VALIDATION_FAILED" in events
    assert "STAGE_4_RELEASED" in events


def test_langgraph_3_failures_route_to_hitl_then_resume_from_stage3(
    tmp_path: Path, valid_cope_payload: dict
) -> None:
    """Exhausting 3 Stage 2 retries triggers HITL_EXCEPTION; HITL resume enters Stage 3 directly."""
    pdf_text = "\n".join(
        [
            "ACORD 140 COMMERCIAL PROPERTY APPLICATION",
            "Applicant: Midwest Precision Logistics LLC",
            "Building: $2,500,000 | BPP: $1,000,000 | BI: $500,000 | TIV: $4,000,000",
            "Deductible: $10,000 | Loss Runs: 0 claims",
        ]
    )
    pdf_path = _make_valid_pdf(tmp_path / "acord.pdf", pdf_text)

    bad_payload = {**valid_cope_payload, "effective_date": "2027-01-15", "total_insured_value": 9_999_999.0}
    mock_slm = MagicMock()
    mock_slm.extract_submission.return_value = SLMExtractionResult(
        payload=bad_payload, model_used="gemma-4-31b-it", total_tokens=100
    )

    deps = GraphDependencies(
        settings=Settings(LANGSMITH_TRACING=False),
        knowledge_store=_offline_store(),
        slm_client=mock_slm,
        submission_date=date(2026, 12, 13),
    )
    checkpointer = MemorySaver()
    graph = build_underwriting_graph(dependencies=deps, checkpointer=checkpointer)

    init = make_initial_state(
        submission_id="sub-hitl-1",
        raw_email_text="",
        attachment_paths=[str(pdf_path)],
    )
    paused = graph.invoke(init, {"configurable": {"thread_id": "sub-hitl-1"}})
    assert paused["extraction_attempts"] == 3
    assert paused["final_status"] == "HITL_EXCEPTION"
    assert len(paused["error_logs"]) >= 3

    # Human underwriter corrects COPE and resumes from Stage 3
    corrected = {**valid_cope_payload, "effective_date": "2027-01-15"}
    resume_state = make_initial_state(
        submission_id="sub-hitl-1",
        is_hitl_resume=True,
        extracted_cope=corrected,
        extracted_payload_sha256=compute_payload_sha256(corrected),
    )
    resume_state["ingestion_attempts"] = paused["ingestion_attempts"]
    resume_state["extraction_attempts"] = paused["extraction_attempts"]

    resumed = graph.invoke(resume_state, {"configurable": {"thread_id": "sub-hitl-1"}})
    assert resumed["final_status"] == "RELEASED"
    assert resumed["disposition"] == "STANDARD_QUEUE"
    assert resumed["extraction_attempts"] == 3
