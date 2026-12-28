"""Engine eval over the gold set (plan 05 §18.2, task P0-07).

Usage:
    python -m evals.run_engine_eval            # report only
    python -m evals.run_engine_eval --gate     # exit 1 when gates fail
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from taxrecon.engine import matching
from taxrecon.engine.normalise import build_line

EVALS_DIR = Path(__file__).resolve().parent
GOLD = EVALS_DIR / "gold_set" / "gold-v0.jsonl"
REPORT = EVALS_DIR / "reports" / "engine-spike.json"

GATES = {
    "match_precision_min": 0.995,
    "false_match_max": 0,
    "match_recall_min": 0.97,
}


def load_gold(path: Path) -> list[dict]:
    return [
        json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()
    ]


def run_eval(gold_path: Path) -> dict:
    cases = load_gold(gold_path)
    per_case = []
    totals = {
        "matched": 0,
        "wrong_pair": 0,
        "open": 0,
        "missing": 0,
        "ambiguous": 0,
        "expected_pairs": 0,
    }
    for case in cases:
        reg = [
            build_line(
                side="register",
                line_id=row["line_id"],
                gstin=row["gstin"],
                invoice_no=row["invoice_no"],
                invoice_date=row["invoice_date"],
                taxable_paise=row["taxable_paise"],
                total_paise=row["total_paise"],
                igst_paise=row.get("igst_paise", 0),
                cgst_paise=row.get("cgst_paise", 0),
                sgst_paise=row.get("sgst_paise", 0),
                cess_paise=row.get("cess_paise", 0),
                doc_type=row.get("doc_type", "invoice"),
            )
            for row in case["register"]
        ]
        two = [
            build_line(
                side="gstr2b",
                line_id=row["line_id"],
                gstin=row["gstin"],
                invoice_no=row["invoice_no"],
                invoice_date=row["invoice_date"],
                taxable_paise=row["taxable_paise"],
                total_paise=row["total_paise"],
                igst_paise=row.get("igst_paise", 0),
                cgst_paise=row.get("cgst_paise", 0),
                sgst_paise=row.get("sgst_paise", 0),
                cess_paise=row.get("cess_paise", 0),
                doc_type=row.get("doc_type", "invoice"),
            )
            for row in case["gstr2b"]
        ]
        result = matching.match(reg, two)
        expected = {p["register"]: p["gstr2b"] for p in case["expected_pairs"]}
        totals["expected_pairs"] += len(expected)
        reg_ids = {r["line_id"] for r in case["register"]}
        expected_items = set(expected.items())
        for rid, out in result.outcomes.items():
            if (
                rid in reg_ids
                and out.bucket in {"matched", "matched_with_diff"}
                and (rid, out.counterpart_line_id) not in expected_items
            ):
                totals["wrong_pair"] += 1
        case_out = {"case": case.get("name", ""), "pairs": []}
        for reg_id, want_2b in expected.items():
            got = result.outcomes.get(reg_id)
            bucket = got.bucket if got else "?"
            if (
                bucket in {"matched", "matched_with_diff"}
                and got is not None
                and got.counterpart_line_id == want_2b
            ):
                totals["matched"] += 1
                ok = True
            elif bucket in {"matched", "matched_with_diff"}:
                totals["wrong_pair"] += 1
                ok = False
            else:
                totals[
                    {"open": "open", "missing": "missing", "ambiguous": "ambiguous"}.get(
                        bucket, bucket
                    )
                ] += 1
                ok = False
            case_out["pairs"].append(
                {"register": reg_id, "expected_2b": want_2b, "bucket": bucket, "ok": ok}
            )
        per_case.append(case_out)

    matched = totals["matched"]
    precision = (
        matched / (matched + totals["wrong_pair"]) if (matched + totals["wrong_pair"]) else 1.0
    )
    recall = matched / totals["expected_pairs"] if totals["expected_pairs"] else 1.0
    return {
        "gold": gold_path.name,
        "totals": totals,
        "match_precision": round(precision, 4),
        "match_recall": round(recall, 4),
        "false_match": totals["wrong_pair"],
        "per_case": per_case,
        "gates": GATES,
        "pass": (
            precision >= GATES["match_precision_min"]
            and totals["wrong_pair"] <= GATES["false_match_max"]
            and recall >= GATES["match_recall_min"]
        ),
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--gate", action="store_true")
    parser.add_argument("--gold", type=Path, default=GOLD)
    args = parser.parse_args()
    report = run_eval(args.gold)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in report.items() if k != "per_case"}, indent=2))
    if args.gate and not report["pass"]:
        print("ENGINE EVAL GATE FAILED", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
