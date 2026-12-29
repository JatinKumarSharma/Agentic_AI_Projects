"""GPU offload settings, Kaggle credential detection and the weekly quota ledger."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Optional

from pvse import paths

DEFAULT_WEEKLY_HOURS = 30.0
DEFAULT_KERNEL_SLUG = "pvse-render-gpu"
VALID_MODES = ("auto", "off", "kaggle")
_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,49}$")
_LOCK = threading.Lock()


def data_dir() -> Path:
    return paths.data_root() / "gpu"


def _settings_path() -> Path:
    return data_dir() / "settings.json"


def _jobs_path() -> Path:
    return data_dir() / "jobs.json"


def _accounts_path() -> Path:
    return data_dir() / "accounts.json"


def _read_json(path: Path, default: Any) -> Any:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return default


def _write_json(path: Path, data: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(data, indent=2), encoding="utf-8")
    os.replace(tmp, path)


@dataclass(frozen=True)
class KaggleAuth:
    username: str
    key: str = ""
    token: str = ""
    source: str = "env"

    @property
    def method(self) -> str:
        return "token" if self.token else "key"

    def describe(self) -> dict[str, Any]:
        return {"source": self.source, "username": self.username, "method": self.method}


def _kaggle_dir() -> Path:
    configured = os.environ.get("KAGGLE_CONFIG_DIR")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".kaggle"


def _read_accounts_raw() -> list[dict[str, Any]]:
    raw = _read_json(_accounts_path(), {})
    accounts = raw.get("accounts") if isinstance(raw, dict) else None
    return [a for a in accounts if isinstance(a, dict)] if isinstance(accounts, list) else []


def _write_accounts(accounts: list[dict[str, Any]]) -> None:
    path = _accounts_path()
    _write_json(path, {"accounts": accounts})
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def add_account(username: str, *, key: str = "", token: str = "") -> dict[str, Any]:
    """Save a Kaggle credential added in the app (stored in data/gpu/accounts.json, mode 600)."""
    user = (username or "").strip()
    key = (key or "").strip()
    token = (token or "").strip()
    if not user:
        raise ValueError("Kaggle username is required")
    if not (key or token):
        raise ValueError("A Kaggle API key or API token is required")
    if token:
        key = ""
    with _LOCK:
        accounts = _read_accounts_raw()
        existing = next((a for a in accounts if str(a.get("username") or "").strip().lower() == user.lower()), None)
        entry = existing if existing is not None else {"added_at": datetime.now(timezone.utc).isoformat()}
        entry["username"] = user
        entry["key"] = key
        entry["token"] = token
        if existing is None:
            accounts.append(entry)
        _write_accounts(accounts)
    return {"username": user, "method": "token" if token else "key"}


def remove_account(username: str) -> bool:
    wanted = (username or "").strip().lower()
    if not wanted:
        return False
    with _LOCK:
        accounts = _read_accounts_raw()
        kept = [a for a in accounts if str(a.get("username") or "").strip().lower() != wanted]
        if len(kept) == len(accounts):
            return False
        _write_accounts(kept)
    return True


def detect_auths() -> list[KaggleAuth]:
    """Every Kaggle credential available: saved accounts first, then env, then ~/.kaggle (never raises)."""
    results: list[KaggleAuth] = []
    seen: set[str] = set()

    def _add(auth: KaggleAuth) -> None:
        ident = auth.username.lower()
        if not ident or ident in seen or not (auth.key or auth.token):
            return
        seen.add(ident)
        results.append(auth)

    for entry in _read_accounts_raw():
        user = str(entry.get("username") or "").strip()
        key = str(entry.get("key") or "").strip()
        token = str(entry.get("token") or "").strip()
        if user and key:
            _add(KaggleAuth(username=user, key=key, source="saved"))
        elif user and token:
            _add(KaggleAuth(username=user, token=token, source="saved"))

    username = (os.environ.get("KAGGLE_USERNAME") or "").strip()
    key = (os.environ.get("KAGGLE_KEY") or "").strip()
    token = (os.environ.get("KAGGLE_API_TOKEN") or "").strip()
    if username and (key or token):
        _add(KaggleAuth(username=username, key=key, token="" if key else token, source="env"))

    folder = _kaggle_dir()
    config = _read_json(folder / "kaggle.json", None)
    if isinstance(config, dict):
        user = str(config.get("username") or username).strip()
        secret = str(config.get("key") or "").strip()
        if user and secret:
            _add(KaggleAuth(username=user, key=secret, source="kaggle.json"))
    token_file = folder / "access_token"
    try:
        file_token = token_file.read_text(encoding="utf-8").strip()
    except OSError:
        file_token = ""
    if username and file_token:
        _add(KaggleAuth(username=username, token=file_token, source="access_token"))
    return results


def detect_auth() -> Optional[KaggleAuth]:
    """The first available Kaggle credential (kept for single-account callers)."""
    auths = detect_auths()
    return auths[0] if auths else None


def load_settings() -> dict[str, Any]:
    defaults = {
        "mode": "auto",
        "kernel_slug": DEFAULT_KERNEL_SLUG,
        "weekly_hours": DEFAULT_WEEKLY_HOURS,
        "exhausted": {"week": "", "accounts": []},
    }
    raw = _read_json(_settings_path(), {})
    if isinstance(raw, dict):
        if raw.get("mode") in VALID_MODES:
            defaults["mode"] = raw["mode"]
        slug = raw.get("kernel_slug")
        if isinstance(slug, str) and _SLUG_RE.match(slug):
            defaults["kernel_slug"] = slug
        hours = raw.get("weekly_hours")
        if isinstance(hours, (int, float)) and 0 < float(hours) <= 168:
            defaults["weekly_hours"] = float(hours)
        exhausted = raw.get("exhausted")
        if isinstance(exhausted, dict) and isinstance(exhausted.get("week"), str):
            accounts = exhausted.get("accounts")
            defaults["exhausted"] = {
                "week": exhausted["week"],
                "accounts": [str(u) for u in accounts if isinstance(u, str)] if isinstance(accounts, list) else [],
            }
    return defaults


def save_settings(patch: dict[str, Any]) -> dict[str, Any]:
    with _LOCK:
        current = load_settings()
        if "mode" in patch and patch["mode"] is not None:
            mode = str(patch["mode"]).strip().lower()
            if mode not in VALID_MODES:
                raise ValueError(f"mode must be one of {', '.join(VALID_MODES)}")
            current["mode"] = mode
        if "kernel_slug" in patch and patch["kernel_slug"] is not None:
            slug = str(patch["kernel_slug"]).strip().lower()
            if not _SLUG_RE.match(slug):
                raise ValueError("kernel_slug must be 1-50 lowercase letters, digits or dashes")
            current["kernel_slug"] = slug
        if "weekly_hours" in patch and patch["weekly_hours"] is not None:
            hours = float(patch["weekly_hours"])
            if not 0 < hours <= 168:
                raise ValueError("weekly_hours must be between 0 and 168")
            current["weekly_hours"] = hours
        _write_json(_settings_path(), current)
        return current


def effective_mode(settings: Optional[dict[str, Any]] = None) -> str:
    override = (os.environ.get("PVSE_GPU_BACKEND") or "").strip().lower()
    if override in ("local", "off", "cpu", "none", "disabled"):
        return "off"
    if override in ("kaggle", "on", "remote", "gpu"):
        return "kaggle"
    return str((settings or load_settings())["mode"])


def weekly_limit_hours(settings: Optional[dict[str, Any]] = None) -> float:
    override = (os.environ.get("PVSE_KAGGLE_WEEKLY_HOURS") or "").strip()
    if override:
        try:
            value = float(override)
            if 0 < value <= 168:
                return value
        except ValueError:
            pass
    return float((settings or load_settings())["weekly_hours"])


def _now(now: Optional[datetime] = None) -> datetime:
    return now or datetime.now(timezone.utc)


def iso_week(when: datetime) -> str:
    cal = when.isocalendar()
    return f"{cal[0]:04d}-W{cal[1]:02d}"


def _parse_time(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def load_jobs() -> list[dict[str, Any]]:
    raw = _read_json(_jobs_path(), {})
    jobs = raw.get("jobs") if isinstance(raw, dict) else None
    return [j for j in jobs if isinstance(j, dict)] if isinstance(jobs, list) else []


def _save_jobs(jobs: list[dict[str, Any]]) -> None:
    _write_json(_jobs_path(), {"jobs": jobs[-50:]})


def record_start(
    job_id: str,
    kernel: str,
    started: Optional[datetime] = None,
    note: str = "",
    account: str = "",
) -> dict[str, Any]:
    when = _now(started)
    if not account and "/" in kernel:
        account = kernel.split("/", 1)[0]
    entry = {
        "id": job_id,
        "kernel": kernel,
        "account": account,
        "status": "running",
        "started": when.isoformat(),
        "finished": None,
        "seconds": 0.0,
        "week": iso_week(when),
        "device": "",
        "note": note,
    }
    with _LOCK:
        jobs = load_jobs()
        jobs = [j for j in jobs if j.get("id") != job_id]
        jobs.append(entry)
        _save_jobs(jobs)
    return entry


def record_finish(
    job_id: str,
    status: str,
    *,
    seconds: Optional[float] = None,
    device: str = "",
    note: str = "",
    finished: Optional[datetime] = None,
) -> Optional[dict[str, Any]]:
    when = _now(finished)
    with _LOCK:
        jobs = load_jobs()
        entry = next((j for j in jobs if j.get("id") == job_id), None)
        if entry is None:
            return None
        started = _parse_time(entry.get("started"))
        if seconds is None:
            seconds = max(0.0, (when - started).total_seconds()) if started else 0.0
        entry["status"] = status
        entry["finished"] = when.isoformat()
        entry["seconds"] = round(float(seconds), 2)
        if device:
            entry["device"] = device
        if note:
            entry["note"] = note
        # A job that started late Sunday UTC is charged to the week it started in.
        if started is not None:
            entry["week"] = iso_week(started)
        _save_jobs(jobs)
        return entry


def quota_summary(
    now: Optional[datetime] = None,
    settings: Optional[dict[str, Any]] = None,
    account: Optional[str] = None,
) -> dict[str, Any]:
    when = _now(now)
    week = iso_week(when)
    week_start = when.replace(hour=0, minute=0, second=0, microsecond=0) - timedelta(days=when.weekday())
    week_end = week_start + timedelta(days=7)
    limit = weekly_limit_hours(settings)
    wanted = (account or "").strip().lower()
    used = 0.0
    count = 0
    for job in load_jobs():
        started_at = _parse_time(job.get("started"))
        finished_at = _parse_time(job.get("finished"))
        if started_at is None:
            overlaps = job.get("week") == week
        else:
            seconds = float(job.get("seconds") or 0.0)
            if seconds > 0:
                job_end = started_at + timedelta(seconds=seconds)
            elif job.get("status") == "running":
                job_end = when
            else:
                job_end = finished_at if finished_at is not None else started_at
            overlaps = started_at < week_end and job_end >= week_start
        if not overlaps:
            continue
        if wanted and str(job.get("account") or "").strip().lower() != wanted:
            continue
        count += 1
        status = job.get("status")
        if status == "running":
            started = _parse_time(job.get("started"))
            if started is not None:
                used += max(0.0, (when - started).total_seconds())
        else:
            try:
                used += max(0.0, float(job.get("seconds") or 0.0))
            except (TypeError, ValueError):
                pass
    used_hours = used / 3600.0
    remaining = max(0.0, limit - used_hours)
    return {
        "week": week,
        "limit_hours": round(limit, 2),
        "used_hours": round(used_hours, 3),
        "remaining_hours": round(remaining, 3),
        "percent": round(100.0 * used_hours / limit, 1) if limit > 0 else 100.0,
        "jobs": count,
        "exhausted": remaining <= 0.0,
    }


def _local_gpu() -> dict[str, Any]:
    torch_spec = importlib.util.find_spec("torch") is not None
    requested = (os.environ.get("PVSE_RENDER_DEVICE") or "").strip().lower()
    return {
        "torch_installed": torch_spec,
        "device_mode": requested or "python",
        "uses_torch": requested in ("auto", "cpu", "cuda", "gpu") and torch_spec,
    }


def _exhausted_accounts(now: Optional[datetime] = None, settings: Optional[dict[str, Any]] = None) -> set[str]:
    state = (settings or load_settings()).get("exhausted") or {}
    if not isinstance(state, dict) or state.get("week") != iso_week(_now(now)):
        return set()
    accounts = state.get("accounts")
    return {str(u).lower() for u in accounts} if isinstance(accounts, list) else set()


def mark_account_exhausted(username: str, now: Optional[datetime] = None) -> None:
    """Remember that Kaggle said this account's weekly GPU quota is used up (until the week resets)."""
    user = (username or "").strip()
    if not user:
        return
    week = iso_week(_now(now))
    with _LOCK:
        current = load_settings()
        state = current.get("exhausted") or {}
        accounts = list(state.get("accounts") or []) if state.get("week") == week else []
        if user.lower() not in {str(u).lower() for u in accounts}:
            accounts.append(user)
        current["exhausted"] = {"week": week, "accounts": accounts}
        _write_json(_settings_path(), current)


