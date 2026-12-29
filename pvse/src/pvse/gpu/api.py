"""GPU render offload endpoints: status, settings, saved accounts and credential checks."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from . import config
from .client import KaggleClient

router = APIRouter(prefix="/api/v1/gpu", tags=["gpu"])


class GpuSettingsPatch(BaseModel):
    mode: str | None = None
    kernel_slug: str | None = None
    weekly_hours: float | None = None


class GpuAccountInput(BaseModel):
    username: str
    key: str | None = None
    token: str | None = None


@router.get("/status")
def gpu_status() -> dict[str, Any]:
    return config.status()


@router.post("/settings")
def gpu_settings(patch: GpuSettingsPatch) -> dict[str, Any]:
    try:
        config.save_settings(patch.model_dump(exclude_none=True))
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return config.status()


@router.post("/accounts")
def gpu_add_account(payload: GpuAccountInput) -> dict[str, Any]:
    try:
        config.add_account(payload.username, key=payload.key or "", token=payload.token or "")
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return config.status()


@router.delete("/accounts/{username}")
def gpu_remove_account(username: str) -> dict[str, Any]:
    removed = config.remove_account(username)
    if not removed:
        raise HTTPException(status_code=404, detail="No saved Kaggle account with that username")
    return {"removed": True, **config.status()}


@router.post("/accounts/{username}/verify")
def gpu_verify_account(username: str) -> dict[str, Any]:
    wanted = username.strip().lower()
    auth = next((a for a in config.detect_auths() if a.username.lower() == wanted), None)
    if auth is None:
        raise HTTPException(status_code=404, detail="No Kaggle account with that username")
    return KaggleClient(auth, timeout=10.0).verify()


@router.post("/verify")
def gpu_verify() -> dict[str, Any]:
    auth = config.preferred_auth() or config.detect_auth()
    if auth is None:
        raise HTTPException(
            status_code=400,
            detail="Kaggle credentials are not configured. Add a Kaggle account here, or set KAGGLE_USERNAME and KAGGLE_KEY, or save ~/.kaggle/kaggle.json.",
        )
    return KaggleClient(auth, timeout=10.0).verify()
