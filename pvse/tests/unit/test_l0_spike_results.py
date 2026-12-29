"""Consistency checks for the L0 spike results document."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "docs/plan/l0-spike-results.md"
ROADMAP = ROOT / "docs/plan/architecture-roadmap.md"
SCRIPTWRITER = ROOT / "src/pvse/production/scriptwriter.py"

TRIALS = 20
PASS_BAR = 18
TOTAL_ATTEMPTS = 148

ROW = re.compile(
    r"^\|\s*(.+?)\s*\|\s*(.+?)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*(\d+)\s*\|\s*"
    r"(\d+)/20\s*\((\d+)%\)\s*\|\s*([\d.]+)\s*\|$"
)


def _rows():
    rows = []
    for line in RESULTS.read_text().splitlines():
        match = ROW.match(line)
        if not match:
            continue
        arm, station, first, repaired, fallback, passed, pct, mean = match.groups()
        rows.append(
            {
                "arm": arm,
                "station": station,
                "first": int(first),
                "repaired": int(repaired),
                "fallback": int(fallback),
                "passed": int(passed),
                "pct": int(pct),
                "mean": float(mean),
            }
        )
    return rows


def test_table_lists_five_arms():
    assert len(_rows()) == 5


def test_outcome_counts_add_up_per_arm():
    for row in _rows():
        assert row["first"] + row["repaired"] + row["fallback"] == TRIALS, row
        assert row["passed"] == row["first"] + row["repaired"], row
        assert row["pct"] == round(100 * row["passed"] / TRIALS), row


def test_mean_attempts_matches_outcome_counts():
    for row in _rows():
        # Repairs take attempt 2 or 3; fallbacks always use 3 attempts.
        low = (row["first"] + 2 * row["repaired"] + 3 * row["fallback"]) / TRIALS
        high = (row["first"] + 3 * row["repaired"] + 3 * row["fallback"]) / TRIALS
        assert low <= row["mean"] <= high, (row, low, high)


def test_total_attempts_matches_document_claim():
    total = sum(round(row["mean"] * TRIALS) for row in _rows())
    assert total == TOTAL_ATTEMPTS
    assert "148 attempts" in RESULTS.read_text()


def test_verdict_matches_table_against_pass_bar():
    rows = _rows()
    by_arm = {(r["arm"], r["station"]): r["passed"] for r in rows}
    generic = [r for r in rows if r["arm"] == "Generic hints"]
    assert generic and all(r["passed"] < PASS_BAR for r in generic)
    assert {r["passed"] for r in generic} == {14, 16}
    assert by_arm[("Concrete hints", "Vector script")] == 20
    assert by_arm[("Concrete hints", "Building plan")] == 16
    assert by_arm[("Options in prompt", "Building plan")] == 20


def test_roadmap_records_spike_result():
    text = ROADMAP.read_text()
    assert "l0-spike-results.md" in text
    assert "20/20" in text and "14/20" in text and "16/20" in text
    assert "18 of 20" in text


def test_template_script_citation_exists():
    assert "def template_script(" in SCRIPTWRITER.read_text()
