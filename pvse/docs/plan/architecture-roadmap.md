# PVSE Architecture Roadmap — Current State and Target

Status: proposed, 2026-12-24. This is the tracking document for the overall architecture.
Tick rows in §7 and §8 as work lands; every phase maps to IDs (`P0`, `P1`, …) used in commits and tests.

## 1. Scope

PVSE is planned as **two content verticals over one engine**:

- **V1 — Vector Animation**: idea → script → storyboard → vector scenes → video. Exists.
- **V2 — 3D**: split into two sub-verticals that share one 3D scene runtime:
  - **V2A — 3D Character Studio**: build a character or object part by part, rig it, animate it, render it. Exists (v1).
  - **V2B — Building Studio** (name proposed): a user describes a plot and a house (floors, structure), and the system renders a staged construction video — excavation, footings, columns, beams, slabs, walls/brickwork, plaster, finishing — floor by floor.

This document records what is built today, the target architecture, the gaps, the delivery
phases, and the risks. Two decisions are written as ADRs:

- `docs/adr/0006-verticals-over-shared-engine.md` — how verticals sit on one engine.
- `docs/adr/0007-building-studio-render-backend.md` — how V2B is structured and what renders it.
- `docs/adr/0008-assembly-line-pipeline.md` — the assembly line every vertical runs on:
  stations, automatic checks, user checkpoints, planner + parameter catalog, LLM contract.
- `docs/adr/0009-kaggle-gpu-render-offload.md` — rendering 3D videos on Kaggle's free GPU
  (30 h/week) from a GPU-less PC: torch rasterizer, kernel bundle, quota, fallback.

## 2. Requirements and constraints (assumed where the request left a value open)

| Concern | Value used in this plan | Source |
|---|---|---|
| Users | One user (the owner), local-first for ~2–3 months, then a paid web service | user |
| Deployment | Local Windows machine now; cloud later | current setup |
| Hardware | CPU only assumed; no step may depend on a GPU being present | this machine |
| Paid tools | None, except an LLM the user explicitly connects behind authentication | user instruction; already enforced in `src/pvse/production/providers.py` and `src/pvse/api/routes/providers.py` |
| Output formats | MP4 (H.264/YUV420P), PNG stills, glTF | existing code |
| Video length | V1: shorts to 1–3 h; V2A: clips of seconds to minutes; V2B: explainer videos of about 1–5 min | user |
| Resolution | 640×360 preview, 1280×720 HD; 1920×1080 later | existing render profiles |
| Consistency | Project state is files under `data/<vertical>/<project_id>/`; renders are asynchronous jobs; no cross-job transactions needed | existing stores |
| Cost | Render cost is CPU time on the local machine; no paid render API | constraint |
| Compliance | None stated beyond the no-paid-tools rule | — |

**Decision from these constraints:** V2B must run with the stack already in the repo (Python
stdlib, ffmpeg, existing rasterizer). Anything that needs installation (Blender, three.js npm
packages) is a later, separately approved upgrade behind the same interface.

## 3. Architecture as it stands

### 3.0 Latest architecture (verified in the code, 2026-12-28)

The plan below (§4–§9) was written on 2026-12-24 and its phases L0–L5 and P0–P5 are now built.
This section is the current picture; §3.1–§3.4 are kept as the starting baseline for history.
Update this section and the tracker in §7 when a container or boundary changes.

```mermaid
flowchart TB
  owner["Owner on Windows PC (no GPU)"]

  subgraph desktop["PVSE Studio desktop app (pvse-studio)"]
    electron["Electron main<br/>src/main: loopback static server + /api proxy + engine spawn"]
    renderer["React renderer<br/>Produce / Building Studio / Review Runs / 3D Studio / Settings"]
    walk["Build3DWalkthroughPage<br/>Three.js first-person viewer"]
    renderer --- walk
    electron --> renderer
  end

  subgraph engine["PVSE engine (FastAPI :8000, PVSE_API_PORT; src/pvse/api)"]
    routes["Routers: platform projects/sequences/scenes/shots/assets/versions/files/<br/>productions, line runs, studio3d, build3d, gpu, providers,<br/>platforms, storage, health"]
    auth["Auth: optional PVSE_API_KEY; loopback owner in local mode"]
    routes --- auth
  end

  subgraph lines["Assembly lines (src/pvse/line)"]
    station["Station contract: check / repair / approve gates<br/>runner, gates, store, providers, probe"]
  end

  subgraph colony["Colony layer (src/pvse/colony)"]
    units["Checkable units x samples + critics + shared board<br/>board, checks, critics, sampler, runner, style, eval"]
  end

  subgraph verticals["Verticals"]
    vector["production/: vector line<br/>Remotion worker, segmented long-form"]
    studio3d["studio3d/: character<br/>rig, presets, glTF, GPU raster"]
    build3d["build3d/: building<br/>planner, geometry, world.py walkthrough data"]
    scene3d["scene3d/: shared scene, camera, raster, encode"]
  end

  subgraph models["LLM boundary (src/pvse/production)"]
    pool["providers.py key pool + env detection<br/>model_catalog.py, model_router.py, model_setup.py"]
  end

  subgraph gpu["Kaggle GPU offload (src/pvse/gpu)"]
    dispatcher["dispatcher.py, config.py multi-account ledger<br/>bundle.py kernel, worker, scene_job"]
  end

  subgraph data["Data root (paths.py: PVSE_DATA_DIR > settings > <repo>/data)"]
    roots[("runs/, build3d/, studio3d/, productions/, gpu/")]
  end

  owner --> electron
  renderer -->|"/api/*"| electron --> routes
  routes --> lines --> colony
  lines --> vector
  lines --> studio3d
  lines --> build3d
  vector --> scene3d
  studio3d --> scene3d
  build3d --> scene3d
  lines --> models
  studio3d --> gpu
  build3d --> gpu
  routes --> data
  routes --> gpu
```

Containers and boundaries as of this date:

| Container | Where | Responsibility |
|---|---|---|
| Desktop shell | `pvse-studio/src/main/` | Serves the built renderer on an ephemeral loopback port, proxies `/api/*` to the engine, spawns the bundled Python engine (`resources/engine` in the installer) |
| Studio UI | `pvse-studio/src/renderer/` | Routes: `/` Produce, `/build3d`, `/build3d/:projectId/walk`, `/runs`, `/runs/:runId`, `/studio3d`, `/settings`, `/models`. Sidebar: Produce, Building Studio, Review Runs, 3D Studio, Settings |
| Engine API | `src/pvse/api/` | One FastAPI app; platform CRUD routers plus `productions`, `providers`, `studio3d`, `build3d`, `gpu`, `storage`, `platforms`, `health`; owner key optional, loopback owner in local mode |
| Line runtime | `src/pvse/line/` | Stations with checks, repair loop, approval gates, checkpoint versions, resumable runs, provider calls and schema probe |
| Colony layer | `src/pvse/colony/` | Splits the model station into small checkable units, samples candidates, runs background critic votes, keeps a per-run board; wired into vector, building and character plan stations (`vector_colony.py`, `build3d/line.py`, `studio3d/line.py`) |
| Verticals | `src/pvse/production/`, `build3d/`, `studio3d/`, `scene3d/` | Vector (Remotion, segmented for long films), building (planner + stage video + walkthrough world data), character; all 3D share `scene3d` |
| LLM boundary | `src/pvse/production/` | Env-var key discovery, multiple keys per provider with failover, curated small-model catalogue, task-based routing, first-run setup questions |
| GPU offload | `src/pvse/gpu/` | Multi-account Kaggle credentials, weekly quota ledger, kernel bundle, dispatcher with local CPU fallback |
| Storage | `src/pvse/paths.py`, `api/routes/storage.py` | One selectable data root; folders `runs/`, `build3d/`, `studio3d/`, `productions/`, `gpu/` |
| Vector styles and looks | `src/pvse/production/vector_styles.py`, `vector_looks.py`, `vsdl.py`, `renderer/src/SceneComposition.tsx` | 26 presets, 6 scene kinds and rule resolution, per-style effect profiles (bloom, light sweep, vignette, grain, halftone, 12 fps boil, 2.5D parallax + DOF, smear, easing), SVG background art per look; `GET /api/v1/vector-styles` |
| Video resolution | `src/pvse/production/video_settings.py`, `api/routes/settings.py`, `components/models/ResolutionPanel.tsx` | Saved in `~/.pvse/settings.json` (`video`); presets 480p–2160p or even custom 240–4320; read by vector, building and character renders; `GET/PUT /api/v1/settings/video` |
| Run controls | `src/pvse/line/runner.py`, `line/api.py`, `RunPage.tsx` | Pause/resume (`/runs/{id}/pause`, `/resume`) at 60 s chunk granularity for outputs > 1 min, persisted across restarts; segmented 30-minute vector long-form up to 3 h; regenerate, retry, decide |
| Studio UI state | `pvse-studio/src/renderer/pages/*`, `components/models/*`, `index.css` | Produce (style dropdown, platform advice, resolution), Building Studio + Three.js walkthrough, Review Runs, 3D Studio, Settings tabs Everyday / Models & keys / Routing / GPU offload / Advanced; golden-yellow theme (`#EAB308`, `--primary: 45 93% 47%`) |

