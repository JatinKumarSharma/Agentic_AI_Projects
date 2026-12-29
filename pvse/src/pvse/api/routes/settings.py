"""Settings endpoints: video output resolution."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from pvse import languages, paths
from pvse.api.middleware.auth import is_local_host
from pvse.config import get_settings
from pvse.production import video_settings

router = APIRouter(tags=["settings"])


class VideoSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    preset: str = Field(max_length=16)
    width: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)
    height: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)


class PreferencesUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ui_language: str = Field(default="en", max_length=35)
    video_language: str = Field(default="en", max_length=35)


def _preferences_payload() -> dict[str, Any]:
    saved = paths.read_settings().get("preferences")
    data = saved if isinstance(saved, dict) else {}
    ui_language = languages.normalise_code(str(data.get("ui_language") or "en"))
    video_language = languages.normalise_code(str(data.get("video_language") or "en"))
    return {
        "ui_language": ui_language,
        "video_language": video_language,
        "languages": languages.language_catalog(),
    }


def _save_preferences(body: PreferencesUpdate) -> dict[str, Any]:
    for field_name, value in (("ui_language", body.ui_language), ("video_language", body.video_language)):
        if not languages.is_valid_language_tag(value):
            raise ValueError(f"{field_name} is not a valid language code")
    settings = paths.read_settings()
    settings["preferences"] = {
        "ui_language": languages.normalise_code(body.ui_language),
        "video_language": languages.normalise_code(body.video_language),
    }
    paths.write_settings(settings)
    return _preferences_payload()


def _require_access(request: Request) -> None:
    host = request.client.host if request.client else ""
    if getattr(request.state, "authenticated", False) or (
        not get_settings().api_key and is_local_host(host)
    ):
        return
    raise HTTPException(
        status_code=401,
        detail="Authenticate with the owner API key or use the Studio on this computer",
    )


@router.get("/api/v1/settings/video")
async def get_video_settings(request: Request) -> dict[str, Any]:
    _require_access(request)
    return await asyncio.to_thread(video_settings.settings_payload)


@router.put("/api/v1/settings/video")
async def update_video_settings(body: VideoSettingsUpdate, request: Request) -> dict[str, Any]:
    _require_access(request)
    try:
        await asyncio.to_thread(video_settings.save_video_settings, body.preset, body.width, body.height)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await asyncio.to_thread(video_settings.settings_payload)


@router.get("/api/v1/languages")
async def get_languages(request: Request) -> dict[str, Any]:
    _require_access(request)
    return {"default": "en", "languages": languages.language_catalog()}


@router.get("/api/v1/settings/preferences")
async def get_preferences(request: Request) -> dict[str, Any]:
    _require_access(request)
    return await asyncio.to_thread(_preferences_payload)


@router.put("/api/v1/settings/preferences")
async def update_preferences(body: PreferencesUpdate, request: Request) -> dict[str, Any]:
    _require_access(request)
    try:
        return await asyncio.to_thread(_save_preferences, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
