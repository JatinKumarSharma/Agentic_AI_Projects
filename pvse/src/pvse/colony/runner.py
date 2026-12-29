"""Run a colony plan under the station contract: groups of units in, one output out."""

from __future__ import annotations

import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from typing import Any, Callable

from pydantic import BaseModel

from pvse.colony.board import Board, Stats
from pvse.colony.critics import critic_prompt, parse_critique
from pvse.colony.rubrics import rubric_for
from pvse.colony.sampler import Budget, ColonyClient, ColonySettings, Sampler, UnitCache, settings_from_env
from pvse.colony.units import Unit
from pvse.line.models import Issue
from pvse.line.station import blocking


@dataclass
class ColonyPlan:
    groups: list[list[Unit]]
    assemble: Callable[[dict[str, dict[str, Any]]], BaseModel]


@dataclass
class ColonyRun:
    output: BaseModel
    source: str
    summary: dict[str, Any]
    issues: list[Issue] = field(default_factory=list)
    fallback_reason: str | None = None


def _dump(out: Any) -> Any:
    if isinstance(out, BaseModel):
        return out
    return out


@dataclass
class ColonySession:
    client: ColonyClient
    settings: ColonySettings
    board: Board
    sampler: Sampler
    budget: Budget


def colony_session(
    ctx: Any,
    *,
    station_dir: Any | None = None,
    force_units: set[str] | list[str] | None = None,
    settings: ColonySettings | None = None,
) -> ColonySession:
    client = ColonyClient(ctx.llm)
    settings = settings or settings_from_env(client)
    station_dir = station_dir or ctx.station_dir
    board = Board(station_dir / "colony" / "board.jsonl")
    data_dir = getattr(ctx, "data_dir", None)
    cache_path = (data_dir / "colony" / "cache.json") if data_dir is not None else (station_dir / "colony" / "cache.json")
    stats = Stats(data_dir / "colony" / "stats.json") if data_dir is not None else None
    if stats is not None:
        stats.begin_run(getattr(ctx, "run_id", None))
    cache = UnitCache(cache_path)
    budget = Budget(settings.budget_tokens)
    sampler = Sampler(
        client,
        board,
        settings,
        cache=cache,
        stats=stats,
        budget=budget,
        force_units=set(force_units or ()) | set(getattr(ctx, "force_units", None) or ()),
    )
    return ColonySession(client=client, settings=settings, board=board, sampler=sampler, budget=budget)


