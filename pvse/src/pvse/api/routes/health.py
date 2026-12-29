"""Health check endpoints."""

from typing import Any

from fastapi import APIRouter
from fastapi import Depends

from pvse.api.deps import get_settings
from pvse.config import Settings

router = APIRouter()


@router.get("/health", summary="Health check")
async def health(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    """Return service health status."""
    return {
        "status": "ok",
        "service": settings.app_name,
        "version": "0.1.0",
        "environment": settings.app_env,
    }


@router.get("/version", summary="Version info")
async def version(settings: Settings = Depends(get_settings)) -> dict[str, Any]:
    """Return API version information."""
    return {
        "api_version": "0.1.0",
        "vsdl_version": "1.0.0",
        "renderer_default": settings.renderer_default,
    }


__all__ = ["router"]