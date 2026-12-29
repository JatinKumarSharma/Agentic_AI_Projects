"""Colony plan for the vector line: outline, title, scenes and backgrounds as small units."""

from __future__ import annotations

import json
from typing import Any, Callable

from pydantic import BaseModel, Field

from pvse import languages
from pvse.colony.board import Board
from pvse.colony.checks import (
    GENERIC_OPENERS,
    MAX_WORDS_PER_SECOND,
    normalise_text,
    number_issues,
    placeholder_issues,
    reading_speed_issues,
    sentence_overlap,
    word_count,
    words,
)
from pvse.colony.runner import ColonyPlan
from pvse.colony.sampler import Sampler
from pvse.colony.style import banned_cliche, render_style_card, style_card
from pvse.colony.units import Unit, reply_contract
from pvse.line.models import Issue
from pvse.production.scriptwriter import _headline, derive_title

MIN_BEAT_WORDS = 3
MAX_BEAT_WORDS = 9
MIN_NARRATION_WORDS = 3
MAX_NARRATION_WORDS = 22
SINGLE_UNIT_MAX_SCENES = 36
OUTLINE_SECTION_BEATS = 12
SCENE_SECTION_SCENES = 6
TITLE_BEAT_SAMPLE = 18


def _vl() -> Any:
    from pvse.production import vector_line

    return vector_line


def pacing_roles(count: int) -> list[str]:
    """Deterministic pacing template: a five-part arc repeated per section.

    Shorter outlines pick evenly spaced beats from the same arc, so the first beat is always
    the hook and the last the payoff.
    """
    arc = ["hook", "context", "step", "turn", "payoff"]
    if count <= 0:
        return []
    if count == 1:
        return [arc[0]]
    if count <= len(arc):
        last = len(arc) - 1
        return [arc[round(index * last / (count - 1))] for index in range(count)]
    return [arc[index % len(arc)] for index in range(count)]


class BeatOut(BaseModel):
    role: str
    claim: str


class OutlineOut(BaseModel):
    beats: list[BeatOut]


class TitleOut(BaseModel):
    title: str
    logline: str


class SceneOut(BaseModel):
    on_screen_text: str
    narration: str


class SceneBatchOut(BaseModel):
    scenes: list[SceneOut]


class BackgroundOut(BaseModel):
    motif: str


def _clamp_claim(text: str, fallback_words: list[str]) -> str:
    parts = words(text)
    if len(parts) < MIN_BEAT_WORDS:
        parts = parts + [word for word in fallback_words if word not in parts][: MIN_BEAT_WORDS - len(parts)]
    if len(parts) < MIN_BEAT_WORDS:
        parts = (parts + ["the", "idea", "today"])[:MIN_BEAT_WORDS]
    return " ".join(parts[:MAX_BEAT_WORDS])


def narration_bounds(duration_seconds: float) -> tuple[int, int]:
    cap = max(MIN_NARRATION_WORDS, int(MAX_WORDS_PER_SECOND * max(0.0, duration_seconds) + 1e-9))
    high = max(MIN_NARRATION_WORDS, min(MAX_NARRATION_WORDS, cap))
    return MIN_NARRATION_WORDS, high


def _fit_narration(text: str, low: int, high: int, language: str, fallback: str = "") -> str:
    source = (text or fallback or "").strip()
    out = languages.clip_text(source, high, language)
    filler = fallback or source
    guard = 0
    while languages.text_units(out, language) < low and filler and guard < 4:
        out = languages.clip_text((out + " " + filler).strip(), high, language)
        guard += 1
    return out or source[:240]


def _fallback_scene(
    raw: str,
    beat_text: str,
    title: str,
    first: bool,
    low: int,
    high: int,
    language: str,
) -> dict[str, str]:
    if language != "en":
        on_screen = languages.clip_text(title if first else raw, 6, language) or languages.clip_text(
            beat_text, 6, language
        )
        return {
            "on_screen_text": on_screen or (title if first else beat_text)[:60],
            "narration": _fit_narration(raw, low, high, language, beat_text),
        }
    on_screen = _headline(title if first else raw, 6) or _headline(beat_text, 6)
    return {
        "on_screen_text": " ".join(on_screen.split()[:6]) or beat_text[:60],
        "narration": _trim_to_words(raw, low, high, words(beat_text) + words(raw)),
    }


def _fallback_title_logline(idea: str, fixed_title: str | None, language: str) -> dict[str, str]:
    if language != "en":
        title = fixed_title or languages.clip_text(idea, 5, language) or idea[:80]
        if not fixed_title and languages.text_units(title, language) < 2:
            title = languages.clip_text(idea + " " + idea, 5, language) or title
        logline = _fit_narration(idea, 6, 25, language, idea)
        return {"title": title[:120], "logline": logline[:240]}
    fill = words(idea)
    logline = _trim_to_words("An animated explainer shows " + idea, 6, 25, fill)
    title = fixed_title or _headline(idea, 5)
    if not fixed_title and word_count(title) < 2:
        title = (title + " " + " ".join(fill[:2])).strip()[:80]
    return {"title": title[:120], "logline": logline[:240]}


