"""Tenant context middleware — sets app.current_tenant_id on each request."""
from __future__ import annotations

import uuid
from collections.abc import Callable

from fastapi import Request, Response
from jose import JWTError, jwt
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.config import settings

# Routes that do NOT require a tenant context
PUBLIC_PATHS = {
    "/health",
    "/ready",
    "/metrics",
    "/api/v1/auth/login",
    "/api/v1/auth/register",
    "/api/v1/auth/refresh",
    "/api/v1/tenants",          # POST (create tenant — onboarding)
    "/docs",
    "/redoc",
    "/openapi.json",
}


def _is_public(path: str) -> bool:
    """Return True if request path does not require tenant context."""
    if path in PUBLIC_PATHS:
        return True
    # Allow /docs/* and /redoc/* sub-paths
    if path.startswith(("/docs/", "/redoc/")):
        return True
    return False


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Extracts tenant_id from the JWT access token and stores it on
    request.state.tenant_id for use by service layer.

    Does NOT set the PostgreSQL session variable here — that is done
    at the DB session level in database.py / dependencies.py.
    """

    def __init__(self, app: ASGIApp) -> None:
        super().__init__(app)

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        if _is_public(request.url.path):
            return await call_next(request)

        # Extract bearer token
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            # Let route-level auth dependency handle the 401
            return await call_next(request)

        token = auth_header.removeprefix("Bearer ")
        try:
            payload = jwt.decode(
                token,
                settings.SECRET_KEY,
                algorithms=[settings.ALGORITHM],
            )
            tenant_id_str: str | None = payload.get("tid")
            if tenant_id_str:
                request.state.tenant_id = uuid.UUID(tenant_id_str)
            else:
                request.state.tenant_id = None
        except (JWTError, ValueError):
            request.state.tenant_id = None

        return await call_next(request)
