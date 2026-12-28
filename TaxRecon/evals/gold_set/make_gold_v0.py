"""Generate gold-v0.jsonl: 50 synthetic cases covering the labelling guide.

Run from the repo root:  python evals/gold_set/make_gold_v0.py
Deterministic (fixed seed); safe to re-run, output is byte-stable.
"""

from __future__ import annotations

import json
import random
from pathlib import Path

OUT = Path(__file__).resolve().parent / "gold-v0.jsonl"

# Synthetic supplier GSTINs (valid state prefixes; check digits filled in below).
B36 = "0123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def gstin(state: str, pan: str) -> str:
    g14 = f"{state}{pan}1Z"  # 2 state + 10 PAN + 1 entity code + 'Z'
    total = sum(B36.index(c) * (1 if i % 2 == 0 else 2) for i, c in enumerate(g14))
    return g14 + B36[(36 - total % 36) % 36]


S1 = gstin("27", "AAAPZ1234C")  # Maharashtra supplier
S2 = gstin("29", "BBBQU5678D")  # Karnataka supplier
S3 = gstin("07", "CCCPR9012E")  # Delhi supplier
TYPO_S1 = gstin("27", "AAAPZ1234C")[:-1] + ("W" if gstin("27", "AAAPZ1234C")[-1] != "W" else "V")


def row(line_id: str, g: str, no: str, date: str, taxable: int, rate: float = 0.18) -> dict:
    tax = round(taxable * rate)
    return {
        "line_id": line_id,
        "gstin": g,
        "invoice_no": no,
        "invoice_date": date,
        "taxable_paise": taxable,
        "total_paise": taxable + tax,
        "doc_type": "invoice",
    }


def case(
    name: str, register: list[dict], gstr2b: list[dict], expected: list[tuple[str, str]]
) -> dict:
    return {
        "name": name,
        "register": register,
        "gstr2b": gstr2b,
        "expected_pairs": [{"register": r, "gstr2b": b} for r, b in expected],
    }


