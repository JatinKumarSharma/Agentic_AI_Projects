"""PVSE FastAPI application entry point.

Creates the FastAPI app with middleware, exception handlers, and route registration.
"""

import os

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from prometheus_client import make_asgi_app

from pvse.api.deps import get_settings
from pvse.api.middleware.auth import APIKeyMiddleware
from pvse.api.middleware.logging import RequestLoggingMiddleware
from pvse.api.middleware.rate_limit import RateLimitMiddleware
from pvse.api.middleware.tracing import TracingMiddleware
from pvse.api.routes import build3d as build3d_routes
from pvse.api.routes import platforms as platform_routes
from pvse.api.routes import settings as settings_routes
from pvse.api.routes import storage as storage_routes
from pvse.api.routes import vector_styles as vector_styles_routes
from pvse.api.routes import (
    approvals,
    assets,
    files,
    health,
    productions,
    projects,
    providers,
    render_jobs,
    scenes,
    sequences,
    shots,
    studio3d,
    versions,
)
from pvse.core.events import event_emitter
from pvse.gpu import api as gpu_api
from pvse.line import api as line_api
from pvse.production.run_adapter import router as run_adapter
from pvse.production.vector_line import build_vector_line
from pvse.observability.logging import configure_logging
from pvse.observability.metrics import setup_metrics
from pvse.observability.tracing import setup_tracing


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()

    # Configure observability
    configure_logging(level=settings.log_level)
    line_api.register_line(build_vector_line())
    from pvse.build3d.line import build_building_line

    line_api.register_line(build_building_line())
    from pvse.studio3d.line import build_character_line

    line_api.register_line(build_character_line())
    setup_metrics()
    setup_tracing(service_name="pvse-api")

    app = FastAPI(
        title="PVSE API",
        description="Programmatic Visual Storytelling Engine API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        openapi_url="/api/v1/openapi.json",
    )

    # Security middleware
    allowed_hosts = ["*"] if settings.app_debug else ["localhost", "127.0.0.1"]
    # TestClient uses "testserver" as host
    if settings.app_env == "testing":
        allowed_hosts.append("testserver")
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=allowed_hosts,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["*"] if settings.app_debug else [],
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
        allow_headers=["*"],
    )

    # Custom middleware
    app.add_middleware(TracingMiddleware)
    app.add_middleware(RequestLoggingMiddleware)
    app.add_middleware(RateLimitMiddleware)
    app.add_middleware(APIKeyMiddleware)

    # Mount Prometheus metrics
    metrics_app = make_asgi_app()
    app.mount("/metrics", metrics_app)

    # Register routes
    app.include_router(projects.router, prefix="/api/v1/projects", tags=["projects"])
    app.include_router(sequences.router, prefix="/api/v1/sequences", tags=["sequences"])
    app.include_router(scenes.router, prefix="/api/v1/scenes", tags=["scenes"])
    app.include_router(shots.router, prefix="/api/v1/shots", tags=["shots"])
    app.include_router(assets.router, prefix="/api/v1/assets", tags=["assets"])
    app.include_router(versions.router, prefix="/api/v1/assets", tags=["asset-versions"])
    app.include_router(files.router, prefix="/api/v1/assets", tags=["asset-files"])
    app.include_router(render_jobs.router, prefix="/api/v1/render-jobs", tags=["render-jobs"])
    app.include_router(approvals.router, prefix="/api/v1/approvals", tags=["approvals"])
    if os.environ.get("PVSE_LEGACY_PRODUCTIONS") == "1":
        app.include_router(productions.router)
    else:
        app.include_router(run_adapter)
    app.include_router(providers.router)
    app.include_router(studio3d.router)
    app.include_router(line_api.router)
    app.include_router(build3d_routes.router)
    app.include_router(gpu_api.router)
    app.include_router(storage_routes.router)
    app.include_router(settings_routes.router)
    app.include_router(platform_routes.router)
    app.include_router(vector_styles_routes.router)
    app.include_router(health.router, prefix="/api/v1", tags=["health"])

    @app.on_event("startup")
    async def on_startup() -> None:
        """Initialize services on startup."""
        await event_emitter.start()

    @app.on_event("shutdown")
    async def on_shutdown() -> None:
        """Cleanup services on shutdown."""
        await event_emitter.stop()

    return app


app = create_app()