"""Structured JSON logging with correlation_id context propagation and redaction."""

from __future__ import annotations

import contextvars
import json
import logging
from datetime import UTC, datetime

from connectedops.core.redactor import SecretRedactor

correlation_id_var: contextvars.ContextVar[str] = contextvars.ContextVar(
    "correlation_id", default="corr-unbound"
)


class JsonRedactingFormatter(logging.Formatter):
    """Formats log records as single-line JSON with secret/PII redaction."""

    def format(self, record: logging.LogRecord) -> str:
        payload = {
            "timestamp": datetime.now(UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "correlation_id": correlation_id_var.get(),
            "message": SecretRedactor.redact_text(record.getMessage()),
        }
        if record.exc_info:
            payload["exception"] = SecretRedactor.redact_text(self.formatException(record.exc_info))
        return json.dumps(payload)


def configure_logging(level: str = "INFO") -> None:
    """Configure root logger once with JSON redacting formatter."""
    root = logging.getLogger()
    root.setLevel(getattr(logging, level.upper(), logging.INFO))
    handler = logging.StreamHandler()
    handler.setFormatter(JsonRedactingFormatter())
    root.handlers = [handler]
