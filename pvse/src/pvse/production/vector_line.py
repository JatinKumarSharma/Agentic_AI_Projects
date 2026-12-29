"""Vector vertical on the assembly line (ADR 0006, ADR 0008).

Wraps the existing V1 pieces (scriptwriter, storyboard design, VSDL build,
Remotion render) as typed stations with question layers and rule checks.
"""

from __future__ import annotations

import asyncio
import base64
import concurrent.futures
import hashlib
import inspect
import json
import math
import os
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, Field, field_validator, model_validator

from pvse import languages
from pvse.line.models import Issue
from pvse.line.probe import probe_video
from pvse.line.runner import Line
from pvse.line.station import PauseRequested, Station, StationContext, apply_edits
from pvse.colony.checks import normalise_text, vector_text_gates
from pvse.production import vector_styles, video_settings
from pvse.production.design import ASPECTS, design_scene_assets, palette_for
from pvse.production.models import Aspect, SceneSpec, SceneStyleRule, Script, StyleName
from pvse.production.platforms import PLATFORMS
from pvse.production.scriptwriter import MOTIFS, _headline, derive_title, split_beats
from pvse.production.vsdl import build_vsdl, compile_to_props, validate_vsdl

FPS = 30
MIN_SCENE_FRAMES = 24
MAX_SCENE_FRAMES = 120 * 30
MAX_SCENES = 1080
MAX_DURATION_SECONDS = 3 * 60 * 60
DURATION_TOLERANCE_FRAMES = 1
RENDER_SEGMENT_SECONDS = 30 * 60
# Videos longer than one minute render in chunks of at most this many seconds so
# pause and resume stop within about one chunk of rendering.
PAUSE_GRANULARITY_SECONDS = 60
CONTACT_SHEET_MAX = 24
PREVIEW_MAX = 24

RenderFn = Callable[[dict[str, Any], Path, Path], Path]


def _sample_indices(count: int, limit: int) -> list[int]:
    if count <= 0 or limit <= 0:
        return []
    if count <= limit:
        return list(range(count))
    step = (count - 1) / (limit - 1) if limit > 1 else 1.0
    indices: list[int] = []
    for index in range(limit):
        picked = min(count - 1, round(index * step))
        if not indices or picked > indices[-1]:
            indices.append(picked)
    if indices[-1] != count - 1:
        indices[-1] = count - 1
    return indices


# -- question layers ------------------------------------------------------

QUESTIONS: list[dict[str, Any]] = [
    {
        "layer": 0,
        "id": "brief",
        "questions": [
            {"key": "idea", "question": "What is the video about?", "default": None, "kind": "text"},
            {"key": "title", "question": "Working title", "default": None, "kind": "text"},
            {"key": "duration_seconds", "question": "Length in seconds", "default": 20, "min": 8, "max": MAX_DURATION_SECONDS},
            {"key": "aspect", "question": "Frame shape", "default": "16:9", "options": ["16:9", "9:16", "1:1"]},
            {"key": "style", "question": "Visual style", "default": "cinematic", "options": ["cinematic", "documentary", "minimal", "ad"]},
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
                "options": list(PLATFORMS),
            },
            {
                "key": "accept_platform_advice",
                "question": "Apply the platform recommendations (aspect ratio, length, first 3-second hook)?",
                "default": "yes",
                "options": ["yes", "no"],
            },
        ],
    },
    {
        "layer": 1,
        "id": "story",
        "questions": [
            {
                "key": "language",
                "question": "Video language (all titles, on-screen text and narration)",
                "default": "en",
                "options": [item["code"] for item in languages.language_catalog()],
            },
            {
                "key": "scene_count",
                "question": "Number of scenes",
                "default": f"auto (4 s per scene up to 8, then 10 s per scene, max {MAX_SCENES})",
                "min": 3,
                "max": MAX_SCENES,
            },
        ],
    },
    {
        "layer": 2,
        "id": "visual",
        "questions": [
            {"key": "motifs", "question": "Background motifs", "default": list(MOTIFS), "options": list(MOTIFS)},
            {
                "key": "styles",
                "question": "Vector animation styles (pick one or more)",
                "default": [],
                "options": list(vector_styles.VECTOR_STYLE_IDS),
                "multi": True,
            },
        ],
    },
    {
        "layer": 3,
        "id": "render",
        "questions": [
            {"key": "fps", "question": "Frames per second", "default": FPS, "fixed": True},
            {"key": "output", "question": "Output format", "default": "mp4", "fixed": True},
        ],
    },
]


# -- brief and artifacts --------------------------------------------------


