"""Pluggable Strategy-based authentication and RBAC enforcement."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from fastapi import Depends, Header

from connectedops.core.exceptions import AuthorizationError
from connectedops.core.settings import Settings, get_settings
from connectedops.domain.enums import Role


@dataclass(frozen=True)
class AuthContext:
    """Authenticated principal and RBAC role resolved per request."""

    user_id: str
    role: Role
    auth_mode: str


class AuthStrategy(Protocol):
    """Strategy interface allowing seamless switch from local headers to IAP JWT."""

    def authenticate(
        self,
        *,
        user_header: str | None,
        role_header: str | None,
        iap_jwt: str | None,
    ) -> AuthContext: ...


class LocalHeaderAuthStrategy:
    """Local development RBAC strategy controlled by Portal Role Switcher headers."""

    def authenticate(
        self,
        *,
        user_header: str | None,
        role_header: str | None,
        iap_jwt: str | None,
    ) -> AuthContext:
        user_id = (user_header or "local-engineer@connectedops.dev").strip()
        raw_role = (role_header or Role.DATAOPS_ENGINEER.value).strip()
        try:
            role = Role(raw_role)
        except ValueError as exc:
            raise AuthorizationError(f"Unsupported role '{raw_role}'.") from exc
        return AuthContext(user_id=user_id, role=role, auth_mode="local_header")


class IapJwtAuthStrategy:
    """Production Cloud Run IAP JWT verification placeholder (enabled in Phase 7)."""

    def authenticate(
        self,
        *,
        user_header: str | None,
        role_header: str | None,
        iap_jwt: str | None,
    ) -> AuthContext:
        if not iap_jwt:
            raise AuthorizationError("Missing X-Goog-IAP-JWT-Assertion header.")
        raise AuthorizationError("IAP JWT verification requires Phase 7 Cloud Run configuration.")


def resolve_auth_strategy(settings: Settings) -> AuthStrategy:
    """Factory selecting the active AuthStrategy from configuration."""
    if settings.auth_mode == "iap_jwt":
        return IapJwtAuthStrategy()
    return LocalHeaderAuthStrategy()


def get_auth_context(
    x_connectedops_user: str | None = Header(default=None),
    x_connectedops_role: str | None = Header(default=None),
    x_goog_iap_jwt_assertion: str | None = Header(default=None),
    settings: Settings = Depends(get_settings),  # noqa: B008
) -> AuthContext:
    """FastAPI dependency returning validated AuthContext."""
    strategy = resolve_auth_strategy(settings)
    return strategy.authenticate(
        user_header=x_connectedops_user,
        role_header=x_connectedops_role,
        iap_jwt=x_goog_iap_jwt_assertion,
    )


def require_roles(*allowed_roles: Role):
    """Dependency factory enforcing RBAC role authorization on protected endpoints."""

    def _checker(ctx: AuthContext = Depends(get_auth_context)) -> AuthContext:  # noqa: B008
        if ctx.role not in allowed_roles:
            allowed_str = ", ".join(r.value for r in allowed_roles)
            raise AuthorizationError(
                f"Role '{ctx.role.value}' is not permitted; required one of [{allowed_str}]."
            )
        return ctx

    return _checker
