"""Golden brief fixture, scripted colony evaluation and blind comparison (phases C0, C5)."""

from __future__ import annotations

import csv
import json
from pathlib import Path

from pvse.build3d.models import BuildingBrief
from pvse.colony.eval import evaluate_fixture, load_fixture, render_report
from pvse.production.vector_line import VectorBrief
from pvse.studio3d.line import CharacterBrief

FIXTURE = Path(__file__).resolve().parents[1] / "fixtures" / "golden_briefs.json"


def test_golden_briefs_match_brief_models():
    fixture = load_fixture(FIXTURE)
    assert {line: len(items) for line, items in fixture.items()} == {"vector": 25, "building": 10, "character": 10}
    ids = [brief["id"] for items in fixture.values() for brief in items]
    assert len(ids) == len(set(ids))
    for brief in fixture["vector"]:
        VectorBrief(**{key: value for key, value in brief.items() if key != "id"})
    for brief in fixture["building"]:
        BuildingBrief(**{key: value for key, value in brief.items() if key != "id"})
    for brief in fixture["character"]:
        CharacterBrief(**{key: value for key, value in brief.items() if key != "id"})


def test_scripted_colony_passes_all_golden_briefs_with_critic_coverage():
    scores = evaluate_fixture(FIXTURE)
    assert len(scores) == 45
    failed = [(score.line, score.id, score.issues, score.errors) for score in scores if not score.passed]
    assert failed == []
    assert all(score.fallbacks == 0 for score in scores)
    assert all(score.critic_votes >= 2 * score.accepted for score in scores)
    assert all(score.critic_passed_units == score.accepted for score in scores)
    report = render_report(scores, title="test")
    assert "100%" in report and "Critic coverage: 100%" in report


def test_blind_compare_blinds_and_tallies(tmp_path):
    import importlib.util

    spec = importlib.util.spec_from_file_location("blind_compare", Path(__file__).resolve().parents[2] / "scripts" / "blind_compare.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    colony = tmp_path / "colony"
    flagship = tmp_path / "flagship"
    colony.mkdir()
    flagship.mkdir()
    for index in range(6):
        (colony / f"brief-{index}.json").write_text(json.dumps({"source": "colony", "index": index}), encoding="utf-8")
        (flagship / f"brief-{index}.json").write_text(json.dumps({"source": "flagship", "index": index}), encoding="utf-8")
    out = tmp_path / "blind"
    key = module.prepare(colony, flagship, out, seed=11)
    assert len(key) == 6
    assert (out / "items" / "brief-0" / "A.json").exists()
    assert (out / "items" / "brief-0" / "B.json").exists()
    assert all(item_dir for item_dir in out.glob("items/*"))
    assert abs(sum(1 for entry in key.values() if entry["A"] == "left") - 3) <= 6
    # A reviewer always prefers A; tally must decode which side that was.
    with (out / "scorecard.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["brief", "winner", "notes"])
        for name in sorted(key):
            writer.writerow([name[:-5], "A", ""])
    winners = ["A"] * len(key)
    result = module.tally(key, winners)
    assert result["briefs"] == 6
    assert result["left"] + result["right"] == 6
    assert result["left"] == sum(1 for entry in key.values() if entry["A"] == "left")
    assert module.tally(key, ["tie"] * len(key))["tie"] == 6


def test_live_eval_uses_configured_provider(monkeypatch, tmp_path):
    import pytest
    from pvse.colony import eval as colony_eval
    from pvse.line import api as line_api

    scripted = colony_eval.ScriptedLLM()
    monkeypatch.setattr(line_api, "default_llm_factory", lambda authenticated: scripted)
    assert colony_eval.resolve_llm(False) is None
    assert colony_eval.resolve_llm(True) is scripted
    out = tmp_path / "live.md"
    assert colony_eval.main(["--live", "--lines", "character", "--out", str(out)]) == 0
    report = out.read_text(encoding="utf-8")
    assert "Colony live evaluation" in report and "configured LLM provider" in report

    monkeypatch.setattr(line_api, "default_llm_factory", lambda authenticated: None)
    with pytest.raises(RuntimeError, match="PVSE_EVAL_LIVE"):
        colony_eval.resolve_llm(True)
