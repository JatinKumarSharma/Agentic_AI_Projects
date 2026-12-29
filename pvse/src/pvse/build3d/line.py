"""Building Studio stations on the assembly line (ADR 0008, L4)."""

from __future__ import annotations

import base64
import json
import math
import re
from pathlib import Path
from typing import Any, Callable, cast

from pydantic import BaseModel, Field

from pvse.build3d.geometry import build_scene, build_timeline, render_stage_stills
from pvse.build3d.models import RESOLUTIONS, BuildingBrief, ConstructionPlan
from pvse.build3d.planner import CATALOG, QUESTIONS, build_plan, check_plan, plan_preview_svg
from pvse.line.models import Issue
from pvse.line.probe import probe_video
from pvse.line.runner import Line
from pvse.line.station import Station, StationContext
from pvse.scene3d import render_video

BuildRenderFn = Callable[[ConstructionPlan, Path], Path]


class BuildingPlanOut(BaseModel):
    title: str
    brief: BuildingBrief
    stage_captions: list[str] = Field(default_factory=list)


class StageCaptionsOut(BaseModel):
    captions: list[str]


class ScheduleOut(BaseModel):
    plan: ConstructionPlan
    preview_rel: str
    captions: list[str] = Field(default_factory=list)


class BuildPreviewOut(BaseModel):
    plan: ConstructionPlan
    preview_rel: str
    contact_sheet_rel: str
    stills: list[str]


class BuildRenderOut(BaseModel):
    video_rel: str
    size_bytes: int
    expected_duration_seconds: float


class BuildVerifyOut(BaseModel):
    passed: bool
    video_rel: str
    size_bytes: int
    duration_seconds: float | None
    expected_duration_seconds: float
    probe: str


def _run_dir(ctx: StationContext) -> Path:
    if ctx.run_dir is not None:
        return ctx.run_dir
    if ctx.station_dir is not None:
        return ctx.station_dir.parents[1]
    raise RuntimeError("Station context has no run directory")


def _rel(path: Path, run_dir: Path) -> str:
    return str(path.resolve().relative_to(run_dir.resolve()))


def _abs(rel: str, run_dir: Path) -> Path:
    target = (run_dir / rel).resolve()
    if run_dir.resolve() not in target.parents:
        raise ValueError(f"Path escapes the run directory: {rel}")
    return target


def _probe(path: Path) -> tuple[dict[str, Any] | None, str]:
    return probe_video(path)


def _default_render(plan: ConstructionPlan, out_path: Path) -> Path:
    if plan.brief.resolution == "custom":
        width, height = plan.brief.width or 1920, plan.brief.height or 1080
    else:
        width, height = RESOLUTIONS[plan.brief.resolution]
    from pvse.gpu import config as gpu_config

    mode = gpu_config.effective_mode()
    if mode != "off" and (gpu_config.can_use_remote()[0] or mode == "kaggle"):
        from pvse.gpu.dispatcher import render_building_remote

        result = render_building_remote(
            plan, out_path, width, height, allow_local=(mode != "kaggle")
        )
        return Path(result["video"])
    scene = build_scene(plan)
    return render_video(scene, build_timeline(plan), _camera_track(plan), out_path, width=width, height=height)


def _camera_track(plan: ConstructionPlan) -> Any:
    from pvse.build3d.geometry import build_camera_track

    return build_camera_track(plan)


