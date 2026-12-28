"""FastAPI application entry point (plan 05 §P0-02)."""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

from taxrecon import __version__
from taxrecon.api.errors import (
    TaxReconError,
    domain_error_handler,
    http_error_handler,
    unhandled_error_handler,
    validation_error_handler,
)
from taxrecon.api.middleware import RequestIdMiddleware, SecurityHeadersMiddleware
from taxrecon.api.routers import demo, health, snapshots
from taxrecon.api.spa import SPAFallback
from taxrecon.config import get_settings
from taxrecon.obs.logging import setup_logging

FRONTEND_DIST = Path(__file__).resolve().parents[2] / "frontend" / "dist"


def create_app() -> FastAPI:
    settings = get_settings()
    setup_logging(settings.log_level)
    app = FastAPI(title="TaxRecon", version=__version__)
    app.add_middleware(RequestIdMiddleware)
    app.add_middleware(SecurityHeadersMiddleware, hsts=settings.env == "production")
    app.add_exception_handler(TaxReconError, domain_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(RequestValidationError, validation_error_handler)
    app.add_exception_handler(StarletteHTTPException, http_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, unhandled_error_handler)
    app.include_router(health.router, prefix="/api/v1", tags=["health"])
    app.include_router(snapshots.router, prefix="/api/v1")
    app.include_router(demo.router, prefix="/api/v1")
    dist = settings.frontend_dist or FRONTEND_DIST
    if (dist / "index.html").is_file():
        app.router.default = SPAFallback(dist, app.router.default)
    return app


app = create_app()
