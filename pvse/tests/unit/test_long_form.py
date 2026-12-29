"""Long-form vector runs: up to 3 hours and 1080 scenes."""

from __future__ import annotations

from pathlib import Path

import pytest
from pydantic import ValidationError

from pvse.colony.board import Board
from pvse.colony.eval import ScriptedLLM, evaluate_vector
from pvse.colony.sampler import ColonySettings
from pvse.line.runner import LineEngine
from pvse.line.station import StationContext
from pvse.production import vector_line
from pvse.production.vector_line import (
    CONTACT_SHEET_MAX,
    FPS,
    MAX_DURATION_SECONDS,
    MAX_SCENES,
    MIN_SCENE_FRAMES,
    PREVIEW_MAX,
    PlanStation,
    VectorBrief,
    _contact_sheet_svg,
    _render_segmented,
    _sample_indices,
    build_vector_line,
    scene_count_for,
    split_frames,
)

IDEA = (
    "How tides work and why the moon matters. The moon pulls the ocean toward it, "
    "and the Earth rotates beneath that bulge, giving most coasts two tides a day."
)
LONG_IDEA = (
    "How coastal wetlands protect a river delta from storms. Marsh grass slows flood water, roots hold mud in place, "
    "oysters build reefs that break waves, and channels carry sediment to rebuild land each season."
)


def test_limits():
    assert MAX_DURATION_SECONDS == 3 * 60 * 60
    assert VectorBrief(idea=IDEA, duration_seconds=MAX_DURATION_SECONDS).duration_seconds == 10800
    assert VectorBrief(idea=IDEA, duration_seconds=600).duration_seconds == 600
    with pytest.raises(ValidationError):
        VectorBrief(idea=IDEA, duration_seconds=MAX_DURATION_SECONDS + 1)


@pytest.mark.parametrize(
    ("duration", "expected"),
    [
        (8, 3),
        (12, 3),
        (20, 5),
        (32, 8),
        (60, 11),
        (180, 23),
        (600, 65),
        (900, 95),
        (3600, 365),
        (10800, MAX_SCENES),
    ],
)
def test_auto_scene_count_keeps_short_clips_and_scales_long_ones(duration, expected):
    brief = VectorBrief(idea=IDEA, duration_seconds=duration)
    assert scene_count_for(brief) == expected
    frames = split_frames(duration, expected)
    assert sum(frames) == round(duration * FPS)
    assert all(frame >= MIN_SCENE_FRAMES for frame in frames)


def test_requested_scene_count_is_capped_by_length_and_maximum():
    short = VectorBrief(idea=IDEA, duration_seconds=20, answers={"scene_count": MAX_SCENES})
    longest = 20 * FPS // MIN_SCENE_FRAMES
    assert scene_count_for(short) == min(MAX_SCENES, longest)
    assert all(frame >= MIN_SCENE_FRAMES for frame in split_frames(20, scene_count_for(short)))
    long = VectorBrief(idea=IDEA, duration_seconds=600, answers={"scene_count": 100})
    assert scene_count_for(long) == 100
    huge = VectorBrief(idea=IDEA, duration_seconds=MAX_DURATION_SECONDS, answers={"scene_count": 5000})
    assert scene_count_for(huge) == MAX_SCENES
    frames = split_frames(MAX_DURATION_SECONDS, MAX_SCENES)
    assert sum(frames) == MAX_DURATION_SECONDS * FPS
    assert max(frames) <= vector_line.MAX_SCENE_FRAMES


@pytest.mark.parametrize("duration", [180, 600, 900, 3600, 10800])
def test_long_form_fallback_plan_passes_every_check(tmp_path, duration):
    brief = VectorBrief(idea=IDEA, duration_seconds=duration)
    station = PlanStation()
    ctx = StationContext(data_dir=tmp_path, run_id="r", station_dir=tmp_path, run_dir=tmp_path)
    plan = station.fallback(brief, ctx)
    assert station.check(plan, brief, ctx) == []
    assert plan.scene_count == scene_count_for(brief)
    assert len(plan.scenes) == plan.scene_count


def test_long_form_run_renders_and_verifies_through_the_line(tmp_path):
    captured: dict = {}

    def render(props: dict, workspace: Path, output: Path) -> Path:
        captured["props"] = props
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_bytes(b"fake-mp4" * 200)
        return output

    line = build_vector_line(render)
    engine = LineEngine(tmp_path / "runs", {line.id: line})
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 600})
    assert run.status == "awaiting_user"
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(station for station in run.stations if station.id == run.current)
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    assert run.status == "done"
    assert captured["props"]["shots"]
    assert len(captured["props"]["shots"]) == scene_count_for(VectorBrief(idea=IDEA, duration_seconds=600))
    assert captured["props"]["durationInFrames"] == 600 * FPS
    assert sum(shot["endFrame"] - shot["startFrame"] for shot in captured["props"]["shots"]) == 600 * FPS
    verify = engine.get_artifact(run.id, "verify")
    assert verify["passed"] is True
    assert verify["expected_duration_seconds"] == 600.0


