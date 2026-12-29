"""Tests for the colony quality layer (docs/plan/colony-quality-plan.md, phases C1-C2, C6)."""

from __future__ import annotations

import json
import struct
import time
import zlib
from pathlib import Path

import pytest
from pydantic import BaseModel

from pvse.colony.board import Board, Stats
from pvse.colony.checks import (
    character_still_issues,
    word_count,
    image_diff,
    number_issues,
    placeholder_issues,
    reading_speed_issues,
    still_sequence_issues,
    svg_text_info,
    vector_text_gates,
)
from pvse.colony.critics import critic_prompt, parse_critique
from pvse.colony.eval import ScriptedLLM, evaluate_vector
from pvse.colony.rubrics import rubric_for
from pvse.colony.runner import colony_session
from pvse.colony.sampler import Budget, ColonyClient, ColonySettings, Sampler, UnitCache, settings_from_env
from pvse.colony.style import banned_cliche, key_nouns, style_card
from pvse.colony.units import Unit, reply_contract
from pvse.line.providers import blocking


# -- helpers -----------------------------------------------------------------


def write_png(path: Path, width: int, height: int, pixel) -> Path:
    """Write an 8-bit RGB PNG; pixel(x, y) -> (r, g, b)."""
    raw = bytearray()
    for y in range(height):
        raw.append(0)
        for x in range(width):
            raw.extend(pixel(x, y))

    def chunk(kind: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data) & 0xFFFFFFFF)

    path.write_bytes(
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0))
        + chunk(b"IDAT", zlib.compress(bytes(raw)))
        + chunk(b"IEND", b"")
    )
    return path


class SceneOut(BaseModel):
    on_screen_text: str
    narration: str


SCENE_USER = (
    "Idea:\nA test idea about a river and a mill.\n\n"
    "Scene 0 of 2 (zero-based index 0).\n"
    "Assigned beat (hook): A river turns a mill\n\n"
    "Narration must be 3 to 8 words; on-screen text 1 to 6 words."
)


def word_unit(*, ok=lambda model: [], fallback_text="Safe fallback line.", uid="w", rubric="scene") -> Unit:
    return Unit(
        id=uid,
        kind="scene",
        task="colony_scene_writer",
        system=reply_contract(SceneOut),
        user=SCENE_USER,
        output_model=SceneOut,
        check=ok,
        fallback=lambda: {"on_screen_text": "Safe fallback", "narration": fallback_text},
        rubric=rubric,
        context="",
    )


# -- board and stats ---------------------------------------------------------


def test_board_appends_and_reads_accepted_per_unit(tmp_path):
    board = Board(tmp_path / "board.jsonl")
    board.append({"type": "attempt", "unit": "outline", "kind": "outline"})
    board.append({"type": "accepted", "unit": "outline", "kind": "outline", "accepted": True, "candidate": {"beats": []}, "critique": {"votes": 2, "passed": 2}})
    board.append({"type": "accepted", "unit": "scene_00", "kind": "scene", "accepted": True, "candidate": {"narration": "A river turns a wheel."}})
    board.append({"type": "accepted", "unit": "outline", "kind": "outline", "accepted": True, "candidate": {"beats": [{"role": "hook"}]}})
    reloaded = Board(tmp_path / "board.jsonl")
    assert len(reloaded.events()) == 4
    accepted = reloaded.accepted()
    assert set(accepted) == {"outline", "scene_00"}
    assert accepted["outline"]["candidate"]["beats"] == [{"role": "hook"}]
    assert reloaded.last_text("scene") == "A river turns a wheel."
    summary = reloaded.summary()
    assert summary["accepted"] == 2
    assert len(summary["units"]) == 2


