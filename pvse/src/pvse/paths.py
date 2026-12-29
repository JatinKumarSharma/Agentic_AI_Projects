"""Where PVSE keeps its files: runs, projects, provider settings, GPU ledger.

One data root holds everything.  By default it is ``<repo>/data``; the user can
pick another folder (``C:\\PVSE``, ``D:\\Videos\\pvse``, a network share) in
Studio Settings.  That choice is stored in a small settings file under the
user's home directory, outside the data root, so it survives the move.
``PVSE_DATA_DIR`` still takes precedence when set, which keeps tests and
scripts self-contained.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import string
from pathlib import Path
from typing import Any

_DRIVE_RE = re.compile(r"^[A-Za-z]:([\\/]|$)")


def project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def default_data_root() -> Path:
    configured = os.environ.get("PVSE_DEFAULT_DATA_DIR", "").strip()
    if configured:
        return Path(configured).expanduser()
    return project_root() / "data"


def settings_file() -> Path:
    configured = os.environ.get("PVSE_SETTINGS_FILE")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".pvse" / "settings.json"


def _read_settings() -> dict[str, Any]:
    try:
        data = json.loads(settings_file().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def _write_settings(data: dict[str, Any]) -> None:
    path = settings_file()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


def read_settings() -> dict[str, Any]:
    return _read_settings()


def write_settings(data: dict[str, Any]) -> None:
    _write_settings(data)


def env_data_root() -> Path | None:
    configured = os.environ.get("PVSE_DATA_DIR", "").strip()
    return Path(configured).expanduser() if configured else None


def saved_data_root() -> Path | None:
    storage = _read_settings().get("storage")
    if isinstance(storage, dict) and storage.get("data_dir"):
        return Path(str(storage["data_dir"])).expanduser()
    return None


def data_root() -> Path:
    env = env_data_root()
    if env is not None:
        return env
    saved = saved_data_root()
    if saved is not None:
        return saved
    return default_data_root()


def normalize_storage_path(value: str) -> Path:
    """Turn a user-entered folder into an absolute path or raise ValueError."""
    raw = str(value or "").strip().strip('"').strip("'")
    if not raw:
        raise ValueError("Enter a storage folder")
    if "\x00" in raw:
        raise ValueError("That path contains an invalid character")
    if os.name != "nt" and _DRIVE_RE.match(raw):
        raise ValueError(
            f"Drive {raw[0].upper()}: does not exist on this computer. "
            "Enter a folder path on this computer instead."
        )
    expanded = Path(os.path.expandvars(raw)).expanduser()
    if not expanded.is_absolute():
        expanded = data_root() / expanded
    if expanded.exists() and expanded.is_file():
        raise ValueError("That path is a file, not a folder")
    return expanded


def _candidates() -> list[dict[str, str]]:
    rows: list[dict[str, str]] = []
    seen: set[str] = set()

    def add(path: Path, label: str) -> None:
        key = str(path)
        if key in seen or not path.exists():
            return
        seen.add(key)
        rows.append({"path": key, "label": label})

    add(Path.home(), "Home folder")
    if os.name == "nt":
        for letter in string.ascii_uppercase:
            drive = Path(f"{letter}:\\")
            if drive.exists():
                add(drive, f"{letter}: drive")
    else:
        add(Path("/"), "Root")
        for base in (Path("/mnt"), Path("/media"), Path("/Volumes")):
            if not base.is_dir():
                continue
            try:
                children = sorted(base.iterdir())
            except OSError:
                continue
            for child in children[:8]:
                if child.is_dir():
                    add(child, f"Mounted volume {child.name}")
    return rows


def storage_info() -> dict[str, Any]:
    root = data_root()
    env = env_data_root()
    saved = saved_data_root()
    source = "environment" if env is not None else ("settings" if saved is not None else "default")
    return {
        "current": str(root),
        "default": str(default_data_root()),
        "source": source,
        "locked_by_env": env is not None,
        "settings_file": str(settings_file()),
        "locations": _candidates(),
        "exists": root.exists(),
        "writable": os.access(root, os.W_OK) if root.exists() else None,
    }


def _ensure_writable(folder: Path) -> None:
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise ValueError(f"Cannot create {folder}: {exc.strerror or exc}") from exc
    probe = folder / ".pvse-write-test"
    try:
        probe.write_text("ok", encoding="utf-8")
        probe.unlink()
    except OSError as exc:
        raise ValueError(f"Cannot write to {folder}: {exc.strerror or exc}") from exc


def _copy_tree(source: Path, target: Path) -> int:
    if not source.is_dir():
        return 0
    if source.resolve() == target.resolve():
        return 0
    if target.resolve().is_relative_to(source.resolve()):
        raise ValueError("The new folder is inside the current storage folder; choose a separate folder")
    copied = 0
    target.mkdir(parents=True, exist_ok=True)
    for child in source.iterdir():
        destination = target / child.name
        if child.is_dir():
            shutil.copytree(child, destination, dirs_exist_ok=True)
            copied += sum(1 for path in child.rglob("*") if path.is_file())
        elif child.is_file():
            shutil.copy2(child, destination)
            copied += 1
    return copied


def set_storage(value: str | None, copy_existing: bool = False) -> dict[str, Any]:
    """Point PVSE at a new data root (or back to the default when value is empty)."""
    if env_data_root() is not None:
        raise PermissionError(
            "PVSE_DATA_DIR is set in the environment and overrides the Studio setting. "
            "Remove it from the environment (or the start script) to choose a folder here."
        )
    previous = data_root()
    settings = _read_settings()
    if value is None or not str(value).strip():
        settings.pop("storage", None)
        _write_settings(settings)
        return {**storage_info(), "previous": str(previous), "copied": 0}
    target = normalize_storage_path(value)
    _ensure_writable(target)
    copied = _copy_tree(previous, target) if copy_existing else 0
    settings["storage"] = {"data_dir": str(target)}
    _write_settings(settings)
    return {**storage_info(), "previous": str(previous), "copied": copied}