def _trim_to_words(text: str, low: int, high: int, filler: list[str]) -> str:
    parts = text.split()
    if len(parts) > high:
        parts = parts[:high]
    if len(parts) < low:
        extra = [word for word in filler if word not in parts][: low - len(parts)]
        parts = parts + extra
    while len(parts) < low:
        parts = parts + parts[-1:]
    return " ".join(parts).strip()


def check_outline(
    model: OutlineOut,
    roles: list[str],
    idea: str,
    guidance: dict[str, Any] | None,
    language: str = "en",
) -> list[Issue]:
    issues: list[Issue] = []
    if len(model.beats) != len(roles):
        issues.append(
            Issue(
                code="outline_count",
                field="beats",
                message=f"Expected {len(roles)} beats, got {len(model.beats)}.",
                hint=f"Return exactly {len(roles)} beats in role order {roles}.",
            )
        )
    seen: list[str] = []
    for index, beat in enumerate(model.beats):
        where = f"beats[{index}]"
        expected_role = roles[index] if index < len(roles) else None
        if expected_role is not None and beat.role.strip().lower() != expected_role:
            issues.append(
                Issue(
                    code="outline_role",
                    field=f"{where}.role",
                    message=f"Beat {index + 1} role is {beat.role!r}; expected {expected_role!r}.",
                    hint=f"Use role order {roles}.",
                )
            )
        count = languages.text_units(beat.claim, language)
        if not MIN_BEAT_WORDS <= count <= MAX_BEAT_WORDS:
            issues.append(
                Issue(
                    code="beat_words",
                    field=f"{where}.claim",
                    message=f"Beat claim has {count} word-equivalents, allowed {MIN_BEAT_WORDS} to {MAX_BEAT_WORDS}.",
                    hint="Keep the claim to one short phrase of 3 to 9 word-equivalents.",
                )
            )
        issues.extend(placeholder_issues(beat.claim, f"{where}.claim"))
        issues.extend(number_issues(beat.claim, idea, f"{where}.claim"))
        cliche = banned_cliche(beat.claim)
        if cliche:
            issues.append(
                Issue(code="cliche", field=f"{where}.claim", message=f"Beat {index + 1} uses banned cliché {cliche!r}.")
            )
        if normalise_text(beat.claim) in seen or any(sentence_overlap(beat.claim, other) > 0.75 for other in seen):
            issues.append(
                Issue(code="beat_repeat", field=f"{where}.claim", message=f"Beat {index + 1} repeats an earlier beat.")
            )
        seen.append(beat.claim)
    if guidance and model.beats:
        first = model.beats[0].claim.strip().lower()
        if any(first.startswith(opener) for opener in GENERIC_OPENERS):
            issues.append(
                Issue(
                    code="hook_weak",
                    field="beats[0].claim",
                    message="The first beat opens with a generic intro instead of the platform hook.",
                    hint=guidance.get("hook") or "",
                )
            )
    return issues


def check_title(
    model: TitleOut,
    idea: str,
    requested_title: str | None,
    language: str = "en",
) -> list[Issue]:
    issues: list[Issue] = []
    title = model.title.strip()
    logline = model.logline.strip()
    if requested_title:
        if title != requested_title.strip():
            issues.append(
                Issue(
                    code="title_fixed",
                    field="title",
                    message="The title was given by the user and must be used exactly.",
                    hint=f"Return title {requested_title.strip()!r}.",
                )
            )
    else:
        title_words = languages.text_units(title, language)
        if not 2 <= title_words <= 5:
            issues.append(
                Issue(
                    code="title_words",
                    field="title",
                    message=f"Title has {title_words} word-equivalents, allowed 2 to 5.",
                    hint="Shorten or expand the title to 2 to 5 word-equivalents.",
                )
            )
    logline_words = languages.text_units(logline, language)
    if not 6 <= logline_words <= 25:
        issues.append(
            Issue(
                code="logline_words",
                field="logline",
                message=f"Logline has {logline_words} word-equivalents, allowed 6 to 25.",
                hint="Write one sentence of 6 to 25 word-equivalents.",
            )
        )
    issues.extend(placeholder_issues(title, "title"))
    issues.extend(placeholder_issues(logline, "logline"))
    issues.extend(number_issues(logline, idea, "logline"))
    issues.extend(number_issues(title, idea, "title"))
    cliche = banned_cliche(title) or banned_cliche(logline)
    if cliche:
        issues.append(Issue(code="cliche", message=f"Title or logline uses banned cliché {cliche!r}."))
    if normalise_text(logline) and normalise_text(logline) in normalise_text(idea):
        issues.append(
            Issue(
                code="logline_copy",
                field="logline",
                message="Logline copies the brief instead of summarising it.",
            )
        )
    return issues


