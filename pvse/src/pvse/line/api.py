"""HTTP surface for the line runtime: /api/v1/runs."""

from __future__ import annotations

import json
import logging
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any, cast

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from pvse import paths
from pvse.line.runner import Conflict, InputError, Line, LineEngine, NotFound
from pvse.line.station import LLMCaller

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/runs", tags=["runs"])

_LINES: dict[str, Line] = {}
_engine: LineEngine | None = None
_advance_pool: ThreadPoolExecutor | None = None
_advance_lock = threading.Lock()
_advancing: set[str] = set()


def registered_lines() -> dict[str, Line]:
    return dict(_LINES)


def data_dir() -> Path:
    return paths.data_root()


def default_llm_factory(authenticated: bool) -> LLMCaller | None:
    from pvse.production.model_router import RoutedLLM
    from pvse.production.providers import detect_text_providers

    providers = detect_text_providers(authenticated)
    if not providers:
        return None
    return RoutedLLM(providers)


def register_line(line: Line) -> None:
    _LINES[line.id] = line
    if _engine is not None:
        _engine.register(line)


def get_engine() -> LineEngine:
    global _engine
    if _engine is None:
        root = data_dir() / "runs"
        _engine = LineEngine(root, dict(_LINES), llm_factory=default_llm_factory)
        _engine.recover_interrupted()
        for run in _engine.list_runs():
            if run.status == "queued":
                _start_advance(_engine, run.id)
    return _engine


def reset_engine() -> None:
    global _engine
    _engine = None


def _start_advance(engine: LineEngine, run_id: str) -> None:
    """Run a line in the background so the HTTP request returns at once and cannot be cut off."""
    global _advance_pool
    with _advance_lock:
        if run_id in _advancing:
            return
        _advancing.add(run_id)
        if _advance_pool is None:
            _advance_pool = ThreadPoolExecutor(max_workers=1, thread_name_prefix="pvse-advance")

    def work() -> None:
        try:
            engine.advance(run_id)
        except Exception as exc:  # noqa: BLE001
            logger.exception("Run %s failed while advancing", run_id)
            engine.mark_failed(run_id, f"Engine error: {exc}")
        finally:
            with _advance_lock:
                _advancing.discard(run_id)

    try:
        _advance_pool.submit(work)
    except RuntimeError:
        with _advance_lock:
            _advancing.discard(run_id)
        raise


class RunIn(BaseModel):
    line: str
    brief: dict[str, Any] = Field(default_factory=dict)
    title: str | None = None


class DecideIn(BaseModel):
    station: str
    action: str = "approve"
    token: str | None = None
    note: str | None = None
    edits: dict[str, Any] | None = None


class RetryIn(BaseModel):
    station: str


class RegenerateIn(BaseModel):
    station: str
    unit: str
    token: str | None = None
    note: str | None = None


def _detail(engine: LineEngine, run: Any) -> dict[str, Any]:
    data = run.model_dump(mode="json")
    data["line_title"] = _line_title(run.line)
    data["display_title"] = _display_title(run)
    data["artifact_urls"] = {
        rec.id: f"/api/v1/runs/{run.id}/artifact/{rec.id}"
        for rec in run.stations
        if rec.artifact_rel
    }
    data["revisions"] = [rev.model_dump(mode="json") for rev in engine.store.list_revisions(run.id)]
    data["pause_requested"] = engine.pause_requested(run.id)
    for raw, model in zip(data["stations"], run.stations):
        raw["preview_urls"] = [
            f"/api/v1/runs/{run.id}/file/{preview}" for preview in raw.get("previews", [])
        ]
        state_path = engine.store.station_dir(run.id, model) / "work" / "render_state.json"
        if state_path.exists():
            try:
                state = json.loads(state_path.read_text(encoding="utf-8"))
            except (OSError, ValueError):
                state = {}
            total = int(state.get("total_segments") or 0)
            completed = len(state.get("completed") or {})
            raw["render_progress"] = {
                "completed": completed,
                "total": total,
                "percent": round(100 * completed / total) if total else 0,
                "duration_seconds": state.get("duration_seconds"),
            }
    video = _video_rel(engine, run)
    data["video_url"] = f"/api/v1/runs/{run.id}/file/{video}" if video else None
    return cast(dict[str, Any], data)


def _video_rel(engine: LineEngine, run: Any) -> str | None:
    for rec in reversed(run.stations):
        if rec.id in ("render", "verify") and rec.artifact_rel:
            artifact = engine.get_artifact(run.id, rec.id)
            if artifact and artifact.get("video_rel"):
                video_rel: Any = artifact["video_rel"]
                return str(video_rel)
    return None


def _http(error: Exception) -> HTTPException:
    if isinstance(error, NotFound):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, Conflict):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, InputError):
        return HTTPException(status_code=400, detail=[issue.model_dump() for issue in error.issues])
    raise error


@router.post("", status_code=201)
def create_run(body: RunIn, request: Request) -> dict[str, Any]:
    engine = get_engine()
    authenticated = bool(getattr(request.state, "authenticated", False))
    try:
        run = engine.create_run(
            body.line, body.brief, title=body.title, authenticated=authenticated, auto_advance=False
        )
    except (NotFound, Conflict, InputError) as exc:
        raise _http(exc) from exc
    _start_advance(engine, run.id)
    return _detail(engine, run)


