"""Line engine: runs stations in order, caches passed artifacts, pauses at checkpoints."""

from __future__ import annotations

import hashlib
import json
import secrets
import threading
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable

from pydantic import BaseModel, ValidationError

from pvse.line import gates
from pvse.line.models import Issue, Revision, RunRecord, StationRecord, utc_now
from pvse.line.providers import FallbackFailed, run_assisted
from pvse.line.station import LLMCaller, PauseRequested, Station, StationContext, apply_edits
from pvse.line.store import LineStore
from pvse.production import platforms
from pvse.production.providers import default_llm_timeout


class LineError(Exception):
    """Base error for the line runtime."""


class NotFound(LineError):
    pass


class Conflict(LineError):
    pass


class InputError(LineError):
    def __init__(self, issues: list[Issue]):
        self.issues = issues
        super().__init__("; ".join(issue.message for issue in issues))


@dataclass
class Line:
    id: str
    title: str
    brief_model: type[BaseModel]
    stations: list[Station]
    questions: list[dict[str, Any]] = field(default_factory=list)


def duration_bounds(brief_model: type[BaseModel]) -> tuple[float, float]:
    low, high = 1.0, 180.0
    field = brief_model.model_fields.get("duration_seconds")
    if field is not None:
        for meta in field.metadata:
            if getattr(meta, "ge", None) is not None:
                low = float(meta.ge)
            if getattr(meta, "le", None) is not None:
                high = float(meta.le)
    return low, high


def validate_line(line: Line) -> None:
    if not line.stations:
        raise InputError([Issue(code="empty_line", message=f"Line {line.id!r} has no stations")])
    seen: set[str] = set()
    for station in line.stations:
        if not station.id or station.id in seen:
            raise InputError(
                [Issue(code="invalid_station", message=f"Station ids in {line.id!r} must be non-empty and unique (got {station.id!r})")]
            )
        seen.add(station.id)
        if station.kind not in ("deterministic", "assisted"):
            raise InputError(
                [Issue(code="invalid_station", message=f"Station {station.id!r} has unknown kind {station.kind!r}")]
            )
        if station.kind == "deterministic" and type(station).run is Station.run:
            raise InputError(
                [Issue(code="invalid_station", message=f"Station {station.id!r} is deterministic but has no run() step")]
            )


def _input_hash(inp: BaseModel) -> str:
    payload = json.dumps(inp.model_dump(mode="json"), sort_keys=True, default=str)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]


def _cache_key(station: Station, inp: BaseModel, run: RunRecord, rec: StationRecord) -> str:
    payload = {
        "station": station.id,
        "version": str(station.version),
        "input": _input_hash(inp),
        "answers": run.answers,
        "note": rec.note,
        "edits": rec.edits,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, default=str).encode("utf-8")).hexdigest()[:24]


