"""LangSmith configuration and per-stage token/latency telemetry helpers."""

from __future__ import annotations

import os
import time
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Any, Iterator

from src.core.config import Settings, get_settings


def configure_langsmith(settings: Settings | None = None) -> bool:
    """Export LangSmith environment variables when tracing is enabled and API key is set."""
    cfg = settings or get_settings()
    if not cfg.langsmith_tracing or not cfg.langsmith_api_key:
        os.environ["LANGSMITH_TRACING"] = "false"
        return False

    os.environ["LANGSMITH_TRACING"] = "true"
    os.environ["LANGSMITH_ENDPOINT"] = cfg.langsmith_endpoint
    os.environ["LANGSMITH_PROJECT"] = cfg.langsmith_project
    os.environ["LANGSMITH_API_KEY"] = cfg.langsmith_api_key
    return True


@dataclass
class StageTelemetry:
    """Structured telemetry event emitted by each pipeline stage."""

    stage: str
    attempt: int
    latency_ms: float
    model_used: str | None = None
    input_tokens: int = 0
    output_tokens: int = 0
    total_tokens: int = 0
    status: str = "ok"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        """Serialize telemetry event for LangGraph state and PostgreSQL JSONB."""
        return {
            "stage": self.stage,
            "attempt": self.attempt,
            "latency_ms": round(self.latency_ms, 2),
            "model_used": self.model_used,
            "input_tokens": self.input_tokens,
            "output_tokens": self.output_tokens,
            "total_tokens": self.total_tokens,
            "status": self.status,
            "metadata": self.metadata,
        }


@contextmanager
def track_stage_timing(
    stage: str, attempt: int = 1, model_used: str | None = None
) -> Iterator[StageTelemetry]:
    """Context manager measuring elapsed wall-clock latency for a pipeline stage."""
    event = StageTelemetry(stage=stage, attempt=attempt, latency_ms=0.0, model_used=model_used)
    start = time.perf_counter()
    try:
        yield event
    except Exception:
        event.status = "error"
        raise
    finally:
        event.latency_ms = (time.perf_counter() - start) * 1000.0