def check_scene(
    model: SceneOut,
    *,
    index: int,
    duration: float,
    idea: str,
    previous: dict[str, str] | None,
    is_hook: bool,
    guidance: dict[str, Any] | None,
    language: str = "en",
) -> list[Issue]:
    issues: list[Issue] = []
    on_screen = model.on_screen_text.strip()
    narration = model.narration.strip()
    on_words = languages.text_units(on_screen, language)
    if not 1 <= on_words <= 6:
        issues.append(
            Issue(
                code="on_screen_text",
                field="on_screen_text",
                message=f"On-screen text has {on_words} word-equivalents, allowed 1 to 6.",
                hint="Shorten the on-screen text to at most 6 word-equivalents (12 CJK characters).",
            )
        )
    low, high = narration_bounds(duration)
    count = languages.text_units(narration, language)
    if not low <= count <= high:
        issues.append(
            Issue(
                code="narration_words",
                field="narration",
                message=f"Narration has {count} word-equivalents, allowed {low} to {high} for a {duration:.2f}s scene.",
                hint=f"Write one sentence of {low} to {high} word-equivalents.",
            )
        )
    issues.extend(reading_speed_issues(narration, duration, "narration", language=language))
    issues.extend(placeholder_issues(on_screen, "on_screen_text"))
    issues.extend(placeholder_issues(narration, "narration"))
    issues.extend(number_issues(narration, idea, "narration"))
    issues.extend(number_issues(on_screen, idea, "on_screen_text"))
    for field, text in (("on_screen_text", on_screen), ("narration", narration)):
        cliche = banned_cliche(text)
        if cliche:
            issues.append(Issue(code="cliche", field=field, message=f"Uses banned cliché {cliche!r}."))
    if previous:
        prev_on = previous.get("on_screen_text") or ""
        prev_narration = previous.get("narration") or ""
        if prev_on and (normalise_text(on_screen) == normalise_text(prev_on) or sentence_overlap(on_screen, prev_on) > 0.75):
            issues.append(
                Issue(
                    code="duplicate_text",
                    field="on_screen_text",
                    message="On-screen text repeats the previous scene.",
                )
            )
        if prev_narration and sentence_overlap(narration, prev_narration) > 0.75:
            issues.append(
                Issue(code="duplicate_text", field="narration", message="Narration repeats the previous scene.")
            )
    if is_hook and guidance:
        lowered = narration.lower()
        if count < 3 or any(lowered.startswith(opener) for opener in GENERIC_OPENERS):
            issues.append(
                Issue(
                    code="hook_weak",
                    field="narration",
                    message="Scene 0 does not open with the platform hook.",
                    hint=guidance.get("hook") or "",
                )
            )
    return issues


def check_background(model: BackgroundOut, motifs: list[str], previous_motif: str | None) -> list[Issue]:
    issues: list[Issue] = []
    motif = model.motif.strip().lower()
    if motif not in motifs:
        issues.append(
            Issue(
                code="motif",
                field="motif",
                message=f"Motif {model.motif!r} is not allowed; use one of {motifs}.",
                hint=f"Pick exactly one of: {', '.join(motifs)}.",
            )
        )
    elif previous_motif and motif == previous_motif and len(motifs) > 1:
        issues.append(
            Issue(
                code="motif_repeat",
                field="motif",
                message=f"Motif {motif!r} repeats the previous scene's motif.",
                hint="Pick a different motif from the allowed list.",
            )
        )
    return issues


def _scene_user(
    *,
    idea: str,
    title: str,
    index: int,
    count: int,
    duration: float,
    beat: dict[str, str],
    board: Board,
    unit_id: str,
    guidance: dict[str, Any] | None,
    has_previous: bool,
    note: str = "",
    language: str = "en",
) -> str:
    low, high = narration_bounds(duration)
    card = render_style_card(style_card(idea, board, title))
    last_line = board.last_text("scene", before=unit_id)
    parts = [
        f"Idea:\n{idea}",
        f"Title: {title}",
        languages.language_prompt(language),
        f"Scene {index} of {count - 1} (zero-based index {index}).",
        f"Assigned beat ({beat.get('role', 'step')}): {beat.get('claim', '')}",
        f"Scene length: {duration:.2f} seconds. Narration must be {low} to {high} word-equivalents; on-screen text 1 to 6 word-equivalents.",
    ]
    if index == 0 and guidance:
        parts.append(
            "Platform hook for scene 0 (open with this, no slow intro):\n"
            + str(guidance.get("hook") or "Open with the single most interesting claim or question.")
        )
    if has_previous:
        parts.append(f"Last accepted line before this scene:\n{last_line or '(none)'}")
        if card:
            parts.append(card)
    elif card:
        parts.append(card)
    if note:
        parts.append(f"Change request from the reviewer (apply it to this scene):\n{note}")
    parts.append(
        "Rules: state only the assigned beat; use the idea's own words; no numbers unless they are in the idea; "
        "no clichés; do not repeat an earlier line."
    )
    return "\n\n".join(parts)


