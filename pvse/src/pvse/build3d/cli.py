"""Command-line entry for Building Studio: pvse-build3d."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from pvse.build3d.models import BuildingBrief
from pvse.build3d.planner import build_plan, check_plan


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="pvse-build3d", description="Plan a building and report its stages.")
    parser.add_argument("--floors", type=int, default=5)
    parser.add_argument("--plot-width", type=float, default=12.0)
    parser.add_argument("--plot-depth", type=float, default=10.0)
    parser.add_argument("--floor-height", type=float, default=3.2)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--stills", type=Path, default=None)
    parser.add_argument("--video", type=Path, default=None)
    parser.add_argument("--size", default="640x360")
    args = parser.parse_args(argv)
    width, height = (int(part) for part in args.size.lower().split("x", 1))
    brief = BuildingBrief(
        floors=args.floors,
        plot_width_m=args.plot_width,
        plot_depth_m=args.plot_depth,
        floor_height_m=args.floor_height,
    )
    plan = build_plan(brief)
    issues = check_plan(plan)
    print(
        json.dumps(
            {
                "title": plan.title,
                "elements": len(plan.elements),
                "stages": [{"id": s.id, "label": s.label, "days": [s.day_start, s.day_end]} for s in plan.stages],
                "issues": [issue.model_dump() for issue in issues],
            },
            indent=2,
        )
    )
    if args.out:
        args.out.write_text(plan.model_dump_json(indent=2), encoding="utf-8")
    if args.stills:
        from pvse.build3d.geometry import render_stage_stills

        print("\n".join(render_stage_stills(plan, args.stills, width, height)))
    if args.video:
        from pvse.build3d.geometry import render_plan_video

        print(render_plan_video(plan, args.video, width, height))
    return 0 if not any(issue.severity == "error" for issue in issues) else 1


if __name__ == "__main__":
    sys.exit(main())
