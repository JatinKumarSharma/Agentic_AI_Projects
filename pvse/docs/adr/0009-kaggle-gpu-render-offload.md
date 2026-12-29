# ADR 0009: Kaggle GPU Render Offload for 3D Videos

## Status
Proposed — 2026-12-25

## Context

The owner runs PVSE Studio on a PC with **no GPU** and asked that video generation use the
free **Kaggle GPU** service (30 GPU-hours per week per account) to make renders faster. The
owner mentioned a "media engine" that already does this; no such package exists in this
repository (searched 2026-12-25: no match for `media engine` or `kaggle`), so the design is
built from the public Kaggle Kernels API.

What exists today (verified in code):

- Brick close-ups and the full 5-storey building video are rendered by the in-repo software
  rasterizer, `src/pvse/studio3d/raster.py:render_scene` — a pure-Python, per-pixel,
  z-buffered flat-shaded loop. A 24 s 5-storey 1920×1080 video takes **6 min 19 s on 8 CPU
  cores** (`docs/plan/architecture-roadmap.md` §9); frames are spread over a process pool
  (`src/pvse/studio3d/parallel.py`).
- Both 3D verticals call one frame function: `src/pvse/scene3d/renderer.py` (buildings) and
  `src/pvse/studio3d/renderer.py` (characters). Both encode with ffmpeg.
- The 3D render stack imports only the Python standard library (plus ffmpeg on PATH), so a
  single script can run it anywhere — including a Kaggle kernel image with no PVSE install.
- Building renders run in a background thread (`src/pvse/build3d/geometry.py:RenderJob`);
  character renders run in a thread in `src/pvse/studio3d/service.py:_execute`. Line runs
  call `_default_render` in `src/pvse/build3d/line.py` and `src/pvse/studio3d/line.py`.
- There is no GPU use, no remote worker, no quota tracking and no Kaggle credential handling.

Requirements (values the request left open are marked assumed):

| Requirement | Target |
|---|---|
| Speed | The frame loop must run on the Kaggle GPU, not merely on a remote CPU; the building/character video should be many times faster than local 8-core CPU |
| Cost | Free only: Kaggle 30 GPU-h/week; no paid pods; no card |
| Privacy | The kernel is private; only scene/job data and PVSE code are sent; **no API keys, env secrets or user files leave the PC** |
| Reliability | Rendering never becomes impossible: local CPU render remains the fallback and the default when Kaggle is not configured |
| Local-only | Works with the user's existing `KAGGLE_USERNAME`/`KAGGLE_KEY` environment variables (or `~/.kaggle/kaggle.json`); no PVSE key |
| Quota | Track GPU time used per week locally (estimated from job wall time), warn at 80 %, stop before 30 h |
| Scope | Assumed: building, character and line renders; stills stay local (they take under a second) |

## Options compared

| Option | Speed gain | Cost / setup | Risks | Verdict |
|---|---|---|---|---|
| **A. Kaggle kernels as stateless GPU workers + PyTorch GPU rasterizer** | Frame rasterization moves from Python loops to vectorised CUDA; expected tens of times faster per frame at 1080p | Free; needs a Kaggle account + API token; torch is preinstalled on Kaggle | Kaggle queue/limits, torch/CUDA API differences, ±1 colour rounding vs CPU | **Chosen** |
| B. Rent a persistent GPU pod (RunPod/Vast/etc.) | Best (always-on, any stack) | Paid or trial credits; server setup, security, SSH | Cost, maintenance; owner rule is free tools | Rejected |
| C. Blender Cycles GPU (`bpy`) in the Kaggle worker | Photoreal quality, real shadows | 300 MB wheel install in each job; Cycles setup time per job; scene export to Blender | Slower start, unverifiable locally (no bpy), larger change | Later option behind the same worker |
| D. Local only, improve CPU rasterizer (numpy) | 5–20× locally possible | No remote | Owner explicitly asked for Kaggle GPU | Rejected as the answer; torch include CPU device so the same verified code runs locally too |

