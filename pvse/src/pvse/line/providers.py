"""Model contract for assisted stations: schema, at most two repairs, flagged fallback."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Literal, cast

from pydantic import BaseModel, ValidationError

from pvse.line.models import Issue
from pvse.line.station import Station, StationContext, apply_edits, blocking

MAX_REPAIRS = 2


class FallbackFailed(Exception):
    """The deterministic fallback itself failed the station's blocking checks."""

    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in blocking(issues)))


@dataclass
class AssistedResult:
    output: BaseModel
    source: Literal["model", "fallback"]
    attempts: int
    issues: list[Issue] = field(default_factory=list)
    fallback_reason: str | None = None
    colony: dict[str, Any] | None = None


def parse_json_object(text: str) -> dict[str, Any] | None:
    """Extract one JSON object from a model reply, tolerating code fences and stray prose."""
    raw = (text or "").strip()
    if raw.startswith("```"):
        lines = raw.splitlines()
        if len(lines) >= 2:
            raw = "\n".join(lines[1:-1] if lines[-1].strip().startswith("```") else lines[1:]).strip()
    try:
        data = json.loads(raw)
    except ValueError:
        start, end = raw.find("{"), raw.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(raw[start : end + 1])
        except ValueError:
            return None
    return data if isinstance(data, dict) else None


def validate_candidate(output_model: type[BaseModel], data: dict[str, Any]) -> tuple[BaseModel | None, list[Issue]]:
    try:
        return output_model.model_validate(data), []
    except ValidationError as exc:
        issues = []
        for error in exc.errors():
            where = ".".join(str(part) for part in error.get("loc", ())) or "root"
            issues.append(
                Issue(
                    code="schema",
                    severity="error",
                    field=where,
                    message=f"{where}: {error.get('msg', 'invalid value')}",
                    hint="Match the JSON schema exactly: required keys, value types and allowed values.",
                )
            )
        return None, issues


def repair_message(request_text: str, candidate_text: str, issues: list[Issue]) -> str:
    """Ask for a corrected answer, keeping the original request in front of the model."""
    lines = [
        "Your previous answer was rejected.",
        "",
        "Original request:",
        request_text.strip(),
        "",
        "Candidate:",
        candidate_text.strip(),
        "",
        "Blocking issues:",
    ]
    for issue in issues:
        line = f"- [{issue.code}] {issue.message}"
        if issue.hint:
            line += f" Fix: {issue.hint}"
        lines.append(line)
    lines += ["", "Return one corrected JSON object that satisfies every issue above."]
    return "\n".join(lines)


def _fallback(
    station: Station, inp: BaseModel, ctx: StationContext, attempts: int, reason: str
) -> AssistedResult:
    try:
        out = station.fallback(inp, ctx)
        out = apply_edits(out, ctx.edits)
    except Exception as exc:  # the station author's fallback is broken
        raise FallbackFailed(
            [Issue(code="fallback_error", message=f"Fallback failed: {exc}", hint="Fix the station fallback.")]
        ) from exc
    issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
    if blocking(issues):
        raise FallbackFailed(issues)
    return AssistedResult(station.finalize(out, inp, ctx), "fallback", attempts, issues, reason)


def run_assisted(station: Station, inp: BaseModel, ctx: StationContext) -> AssistedResult:
    if ctx.llm is None:
        return _fallback(station, inp, ctx, 0, "no model provider available")
    if getattr(station, "colony", False):
        colony_run = getattr(station, "colony_run", None)
        if callable(colony_run):
            return cast(AssistedResult, colony_run(inp, ctx))
    return run_single_assisted(station, inp, ctx)


def run_single_assisted(station: Station, inp: BaseModel, ctx: StationContext) -> AssistedResult:
    if ctx.llm is None:
        return _fallback(station, inp, ctx, 0, "no model provider available")
    system, user = station.prompt(inp, ctx)
    prompt_text = user
    attempts = 0
    for _ in range(MAX_REPAIRS + 1):
        attempts += 1
        try:
            reply = ctx.llm(system, prompt_text, ctx.timeout)
        except TimeoutError:
            return _fallback(station, inp, ctx, attempts, "model timed out")
        except Exception as exc:
            return _fallback(station, inp, ctx, attempts, f"model call failed ({type(exc).__name__})")
        data = parse_json_object(reply)
        if data is None:
            issues = [
                Issue(
                    code="schema",
                    message="Reply was not a JSON object.",
                    hint="Return one JSON object only, with no prose or code fences.",
                )
            ]
        else:
            try:
                data.update(ctx.edits)
            except AttributeError:
                pass
            out, issues = validate_candidate(station.output_model, data)
            if out is not None:
                issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
                if not blocking(issues):
                    return AssistedResult(station.finalize(out, inp, ctx), "model", attempts, issues, None)
        prompt_text = repair_message(user, reply, blocking(issues))
    return _fallback(station, inp, ctx, attempts, f"model output still failed checks after {MAX_REPAIRS} repairs")
