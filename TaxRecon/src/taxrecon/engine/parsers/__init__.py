"""Parsers: uploaded file bytes -> ParsedRow list (plan 05 §7.2). Pure, no DB or network."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Any


class ParserError(ValueError):
    """Whole file rejected; the message is shown to the user as the ingest reason."""


@dataclass(frozen=True)
class ParsedRow:
    row_no: int  # 1-based source row number within the file
    gstin: str
    invoice_no: str
    invoice_date: str  # ISO date YYYY-MM-DD
    taxable_paise: int
    total_paise: int
    igst_paise: int = 0
    cgst_paise: int = 0
    sgst_paise: int = 0
    cess_paise: int = 0
    doc_type: str = "invoice"  # invoice | credit_note | debit_note | amendment
    is_rcm: bool = False
    amendment_of: str | None = None
    party_name: str | None = None
    raw: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class RejectedRow:
    row: int
    reason: str


@dataclass(frozen=True)
class ParseResult:
    rows: list[ParsedRow]
    rejected: list[RejectedRow]


Parser = Callable[[bytes], ParseResult]


def _parse_gstr2b(raw: bytes) -> ParseResult:
    from taxrecon.engine.parsers.gstr2b_json import parse_gstr2b_json

    return parse_gstr2b_json(raw)


PARSERS: dict[str, Parser] = {"gstr2b": _parse_gstr2b}


def parser_for(kind: str) -> Parser | None:
    return PARSERS.get(kind)
