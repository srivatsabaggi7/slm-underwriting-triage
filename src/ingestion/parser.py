"""Multi-format broker submission parser for .eml, .pdf, .xlsx, and text files."""

from __future__ import annotations

import email
import hashlib
import re
from dataclasses import dataclass, field
from email import policy
from pathlib import Path
from typing import Literal

import openpyxl
import pymupdf

from src.core.logging import get_logger

logger = get_logger(__name__)

ParseMode = Literal["standard", "fallback_layout"]

_FORM_PATTERNS: dict[str, tuple[re.Pattern[str], ...]] = {
    "ACORD_140": (
        re.compile(r"\bACORD\s*140\b", re.IGNORECASE),
        re.compile(r"\bPROPERTY\s+SECTION\b", re.IGNORECASE),
        re.compile(r"\bCOMMERCIAL\s+PROPERTY\s+APPLICATION\b", re.IGNORECASE),
    ),
    "SOV": (
        re.compile(r"\bSTATEMENT\s+OF\s+VALUES\b", re.IGNORECASE),
        re.compile(r"\bSCHEDULE\s+OF\s+VALUES\b", re.IGNORECASE),
        re.compile(r"\bSOV\b"),
        re.compile(r"\bTOTAL\s+INSURED\s+VALUE\b", re.IGNORECASE),
    ),
    "LOSS_RUN": (
        re.compile(r"\bLOSS\s+RUNS?\b", re.IGNORECASE),
        re.compile(r"\bLOSS\s+HISTORY\b", re.IGNORECASE),
        re.compile(r"\bVALUATION\s+DATE\b", re.IGNORECASE),
        re.compile(r"\bINCURRED\s+LOSS(?:ES)?\b", re.IGNORECASE),
    ),
}


@dataclass
class FileParseError:
    """Error recorded when a single attachment fails to parse."""

    path: str
    error_code: str
    message: str


@dataclass
class ParsedBundle:
    """Normalized output from Stage 1 multi-format document parsing."""

    bundle_sha256: str
    parsed_markdown: str
    detected_forms: list[str] = field(default_factory=list)
    char_density_per_page: list[float] = field(default_factory=list)
    file_errors: list[FileParseError] = field(default_factory=list)
    parsed_file_count: int = 0
    mode_used: ParseMode = "standard"


def compute_bundle_sha256(raw_email_text: str, attachment_paths: list[str]) -> str:
    """Compute a deterministic SHA-256 fingerprint over raw email and attachment bytes."""
    hasher = hashlib.sha256()
    hasher.update(raw_email_text.encode("utf-8"))
    for path_str in sorted(attachment_paths):
        p = Path(path_str)
        hasher.update(p.name.encode("utf-8"))
        if p.is_file():
            hasher.update(p.read_bytes())
    return hasher.hexdigest()


def detect_forms(text: str, filenames: list[str] | None = None) -> list[str]:
    """Detect canonical underwriting form types present in extracted text or filenames."""
    corpus = text
    if filenames:
        corpus = corpus + "\n" + " ".join(filenames)
    detected: list[str] = []
    for form_name, patterns in _FORM_PATTERNS.items():
        if any(p.search(corpus) for p in patterns):
            detected.append(form_name)
    return detected


def _parse_eml_file(path: Path) -> str:
    raw_bytes = path.read_bytes()
    msg = email.message_from_bytes(raw_bytes, policy=policy.default)
    parts: list[str] = [f"### Email: {path.name}"]
    for hdr in ("Subject", "From", "Date"):
        if msg.get(hdr):
            parts.append(f"- **{hdr}**: {msg.get(hdr)}")

    body_chunks: list[str] = []
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get_content_disposition() or "")
            if "attachment" in disp:
                continue
            if ctype == "text/plain":
                body_chunks.append(part.get_content())
            elif ctype == "text/html" and not body_chunks:
                html = part.get_content()
                stripped = re.sub(r"<[^>]+>", " ", html)
                body_chunks.append(re.sub(r"\s+", " ", stripped).strip())
    else:
        content = msg.get_content()
        if isinstance(content, str):
            body_chunks.append(content)

    parts.append("\n".join(c.strip() for c in body_chunks if c and c.strip()))
    return "\n\n".join(parts)


def _parse_xlsx_file(path: Path) -> str:
    wb = openpyxl.load_workbook(filename=path, data_only=True, read_only=True)
    sections: list[str] = [f"### Spreadsheet: {path.name}"]
    try:
        for sheet_name in wb.sheetnames:
            ws = wb[sheet_name]
            rows: list[list[str]] = []
            for row in ws.iter_rows(values_only=True):
                cells = [str(c).strip() if c is not None else "" for c in row]
                if any(cells):
                    rows.append(cells)
            if not rows:
                continue
            sections.append(f"#### Sheet: {sheet_name}")
            max_cols = max(len(r) for r in rows)
            norm_rows = [r + [""] * (max_cols - len(r)) for r in rows]
            header = "| " + " | ".join(norm_rows[0]) + " |"
            sep = "| " + " | ".join("---" for _ in range(max_cols)) + " |"
            body = ["| " + " | ".join(r) + " |" for r in norm_rows[1:]]
            sections.append("\n".join([header, sep, *body]))
    finally:
        wb.close()
    return "\n\n".join(sections)