def build_cases() -> list[dict]:
    rng = random.Random(202604)
    cases: list[dict] = []
    # 1-10: exact T0 matches with varied suppliers/amounts/dates
    for i in range(10):
        n = i + 1
        g = [S1, S2, S3][i % 3]
        d = f"2026-0{4 + i % 3}-1{i % 9}"
        t = (1000 + 137 * i) * 100
        reg = [row("r1", g, f"INV-{n:04d}", d, t)]
        two = [row("b1", g, f"INV-{n:04d}", d, t)]
        cases.append(case(f"t0_exact_{i + 1}", reg, two, [("r1", "b1")]))

    # 11-18: separator / ordering variants (T1)
    variants = [
        ("2026/INV-11", "INV-11/2026"),
        ("INV-12/A", "A-INV-12"),
        ("BILL/0013", "0013/BILL"),
        ("2027-INV-14", "INV-14-2027"),
        ("INV0015A", "A0015INV"),
        ("MR-16/2627", "16-MR/2627"),
        ("AB/0017/2627", "0017-AB"),
        ("INV/0018/27", "0018-INV"),
    ]
    for i, (a, b) in enumerate(variants):
        g = [S1, S2][i % 2]
        t = (2000 + 91 * i) * 100
        reg = [row("r1", g, a, "2026-05-02", t)]
        two = [row("b1", g, b, "2026-05-02", t)]
        cases.append(case(f"t1_variant_{i + 1}", reg, two, [("r1", "b1")]))

    # 19-24: rounding differences within Rs 1, and tax-head mismatch (matched_with_diff)
    r = rng.sample(range(1000, 9000), 6)
    for i, base in enumerate(r):
        g = [S1, S2, S3][i % 3]
        total = base * 100 + (i % 2)  # 1 paise apart
        reg = [row("r1", g, f"RND-{i}", "2026-04-11", base * 100, rate=0.0)]
        reg[0]["total_paise"] = total
        two = [row("b1", g, f"RND-{i}", "2026-04-11", base * 100, rate=0.0)]
        two[0]["total_paise"] = total + (1 - (i % 2)) - (i % 2)
        cases.append(case(f"rounding_{i + 1}", reg, two, [("r1", "b1")]))
    # tax-head mismatch: same invoice and total, different IGST vs CGST/SGST split
    # (bucket matched_with_diff, plan 05 §7.4)
    head_cases = [
        ("TH-0", 100000, 118000, {"igst_paise": 18000}, {"cgst_paise": 9000, "sgst_paise": 9000}),
        ("TH-1", 200000, 236000, {"cgst_paise": 18000, "sgst_paise": 18000}, {"igst_paise": 36000}),
    ]
    for i, (no, taxable, total, heads_r, heads_b) in enumerate(head_cases):
        g = [S1, S2][i]
        reg = [
            {
                "line_id": "r1",
                "gstin": g,
                "invoice_no": no,
                "invoice_date": "2026-06-01",
                "taxable_paise": taxable,
                "total_paise": total,
                "doc_type": "invoice",
                **heads_r,
            }
        ]
        two = [
            {
                "line_id": "b1",
                "gstin": g,
                "invoice_no": no,
                "invoice_date": "2026-06-01",
                "taxable_paise": taxable,
                "total_paise": total,
                "doc_type": "invoice",
                **heads_b,
            }
        ]
        cases.append(case(f"tax_head_diff_{i + 1}", reg, two, [("r1", "b1")]))

    # 25-30: open / missing
    for i in range(3):
        g = [S1, S2, S3][i]
        t = (5000 + i) * 100
        cases.append(
            case(
                f"open_register_only_{i + 1}", [row("r1", g, f"OPEN-{i}", "2026-04-20", t)], [], []
            )
        )
    for i in range(3):
        g = [S1, S2, S3][i]
        t = (6000 + i) * 100
        cases.append(
            case(f"missing_2b_only_{i + 1}", [], [row("b1", g, f"MISS-{i}", "2026-04-20", t)], [])
        )

    # 31-34: credit notes and doc-type separation
    cn_reg = [row("r1", S1, "CN-31", "2026-05-15", 50000)]
    cn_reg[0]["doc_type"] = "credit_note"
    cn_two = [dict(cn_reg[0], line_id="b1")]
    cases.append(case("credit_note_exact", cn_reg, cn_two, [("r1", "b1")]))
    reg = [row("r1", S1, "INV-32", "2026-05-15", 100000)]
    cn = [dict(row("b1", S1, "INV-32", "2026-05-15", 100000), doc_type="credit_note")]
    cases.append(case("credit_note_vs_invoice_no_match", reg, cn, []))
    reg = [row("r1", S2, "INV-33", "2026-05-15", 100000)]
    reg[0]["doc_type"] = "debit_note"
    two = [dict(row("b1", S2, "INV-33", "2026-05-15", 100000), doc_type="invoice")]
    cases.append(case("debit_note_vs_invoice_no_match", reg, two, []))
    dn = [row("r1", S3, "DN-34", "2026-05-15", 75000)]
    dn[0]["doc_type"] = "debit_note"
    cases.append(case("debit_note_exact", dn, [dict(dn[0], line_id="b1")], [("r1", "b1")]))

    # 35-38: duplicates on the register side
    for i in range(2):
        g = [S1, S2][i]
        t = (7000 + i) * 100
        reg = [
            row("r1", g, f"DUP-{i}", "2026-04-22", t),
            row("r2", g, f"dup  {i}", "2026-04-23", t + 50),
        ]
        two = [row("b1", g, f"DUP-{i}", "2026-04-22", t)]
        cases.append(case(f"duplicate_register_{i + 1}", reg, two, [("r1", "b1")]))
    for i in range(2):
        g = [S1, S3][i]
        t = (8000 + i) * 100
        reg = [row("r1", g, f"DUP2-{i}", "2026-04-22", t)]
        two = [
            row("b1", g, f"DUP2-{i}", "2026-04-22", t),
            dict(row("b2", g, f"DUP2-{i}", "2026-04-22", t)),
        ]
        # two identical 2B lines claim one register line: >=2 accepted candidates -> ambiguous
        cases.append(case(f"duplicate_2b_ambiguous_{i + 1}", reg, two, []))

    # 39-42: same supplier, near-identical amounts, different invoices (ambiguity)
    for i in range(2):
        g = S1
        t = 90_000 + i * 100
        reg = [
            row("r1", g, f"AMB-{i}-A", "2026-04-25", t),
            row("r2", g, f"AMB-{i}-B", "2026-04-25", t),
        ]
        two = [row("b1", g, f"AMB-{i}-A", "2026-04-25", t)]
        cases.append(case(f"ambiguous_pair_{i + 1}", reg, two, [("r1", "b1")]))

    # 43-46: GSTIN typo, same PAN (penalised, never auto-accepted); different supplier
    reg = [row("r1", TYPO_S1, "INV-43", "2026-04-25", 45000)]
    two = [row("b1", S1, "INV-43", "2026-04-25", 45000)]
    cases.append(case("gstin_typo_same_pan_never_auto_accepted", reg, two, []))
    reg = [row("r1", S2, "INV-44", "2026-04-25", 45000)]
    two = [row("b1", S3, "INV-44", "2026-04-25", 45000)]
    cases.append(case("same_invoice_two_suppliers_no_match", reg, two, []))
    reg = [
        row("r1", S1, "INV-45", "2026-04-25", 45000),
        row("r2", S2, "INV-45", "2026-04-25", 45000),
    ]
    two = [
        row("b1", S1, "INV-45", "2026-04-25", 45000),
        row("b2", S2, "INV-45", "2026-04-25", 45000),
    ]
    cases.append(
        case("same_invoice_no_different_suppliers", reg, two, [("r1", "b1"), ("r2", "b2")])
    )
    reg = [row("r1", S1, "INV-46-01", "2026-04-25", 10000)]
    two = [row("b1", S1, "INV-46-02", "2026-06-30", 10000)]  # 66 days apart: outside T2 window
    cases.append(case("date_window_exceeded_no_match", reg, two, []))

    # 47-50: mixed multi-line scenarios
    reg = [
        row("r1", S1, "INV-47", "2026-04-25", 100000),
        row("r2", S2, "INV-48", "2026-04-26", 200000),
        row("r3", S3, "INV-49", "2026-04-27", 300000),
    ]
    two = [
        dict(row("b1", S1, "INV-47", "2026-04-25", 100000)),
        dict(row("b2", S2, "INV-48", "2026-04-26", 200000)),
    ]
    cases.append(case("mixed_three_register_two_2b", reg, two, [("r1", "b1"), ("r2", "b2")]))
    reg = [row("r1", S1, "2026/INV-50", "2026-04-25", 111000)]
    two = [
        row("b1", S1, "INV-50/2026", "2026-04-25", 111000),
        dict(row("b2", S2, "INV-50", "2026-04-25", 111111)),
    ]
    cases.append(case("mixed_variant_plus_distractor", reg, two, [("r1", "b1")]))
    reg = [
        row("r1", S1, "INV-51", "2026-04-25", 50000),
        dict(row("r2", S1, "INV-51", "2026-04-25", 50000), doc_type="credit_note"),
    ]
    two = [dict(row("b1", S1, "INV-51", "2026-04-25", 50000), doc_type="credit_note")]
    cases.append(case("mixed_invoice_and_credit_note_same_no", reg, two, [("r2", "b1")]))
    reg = [
        row("r1", S3, "INV-52", "2026-04-25", 88000),
        row("r2", S3, "INV-52-DUP", "2026-04-25", 88000),
    ]
    two = [row("b1", S3, "INV-52", "2026-04-25", 88000)]
    cases.append(case("mixed_same_key_two_register_lines", reg, two, [("r1", "b1")]))
    return cases


def main() -> None:
    cases = build_cases()
    lines = [json.dumps(c, ensure_ascii=False, sort_keys=True) for c in cases]
    OUT.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"wrote {len(cases)} cases to {OUT}")


if __name__ == "__main__":
    main()
