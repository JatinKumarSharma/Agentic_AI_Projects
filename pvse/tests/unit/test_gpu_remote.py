"""Kaggle GPU render offload: config, client, job protocol, bundle, worker and dispatch (ADR 0009)."""

from __future__ import annotations

import base64
import io
import json
import os
import subprocess
import sys
import threading
import zipfile
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import httpx
import pytest

from pvse.build3d.geometry import RenderJob, build_camera_track, build_scene
from pvse.build3d.models import BuildingBrief
from pvse.build3d.planner import build_plan
from pvse.gpu import config as gpu_config
from pvse.gpu.bundle import kernel_script, make_bundle
from pvse.gpu.client import KaggleClient
from pvse.gpu.dispatcher import (
    RemoteRenderError,
    render_building_remote,
    render_character_remote,
    submit_and_wait,
)
from pvse.gpu.scene_job import character_from_job, make_character_job, scene_from_job, scene_to_job
from pvse.line.probe import probe_video
from pvse.scene3d.encode import ffmpeg_exe as _ffmpeg_exe
from pvse.scene3d.renderer import SoftwareSceneRenderer
from pvse.scene3d.timeline import Timeline


def _child_path() -> str:
    """PATH for an isolated kernel child: put the resolved ffmpeg dir first, as on Kaggle."""
    path = os.environ.get("PATH", "")
    exe = _ffmpeg_exe()
    if exe and exe != "ffmpeg":
        path = str(Path(exe).resolve().parent) + os.pathsep + path
    return path


@pytest.fixture
def gpu_env(tmp_path, monkeypatch):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(tmp_path / "no_kaggle"))
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    monkeypatch.delenv("PVSE_GPU_BACKEND", raising=False)
    monkeypatch.delenv("PVSE_KAGGLE_WEEKLY_HOURS", raising=False)
    monkeypatch.delenv("PVSE_KAGGLE_JOB_TIMEOUT", raising=False)
    monkeypatch.delenv("PVSE_RENDER_DEVICE", raising=False)
    monkeypatch.setenv("PVSE_KAGGLE_POLL_SECONDS", "0.05")
    return tmp_path


def _plan() -> object:
    return build_plan(
        BuildingBrief(floors=1, plot_width_m=8, plot_depth_m=8, bay_width_m=4, bay_depth_m=4)
    )


def _small_scene_job(width: int = 64, height: int = 36, frames: int = 3, fps: int = 2):
    plan = _plan()
    scene = build_scene(plan)
    track = build_camera_track(plan)
    timeline = Timeline(fps=fps, duration_frames=frames)
    return scene_to_job(scene, timeline, track, width, height), scene, timeline, track


