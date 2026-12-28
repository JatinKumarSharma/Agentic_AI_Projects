"""Register CSV parser for Tally, Zoho Books and Busy exports (plan 05 §7.2, P1-04).

Pure functions over file bytes. Column aliases come from `rules/ingest_mappings.yaml`;
the header row is detected within the first 10 rows. Total/summary rows are skipped; a file
where more than 5% of data rows fail field validation is rejected with the row numbers.
`parse_rows` is shared with the XLSX reader so both formats apply identical rules.
"""

from __future__ import annotations

import csv
import io
import re
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from functools import cache, lru_cache
from pathlib import Path
from typing import Any

from taxrecon.engine.money import MoneyParseError, parse_money_paise
from taxrecon.engine.parsers import ParsedRow, ParserError, ParseResult, RejectedRow, check_total
from taxrecon.rules import load_rules

MAPPINGS_PATH = Path(__file__).resolve().parents[2] / "rules" / "ingest_mappings.yaml"
HEADER_SCAN_ROWS = 10
MAX_REJECTED_SHARE = 0.05
MAX_LISTED_REJECTIONS = 20
REGISTER_SOURCES = ("tally", "zoho", "busy")

_OLE_MAGIC = b"\xd0\xcf\x11\xe0"
_DELIMITERS = (",", "\t", ";")
_DATE_FORMATS = (
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
    "%d-%b-%Y",
    "%d %b %Y",
    "%d-%m-%y",
    "%d/%m/%y",
    "%d-%b-%y",
)

CellRow = tuple[int, list[Any]]


@dataclass(frozen=True)
class HeaderMatch:
    row_index: int
    source: str
    columns: dict[str, int]
    header: list[Any]


def normalise_header(text: Any) -> str:
    return re.sub(r"[^a-z0-9]+", "_", str(text or "").strip().lower()).strip("_")


@lru_cache(maxsize=1)
def mappings() -> dict[str, Any]:
    return load_rules(MAPPINGS_PATH)


@cache
def _alias_index() -> dict[str, dict[str, str]]:
    """source -> normalised alias -> canonical field (canonical names are aliases too)."""
    data = mappings()
    out: dict[str, dict[str, str]] = {}
    for source, block in data["sources"].items():
        index: dict[str, str] = {}
        for field, aliases in block["aliases"].items():
            for alias in aliases:
                index[normalise_header(alias)] = field
        for field in canonical_fields():
            index[field] = field
        out[source] = index
    return out


def canonical_fields() -> list[str]:
    fields = mappings()["fields"]
    return [*fields["required"], *fields["optional"]]


def _match_source(header: list[Any], source: str) -> dict[str, int]:
    index = _alias_index()[source]
    columns: dict[str, int] = {}
    for position, cell in enumerate(header):
        field = index.get(normalise_header(cell))
        if field is not None and field not in columns:
            columns[field] = position
    return columns


def _missing_message(source: str, missing: list[str], header: list[Any]) -> str:
    data = mappings()
    required = data["fields"]["required"]
    label = data["sources"][source]["label"] if source in data["sources"] else "the known sources"
    index = _alias_index()[source]
    unmatched = [str(c) for c in header if normalise_header(c) and normalise_header(c) not in index]
    parts = [
        f"source {label}: missing required column(s) {', '.join(missing)}",
        f"unmatched header columns: {', '.join(repr(c) for c in unmatched) or 'none'}",
    ]
    for field in required:
        if field in missing:
            aliases = sorted(a for a, f in index.items() if f == field)
            parts.append(f"aliases for {field}: {', '.join(aliases)}")
    return "; ".join(parts)


def detect_header(rows: Sequence[CellRow], sources: Sequence[str]) -> HeaderMatch:
    """Pick the row and source that map the most required fields (within the scan window)."""
    data = mappings()
    required = data["fields"]["required"]
    best: tuple[tuple[int, int], int, str, dict[str, int], list[Any]] | None = None
    for row_index, (_, cells) in enumerate(rows[:HEADER_SCAN_ROWS]):
        header = [str(c) if c is not None else "" for c in cells]
        for source in sources:
            columns = _match_source(header, source)
            if not columns:
                continue
            score = (sum(1 for f in required if f in columns), len(columns))
            if best is None or score > best[0]:
                best = (score, row_index, source, columns, header)
    if best is None:
        source = sources[0]
        raise ParserError(
            f"no recognizable header row within the first {HEADER_SCAN_ROWS} rows: "
            + _missing_message(source, list(data["fields"]["required"]), [])
        )
    _, row_index, source, columns, header = best
    missing = [f for f in required if f not in columns]
    if missing:
        raise ParserError(_missing_message(source, missing, header))
    return HeaderMatch(row_index=row_index, source=source, columns=columns, header=header)


def cell_text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value).strip()


def _iso_date(value: Any) -> str:
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    text = cell_text(value)
    if not text:
        raise ValueError("invoice_date is blank")
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"unparseable date {text!r}")


def _money(value: Any, field: str, *, required: bool) -> int:
    if required and cell_text(value) == "":
        raise ValueError(f"{field} is blank")
    try:
        return parse_money_paise(value)
    except MoneyParseError as exc:
        raise ValueError(f"{field}: {exc}") from exc


