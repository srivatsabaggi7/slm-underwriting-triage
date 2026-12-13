"""TDD-API-001..004, TDD-DB-001..002, TDD-SEC-001..002: FastAPI, SSE, DB, and Security tests."""

from __future__ import annotations

import asyncio
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import httpx
import pymupdf
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from src.api.main import create_app
from src.api.routes_submissions import sanitize_filename
from src.core.config import Settings
from src.db.models import Base, SubmissionRecord
from src.db.session import get_async_session
from src.extraction.slm_client import SLMExtractionResult
from src.graph.nodes import GraphDependencies
from src.rag.qdrant_store import HybridKnowledgeStore


class InMemoryStore:
    """Lightweight async-compatible store backing integration tests without live Postgres."""

    def __init__(self) -> None:
        self.rows: dict[str, SubmissionRecord] = {}


class FakeAsyncSession:
    """Minimal AsyncSession adapter over InMemoryStore for deterministic FastAPI tests."""

    def __init__(self, store: InMemoryStore) -> None:
        self.store = store

    def add(self, obj: SubmissionRecord) -> None:
        if not obj.created_at:
            obj.created_at = datetime.now(timezone.utc)
        if not obj.updated_at:
            obj.updated_at = datetime.now(timezone.utc)
        self.store.rows[obj.id] = obj

    async def commit(self) -> None:
        return None

    async def refresh(self, _obj: Any) -> None:
        return None

    async def execute(self, stmt: Any) -> Any:
        sql_str = str(stmt)
        params = stmt.compile().params
        rows = list(self.store.rows.values())

        if "WHERE submissions.id =" in sql_str:
            target_id = next(iter(params.values()))
            matched = [r for r in rows if r.id == target_id]
            return _FakeResult(matched)

        if "WHERE submissions.bundle_sha256 =" in sql_str:
            target_sha = next(iter(params.values()))
            matched = sorted(
                [r for r in rows if r.bundle_sha256 == target_sha],
                key=lambda r: r.created_at,
                reverse=True,
            )
            return _FakeResult(matched[:1])

        matched = sorted(rows, key=lambda r: r.created_at, reverse=True)
        for key, val in params.items():
            if "disposition" in key:
                matched = [r for r in matched if r.disposition == val]
            elif "final_status" in key:
                matched = [r for r in matched if r.final_status == val]
        return _FakeResult(matched)

    async def __aenter__(self) -> "FakeAsyncSession":
        return self

    async def __aexit__(self, *_args: Any) -> None:
        return None


class _FakeResult:
    def __init__(self, rows: list[SubmissionRecord]) -> None:
        self._rows = rows

    def scalar_one_or_none(self) -> SubmissionRecord | None:
        return self._rows[0] if self._rows else None

    def scalars(self) -> "_FakeScalars":
        return _FakeScalars(self._rows)


class _FakeScalars:
    def __init__(self, rows: list[SubmissionRecord]) -> None:
        self._rows = rows

    def all(self) -> list[SubmissionRecord]:
        return list(self._rows)


def _offline_store() -> HybridKnowledgeStore:
    bad_client = MagicMock()
    bad_client.collection_exists.side_effect = ConnectionError("offline")
    return HybridKnowledgeStore(client=bad_client)


def _create_pdf_bytes(text: str) -> bytes:
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), text)
    data = doc.tobytes()
    doc.close()
    return data


def _build_test_app(
    tmp_path: Path,
    slm_mock: MagicMock,
) -> tuple[Any, InMemoryStore]:
    mem_store = InMemoryStore()
    settings = Settings(
        LANGSMITH_TRACING=False,
        upload_dir=str(tmp_path / "uploads"),
    )

    def session_factory() -> FakeAsyncSession:
        return FakeAsyncSession(mem_store)

    app = create_app(
        settings=settings,
        session_factory=session_factory,
        init_db_on_startup=False,
    )

    async def override_get_session() -> Any:
        yield FakeAsyncSession(mem_store)

    app.dependency_overrides[get_async_session] = override_get_session
    app.state.graph_deps_override = GraphDependencies(
        settings=settings,
        knowledge_store=_offline_store(),
        slm_client=slm_mock,
        submission_date=date(2026, 12, 13),
    )
    return app, mem_store