def _line_title(line_id: str) -> str:
    line = _LINES.get(line_id)
    return line.title if line is not None else line_id


def _display_title(run: Any) -> str:
    brief = run.brief or {}
    for key in ("title", "idea", "name"):
        value = brief.get(key)
        if isinstance(value, str) and value.strip():
            text = " ".join(value.split())
            if key == "idea" and len(text) > 80:
                text = text[:77].rstrip() + "…"
            return text
    floors = brief.get("floors")
    if isinstance(floors, int) and floors > 0:
        label = f"{floors}-storey building"
        width, depth = brief.get("plot_width_m"), brief.get("plot_depth_m")
        if isinstance(width, (int, float)) and isinstance(depth, (int, float)):
            label += f" on {width:g} × {depth:g} m plot"
        return label
    return run.title or _line_title(run.line)


def _station_title(line_id: str, station_id: str | None) -> str | None:
    line = _LINES.get(line_id)
    if line is None or station_id is None:
        return None
    for station in line.stations:
        if station.id == station_id:
            return station.title
    return None


@router.get("")
def list_runs() -> dict[str, Any]:
    engine = get_engine()
    runs = engine.list_runs()
    return {
        "runs": [
            {
                "id": run.id,
                "line": run.line,
                "line_title": _line_title(run.line),
                "title": run.title,
                "display_title": _display_title(run),
                "status": run.status,
                "current": run.current,
                "current_title": _station_title(run.line, run.current),
                "created_at": run.created_at,
                "updated_at": run.updated_at,
            }
            for run in runs
        ]
    }


@router.get("/lines")
def list_lines() -> dict[str, Any]:
    return {
        "lines": [
            {
                "id": line.id,
                "title": line.title,
                "stations": [
                    {
                        "id": station.id,
                        "title": station.title,
                        "kind": station.kind,
                        "checkpoint": station.checkpoint,
                    }
                    for station in line.stations
                ],
                "questions": line.questions,
                "brief_keys": list(line.brief_model.model_fields),
            }
            for line in _LINES.values()
        ]
    }


@router.get("/{run_id}")
def get_run(run_id: str) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.get_run(run_id)
    except NotFound as exc:
        raise _http(exc) from exc
    return _detail(engine, run)


@router.delete("/{run_id}")
def delete_run(run_id: str) -> dict[str, Any]:
    engine = get_engine()
    try:
        deleted = engine.delete_run(run_id)
    except (NotFound, Conflict) as exc:
        raise _http(exc) from exc
    return {"deleted": deleted}


@router.post("/{run_id}/decide")
def decide_run(run_id: str, body: DecideIn) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.decide(
            run_id,
            body.station,
            body.action,
            token=body.token,
            note=body.note,
            edits=body.edits,
            auto_advance=False,
        )
    except (NotFound, Conflict, InputError) as exc:
        raise _http(exc) from exc
    _start_advance(engine, run.id)
    return _detail(engine, run)


@router.post("/{run_id}/retry")
def retry_run(run_id: str, body: RetryIn) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.retry(run_id, body.station, auto_advance=False)
    except (NotFound, Conflict, InputError) as exc:
        raise _http(exc) from exc
    _start_advance(engine, run.id)
    return _detail(engine, run)


@router.post("/{run_id}/regenerate")
def regenerate_unit(run_id: str, body: RegenerateIn) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.regenerate_unit(
            run_id, body.station, body.unit, token=body.token, note=body.note, auto_advance=False
        )
    except (NotFound, Conflict, InputError) as exc:
        raise _http(exc) from exc
    _start_advance(engine, run.id)
    return _detail(engine, run)


@router.post("/{run_id}/pause")
def pause_run(run_id: str) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.pause(run_id)
    except (NotFound, Conflict) as exc:
        raise _http(exc) from exc
    return _detail(engine, run)


@router.post("/{run_id}/resume")
def resume_run(run_id: str) -> dict[str, Any]:
    engine = get_engine()
    try:
        run = engine.resume(run_id)
    except (NotFound, Conflict) as exc:
        raise _http(exc) from exc
    if run.status == "queued":
        _start_advance(engine, run.id)
    return _detail(engine, run)


@router.get("/{run_id}/artifact/{station_id}")
def get_artifact(run_id: str, station_id: str) -> dict[str, Any]:
    engine = get_engine()
    try:
        artifact = engine.get_artifact(run_id, station_id)
    except NotFound as exc:
        raise _http(exc) from exc
    if artifact is None:
        raise HTTPException(status_code=404, detail="No artifact for this station yet")
    return artifact


@router.get("/{run_id}/file/{path:path}")
def get_run_file(run_id: str, path: str) -> FileResponse:
    engine = get_engine()
    try:
        run_dir = engine.store.run_dir(run_id).resolve()
    except NotFound as exc:
        raise _http(exc) from exc
    target = (run_dir / path).resolve()
    if run_dir not in target.parents or not target.is_file():
        raise HTTPException(status_code=404, detail="File not found in this run")
    return FileResponse(target)