class FakeKaggle:
    """A local stand-in for the Kaggle Kernels API that runs the pushed script for real."""

    def __init__(self, root: Path, *, fail_status: str | None = None, fail_push: bool = False, device: str = "off"):
        self.root = root
        self.work = root / "kaggle_working"
        self.work.mkdir(parents=True, exist_ok=True)
        self.fail_status = fail_status
        self.fail_push = fail_push
        self.device = device
        self.source = None
        self.push_body = None
        self.auth_headers = []
        self.status_calls = 0
        self.zip_bytes = None
        self.server = None
        self.thread = None
        self.script_result = None

    def start(self):
        state = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def _json(self, code, payload):
                data = json.dumps(payload).encode()
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def do_POST(self):
                length = int(self.headers.get("Content-Length", "0"))
                body = json.loads(self.rfile.read(length) or b"{}")
                state.auth_headers.append(self.headers.get("Authorization"))
                state.push_body = body
                if self.path != "/api/v1/kernels/push":
                    self._json(404, {"errorMessage": "unknown"})
                    return
                if state.fail_push:
                    self._json(500, {"errorMessage": "push rejected"})
                    return
                state.source = body.get("text")
                state._launch()
                self._json(200, {"ok": True})

            def do_GET(self):
                path = self.path.split("?")[0]
                state.auth_headers.append(self.headers.get("Authorization"))
                if path == "/api/v1/kernels/list":
                    self._json(200, [])
                    return
                if path == "/api/v1/kernels/status":
                    state.status_calls += 1
                    if state.fail_status:
                        self._json(200, {"status": "error", "failureMessage": state.fail_status})
                        return
                    if state.zip_bytes is None:
                        self._json(200, {"status": "queued" if state.status_calls == 1 else "running"})
                        return
                    self._json(200, {"status": "complete"})
                    return
                if path == "/api/v1/kernels/output":
                    if state.zip_bytes is None:
                        self._json(404, {"errorMessage": "not ready"})
                        return
                    data = state.zip_bytes
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Length", str(len(data)))
                    self.end_headers()
                    self.wfile.write(data)
                    return
                self._json(404, {"errorMessage": "unknown"})

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()
        return self

    def _launch(self):
        script_path = self.root / "pushed_kernel.py"
        script_path.write_text(self.source, encoding="utf-8")

        def run():
            env = {
                "PATH": _child_path(),
                "HOME": str(self.root),
                "PVSE_WORKER_DIR": str(self.work),
                "PVSE_RENDER_DEVICE": self.device,
            }
            proc = subprocess.run(
                [sys.executable, "-I", str(script_path)],
                cwd=str(self.work),
                env=env,
                capture_output=True,
                text=True,
                timeout=240,
            )
            self.script_result = proc
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                for item in sorted(self.work.iterdir()):
                    if item.is_file():
                        zf.write(item, item.name)
            self.zip_bytes = buf.getvalue()

        threading.Thread(target=run, daemon=True).start()

    def client(self) -> KaggleClient:
        return KaggleClient(gpu_config.detect_auth(), base_url=self.url, timeout=10.0)

    def stop(self):
        if self.server is not None:
            self.server.shutdown()
            self.server.server_close()


# --- config, credentials, quota -------------------------------------------------------------


def test_status_unconfigured_asks_for_kaggle(gpu_env):
    status = gpu_config.status()
    assert status["configured"] is False
    assert status["mode"] == "auto"
    assert status["usable"] is False
    assert status["backend"] == "local"
    assert status["setup"]["needed"] is True
    assert status["setup"]["kind"] == "connect_kaggle"
    assert "KAGGLE_USERNAME" in status["setup"]["env"]
    assert status["weekly"]["limit_hours"] == 30.0
    assert status["credentials"] is None
    assert status["recent_jobs"] == []


def test_detect_auth_sources(gpu_env, monkeypatch):
    assert gpu_config.detect_auth() is None
    monkeypatch.setenv("KAGGLE_USERNAME", "alice")
    monkeypatch.setenv("KAGGLE_KEY", "secret-key")
    auth = gpu_config.detect_auth()
    assert auth is not None and auth.username == "alice" and auth.method == "key" and auth.source == "env"
    assert "secret" not in json.dumps(auth.describe())

    monkeypatch.delenv("KAGGLE_USERNAME")
    monkeypatch.delenv("KAGGLE_KEY")
    folder = gpu_env / "kaggle_cfg"
    folder.mkdir()
    (folder / "kaggle.json").write_text(json.dumps({"username": "bob", "key": "file-key"}))
    monkeypatch.setenv("KAGGLE_CONFIG_DIR", str(folder))
    auth = gpu_config.detect_auth()
    assert auth is not None and auth.username == "bob" and auth.source == "kaggle.json"

    (folder / "kaggle.json").unlink()
    monkeypatch.setenv("KAGGLE_USERNAME", "carol")
    monkeypatch.setenv("KAGGLE_API_TOKEN", "KGAT_token")
    auth = gpu_config.detect_auth()
    assert auth is not None and auth.username == "carol" and auth.method == "token"


def test_settings_validation_and_env_override(gpu_env, monkeypatch):
    with pytest.raises(ValueError):
        gpu_config.save_settings({"mode": "turbo"})
    with pytest.raises(ValueError):
        gpu_config.save_settings({"kernel_slug": "Bad Slug!"})
    saved = gpu_config.save_settings({"mode": "off", "weekly_hours": 10})
    assert saved["mode"] == "off" and saved["weekly_hours"] == 10.0
    assert gpu_config.effective_mode() == "off"
    monkeypatch.setenv("PVSE_GPU_BACKEND", "kaggle")
    assert gpu_config.effective_mode() == "kaggle"
    monkeypatch.setenv("PVSE_KAGGLE_WEEKLY_HOURS", "12")
    assert gpu_config.weekly_limit_hours() == 12.0


