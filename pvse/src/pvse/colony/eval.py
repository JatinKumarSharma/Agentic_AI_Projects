"""Deterministic scripted model and evaluation harness for the colony plan."""

from __future__ import annotations

import ast
import json
import os
import re
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from pvse.colony.checks import sentence_overlap, word_count
from pvse.colony.critics import normalise
from pvse.colony.sampler import ColonySettings, Sample
from pvse.colony.style import BANNED_CLICHES
from pvse.line.station import blocking

_STOPWORDS = {
    "a", "an", "the", "and", "or", "but", "of", "to", "in", "on", "for", "with", "by", "from", "at", "as",
    "is", "are", "was", "were", "be", "been", "it", "its", "that", "this", "these", "those", "into", "over",
    "under", "after", "before", "then", "than", "so", "if", "when", "while", "can", "will", "how", "what",
    "why", "who", "which", "we", "you", "they", "he", "she", "i", "your", "our", "their", "not", "no", "do",
    "does", "did", "has", "have", "had", "about", "through", "between", "up", "down", "out", "off", "all",
}
_NON_WORD = re.compile(r"[^A-Za-z0-9'-]+")
_BANNED = [phrase.lower() for phrase in BANNED_CLICHES]


def _tokens(text: str) -> list[str]:
    return [token for token in _NON_WORD.split(text or "") if token]


def _content(text: str) -> list[str]:
    kept = [token for token in _tokens(text) if len(token) > 2 and token.lower() not in _STOPWORDS and not token[0].isdigit()]
    return kept or _tokens(text)


def _has_cliche(text: str) -> bool:
    lowered = " " + re.sub(r"[^a-z0-9 ]+", " ", (text or "").lower()) + " "
    return any(f" {phrase} " in lowered for phrase in _BANNED)


def _idea_from(user: str) -> str:
    match = re.search(r"^Idea:\n(.+?)(?:\n\n|\Z)", user, re.M | re.S)
    return match.group(1).strip() if match else user.strip()


def _leaf_strings(value: Any) -> list[str]:
    out: list[str] = []

    def walk(item: Any) -> None:
        if isinstance(item, str):
            if item.strip():
                out.append(item.strip())
        elif isinstance(item, (int, float)) and not isinstance(item, bool):
            out.append(str(item))
        elif isinstance(item, dict):
            for child in item.values():
                walk(child)
        elif isinstance(item, (list, tuple)):
            for child in item:
                walk(child)

    walk(value)
    return out


def _scripted_outline(user: str) -> str:
    idea = _idea_from(user)
    match = re.search(r"Role order \(one per beat, exact spelling\): (\[.*?\])", user)
    roles = json.loads(match.group(1)) if match else ["hook"]
    count = max(1, len(roles))
    range_match = re.search(r"Scene count: (\d+)\. Beats \d+ to \d+ \(zero-based indexes (\d+) to (\d+)\)", user)
    total = int(range_match.group(1)) if range_match else count
    offset = int(range_match.group(2)) if range_match else 0
    content = _content(idea)
    if len(content) < 3:
        content = _tokens(idea) or ["idea", "story", "today"]
    n = len(content)
    width = max(3, min(6, round(n / total) + 1))
    claims: list[str] = []
    for index in range(count):
        position = index + offset
        if total == 1 or n <= width:
            start = position % max(1, n - width + 1) if n > width else 0
        else:
            start = round(position * (n - width) / (total - 1))
            start = max(0, min(start, n - width))
        window = content[start : start + width]
        fill = [token for token in content if token not in window]
        while len(window) < 3 and fill:
            window.append(fill.pop(0))
        claim = " ".join(window[:9])
        tries = 0
        while (any(sentence_overlap(claim, other) > 0.75 for other in claims) or _has_cliche(claim)) and tries < n:
            tries += 1
            start = (start + 1) % max(1, n - width + 1)
            rotated = content[start : start + width] + [t for t in content if t not in content[start : start + width]]
            claim = " ".join(rotated[: max(3, min(9, width))])
        claims.append(claim)
    beats = [{"role": roles[index] if index < len(roles) else "step", "claim": claims[index]} for index in range(count)]
    return json.dumps({"beats": beats}, ensure_ascii=False)


