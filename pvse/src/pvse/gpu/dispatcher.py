"""Send a render job to a Kaggle GPU kernel, fetch the result, fall back to local rendering."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import time
import uuid
import zipfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Optional

from . import config
from .bundle import kernel_script, make_bundle
from .client import KaggleAPIError, KaggleClient
from .scene_job import make_character_job, scene_to_job

MAX_OUTPUT_BYTES = 2 * 1024**3


class RemoteRenderError(RuntimeError):
    pass


class RemoteRenderCancelled(RuntimeError):
    pass


class AccountLimitError(RemoteRenderError):
    """Kaggle refused this account: quota used up, rate limited or credentials rejected."""

    def __init__(self, message: str, *, quota: bool = False):
        super().__init__(message)
        self.quota = quota


_LIMIT_RE = re.compile(
    r"quota|exceed|limit|too many|rate limit|unauthori[sz]ed|forbidden|denied|"
    r"\b(401|403|429)\b",
    re.IGNORECASE,
)


def _looks_like_account_limit(text: str) -> bool:
    return bool(_LIMIT_RE.search(text or ""))


def _quota_used_text(text: str) -> bool:
    return bool(re.search(r"quota|exceed|limit|too many|hours|GPU", text or "", re.IGNORECASE))


def _api_error(exc: KaggleAPIError) -> RemoteRenderError:
    status = getattr(exc, "status_code", None)
    if status in (401, 403, 429) or _looks_like_account_limit(str(exc)):
        return AccountLimitError(str(exc), quota=_quota_used_text(str(exc)) and status != 401)
    return RemoteRenderError(str(exc))


def _poll_seconds() -> float:
    try:
        return max(0.05, float(os.environ.get("PVSE_KAGGLE_POLL_SECONDS", "8")))
    except ValueError:
        return 8.0


def _job_timeout() -> float:
    try:
        return max(1.0, float(os.environ.get("PVSE_KAGGLE_JOB_TIMEOUT", "1800")))
    except ValueError:
        return 1800.0


def _safe_extract_zip(data: bytes, dest: Path) -> list[Any]:
    dest.mkdir(parents=True, exist_ok=True)
    written = []
    total = 0
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        for info in archive.infolist():
            if info.is_dir():
                continue
            name = info.filename.replace("\\", "/")
            parts = [p for p in name.split("/") if p not in ("", ".")]
            if not parts or ".." in parts or name.startswith("/"):
                continue
            total += info.file_size
            if total > MAX_OUTPUT_BYTES or info.file_size > MAX_OUTPUT_BYTES:
                raise RemoteRenderError("Kaggle output archive is too large")
            target = dest.joinpath(*parts)
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, open(target, "wb") as handle:
                shutil.copyfileobj(src, handle)
            written.append(target)
    return written


def submit_and_wait(
    job: dict[str, Any],
    *,
    work_dir: Path,
    client: Optional[KaggleClient] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    on_status: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
    poll_seconds: Optional[float] = None,
    timeout: Optional[float] = None,
    kernel_slug: Optional[str] = None,
) -> dict[str, Any]:
    usable, reason = config.can_use_remote()
    if not usable:
        raise RemoteRenderError(reason)
    settings = config.load_settings()
    slug = kernel_slug or settings["kernel_slug"]
    candidates: list[tuple[Optional[KaggleClient], Any]]
    if client is not None:
        candidates = [(client, client.auth)]
    else:
        auths = config.available_auths(settings=settings)
        if not auths:
            raise RemoteRenderError("Every connected Kaggle account has used its weekly GPU quota")
        candidates = [(None, auth) for auth in auths]
    failures: list[str] = []
    for index, (given_client, auth) in enumerate(candidates):
        try:
            return _run_attempt(
                job,
                auth=auth,
                client=given_client,
                slug=slug,
                work_dir=work_dir,
                should_cancel=should_cancel,
                on_status=on_status,
                on_progress=on_progress,
                poll_seconds=poll_seconds,
                timeout=timeout,
            )
        except RemoteRenderCancelled:
            raise
        except AccountLimitError as exc:
            if exc.quota or not auth.username:
                config.mark_account_exhausted(auth.username)
            failures.append(f"{auth.username}: {exc}")
            if index + 1 < len(candidates):
                continue
            raise RemoteRenderError("No Kaggle account could run the render: " + "; ".join(failures)) from exc
    raise RemoteRenderError("; ".join(failures) or "No Kaggle account could run the render")


def _run_attempt(
    job: dict[str, Any],
    *,
    auth: Any,
    client: Optional[KaggleClient],
    slug: str,
    work_dir: Path,
    should_cancel: Optional[Callable[[], bool]],
    on_status: Optional[Callable[[str], None]],
    on_progress: Optional[Callable[[int, int], None]],
    poll_seconds: Optional[float],
    timeout: Optional[float],
) -> dict[str, Any]:
    client = client or KaggleClient(auth)
    job_id = uuid.uuid4().hex[:12]
    bundle = make_bundle(job)
    script = kernel_script(job, bundle)
    started = datetime.now(timezone.utc)
    t0 = time.monotonic()
    kernel = f"{auth.username}/{slug}"
    config.record_start(job_id, kernel, started, note=f"script {len(script)} bytes", account=auth.username)

    def _progress_finished() -> None:
        if on_progress is None:
            return
        total = int((job.get("timeline") or {}).get("duration_frames") or 0)
        if total <= 0:
            return
        try:
            on_progress(total, total)
        except Exception:
            pass

    try:
        try:
            client.push(slug, script, title=f"PVSE render {job_id}")
        except KaggleAPIError as exc:
            raise _api_error(exc) from exc
        poll = poll_seconds if poll_seconds is not None else _poll_seconds()
        limit = timeout if timeout is not None else _job_timeout()
        while True:
            if should_cancel is not None and should_cancel():
                raise RemoteRenderCancelled("Render cancelled")
            try:
                state = client.status(slug)
            except KaggleAPIError as exc:
                raise _api_error(exc) from exc
            if on_status is not None:
                try:
                    on_status(state.state)
                except Exception:
                    pass
            if state.state == "complete":
                break
            if state.state == "error":
                message = state.failure_message or "no message"
                if _quota_used_text(message):
                    raise AccountLimitError(f"Kaggle kernel failed: {message}", quota=True)
                raise RemoteRenderError(f"Kaggle kernel failed: {message}")
            if state.state == "canceled":
                raise RemoteRenderError("Kaggle kernel was canceled")
            if time.monotonic() - t0 > limit:
                raise RemoteRenderError(f"Timed out after {int(limit)} s waiting for Kaggle (state: {state.state})")
            if poll > 0:
                time.sleep(poll)

        try:
            blob = client.output_zip(slug)
        except KaggleAPIError as exc:
            raise _api_error(exc) from exc
        job_dir = work_dir / job_id
        try:
            files = _safe_extract_zip(blob, job_dir)
        except zipfile.BadZipFile as exc:
            raise RemoteRenderError("Kaggle output was not a valid zip archive") from exc
        result_file = next((p for p in files if p.name == "result.json"), None)
        if result_file is None:
            raise RemoteRenderError("Kaggle output has no result.json (the kernel did not finish)")
        try:
            result: Any = json.loads(result_file.read_text(encoding="utf-8"))
        except ValueError as exc:
            raise RemoteRenderError("Kaggle result.json is unreadable") from exc
        if not isinstance(result, dict) or not result.get("ok"):
            message = str(result.get("error") if isinstance(result, dict) else result)[:300]
            if _quota_used_text(message):
                raise AccountLimitError(f"Kaggle render failed: {message}", quota=True)
            raise RemoteRenderError(f"Kaggle render failed: {message or 'unknown error'}")
        out_name = str(job.get("output") or result.get("output") or "video.mp4")
        video = next((p for p in files if p.name == out_name), None)
        if video is None:
            video = next((p for p in files if p.suffix.lower() in (".mp4", ".webm", ".mov")), None)
        if video is None or video.stat().st_size == 0:
            raise RemoteRenderError("Kaggle render finished but the video file is missing")
        elapsed = round(time.monotonic() - t0, 2)
        device = str(result.get("device") or "")
        backend = str(result.get("backend") or ("kaggle-gpu" if device.startswith("cuda") else "kaggle-cpu"))
        config.record_finish(job_id, "complete", seconds=elapsed, device=device)
        _progress_finished()
        return {
            "id": job_id,
            "kernel": kernel,
            "account": auth.username,
            "backend": backend,
            "device": device,
            "video": str(video),
            "result": result,
            "elapsed_seconds": elapsed,
            "job_dir": str(job_dir),
        }
    except RemoteRenderCancelled:
        config.record_finish(job_id, "cancelled", seconds=time.monotonic() - t0)
        raise
    except RemoteRenderError as exc:
        config.record_finish(job_id, "error", seconds=time.monotonic() - t0, note=str(exc)[:200])
        raise
    except Exception as exc:  # noqa: BLE001
        config.record_finish(job_id, "error", seconds=time.monotonic() - t0, note=f"{type(exc).__name__}: {exc}"[:200])
        raise RemoteRenderError(f"Unexpected error during Kaggle render: {type(exc).__name__}: {exc}") from exc


def _place(source: str, dest: Path) -> Path:
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".part")
    shutil.copyfile(source, tmp)
    os.replace(tmp, dest)
    return dest


def _local_device() -> str:
    try:
        from pvse.studio3d.gpu_raster import gpu_device

        return gpu_device() or "cpu"
    except Exception:
        return "cpu"


def render_scene_remote(
    scene: Any,
    timeline: Any,
    camera_track: Any,
    out_path: Path,
    *,
    width: int,
    height: int,
    client: Optional[KaggleClient] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    on_status: Optional[Callable[[str], None]] = None,
    on_progress: Optional[Callable[[int, int], None]] = None,
    allow_local: bool = False,
) -> dict[str, Any]:
    """Render a Scene on Kaggle; with allow_local, a blocked/failed remote render falls back."""
    out_path = Path(out_path)
    usable, reason = config.can_use_remote()
    if not usable:
        if allow_local:
            return _local_scene(scene, timeline, camera_track, out_path, width, height, reason, should_cancel, on_progress)
        raise RemoteRenderError(reason)
    if on_progress is not None:
        try:
            on_progress(0, int(timeline.duration_frames))
        except Exception:
            pass
    job = scene_to_job(scene, timeline, camera_track, width, height, output=out_path.name or "video.mp4")
    try:
        info = submit_and_wait(
            job,
            work_dir=config.data_dir() / "jobs",
            client=client,
            should_cancel=should_cancel,
            on_status=on_status,
            on_progress=on_progress,
        )
    except RemoteRenderCancelled:
        raise
    except RemoteRenderError as exc:
        if not allow_local:
            raise
        return _local_scene(scene, timeline, camera_track, out_path, width, height, str(exc), should_cancel, on_progress)
    _place(info["video"], out_path)
    info["video"] = str(out_path)
    return info


def _local_scene(scene: Any, timeline: Any, camera_track: Any, out_path: Path, width: int, height: int, reason: str,
                 should_cancel: Optional[Callable[[], bool]], on_progress: Optional[Callable[[int, int], None]]) -> dict[str, Any]:
    from pvse.scene3d.renderer import render_video

    t0 = time.monotonic()
    render_video(
        scene,
        timeline,
        camera_track,
        out_path,
        width=width,
        height=height,
        on_progress=on_progress,
        should_cancel=should_cancel,
    )
    device = _local_device()
    return {
        "backend": "local-gpu" if device.startswith("cuda") else "local",
        "device": device,
        "video": str(out_path),
        "elapsed_seconds": round(time.monotonic() - t0, 2),
        "fallback_reason": reason,
    }


def render_building_remote(
    plan: Any,
    out_path: Path,
    width: int,
    height: int,
    *,
    on_progress: Optional[Callable[[int, int], None]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    allow_local: bool = True,
    client: Optional[KaggleClient] = None,
) -> dict[str, Any]:
    """Building video on Kaggle (or locally when off/unconfigured/failed with allow_local)."""
    from pvse.build3d.geometry import build_camera_track, build_scene, build_timeline, render_plan_video

    out_path = Path(out_path)
    usable, reason = config.can_use_remote()
    if usable:
        scene = build_scene(plan)
        timeline = build_timeline(plan)
        track = build_camera_track(plan)
        if on_progress is not None:
            try:
                on_progress(0, int(timeline.duration_frames))
            except Exception:
                pass
        job = scene_to_job(scene, timeline, track, width, height, output=out_path.name or "video.mp4")
        try:
            info = submit_and_wait(
                job,
                work_dir=config.data_dir() / "jobs",
                client=client,
                should_cancel=should_cancel,
                on_progress=on_progress,
            )
            _place(info["video"], out_path)
            info["video"] = str(out_path)
            return info
        except RemoteRenderCancelled:
            raise
        except RemoteRenderError as exc:
            if not allow_local:
                raise
            reason = str(exc)
    elif not allow_local:
        raise RemoteRenderError(reason)
    t0 = time.monotonic()
    render_plan_video(
        plan,
        out_path,
        width=width,
        height=height,
        on_progress=on_progress,
        should_cancel=should_cancel,
    )
    device = _local_device()
    return {
        "backend": "local-gpu" if device.startswith("cuda") else "local",
        "device": device,
        "video": str(out_path),
        "elapsed_seconds": round(time.monotonic() - t0, 2),
        "fallback_reason": reason,
    }


def render_character_remote(
    defn: Any,
    clip: Any,
    out_dir: Path,
    *,
    profile: str = "preview",
    camera: Any = None,
    ground: bool = False,
    on_progress: Optional[Callable[[int, int], None]] = None,
    should_cancel: Optional[Callable[[], bool]] = None,
    allow_local: bool = True,
    client: Optional[KaggleClient] = None,
) -> dict[str, Any]:
    """Character animation on Kaggle; returns the render_animation result shape plus backend."""
    from pvse.studio3d.renderer import render_animation

    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    usable, reason = config.can_use_remote()
    if usable:
        job = make_character_job(defn, clip, profile=profile, camera=camera, ground=ground, output="video.mp4")
        try:
            info = submit_and_wait(
                job,
                work_dir=config.data_dir() / "jobs",
                client=client,
                should_cancel=should_cancel,
                on_progress=on_progress,
            )
            target = _place(info["video"], out / "video.mp4")
            result = dict(info.get("result") or {})
            result.update(
                {
                    "video_path": str(target),
                    "seconds": info.get("elapsed_seconds", result.get("seconds", 0.0)),
                    "backend": info.get("backend", "kaggle-gpu"),
                    "device": info.get("device", ""),
                }
            )
            return result
        except RemoteRenderCancelled:
            raise
        except RemoteRenderError as exc:
            if not allow_local:
                raise
            reason = str(exc)
    elif not allow_local:
        raise RemoteRenderError(reason)
    result = render_animation(
        defn,
        clip,
        str(out),
        profile=profile,
        camera=camera,
        ground=ground,
        should_cancel=should_cancel,
        progress=on_progress,
    )
    device = _local_device()
    result = dict(result)
    result["backend"] = "local-gpu" if device.startswith("cuda") else "local"
    result["device"] = device
    result["fallback_reason"] = reason
    return result
