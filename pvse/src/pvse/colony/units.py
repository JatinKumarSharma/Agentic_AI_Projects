"""Unit definitions: one tiny, checkable job per model call."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel

from pvse.colony.rubrics import Rubric, rubric_for
from pvse.line.models import Issue

REPAIR_SYSTEM = (
    "You are a precise repair editor. You receive a candidate JSON answer and the exact problems "
    "found in it. Return a corrected JSON object with the same fields and nothing else. "
    "Change only what the problems require; keep the good parts word for word."
)


@dataclass
class Unit:
    """One small model job with its schema, deterministic check, fallback and rubric."""

    id: str
    kind: str
    task: str
    system: str
    user: str | Callable[[], str]
    output_model: type[BaseModel]
    check: Callable[[Any], list[Issue]]
    fallback: Callable[[], dict[str, Any]]
    rubric: str
    index: int | None = None
    has_previous: bool = False
    prompt_version: str = "1"
    repair: bool = True
    context: str = field(default="")

    def prompt(self) -> str:
        return self.user() if callable(self.user) else self.user

    def rubric_obj(self) -> Rubric:
        return rubric_for(self.rubric, index=self.index, has_previous=self.has_previous)


def schema_text(model: type[BaseModel]) -> str:
    import json

    schema = model.model_json_schema()
    schema.pop("title", None)
    return json.dumps(schema, ensure_ascii=False)


def reply_contract(model: type[BaseModel]) -> str:
    return (
        "Reply with exactly one JSON object and nothing else (no markdown, no commentary), "
        "matching this JSON schema:\n" + schema_text(model)
    )
