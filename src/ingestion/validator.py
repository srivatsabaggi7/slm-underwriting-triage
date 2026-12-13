"""Deterministic Stage 1 ingestion validator."""

from __future__ import annotations

from src.ingestion.parser import ParsedBundle
from src.schemas.audit import StageError

DEFAULT_MIN_CHAR_DENSITY = 150.0


def validate_ingestion(
    bundle: ParsedBundle,
    *,
    attachment_paths: list[str],
    attempt: int = 1,
    min_char_density: float = DEFAULT_MIN_CHAR_DENSITY,
) -> tuple[bool, list[StageError]]:
    """Validate parsed submission bundle completeness, readability, and form detection."""
    errors: list[StageError] = []

    for ferr in bundle.file_errors:
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code=ferr.error_code,
                message=ferr.message,
                field_path=ferr.path,
            )
        )

    if not attachment_paths and not bundle.parsed_markdown.strip():
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code="EMPTY_SUBMISSION",
                message="Submission contains neither email text nor attachments.",
            )
        )

    if attachment_paths and bundle.parsed_file_count == 0 and not bundle.file_errors:
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code="NO_PARSED_ATTACHMENTS",
                message="No attachments were successfully parsed.",
            )
        )

    low_density_pages = [
        idx + 1
        for idx, density in enumerate(bundle.char_density_per_page)
        if density < min_char_density
    ]
    if low_density_pages:
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code="LOW_CHAR_DENSITY_SCANNED_PDF",
                message=(
                    f"PDF page(s) {low_density_pages} have character density below "
                    f"{min_char_density} chars/page (likely scanned or blank image PDF)."
                ),
                field_path="char_density_per_page",
            )
        )

    if not bundle.parsed_markdown.strip():
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code="EMPTY_EXTRACTED_TEXT",
                message="Parsed markdown output is empty.",
            )
        )

    if bundle.parsed_markdown.strip() and not bundle.detected_forms:
        errors.append(
            StageError(
                stage="stage1_ingest",
                attempt=attempt,
                error_code="NO_UNDERWRITING_FORMS_DETECTED",
                message=(
                    "No recognized Commercial Property forms (ACORD 140, SOV, or Loss Run) "
                    "were detected in the submission bundle."
                ),
                field_path="detected_forms",
            )
        )

    return len(errors) == 0, errors
