"""FastAPI routes for submission intake, SSE live trace, queue, and HITL resolution."""

from __future__ import annotations

import asyncio
import json
import re
from pathlib import Path
from typing import Any, Callable, Optional
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from src.api.event_bus import SSEEventBus
from src.core.config import Settings, get_settings
from src.core.logging import get_logger, redact_pii
from src.db.repository import SubmissionRepository
from src.db.session import get_async_session
from src.graph.nodes import GraphDependencies
from src.graph.state import UnderwritingGraphState, make_initial_state
from src.graph.workflow import build_underwriting_graph
from src.ingestion.parser import compute_bundle_sha256
from src.rag.seed_data import naics_code_exists
from src.schemas.submission import CommercialPropertySubmission, compute_payload_sha256

logger = get_logger(__name__)
router = APIRouter(prefix="/api/submissions", tags=["submissions"])

_SAFE_FILENAME_RE = re.compile(r"[^A-Za-z0-9._-]")
_ALLOWED_EXTENSIONS = frozenset({".pdf", ".eml", ".xlsx", ".xlsm", ".txt", ".md", ".csv"})


class JsonSubmissionRequest(BaseModel):
    """JSON intake payload when files are already staged locally or email-only."""

    raw_email_text: str = ""
    attachment_paths: list[str] = Field(default_factory=list)
    force_reprocess: bool = False


class HITLResolveRequest(BaseModel):
    """Human-in-the-Loop corrected COPE payload and reviewer audit notes."""

    corrected_cope: dict[str, Any]
    reviewer_notes: str = Field(min_length=3, max_length=2000)


def sanitize_filename(filename: str) -> str:
    """Strip directory traversal segments and unsafe characters from uploaded filenames."""
    base = Path(filename or "upload.bin").name
    cleaned = _SAFE_FILENAME_RE.sub("_", base).lstrip(".")
    return cleaned or "upload.bin"


def _get_event_bus(request: Request) -> SSEEventBus:
    return request.app.state.event_bus


def _get_graph_factory(request: Request) -> Callable[..., Any]:
    return getattr(request.app.state, "graph_factory", build_underwriting_graph)


def _get_session_factory(request: Request) -> Any:
    return getattr(request.app.state, "session_factory", None)


async def _run_pipeline_background(
    *,
    submission_id: str,
    initial_state: UnderwritingGraphState | dict[str, Any],
    graph_factory: Callable[..., Any],
    event_bus: SSEEventBus,
    session_factory: Any,
    settings: Settings,
    graph_deps_override: GraphDependencies | None = None,
    hitl_notes: str | None = None,
) -> dict[str, Any]:
    """Execute the LangGraph pipeline off-thread, commit DB state, then emit terminal SSE."""
    deps = graph_deps_override or GraphDependencies(settings=settings)
    terminal_events: list[tuple[str, str, dict[str, Any]]] = []

    def _event_sink(sid: str, evt: str, data: dict[str, Any]) -> None:
        if evt in {"STAGE_4_RELEASED", "HITL_EXCEPTION"}:
            terminal_events.append((sid, evt, data))
        else:
            event_bus.publish(sid, evt, data)

    deps.event_callback = _event_sink

    graph = graph_factory(dependencies=deps)
    config = {"configurable": {"thread_id": submission_id}}

    try:
        final_state = await asyncio.to_thread(graph.invoke, initial_state, config)
    except Exception as exc:
        safe_err = redact_pii(str(exc))
        logger.error("Pipeline execution crashed", extra={"submission_id": submission_id, "error": safe_err})
        event_bus.publish(
            submission_id,
            "PIPELINE_ERROR",
            {"error": safe_err},
        )
        raise

    if session_factory is not None:
        async with session_factory() as session:
            repo = SubmissionRepository(session)
            await repo.save_graph_state(submission_id, final_state, hitl_notes=hitl_notes)

    for sid, evt, data in terminal_events:
        event_bus.publish(sid, evt, data)

    return final_state


