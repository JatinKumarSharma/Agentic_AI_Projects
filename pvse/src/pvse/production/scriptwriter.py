"""Turns an idea into a structured script: detected LLM when available, offline template otherwise."""

from __future__ import annotations

import json
import logging
import re

from pvse import languages
from pvse.production.models import ProductionRequest, SceneSpec, Script
from pvse.production.providers import TextProvider, chat_json

logger = logging.getLogger(__name__)

MOTIFS = ["rings", "bars", "grid", "waves", "orbit"]

_SENTENCE_SPLIT = re.compile(r"(?<=[.!?;])\s+|\n+")
_CLAUSE_SPLIT = re.compile(r"(?<=,)\s+|\s+[—–]\s+|\s+-\s+")
_FILLER = {
    "a", "an", "the", "of", "and", "or", "to", "in", "on", "for", "with",
    "is", "are", "that", "as", "by", "at", "from", "but", "so", "it",
}


def derive_title(idea: str, requested: str | None = None) -> str:
    if requested and requested.strip():
        return requested.strip()[:120]
    first = re.split(r"[.!?\n]", idea.strip(), maxsplit=1)[0].strip(" ,:;-")
    words = first.split()
    title = " ".join(words[:7]).strip(" ,:;-")
    if len(words) > 7:
        title += "…"
    if not title:
        return "Untitled"
    return title[:1].upper() + title[1:]


def _words_split(text: str, max_chars: int) -> list[str]:
    chunks: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars or not current:
            current = candidate
        else:
            chunks.append(current)
            current = word
    if current:
        chunks.append(current)
    return chunks


def _split_long(chunk: str, max_chars: int = 140) -> list[str]:
    if len(chunk) <= max_chars:
        return [chunk]
    parts = [p.strip() for p in _CLAUSE_SPLIT.split(chunk) if p.strip()]
    pieces: list[str] = []
    for part in parts:
        if len(part) > max_chars:
            pieces.extend(_words_split(part, max_chars))
        else:
            pieces.append(part)
    merged: list[str] = []
    for piece in pieces:
        if merged and len(merged[-1]) + 1 + len(piece) <= max_chars:
            merged[-1] = f"{merged[-1]} {piece}"
        else:
            merged.append(piece)
    return merged


_LEADING = {"and", "but", "or", "so", "because", "that", "which", "while", "then"}


def _tidy(text: str) -> str:
    cleaned = text.strip().strip(" ,;:-—–").strip()
    words = cleaned.split()
    if len(words) > 1 and words[0].lower().strip(".,") in _LEADING:
        cleaned = " ".join(words[1:])
    if cleaned:
        cleaned = cleaned[:1].upper() + cleaned[1:]
    return cleaned


def split_beats(text: str, count: int) -> list[str]:
    """Split an idea into narrative beats using the author's own words."""
    raw = [c.strip() for c in _SENTENCE_SPLIT.split(text.strip()) if c.strip()]
    beats: list[str] = []
    for chunk in raw:
        beats.extend(_split_long(chunk))
    if not beats:
        beats = [text.strip()[:160] or "Untitled"]

    while len(beats) < count:
        candidates = [i for i, beat in enumerate(beats) if len(beat.split()) >= 6]
        if not candidates:
            break
        longest = max(candidates, key=lambda i: len(beats[i]))
        words = beats[longest].split()
        mid = len(words) // 2
        beats[longest : longest + 1] = [" ".join(words[:mid]), " ".join(words[mid:])]

    while len(beats) > count:
        idx = min(range(len(beats) - 1), key=lambda i: len(beats[i]) + len(beats[i + 1]))
        beats[idx : idx + 2] = [f"{beats[idx]} {beats[idx + 1]}"]

    return [_tidy(beat) for beat in beats[:count]]


def _headline(text: str, max_words: int = 6) -> str:
    clause = re.split(r"[,;:—–]", text.strip(), maxsplit=1)[0]
    words = clause.split()
    if len(words) > max_words:
        trimmed = words[:max_words]
        while len(trimmed) > 1 and trimmed[-1].lower().strip(".,!?;:") in _FILLER:
            trimmed.pop()
        words = trimmed
    headline = " ".join(words).strip(" .,!?;:")
    if not headline:
        return text.strip()[:60]
    return headline[:1].upper() + headline[1:]