def _scripted_title(user: str) -> str:
    from pvse.production.scriptwriter import _headline

    idea = _idea_from(user)
    fixed = None
    match = re.search(r"return this exact title (.+?)\.(?:\n\n|\nChange|\Z)", user, re.S)
    if match:
        try:
            fixed = ast.literal_eval(match.group(1).strip())
        except (ValueError, SyntaxError):
            fixed = None
    if fixed:
        title = str(fixed)
    else:
        content = _content(idea) or _tokens(idea)
        title = _headline(idea, 5)
        if word_count(title) < 2:
            extra = [token for token in content if token.lower() not in title.lower()][: 2 - word_count(title)]
            title = " ".join([title] + extra).strip()
        title = " ".join(_tokens(title)[:5])
        if _has_cliche(title):
            title = " ".join(content[:4])
    content = _content(idea) or _tokens(idea)
    parts = ["An", "animated", "explainer", "shows"] + [token for token in content if not _has_cliche(token)]
    parts = parts[:25]
    filler = ["in", "plain", "terms", "with", "simple", "words", "for", "everyone"]
    while len(parts) < 6:
        parts.append(filler[(len(parts) - 5) % len(filler)])
    logline = " ".join(parts).rstrip(".,;:") + "."
    return json.dumps({"title": title[:120], "logline": logline[:240]}, ensure_ascii=False)


def _scripted_scene_fields(idea: str, beat: str, low: int, high: int, previous: str) -> dict[str, str]:
    beat_tokens = _tokens(beat)
    content = _content(idea) or _tokens(idea)
    narration = beat_tokens[:high]
    if len(narration) < low:
        for token in content:
            if len(narration) >= low:
                break
            narration.append(token)
    while len(narration) < low:
        narration.append("again")
    used = {token.lower() for token in narration}
    tries = 0
    text = " ".join(narration)
    while previous and sentence_overlap(text, previous) > 0.75 and tries < 12:
        tries += 1
        spare = next((token for token in content if token.lower() not in used), None)
        if spare and len(narration) < high:
            narration.append(spare)
            used.add(spare.lower())
        elif spare:
            narration[-1] = spare
            used = {token.lower() for token in narration}
        else:
            narration = narration[1:] + narration[:1] if len(narration) > 1 else narration
        text = " ".join(narration)
    narration_text = text[:1].upper() + text[1:] + "." if text else beat
    on_tokens = _tokens(beat)[:4] or _tokens(text)[:4]
    on_screen = " ".join(on_tokens)
    if _has_cliche(on_screen):
        on_screen = " ".join(content[:3])
    on_screen = on_screen[:1].upper() + on_screen[1:] if on_screen else "Scene"
    return {"on_screen_text": on_screen, "narration": narration_text}


def _scripted_scene(user: str) -> str:
    idea = _idea_from(user)
    if "Assigned scenes (in order):" in user:
        match = re.search(r"Assigned scenes \(in order\):\n(\[.*?\])(?:\n\n|\Z)", user, re.S)
        items = json.loads(match.group(1)) if match else []
        scenes: list[dict[str, str]] = []
        previous = ""
        for item in items:
            beat = str(item.get("beat") or _headline_text(idea))
            bounds = item.get("narration_words") or [3, 12]
            low, high = int(bounds[0]), int(bounds[1])
            fields = _scripted_scene_fields(idea, beat, low, high, previous)
            scenes.append(fields)
            previous = fields["narration"]
        return json.dumps({"scenes": scenes}, ensure_ascii=False)
    match = re.search(r"Assigned beat \([^)]+\): (.+)", user)
    beat = match.group(1).strip() if match else _headline_text(idea)
    match = re.search(r"Narration must be (\d+) to (\d+) words", user)
    low, high = (int(match.group(1)), int(match.group(2))) if match else (3, 12)
    match = re.search(r"Last accepted line before this scene:\n(.+?)(?:\n\n|\Z)", user, re.S)
    previous = match.group(1).strip() if match and match.group(1).strip() != "(none)" else ""
    return json.dumps(_scripted_scene_fields(idea, beat, low, high, previous), ensure_ascii=False)


