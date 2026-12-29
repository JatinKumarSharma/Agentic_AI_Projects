"""Append-only colony board and shared role statistics."""

from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class Board:
    """Per-run JSONL file: every attempt, critique and accepted candidate."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._events: list[dict[str, Any]] = []
        self._load()

    def _load(self) -> None:
        try:
            lines = self.path.read_text(encoding="utf-8").splitlines()
        except OSError:
            return
        for line in lines:
            if not line.strip():
                continue
            try:
                event = json.loads(line)
            except ValueError:
                continue
            if isinstance(event, dict):
                self._events.append(event)

    def append(self, event: dict[str, Any]) -> dict[str, Any]:
        with self._lock:
            record = dict(event)
            record.setdefault("ts", _utc_now())
            record["seq"] = len(self._events) + 1
            self._events.append(record)
            with self.path.open("a", encoding="utf-8") as handle:
                handle.write(json.dumps(record, default=str) + "\n")
            return record

    def events(self) -> list[dict[str, Any]]:
        with self._lock:
            return list(self._events)

    def accepted(self) -> dict[str, dict[str, Any]]:
        """Latest accepted event per unit id."""
        found: dict[str, dict[str, Any]] = {}
        with self._lock:
            for event in self._events:
                if event.get("type") == "accepted" and event.get("accepted"):
                    unit = event.get("unit")
                    if isinstance(unit, str):
                        found[unit] = event
        return found

    def accepted_list(self, kind: str | None = None) -> list[dict[str, Any]]:
        items = list(self.accepted().values())
        if kind is not None:
            items = [item for item in items if item.get("kind") == kind]
        items.sort(key=lambda item: str(item.get("unit", "")))
        return items

    def data_map(self) -> dict[str, dict[str, Any]]:
        return {unit: dict(event.get("candidate") or {}) for unit, event in self.accepted().items()}

    def text_of(self, unit: str) -> str | None:
        event = self.accepted().get(unit)
        if not event:
            return None
        candidate = event.get("candidate") or {}
        if isinstance(candidate, dict):
            parts = [str(value) for value in candidate.values() if isinstance(value, (str, int, float))]
            return " ".join(parts).strip() or None
        return str(candidate) or None

    def last_text(self, kind: str, before: str | None = None) -> str | None:
        items = self.accepted_list(kind)
        if before is not None:
            items = [item for item in items if str(item.get("unit")) < before]
        if not items:
            return None
        event = items[-1]
        candidate = event.get("candidate") or {}
        if isinstance(candidate, dict):
            narration = candidate.get("narration")
            if isinstance(narration, str) and narration.strip():
                return narration.strip()
            for value in candidate.values():
                if isinstance(value, str) and value.strip():
                    return value.strip()
        return None

    def provenance(self) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for event in self.accepted_list():
            out.append(
                {
                    "unit": event.get("unit"),
                    "kind": event.get("kind"),
                    "source": event.get("source"),
                    "provider": event.get("provider"),
                    "model": event.get("model"),
                    "score": event.get("score"),
                    "candidates": event.get("candidates"),
                    "repairs": event.get("repairs", 0),
                    "critiques": event.get("critiques", []),
                    "attempt": event.get("attempt", 1),
                    "ts": event.get("ts"),
                }
            )
        return out

    def summary(self) -> dict[str, Any]:
        events = self.events()
        accepted = self.accepted_list()
        attempts = [e for e in events if e.get("type") == "attempt"]
        fallbacks = [e for e in accepted if e.get("source") == "fallback"]
        cached = [e for e in accepted if e.get("source") == "cached"]
        repaired = [e for e in accepted if e.get("source") == "repaired"]
        return {
            "units": [
                {
                    "unit": e.get("unit"),
                    "kind": e.get("kind"),
                    "source": e.get("source"),
                    "provider": e.get("provider"),
                    "model": e.get("model"),
                    "score": e.get("score"),
                    "candidates": e.get("candidates"),
                    "repairs": e.get("repairs", 0),
                    "critiques": e.get("critiques", []),
                    "data": e.get("candidate"),
                }
                for e in accepted
            ],
            "accepted": len(accepted),
            "fallbacks": len(fallbacks),
            "cached": len(cached),
            "repaired": len(repaired),
            "attempts": len(attempts),
        }


class Stats:
    """Acceptance counters per role, provider and model (decayed 0.9 per run, last 50)."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self._lock = threading.RLock()
        self._data: dict[str, Any] = {"last_run": None, "keys": {}}
        try:
            loaded = json.loads(self.path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("keys"), dict):
                self._data = loaded
        except (OSError, ValueError):
            pass

    def begin_run(self, run_id: str | None) -> None:
        if not run_id or run_id == self._data.get("last_run"):
            return
        with self._lock:
            self._data["last_run"] = run_id
            for key, entry in self._data["keys"].items():
                if isinstance(entry, dict):
                    entry["n"] = float(entry.get("n", 0)) * 0.9
                    entry["pass"] = float(entry.get("pass", 0)) * 0.9
            self._save()

    def record(self, key: str, passed: bool) -> None:
        with self._lock:
            entry = self._data["keys"].setdefault(key, {"n": 0.0, "pass": 0.0})
            entry["n"] = float(entry.get("n", 0)) + 1.0
            entry["pass"] = float(entry.get("pass", 0)) + (1.0 if passed else 0.0)
            n = float(entry["n"])
            if n > 50.0:
                scale = 50.0 / n
                entry["n"] = n * scale
                entry["pass"] = float(entry["pass"]) * scale
            self._save()

    def bias(self, key: str) -> float:
        with self._lock:
            entry = self._data["keys"].get(key) or {}
            n = float(entry.get("n", 0))
            if n <= 0:
                return 0.0
            return 0.3 * (float(entry.get("pass", 0)) / n)

    def _save(self) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_name(self.path.name + ".tmp")
            tmp.write_text(json.dumps(self._data, indent=2), encoding="utf-8")
            tmp.replace(self.path)
        except OSError:
            pass
