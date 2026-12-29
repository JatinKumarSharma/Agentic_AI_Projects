"""Storage location settings: where PVSE keeps runs, projects and provider files."""

from __future__ import annotations

import asyncio
import os
from pathlib import Path
from typing import Any

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel, Field

from pvse import paths
from pvse.api.middleware.auth import is_local_host
from pvse.config import get_settings

router = APIRouter(tags=["storage"])


class StorageUpdate(BaseModel):
    path: str | None = Field(default=None, max_length=1024)
    copy_existing: bool = False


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


def _reset_engines() -> None:
    from pvse.build3d.service import reset_store
    from pvse.line.api import reset_engine

    reset_engine()
    reset_store()
    try:
        from pvse.api.routes import productions

        if hasattr(productions, "reset_pipeline"):
            productions.reset_pipeline()
    except Exception:  # pragma: no cover - legacy route may not be loaded
        pass


@router.get("/api/v1/storage")
async def get_storage(request: Request) -> dict[str, Any]:
    _require_access(request)
    return await asyncio.to_thread(paths.storage_info)


@router.put("/api/v1/storage")
async def update_storage(body: StorageUpdate, request: Request) -> dict[str, Any]:
    _require_access(request)
    try:
        result = await asyncio.to_thread(paths.set_storage, body.path, body.copy_existing)
    except PermissionError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    _reset_engines()
    return result


@router.get("/api/v1/storage/browse")
async def browse_storage(
    request: Request,
    path: str | None = Query(default=None, max_length=1024),
) -> dict[str, Any]:
    """List folders under a path so the Studio can offer a folder picker."""
    _require_access(request)
    try:
        folder = (
            paths.normalize_storage_path(path)
            if path
            else paths.data_root().parent
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if not folder.is_dir():
        raise HTTPException(status_code=404, detail=f"Folder not found: {folder}")
    try:
        entries = sorted(folder.iterdir(), key=lambda item: item.name.lower())
    except OSError as exc:
        raise HTTPException(status_code=400, detail=f"Cannot read {folder}: {exc.strerror or exc}") from exc
    return {
        "path": str(folder),
        "parent": str(folder.parent) if folder.parent != folder else None,
        "folders": [str(entry) for entry in entries if entry.is_dir() and not entry.name.startswith(".")][:200],
        "separator": os.sep,
    }