def _parse_pdf_with_docling(path: Path) -> str:
    """Fallback high-accuracy layout/table extraction using Docling."""
    from docling.document_converter import DocumentConverter  # lazy import

    converter = DocumentConverter()
    result = converter.convert(str(path))
    return result.document.export_to_markdown()


def _parse_pdf_file(
    path: Path, mode: ParseMode = "standard"
) -> tuple[str, list[float], FileParseError | None]:
    try:
        doc = pymupdf.open(str(path))
    except Exception as exc:
        return (
            "",
            [],
            FileParseError(
                path=str(path),
                error_code="CORRUPT_PDF",
                message=f"Failed to open PDF '{path.name}': {exc}",
            ),
        )

    try:
        if doc.is_encrypted or doc.needs_pass:
            return (
                "",
                [],
                FileParseError(
                    path=str(path),
                    error_code="ENCRYPTED_PDF",
                    message=f"PDF '{path.name}' is password-protected or encrypted.",
                ),
            )
        if doc.page_count == 0:
            return (
                "",
                [],
                FileParseError(
                    path=str(path),
                    error_code="EMPTY_PDF",
                    message=f"PDF '{path.name}' contains zero pages.",
                ),
            )

        densities: list[float] = []
        page_texts: list[str] = [f"### Document: {path.name}"]

        for idx in range(1, doc.page_count + 1):
            page = doc[idx - 1]
            if mode == "fallback_layout":
                blocks = page.get_text("blocks")
                sorted_blocks = sorted(blocks, key=lambda b: (round(b[1], 1), round(b[0], 1)))
                text = "\n".join(str(b[4]).strip() for b in sorted_blocks if len(b) > 4 and str(b[4]).strip())
            else:
                text = page.get_text("text").strip()
            densities.append(float(len(text)))
            page_texts.append(f"#### Page {idx}\n{text}")

        joined = "\n\n".join(page_texts)

        if mode == "fallback_layout" and sum(densities) >= 50:
            try:
                docling_md = _parse_pdf_with_docling(path)
                if docling_md and len(docling_md.strip()) > len(joined) * 0.5:
                    joined = f"### Document (Docling Layout): {path.name}\n\n{docling_md}"
            except Exception as exc:
                logger.warning(
                    "Docling fallback failed; retaining PyMuPDF layout text",
                    extra={"file": path.name, "error": str(exc)},
                )

        return joined, densities, None
    finally:
        doc.close()


def parse_submission_bundle(
    raw_email_text: str,
    attachment_paths: list[str],
    *,
    mode: ParseMode = "standard",
) -> ParsedBundle:
    """Parse raw broker email and attachments into unified Markdown with page densities."""
    bundle_sha = compute_bundle_sha256(raw_email_text, attachment_paths)
    sections: list[str] = []
    densities: list[float] = []
    file_errors: list[FileParseError] = []
    parsed_count = 0

    if raw_email_text.strip():
        sections.append(f"### Broker Email Body\n\n{raw_email_text.strip()}")

    for path_str in attachment_paths:
        path = Path(path_str)
        if not path.is_file():
            file_errors.append(
                FileParseError(
                    path=path_str,
                    error_code="MISSING_ATTACHMENT",
                    message=f"Attachment file does not exist: {path_str}",
                )
            )
            continue

        if path.stat().st_size == 0:
            file_errors.append(
                FileParseError(
                    path=path_str,
                    error_code="EMPTY_FILE",
                    message=f"Attachment '{path.name}' is 0 bytes.",
                )
            )
            continue

        ext = path.suffix.lower()
        try:
            if ext == ".pdf":
                md, page_densities, err = _parse_pdf_file(path, mode=mode)
                if err is not None:
                    file_errors.append(err)
                else:
                    sections.append(md)
                    densities.extend(page_densities)
                    parsed_count += 1
            elif ext == ".eml":
                sections.append(_parse_eml_file(path))
                parsed_count += 1
            elif ext in {".xlsx", ".xlsm"}:
                sections.append(_parse_xlsx_file(path))
                parsed_count += 1
            elif ext in {".txt", ".md", ".csv"}:
                text = path.read_text(encoding="utf-8", errors="replace").strip()
                sections.append(f"### Text File: {path.name}\n\n{text}")
                parsed_count += 1
            else:
                file_errors.append(
                    FileParseError(
                        path=path_str,
                        error_code="UNSUPPORTED_FORMAT",
                        message=f"Unsupported attachment extension '{ext}' for '{path.name}'.",
                    )
                )
        except Exception as exc:
            file_errors.append(
                FileParseError(
                    path=path_str,
                    error_code="PARSE_EXCEPTION",
                    message=f"Failed to parse '{path.name}': {exc}",
                )
            )

    full_markdown = "\n\n---\n\n".join(s for s in sections if s.strip())
    detected = detect_forms(full_markdown, [Path(p).name for p in attachment_paths])

    return ParsedBundle(
        bundle_sha256=bundle_sha,
        parsed_markdown=full_markdown,
        detected_forms=detected,
        char_density_per_page=densities,
        file_errors=file_errors,
        parsed_file_count=parsed_count,
        mode_used=mode,
    )