def _headline_text(text: str) -> str:
    from pvse.production.scriptwriter import _headline

    return _headline(text, 5)


def _scripted_background(user: str) -> str:
    match = re.search(r"Allowed motifs: (\[.*?\])", user)
    motifs = json.loads(match.group(1)) if match else ["plain"]
    match = re.search(r"Previous scene motif \(do not repeat\): (.+?)(?:\n\n|\Z)", user, re.S)
    previous = None
    if match:
        try:
            previous = ast.literal_eval(match.group(1).strip())
        except (ValueError, SyntaxError):
            previous = match.group(1).strip().strip("'\"")
    scene = ""
    match = re.search(r"Scene text: (\{.*?\})(?:\n\n|\Z)", user, re.S)
    if match:
        scene = match.group(1)
    note_match = re.search(r"Change request from the reviewer[^\n]*\n(.+?)(?:\n\n|\Z)", user, re.S)
    note = note_match.group(1) if note_match else ""
    picked = None
    if note:
        for motif in motifs:
            if motif in note:
                picked = motif
                break
    if picked is None:
        index = sum(ord(char) for char in (scene or user)[:400]) % len(motifs)
        picked = motifs[index]
        if previous and picked == previous and len(motifs) > 1:
            picked = motifs[(index + 1) % len(motifs)]
    return json.dumps({"motif": picked}, ensure_ascii=False)


def _scripted_critic(
    user: str,
    *,
    rejects: Callable[[str, str], bool] | None = None,
    invalid_quote: Callable[[str], bool] | None = None,
) -> str:
    block = user.split("QUESTIONS:\n", 1)[1].split("\n\n", 1)[0] if "QUESTIONS:\n" in user else ""
    ids = re.findall(r"^- ([A-Za-z0-9_]+):", block, re.M)
    candidate_part = user.split("CANDIDATE:\n", 1)[1] if "CANDIDATE:\n" in user else "{}"
    try:
        data, _ = json.JSONDecoder().raw_decode(candidate_part.lstrip())
    except ValueError:
        data = {}
    leaves = _leaf_strings(data)
    text = "\n".join(leaves)
    quote = next((leaf for leaf in leaves if len(normalise(leaf)) >= 2), "")
    verdicts = []
    for question_id in ids:
        reject = rejects(question_id, text) if rejects else False
        if invalid_quote and invalid_quote(question_id):
            verdicts.append({"id": question_id, "pass": True, "quote": "words that never appear"})
        elif reject or not quote:
            verdicts.append({"id": question_id, "pass": False, "quote": quote})
        else:
            verdicts.append({"id": question_id, "pass": True, "quote": quote})
    return json.dumps({"verdicts": verdicts}, ensure_ascii=False)