class VectorBrief(BaseModel):
    idea: str = Field(min_length=3, max_length=4000)
    title: str | None = Field(default=None, max_length=120)
    duration_seconds: float = Field(default=20, ge=8, le=MAX_DURATION_SECONDS)
    aspect: Aspect = "16:9"
    platform: str = "all"
    accept_platform_advice: bool = False
    style: StyleName = "cinematic"
    styles: list[str] = Field(default_factory=list, max_length=len(vector_styles.VECTOR_STYLE_IDS))
    style_rules: list[SceneStyleRule] = Field(default_factory=list, max_length=len(vector_styles.VECTOR_STYLE_IDS))
    answers: dict[str, Any] = Field(default_factory=dict)
    resolution: str | None = Field(default=None, max_length=16)
    width: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)
    height: int | None = Field(default=None, ge=video_settings.MIN_SIDE, le=video_settings.MAX_SIDE)
    language: str = Field(default="en", max_length=35)

    @field_validator("language")
    @classmethod
    def _known_language(cls, value: str) -> str:
        return languages.normalise_code(value)

    @model_validator(mode="after")
    def _valid_resolution(self) -> "VectorBrief":
        video_settings.validate_resolution_choice(self.resolution, self.width, self.height)
        return self

    @model_validator(mode="after")
    def _valid_styles(self) -> "VectorBrief":
        picked: list[str] = []
        for style_id in self.styles:
            if not vector_styles.is_vector_style(style_id):
                raise ValueError(f"Unknown vector style preset: {style_id}")
            if style_id not in picked:
                picked.append(style_id)
        self.styles = picked
        for rule in self.style_rules:
            if not self.styles:
                raise ValueError("Select at least one vector style before adding scene rules.")
            if rule.style not in self.styles:
                raise ValueError(f"Scene rule style {rule.style} is not one of the selected styles.")
        return self


class VectorPlan(BaseModel):
    title: str
    logline: str
    aspect: Aspect
    style: StyleName
    duration_seconds: float
    scene_count: int
    scenes: list[SceneSpec]
    styles: list[str] = Field(default_factory=list)
    style_rules: list[SceneStyleRule] = Field(default_factory=list)
    width: int = 1920
    height: int = 1080
    language: str = "en"


def apply_vector_styles(plan: VectorPlan, brief: VectorBrief) -> VectorPlan:
    """Attach the brief's selected styles and resolved scene styles to a plan."""
    resolved = vector_styles.resolve_scene_styles(plan.scenes, brief.styles, brief.style_rules, brief.style)
    scenes = [
        scene.model_copy(update={"style": style}) for scene, style in zip(plan.scenes, resolved)
    ]
    return plan.model_copy(
        update={
            "scenes": scenes,
            "styles": list(brief.styles),
            "style_rules": [rule.model_copy() for rule in brief.style_rules],
        }
    )


class StoryboardOut(BaseModel):
    script: Script
    aspect: Aspect
    style: StyleName
    workspace_rel: str
    layouts: list[dict[str, Any]]
    previews: list[str]
    width: int = 1920
    height: int = 1080


class VsdlOut(BaseModel):
    document: dict[str, Any]
    assets: dict[str, dict[str, Any]]
    background: str
    props_rel: str
    previews: list[str]
    titles: list[str]
    duration_frames: int


class PreRenderOut(BaseModel):
    contact_sheet_rel: str
    props_rel: str
    total_frames: int
    duration_seconds: float
    width: int
    height: int
    shot_starts: list[int]
    output_rel: str


class RenderOut(BaseModel):
    video_rel: str
    size_bytes: int
    duration_seconds: float | None = None
    width: int | None = None
    height: int | None = None
    expected_duration_seconds: float = 0.0
    expected_width: int = 0
    expected_height: int = 0
    probe: str = "unavailable"


class VerifyOut(BaseModel):
    passed: bool
    video_rel: str
    duration_seconds: float | None = None
    expected_duration_seconds: float
    width: int | None = None
    height: int | None = None
    expected_width: int
    expected_height: int
    probe: str = "unavailable"


# -- helpers --------------------------------------------------------------


