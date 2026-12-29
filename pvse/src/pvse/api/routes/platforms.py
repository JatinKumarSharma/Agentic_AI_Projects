"""Publishing platform choices and per-platform advice for the run form."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field

from pvse.line import api as line_api
from pvse.line.runner import duration_bounds
from pvse.production import platforms

router = APIRouter(prefix="/api/v1/platforms", tags=["platforms"])


class RecommendIn(BaseModel):
    platform: str = "all"
    line: str | None = None
    brief: dict[str, Any] = Field(default_factory=dict)


@router.get("")
def list_platforms() -> dict[str, Any]:
    return {"platforms": platforms.platform_options()}


@router.post("/recommend")
def recommend_platform(body: RecommendIn) -> dict[str, Any]:
    line = line_api.registered_lines().get(body.line) if body.line else None
    supports_aspect = True
    low, high = 1.0, 180.0
    brief: dict[str, Any] = dict(body.brief)
    if line is not None:
        fields = line.brief_model.model_fields
        supports_aspect = "aspect" in fields
        low, high = duration_bounds(line.brief_model)
        for key in ("aspect", "duration_seconds"):
            if key in fields and key not in brief and fields[key].default is not None:
                brief[key] = fields[key].default
    try:
        return platforms.recommend(
            body.platform,
            brief,
            min_duration=low,
            max_duration=high,
            supports_aspect=supports_aspect,
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
