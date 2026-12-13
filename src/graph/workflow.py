"""LangGraph StateGraph compilation with bounded 3-attempt routing and checkpointing."""

from __future__ import annotations

from typing import Any, cast

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, START, StateGraph

from src.core.telemetry import configure_langsmith
from src.graph.nodes import GraphDependencies, make_nodes
from src.graph.state import UnderwritingGraphState

MAX_STAGE_ATTEMPTS = 3


def _route_entry(state: UnderwritingGraphState) -> str:
    if state.get("is_hitl_resume") and state.get("extracted_cope"):
        return "stage3_triage_rules"
    return "stage1_ingest_and_validate"


def _route_after_stage1(state: UnderwritingGraphState) -> str:
    if state.get("ingestion_valid"):
        return "stage2_extract_and_validate"
    if state.get("ingestion_attempts", 0) < MAX_STAGE_ATTEMPTS:
        return "stage1_ingest_and_validate"
    return "hitl_alert_node"


def _route_after_stage2(state: UnderwritingGraphState) -> str:
    if state.get("extraction_valid"):
        return "stage3_triage_rules"
    if state.get("extraction_attempts", 0) < MAX_STAGE_ATTEMPTS:
        return "stage2_extract_and_validate"
    return "hitl_alert_node"


def _route_after_stage4(state: UnderwritingGraphState) -> str:
    if state.get("verifier_passed"):
        return "persist_and_release"
    if state.get("verifier_attempts", 0) < MAX_STAGE_ATTEMPTS:
        return "stage4_verifier_gate"
    return "hitl_alert_node"


def build_underwriting_graph(
    *,
    dependencies: GraphDependencies | None = None,
    checkpointer: Any | None = None,
) -> Any:
    """Compile the 4-stage cyclic Commercial Property underwriting LangGraph."""
    deps = dependencies or GraphDependencies()
    configure_langsmith(deps.settings)
    nodes = make_nodes(deps)

    builder = StateGraph(UnderwritingGraphState)
    for name, fn in nodes.items():
        builder.add_node(name, cast(Any, fn))

    builder.add_conditional_edges(
        START,
        _route_entry,
        {
            "stage1_ingest_and_validate": "stage1_ingest_and_validate",
            "stage3_triage_rules": "stage3_triage_rules",
        },
    )
    builder.add_conditional_edges(
        "stage1_ingest_and_validate",
        _route_after_stage1,
        {
            "stage2_extract_and_validate": "stage2_extract_and_validate",
            "stage1_ingest_and_validate": "stage1_ingest_and_validate",
            "hitl_alert_node": "hitl_alert_node",
        },
    )
    builder.add_conditional_edges(
        "stage2_extract_and_validate",
        _route_after_stage2,
        {
            "stage3_triage_rules": "stage3_triage_rules",
            "stage2_extract_and_validate": "stage2_extract_and_validate",
            "hitl_alert_node": "hitl_alert_node",
        },
    )
    builder.add_edge("stage3_triage_rules", "stage4_verifier_gate")
    builder.add_conditional_edges(
        "stage4_verifier_gate",
        _route_after_stage4,
        {
            "persist_and_release": "persist_and_release",
            "stage4_verifier_gate": "stage4_verifier_gate",
            "hitl_alert_node": "hitl_alert_node",
        },
    )
    builder.add_edge("hitl_alert_node", END)
    builder.add_edge("persist_and_release", END)

    active_checkpointer = checkpointer if checkpointer is not None else MemorySaver()
    return builder.compile(checkpointer=active_checkpointer)