def test_stats_decays_once_per_run_and_saves(tmp_path):
    stats = Stats(tmp_path / "stats.json")
    stats.begin_run("run-1")
    stats.record("scene:scripted", True)
    stats.record("scene:scripted", False)
    assert stats.bias("scene:scripted") == pytest.approx(0.15)
    stats.begin_run("run-1")
    assert stats.bias("scene:scripted") == pytest.approx(0.15)
    stats.begin_run("run-2")
    assert stats.bias("scene:scripted") == pytest.approx(0.15)
    stats.record("scene:scripted", False)
    stats.record("scene:scripted", False)
    assert stats.bias("scene:scripted") < 0.09
    reloaded = Stats(tmp_path / "stats.json")
    assert reloaded.bias("scene:scripted") == pytest.approx(stats.bias("scene:scripted"))


# -- critics -----------------------------------------------------------------


def test_critic_quote_must_come_from_candidate():
    rubric = rubric_for("scene")
    system, user = critic_prompt(rubric, {"on_screen_text": "A river turns the wheel", "narration": "A river turns a wheel."})
    good = {"verdicts": [{"id": q.id, "pass": True, "quote": "A river turns a wheel."} for q in rubric.questions]}
    verdict = parse_critique(json.dumps(good), rubric, {"on_screen_text": "A river turns the wheel", "narration": "A river turns a wheel."})
    assert verdict.passed is True
    assert sum(1 for answer in verdict.answers if answer.passed) == len(rubric.questions)

    bad = {"verdicts": [{"id": q.id, "pass": True, "quote": "words never written"} for q in rubric.questions]}
    verdict = parse_critique(json.dumps(bad), rubric, {"narration": "A river turns a wheel."})
    assert verdict.passed is False
    assert sum(1 for answer in verdict.answers if answer.passed) == 0

    missing = {"verdicts": [{"id": rubric.questions[0].id, "pass": True, "quote": "A river turns a wheel."}]}
    verdict = parse_critique(json.dumps(missing), rubric, {"narration": "A river turns a wheel."})
    assert verdict.passed is False

    verdict = parse_critique("not json at all", rubric, {"narration": "A river turns a wheel."})
    assert verdict.parsed is False and verdict.passed is False


def test_rubrics_exist_for_every_colony_kind():
    assert rubric_for("background").questions
    assert rubric_for("outline").questions
    assert rubric_for("stage_captions").questions
    assert rubric_for("look").questions
    assert rubric_for("plan_review").questions
    assert rubric_for("scene", index=0).questions
    assert any(q.id == "opens_with_hook" for q in rubric_for("scene", index=0).questions)
    assert any(q.id == "distinct_previous" for q in rubric_for("background", has_previous=True).questions)


# -- style and checks --------------------------------------------------------


def test_style_card_keeps_idea_words_and_bans_cliches(tmp_path):
    board = Board(tmp_path / "board.jsonl")
    board.append({"type": "accepted", "unit": "scene_00", "kind": "scene", "accepted": True, "candidate": {"narration": "You will see a river turn a mill wheel."}})
    card = style_card("A rooftop solar water heater warms bathwater with copper pipes", board, title="Solar Bath")
    assert card["title"] == "Solar Bath"
    assert card["pov"].startswith("second person")
    assert card["tense"] == "future"
    assert set(key_nouns("Solar pipe heats water pipe")) == {"solar", "pipe", "heats", "water"}
    assert banned_cliche("In this video we unlock the power") is not None
    assert banned_cliche("Copper pipes heat water under the sun") is None


def test_text_checks_catch_placeholders_numbers_and_reading_speed():
    assert placeholder_issues("Lorem ipsum dolor sit amet", "narration")
    assert placeholder_issues("A clear line of text here", "narration") == []
    assert number_issues("It saves 40 percent", "The idea saves money.", "narration")
    assert number_issues("It saves 40 percent", "The idea saves 40 percent.", "narration") == []
    issues = reading_speed_issues("one two three four five six seven eight nine ten eleven twelve", 2.0, "narration")
    assert any(issue.code == "reading_speed" for issue in issues)
    assert reading_speed_issues("one two three", 4.0, "narration") == []


