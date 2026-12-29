"""Pause and resume of long renders: segment checkpoints and engine state."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel

from pvse.line import api as line_api
from pvse.line.runner import Line, LineEngine
from pvse.line.station import PauseRequested, Station, StationContext
from pvse.production import vector_line
from pvse.production.vector_line import FPS, _RenderControl, _render_segmented, _segment_frames


def test_videos_over_one_minute_use_one_minute_segments(monkeypatch):
    monkeypatch.delenv("PVSE_RENDER_SEGMENT_SECONDS", raising=False)
    assert _segment_frames(60 * FPS) == vector_line.RENDER_SEGMENT_SECONDS * FPS
    assert _segment_frames(75 * FPS) == 60 * FPS
    assert _segment_frames(3 * 60 * 60 * FPS) == 60 * FPS
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "2")
    assert _segment_frames(75 * FPS) == 2 * FPS


def test_segmented_render_pauses_between_segments_and_continues(tmp_path, monkeypatch):
    calls: list[tuple[int, int] | None] = []

    requested = {"pause": False}

    def fake_default(props, workspace, output, frame_range=None):
        calls.append(frame_range)
        Path(workspace).mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"part")
        if len(calls) == 1:
            requested["pause"] = True
        return output

    def fake_concat(parts, output):
        assert all(part.exists() for part in parts)
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"full")
        return output

    monkeypatch.setattr(vector_line, "_default_render", fake_default)
    monkeypatch.setattr(vector_line, "_concat_videos", fake_concat)
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "60")

    workspace = tmp_path / "ws"
    output = tmp_path / "out" / "video.mp4"
    props = {"durationInFrames": 75 * FPS}
    control = _RenderControl(lambda: requested["pause"])

    with pytest.raises(PauseRequested):
        _render_segmented(props, workspace, output, control=control)
    assert calls == [(0, 60 * FPS)]
    assert not output.exists()
    state = (workspace / "render_state.json").read_text(encoding="utf-8")
    assert '"total_segments": 2' in state
    assert '"0":' in state and '"1":' not in state

    requested["pause"] = False
    _render_segmented(props, workspace, output, control=control)
    assert calls == [(0, 60 * FPS), (60 * FPS, 75 * FPS)]
    assert output.read_bytes() == b"full"
    assert not (workspace / "render_state.json").exists()
    assert not (workspace / "segment_00.mp4").exists()


class Brief(BaseModel):
    topic: str = "tides"


class Text(BaseModel):
    text: str


class ChunkStation(Station):
    id = "render"
    version = "1"
    title = "Render"
    kind = "deterministic"
    input_model = Brief
    output_model = Text

    def __init__(self, on_chunk: Any = None, chunks: int = 3):
        self.on_chunk = on_chunk
        self.chunks = chunks

    def run(self, inp: Brief, ctx: StationContext) -> Text:
        assert ctx.station_dir is not None
        done_file = ctx.station_dir / "chunks.txt"
        count = int(done_file.read_text()) if done_file.exists() else 0
        while count < self.chunks:
            if ctx.should_pause():
                raise PauseRequested("paused")
            count += 1
            done_file.write_text(str(count))
            if self.on_chunk:
                self.on_chunk(count)
        return Text(text=f"rendered {count} chunks of {inp.topic}")


class VerifyStation(Station):
    id = "verify"
    version = "1"
    title = "Verify"
    kind = "deterministic"
    input_model = Text
    output_model = Text

    def run(self, inp: Text, ctx: StationContext) -> Text:
        return Text(text=f"verified {inp.text}")


def _chunk_engine(tmp_path: Path, line: Line) -> LineEngine:
    return LineEngine(tmp_path / "runs", {line.id: line})


def test_engine_pause_resume_keeps_partial_work_and_survives_restart(tmp_path):
    holder: dict[str, Any] = {}

    def on_chunk(count: int) -> None:
        if count == 1 and "paused" not in holder:
            holder["paused"] = True
            holder["engine"].pause(holder["run_id"])

    line = Line(
        id="demo",
        title="Demo",
        brief_model=Brief,
        stations=[ChunkStation(on_chunk=on_chunk), VerifyStation()],
    )
    engine = _chunk_engine(tmp_path, line)
    holder["engine"] = engine
    run = engine.create_run("demo", {"topic": "tides"}, auto_advance=False)
    holder["run_id"] = run.id
    run = engine.advance(run.id)
    assert run.status == "paused"
    assert run.stations[0].state == "pending"
    assert run.stations[0].error is None
    station_dir = engine.store.station_dir(run.id, run.stations[0])
    assert (station_dir / "chunks.txt").read_text() == "1"

    # Next day: a fresh engine keeps the run paused and resumes from chunk 2.
    fresh = _chunk_engine(tmp_path, line)
    fresh.recover_interrupted()
    assert fresh.get_run(run.id).status == "paused"
    resumed = fresh.resume(run.id)
    assert resumed.status == "queued"
    done = fresh.advance(run.id)
    assert done.status == "done"
    assert done.stations[0].state == "passed"
    assert done.stations[1].state == "passed"
    assert fresh.get_artifact(run.id, "render")["text"] == "rendered 3 chunks of tides"
    assert not fresh.pause_requested(run.id)


def test_resume_cancels_a_pending_pause_while_running(tmp_path):
    line = Line(id="demo", title="Demo", brief_model=Brief, stations=[ChunkStation(), VerifyStation()])
    engine = _chunk_engine(tmp_path, line)
    run = engine.create_run("demo", {"topic": "tides"}, auto_advance=False)
    engine.pause(run.id)
    assert engine.pause_requested(run.id) is True
    cancelled = engine.resume(run.id)
    assert cancelled.status == "queued"
    assert engine.pause_requested(run.id) is False
    assert engine.advance(run.id).status == "done"


def test_pause_and_resume_http_round_trip(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path))
    line_api.reset_engine()
    line_api._LINES.clear()
    line = Line(id="toy", title="Toy", brief_model=Brief, stations=[ChunkStation(), VerifyStation()])
    line_api.register_line(line)
    try:
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        app = FastAPI()
        app.include_router(line_api.router)
        client = TestClient(app, base_url="http://127.0.0.1:8000")
        created = client.post("/api/v1/runs", json={"line": "toy", "brief": {"topic": "tides"}})
        assert created.status_code in (200, 201), created.text
        run_id = created.json()["id"]
        deadline = time.monotonic() + 3
        data: dict[str, Any] = {}
        while time.monotonic() < deadline:
            data = client.get(f"/api/v1/runs/{run_id}").json()
            if data["status"] == "done":
                break
            time.sleep(0.01)
        assert data["status"] == "done"
        assert "pause_requested" in data
        conflict = client.post(f"/api/v1/runs/{run_id}/pause")
        assert conflict.status_code == 409
        assert client.post(f"/api/v1/runs/{run_id}/resume").status_code == 409
    finally:
        line_api._LINES.clear()
        line_api.reset_engine()