def template_script(request: ProductionRequest) -> Script:
    """Offline scriptwriter: structures the idea into scenes without inventing facts."""
    title = derive_title(request.idea, request.title)
    scene_count = max(3, min(8, round(request.duration_seconds / 4)))
    beats = split_beats(request.idea, scene_count)
    language = languages.normalise_code(request.language)
    scenes: list[SceneSpec] = []
    for i, beat in enumerate(beats):
        scenes.append(
            SceneSpec(
                index=i,
                title=_headline(beat, 8),
                on_screen_text=title if i == 0 else _headline(beat),
                narration=beat,
                duration_seconds=round(request.duration_seconds / len(beats), 2),
                motif=MOTIFS[i % len(MOTIFS)],
                language=language,
            )
        )
    _normalize_durations(scenes, float(request.duration_seconds))
    return Script(title=title, logline=request.idea.strip()[:240], scenes=scenes)


def _normalize_durations(scenes: list[SceneSpec], total: float) -> None:
    if not scenes:
        return
    weight = sum(max(0.1, s.duration_seconds) for s in scenes)
    for scene in scenes[:-1]:
        scene.duration_seconds = round(total * max(0.1, scene.duration_seconds) / weight, 2)
    if len(scenes) == 1:
        scenes[0].duration_seconds = round(total, 2)
    else:
        remainder = total - sum(s.duration_seconds for s in scenes[:-1])
        scenes[-1].duration_seconds = round(max(1.0, remainder), 2)


def _llm_script(request: ProductionRequest, provider: TextProvider) -> Script:
    count = max(3, min(8, round(request.duration_seconds / 4)))
    system = (
        "You are a film director and scriptwriter for short vector-animation films. "
        "You write tight, visual scenes grounded in the given idea. Never invent statistics, "
        "quotes or facts that the idea does not support. Return only a JSON object."
    )
    user = (
        f"Idea: {request.idea}\n"
        f"Title hint: {request.title or 'derive one'}\n"
        f"Style: {request.style}. Target duration: {request.duration_seconds} seconds. Aspect ratio: {request.aspect}.\n"
        f"{languages.language_prompt(request.language)}\n"
        f"Write exactly {count} scenes with durations summing to {request.duration_seconds} seconds.\n"
        'Return JSON: {"title": string, "logline": string, "scenes": [{"title": string, '
        '"on_screen_text": string, "narration": string, "duration_seconds": number}]}. '
        "on_screen_text: at most 6 words, the big kinetic headline for the scene. "
        "narration: one or two short sentences (8-20 words), spoken style. "
        "title: a 2-4 word section label."
    )
    raw = chat_json(provider, system, user).strip()
    if raw.startswith("```"):
        raw = re.sub(r"^```(?:json)?\s*|\s*```$", "", raw, flags=re.S)
    data = json.loads(raw)

    raw_scenes = data.get("scenes")
    if not isinstance(raw_scenes, list) or not raw_scenes:
        raise ValueError("Model returned no scenes")

    scenes: list[SceneSpec] = []
    for item in raw_scenes[:count]:
        if not isinstance(item, dict):
            continue
        narration = str(item.get("narration") or item.get("on_screen_text") or "").strip()
        on_screen = str(item.get("on_screen_text") or item.get("title") or "").strip()
        if not narration or not on_screen:
            continue
        try:
            duration = float(item.get("duration_seconds") or 0)
        except (TypeError, ValueError):
            duration = 0.0
        if duration <= 0:
            duration = request.duration_seconds / count
        scenes.append(
            SceneSpec(
                index=len(scenes),
                title=str(item.get("title") or _headline(narration, 8)).strip()[:80],
                on_screen_text=on_screen[:80],
                narration=narration[:400],
                duration_seconds=duration,
                motif=MOTIFS[len(scenes) % len(MOTIFS)],
                language=languages.normalise_code(request.language),
            )
        )
    if not scenes:
        raise ValueError("Model returned no usable scenes")

    _normalize_durations(scenes, float(request.duration_seconds))
    title = str(data.get("title") or derive_title(request.idea, request.title)).strip()[:120]
    logline = str(data.get("logline") or request.idea).strip()[:240]
    return Script(title=title or derive_title(request.idea, request.title), logline=logline, scenes=scenes)


def generate_script(
    request: ProductionRequest, provider: TextProvider | None
) -> tuple[Script, str]:
    """Return (script, provider label). Falls back to the offline template on failure."""
    if provider is not None:
        try:
            return _llm_script(request, provider), provider.id
        except Exception as exc:
            logger.warning("Script provider %s failed, using template: %s", provider.id, exc)
            return template_script(request), "template (model failed)"
    return template_script(request), "template"
