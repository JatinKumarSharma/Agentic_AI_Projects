from pvse.line.runner import LineEngine
from pvse.studio3d.line import CharacterBrief, check_character_brief, build_character_line


def test_character_line_end_to_end(tmp_path):
    calls = {"n": 0}

    def fake_render(defn, clip, out_dir, view):
        calls["n"] += 1
        assert view == "three_quarter"
        assert clip.id == "wave"
        out_dir.mkdir(parents=True, exist_ok=True)
        video = out_dir / "video.mp4"
        video.write_bytes(b"fake-mp4" * 100)
        return video

    line = build_character_line(fake_render)
    engine = LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=None)
    run = engine.create_run(
        "character",
        {"name": "Guide", "animation": "wave", "duration_seconds": 2.0, "view": "three_quarter"},
    )
    assert run.status == "awaiting_user"
    assert run.current == "plan"
    seen = []
    for _ in range(8):
        if run.status != "awaiting_user" or not run.current:
            break
        rec = next(r for r in run.stations if r.id == run.current)
        seen.append(rec.id)
        run = engine.decide(run.id, rec.id, "approve", token=rec.decision_token)
    assert seen == ["plan", "stills"]
    assert run.status == "done"
    assert calls["n"] == 1
    assert [rec.state for rec in run.stations] == ["passed"] * 4

    stills = engine.get_artifact(run.id, "stills")
    assert stills["views"] == ["front", "three_quarter"]
    assert len(stills["stills"]) == 2
    for rel in stills["stills"]:
        assert (engine.store.run_dir(run.id) / rel).stat().st_size > 1000
    render = engine.get_artifact(run.id, "render")
    assert render["frames"] == 24
    assert render["fps"] == 12
    assert render["expected_duration_seconds"] == 2.0
    assert (engine.store.run_dir(run.id) / render["video_rel"]).exists()
    verify = engine.get_artifact(run.id, "verify")
    assert verify["passed"] is True


def test_character_plan_uses_fallback_look(tmp_path):
    line = build_character_line(lambda defn, clip, out, view: out)
    engine = LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=None)
    run = engine.create_run("character", {"name": "Guide"})
    assert run.stations[0].source == "fallback"
    assert run.stations[0].state == "needs_review"
    assert run.current == "plan"


def test_character_brief_checks():
    issues = check_character_brief(CharacterBrief())
    assert issues == []
    bad = CharacterBrief(
        name="  ",
        height_m=3.0,
        animation="fly",
        view="top",
        duration_seconds=0.5,
        fps=60,
        skin_color="blue",
    )
    codes = {issue.code for issue in check_character_brief(bad)}
    assert codes == {"name", "height", "animation", "view", "duration", "fps", "color"}


def test_character_line_rejects_bad_brief(tmp_path):
    line = build_character_line(lambda defn, clip, out, view: out)
    engine = LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=None)
    run = engine.create_run("character", {"height_m": 3.0})
    assert run.status == "failed"
    failed = run.stations[0]
    assert any(issue.code == "height" for issue in failed.issues)
