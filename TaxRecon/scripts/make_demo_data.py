"""Write the demo fixtures and manifest to `demo/fixtures/` (plan 05 §19).

    PYTHONPATH=src python scripts/make_demo_data.py [--out demo/fixtures]

The files are byte-for-byte what `taxrecon.demo.seed.reset_demo_org` uploads
through the real parsers, so a fixture diff explains any engine-output change.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from taxrecon.demo import dataset

FILES = {
    "register_2026_09.csv": "register_2026_09_csv",
    "gstr2b_2026_09.json": "gstr2b_2026_09_json",
    "register_2026_10.csv": "register_2026_10_csv",
    "gstr2b_2026_10.json": "gstr2b_2026_10_json",
}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", default="demo/fixtures", help="output directory")
    args = parser.parse_args()

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    payload = dataset.fixtures()
    for filename, key in FILES.items():
        (out_dir / filename).write_text(payload[key], encoding="utf-8", newline="\n")
    (out_dir / "manifest.json").write_text(
        json.dumps(payload["manifest"], indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
        newline="\n",
    )
    print(f"wrote {len(FILES) + 1} files to {out_dir}")


if __name__ == "__main__":
    main()
