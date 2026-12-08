"""Deterministic secret and PII redactor for logs and LLM prompt payloads."""

from __future__ import annotations

import re
from typing import Any

_SECRET_PATTERNS: tuple[tuple[re.Pattern[str], str], ...] = (
    (re.compile(r"Bearer\s+[A-Za-z0-9\-._~+/]+=*", re.IGNORECASE), "Bearer [REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z\-_]{30,45}"), "[REDACTED_GCP_API_KEY]"),
    (
        re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----[\s\S]+?-----END [A-Z ]*PRIVATE KEY-----"),
        "[REDACTED_PRIVATE_KEY]",
    ),
    (
        re.compile(r"(password|secret|token|api_key|access_key)\s*[=:]\s*\S+", re.IGNORECASE),
        r"\1=[REDACTED]",
    ),
)

_SENSITIVE_FIELD_NAMES = frozenset(
    {
        "password",
        "secret",
        "token",
        "api_key",
        "private_key",
        "authorization",
        "customer_zip_code_prefix",
        "customer_unique_id",
    }
)


class SecretRedactor:
    """Stateless utility scrubbing sensitive fields and credential patterns."""

    @staticmethod
    def redact_text(value: str) -> str:
        """Scrub secret patterns from arbitrary text."""
        scrubbed = value
        for pattern, replacement in _SECRET_PATTERNS:
            scrubbed = pattern.sub(replacement, scrubbed)
        return scrubbed

    @classmethod
    def redact_mapping(cls, payload: Any) -> Any:
        """Recursively scrub sensitive keys and text inside dicts/lists."""
        if isinstance(payload, dict):
            return {
                k: ("[REDACTED]" if k.lower() in _SENSITIVE_FIELD_NAMES else cls.redact_mapping(v))
                for k, v in payload.items()
            }
        if isinstance(payload, list):
            return [cls.redact_mapping(item) for item in payload]
        if isinstance(payload, str):
            return cls.redact_text(payload)
        return payload
