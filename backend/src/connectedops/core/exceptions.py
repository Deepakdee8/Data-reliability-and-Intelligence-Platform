"""Typed domain and infrastructure exception hierarchy."""

from __future__ import annotations


class ConnectedOpsError(Exception):
    """Base application exception carrying machine-readable error code."""

    def __init__(self, message: str, *, code: str = "CONNECTEDOPS_ERROR", status_code: int = 500):
        super().__init__(message)
        self.message = message
        self.code = code
        self.status_code = status_code


class EntityNotFoundError(ConnectedOpsError):
    """Raised when a requested canonical entity or record does not exist."""

    def __init__(self, message: str):
        super().__init__(message, code="ENTITY_NOT_FOUND", status_code=404)


class ValidationError(ConnectedOpsError):
    """Raised when input parameters violate deterministic safety bounds."""

    def __init__(self, message: str):
        super().__init__(message, code="VALIDATION_ERROR", status_code=422)


class AuthorizationError(ConnectedOpsError):
    """Raised when caller lacks required RBAC permissions."""

    def __init__(self, message: str):
        super().__init__(message, code="FORBIDDEN", status_code=403)


class AdapterDegradedError(ConnectedOpsError):
    """Raised internally by adapters when an upstream GCP system of record fails."""

    def __init__(self, source: str, message: str):
        super().__init__(
            f"[{source}] {message}",
            code="ADAPTER_DEGRADED",
            status_code=503,
        )
        self.source = source
