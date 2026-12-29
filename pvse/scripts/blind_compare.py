#!/usr/bin/env python3
"""Blind A/B comparison for colony outputs (docs/plan/colony-quality-plan.md, phase C5).

Prepare: given two folders of per-brief JSON/NAL outputs (for example colony on vs flagship),
this script copies each brief's pair into ``<out>/items/`` as ``A.json`` and ``B.json`` in a
seeded random order and writes the hidden key. A reviewer (person or model) scores the items
without seeing which side produced them, then ``tally`` decodes the scorecard.

Usage:
    python scripts/blind_compare.py prepare --left colony/ --right flagship/ --out blind/
    python scripts/blind_compare.py tally --out blind/ --wins A,B,tie
"""

from __future__ import annotations

import argparse
import csv
import json
import random
import shutil
from pathlib import Path

ITEMS = ("A", "B")


def prepare(left: Path, right: Path, out: Path, *, seed: int = 7) -> dict[str, dict[str, str]]:
    left_names = sorted(path.name for path in left.glob("*.json"))
    right_names = sorted(path.name for path in right.glob("*.json"))
    common = sorted(set(left_names) & set(right_names))
    if not common:
        raise SystemExit(f"No shared JSON files between {left} and {right}")
    rng = random.Random(seed)
    items_dir = out / "items"
    if items_dir.exists():
        shutil.rmtree(items_dir)
    items_dir.mkdir(parents=True)
    key: dict[str, dict[str, str]] = {}
    for name in common:
        side = {"A": left, "B": right} if rng.random() < 0.5 else {"A": right, "B": left}
        key[name] = {"left": side["A"].name, "right": side["B"].name, "A": "left" if side["A"] == left else "right"}
        item_dir = items_dir / name[:-5]
        item_dir.mkdir(parents=True)
        for label in ITEMS:
            shutil.copy2(side[label] / name, item_dir / f"{label}.json")
    (out / "key.json").write_text(json.dumps(key, indent=2), encoding="utf-8")
    with (out / "scorecard.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle)
        writer.writerow(["brief", "winner", "notes"])
        for name in common:
            writer.writerow([name[:-5], "", ""])
    return key


def tally(key: dict[str, dict[str, str]], winners: list[str]) -> dict[str, object]:
    names = list(key)
    if len(winners) != len(names):
        raise SystemExit(f"Expected {len(names)} winners, got {len(winners)}")
    counts = {"left": 0, "right": 0, "tie": 0}
    for name, winner in zip(names, winners):
        choice = winner.strip().upper()
        if choice in {"TIE", ""}:
            counts["tie"] += 1
            continue
        if choice not in ITEMS:
            raise SystemExit(f"Winner must be A, B or tie, got {winner!r}")
        counts[key[name][choice]] += 1
    total = sum(counts.values())
    return {"briefs": total, **counts}


def _tally_command(args: argparse.Namespace) -> int:
    out = Path(args.out)
    key = json.loads((out / "key.json").read_text(encoding="utf-8"))
    winners: list[str] = []
    scorecard = out / "scorecard.csv"
    if args.wins:
        winners = [part for part in args.wins.split(",")]
    elif scorecard.exists():
        with scorecard.open(newline="", encoding="utf-8") as handle:
            winners = [row["winner"] for row in csv.DictReader(handle)]
    result = tally(key, winners)
    print(json.dumps(result, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    prep = sub.add_parser("prepare", help="Blind a pair of output folders into A/B items.")
    prep.add_argument("--left", required=True)
    prep.add_argument("--right", required=True)
    prep.add_argument("--out", required=True)
    prep.add_argument("--seed", type=int, default=7)
    tal = sub.add_parser("tally", help="Decode a filled scorecard.")
    tal.add_argument("--out", required=True)
    tal.add_argument("--wins", default="", help="Comma separated A/B/tie per brief, in sorted order.")
    args = parser.parse_args(argv)
    if args.command == "prepare":
        key = prepare(Path(args.left), Path(args.right), Path(args.out), seed=args.seed)
        print(f"Prepared {len(key)} blinded pairs in {Path(args.out) / 'items'}")
        return 0
    return _tally_command(args)


if __name__ == "__main__":
    raise SystemExit(main())