Current totals (2026-12-29): **86 API paths / 105 method routes**, **832 tests passed**, coverage **90.58%** (90% gate), `mypy --strict src/pvse` clean, Studio `npm run type-check` clean. Documentation index: `docs/README.md`; detailed guides in `docs/guides/`, reference in `docs/reference/`, runtime explanation in `docs/explanation/how-runs-work.md`, endpoint index in `docs/api/openapi.yaml`.

Boundaries that must hold:

- Domain rules live in the engine packages; the renderer only renders API data and form state.
- The 3D verticals never call `raster`/`encode` directly; they build a `Scene` and use `scene3d`.
- The walkthrough world (`build3d/world.py`) is derived from the finalized plan and is read-only;
  it only follows `scene3d` as far as reusing the same plan data, never the other way.
- Secrets (provider keys, Kaggle tokens) stay in engine-side settings files (mode 600) or env
  vars; API responses mask them.

### 3.1 Baseline context (2026-12-24, start of this plan)

```mermaid
flowchart LR
  user([Creator]) -->|"browser :3000 or Electron"| studio["pvse-studio<br/>React shell, 3 routes"]
  studio -->|"HTTP + X-API-Key :8001"| api["pvse engine API<br/>FastAPI /api/v1"]
  api --> prod["production pipeline<br/>idea → script → storyboard → VSDL"]
  prod -->|"text generation"| llm[("local Ollama, or<br/>auth-gated cloud LLM")]
  prod -->|"render props"| remotion["renderer/<br/>Remotion worker (Node)"]
  remotion --> mp4a[("MP4 vector scenes")]
  api --> s3d["studio3d<br/>character → rig → clip"]
  s3d --> raster["software rasterizer<br/>pure Python, flat-shaded"]
  raster -->|"PNG frames"| ffmpeg["ffmpeg"]
  ffmpeg --> mp4b[("MP4 / stills 3D")]
  api --> db[("SQLite data/pvse.db")]
  api --> files[("data/productions,<br/>data/studio3d")]
  api --> platform["platform routes<br/>projects, scenes, shots,<br/>assets, render-jobs"]
  platform -.-> db
```

### 3.2 Containers

| Container | Code | Role | State |
|---|---|---|---|
| Studio UI | `pvse-studio/src/renderer/` | React + Vite + Tailwind shell; routes `/`, `/production/:id`, `/studio3d` (`App.tsx:15-18`); Electron main in `pvse-studio/src/main` | Working; `ProjectWizardPage.tsx` exists but is not routed |
| Engine API | `src/pvse/api/` | FastAPI on :8001. Optional owner-key auth (`PVSE_API_KEY`, `middleware/auth.py`; with no key, loopback is the local owner and remote callers get 401), vertical routers (`routes/productions.py` 6 routes, `routes/studio3d.py` 18 routes, `routes/providers.py` 3 routes) plus platform routers (`projects`, `scenes`, `shots`, `sequences`, `assets`, `render_jobs`, `approvals`, `versions`, `files`, `health`) | Working |
| V1 production | `src/pvse/production/` | `pipeline.py` (idea → script → storyboard SVG → VSDL → props → MP4), `providers.py` (LLM gate), `render.py` (spawns `renderer/dist/render-worker.js`), `store.py` | Working end to end |
| Remotion renderer | `renderer/src/` | `render-worker.ts`, `SceneComposition.tsx`, `Root.tsx`; compiles VSDL props into vector frames | Working |
| V2A studio3d | `src/pvse/studio3d/` (17 modules) | `primitives`, `character` (`CharacterBuilder`), `skeleton`, `pose`, `skinning`, `animation` (keyframe presets), `camera`, `raster`, `png`, `renderer`, `gltf`, `store`, `service` (`Studio3DService`), `cli` | Working for single-character scenes |
| Renderer adapters | `src/pvse/renderer/` | `RendererRegistry`; Remotion adapter is the one used; Blender/Manim/Rive adapters are shells — the Blender path is hardcoded to a temp folder that does not exist, and no `blender` is on PATH | Partial |
| Platform scaffolding | `src/pvse/core`, `domain`, `storage`, `queue`, `codegen`, `declarative`, `plugins`, `cli` | Generic project/scene/asset/render-job domain models, VSDL schema, SQLAlchemy storage, in-process/Celery/Temporal queue, codegen and plugin scaffolds from `MASTER_PLAN.md` | Present; **the UI and V1/V2A flows do not route through most of it** |
| Legacy UI | `pvse-ui/` | Earlier Electron shell, referenced by nothing else | Inactive |
| Data | `data/productions/<id>/`, `data/studio3d/<id>/`, `data/pvse.db` | File-based project stores; demo output in `data/studio3d/demo/` | Works |

### 3.3 What each vertical does today

**V1 vector** (`src/pvse/production/pipeline.py`): `ProductionRequest` → script (LLM or template)
→ scenes → SVG preview per scene → VSDL (`vsdl.py:build_vsdl`, `compile_to_props`) → Remotion
worker → MP4. Progress is reported through the production store and the UI page polls it.

**V2A character** (`src/pvse/studio3d/`):
- Build: `CharacterDef` is a list of parts (ellipsoid, capsule, box, cylinder, cone) with
  materials; `CharacterBuilder` adds/removes/mirrors parts; a default humanoid template exists.
- Move: skeleton + forward kinematics + linear-blend skinning; `AnimationClip` tracks keyframes
  per bone; presets in `animation.py:make_preset`.
- Render: `renderer.py:render_still` and `render_animation` assemble **one** character mesh,
  rasterize each frame with `raster.py:render_scene` (z-buffered, flat-shaded, one directional
  light), write PNG frames, and mux with ffmpeg. Profiles: draft 480×270@12, preview 640×360@24,
  hd 1280×720@24 (`renderer.py:26-30`).
- Export: glTF (`gltf.py`). Storage: `data/studio3d/<project>/`. API: `/api/v1/studio3d` (18 routes).

**Limits of V2A that matter for V2B** (read from the code, not guessed):
- A render takes **one `CharacterDef`**; there is no scene of multiple independent objects.
- The camera is fixed per render (one of `front`, `three_quarter`, `side`, `back` from
  `camera.py`) — no camera motion track.
- No ground, no shadows, no transparency, no text or labels anywhere in `studio3d/`.
- Visibility is per frame of one skinned mesh — no staged visibility of parts over time.

**Measured rasterizer speed** (this machine, 20 cores, pure Python, 6-face boxes, 1280×720):

| Boxes | Faces | 640×360 | 1280×720 |
|---|---|---|---|
| 27 | 162 | 0.00 s/frame | 0.01 s/frame |
| 300 | 1,800 | 0.05 s/frame | 0.16 s/frame |
| 800 | 4,800 | 0.11 s/frame | 0.34 s/frame |

At 0.16–0.34 s/frame, a 60 s clip at 24 fps (1,440 frames) is about 4–8 minutes of CPU.
That is workable in a background job, and it is the basis of the renderer choice in ADR 0007.

### 3.4 Tests and checks at last run