class LineEngine:
    def __init__(
        self,
        root: Path,
        lines: dict[str, Line] | None = None,
        llm_factory: Callable[[bool], LLMCaller | None] | None = None,
        timeout: float | None = None,
    ):
        self.store = LineStore(Path(root))
        self.lines: dict[str, Line] = {}
        self.llm_factory = llm_factory
        self.timeout = timeout if timeout is not None else default_llm_timeout()
        self._lock = threading.RLock()
        self._signal_lock = threading.Lock()
        self._pause_events: dict[str, threading.Event] = {}
        for line in (lines or {}).values():
            self.register(line)

    def register(self, line: Line) -> None:
        validate_line(line)
        self.lines[line.id] = line

    # -- run lifecycle ---------------------------------------------------

    def create_run(
        self,
        line_id: str,
        brief: dict[str, Any],
        *,
        title: str | None = None,
        authenticated: bool = False,
        auto_advance: bool = True,
    ) -> RunRecord:
        line = self.lines.get(line_id)
        if line is None:
            raise NotFound(f"Unknown line: {line_id}")
        try:
            validated = line.brief_model.model_validate(brief)
        except ValidationError as exc:
            raise InputError(
                [
                    Issue(
                        code="invalid_input",
                        field=".".join(str(p) for p in error.get("loc", ())) or "brief",
                        message=f"{'.'.join(str(p) for p in error.get('loc', ())) or 'brief'}: {error.get('msg')}",
                    )
                    for error in exc.errors()
                ]
            ) from exc
        now = utc_now()
        brief_data = validated.model_dump(mode="json")
        if "platform" in line.brief_model.model_fields:
            low, high = duration_bounds(line.brief_model)
            try:
                brief_data, _ = platforms.apply_choice(brief_data, min_duration=low, max_duration=high)
            except ValueError as exc:
                raise InputError([Issue(code="invalid_input", field="platform", message=str(exc))]) from exc
        run = RunRecord(
            id=uuid.uuid4().hex[:12],
            line=line.id,
            title=title or line.title,
            status="queued",
            brief=brief_data,
            answers=dict(brief_data.get("answers") or {}),
            authenticated=authenticated,
            stations=[
                StationRecord(
                    id=station.id,
                    index=index,
                    title=station.title,
                    version=str(station.version),
                    kind=station.kind,
                    task=(station.task or station.id) if station.kind == "assisted" else None,
                    checkpoint=station.checkpoint,
                    updated_at=now,
                )
                for index, station in enumerate(line.stations)
            ],
            created_at=now,
            updated_at=now,
        )
        self.store.save_run(run)
        if not auto_advance:
            return run
        return self.advance(run.id)

    def mark_failed(self, run_id: str, message: str) -> RunRecord | None:
        """Record an engine error that escaped advance() so the run does not stay 'running'."""
        with self._lock:
            try:
                run = self.get_run(run_id)
            except NotFound:
                return None
            if run.status in ("done", "failed"):
                return run
            now = utc_now()
            for rec in run.stations:
                if rec.state == "running":
                    rec.state = "failed"
                    rec.error = message
                    rec.updated_at = now
            run.status = "failed"
            run.error = message
            self._touch(run)
            return run

    def get_run(self, run_id: str) -> RunRecord:
        run = self.store.load_run(run_id)
        if run is None:
            raise NotFound(f"Unknown run: {run_id}")
        return run

    def list_runs(self) -> list[RunRecord]:
        return self.store.list_runs()

    def delete_run(self, run_id: str) -> bool:
        with self._lock:
            run = self.get_run(run_id)
            if run.status == "running" or any(rec.state == "running" for rec in run.stations):
                raise Conflict("This run is still working. Wait for it to finish before deleting it.")
            return self.store.delete_run(run_id)

    def get_artifact(self, run_id: str, station_id: str) -> dict[str, Any] | None:
        run = self.get_run(run_id)
        rec = self._record(run, station_id)
        return self.store.read_artifact(run_id, rec)

    def recover_interrupted(self) -> int:
        changed = 0
        with self._lock:
            for run in self.store.list_runs():
                dirty = False
                for rec in run.stations:
                    if rec.state == "running":
                        rec.state = "pending"
                        rec.error = "Engine restarted before this station finished"
                        rec.updated_at = utc_now()
                        dirty = True
                if run.status in ("queued", "running"):
                    if self.pause_requested(run.id):
                        run.status = "paused"
                        self._clear_pause_signal(run.id)
                    else:
                        run.status = "queued"
                    run.current = None
                    dirty = True
                if dirty:
                    run.updated_at = utc_now()
                    self.store.save_run(run)
                    changed += 1
        return changed

    # -- pause / resume --------------------------------------------------

    def _pause_marker(self, run_id: str) -> Path:
        return self.store.run_dir(run_id) / "pause.request"

    def pause_requested(self, run_id: str) -> bool:
        if run_id in self._pause_events and self._pause_events[run_id].is_set():
            return True
        try:
            return self._pause_marker(run_id).exists()
        except ValueError:
            return False

    def _clear_pause_signal(self, run_id: str) -> None:
        with self._signal_lock:
            event = self._pause_events.pop(run_id, None)
            if event is not None:
                event.clear()
        try:
            self._pause_marker(run_id).unlink(missing_ok=True)
        except ValueError:
            pass

    def pause(self, run_id: str) -> RunRecord:
        # Does not take the engine lock: a render station holds it while it works,
        # and the signal must reach the running render between segments.
        run = self.get_run(run_id)
        if run.status not in ("queued", "running"):
            raise Conflict(f"Run cannot be paused in status {run.status}")
        if self.pause_requested(run_id):
            return run
        try:
            marker = self._pause_marker(run_id)
            marker.parent.mkdir(parents=True, exist_ok=True)
            marker.write_text(utc_now(), encoding="utf-8")
        except ValueError as exc:
            raise Conflict(str(exc)) from exc
        with self._signal_lock:
            self._pause_events[run_id] = threading.Event()
            self._pause_events[run_id].set()
        return run

    def resume(self, run_id: str) -> RunRecord:
        run = self.get_run(run_id)
        if run.status == "paused":
            self._clear_pause_signal(run_id)
            with self._lock:
                run = self.get_run(run_id)
                if run.status == "paused":
                    run.status = "queued"
                    run.current = None
                    run.error = None
                    self._touch(run)
                elif run.status not in ("queued", "running"):
                    raise Conflict(f"Run cannot be resumed in status {run.status}")
                return run
        if run.status in ("queued", "running"):
            if not self.pause_requested(run_id):
                raise Conflict("Run is not paused")
            self._clear_pause_signal(run_id)
            return self.get_run(run_id)
        raise Conflict(f"Run cannot be resumed in status {run.status}")

    # -- execution -------------------------------------------------------

    def advance(self, run_id: str) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            if run.status in ("failed", "paused"):
                return run
            line = self.lines.get(run.line)
            if line is None:
                raise NotFound(f"Line not registered: {run.line}")
            self._recover_running(run, line)
            if len(run.stations) != len(line.stations):
                raise Conflict("Registered line no longer matches this run's stations")
            llm = self.llm_factory(run.authenticated) if self.llm_factory else None

            for index, station in enumerate(line.stations):
                rec = run.stations[index]
                if self.pause_requested(run_id):
                    run.status = "paused"
                    run.current = rec.id
                    self._clear_pause_signal(run_id)
                    self._touch(run)
                    return run
                inp = self._input_for(run, line, index)
                if inp is None:
                    return self._fail_run(run, rec, "Previous station produced no artifact")
                key = _cache_key(station, inp, run, rec)
                saved = self.store.read_artifact(run.id, rec)
                if rec.state in ("passed", "needs_review") and rec.cache_key == key and saved is not None:
                    if rec.state == "needs_review":
                        run.status = "awaiting_user"
                        run.current = rec.id
                        self._touch(run)
                        return run
                    continue
                prior = (
                    saved
                    if saved is not None
                    else (self.store.latest_archived_artifact(run.id, rec) if rec.note else None)
                )
                if saved is not None or rec.state in ("passed", "needs_review", "failed"):
                    self._reset_from(run, line, index, archive_revision=self._next_archive(run))
                run.status = "running"
                run.current = rec.id
                self._touch(run)
                return_early = self._run_station(run, line, index, station, rec, inp, llm, prior=prior)
                if return_early is not None:
                    return return_early

            run.status = "done"
            run.current = None
            run.error = None
            self._touch(run)
            return run

    def _run_station(
        self,
        run: RunRecord,
        line: Line,
        index: int,
        station: Station,
        rec: StationRecord,
        inp: BaseModel,
        llm: LLMCaller | None,
        prior: dict[str, Any] | None = None,
    ) -> RunRecord | None:
        station_dir = self.store.station_dir(run.id, rec)
        station_dir.mkdir(parents=True, exist_ok=True)
        rec.state = "running"
        rec.error = None
        rec.model = None
        rec.issues = []
        rec.colony = None
        rec.updated_at = utc_now()
        self.store.write_input(run.id, rec, inp.model_dump(mode="json"))
        self._touch(run)

        station_llm = llm
        if station_llm is not None:
            for_task = getattr(station_llm, "for_task", None)
            if callable(for_task):
                station_llm = for_task(station.task or station.id)

        ctx = StationContext(
            data_dir=self.store.root,
            llm=station_llm,
            timeout=self.timeout,
            note=rec.note,
            edits=dict(rec.edits),
            answers=dict(run.answers),
            run_id=run.id,
            station_dir=station_dir,
            run_dir=self.store.run_dir(run.id),
            force_units=[
                str(unit)
                for unit in (rec.edits.get("regenerate_units") or [])
                if isinstance(unit, str)
            ]
            if isinstance(rec.edits, dict)
            else [],
            pause_check=lambda: self.pause_requested(run.id),
        )
        attempts = 0
        source = "deterministic"
        fallback_reason: str | None = None
        try:
            if station.kind == "assisted":
                result = run_assisted(station, inp, ctx)
                out: BaseModel = result.output
                source = result.source
                attempts = result.attempts
                fallback_reason = result.fallback_reason
                issues = result.issues
                rec.colony = result.colony
                rec.model = getattr(station_llm, "last_used", None) or rec.model
            else:
                out = apply_edits(station.run(inp, ctx), ctx.edits)
                attempts = 1
                out = station.output_model.model_validate(out.model_dump())
                issues = [Issue.model_validate(issue) for issue in station.check(out, inp, ctx)]
            if rec.note and prior is not None and out.model_dump(mode="json") == prior:
                issues.append(
                    Issue(
                        code="change_note_not_applied",
                        severity="warn",
                        message="The change note did not change this step's output; connect a model under Models & Keys or change the brief fields directly.",
                    )
                )
        except PauseRequested:
            rec.state = "pending"
            rec.error = None
            rec.updated_at = utc_now()
            run.status = "paused"
            run.current = rec.id
            self._clear_pause_signal(run.id)
            self._touch(run)
            return run
        except FallbackFailed as exc:
            issues = exc.issues
            self.store.write_artifact(run.id, rec, {}, [i.model_dump() for i in issues])
            rec.issues = issues
            rec.attempts = 0
            rec.source = "fallback"
            rec.fallback_reason = "fallback failed checks"
            message = issues[0].message if issues else "Fallback failed"
            return self._fail_run(run, rec, message)
        except Exception as exc:
            rec.state = "failed"
            rec.error = f"{type(exc).__name__}: {exc}"
            rec.updated_at = utc_now()
            return self._fail_run(run, rec, rec.error)

        gate = gates.evaluate(issues)
        artifact_rel = self.store.write_artifact(
            run.id, rec, out.model_dump(mode="json"), [issue.model_dump() for issue in issues]
        )
        rec.source = source  # type: ignore[assignment]
        rec.attempts = attempts
        rec.fallback_reason = fallback_reason
        rec.issues = issues
        rec.input_hash = _input_hash(inp)
        rec.cache_key = _cache_key(station, inp, run, rec)
        rec.artifact_rel = artifact_rel
        rec.version = str(station.version)
        rec.updated_at = utc_now()

        if not gate.passed:
            rec.state = "failed"
            rec.error = gate.errors[0].message
            run.error = rec.error
            return self._fail_run(run, rec, rec.error)

        previews: list[str] = []
        for path in station.preview(out, inp, ctx) or []:
            resolved = Path(path)
            try:
                previews.append(str(resolved.resolve().relative_to(self.store.run_dir(run.id).resolve())))
            except ValueError:
                continue
        rec.previews = previews

        if station.checkpoint:
            rec.state = "needs_review"
            rec.decision_token = secrets.token_hex(8)
            run.status = "awaiting_user"
            run.current = rec.id
            self._touch(run)
            return run

        rec.state = "passed"
        self._touch(run)
        return None

    def _fail_run(self, run: RunRecord, rec: StationRecord, message: str) -> RunRecord:
        rec.state = "failed"
        rec.error = message
        rec.updated_at = utc_now()
        run.status = "failed"
        run.current = rec.id
        run.error = message
        self._touch(run)
        return run

    # -- user decisions --------------------------------------------------

    def decide(
        self,
        run_id: str,
        station_id: str,
        action: str,
        *,
        token: str | None = None,
        note: str | None = None,
        edits: dict[str, Any] | None = None,
        auto_advance: bool = True,
    ) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            line = self._line_for(run)
            rec = self._record(run, station_id)
            station = line.stations[rec.index]
            if action == "approve":
                if not gates.needs_decision(station, rec):
                    raise Conflict(f"Station {station.id} is not awaiting a decision")
                self._check_token(rec, token)
                rec.state = "passed"
                rec.decision_token = None
            elif action == "change":
                if not gates.can_change(station, rec):
                    raise Conflict(f"Station {station.id} cannot be changed in state {rec.state}")
                if rec.state == "needs_review":
                    self._check_token(rec, token)
                self._revise(run, rec, "change", note=note, edits=edits or {}, station_index=rec.index)
                run.status = "running"
                run.current = None
                self._touch(run)
            else:
                raise InputError([Issue(code="invalid_action", message=f"Unknown action: {action}")])
            rec.updated_at = utc_now()
            run.status = "running"
            run.current = None
            run.error = None
            self._touch(run)
        if not auto_advance:
            return self.get_run(run_id)
        return self.advance(run_id)

    def retry(self, run_id: str, station_id: str, *, auto_advance: bool = True) -> RunRecord:
        with self._lock:
            run = self.get_run(run_id)
            line = self._line_for(run)
            rec = self._record(run, station_id)
            station = line.stations[rec.index]
            if rec.state != "failed":
                raise Conflict(f"Station {station.id} is not failed (state {rec.state})")
            self._revise(run, rec, "retry", station_index=rec.index)
            run.status = "running"
            run.current = None
            run.error = None
            self._touch(run)
        if not auto_advance:
            return self.get_run(run_id)
        return self.advance(run_id)

    def regenerate_unit(
        self,
        run_id: str,
        station_id: str,
        unit_id: str,
        *,
        token: str | None = None,
        note: str | None = None,
        auto_advance: bool = True,
    ) -> RunRecord:
        """Re-run one colony unit on a station's board, keeping every other unit's accepted answer."""
        with self._lock:
            run = self.get_run(run_id)
            line = self._line_for(run)
            rec = self._record(run, station_id)
            station = line.stations[rec.index]
            if not getattr(station, "colony", False):
                raise InputError(
                    [Issue(code="not_colony", message=f"Station {station.id} has no colony units to regenerate.")]
                )
            if rec.state not in ("passed", "needs_review"):
                raise Conflict(f"Station {station.id} cannot regenerate a unit in state {rec.state}")
            if rec.state == "needs_review":
                self._check_token(rec, token)
            known = [str(entry.get("unit")) for entry in (rec.colony or {}).get("units", [])]
            if unit_id not in known:
                raise InputError(
                    [Issue(code="unknown_unit", message=f"Unit {unit_id!r} is not on station {station.id}'s board.")]
                )
            self._revise(
                run,
                rec,
                "regenerate",
                note=note,
                edits={"regenerate_units": [unit_id]},
                station_index=rec.index,
            )
            run.status = "running"
            run.current = None
            run.error = None
            self._touch(run)
        if not auto_advance:
            return self.get_run(run_id)
        return self.advance(run_id)

    # -- helpers ---------------------------------------------------------

    def _revise(
        self,
        run: RunRecord,
        rec: StationRecord,
        action: str,
        *,
        note: str | None = None,
        edits: dict[str, Any] | None = None,
        station_index: int = 0,
    ) -> None:
        run.revision_count += 1
        revision = Revision(
            number=run.revision_count,
            station=rec.id,
            action=action,  # type: ignore[arg-type]
            note=note,
            edits=edits or {},
        )
        self.store.write_revision(run.id, revision)
        line = self._line_for(run)
        self._reset_from(run, line, station_index, archive_revision=run.revision_count)
        rec.note = note
        rec.edits = dict(edits or {})
        rec.state = "pending"
        rec.updated_at = utc_now()

    def _reset_from(self, run: RunRecord, line: Line, index: int, *, archive_revision: int) -> None:
        for rec in run.stations[index:]:
            self.store.archive_station(run.id, rec, archive_revision)
            rec.state = "pending" if rec.index == index else "superseded"
            rec.source = None
            rec.attempts = 0
            rec.fallback_reason = None
            rec.issues = []
            rec.error = None
            rec.decision_token = None
            rec.colony = None
            rec.previews = []
            rec.artifact_rel = None
            rec.input_hash = None
            rec.cache_key = None
            rec.updated_at = utc_now()
            if rec.index > index:
                rec.note = None
                rec.edits = {}

    def _recover_running(self, run: RunRecord, line: Line) -> None:
        dirty = False
        for rec in run.stations:
            if rec.state == "running":
                rec.state = "pending"
                rec.error = "Interrupted; re-running from stored input"
                rec.updated_at = utc_now()
                dirty = True
        if dirty and run.status == "failed":
            run.status = "queued"
        if dirty:
            self._touch(run)

    def _next_archive(self, run: RunRecord) -> int:
        return run.revision_count + 1

    def _input_for(self, run: RunRecord, line: Line, index: int) -> BaseModel | None:
        if index == 0:
            return line.brief_model.model_validate(run.brief)
        previous = run.stations[index - 1]
        data = self.store.read_artifact(run.id, previous)
        if data is None:
            return None
        return line.stations[index - 1].output_model.model_validate(data)

    def _line_for(self, run: RunRecord) -> Line:
        line = self.lines.get(run.line)
        if line is None:
            raise NotFound(f"Line not registered: {run.line}")
        return line

    @staticmethod
    def _record(run: RunRecord, station_id: str) -> StationRecord:
        for rec in run.stations:
            if rec.id == station_id:
                return rec
        raise NotFound(f"Unknown station: {station_id}")

    @staticmethod
    def _check_token(rec: StationRecord, token: str | None) -> None:
        if not token or not rec.decision_token or not secrets.compare_digest(token, rec.decision_token):
            raise Conflict("Stale decision token")

    def _touch(self, run: RunRecord) -> None:
        run.updated_at = utc_now()
        self.store.save_run(run)
