"""Station contract for the assembly-line pipeline (ADR 0008)."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Literal

from pydantic import BaseModel, ValidationError

from pvse.line.models import Issue

LLMCaller = Callable[[str, str, float], str]


class StationConfigError(ValueError):
    """A station definition is missing what its kind needs."""


class PauseRequested(Exception):
    """A station stopped cooperatively at a safe point because the user paused the run.

    The station's partial work stays on disk, so resuming re-runs the station and
    continues from where it stopped instead of starting over.
    """


@dataclass
class StationContext:
    """Everything a station may read besides its typed input."""

    data_dir: Path
    llm: LLMCaller | None = None
    timeout: float = 180.0
    note: str | None = None
    edits: dict[str, Any] = field(default_factory=dict)
    answers: dict[str, Any] = field(default_factory=dict)
    run_id: str | None = None
    station_dir: Path | None = None
    run_dir: Path | None = None
    force_units: list[str] = field(default_factory=list)
    pause_check: Callable[[], bool] | None = None

    def should_pause(self) -> bool:
        return bool(self.pause_check and self.pause_check())

    def preview_path(self, name: str) -> Path:
        if self.station_dir is None:
            raise RuntimeError("Station context has no station directory")
        target = self.station_dir / "previews" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        return target


class Station:
    """One step of a line.

    Deterministic stations override ``run``. Assisted stations override
    ``prompt`` and/or ``fallback``; the base versions build a one-job prompt
    from the output schema and fall back to the output model's defaults.
    ``check`` returns issues; ``severity == "error"`` blocks the gate,
    ``"warn"`` is kept with the artifact.
    """

    id: str = ""
    title: str = ""
    kind: Literal["deterministic", "assisted"] = "deterministic"
    task: str | None = None
    checkpoint: bool = False
    colony: bool = False
    input_model: type[BaseModel] = BaseModel
    output_model: type[BaseModel] = BaseModel

    @property
    def version(self) -> str:
        return "1"

    def run(self, inp: Any, ctx: StationContext) -> Any:
        if self.kind == "assisted":
            from pvse.line.providers import run_assisted

            return run_assisted(self, inp, ctx).output
        raise StationConfigError(
            f"Deterministic station {self.id!r} needs a run() step; add one or use kind='assisted'."
        )

    def check(self, out: Any, inp: Any, ctx: StationContext) -> list[Issue]:
        return []

    def finalize(self, out: Any, inp: Any, ctx: StationContext) -> Any:
        """Post-process an accepted artifact (after checks pass)."""
        return out

    def preview(self, out: Any, inp: Any, ctx: StationContext) -> list[Path]:
        return []

    def prompt(self, inp: Any, ctx: StationContext) -> tuple[str, str]:
        """One-job prompt: the output schema plus the typed input as JSON."""
        schema = json.dumps(self.output_model.model_json_schema(), indent=2)
        system = (
            f"You are the {self.id} station of a production line. "
            "Reply with exactly one JSON object that matches this schema and nothing else:\n"
            f"{schema}"
        )
        parts = [f"Input:\n{inp.model_dump_json(indent=2)}"]
        if ctx.answers:
            parts.append(f"Answers:\n{json.dumps(ctx.answers, indent=2, default=str)}")
        if ctx.note:
            parts.append(f"Change request: {ctx.note}")
        return system, "\n\n".join(parts)

    def fallback(self, inp: Any, ctx: StationContext) -> Any:
        """Default artifact: the output model built from its own defaults."""
        try:
            return self.output_model()
        except ValidationError as exc:
            raise StationConfigError(
                f"Assisted station {self.id!r} needs a fallback() because its output model "
                f"has required fields: {'; '.join(error['msg'] for error in exc.errors())}"
            ) from exc


def apply_edits(out: BaseModel, edits: dict[str, Any]) -> BaseModel:
    """Pin user-edited top-level fields onto an artifact and revalidate."""
    if not edits:
        return out
    data = out.model_dump()
    data.update(edits)
    return type(out).model_validate(data)


def blocking(issues: list[Issue]) -> list[Issue]:
    return [issue for issue in issues if issue.severity == "error"]
