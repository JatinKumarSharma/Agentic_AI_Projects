"""Tests for the P1-03 GSTR-2B JSON parser against the fixture files."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from taxrecon.engine.parsers import ParserError, parser_for
from taxrecon.engine.parsers.gstr2b_json import (
    UNSUPPORTED_STRUCTURE,
    detect_structure,
    parse_gstr2b_json,
)

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "gstr2b"


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def test_valid_fixture_line_count_and_amounts() -> None:
    result = parse_gstr2b_json(_fixture("valid_2b.json"))
    assert len(result.rows) == 3
    assert result.rejected == []

    row = result.rows[0]
    assert row.row_no == 1
    assert row.gstin == "27AAPFU0939F1ZW"
    assert row.invoice_no == "INV/0027/26-27"
    assert row.invoice_date == "2026-11-05"
    assert row.taxable_paise == 1_000_000
    assert row.igst_paise == 180_000
    assert row.total_paise == 1_180_000
    assert row.doc_type == "invoice"
    assert row.is_rcm is False
    assert row.party_name == "Zeta Traders"


def test_amendment_row_sums_item_values_without_val() -> None:
    row = parse_gstr2b_json(_fixture("valid_2b.json")).rows[1]
    assert row.doc_type == "amendment"
    assert row.amendment_of == "INV/0010/26-27"
    assert row.taxable_paise == 200_000
    assert row.igst_paise == 36_000
    assert row.total_paise == 236_000


def test_credit_note_row_from_cdnr() -> None:
    row = parse_gstr2b_json(_fixture("valid_2b.json")).rows[2]
    assert row.row_no == 3
    assert row.doc_type == "credit_note"
    assert row.invoice_no == "CN/77"
    assert row.gstin == "33AACCR1234D1Z3"
    assert row.cgst_paise == 1_800
    assert row.sgst_paise == 1_800
    assert row.total_paise == 23_600


def test_parser_for_gstr2b_dispatches_json() -> None:
    parser = parser_for("gstr2b")
    assert parser is not None
    assert len(parser(_fixture("valid_2b.json")).rows) == 3


def test_bad_rows_are_rejected_with_row_numbers() -> None:
    result = parse_gstr2b_json(_fixture("rejected_rows.json"))
    assert len(result.rows) == 1
    assert result.rows[0].invoice_no == "OK-1"
    assert [(r.row, r.reason) for r in result.rejected] == [
        (2, "missing invoice/note number (inum)"),
        (3, "unparseable date '2026/11/05'"),
        (4, "unknown document type 'Z'"),
        (5, "supplier entry is not an object"),
    ]


def test_unsupported_structure_raises_parser_error() -> None:
    with pytest.raises(ParserError) as excinfo:
        parse_gstr2b_json(_fixture("unsupported.json"))
    assert str(excinfo.value) == UNSUPPORTED_STRUCTURE


def test_malformed_json_raises_parser_error() -> None:
    with pytest.raises(ParserError, match="invalid JSON"):
        parse_gstr2b_json(_fixture("malformed.json"))


def test_detect_structure_shapes() -> None:
    assert detect_structure(None) is None
    assert detect_structure({}) is None
    assert detect_structure({"data": {"docdata": {"b2b": "not-a-list"}}}) is None
    assert detect_structure({"data": {"docdata": {"imps": []}}}) is None
    assert detect_structure({"data": {"docdata": {}}}) is None
    assert detect_structure({"data": {"docdata": {"b2b": [], "cdnr": []}}}) == ([], [])
    assert detect_structure(json.loads(_fixture("valid_2b.json"))) is not None