def test_tdd_db_001_002_sqlalchemy_orm_ddl_and_jsonb_roundtrip(tmp_path: Path) -> None:
    """TDD-DB-001/002: SQLAlchemy schema DDL creates submissions table and persists JSON columns."""
    db_file = tmp_path / "test_triage.db"
    engine = create_engine(f"sqlite:///{db_file}")
    Base.metadata.create_all(engine)

    with Session(engine) as session:
        rec = SubmissionRecord(
            id="sub-db-1",
            bundle_sha256="a" * 64,
            applicant_name="Acme Warehousing",
            broker_name="Marsh",
            raw_email_text="Please quote",
            attachment_paths=["acord140.pdf"],
            detected_forms=["ACORD_140"],
            extracted_cope={"total_insured_value": 4_000_000.0},
            disposition="AUTO_QUOTE",
            final_status="RELEASED",
            triggered_rules=[{"rule_id": "RULE-AUTO-001", "matched": True}],
            guideline_citations=["[UW-MAN-5.1]"],
            broker_checklist=[],
            verifier_flags=[],
            error_logs=[],
            telemetry=[{"stage": "stage1_ingest", "latency_ms": 12.5}],
        )
        session.add(rec)
        session.commit()

        loaded = session.get(SubmissionRecord, "sub-db-1")
        assert loaded is not None
        assert loaded.extracted_cope["total_insured_value"] == 4_000_000.0
        assert loaded.to_summary_dict()["disposition"] == "AUTO_QUOTE"


def test_tdd_sec_001_002_filename_sanitization_and_pii_error_scrubbing(
    tmp_path: Path,
) -> None:
    """TDD-SEC-001/002: Path traversal filenames are stripped; API responses redact PII."""
    assert sanitize_filename("../../etc/passwd.pdf") == "passwd.pdf"
    assert sanitize_filename("..\\..\\windows\\system32\\bad file.pdf") == "bad_file.pdf"

    app, _ = _build_test_app(tmp_path, MagicMock())

    @app.get("/test-crash")
    async def crash_route() -> None:
        raise RuntimeError("DB failure for broker john.smith@agency.com key AIzaSySecretKey1234567890123456")

    async def _run() -> None:
        transport = httpx.ASGITransport(app=app, raise_app_exceptions=False)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.get("/test-crash")
            assert resp.status_code == 500
            body = resp.text
            assert "john.smith@agency.com" not in body
            assert "AIzaSySecret" not in body

    asyncio.run(_run())


def test_tdd_api_001_002_upload_sse_stream_and_duplicate_detection(
    tmp_path: Path, valid_cope_payload: dict
) -> None:
    """TDD-API-001/002: Multipart upload runs pipeline, streams SSE events, and detects duplicates."""
    pdf_bytes = _create_pdf_bytes(
        "\n".join(
            [
                "ACORD 140 COMMERCIAL PROPERTY SECTION",
                "Applicant: Midwest Precision Logistics LLC",
                "Building: $2,500,000 | BPP: $1,000,000 | BI: $500,000 | TIV: $4,000,000",
                "Deductible: $10,000 | Loss Runs: 0 claims, $0 incurred",
            ]
        )
    )

    slm_mock = MagicMock()
    slm_mock.extract_submission.return_value = SLMExtractionResult(
        payload={**valid_cope_payload, "effective_date": "2027-01-15"},
        model_used="gemma-4-31b-it",
        total_tokens=210,
    )
    app, mem_store = _build_test_app(tmp_path, slm_mock)

    async def _run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            health = await client.get("/health")
            assert health.status_code == 200

            resp = await client.post(
                "/api/submissions",
                data={"raw_email_text": "Please quote attached ACORD 140."},
                files=[("files", ("../../acord140.pdf", pdf_bytes, "application/pdf"))],
            )
            assert resp.status_code == 202
            created = resp.json()
            assert created["is_duplicate"] is False
            sub_id = created["submission_id"]

            # Stream live SSE trace directly and verify DB is already committed on STAGE_4_RELEASED
            events: list[str] = []
            async with client.stream("GET", f"/api/submissions/{sub_id}/stream") as sse_resp:
                assert sse_resp.status_code == 200
                async for line in sse_resp.aiter_lines():
                    if line.startswith("event:"):
                        events.append(line.split(":", 1)[1].strip())
            assert "STAGE_1_INGESTED" in events
            assert "STAGE_2_EXTRACTED" in events
            assert "STAGE_3_TRIAGED" in events
            assert "STAGE_4_RELEASED" in events

            detail = await client.get(f"/api/submissions/{sub_id}")
            assert detail.status_code == 200
            data = detail.json()
            assert data["final_status"] == "RELEASED"
            assert data["disposition"] == "AUTO_QUOTE"
            assert data["ingestion_attempts"] == 1
            assert data["extraction_attempts"] == 1

            # Re-uploading identical bundle triggers duplicate detection
            dup = await client.post(
                "/api/submissions",
                data={"raw_email_text": "Please quote attached ACORD 140."},
                files=[("files", ("acord140.pdf", pdf_bytes, "application/pdf"))],
            )
            assert dup.status_code == 202
            assert dup.json()["is_duplicate"] is True
            assert dup.json()["submission_id"] == sub_id

            # Queue filter endpoint
            queue = await client.get("/api/submissions?disposition=AUTO_QUOTE")
            assert queue.status_code == 200
            assert queue.json()["count"] == 1

    asyncio.run(_run())