`PYTHONPATH=src .venv/Scripts/python.exe -m pytest tests/unit tests/integration` — 280 passed,
2 skipped, coverage 93.51% (gate 90%). Studio type checks (`npm run type-check`) pass.
(These are the last recorded runs; no code changed in this planning task.)

## 4. Target architecture

### 4.1 Principles

1. **One engine, many verticals.** All three content types live in the same Python engine and the
   same API process. A vertical is a domain package that owns its input model, planner, scene
   builder, storage root and API router. It does not import another vertical.
2. **One shared 3D runtime.** Geometry, camera, timeline, rasterizing, text overlay and encoding
   are shared by V2A and V2B in a new package `src/pvse/scene3d/`. `studio3d` and `build3d` only
   *produce* a `Scene`; `scene3d` renders it.
3. **Renderers behind a port.** `SceneRenderer` is an interface. The software rasterizer is the
   first backend; a three.js/Remotion backend and a Blender backend can be added without touching
   the verticals (ADR 0007).
4. **One render-job shape.** Every vertical reports `{id, status, progress, stage, output_path,
   error}` and supports status, cancel and file download. V2B uses this from day one; V1 and V2A
   are migrated only if and when it is cheap.
5. **LLM is an optional assistant, never a dependency.** Text features work without a model
   (deterministic templates/forms). An LLM is used only when the user has a local Ollama or has
   connected a key behind auth (`pvse/api/routes/providers.py`).
6. **One UI shell, one page per vertical.** The home screen asks what to make; each vertical has
   a single form-first page (plain language, defaults pre-filled) and a result view.
7. **Every vertical runs as an assembly line** (ADR 0008): typed stations in a fixed order,
   an automatic gate after each, a planner with questions before the work, and user checkpoints
   at major stages only. The LLM is a replaceable worker behind schema + rules + repair +
   mandatory fallback; it never gates the line.

### 4.2 Target containers

```mermaid
flowchart TB
  user([Creator]) --> studio["pvse-studio<br/>Home → Vector · Character · Building"]
  studio -->|"X-API-Key"| api["engine API /api/v1<br/>auth · vertical routers · render jobs"]
  api --> v1["production (V1)<br/>idea → script → storyboard → VSDL"]
  api --> v2a["studio3d (V2A)<br/>parts → rig → clip"]
  api --> v2b["build3d (V2B)<br/>spec → plan → schedule"]
  v1 --> remotion["Remotion renderer (existing)"]
  remotion --> out1[("MP4 vector")]
  v2a -->|"CharacterScene"| scene3d["scene3d shared runtime<br/>Scene · nodes · camera track · timeline · overlay"]
  v2b -->|"BuildingScene"| scene3d
  scene3d --> sw["software raster backend (v1)"]
  sw --> enc["ffmpeg encode"]
  enc --> out2[("MP4 / stills 3D")]
  scene3d -. "later" .-> three["three.js in Remotion backend"]
  scene3d -. "later" .-> blender["Blender headless backend"]
  v2b --> gltf["glTF export (existing gltf.py)"]
  api --> store[("data/productions<br/>data/studio3d<br/>data/build3d")]
  api --> llm["LLM boundary<br/>local Ollama | user-connected key"]
```

### 4.3 Package boundaries

| Package | Owns | Must not |
|---|---|---|
| `src/pvse/scene3d/` (new) | `math3d`, `mesh`, `material`, `primitives`, `camera` (+ camera track), `raster`, `png`, `text`, `scene` (`Scene`, `SceneNode`, `Timeline`, `Overlay`), `encode` (ffmpeg mux), `SceneRenderer` protocol | Know about characters, buildings, scripts or HTTP |
| `src/pvse/studio3d/` (existing) | Character model, builder, rig, skinning, animation presets, character store/service/CLI; converts a character + clip into a `Scene` | Know about buildings |
| `src/pvse/build3d/` (new) | `BuildingSpec`, planner, schedule, element generators, building store/service/CLI; converts a building + schedule into a `Scene` per shot | Know about characters; call `raster` directly |
| `src/pvse/production/` (existing) | Script, storyboard, VSDL, Remotion props | Change |
| `src/pvse/api/routes/build3d.py` (new) | `/api/v1/build3d` endpoints | Contain domain logic |
| `pvse-studio/src/renderer/pages/Build3DPage.tsx` (new) | Form, stage preview, progress, results | Hold domain rules (they live in the engine) |

`scene3d` starts as an extraction: the character-specific `render_still`/`render_animation` keep
their signatures and delegate to `scene3d`, so existing tests and the `/api/v1/studio3d` contract
stay unchanged.

### 4.4 The shared `Scene` model (contract for both 3D verticals)

```
Scene
  name, fps, duration_s, background
  nodes: [ SceneNode ]
  camera: CameraTrack            # keyframes: t, position, target, fov_deg, ease
  overlays: [ Overlay ]          # title, subtitle, corner label (e.g. "Day 14"), progress bar
  stages: [ StageWindow ]        # optional: id, label, start_s, end_s (for labels/timeline UI)

SceneNode
  id, kind ("column" | "wall" | "part" | ...), tags
  mesh                       # or a reference to a built mesh shared by many nodes (e.g. a brick)
  material
  visible: [ [t, on|off] ]   # step function; default on from t=0
  opacity: [ [t, alpha] ]    # for ghosting earlier stages
  transform: keyframes (optional)

Evaluating a Scene at time t gives: visible nodes + their materials/transforms, the camera
pose, and the active overlays. A SceneRenderer consumes that and nothing else.

### 4.5 The assembly line (ADR 0008) — how every vertical runs

Today V1 is a straight chain (`production/pipeline.py:68-125`) and V2A is an editor with
render buttons; there is no plan, gate, checkpoint or resume. Target:

```mermaid
flowchart LR
  brief["Brief<br/>form, defaults"] --> planner["Planner + questions<br/>parameter catalog"]
  planner --> spec["Spec / Plan<br/>typed artifact"]
  spec -->|"★ checkpoint"| design["Design<br/>script · parts · geometry"]
  design -->|"★ checkpoint"| build["Build<br/>SVG scenes · mesh · scene+schedule"]
  build -->|"★ checkpoint"| render["Render<br/>MP4"]
  render --> verify["Verify<br/>probe + sample frames"]
  spec -.->|"auto gate"| g{{check()}}
  design -.-> g
  build -.-> g
  verify --- done[("approved output")]
```

- **Station** = one unit of pipeline work (plan, design, build, render, verify), with a typed
  input/output model, `check()` rules, `preview()` and `checkpoint: bool`. Stations read only
  typed artifacts, never earlier chat text.
- **Worker contract** (ADR 0008 §2): assisted stations send one job, one JSON schema, ≤ 2
  repair attempts with the issue list, then a mandatory deterministic fallback flagged
  `source="fallback"`. `generate_script`'s silent template swap (`scriptwriter.py:217-227`)
  is replaced by this explicit, checked path.
- **Content stages are data.** "Excavation", "floor 2 columns" etc. are produced by the
  building planner and rendered by the same `design → build → render` stations; they are not
  extra pipeline code.
- **Checkpoints** only at major stages (plan approved, design approved, before the long
  render); a change note re-runs from that station and supersedes later artifacts.
- **Store:** `data/runs/<run_id>/` with `run.json` and per-station `input.json`,
  `output.json`, `checks.json`, previews. Resume from the last passed station after a crash.
- **API/UI:** `/api/v1/runs` (create, state, answers, decision, rerun, artifact/preview,
  cancel) and one generic `RunPage`; the vertical pages become its brief form.

Station lists and the building parameter catalog (brick 190×90×90 + 10 mm mortar, walls
230/115 mm, course fit, openings, lintel, plaster, finishes, layers of questions) are in
ADR 0008 §4 and §7.
```

## 5. V2B — Building Studio design

### 5.1 User flow

1. The run starts on the building line (ADR 0008): a short **brief** (what to build, plot
   width × depth, number of floors default 5, floor height 3.0 m, structure preset "RCC frame,
   isolated footings"), then **question layers** with defaults — layer 1 structure (bay grid,
   column/footing/beam sizes), layer 2 envelope (brick 190×90×90 + 10 mm mortar or
   230×110×75, wall thickness 230/115 mm, doors/windows), layer 3 finishes (plaster, paint,
   floor, roof), layer 4 presentation (length, 720p/1080p, camera style, labels). A sentence
   may pre-fill a layer with an LLM; the user confirms every value — never a silent generation.
