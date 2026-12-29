"""Tests for the pvse-build3d command-line entry."""

import json

from pvse.build3d.cli import main


def test_cli_plans_and_reports_json(capsys):
    rc = main(["--floors", "2", "--plot-width", "10", "--plot-depth", "8"])
    out = json.loads(capsys.readouterr().out)
    assert out["stages"], "expected at least one construction stage"
    assert out["elements"] > 0
    assert rc == 0


def test_cli_writes_plan_file(tmp_path, capsys):
    plan_file = tmp_path / "plan.json"
    rc = main(["--floors", "1", "--out", str(plan_file)])
    doc = json.loads(plan_file.read_text(encoding="utf-8"))
    assert doc["brief"]["floors"] == 1
    assert rc == 0


def test_cli_exit_code_one_on_plan_issues(capsys):
    # A floor height whose clear height (after the slab) is too low is an error.
    rc = main(["--floors", "1", "--plot-width", "6", "--plot-depth", "6",
               "--floor-height", "2.4"])
    out = json.loads(capsys.readouterr().out)
    severities = {issue["severity"] for issue in out["issues"]}
    assert "error" in severities
    assert rc == 1
