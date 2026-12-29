"""Character Studio stations on the assembly line (ADR 0008, L5)."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field

from pvse.line.models import Issue
from pvse.line.probe import probe_video
from pvse.line.runner import Line
from pvse.line.station import Station, StationContext
from pvse.studio3d.animation import AnimationClip, make_preset, sample_pose
from pvse.studio3d.camera import VIEWS
from pvse.studio3d.character import CharacterDef, build_character
from pvse.studio3d.material import Material
from pvse.studio3d.renderer import render_animation, render_still

PRESETS = ("idle", "walk", "run", "wave", "jump", "nod", "turn", "dance")
COLOR_KEYS = ("skin_color", "shirt_color", "pants_color", "hair_color")
_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")

CharacterRenderFn = Callable[[CharacterDef, AnimationClip, Path, str], Path]

QUESTIONS: list[dict[str, Any]] = [
    {
        "layer": 0,
        "id": "character",
        "questions": [
            {"key": "name", "label": "Character name", "default": "Hero", "kind": "text"},
            {"key": "height_m", "label": "Height (m)", "default": 1.8, "min": 1.2, "max": 2.4},
            {"key": "skin_color", "label": "Skin color", "default": "#e0ac69", "kind": "text"},
            {"key": "shirt_color", "label": "Shirt color", "default": "#3b6ea5", "kind": "text"},
            {"key": "pants_color", "label": "Pants color", "default": "#2d3a4a", "kind": "text"},
            {"key": "hair_color", "label": "Hair color", "default": "#2b1d14", "kind": "text"},
        ],
    },
    {
        "layer": 0,
        "id": "platform",
        "questions": [
            {
                "key": "platform",
                "question": "Where will you publish this video?",
                "default": "all",
                "options": ["all", "youtube", "youtube_shorts", "tiktok", "instagram_reels", "facebook", "linkedin", "x"],
            },
            {
                "key": "accept_platform_advice",
                "question": "Apply the platform recommendations (length, first 3-second hook)?",
                "default": "yes",
                "options": ["yes", "no"],
            },
        ],
    },
    {
        "layer": 1,
        "id": "motion",
        "questions": [
            {"key": "animation", "label": "Preset animation", "default": "idle", "options": list(PRESETS)},
            {"key": "duration_seconds", "label": "Duration (s)", "default": 4.0, "min": 1.0, "max": 30.0},
            {"key": "view", "label": "Camera view", "default": "three_quarter", "options": list(VIEWS)},
            {"key": "fps", "label": "Frames per second", "default": 12, "min": 6, "max": 30, "fixed": True},
        ],
    },
]


class CharacterBrief(BaseModel):
    name: str = "Hero"
    height_m: float = 1.8
    skin_color: str = "#e0ac69"
    shirt_color: str = "#3b6ea5"
    pants_color: str = "#2d3a4a"
    hair_color: str = "#2b1d14"
    animation: str = "idle"
    duration_seconds: float = 4.0
    view: str = "three_quarter"
    fps: int = 12
    platform: str = "all"
    accept_platform_advice: bool = False
    answers: dict[str, Any] = Field(default_factory=dict)


class CharacterPlanOut(BaseModel):
    title: str
    brief: CharacterBrief
    look_description: str = ""


class LookOut(BaseModel):
    look_description: str


class CharacterStillsOut(BaseModel):
    brief: CharacterBrief
    stills: list[str]
    views: list[str]
    look_description: str = ""


class CharacterRenderOut(BaseModel):
    video_rel: str
    size_bytes: int
    frames: int
    fps: int
    expected_duration_seconds: float


class CharacterVerifyOut(BaseModel):
    passed: bool
    video_rel: str
    size_bytes: int
    duration_seconds: float | None
    expected_duration_seconds: float
    probe: str


def check_character_brief(brief: CharacterBrief) -> list[Issue]:
    issues: list[Issue] = []
    if not brief.name.strip():
        issues.append(Issue(code="name", field="name", message="Character name is empty."))
    if not 1.2 <= brief.height_m <= 2.4:
        issues.append(Issue(code="height", field="height_m", message="Height must be 1.2-2.4 m."))
    if brief.animation not in PRESETS:
        issues.append(Issue(code="animation", field="animation", message=f"Unknown animation: {brief.animation}."))
    if brief.view not in VIEWS:
        issues.append(Issue(code="view", field="view", message=f"Unknown camera view: {brief.view}."))
    if not 1.0 <= brief.duration_seconds <= 30.0:
        issues.append(Issue(code="duration", field="duration_seconds", message="Duration must be 1-30 s."))
    if not 6 <= brief.fps <= 30:
        issues.append(Issue(code="fps", field="fps", message="Frames per second must be 6-30."))
    for key in COLOR_KEYS:
        value = getattr(brief, key)
        if not _HEX.match(value):
            issues.append(Issue(code="color", field=key, message=f"{key} must be a hex colour like #3b6ea5."))
    return issues


def _character(brief: CharacterBrief) -> CharacterDef:
    defn = build_character(brief.name, "human", brief.height_m)
    for name, key in zip(("skin", "shirt", "pants", "hair"), COLOR_KEYS):
        defn.materials[name] = Material(name, getattr(brief, key))
    return defn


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


def _default_render(defn: CharacterDef, clip: AnimationClip, out_dir: Path, view: str) -> Path:
    from pvse.gpu import config as gpu_config

    mode = gpu_config.effective_mode()
    if mode != "off" and (gpu_config.can_use_remote()[0] or mode == "kaggle"):
        from pvse.gpu.dispatcher import render_character_remote

        result = render_character_remote(
            defn, clip, out_dir, profile="preview", camera=view, ground=True, allow_local=(mode != "kaggle")
        )
        return Path(result["video_path"])
    result = render_animation(defn, clip, str(out_dir), profile="preview", camera=view, ground=True)
    return Path(result["video_path"])


_COLOUR_WORDS = {
    "red", "green", "blue", "yellow", "orange", "purple", "pink", "black", "white", "gray", "grey", "brown",
    "beige", "tan", "gold", "golden", "silver", "teal", "navy", "cream", "ivory", "maroon", "violet", "olive",
}


def _look_issues(text: Any, brief: CharacterBrief) -> list[Issue]:
    from pvse.colony.checks import placeholder_issues, word_count
    from pvse.colony.style import banned_cliche

    if not isinstance(text, str):
        return [Issue(code="look_type", field="look_description", message="look_description must be a string.")]
    issues: list[Issue] = []
    count = word_count(text)
    if not 6 <= count <= 32:
        issues.append(
            Issue(
                code="look_words",
                field="look_description",
                message=f"Look description has {count} words; allowed 6 to 32.",
            )
        )
    sentences = [part for part in re.split(r"[.!?]+", text.strip()) if part.strip()]
    if len(sentences) > 2:
        issues.append(
            Issue(
                code="look_sentences",
                field="look_description",
                message=f"Look description has {len(sentences)} sentences; allowed 1 or 2.",
            )
        )
    issues.extend(placeholder_issues(text, "look_description"))
    if banned_cliche(text):
        issues.append(
            Issue(code="cliche", field="look_description", message="Look description uses a banned cliché.")
        )
    colours = {getattr(brief, key).lower() for key in COLOR_KEYS}
    lowered = text.lower()
    if not any(colour in lowered for colour in colours) and not any(word in lowered for word in _COLOUR_WORDS):
        issues.append(
            Issue(
                code="look_colour",
                field="look_description",
                message="Look description names no colour from the brief.",
            )
        )
    return issues


def _look_fallback(brief: CharacterBrief) -> dict[str, Any]:
    return {
        "look_description": (
            f"{brief.name.strip() or 'The character'} stands {brief.height_m:.2f} m tall with skin "
            f"{brief.skin_color}, a {brief.shirt_color} shirt and {brief.pants_color} trousers."
        )
    }


def _look_unit(brief: CharacterBrief, ctx: StationContext) -> Any:
    from pvse.colony.units import Unit, reply_contract

    note = (ctx.note or "").strip()
    user = (
        "Mode: look\n"
        "Describe how the character looks in 1 or 2 plain sentences (6 to 32 words), using only visible facts "
        "from the brief: height, skin, shirt, trousers and hair colours.\n"
        f"Brief (JSON):\n{json.dumps(brief.model_dump(mode='json'), ensure_ascii=False, indent=2)}\n"
        "Rules: no clichés, no placeholders, name at least one brief colour."
    )
    if note:
        user += f"\nChange request from the reviewer:\n{note}"
    return Unit(
        id="look_description",
        kind="look",
        task="colony_caption",
        system=reply_contract(LookOut),
        user=user,
        output_model=LookOut,
        check=lambda model: _look_issues(model.look_description, brief),
        fallback=lambda: _look_fallback(brief),
        rubric="look",
        context=f"Character: {brief.name}, {brief.height_m:.2f} m",
    )


class CharacterPlanStation(Station):
    id = "plan"
    title = "Character plan and look"
    kind = "assisted"
    task = "character_plan"
    checkpoint = True
    colony = True
    input_model = CharacterBrief
    output_model = CharacterPlanOut

    @property
    def version(self) -> str:
        from pvse.colony.sampler import ColonyClient, settings_from_env

        return "2" if settings_from_env(ColonyClient(None)).enabled else "1"

    def colony_run(self, inp: CharacterBrief, ctx: StationContext) -> Any:
        from pvse.colony.runner import plan_with_review

        return plan_with_review(
            self,
            inp,
            ctx,
            context=f"Brief: {inp.model_dump_json()}",
            caption_unit=lambda chosen: _look_unit(chosen.brief, ctx),
            caption_update=lambda data: {"look_description": str(data.get("look_description") or "")},
        )

    def prompt(self, inp: CharacterBrief, ctx: StationContext) -> tuple[str, str]:
        schema = json.dumps(self.output_model.model_json_schema(), indent=2)
        system = (
            "You are the character plan station. Choose the look and motion of a 3D character that obeys the "
            "rules: height 1.2-2.4 m, one of the preset animations, one of the camera views, hex colours like "
            f"#3b6ea5. Reply with one JSON object matching this schema:\n{schema}"
        )
        parts = [f"Brief:\n{json.dumps(inp.model_dump(mode='json'), indent=2)}"]
        if ctx.answers:
            parts.append(f"Answers:\n{json.dumps(ctx.answers, indent=2, default=str)}")
        if ctx.note:
            parts.append(f"Change request: {ctx.note}")
        return system, "\n\n".join(parts)

    def fallback(self, inp: CharacterBrief, ctx: StationContext) -> CharacterPlanOut:
        return CharacterPlanOut(title=inp.name.strip() or "Character", brief=inp)

    def check(self, out: CharacterPlanOut, inp: CharacterBrief, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        if not out.title.strip():
            issues.append(Issue(code="title", field="title", message="Title is empty."))
        issues.extend(check_character_brief(out.brief))
        return issues


class CharacterStillsStation(Station):
    id = "stills"
    version = "1"
    title = "Character stills"
    checkpoint = True
    input_model = CharacterPlanOut
    output_model = CharacterStillsOut

    def run(self, inp: CharacterPlanOut, ctx: StationContext) -> CharacterStillsOut:
        run_dir = _run_dir(ctx)
        work = ctx.station_dir / "work"  # type: ignore[operator]
        brief = inp.brief
        defn = _character(brief)
        clip = make_preset(brief.animation, brief.duration_seconds, brief.fps)
        pose = sample_pose(clip, clip.time_at(max(0, clip.frame_count() // 2)))
        views = ["front"] if brief.view == "front" else ["front", brief.view]
        stills: list[str] = []
        for view in views:
            path = work / f"still_{view}.png"
            render_still(defn, pose, str(path), camera=view, width=480, height=270, ground=True)
            stills.append(_rel(path, run_dir))
        return CharacterStillsOut(
            brief=brief, stills=stills, views=views, look_description=inp.look_description
        )

    def check(self, out: CharacterStillsOut, inp: CharacterPlanOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        run_dir = _run_dir(ctx)
        if len(out.stills) != len(out.views) or not out.stills:
            issues.append(Issue(code="still_count", message="Stills do not match the planned views."))
        for rel in out.stills:
            if not _abs(rel, run_dir).exists():
                issues.append(Issue(code="missing_still", message=f"Character still missing: {rel}"))
        from pvse.colony.checks import character_still_issues

        issues.extend(
            character_still_issues([str(_abs(rel, run_dir)) for rel in out.stills], label="character_stills")
        )
        return issues

    def preview(self, out: CharacterStillsOut, inp: CharacterPlanOut, ctx: StationContext) -> list[Path]:
        return [_abs(rel, _run_dir(ctx)) for rel in out.stills]


class CharacterRenderStation(Station):
    id = "render"
    version = "1"
    title = "Render character video"
    input_model = CharacterStillsOut
    output_model = CharacterRenderOut

    def __init__(self, render_fn: CharacterRenderFn | None = None):
        self.render_fn = render_fn or _default_render

    def run(self, inp: CharacterStillsOut, ctx: StationContext) -> CharacterRenderOut:
        run_dir = _run_dir(ctx)
        brief = inp.brief
        defn = _character(brief)
        clip = make_preset(brief.animation, brief.duration_seconds, brief.fps)
        work = ctx.station_dir / "work" / "render"  # type: ignore[operator]
        produced = Path(self.render_fn(defn, clip, work, brief.view))
        if not produced.exists():
            produced = work / "video.mp4"
        output = _abs("output/video.mp4", run_dir)
        output.parent.mkdir(parents=True, exist_ok=True)
        if produced.exists() and produced.resolve() != output.resolve():
            shutil.copyfile(produced, output)
        frames = clip.frame_count()
        return CharacterRenderOut(
            video_rel=_rel(output, run_dir) if output.exists() else "output/video.mp4",
            size_bytes=output.stat().st_size if output.exists() else 0,
            frames=frames,
            fps=brief.fps,
            expected_duration_seconds=round(frames / float(brief.fps), 3),
        )

    def check(self, out: CharacterRenderOut, inp: CharacterStillsOut, ctx: StationContext) -> list[Issue]:
        if out.size_bytes <= 0 or not _abs(out.video_rel, _run_dir(ctx)).exists():
            return [Issue(code="missing_video", field="video_rel", message="Rendered video is missing or empty.")]
        return []


class CharacterVerifyStation(Station):
    id = "verify"
    version = "1"
    title = "Verify character video"
    input_model = CharacterRenderOut
    output_model = CharacterVerifyOut

    def run(self, inp: CharacterRenderOut, ctx: StationContext) -> CharacterVerifyOut:
        run_dir = _run_dir(ctx)
        video = _abs(inp.video_rel, run_dir)
        probe, source = _probe(video)
        duration = probe["duration_seconds"] if probe else None
        ok = video.exists() and video.stat().st_size > 0
        if duration is not None:
            ok = ok and abs(duration - inp.expected_duration_seconds) <= 0.5
        return CharacterVerifyOut(
            passed=ok,
            video_rel=inp.video_rel,
            size_bytes=video.stat().st_size if video.exists() else 0,
            duration_seconds=duration,
            expected_duration_seconds=inp.expected_duration_seconds,
            probe=source,
        )

    def check(self, out: CharacterVerifyOut, inp: CharacterRenderOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        if not out.passed:
            issues.append(Issue(code="verify_failed", message="Character video is missing or its length does not match the plan."))
        if out.probe == "unavailable":
            issues.append(
                Issue(
                    code="probe_unavailable",
                    severity="warn",
                    message="No video probe (ffprobe or built-in MP4 reader) is available; verified file presence only.",
                )
            )
        return issues


def build_character_line(render_fn: CharacterRenderFn | None = None) -> Line:
    return Line(
        id="character",
        title="Character Studio",
        brief_model=CharacterBrief,
        stations=[
            CharacterPlanStation(),
            CharacterStillsStation(),
            CharacterRenderStation(render_fn),
            CharacterVerifyStation(),
        ],
        questions=QUESTIONS,
    )
