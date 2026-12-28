"""Invoice-line normalisation: keys, variants, doc types, duplicates (plan 05 §7.3)."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass, field
from datetime import date

from taxrecon.engine.gstin import pan as gstin_pan
from taxrecon.engine.gstin import state_code

ALPHA_RUN_RE = re.compile(r"[A-Z]+")
DIGIT_RUN_RE = re.compile(r"[0-9]+")

NOISE_TOKENS: frozenset[str] = frozenset({"INVOICE", "INV", "TAX", "BILL"})

DOC_TYPES = ("invoice", "credit_note", "debit_note")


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


def mark_duplicates(lines: list[InvoiceLine]) -> None:
    """Flag all-but-first of (same side, gstin, key, total within Rs 1)."""
    seen: dict[tuple[str, str, str, int], int] = {}
    for line in lines:
        if not line.invoice_key:
            continue
        total_bucket = line.total_paise // 100
        k = (line.side, line.gstin, line.invoice_key, total_bucket)
        if k in seen:
            line.is_duplicate = True
        else:
            seen[k] = 1


def build_line(**kwargs: object) -> InvoiceLine:
    """Normalise a parsed row into an InvoiceLine (validation keeps rows, flags them)."""
    line = InvoiceLine(**kwargs)  # type: ignore[arg-type]
    line.invoice_no_norm = normalise_invoice_no(line.invoice_no)
    line.invoice_key = invoice_key_from_norm(line.invoice_no_norm)
    line.invoice_key_variants = key_variants(line.invoice_key)
    g = line.gstin.upper()
    line.gstin_valid = len(g) == 15 and state_code(g) is not None
    line.pan = gstin_pan(g)
    line.state = state_code(g)
    line.period = period_of(line.invoice_date)
    return line