**Why A:** it meets the "free + faster" constraint with the least new machinery: one API
client, one self-contained worker script, one scene-job format. The worker is a *render
function*, not a second codebase: it runs the repository's own render code bundled inside the
pushed script, so local and remote output are produced by the same code.

## Decision

### Components (container view)

```mermaid
flowchart LR
  subgraph PC["Owner PC (PVSE engine :8000)"]
    UI["PVSE Studio UI"] --> API["/api/v1/gpu"]
    API --> CFG["gpu/config.py<br/>credentials, settings, quota"]
    BLD["build3d / studio3d / line"] --> DISP["gpu/dispatcher.py"]
    DISP --> JOB["gpu/scene_job.py<br/>Scene+Timeline+Track → JSON"]
    DISP --> BUN["gpu/bundle.py<br/>job + pvse subset → script"]
    DISP --> CLI["gpu/client.py<br/>Kaggle API (httpx)"]
    DISP --> LEDGER["data/gpu/quota.json<br/>data/gpu/jobs"]
    DISP -. "fallback" .-> LOCAL["local render_video (CPU)"]
  end
  CLI -- "HTTPS push / status / output" --> KAG["Kaggle Kernels API"]
  KAG --> KER["Private GPU kernel<br/>script: embedded bundle"]
  KER --> W["gpu/worker.py<br/>pvse.scene3d → torch CUDA rasterizer → ffmpeg"]
  W -- "output.zip (mp4 + result.json)" --> KAG
```

### Job lifecycle

1. A render starts where it does today (`RenderJob._run`, `Studio3DService._execute`,
   `_default_render`). If remote mode is usable, the vertical builds the same
   `Scene + Timeline + CameraTrack` (or `CharacterDef + AnimationClip`) it renders locally and
   passes it to `gpu.dispatcher`.
2. `scene_job.py` serialises the scene (materials, nodes referencing primitive meshes, ground,
   overlays, camera keyframes, timeline) to `job.json` — a versioned, pure-JSON contract
   (`gpu/scene_job.py`, `job["version"] = 1`).
3. `bundle.py` packs `job.json`, the needed `pvse` sources (pure standard library modules) and
   `gpu/worker.py` into a gzip tar, base64-encodes it, and writes the kernel script text.
