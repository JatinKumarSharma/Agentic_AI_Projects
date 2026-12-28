"""Health and readiness routes (P0-02; readiness and build revision added for deploy)."""

from __future__ import annotations

import logging

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from taxrecon import __version__, build_revision
from taxrecon.api.deps import get_engine
from taxrecon.config import get_settings

router = APIRouter()
logger = logging.getLogger(__name__)


@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {
        "status": "ok",
        "version": __version__,
        "edition": settings.edition,
        "revision": build_revision() or "dev",
    }


@router.get("/ready")
def ready(request: Request) -> JSONResponse:
    """Readiness: database reachable and migrated (first call runs pending migrations)."""
    try:
        engine = get_engine(request)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception as exc:
        logger.warning("readiness check failed: %s", type(exc).__name__)
        return JSONResponse(
            status_code=503, content={"status": "not_ready", "version": __version__}
        )
    return JSONResponse({"status": "ready", "version": __version__})