def _scripted_caption(user: str) -> str:
    if "Mode: look" in user:
        match = re.search(r"Brief \(JSON\):\n(\{.*\})\n", user, re.S)
        brief = json.loads(match.group(1)) if match else {}
        name = str(brief.get("name") or "Hero").strip() or "Hero"
        height = float(brief.get("height_m") or 1.8)
        note_match = re.search(r"Change request from the reviewer:\n(.+?)(?:\n\n|\Z)", user, re.S)
        suffix = ""
        if note_match:
            words_in_note = _content(note_match.group(1))[:1]
            suffix = f" The look shows {' '.join(words_in_note).lower()}." if words_in_note else ""
        text = (
            f"{name} is {height:.2f} m tall with {brief.get('skin_color', '#e0ac69')} skin, "
            f"a {brief.get('shirt_color', '#3b6ea5')} shirt, {brief.get('pants_color', '#2d3a4a')} trousers and "
            f"{brief.get('hair_color', '#2b1d14')} hair."
        )
        return json.dumps({"look_description": text + suffix}, ensure_ascii=False)
    match = re.search(r"Stages \(JSON\):\n(\[.*?\])\n", user, re.S)
    rows = json.loads(match.group(1)) if match else []
    captions: list[str] = []
    seen: set[str] = set()
    for row in rows:
        tokens = [token for token in _tokens(str(row.get("label") or "")) if len(token) > 1][:3]
        caption = " ".join(tokens) or "Stage"
        base = caption
        n = 2
        while caption.lower() in seen:
            caption = f"{base} {n}"
            n += 1
        seen.add(caption.lower())
        captions.append(caption)
    return json.dumps({"captions": captions}, ensure_ascii=False)


def _scripted_plan(user: str) -> str:
    """Single-call plan stations (building, character): echo the brief back with a short title."""
    if "Input:\n" not in user:
        return json.dumps({"title": "Untitled plan", "brief": {}})
    data, _ = json.JSONDecoder().raw_decode(user.split("Input:\n", 1)[1].lstrip())
    floors = data.get("floors")
    name = data.get("name")
    if floors is not None:
        title = f"{floors}-storey house"
    elif name:
        title = f"{name} character"
    else:
        title = "Untitled plan"
    return json.dumps({"title": title, "brief": data}, ensure_ascii=False)


