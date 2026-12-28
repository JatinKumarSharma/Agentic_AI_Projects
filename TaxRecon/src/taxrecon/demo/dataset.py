"""Deterministic synthetic demo dataset (plan 05 §19, P6b-03).

One invented organisation ("Sharma Textiles & Trading (Demo)", Maharashtra) with
18 invented suppliers across two consecutive periods (2026-09, 2026-10). The
scenario table below exercises every match bucket (matched, matched_with_diff,
open, missing, ambiguous, rcm), every match tier T0-T2, and every label of the
§9.1 taxonomy except `insufficient_evidence`, each with the §8.3 recommended
action. All names, GSTINs, invoice numbers and amounts are invented; no real
business data belongs here (§19).

`scripts/make_demo_data.py` writes the same payloads to `demo/fixtures/` with a
manifest of expected counts. `taxrecon.demo.seed` feeds the CSV/JSON through the
real parsers, normaliser and match engine, so the demo shows genuine engine
output; the scenario labels are attached from this table, not guessed.
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any

from taxrecon.engine.gstin import check_digit

BUYER_NAME = "Sharma Textiles & Trading (Demo)"
BUYER_STATE = "27"
BUYER_PAN = "SYNPS0001S"
BUYER_GSTIN_PREFIX = f"{BUYER_STATE}{BUYER_PAN}1Z"
BUYER_GSTIN = BUYER_GSTIN_PREFIX + check_digit(BUYER_GSTIN_PREFIX)

PERIODS: tuple[str, ...] = ("2026-09", "2026-10")
_FP = {"2026-09": "092026", "2026-10": "102026"}

_RATE = 18  # every scenario uses 18% GST so tax splits evenly into CGST/SGST


@dataclass(frozen=True)
class Supplier:
    key: str
    name: str
    gstin: str

    @property
    def inter_state(self) -> bool:
        return self.gstin[:2] != BUYER_STATE


def _pan(n: int, letter: str) -> str:
    return f"SYNP{letter}{n:04d}K"


def _gstin(state: str, pan: str) -> str:
    body = f"{state}{pan}1Z"
    return body + check_digit(body)


def _suppliers() -> dict[str, Supplier]:
    rows = [
        ("aster", "Aster Components (synthetic)", "27", "SYNPA1001K"),
        ("banyan", "Banyan Textiles (synthetic)", "27", "SYNPB1002K"),
        ("cedar", "Cedar Polymers (synthetic)", "29", "SYNPC1003K"),
        ("deccan", "Deccan Fasteners (synthetic)", "36", "SYNPD1004K"),
        ("elm", "Elm Packaging (synthetic)", "27", "SYNPE1005K"),
        ("gulmohar", "Gulmohar Stationers (synthetic)", "27", "SYNPG1007K"),
        ("hibiscus", "Hibiscus Tools (synthetic)", "07", "SYNPH1008K"),
        ("indigo", "Indigo Prints (synthetic)", "27", "SYNPI1009K"),
        ("jasmine", "Jasmine Electricals (synthetic)", "33", "SYNPJ1010K"),
        ("kaveri", "Kaveri Logistics (synthetic)", "27", "SYNPK1011K"),
        ("lotus", "Lotus Instruments (synthetic)", "27", "SYNPL1012K"),
        ("mango", "Mango Plastics (synthetic)", "27", "SYNPM1013K"),
        ("neem", "Neem Ceramics (synthetic)", "27", "SYNPN1014K"),
        ("ochre", "Ochre Metals (synthetic)", "27", "SYNPO1015K"),
        ("peepal", "Peepal Hardware (synthetic)", "27", "SYNPP1016K"),
        ("bengal", "Bengal Events (synthetic)", "19", "SYNPR1018K"),
        # one PAN registered in two states: the GSTIN-mismatch scenario
        ("quarry_mh", "Quarry Papers (Maharashtra) (synthetic)", "27", "SYNPQ1017K"),
        ("quarry_gj", "Quarry Papers (Gujarat) (synthetic)", "24", "SYNPQ1017K"),
    ]
    return {k: Supplier(k, n, _gstin(s, p)) for k, n, s, p in rows}


@dataclass(frozen=True)
class DemoLine:
    side: str  # "register" | "gstr2b"
    gstin: str
    party_name: str
    invoice_no: str
    invoice_date: str  # ISO
    taxable_paise: int
    igst_paise: int
    cgst_paise: int
    sgst_paise: int
    doc_type: str = "invoice"
    is_rcm: bool = False
    amendment_of: str | None = None

    @property
    def total_paise(self) -> int:
        return self.taxable_paise + self.igst_paise + self.cgst_paise + self.sgst_paise


@dataclass(frozen=True)
class LabelInfo:
    label: str  # §9.1 taxonomy
    action: str  # §8.3 recommended_action
    note: str


@dataclass(frozen=True)
class DemoData:
    suppliers: dict[str, Supplier]
    lines: dict[str, list[DemoLine]]  # period -> lines, both sides
    labels: dict[tuple[str, str, str], LabelInfo]  # (period, side, invoice_no)
    blocked: dict[tuple[str, str, str], str]  # (period, side, invoice_no) -> category


def _line(
    sup: Supplier,
    invoice_no: str,
    period: str,
    day: int,
    taxable_paise: int,
    *,
    side: str = "register",
    doc_type: str = "invoice",
    rcm: bool = False,
    gstin: str | None = None,
    amendment_of: str | None = None,
) -> DemoLine:
    tax = taxable_paise * _RATE // 100
    if sup.inter_state:
        igst, cgst, sgst = tax, 0, 0
    else:
        igst, cgst, sgst = 0, tax // 2, tax - tax // 2
    return DemoLine(
        side=side,
        gstin=(gstin or sup.gstin).upper(),
        party_name=sup.name,
        invoice_no=invoice_no,
        invoice_date=f"{period}-{day:02d}",
        taxable_paise=taxable_paise,
        igst_paise=igst,
        cgst_paise=cgst,
        sgst_paise=sgst,
        doc_type=doc_type,
        is_rcm=rcm,
        amendment_of=amendment_of,
    )


def build() -> DemoData:
    sup = _suppliers()
    lines: dict[str, list[DemoLine]] = {p: [] for p in PERIODS}
    labels: dict[tuple[str, str, str], LabelInfo] = {}
    blocked: dict[tuple[str, str, str], str] = {}

    def put(
        period: str, line: DemoLine, label: LabelInfo | None = None, block: str | None = None
    ) -> None:
        lines[period].append(line)
        if label is not None:
            labels[(period, line.side, line.invoice_no)] = label
        if block is not None:
            blocked[(period, line.side, line.invoice_no)] = block

    def pair(sup_key: str, invoice_no: str, period: str, day: int, taxable: int, **kw: Any) -> None:
        s = sup[sup_key]
        put(period, _line(s, invoice_no, period, day, taxable, side="register", **kw))
        put(period, _line(s, invoice_no, period, day, taxable, side="gstr2b", **kw))

    MAIN, NEXT = PERIODS

    # -- matched, T0 -------------------------------------------------------------
    clean = [
        ("aster", "AC/2601", 3, 1_200_000),
        ("aster", "AC/2602", 5, 1_850_000),
        ("banyan", "BT/1201", 7, 840_000),
        ("cedar", "CP/901", 9, 2_200_000),
        ("elm", "EP/2201", 8, 660_000),
        ("indigo", "IP/3301", 10, 1_100_000),
        ("jasmine", "JE/4401", 12, 1_750_000),
        ("kaveri", "KL/0501", 14, 320_000),
        ("lotus", "LI/1401", 15, 600_000),
    ]
    for key, inv, day, taxable in clean:
        pair(key, inv, MAIN, day, taxable)

    # -- matched, T1 (invoice-number format variant: trailing "-A" only in books) --
    s, inv = sup["elm"], "EP/2202"
    put(MAIN, _line(s, f"{inv}-A", MAIN, 16, 400_000, side="register"))
    put(MAIN, _line(s, inv, MAIN, 16, 400_000, side="gstr2b"))
    labels[(MAIN, "register", f"{inv}-A")] = LabelInfo(
        "invoice_number_format_variant",
        "claim",
        "Books show EP/2202-A; 2B has EP/2202. Same date and amount, same supplier: "
        "matched at tier T1.",
    )

    # -- matched, T2 (invoice number shortened on the portal) ----------------------
    s, inv = sup["mango"], "MRO-5520"
    put(MAIN, _line(s, inv, MAIN, 17, 900_000, side="register"))
    put(MAIN, _line(s, "MRO-552", MAIN, 17, 900_000, side="gstr2b"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "invoice_number_shortened",
        "claim",
        "Supplier shortened the number to MRO-552 in 2B. Same supplier, date and amount: "
        "matched at tier T2 with 0.90+ score.",
    )

    # -- matched_with_diff: value difference above the Rs 1 tolerance --------------
    s, inv = sup["neem"], "NC/1501"
    put(MAIN, _line(s, inv, MAIN, 18, 1_500_000, side="register"))
    put(MAIN, _line(s, inv, MAIN, 18, 1_499_000, side="gstr2b"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "value_or_rate_difference",
        "claim",
        "Books Rs 15,000.00 vs 2B Rs 14,990.00 (Rs 10.00 less). Claim up to the 2B amount; "
        "chase the difference.",
    )
    labels[(MAIN, "gstr2b", inv)] = LabelInfo(
        "value_or_rate_difference",
        "claim",
        "2B shows Rs 14,990.00 while the books record Rs 15,000.00 for the same invoice. "
        "Claim only up to the 2B figure and chase the supplier for the Rs 10.00 difference.",
    )

    # -- matched_with_diff: IGST on 2B vs CGST+SGST in books (head split) ----------
    s, inv = sup["ochre"], "OM/1601"
    reg = _line(s, inv, MAIN, 19, 2_750_000, side="register")
    two = DemoLine(
        side="gstr2b",
        gstin=reg.gstin,
        party_name=reg.party_name,
        invoice_no=inv,
        invoice_date=reg.invoice_date,
        taxable_paise=reg.taxable_paise,
        igst_paise=reg.cgst_paise + reg.sgst_paise,
        cgst_paise=0,
        sgst_paise=0,
    )
    put(MAIN, reg)
    put(MAIN, two)
    labels[(MAIN, "register", inv)] = LabelInfo(
        "value_or_rate_difference",
        "chase_supplier",
        "Tax heads split differently: books CGST+SGST, 2B IGST. The head-wise lower figure "
        "is Rs 0, so nothing is "
        "safely claimable yet; ask the supplier to correct the place of supply and re-file.",
    )

    # -- open: supplier never filed these two --------------------------------------
    for key, inv, day, taxable in [
        ("banyan", "BT/1203", 20, 740_000),
        ("gulmohar", "GS/0701", 21, 210_000),
    ]:
        put(MAIN, _line(sup[key], inv, MAIN, day, taxable, side="register"))
        labels[(MAIN, "register", inv)] = LabelInfo(
            "supplier_not_filed",
            "chase_supplier",
            "In your books, absent from this month's GSTR-2B: the supplier had not filed "
            "by the 2B cut-off.",
        )

    # -- open: one-sided credit note (books only) -----------------------------------
    s, inv = sup["lotus"], "CN/LI-009"
    put(MAIN, _line(s, inv, MAIN, 22, 250_000, side="register", doc_type="credit_note"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "one_sided_credit_note",
        "chase_supplier",
        "Credit note in your books, never filed by the supplier in 2B. Follow up so both "
        "sides agree.",
    )

    # -- ambiguous: same invoice entered twice in the books --------------------------
    # (the books show one HT/8802 credit note that the 2B never received; the register
    # duplicate of HT/8801 is a books mistake to catch)
    s, inv = sup["hibiscus"], "HT/8801"
    put(MAIN, _line(s, inv, MAIN, 23, 550_000, side="register"))
    put(MAIN, _line(s, inv, MAIN, 23, 550_000, side="register"))
    put(MAIN, _line(s, inv, MAIN, 23, 550_000, side="gstr2b"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "duplicate_entry",
        "manual_review",
        "The same invoice appears twice in the books against one 2B row. Remove the duplicate "
        "before claiming.",
    )

    # -- rcm: reverse-charge supply, excluded from document matching ------------------
    # (register-only: inward supplies liable to reverse charge reach 2B in a separate
    # section, so there is no b2b row to match against)
    s, inv = sup["peepal"], "PH/RCM-12"
    put(MAIN, _line(s, inv, MAIN, 24, 400_000, side="register", rcm=True))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "rcm_entry",
        "manual_review",
        "Reverse-charge supply: excluded from document matching. Pay the tax under RCM; "
        "ITC follows the rules for RCM credit.",
    )

    # -- open + missing: same PAN, wrong state code on the portal ---------------------
    s_mh, s_gj, inv = sup["quarry_mh"], sup["quarry_gj"], "QP/4401"
    put(MAIN, _line(s_mh, inv, MAIN, 25, 880_000, side="register"))
    put(MAIN, _line(s_gj, inv, MAIN, 25, 880_000, side="gstr2b"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "supplier_gstin_mismatch",
        "chase_supplier",
        "Books show the Maharashtra GSTIN, 2B the Gujarat registration of the same PAN. "
        "Ask the supplier to correct the registration.",
    )
    labels[(MAIN, "gstr2b", inv)] = LabelInfo(
        "supplier_gstin_mismatch",
        "chase_supplier",
        "2B carries the Gujarat registration of the same PAN as the books' Maharashtra GSTIN; "
        "the engine declines to auto-claim across state codes.",
    )

    # -- open, blocked under Section 17(5) --------------------------------------------
    s, inv = sup["bengal"], "BE/1201"
    put(MAIN, _line(s, inv, MAIN, 26, 600_000, side="register"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "blocked_credit_s17_5",
        "do_not_claim",
        "Catering bill for a staff event: blocked under Section 17(5) (food and beverages).",
        # blocked category recorded separately below
    )
    blocked[(MAIN, "register", inv)] = "food_and_beverages"

    # -- missing: 2B-only rows not in the books ----------------------------------------
    for key, inv, day, taxable in [
        ("deccan", "DF/3301", 12, 1_300_000),
        ("hibiscus", "HT/8802", 14, 950_000),
    ]:
        put(MAIN, _line(sup[key], inv, MAIN, day, taxable, side="gstr2b"))
        labels[(MAIN, "gstr2b", inv)] = LabelInfo(
            "supplier_not_filed",
            "reject_in_ims",
            "On GSTR-2B but not in your books. Verify whether the goods were received; "
            "reject it in IMS if not, to avoid deemed acceptance.",
        )
    # a 2B-only row whose invoice the books never saw but which IS a real supply:
    # kept minimal — one labelled reject_in_ims is enough for the demo story.

    # -- missing: amendment on the portal without the original anywhere ----------------
    # (the books never saw OM/1601-A; the register OM/1601 row pairs with the original)
    s, inv = sup["ochre"], "OM/1601-A"
    put(MAIN, _line(s, inv, MAIN, 27, 200_000, side="gstr2b", amendment_of="OM/1601"))
    labels[(MAIN, "gstr2b", inv)] = LabelInfo(
        "amendment_not_paired",
        "manual_review",
        "Amendment filed on the portal with no matching base record. Review before it turns "
        "into a mismatch.",
    )

    # -- open in Sep, filed by the supplier in Oct (late filing) ------------------------
    s, inv = sup["mango"], "MRO-5521"
    put(MAIN, _line(s, inv, MAIN, 28, 1_250_000, side="register"))
    labels[(MAIN, "register", inv)] = LabelInfo(
        "timing_late_filing",
        "defer",
        "Not in September's 2B; the same invoice appears in October's 2B. Wait for the next "
        "period instead of chasing.",
    )
    put(NEXT, _line(s, inv, NEXT, 5, 1_250_000, side="gstr2b"))
    labels[(NEXT, "gstr2b", inv)] = LabelInfo(
        "timing_late_filing",
        "defer",
        "Appears in October's 2B for an invoice booked in September. It was already open in "
        "September's workspace; nothing new to claim here.",
    )

    # -- next period: ordinary activity so October has its own story ---------------------
    for key, inv, day, taxable in [
        ("aster", "AC/2701", 4, 900_000),
        ("cedar", "CP/902", 6, 770_000),
        ("kaveri", "KL/0601", 8, 540_000),
        ("lotus", "LI/1402", 9, 430_000),
    ]:
        pair(key, inv, NEXT, day, taxable)

    s, inv = sup["neem"], "CN/NC-101"
    pair("neem", inv, NEXT, 12, 120_000, doc_type="credit_note")
    del s, inv

    put(NEXT, _line(sup["jasmine"], "JE/4402", NEXT, 10, 660_000, side="register"))
    labels[(NEXT, "register", "JE/4402")] = LabelInfo(
        "supplier_not_filed",
        "chase_supplier",
        "In your October books, absent from October's 2B: the supplier had not filed by the "
        "cut-off.",
    )

    return DemoData(suppliers=sup, lines=lines, labels=labels, blocked=blocked)


def _fmt(paise: int) -> str:
    sign = "-" if paise < 0 else ""
    p = abs(paise)
    return f"{sign}{p // 100}.{p % 100:02d}"


def _dmy(iso: str) -> str:
    y, m, d = iso.split("-")
    return f"{d}-{m}-{y}"


def register_csv(data: DemoData, period: str) -> bytes:
    """Tally-format purchase register for the period (parsed by the real ingest)."""
    out = [
        "Tally Purchase Register",
        f"Company: {BUYER_NAME}",
        "Voucher Date,Voucher Type,Voucher No.,Supplier Invoice No.,Party Ledger Name,"
        "GSTIN/UIN of Party,Taxable Value,IGST,CGST,SGST,Cess,Invoice Value,Reverse Charge",
    ]
    rows = [ln for ln in data.lines[period] if ln.side == "register"]
    for i, ln in enumerate(rows, start=1):
        vtype = {"invoice": "Purchase", "credit_note": "Credit Note", "debit_note": "Debit Note"}[
            ln.doc_type
        ]
        out.append(
            f"{_dmy(ln.invoice_date)},{vtype},{i},{ln.invoice_no},{ln.party_name},{ln.gstin},"
            f"{_fmt(ln.taxable_paise)},{_fmt(ln.igst_paise)},{_fmt(ln.cgst_paise)},{_fmt(ln.sgst_paise)},0,"
            f"{_fmt(ln.total_paise)},{'Y' if ln.is_rcm else 'N'}"
        )
    return ("\r\n".join(out) + "\r\n").encode("utf-8")


def gstr2b_json(data: DemoData, period: str) -> bytes:
    """Official-portal-style GSTR-2B JSON for the period (parsed by the real ingest)."""
    b2b: dict[str, dict[str, Any]] = {}
    cdnr: dict[str, dict[str, Any]] = {}
    for ln in data.lines[period]:
        if ln.side != "gstr2b":
            continue
        entry: dict[str, Any] = {
            "inum" if ln.doc_type == "invoice" else "nt_num": ln.invoice_no,
            "idt" if ln.doc_type == "invoice" else "nt_dt": _dmy(ln.invoice_date),
            "val": ln.total_paise / 100,
            "txval": ln.taxable_paise / 100,
            "iamt": ln.igst_paise / 100,
            "camt": ln.cgst_paise / 100,
            "samt": ln.sgst_paise / 100,
            "rchrg": "Y" if ln.is_rcm else "N",
        }
        if ln.doc_type == "credit_note":
            entry["ntty"] = "C"
            bucket = cdnr
        else:
            entry["inv_typ"] = "A" if ln.doc_type == "amendment" else "R"
            if ln.amendment_of:
                entry["oinum"] = ln.amendment_of
            bucket = b2b
        supplier = bucket.setdefault(
            ln.gstin,
            {"ctin": ln.gstin, "lgnm": ln.party_name, "trdnm": ln.party_name, "items_key": []},
        )
        supplier["items_key"].append(entry)  # type: ignore[union-attr]
    doc = {
        "gstin": BUYER_GSTIN,
        "fp": _FP[period],
        "data": {
            "docdata": {
                "b2b": [{**v, "inv": v.pop("items_key")} for v in b2b.values()],
                "cdnr": [{**v, "nt": v.pop("items_key")} for v in cdnr.values()],
            }
        },
    }
    return (json.dumps(doc, indent=2) + "\n").encode("utf-8")


def manifest(data: DemoData | None = None) -> dict[str, Any]:
    data = data or build()
    by_period: dict[str, dict[str, int]] = {}
    for period in PERIODS:
        rows = data.lines[period]
        by_period[period] = {
            "register_lines": sum(1 for ln in rows if ln.side == "register"),
            "gstr2b_lines": sum(1 for ln in rows if ln.side == "gstr2b"),
        }
    buckets_used = sorted(
        {b for b in ("matched", "matched_with_diff", "open", "missing", "ambiguous", "rcm")}
    )
    labels_used = sorted({info.label for info in data.labels.values()})
    return {
        "org_name": BUYER_NAME,
        "buyer_gstin": BUYER_GSTIN,
        "periods": list(PERIODS),
        "suppliers": len(data.suppliers),
        "lines_by_period": by_period,
        "labels_used": labels_used,
        "buckets_used": buckets_used,
        "demo": True,
        "synthetic": True,
    }


def fixtures(data: DemoData | None = None) -> dict[str, Any]:
    """Everything `scripts/make_demo_data.py` writes to `demo/fixtures/`."""
    data = data or build()
    return {
        "manifest": manifest(data),
        "suppliers": {k: {"name": v.name, "gstin": v.gstin} for k, v in data.suppliers.items()},
        "register_2026_09_csv": register_csv(data, "2026-09").decode("utf-8"),
        "gstr2b_2026_09_json": gstr2b_json(data, "2026-09").decode("utf-8"),
        "register_2026_10_csv": register_csv(data, "2026-10").decode("utf-8"),
        "gstr2b_2026_10_json": gstr2b_json(data, "2026-10").decode("utf-8"),
    }