def build_colony_plan(inp: Any, ctx: Any, sampler: Sampler, board: Board) -> ColonyPlan:
    vl = _vl()
    idea = inp.idea
    language = languages.normalise_code(getattr(inp, "language", "en"))
    lang_note = languages.language_prompt(language)
    count = vl.scene_count_for(inp)
    if count > SINGLE_UNIT_MAX_SCENES:
        return build_sectioned_plan(inp, ctx, sampler, board)
    frames = vl.split_frames(inp.duration_seconds, count)
    durations = [round(frame / vl.FPS, 4) for frame in frames]
    motifs = vl._motif_list(inp)
    roles = pacing_roles(count)
    guidance = ctx.answers.get("platform_guidance") if isinstance(ctx.answers, dict) else None
    fixed_title = inp.title or None
    title_seed = derive_title(inp.title or idea, inp.title)
    note = str(getattr(ctx, "note", "") or "").strip()

    def fallback_beats() -> list[dict[str, str]]:
        raw_beats = vl._fallback_beats(idea, count, language)
        fill = words(idea)
        out: list[dict[str, str]] = []
        for index, beat in enumerate(raw_beats[:count]):
            claim = _clamp_claim(beat, fill)
            out.append({"role": roles[index], "claim": claim})
        return out

    outline_context = f"Idea: {idea}"
    outline_system = (
        "You are the outline writer of a short animated explainer. Split the idea into exactly "
        f"{count} beats, one claim per beat, in the given role order. Each claim is "
        f"{MIN_BEAT_WORDS} to {MAX_BEAT_WORDS} word-equivalents, uses the idea's words, and states a concrete "
        "thing, action or outcome. Do not invent facts or numbers. Do not use clichés. "
        f"{lang_note} "
        + reply_contract(OutlineOut)
    )
    outline_user = "\n\n".join(
        [
            f"Idea:\n{idea}",
            f"Scene count: {count}. Role order (one per beat, exact spelling): {json.dumps(roles)}",
            f"Scene lengths in seconds: {json.dumps(durations)}",
            "First beat role is hook: make its claim the most interesting point or question of the idea."
            if roles and roles[0] == "hook"
            else "",
            f"Change request from the reviewer:\n{note}" if note else "",
        ]
    ).strip()

    def outline_check(model: OutlineOut) -> list[Issue]:
        return check_outline(model, roles, idea, guidance, language)

    def outline_fallback() -> dict[str, Any]:
        return {"beats": fallback_beats()}

    outline_unit = Unit(
        id="outline",
        kind="outline",
        task="colony_outline",
        system=outline_system,
        user=outline_user,
        output_model=OutlineOut,
        check=outline_check,
        fallback=outline_fallback,
        rubric="outline",
        context=outline_context,
    )

    title_system = (
        "You write a short title (2 to 5 word-equivalents) and a one-line logline (6 to 25 word-equivalents) "
        "for a short animated explainer. Use the idea's own subjects. No clichés, no invented numbers. "
        f"{lang_note} "
        + reply_contract(TitleOut)
    )
    planned_beats = fallback_beats()

    def current_beats() -> list[dict[str, str]]:
        data = board.data_map().get("outline") or {}
        beats = data.get("beats")
        if isinstance(beats, list) and len(beats) == count and all(isinstance(b, dict) and b.get("claim") for b in beats):
            return beats
        return planned_beats

    def make_title_user() -> str:
        parts = [
            f"Idea:\n{idea}",
            f"Outline beats:\n{json.dumps(current_beats(), ensure_ascii=False)}",
            f"The title is fixed by the user: return this exact title {fixed_title!r}." if fixed_title else "",
            f"Change request from the reviewer:\n{note}" if note else "",
        ]
        return "\n\n".join(part for part in parts if part).strip()

    def title_check(model: TitleOut) -> list[Issue]:
        return check_title(model, idea, fixed_title, language)

    def title_fallback() -> dict[str, Any]:
        return _fallback_title_logline(idea, fixed_title, language)

    title_unit = Unit(
        id="title_logline",
        kind="title_logline",
        task="colony_title",
        system=title_system,
        user=make_title_user,
        output_model=TitleOut,
        check=title_check,
        fallback=title_fallback,
        rubric="title_logline",
        context=outline_context,
    )

    def current_title() -> str:
        accepted = board.data_map().get("title_logline") or {}
        return str(accepted.get("title") or fixed_title or title_seed)

    scene_units: list[Unit] = []
    background_units: list[Unit] = []
    for index in range(count):
        unit_id = f"scene_{index:02d}"
        duration = durations[index]
        beat = planned_beats[index] if index < len(planned_beats) else {"role": "step", "claim": idea[:60]}
        low, high = narration_bounds(duration)

        scene_system = (
            "You write one scene of a short animated explainer. Return one JSON object with "
            f"on_screen_text (1 to 6 word-equivalents, a short phrase) and narration ({low} to {high} "
            "word-equivalents, one sentence). Rules: state only the assigned beat; use the idea's words; no numbers "
            "unless they are in the idea; no clichés; match the style card; do not repeat earlier lines. "
            f"{lang_note} "
            + reply_contract(SceneOut)
        )

        def make_scene_user(idx: int = index, uid: str = unit_id) -> str:
            beats_now = current_beats()
            beat_now = beats_now[idx] if idx < len(beats_now) else beat
            title_now = current_title()
            return _scene_user(
                idea=idea,
                title=title_now,
                index=idx,
                count=count,
                duration=durations[idx],
                beat=beat_now,
                board=board,
                unit_id=uid,
                guidance=guidance,
                has_previous=idx > 0,
                note=note,
                language=language,
            )

        def make_scene_check(idx: int = index, dur: float = duration) -> Any:
            def check(model: SceneOut) -> list[Issue]:
                previous = None
                if idx > 0:
                    prev_event = board.accepted().get(f"scene_{idx - 1:02d}")
                    if prev_event and isinstance(prev_event.get("candidate"), dict):
                        previous = prev_event["candidate"]
                    else:
                        beats_now = current_beats()
                        if idx - 1 < len(beats_now):
                            previous = {"narration": beats_now[idx - 1]["claim"]}
                return check_scene(
                    model,
                    index=idx,
                    duration=dur,
                    idea=idea,
                    previous=previous,
                    is_hook=idx == 0,
                    guidance=guidance,
                    language=language,
                )

            return check

        def make_scene_fallback(idx: int = index, dur: float = duration) -> dict[str, Any]:
            low_now, high_now = narration_bounds(dur)
            beats_now = current_beats()
            beat_text = beats_now[idx]["claim"] if idx < len(beats_now) else idea
            raw = vl._fallback_beats(idea, count, language)[idx] if idx < count else idea
            return _fallback_scene(
                raw,
                beat_text,
                (fixed_title or title_seed) if idx == 0 else raw,
                idx == 0,
                low_now,
                high_now,
                language,
            )

        scene_units.append(
            Unit(
                id=unit_id,
                kind="scene",
                task="colony_scene_writer",
                system=scene_system,
                user=make_scene_user,
                output_model=SceneOut,
                check=make_scene_check(),
                fallback=make_scene_fallback,
                rubric="scene",
                index=index,
                context=f"Scene {index + 1} of {count}. Assigned beat: {beat.get('claim', '')}. Idea: {idea}",
            )
        )

        bg_id = f"background_{index:02d}"
        background_system = (
            "You choose the background motif for one scene of an animated explainer. Pick exactly one "
            f"motif from this list: {json.dumps(motifs)}. Choose the motif that best fits the scene's mood "
            "or subject. Do not repeat the previous scene's motif when another motif fits. "
            + reply_contract(BackgroundOut)
        )

        def make_bg_user(idx: int = index, uid: str = bg_id) -> str:
            accepted = board.data_map()
            scene_data = accepted.get(f"scene_{idx:02d}") or {}
            prev = accepted.get(f"background_{idx - 1:02d}") if idx > 0 else None
            parts = [
                f"Idea:\n{idea}",
                f"Scene {idx + 1} of {count}.",
                f"Scene text: {json.dumps(scene_data, ensure_ascii=False)}",
                f"Allowed motifs: {json.dumps(motifs)}",
            ]
            if prev:
                parts.append(f"Previous scene motif (do not repeat): {prev.get('motif')!r}")
            if note:
                parts.append(f"Change request from the reviewer:\n{note}")
            parts.append("Return the single best motif.")
            return "\n\n".join(parts)

        def make_bg_check(idx: int = index) -> Callable[[BackgroundOut], list[Issue]]:
            def check(model: BackgroundOut) -> list[Issue]:
                previous_motif = None
                if idx > 0:
                    prev = board.accepted().get(f"background_{idx - 1:02d}")
                    if prev and isinstance(prev.get("candidate"), dict):
                        previous_motif = prev["candidate"].get("motif")
                return check_background(model, motifs, previous_motif)

            return check

        def make_bg_fallback(idx: int = index) -> dict[str, Any]:
            previous_motif = None
            if idx > 0:
                prev = board.accepted().get(f"background_{idx - 1:02d}")
                if prev and isinstance(prev.get("candidate"), dict):
                    previous_motif = prev["candidate"].get("motif")
            picked = motifs[idx % len(motifs)]
            if len(motifs) > 1 and picked == previous_motif:
                picked = next((motif for motif in motifs if motif != previous_motif), picked)
            return {"motif": picked}

        background_units.append(
            Unit(
                id=bg_id,
                kind="background",
                task="colony_background",
                system=background_system,
                user=make_bg_user,
                output_model=BackgroundOut,
                check=make_bg_check(),
                fallback=make_bg_fallback,
                rubric="background",
                index=index,
                has_previous=index > 0,
                context=f"Idea: {idea}. Scene {index + 1} of {count}.",
            )
        )

    def assemble(accepted: dict[str, dict[str, Any]]) -> Any:
        from pvse.production.vector_line import VectorPlan
        from pvse.production.models import SceneSpec

        outline_data = accepted.get("outline") or {}
        beats = outline_data.get("beats") or fallback_beats()
        title_data = accepted.get("title_logline") or title_fallback()
        title = str(title_data.get("title") or fixed_title or title_seed)
        logline = str(
            title_data.get("logline")
            or (
                _fit_narration(idea, 6, 25, language, idea)
                if language != "en"
                else _trim_to_words(idea, 6, 25, words(idea))
            )
        )
        scenes: list[SceneSpec] = []
        for index in range(count):
            scene_data = accepted.get(f"scene_{index:02d}")
            if not isinstance(scene_data, dict) or "on_screen_text" not in scene_data:
                fb = scene_units[index].fallback()
                scene_data = fb if isinstance(fb, dict) else {"on_screen_text": title[:60], "narration": idea[:200]}
            bg_data = accepted.get(f"background_{index:02d}")
            motif = bg_data.get("motif") if isinstance(bg_data, dict) else None
            if motif not in motifs:
                motif = motifs[index % len(motifs)]
            beat = beats[index]["claim"] if index < len(beats) and isinstance(beats[index], dict) else ""
            scenes.append(
                SceneSpec(
                    index=index,
                    title=_headline(beat, 8) or _headline(scene_data["on_screen_text"], 8) or f"Scene {index + 1}",
                    on_screen_text=str(scene_data["on_screen_text"]),
                    narration=str(scene_data["narration"]),
                    duration_seconds=durations[index],
                    motif=str(motif),
                    language=language,
                )
            )
        from pvse.production import video_settings

        width, height = video_settings.resolve_dimensions(
            inp.aspect,
            getattr(inp, "resolution", None),
            getattr(inp, "width", None),
            getattr(inp, "height", None),
        )
        return VectorPlan(
            title=title,
            logline=logline,
            aspect=inp.aspect,
            style=inp.style,
            duration_seconds=inp.duration_seconds,
            scene_count=count,
            scenes=scenes,
            width=width,
            height=height,
            language=language,
        )

    first_scene = scene_units[:1]
    rest_scenes = scene_units[1:]
    groups: list[list[Unit]] = [[outline_unit], [title_unit], first_scene]
    if rest_scenes:
        groups.append(rest_scenes)
    for bg in background_units:
        groups.append([bg])
    return ColonyPlan(groups=groups, assemble=assemble)


