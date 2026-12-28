"""Register and GSTR-2B Excel parsers (plan 05 §7.2, P1-04).

Reads the first worksheet with openpyxl in `read_only` mode under a cell-count ceiling and
feeds the rows through the shared register mapper (`register_csv.parse_rows`), so CSV and
XLSX apply identical header, validation and 5% rejection rules.
"""

from __future__ import annotations

import io

from openpyxl import load_workbook

from taxrecon.engine.parsers import ParserError, ParseResult
from taxrecon.engine.parsers.register_csv import REGISTER_SOURCES, CellRow, parse_rows

MAX_XLSX_CELLS = 500_000
GSTR2B_SOURCES = ("gstr2b",)


def _sheet_rows(raw: bytes) -> list[CellRow]:
    try:
        workbook = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
    except Exception as exc:  # openpyxl raises different types for bad zips and bad sheets
        raise ParserError(f"invalid XLSX workbook: {exc}") from exc
    try:
        if not workbook.sheetnames:
            raise ParserError("XLSX workbook has no sheets")
        sheet = workbook[workbook.sheetnames[0]]
        rows: list[CellRow] = []
        cells = 0
        for row_no, values in enumerate(sheet.iter_rows(values_only=True), start=1):
            cells += len(values)
            if cells > MAX_XLSX_CELLS:
                raise ParserError(f"XLSX sheet is larger than the {MAX_XLSX_CELLS}-cell ceiling")
            rows.append((row_no, list(values)))
        return rows
    finally:
        workbook.close()


def parse_register_xlsx(raw: bytes) -> ParseResult:
    """Parse a Tally/Zoho/Busy register Excel workbook (first worksheet)."""
    return parse_rows(_sheet_rows(raw), sources=REGISTER_SOURCES)


def parse_gstr2b_xlsx(raw: bytes) -> ParseResult:
    """Parse the GSTR-2B Excel sheet export (first worksheet)."""
    return parse_rows(_sheet_rows(raw), sources=GSTR2B_SOURCES)
