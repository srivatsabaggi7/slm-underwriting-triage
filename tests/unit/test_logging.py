"""Unit tests for PII-redacting structured JSON logger."""

from __future__ import annotations

import json
import logging

from src.core.logging import JsonPiiFormatter, redact_pii, redact_value, set_submission_context


def test_redact_pii_patterns() -> None:
    """Emails, phone numbers, SSNs, FEINs, and API keys are scrubbed."""
    raw = (
        "Contact john.doe@brokerage.com at (555) 234-5678, SSN 123-45-6789, "
        "FEIN 12-3456789, key AIzaSyDummyKey1234567890123456789"
    )
    cleaned = redact_pii(raw)
    assert "john.doe@brokerage.com" not in cleaned
    assert "555" not in cleaned
    assert "123-45-6789" not in cleaned
    assert "12-3456789" not in cleaned
    assert "AIzaSy" not in cleaned


def test_redact_value_sensitive_keys() -> None:
    """Sensitive dictionary keys are masked even when values do not match regexes."""
    payload = {
        "applicant_name": "Acme Corp",
        "api_key": "super-secret-value",
        "broker_email": "ops@broker.io",
        "nested": {"phone_number": "12345", "tiv": 1000000},
    }
    redacted = redact_value(payload)
    assert redacted["applicant_name"] == "Acme Corp"
    assert redacted["api_key"] == "[REDACTED]"
    assert redacted["broker_email"] == "[REDACTED]"
    assert redacted["nested"]["phone_number"] == "[REDACTED]"
    assert redacted["nested"]["tiv"] == 1000000


def test_json_pii_formatter_binds_submission_id() -> None:
    """Structured JSON log output includes submission_id and scrubs message PII."""
    set_submission_context("sub-12345")
    try:
        formatter = JsonPiiFormatter()
        record = logging.LogRecord(
            name="test.logger",
            level=logging.INFO,
            pathname=__file__,
            lineno=1,
            msg="Processed broker email alice@example.com",
            args=(),
            exc_info=None,
        )
        parsed = json.loads(formatter.format(record))
        assert parsed["submission_id"] == "sub-12345"
        assert "alice@example.com" not in parsed["message"]
        assert "[REDACTED_EMAIL]" in parsed["message"]
    finally:
        set_submission_context(None)
