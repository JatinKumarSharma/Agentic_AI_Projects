"""Invoice-line normalisation: keys, variants, doc types, duplicates (plan 05 §7.3)."""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from datetime import date

from taxrecon.engine.gstin import is_valid as gstin_is_valid
from taxrecon.engine.gstin import pan as gstin_pan
from taxrecon.engine.gstin import state_code

ALPHA_RUN_RE = re.compile(r"[A-Z]+")
DIGIT_RUN_RE = re.compile(r"[0-9]+")
DOC_TYPE_PREFIX_RE = re.compile(r"^(CN|CR|DN|DR)[\s\-/._]*\d")

NOISE_TOKENS: frozenset[str] = frozenset({"INVOICE", "INV", "TAX", "BILL"})

DOC_TYPES = ("invoice", "credit_note", "debit_note", "amendment")

DUPLICATE_TOLERANCE_PAISE = 100  # Rs 1: same-total duplicates pass at 100, not at 101


@dataclass
class InvoiceLine:
    side: str  # "register" | "gstr2b"
    line_id: str
    gstin: str
    invoice_no: str
    invoice_date: str  # ISO date
    taxable_paise: int
    total_paise: int
    igst_paise: int = 0
    cgst_paise: int = 0
    sgst_paise: int = 0
    cess_paise: int = 0
    doc_type: str = "invoice"  # invoice | credit_note | debit_note
    is_rcm: bool = False
    amendment_of: str | None = None  # original invoice no for amendments
    invoice_no_norm: str = ""
    invoice_key: str = ""
    invoice_key_variants: list[str] = field(default_factory=list)
    gstin_valid: bool = True
    pan: str | None = None
    state: str | None = None
    is_duplicate: bool = False
    period: str = ""


def normalise_invoice_no(raw: str) -> str:
    """NFKC -> upper -> collapse whitespace -> strip chars outside [A-Z0-9]."""
    text = unicodedata.normalize("NFKC", raw).upper()
    text = " ".join(text.split())
    return "".join(ch for ch in text if ch.isalnum() and ch.isascii())


def _segments(key: str) -> list[str]:
    return re.findall(r"[A-Z]+|[0-9]+", key)


def _is_fy_pair(yy: str, yy_next: str) -> bool:
    return (
        len(yy) == 2
        and len(yy_next) == 2
        and yy.isdigit()
        and yy_next.isdigit()
        and int(yy_next) == int(yy) + 1
    )


def _fy_tail_len(digits: str) -> int:
    """Length of a trailing FY-style run: YYYY+YY (202627) or YY+YY (2627)."""
    if len(digits) >= 6:
        t = digits[-6:]
        if t[:2] in {"19", "20"} and _is_fy_pair(t[2:4], t[4:6]):
            return 6
    if len(digits) >= 4:
        t = digits[-4:]
        if _is_fy_pair(t[:2], t[2:]):
            return 4
    return 0


def invoice_key_from_norm(norm: str, noise: frozenset[str] = NOISE_TOKENS) -> str:
    segs = _segments(norm)
    meaningful = [s for s in segs if s not in noise] or segs
    out = list(meaningful)
    if out and out[-1].isdigit():
        cut = _fy_tail_len(out[-1])
        if cut:
            rest = out[-1][:-cut]
            if rest:
                out[-1] = rest
            elif len(out) > 1:
                out.pop()
                if out and out[-1] == "FY":
                    out.pop()
    if not out:  # everything was FY/noise: keep the number as-is
        out = meaningful
    tokens = [s.lstrip("0") or "0" if s.isdigit() else s for s in out]
    return "-".join(tokens) if tokens else norm


def key_variants(key: str) -> list[str]:
    """Ordered variants per plan 05 §7.1; variant 1 (full key) is used by T0 too."""
    segs = _segments(key)
    without_leading_alpha = list(segs)
    while without_leading_alpha and without_leading_alpha[0].isalpha():
        without_leading_alpha = without_leading_alpha[1:]
    without_trailing_alpha = list(segs)
    while (
        without_trailing_alpha
        and without_trailing_alpha[-1].isalpha()
        and len(without_trailing_alpha) > 1
    ):
        without_trailing_alpha = without_trailing_alpha[:-1]
    both = without_leading_alpha
    while both and both[-1].isalpha() and len(both) > 1:
        both = both[:-1]
    variants = [
        key,
        "-".join(without_leading_alpha) or key,
        "-".join(without_trailing_alpha) or key,
        "-".join(both) or key,
    ]
    seen: set[str] = set()
    unique: list[str] = []
    for v in variants:
        if v not in seen:
            seen.add(v)
            unique.append(v)
    return unique


def period_of(iso_date: str) -> str:
    return iso_date[:7]


def parse_date(iso_date: str) -> date:
    return date.fromisoformat(iso_date)


def mark_duplicates(
    lines: list[InvoiceLine],
    existing: Iterable[tuple[str, str, str, int]] = (),
) -> None:
    """Flag all-but-first duplicates: same side, GSTIN, invoice_key, total within Rs 1.

    `existing` holds `(side, gstin, invoice_key, total_paise)` of lines already stored, so
    re-uploads and multi-snapshot periods are compared against them. 100 paise passes, 101
    does not.
    """
    seen: dict[tuple[str, str, str], list[int]] = {}
    for side, gstin, key, total in existing:
        seen.setdefault((side, gstin.upper(), key), []).append(total)
    for line in lines:
        if not line.invoice_key:
            continue
        k = (line.side, line.gstin.upper(), line.invoice_key)
        totals = seen.setdefault(k, [])
        if any(abs(line.total_paise - t) <= DUPLICATE_TOLERANCE_PAISE for t in totals):
            line.is_duplicate = True
        totals.append(line.total_paise)


def classify_doc_type(doc_type: str, invoice_no: str) -> str:
    """Credit/debit note from the CN/CR or DN/DR prefix when no column said otherwise."""
    if doc_type and doc_type != "invoice":
        return doc_type
    match = DOC_TYPE_PREFIX_RE.match(invoice_no.strip().upper())
    if match:
        return "credit_note" if match.group(1) in {"CN", "CR"} else "debit_note"
    return "invoice"


def pair_amendments(lines: Sequence[InvoiceLine]) -> dict[str, str]:
    """Map amendment line_id -> original line_id (same side, supplier and invoice key)."""
    originals: dict[tuple[str, str, str], str] = {}
    for line in lines:
        if line.amendment_of or line.doc_type == "amendment":
            continue
        originals.setdefault((line.side, line.gstin.upper(), line.invoice_key), line.line_id)
    pairs: dict[str, str] = {}
    for line in lines:
        if not line.amendment_of:
            continue
        key = invoice_key_from_norm(normalise_invoice_no(line.amendment_of))
        original = originals.get((line.side, line.gstin.upper(), key))
        if original is not None and original != line.line_id:
            pairs[line.line_id] = original
    return pairs


def build_line(**kwargs: object) -> InvoiceLine:
    """Normalise a parsed row into an InvoiceLine (validation keeps rows, flags them)."""
    line = InvoiceLine(**kwargs)  # type: ignore[arg-type]
    line.invoice_no_norm = normalise_invoice_no(line.invoice_no)
    line.invoice_key = invoice_key_from_norm(line.invoice_no_norm)
    line.invoice_key_variants = key_variants(line.invoice_key)
    line.doc_type = classify_doc_type(line.doc_type, line.invoice_no)
    g = line.gstin.upper()
    line.gstin = g
    line.gstin_valid = gstin_is_valid(g)
    line.pan = gstin_pan(g)
    line.state = state_code(g)
    line.period = period_of(line.invoice_date)
    return line
