"""Tests for the vector vertical on the assembly line (ADR 0008, phase L2)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import pytest

from pvse.line.runner import LineEngine
from pvse.line.station import StationContext
from pvse.production import run_adapter
from pvse.production.vector_line import (
    FPS,
    QUESTIONS,
    PlanStation,
    VectorBrief,
    build_vector_line,
    scene_count_for,
    split_frames,
)

IDEA = (
    "How tides work and why the moon matters. The moon pulls the ocean toward it, "
    "and the Earth rotates beneath that bulge, giving most coasts two tides a day."
)


def fake_render(props: dict, workspace: Path, output: Path) -> Path:
    assert props.get("shots"), "render props must carry shots"
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b"fake-mp4" * 200)
    return output


def empty_render(props: dict, workspace: Path, output: Path) -> Path:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(b"")
    return output


def make_engine(tmp_path: Path, render_fn=fake_render, llm_factory=None) -> LineEngine:
    line = build_vector_line(render_fn)
    return LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=llm_factory)


def approve_all(engine: LineEngine, run):
    seen = []
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(r for r in run.stations if r.id == run.current)
        seen.append(rec.id)
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    return run, seen


@pytest.mark.parametrize("duration", [8, 12, 20, 24, 30, 60, 180])
@pytest.mark.parametrize("scene_count", [None, 3, 4, 5, 6, 7, 8])
def test_fallback_plan_passes_every_check(duration, scene_count):
    station = PlanStation()
    answers = {"scene_count": scene_count} if scene_count else {}
    brief = VectorBrief(idea=IDEA, duration_seconds=duration, answers=answers)
    ctx = StationContext(data_dir=Path("/tmp/pvse-test-data"))
    plan = station.fallback(brief, ctx)
    assert station.check(plan, brief, ctx) == []
    frames = [round(s.duration_seconds * FPS) for s in plan.scenes]
    assert len(frames) == scene_count_for(brief)
    assert sum(frames) == round(duration * FPS)
    assert all(1 <= len(s.on_screen_text.split()) <= 6 for s in plan.scenes)


def test_split_frames_preserves_total():
    for duration in (8, 12.5, 20, 33.3):
        for count in range(3, 9):
            frames = split_frames(duration, count)
            assert len(frames) == count
            assert sum(frames) == round(duration * FPS)
            assert max(frames) - min(frames) <= 1


def test_question_layers_cover_brief_story_visual_render():
    assert [layer["id"] for layer in QUESTIONS] == ["brief", "platform", "story", "visual", "render"]
    keys = {q["key"] for layer in QUESTIONS for q in layer["questions"]}
    assert {"idea", "duration_seconds", "aspect", "style", "scene_count", "motifs", "fps"} <= keys
    render = next(layer for layer in QUESTIONS if layer["id"] == "render")
    assert all(q.get("fixed") for q in render["questions"])


def test_line_runs_end_to_end_with_checkpoints(tmp_path):
    engine = make_engine(tmp_path)
    run = engine.create_run(
        "vector",
        {"idea": IDEA, "duration_seconds": 20, "aspect": "16:9", "style": "cinematic"},
    )
    assert run.status == "awaiting_user"
    assert run.current == "plan"
    plan_rec = run.stations[0]
    assert plan_rec.state == "needs_review"
    assert plan_rec.preview_urls if hasattr(plan_rec, "preview_urls") else True

    run, seen = approve_all(engine, run)
    assert seen == ["plan", "storyboard", "preview"]
    assert run.status == "done"
    assert [rec.state for rec in run.stations] == ["passed"] * 6
    assert all(rec.source == "fallback" for rec in run.stations if rec.id == "plan")

    plan = engine.get_artifact(run.id, "plan")
    assert plan["scene_count"] == scene_count_for(VectorBrief(idea=IDEA, duration_seconds=20))
    run_dir = engine.store.run_dir(run.id)

    storyboard = engine.get_artifact(run.id, "storyboard")
    assert len(storyboard["previews"]) == len(plan["scenes"])
    for rel in storyboard["previews"]:
        assert (run_dir / rel).exists()
    assert all(rec.previews for rec in run.stations if rec.id in ("storyboard", "preview"))

    vsdl = engine.get_artifact(run.id, "vsdl")
    assert vsdl["duration_frames"] == 20 * FPS
    assert len(vsdl["document"]["shots"]) == len(plan["scenes"])
    assert (run_dir / vsdl["props_rel"]).exists()

    preview = engine.get_artifact(run.id, "preview")
    sheet = (run_dir / preview["contact_sheet_rel"]).read_text(encoding="utf-8")
    assert sheet.count("<image") == len(plan["scenes"])

    render = engine.get_artifact(run.id, "render")
    assert (run_dir / render["video_rel"]).exists()
    assert render["size_bytes"] > 0
    assert any(i.code == "probe_unavailable" and i.severity == "warn" for i in run.stations[4].issues)

    verify = engine.get_artifact(run.id, "verify")
    assert verify["passed"] is True
    assert verify["expected_duration_seconds"] == 20


def test_render_gate_blocks_empty_video_and_retry_runs(tmp_path):
    calls = {"n": 0}

    def flaky(props, workspace, output):
        calls["n"] += 1
        if calls["n"] == 1:
            return empty_render(props, workspace, output)
        return fake_render(props, workspace, output)

    engine = make_engine(tmp_path, flaky)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 12})
    run, _ = approve_all(engine, run)
    assert run.status == "failed"
    failed = next(r for r in run.stations if r.state == "failed")
    assert failed.id == "render"
    assert any(i.code == "missing_video" for i in failed.issues)

    run = engine.retry(run.id, "render")
    assert run.status == "done"
    assert engine.get_artifact(run.id, "verify")["passed"] is True


def test_model_plan_is_used_when_valid(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_COLONY", "0")  # single-call plan protocol (version 1)
    brief = VectorBrief(idea=IDEA, duration_seconds=12)
    answers = {}
    good = PlanStation().fallback(brief, StationContext(data_dir=tmp_path, answers=answers))
    payload = good.model_dump(mode="json")

    def llm(system: str, user: str, timeout: float) -> str:
        assert '"scene_count": 3' in user
        assert "Computed options" in user
        return json.dumps(payload)

    engine = make_engine(tmp_path, llm_factory=lambda authenticated: llm)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 12})
    assert run.status == "awaiting_user"
    rec = run.stations[0]
    assert rec.source == "model"
    assert rec.attempts == 1
    assert not rec.issues or all(issue.severity != "error" for issue in rec.issues)


def test_model_plan_repairs_then_falls_back(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_COLONY", "0")  # single-call plan protocol (version 1)
    attempts = {"n": 0}

    def llm(system: str, user: str, timeout: float) -> str:
        attempts["n"] += 1
        # One scene too few and durations that do not add up.
        return json.dumps(
            {
                "title": "Tides",
                "logline": "Why the sea rises twice a day.",
                "aspect": "16:9",
                "style": "cinematic",
                "duration_seconds": 12,
                "scene_count": 2,
                "scenes": [
                    {
                        "index": 0,
                        "title": "Moon",
                        "on_screen_text": "The moon pulls the sea",
                        "narration": "The moon pulls the ocean toward it every day.",
                        "duration_seconds": 2,
                        "motif": "rings",
                    },
                    {
                        "index": 1,
                        "title": "Earth",
                        "on_screen_text": "Earth turns under the bulge",
                        "narration": "The turning Earth meets that bulge twice a day.",
                        "duration_seconds": 2,
                        "motif": "bars",
                    },
                ],
            }
        )

    engine = make_engine(tmp_path, llm_factory=lambda authenticated: llm)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 12})
    rec = run.stations[0]
    assert attempts["n"] == 3  # first try + two repairs
    assert rec.source == "fallback"
    assert rec.fallback_reason
    assert run.status == "awaiting_user"


def test_adapter_auto_approves_and_maps_production_shape(tmp_path, monkeypatch):
    engine = make_engine(tmp_path)
    monkeypatch.setattr(run_adapter, "_engine", lambda: engine)
    request = run_adapter.ProductionRequest(idea=IDEA, duration_seconds=20, aspect="16:9", style="cinematic")
    response = asyncio.run(run_adapter.create_production(request))
    detail = json.loads(response.body)
    assert detail["status"] == "completed"
    assert detail["title"]
    assert len(detail["scenes"]) == 5
    assert all(scene["preview_ready"] for scene in detail["scenes"])
    assert [stage["status"] for stage in detail["stages"]] == ["done", "done", "done"]
    assert detail["output_url"].endswith("/output")
    assert detail["download_url"].endswith("/download")

    preview = asyncio.run(run_adapter.scene_preview(detail["id"], 0))
    assert Path(preview.path).exists()
    output = asyncio.run(run_adapter.production_output(detail["id"]))
    assert Path(output.path).read_bytes().startswith(b"fake-mp4")
    download = asyncio.run(run_adapter.production_download(detail["id"]))
    assert download.filename.endswith(".mp4")