2. The engine builds the **plan**: column grid from bay counts (default 4 bays × 3 bays → 5 × 4
   = 20 column lines), footing, column, beam, slab and wall layout, floor by floor.
3. The engine builds the **schedule**: an ordered list of stages with durations in days.
4. **Checkpoint — plan:** the user sees the resolved plan and stage list; approve, or change
   with a note; the planner re-runs and later artifacts are superseded.
5. **Checkpoint — stage stills:** one preview still per stage; approve to continue.
   **Checkpoint — contact sheet:** before the long render.
6. The render station produces the MP4 and the verify station probes it; the page shows
   progress, then the video.

### 5.2 Domain model (`src/pvse/build3d/models.py`, proposed)

- `BuildingSpec` — dimensions and choices: plot, orientation, floors, floor height, bay counts
  and grid sizes, column size, beam depth, slab thickness, foundation type and depth, wall
  thickness and material, finishes, roof type, camera style.
- `ConstructionPlan` — the resolved geometry description: grids (x and z column-line
  coordinates), floors (elevations), and `Element`s (`id`, `kind`, `floor`, `footprint`, `z
  range`, `material`, `stage_id`). Deterministic pure function of `BuildingSpec`.
- `Stage` — `id`, `name`, `floor`, `depends_on`, `duration_days`, `element_ids`, `camera_hint`,
  `detail` (`stage` | `floor` | `course` | `brick`).
- `ConstructionSchedule` — ordered stages + cumulative days; used for labels ("Day 12") and for
  mapping stages to video time windows.

### 5.3 Default stage sequence (RCC frame, N floors)

| # | Stage | What is built on screen |
|---|---|---|
| 1 | Site setup | Plot outline, pegs and layout lines on the ground |
| 2 | Excavation | Pit opens at each footing/beam line (soil boxes removed downwards) |
| 3 | PCC | Thin concrete bed at the bottom of each pit |
| 4 | Footings | Footing blocks placed on the beds, then column starters rise to plinth |
| 5 | Plinth beam | Beam grid connecting the columns at ground level |
| 6 | Backfill + ground slab | Soil fills back; ground floor slab laid |
| 7 | Floor f (repeat 1..N) | Columns rise → beams span the grid → slab closes the floor → walls built by courses with door/window openings → lintel band |
| 8 | Staircase (optional) | Per-floor stair flights as slabs rise |
| 9 | Plaster | Thin layer grows over wall faces, floor by floor |
| 10 | Finishing (optional) | Paint colour, floor finish, door/window frames |
| 11 | Roof | Parapet, terrace slab finish, overhead tank (optional) |
| 12 | Final reveal | Camera orbit around the finished house, stage labels off |

Each stage maps to a time window; within a stage, elements appear in construction order (e.g.
footings row by row, walls course by course), and the label overlay shows stage name + day.

### 5.4 Geometry generation and face budget

Every element is a box or a small set of boxes (a wall with an opening is 1–3 boxes; a stair
flight is a run of small boxes). Generators are pure functions `Element → list[SceneNode]`.

| Detail level | What moves | Boxes per floor (20-column grid) | Faces, all 5 floors |
|---|---|---|---|
| `stage` | whole stage appears | ~40 | ~1,200 |
| `floor` | floor group appears | ~45 | ~1,350 |
| `course` (default) | wall built in ~0.5 m bands | ~40 + 6·15 = ~130 | ~4,000 |
| `brick` (close-up only) | individual bricks (0.2 m² each) | ~2,500 | ~75,000 — not usable in the software rasterizer |

At the measured ~0.07 ms per face, keep visible faces under about 5,000 per frame to stay under
~0.4 s/frame at 720p. Default is `course`; `brick` is reserved for a future close-up backend.

### 5.5 Overlays

The rasterizer has no text and Pillow is not installed. `scene3d/text.py` will carry a built-in
8×8 bitmap font (ASCII) drawn into the RGB buffer at integer scale, used for the stage title,
day counter and optional corner label. No new dependency. Labels are part of `Scene.overlays`.

### 5.6 Storage and API

- Data root: `data/build3d/<project_id>/` with `project.json` (spec, schedule), `renders/<id>/`
  (`render.json`, `video.mp4`, `stills/`), `exports/` (glTF per stage, optional).
- API (15 routes or fewer): project CRUD; `POST /api/v1/build3d/projects/{id}/plan` (spec →
  plan + schedule, no render); `POST …/renders` (start job); `GET …/renders/{rid}` (status,
  progress); `GET …/renders/{rid}/file`; `DELETE …/renders/{rid}` (cancel); `POST …/exports`.
- One background thread per render (same pattern as `studio3d/service.py:render_async`), with
  progress and cancel callbacks.

## 6. Renderer choice (summary; full comparison in ADR 0007)

| Option | Quality | Cost to adopt | Fits no-paid rule | Verdict |
|---|---|---|---|---|
| A. Extend the in-repo software rasterizer to a multi-object scene | Flat-shaded, stylized, crisp; no shadows | None (code exists) | Yes | **Chosen for v1** |
| B. Blender headless | Real lighting, shadows, materials | Blender install + approval; Cycles CPU is slow for thousands of frames; second scene format | Free, but not installed | Upgrade path for an exporter/distributor |
| C. three.js inside Remotion (headless Chromium) | Good lighting; HTML overlays free | npm install (three, @remotion/three); SwiftShader speed unknown | Yes | Upgrade path if the Phase 0 spike fails |
| D. Project 3D faces to SVG and reuse the Remotion vector path | Clean vector look; overlays free | Depth sorting of thousands of polygons is fragile | Yes | Rejected |

## 7. Where we are vs where we have to go — tracker

Status: **Done** = works today; **Partial** = partly there or not proven at the required scale;
**New** = does not exist. "Evidence" is the file to read.

