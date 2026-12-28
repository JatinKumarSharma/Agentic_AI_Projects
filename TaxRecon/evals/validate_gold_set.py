"""Validate gold-v0.jsonl against gold_set/schema.json (plan 05 §18.2)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import jsonschema

HERE = Path(__file__).resolve().parent
GOLD_SET_DIR = HERE / "gold_set"


def validate(path: Path | None = None) -> tuple[bool, list[str]]:
    schema = json.loads((GOLD_SET_DIR / "schema.json").read_text(encoding="utf-8"))
    gold = path or GOLD_SET_DIR / "gold-v0.jsonl"
    errors: list[str] = []
    names: set[str] = set()
    for i, line in enumerate(gold.read_text(encoding="utf-8").splitlines(), 1):
        if not line.strip():
            continue
        case = json.loads(line)
        try:
            jsonschema.validate(case, schema)
        except jsonschema.ValidationError as exc:
            errors.append(f"line {i}: {exc.message}")
        if case.get("name") in names:
            errors.append(f"line {i}: duplicate name {case.get('name')}")
        names.add(case.get("name", ""))
        reg_ids = {r["line_id"] for r in case.get("register", [])}
        two_ids = {r["line_id"] for r in case.get("gstr2b", [])}
        for pair in case.get("expected_pairs", []):
            if pair["register"] not in reg_ids or pair["gstr2b"] not in two_ids:
                errors.append(f"line {i}: pair {pair} references unknown line ids")
    return not errors, errors


if __name__ == "__main__":
    ok, errs = validate()
    for e in errs:
        print(e, file=sys.stderr)
    print("GOLD SET OK" if ok else "GOLD SET INVALID")
    raise SystemExit(0 if ok else 1)