def test_quota_ledger_tracks_week_and_blocks_when_exhausted(gpu_env, monkeypatch):
    monkeypatch.setenv("KAGGLE_USERNAME", "u")
    monkeypatch.setenv("KAGGLE_KEY", "k")
    now = datetime.now(timezone.utc)
    gpu_config.record_start("job1", "u/k", started=now - timedelta(hours=1))
    gpu_config.record_finish("job1", "complete", seconds=7200, device="cuda")
    old_start = now - timedelta(days=9)
    gpu_config.record_start("old", "u/k", started=old_start)
    gpu_config.record_finish("old", "complete", seconds=3600 * 20, finished=old_start + timedelta(hours=20))
    quota = gpu_config.quota_summary(now=now)
    assert quota["jobs"] == 1
    assert quota["used_hours"] == pytest.approx(2.0, abs=0.01)
    assert quota["remaining_hours"] == pytest.approx(28.0, abs=0.01)
    assert quota["exhausted"] is False

    gpu_config.record_start("big", "u/k", started=now - timedelta(hours=30))
    gpu_config.record_finish("big", "complete", seconds=3600 * 29, finished=now - timedelta(hours=1))
    quota = gpu_config.quota_summary(now=now)
    assert quota["exhausted"] is True
    ok, reason = gpu_config.can_use_remote()
    assert ok is False and "quota" in reason.lower()


# --- Kaggle client (MockTransport) -----------------------------------------------------------


def test_client_push_status_and_output_fallback():
    auth = gpu_config.KaggleAuth(username="alice", key="k")
    seen = []
    zip_bytes = b"PK\x03\x04fake-zip-body"

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, request.url.path, request.headers.get("Authorization")))
        if request.url.path == "/api/v1/kernels/push":
            body = json.loads(request.content)
            assert body["slug"] == "alice/pvse-render-gpu"
            assert body["kernelType"] == "script" and body["language"] == "python"
            assert body["isPrivate"] is True and body["enableGpu"] is True and body["enableInternet"] is False
            assert body["text"] == "print('hi')"
            return httpx.Response(200, json={"ok": True})
        if request.url.path == "/api/v1/kernels/status":
            return httpx.Response(200, json={"status": "KernelWorkerStatus.RUNNING"})
        if request.url.path == "/api/v1/kernels/output":
            return httpx.Response(404, json={})
        if request.url.path == "/api/v1/kernels/output/download/alice/pvse-render-gpu":
            return httpx.Response(200, content=zip_bytes)
        if request.url.path == "/api/v1/kernels/list":
            return httpx.Response(200, json=[])
        return httpx.Response(404)

    client = KaggleClient(auth, base_url="https://kaggle.test", transport=httpx.MockTransport(handler))
    assert client.push("pvse-render-gpu", "print('hi')") == {"ok": True}
    state = client.status("pvse-render-gpu")
    assert state.state == "running" and not state.done
    assert client.output_zip("pvse-render-gpu") == zip_bytes
    assert client.verify() == {"ok": True, "username": "alice"}
    expected = "Basic " + base64.b64encode(b"alice:k").decode()
    assert seen and all(entry[2] == expected for entry in seen)


def test_client_reports_status_normalization_and_errors():
    auth = gpu_config.KaggleAuth(username="alice", key="k")

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/v1/kernels/status":
            return httpx.Response(200, json={"status": "complete"})
        if request.url.path == "/api/v1/kernels/push":
            return httpx.Response(403, json={"message": "not allowed"})
        if request.url.path == "/api/v1/kernels/list":
            return httpx.Response(401, json={})
        return httpx.Response(404)

    client = KaggleClient(auth, base_url="https://kaggle.test", transport=httpx.MockTransport(handler))
    assert client.status("k").state == "complete"
    from pvse.gpu.client import KaggleAPIError

    with pytest.raises(KaggleAPIError) as err:
        client.push("k", "src")
    assert "not allowed" in str(err.value)
    assert client.verify()["ok"] is False


