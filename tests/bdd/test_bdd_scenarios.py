"""20 end-to-end BDD scenarios across synthetic multi-page PDFs + optional live LLM check."""

from __future__ import annotations

import os
import time
from datetime import date
from unittest.mock import MagicMock

import pytest
from langgraph.checkpoint.memory import MemorySaver

from scripts.generate_synthetic_submissions import SCENARIOS, generate_all
from src.core.config import Settings
from src.extraction.slm_client import SLMExtractionClient, SLMExtractionResult
from src.graph.nodes import GraphDependencies
from src.graph.state import make_initial_state
from src.graph.workflow import build_underwriting_graph
from src.rag.qdrant_store import HybridKnowledgeStore

EVAL_DATE = date(2026, 12, 13)


@pytest.fixture(scope="module")
def synthetic_manifest(tmp_path_factory: pytest.TempPathFactory) -> list[dict]:
    import json

    out_dir = tmp_path_factory.mktemp("synthetic_bdd")
    manifest_path = generate_all(out_dir)
    return json.loads(manifest_path.read_text(encoding="utf-8"))


def _offline_store() -> HybridKnowledgeStore:
    bad_client = MagicMock()
    bad_client.collection_exists.side_effect = ConnectionError("offline")
    return HybridKnowledgeStore(client=bad_client)


@pytest.mark.parametrize("idx", list(range(len(SCENARIOS))))
def test_bdd_20_end_to_end_synthetic_submissions(
    synthetic_manifest: list[dict], idx: int
) -> None:
    """BDD-01..20: Real PDF/XLSX ingestion -> RAG -> constrained extraction -> rules -> verifier."""
    item = synthetic_manifest[idx]
    slm_mock = MagicMock()
    slm_mock.extract_submission.return_value = SLMExtractionResult(
        payload=item["ground_truth"],
        model_used="gemma-4-31b-it",
        total_tokens=200,
    )

    deps = GraphDependencies(
        settings=Settings(LANGSMITH_TRACING=False),
        knowledge_store=_offline_store(),
        slm_client=slm_mock,
        submission_date=EVAL_DATE,
    )
    graph = build_underwriting_graph(dependencies=deps, checkpointer=MemorySaver())
    init = make_initial_state(
        submission_id=item["scenario_id"],
        raw_email_text=item["email_text"],
        attachment_paths=item["attachment_paths"],
    )
    out = graph.invoke(init, {"configurable": {"thread_id": item["scenario_id"]}})

    assert out["ingestion_valid"] is True, out["error_logs"]
    assert out["extraction_valid"] is True, out["error_logs"]
    assert out["verifier_passed"] is True, out["error_logs"]
    assert out["final_status"] == "RELEASED"
    assert out["disposition"] == item["expected_disposition"]
    assert out["triage_snapshot_sha256"] == out["extracted_payload_sha256"]

    if item["expected_disposition"] in {"SENIOR_REFERRAL", "DECLINE"}:
        assert len(out["guideline_citations"]) >= 1
    if item["expected_disposition"] == "INCOMPLETE_SUBMISSION":
        assert len(out["broker_checklist"]) >= 1


@pytest.mark.live_llm
def test_live_google_ai_studio_single_scenario(synthetic_manifest: list[dict]) -> None:
    """Live Google AI Studio smoke test guarded by @pytest.mark.live_llm and 2.5s delay."""
    api_key = os.getenv("GEMINI_API_KEY")
    if not api_key:
        pytest.skip("GEMINI_API_KEY not set in environment.")

    item = synthetic_manifest[0]
    settings = Settings(GEMINI_API_KEY=api_key, LANGSMITH_TRACING=False)
    time.sleep(settings.live_llm_rate_limit_delay_sec)

    deps = GraphDependencies(
        settings=settings,
        knowledge_store=_offline_store(),
        slm_client=SLMExtractionClient(settings=settings),
        submission_date=EVAL_DATE,
    )
    graph = build_underwriting_graph(dependencies=deps, checkpointer=MemorySaver())
    init = make_initial_state(
        submission_id=f"live-{item['scenario_id']}",
        raw_email_text=item["email_text"],
        attachment_paths=item["attachment_paths"],
    )
    out = graph.invoke(init, {"configurable": {"thread_id": f"live-{item['scenario_id']}"}})
    assert out["final_status"] in {"RELEASED", "HITL_EXCEPTION"}