class _ScriptedBound:
    def __init__(self, llm: "ScriptedLLM", task: str):
        self.llm = llm
        self.task = task

    def __call__(self, system: str, user: str, timeout: float | None = None) -> str:
        return self.llm.answer(self.task, system, user)

    def for_task(self, task: str | None = None) -> "_ScriptedBound":
        return _ScriptedBound(self.llm, task or self.task)

    def describe(self) -> dict[str, Any]:
        return self.llm.describe()

    def sample(
        self,
        system: str,
        user: str,
        *,
        n: int,
        timeout: float,
        temperatures: list[float] | None = None,
        seeds: list[int] | None = None,
    ) -> list[Sample]:
        text = self.llm.answer(self.task, system, user)
        return [
            Sample(
                text=text,
                provider="scripted",
                model=ScriptedLLM.MODEL,
                tokens=max(1, len(text) // 4 + 1),
            )
            for _ in range(max(1, n))
        ]


class ScriptedLLM:
    """A rule-based stand-in for a small model, used by tests and the eval harness."""

    MODEL = "scripted-small"

    def __init__(
        self,
        *,
        resolvers: dict[str, Callable[[str, str], str]] | None = None,
        critic_rejects: Callable[[str, str], bool] | None = None,
        critic_invalid_quote: Callable[[str], bool] | None = None,
        fail_tasks: set[str] | None = None,
    ):
        self.resolvers = dict(resolvers or {})
        self.critic_rejects = critic_rejects
        self.critic_invalid_quote = critic_invalid_quote
        self.fail_tasks = set(fail_tasks or ())
        self.calls: list[dict[str, str]] = []
        self._lock = threading.Lock()

    def for_task(self, task: str) -> _ScriptedBound:
        return _ScriptedBound(self, task)

    def describe(self) -> dict[str, Any]:
        return {
            "providers": 1,
            "local_only": False,
            "signature": f"scripted:{self.MODEL}",
            "models": [self.MODEL],
        }

    def answer(self, task: str, system: str, user: str) -> str:
        with self._lock:
            self.calls.append({"task": task, "system": system, "user": user})
        if task in self.fail_tasks:
            raise RuntimeError(f"scripted failure for {task}")
        if task in self.resolvers:
            return self.resolvers[task](system, user)
        handlers: dict[str, Callable[[str], str]] = {
            "colony_outline": _scripted_outline,
            "colony_title": _scripted_title,
            "colony_scene_writer": _scripted_scene,
            "colony_background": _scripted_background,
            "colony_caption": _scripted_caption,
            "building_plan": _scripted_plan,
            "character_plan": _scripted_plan,
            "vector_plan": _scripted_plan,
        }
        if task == "colony_critic":
            return _scripted_critic(
                user, rejects=self.critic_rejects, invalid_quote=self.critic_invalid_quote
            )
        handler = handlers.get(task)
        if handler is None:
            raise ValueError(f"scripted model has no handler for task {task!r}")
        return handler(user)


@dataclass
class BriefScore:
    id: str
    line: str
    passed: bool = False
    issues: list[str] = field(default_factory=list)
    units: int = 0
    accepted: int = 0
    fallbacks: int = 0
    repaired: int = 0
    cached: int = 0
    candidates: int = 0
    critic_votes: int = 0
    critic_passed_units: int = 0
    seconds: float = 0.0
    errors: list[str] = field(default_factory=list)


def score_colony(station: Any, out: Any, brief: Any, ctx: Any, summary: dict[str, Any], seconds: float) -> BriefScore:
    from pvse.colony.board import Board

    issues = blocking(station.check(out, brief, ctx))
    board_path = Path(ctx.station_dir) / "colony" / "board.jsonl"
    verdicts = 0
    passed_units = 0
    candidates = 0
    if board_path.exists():
        board = Board(board_path)
        for event in board.accepted_list():
            critique = event.get("critique") or {}
            verdicts += int(critique.get("votes") or 0)
            candidates += int(event.get("candidates") or 0)
            if int(critique.get("passed") or 0) > 0:
                passed_units += 1
        accepted = len(board.accepted())
    else:
        accepted = 0
    unit_items = summary.get("units") or []
    unit_count = len(unit_items) if isinstance(unit_items, list) else int(unit_items)
    return BriefScore(
        id=str(getattr(brief, "id", "") or ""),
        line=str(getattr(ctx, "line_name", "") or ""),
        passed=not issues,
        issues=[f"{issue.code}: {issue.message}" for issue in issues],
        units=max(unit_count, accepted),
        accepted=accepted,
        fallbacks=int(summary.get("fallbacks") or 0),
        repaired=int(summary.get("repaired") or 0),
        cached=int(summary.get("cached") or 0),
        candidates=candidates,
        critic_votes=verdicts,
        critic_passed_units=passed_units,
        seconds=round(seconds, 3),
        errors=[str(err) for err in (summary.get("errors") or [])],
    )


def _fresh_ctx(root: Path, llm: Any, *, answers: dict[str, Any] | None = None, note: str | None = None) -> Any:
    from pvse.line.station import StationContext

    station_dir = root / "stations" / "plan"
    station_dir.mkdir(parents=True, exist_ok=True)
    data_dir = root / "data"
    data_dir.mkdir(parents=True, exist_ok=True)
    return StationContext(
        data_dir=data_dir,
        llm=llm,
        answers=dict(answers or {}),
        note=note,
        run_id="eval",
        station_dir=station_dir,
        run_dir=root,
    )


def evaluate_vector(
    brief: dict[str, Any],
    *,
    llm: Any | None = None,
    settings: ColonySettings | None = None,
    root: Path,
) -> BriefScore:
    from pvse.production.vector_colony import build_colony_plan
    from pvse.production.vector_line import PlanStation, VectorBrief
    from pvse.colony.runner import run_colony
    from pvse.colony.sampler import ColonyClient, settings_from_env

    model = llm if llm is not None else ScriptedLLM()
    brief_obj = VectorBrief(**{key: value for key, value in brief.items() if key != "id"})
    ctx = _fresh_ctx(root, model, answers=brief_obj.answers)
    chosen = settings or settings_from_env(ColonyClient(model))
    station = PlanStation()
    started = time.monotonic()

    def build(sampler: Any, board: Any) -> Any:
        return build_colony_plan(brief_obj, ctx, sampler, board)

    result = run_colony(station, brief_obj, ctx, build, settings=chosen)
    seconds = time.monotonic() - started
    summary = result.summary or {}
    score = score_colony(station, result.output, brief_obj, ctx, summary, seconds)
    score.id = str(brief.get("id") or "brief")
    score.line = "vector"
    return score


def summarize(scores: list[BriefScore]) -> dict[str, Any]:
    total = len(scores)
    passed = sum(1 for score in scores if score.passed)
    units = sum(score.units for score in scores)
    fallbacks = sum(score.fallbacks for score in scores)
    critic_units = sum(score.critic_passed_units for score in scores)
    return {
        "briefs": total,
        "passed": passed,
        "pass_rate": round(passed / total, 4) if total else 0.0,
        "units": units,
        "fallbacks": fallbacks,
        "repaired": sum(score.repaired for score in scores),
        "cached": sum(score.cached for score in scores),
        "critic_votes": sum(score.critic_votes for score in scores),
        "critic_passed_units": critic_units,
        "critic_coverage": round(critic_units / units, 4) if units else 0.0,
        "seconds": round(sum(score.seconds for score in scores), 3),
    }


def render_report(scores: list[BriefScore], *, title: str, note: str = "") -> str:
    summary = summarize(scores)
    lines = [f"# {title}", ""]
    if note:
        lines += [note.strip(), ""]
    lines += [
        f"- Briefs: {summary['briefs']} ({summary['passed']} passed deterministic gates, {summary['pass_rate'] * 100:.0f}%)",
        f"- Units: {summary['units']} (fallbacks {summary['fallbacks']}, repaired {summary['repaired']}, cached {summary['cached']})",
        f"- Critic coverage: {summary['critic_coverage'] * 100:.0f}% of units carry a passing critic vote "
        f"({summary['critic_votes']} votes)",
        f"- Wall time: {summary['seconds']:.2f} s for {summary['briefs']} briefs",
        "",
        "| Brief | Passed | Units | Fallbacks | Repaired | Critic votes | Issues |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for score in scores:
        issues = "; ".join(score.issues) if score.issues else "none"
        lines.append(
            f"| {score.line}/{score.id} | {'yes' if score.passed else 'no'} | {score.units} | "
            f"{score.fallbacks} | {score.repaired} | {score.critic_votes} | {issues} |"
        )
    return "\n".join(lines) + "\n"


def _brief_payload(brief: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in brief.items() if key != "id"}


def evaluate_building(
    brief: dict[str, Any],
    *,
    llm: Any | None = None,
    settings: ColonySettings | None = None,
    root: Path,
) -> BriefScore:
    from pvse.build3d.line import BuildingPlanStation
    from pvse.build3d.models import BuildingBrief

    model = llm if llm is not None else ScriptedLLM()
    brief_obj = BuildingBrief(**_brief_payload(brief))
    ctx = _fresh_ctx(root, model, answers=brief_obj.answers)
    station = BuildingPlanStation()
    started = time.monotonic()
    result = station.colony_run(brief_obj, ctx)
    seconds = time.monotonic() - started
    score = score_colony(station, result.output, brief_obj, ctx, result.colony or {}, seconds)
    score.id = str(brief.get("id") or "brief")
    score.line = "building"
    return score


def evaluate_character(
    brief: dict[str, Any],
    *,
    llm: Any | None = None,
    settings: ColonySettings | None = None,
    root: Path,
) -> BriefScore:
    from pvse.studio3d.line import CharacterBrief, CharacterPlanStation

    model = llm if llm is not None else ScriptedLLM()
    brief_obj = CharacterBrief(**_brief_payload(brief))
    ctx = _fresh_ctx(root, model, answers=brief_obj.answers)
    station = CharacterPlanStation()
    started = time.monotonic()
    result = station.colony_run(brief_obj, ctx)
    seconds = time.monotonic() - started
    score = score_colony(station, result.output, brief_obj, ctx, result.colony or {}, seconds)
    score.id = str(brief.get("id") or "brief")
    score.line = "character"
    return score


def evaluate_brief(
    line: str,
    brief: dict[str, Any],
    *,
    llm: Any | None = None,
    settings: ColonySettings | None = None,
) -> BriefScore:
    import tempfile

    with tempfile.TemporaryDirectory(prefix=f"pvse-colony-eval-{line}-") as folder:
        root = Path(folder)
        try:
            if line == "vector":
                return evaluate_vector(brief, llm=llm, settings=settings, root=root)
            if line == "building":
                return evaluate_building(brief, llm=llm, settings=settings, root=root)
            if line == "character":
                return evaluate_character(brief, llm=llm, settings=settings, root=root)
        except Exception as exc:  # the eval records failures instead of aborting the sweep
            return BriefScore(id=str(brief.get("id") or "brief"), line=line, passed=False, errors=[f"{type(exc).__name__}: {exc}"])
    raise ValueError(f"unknown line {line!r}")


def load_fixture(path: str | Path) -> dict[str, list[dict[str, Any]]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return {line: list(items) for line, items in data.items()}


def resolve_llm(live: bool) -> Any | None:
    if not live:
        return None
    from pvse.line.api import default_llm_factory

    llm = default_llm_factory(True)
    if llm is None:
        raise RuntimeError("PVSE_EVAL_LIVE=1 needs a connected or environment LLM provider")
    return llm


def evaluate_fixture(
    fixture_path: str | Path,
    *,
    lines: tuple[str, ...] | None = None,
    settings: ColonySettings | None = None,
    llm: Any | None = None,
) -> list[BriefScore]:
    fixture = load_fixture(fixture_path)
    chosen = settings or ColonySettings(k=3, critics=2, parallel=3, budget_tokens=400000)
    scores: list[BriefScore] = []
    for line, briefs in fixture.items():
        if lines and line not in lines:
            continue
        for brief in briefs:
            scores.append(evaluate_brief(line, brief, llm=llm, settings=chosen))
    return scores


def main(argv: list[str] | None = None) -> int:
    import argparse

    parser = argparse.ArgumentParser(description="Run the colony evaluation over the golden briefs.")
    parser.add_argument("--fixture", default="tests/fixtures/golden_briefs.json")
    parser.add_argument("--lines", default="")
    parser.add_argument("--out", default="")
    parser.add_argument("--title", default="")
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use the connected or environment LLM provider (same as PVSE_EVAL_LIVE=1).",
    )
    args = parser.parse_args(argv)
    live = args.live or os.environ.get("PVSE_EVAL_LIVE") == "1"
    lines = tuple(part.strip() for part in args.lines.split(",") if part.strip()) or None
    llm = resolve_llm(live)
    scores = evaluate_fixture(args.fixture, lines=lines, llm=llm)
    if live:
        note = (
            "These numbers come from the configured LLM provider through the model router, "
            "so they measure the colony pipeline and the connected models together."
        )
    else:
        note = (
            "These numbers come from the deterministic scripted small model (`pvse.colony.eval.ScriptedLLM`), "
            "not from a hosted or local LLM, so they measure the colony pipeline (sampling, critics, repair, "
            "gates), not model quality."
        )
    title = args.title or ("Colony live evaluation" if live else "Colony scripted evaluation")
    report = render_report(scores, title=title, note=note)
    print(report)
    if args.out:
        Path(args.out).write_text(report, encoding="utf-8")
    return 0 if all(score.passed for score in scores) else 1


if __name__ == "__main__":
    raise SystemExit(main())
