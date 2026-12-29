"""Render worker that runs inside the Kaggle kernel (also runnable locally for tests)."""

from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import time
import traceback
from pathlib import Path
from typing import Any, Optional


def _write_result(work: Path, payload: dict[str, Any]) -> None:
    tmp = work / "result.json.tmp"
    tmp.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    os.replace(tmp, work / "result.json")


def run_job(job: dict[str, Any], work: Path, *, device: Optional[str] = None) -> dict[str, Any]:
    """Execute one job and leave output files in ``work``. Raises on failure."""
    if device is not None:
        os.environ["PVSE_RENDER_DEVICE"] = device
    else:
        os.environ.setdefault("PVSE_RENDER_DEVICE", "auto")
    from pvse.studio3d.gpu_raster import reset_device_cache, torch_device

    reset_device_cache()
    resolved = torch_device("auto") or "python"
    work.mkdir(parents=True, exist_ok=True)
    kind = job.get("kind")
    out_name = str(job.get("output") or "video.mp4")
    tmp_dir = Path(tempfile.mkdtemp(prefix="pvse_out_"))
    started = time.time()
    try:
        if kind == "scene_video":
            from pvse.gpu.scene_job import scene_from_job
            from pvse.scene3d.renderer import render_video

            data = scene_from_job(job)
            produced = Path(
                render_video(
                    data.scene,
                    data.timeline,
                    data.camera_track,
                    tmp_dir / out_name,
                    width=data.width,
                    height=data.height,
                )
            )
            result: dict[str, Any] = {
                "frames": data.timeline.duration_frames,
                "fps": data.timeline.fps,
                "width": data.width,
                "height": data.height,
            }
        elif kind == "character_video":
            from pvse.gpu.scene_job import character_from_job
            from pvse.studio3d.renderer import render_animation

            char_data = character_from_job(job)
            rendered = render_animation(
                char_data.defn,
                char_data.clip,
                str(tmp_dir),
                profile=char_data.profile,
                camera=char_data.camera,
                ground=char_data.ground,
                keep_frames=False,
            )
            produced = Path(rendered["video_path"])
            result = {"frames": rendered.get("frames"), "fps": rendered.get("fps"), "width": rendered.get("width"), "height": rendered.get("height")}
        else:
            raise ValueError(f"Unknown job kind: {kind!r}")

        if not produced.is_file() or produced.stat().st_size == 0:
            raise RuntimeError(f"Renderer did not produce {out_name}")
        final = work / out_name
        shutil.copyfile(produced, final)
        result.update(
            {
                "ok": True,
                "kind": kind,
                "output": out_name,
                "bytes": final.stat().st_size,
                "device": resolved,
                "backend": "kaggle-gpu" if resolved.startswith("cuda") else "kaggle-cpu",
                "seconds": round(time.time() - started, 2),
            }
        )
        return result
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def main(work_dir: Optional[str] = None, root: Optional[str] = None) -> int:
    if work_dir:
        work = Path(work_dir)
    elif os.environ.get("PVSE_WORKER_DIR"):
        work = Path(os.environ["PVSE_WORKER_DIR"])
    elif Path("/kaggle/working").is_dir():
        work = Path("/kaggle/working")
    else:
        work = Path.cwd()
    work.mkdir(parents=True, exist_ok=True)
    job_path = (Path(root) / "job.json") if root else (work / "job.json")
    t0 = time.time()
    try:
        job = json.loads(job_path.read_text(encoding="utf-8"))
        print(f"[pvse] worker start kind={job.get('kind')} work={work}", flush=True)
        payload: dict[str, Any] = run_job(job, work)
        payload["total_seconds"] = round(time.time() - t0, 2)
        print(f"[pvse] worker done device={payload.get('device')} seconds={payload.get('seconds')}", flush=True)
    except Exception as exc:  # noqa: BLE001
        traceback.print_exc()
        payload = {
            "ok": False,
            "error": f"{type(exc).__name__}: {exc}",
            "trace": traceback.format_exc()[-1500:],
            "total_seconds": round(time.time() - t0, 2),
        }
        print(f"[pvse] worker failed: {payload['error']}", flush=True)
    _write_result(work, payload)
    print("PVSE_RESULT " + json.dumps({"ok": payload.get("ok"), "device": payload.get("device"), "backend": payload.get("backend")}), flush=True)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else None))
