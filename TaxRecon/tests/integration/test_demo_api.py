"""Demo workspace API end to end on a temp SQLite DB (plan 05 P6b-03).

The numbers asserted here come from running the real parser and the real engine
on the synthetic dataset: Sep has 22 books lines / 18 2B lines and the bucket
counts below; Oct has 6 / 6 with one open and one late-filed missing row.
"""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from taxrecon.config import get_settings
from taxrecon.main import app

SEP_KPIS = {
    "register_lines": 22,
    "gstr2b_lines": 18,
    "matched": 22,
    "matched_with_diff": 2,
    "open": 7,
    "missing": 5,
    "ambiguous": 3,
    "rcm": 1,
    "eligible_itc_paise": 2127600,
}

OCT_KPIS = {
    "register_lines": 6,
    "gstr2b_lines": 6,
    "matched": 10,
    "matched_with_diff": 0,
    "open": 1,
    "missing": 1,
    "ambiguous": 0,
    "rcm": 0,
    "eligible_itc_paise": 496800,
}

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


@pytest.fixture
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("TAXRECON_DATA_DIR", str(tmp_path))
    monkeypatch.delenv("TAXRECON_DATABASE_URL", raising=False)
    monkeypatch.delenv("DATABASE_URL", raising=False)
    get_settings.cache_clear()
    app.state.engine = None
    yield TestClient(app)
    get_settings.cache_clear()
    app.state.engine = None


def test_enter_seeds_the_demo_org_and_returns_sep_state(client: TestClient) -> None:
    res = client.post("/api/v1/demo/enter")
    assert res.status_code == 200
    body = res.json()
    assert body["demo"] is True
    assert body["synthetic"] is True
    assert body["period"] == "2026-09"
    assert body["periods"] == ["2026-09", "2026-10"]
    assert body["kpis"] == SEP_KPIS
    assert body["org"]["kind"] == "demo"
    assert [b["key"] for b in body["buckets"]] == [
        "matched",
        "matched_with_diff",
        "open",
        "missing",
        "ambiguous",
        "rcm",
    ]
    assert body["run"]["engine_version"] == "0.1.0"


def test_state_period_switch_and_bad_period(client: TestClient) -> None:
    client.post("/api/v1/demo/enter")
    res = client.get("/api/v1/demo/state", params={"period": "2026-10"})
    assert res.status_code == 200
    body = res.json()
    assert body["period"] == "2026-10"
    assert body["kpis"] == OCT_KPIS
    oct_pairs = {(c["label"], c["primary"]["invoice_no"]) for c in body["exceptions"]}
    assert ("timing_late_filing", "MRO-5521") in oct_pairs
    assert ("supplier_not_filed", "JE/4402") in oct_pairs

    bad = client.get("/api/v1/demo/state", params={"period": "September"})
    assert bad.status_code == 400
    assert "error" in bad.json()


def test_exceptions_cover_every_label_and_the_diagnosis_slot_is_honest(
    client: TestClient,
) -> None:
    body = client.post("/api/v1/demo/enter").json()
    cards = body["exceptions"]
    assert len(cards) == 18
    assert {c["label"] for c in cards} == EXPECTED_LABELS
    for card in cards:
        assert card["label_note"], card
        assert card["recommended_action"] in {
            "claim",
            "defer",
            "chase_supplier",
            "reject_in_ims",
            "do_not_claim",
            "manual_review",
        }
        assert card["label_source"] == "deterministic"
    blocked = [c for c in cards if c["blocked_category"] == "food_and_beverages"]
    assert [c["recommended_action"] for c in blocked] == ["do_not_claim"]
    diagnosis = body["diagnosis"]
    assert diagnosis["provider"] == "Groq"
    assert diagnosis["available"] is False
    assert "2 exceptions" in diagnosis["allowance"]
    assert "not built" in diagnosis["reason"]


def test_run_and_reset_keep_the_same_kpis_with_new_runs(client: TestClient) -> None:
    first = client.post("/api/v1/demo/enter").json()
    second = client.post("/api/v1/demo/run").json()
    assert second["kpis"] == SEP_KPIS
    assert second["run"]["id"] != first["run"]["id"]
    reset = client.post("/api/v1/demo/reset").json()
    assert reset["kpis"] == SEP_KPIS
    assert reset["demo"] is True
    assert reset["run"]["id"] != second["run"]["id"]
    assert {c["label"] for c in reset["exceptions"]} == EXPECTED_LABELS


def test_exception_detail_and_unknown_id(client: TestClient) -> None:
    body = client.post("/api/v1/demo/enter").json()
    diff_card = next(c for c in body["exceptions"] if c["bucket"] == "matched_with_diff")
    res = client.get(f"/api/v1/demo/exceptions/{diff_card['id']}")
    assert res.status_code == 200
    detail = res.json()
    assert detail["demo"] is True
    assert detail["label"] == "value_or_rate_difference"
    assert len(detail["evidence"]) == 2
    assert detail["tax_diff"] == {"igst": 495000, "cgst": -247500, "sgst": -247500, "cess": 0}

    rcm_card = next(c for c in body["exceptions"] if c["bucket"] == "rcm")
    rcm = client.get(f"/api/v1/demo/exceptions/{rcm_card['id']}")
    assert rcm.status_code == 200
    assert rcm.json()["label"] == "rcm_entry"
    assert rcm.json()["primary"]["is_rcm"] is True

    missing = client.get("/api/v1/demo/exceptions/does-not-exist")
    assert missing.status_code == 404
    envelope = missing.json()
    assert envelope["error"]["code"] == "not_found"
