"""Gates: automatic checks after every station and user checkpoints between stations."""

from __future__ import annotations

from dataclasses import dataclass, field

from pvse.line.models import Issue, StationRecord
from pvse.line.station import Station


@dataclass
class GateResult:
    passed: bool
    errors: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)


def evaluate(issues: list[Issue]) -> GateResult:
    errors = [issue for issue in issues if issue.severity == "error"]
    warnings = [issue for issue in issues if issue.severity != "error"]
    return GateResult(passed=not errors, errors=errors, warnings=warnings)


def needs_decision(station: Station, record: StationRecord) -> bool:
    return station.checkpoint and record.state == "needs_review"


def can_change(station: Station, record: StationRecord) -> bool:
    return station.checkpoint and record.state in ("needs_review", "passed")