# --- job protocol, bundle, isolated worker ---------------------------------------------------


def test_scene_job_round_trip_renders_same_frame(gpu_env):
    job, scene, timeline, track = _small_scene_job(width=80, height=45, frames=6, fps=2)
    rebuilt = scene_from_job(json.loads(json.dumps(job)))
    assert len(rebuilt.scene.nodes) == len(scene.nodes)
    assert len(rebuilt.scene.overlays) == len(scene.overlays)
    assert rebuilt.timeline.fps == timeline.fps and rebuilt.timeline.duration_frames == 6
    assert rebuilt.width == 80 and rebuilt.height == 45
    renderer = SoftwareSceneRenderer()
    frame = 3
    original = renderer.render_frame(scene, frame, track.sample(frame), 80, 45)
    restored = renderer.render_frame(
        rebuilt.scene, frame, rebuilt.camera_track.sample(frame), rebuilt.width, rebuilt.height
    )
    assert restored == original


def test_character_job_round_trip(gpu_env):
    from pvse.studio3d.animation import make_preset
    from pvse.studio3d.camera import Camera
    from pvse.studio3d.character import build_character

    defn = build_character("Guide", "human", 1.8)
    clip = make_preset("wave", 1.0, fps=4)
    cam = Camera(position=(2.0, 1.5, 3.0), target=(0.0, 0.9, 0.0), fov_deg=35.0)
    job = make_character_job(defn, clip, profile="preview", camera=cam, ground=True)
    data = character_from_job(json.loads(json.dumps(job)))
    assert data.defn.to_dict() == defn.to_dict()
    assert data.clip.to_dict() == clip.to_dict()
    assert data.profile == "preview" and data.ground is True
    assert data.camera.position == cam.position and data.camera.fov_deg == cam.fov_deg


