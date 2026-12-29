"""On-disk project store for the 3D character studio (data/studio3d)."""

import json
import os
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional
from uuid import uuid4

from pvse import paths


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def slug(text: str, fallback: str = "item") -> str:
    cleaned = re.sub(r"[^a-z0-9]+", "-", str(text).strip().lower()).strip("-")
    return cleaned or fallback


def default_root() -> Path:
    configured = os.environ.get("PVSE_STUDIO3D_ROOT")
    if configured:
        return Path(configured).expanduser()
    return paths.data_root() / "studio3d"


def _safe_id(value: str) -> str:
    if not re.fullmatch(r"[A-Za-z0-9_-]+", str(value) or ""):
        raise ValueError(f"Invalid id: {value!r}")
    return str(value)


class ProjectStore:
    """Projects live in `<root>/<pid>/` with characters, animations, renders and exports."""

    def __init__(self, root: Optional[Path] = None):
        self.root = Path(root) if root is not None else default_root()

    # -- helpers -----------------------------------------------------------
    def _write_json(self, path: Path, data: dict[str, Any]) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_name(path.name + "." + uuid4().hex + ".tmp")
        tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
        os.replace(tmp, path)

    def _read_json(self, path: Path) -> dict[str, Any]:
        if not path.exists():
            raise KeyError(f"Not found: {path.name}")
        data: dict[str, Any] = json.loads(path.read_text(encoding="utf-8"))
        return data

    def project_dir(self, pid: str) -> Path:
        return self.root / _safe_id(pid)

    def _require_project(self, pid: str) -> dict[str, Any]:
        return self._read_json(self.project_dir(pid) / "project.json")

    # -- projects ----------------------------------------------------------
    def create_project(self, name: str, description: str = "") -> dict[str, Any]:
        if not str(name or "").strip():
            raise ValueError("Project name is required")
        pid = uuid4().hex[:12]
        now = _now()
        project = {
            "id": pid, "name": str(name).strip(), "description": description or "",
            "created_at": now, "updated_at": now,
        }
        self._write_json(self.project_dir(pid) / "project.json", project)
        return project

    def list_projects(self) -> List[dict[str, Any]]:
        if not self.root.exists():
            return []
        items = []
        for entry in sorted(self.root.iterdir()):
            manifest = entry / "project.json"
            if manifest.exists():
                try:
                    items.append(json.loads(manifest.read_text(encoding="utf-8")))
                except json.JSONDecodeError:
                    continue
        items.sort(key=lambda p: p.get("created_at", ""), reverse=True)
        return items

    def get_project(self, pid: str) -> dict[str, Any]:
        return self._require_project(pid)

    def find_project(self, ident: str) -> dict[str, Any]:
        """Resolve a project by id, else by case-insensitive name/slug."""
        ident = str(ident or "").strip()
        if (self.root / ident / "project.json").exists():
            return self._require_project(ident)
        wanted = slug(ident, ident.lower())
        for project in self.list_projects():
            if slug(project.get("name", "")) == wanted or project.get("name", "").lower() == ident.lower():
                return project
        raise KeyError(f"No project matching {ident!r}")

    def touch_project(self, pid: str) -> None:
        path = self.project_dir(pid) / "project.json"
        project = self._read_json(path)
        project["updated_at"] = _now()
        self._write_json(path, project)

    def delete_project(self, pid: str) -> bool:
        target = self.project_dir(pid)
        if not (target / "project.json").exists():
            return False
        shutil.rmtree(target)
        return True

    # -- characters --------------------------------------------------------
    def _chars(self, pid: str) -> Path:
        return self.project_dir(pid) / "characters"

    def save_character(self, pid: str, character: dict[str, Any]) -> dict[str, Any]:
        self._require_project(pid)
        cid = _safe_id(character.get("id") or uuid4().hex[:10])
        character = dict(character)
        character["id"] = cid
        self._write_json(self._chars(pid) / f"{cid}.json", character)
        self.touch_project(pid)
        return character

    def list_characters(self, pid: str) -> List[dict[str, Any]]:
        folder = self._chars(pid)
        if not folder.exists():
            return []
        items = []
        for path in sorted(folder.glob("*.json")):
            try:
                items.append(json.loads(path.read_text(encoding="utf-8")))
            except json.JSONDecodeError:
                continue
        return items

    def load_character(self, pid: str, cid: str) -> dict[str, Any]:
        return self._read_json(self._chars(pid) / f"{_safe_id(cid)}.json")

    def find_character(self, pid: str, ident: str) -> dict[str, Any]:
        ident = str(ident or "").strip()
        folder = self._chars(pid)
        if (folder / f"{ident}.json").exists():
            return self.load_character(pid, ident)
        wanted = slug(ident, "x")
        for item in self.list_characters(pid):
            if slug(item.get("name", "")) == wanted or item.get("name", "").lower() == ident.lower():
                return item
        raise KeyError(f"No character matching {ident!r}")

    def delete_character(self, pid: str, cid: str) -> bool:
        path = self._chars(pid) / f"{_safe_id(cid)}.json"
        if not path.exists():
            return False
        path.unlink()
        return True

    # -- animations --------------------------------------------------------
    def _anims(self, pid: str) -> Path:
        return self.project_dir(pid) / "animations"

    def save_animation(self, pid: str, animation: dict[str, Any]) -> dict[str, Any]:
        self._require_project(pid)
        aid = _safe_id(animation.get("id") or uuid4().hex[:10])
        animation = dict(animation)
        animation["id"] = aid
        self._write_json(self._anims(pid) / f"{aid}.json", animation)
        self.touch_project(pid)
        return animation

    def list_animations(self, pid: str, character: Optional[str] = None) -> List[dict[str, Any]]:
        folder = self._anims(pid)
        if not folder.exists():
            return []
        items = []
        for path in sorted(folder.glob("*.json")):
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                continue
            if character is None or data.get("character") in (character, None, ""):
                items.append(data)
        return items

    def load_animation(self, pid: str, aid: str) -> dict[str, Any]:
        return self._read_json(self._anims(pid) / f"{_safe_id(aid)}.json")

    def find_animation(self, pid: str, ident: str, character: Optional[str] = None) -> dict[str, Any]:
        ident = str(ident or "").strip()
        folder = self._anims(pid)
        if (folder / f"{ident}.json").exists():
            return self.load_animation(pid, ident)
        wanted = slug(ident, "x")
        for item in self.list_animations(pid, character):
            if slug(item.get("id", "")) == wanted or slug(item.get("name", "")) == wanted:
                return item
        raise KeyError(f"No animation matching {ident!r}")

    # -- renders -----------------------------------------------------------
    def _renders(self, pid: str) -> Path:
        return self.project_dir(pid) / "renders"

    def create_render(self, pid: str, request: dict[str, Any]) -> dict[str, Any]:
        self._require_project(pid)
        rid = uuid4().hex[:12]
        now = _now()
        record = {
            "id": rid, "status": "queued", "created_at": now, "updated_at": now,
            **request,
        }
        folder = self._renders(pid) / rid
        folder.mkdir(parents=True, exist_ok=True)
        self._write_json(folder / "render.json", record)
        return record

    def update_render(self, pid: str, rid: str, **fields: Any) -> dict[str, Any]:
        path = self._renders(pid) / _safe_id(rid) / "render.json"
        record = self._read_json(path)
        record.update(fields)
        record["updated_at"] = _now()
        self._write_json(path, record)
        return record

    def get_render(self, pid: str, rid: str) -> dict[str, Any]:
        return self._read_json(self._renders(pid) / _safe_id(rid) / "render.json")

    def list_renders(self, pid: str) -> List[dict[str, Any]]:
        folder = self._renders(pid)
        if not folder.exists():
            return []
        items = []
        for sub in folder.iterdir():
            manifest = sub / "render.json"
            if manifest.exists():
                try:
                    items.append(json.loads(manifest.read_text(encoding="utf-8")))
                except json.JSONDecodeError:
                    continue
        items.sort(key=lambda r: r.get("created_at", ""), reverse=True)
        return items

    def render_dir(self, pid: str, rid: str) -> Path:
        return self._renders(pid) / _safe_id(rid)

    def video_path(self, pid: str, rid: str) -> Path:
        return self.render_dir(pid, rid) / "video.mp4"

    def still_path(self, pid: str, rid: str) -> Path:
        return self.render_dir(pid, rid) / "still.png"

    # -- exports -----------------------------------------------------------
    def export_dir(self, pid: str) -> Path:
        return self.project_dir(pid) / "exports"
