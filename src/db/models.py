"""SQLAlchemy 2.x ORM models with PostgreSQL JSONB variants."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Optional
from uuid import uuid4

from sqlalchemy import JSON, Boolean, DateTime, Integer, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column

JsonType = JSON().with_variant(JSONB(), "postgresql")


class Base(DeclarativeBase):
    """Declarative base for underwriting triage persistence."""


class SubmissionRecord(Base):
    """Persistent Commercial Property submission, COPE extraction, and audit bundle."""

    __tablename__ = "submissions"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid4())
    )
    bundle_sha256: Mapped[str] = mapped_column(String(64), index=True)
    applicant_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    broker_name: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    raw_email_text: Mapped[str] = mapped_column(Text, default="")
    attachment_paths: Mapped[list[str]] = mapped_column(JsonType, default=list)

    parsed_markdown: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    detected_forms: Mapped[list[str]] = mapped_column(JsonType, default=list)
    extracted_cope: Mapped[Optional[dict[str, Any]]] = mapped_column(JsonType, nullable=True)
    extracted_payload_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    triage_snapshot_sha256: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)

    disposition: Mapped[Optional[str]] = mapped_column(String(32), index=True, nullable=True)
    final_status: Mapped[str] = mapped_column(String(32), index=True, default="PENDING")

    triggered_rules: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    guideline_citations: Mapped[list[str]] = mapped_column(JsonType, default=list)
    broker_checklist: Mapped[list[str]] = mapped_column(JsonType, default=list)
    verifier_flags: Mapped[list[str]] = mapped_column(JsonType, default=list)
    error_logs: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)
    telemetry: Mapped[list[dict[str, Any]]] = mapped_column(JsonType, default=list)

    ingestion_attempts: Mapped[int] = mapped_column(Integer, default=0)
    extraction_attempts: Mapped[int] = mapped_column(Integer, default=0)
    verifier_attempts: Mapped[int] = mapped_column(Integer, default=0)
    degraded_rag_mode: Mapped[bool] = mapped_column(Boolean, default=False)
    hitl_resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )

    def to_summary_dict(self) -> dict[str, Any]:
        """Serialize concise queue representation."""
        tiv = (self.extracted_cope or {}).get("total_insured_value")
        state = (self.extracted_cope or {}).get("state_code")
        return {
            "submission_id": self.id,
            "bundle_sha256": self.bundle_sha256,
            "applicant_name": self.applicant_name,
            "broker_name": self.broker_name,
            "total_insured_value": tiv,
            "state_code": state,
            "disposition": self.disposition,
            "final_status": self.final_status,
            "ingestion_attempts": self.ingestion_attempts,
            "extraction_attempts": self.extraction_attempts,
            "verifier_attempts": self.verifier_attempts,
            "verifier_flags": self.verifier_flags or [],
            "degraded_rag_mode": self.degraded_rag_mode,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

    def to_detail_dict(self) -> dict[str, Any]:
        """Serialize full underwriting & audit detail representation."""
        base = self.to_summary_dict()
        base.update(
            {
                "raw_email_text": self.raw_email_text,
                "attachment_paths": self.attachment_paths or [],
                "parsed_markdown": self.parsed_markdown,
                "detected_forms": self.detected_forms or [],
                "extracted_cope": self.extracted_cope,
                "extracted_payload_sha256": self.extracted_payload_sha256,
                "triage_snapshot_sha256": self.triage_snapshot_sha256,
                "triggered_rules": self.triggered_rules or [],
                "guideline_citations": self.guideline_citations or [],
                "broker_checklist": self.broker_checklist or [],
                "error_logs": self.error_logs or [],
                "telemetry": self.telemetry or [],
                "hitl_resolution_notes": self.hitl_resolution_notes,
            }
        )
        return base
