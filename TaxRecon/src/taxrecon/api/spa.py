"""Serve the built SPA from FastAPI with history-API fallback (ADR-0006).

Installed as the router's default handler, so API routes (including 404s under
/api/) behave exactly as before and only unmatched GET/HEAD requests reach here.
"""

from __future__ import annotations

import mimetypes
from pathlib import Path

from starlette.responses import FileResponse, Response
from starlette.types import ASGIApp, Receive, Scope, Send

_MEDIA_TYPES = {
    ".js": "text/javascript",
    ".css": "text/css",
    ".svg": "image/svg+xml",
    ".json": "application/json",
    ".webmanifest": "application/manifest+json",
    ".woff2": "font/woff2",
    ".woff": "font/woff",
    ".ico": "image/x-icon",
    ".txt": "text/plain; charset=utf-8",
    ".html": "text/html; charset=utf-8",
}
_IMMUTABLE = "public, max-age=31536000, immutable"


def _media_type(path: Path) -> str:
    suffix = path.suffix.lower()
    if suffix in _MEDIA_TYPES:
        return _MEDIA_TYPES[suffix]
    guessed, _ = mimetypes.guess_type(path.name)
    return guessed or "application/octet-stream"


class SPAFallback:
    """Static file if it exists under the build dir, else index.html for SPA routes."""

    def __init__(self, dist_dir: Path, not_found: ASGIApp) -> None:
        self._dist = dist_dir.resolve()
        self._not_found = not_found

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = str(scope.get("path", "")).lstrip("/")
        if (
            scope["type"] != "http"
            or scope.get("method") not in {"GET", "HEAD"}
            or path == "api"
            or path.startswith("api/")
        ):
            await self._not_found(scope, receive, send)
            return
        target = (self._dist / path).resolve()
        if target.is_file() and target.is_relative_to(self._dist):
            headers = {"Cache-Control": _IMMUTABLE} if path.startswith("assets/") else {}
            response: Response = FileResponse(
                target, media_type=_media_type(target), headers=headers
            )
            await response(scope, receive, send)
            return
        if path.startswith("assets/"):
            await self._not_found(scope, receive, send)
            return
        index: Response = FileResponse(
            self._dist / "index.html",
            media_type="text/html; charset=utf-8",
            headers={"Cache-Control": "no-cache"},
        )
        await index(scope, receive, send)
