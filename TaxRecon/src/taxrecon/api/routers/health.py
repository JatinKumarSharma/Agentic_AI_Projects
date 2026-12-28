"""Health router (P0-02)."""

from __future__ import annotations

from fastapi import APIRouter

from taxrecon import __version__
from taxrecon.config import get_settings

router = APIRouter()


@router.get("/health")
def health() -> dict[str, str]:
    settings = get_settings()
    return {"status": "ok", "version": __version__, "edition": settings.edition}
