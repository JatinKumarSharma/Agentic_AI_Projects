"""Vector animation style presets and scene kinds for the Produce form."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter

from pvse.production import vector_styles

router = APIRouter(tags=["vector-styles"])


@router.get("/api/v1/vector-styles")
def list_vector_styles() -> dict[str, Any]:
    return vector_styles.presets_payload()
