"""API key authentication middleware.

When PVSE_API_KEY is configured, the X-API-Key header (or ?api_key= on GET)
must match it, and the request is marked ``request.state.authenticated``.
With no owner key configured the engine is in local mode: callers on this
computer (loopback) are treated as the owner without a key, so environment
API keys and local models work out of the box. Callers from other computers
are rejected until PVSE_API_KEY is set.
"""

import secrets

from typing import Any

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.status import HTTP_401_UNAUTHORIZED

from pvse.config import get_settings

LOCAL_HOSTS = frozenset({"127.0.0.1", "::1", "localhost", "testclient"})


def is_local_host(host: str | None) -> bool:
    """True for addresses on this computer (loopback and the test client)."""
    return bool(host) and host in LOCAL_HOSTS


def _unauthorized(path: str, detail: str) -> JSONResponse:
    return JSONResponse(
        status_code=HTTP_401_UNAUTHORIZED,
        content={
            "type": "https://pvse.dev/problems/authentication-required",
            "title": "Authentication Required",
            "status": 401,
            "detail": detail,
            "instance": path,
        },
    )


class APIKeyMiddleware(BaseHTTPMiddleware):
    """Middleware that validates API keys on protected endpoints."""

    EXEMPT_PATHS = {
        "/health", "/version", "/docs", "/redoc", "/openapi.json", "/metrics",
        "/api/v1/health", "/api/v1/version", "/api/v1/docs", "/api/v1/redoc",
    }

    async def dispatch(self, request: Request, call_next: Any) -> Any:
        path = request.url.path

        # Skip auth for exempt paths
        if any(path.startswith(p) for p in self.EXEMPT_PATHS):
            return await call_next(request)

        api_key = request.headers.get("X-API-Key")
        # Media elements (<video>, <img>) cannot send headers; allow ?api_key= on GET.
        if not api_key and request.method == "GET":
            api_key = request.query_params.get("api_key")

        owner_key = get_settings().api_key
        if owner_key:
            if not api_key:
                return _unauthorized(path, "Missing X-API-Key header")
            if not secrets.compare_digest(api_key.encode("utf-8"), owner_key.encode("utf-8")):
                return _unauthorized(path, "Invalid API key")
            authenticated = True
        elif is_local_host(request.client.host if request.client else None):
            authenticated = True
            api_key = api_key or "local"
        else:
            return _unauthorized(
                path,
                "This engine is in local mode; set PVSE_API_KEY on its computer to accept connections from elsewhere",
            )

        request.state.api_key = api_key
        request.state.authenticated = authenticated
        return await call_next(request)


__all__ = ["APIKeyMiddleware", "LOCAL_HOSTS", "is_local_host"]
