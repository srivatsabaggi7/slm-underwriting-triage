"""Create submissions table with JSONB audit columns.

Revision ID: 0001_create_submissions
Revises:
Create Date: 2026-12-13
"""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_create_submissions"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    json_type = sa.JSON().with_variant(postgresql.JSONB(astext_type=sa.Text()), "postgresql")
    op.create_table(
        "submissions",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("bundle_sha256", sa.String(length=64), nullable=False),
        sa.Column("applicant_name", sa.String(length=256), nullable=True),
        sa.Column("broker_name", sa.String(length=256), nullable=True),
        sa.Column("raw_email_text", sa.Text(), nullable=False, server_default=""),
        sa.Column("attachment_paths", json_type, nullable=False),
        sa.Column("parsed_markdown", sa.Text(), nullable=True),
        sa.Column("detected_forms", json_type, nullable=False),
        sa.Column("extracted_cope", json_type, nullable=True),
        sa.Column("extracted_payload_sha256", sa.String(length=64), nullable=True),
        sa.Column("triage_snapshot_sha256", sa.String(length=64), nullable=True),
        sa.Column("disposition", sa.String(length=32), nullable=True),
        sa.Column("final_status", sa.String(length=32), nullable=False, server_default="PENDING"),
        sa.Column("triggered_rules", json_type, nullable=False),
        sa.Column("guideline_citations", json_type, nullable=False),
        sa.Column("broker_checklist", json_type, nullable=False),
        sa.Column("verifier_flags", json_type, nullable=False),
        sa.Column("error_logs", json_type, nullable=False),
        sa.Column("telemetry", json_type, nullable=False),
        sa.Column("ingestion_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("extraction_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("verifier_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("degraded_rag_mode", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("hitl_resolution_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_submissions_bundle_sha256", "submissions", ["bundle_sha256"])
    op.create_index("ix_submissions_disposition", "submissions", ["disposition"])
    op.create_index("ix_submissions_final_status", "submissions", ["final_status"])


def downgrade() -> None:
    op.drop_index("ix_submissions_final_status", table_name="submissions")
    op.drop_index("ix_submissions_disposition", table_name="submissions")
    op.drop_index("ix_submissions_bundle_sha256", table_name="submissions")
    op.drop_table("submissions")
