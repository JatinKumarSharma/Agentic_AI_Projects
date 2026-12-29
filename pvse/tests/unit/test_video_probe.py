"""Tests for the built-in MP4 probe used when ffprobe is not installed."""

from __future__ import annotations

from pathlib import Path

import pytest

from pvse.line.probe import probe_mp4, probe_video
from pvse.line.runner import LineEngine
from pvse.production.vector_line import build_vector_line

IDEA = "How tides work and why the moon matters, shown as a simple animation."


def _box(kind: bytes, payload: bytes) -> bytes:
    return (len(payload) + 8).to_bytes(4, "big") + kind + payload


def make_mp4(duration_seconds: float = 8.0, width: int = 1920, height: int = 1080, timescale: int = 1000) -> bytes:
    duration = int(duration_seconds * timescale)
    mvhd = (
        b"\x00\x00\x00\x00"
        + b"\x00" * 8
        + timescale.to_bytes(4, "big")
        + duration.to_bytes(4, "big")
        + b"\x00" * 80
    )
    tkhd = (
        b"\x00\x00\x00\x00"
        + b"\x00" * 20
        + b"\x00" * 8
        + b"\x00" * 8
        + b"\x00" * 36
        + int(width * 65536).to_bytes(4, "big")
        + int(height * 65536).to_bytes(4, "big")
    )
    hdlr = b"\x00" * 8 + b"vide" + b"\x00" * 12
    trak = _box(b"tkhd", tkhd) + _box(b"mdia", _box(b"hdlr", hdlr))
    moov = _box(b"mvhd", mvhd) + _box(b"trak", trak)
    ftyp = _box(b"ftyp", b"isom" + b"\x00\x00\x02\x00" + b"isomiso2")
    mdat = _box(b"mdat", b"\x00" * 64)
    return ftyp + mdat + _box(b"moov", moov)


def test_probe_mp4_reads_duration_and_size(tmp_path):
    path = tmp_path / "video.mp4"
    path.write_bytes(make_mp4(duration_seconds=4.0, width=1280, height=720))
    info = probe_mp4(path)
    assert info == {"duration_seconds": 4.0, "width": 1280, "height": 720}


def test_probe_mp4_rejects_non_video(tmp_path):
    path = tmp_path / "fake.mp4"
    path.write_text("not a video", encoding="utf-8")
    assert probe_mp4(path) is None


def test_probe_video_falls_back_to_mp4_without_ffprobe(tmp_path, monkeypatch):
    monkeypatch.setattr("pvse.line.probe.shutil.which", lambda name: None)
    path = tmp_path / "video.mp4"
    path.write_bytes(make_mp4(duration_seconds=6.0))
    info, source = probe_video(path)
    assert source == "mp4"
    assert info["duration_seconds"] == 6.0
    assert probe_video(tmp_path / "missing.mp4") == (None, "unavailable")


def _engine(tmp_path: Path, render_fn) -> LineEngine:
    line = build_vector_line(render_fn)
    return LineEngine(tmp_path / "runs", {line.id: line})


def _approve_all(engine: LineEngine, run):
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(r for r in run.stations if r.id == run.current)
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    return run


def test_vector_verify_uses_builtin_probe_without_ffprobe(tmp_path, monkeypatch):
    monkeypatch.setattr("pvse.line.probe.shutil.which", lambda name: None)
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(tmp_path / "settings.json"))

    def render(props, workspace, output):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(make_mp4(duration_seconds=8.0, width=1920, height=1080))
        return output

    engine = _engine(tmp_path, render)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 8, "aspect": "16:9"})
    run = _approve_all(engine, run)
    assert run.status == "done"
    render_rec = next(r for r in run.stations if r.id == "render")
    assert not any(issue.code == "probe_unavailable" for issue in render_rec.issues)
    verify = engine.get_artifact(run.id, "verify")
    assert verify["probe"] == "mp4"
    assert verify["duration_seconds"] == 8.0
    assert verify["passed"] is True


def test_vector_render_gate_fails_when_video_length_is_wrong(tmp_path, monkeypatch):
    monkeypatch.setattr("pvse.line.probe.shutil.which", lambda name: None)
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(tmp_path / "settings.json"))

    def render(props, workspace, output):
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(make_mp4(duration_seconds=4.0, width=1920, height=1080))
        return output

    engine = _engine(tmp_path, render)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 8, "aspect": "16:9"})
    run = _approve_all(engine, run)
    assert run.status == "failed"
    render_rec = next(r for r in run.stations if r.id == "render")
    assert render_rec.state == "failed"
    assert any(issue.code == "video_duration" for issue in render_rec.issues)