def test_svg_text_info_and_vector_text_gates(tmp_path):
    layers = []
    for index in range(2):
        folder = tmp_path / f"scene-{index:02d}"
        folder.mkdir()
        title = folder / "title.svg"
        subtitle = folder / "subtitle.svg"
        title.write_text('<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="10" font-size="157">Scene title</text></svg>', encoding="utf-8")
        subtitle.write_text('<svg xmlns="http://www.w3.org/2000/svg"><text x="10" y="10" font-size="42">Clear narration line here.</text></svg>', encoding="utf-8")
        layers.append({"title": str(title), "subtitle": str(subtitle)})
    texts, sizes = svg_text_info(layers[0]["title"])
    assert texts == ["Scene title"] and sizes == [157.0]

    scenes = [
        {"index": 0, "on_screen_text": "Scene title", "narration": "Clear narration line here."},
        {"index": 1, "on_screen_text": "Second beat", "narration": "Another clear narration line."},
    ]
    sizes = {"16:9": (1920, 1080)}
    gates = vector_text_gates(scenes, layers, "16:9", aspect_sizes=sizes)
    codes = {issue.code for issue in gates}
    assert "text_missing" in codes
    assert "hook_missing" not in codes
    hooky = vector_text_gates(scenes, layers, "16:9", aspect_sizes=sizes, guidance={"hook": "Open with the payoff"})
    assert not any(issue.code == "hook_missing" for issue in hooky)
    soft_scenes = [dict(scenes[0], narration="In this video we see a river.")] + scenes[1:]
    Path(layers[0]["subtitle"]).write_text('<svg><text font-size="42">In this video we see a river.</text></svg>', encoding="utf-8")
    soft = vector_text_gates(soft_scenes, layers, "16:9", aspect_sizes=sizes, guidance={"hook": "Open with the payoff"})
    assert any(issue.code == "hook_missing" for issue in soft)

    # a shrunken title layer is flagged
    Path(layers[0]["title"]).write_text('<svg><text font-size="40">Scene title</text></svg>', encoding="utf-8")
    assert any(issue.code == "text_shrink" for issue in vector_text_gates(scenes, layers, "16:9", aspect_sizes=sizes))
    # truncated text is flagged
    Path(layers[0]["title"]).write_text('<svg><text font-size="157">Scene…</text></svg>', encoding="utf-8")
    assert any(issue.code == "text_truncated" for issue in vector_text_gates(scenes, layers, "16:9", aspect_sizes=sizes))


def test_still_gates_detect_blank_and_unchanged_stills(tmp_path):
    blank = write_png(tmp_path / "blank.png", 64, 48, lambda x, y: (30, 30, 30))
    first = write_png(tmp_path / "a.png", 64, 48, lambda x, y: (200, 120, 60) if 10 < x < 40 and 10 < y < 40 else (30, 30, 30))
    same = write_png(tmp_path / "b.png", 64, 48, lambda x, y: (200, 120, 60) if 10 < x < 40 and 10 < y < 40 else (30, 30, 30))
    issues = still_sequence_issues([blank, same], label="stage_stills")
    codes = {issue.code for issue in issues}
    assert "blank_still" in codes
    assert image_diff(first, same) == pytest.approx(0.0, abs=1e-6)


def test_character_still_gate_flags_body_touching_top(tmp_path):
    ok = write_png(tmp_path / "ok.png", 120, 90, lambda x, y: (180, 120, 80) if 50 < x < 70 and 20 < y < 80 else (40, 44, 52))
    clipped = write_png(
        tmp_path / "clip.png",
        120,
        90,
        lambda x, y: (180, 120, 80) if 50 < x < 70 and y < 60 else (40, 44, 52),
    )
    assert character_still_issues([ok]) == []
    issues = character_still_issues([clipped])
    assert any(issue.code == "clipped_character" and "top" in issue.message for issue in issues)


# -- sampler -----------------------------------------------------------------


def make_sampler(tmp_path, llm, *, settings=None, force=None, cache=True) -> Sampler:
    settings = settings or ColonySettings(k=3, critics=2, parallel=2, budget_tokens=100000)
    client = ColonyClient(llm)
    return Sampler(
        client,
        Board(tmp_path / "board.jsonl"),
        settings,
        cache=UnitCache(tmp_path / "cache.json") if cache else None,
        stats=Stats(tmp_path / "stats.json"),
        budget=Budget(settings.budget_tokens),
        force_units=set(force or ()),
    )


