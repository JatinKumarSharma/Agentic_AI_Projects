# Module map

Where each feature lives in the repository, with the key files and entry points. Paths are from the repository root. Line counts and route counts match the current code (2026-12-28: 85 API paths, 104 method routes, 825 tests).

## Repository layout

| Path | What it is |
|---|---|
| `src/pvse/` | Python engine package (installed editable with `pip install -e .`) |
| `tests/` | `unit/` (54 files), `integration/` (5 files), `schemas/` (1 file) — run with pytest |
| `renderer/` | Remotion 4.0.551 + React frame renderer for vector scenes (`SceneComposition.tsx`, `render-worker.ts`) |
| `pvse-studio/` | Electron + React Studio app (`src/main`, `src/preload`, `src/renderer`), packaging scripts, installer |
| `schemas/vsdl/` | VSDL JSON Schema and test corpus (`test-corpus/valid`, `test-corpus/invalid`) |
| `docs/` | This documentation set |
| `scripts/` | `start-local.sh/.ps1/.cmd`, `dev-setup.sh`, `install-desktop-shortcut.*`, `blind_compare.py`, `run-benchmark.py`, `migrate.py` |
| `docker/` | `Dockerfile.api`, `Dockerfile.renderer`, `Dockerfile.worker`, `docker-compose.yml` |
| `data/` | Default data root in a checkout (`runs/`, `build3d/`, `studio3d/`) |
| `assets/character/` | Character assets used by the character studio |
| `pipelines/`, `test_pipeline/`, `my_project/`, `myproject/` | Example pipeline/config folders |

## Engine packages (`src/pvse/`)

### `api/` — HTTP interface
- `main.py` creates the FastAPI app, middleware (host check, auth, rate limit, logging), error handlers and mounts all routers.
- `routes/` one module per area: `health.py`, `lines.py`/`line` API (`line/api.py`), `settings.py` (`/settings/video`), `vector_styles.py` (`/vector-styles`), `platforms.py`, `providers.py` (providers, setup, catalog, routing, model downloads), `storage.py`, `gpu.py` (`gpu/api.py`), `build3d.py`, `studio3d.py`, and the platform resources: `projects.py`, `sequences.py`, `scenes.py`, `shots.py`, `assets.py`, `versions.py`, `files.py`, `render_jobs.py`, `approvals.py`, `production.py`.
- `middleware/auth.py` — `PVSE_API_KEY` owner-key check, local mode loopback detection, constant-time compare.
- `middleware/rate_limit.py`, `middleware/logging.py`, `errors.py`, `deps.py`.

### `line/` — generic assembly-line runtime
- `models.py` — `RunRecord`, `StationRecord`, `Issue`, `Revision`; statuses `RunStatus = queued | running | awaiting_user | paused | done | failed`; `StationState = pending | running | passed | needs_review | failed | superseded`.
- `station.py` — `Station` contract (id, kind `assisted|deterministic`, `checkpoint`, `run`), typed questions, brief fields.
- `runner.py` — `LineRunner`: advance stations, cache passed artifacts, pause/resume, recovery of interrupted stations on start, approval/change/retry handling.
- `api.py` — registers lines (`vector`, `building`, `character`), exposed under `/api/v1/runs/*` and `/api/v1/lines`.
- `store.py` — run persistence under the data root (`runs/<run_id>/run.json` and station files).
- `gates.py` — rule gates; `providers.py` — LLM call plumbing per line; `probe.py` — ffprobe verification.