| ID | Capability | Evidence today | Status | Target |
|---|---|---|---|---|
| T1 | Vector: idea → script → SVG scenes → MP4 | `src/pvse/production/pipeline.py`, `render.py` | Done | — |
| T2 | Vector: progress and previews in the UI | `pvse-studio/src/renderer/pages/ProductionPage.tsx` | Done | — |
| T3 | Vector: 5–15 min episodes and 1–3 h movies | `src/pvse/production/vector_line.py` (`MAX_DURATION_SECONDS = 10800`, `MAX_SCENES = 1080`, auto 4 s per scene up to 8 then 10 s, 30-minute render segments joined with ffmpeg, 24-scene preview/contact-sheet samples); `src/pvse/production/vector_colony.py` (`build_sectioned_plan`: 12-beat outline sections, 6-scene batches above 36 scenes); `renderer/src/render-worker.ts` (frame ranges); `tests/unit/test_long_form.py`; 3 h plan (1080 scenes, 271 units) passes colony gates with the scripted model; real 16 s render with 6 s segments passed verify (16.0 s, 1920×1080, 480 frames); real 180 s render with 4 × 45 s segments and real 360 s (6 min) render with 4 × 90 s segments, both joined by ffmpeg, passed verify (180.0 s / 360.0 s, 1920×1080, 30 fps, clean ffmpeg decode, only video.mp4 left in output) | Done (no full 1–3 h render was run end to end: a 12-minute attempt at 2 fps was cut off by this sandbox's 20-minute per-command limit; the 15-min/35-scene real run took 6.6 min on CPU, so 3 h is an overnight render on the user's own PC) | P5 |
| T4 | 3D: parts → assembled character, rig, presets, MP4/still/glTF | `src/pvse/studio3d/*`, 18 API routes | Done | — |
| T5 | 3D: scene of many objects with staged visibility | `src/pvse/scene3d/scene.py` (`Scene`, `SceneNode`, `visible_from`/`stage`) | Done | P1 |
| T6 | 3D: camera motion (orbit, crane, dolly) | `src/pvse/scene3d/camera.py` (`orbit_camera`, `CameraTrack`) | Done | P1 |
| T7 | 3D: ground, shadows, transparency | `src/pvse/studio3d/raster.py` (`with_ground`: tiled ground plane + per-node convex-hull shadows projected along the light; near-plane clipping), `Ground` in `src/pvse/scene3d/scene.py`, enabled for building scenes and character renders | Done | — |
| T8 | 3D: text/labels/day counter on frames | `src/pvse/scene3d/text.py` (5x7 bitmap font, `Overlay`) | Done | P1 |
| T9 | 3D: bigger scene speed (5,000+ faces at 720p) | bench in §3.3: 0.16 s @ 1,800 faces, 0.34 s @ 4,800; 5-storey 1,276 elements final frame: 1.14 s at 640×360 (0.59 s without ground), 2.97 s at 1280×720, 5.97 s at 1920×1080; building line offers `preview`/`hd`/`fullhd` (`BuildingBrief.resolution`, question "Video resolution"); frames render across CPU cores (`src/pvse/studio3d/parallel.py`, default `min(8, cores)`, override `PVSE_RENDER_WORKERS`): 5-storey 24 s at 1920×1080 took 6 min 19 s on 8 workers (single-core estimate ~57 min) | Partial (no faster backend; 1080p now ~6 min on 8 cores) | P5 render backend |
| T10 | Building: spec, plan, schedule model | `src/pvse/build3d/models.py`, `planner.py` | Done | P2 |
| T11 | Building: geometry generators (foundation → finishes) | `src/pvse/build3d/geometry.py` (`build_scene`) | Done | P2 |
| T12 | Building: staged render to MP4 | `src/pvse/build3d/geometry.py` (`render_plan_video`), `src/pvse/scene3d/renderer.py` | Done (default 5-storey plan: 1,276 elements, 576 frames, rendered via `/api/v1/runs` on 2026-12-25: 24 s MP4 at 640×360 in 7.3 min end to end; fullhd 1920×1080 in 6 min 19 s of render+verify on 8 workers; verify passed; sampled average 0.63 s/frame with ground + shadows) | P3 |
| T13 | Building: API and CLI | `src/pvse/build3d/cli.py`, `src/pvse/api/routes/build3d.py` | Done | P2–P3 |
| T14 | Building: UI page (form → stage preview → video) | `pvse-studio/src/renderer/pages/Build3DPage.tsx`, route `/build3d` | Done (form → plan → stills checked in browser; video render exercised by API test only) | P4 |
| T15 | One render-job shape across verticals | production job and studio3d render job differ | Partial | P3 (V2B uses it) |
| T16 | LLM gate: cloud only when authenticated and connected | `providers.py`, `routes/providers.py`, `middleware/auth.py` | Done | — |
| T17 | Studio shell: Home, Vector, Character, Building pages | `App.tsx`, `Sidebar.tsx`, 4 pages | Done | — |
| T18 | Studio shell: old wizard and `pvse-ui` dead weight | `ProjectWizardPage.tsx` unrouted; `pvse-ui/` unused | Partial | P4 cleanup |
| T19 | Platform domain (VSDL models, platform routes, queue, codegen) used by the studio | present but not on the V1/V2A request path; platform routes (`projects`, `sequences`, `scenes`, `shots`, `assets`, `versions`, `files`, `render_jobs`, `approvals`) now wired to the core services via `src/pvse/api/deps.py` and exercised in `tests/unit/test_platform_api.py` | Partial (routes live; verticals still use the line runtime) | Leave until a concrete need (P5) |
| T20 | Tests and coverage | 825 collected, full run passed at 90.57% coverage (`tests/unit tests/integration tests/schemas`, 2026-12-28), including `tests/unit/test_platform_api.py` for the wired platform routes | Done | each phase adds tests |
| T32 | Kaggle GPU render offload (ADR 0009) | `src/pvse/gpu/` (`config` with per-account ledger, `client`, `scene_job`, `bundle`, `worker`, `dispatcher`, `api`), `src/pvse/studio3d/gpu_raster.py`, `/api/v1/gpu/*`, GPU card on `/models` | Done (unit + fake Kaggle server; live Kaggle run not verified here) | P5 |
| T21 | Line runtime: station contract, checks, artifacts, resume | `src/pvse/line/station.py`, `runner.py`, `store.py`, `api.py` (`/api/v1/runs`) | Done | L1 |
| T22 | Gates: automatic checks + user checkpoints + revisions | `src/pvse/line/gates.py`, `runner.py` (`decide`/`retry`), `revisions/` in store; platform approvals router wired to `ApprovalService` (2026-12-28) | Partial | L1–L2 |
| T23 | LLM contract: one-job schema, repair, flagged fallback | `src/pvse/line/providers.py`, `production/vector_line.py` (plan station) | Done | L1 |
| T24 | Vector planner + question layers | `src/pvse/production/vector_line.py` (`PlanStation`, `QUESTIONS`) | Done | L2 |
| T27 | Vector vertical on the line | `src/pvse/production/vector_line.py`, `run_adapter.py`, `pvse-studio/src/renderer/pages/RunPage.tsx` | Done (real Remotion render verified end to end via `/api/v1/runs`, 8 s video, 19 s total) | L2 |
| T25 | Building planner: parameter catalog, layered questions, course/opening checks | `src/pvse/build3d/planner.py` (`CATALOG`, `QUESTIONS`, `check_plan`, `plan_preview_svg`) | Done | L3 |
| T26 | Generic run page (stations, questions, checkpoint previews) | `pvse-studio/src/renderer/pages/RunPage.tsx`, `/api/v1/runs/lines` (now exposes `brief_keys` and the line's question layers) | Done (new-run form built from the line's questions; `/runs?line=<id>` pre-selects a line) | L2 |
| T28 | Building stations on the line | `src/pvse/build3d/line.py` (`build_building_line`), registered in `src/pvse/api/main.py` | Done (real renderer verified end to end via `/api/v1/runs`: 1-floor 10 s video in ~2 min; 5-storey timing in T12) | L4 |
| T29 | Character stations on the line | `src/pvse/studio3d/line.py` (`build_character_line`), registered in `src/pvse/api/main.py` | Done (real render verified, 4 s MP4 in ~2 s; ground plane + shadow on stills and video; `fullhd` 1920×1080 profile added) | L5 |
| T31 | Delete runs, building projects, productions | `DELETE /api/v1/runs/{id}`, `DELETE /api/v1/build3d/projects/{id}`, `DELETE /api/v1/productions/{id}`, delete buttons on `/runs` and `/studio3d` | Done (running work is refused with 409; tests in `test_line_runtime.py`, `test_build3d.py`) | — |
| T30 | Model setup assistant: local runtime + env key discovery, free router prompts, Ollama model install | `src/pvse/production/providers.py`, `src/pvse/production/model_setup.py`, `src/pvse/api/routes/providers.py`, `pvse-studio/src/renderer/pages/ModelsPage.tsx`, `ModelSetupModal.tsx`, `tests/unit/test_model_setup_eval.py`, `tests/fixtures/model_picker_eval.json` (32 golden setup cases + 11 golden HTTP model-picker cases: setup discovery, model overrides, OmniRouter model defaults, local-mode auth, live model list and switch) | Done (local mode needs no PVSE key; model picker lists live models and saves a per-provider override; OmniRouter uses live model id openai/gpt-6-luna and a one-token key probe; local runtime discovery, env keys and connect verified; real cloud call not run, no keys) | L2 |
| T33 | Building: interactive 3D walkthrough of the finalized plan (ADR 0010) | `src/pvse/build3d/world.py` (`build_walkthrough`), `GET /api/v1/build3d/projects/{id}/world` in `src/pvse/api/routes/build3d.py`, `pvse-studio/src/renderer/pages/Build3DWalkthroughPage.tsx` (route `/build3d/:projectId/walk`, Three.js), "Explore in 3D — walk inside" button on `/build3d`, `tests/unit/test_build3d_walkthrough.py` | Done (world JSON and route tested; browser check passed on room jump and stairs layout; WASD walking not browser-verified) | P5 |
| T34 | Colony quality layer for small models (plan: `docs/plan/colony-quality-plan.md`) | `src/pvse/colony/` (`board`, `checks`, `critics`, `sampler`, `runner`, `style`, `units`, `eval`), wired into `production/vector_colony.py`, `build3d/line.py`, `studio3d/line.py`; background units get critic votes | Done (scripted evaluation and gates pass; blind comparison with a connected flagship via `scripts/blind_compare.py` not run) | P5 |
| T35 | Model catalogue and task routing for small models | `src/pvse/production/model_router.py`, `model_setup.py` (`TASK_CATALOG` mapping router tasks to catalogue tasks), `src/pvse/api/routes/providers.py`, `RoutingPanel.tsx`, `ModelSetupModal.tsx` | Done (curated catalogue shown in routing panel, connected/installed models ranked per task with fallback; golden eval cases in `tests/fixtures/model_setup_eval.json`) | L2 |
| T36 | Settings, storage root, platform advice | `pvse-studio/src/renderer/pages/ModelsPage.tsx` (`/models` and `/settings`), `src/pvse/paths.py`, `src/pvse/api/routes/storage.py` (`/api/v1/storage`, `/storage/browse`), `src/pvse/production/platforms.py`, `src/pvse/api/routes/platforms.py` | Done (one data root from env/settings/default with copy-on-change; platform question and guidance stored in `answers.platform_guidance` for vector, building and character lines) | — |
| T37 | Vector animation style presets with scene rules | `src/pvse/production/vector_styles.py` (26 presets), `src/pvse/api/routes/vector_styles.py` (`GET /api/v1/vector-styles`), Produce dropdown in `pvse-studio/src/renderer/pages/DashboardPage.tsx` (multi-select + per-style scene rules), `tests/unit/test_vector_styles.py`, `tests/integration/test_vector_styles_api.py` | Done | — |
| T38 | Cinematic vector looks and per-style effects | `src/pvse/production/vector_looks.py` (SVG art per look), `src/pvse/production/vector_styles.py` (`effects_for`, `effect_tags`), `src/pvse/production/vsdl.py` (effects/depth/easing into compiled props), `renderer/src/SceneComposition.tsx` (bloom, light sweep, vignette, grain, halftone, line boil, 2.5D parallax, depth of field, smear frames, expo/back easing); 5 new presets: `cosmic_nebula`, `glass_morphism`, `liquid_gradient`, `risograph`, `bold_action` | Done (clips rendered for the 5 looks and frames inspected; `.exe` not rebuilt) | — |
| T39 | Long-render pause/resume, video resolution setting, complete Settings, theme | `src/pvse/line/runner.py` (`pause_requested`, saved segments), `src/pvse/production/video_settings.py`, `src/pvse/api/routes/settings.py` (`/api/v1/settings/video`), `pvse-studio/src/renderer/pages/ModelsPage.tsx`, `tests/unit/test_pause_resume.py`, `tests/unit/test_video_settings.py`, `tests/integration/test_video_settings_api.py` | Done (pause/resume tested for renders over 1 min; saved resolution applied across Produce, Building and 3D Studio) | — |