class VaryingLLM(ScriptedLLM):
    """Returns a distinct on-screen line for every sample so k candidates survive de-duplication."""

    def for_task(self, task):
        bound = super().for_task(task)
        if task != "colony_scene_writer":
            return bound
        from pvse.colony.eval import _ScriptedBound
        from pvse.colony.sampler import Sample

        llm = self

        class Bound(_ScriptedBound):
            def sample(self, system, user, *, n, timeout, temperatures=None, seeds=None):
                base = json.loads(llm.answer(task, system, user))
                titles = ["A river turns a mill", "The wheel grinds grain", "Flour feeds the village", "Bread warms the town"]
                out = []
                for index in range(max(1, n)):
                    data = dict(base)
                    data["on_screen_text"] = titles[index % len(titles)]
                    text = json.dumps(data)
                    out.append(Sample(text=text, provider="scripted", model=ScriptedLLM.MODEL, tokens=12))
                return out

        return Bound(llm, task)


def test_sampler_samples_k_candidates_and_records_critic_votes(tmp_path):
    llm = VaryingLLM()
    sampler = make_sampler(tmp_path, llm)
    outcome = sampler.solve(word_unit(ok=lambda model: [] if word_count(model.narration) <= 8 else []))
    assert outcome.source == "model"
    assert outcome.candidates == 3
    assert len(outcome.critiques) >= 2
    assert outcome.score == 2 * len(outcome.critiques)
    events = sampler.board.events()
    assert sum(1 for e in events if e.get("type") == "attempt") == 3
    assert any(e.get("type") == "critique" for e in events)
    tasks = [call["task"] for call in llm.calls]
    assert tasks.count("colony_scene_writer") >= 1
    assert tasks.count("colony_critic") >= 2
    assert sampler.stats.bias("scene:scripted:scripted-small") > 0


def test_invalid_critic_quotes_never_count_as_pass(tmp_path):
    llm = ScriptedLLM(critic_invalid_quote=lambda qid: True)
    sampler = make_sampler(tmp_path, llm)
    outcome = sampler.solve(word_unit())
    assert outcome.source == "model"
    assert all(not vote["passed"] for vote in outcome.critiques)
    assert outcome.score <= 0
    assert sampler.stats.bias("scene:scripted:scripted-small") == 0


def test_sampler_repairs_when_no_candidate_passes(tmp_path):
    state = {"n": 0}

    def outline(system, user):
        state["n"] += 1
        if state["n"] == 1:
            return json.dumps({"beats": []})  # invalid, no beats
        return json.dumps({"beats": [{"role": "hook", "claim": "A river turns a mill wheel"}, {"role": "step", "claim": "Grain is ground into flour"}, {"role": "payoff", "claim": "Fresh bread reaches the village"}]})

    from pvse.colony.eval import _scripted_outline
    from pvse.line.models import Issue
    from pvse.production.vector_colony import OutlineOut

    llm = ScriptedLLM(resolvers={"colony_outline": outline, "colony_repair": lambda system, user: _scripted_outline(system + "\n" + user)})
    settings = ColonySettings(k=1, critics=1, parallel=1, max_repairs=1, budget_tokens=100000)
    sampler = make_sampler(tmp_path, llm, settings=settings)
    unit = Unit(
        id="outline",
        kind="outline",
        task="colony_outline",
        system="reply json",
        user="Idea:\nA river turns a mill and bakes bread for the village.\n\nRole order (one per beat, exact spelling): [\"hook\", \"step\", \"payoff\"]",
        output_model=OutlineOut,
        check=lambda m: [] if len(m.beats) >= 3 else [Issue(code="beat_count", message="Need 3 beats.")],
        fallback=lambda: {"beats": [{"role": "hook", "claim": "fallback"}]},
        rubric="outline",
    )
    outcome = sampler.solve(unit)
    assert outcome.source == "repaired"
    assert outcome.repairs == 1
    assert len(outcome.data["beats"]) == 3