def test_kernel_script_runs_isolated(gpu_env):
    job, _scene, _timeline, _track = _small_scene_job(width=48, height=28, frames=3, fps=2)
    script = kernel_script(job)
    assert len(make_bundle(job)) > 1000
    root = gpu_env / "isolated"
    work = root / "work"
    work.mkdir(parents=True)
    script_path = root / "kernel.py"
    script_path.write_text(script, encoding="utf-8")
    env = {"PATH": _child_path(), "HOME": str(root), "PVSE_WORKER_DIR": str(work)}
    proc = subprocess.run(
        [sys.executable, "-I", str(script_path)],
        cwd=str(work),
        env=env,
        capture_output=True,
        text=True,
        timeout=180,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    result = json.loads((work / "result.json").read_text())
    assert result["ok"] is True, result
    assert result["frames"] == 3 and result["width"] == 48 and result["height"] == 28
    # The worker defaults to PVSE_RENDER_DEVICE=auto: torch on CPU here, CUDA on a Kaggle GPU.
    assert result["device"] in ("cpu", "cuda") or result["device"].startswith("cuda")
    assert result["backend"] == ("kaggle-gpu" if result["device"].startswith("cuda") else "kaggle-cpu")
    info, _source = probe_video(work / "video.mp4")
    assert info is not None and info["width"] == 48 and info["height"] == 28


# --- dispatch against the fake Kaggle API ----------------------------------------------------


def test_fake_kaggle_building_render_end_to_end(gpu_env, monkeypatch):
    import pvse.build3d.geometry as geometry

    monkeypatch.setenv("KAGGLE_USERNAME", "testuser")
    monkeypatch.setenv("KAGGLE_KEY", "test-secret-key")
    monkeypatch.setattr(geometry, "build_timeline", lambda plan: Timeline(fps=6, duration_frames=4))
    fake = FakeKaggle(gpu_env / "fake").start()
    try:
        plan = _plan()
        out = gpu_env / "out" / "building.mp4"
        result = render_building_remote(plan, out, 64, 36, client=fake.client(), allow_local=True)
        assert result["backend"].startswith("kaggle-"), result
        assert result["id"]
        assert out.exists() and out.stat().st_size > 0
        info, _source = probe_video(out)
        assert info is not None and info["width"] == 64 and info["height"] == 36

        body = fake.push_body
        assert body["slug"] == "testuser/pvse-render-gpu"
        assert body["kernelType"] == "script" and body["isPrivate"] is True
        assert body["enableGpu"] is True and body["enableInternet"] is False
        assert body["text"] == fake.source and "PAYLOAD" in fake.source
        assert "test-secret-key" not in fake.source
        assert all(h and h.startswith("Basic ") for h in fake.auth_headers)
        assert fake.status_calls >= 1

        jobs = gpu_config.load_jobs()
        assert len(jobs) == 1
        assert jobs[0]["status"] == "complete" and jobs[0]["kernel"] == "testuser/pvse-render-gpu"
        assert jobs[0]["seconds"] > 0 and jobs[0]["week"] == gpu_config.iso_week(datetime.now(timezone.utc))
    finally:
        fake.stop()


def test_fake_kaggle_failure_falls_back_to_local(gpu_env, monkeypatch):
    import pvse.build3d.geometry as geometry

    monkeypatch.setenv("KAGGLE_USERNAME", "testuser")
    monkeypatch.setenv("KAGGLE_KEY", "test-secret-key")
    monkeypatch.setattr(geometry, "build_timeline", lambda plan: Timeline(fps=6, duration_frames=4))
    fake = FakeKaggle(gpu_env / "fake_fail", fail_status="kernel exploded").start()
    try:
        plan = _plan()
        out = gpu_env / "out" / "fallback.mp4"
        result = render_building_remote(plan, out, 64, 36, client=fake.client(), allow_local=True)
        assert result["backend"] == "local"
        assert "kernel exploded" in result["fallback_reason"]
        assert out.exists() and out.stat().st_size > 0
        jobs = gpu_config.load_jobs()
        assert jobs and jobs[-1]["status"] == "error"

        with pytest.raises(RemoteRenderError) as err:
            render_building_remote(plan, gpu_env / "out" / "strict.mp4", 64, 36, client=fake.client(), allow_local=False)
        assert "kernel exploded" in str(err.value)
    finally:
        fake.stop()


def test_quota_exhausted_stays_local_without_network(gpu_env, monkeypatch):
    monkeypatch.setenv("KAGGLE_USERNAME", "testuser")
    monkeypatch.setenv("KAGGLE_KEY", "test-secret-key")
    import pvse.build3d.geometry as geometry

    monkeypatch.setattr(geometry, "build_timeline", lambda plan: Timeline(fps=6, duration_frames=2))
    now = datetime.now(timezone.utc)
    gpu_config.record_start("used-up", "testuser/pvse-render-gpu", started=now - timedelta(hours=31))
    gpu_config.record_finish("used-up", "complete", seconds=31 * 3600, finished=now)
    ok, reason = gpu_config.can_use_remote()
    assert ok is False
    assert gpu_config.status()["usable"] is False

    job, _scene, _tl, _tr = _small_scene_job()
    with pytest.raises(RemoteRenderError) as err:
        submit_and_wait(job, work_dir=gpu_env / "data" / "gpu" / "jobs", timeout=1)
    assert "quota" in str(err.value).lower()

    out = gpu_env / "local.mp4"
    result = render_building_remote(_plan(), out, 64, 36, allow_local=True)
    assert result["backend"].startswith("local")
    assert "quota" in result["fallback_reason"].lower()
    assert out.exists()


def test_character_remote_without_kaggle_renders_locally(gpu_env):
    from pvse.studio3d.animation import make_preset
    from pvse.studio3d.character import build_character

    defn = build_character("Guide", "human", 1.8)
    clip = make_preset("wave", 0.5, fps=4)
    out_dir = gpu_env / "char"
    result = render_character_remote(defn, clip, out_dir, profile="preview", camera="front", ground=True, allow_local=True)
    assert result["backend"].startswith("local")
    assert Path(result["video_path"]).exists()
    assert result["frames"] == clip.frame_count()


def test_render_job_uses_remote_and_falls_back(gpu_env, monkeypatch):
    import pvse.build3d.geometry as geometry
    import pvse.gpu.dispatcher as dispatcher

    plan = _plan()
    out = gpu_env / "job.mp4"
    job = RenderJob("j1", plan, out, 64, 36)

    monkeypatch.setattr(gpu_config, "effective_mode", lambda settings=None: "auto")
    monkeypatch.setattr(gpu_config, "can_use_remote", lambda: (True, ""))

    def fake_remote(plan, out_path, width, height, **kwargs):
        Path(out_path).write_bytes(b"remote-video")
        return {"backend": "kaggle-gpu", "video": str(out_path), "elapsed_seconds": 0.1}

    monkeypatch.setattr(dispatcher, "render_building_remote", fake_remote)
    job._run()
    assert job.status == "completed"
    assert job.backend == "kaggle-gpu" and job.note is None
    assert job.to_dict()["backend"] == "kaggle-gpu"

    job2 = RenderJob("j2", plan, gpu_env / "job2.mp4", 64, 36)

    def failing_remote(plan, out_path, width, height, **kwargs):
        raise RemoteRenderError("queue timeout")

    monkeypatch.setattr(dispatcher, "render_building_remote", failing_remote)

    def fake_local(plan, out_path, **kwargs):
        Path(out_path).write_bytes(b"local-video")
        return out_path

    monkeypatch.setattr(geometry, "render_plan_video", fake_local)
    job2._run()
    assert job2.status == "completed"
    assert job2.backend == "local"
    assert "queue timeout" in (job2.note or "")


# --- API routes ------------------------------------------------------------------------------


def test_gpu_api_routes(test_client, gpu_env, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)

    resp = test_client.get("/api/v1/gpu/status")
    assert resp.status_code == 200
    body = resp.json()
    assert body["configured"] is False and body["setup"]["needed"] is True

    resp = test_client.post("/api/v1/gpu/settings", json={"mode": "off", "kernel_slug": "my-render"})
    assert resp.status_code == 200
    assert resp.json()["mode"] == "off" and resp.json()["kernel_slug"] == "my-render"

    assert test_client.post("/api/v1/gpu/settings", json={"mode": "warp"}).status_code == 422
    assert test_client.post("/api/v1/gpu/verify").status_code == 400


# --- multiple Kaggle accounts -----------------------------------------------------------------


def test_saved_kaggle_accounts_and_quota_switch(gpu_env, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    gpu_config.add_account("alice", token="KGAT_alice-token")
    gpu_config.add_account("bob", key="bob-legacy-key")
    with pytest.raises(ValueError):
        gpu_config.add_account("", key="x")
    with pytest.raises(ValueError):
        gpu_config.add_account("carol")

    accounts_path = gpu_config.data_dir() / "accounts.json"
    assert accounts_path.exists()
    assert (accounts_path.stat().st_mode & 0o777) == 0o600

    auths = gpu_config.detect_auths()
    assert [(a.username, a.source, a.method) for a in auths] == [
        ("alice", "saved", "token"),
        ("bob", "saved", "key"),
    ]

    status = gpu_config.status()
    assert status["usable"] is True
    assert [a["username"] for a in status["accounts"]] == ["alice", "bob"]
    assert status["weekly"]["limit_hours"] == 60.0
    assert status["active_account"]["username"] == "alice"
    for secret in ("KGAT_alice-token", "bob-legacy-key"):
        assert secret not in json.dumps(status)

    now = datetime.now(timezone.utc)
    gpu_config.record_start("a1", "alice/pvse-render-gpu", started=now - timedelta(hours=31))
    gpu_config.record_finish("a1", "complete", seconds=31 * 3600, finished=now)
    assert gpu_config.load_jobs()[-1]["account"] == "alice"
    assert gpu_config.quota_summary(account="alice")["exhausted"] is True
    assert gpu_config.quota_summary(account="bob")["used_hours"] == 0.0

    ok, _reason = gpu_config.can_use_remote()
    assert ok is True
    status = gpu_config.status()
    assert status["active_account"]["username"] == "bob"
    assert status["accounts"][0]["exhausted"] is True and status["accounts"][1]["available"] is True
    assert status["weekly"]["used_hours"] == pytest.approx(31.0, abs=0.01)
    assert status["weekly"]["limit_hours"] == 60.0
    assert status["backend"] == "kaggle-gpu"

    gpu_config.record_start("b1", "bob/pvse-render-gpu", started=now - timedelta(hours=30))
    gpu_config.record_finish("b1", "complete", seconds=30 * 3600, finished=now)
    ok, reason = gpu_config.can_use_remote()
    assert ok is False and "every connected account" in reason

    gpu_config.mark_account_exhausted("alice")
    status = gpu_config.status()
    assert status["accounts"][0]["marked_exhausted"] is True

    assert gpu_config.remove_account("bob") is True
    assert gpu_config.remove_account("bob") is False
    assert gpu_config.detect_auth().username == "alice"


def test_dispatcher_fails_over_when_first_account_quota_exhausted(gpu_env, monkeypatch):
    import pvse.gpu.dispatcher as dispatcher
    from pvse.gpu.client import KaggleAPIError, KernelState

    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)
    gpu_config.add_account("alice", key="alice-key")
    gpu_config.add_account("bob", key="bob-key")

    class StubClient:
        def __init__(self, auth):
            self.auth = auth
            self.pushed = False

        def push(self, slug, script, title=""):
            if self.auth.username == "alice":
                raise KaggleAPIError("403 Forbidden: GPU quota exceeded for this week", status_code=403)
            self.pushed = True
            return {"ok": True}

        def status(self, slug):
            return KernelState(state="complete")

        def output_zip(self, slug):
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w") as zf:
                zf.writestr("result.json", json.dumps({"ok": True, "device": "cuda", "backend": "kaggle-gpu"}))
                zf.writestr("video.mp4", b"fake-video-bytes")
            return buf.getvalue()

    created = []
    monkeypatch.setattr(dispatcher, "KaggleClient", lambda auth, **kw: created.append(StubClient(auth)) or created[-1])
    job, _scene, _timeline, _track = _small_scene_job(width=48, height=28, frames=2, fps=2)
    result = submit_and_wait(job, work_dir=gpu_env / "data" / "gpu" / "jobs", poll_seconds=0)

    assert result["account"] == "bob" and result["kernel"] == "bob/pvse-render-gpu"
    assert Path(result["video"]).read_bytes() == b"fake-video-bytes"
    assert [c.auth.username for c in created] == ["alice", "bob"]
    status = gpu_config.status()
    assert status["accounts"][0]["marked_exhausted"] is True
    assert status["active_account"]["username"] == "bob"
    assert status["usable"] is True
    jobs = gpu_config.load_jobs()
    assert [(j["account"], j["status"]) for j in jobs] == [("alice", "error"), ("bob", "complete")]


def test_gpu_account_api_routes(test_client, gpu_env, monkeypatch):
    monkeypatch.delenv("KAGGLE_USERNAME", raising=False)
    monkeypatch.delenv("KAGGLE_KEY", raising=False)
    monkeypatch.delenv("KAGGLE_API_TOKEN", raising=False)

    assert test_client.post("/api/v1/gpu/accounts", json={"username": "alice"}).status_code == 422
    resp = test_client.post("/api/v1/gpu/accounts", json={"username": "alice", "token": "KGAT_a"})
    assert resp.status_code == 200 and resp.json()["configured"] is True
    resp = test_client.post("/api/v1/gpu/accounts", json={"username": "bob", "key": "b"})
    assert resp.status_code == 200
    body = resp.json()
    assert [a["username"] for a in body["accounts"]] == ["alice", "bob"]
    assert body["weekly"]["limit_hours"] == 60.0
    assert "KGAT_a" not in resp.text

    resp = test_client.delete("/api/v1/gpu/accounts/alice")
    assert resp.status_code == 200 and [a["username"] for a in resp.json()["accounts"]] == ["bob"]
    assert test_client.delete("/api/v1/gpu/accounts/alice").status_code == 404
    assert test_client.post("/api/v1/gpu/accounts/nobody/verify").status_code == 404