def _doc_type(value: Any) -> str:
    data = mappings()
    text = cell_text(value).lower()
    if not text:
        return "invoice"
    for doc_type, names in data["doc_types"].items():
        if text in names:
            return str(doc_type)
    raise ValueError(f"unknown document type {text!r}")


def _is_rcm(value: Any) -> bool:
    data = mappings()
    text = cell_text(value).lower()
    if text in data["is_rcm_true"]:
        return True
    if text in {"", *data["is_rcm_false"]}:
        return False
    raise ValueError(f"unreadable RCM flag {text!r}")


def _is_summary_row(invoice_no: str) -> bool:
    if not invoice_no:
        return True
    text = invoice_no.lower()
    return any(
        text == kw or text.startswith(kw + " ") or text.startswith(kw + ":")
        for kw in mappings()["summary_keywords"]
    )


def _cell(cells: list[Any], columns: dict[str, int], field: str) -> Any:
    position = columns.get(field)
    if position is None or position >= len(cells):
        return None
    return cells[position]


def _build_row(
    cells: list[Any], row_no: int, columns: dict[str, int], header: list[Any]
) -> ParsedRow:
    gstin = cell_text(_cell(cells, columns, "gstin")).upper()
    if not gstin:
        raise ValueError("gstin is blank")
    invoice_no = cell_text(_cell(cells, columns, "invoice_no"))
    if not invoice_no:
        raise ValueError("invoice_no is blank")
    invoice_date = _iso_date(_cell(cells, columns, "invoice_date"))
    taxable = _money(_cell(cells, columns, "taxable_value"), "taxable_value", required=True)
    total = _money(_cell(cells, columns, "total"), "total", required=True)
    igst = _money(_cell(cells, columns, "igst"), "igst", required=False)
    cgst = _money(_cell(cells, columns, "cgst"), "cgst", required=False)
    sgst = _money(_cell(cells, columns, "sgst"), "sgst", required=False)
    cess = _money(_cell(cells, columns, "cess"), "cess", required=False)
    check_total(total, taxable, igst, cgst, sgst, cess)
    doc_type = _doc_type(_cell(cells, columns, "doc_type"))
    is_rcm = _is_rcm(_cell(cells, columns, "is_rcm"))
    party_name = cell_text(_cell(cells, columns, "party_name")) or None
    amendment_of = cell_text(_cell(cells, columns, "amendment_of")) or None
    raw = {
        str(name).strip(): cell_text(cells[i]) if i < len(cells) else ""
        for i, name in enumerate(header)
        if str(name or "").strip()
    }
    return ParsedRow(
        row_no=row_no,
        gstin=gstin,
        invoice_no=invoice_no,
        invoice_date=invoice_date,
        taxable_paise=taxable,
        total_paise=total,
        igst_paise=igst,
        cgst_paise=cgst,
        sgst_paise=sgst,
        cess_paise=cess,
        doc_type=doc_type,
        is_rcm=is_rcm,
        amendment_of=amendment_of,
        party_name=party_name,
        raw=raw,
    )


def parse_rows(rows: Sequence[CellRow], *, sources: Sequence[str]) -> ParseResult:
    """Map a table of `(row_no, cells)` rows into ParsedRows with the shared rules."""
    header = detect_header(rows, sources)
    parsed: list[ParsedRow] = []
    rejected: list[RejectedRow] = []
    for row_no, cells in rows[header.row_index + 1 :]:
        invoice_no = cell_text(_cell(cells, header.columns, "invoice_no"))
        if _is_summary_row(invoice_no):
            continue
        try:
            parsed.append(_build_row(cells, row_no, header.columns, header.header))
        except ValueError as exc:
            rejected.append(RejectedRow(row=row_no, reason=str(exc)))
    total_rows = len(parsed) + len(rejected)
    if total_rows and len(rejected) * 100 > total_rows * int(MAX_REJECTED_SHARE * 100):
        listed = "; ".join(f"row {r.row}: {r.reason}" for r in rejected[:MAX_LISTED_REJECTIONS])
        more = len(rejected) - MAX_LISTED_REJECTIONS
        tail = f"; ... and {more} more" if more > 0 else ""
        raise ParserError(
            f"more than 5% of data rows failed validation "
            f"({len(rejected)} of {total_rows}): {listed}{tail}"
        )
    return ParseResult(rows=parsed, rejected=rejected)


def _decode(raw: bytes) -> str:
    if raw[:4] == _OLE_MAGIC:
        raise ParserError(
            "legacy .xls format is not supported: save the file as .xlsx or CSV and upload again"
        )
    for encoding in ("utf-8-sig", "cp1252"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise ParserError("register file is not readable as UTF-8 or Windows-1252 text")


def _delimiter(text: str) -> str:
    head = text.splitlines()[:HEADER_SCAN_ROWS]
    best = ","
    best_score = 0
    for candidate in _DELIMITERS:
        score = max((line.count(candidate) for line in head), default=0)
        if score > best_score:
            best, best_score = candidate, score
    return best


def parse_register_csv(raw: bytes) -> ParseResult:
    """Parse a Tally/Zoho/Busy register CSV export."""
    text = _decode(raw)
    if not text.strip():
        raise ParserError("register file is empty")
    reader = csv.reader(io.StringIO(text), delimiter=_delimiter(text))
    rows: list[CellRow] = [(line, list(cells)) for line, cells in enumerate(reader, start=1)]
    return parse_rows(rows, sources=REGISTER_SOURCES)
