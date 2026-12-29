"""Tests for per-platform recommendations and the platform brief fields."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from pvse.api.main import create_app
from pvse.line.runner import InputError, LineEngine
from pvse.production import platforms
from pvse.production.vector_line import QUESTIONS, VectorBrief, build_vector_line


def test_platform_options_cover_all_meta():
    ids = [row["id"] for row in platforms.platform_options()]
    assert ids == list(platforms.PLATFORMS)
    assert {"all", "youtube", "youtube_shorts", "tiktok", "instagram_reels", "facebook", "linkedin", "x"} <= set(ids)


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("tiktok", "tiktok"),
        ("Instagram", "instagram_reels"),
        ("youtube-shorts", "youtube_shorts"),
        ("Shorts", "youtube_shorts"),
        ("twitter", "x"),
        ("", "all"),
        (None, "all"),
    ],
)
def test_normalize_platform(value, expected):
    assert platforms.normalize_platform(value) == expected


def test_unknown_platform_is_rejected():
    with pytest.raises(ValueError, match="Unknown platform"):
        platforms.normalize_platform("myspace")


@pytest.mark.parametrize(
    ("platform", "aspect"),
    [("youtube", "16:9"), ("tiktok", "9:16"), ("youtube_shorts", "9:16"), ("instagram_reels", "9:16"), ("facebook", "1:1")],
)
def test_recommend_aspect_for_platform(platform, aspect):
    advice = platforms.recommend(platform, {"aspect": "16:9", "duration_seconds": 20})
    row = next(item for item in advice["suggestions"] if item["key"] == "aspect")
    assert row["recommended"] == aspect
    assert row["changes"] is (aspect != "16:9")


def test_tiktok_keeps_length_that_fits_the_line_and_gives_hook():
    advice = platforms.recommend("tiktok", {"aspect": "16:9", "duration_seconds": 90}, min_duration=8, max_duration=180)
    assert advice["recommended"] == {"aspect": "9:16", "duration_seconds": 90.0}
    assert advice["changes_any"] is True
    duration = next(item for item in advice["suggestions"] if item["key"] == "duration_seconds")
    assert duration["changes"] is False
    assert "Keep your 90 s length" in duration["reason"]
    hook = next(item for item in advice["suggestions"] if item["key"] == "hook")
    assert "3" in hook["recommended"] and hook["changes"] is True


def test_long_form_duration_inside_line_bounds_is_not_shrunk():
    tiktok = platforms.recommend("tiktok", {"aspect": "16:9", "duration_seconds": 10800}, min_duration=8, max_duration=10800)
    assert tiktok["recommended"] == {"aspect": "9:16", "duration_seconds": 10800.0}
    duration = next(item for item in tiktok["suggestions"] if item["key"] == "duration_seconds")
    assert duration["changes"] is False
    youtube = platforms.recommend("youtube", {"aspect": "16:9", "duration_seconds": 10800}, min_duration=8, max_duration=10800)
    assert youtube["recommended"]["duration_seconds"] == 10800.0
    assert youtube["changes_any"] is False


def test_duration_outside_line_bounds_is_clamped_to_the_line():
    too_short = platforms.recommend("tiktok", {"duration_seconds": 5}, min_duration=8, max_duration=180)
    assert too_short["recommended"]["duration_seconds"] == 8.0
    too_long = platforms.recommend("tiktok", {"duration_seconds": 20000}, min_duration=8, max_duration=10800)
    assert too_long["recommended"]["duration_seconds"] == 10800.0
    row = next(item for item in too_long["suggestions"] if item["key"] == "duration_seconds")
    assert row["changes"] is True
    assert "shorten to 10800 s" in row["reason"]


def test_missing_duration_uses_platform_max_within_line_bounds():
    advice = platforms.recommend("tiktok", {"aspect": "16:9"}, min_duration=8, max_duration=10800)
    assert advice["recommended"]["duration_seconds"] == 60.0
    row = next(item for item in advice["suggestions"] if item["key"] == "duration_seconds")
    assert row["changes"] is True


def test_youtube_keeps_matching_brief_and_all_never_forces_a_ratio():
    youtube = platforms.recommend("youtube", {"aspect": "16:9", "duration_seconds": 90})
    assert youtube["changes_any"] is False
    everything = platforms.recommend("all", {"aspect": "9:16", "duration_seconds": 30})
    assert everything["changes_any"] is False
    aspect = next(item for item in everything["suggestions"] if item["key"] == "aspect")
    assert aspect["recommended"] == "9:16"


def test_line_without_aspect_gets_no_aspect_suggestion():
    advice = platforms.recommend("tiktok", {"duration_seconds": 90}, min_duration=10, max_duration=120, supports_aspect=False)
    assert all(item["key"] != "aspect" for item in advice["suggestions"])
    assert advice["recommended"]["duration_seconds"] == 90.0
    assert advice["changes_any"] is False


def test_accept_applies_recommendations_and_records_guidance():
    brief, advice = platforms.apply_choice(
        {"platform": "tiktok", "accept_platform_advice": True, "aspect": "16:9", "duration_seconds": 90, "answers": {"style_note": "bold"}},
        min_duration=8,
        max_duration=180,
    )
    assert brief["aspect"] == "9:16"
    assert brief["duration_seconds"] == 90.0
    assert brief["answers"]["platform"] == "tiktok"
    assert brief["answers"]["platform_advice"] == "accepted"
    assert brief["answers"]["style_note"] == "bold"
    guidance = brief["answers"]["platform_guidance"]
    assert guidance["aspect"] == "9:16"
    assert guidance["duration_seconds"] == 90.0
    assert "3" in guidance["hook"]
    assert advice["label"] == "TikTok"


def test_decline_leaves_brief_untouched():
    brief, _ = platforms.apply_choice(
        {"platform": "tiktok", "accept_platform_advice": False, "aspect": "16:9", "duration_seconds": 90},
        min_duration=8,
        max_duration=180,
    )
    assert brief["aspect"] == "16:9"
    assert brief["duration_seconds"] == 90
    assert brief["answers"] == {"platform": "tiktok", "platform_advice": "declined"}


def _engine(tmp_path) -> LineEngine:
    line = build_vector_line(render_fn=lambda *args, **kwargs: {"path": str(tmp_path / "out.mp4"), "duration_seconds": 1.0})
    return LineEngine(tmp_path / "runs", {line.id: line})


def test_run_creation_applies_accepted_platform_advice(tmp_path):
    engine = _engine(tmp_path)
    run = engine.create_run(
        "vector",
        {"idea": "Why the sky is blue", "duration_seconds": 90, "aspect": "16:9", "platform": "tiktok", "accept_platform_advice": True},
    )
    assert run.brief["aspect"] == "9:16"
    assert run.brief["duration_seconds"] == 90.0
    assert run.answers["platform_advice"] == "accepted"
    assert run.answers["platform_guidance"]["platform"] == "TikTok"
    assert run.answers["platform_guidance"]["aspect"] == "9:16"


def test_run_creation_respects_declined_platform_advice(tmp_path):
    engine = _engine(tmp_path)
    run = engine.create_run(
        "vector",
        {"idea": "Why the sky is blue", "duration_seconds": 90, "aspect": "16:9", "platform": "tiktok", "accept_platform_advice": "no"},
    )
    assert run.brief["aspect"] == "16:9"
    assert run.brief["duration_seconds"] == 90
    assert run.answers == {"platform": "tiktok", "platform_advice": "declined"}


def test_run_creation_rejects_unknown_platform(tmp_path):
    engine = _engine(tmp_path)
    with pytest.raises(InputError) as caught:
        engine.create_run("vector", {"idea": "Why the sky is blue", "platform": "myspace"})
    assert caught.value.issues[0].field == "platform"


def test_platform_questions_present_in_vector_brief():
    keys = {q["key"] for layer in QUESTIONS for q in layer["questions"]}
    assert {"platform", "accept_platform_advice"} <= keys
    brief = VectorBrief(idea="Why the sky is blue", platform="tiktok", accept_platform_advice=True)
    assert brief.platform == "tiktok"


def test_platform_api_lists_and_recommends(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    import pvse.config

    pvse.config.reset_settings()
    client = TestClient(create_app())
    listed = client.get("/api/v1/platforms")
    assert listed.status_code == 200
    assert any(row["id"] == "youtube_shorts" for row in listed.json()["platforms"])

    response = client.post("/api/v1/platforms/recommend", json={"platform": "tiktok", "line": "vector", "brief": {"duration_seconds": 90}})
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["recommended"]["aspect"] == "9:16"
    assert body["recommended"]["duration_seconds"] == 90.0

    feature = client.post(
        "/api/v1/platforms/recommend",
        json={"platform": "tiktok", "line": "vector", "brief": {"aspect": "16:9", "duration_seconds": 10800}},
    )
    assert feature.status_code == 200, feature.text
    assert feature.json()["recommended"] == {"aspect": "9:16", "duration_seconds": 10800.0}

    building = client.post("/api/v1/platforms/recommend", json={"platform": "tiktok", "line": "building", "brief": {"duration_seconds": 90}})
    assert building.status_code == 200
    assert all(item["key"] != "aspect" for item in building.json()["suggestions"])

    bad = client.post("/api/v1/platforms/recommend", json={"platform": "myspace", "line": "vector"})
    assert bad.status_code == 400