4. `client.py` pushes the script to the owner's **private** kernel (`POST
   /api/v1/kernels/push`, `kernelType: script`, `enableGpu: true`, `enableInternet: false`),
   polls `GET /api/v1/kernels/status`, then downloads `GET /api/v1/kernels/output` (zip) and
   finds `result.json` + the output MP4.
5. The dispatcher writes the MP4 to the path the local renderer would have written, records
   the job and its wall time in `data/gpu/quota.json` and `data/gpu/jobs.json`, and returns a
   result shaped like the local one plus `backend: "kaggle-gpu"`.
6. On any remote failure (no credentials, quota exhausted, push refused, kernel error,
   timeout, download error, bad result) mode `auto` falls back to the local CPU render and
   records `note`; mode `kaggle` reports the error instead of falling back.

### GPU frame rendering

`src/pvse/studio3d/gpu_raster.py` implements `render_scene` (same signature, same shading,
same back-face test, same near-plane clip, same z-buffer rule) with PyTorch tensors: triangles
are transformed on the chosen device, rasterised in bounding-box batches with `scatter_reduce`
for the z-buffer, then copied back to a byte buffer. A `PVSE_RENDER_DEVICE` switch selects
`cpu` (default: unchanged pure-Python path), `auto` (CUDA if available, else torch on CPU,
else pure Python), or `cuda`. The worker runs with `PVSE_RENDER_DEVICE=auto`. When a torch
device is active, the process-pool path is skipped (one process owns the GPU context). CPU
torch exercises the identical code on this machine for parity tests.

### Quota and credentials

- Credentials are read from `KAGGLE_USERNAME` + `KAGGLE_KEY` (environment) or
  `~/.kaggle/kaggle.json`; the key is used only in the Basic auth header to `kaggle.com` and
  never written to the job, the bundle, the kernel or logs. `KAGGLE_API_TOKEN` (Bearer) is
  accepted when a username is also known.
- Quota ledger: `data/gpu/quota.json` stores finished/attempted jobs `{id, kernel, started,
  finished, seconds, status}`. Weekly usage is the sum of `seconds` for jobs started in the
  current ISO week; limit defaults to 30 h (`PVSE_KAGGLE_WEEKLY_HOURS`). Remote mode is
  disabled when remaining ≤ 0; the UI warns at 80 %.
- Settings `data/gpu/settings.json`: `mode` (`auto` | `off` | `kaggle`), `kernel_slug`
  (default `pvse-render-gpu`), `weekly_hours`. `PVSE_GPU_BACKEND` overrides the mode.

### Security and boundaries

- Kernel is private (`isPrivate: true`) and internet-disabled (`enableInternet: false`);
  the worker needs no network because torch, ffmpeg and the Python runtime are in the Kaggle
  image and all PVSE code travels inside the script.
- The bundle contains scene data and PVSE source only. A deny-list check in `bundle.py`
  refuses any path outside the listed `pvse` modules.
- Downloaded zips are extracted with path-traversal and size guards.

### Failure modes

| Failure | Detection | Behaviour |
|---|---|---|
| Kaggle not configured (no token) | `config.status()` | Status shows setup question; renders stay local |
| Weekly quota reached | ledger check before submit | Render stays local with a note |
| Kaggle queue is long | poll timeout (`PVSE_KAGGLE_JOB_TIMEOUT`, default 1800 s) | Timeout → local fallback (`auto`) |
| Kernel error (script exception, OOM) | `status = error` or `result.json` `ok:false` | RemoteRenderError with kernel message → local fallback (`auto`) |
| Output download fails / zip has no video | zip validation | RemoteRenderError → local fallback |
| GPU renderer unavailable in kernel (no CUDA, torch import fails) | worker checks `torch.cuda` and prints device | Worker still renders (torch CPU or pure-Python), so the job succeeds |
| Local render also fails | RenderJob error | Job status `failed` with error, as today |

## Delivery phases (reversible)

| Phase | Content | Rollback |
|---|---|---|
| G1 (this change) | ADR; `gpu/` package (config, client, scene_job, bundle, worker, dispatcher); torch rasterizer; building + character + line wiring; `/api/v1/gpu` routes; Studio status card and backend badge; tests incl. a fake Kaggle server that executes the pushed script | Set mode `off` / `PVSE_GPU_BACKEND=local`; nothing outside `data/gpu/` is migrated; delete `data/gpu/` |
| G2 | Torch GPU renderer for character frames batched per frame; nvenc encoding probe | Device switch back to CPU |
| G3 | Blender Cycles GPU worker (option C) for higher quality on the same transport | Select backend per job |
| G4 | Dataset upload for bundles over ~900 KB (large plans) instead of inline embedding | Keep inline path |

**Riskiest assumption to prove first (G1 spike, done before wiring):**
1. The torch rasterizer produces the same frames as the pure-Python one (colour/coverage
   parity on test scenes, run on CPU torch here; the same code path runs on CUDA on Kaggle).
2. The generated kernel script runs standalone with an isolated interpreter (`python3 -I`, no
   site packages, no repo on `PYTHONPATH`) and produces a valid MP4 and `result.json`.
3. The full dispatch loop works against a local fake Kaggle server that executes exactly the
   pushed script text and returns its output zip.

Not provable on this machine: an actual Kaggle GPU run (no Kaggle credentials, no GPU); the
status card will tell the owner when a live run is needed.

## Consequences

- The PC keeps its fast local path; when Kaggle is connected, the same jobs run on the GPU
  and come back to the same paths, so no vertical code changes behaviour by mode.
- One new optional dependency (`torch`) only inside the Kaggle image (preinstalled) or on a
  CUDA machine; the engine venv without torch keeps working unchanged.
- Scene serialisation adds a versioned contract (`job.version`); old kernels are addressed by
  slug, so the schema must stay backward compatible or bump the version and slug.
- Long Kaggle queue times are outside our control; the timeout + local fallback bounds the
  user's wait.
