"""Critic prompts and quote-validated rubric verdicts."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from typing import Any

from pvse.colony.rubrics import Rubric
from pvse.line.providers import parse_json_object

CRITIC_SYSTEM = (
    "You are a strict, literal critic. You answer only yes/no questions about one candidate "
    "answer. A pass needs evidence: a verbatim quote copied word for word from the candidate. "
    "If you cannot find the exact words in the candidate, answer false. Do not be polite. "
    "Reply with one JSON object and nothing else: "
    '{"verdicts": [{"id": "<question id>", "pass": true, "quote": "<verbatim words from candidate>"}]}'
)

_QUOTE_STRIP_RE = re.compile(r"[^a-z0-9 ]+")


def normalise(text: Any) -> str:
    if text is None:
        return ""
    cleaned = _QUOTE_STRIP_RE.sub(" ", str(text).lower().replace("’", "'"))
    return " ".join(cleaned.split())


def candidate_text(data: Any) -> str:
    """All readable leaf values of a candidate, for quote checks."""
    parts: list[str] = []

    def walk(value: Any) -> None:
        if isinstance(value, str):
            if value.strip():
                parts.append(value.strip())
        elif isinstance(value, bool):
            parts.append("true" if value else "false")
        elif isinstance(value, (int, float)):
            parts.append(str(value))
        elif isinstance(value, dict):
            for item in value.values():
                walk(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                walk(item)

    walk(data)
    return "\n".join(parts)


def quote_is_valid(quote: Any, text: str) -> bool:
    if not isinstance(quote, str):
        return False
    norm_quote = normalise(quote)
    if len(norm_quote) < 2:
        return False
    return norm_quote in normalise(text)


@dataclass
class CritiqueAnswer:
    id: str
    passed: bool
    quote: str = ""
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {"id": self.id, "pass": self.passed, "quote": self.quote, "reason": self.reason}


@dataclass
class Critique:
    answers: list[CritiqueAnswer] = field(default_factory=list)
    parsed: bool = False
    passed: bool = False
    errors: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "parsed": self.parsed,
            "answers": [answer.to_dict() for answer in self.answers],
            "errors": self.errors,
        }


def critic_prompt(rubric: Rubric, candidate: Any, context: str = "") -> tuple[str, str]:
    questions = "\n".join(f"- {q.id}: {q.text}" for q in rubric.questions)
    candidate_json = json.dumps(candidate, ensure_ascii=False, indent=2)
    parts = [
        "QUESTIONS:",
        questions,
        "",
        "CANDIDATE:",
        candidate_json,
    ]
    if context.strip():
        parts += ["", "CONTEXT (for understanding only; quotes must come from the CANDIDATE):", context.strip()]
    parts += [
        "",
        "Answer every question id once. pass is true only when the question is clearly true, "
        "and then quote must be exact words copied from the CANDIDATE.",
        'Reply with {"verdicts": [{"id", "pass", "quote"}, ...]}.',
    ]
    return CRITIC_SYSTEM, "\n".join(parts)


def parse_critique(reply: str, rubric: Rubric, candidate: Any) -> Critique:
    text = candidate_text(candidate)
    data = parse_json_object(reply)
    if data is None:
        return Critique(parsed=False, passed=False, errors=["critic reply was not a JSON object"])
    raw = data.get("verdicts")
    if raw is None:
        raw = data.get("answers")
    if isinstance(raw, dict):
        raw = [{"id": key, **(value if isinstance(value, dict) else {"pass": value})} for key, value in raw.items()]
    if not isinstance(raw, list):
        return Critique(parsed=False, passed=False, errors=["critic reply has no verdicts list"])
    by_id: dict[str, dict[str, Any]] = {}
    for item in raw:
        if isinstance(item, dict) and isinstance(item.get("id"), str):
            by_id[item["id"]] = item
    answers: list[CritiqueAnswer] = []
    errors: list[str] = []
    for question in rubric.questions:
        item = by_id.get(question.id)
        if item is None:
            answers.append(CritiqueAnswer(question.id, False, reason="no answer"))
            errors.append(f"{question.id}: no answer")
            continue
        raw_quote = item.get("quote")
        quote: str = raw_quote if isinstance(raw_quote, str) else ""
        wants_pass = item.get("pass") is True
        valid = quote_is_valid(quote, text)
        if wants_pass and not valid:
            answers.append(CritiqueAnswer(question.id, False, quote=quote, reason="quote not found in candidate"))
            errors.append(f"{question.id}: quote not found in candidate")
        else:
            answers.append(CritiqueAnswer(question.id, bool(wants_pass and valid), quote=quote))
    passed = bool(answers) and all(answer.passed for answer in answers)
    return Critique(answers=answers, parsed=True, passed=passed, errors=errors)
