"""Sampling, critic voting, repair and selection for one colony unit."""

from __future__ import annotations

import copy
import hashlib
import json
import os
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from pydantic import ValidationError

from pvse.colony.board import Board, Stats
from pvse.colony.checks import sentence_overlap
from pvse.colony.critics import candidate_text, critic_prompt, parse_critique
from pvse.colony.units import REPAIR_SYSTEM, Unit, reply_contract
from pvse.line.models import Issue
from pvse.line.providers import FallbackFailed, parse_json_object
from pvse.line.station import blocking


def estimate_tokens(text: str) -> int:
    return max(1, len(text or "") // 4 + 1)


@dataclass
class Sample:
    text: str = ""
    provider: str = ""
    model: str = ""
    error: str | None = None
    tokens: int = 0


def _as_sample(item: Any) -> Sample:
    if isinstance(item, Sample):
        return item
    if isinstance(item, dict):
        return Sample(
            text=str(item.get("text") or ""),
            provider=str(item.get("provider") or ""),
            model=str(item.get("model") or ""),
            error=item.get("error"),
            tokens=int(item.get("tokens") or 0),
        )
    return Sample(
        text=str(getattr(item, "text", "") or ""),
        provider=str(getattr(item, "provider", "") or ""),
        model=str(getattr(item, "model", "") or ""),
        error=getattr(item, "error", None),
        tokens=int(getattr(item, "tokens", 0) or 0),
    )


class ColonyClient:
    """Thin adapter over the routed LLM caller: per-task sampling and single calls."""

    def __init__(self, llm: Any):
        self.llm = llm

    def for_task(self, task: str) -> Any:
        if self.llm is None:
            return None
        for_task = getattr(self.llm, "for_task", None)
        if callable(for_task):
            return for_task(task)
        return self.llm

    def describe(self) -> dict[str, Any]:
        describe = getattr(self.llm, "describe", None)
        if not callable(describe) and hasattr(self.llm, "for_task"):
            try:
                bound = self.llm.for_task(getattr(self.llm, "task", "vector_plan"))
                describe = getattr(bound, "describe", None)
            except Exception:
                describe = None
        if callable(describe):
            try:
                info = describe()
                if isinstance(info, dict):
                    return info
            except Exception:
                pass
        return {
            "providers": 1 if self.llm is not None else 0,
            "local_only": False,
            "signature": type(self.llm).__name__ if self.llm is not None else "none",
        }

    def sample(
        self,
        task: str,
        system: str,
        user: str,
        *,
        n: int,
        timeout: float,
        temperatures: list[float] | None = None,
        seeds: list[int] | None = None,
    ) -> list[Sample]:
        if self.llm is None:
            return [Sample(error="no model provider available")]
        bound = self.for_task(task)
        sampler = getattr(bound, "sample", None)
        if callable(sampler):
            try:
                raw = sampler(
                    system,
                    user,
                    n=n,
                    timeout=timeout,
                    temperatures=temperatures,
                    seeds=seeds,
                )
                found = [_as_sample(item) for item in raw]
                if found:
                    return found
                return [Sample(error="model returned no replies")]
            except Exception as exc:
                return [Sample(error=f"{type(exc).__name__}: {exc}")]
        samples: list[Sample] = []
        for _ in range(max(1, n)):
            try:
                text = bound(system, user, timeout=timeout)
                samples.append(Sample(text=str(text or "")))
            except Exception as exc:
                samples.append(Sample(error=f"{type(exc).__name__}: {exc}"))
        return samples

    def call(self, task: str, system: str, user: str, *, timeout: float) -> Sample:
        samples = self.sample(task, system, user, n=1, timeout=timeout, temperatures=[0.1], seeds=[7])
        return samples[0] if samples else Sample(error="no reply")


@dataclass
class ColonySettings:
    enabled: bool = True
    k: int = 3
    critics: int = 2
    parallel: int = 3
    max_repairs: int = 1
    timeout: float = 90.0
    budget_tokens: int = 60000
    profile: str = "default"


def _env_int(name: str) -> int | None:
    raw = os.environ.get(name)
    if raw is None or not str(raw).strip():
        return None
    try:
        return int(str(raw).strip())
    except ValueError:
        return None


def settings_from_env(client: ColonyClient | None = None) -> ColonySettings:
    flag = os.environ.get("PVSE_COLONY", "1").strip().lower()
    enabled = flag not in ("0", "false", "off", "no")
    k = _env_int("PVSE_COLONY_K")
    critics = _env_int("PVSE_COLONY_CRITICS")
    profile = "default"
    if k is None and critics is None and client is not None:
        info = client.describe()
        if info.get("local_only") and int(info.get("providers") or 0) <= 1:
            k, critics, profile = 1, 1, "single_local"
    parallel = _env_int("PVSE_COLONY_PARALLEL")
    repairs = _env_int("PVSE_COLONY_REPAIRS")
    unit_timeout = _env_int("PVSE_COLONY_UNIT_TIMEOUT")
    token_budget = _env_int("PVSE_COLONY_TOKEN_BUDGET")
    return ColonySettings(
        enabled=enabled,
        k=max(1, k if k is not None else 3),
        critics=max(0, critics if critics is not None else 2),
        parallel=max(1, parallel or 3),
        max_repairs=max(0, repairs if repairs is not None else 1),
        timeout=float(unit_timeout or 90),
        budget_tokens=token_budget if token_budget is not None else 60000,
        profile=profile,
    )


class Budget:
    def __init__(self, limit_tokens: int):
        self.limit = max(0, int(limit_tokens))
        self.used = 0
        self._lock = threading.Lock()

    def spend(self, tokens: int) -> None:
        with self._lock:
            self.used += max(0, int(tokens))

    def exhausted(self) -> bool:
        with self._lock:
            return self.limit > 0 and self.used >= self.limit


class UnitCache:
    """Unit-level cache keyed by unit input, prompt version and provider signature."""

    def __init__(self, path: Path | None):
        self.path = Path(path) if path is not None else None
        self._lock = threading.Lock()
        self._data: dict[str, Any] = {}
        if self.path is not None:
            try:
                loaded = json.loads(self.path.read_text(encoding="utf-8"))
                if isinstance(loaded, dict):
                    self._data = loaded
            except (OSError, ValueError):
                pass

    def get(self, key: str) -> dict[str, Any] | None:
        with self._lock:
            entry = self._data.get(key)
            return copy.deepcopy(entry) if isinstance(entry, dict) else None

    def put(self, key: str, entry: dict[str, Any]) -> None:
        if self.path is None:
            return
        with self._lock:
            self._data[key] = copy.deepcopy(entry)
            try:
                self.path.parent.mkdir(parents=True, exist_ok=True)
                tmp = self.path.with_name(self.path.name + ".tmp")
                tmp.write_text(json.dumps(self._data), encoding="utf-8")
                tmp.replace(self.path)
            except OSError:
                pass


@dataclass
class Candidate:
    index: int
    data: dict[str, Any]
    provider: str = ""
    model: str = ""
    source: str = "model"
    repairs: int = 0
    issues: list[Issue] = field(default_factory=list)
    critique: list[dict[str, Any]] = field(default_factory=list)
    score: int = 0


@dataclass
class UnitOutcome:
    unit_id: str
    kind: str
    data: dict[str, Any]
    source: str
    score: int = 0
    provider: str = ""
    model: str = ""
    repairs: int = 0
    candidates: int = 1
    critiques: list[dict[str, Any]] = field(default_factory=list)
    seconds: float = 0.0
    fallback: bool = False

    def summary(self) -> dict[str, Any]:
        return {
            "unit": self.unit_id,
            "kind": self.kind,
            "source": self.source,
            "provider": self.provider,
            "model": self.model,
            "score": self.score,
            "candidates": self.candidates,
            "repairs": self.repairs,
            "critiques": self.critiques,
        }


def _parse_and_check(unit: Unit, text: str) -> tuple[dict[str, Any] | None, list[Issue]]:
    data = parse_json_object(text)
    if data is None:
        return None, [Issue(code="schema", message="Reply was not one JSON object.")]
    try:
        model = unit.output_model.model_validate(data)
    except ValidationError as exc:
        issues: list[Issue] = []
        for error in exc.errors():
            field = ".".join(str(part) for part in error.get("loc", ())) or "candidate"
            issues.append(Issue(code="schema", field=field, message=f"{field}: {error.get('msg')}"))
        return None, issues
    dumped = model.model_dump(mode="json")
    issues = list(unit.check(model))
    return dumped, issues


def _repair_prompt(original: str, candidate: Any, issues: list[Issue]) -> str:
    findings = "\n".join(f"- {issue.field + ': ' if issue.field else ''}{issue.message}" for issue in issues)
    return (
        "Original task:\n"
        f"{original.strip()}\n\n"
        "Candidate JSON:\n"
        f"{json.dumps(candidate, ensure_ascii=False, indent=2)}\n\n"
        "Problems found:\n"
        f"{findings}\n\n"
        "Return the corrected JSON object only."
    )


class Sampler:
    def __init__(
        self,
        client: ColonyClient,
        board: Board,
        settings: ColonySettings,
        *,
        cache: UnitCache | None = None,
        stats: Stats | None = None,
        budget: Budget | None = None,
        force_units: set[str] | None = None,
    ):
        self.client = client
        self.board = board
        self.settings = settings
        self.cache = cache
        self.stats = stats
        self.budget = budget or Budget(settings.budget_tokens)
        self.force_units = set(force_units or ())
        self.preset: dict[str, dict[str, Any]] = {}
        self.budget_reduced = False

    def _cache_key(self, unit: Unit, user: str) -> str:
        signature = str(self.client.describe().get("signature") or "")
        payload = json.dumps(
            [unit.id, unit.kind, unit.prompt_version, signature, unit.system, user],
            sort_keys=True,
            ensure_ascii=False,
        )
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def _accepted_event_texts(self, kind: str) -> list[str]:
        texts: list[str] = []
        for event in self.board.accepted_list(kind):
            candidate = event.get("candidate")
            if isinstance(candidate, dict):
                texts.append(candidate_text(candidate))
        return texts

    def solve(self, unit: Unit) -> UnitOutcome:
        start = time.monotonic()
        user = unit.prompt()
        key = self._cache_key(unit, user)
        force = unit.id in self.force_units
        prior = self.preset.get(unit.id) if not force else None
        if prior is not None:
            data, issues = _parse_and_check(unit, json.dumps(prior.get("candidate") or {}))
            if data is not None and not blocking(issues):
                event = self.board.append(
                    {
                        "type": "accepted",
                        "unit": unit.id,
                        "kind": unit.kind,
                        "candidate": data,
                        "checks": [issue.model_dump() for issue in issues],
                        "critique": prior.get("critique") or {"votes": 0, "passed": 0, "score": 0},
                        "critiques": prior.get("critiques") or [],
                        "score": int(prior.get("score") or 0),
                        "accepted": True,
                        "source": "cached",
                        "provider": prior.get("provider") or "",
                        "model": prior.get("model") or "",
                        "attempt": 1,
                        "candidates": 0,
                        "repairs": 0,
                    }
                )
                return UnitOutcome(
                    unit_id=unit.id,
                    kind=unit.kind,
                    data=data,
                    source="cached",
                    score=event.get("score", 0),
                    provider=str(event.get("provider") or ""),
                    model=str(event.get("model") or ""),
                    candidates=0,
                    critiques=list(event.get("critiques") or []),
                    seconds=time.monotonic() - start,
                )
        if self.cache is not None and not force:
            entry = self.cache.get(key)
            if entry is not None and isinstance(entry.get("data"), dict):
                data, issues = _parse_and_check(unit, json.dumps(entry["data"]))
                if data is not None and not blocking(issues):
                    event = self.board.append(
                        {
                            "type": "accepted",
                            "unit": unit.id,
                            "kind": unit.kind,
                            "candidate": data,
                            "checks": [issue.model_dump() for issue in issues],
                            "critique": entry.get("critique") or {"votes": 0, "passed": 0, "score": 0},
                            "critiques": entry.get("critiques") or [],
                            "score": int(entry.get("score") or 0),
                            "accepted": True,
                            "source": "cached",
                            "provider": entry.get("provider") or "",
                            "model": entry.get("model") or "",
                            "attempt": 1,
                            "candidates": 0,
                            "repairs": 0,
                        }
                    )
                    outcome = UnitOutcome(
                        unit_id=unit.id,
                        kind=unit.kind,
                        data=data,
                        source="cached",
                        score=event.get("score", 0),
                        provider=str(event.get("provider") or ""),
                        model=str(event.get("model") or ""),
                        candidates=0,
                        critiques=list(event.get("critiques") or []),
                        seconds=time.monotonic() - start,
                    )
                    return outcome

        self.board.append(
            {
                "type": "prompt",
                "unit": unit.id,
                "kind": unit.kind,
                "task": unit.task,
                "system": unit.system,
                "prompt": user,
            }
        )
        n = 1 if self.budget.exhausted() else max(1, self.settings.k)
        if self.budget.exhausted():
            self.budget_reduced = True
        temperatures = [0.2, 0.5, 0.8, 0.9][: n] if n <= 4 else [0.2 + 0.2 * i for i in range(n)]
        seeds = [11 + index for index in range(n)]
        samples = self.client.sample(
            unit.task,
            unit.system,
            user,
            n=n,
            timeout=self.settings.timeout,
            temperatures=temperatures,
            seeds=seeds,
        )
        for sample in samples:
            self.budget.spend(sample.tokens or estimate_tokens(sample.text) + 24)

        valid: list[Candidate] = []
        failed: list[dict[str, Any]] = []
        for offset, sample in enumerate(samples[:n]):
            if sample.error:
                self.board.append(
                    {
                        "type": "attempt",
                        "unit": unit.id,
                        "kind": unit.kind,
                        "attempt": offset + 1,
                        "role": unit.task,
                        "provider": sample.provider,
                        "model": sample.model,
                        "error": sample.error,
                        "passed": False,
                    }
                )
                continue
            data, issues = _parse_and_check(unit, sample.text)
            passed = data is not None and not blocking(issues)
            self.board.append(
                {
                    "type": "attempt",
                    "unit": unit.id,
                    "kind": unit.kind,
                    "attempt": offset + 1,
                    "role": unit.task,
                    "provider": sample.provider,
                    "model": sample.model,
                    "reply": sample.text[:4000],
                    "candidate": data,
                    "checks": [issue.model_dump() for issue in issues],
                    "passed": passed,
                }
            )
            if passed and data is not None:
                valid.append(
                    Candidate(
                        index=offset,
                        data=data,
                        provider=sample.provider,
                        model=sample.model,
                        issues=issues,
                    )
                )
            else:
                failed.append(
                    {
                        "index": offset,
                        "provider": sample.provider,
                        "model": sample.model,
                        "raw": sample.text,
                        "candidate": data if data is not None else parse_json_object(sample.text),
                        "issues": issues,
                    }
                )

        repairs = 0
        if not valid and failed and unit.repair and self.settings.max_repairs > 0 and not self.budget.exhausted():
            pending = dict(failed[0])
            for repair_index in range(self.settings.max_repairs):
                if self.budget.exhausted():
                    break
                prompt = _repair_prompt(user, pending["candidate"] or pending["raw"], pending["issues"])
                repair_reply = self.client.call("colony_repair", REPAIR_SYSTEM, prompt, timeout=self.settings.timeout)
                self.budget.spend(estimate_tokens(repair_reply.text) + 24)
                repairs = repair_index + 1
                if repair_reply.error:
                    self.board.append(
                        {
                            "type": "attempt",
                            "unit": unit.id,
                            "kind": unit.kind,
                            "attempt": n + repairs,
                            "role": "colony_repair",
                            "provider": repair_reply.provider,
                            "model": repair_reply.model,
                            "error": repair_reply.error,
                            "repair": True,
                            "passed": False,
                        }
                    )
                    continue
                data, issues = _parse_and_check(unit, repair_reply.text)
                passed = data is not None and not blocking(issues)
                self.board.append(
                    {
                        "type": "attempt",
                        "unit": unit.id,
                        "kind": unit.kind,
                        "attempt": n + repairs,
                        "role": "colony_repair",
                        "provider": repair_reply.provider,
                        "model": repair_reply.model,
                        "reply": repair_reply.text[:4000],
                        "candidate": data,
                        "checks": [issue.model_dump() for issue in issues],
                        "repair": True,
                        "passed": passed,
                    }
                )
                if passed and data is not None:
                    valid.append(
                        Candidate(
                            index=n + repairs - 1,
                            data=data,
                            provider=repair_reply.provider,
                            model=repair_reply.model,
                            source="repaired",
                            repairs=repairs,
                            issues=issues,
                        )
                    )
                    break
                pending = {
                    "candidate": data if data is not None else parse_json_object(repair_reply.text),
                    "raw": repair_reply.text,
                    "issues": issues,
                }

        if not valid:
            data = unit.fallback()
            checked, issues = _parse_and_check(unit, json.dumps(data))
            if checked is None:
                checked = data
            errors = blocking(issues)
            if errors:
                raise FallbackFailed(errors)
            event = self.board.append(
                {
                    "type": "accepted",
                    "unit": unit.id,
                    "kind": unit.kind,
                    "candidate": checked,
                    "checks": [issue.model_dump() for issue in issues],
                    "critique": {"votes": 0, "passed": 0, "score": 0},
                    "critiques": [],
                    "score": 0,
                    "accepted": True,
                    "source": "fallback",
                    "provider": "",
                    "model": "",
                    "attempt": n + repairs,
                    "candidates": 0,
                    "repairs": repairs,
                }
            )
            self._record_stats(unit, event)
            return UnitOutcome(
                unit_id=unit.id,
                kind=unit.kind,
                data=checked,
                source="fallback",
                provider="",
                model="",
                repairs=repairs,
                candidates=0,
                critiques=[],
                seconds=time.monotonic() - start,
                fallback=True,
            )

        rubric = unit.rubric_obj()
        exhausted = self.budget.exhausted()
        critics_wanted = 0 if exhausted else max(0, self.settings.critics)
        if exhausted and self.settings.critics > 0:
            self.budget_reduced = True
        if critics_wanted > 0 and rubric.questions:

            def critique_one(candidate: Candidate) -> None:
                critic_system, critic_user = critic_prompt(rubric, candidate.data, unit.context)
                replies = self.client.sample(
                    "colony_critic",
                    critic_system,
                    critic_user,
                    n=critics_wanted,
                    timeout=self.settings.timeout,
                    temperatures=[0.1] * critics_wanted,
                    seeds=[7 + index for index in range(critics_wanted)],
                )
                votes: list[dict[str, Any]] = []
                for reply in replies:
                    self.budget.spend(reply.tokens or estimate_tokens(reply.text) + 24)
                    if reply.error:
                        continue
                    verdict = parse_critique(reply.text, rubric, candidate.data)
                    votes.append(
                        {
                            "passed": verdict.passed,
                            "parsed": verdict.parsed,
                            "errors": verdict.errors,
                            "answers": [answer.to_dict() for answer in verdict.answers],
                            "provider": reply.provider,
                            "model": reply.model,
                        }
                    )
                if (
                    len(votes) == 2
                    and votes[0]["passed"] != votes[1]["passed"]
                    and len(valid) > 1
                    and not self.budget.exhausted()
                ):
                    extra = self.client.call("colony_critic", critic_system, critic_user, timeout=self.settings.timeout)
                    self.budget.spend(extra.tokens or estimate_tokens(extra.text) + 24)
                    if not extra.error:
                        verdict = parse_critique(extra.text, rubric, candidate.data)
                        votes.append(
                            {
                                "passed": verdict.passed,
                                "parsed": verdict.parsed,
                                "errors": verdict.errors,
                                "answers": [answer.to_dict() for answer in verdict.answers],
                                "provider": extra.provider,
                                "model": extra.model,
                            }
                        )
                candidate.critique = votes
                candidate.score = sum(2 if vote["passed"] else -2 for vote in votes)
                self.board.append(
                    {
                        "type": "critique",
                        "unit": unit.id,
                        "kind": unit.kind,
                        "attempt": candidate.index + 1,
                        "passed": sum(1 for vote in votes if vote["passed"]),
                        "votes": len(votes),
                        "score": candidate.score,
                        "critique": votes,
                    }
                )

            workers = min(max(1, self.settings.parallel), len(valid))
            if workers == 1:
                for candidate in valid:
                    critique_one(candidate)
            else:
                with ThreadPoolExecutor(max_workers=workers) as pool:
                    list(pool.map(critique_one, valid))
        else:
            for candidate in valid:
                candidate.score = 0

        accepted_texts = self._accepted_event_texts(unit.kind)

        def variety(candidate: Candidate) -> float:
            text = candidate_text(candidate.data)
            return max((sentence_overlap(text, other) for other in accepted_texts), default=0.0)

        def ranking(candidate: Candidate) -> tuple[float, float, int]:
            bias = 0.0
            if self.stats is not None and (candidate.provider or candidate.model):
                bias = self.stats.bias(f"{unit.kind}:{candidate.provider}:{candidate.model}")
            return (-(candidate.score + bias), round(variety(candidate), 6), candidate.index)

        winner = sorted(valid, key=ranking)[0]
        passed_votes = sum(1 for vote in winner.critique if vote["passed"])
        critique_summary = {
            "votes": len(winner.critique),
            "passed": passed_votes,
            "score": winner.score,
            "verdicts": [
                {
                    "passed": vote["passed"],
                    "answers": [
                        {"id": answer.get("id"), "pass": answer.get("pass"), "quote": answer.get("quote")}
                        for answer in vote.get("answers") or []
                    ],
                }
                for vote in winner.critique
            ],
        }
        event = self.board.append(
            {
                "type": "accepted",
                "unit": unit.id,
                "kind": unit.kind,
                "attempt": winner.index + 1,
                "role": unit.task,
                "provider": winner.provider,
                "model": winner.model,
                "candidate": winner.data,
                "checks": [issue.model_dump() for issue in winner.issues],
                "critique": critique_summary,
                "critiques": critique_summary["verdicts"],
                "score": winner.score,
                "accepted": True,
                "source": winner.source,
                "candidates": len(valid),
                "repairs": winner.repairs,
            }
        )
        self._record_stats(unit, event)
        if self.cache is not None:
            self.cache.put(
                key,
                {
                    "data": winner.data,
                    "provider": winner.provider,
                    "model": winner.model,
                    "score": winner.score,
                    "critique": critique_summary,
                    "critiques": critique_summary["verdicts"],
                },
            )
        return UnitOutcome(
            unit_id=unit.id,
            kind=unit.kind,
            data=winner.data,
            source=winner.source,
            score=winner.score,
            provider=winner.provider,
            model=winner.model,
            repairs=winner.repairs,
            candidates=len(valid),
            critiques=winner.critique,
            seconds=time.monotonic() - start,
        )

    def _record_stats(self, unit: Unit, event: dict[str, Any]) -> None:
        if self.stats is None:
            return
        provider = str(event.get("provider") or "")
        model = str(event.get("model") or "")
        if not provider and not model:
            return
        critique = event.get("critique") or {}
        passed = bool(critique.get("votes")) and int(critique.get("passed", 0)) > 0
        self.stats.record(f"{unit.kind}:{provider}:{model}", passed)