def test_sectioned_colony_plan_scales_to_a_long_movie_without_fallbacks(tmp_path):
    score = evaluate_vector(
        {"id": "long-wetlands", "idea": LONG_IDEA, "duration_seconds": 1200},
        llm=ScriptedLLM(),
        settings=ColonySettings(k=1, critics=1, parallel=2, budget_tokens=2000000),
        root=tmp_path,
    )
    assert score.passed is True, score.issues
    assert score.fallbacks == 0
    assert score.units == 11 + 1 + 21
    board = Board(tmp_path / "stations" / "plan" / "colony" / "board.jsonl")
    accepted = board.accepted_list()
    units = {event.get("unit") for event in accepted}
    assert {"outline_000", "outline_010", "title_logline", "scene_batch_000", "scene_batch_020"} <= units
    assert not any(str(unit).startswith("background_") for unit in units)
    assert "scene_00" not in units


def test_long_form_line_run_uses_sectioned_plan_and_samples_previews(tmp_path):
    from tests.unit.test_vector_line import fake_render, make_engine

    captured: dict = {}

    def render(props: dict, workspace: Path, output: Path) -> Path:
        captured["props"] = props
        return fake_render(props, workspace, output)

    llm = ScriptedLLM()
    engine = make_engine(tmp_path, render, llm_factory=lambda authenticated: llm)
    run = engine.create_run("vector", {"idea": LONG_IDEA, "duration_seconds": 1200})
    assert run.status == "awaiting_user"
    plan_rec = run.stations[0]
    assert plan_rec.colony and len(plan_rec.colony["units"]) == 33
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(station for station in run.stations if station.id == run.current)
        if rec.id == "storyboard":
            assert 0 < len(rec.previews) <= PREVIEW_MAX
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    assert run.status == "done"
    assert len(captured["props"]["shots"]) == 125
    assert captured["props"]["durationInFrames"] == 1200 * FPS


def test_render_segments_long_movies_and_joins_them(tmp_path, monkeypatch):
    calls: list[tuple[tuple[int, int] | None, str]] = []
    joined: list[list[Path]] = []

    def fake_default(props, workspace, output, frame_range=None):
        calls.append((frame_range, Path(output).name))
        Path(workspace).mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"part")
        return output

    def fake_concat(parts, output):
        assert all(part.exists() for part in parts)
        joined.append(list(parts))
        Path(output).parent.mkdir(parents=True, exist_ok=True)
        Path(output).write_bytes(b"full")
        return output

    monkeypatch.setattr(vector_line, "_default_render", fake_default)
    monkeypatch.setattr(vector_line, "_concat_videos", fake_concat)
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "2")
    output = tmp_path / "out" / "video.mp4"
    _render_segmented({"durationInFrames": 150}, tmp_path / "ws", output)
    assert [call[0] for call in calls] == [(0, 60), (60, 120), (120, 150)]
    assert [call[1] for call in calls] == ["segment_00.mp4", "segment_01.mp4", "segment_02.mp4"]
    assert len(joined) == 1
    assert [part.name for part in joined[0]] == ["segment_00.mp4", "segment_01.mp4", "segment_02.mp4"]
    assert output.read_bytes() == b"full"
    assert not any(part.exists() for part in joined[0])


def test_render_segments_keeps_short_videos_single_pass(tmp_path, monkeypatch):
    calls: list[tuple[int, int] | None] = []

    def fake_default(props, workspace, output, frame_range=None):
        calls.append(frame_range)
        Path(output).write_bytes(b"short")
        return output

    def fail_concat(parts, output):
        raise AssertionError("short videos must not go through concat")

    monkeypatch.setattr(vector_line, "_default_render", fake_default)
    monkeypatch.setattr(vector_line, "_concat_videos", fail_concat)
    monkeypatch.setenv("PVSE_RENDER_SEGMENT_SECONDS", "10")
    output = tmp_path / "video.mp4"
    _render_segmented({"durationInFrames": 300}, tmp_path / "ws", output)
    assert calls == [None]
    assert output.read_bytes() == b"short"


def test_sample_indices_and_contact_sheet_cap_long_projects(tmp_path):
    assert _sample_indices(5, 24) == [0, 1, 2, 3, 4]
    picked = _sample_indices(1080, 24)
    assert len(picked) == 24
    assert picked[0] == 0 and picked[-1] == 1079
    assert picked == sorted(set(picked))

    previews = []
    for index in range(30):
        rel = f"previews/preview_{index:02d}.svg"
        path = tmp_path / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
        previews.append(rel)
    titles = [f"Title {index}" for index in range(30)]
    sheet = _contact_sheet_svg(previews, titles, tmp_path, 1920, 1080)
    assert sheet.count("<image ") == CONTACT_SHEET_MAX
    assert "1. Title 0" in sheet
    assert "30. Title 29" in sheet
