"""Filesystem store for runs: one directory per run, human-readable JSON."""

from __future__ import annotations

import json
import re
import shutil
from pathlib import Path
from typing import Any, cast

from pvse.line.models import Revision, RunRecord, StationRecord

_RUN_ID = re.compile(r"^[a-f0-9]{12}$")
SUPERSEDED_KEEP = 2


class LineStore:
    def __init__(self, root: Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)

    def run_dir(self, run_id: str) -> Path:
        if not _RUN_ID.match(run_id):
            raise ValueError("Invalid run id")
        return self.root / run_id

    def station_rel(self, record: StationRecord) -> str:
        return f"stations/{record.index + 1:02d}-{record.id}"

    def station_dir(self, run_id: str, record: StationRecord) -> Path:
        return self.run_dir(run_id) / self.station_rel(record)

    def save_run(self, run: RunRecord) -> None:
        self._write_json(self.run_dir(run.id) / "run.json", run.model_dump(mode="json"))

    def load_run(self, run_id: str) -> RunRecord | None:
        try:
            path = self.run_dir(run_id) / "run.json"
        except ValueError:
            return None
        if not path.exists():
            return None
        return RunRecord.model_validate(self._read_json(path))

    def delete_run(self, run_id: str) -> bool:
        try:
            directory = self.run_dir(run_id)
        except ValueError:
            return False
        if not directory.is_dir():
            return False
        shutil.rmtree(directory, ignore_errors=True)
        return not directory.exists()

    def list_runs(self) -> list[RunRecord]:
        runs: list[RunRecord] = []
        for path in self.root.glob("*/run.json"):
            try:
                runs.append(RunRecord.model_validate(self._read_json(path)))
            except (OSError, ValueError):
                continue
        runs.sort(key=lambda run: run.created_at, reverse=True)
        return runs

    def write_input(self, run_id: str, record: StationRecord, data: dict[str, Any]) -> None:
        self._write_json(self.station_dir(run_id, record) / "input.json", data)

    def write_artifact(
        self, run_id: str, record: StationRecord, output: dict[str, Any], issues: list[dict[str, Any]]
    ) -> str:
        directory = self.station_dir(run_id, record)
        self._write_json(directory / "output.json", output)
        self._write_json(directory / "checks.json", issues)
        return f"{self.station_rel(record)}/output.json"

    def read_artifact(self, run_id: str, record: StationRecord) -> dict[str, Any] | None:
        path = self.run_dir(run_id) / (record.artifact_rel or f"{self.station_rel(record)}/output.json")
        if not path.exists():
            return None
        return cast(dict[str, Any], self._read_json(path))

    def latest_archived_artifact(self, run_id: str, record: StationRecord) -> dict[str, Any] | None:
        folder = self.station_dir(run_id, record) / "superseded"
        if not folder.exists():
            return None
        history = sorted((p for p in folder.iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
        for candidate in reversed(history):
            path = candidate / "output.json"
            if path.exists():
                try:
                    return cast(dict[str, Any], self._read_json(path))
                except (OSError, ValueError):
                    return None
        return None

    def archive_station(self, run_id: str, record: StationRecord, revision: int) -> bool:
        """Move a station's current artifact into superseded/<revision>/; keep the latest two."""
        directory = self.station_dir(run_id, record)
        if not (directory / "output.json").exists():
            return False
        base = directory / "superseded" / f"{revision:04d}"
        target = base
        suffix = 2
        while target.exists():
            target = base.with_name(f"{base.name}-{suffix}")
            suffix += 1
        target.mkdir(parents=True)
        for name in ("output.json", "checks.json", "input.json"):
            source = directory / name
            if source.exists():
                shutil.move(str(source), str(target / name))
        previews = directory / "previews"
        if previews.exists():
            shutil.move(str(previews), str(target / "previews"))
        history = sorted((p for p in (directory / "superseded").iterdir() if p.is_dir()), key=lambda p: p.stat().st_mtime)
        for stale in history[:-SUPERSEDED_KEEP]:
            shutil.rmtree(stale, ignore_errors=True)
        return True

    def write_revision(self, run_id: str, revision: Revision) -> None:
        self._write_json(
            self.run_dir(run_id) / "revisions" / f"{revision.number:04d}.json",
            revision.model_dump(mode="json"),
        )

    def list_revisions(self, run_id: str) -> list[Revision]:
        folder = self.run_dir(run_id) / "revisions"
        if not folder.exists():
            return []
        return [
            Revision.model_validate(self._read_json(path)) for path in sorted(folder.glob("*.json"))
        ]

    @staticmethod
    def _write_json(path: Path, data: Any) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + ".tmp")
        tmp.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        tmp.replace(path)

    @staticmethod
    def _read_json(path: Path) -> Any:
        return json.loads(path.read_text(encoding="utf-8"))
