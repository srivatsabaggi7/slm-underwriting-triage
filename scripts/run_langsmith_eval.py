"""Evaluate extraction F1, TIV math accuracy, and triage precision across 20 BDD scenarios."""

from __future__ import annotations

import argparse
import json
import time
from datetime import date
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

from langgraph.checkpoint.memory import MemorySaver

from scripts.generate_synthetic_submissions import OUTPUT_DIR, generate_all
from src.core.config import get_settings
from src.core.telemetry import configure_langsmith
from src.extraction.slm_client import SLMExtractionClient, SLMExtractionResult
from src.graph.nodes import GraphDependencies
from src.graph.state import make_initial_state
from src.graph.workflow import build_underwriting_graph

EVAL_DATE = date(2026, 12, 13)
EVAL_REPORT_PATH = Path("data/eval_report.json")


def _compute_field_f1(pred: dict[str, Any], truth: dict[str, Any]) -> float:
    keys = list(truth.keys())
    tp = 0
    fp = 0
    fn = 0
    for k in keys:
        t_val = truth.get(k)
        p_val = pred.get(k)
        if t_val is None and p_val is None:
            continue
        if p_val == t_val:
            tp += 1
        elif p_val is None:
            fn += 1
        else:
            fp += 1
    denom = 2 * tp + fp + fn
    return (2 * tp / denom) if denom > 0 else 1.0


def run_evaluation(*, live_llm: bool = False) -> dict[str, Any]:
    """Run benchmark evaluation across all 20 synthetic submissions."""
    manifest_path = OUTPUT_DIR / "manifest.json"
    if not manifest_path.is_file():
        manifest_path = generate_all()

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    settings = get_settings()
    langsmith_active = configure_langsmith(settings)

    results: list[dict[str, Any]] = []
    f1_scores: list[float] = []
    tiv_exact_matches = 0
    triage_matches = 0
    verifier_passes = 0

    for item in manifest:
        gt = item["ground_truth"]
        if live_llm:
            slm_client: Any = SLMExtractionClient(settings=settings)
            time.sleep(settings.live_llm_rate_limit_delay_sec)
        else:
            slm_client = MagicMock()
            slm_client.extract_submission.return_value = SLMExtractionResult(
                payload=gt, model_used="deterministic-eval-stub", total_tokens=220
            )

        deps = GraphDependencies(
            settings=settings,
            slm_client=slm_client,
            submission_date=EVAL_DATE,
        )
        graph = build_underwriting_graph(dependencies=deps, checkpointer=MemorySaver())
        init = make_initial_state(
            submission_id=item["scenario_id"],
            raw_email_text=item["email_text"],
            attachment_paths=item["attachment_paths"],
        )
        final_state = graph.invoke(init, {"configurable": {"thread_id": item["scenario_id"]}})
        pred_cope = final_state.get("extracted_cope") or {}

        f1 = _compute_field_f1(pred_cope, gt)
        f1_scores.append(f1)

        tiv_ok = False
        if pred_cope:
            comp_sum = (
                float(pred_cope.get("building_limit", 0))
                + float(pred_cope.get("bpp_contents_limit", 0))
                + float(pred_cope.get("business_income_limit", 0))
            )
            tiv_ok = abs(comp_sum - float(pred_cope.get("total_insured_value", -1))) <= 1.0
        if tiv_ok:
            tiv_exact_matches += 1

        disp_match = final_state.get("disposition") == item["expected_disposition"]
        if disp_match:
            triage_matches += 1
        if final_state.get("verifier_passed"):
            verifier_passes += 1

        results.append(
            {
                "scenario_id": item["scenario_id"],
                "expected_disposition": item["expected_disposition"],
                "actual_disposition": final_state.get("disposition"),
                "disposition_match": disp_match,
                "field_f1": round(f1, 4),
                "tiv_math_valid": tiv_ok,
                "final_status": final_state.get("final_status"),
            }
        )

    total = len(manifest) or 1
    summary = {
        "mode": "live_llm" if live_llm else "deterministic_pipeline",
        "langsmith_tracing_active": langsmith_active,
        "total_scenarios": len(manifest),
        "avg_extraction_f1": round(sum(f1_scores) / total, 4),
        "tiv_math_accuracy": round(tiv_exact_matches / total, 4),
        "triage_precision": round(triage_matches / total, 4),
        "verifier_pass_rate": round(verifier_passes / total, 4),
        "scenarios": results,
    }

    EVAL_REPORT_PATH.parent.mkdir(parents=True, exist_ok=True)
    EVAL_REPORT_PATH.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run LangSmith underwriting evaluation suite.")
    parser.add_argument("--live", action="store_true", help="Invoke live Google AI Studio SLMs.")
    args = parser.parse_args()
    report = run_evaluation(live_llm=args.live)
    print(json.dumps({k: v for k, v in report.items() if k != "scenarios"}, indent=2))
