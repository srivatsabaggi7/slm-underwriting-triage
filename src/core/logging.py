"""PII-redacting structured JSON logger for underwriting auditability."""

from __future__ import annotations

import json
import logging
import re
from contextvars import ContextVar
from datetime import datetime, timezone
from typing import Any

_SUBMISSION_ID_CTX: ContextVar[str | None] = ContextVar("submission_id", default=None)

# Patterns for PII and credential redaction
_EMAIL_RE = re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b")
_PHONE_RE = re.compile(
    r"(?<!\d)(?:\+?1[-.\s]?)?\(?\d{3}\)?[-.\s]\d{3}[-.\s]\d{4}(?!\d)"
)
_SSN_RE = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
_FEIN_RE = re.compile(r"\b\d{2}-\d{7}\b")
_API_KEY_RE = re.compile(r"\b(?:AIza[0-9A-Za-z\-_]{20,}|lsv2_[A-Za-z0-9_]{10,})\b")
_BEARER_RE = re.compile(r"(Bearer\s+)[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE)

_SENSITIVE_KEYS = frozenset(
    {
        "ssn",
        "social_security_number",
        "fein",
        "ein",
        "tax_id",
        "api_key",
        "gemini_api_key",
        "langsmith_api_key",
        "password",
        "secret",
        "token",
        "phone",
        "phone_number",
        "email",
        "contact_email",
        "broker_email",
        "bank_account",
        "routing_number",
    }
)


def set_submission_context(submission_id: str | None) -> None:
    """Bind a submission_id to the current async execution context."""
    _SUBMISSION_ID_CTX.set(submission_id)


def redact_pii(text: str) -> str:
    """Scrub PII and API credentials from unstructured strings."""
    if not text:
        return text
    scrubbed = _API_KEY_RE.sub("[REDACTED_API_KEY]", text)
    scrubbed = _BEARER_RE.sub(r"\1[REDACTED_TOKEN]", scrubbed)
    scrubbed = _EMAIL_RE.sub("[REDACTED_EMAIL]", scrubbed)
    scrubbed = _SSN_RE.sub("[REDACTED_SSN]", scrubbed)
    scrubbed = _FEIN_RE.sub("[REDACTED_FEIN]", scrubbed)
    scrubbed = _PHONE_RE.sub("[REDACTED_PHONE]", scrubbed)
    return scrubbed


def redact_value(value: Any, key_hint: str | None = None) -> Any:
    """Recursively redact sensitive keys and PII patterns inside structured payloads."""
    if key_hint and key_hint.lower() in _SENSITIVE_KEYS:
        return "[REDACTED]"
    if isinstance(value, str):
        return redact_pii(value)
    if isinstance(value, dict):
        return {k: redact_value(v, key_hint=str(k)) for k, v in value.items()}
    if isinstance(value, list):
        return [redact_value(item) for item in value]
    if isinstance(value, tuple):
        return [redact_value(item) for item in value]
    return value


class JsonPiiFormatter(logging.Formatter):
    """Format log records as single-line JSON with automatic PII scrubbing."""

    _RESERVED = frozenset(
        {
            "args",
            "asctime",
            "created",
            "exc_info",
            "exc_text",
            "filename",
            "funcName",
            "levelname",
            "levelno",
            "lineno",
            "module",
            "msecs",
            "message",
            "msg",
            "name",
            "pathname",
            "process",
            "processName",
            "relativeCreated",
            "stack_info",
            "thread",
            "threadName",
            "taskName",
        }
    )

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": redact_pii(record.getMessage()),
        }
        ctx_sub_id = _SUBMISSION_ID_CTX.get()
        if ctx_sub_id:
            payload["submission_id"] = ctx_sub_id

        extras = {
            k: redact_value(v, key_hint=k)
            for k, v in record.__dict__.items()
            if k not in self._RESERVED and not k.startswith("_")
        }
        if extras:
            payload["context"] = extras

        if record.exc_info:
            payload["exception"] = redact_pii(self.formatException(record.exc_info))

        return json.dumps(payload, default=str)


def get_logger(name: str, level: int = logging.INFO) -> logging.Logger:
    """Return a configured PII-redacting structured JSON logger."""
    logger = logging.getLogger(name)
    if not logger.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonPiiFormatter())
        logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
