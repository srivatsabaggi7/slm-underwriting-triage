"""Transactional repository for Commercial Property submission records."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional

from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from src.db.models import SubmissionRecord


class SubmissionRepository:
    """Async repository encapsulating submission CRUD and state snapshots."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def create_submission(
        self,
        *,
        submission_id: str,
        bundle_sha256: str,
        raw_email_text: str,
        attachment_paths: list[str],
    ) -> SubmissionRecord:
        record = SubmissionRecord(
            id=submission_id,
            bundle_sha256=bundle_sha256,
            raw_email_text=raw_email_text,
            attachment_paths=attachment_paths,
            final_status="PENDING",
        )
        self.session.add(record)
        await self.session.commit()
        await self.session.refresh(record)
        return record

    async def get_by_id(self, submission_id: str) -> Optional[SubmissionRecord]:
        res = await self.session.execute(
            select(SubmissionRecord).where(SubmissionRecord.id == submission_id)
        )
        return res.scalar_one_or_none()

    async def find_by_bundle_sha256(self, bundle_sha256: str) -> Optional[SubmissionRecord]:
        res = await self.session.execute(
            select(SubmissionRecord)
            .where(SubmissionRecord.bundle_sha256 == bundle_sha256)
            .order_by(desc(SubmissionRecord.created_at))
            .limit(1)
        )
        return res.scalar_one_or_none()

    async def list_submissions(
        self,
        *,
        disposition: Optional[str] = None,
        final_status: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> list[SubmissionRecord]:
        stmt = select(SubmissionRecord).order_by(desc(SubmissionRecord.created_at))
        if disposition:
            stmt = stmt.where(SubmissionRecord.disposition == disposition)
        if final_status:
            stmt = stmt.where(SubmissionRecord.final_status == final_status)
        stmt = stmt.limit(limit).offset(offset)
        res = await self.session.execute(stmt)
        return list(res.scalars().all())

    async def save_graph_state(
        self,
        submission_id: str,
        state: dict[str, Any],
        *,
        hitl_notes: Optional[str] = None,
    ) -> Optional[SubmissionRecord]:
        record = await self.get_by_id(submission_id)
        if record is None:
            return None

        extracted_cope = state.get("extracted_cope") or {}
        record.bundle_sha256 = state.get("bundle_sha256") or record.bundle_sha256
        record.applicant_name = extracted_cope.get("applicant_name") or record.applicant_name
        record.broker_name = extracted_cope.get("broker_name") or record.broker_name
        record.parsed_markdown = state.get("parsed_markdown") or record.parsed_markdown
        record.detected_forms = state.get("detected_forms") or []
        record.extracted_cope = state.get("extracted_cope")
        record.extracted_payload_sha256 = state.get("extracted_payload_sha256")
        record.triage_snapshot_sha256 = state.get("triage_snapshot_sha256")
        record.disposition = state.get("disposition")
        record.final_status = state.get("final_status", "PENDING")
        record.triggered_rules = state.get("triggered_rules") or []
        record.guideline_citations = state.get("guideline_citations") or []
        record.broker_checklist = state.get("broker_checklist") or []
        record.verifier_flags = state.get("verifier_flags") or []
        record.error_logs = state.get("error_logs") or []
        record.telemetry = state.get("telemetry") or []
        record.ingestion_attempts = int(state.get("ingestion_attempts", 0))
        record.extraction_attempts = int(state.get("extraction_attempts", 0))
        record.verifier_attempts = int(state.get("verifier_attempts", 0))
        record.degraded_rag_mode = bool(state.get("degraded_rag_mode", False))
        if hitl_notes is not None:
            record.hitl_resolution_notes = hitl_notes
        record.updated_at = datetime.now(timezone.utc)

        await self.session.commit()
        await self.session.refresh(record)
        return record
