"""TDD-ING-001..008: Multi-format ingestion parser and validator tests."""

from __future__ import annotations

from email.message import EmailMessage
from pathlib import Path

import openpyxl
import pymupdf

from src.ingestion.parser import compute_bundle_sha256, parse_submission_bundle
from src.ingestion.validator import validate_ingestion


def _create_text_pdf(path: Path, pages: list[str]) -> Path:
    doc = pymupdf.open()
    for content in pages:
        page = doc.new_page()
        page.insert_text((50, 50), content, fontsize=11)
    doc.save(str(path))
    doc.close()
    return path


def test_tdd_ing_001_digital_acord_pdf_passes(tmp_path: Path) -> None:
    """TDD-ING-001: Digital ACORD 140 PDF with >= 150 chars/page passes ingestion."""
    text = (
        "ACORD 140 COMMERCIAL PROPERTY SECTION APPLICATION\n"
        "Applicant: Midwest Precision Logistics LLC\n"
        "Broker: Aon Commercial Risk | Effective Date: 2027-01-15\n"
        "Construction: ISO Class 5 Modified Fire Resistive, Year Built 2018, Roof Updated 2022\n"
        "Building Limit: $2,500,000 | BPP Contents: $1,000,000 | Business Income: $500,000 | TIV: $4,000,000\n"
    )
    pdf_path = _create_text_pdf(tmp_path / "acord_140.pdf", [text])
    bundle = parse_submission_bundle("Please quote attached ACORD 140.", [str(pdf_path)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(pdf_path)], attempt=1)
    assert ok is True
    assert errors == []
    assert "ACORD_140" in bundle.detected_forms
    assert bundle.char_density_per_page[0] >= 150.0
    assert len(bundle.bundle_sha256) == 64


def test_tdd_ing_002_scanned_low_density_pdf_rejected(tmp_path: Path) -> None:
    """TDD-ING-002: PDF page with < 150 chars fails Stage 1 with LOW_CHAR_DENSITY_SCANNED_PDF."""
    pdf_path = _create_text_pdf(tmp_path / "scanned.pdf", ["ACORD 140 scan page 1"])
    bundle = parse_submission_bundle("", [str(pdf_path)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(pdf_path)], attempt=1)
    assert ok is False
    assert any(e.error_code == "LOW_CHAR_DENSITY_SCANNED_PDF" for e in errors)


def test_tdd_ing_003_encrypted_pdf_rejected(tmp_path: Path) -> None:
    """TDD-ING-003: Password-protected PDF fails Stage 1 with ENCRYPTED_PDF."""
    pdf_path = tmp_path / "locked.pdf"
    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((50, 50), "ACORD 140 " + "x" * 200)
    doc.save(
        str(pdf_path),
        encryption=pymupdf.PDF_ENCRYPT_AES_256,
        user_pw="secret",
        owner_pw="owner",
    )
    doc.close()

    bundle = parse_submission_bundle("", [str(pdf_path)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(pdf_path)], attempt=1)
    assert ok is False
    assert any(e.error_code == "ENCRYPTED_PDF" for e in errors)


def test_tdd_ing_004_corrupt_pdf_rejected(tmp_path: Path) -> None:
    """TDD-ING-004: Corrupt PDF bytes fail Stage 1 with CORRUPT_PDF."""
    bad_pdf = tmp_path / "corrupt.pdf"
    bad_pdf.write_bytes(b"%PDF-1.4\nnot-a-valid-pdf-stream")
    bundle = parse_submission_bundle("", [str(bad_pdf)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(bad_pdf)], attempt=1)
    assert ok is False
    assert any(e.error_code == "CORRUPT_PDF" for e in errors)


def test_tdd_ing_005_empty_file_rejected(tmp_path: Path) -> None:
    """TDD-ING-005: 0-byte attachment triggers EMPTY_FILE validation error."""
    empty_file = tmp_path / "empty.pdf"
    empty_file.write_bytes(b"")
    bundle = parse_submission_bundle("", [str(empty_file)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(empty_file)], attempt=1)
    assert ok is False
    assert any(e.error_code == "EMPTY_FILE" for e in errors)


def test_tdd_ing_006_eml_and_xlsx_sov_parsed(tmp_path: Path) -> None:
    """TDD-ING-006: .eml email and .xlsx Statement of Values parse into Markdown tables."""
    eml_path = tmp_path / "submission.eml"
    msg = EmailMessage()
    msg["Subject"] = "New Commercial Property Submission - Harbor Cold Storage"
    msg["From"] = "broker@marsh.example"
    msg.set_content("Attached is our Statement of Values and ACORD 140 for quoting.")
    eml_path.write_bytes(msg.as_bytes())

    xlsx_path = tmp_path / "sov.xlsx"
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "SOV"
    ws.append(["Location", "Building Limit", "BPP Limit", "BI Limit", "Total Insured Value"])
    ws.append(["Loc 1 - Columbus OH", 2500000, 1000000, 500000, 4000000])
    wb.save(str(xlsx_path))
    wb.close()

    bundle = parse_submission_bundle("", [str(eml_path), str(xlsx_path)])
    ok, errors = validate_ingestion(
        bundle, attachment_paths=[str(eml_path), str(xlsx_path)], attempt=1
    )
    assert ok is True
    assert errors == []
    assert "SOV" in bundle.detected_forms
    assert "| Location | Building Limit |" in bundle.parsed_markdown


def test_tdd_ing_007_missing_and_unsupported_attachment(tmp_path: Path) -> None:
    """TDD-ING-007: Missing path and unsupported extension return structured StageErrors."""
    exe_path = tmp_path / "payload.exe"
    exe_path.write_bytes(b"MZ")
    missing = tmp_path / "missing.pdf"
    bundle = parse_submission_bundle("", [str(exe_path), str(missing)])
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(exe_path), str(missing)])
    assert ok is False
    codes = {e.error_code for e in errors}
    assert "UNSUPPORTED_FORMAT" in codes
    assert "MISSING_ATTACHMENT" in codes


def test_tdd_ing_008_fallback_layout_mode_and_bundle_hash(tmp_path: Path, monkeypatch) -> None:
    """TDD-ING-008: fallback_layout mode works deterministically and bundle_sha256 is stable."""
    text = (
        "STATEMENT OF VALUES AND LOSS RUNS\n"
        "Applicant: Apex Industrial Park | Valuation Date: 2026-11-01 | 5-Year Loss Run\n"
        "Total Insured Value: $3,200,000 | Building: $2,000,000 | BPP: $800,000 | BI: $400,000\n"
    )
    monkeypatch.setattr(
        "src.ingestion.parser._parse_pdf_with_docling",
        lambda _path: text,
    )
    pdf_path = _create_text_pdf(tmp_path / "sov_loss.pdf", [text])
    bundle = parse_submission_bundle("Email note", [str(pdf_path)], mode="fallback_layout")
    ok, errors = validate_ingestion(bundle, attachment_paths=[str(pdf_path)], attempt=2)
    assert ok is True
    assert errors == []
    assert bundle.mode_used == "fallback_layout"
    assert "SOV" in bundle.detected_forms
    assert "LOSS_RUN" in bundle.detected_forms
    assert bundle.bundle_sha256 == compute_bundle_sha256("Email note", [str(pdf_path)])