| T40 | Complete documentation set with minute details (2026-12-28) | `docs/README.md`, `docs/guides/{getting-started,produce-vector,building-studio,character-studio,settings-and-models,troubleshooting}.md`, `docs/reference/{configuration,modules}.md`, `docs/explanation/how-runs-work.md`, `docs/api/openapi.yaml` (83 paths), `docs/runbook/deploy-local.md`, `README.md`, `CHANGELOG.md` | Done (docs verified against the code: 26 styles, 22 providers, 8 local runtimes, 13 building services, 83 paths / 101 routes, 816 tests (earlier snapshot; now 85 paths / 104 routes, 825 tests)) |

## 8. Delivery phases (reversible increments)

A git repository now exists (base commit `7f96af1` "Workspace starting point"; later work is
uncommitted), so "rollback" means: revert the files of the phase, keep old paths untouched behind
them, and delete only the new data root (`data/build3d/<project_id>/`, `data/runs/`). Take a
snapshot (commit or zip of `src/pvse` and `pvse-studio/src`) before a risky change.

Order: **L0 → L1 → L2** (the line with vector proves the architecture), **L3** (building
planner, no renderer needed) can overlap P0/P1; **P1–P3** become the design/build/render
stations of the building line; **L4** wires them and the page; **L5** moves the character
vertical. L phases are new files under `src/pvse/line/`, `src/pvse/build3d/plan/` and one
router; removing them and `data/runs/` is the rollback for each.

### L0 — Spike: can a small model feed the line? (½ day)
- **Question (riskiest assumption):** a 3–8B local model given one station schema and the
  catalog rules passes the rule checks within 2 repair attempts in ≥ 18 of 20 trials.
- **Do:** throw-away script (deleted after) calling the local provider with the vector script
  station and the building plan station; record pass/repair/fallback counts.
- **Pass:** ≥ 18/20; **Fail:** the model only proposes free text/choices and the catalog +
  defaults decide the plan.
- **Note:** if no local model is available on the machine, run the same harness against the
  deterministic fallback and leave the model arm to be measured when one is installed.
- **Result (2026-12-24, done):** conditional pass — see `docs/plan/l0-spike-results.md`.
  Qwen2.5-3B-Instruct Q4_K_M scored 20/20 per station once the prompt carried computed
  options/splits (valid bay counts; per-scene duration split); rules-only prompts scored
  14/20 (vector) and 16/20 (building). L1–L3 must precompute those options in the prompt
  builder, and the L2 fallback must be rewritten to pass the same checks (the current
  `template_script` fails them on 20/20 briefs).

### L1 — Line runtime (2–3 days)
- `src/pvse/line/`: `station.py` (protocol, `Issue`, `check`), `runner.py` (state machine,
  idempotent cache, resume, supersede), `gates.py` (auto checks, checkpoint pause),
  `store.py` (`data/runs/`), `providers.py` (schema + repair + fallback), `models.py`,
  `api.py` (`/api/v1/runs`).
- Tests with a fake LLM: good reply; bad-then-repaired; always bad → fallback flagged;
  timeout → fallback; checkpoint pauses and resumes; `change` re-runs from the station and
  supersedes later stations; stale decision token → 409; crash mid-station resumes; version
  bump invalidates.
- **Exit:** suite green; a toy 3-station line runs end to end in tests with one checkpoint.
- **Result (2026-12-24, done):** `src/pvse/line/` implements the six modules plus a router
  registered in `src/pvse/api/main.py`; `tests/unit/test_line_runtime.py` (25 tests) covers
  every case in the list above with a scripted fake LLM. `Station` base methods are real
  defaults: `prompt` builds a one-job prompt from the output JSON schema plus input/answers/
  note, `fallback` builds the output model's defaults, `run` dispatches assisted stations
  through the model contract; `validate_line` rejects deterministic stations without `run`,
  duplicate ids and empty lines at registration. Decisions made while building:
  checkpoints return to `needs_review` after a `change` (the changed station is re-approved
  before later stations run); a passed checkpoint can be re-opened with `change`; `retry`
  re-runs a failed station and is recorded as a revision; advancing a `done` run is a no-op
  unless a station's version or input changed; an LLM call that raises (timeout, network)
  goes straight to the flagged fallback without repairs. Runs execute inline in the request
  for L1 — long render stations in L2 need the queue.

### L2 — Vector vertical on the line (2–3 days)
- Wrap existing V1 pieces as stations (no rewrite of scriptwriter/storyboard/vsdl/render):
  brief → **plan (questions + script)** ★ → **storyboard + assets** ★ → VSDL compile →
  **pre-render preview** ★ → render → verify. Add the question layers and rule checks from
  ADR 0008 §7.
- `RunPage` at `/production` (or `/runs/:id`) used by the vector page; `/api/v1/productions`
  delegates to a run with checkpoints auto-approved until the UI switches.
- **Exit:** idea → approved plan → approved storyboard → preview → MP4 from the run page;
  existing tests green; vector end-to-end test through the line.