def account_quota(auth: KaggleAuth, now: Optional[datetime] = None, settings: Optional[dict[str, Any]] = None) -> dict[str, Any]:
    settings = settings or load_settings()
    quota = quota_summary(now=now, settings=settings, account=auth.username)
    if auth.username.lower() in _exhausted_accounts(now=now, settings=settings):
        quota.update({"remaining_hours": 0.0, "percent": 100.0, "exhausted": True})
    return quota


def available_auths(now: Optional[datetime] = None, settings: Optional[dict[str, Any]] = None) -> list[KaggleAuth]:
    """Accounts that still have weekly GPU quota, most remaining hours first."""
    settings = settings or load_settings()
    scored = []
    for index, auth in enumerate(detect_auths()):
        quota = account_quota(auth, now=now, settings=settings)
        if not quota["exhausted"]:
            scored.append((quota["remaining_hours"], -index, auth))
    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    return [auth for _, _, auth in scored]


def preferred_auth(now: Optional[datetime] = None, settings: Optional[dict[str, Any]] = None) -> Optional[KaggleAuth]:
    candidates = available_auths(now=now, settings=settings)
    return candidates[0] if candidates else None


def can_use_remote() -> tuple[bool, str]:
    """Return (usable, reason). Cheap: no network, no torch import."""
    settings = load_settings()
    mode = effective_mode(settings)
    if mode == "off":
        return False, "Kaggle GPU offload is off"
    auths = detect_auths()
    if not auths:
        return False, "Kaggle credentials are not configured"
    if not available_auths(settings=settings):
        return (
            False,
            f"Weekly Kaggle GPU quota is used up on every connected account ({len(auths)} account"
            f"{'' if len(auths) == 1 else 's'})",
        )
    return True, ""


