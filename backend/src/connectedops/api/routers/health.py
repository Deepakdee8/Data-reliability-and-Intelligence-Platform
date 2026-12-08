"""Health and platform metadata endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request

from connectedops.core.auth import AuthContext, get_auth_context
from connectedops.core.settings import Settings, get_settings

router = APIRouter(prefix="/api/v1", tags=["Health"])


@router.get("/health")
def health(
    request: Request,
    settings: Settings = Depends(get_settings),  # noqa: B008
    auth: AuthContext = Depends(get_auth_context),  # noqa: B008
) -> dict[str, str]:
    """Return service status, active GCP config summary, and caller AuthContext."""
    return {
        "status": "ok",
        "gcp_project_id": settings.gcp_project_id,
        "gcp_region": settings.gcp_region,
        "auth_mode": auth.auth_mode,
        "caller_user": auth.user_id,
        "caller_role": auth.role.value,
        "event_bus_mode": settings.event_bus_mode,
        "correlation_id": getattr(request.state, "correlation_id", "corr-unbound"),
    }
