"""Deterministic synthetic demo dataset (plan 05 §19, P6b-03).

Checks the invariants the demo's credibility rests on: the data is
deterministic, every GSTIN passes the check-digit test, the manifest agrees
with the actual lines, the committed fixtures match a fresh build byte for
byte, and the label set covers §9.1 except `insufficient_evidence` (which only
the agent layer can produce).
"""

from __future__ import annotations

from pathlib import Path

from taxrecon.demo import dataset
from taxrecon.engine import normalise
from taxrecon.engine.gstin import is_valid
from taxrecon.engine.matching import BUCKETS, match
from taxrecon.engine.parsers import parser_for

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "demo" / "fixtures"

# §9.1 taxonomy minus `insufficient_evidence` (agent-only label).
EXPECTED_LABELS = {
    "supplier_not_filed",
    "timing_late_filing",
    "value_or_rate_difference",
    "one_sided_credit_note",
    "duplicate_entry",
    "rcm_entry",
    "blocked_credit_s17_5",
    "amendment_not_paired",
    "invoice_number_format_variant",
    "invoice_number_shortened",
    "supplier_gstin_mismatch",
}

EXPECTED_ACTIONS = {
    "claim",
    "defer",
    "chase_supplier",
    "reject_in_ims",
    "do_not_claim",
    "manual_review",
}

LINE_FIELDS = (
    "gstin",
    "invoice_no",
    "invoice_date",
    "taxable_paise",
    "total_paise",
    "igst_paise",
    "cgst_paise",
    "sgst_paise",
    "cess_paise",
    "doc_type",
    "is_rcm",
    "amendment_of",
)


def _engine_lines(period: str) -> tuple[list, list]:
    data = dataset.build()
    reg = [
        normalise.build_line(
            side="register", line_id=f"r{i}", **{k: getattr(r, k) for k in LINE_FIELDS}
        )
        for i, r in enumerate(parser_for("register")(dataset.register_csv(data, period)).rows)
    ]
    g2b = [
        normalise.build_line(
            side="gstr2b", line_id=f"g{i}", **{k: getattr(r, k) for k in LINE_FIELDS}
        )
        for i, r in enumerate(parser_for("gstr2b")(dataset.gstr2b_json(data, period)).rows)
    ]
    normalise.mark_duplicates(reg)
    normalise.mark_duplicates(g2b)
    return reg, g2b


def test_build_is_deterministic() -> None:
    a = dataset.build()
    b = dataset.build()
    assert dataset.register_csv(a, "2026-09") == dataset.register_csv(b, "2026-09")
    assert dataset.gstr2b_json(a, "2026-10") == dataset.gstr2b_json(b, "2026-10")
    assert a.labels == b.labels
    assert a.blocked == b.blocked


def test_all_gstins_are_valid_and_synthetic() -> None:
    data = dataset.build()
    gstins = [s.gstin for s in data.suppliers.values()] + [dataset.BUYER_GSTIN]
    assert all(is_valid(g) for g in gstins)
    # No real registered GSTIN can appear: every PAN is the invented SYNP prefix
    # and every party name is marked synthetic or Demo.
    assert all(g[2:6] == "SYNP" for g in gstins)
    assert all(s.gstin[2:12].endswith("K") for s in data.suppliers.values())
    assert all("(synthetic)" in s.name for s in data.suppliers.values())
    assert "Demo" in dataset.BUYER_NAME


def test_manifest_matches_lines() -> None:
    data = dataset.build()
    m = dataset.manifest(data)
    assert m["demo"] is True and m["synthetic"] is True
    for period in dataset.PERIODS:
        rows = data.lines[period]
        reg = sum(1 for ln in rows if ln.side == "register")
        g2b = sum(1 for ln in rows if ln.side == "gstr2b")
        assert m["lines_by_period"][period] == {"register_lines": reg, "gstr2b_lines": g2b}
    assert set(m["labels_used"]) == EXPECTED_LABELS
    assert m["suppliers"] == len(data.suppliers)


def test_fixtures_on_disk_match_fresh_build() -> None:
    data = dataset.build()
    files = {
        "register_2026_09.csv": dataset.register_csv(data, "2026-09"),
        "gstr2b_2026_09.json": dataset.gstr2b_json(data, "2026-09"),
        "register_2026_10.csv": dataset.register_csv(data, "2026-10"),
        "gstr2b_2026_10.json": dataset.gstr2b_json(data, "2026-10"),
    }
    for filename, expected in files.items():
        on_disk = (FIXTURES / filename).read_bytes().replace(b"\r\n", b"\n")
        assert on_disk == expected.replace(b"\r\n", b"\n"), filename


def test_engine_produces_every_bucket_and_expected_counts() -> None:
    reg, g2b = _engine_lines("2026-09")
    result = match(reg, g2b)
    seen = {o.bucket for o in result.outcomes.values()} | {"rcm"}
    assert seen == set(BUCKETS) | {"rcm"}
    counts = dict.fromkeys((*BUCKETS, "rcm"), 0)
    for line in (*reg, *g2b):
        if line.is_rcm:
            counts["rcm"] += 1
        else:
            counts[result.outcomes[line.line_id].bucket] += 1
    assert counts == {
        "matched": 22,
        "matched_with_diff": 2,
        "open": 7,
        "missing": 5,
        "ambiguous": 3,
        "rcm": 1,
    }


def test_labels_cover_expected_vocabulary_and_actions() -> None:
    data = dataset.build()
    labels = {info.label for info in data.labels.values()}
    assert labels == EXPECTED_LABELS
    actions = {info.action for info in data.labels.values()}
    assert actions <= EXPECTED_ACTIONS
    # §8.3: value/rate difference claims the lower 2B figure, never a partial
    # claim outside the vocabulary.
    assert "claim_partial" not in actions