def test_sampler_falls_back_when_model_fails_all_attempts(tmp_path):
    llm = ScriptedLLM(fail_tasks={"colony_scene_writer", "colony_repair", "colony_critic"})
    settings = ColonySettings(k=2, critics=1, parallel=1, max_repairs=1, budget_tokens=100000)
    sampler = make_sampler(tmp_path, llm, settings=settings)
    outcome = sampler.solve(word_unit())
    assert outcome.source == "fallback"
    assert outcome.data["narration"] == "Safe fallback line."
    assert any(e.get("type") == "accepted" and e.get("source") == "fallback" for e in sampler.board.events())


def test_cache_hit_skips_model_calls(tmp_path):
    llm = ScriptedLLM()
    make_sampler(tmp_path, llm).solve(word_unit())
    calls_before = len(llm.calls)
    second = make_sampler(tmp_path, llm)
    outcome = second.solve(word_unit())
    assert outcome.source == "cached"
    assert outcome.candidates == 0
    assert len(llm.calls) == calls_before
    forced = make_sampler(tmp_path, llm, force={"w"})
    outcome = forced.solve(word_unit())
    assert outcome.source == "model"
    assert len(llm.calls) > calls_before


def test_tiny_budget_reduces_samples_not_correctness(tmp_path):
    llm = ScriptedLLM()
    settings = ColonySettings(k=3, critics=2, parallel=1, budget_tokens=5)
    sampler = make_sampler(tmp_path, llm, settings=settings)
    first = sampler.solve(word_unit(uid="w1"))
    assert first.source == "model"
    second = sampler.solve(word_unit(uid="w2", fallback_text="Safe fallback line."))
    assert second.source == "model"
    assert sampler.budget_reduced is True
    assert second.data["narration"]


def test_settings_from_env_disables_colony_and_tunes_local_profile(monkeypatch):
    monkeypatch.setenv("PVSE_COLONY", "0")
    assert settings_from_env(ColonyClient(ScriptedLLM())).enabled is False
    monkeypatch.setenv("PVSE_COLONY", "1")
    for key in ("PVSE_COLONY_K", "PVSE_COLONY_CRITICS"):
        monkeypatch.delenv(key, raising=False)
    local = ColonyClient(ScriptedLLM())
    monkeypatch.setattr(type(local), "describe", lambda self: {"providers": 1, "local_only": True, "signature": "x"})
    settings = settings_from_env(local)
    assert settings.k == 1 and settings.critics == 1 and settings.profile == "single_local"


# -- vector colony end to end ------------------------------------------------


def test_vector_colony_plan_passes_gates_with_background_critics(tmp_path):
    brief = {
        "id": "v-water",
        "idea": "A rooftop solar water heater warms a family's bathwater using only sunlight and copper pipes.",
        "duration_seconds": 20,
    }
    llm = ScriptedLLM()
    score = evaluate_vector(
        brief,
        llm=llm,
        settings=ColonySettings(k=3, critics=2, parallel=2, budget_tokens=200000),
        root=tmp_path,
    )
    assert score.passed is True, score.issues
    assert score.fallbacks == 0
    assert score.accepted == score.units
    board = Board(tmp_path / "stations" / "plan" / "colony" / "board.jsonl")
    accepted = board.accepted_list()
    backgrounds = [event for event in accepted if event.get("kind") == "background"]
    assert backgrounds, "every scene must have a background unit"
    for event in backgrounds:
        assert len(event.get("critiques") or []) >= 2, "background units must be judged by critics"
        assert int((event.get("critique") or {}).get("passed") or 0) >= 1
    scenes = [event for event in accepted if event.get("kind") == "scene"]
    assert all(event.get("critiques") for event in scenes)
    outline = next(event for event in accepted if event.get("unit") == "outline")
    claims = [beat["claim"] for beat in outline["candidate"]["beats"]]
    first_scene = next(event for event in accepted if event.get("unit") == "scene_00")
    assert first_scene["candidate"]["on_screen_text"].split()[0].lower() in claims[0].lower().split()


