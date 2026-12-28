"""GSTR-2B JSON parser for the official portal layout: `data.docdata.b2b` and `cdnr`.

Pure function over the file bytes (plan 05 §7.2, P1-03). Amounts are converted to integer
paise with `parse_money_paise`; a row that cannot be read is rejected with its row number,
never guessed. The file as a whole fails with `UNSUPPORTED_STRUCTURE` when the layout is
not the portal's.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from typing import Any

from taxrecon.engine.money import MoneyParseError, parse_money_paise
from taxrecon.engine.parsers import ParsedRow, ParserError, ParseResult, RejectedRow, check_total

UNSUPPORTED_STRUCTURE = "unsupported GSTR-2B JSON structure"

_INV_TYPES = {"R": "invoice", "C": "credit_note", "D": "debit_note", "A": "amendment"}
_NOTE_TYPES = {"C": "credit_note", "D": "debit_note"}
_HEADS = ("txval", "iamt", "camt", "samt", "csamt")


def detect_structure(doc: Any) -> tuple[list[Any], list[Any]] | None:
    """Return the `(b2b, cdnr)` lists when `doc` is the official portal layout, else None."""
    if not isinstance(doc, dict):
        return None
    data = doc.get("data")
    if not isinstance(data, dict):
        return None
    docdata = data.get("docdata")
    if not isinstance(docdata, dict) or not ({"b2b", "cdnr"} & set(docdata)):
        return None
    b2b = docdata.get("b2b", [])
    cdnr = docdata.get("cdnr", [])
    if not isinstance(b2b, list) or not isinstance(cdnr, list):
        return None
    return b2b, cdnr


def _iso_date(raw: Any) -> str:
    text = str(raw or "").strip()
    try:
        if len(text) == 10 and text[2] == "-" and text[5] == "-":
            return datetime.strptime(text, "%d-%m-%Y").date().isoformat()
        return date.fromisoformat(text).isoformat()
    except ValueError as exc:
        raise ValueError(f"unparseable date {raw!r}") from exc


def _paise(source: dict[str, Any], key: str) -> int:
    try:
        return parse_money_paise(source.get(key))
    except MoneyParseError as exc:
        raise ValueError(f"{key}: {exc}") from exc


def _items(entry: dict[str, Any]) -> list[Any] | None:
    items = entry.get("itm_det")
    if items is None:
        items = entry.get("items")
    return items if isinstance(items, list) else None


def _head(entry: dict[str, Any], key: str, items: list[Any] | None) -> tuple[bool, int]:
    """Invoice-level value when present, else the sum over itm_det/items."""
    if entry.get(key) is not None:
        return True, _paise(entry, key)
    if items:
        values = [_paise(item, key) for item in items if isinstance(item, dict)]
        return bool(values), sum(values)
    return False, 0


def _build_row(entry: Any, row_no: int, *, gstin: Any, party: str | None, note: bool) -> ParsedRow:
    if not isinstance(entry, dict):
        raise ValueError("row is not an object")
    supplier = str(gstin or "").strip().upper()
    if not supplier:
        raise ValueError("missing supplier GSTIN (ctin)")
    number = str(entry.get("nt_num" if note else "inum") or "").strip()
    if not number:
        key = "nt_num" if note else "inum"
        raise ValueError(f"missing invoice/note number ({key})")
    invoice_date = _iso_date(entry.get("nt_dt" if note else "idt"))
    items = _items(entry)
    values: dict[str, int] = {}
    for head in _HEADS:
        present, amount = _head(entry, head, items)
        if head == "txval" and not present:
            raise ValueError("missing taxable value (txval)")
        values[head] = amount
    taxes = values["iamt"] + values["camt"] + values["samt"] + values["csamt"]
    total = _paise(entry, "val") if entry.get("val") is not None else values["txval"] + taxes
    check_total(
        total,
        values["txval"],
        values["iamt"],
        values["camt"],
        values["samt"],
        values["csamt"],
    )
    if note:
        raw_type = str(entry.get("ntty") or "").strip().upper()
        type_map = _NOTE_TYPES
    else:
        raw_type = str(entry.get("inv_typ") or "R").strip().upper()
        type_map = _INV_TYPES
    if raw_type not in type_map:
        raise ValueError(f"unknown document type {raw_type!r}")
    amendment_of = None
    if type_map[raw_type] == "amendment":
        original = str(entry.get("oinum") or "").strip()
        amendment_of = original or None
    return ParsedRow(
        row_no=row_no,
        gstin=supplier,
        invoice_no=number,
        invoice_date=invoice_date,
        taxable_paise=values["txval"],
        total_paise=total,
        igst_paise=values["iamt"],
        cgst_paise=values["camt"],
        sgst_paise=values["samt"],
        cess_paise=values["csamt"],
        doc_type=type_map[raw_type],
        is_rcm=str(entry.get("rchrg") or "N").strip().upper() == "Y",
        amendment_of=amendment_of,
        party_name=party,
        raw=dict(entry),
    )


def parse_gstr2b_json(raw: bytes) -> ParseResult:
    """Parse official GSTR-2B JSON bytes into rows plus rejected rows with row numbers."""
    try:
        doc = json.loads(raw.decode("utf-8-sig"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ParserError(f"invalid JSON: {exc}") from exc
    sections = detect_structure(doc)
    if sections is None:
        raise ParserError(UNSUPPORTED_STRUCTURE)
    b2b, cdnr = sections
    rows: list[ParsedRow] = []
    rejected: list[RejectedRow] = []
    row_no = 0

    def reject(reason: str) -> None:
        rejected.append(RejectedRow(row=row_no, reason=reason))

    for supplier in b2b:
        if not isinstance(supplier, dict):
            row_no += 1
            reject("supplier entry is not an object")
            continue
        party = supplier.get("trdnm") or supplier.get("lgnm")
        invoices = supplier.get("inv")
        if not isinstance(invoices, list):
            row_no += 1
            reject("supplier entry without an inv list")
            continue
        for entry in invoices:
            row_no += 1
            try:
                rows.append(
                    _build_row(entry, row_no, gstin=supplier.get("ctin"), party=party, note=False)
                )
            except ValueError as exc:
                reject(str(exc))

    for supplier in cdnr:
        if not isinstance(supplier, dict):
            row_no += 1
            reject("credit/debit note supplier entry is not an object")
            continue
        party = supplier.get("trdnm") or supplier.get("lgnm")
        notes = supplier.get("nt")
        if not isinstance(notes, list):
            row_no += 1
            reject("credit/debit note entry without an nt list")
            continue
        for entry in notes:
            row_no += 1
            try:
                rows.append(
                    _build_row(entry, row_no, gstin=supplier.get("ctin"), party=party, note=True)
                )
            except ValueError as exc:
                reject(str(exc))
    return ParseResult(rows=rows, rejected=rejected)