- **Rollback:** flag on the page returns it to the old production flow; old router untouched.
- **Done (2026-12-25):** `src/pvse/production/vector_line.py` (six stations, four question layers,
  plan rule checks + frame-exact fallback), `src/pvse/production/run_adapter.py` (mounted before the
  untouched legacy router unless `PVSE_LEGACY_PRODUCTIONS=1`), `RunPage` at `/runs` and `/runs/:id`
  in `pvse-studio`, run-file route in `src/pvse/line/api.py`. Verified with a fake renderer; the
  Remotion worker is not built here, so a real MP4 is still unverified.

### L3 — Building planner and parameter catalog (2–3 days, parallel with P0/P1)
- `src/pvse/build3d/plan/`: `catalog.py` (ADR 0008 §4 table), `questions.py` (layers 0–4),
  `planner.py` (brief + answers → `BuildingSpec`), `checks.py` (grid count, course fit,
  opening fit, clearance, ranges), preview (plan summary + elevation silhouette SVG/JSON).
- **Exit:** plan station passes for default 5-floor house and rejects a 2.4 m floor height,
  an opening wider than its bay, and a brick that cannot tile the wall; question flow test.
- **Done (2026-12-25):** `src/pvse/build3d/models.py`, `planner.py` (CATALOG, 5 question layers,
  `check_plan`, `plan_preview_svg`) and `line.py` (`PlanStation`, schema + 2 repairs + fallback).
  Default 5-storey house builds 1,276 elements in 18 stages / 94 days; rule checks reject floor
  height below clear height, over-wide openings, non-fitting courses and out-of-range bays.

