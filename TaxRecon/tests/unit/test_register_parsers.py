"""Tests for the P1-04 register CSV/XLSX parsers, mappings and upload templates."""

from __future__ import annotations

import io
from pathlib import Path

import pytest
from openpyxl import Workbook

from taxrecon.engine.gstin import is_valid
from taxrecon.engine.parsers import ParserError, check_total, parser_for, register_xlsx
from taxrecon.engine.parsers.register_csv import parse_register_csv
from taxrecon.engine.parsers.register_xlsx import parse_gstr2b_xlsx, parse_register_xlsx
from taxrecon.engine.parsers.templates import SAMPLE_GSTIN, snapshot_template

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "register"

HEADER = "Invoice No.,Invoice Date,Taxable Value,GSTIN,Invoice Value"
GOOD_ROW = "INV-{i},05-11-2026,1000,27AAPFU0939F1ZW,1000"


def _fixture(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


def _xlsx(rows: list[list[object]]) -> bytes:
    workbook = Workbook()
    sheet = workbook.active
    for row in rows:
        sheet.append(row)
    buffer = io.BytesIO()
    workbook.save(buffer)
    return buffer.getvalue()


def test_tally_fixture() -> None:
    result = parse_register_csv(_fixture("tally.csv"))
    assert len(result.rows) == 3
    assert result.rejected == []
    assert [r.doc_type for r in result.rows] == ["invoice", "credit_note", "amendment"]
    assert [r.row_no for r in result.rows] == [4, 5, 6]
    assert result.rows[0].invoice_no == "INV/0027/26-27"
    assert result.rows[0].invoice_date == "2026-11-05"
    assert result.rows[0].taxable_paise == 1_000_000
    assert result.rows[0].igst_paise == 180_000
    assert result.rows[0].total_paise == 1_180_000
    assert result.rows[0].is_rcm is False
    assert result.rows[1].cgst_paise == 1_800 and result.rows[1].sgst_paise == 1_800
    assert result.rows[2].is_rcm is True


def test_zoho_fixture_with_blank_optional_cells() -> None:
    result = parse_register_csv(_fixture("zoho.csv"))
    assert len(result.rows) == 2
    first, second = result.rows
    assert first.invoice_no == "B-100" and first.invoice_date == "2026-11-05"
    assert first.igst_paise == 180_000 and first.cgst_paise == 0
    assert second.invoice_no == "B-101" and second.invoice_date == "2026-11-06"
    assert second.cgst_paise == 45_000 and second.sgst_paise == 45_000


def test_busy_fixture_semicolon_delimiter() -> None:
    result = parse_register_csv(_fixture("busy.csv"))
    assert len(result.rows) == 1
    row = result.rows[0]
    assert row.invoice_no == "B/7"
    assert row.invoice_date == "2026-11-05"
    assert row.total_paise == 1_180_000


def test_missing_required_column_is_named_with_aliases() -> None:
    raw = (
        b"Invoice No.,Date,Party Name,GSTIN,Invoice Value\n"
        b"X-1,05-11-2026,Zeta,27AAPFU0939F1ZW,1180\n"
    )
    with pytest.raises(ParserError) as excinfo:
        parse_register_csv(raw)
    message = str(excinfo.value)
    assert "missing required column(s) taxable_value" in message
    assert "aliases for taxable_value" in message
    assert "taxable_amount" in message


def test_more_than_five_percent_bad_rows_rejects_file_with_line_numbers() -> None:
    lines = [HEADER, *(GOOD_ROW.format(i=i) for i in range(18))]
    lines += [
        "BAD-DATE,2026/11/05,1000,27AAPFU0939F1ZW,1180",
        "BAD-MONEY,05-11-2026,abc,27AAPFU0939F1ZW,1180",
    ]
    with pytest.raises(ParserError) as excinfo:
        parse_register_csv("\n".join(lines).encode())
    message = str(excinfo.value)
    assert "more than 5% of data rows failed validation (2 of 20)" in message
    assert "row 20" in message and "row 21" in message


def test_exactly_five_percent_bad_rows_keeps_rejected_rows() -> None:
    lines = [HEADER, *(GOOD_ROW.format(i=i) for i in range(19))]
    lines.append("BAD-DATE,2026/11/05,1000,27AAPFU0939F1ZW,1180")
    result = parse_register_csv("\n".join(lines).encode())
    assert len(result.rows) == 19
    assert len(result.rejected) == 1
    assert result.rejected[0].row == 21
    assert "unparseable date" in result.rejected[0].reason


def test_summary_and_blank_rows_are_skipped() -> None:
    raw = "\n".join(
        [
            HEADER,
            GOOD_ROW.format(i=1),
            ",,,,, ",
            "Total,,,,,",
            "Grand Total for November,,,,,",
        ]
    ).encode()
    result = parse_register_csv(raw)
    assert len(result.rows) == 1 and result.rejected == []


def test_row_level_validation_reasons() -> None:
    header = (
        "Invoice No.,Invoice Date,Taxable Value,GSTIN,Invoice Value,Voucher Type,Reverse Charge"
    )
    good = "G-{i},05-11-2026,1000,27AAPFU0939F1ZW,1000,Purchase,N"
    lines = [
        header,
        "X-1,05-11-2026,1000,,1000,Purchase,N",
        "X-2,05-11-2026,1000,27AAPFU0939F1ZW,1000,WeirdType,N",
        "X-3,05-11-2026,1000,27AAPFU0939F1ZW,1000,Purchase,maybe",
        *(good.format(i=i) for i in range(57)),
    ]
    result = parse_register_csv("\n".join(lines).encode())
    assert len(result.rows) == 57
    assert [(r.row, r.reason) for r in result.rejected] == [
        (2, "gstin is blank"),
        (3, "unknown document type 'weirdtype'"),
        (4, "unreadable RCM flag 'maybe'"),
    ]


def test_no_recognizable_header_raises() -> None:
    with pytest.raises(ParserError, match="no recognizable header row"):
        parse_register_csv(b"foo,bar,baz\n1,2,3\n")


def test_legacy_xls_is_rejected_with_guidance() -> None:
    with pytest.raises(ParserError, match=r"\.xlsx or CSV"):
        parse_register_csv(b"\xd0\xcf\x11\xe0rest-of-old-xls")


def test_xlsx_register_and_money_cells() -> None:
    raw = _xlsx(
        [
            ["Purchase Register"],
            [
                "Invoice No.",
                "Invoice Date",
                "Supplier GSTIN",
                "Taxable Value",
                "Integrated Tax",
                "Invoice Value",
                "Reverse Charge",
            ],
            ["X-1", "05-11-2026", "27AAPFU0939F1ZW", 10000, 1800, 11800, "N"],
            ["X-2", "06-11-2026", "27AAPFU0939F1ZW", 500, 90, 590, "Y"],
        ]
    )
    result = parse_register_xlsx(raw)
    assert len(result.rows) == 2
    assert result.rows[0].igst_paise == 180_000
    assert result.rows[1].is_rcm is True
    assert len(parser_for("register")(raw).rows) == 2


def test_gstr2b_xlsx_sheet_mode_dispatches_by_kind() -> None:
    raw = _xlsx(
        [
            ["GSTR-2B"],
            [
                "GSTIN of supplier",
                "Trade/Legal name",
                "Invoice number",
                "Invoice type",
                "Invoice Date",
                "Taxable Value",
                "Integrated Tax",
                "Invoice Value",
                "Reverse Charge",
            ],
            [
                "27AAPFU0939F1ZW",
                "Zeta Traders",
                "INV-1",
                "R",
                "05-11-2026",
                10000,
                1800,
                11800,
                "N",
            ],
        ]
    )
    result = parse_gstr2b_xlsx(raw)
    assert len(result.rows) == 1
    assert result.rows[0].doc_type == "invoice"
    parser = parser_for("gstr2b")
    assert parser is not None
    assert len(parser(raw).rows) == 1


def test_xlsx_cell_ceiling(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(register_xlsx, "MAX_XLSX_CELLS", 4)
    raw = _xlsx([["Invoice No.", "Invoice Date", "Taxable Value", "GSTIN", "Invoice Value"]])
    with pytest.raises(ParserError, match="cell ceiling"):
        parse_register_xlsx(raw)


def test_corrupt_xlsx_raises_parser_error() -> None:
    with pytest.raises(ParserError, match="invalid XLSX workbook"):
        parse_register_xlsx(b"PK\x03\x04 not really a zip")


def test_total_check_tolerance_is_one_rupee() -> None:
    check_total(101_100, 100_000, 1_000)  # exactly Rs 1 apart -> passes
    with pytest.raises(ValueError, match="by more than Rs 1"):
        check_total(101_101, 100_000, 1_000)  # 101 paise -> fails

    header = "Invoice No.,Invoice Date,Taxable Value,IGST,GSTIN,Invoice Value"
    ok = parse_register_csv(
        f"{header}\nOK-1,05-11-2026,1000.00,10.00,27AAPFU0939F1ZW,1011.00\n".encode()
    )
    assert len(ok.rows) == 1 and ok.rejected == []
    with pytest.raises(ParserError, match="by more than Rs 1"):
        parse_register_csv(
            f"{header}\nBAD-1,05-11-2026,1000.00,10.00,27AAPFU0939F1ZW,1011.01\n".encode()
        )


def test_templates_round_trip_through_their_parser() -> None:
    assert is_valid(SAMPLE_GSTIN)
    register = snapshot_template("register")
    assert register.filename == "taxrecon-register-template.csv"
    parsed = parse_register_csv(register.content)
    assert len(parsed.rows) == 1 and parsed.rejected == []
    assert parsed.rows[0].taxable_paise == 1_000_000

    gstr2b = snapshot_template("gstr2b")
    assert gstr2b.filename == "taxrecon-gstr2b-template.json"
    parser = parser_for("gstr2b")
    assert parser is not None
    parsed_2b = parser(gstr2b.content)
    assert len(parsed_2b.rows) == 1 and parsed_2b.rejected == []

    with pytest.raises(ValueError, match="no template for snapshot kind"):
        snapshot_template("ims")