def build_sectioned_plan(inp: Any, ctx: Any, sampler: Sampler, board: Board) -> ColonyPlan:
    vl = _vl()
    idea = inp.idea
    language = languages.normalise_code(getattr(inp, "language", "en"))
    lang_note = languages.language_prompt(language)
    count = vl.scene_count_for(inp)
    frames = vl.split_frames(inp.duration_seconds, count)
    durations = [round(frame / vl.FPS, 4) for frame in frames]
    motifs = vl._motif_list(inp)
    roles = pacing_roles(count)
    guidance = ctx.answers.get("platform_guidance") if isinstance(ctx.answers, dict) else None
    fixed_title = inp.title or None
    title_seed = derive_title(inp.title or idea, inp.title)
    note = str(getattr(ctx, "note", "") or "").strip()
    raw_fallback = vl._fallback_beats(idea, count, language)

    def fallback_beats() -> list[dict[str, str]]:
        fill = words(idea)
        return [
            {"role": roles[index], "claim": _clamp_claim(beat, fill)}
            for index, beat in enumerate(raw_fallback[:count])
        ]

    planned_beats = fallback_beats()
    outline_sections = [
        (start, min(count, start + OUTLINE_SECTION_BEATS))
        for start in range(0, count, OUTLINE_SECTION_BEATS)
    ]

    def section_beats() -> list[dict[str, str]] | None:
        accepted = board.data_map()
        collected: list[dict[str, str]] = []
        for section_index, (start, end) in enumerate(outline_sections):
            data = accepted.get(f"outline_{section_index:03d}") or {}
            beats = data.get("beats")
            if (
                not isinstance(beats, list)
                or len(beats) != end - start
                or not all(isinstance(beat, dict) and beat.get("claim") for beat in beats)
            ):
                return None
            collected.extend(beats)
        return collected if len(collected) == count else None

    def current_beats() -> list[dict[str, str]]:
        return section_beats() or planned_beats

    outline_units: list[Unit] = []
    for section_index, (start, end) in enumerate(outline_sections):
        unit_id = f"outline_{section_index:03d}"
        size = end - start
        section_roles = roles[start:end]
        outline_system_section = (
            "You are the outline writer of a long animated explainer. Write one section of the "
            f"outline: exactly {size} beats, one claim per beat, in the given role order. Each claim is "
            f"{MIN_BEAT_WORDS} to {MAX_BEAT_WORDS} word-equivalents, uses the idea's words, and states a concrete "
            "thing, action or outcome. Do not invent facts or numbers. Do not use clichés. "
            f"{lang_note} "
            + reply_contract(OutlineOut)
        )

        def make_outline_user(s: int = start, e: int = end, r: list[str] = section_roles) -> str:
            beats_so_far = current_beats()[:s]
            if s == 0:
                opening = (
                    "First beat role is hook: make its claim the most interesting point or question of the idea."
                )
            else:
                opening = (
                    "Earlier beats just before this section:\n"
                    + json.dumps(beats_so_far[-4:], ensure_ascii=False)
                )
            parts = [
                f"Idea:\n{idea}",
                lang_note,
                f"Scene count: {count}. Beats {s + 1} to {e} (zero-based indexes {s} to {e - 1}).",
                f"Role order (one per beat, exact spelling): {json.dumps(r)}",
                opening,
                f"Change request from the reviewer:\n{note}" if note else "",
            ]
            return "\n\n".join(part for part in parts if part).strip()

        def make_outline_check(s: int = start, r: list[str] = section_roles) -> Callable[[OutlineOut], list[Issue]]:
            def check(model: OutlineOut) -> list[Issue]:
                return check_outline(model, r, idea, guidance if s == 0 else None, language)

            return check

        def make_outline_fallback(s: int = start, e: int = end) -> Callable[[], dict[str, Any]]:
            return lambda: {"beats": fallback_beats()[s:e]}

        outline_units.append(
            Unit(
                id=unit_id,
                kind="outline",
                task="colony_outline",
                system=outline_system_section,
                user=make_outline_user,
                output_model=OutlineOut,
                check=make_outline_check(),
                fallback=make_outline_fallback(),
                rubric="outline",
                context=f"Idea: {idea}",
            )
        )

    title_system = (
        "You write a short title (2 to 5 word-equivalents) and a one-line logline (6 to 25 word-equivalents) "
        "for a long animated explainer. Use the idea's own subjects. No clichés, no invented numbers. "
        f"{lang_note} "
        + reply_contract(TitleOut)
    )

    def make_title_user() -> str:
        beats = current_beats()
        picked = [beats[index] for index in vl._sample_indices(len(beats), TITLE_BEAT_SAMPLE)]
        parts = [
            f"Idea:\n{idea}",
            f"Outline beats (sampled across the film):\n{json.dumps(picked, ensure_ascii=False)}",
            f"The title is fixed by the user: return this exact title {fixed_title!r}." if fixed_title else "",
            f"Change request from the reviewer:\n{note}" if note else "",
        ]
        return "\n\n".join(part for part in parts if part).strip()

    def title_check(model: TitleOut) -> list[Issue]:
        return check_title(model, idea, fixed_title, language)

    def title_fallback() -> dict[str, Any]:
        return _fallback_title_logline(idea, fixed_title, language)

    title_unit = Unit(
        id="title_logline",
        kind="title_logline",
        task="colony_title",
        system=title_system,
        user=make_title_user,
        output_model=TitleOut,
        check=title_check,
        fallback=title_fallback,
        rubric="title_logline",
        context=f"Idea: {idea}",
    )

    def current_title() -> str:
        accepted = board.data_map().get("title_logline") or {}
        return str(accepted.get("title") or fixed_title or title_seed)

    batches = [
        (start, min(count, start + SCENE_SECTION_SCENES))
        for start in range(0, count, SCENE_SECTION_SCENES)
    ]
    scene_units: list[Unit] = []
    for batch_index, (start, end) in enumerate(batches):
        unit_id = f"scene_batch_{batch_index:03d}"
        size = end - start
        scene_system = (
            f"You write scenes {start + 1} to {end} of a long animated explainer. Return one JSON object "
            f'with "scenes": a list of exactly {size} scene objects in order. Each scene object has '
            "on_screen_text (1 to 6 word-equivalents, a short phrase) and narration (the listed word-equivalent range, one sentence). "
            "Rules: state only the assigned beat; use the idea's words; no numbers unless they are in the idea; "
            "no clichés; match the style card; do not repeat earlier lines. "
            f"{lang_note} "
            + reply_contract(SceneBatchOut)
        )

        def make_batch_user(s: int = start, e: int = end) -> str:
            beats_now = current_beats()
            title_now = current_title()
            card = render_style_card(style_card(idea, board, title_now))
            items: list[dict[str, Any]] = []
            for index in range(s, e):
                beat_now = beats_now[index] if index < len(beats_now) else {"role": "step", "claim": idea[:60]}
                low_now, high_now = narration_bounds(durations[index])
                items.append(
                    {
                        "index": index,
                        "role": beat_now.get("role", "step"),
                        "beat": beat_now.get("claim", ""),
                        "duration_seconds": durations[index],
                        "narration_words": [low_now, high_now],
                    }
                )
            parts = [
                f"Idea:\n{idea}",
                f"Title: {title_now}",
                lang_note,
                f"Scene count: {count}. Write scenes {s + 1} to {e} (zero-based indexes {s} to {e - 1}), "
                f"exactly {e - s} scenes in order.",
                "Assigned scenes (in order):\n" + json.dumps(items, ensure_ascii=False),
            ]
            if s == 0 and guidance:
                parts.append(
                    "Platform hook for scene 0 (open with this, no slow intro):\n"
                    + str(guidance.get("hook") or "Open with the single most interesting claim or question.")
                )
            if s > 0:
                previous = beats_now[s - 1]["claim"] if s - 1 < len(beats_now) else "(none)"
                parts.append(f"Last accepted line before this section:\n{previous}")
            if card:
                parts.append(card)
            if note:
                parts.append(f"Change request from the reviewer (apply it to these scenes):\n{note}")
            parts.append(
                "Rules: state only each assigned beat; use the idea's own words; no numbers unless they are in the idea; "
                "no clichés; do not repeat an earlier line. Return exactly the requested number of scenes."
            )
            return "\n\n".join(parts)

        def make_batch_check(s: int = start, e: int = end) -> Callable[[Any], list[Issue]]:
            def check(model: SceneBatchOut) -> list[Issue]:
                issues: list[Issue] = []
                expected = e - s
                if len(model.scenes) != expected:
                    issues.append(
                        Issue(
                            code="scene_count",
                            field="scenes",
                            message=f"Expected {expected} scenes, got {len(model.scenes)}.",
                            hint=f"Return exactly {expected} scenes in one list.",
                        )
                    )
                beats_now = current_beats()
                previous: dict[str, str] | None = None
                if s > 0 and s - 1 < len(beats_now):
                    previous = {"narration": beats_now[s - 1]["claim"]}
                for offset, scene in enumerate(model.scenes[:expected]):
                    index = s + offset
                    issues.extend(
                        check_scene(
                            scene,
                            index=index,
                            duration=durations[index],
                            idea=idea,
                            previous=previous,
                            is_hook=index == 0,
                            guidance=guidance,
                            language=language,
                        )
                    )
                    previous = {"on_screen_text": scene.on_screen_text, "narration": scene.narration}
                return issues

            return check

        def make_batch_fallback(s: int = start, e: int = end) -> Callable[[], dict[str, Any]]:
            def fallback() -> dict[str, Any]:
                beats_now = current_beats()
                fill = words(idea)
                scenes_out: list[dict[str, str]] = []
                for index in range(s, e):
                    low_now, high_now = narration_bounds(durations[index])
                    beat_text = beats_now[index]["claim"] if index < len(beats_now) else idea
                    raw = raw_fallback[index] if index < len(raw_fallback) else idea
                    scenes_out.append(
                        _fallback_scene(
                            raw,
                            beat_text,
                            (fixed_title or title_seed) if index == 0 else raw,
                            index == 0,
                            low_now,
                            high_now,
                            language,
                        )
                    )
                return {"scenes": scenes_out}

            return fallback

        scene_units.append(
            Unit(
                id=unit_id,
                kind="scene",
                task="colony_scene_writer",
                system=scene_system,
                user=make_batch_user,
                output_model=SceneBatchOut,
                check=make_batch_check(),
                fallback=make_batch_fallback(),
                rubric="scene",
                index=start,
                context=f"Scenes {start + 1} to {end} of {count}. Idea: {idea}",
            )
        )

    def assemble(accepted: dict[str, dict[str, Any]]) -> Any:
        from pvse.production.vector_line import VectorPlan
        from pvse.production.models import SceneSpec

        collected: list[dict[str, Any]] = []
        complete = True
        for section_index, (start, end) in enumerate(outline_sections):
            data = accepted.get(f"outline_{section_index:03d}") or {}
            section = data.get("beats")
            if isinstance(section, list) and len(section) == end - start:
                collected.extend(section)
            else:
                complete = False
                break
        beats = collected if complete and len(collected) == count else fallback_beats()
        title_data = accepted.get("title_logline") or title_fallback()
        title = str(title_data.get("title") or fixed_title or title_seed)
        logline = str(
            title_data.get("logline")
            or (
                _fit_narration(idea, 6, 25, language, idea)
                if language != "en"
                else _trim_to_words(idea, 6, 25, words(idea))
            )
        )
        scenes: list[SceneSpec] = []
        used_on_screen: set[str] = set()

        def unique_on_screen(index: int, text: str) -> str:
            if languages.is_cjk(language):
                base = languages.clip_text(str(text or title), 6, language) or str(index + 1)
                candidate = base if normalise_text(base) not in used_on_screen else f"{base[:10]}{index + 1}"
                return candidate
            source = str(text or "").split()[:6] or title.split()[:6] or [str(index + 1)]
            for width in range(len(source), 0, -1):
                for start in range(0, len(source) - width + 1):
                    candidate = " ".join(source[start : start + width])
                    if normalise_text(candidate) not in used_on_screen:
                        return candidate
            for width in range(min(len(source), 5), 0, -1):
                candidate = f"{' '.join(source[:width])} {index + 1}"
                if normalise_text(candidate) not in used_on_screen:
                    return candidate
            return str(index + 1)

        for index in range(count):
            batch_index = index // SCENE_SECTION_SCENES
            batch_data = accepted.get(f"scene_batch_{batch_index:03d}")
            items = batch_data.get("scenes") if isinstance(batch_data, dict) else None
            offset = index % SCENE_SECTION_SCENES
            scene_data = items[offset] if isinstance(items, list) and offset < len(items) else None
            if not isinstance(scene_data, dict) or "on_screen_text" not in scene_data or "narration" not in scene_data:
                fb = scene_units[batch_index].fallback()
                fb_items = fb.get("scenes") if isinstance(fb, dict) else None
                fb_scene = fb_items[offset] if isinstance(fb_items, list) and offset < len(fb_items) else None
                scene_data = (
                    fb_scene
                    if isinstance(fb_scene, dict)
                    else {"on_screen_text": title[:60], "narration": idea[:200]}
                )
            motif = motifs[index % len(motifs)]
            beat = beats[index]["claim"] if index < len(beats) and isinstance(beats[index], dict) else ""
            on_screen = unique_on_screen(index, scene_data["on_screen_text"])
            used_on_screen.add(normalise_text(on_screen))
            scenes.append(
                SceneSpec(
                    index=index,
                    title=_headline(beat, 8) or _headline(on_screen, 8) or f"Scene {index + 1}",
                    on_screen_text=on_screen,
                    narration=str(scene_data["narration"]),
                    duration_seconds=durations[index],
                    motif=str(motif),
                    language=language,
                )
            )
        from pvse.production import video_settings

        width, height = video_settings.resolve_dimensions(
            inp.aspect,
            getattr(inp, "resolution", None),
            getattr(inp, "width", None),
            getattr(inp, "height", None),
        )
        return VectorPlan(
            title=title,
            logline=logline,
            aspect=inp.aspect,
            style=inp.style,
            duration_seconds=inp.duration_seconds,
            scene_count=count,
            scenes=scenes,
            width=width,
            height=height,
            language=language,
        )

    groups: list[list[Unit]] = [outline_units, [title_unit], scene_units]
    return ColonyPlan(groups=groups, assemble=assemble)