def scene_count_for(brief: VectorBrief) -> int:
    """Scenes for a brief: short clips use 4 s per scene, longer ones 10 s after the 8th."""
    duration = brief.duration_seconds
    longest = max(3, min(MAX_SCENES, int(duration * FPS // MIN_SCENE_FRAMES)))
    raw = brief.answers.get("scene_count")
    if raw is not None and raw != "":
        try:
            return max(3, min(MAX_SCENES, longest, int(raw)))
        except (TypeError, ValueError):
            pass
    if duration <= 32:
        auto = round(duration / 4)
    else:
        auto = 8 + round((duration - 32) / 10)
    return max(3, min(MAX_SCENES, longest, auto))


def split_frames(total_seconds: float, count: int) -> list[int]:
    """Split the total length into whole frames whose sum is the target frame count."""
    total_frames = round(total_seconds * FPS)
    base, remainder = divmod(total_frames, count)
    return [base + (1 if i < remainder else 0) for i in range(count)]


def scene_frames(duration_seconds: float) -> int:
    return max(MIN_SCENE_FRAMES, round(duration_seconds * FPS))


def _fallback_beats(idea: str, count: int, language: str = "en") -> list[str]:
    """Split the idea into exactly `count` beats of 3 to 60 word-equivalents."""
    chars = [ch for ch in idea if not ch.isspace()]
    cjk = languages.is_cjk(language) or (not idea.split() and bool(chars))
    if cjk:
        chunk = max(2, (len(chars) + count - 1) // count)
        beats = ["".join(chars[i * chunk : (i + 1) * chunk]) for i in range(count)]
        beats = [beat or idea[:chunk] or "…" for beat in beats]
        while any(languages.text_units(beat, language) < 3 for beat in beats):
            beats = [beat + (beat[:1] or "…") for beat in beats]
        return beats[:count]
    beats = [beat.strip() for beat in split_beats(idea, count) if beat.strip()]
    words = idea.split()
    if len(beats) != count or any(not 3 <= len(beat.split()) <= 60 for beat in beats):
        words = words or ["idea"]
        while len(words) < 3 * count:
            words = words + words
        base, extra = divmod(len(words), count)
        beats = []
        cursor = 0
        for i in range(count):
            take = base + (1 if i < extra else 0)
            beats.append(" ".join(words[cursor : cursor + take][:60]))
            cursor += take
    return beats[:count]


def _motif_list(brief: VectorBrief) -> list[str]:
    requested = brief.answers.get("motifs")
    if isinstance(requested, list):
        picked = [m for m in requested if isinstance(m, str) and m in MOTIFS]
        if picked:
            return picked
    return list(MOTIFS)


def _run_dir(ctx: StationContext) -> Path:
    if ctx.run_dir is not None:
        return ctx.run_dir
    if ctx.station_dir is not None:
        return ctx.station_dir.parents[1]
    raise RuntimeError("Station context has no run directory")


def _rel_to_run(path: Path, run_dir: Path) -> str:
    return str(path.resolve().relative_to(run_dir.resolve()))


def _abs_in_run(rel: str, run_dir: Path) -> Path:
    target = (run_dir / rel).resolve()
    if run_dir.resolve() not in target.parents:
        raise ValueError(f"Path escapes the run directory: {rel}")
    return target


def _probe_video(path: Path) -> tuple[dict[str, Any] | None, str]:
    return probe_video(path)


def _default_render(
    props: dict[str, Any],
    workspace: Path,
    output_path: Path,
    frame_range: tuple[int, int] | None = None,
) -> Path:
    from pvse.production.render import default_render_timeout, render_props

    timeout = None
    if frame_range is not None:
        timeout = default_render_timeout(
            {**props, "durationInFrames": max(1, frame_range[1] - frame_range[0])}
        )

    async def _render() -> Path:
        return await render_props(props, workspace, output_path, timeout=timeout, frame_range=frame_range)

    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(_render())
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return pool.submit(asyncio.run, _render()).result()


def _segment_frames(total_frames: int | None = None) -> int:
    raw = os.environ.get("PVSE_RENDER_SEGMENT_SECONDS", "").strip()
    if raw:
        try:
            seconds = float(raw)
        except ValueError:
            seconds = 0.0
        if seconds > 0:
            return max(1, round(seconds * FPS))
    base = RENDER_SEGMENT_SECONDS * FPS
    if total_frames is not None and total_frames > PAUSE_GRANULARITY_SECONDS * FPS:
        return min(base, PAUSE_GRANULARITY_SECONDS * FPS)
    return base


def _concat_videos(parts: list[Path], output: Path) -> Path:
    from pvse.scene3d.encode import ffmpeg_exe

    if not parts:
        raise RuntimeError("No rendered video segments to join.")
    listing = parts[0].parent / "concat-parts.txt"
    lines = []
    for part in parts:
        escaped = str(part.resolve()).replace("'", "'\\''")
        lines.append(f"file '{escaped}'")
    listing.write_text("\n".join(lines) + "\n", encoding="utf-8")
    command = [
        ffmpeg_exe(),
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "concat",
        "-safe",
        "0",
        "-i",
        str(listing),
        "-c",
        "copy",
        "-movflags",
        "+faststart",
        str(output),
    ]
    completed = subprocess.run(command, capture_output=True, text=True)
    if completed.returncode != 0 or not output.exists() or output.stat().st_size == 0:
        detail = (completed.stderr or "").strip()[-800:]
        raise RuntimeError(f"Could not join rendered video segments: {detail or 'ffmpeg failed'}")
    return output


class _RenderControl:
    """Handed to the segmented renderer so it can stop between segments and report progress."""

    def __init__(self, should_pause: Any):
        self._should_pause = should_pause

    def should_pause(self) -> bool:
        return bool(self._should_pause())


def _state_path(workspace: Path) -> Path:
    return workspace / "render_state.json"


def _write_render_state(path: Path, state: dict[str, Any]) -> None:
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)


def _render_segmented(
    props: dict[str, Any],
    workspace: Path,
    output_path: Path,
    control: Any = None,
) -> Path:
    total = int(props.get("durationInFrames") or 0)
    segment = _segment_frames(total)
    if total <= segment:
        return Path(_default_render(props, workspace, output_path))
    planned: list[tuple[int, int]] = []
    start = 0
    while start < total:
        end = min(total, start + segment)
        planned.append((start, end))
        start = end
    fingerprint = hashlib.sha256(
        json.dumps({"props": props, "total": total, "segment": segment}, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:24]
    workspace.mkdir(parents=True, exist_ok=True)
    state_path = _state_path(workspace)
    state: dict[str, Any] = {}
    if state_path.exists():
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
    if state.get("fingerprint") != fingerprint:
        state = {"fingerprint": fingerprint, "total_segments": len(planned), "completed": {}}
        # A previous plan for different props cannot be reused; drop its parts.
        for stale in workspace.glob("segment_*.mp4"):
            stale.unlink(missing_ok=True)
    completed = state.setdefault("completed", {})
    state["total_segments"] = len(planned)
    state["total_frames"] = total
    state["fps"] = FPS
    state["duration_seconds"] = round(total / FPS, 2)
    state["updated_at"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    _write_render_state(state_path, state)

    parts: list[Path] = []
    for index, (seg_start, seg_end) in enumerate(planned):
        part_output = workspace / f"segment_{index:02d}.mp4"
        done = str(index) in completed and part_output.exists() and part_output.stat().st_size > 0
        if not done:
            if control is not None and control.should_pause():
                raise PauseRequested("Render paused before segment %d of %d" % (index + 1, len(planned)))
            part_workspace = workspace / f"segment_{index:02d}"
            _default_render(props, part_workspace, part_output, frame_range=(seg_start, seg_end))
            completed[str(index)] = {
                "start": seg_start,
                "end": seg_end,
                "file": part_output.name,
                "done_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            }
            state["updated_at"] = completed[str(index)]["done_at"]
            _write_render_state(state_path, state)
            if control is not None and control.should_pause():
                raise PauseRequested("Render paused after segment %d of %d" % (index + 1, len(planned)))
        parts.append(part_output)
    result = Path(_concat_videos(parts, output_path))
    for part in parts:
        part.unlink(missing_ok=True)
    (parts[0].parent / "concat-parts.txt").unlink(missing_ok=True)
    state_path.unlink(missing_ok=True)
    return result


# -- stations -------------------------------------------------------------


class PlanStation(Station):
    id = "plan"
    title = "Plan and script"
    kind = "assisted"
    task = "vector_plan"
    checkpoint = True
    colony = True
    input_model = VectorBrief
    output_model = VectorPlan

    @property
    def version(self) -> str:
        from pvse.colony.sampler import ColonyClient, settings_from_env

        return "2" if settings_from_env(ColonyClient(None)).enabled else "1"

    def colony_run(self, inp: VectorBrief, ctx: StationContext) -> Any:
        from pvse.colony.runner import run_colony
        from pvse.colony.sampler import ColonyClient, settings_from_env
        from pvse.line.providers import AssistedResult, run_single_assisted
        from pvse.production import vector_colony

        if not settings_from_env(ColonyClient(None)).enabled or ctx.llm is None:
            return run_single_assisted(self, inp, ctx)
        colony = run_colony(
            self,
            inp,
            ctx,
            lambda sampler, board: vector_colony.build_colony_plan(inp, ctx, sampler, board),
        )
        output = apply_edits(colony.output, ctx.edits) if ctx.edits else colony.output
        if isinstance(output, VectorPlan):
            output = self.finalize(output, inp, ctx)
        summary = colony.summary
        return AssistedResult(
            output=output,
            source="model" if colony.source == "colony" else "fallback",
            attempts=max(1, int(summary.get("attempts", 0)) or 1),
            issues=colony.issues,
            fallback_reason=colony.fallback_reason,
            colony=summary,
        )

    def finalize(self, out: VectorPlan, inp: VectorBrief, ctx: StationContext) -> VectorPlan:
        out = apply_vector_styles(out, inp)
        language = languages.normalise_code(inp.language)
        out.language = language
        for scene in out.scenes:
            scene.language = language
        return out

    def prompt(self, inp: VectorBrief, ctx: StationContext) -> tuple[str, str]:
        count = scene_count_for(inp)
        frames = split_frames(inp.duration_seconds, count)
        schema = json.dumps(self.output_model.model_json_schema(), indent=2)
        system = (
            "You are the plan station of a vector-animation production line. "
            "Turn the brief into a scene list. "
            f"{languages.language_prompt(inp.language)} "
            "If Answers contains platform_guidance, make scene 0 the first-3-second hook it describes: "
            "its on_screen_text and narration must open with that hook, with no slow intro. "
            "Reply with exactly one JSON object matching this schema:\n"
            f"{schema}"
        )
        width, height = video_settings.resolve_dimensions(
            inp.aspect, inp.resolution, inp.width, inp.height
        )
        options = {
            "title": inp.title or derive_title(inp.idea, inp.title),
            "language": inp.language,
            "language_name": languages.resolve_language(inp.language).name,
            "aspect": inp.aspect,
            "style": inp.style,
            "styles": list(inp.styles),
            "style_rules": [rule.model_dump() for rule in inp.style_rules],
            "width": width,
            "height": height,
            "duration_seconds": inp.duration_seconds,
            "scene_count": count,
            "scene_durations_seconds": [round(f / FPS, 4) for f in frames],
            "total_frames": sum(frames),
            "fps": FPS,
            "motifs": _motif_list(inp),
            "rules": {
                "width": "copy width exactly",
                "height": "copy height exactly",
                "scene_index": "0..scene_count-1 in order",
                "duration_seconds": "copy scene_durations_seconds exactly",
                "on_screen_text": "1 to 6 word-equivalents (CJK: up to 12 characters)",
                "narration": "3 to 60 word-equivalents (CJK: up to 120 characters), factual to the idea",
                "motif": "one of motifs, cycling in order",
                "style": "leave null; the studio assigns per-scene styles from styles and style_rules",
            },
        }
        parts = [
            f"Idea:\n{inp.idea}",
            f"Computed options (obey exactly):\n{json.dumps(options, indent=2)}",
        ]
        if ctx.answers:
            parts.append(f"Answers:\n{json.dumps(ctx.answers, indent=2, default=str)}")
        if ctx.note:
            parts.append(f"Change request: {ctx.note}")
        return system, "\n\n".join(parts)

    def fallback(self, inp: VectorBrief, ctx: StationContext) -> VectorPlan:
        count = scene_count_for(inp)
        frames = split_frames(inp.duration_seconds, count)
        beats = _fallback_beats(inp.idea, count, inp.language)
        motifs = _motif_list(inp)
        title = derive_title(inp.idea, inp.title)
        scenes: list[SceneSpec] = []
        used_on_screen: set[str] = set()

        def pick_on_screen(i: int, beat: str) -> str:
            source = (title if i == 0 else beat).split()[:6]
            cjk = languages.is_cjk(inp.language)
            if cjk:
                base = languages.clip_text(title if i == 0 else beat, 6, inp.language) or str(i + 1)
                candidate = base if normalise_text(base) not in used_on_screen else f"{base[:10]}{i + 1}"
                return candidate
            for width in range(len(source), 0, -1):
                for start in range(0, len(source) - width + 1):
                    candidate = " ".join(source[start : start + width])
                    if normalise_text(candidate) not in used_on_screen:
                        return candidate
            for width in range(min(len(source), 5), 0, -1):
                candidate = f"{' '.join(source[:width])} {i + 1}"
                if normalise_text(candidate) not in used_on_screen:
                    return candidate
            return str(i + 1)

        for i, beat in enumerate(beats):
            on_screen = pick_on_screen(i, beat)
            used_on_screen.add(normalise_text(on_screen))
            scenes.append(
                SceneSpec(
                    index=i,
                    title=_headline(beat, 8) or f"Scene {i + 1}",
                    on_screen_text=on_screen,
                    narration=beat.strip() or inp.idea.strip(),
                    duration_seconds=round(frames[i] / FPS, 4),
                    motif=motifs[i % len(motifs)],
                    language=languages.normalise_code(inp.language),
                )
            )
        width, height = video_settings.resolve_dimensions(
            inp.aspect, inp.resolution, inp.width, inp.height
        )
        return VectorPlan(
            title=title,
            logline=" ".join(inp.idea.split())[:240],
            aspect=inp.aspect,
            style=inp.style,
            duration_seconds=inp.duration_seconds,
            scene_count=count,
            scenes=scenes,
            width=width,
            height=height,
            language=languages.normalise_code(inp.language),
        )

    def check(self, out: VectorPlan, inp: VectorBrief, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        expected_count = scene_count_for(inp)
        if not out.title.strip():
            issues.append(Issue(code="title", field="title", message="Title is empty.", hint="Return a short title."))
        if not out.logline.strip():
            issues.append(Issue(code="logline", field="logline", message="Logline is empty."))
        if out.aspect != inp.aspect:
            issues.append(Issue(code="aspect", field="aspect", message=f"Aspect must be {inp.aspect}."))
        expected_width, expected_height = video_settings.resolve_dimensions(
            inp.aspect, inp.resolution, inp.width, inp.height
        )
        if out.width != expected_width or out.height != expected_height:
            issues.append(
                Issue(
                    code="resolution",
                    field="width",
                    message=f"Resolution must be {expected_width}x{expected_height}.",
                    hint="Copy width and height from the computed options.",
                )
            )
        if out.style != inp.style:
            issues.append(Issue(code="style", field="style", message=f"Style must be {inp.style}."))
        if abs(out.duration_seconds - inp.duration_seconds) > 1e-6:
            issues.append(
                Issue(code="duration", field="duration_seconds", message=f"Duration must be {inp.duration_seconds}.")
            )
        if out.scene_count != expected_count or len(out.scenes) != expected_count:
            issues.append(
                Issue(
                    code="scene_count",
                    field="scenes",
                    message=f"Expected {expected_count} scenes, got {len(out.scenes)}.",
                    hint=f"Return exactly {expected_count} scenes in order.",
                )
            )
        motifs = _motif_list(inp)
        target = round(inp.duration_seconds * FPS)
        frames = [scene_frames(s.duration_seconds) for s in out.scenes]
        if sum(frames) != target:
            issues.append(
                Issue(
                    code="duration_sum",
                    field="scenes",
                    message=f"Scene lengths sum to {sum(frames) / FPS:.3f}s ({sum(frames)} frames), target is {target / FPS:.3f}s ({target} frames).",
                    hint="Set each scene duration to the computed scene_durations_seconds.",
                )
            )
        for position, scene in enumerate(out.scenes):
            where = f"scenes[{position}]"
            if scene.index != position:
                issues.append(
                    Issue(code="scene_index", field=where, message=f"Scene index {scene.index} should be {position}.")
                )
            if not scene.title.strip():
                issues.append(Issue(code="scene_title", field=f"{where}.title", message="Scene title is empty."))
            words = languages.text_units(scene.on_screen_text, inp.language)
            if not 1 <= words <= 6:
                issues.append(
                    Issue(
                        code="on_screen_text",
                        field=f"{where}.on_screen_text",
                        message=f"On-screen text has {words} word-equivalents, allowed 1 to 6.",
                        hint="Shorten the on-screen text to at most 6 word-equivalents (12 CJK characters).",
                    )
                )
            narration_words = languages.text_units(scene.narration, inp.language)
            if not 3 <= narration_words <= 60:
                issues.append(
                    Issue(
                        code="narration",
                        field=f"{where}.narration",
                        message=f"Narration has {narration_words} word-equivalents, allowed 3 to 60.",
                    )
                )
            if not MIN_SCENE_FRAMES <= scene_frames(scene.duration_seconds) <= MAX_SCENE_FRAMES:
                issues.append(
                    Issue(
                        code="scene_duration",
                        field=f"{where}.duration_seconds",
                        message=f"Scene lasts {scene.duration_seconds}s; allowed "
                        f"{MIN_SCENE_FRAMES / FPS:.2f}s to {MAX_SCENE_FRAMES / FPS:.2f}s.",
                    )
                )
            if scene.motif not in motifs:
                issues.append(
                    Issue(
                        code="motif",
                        field=f"{where}.motif",
                        message=f"Motif {scene.motif!r} is not allowed; use one of {motifs}.",
                    )
                )
        return issues


class StoryboardStation(Station):
    id = "storyboard"
    version = "1"
    title = "Storyboard and SVG layers"
    checkpoint = True
    input_model = VectorPlan
    output_model = StoryboardOut

    def run(self, inp: VectorPlan, ctx: StationContext) -> StoryboardOut:
        run_dir = _run_dir(ctx)
        work = ctx.station_dir / "work"  # type: ignore[operator]
        script = Script(title=inp.title, logline=inp.logline, scenes=inp.scenes)
        layouts: list[dict[str, Any]] = []
        previews: list[str] = []
        for scene in inp.scenes:
            layout = design_scene_assets(
                scene,
                inp.aspect,
                scene.style or inp.style,
                len(inp.scenes),
                work,
                width=inp.width,
                height=inp.height,
            )
            for name, spec in layout["layers"].items():
                spec["path"] = _rel_to_run(Path(spec["path"]), run_dir)
                layout["layers"][name] = spec
            preview = work / "previews" / f"scene_{scene.index + 1:02d}.svg"
            if preview.exists():
                previews.append(_rel_to_run(preview, run_dir))
            layouts.append(layout)
        return StoryboardOut(
            script=script,
            aspect=inp.aspect,
            style=inp.style,
            workspace_rel=_rel_to_run(work, run_dir),
            layouts=layouts,
            previews=previews,
            width=inp.width,
            height=inp.height,
        )

    def check(self, out: StoryboardOut, inp: VectorPlan, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        run_dir = _run_dir(ctx)
        if len(out.layouts) != len(inp.scenes):
            issues.append(
                Issue(
                    code="layout_count",
                    message=f"Expected {len(inp.scenes)} layouts, got {len(out.layouts)}.",
                )
            )
        for i, layout in enumerate(out.layouts):
            layers = layout.get("layers", {})
            for name in ("background", "title", "subtitle"):
                spec = layers.get(name)
                if not spec or not _abs_in_run(spec.get("path", ""), run_dir).exists():
                    issues.append(
                        Issue(code="missing_layer", field=f"layouts[{i}].{name}", message=f"Missing {name} layer SVG.")
                    )
        if len(out.previews) < len(inp.scenes):
            issues.append(
                Issue(
                    code="missing_preview",
                    message=f"Only {len(out.previews)} of {len(inp.scenes)} scene previews were written.",
                )
            )
        return issues

    def preview(self, out: StoryboardOut, inp: VectorPlan, ctx: StationContext) -> list[Path]:
        run_dir = _run_dir(ctx)
        paths = [_abs_in_run(rel, run_dir) for rel in out.previews]
        return [paths[index] for index in _sample_indices(len(paths), PREVIEW_MAX)]


class VsdlStation(Station):
    id = "vsdl"
    version = "1"
    title = "VSDL document and render props"
    input_model = StoryboardOut
    output_model = VsdlOut

    def run(self, inp: StoryboardOut, ctx: StationContext) -> VsdlOut:
        run_dir = _run_dir(ctx)
        workspace = _abs_in_run(inp.workspace_rel, run_dir)
        abs_layouts: dict[int, dict[str, Any]] = {}
        for i, layout in enumerate(inp.layouts):
            copy = json.loads(json.dumps(layout))
            for name, spec in copy["layers"].items():
                spec["path"] = str(_abs_in_run(spec["path"], run_dir))
                copy["layers"][name] = spec
            abs_layouts[i] = copy
        document, assets = build_vsdl(
            ctx.run_id or "run",
            inp.script,
            inp.aspect,
            abs_layouts,
            width=inp.width,
            height=inp.height,
        )
        first_style = inp.script.scenes[0].style if inp.script.scenes and inp.script.scenes[0].style else inp.style
        background = palette_for(first_style)["bg_top"]
        props = compile_to_props(document, assets, background)
        props_path = workspace / "remotion-props.json"
        props_path.write_text(json.dumps(props), encoding="utf-8")
        rel_assets = {
            asset_id: {**spec, "path": _rel_to_run(Path(spec["path"]), run_dir)}
            for asset_id, spec in assets.items()
        }
        return VsdlOut(
            document=document,
            assets=rel_assets,
            background=background,
            props_rel=_rel_to_run(props_path, run_dir),
            previews=inp.previews,
            titles=[scene.title for scene in inp.script.scenes],
            duration_frames=document["duration_frames"],
        )

    def check(self, out: VsdlOut, inp: StoryboardOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        try:
            validate_vsdl(out.document)
        except Exception as exc:
            issues.append(Issue(code="vsdl_invalid", message=str(exc)))
        expected_frames = sum(scene_frames(scene.duration_seconds) for scene in inp.script.scenes)
        if out.duration_frames != expected_frames:
            issues.append(
                Issue(
                    code="duration_frames",
                    message=f"VSDL spans {out.duration_frames} frames, script expects {expected_frames}.",
                )
            )
        if len(out.document.get("shots", [])) != len(inp.script.scenes):
            issues.append(
                Issue(
                    code="shot_count",
                    message=f"VSDL has {len(out.document.get('shots', []))} shots for {len(inp.script.scenes)} scenes.",
                )
            )
        run_dir = _run_dir(ctx)
        if not _abs_in_run(out.props_rel, run_dir).exists():
            issues.append(Issue(code="missing_props", message="Compiled render props file is missing."))
        scenes = [scene.model_dump() for scene in inp.script.scenes]
        layer_paths = [
            {
                name: str(_abs_in_run(spec.get("path", ""), run_dir))
                for name, spec in (layout.get("layers") or {}).items()
                if spec.get("path")
            }
            for layout in inp.layouts
        ]
        guidance = None
        if isinstance(ctx.answers, dict):
            raw_guidance = ctx.answers.get("platform_guidance")
            if isinstance(raw_guidance, dict) and raw_guidance:
                guidance = raw_guidance
        issues.extend(
            vector_text_gates(
                scenes,
                layer_paths,
                inp.aspect,
                aspect_sizes={**ASPECTS, inp.aspect: (inp.width, inp.height)},
                guidance=guidance,
            )
        )
        return issues


def _contact_sheet_svg(previews: list[str], titles: list[str], run_dir: Path, width: int, height: int) -> str:
    picked = _sample_indices(len(previews), CONTACT_SHEET_MAX)
    sheet_previews = [previews[index] for index in picked]
    thumb_w = 480
    thumb_h = round(thumb_w * height / width)
    cols = 1 if len(sheet_previews) <= 2 else 2
    rows = max(1, math.ceil(len(sheet_previews) / cols))
    gap = 24
    label_h = 34
    sheet_w = cols * thumb_w + (cols + 1) * gap
    sheet_h = rows * (thumb_h + label_h) + (rows + 1) * gap
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{sheet_w}" height="{sheet_h}" '
        f'viewBox="0 0 {sheet_w} {sheet_h}">',
        f'<rect width="{sheet_w}" height="{sheet_h}" fill="#0b0d12"/>',
    ]
    for position, (original, rel) in enumerate(zip(picked, sheet_previews)):
        path = _abs_in_run(rel, run_dir)
        if not path.exists():
            continue
        encoded = base64.b64encode(path.read_bytes()).decode("ascii")
        col = position % cols
        row = position // cols
        x = gap + col * (thumb_w + gap)
        y = gap + row * (thumb_h + label_h + gap)
        parts.append(
            f'<image x="{x}" y="{y}" width="{thumb_w}" height="{thumb_h}" '
            f'href="data:image/svg+xml;base64,{encoded}"/>'
        )
        label = titles[original] if original < len(titles) else f"Scene {original + 1}"
        clean = (label or "").replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        parts.append(
            f'<text x="{x}" y="{y + thumb_h + 24}" fill="#f5f1e6" '
            f'font-family="Segoe UI, Helvetica Neue, Arial, sans-serif" font-size="20">'
            f'{original + 1}. {clean}</text>'
        )
    parts.append("</svg>")
    return "\n".join(parts)


class PreviewStation(Station):
    id = "preview"
    version = "1"
    title = "Pre-render contact sheet"
    checkpoint = True
    input_model = VsdlOut
    output_model = PreRenderOut

    def run(self, inp: VsdlOut, ctx: StationContext) -> PreRenderOut:
        run_dir = _run_dir(ctx)
        canvas = inp.document["canvas"]
        width, height = int(canvas["width"]), int(canvas["height"])
        titles = inp.titles or [f"Scene {i + 1}" for i in range(len(inp.previews))]
        sheet = _contact_sheet_svg(inp.previews, titles, run_dir, width, height)
        sheet_path = ctx.preview_path("contact_sheet.svg")
        sheet_path.write_text(sheet, encoding="utf-8")
        starts = [int(shot.get("start_frame", 0)) for shot in inp.document.get("shots", [])]
        total = int(inp.document["duration_frames"])
        return PreRenderOut(
            contact_sheet_rel=_rel_to_run(sheet_path, run_dir),
            props_rel=inp.props_rel,
            total_frames=total,
            duration_seconds=round(total / FPS, 3),
            width=width,
            height=height,
            shot_starts=starts,
            output_rel="output/video.mp4",
        )

    def preview(self, out: PreRenderOut, inp: VsdlOut, ctx: StationContext) -> list[Path]:
        return [_abs_in_run(out.contact_sheet_rel, _run_dir(ctx))]

    def check(self, out: PreRenderOut, inp: VsdlOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        run_dir = _run_dir(ctx)
        if not _abs_in_run(out.contact_sheet_rel, run_dir).exists():
            issues.append(Issue(code="missing_contact_sheet", message="Contact sheet was not written."))
        if not _abs_in_run(out.props_rel, run_dir).exists():
            issues.append(Issue(code="missing_props", message="Render props file is missing."))
        starts = out.shot_starts
        if starts and starts[0] != 0:
            issues.append(Issue(code="timeline", message=f"First shot starts at frame {starts[0]}, expected 0."))
        if starts != sorted(starts) or len(set(starts)) != len(starts):
            issues.append(Issue(code="timeline", message="Shot start frames are not strictly increasing."))
        if out.total_frames != int(inp.document["duration_frames"]):
            issues.append(
                Issue(
                    code="timeline",
                    message=f"Pre-render spans {out.total_frames} frames, VSDL spans {inp.document['duration_frames']}.",
                )
            )
        return issues


class RenderStation(Station):
    id = "render"
    version = "1"
    title = "Render MP4"
    input_model = PreRenderOut
    output_model = RenderOut

    def __init__(self, render_fn: RenderFn | None = None):
        self.render_fn = render_fn or _render_segmented

    def run(self, inp: PreRenderOut, ctx: StationContext) -> RenderOut:
        run_dir = _run_dir(ctx)
        props = json.loads(_abs_in_run(inp.props_rel, run_dir).read_text(encoding="utf-8"))
        workspace = ctx.station_dir / "work"  # type: ignore[operator]
        workspace.mkdir(parents=True, exist_ok=True)
        output_path = _abs_in_run(inp.output_rel, run_dir)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        kwargs: dict[str, Any] = {}
        try:
            if "control" in inspect.signature(self.render_fn).parameters:
                kwargs["control"] = _RenderControl(ctx.should_pause)
        except (TypeError, ValueError):
            pass
        produced = Path(self.render_fn(props, workspace, output_path, **kwargs))
        if not produced.exists():
            produced = output_path
        size = produced.stat().st_size if produced.exists() else 0
        probe, source = _probe_video(produced) if produced.exists() else (None, "unavailable")
        return RenderOut(
            video_rel=_rel_to_run(produced, run_dir) if produced.exists() else inp.output_rel,
            size_bytes=size,
            duration_seconds=probe["duration_seconds"] if probe else None,
            width=probe["width"] if probe else None,
            height=probe["height"] if probe else None,
            expected_duration_seconds=inp.duration_seconds,
            expected_width=inp.width,
            expected_height=inp.height,
            probe=source,
        )

    def check(self, out: RenderOut, inp: PreRenderOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        run_dir = _run_dir(ctx)
        video = _abs_in_run(out.video_rel, run_dir)
        if not video.exists() or out.size_bytes <= 0:
            issues.append(Issue(code="missing_video", field="video_rel", message="Rendered video is missing or empty."))
            return issues
        if out.probe == "unavailable":
            issues.append(
                Issue(
                    code="probe_unavailable",
                    severity="warn",
                    message="No video probe (ffprobe or built-in MP4 reader) is available; video length and size were not probed.",
                )
            )
            return issues
        if out.duration_seconds is not None and abs(out.duration_seconds - inp.duration_seconds) > 0.5:
            issues.append(
                Issue(
                    code="video_duration",
                    field="duration_seconds",
                    message=f"Rendered video lasts {out.duration_seconds:.2f}s, planned {inp.duration_seconds:.2f}s.",
                )
            )
        if out.width is not None and out.height is not None and (out.width, out.height) != (inp.width, inp.height):
            issues.append(
                Issue(
                    code="video_size",
                    field="width",
                    message=f"Rendered video is {out.width}x{out.height}, planned {inp.width}x{inp.height}.",
                )
            )
        return issues


class VerifyStation(Station):
    id = "verify"
    version = "1"
    title = "Verify output"
    input_model = RenderOut
    output_model = VerifyOut

    def run(self, inp: RenderOut, ctx: StationContext) -> VerifyOut:
        run_dir = _run_dir(ctx)
        video = _abs_in_run(inp.video_rel, run_dir)
        probe, source = _probe_video(video)
        duration_ok = probe is None or (
            probe["duration_seconds"] is not None
            and abs(probe["duration_seconds"] - inp.expected_duration_seconds) <= 0.5
        )
        size_ok = probe is None or (probe["width"], probe["height"]) == (
            inp.expected_width,
            inp.expected_height,
        )
        passed = video.exists() and video.stat().st_size > 0 and duration_ok and size_ok
        return VerifyOut(
            passed=passed,
            video_rel=inp.video_rel,
            duration_seconds=probe["duration_seconds"] if probe else None,
            expected_duration_seconds=inp.expected_duration_seconds,
            width=probe["width"] if probe else None,
            height=probe["height"] if probe else None,
            expected_width=inp.expected_width,
            expected_height=inp.expected_height,
            probe=source,
        )

    def check(self, out: VerifyOut, inp: RenderOut, ctx: StationContext) -> list[Issue]:
        issues: list[Issue] = []
        if not out.passed:
            issues.append(
                Issue(
                    code="verify_failed",
                    message="Rendered video is missing or does not match the planned length and frame size.",
                )
            )
        if out.probe == "unavailable":
            issues.append(
                Issue(
                    code="probe_unavailable",
                    severity="warn",
                    message="No video probe (ffprobe or built-in MP4 reader) is available; verified file presence and size only.",
                )
            )
        return issues


def build_vector_line(render_fn: RenderFn | None = None) -> Line:
    return Line(
        id="vector",
        title="Vector animation",
        brief_model=VectorBrief,
        stations=[
            PlanStation(),
            StoryboardStation(),
            VsdlStation(),
            PreviewStation(),
            RenderStation(render_fn),
            VerifyStation(),
        ],
        questions=QUESTIONS,
    )