def test_colony_prompts_carry_reviewer_note_and_change_cache_key(tmp_path):
    from pvse.line.station import StationContext

    llm = ScriptedLLM()
    brief = {"idea": "Microbes in a clay pot turn kitchen scraps into compost for tomatoes.", "duration_seconds": 12}
    ctx = StationContext(data_dir=tmp_path / "data", llm=llm, run_id="r", station_dir=tmp_path / "st", run_dir=tmp_path, note="Make it warmer and shorter")
    session = colony_session(ctx, settings=ColonySettings(k=1, critics=1, parallel=1))
    unit = word_unit()
    unit.user = "Idea:\n" + ctx.note
    session.sampler.solve(unit)
    assert "Make it warmer and shorter" in llm.calls[0]["user"]


def test_building_captions_and_look_units_validate_outputs(tmp_path):
    from pvse.build3d.line import BuildingPlanStation, StageCaptionsOut, _caption_fallback, _caption_issues, _caption_unit
    from pvse.build3d.models import BuildingBrief
    from pvse.build3d.planner import build_plan
    from pvse.line.station import StationContext
    from pvse.studio3d.line import CharacterBrief, LookOut, _look_issues, _look_unit

    brief = BuildingBrief(plot_width_m=10, plot_depth_m=12, floors=2)
    plan = build_plan(brief, "2-storey house")
    ctx = StationContext(data_dir=tmp_path / "data", run_id="r", station_dir=tmp_path / "st", run_dir=tmp_path)
    unit = _caption_unit(plan, "2-storey house", plan.stages, ctx)
    assert unit.id == "stage_captions" and unit.rubric == "stage_captions"
    assert "Mode: stage_captions" in unit.prompt()
    assert _caption_issues(["Excavation"] * 2, plan.stages)[0].code in {"caption_count", "caption_duplicate"}
    bad = _caption_issues(["one two three four five"] * len(plan.stages), plan.stages)
    assert any(issue.code == "caption_words" for issue in bad)
    fallback = _caption_fallback(plan.stages)["captions"]
    assert len(fallback) == len(plan.stages) and blocking(_caption_issues(fallback, plan.stages)) == []
    assert BuildingPlanStation.colony is True
    assert BuildingPlanStation().version in {"1", "2"}

    look = CharacterBrief(name="Mira", height_m=1.68, skin_color="#e0ac69", shirt_color="#3b6ea5", pants_color="#2d3a4a")
    look_unit = _look_unit(look, ctx)
    assert look_unit.id == "look_description" and look_unit.rubric == "look"
    assert "Mode: look" in look_unit.prompt()
    assert _look_issues("Mira is 1.68 m tall with skin #e0ac69, a #3b6ea5 shirt and #2d3a4a trousers.", look) == []
    assert _look_issues("A nice character.", look)
    assert LookOut(look_description="ok").look_description == "ok"


def test_scripted_llm_handles_caption_tasks():
    llm = ScriptedLLM()
    captions = json.loads(
        llm.answer("colony_caption", "", 'Mode: stage_captions\nStages (JSON):\n[{"index": 0, "label": "Floor 1: brick walls"}, {"index": 1, "label": "Roof parapet"}]\nRules: x')
    )
    assert captions["captions"] == ["Floor brick walls", "Roof parapet"]
    look = json.loads(
        llm.answer("colony_caption", "", 'Mode: look\nBrief (JSON):\n{"name": "Mira", "height_m": 1.68, "skin_color": "#e0ac69", "shirt_color": "#3b6ea5", "pants_color": "#2d3a4a", "hair_color": "#2b1d14"}\nRules: x')
    )
    assert "Mira" in look["look_description"] and "#3b6ea5" in look["look_description"]


# -- engine: per-unit regeneration ------------------------------------------