def setup_question() -> Optional[dict[str, Any]]:
    if detect_auths():
        return None
    return {
        "needed": True,
        "kind": "connect_kaggle",
        "title": "Connect Kaggle GPU (free, 30 h per week per account)",
        "message": (
            "Video renders can run on Kaggle's free GPU instead of this PC's CPU. "
            "Kaggle gives every account about 30 GPU hours per week. Add one or more Kaggle "
            "accounts in Models & Keys (GPU render offload); when one account runs out of "
            "quota, renders move to the next one. Until then videos render locally."
        ),
        "env": ["KAGGLE_USERNAME", "KAGGLE_KEY"],
        "file": "~/.kaggle/kaggle.json",
        "url": "https://www.kaggle.com/settings/api",
        "steps": [
            "Open kaggle.com/settings/api (or Account > Create New Token)",
            "Save kaggle.json, or set KAGGLE_USERNAME and KAGGLE_KEY in your environment",
            "Or add the username and key/token in Models & Keys; add more accounts for extra weekly GPU hours",
            "Reopen this page and press Check connection",
        ],
    }


def status() -> dict[str, Any]:
    settings = load_settings()
    mode = effective_mode(settings)
    auths = detect_auths()
    preferred = preferred_auth(settings=settings)
    saved = {str(a.get("username") or "").strip().lower() for a in _read_accounts_raw()}
    marked = _exhausted_accounts(settings=settings)
    accounts = []
    for auth in auths:
        quota = account_quota(auth, settings=settings)
        accounts.append(
            {
                **auth.describe(),
                "saved": auth.username.lower() in saved,
                "available": not quota["exhausted"],
                "exhausted": quota["exhausted"],
                "marked_exhausted": auth.username.lower() in marked,
                "quota": quota,
            }
        )
    if accounts:
        used = sum(a["quota"]["used_hours"] for a in accounts)
        limit = sum(a["quota"]["limit_hours"] for a in accounts)
        remaining = sum(a["quota"]["remaining_hours"] for a in accounts)
        weekly = {
            "week": accounts[0]["quota"]["week"],
            "limit_hours": round(limit, 2),
            "used_hours": round(used, 3),
            "remaining_hours": round(remaining, 3),
            "percent": round(100.0 * used / limit, 1) if limit > 0 else 100.0,
            "jobs": sum(a["quota"]["jobs"] for a in accounts),
            "exhausted": remaining <= 0.0,
        }
    else:
        weekly = quota_summary(settings=settings)
    jobs = load_jobs()
    usable, reason = can_use_remote()
    active = preferred or (auths[0] if auths else None)
    return {
        "mode": mode,
        "configured": bool(auths),
        "usable": usable,
        "reason": reason,
        "credentials": active.describe() if active else None,
        "accounts": accounts,
        "active_account": (
            {"source": preferred.source, "username": preferred.username, "method": preferred.method}
            if preferred
            else None
        ),
        "kernel": f"{active.username}/{settings['kernel_slug']}" if active else settings["kernel_slug"],
        "kernel_slug": settings["kernel_slug"],
        "weekly": weekly,
        "local_gpu": _local_gpu(),
        "setup": setup_question(),
        "active_job": next((j for j in jobs if j.get("status") == "running"), None),
        "last_job": jobs[-1] if jobs else None,
        "recent_jobs": list(reversed(jobs[-10:])),
        "backend": "kaggle-gpu" if usable else "local",
    }
