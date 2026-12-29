"""Tests for the assembly-line runtime (ADR 0008, phase L1)."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pytest
from pydantic import BaseModel, Field

from pvse.line import api as line_api
from pvse.line.models import Issue
from pvse.line.runner import Conflict, InputError, Line, LineEngine, NotFound
from pvse.line.station import Station, StationConfigError, StationContext

GOOD_BODY = " ".join(f"word{i}" for i in range(12))


def wait_for_run(
    client: Any, run_id: str, status: str, headers: dict[str, str] | None = None, timeout: float = 5.0
) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    data: dict[str, Any] = {}
    while time.monotonic() < deadline:
        response = client.get(f"/api/v1/runs/{run_id}", headers=headers or {})
        assert response.status_code == 200
        data = response.json()
        if data["status"] == status:
            return data
        time.sleep(0.02)
    raise AssertionError(f"run {run_id} stayed {data.get('status')!r} instead of {status!r}")


class ToyBrief(BaseModel):
    topic: str = "houses"
    sections: int = Field(default=3, ge=1, le=6)


class Outline(BaseModel):
    sections: list[str] = Field(min_length=1)


class Draft(BaseModel):
    title: str
    body: str


class Final(BaseModel):
    summary: str


class OutlineStation(Station):
    id = "outline"
    title = "Outline"
    version = "1"
    kind = "deterministic"
    input_model = ToyBrief
    output_model = Outline

    def __init__(self, checkpoint: bool = False):
        self.checkpoint = checkpoint
        self.runs = 0

    def run(self, inp: ToyBrief, ctx: StationContext) -> Outline:
        self.runs += 1
        sections = [f"{inp.topic} part {i + 1}" for i in range(inp.sections)]
        if ctx.note:
            sections[-1] = f"{sections[-1]} ({ctx.note})"
        return Outline(sections=sections)

    def check(self, out: Outline, inp: ToyBrief, ctx: StationContext) -> list[Issue]:
        if not any(section.strip() for section in out.sections):
            return [Issue(code="empty_outline", message="Outline has no sections.")]
        return []


class DraftStation(Station):
    id = "draft"
    title = "Draft"
    version = "1"
    kind = "assisted"
    input_model = Outline
    output_model = Draft

    def __init__(self, checkpoint: bool = False):
        self.checkpoint = checkpoint
        self.runs = 0

    def prompt(self, inp: Outline, ctx: StationContext) -> tuple[str, str]:
        system = 'Write a short draft. Reply with one JSON object: {"title": str, "body": str}.'
        user = f"Topic sections: {', '.join(inp.sections)}"
        if ctx.note:
            user += f"\nChange request: {ctx.note}"
        return system, user

    def check(self, out: Draft, inp: Outline, ctx: StationContext) -> list[Issue]:
        words = len(out.body.split())
        if words >= 12:
            return []
        return [
            Issue(
                code="too_short",
                severity="error",
                field="body",
                message=f"Body has {words} words (must be >= 12).",
                hint="Use at least 12 words in body.",
            )
        ]

    def fallback(self, inp: Outline, ctx: StationContext) -> Draft:
        self.runs += 1
        return Draft(title="Fallback draft", body=GOOD_BODY)


class FinalStation(Station):
    id = "final"
    title = "Final"
    version = "1"
    kind = "deterministic"
    input_model = Draft
    output_model = Final

    def __init__(self):
        self.runs = 0

    def run(self, inp: Draft, ctx: StationContext) -> Final:
        self.runs += 1
        return Final(summary=f"{inp.title}: {len(inp.body.split())} words")


class FlakyStation(Station):
    id = "flaky"
    title = "Flaky"
    version = "1"
    kind = "deterministic"
    input_model = Outline
    output_model = Final

    def __init__(self):
        self.calls = 0

    def run(self, inp: Outline, ctx: StationContext) -> Final:
        self.calls += 1
        if self.calls == 1:
            raise RuntimeError("disk full")
        return Final(summary=f"{len(inp.sections)} sections")


class Note(BaseModel):
    text: str = "default note"


class SilentStation(Station):
    """Assisted station relying on the base prompt and fallback."""

    id = "silent"
    title = "Silent"
    version = "1"
    kind = "assisted"
    input_model = Outline
    output_model = Note

    def __init__(self, checkpoint: bool = False):
        self.checkpoint = checkpoint


class RequiredStation(Station):
    """Assisted station with required output fields and no fallback of its own."""

    id = "required"
    title = "Required"
    version = "1"
    kind = "assisted"
    input_model = Outline
    output_model = Draft


class BadStation(Station):
    id = "bad"
    title = "Bad"
    version = "1"
    kind = "deterministic"
    input_model = Outline
    output_model = Final


class FakeLLM:
    def __init__(self, replies: list[Any]):
        self.replies = list(replies)
        self.calls: list[tuple[str, str, float]] = []

    def __call__(self, system: str, user: str, timeout: float) -> str:
        self.calls.append((system, user, timeout))
        reply = self.replies.pop(0) if self.replies else {"title": "House", "body": GOOD_BODY}
        if isinstance(reply, BaseException):
            raise reply
        return reply if isinstance(reply, str) else json.dumps(reply)


def make_line(*stations: Station) -> Line:
    return Line(id="toy", title="Toy line", brief_model=ToyBrief, stations=list(stations))


def make_engine(tmp_path: Path, line: Line, llm: Any) -> LineEngine:
    return LineEngine(tmp_path / "runs", {line.id: line}, llm_factory=lambda _authenticated: llm)


def create(engine: LineEngine, **brief: Any):
    return engine.create_run("toy", {"topic": "houses", "sections": 3, **brief})


def record(run, station_id):
    return next(rec for rec in run.stations if rec.id == station_id)


def test_model_reply_passes_and_run_completes(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    assert [rec.state for rec in run.stations] == ["passed", "passed", "passed"]
    assert record(run, "draft").source == "model"
    assert record(run, "draft").attempts == 1
    assert len(llm.calls) == 1
    assert engine.get_artifact(run.id, "final") == {"summary": "House: 12 words"}
    assert engine.get_artifact(run.id, "draft") == {"title": "House", "body": GOOD_BODY}


def test_bad_reply_is_repaired_with_hint(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM([{"title": "Short", "body": "too few"}, {"title": "Fixed", "body": GOOD_BODY}])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    rec = record(run, "draft")
    assert rec.source == "model"
    assert rec.attempts == 2
    assert len(llm.calls) == 2
    repair_prompt = llm.calls[1][1]
    assert "too_short" in repair_prompt
    assert "Use at least 12 words in body." in repair_prompt
    assert engine.get_artifact(run.id, "draft")["title"] == "Fixed"


def test_schema_error_is_repaired(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM(["not json at all", {"title": "House"}, {"title": "House", "body": GOOD_BODY}])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    assert record(run, "draft").attempts == 3
    assert "schema" in llm.calls[1][1]
    assert "Reply was not a JSON object" in llm.calls[1][1]
    assert "schema" in llm.calls[2][1]


def test_persistent_failure_falls_back_flagged(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    short = {"title": "Short", "body": "nope"}
    llm = FakeLLM([short, short, short])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    rec = record(run, "draft")
    assert rec.source == "fallback"
    assert rec.attempts == 3
    assert rec.fallback_reason and "2 repairs" in rec.fallback_reason
    assert draft.runs == 1
    assert engine.get_artifact(run.id, "draft") == {"title": "Fallback draft", "body": GOOD_BODY}
    assert engine.get_artifact(run.id, "final")["summary"] == "Fallback draft: 12 words"


def test_timeout_falls_back_without_repair(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM([TimeoutError("slow model")])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    rec = record(run, "draft")
    assert rec.source == "fallback"
    assert rec.attempts == 1
    assert rec.fallback_reason == "model timed out"
    assert len(llm.calls) == 1


def test_no_provider_falls_back_without_calling(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    engine = LineEngine(tmp_path / "runs", {"toy": make_line(outline, draft, final)}, llm_factory=lambda _a: None)
    assert engine.timeout == 180.0

    run = create(engine)

    assert run.status == "done"
    rec = record(run, "draft")
    assert rec.source == "fallback"
    assert rec.attempts == 0
    assert rec.fallback_reason == "no model provider available"


def test_llm_timeout_env_override(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_LLM_TIMEOUT", "240")
    engine = LineEngine(tmp_path / "runs", {})
    assert engine.timeout == 240.0


def test_checkpoint_pauses_and_approve_resumes(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "awaiting_user"
    assert run.current == "outline"
    rec = record(run, "outline")
    assert rec.state == "needs_review"
    assert rec.decision_token
    assert record(run, "draft").state == "pending"
    assert llm.calls == []

    run = engine.decide(run.id, "outline", "approve", token=rec.decision_token)

    assert run.status == "done"
    assert record(run, "outline").state == "passed"
    assert record(run, "outline").decision_token is None
    assert len(llm.calls) == 1
    assert final.runs == 1


def test_stale_token_is_rejected(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)
    run = create(engine)
    token = record(run, "outline").decision_token

    with pytest.raises(Conflict):
        engine.decide(run.id, "outline", "approve", token="wrong-token")
    with pytest.raises(Conflict):
        engine.decide(run.id, "outline", "approve", token=None)

    still = engine.get_run(run.id)
    assert still.status == "awaiting_user"
    assert record(still, "outline").decision_token == token

    done = engine.decide(run.id, "outline", "approve", token=token)
    assert done.status == "done"
    with pytest.raises(Conflict):
        engine.decide(run.id, "outline", "approve", token=token)


def test_change_at_checkpoint_reruns_with_note_and_supersedes_later(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(checkpoint=True), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)
    run = engine.decide(run.id, "outline", "approve", token=record(run, "outline").decision_token)
    assert run.status == "awaiting_user"
    assert run.current == "draft"
    draft_token = record(run, "draft").decision_token

    run = engine.decide(run.id, "draft", "change", token=draft_token, note="make it shorter")

    assert run.status == "awaiting_user"
    assert run.current == "draft"
    assert record(run, "draft").state == "needs_review"
    assert record(run, "draft").decision_token != draft_token
    assert len(llm.calls) == 2
    assert "Change request: make it shorter" in llm.calls[1][1]
    revisions = engine.store.list_revisions(run.id)
    assert len(revisions) == 1
    assert revisions[0].action == "change"
    assert revisions[0].note == "make it shorter"
    superseded = tmp_path / "runs" / run.id / "stations" / "02-draft" / "superseded"
    assert len(list(superseded.iterdir())) == 1

    run = engine.decide(run.id, "draft", "approve", token=record(run, "draft").decision_token)

    assert run.status == "done"
    assert final.runs == 1
    assert engine.get_artifact(run.id, "final")["summary"] == "House: 12 words"


def test_change_on_passed_checkpoint_supersedes_downstream(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)
    run = create(engine)
    run = engine.decide(run.id, "outline", "approve", token=record(run, "outline").decision_token)
    assert run.status == "done"
    assert (outline.runs, llm.calls.__len__(), final.runs) == (1, 1, 1)

    run = engine.decide(run.id, "outline", "change", edits={"sections": ["A", "B"]})

    assert run.status == "awaiting_user"
    assert run.current == "outline"
    assert engine.get_artifact(run.id, "outline") == {"sections": ["A", "B"]}
    assert (llm.calls.__len__(), final.runs) == (1, 1)

    run = engine.decide(run.id, "outline", "approve", token=record(run, "outline").decision_token)

    assert run.status == "done"
    assert engine.get_artifact(run.id, "outline") == {"sections": ["A", "B"]}
    assert (outline.runs, len(llm.calls), final.runs) == (2, 2, 2)
    assert "A, B" in llm.calls[1][1]
    for station_dir, count in (("01-outline", 1), ("02-draft", 1), ("03-final", 1)):
        superseded = tmp_path / "runs" / run.id / "stations" / station_dir / "superseded"
        assert len(list(superseded.iterdir())) == count


def test_superseded_artifacts_keep_latest_two(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)
    run = create(engine)
    run = engine.decide(run.id, "outline", "approve", token=record(run, "outline").decision_token)
    for i in range(3):
        run = engine.decide(run.id, "outline", "change", edits={"sections": [f"rev{i}"]})
        assert run.status == "awaiting_user"
        run = engine.decide(run.id, "outline", "approve", token=record(run, "outline").decision_token)
        assert run.status == "done"
    superseded = tmp_path / "runs" / run.id / "stations" / "01-outline" / "superseded"
    assert len(list(superseded.iterdir())) == 2


def test_crash_mid_station_resumes_from_stored_input(tmp_path):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(checkpoint=True), FinalStation()
    llm = FakeLLM([])
    line = make_line(outline, draft, final)
    engine = make_engine(tmp_path, line, llm)
    run = create(engine)
    token = record(run, "outline").decision_token
    run = engine.decide(run.id, "outline", "approve", token=token)
    assert run.status == "awaiting_user"
    assert run.current == "draft"

    path = tmp_path / "runs" / run.id / "run.json"
    data = json.loads(path.read_text())
    data["status"] = "running"
    data["stations"][1]["state"] = "running"
    data["stations"][1]["decision_token"] = None
    path.write_text(json.dumps(data))

    restarted = make_engine(tmp_path, line, llm)
    assert restarted.recover_interrupted() == 1
    recovered = restarted.get_run(run.id)
    assert recovered.status == "queued"
    assert record(recovered, "draft").state == "pending"

    resumed = restarted.advance(run.id)

    assert resumed.status == "awaiting_user"
    assert resumed.current == "draft"
    assert record(resumed, "draft").state == "needs_review"
    assert record(resumed, "draft").decision_token
    assert outline.runs == 1
    assert len(llm.calls) == 2
    assert final.runs == 0


def test_version_bump_invalidates_station_and_downstream(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)
    run = create(engine)
    assert run.status == "done"
    assert (outline.runs, len(llm.calls), final.runs) == (1, 1, 1)

    unchanged = engine.advance(run.id)
    assert unchanged.status == "done"
    assert (outline.runs, len(llm.calls), final.runs) == (1, 1, 1)

    draft.version = "2"
    bumped = engine.advance(run.id)

    assert bumped.status == "done"
    assert record(bumped, "draft").version == "2"
    assert (outline.runs, len(llm.calls), final.runs) == (1, 2, 2)
    superseded = tmp_path / "runs" / run.id / "stations" / "02-draft" / "superseded"
    assert len(list(superseded.iterdir())) == 1


def test_failed_station_blocks_and_retry_resumes(tmp_path):
    outline, flaky = OutlineStation(), FlakyStation()
    engine = make_engine(tmp_path, make_line(outline, flaky), FakeLLM([]))

    run = create(engine)

    assert run.status == "failed"
    assert run.error == "RuntimeError: disk full"
    rec = record(run, "flaky")
    assert rec.state == "failed"

    retried = engine.retry(run.id, "flaky")

    assert retried.status == "done"
    assert record(retried, "flaky").state == "passed"
    assert engine.get_artifact(retried.id, "flaky") == {"summary": "3 sections"}
    revisions = engine.store.list_revisions(retried.id)
    assert [rev.action for rev in revisions] == ["retry"]


def test_blocking_check_issue_fails_station(tmp_path):
    class EmptyOutline(OutlineStation):
        def run(self, inp, ctx):
            return Outline(sections=["   "])

    line = Line(
        id="toy",
        title="Toy",
        brief_model=ToyBrief,
        stations=[EmptyOutline(), DraftStation(), FinalStation()],
    )
    engine = make_engine(tmp_path, line, FakeLLM([]))

    run = create(engine)

    assert run.status == "failed"
    rec = record(run, "outline")
    assert rec.state == "failed"
    assert rec.error == "Outline has no sections."
    assert rec.issues[0].code == "empty_outline"


def test_unknown_line_and_run_raise_not_found(tmp_path):
    engine = make_engine(tmp_path, make_line(OutlineStation()), FakeLLM([]))
    with pytest.raises(NotFound):
        engine.create_run("missing", {"topic": "x"})
    with pytest.raises(NotFound):
        engine.get_run("000000000000")


def test_base_assisted_station_uses_schema_prompt_and_model_reply(tmp_path):
    outline, silent = OutlineStation(), SilentStation()
    llm = FakeLLM([{"text": "hello"}])
    engine = make_engine(tmp_path, make_line(outline, silent), llm)

    run = create(engine)

    assert run.status == "done"
    system, user, _timeout = llm.calls[0]
    assert '"text"' in system and "schema" in system
    assert '"sections"' in user and "houses part 1" in user
    assert record(run, "silent").source == "model"
    assert engine.get_artifact(run.id, "silent") == {"text": "hello"}


def test_base_prompt_carries_change_note(tmp_path):
    outline, silent = OutlineStation(), SilentStation(checkpoint=True)
    llm = FakeLLM([{"text": "first"}, {"text": "second"}])
    engine = make_engine(tmp_path, make_line(outline, silent), llm)
    run = create(engine)
    token = record(run, "silent").decision_token

    run = engine.decide(run.id, "silent", "change", token=token, note="tighten it")

    assert run.status == "awaiting_user"
    assert "Change request: tighten it" in llm.calls[1][1]
    assert engine.get_artifact(run.id, "silent") == {"text": "second"}


def test_base_fallback_builds_output_defaults_without_provider(tmp_path):
    outline, silent = OutlineStation(), SilentStation()
    engine = LineEngine(tmp_path / "runs", {"toy": make_line(outline, silent)}, llm_factory=lambda _a: None)

    run = create(engine)

    assert run.status == "done"
    assert record(run, "silent").source == "fallback"
    assert engine.get_artifact(run.id, "silent") == {"text": "default note"}


def test_station_without_fallback_or_defaults_fails_clearly(tmp_path):
    outline, required = OutlineStation(), RequiredStation()
    engine = LineEngine(tmp_path / "runs", {"toy": make_line(outline, required)}, llm_factory=lambda _a: None)

    run = create(engine)

    assert run.status == "failed"
    rec = record(run, "required")
    assert rec.state == "failed"
    assert "needs a fallback()" in rec.error


def test_base_fallback_without_defaults_raises_config_error():
    station = RequiredStation()
    ctx = StationContext(data_dir=Path("."))
    with pytest.raises(StationConfigError):
        station.fallback(Outline(sections=["a"]), ctx)


def test_deterministic_station_without_run_raises_config_error():
    with pytest.raises(StationConfigError):
        BadStation().run(ToyBrief(), StationContext(data_dir=Path(".")))


def test_line_registration_rejects_bad_stations(tmp_path):
    with pytest.raises(InputError):
        LineEngine(tmp_path / "runs", {"toy": make_line(BadStation())})
    with pytest.raises(InputError):
        LineEngine(tmp_path / "runs", {"toy": make_line(OutlineStation(), OutlineStation())})
    with pytest.raises(InputError):
        LineEngine(tmp_path / "runs", {"toy": make_line()})


def test_base_assisted_run_dispatches_through_model_contract(tmp_path):
    outline, silent = OutlineStation(), SilentStation()
    line = make_line(outline, silent)
    llm = FakeLLM([{"text": "direct"}])
    ctx = StationContext(data_dir=tmp_path, llm=llm)
    out = silent.run(Outline(sections=["a"]), ctx)
    assert out == Note(text="direct")
    assert len(llm.calls) == 1
    assert line.stations[1] is silent


def test_api_run_decide_stale_token_and_artifact(tmp_path, monkeypatch, test_client):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    llm = FakeLLM([])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)
    monkeypatch.setattr(line_api, "_engine", engine)
    headers = {"X-API-Key": "test-key"}

    created = test_client.post(
        "/api/v1/runs",
        json={"line": "toy", "brief": {"topic": "houses", "sections": 2}},
        headers=headers,
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    data = wait_for_run(test_client, run_id, "awaiting_user", headers)
    assert data["status"] == "awaiting_user"
    token = data["stations"][0]["decision_token"]
    assert data["artifact_urls"]["outline"] == f"/api/v1/runs/{run_id}/artifact/outline"

    stale = test_client.post(
        f"/api/v1/runs/{run_id}/decide",
        json={"station": "outline", "action": "approve", "token": "stale"},
        headers=headers,
    )
    assert stale.status_code == 409

    approved = test_client.post(
        f"/api/v1/runs/{run_id}/decide",
        json={"station": "outline", "action": "approve", "token": token},
        headers=headers,
    )
    assert approved.status_code == 200
    done = wait_for_run(test_client, run_id, "done", headers)
    assert done["status"] == "done"

    fetched = test_client.get(f"/api/v1/runs/{run_id}", headers=headers)
    assert fetched.status_code == 200
    assert fetched.json()["status"] == "done"
    artifact = test_client.get(f"/api/v1/runs/{run_id}/artifact/final", headers=headers)
    assert artifact.status_code == 200
    assert artifact.json() == {"summary": "House: 12 words"}

    listed = test_client.get("/api/v1/runs", headers=headers)
    assert listed.status_code == 200
    assert any(item["id"] == run_id for item in listed.json()["runs"])

    unknown_line = test_client.post("/api/v1/runs", json={"line": "nope", "brief": {}}, headers=headers)
    assert unknown_line.status_code == 404
    bad_brief = test_client.post(
        "/api/v1/runs", json={"line": "toy", "brief": {"sections": 99}}, headers=headers
    )
    assert bad_brief.status_code == 400


def test_change_note_without_a_model_is_flagged(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(checkpoint=True), FinalStation()
    engine = LineEngine(tmp_path / "runs", {"toy": make_line(outline, draft, final)}, llm_factory=lambda _a: None)

    run = create(engine)
    assert run.status == "awaiting_user"
    assert record(run, "draft").source == "fallback"

    run = engine.decide(
        run.id, "draft", "change", token=record(run, "draft").decision_token, note="make it shorter"
    )

    rec = record(run, "draft")
    assert rec.state == "needs_review"
    assert rec.source == "fallback"
    assert any(issue.code == "change_note_not_applied" and issue.severity == "warn" for issue in rec.issues)


def test_change_note_with_new_output_is_not_flagged(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(checkpoint=True), FinalStation()
    llm = FakeLLM([
        {"title": "House", "body": GOOD_BODY},
        {"title": "House, shorter", "body": GOOD_BODY},
    ])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)
    run = engine.decide(
        run.id, "draft", "change", token=record(run, "draft").decision_token, note="make it shorter"
    )

    rec = record(run, "draft")
    assert rec.state == "needs_review"
    assert not any(issue.code == "change_note_not_applied" for issue in rec.issues)


def test_repair_prompt_keeps_the_original_request(tmp_path):
    outline, draft, final = OutlineStation(), DraftStation(), FinalStation()
    llm = FakeLLM([{"title": "Short", "body": "too few"}, {"title": "House", "body": GOOD_BODY}])
    engine = make_engine(tmp_path, make_line(outline, draft, final), llm)

    run = create(engine)

    assert run.status == "done"
    assert record(run, "draft").attempts == 2
    repair = llm.calls[1][1]
    assert "Original request:" in repair
    assert "Topic sections: houses part 1" in repair
    assert "too_short" in repair


def test_api_run_delete_removes_run_and_artifacts(tmp_path, monkeypatch, test_client):
    outline, draft, final = OutlineStation(checkpoint=True), DraftStation(), FinalStation()
    engine = make_engine(tmp_path, make_line(outline, draft, final), FakeLLM([]))
    monkeypatch.setattr(line_api, "_engine", engine)
    headers = {"X-API-Key": "test-key"}

    created = test_client.post(
        "/api/v1/runs",
        json={"line": "toy", "brief": {"topic": "houses", "sections": 2}},
        headers=headers,
    )
    assert created.status_code == 201
    run_id = created.json()["id"]
    run_dir = tmp_path / "runs" / run_id
    assert run_dir.is_dir()
    wait_for_run(test_client, run_id, "awaiting_user", headers)

    deleted = test_client.delete(f"/api/v1/runs/{run_id}", headers=headers)
    assert deleted.status_code == 200
    assert deleted.json() == {"deleted": True}
    assert not run_dir.exists()
    assert test_client.get(f"/api/v1/runs/{run_id}", headers=headers).status_code == 404
    assert test_client.delete(f"/api/v1/runs/{run_id}", headers=headers).status_code == 404
    listed = test_client.get("/api/v1/runs", headers=headers)
    assert all(item["id"] != run_id for item in listed.json()["runs"])