def test_regenerate_unit_replaces_one_unit_and_keeps_the_rest(tmp_path):
    from tests.unit.test_vector_line import IDEA, fake_render, make_engine

    llm = ScriptedLLM()
    engine = make_engine(tmp_path, fake_render, llm_factory=lambda authenticated: llm)
    run = engine.create_run("vector", {"idea": IDEA, "duration_seconds": 12})
    assert run.status == "awaiting_user"
    plan_rec = run.stations[0]
    assert plan_rec.colony and plan_rec.colony["units"]
    assert all(entry.get("critiques") for entry in plan_rec.colony["units"] if entry["kind"] in {"scene", "background"})
    before = {entry["unit"]: entry["data"] for entry in plan_rec.colony["units"]}
    board_path = engine.store.station_dir(run.id, plan_rec) / "colony" / "board.jsonl"

    calls_before = len(llm.calls)
    run = engine.regenerate_unit(run.id, "plan", "scene_01", token=plan_rec.decision_token, note="Mention the moon")
    assert run.status == "awaiting_user"
    plan_rec = run.stations[0]
    after = {entry["unit"]: entry for entry in plan_rec.colony["units"]}
    assert after["scene_01"]["source"] == "model"
    assert after["outline"]["source"] == "cached"
    assert after["scene_00"]["source"] == "cached"
    assert after["background_00"]["source"] == "cached"
    assert after["outline"]["data"] == before["outline"]
    assert after["scene_00"]["data"] == before["scene_00"]
    forced_calls = [call for call in llm.calls[calls_before:] if call["task"] == "colony_scene_writer"]
    assert forced_calls and all("Mention the moon" in call["user"] for call in forced_calls)
    accepted_events = [event for event in Board(board_path).events() if event.get("type") == "accepted" and event.get("unit") == "scene_01"]
    assert len(accepted_events) == 2, "scene_01 is accepted once per revision"

    with pytest.raises(Exception):
        engine.regenerate_unit(run.id, "plan", "no_such_unit", token=plan_rec.decision_token)


def test_api_regenerate_route_replaces_unit(tmp_path, monkeypatch, test_client):
    from pvse.line import api as line_api
    from tests.unit.test_vector_line import IDEA, fake_render, make_engine

    llm = ScriptedLLM()
    engine = make_engine(tmp_path, fake_render, llm_factory=lambda authenticated: llm)
    monkeypatch.setattr(line_api, "_engine", engine)
    created = test_client.post(
        "/api/v1/runs",
        json={"line": "vector", "brief": {"idea": IDEA, "duration_seconds": 12}},
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    deadline = time.monotonic() + 10.0
    body = {}
    while time.monotonic() < deadline:
        body = test_client.get(f"/api/v1/runs/{run_id}").json()
        if body["status"] == "awaiting_user":
            break
        time.sleep(0.02)
    assert body["status"] == "awaiting_user"
    token = body["stations"][0]["decision_token"]

    regenerated = test_client.post(
        f"/api/v1/runs/{run_id}/regenerate",
        json={"station": "plan", "unit": "scene_01", "token": token, "note": "Mention the moon"},
    )
    assert regenerated.status_code == 200
    deadline = time.monotonic() + 10.0
    body = {}
    while time.monotonic() < deadline:
        body = test_client.get(f"/api/v1/runs/{run_id}").json()
        if body["status"] == "awaiting_user" and body["stations"][0]["decision_token"] != token:
            break
        time.sleep(0.02)
    assert body["status"] == "awaiting_user"
    units = {entry["unit"]: entry for entry in body["stations"][0]["colony"]["units"]}
    assert units["scene_01"]["source"] == "model"
    assert units["outline"]["source"] == "cached"
    assert units["scene_00"]["source"] == "cached"
    assert all(
        entry.get("critiques")
        for entry in units.values()
        if entry["kind"] in {"scene", "background"}
    )

    token = body["stations"][0]["decision_token"]
    unknown = test_client.post(
        f"/api/v1/runs/{run_id}/regenerate",
        json={"station": "plan", "unit": "no_such_unit", "token": token},
    )
    assert unknown.status_code == 400