@router.post("", status_code=status.HTTP_202_ACCEPTED)
async def create_submission(
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Ingest a broker submission via multipart upload or JSON and launch async triage."""
    content_type = request.headers.get("content-type", "")
    submission_id = str(uuid4())
    raw_email_text = ""
    attachment_paths: list[str] = []
    force_reprocess = False

    if "multipart/form-data" in content_type:
        form = await request.form()
        raw_email_text = str(form.get("raw_email_text") or "")
        force_reprocess = str(form.get("force_reprocess") or "false").lower() == "true"

        upload_root = Path(settings.upload_dir) / submission_id
        upload_root.mkdir(parents=True, exist_ok=True)

        uploaded_items = form.getlist("files")
        for item in uploaded_items:
            if isinstance(item, UploadFile) or hasattr(item, "read"):
                safe_name = sanitize_filename(getattr(item, "filename", "upload.pdf"))
                ext = Path(safe_name).suffix.lower()
                if ext not in _ALLOWED_EXTENSIONS:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail=f"Unsupported file extension '{ext}'.",
                    )
                dest = (upload_root / safe_name).resolve()
                if upload_root.resolve() not in dest.parents:
                    raise HTTPException(
                        status_code=status.HTTP_400_BAD_REQUEST,
                        detail="Invalid upload path.",
                    )
                content = await item.read()
                dest.write_bytes(content)
                attachment_paths.append(str(dest))
    else:
        try:
            body = await request.json()
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid JSON payload: {exc}",
            ) from exc
        req_model = JsonSubmissionRequest.model_validate(body)
        raw_email_text = req_model.raw_email_text
        attachment_paths = req_model.attachment_paths
        force_reprocess = req_model.force_reprocess

    bundle_sha = compute_bundle_sha256(raw_email_text, attachment_paths)
    repo = SubmissionRepository(session)
    if not force_reprocess:
        existing = await repo.find_by_bundle_sha256(bundle_sha)
        if existing is not None:
            return {
                "submission_id": existing.id,
                "bundle_sha256": existing.bundle_sha256,
                "final_status": existing.final_status,
                "disposition": existing.disposition,
                "is_duplicate": True,
            }

    await repo.create_submission(
        submission_id=submission_id,
        bundle_sha256=bundle_sha,
        raw_email_text=raw_email_text,
        attachment_paths=attachment_paths,
    )

    event_bus = _get_event_bus(request)
    event_bus.publish(
        submission_id,
        "SUBMISSION_RECEIVED",
        {"bundle_sha256": bundle_sha, "attachment_count": len(attachment_paths)},
    )

    initial_state = make_initial_state(
        submission_id=submission_id,
        raw_email_text=raw_email_text,
        attachment_paths=attachment_paths,
        bundle_sha256=bundle_sha,
    )

    graph_factory = _get_graph_factory(request)
    session_factory = _get_session_factory(request)
    deps_override = getattr(request.app.state, "graph_deps_override", None)

    task = asyncio.create_task(
        _run_pipeline_background(
            submission_id=submission_id,
            initial_state=initial_state,
            graph_factory=graph_factory,
            event_bus=event_bus,
            session_factory=session_factory,
            settings=settings,
            graph_deps_override=deps_override,
        )
    )
    if not hasattr(request.app.state, "background_tasks"):
        request.app.state.background_tasks = set()
    request.app.state.background_tasks.add(task)
    task.add_done_callback(request.app.state.background_tasks.discard)

    return {
        "submission_id": submission_id,
        "bundle_sha256": bundle_sha,
        "final_status": "PENDING",
        "disposition": None,
        "is_duplicate": False,
    }


@router.get("")
async def list_submissions(
    disposition: Optional[str] = None,
    final_status: Optional[str] = None,
    limit: int = 100,
    offset: int = 0,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """Return filterable underwriting triage queue."""
    repo = SubmissionRepository(session)
    records = await repo.list_submissions(
        disposition=disposition,
        final_status=final_status,
        limit=limit,
        offset=offset,
    )
    return {
        "items": [r.to_summary_dict() for r in records],
        "count": len(records),
    }


@router.get("/{submission_id}")
async def get_submission(
    submission_id: str,
    session: AsyncSession = Depends(get_async_session),
) -> dict[str, Any]:
    """Return full submission COPE payload, rule trace, citations, and telemetry."""
    repo = SubmissionRepository(session)
    record = await repo.get_by_id(submission_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission '{submission_id}' not found.",
        )
    return record.to_detail_dict()


@router.get("/{submission_id}/stream")
async def stream_submission_events(
    submission_id: str,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
) -> EventSourceResponse:
    """Server-Sent Events endpoint streaming real-time LangGraph stage transitions."""
    repo = SubmissionRepository(session)
    record = await repo.get_by_id(submission_id)
    event_bus = _get_event_bus(request)

    if record is None and not event_bus.get_history(submission_id):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission '{submission_id}' not found.",
        )

    # If submission already reached terminal state before SSE connected and history is empty
    if (
        record is not None
        and record.final_status in {"RELEASED", "HITL_EXCEPTION"}
        and not event_bus.get_history(submission_id)
    ):
        terminal_evt = (
            "STAGE_4_RELEASED" if record.final_status == "RELEASED" else "HITL_EXCEPTION"
        )
        event_bus.publish(submission_id, terminal_evt, record.to_summary_dict())

    async def event_generator() -> Any:
        async for evt in event_bus.subscribe(submission_id):
            if await request.is_disconnected():
                break
            yield {
                "event": evt["event"],
                "data": json.dumps(evt),
            }

    return EventSourceResponse(event_generator())


@router.post("/{submission_id}/resolve")
async def resolve_hitl_submission(
    submission_id: str,
    body: HITLResolveRequest,
    request: Request,
    session: AsyncSession = Depends(get_async_session),
    settings: Settings = Depends(get_settings),
) -> dict[str, Any]:
    """Resolve a paused HITL exception by supplying corrected COPE fields and resuming Stage 3."""
    repo = SubmissionRepository(session)
    record = await repo.get_by_id(submission_id)
    if record is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Submission '{submission_id}' not found.",
        )

    # Validate human-corrected COPE schema + TIV math deterministically
    try:
        validated = CommercialPropertySubmission.model_validate(body.corrected_cope)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=redact_pii(f"Corrected COPE failed schema validation: {exc}"),
        ) from exc

    if validated.square_footage <= 0 or validated.total_insured_value <= 0.0:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="square_footage and total_insured_value must be greater than 0.",
        )

    tiv_diff = abs(
        (validated.building_limit + validated.bpp_contents_limit + validated.business_income_limit)
        - validated.total_insured_value
    )
    if tiv_diff > settings.tiv_tolerance_usd:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=(
                f"TIV math mismatch: component sum differs from total_insured_value by {tiv_diff:.2f}."
            ),
        )

    if not naics_code_exists(validated.naics_code):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"NAICS code '{validated.naics_code}' does not exist in grounded catalog.",
        )

    cope_dict = validated.model_dump(mode="json")
    payload_sha = compute_payload_sha256(cope_dict)

    resume_state = make_initial_state(
        submission_id=submission_id,
        raw_email_text=record.raw_email_text,
        attachment_paths=record.attachment_paths or [],
        bundle_sha256=record.bundle_sha256,
        is_hitl_resume=True,
        extracted_cope=cope_dict,
        extracted_payload_sha256=payload_sha,
    )
    # Preserve prior retry counts so Stage 4 Retry Authority Floor accurately reflects history
    resume_state["ingestion_attempts"] = max(1, record.ingestion_attempts)
    resume_state["extraction_attempts"] = max(1, record.extraction_attempts)
    resume_state["parsed_markdown"] = record.parsed_markdown or ""
    resume_state["detected_forms"] = record.detected_forms or []

    event_bus = _get_event_bus(request)
    graph_factory = _get_graph_factory(request)
    session_factory = _get_session_factory(request)
    deps_override = getattr(request.app.state, "graph_deps_override", None)

    final_state = await _run_pipeline_background(
        submission_id=submission_id,
        initial_state=resume_state,
        graph_factory=graph_factory,
        event_bus=event_bus,
        session_factory=session_factory,
        settings=settings,
        graph_deps_override=deps_override,
        hitl_notes=body.reviewer_notes,
    )

    if session_factory is None:
        updated = await repo.save_graph_state(
            submission_id, final_state, hitl_notes=body.reviewer_notes
        )
        return updated.to_detail_dict() if updated else final_state

    refreshed = await repo.get_by_id(submission_id)
    return refreshed.to_detail_dict() if refreshed else final_state