### `production/` — vector line and LLM boundary
- `vector_line.py` — vector `Line` definition and brief model (`VectorBrief`): plan → storyboard → vsdl → preview → render → verify, scene planning (`scene_count_for`), long-form segments (30 min), pause granularity (60 s), join with ffmpeg, verify with ffprobe. Limits: 8 s–3 h, 1080 scenes, 30 fps, 1 s minimum scene, 24 preview samples.
- `vector_styles.py` — 26 presets, scene kinds, per-style effect profiles, `resolve_scene_styles`, `scene_kind_for`.
- `vector_looks.py` — SVG background/title art per look (`clean`, `cosmic`, `glass`, `liquid`, `riso`, `action`, `isometric`, `clay`, `watercolor`, `paper`, `sketch`, `neon`, `retro`, `glitch`, `cel`).
- `vector_colony.py` — colony-backed scene/plan generation glue.
- `design.py` — scene layout, palettes, SVG layers for the storyboard station.
- `vsdl.py` — builds VSDL documents from scenes and effect props for the Remotion renderer.
- `models.py` — `SceneSpec`, `SceneStyleRule`, `Script`, `Aspect`, `StyleName`.
- `platforms.py` — 8 platform profiles, `recommend`, `apply_choice` (keeps durations inside the line's bounds).
- `video_settings.py` — resolution presets and custom validation; `resolve_dimensions` per aspect; read by the vector line and colony, pre-filled into Building Studio and 3D Studio.
- `providers.py` — 22 cloud provider presets, env detection, multi-key pool and failover, key verification, model discovery.
- `model_catalog.py`, `model_setup.py`, `model_router.py` — curated small-model catalog, setup/install checks and free/paid ordering, task-based routing (`TASK_CATALOG`, `score_model`, `select_for_task`, `RoutedLLM`, `routes.json`).
- `render.py` — Remotion worker orchestration (Node, browser executable, ffmpeg).
- `pipeline.py`, `scriptwriter.py`, `store.py`, `run_adapter.py` — legacy/classic production pipeline and run adapter.

### `build3d/` — Building Studio
- `planner.py` — `CATALOG` (form fields/defaults/bounds), `SERVICE_CATALOG` (13 services), `build_plan`, geometry checks, stage list and day ranges.
- `geometry.py` — element meshes and materials (`XRAY_KINDS`, colors).
- `models.py` — `BuildingBrief`, `Plan`, `StageSpec`, elements.
- `sun.py` — sun direction from facing/time/latitude.
- `line.py` — building production line (plan, stills, render, verify) with colony-assisted planning.
- `service.py` — project storage, render orchestration; `workers.py` — parallel frame workers.
- `world.py` — first-person walkthrough world from the finalized plan (`build_walkthrough`).
- `cli.py` — command-line plan/render helper.

### `studio3d/` — Character Studio
- `character.py`, `primitives.py`, `mesh.py`, `rig.py`, `skinning.py`, `pose.py` — character definition, box/capsule/ellipsoid/sphere/cylinder/cone meshes, skeleton and skinning.
- `animation.py` — `PRESET_NAMES = (idle, walk, run, wave, jump, nod, turn, dance)`, `make_preset`, `sample_pose`, `ease`.
- `camera.py` — `VIEWS = (front, three_quarter, side, back)` and camera matrices.
- `raster.py` — pure-Python software rasterizer with ground, convex-hull shadows and near-plane clipping.
- `gpu_raster.py` — PyTorch rasterizer selected by `PVSE_RENDER_DEVICE` (torch imported lazily).
- `parallel.py` — multi-process frame rendering (`PVSE_RENDER_WORKERS`), `renderer.py` (render still/animation, `PROFILES`), `encode.py` (ffmpeg), `gltf.py` (glTF export), `store.py`, `line.py` (plan, stills, render, verify), `material.py`, `math3d.py`, `paths.py`, `cli.py`.

### `scene3d/` — shared 3D scene runtime
- `scene.py` — `SceneNode` (mesh, visibility window, opacity keyframes, stage, rig), `Overlay` (text), scene graph.
- `camera.py`, `material.py`, `mesh.py`, `primitives.py`, `rig.py`, `math3d.py`, `renderer.py`, `text.py`, `timeline.py`, `encode.py` — shared camera, mesh, timeline, 5×7 bitmap text overlay and ffmpeg encoding used by Building Studio and 3D characters.

### `colony/` — multi-candidate generation layer
- `units.py` — plan units; `sampler.py` — `ColonySettings` and candidate sampling/critic voting/repair; `critics.py` — critic prompts and parsing; `rubrics.py` — scoring rubrics; `checks.py` — deterministic checks; `style.py`, `board.py`, `runner.py`, `eval.py` — board statistics, batch runs and the evaluation harness.

### `gpu/` — Kaggle GPU offload
- `config.py` — GPU settings (`local`/`auto`/`kaggle` modes, kernel slug), account and quota ledger files, `PVSE_KAGGLE_*` env overrides.
- `client.py` — Kaggle API client; `bundle.py` — builds the self-contained kernel bundle; `dispatcher.py` — upload/poll/download/verify with per-account quota failover and local fallback in `auto`; `worker.py`, `scene_job.py` — run a scene job on Kaggle; `api.py` — `/api/v1/gpu` routes.

### `renderer/` — renderer adapter abstraction
- `interface.py`, `registry.py`, `selection.py` — adapter contract and selection; `remotion/`, `blender/`, `manim/`, `rive/` adapters; `cache.py`, `external_base.py`. `plugins/renderers/` holds plugin adapters.

### `domain/` — platform domain logic
- `animation_styles.py` (motion building blocks behind the 26 presets), `animation_state_machine.py`, `approval_workflow.py`, `asset_studio.py`, `audio_narration.py`, `consistency_validator.py`, `models.py`, `scene_production.py`, `script_analyzer.py`, `storyboard_generator.py`, `storyboard_planner.py`, `visual_bible.py`, `registry/` (versioned assets, dependency graph), `vsdl/` (`validator.py`, `compiler.py`, `rules.py`), `cache/`.

### Platform scaffolding (from the original multi-service plan)
- `storage/` — SQLAlchemy models, `db.py`, repositories for projects/scenes/shots/assets/versions/approvals/render jobs; used by the platform resource routes.
- `core/` — services (project, approval, asset, render, sandbox, scene, storyboard); `queue/` — in-process and broker queue backends, workflows, activities; `codegen/generator.py`; `declarative/pipeline.py`; `sandbox/`; `observability/` (logging, metrics, tracing); `cli/main.py`.
- Top-level: `config.py`, `container.py`, `paths.py` (data root and settings file).

## Renderer (`renderer/`)

- `src/SceneComposition.tsx` — Remotion composition for one vector scene: SVG scene layers, text/captions, camera parallax, and the effect layer (glow/bloom, light sweep, vignette, grain, halftone, 12 fps line boil, depth-of-field blur, smear frames, expo/back/cubic easing).
- `src/Root.tsx`, `src/index.ts`, `src/props.ts`, `src/composition-template.tsx` — composition registration and props contract.
- `src/render-worker.ts` / `render-worker.js` — headless worker invoked by `production/render.py`; selects `headless-shell` chrome mode when the executable is a headless-shell binary.
- `src/render-entry.tsx` — entry point bundled by Remotion.

## Studio (`pvse-studio/`)

### Electron main (`src/main/`)
- `index.ts` — window creation, splash, SPA served from an ephemeral loopback HTTP server with `/api/*` proxy, auto-starts the engine via `runtime.ts` when `PVSE_ROOT` or the checkout is found.
- `runtime.ts` — finds Python/Node/ffmpeg (bundled `resources/engine` when packaged), picks a free port, passes `PVSE_NODE`, `PVSE_FFMPEG`, `REMOTION_BROWSER_EXECUTABLE`, `PVSE_DEFAULT_DATA_DIR`.
- `shell-config.ts`, `menu.ts` and related window helpers.

### UI (`src/renderer/`)
Routes in `App.tsx` / `Sidebar.tsx`: **Produce** (`/`), **Review Runs** (`/runs`, `/runs/:runId`), **Building Studio** (`/build3d`, `/build3d/:projectId/walk`), **3D Studio** (`/studio3d`), **Settings** (`/settings`), plus dashboard/projects pages.

- `pages/`: `RunPage.tsx` (Produce form, platform advice, animation styles dropdown, resolution control, active run with checkpoint cards, Pause/Resume), `ProductionPage.tsx` (Review Runs list), `Build3DPage.tsx`, `Build3DWalkthroughPage.tsx` (Three.js first-person world), `Studio3DPage.tsx`, `ModelsPage.tsx` (Settings tabs Everyday / Models & keys / Routing / GPU offload / Advanced), `DashboardPage.tsx`, `ProjectWizardPage.tsx`.
- `components/gates/GateModal.tsx`, `gateSections.tsx` — checkpoint review and change-request dialog.
- `components/models/`: `ResolutionPanel.tsx`, `StoragePanel.tsx`, `ModelCatalogPanel.tsx`, `ModelSetupModal.tsx`, `ModelQuestionCard.tsx`, `RoutingPanel.tsx`, `KeyBatchForm.tsx`.
- `components/layout/`: `Sidebar.tsx`, `MainLayout.tsx`, `TopBar.tsx`.
- `lib/api.ts` — typed client for every engine endpoint (`api.*`, `studio3dApi.*`), sends `X-API-Key` only when `VITE_PVSE_API_KEY` is set.
- `index.css` / `theme/ThemeContext.tsx` — warm paper/ink theme with golden-yellow primary (`45 93% 47%`, `#EAB308`), light and dark modes.

### Packaging (`pvse-studio/scripts/`, `packaging/`, `installer/`)
- `scripts/stage-engine.mjs [--platform win32|linux]` — builds `bundle/engine` from python-build-standalone 3.13.18, wheels in `packaging/engine-requirements.txt`, `src/pvse`, `schemas/`, `renderer/`, Node, ffmpeg, `chrome-headless-shell`; cache in `.bundle-cache/`.
- `scripts/build-windows-installer.mjs`, `patch-win-exe.mjs` (launcher icon/version resources without wine), `installer/installer.nsi`, `electron-builder.yml` (`extraResources: resources/engine`, `win.signAndEditExecutable=false`), `scripts/install-desktop-shortcut.*`.
- `npm run electron` / `npm run electron-dev` / `npm run type-check` / `npm run build`.

## Tests

- `tests/unit/` — 54 files covering line runtime, vector line/styles/looks, video settings, platforms, providers, model routing, colony, GPU remote/quota, build3d and walkthrough, studio3d, scene3d, renderer registry/adapters, storage paths, app icon, math proofs, long-form, pause/resume, parallel render, etc.
- `tests/integration/` — API health, video settings API, line API, build3d API, GPU routes (5 files).
- `tests/schemas/` — VSDL schema corpus (`tests/schemas/test_vsdl_corpus.py`) discovering `schemas/vsdl/test-corpus/{valid,invalid}`.
- `tests/unit/test_math_proofs.py` — the proof register in `docs/plan/math-proofs.md` (41 tests across the pure-computation core).
- Full run: `.venv/bin/python -m pytest tests/unit tests/integration tests/schemas` (coverage gate 90%, configured in `pyproject.toml`).