def critique_existing(
    session: ColonySession,
    ctx: Any,
    data: Any,
    kind: str,
    context: str = "",
    *,
    unit_id: str = "plan_review",
) -> dict[str, Any]:
    """Run the critic cast over an already produced single-call answer (no writer or repair)."""
    settings = session.settings
    if settings.critics <= 0:
        return {"passed": True, "skipped": True, "votes": 0, "critique": {"votes": 0, "passed": 0, "score": 0, "verdicts": []}}
    rubric = rubric_for(kind)
    system, user = critic_prompt(rubric, data, context)
    count = max(1, settings.critics)
    samples = session.client.sample(
        "colony_critic",
        system,
        user,
        n=count,
        timeout=settings.timeout,
        temperatures=[0.1] * count,
        seeds=[7 + index for index in range(count)],
    )
    votes: list[dict[str, Any]] = []
    for sample in samples:
        session.budget.spend(sample.tokens or max(1, len(sample.text) // 4 + 1) + 24)
        if sample.error:
            continue
        verdict = parse_critique(sample.text, rubric, data)
        votes.append(
            {
                "passed": verdict.passed,
                "parsed": verdict.parsed,
                "answers": [answer.to_dict() for answer in verdict.answers],
                "errors": verdict.errors,
                "provider": sample.provider,
                "model": sample.model,
            }
        )
    if len(votes) == 2 and votes[0]["passed"] != votes[1]["passed"]:
        extra = session.client.call("colony_critic", system, user, timeout=settings.timeout)
        session.budget.spend(extra.tokens or max(1, len(extra.text) // 4 + 1) + 24)
        if not extra.error:
            verdict = parse_critique(extra.text, rubric, data)
            votes.append(
                {
                    "passed": verdict.passed,
                    "parsed": verdict.parsed,
                    "answers": [answer.to_dict() for answer in verdict.answers],
                    "errors": verdict.errors,
                    "provider": extra.provider,
                    "model": extra.model,
                }
            )
    passed_votes = sum(1 for vote in votes if vote["passed"])
    passed = bool(votes) and passed_votes * 2 > len(votes)
    score = sum(2 if vote["passed"] else -2 for vote in votes)
    critique = {
        "votes": len(votes),
        "passed": passed_votes,
        "score": score,
        "verdicts": [
            {
                "passed": vote["passed"],
                "answers": [
                    {"id": answer.get("id"), "pass": answer.get("pass"), "quote": answer.get("quote")}
                    for answer in vote.get("answers") or []
                ],
            }
            for vote in votes
        ],
    }
    session.board.append(
        {
            "type": "critique",
            "unit": unit_id,
            "kind": kind,
            "passed": passed_votes,
            "votes": len(votes),
            "score": score,
            "critique": votes,
        }
    )
    session.board.append(
        {
            "type": "accepted",
            "unit": unit_id,
            "kind": kind,
            "candidate": data,
            "checks": [],
            "critique": critique,
            "critiques": critique["verdicts"],
            "score": score,
            "accepted": True,
            "source": "model" if passed else "review_flag",
            "provider": votes[0].get("provider", "") if votes else "",
            "model": votes[0].get("model", "") if votes else "",
            "attempt": 1,
            "candidates": 1,
            "repairs": 0,
        }
    )
    result = dict(critique)
    result["passed"] = passed
    return result


def start_session_summary(session: ColonySession) -> dict[str, Any]:
    summary = session.board.summary()
    summary.update(
        {
            "settings": {
                "k": session.settings.k,
                "critics": session.settings.critics,
                "parallel": session.settings.parallel,
                "max_repairs": session.settings.max_repairs,
                "profile": session.settings.profile,
            },
            "tokens_estimated": session.budget.used,
            "budget_reduced": session.sampler.budget_reduced,
            "errors": [],
            "fallback_reason": None,
            "provenance": session.board.provenance(),
        }
    )
    return summary


def run_colony(
    station: Any,
    inp: BaseModel,
    ctx: Any,
    build: Callable[[Sampler, Board], ColonyPlan],
    *,
    force_units: set[str] | None = None,
    settings: ColonySettings | None = None,
) -> ColonyRun:
    force = set(force_units or ()) | set(getattr(ctx, "force_units", None) or ())
    session = colony_session(ctx, force_units=force, settings=settings)
    active = session.settings
    sampler, board, budget = session.sampler, session.board, session.budget
    if force:
        sampler.preset = {unit: event for unit, event in board.accepted().items() if unit not in force}
    plan = build(sampler, board)
    errors: list[str] = []
    started = time.monotonic()
    for group in plan.groups:
        group = [unit for unit in group if unit is not None]
        if not group:
            continue
        if len(group) == 1:
            try:
                sampler.solve(group[0])
            except Exception as exc:
                errors.append(f"{group[0].id}: {exc}")
            continue
        workers = max(1, min(active.parallel, len(group)))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futures = {pool.submit(sampler.solve, unit): unit for unit in group}
            for future, unit in futures.items():
                try:
                    future.result()
                except Exception as exc:
                    errors.append(f"{unit.id}: {exc}")

    accepted = board.data_map()
    out: BaseModel | None = None
    issues: list[Issue] = []
    fallback_reason: str | None = None
    try:
        candidate_out = plan.assemble(accepted)
        if not isinstance(candidate_out, BaseModel):
            candidate_out = station.output_model.model_validate(candidate_out)
        out = station.output_model.model_validate(candidate_out.model_dump())
        issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
    except Exception as exc:
        errors.append(f"{type(exc).__name__}: {exc}")
        out = None

    if out is None or blocking(issues):
        if out is not None and blocking(issues):
            fallback_reason = blocking(issues)[0].message
        elif errors:
            fallback_reason = errors[0]
        else:
            fallback_reason = "colony output failed its gate"
        out = station.fallback(inp, ctx)
        if not isinstance(out, BaseModel):
            out = station.output_model.model_validate(out)
        out = station.output_model.model_validate(out.model_dump())
        try:
            issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
        except Exception:
            issues = []
        source = "fallback"
    else:
        source = "colony"

    summary = board.summary()
    summary.update(
        {
            "settings": {
                "k": active.k,
                "critics": active.critics,
                "parallel": active.parallel,
                "max_repairs": active.max_repairs,
                "profile": active.profile,
            },
            "tokens_estimated": budget.used,
            "budget_reduced": sampler.budget_reduced,
            "seconds": round(time.monotonic() - started, 2),
            "errors": errors,
            "fallback_reason": fallback_reason,
            "provenance": board.provenance(),
        }
    )
    return ColonyRun(output=out, source=source, summary=summary, issues=issues, fallback_reason=fallback_reason)


def plan_with_review(
    station: Any,
    inp: Any,
    ctx: Any,
    *,
    context: str = "",
    caption_unit: Unit | Callable[[Any], Unit] | None = None,
    caption_update: Callable[[dict[str, Any]], dict[str, Any]] | None = None,
) -> Any:
    """Single-call plan station plus a critic review and an optional colony caption/look unit."""
    from dataclasses import replace

    from pvse.line.providers import AssistedResult, run_single_assisted

    if not getattr(station, "colony", False) or ctx.llm is None:
        return run_single_assisted(station, inp, ctx)
    session = colony_session(ctx)
    base = run_single_assisted(station, inp, ctx)
    review = critique_existing(
        session, ctx, base.output.model_dump(mode="json"), "plan_review", context, unit_id="plan_review"
    )
    chosen = base
    if base.source == "model" and review.get("votes") and not review.get("passed"):
        findings: list[str] = []
        for verdict in review.get("verdicts") or []:
            for answer in verdict.get("answers") or []:
                if answer.get("pass") is False:
                    findings.append(f"- {answer.get('id')}: failed")
        note = "Fix these review findings while keeping the brief unchanged:\n" + "\n".join(findings[:8])
        if ctx.note:
            note = f"{ctx.note}\n{note}"
        retry = run_single_assisted(station, inp, replace(ctx, note=note))
        if retry.source == "model":
            second = critique_existing(
                session, ctx, retry.output.model_dump(mode="json"), "plan_review", context, unit_id="plan_review"
            )
            retry_score = int(second.get("passed") or 0)
            base_score = int(review.get("passed") or 0)
            if second.get("passed") or not second.get("votes") or retry_score > base_score:
                chosen = retry
            else:
                session.board.append(
                    {
                        "type": "accepted",
                        "unit": "plan_review",
                        "kind": "plan_review",
                        "candidate": base.output.model_dump(mode="json"),
                        "checks": [],
                        "critique": review,
                        "critiques": review.get("verdicts") or [],
                        "score": 0,
                        "accepted": True,
                        "source": "model",
                        "provider": "",
                        "model": "",
                        "attempt": base.attempts,
                        "candidates": 1,
                        "repairs": 0,
                    }
                )
    out = chosen.output
    unit = caption_unit(out) if callable(caption_unit) else caption_unit
    if unit is not None:
        outcome = session.sampler.solve(unit)
        update = caption_update(outcome.data) if caption_update else outcome.data
        out = out.model_copy(update=update)
    issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
    summary = start_session_summary(session)
    summary["fallback_reason"] = chosen.fallback_reason
    summary["errors"] = [issue.message for issue in blocking(issues)]
    return AssistedResult(
        output=out,
        source="model" if chosen.source == "model" else "fallback",
        attempts=chosen.attempts + (0 if chosen is base else 1),
        issues=chosen.issues or issues,
        fallback_reason=chosen.fallback_reason,
        colony=summary,
    )