def _contact_sheet(stills: list[str], labels: list[str], run_dir: Path) -> str:
    cols = 1 if len(stills) <= 2 else 2
    rows = max(1, math.ceil(len(stills) / cols))
    thumb_w, thumb_h, gap, label_h = 360, 203, 16, 28
    width = cols * thumb_w + (cols + 1) * gap
    height = rows * (thumb_h + label_h) + (rows + 1) * gap
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
        f'<rect width="{width}" height="{height}" fill="#0b0d12"/>',
    ]
    for i, rel in enumerate(stills):
        path = _abs(rel, run_dir)
        if not path.exists():
            continue
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        col, row = i % cols, i // cols
        x = gap + col * (thumb_w + gap)
        y = gap + row * (thumb_h + label_h + gap)
        parts.append(f'<image x="{x}" y="{y}" width="{thumb_w}" height="{thumb_h}" href="data:image/png;base64,{encoded}"/>')
        label = (labels[i] if i < len(labels) else f"Stage {i + 1}").replace("&", "&amp;").replace("<", "&lt;")
        parts.append(
            f'<text x="{x}" y="{y + thumb_h + 20}" fill="#f5f1e6" font-family="Arial, sans-serif" font-size="15">{label}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


def _caption_words(label: str, limit: int = 4) -> str:
    tokens = [token for token in re.findall(r"[A-Za-z]+", label or "") if token]
    return " ".join(tokens[:limit]) or "Stage"


def _caption_issues(captions: Any, stages: list[Any]) -> list[Issue]:
    from pvse.colony.checks import normalise_text, placeholder_issues, words
    from pvse.colony.style import banned_cliche

    if not isinstance(captions, list):
        return [Issue(code="caption_type", field="captions", message="captions must be a list of strings.")]
    issues: list[Issue] = []
    if len(captions) != len(stages):
        issues.append(
            Issue(
                code="caption_count",
                field="captions",
                message=f"Expected {len(stages)} stage captions, got {len(captions)}.",
            )
        )
    seen: set[str] = set()
    for index, raw in enumerate(captions):
        text = str(raw or "").strip()
        count = len(words(text))
        if not 1 <= count <= 4:
            issues.append(
                Issue(
                    code="caption_words",
                    field=f"captions[{index}]",
                    message=f"Caption {text!r} has {count} words; allowed 1 to 4.",
                )
            )
        issues.extend(placeholder_issues(text, f"captions[{index}]"))
        if banned_cliche(text):
            issues.append(
                Issue(code="cliche", field=f"captions[{index}]", message=f"Caption {text!r} uses a banned cliché.")
            )
        key = normalise_text(text)
        if key and key in seen:
            issues.append(
                Issue(code="caption_duplicate", field=f"captions[{index}]", message=f"Caption {text!r} repeats an earlier caption.")
            )
        seen.add(key)
    return issues


def _caption_fallback(stages: list[Any]) -> dict[str, Any]:
    from pvse.colony.checks import normalise_text

    captions: list[str] = []
    seen: set[str] = set()
    for index, stage in enumerate(stages):
        label = str(getattr(stage, "label", "") or "")
        floor = getattr(stage, "floor", None)
        tokens = [token for token in re.findall(r"[A-Za-z]+", label) if token.lower() not in {"and", "the", "with", "of"}]
        floor_text = str(floor) if floor is not None else ""
        without_floor = [token for token in tokens if token != floor_text]
        short = " ".join(without_floor[:4]) or "Stage"
        key = normalise_text(short)
        if not key or key in seen:
            if floor is not None:
                short = " ".join([f"Floor {floor}"] + without_floor[:2])
                key = normalise_text(short)
            if not key or key in seen:
                short = f"Stage {index + 1}"
        seen.add(normalise_text(short))
        captions.append(short)
    return {"captions": captions}


def _caption_unit(plan: ConstructionPlan, title: str, stages: list[Any], ctx: StationContext) -> Any:
    from pvse.colony.units import Unit, reply_contract

    rows = [{"index": index, "label": stage.label, "floor": stage.floor} for index, stage in enumerate(stages)]
    note = (ctx.note or "").strip()
    user = (
        "Mode: stage_captions\n"
        "Caption each construction stage in 1 to 4 plain words, in the same order as the stages.\n"
        f"Stages (JSON):\n{json.dumps(rows, ensure_ascii=False, indent=2)}\n"
        "Rules: exactly one caption per stage; 1 to 4 words; concrete stage words (what is being built); "
        "no captions repeated; no clichés."
    )
    if note:
        user += f"\nChange request from the reviewer:\n{note}"
    context = f"Building plan: {title}\nBrief: {plan.brief.model_dump_json()}"
    return Unit(
        id="stage_captions",
        kind="stage_captions",
        task="colony_caption",
        system=reply_contract(StageCaptionsOut),
        user=user,
        output_model=StageCaptionsOut,
        check=lambda model: _caption_issues(model.captions, stages),
        fallback=lambda: _caption_fallback(stages),
        rubric="stage_captions",
        context=context,
    )


class BuildingPlanStation(Station):
    id = "plan"
    title = "Building plan and structure"
    kind = "assisted"
    task = "building_plan"
    checkpoint = True
    colony = True
    input_model = BuildingBrief
    output_model = BuildingPlanOut

    @property
    def version(self) -> str:
        from pvse.colony.sampler import ColonyClient, settings_from_env

        return "2" if settings_from_env(ColonyClient(None)).enabled else "1"

    def colony_run(self, inp: BuildingBrief, ctx: StationContext) -> Any:
        from pvse.colony.runner import plan_with_review

        return plan_with_review(
            self,
            inp,
            ctx,
            context=f"Brief: {inp.model_dump_json()}",
            caption_unit=lambda chosen: _caption_unit(
                build_plan(cast(BuildingPlanOut, chosen).brief, cast(BuildingPlanOut, chosen).title),
                cast(BuildingPlanOut, chosen).title,
                build_plan(cast(BuildingPlanOut, chosen).brief, cast(BuildingPlanOut, chosen).title).stages,
                ctx,
            ),
            caption_update=lambda data: {"stage_captions": list(data.get("captions") or [])},
        )

    def prompt(self, inp: BuildingBrief, ctx: StationContext) -> tuple[str, str]:
        schema = json.dumps(self.output_model.model_json_schema(), indent=2)
        system = (
            "You are the building plan station. Choose a valid building specification that obeys the catalog ranges "
            "and rules: clear height >= 2.2 m, bay spacing 2.5-6.0 m, at least 4 brick courses per floor. "
            f"Reply with one JSON object matching this schema:\n{schema}"
        )
        parts = [
            f"Brief:\n{json.dumps(inp.model_dump(mode='json'), indent=2)}",
            f"Catalog:\n{json.dumps(CATALOG, indent=2)}",
        ]
        if ctx.answers:
            parts.append(f"Answers:\n{json.dumps(ctx.answers, indent=2, default=str)}")
        if ctx.note:
            parts.append(f"Change request: {ctx.note}")
        return system, "\n\n".join(parts)

    def fallback(self, inp: BuildingBrief, ctx: StationContext) -> BuildingPlanOut:
        return BuildingPlanOut(title=f"{inp.floors}-storey house", brief=inp)

    def check(self, out: BuildingPlanOut, inp: BuildingBrief, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        if not out.title.strip():
            issues.append(Issue(code="title", field="title", message="Title is empty."))
        plan = build_plan(out.brief, out.title)
        for issue in check_plan(plan):
            if issue.severity == "error":
                issues.append(issue)
        if not issues:
            return []
        return issues


class ScheduleStation(Station):
    id = "schedule"
    version = "1"
    title = "Stages and schedule"
    checkpoint = True
    input_model = BuildingPlanOut
    output_model = ScheduleOut

    def run(self, inp: BuildingPlanOut, ctx: StationContext) -> ScheduleOut:
        run_dir = _run_dir(ctx)
        plan = build_plan(inp.brief, inp.title)
        captions = [str(caption).strip() for caption in inp.stage_captions]
        if len(captions) == len(plan.stages) and all(captions):
            for stage, caption in zip(plan.stages, captions):
                stage.label = caption
        else:
            captions = []
        work = ctx.station_dir / "work"  # type: ignore[operator]
        work.mkdir(parents=True, exist_ok=True)
        (work / "plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        preview = work / "preview.svg"
        preview.write_text(plan_preview_svg(plan), encoding="utf-8")
        return ScheduleOut(plan=plan, preview_rel=_rel(preview, run_dir), captions=captions)

    def check(self, out: ScheduleOut, inp: BuildingPlanOut, ctx: StationContext) -> list[Issue]:
        issues = [issue for issue in check_plan(out.plan) if issue.severity == "error"]
        if not _abs(out.preview_rel, _run_dir(ctx)).exists():
            issues.append(Issue(code="missing_preview", message="Plan preview SVG is missing."))
        if len(out.plan.stages) < 3:
            issues.append(Issue(code="stages", message="Plan has too few stages."))
        return issues

    def preview(self, out: ScheduleOut, inp: BuildingPlanOut, ctx: StationContext) -> list[Path]:
        return [_abs(out.preview_rel, _run_dir(ctx))]


class StillsStation(Station):
    id = "stills"
    version = "1"
    title = "Stage stills and contact sheet"
    checkpoint = True
    input_model = ScheduleOut
    output_model = BuildPreviewOut

    def run(self, inp: ScheduleOut, ctx: StationContext) -> BuildPreviewOut:
        run_dir = _run_dir(ctx)
        work = ctx.station_dir / "work"  # type: ignore[operator]
        paths = render_stage_stills(inp.plan, work / "stills", width=480, height=270)
        stills = [_rel(Path(p), run_dir) for p in paths]
        labels = [f"Day {s.day_start}-{s.day_end}: {s.label}" for s in inp.plan.stages]
        sheet = _contact_sheet(stills, labels, run_dir)
        sheet_path = ctx.preview_path("contact_sheet.svg")
        sheet_path.write_text(sheet, encoding="utf-8")
        return BuildPreviewOut(
            plan=inp.plan,
            preview_rel=inp.preview_rel,
            contact_sheet_rel=_rel(sheet_path, run_dir),
            stills=stills,
        )

    def check(self, out: BuildPreviewOut, inp: ScheduleOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        run_dir = _run_dir(ctx)
        if len(out.stills) != len(inp.plan.stages):
            issues.append(Issue(code="still_count", message=f"Expected {len(inp.plan.stages)} stills, got {len(out.stills)}."))
        for rel in out.stills:
            if not _abs(rel, run_dir).exists():
                issues.append(Issue(code="missing_still", message=f"Stage still missing: {rel}"))
        if not _abs(out.contact_sheet_rel, run_dir).exists():
            issues.append(Issue(code="missing_contact_sheet", message="Contact sheet is missing."))
        from pvse.colony.checks import still_sequence_issues

        issues.extend(
            still_sequence_issues([str(_abs(rel, run_dir)) for rel in out.stills], label="stage_stills")
        )
        if inp.captions:
            if len(inp.captions) != len(inp.plan.stages):
                issues.append(
                    Issue(
                        code="caption_count",
                        message=f"Schedule carries {len(inp.captions)} captions for {len(inp.plan.stages)} stages.",
                    )
                )
            else:
                overlay_texts = {str(overlay.text) for overlay in build_scene(inp.plan).overlays}
                for index, (caption, stage) in enumerate(zip(inp.captions, inp.plan.stages)):
                    if stage.label != caption:
                        issues.append(
                            Issue(
                                code="caption_not_applied",
                                field=f"stages[{index}]",
                                message=f"Stage {index} label {stage.label!r} does not use caption {caption!r}.",
                            )
                        )
                    elif caption not in overlay_texts:
                        issues.append(
                            Issue(
                                code="caption_missing",
                                field=f"stages[{index}]",
                                message=f"Caption {caption!r} is not shown as an overlay in the compiled scene.",
                            )
                        )
        return issues

    def preview(self, out: BuildPreviewOut, inp: ScheduleOut, ctx: StationContext) -> list[Path]:
        return [_abs(out.contact_sheet_rel, _run_dir(ctx))]


class BuildRenderStation(Station):
    id = "render"
    version = "1"
    title = "Render building video"
    input_model = BuildPreviewOut
    output_model = BuildRenderOut

    def __init__(self, render_fn: BuildRenderFn | None = None):
        self.render_fn = render_fn or _default_render

    def run(self, inp: BuildPreviewOut, ctx: StationContext) -> BuildRenderOut:
        run_dir = _run_dir(ctx)
        output = _abs("output/build.mp4", run_dir)
        output.parent.mkdir(parents=True, exist_ok=True)
        produced = Path(self.render_fn(inp.plan, output))
        if not produced.exists():
            produced = output
        size = produced.stat().st_size if produced.exists() else 0
        return BuildRenderOut(
            video_rel=_rel(produced, run_dir) if produced.exists() else "output/build.mp4",
            size_bytes=size,
            expected_duration_seconds=round(inp.plan.duration_frames / inp.plan.fps, 3),
        )

    def check(self, out: BuildRenderOut, inp: BuildPreviewOut, ctx: StationContext) -> list[Issue]:
        if out.size_bytes <= 0 or not _abs(out.video_rel, _run_dir(ctx)).exists():
            return [Issue(code="missing_video", field="video_rel", message="Rendered video is missing or empty.")]
        return []


class BuildVerifyStation(Station):
    id = "verify"
    version = "1"
    title = "Verify building video"
    input_model = BuildRenderOut
    output_model = BuildVerifyOut

    def run(self, inp: BuildRenderOut, ctx: StationContext) -> BuildVerifyOut:
        run_dir = _run_dir(ctx)
        video = _abs(inp.video_rel, run_dir)
        probe, source = _probe(video)
        duration = probe["duration_seconds"] if probe else None
        ok = video.exists() and video.stat().st_size > 0
        if duration is not None:
            ok = ok and abs(duration - inp.expected_duration_seconds) <= 0.5
        return BuildVerifyOut(
            passed=ok,
            video_rel=inp.video_rel,
            size_bytes=video.stat().st_size if video.exists() else 0,
            duration_seconds=duration,
            expected_duration_seconds=inp.expected_duration_seconds,
            probe=source,
        )

    def check(self, out: BuildVerifyOut, inp: BuildRenderOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        if not out.passed:
            issues.append(Issue(code="verify_failed", message="Building video is missing or its length does not match the plan."))
        if out.probe == "unavailable":
            issues.append(
                Issue(
                    code="probe_unavailable",
                    severity="warn",
                    message="No video probe (ffprobe or built-in MP4 reader) is available; verified file presence only.",
                )
            )
        return issues


def build_building_line(render_fn: BuildRenderFn | None = None) -> Line:
    return Line(
        id="building",
        title="Building Studio",
        brief_model=BuildingBrief,
        stations=[
            BuildingPlanStation(),
            ScheduleStation(),
            StillsStation(),
            BuildRenderStation(render_fn),
            BuildVerifyStation(),
        ],
        questions=QUESTIONS,
    )