def test_tdd_api_003_004_hitl_exception_and_resolve_workflow(
    tmp_path: Path, valid_cope_payload: dict
) -> None:
    """TDD-API-003/004: 3x extraction failure creates HITL_EXCEPTION; POST /resolve releases it."""
    pdf_bytes = _create_pdf_bytes(
        "\n".join(
            [
                "ACORD 140 COMMERCIAL PROPERTY SECTION",
                "Applicant: Midwest Precision Logistics LLC",
                "Building: $2,500,000 | BPP: $1,000,000 | BI: $500,000 | TIV: $4,000,000",
                "Deductible: $10,000 | Loss Runs: 0 claims",
            ]
        )
    )

    slm_mock = MagicMock()
    slm_mock.extract_submission.return_value = SLMExtractionResult(
        payload={**valid_cope_payload, "effective_date": "2027-01-15", "total_insured_value": 9_000_000.0},
        model_used="gemma-4-31b-it",
        total_tokens=90,
    )
    app, mem_store = _build_test_app(tmp_path, slm_mock)

    async def _run() -> None:
        transport = httpx.ASGITransport(app=app)
        async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
            resp = await client.post(
                "/api/submissions",
                data={"raw_email_text": "Attached"},
                files=[("files", ("acord140.pdf", pdf_bytes, "application/pdf"))],
            )
            sub_id = resp.json()["submission_id"]

            for _ in range(50):
                if mem_store.rows[sub_id].final_status != "PENDING":
                    break
                await asyncio.sleep(0.05)

            paused = (await client.get(f"/api/submissions/{sub_id}")).json()
            assert paused["final_status"] == "HITL_EXCEPTION"
            assert paused["extraction_attempts"] == 3

            # Invalid HITL correction (bad TIV math) returns 422
            bad_resolve = await client.post(
                f"/api/submissions/{sub_id}/resolve",
                json={
                    "corrected_cope": {**valid_cope_payload, "effective_date": "2027-01-15", "total_insured_value": 7_000_000.0},
                    "reviewer_notes": "Attempt invalid TIV",
                },
            )
            assert bad_resolve.status_code == 422

            # Valid HITL correction resumes at Stage 3 and releases
            ok_resolve = await client.post(
                f"/api/submissions/{sub_id}/resolve",
                json={
                    "corrected_cope": {**valid_cope_payload, "effective_date": "2027-01-15"},
                    "reviewer_notes": "Verified TIV from SOV page 1.",
                },
            )
            assert ok_resolve.status_code == 200
            resolved = ok_resolve.json()
            assert resolved["final_status"] == "RELEASED"
            assert resolved["disposition"] == "STANDARD_QUEUE"
            assert resolved["extraction_attempts"] == 3
            assert resolved["hitl_resolution_notes"] == "Verified TIV from SOV page 1."

    asyncio.run(_run())