### L4 — Building stations on the line (after L1 + P1–P3)
- Stations: **plan** ★ (L3) → geometry + schedule → **stage stills** ★ → timeline/camera →
  **pre-render contact sheet** ★ → render → verify, exposed through `/api/v1/runs`; the
  `/build3d` page reads the run (replaces P4's bespoke page).
- **Exit:** default 5-storey house: questions → plan approve → stills approve → 30 s MP4 whose
  probe matches the plan; change note at plan re-renders only from geometry.
- **Done (2026-12-25):** `src/pvse/build3d/line.py` (`build_building_line`: plan ★ → schedule →
  stills ★ → render → verify) registered in `src/pvse/api/main.py` alongside the vector line.
  Verified end to end with a fake renderer through the `/api/v1/runs` routes. The `/build3d` page
  still uses the bespoke router (which calls the same planner and geometry); switching the page to
  the run API is open.

### L5 — Character vertical on the line (2–3 days, later)
- Planner (parts + motion layers), **part plan** ★, **assembled still** ★, render, verify;
  `studio3d` routes stay as the manual editor.
- **Done (2026-12-25):** `src/pvse/studio3d/line.py` (`build_character_line`: plan ★ → stills ★ →
  render → verify, line id `character`, registered in `src/pvse/api/main.py`). Questions cover
  name, height, four colours, preset animation, duration, view and fps; `check_character_brief`
  rejects out-of-range height/duration/fps, unknown animation/view and non-hex colours. Two stills
  (front + chosen view) render with the existing studio3d rasterizer; render uses the `preview`
  profile at the brief's fps (4 s at 12 fps = 48 frames, 640x360, rendered in ~2 s).
  `tests/unit/test_character_line.py` (4 tests, fake + real stills); a real run produced a
  4.00 s H.264 MP4 and appeared on `/runs?line=character` in the browser.


### P0 — Spike: prove the riskiest assumption (½–1 day)

- **Question:** can the software rasterizer draw a recognizable 5-storey box building
  (~300–600 boxes) with staged visibility, moving camera and a text label at 720p, at under
  ~1 s/frame?
- **Do:** a throw-away script (outside `src/`, e.g. `scratch/spike_build.py`, deleted after) that
  builds a box grid house from a hardcoded dimension table, hides/shows nodes per stage, moves
  the camera with a keyframe, runs `render_scene` for 144 frames (6 s clock), writes an MP4 and
  three stills. Measure seconds per frame and look at the stills.
- **Pass:** ≤ 1 s/frame at 720p, 30 s video ≤ 15 min, building and stages clearly readable.
  **Fail:** open ADR 0007 Option C (three.js/Remotion) instead of P1.
- **Rollback:** delete `scratch/`.

### P1 — `scene3d` shared runtime (2–3 days)

- Extract from `studio3d`: math3d, mesh, material, primitives, camera, raster, png, encode; add
  `Scene`, `SceneNode`, `Timeline`, `CameraTrack`, `Overlay`, `text.py` (bitmap font), and a
  `SceneRenderer` protocol with the software backend.
- Re-implement `studio3d/renderer.py` on top of `scene3d`; keep public signatures; old module
  names re-export so tests are untouched.
- **Exit:** existing suite green; `/api/v1/studio3d` unchanged; demo `wave.mp4` reproduces.
- **Done (2026-12-25):** `src/pvse/scene3d/`: `scene.py` (Scene, SceneNode, Overlay), `camera.py`
  (orbit + keyframes), `timeline.py`, `text.py` (bitmap font), `encode.py` (ffmpeg, pads odd sizes),
  `renderer.py` (SoftwareSceneRenderer, render_frame/still/video). `scene3d.math3d`, `mesh`,
  `material` and `primitives` re-export the `studio3d` modules, which stay untouched along with
  `/api/v1/studio3d` and its tests. `studio3d/renderer.py` still uses its own rasterizer (not yet
  re-implemented on the scene runtime).
- **Rollback:** the old functions stay until each one is switched; delete `scene3d/` and revert
  the two delegating functions.

### P2 — Building domain: spec → plan → schedule → stills (2–4 days)

- `src/pvse/build3d/`: `models.py` (BuildingSpec, ConstructionPlan, Stage, Element),
  `planner.py` (grid, floors, elements), `schedule.py` (12-stage sequence, durations),
  `geometry.py` (element → nodes, detail levels), `store.py`, `service.py`, `cli.py`.
- Stage stills: one PNG per stage from a camera preset (no animation yet).
- Tests: planner counts (footings = columns = grid points; beams per floor; walls per floor),
  schedule order, geometry bounds, a still per stage.
- **Exit:** `python -m pvse.build3d.cli` builds a 5-floor project in `data/build3d/demo/` and
  writes 12 stage stills; suite green.
- **Done (2026-12-25):** `src/pvse/build3d/` (`models.py`, `planner.py`, `geometry.py`,
  `service.py`, `cli.py`). The default 5-storey plan has 1,276 elements in 18 stages (per-floor
  stages instead of 12 flat ones); one still per stage; `tests/unit/test_build3d.py` (9 tests).
- **Rollback:** delete `src/pvse/build3d/` and `data/build3d/demo/`.

### P3 — Building video + API (2–4 days)

- Timeline: stage windows mapped to seconds; element appear order inside a stage; camera
  keyframes per stage; overlays (stage name, "Day N"); ffmpeg encode through `scene3d`.
- API router `/api/v1/build3d` (plan, start render, status/progress, cancel, file) with the
  shared render-job shape; async job like `studio3d/service.py:render_async`.
- **Exit:** API test creates a 2-floor, 20 s project, renders end to end, file plays; cancel
  stops inside a stage; progress reaches 100%.
- **Done (2026-12-25):** `src/pvse/build3d/geometry.py` (`build_timeline`, `build_camera_track`,
  `render_plan_video`, `RenderJob`) and `src/pvse/api/routes/build3d.py` (catalog, plan, preview
  SVG, stills, render, status, cancel, video). Render tested through the API at 160x90; cancel has
  a code path but no dedicated test; a full-size 5-storey render time is not measured (2-floor
  small render took ~11 s at 240x135).
- **Rollback:** remove the router from `api/main.py`; data root deleted.

### P4 — Building Studio UI (2–3 days)

- `Build3DPage.tsx` at `/build3d`, home screen links to the three verticals; plain-language form
  with defaults; stage list preview with stills; Generate button with progress; result video
  player and download. Remove the unrouted `ProjectWizardPage.tsx` if unused (ask first).
- **Exit:** browser check at 390 px and 1280 px: no overflow, the full form → preview → render
  → play path works. Type check and build pass.
- **Done (2026-12-25):** `pvse-studio/src/renderer/pages/Build3DPage.tsx` at `/build3d`, sidebar
  link, `build3dApi` in `lib/api.ts`. `vite build` passes; browser checked at 1280 and 390 (form →
  plan → elevation preview → stage list) with no errors or overflow. The render → play step was
  not clicked in the browser (5-storey video is too slow there); the API test covers rendering at
  a small size. `ProjectWizardPage.tsx` was left in place.

### P5 — Later, only on demand

- Done 2026-12-25: CPU-parallel frame rendering (`src/pvse/studio3d/parallel.py`); both the building
  video and the character animation split frames into chunks across `min(8, cores)` worker
  processes (override `PVSE_RENDER_WORKERS`), falling back to one process when a pool cannot start
  (including a main module that workers cannot re-import, such as a stdin script, which uses `fork`
  on POSIX). Cancellation stops the pool; a custom `SceneRenderer` stays single-process.
- Still deferred: quality backend (three.js/Remotion or Blender headless) behind `SceneRenderer`.
- Done 2026-12-25: brick-level close-up cut in every wall stage (`build3d/geometry.py`
  `build_camera_track`): after the wide orbit the camera cuts to a close orbit around the active
  floor's corner, showing individual brick courses; stage stills pick up the close-up too.
- Done 2026-12-25: cutaway/x-ray. `Material.opacity` (0–1) is supported by both rasterizers
  (pure Python two-pass blend; PyTorch opaque pass then alpha-composited transparent pass, opaque
  output byte-identical). Building brief `xray` (off/on, finishes layer question + `/build3d`
  checkbox) renders walls, lintels, finishes and parapets at 0.3 opacity so columns, beams and
  slabs inside stay visible. `tests/unit/test_xray.py` (6 tests).
- Done 2026-12-25: ghost of previous stage. `SceneNode.opacity_keyframes` interpolates per-frame
  opacity (`scene3d/scene.py`); building brief `ghost` (off/on, render question + `/build3d`
  checkbox) fades elements built in earlier stages to 0.35 while the next stage is built and
  back to solid at each stage end. Keyframes round-trip through GPU job JSON and combine with
  x-ray. `tests/unit/test_ghost.py` (4 tests).
- Done 2026-12-25: workers in building scenes. `src/pvse/scene3d/rig.py` (`CharacterRig`) poses a
  `studio3d` humanoid per frame along a ping-pong path (procedural walk cycle); `SceneNode` gained
  `rig` and per-face materials; `src/pvse/build3d/workers.py` builds hi-vis hard-hat workers on a
  ring just outside the plot (brief field `workers`, default 4, 0–12; catalog + layer-4 question).
  Rig and face materials round-trip through GPU job JSON; `scene3d/rig.py` added to the kernel bundle.
- Done 2026-12-25 (ADR 0009): Kaggle GPU render offload. `src/pvse/studio3d/gpu_raster.py` is a
  PyTorch z-buffer rasterizer matching `raster.render_scene` (exact on CPU float64; selected by
  `PVSE_RENDER_DEVICE=auto|cpu|cuda`, default pure Python). `src/pvse/gpu/` detects Kaggle
  credentials (`KAGGLE_USERNAME`+`KAGGLE_KEY`/`KAGGLE_API_TOKEN`, `~/.kaggle/kaggle.json`), tracks
  the 30 h/week quota in `data/gpu/jobs.json`, bundles the scene job + whitelisted modules into a
  kernel script, pushes it as a private no-internet Kaggle kernel, polls, downloads the zip and
  verifies `result.json`; any failure falls back to local rendering in `auto` mode. Wired into
  building `RenderJob`, `build3d/line.py`, `studio3d/line.py`, `studio3d/service.py`; routes
  `/api/v1/gpu/{status,settings,verify}` plus `/api/v1/gpu/accounts` (saved accounts in
  `data/gpu/accounts.json`, per-account weekly quota, failover to the next account on quota/auth
  errors); GPU card on `/models` and a render backend line on the
  building and 3D studio pages. Verified with unit tests against a fake Kaggle HTTP server and a
  local worker run; live Kaggle credentials and CUDA were not available on this machine.
- Done 2026-12-27: three more small-model pieces and the interactive walkthrough — model catalogue
  and task routing (`production/model_router.py`), first-run setup questions and key pool
  (`production/model_setup.py`, `providers.py`), colony layer with background critic votes
  (`src/pvse/colony/`, wired into all three lines), Settings/storage root/platform advice
  (`paths.py`, `routes/storage.py`, `routes/platforms.py`), and the building 3D walkthrough
  (ADR 0010: `build3d/world.py`, `/api/v1/build3d/projects/{id}/world`,
  `Build3DWalkthroughPage.tsx`).
- Still deferred: web-scale multi-user rendering (queue workers, Postgres, per-user quotas). Vector
  movies up to 3 h are implemented (sectioned planning, sampled review images, segmented render
  joined with ffmpeg); a full 1–3 h render has not been run here — the segmented path was verified
  on real 180 s (4 × 45 s segments) and 360 s (4 × 90 s segments) movies (passed verify, 1920×1080,
  clean decode) and on a 16 s movie; a 12-minute attempt was stopped by this sandbox's 20-minute
  per-command limit while CPU render speed was about 2 fps, and the 300 s, 35-scene real run took
  6.6 min on CPU.

## 9. Risks and open questions

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| **Riskiest assumption:** flat-shaded CPU output looks too crude for a "house visualization" | Medium | High | P0 stills reviewed before P2; adapters make the backend swappable |
| CPU render time grows with brick-level detail | High | Medium | Face budget in §5.4; default `course`; draft profile first |
| Form is too complex for a casual user | Medium | Medium | Presets and defaults; ≤ 8 fields on the main form; advanced options folded |
| 1080p render time | Medium | Low | `fullhd` profile (1920×1080) added to `studio3d/renderer.py` and the Studio 3D page; building video accepts width/height. Frames render in a process pool (`studio3d/parallel.py`, default 8 workers, `PVSE_RENDER_WORKERS` override): a 24 s 5-storey video at 1920×1080 took 6 min 19 s on 8 cores; single-core is about 57 min |
| Scope creep from the unused platform layer | Medium | Medium | Touch it only for a concrete need (T19); don't consolidate VSDL now |
| Little git history (one base commit; later work uncommitted) | High | Medium | New files/data roots; commit or zip before each risky change |
| **Riskiest assumption (line):** a 3–8B model cannot fill station schemas reliably | Medium | Medium | L0 spike decides; checks + repair + fallback keep the line working either way |
| Too many checkpoints annoy the owner | Medium | Medium | Max 4 per run; drop any always approved unchanged; "use defaults and approve" |
| Station `version` not bumped after a prompt/rule change serves stale artifacts | Medium | Medium | Runner compares version + input hash; covered by L1 tests |
| Two parallel building designs (bespoke `/build3d` API and runs) drift | Medium | Medium | P2/P3/P4 expose stations through the line (L4); the bespoke router is a thin alias |

Open questions for the owner (defaults this plan assumes):

1. What will the building user type? — *Assumed:* plot size, floors, floor height, preset
   structure, finishes; later a plot/floor-plan image.
2. What does "finished" include? — *Assumed:* plaster, paint, floor finish, doors/windows frames.
3. Camera style for the building video: one slow orbit per stage, or a hero orbit at the end —
   *Assumed:* an orbit per stage plus a final reveal orbit.
4. Which model should feed the line? — *Assumed:* whatever local/connected provider is
   configured (3–10B is the target floor); the line works with the fallback alone.
5. How many checkpoints? — *Assumed:* 3 for vector (plan, storyboard, pre-render) and 3 for
   building (plan, stage stills, pre-render contact sheet).
6. Real-world standard for bricks and walls (India, US or EU)? — *Assumed:* Indian modular
   brick 190×90×90 + 10 mm mortar and 230/115 mm walls, since the example is an RCC-frame house;
   the catalog holds the US/EU values as presets.
7. How deep do the builder questions go? — *Assumed:* the 5 layers in ADR 0008 §4, every
   question with a default, "use defaults" available at each layer.
8. Brick-level close-up and plumbing/electrical stages in the video? — *Assumed:* out of v1
   (face budget, §5.4); listed in P5.
