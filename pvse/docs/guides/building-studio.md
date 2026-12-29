# Building Studio guide

Building Studio (`/build3d`, engine package `src/pvse/build3d/`) turns a plot and house specification into a stage-by-stage 3D construction video: excavation, footings, plinth beam, then every floor's columns, beams, slab, brick walls with openings and lintels, then plaster/finishes, roof parapet, services, doors and windows. Every finished project can also be opened as a first-person walkthrough.

## Create a building project

Open **Building Studio** and fill the form (the engine exposes the same fields at `GET /api/v1/build3d/catalog`). Defaults and bounds from `pvse.build3d.planner.CATALOG`:

| Field | Key | Default | Bounds / options |
|---|---|---|---|
| Plot width | `plot_width_m` | 12.0 m | 6.0 – 60.0 |
| Plot depth | `plot_depth_m` | 10.0 m | 6.0 – 60.0 |
| Plot shape | `plot_shape` | `rectangle` | `rectangle`, `custom` (corner points in `plot_vertices_m`) |
| Floors | `floors` | 5 | 1 – 12 |
| Floor height | `floor_height_m` | 3.2 m | 2.55 – 5.0 |
| Column bay width | `bay_width_m` | 4.0 m | 2.5 – 6.0 |
| Column bay depth | `bay_depth_m` | 4.0 m | 2.5 – 6.0 |
| Structure | `structure` | `rcc_frame` | `rcc_frame`, `load_bearing`, `steel_frame` |
| Brick length / width / height | `brick_length_mm`, `brick_width_mm`, `brick_height_mm` | 230 / 115 / 75 mm | 120–400 / 50–300 / 40–150 |
| Wall thickness | `wall_thickness_m` | blank (= brick length) | 0.1 – 0.45 m |
| Mortar joint | `mortar_mm` | 10 mm | 5 – 25 |
| House faces | `facing` | `N` | N, NE, E, SE, S, SW, W, NW |
| Sunlight | `sun_time` | `morning` | `morning`, `noon`, `afternoon`, `evening` |
| Latitude | `latitude_deg` | 23.5 | −60 – 60 |
| Units | `unit_system` | `metric` | `metric`, `imperial` (display only) |
| Finish | `finish` | `plaster` | `plaster`, `paint`, `tile`, `plain` |
| Look | `palette` | `daylight` | `daylight`, `dusk`, `blueprint` |
| Video length | `duration_seconds` | 24 s | 10 – 120 s |
| Workers on site | `workers` | 4 | 0 – 12 |
| X-ray walls | `xray` | `off` | `off`, `on` — see structure through walls |
| Ghost previous stage | `ghost` | `off` | `off`, `on` — fade earlier elements in the background |

The Materials & colours section has a **Material palette** dropdown (`material_presets`: standard, warm_earth, modern_grey, coastal, heritage, monochrome) and a **colour dropdown** on every raw material and service (`swatch_options`, 16 named colours) alongside the swatches and hex input. Additional form sections cover openings (doors and windows per floor with width/height/position), 13 service and fixture types, custom material colours (`COLOR_MATERIALS`, defaults such as earth `#5a4632`, PCC `#c4c8cc`, concrete `#9aa0a6`, brick `#b4553a`, plaster `#e8e0d0`, roof `#6b7280`, steel `#7c8a99`), resolution/platform fields and a title. Geometry constants in `planner.py`: doors are 2.1 m high, windows are 1.2 m high with a 0.9 m sill; columns are 0.3 m square, beams 0.25 m × 0.3 m, slabs 0.15 m thick, footings 1.2 m square with a 0.5 m height, PCC 0.1 m thick, minimum clear height 2.4 m, render rate 24 fps. `check_plan` validates a plan before it is built and reports issues such as `bay_size`, `clear_height`, `opening_width`, `door_fit`, `window_fit` and `schema`.

## What the plan builds

`build_plan` (`planner.py`) lays out a column grid and ordered `StageSpec`s with day ranges:

| Stage id | Label | Elements |
|---|---|---|
| `site` | Excavation (Day 1–2) | Earth cut 0.5 m deep over the plot footprint |
| `foundation` | PCC, footings and plinth beam | PCC base, isolated footings, plinth beam at ground level |
| `floorN_structure` (per floor N) | Floor N: columns, beams and slab | Columns, tie beams, floor slab |
| `floorN_walls` (per floor N) | Floor N: brick walls | Wall blocks laid course by course around openings plus concrete lintels over each opening |
| `floorN_finish` (per floor N) | Floor N: plaster and floor finish | 0.04 m finish skin on walls plus floor finish (skipped for `plain`) |
| `roof` | Roof parapet | 0.5 m parapet around the roof edge |
| `mep` (when services are enabled) | Services | Lighting, electrical, plumbing, ducts, drains, water storage, gas pipeline, overhead tank |
| `fixtures` (when fixtures are enabled) | Fixtures | Doors, windows, eaves and grills fitted into the planned openings |

For a default 12 × 10 m, 5-floor house the plan has 94 days and 2,945 elements across 18 stages (site, foundation, 3 stages × 5 floors, roof); service and fixture stages are added when those options are enabled. `SERVICE_CATALOG` lists 13 service and fixture types — `door`, `window`, `eave`, `grill`, `lighting`, `electrical`, `electric_unit`, `plumbing`, `duct`, `drain`, `water_storage`, `gas_pipeline`, `overhead_tank` — each with types, default type, units and default colour. `PALETTE_BACKGROUNDS` sets background colours for `daylight` (135, 190, 235), `dusk` (40, 44, 70) and `blueprint` (12, 28, 48). The sun position follows `facing`, `sun_time` and `latitude_deg` (`sun.py`).

The plan also produces a front elevation preview SVG (`plan_preview_svg`) with floors, columns, openings and the stage schedule; `GET /api/v1/build3d/projects/{project_id}/preview.svg` serves it.

## Render the video

A building project runs through the `building` line:

| Station | Checkpoint | What it does |
|---|---|---|
| `plan` | yes | Produces the building plan (assisted by the colony layer in `build3d/line.py`) |
| `schedule` | yes | Builds the stage/day schedule and progress summary |
| `stills` | yes | Renders one still per stage so you can check the look |
| `render` | no | Renders the stage video and joins segments |
| `verify` | no | Checks the output video |

Rendering uses the shared pure-Python rasterizer in `src/pvse/scene3d/` (or the PyTorch rasterizer when `PVSE_RENDER_DEVICE` selects `auto`/`cpu`/`cuda`, or Kaggle GPU offload). The video shows each stage being built with "Stage / Day N" labels, x-ray or ghosting if enabled, workers if requested, and a final reveal. Resolution follows the saved video setting (default 1920×1080). `workers.py` renders long videos in parallel processes; `PVSE_RENDER_WORKERS` caps them.

## Walk inside the finished structure

On a project whose plan is finalized, press **Explore in 3D — walk inside**. The app opens `/build3d/:projectId/walk` (`Build3DWalkthroughPage.tsx`), a first-person Three.js world built from the same plan by `build_walkthrough` (`src/pvse/build3d/world.py`) and served at `GET /api/v1/build3d/projects/{id}/world`.

- Every finished element of the plan is present: plot, floors, columns, beams, slabs, walls with door and window openings, stairs between floors, roof and finishes.
- Controls: click the canvas to lock the pointer (or drag to look), move with `W A S D` or the arrow keys, hold `Shift` to run, `E` to climb the stairs and `Q` to go down. Walk through doorways; the stairs connect floors. A room list lets you click a room to jump straight to it; the HUD shows the current floor, room name and whether you are near the stairs.
- The world JSON lists start position, rooms (name, floor, centre), doors, stairs and geometry so the engine and any viewer share the same layout.

## Project API

All routes are under `/api/v1/build3d` (see the [API index](../api/openapi.yaml)):

- `GET /api/v1/build3d/catalog` — form fields, service catalog, materials, swatches.
- `POST /api/v1/build3d/plan` — return a plan preview for a brief without saving a project.
- `GET /api/v1/build3d/projects`, `GET/DELETE /api/v1/build3d/projects/{project_id}` — list, read and delete projects.
- `GET /api/v1/build3d/projects/{project_id}/preview.svg` — elevation preview SVG.
- `GET /api/v1/build3d/projects/{project_id}/world` — walkthrough world JSON.
- `GET/POST /api/v1/build3d/projects/{project_id}/render` — render status and start/inspect a render; `POST .../render/cancel` cancels it; `GET .../video` serves the finished MP4.
- `POST /api/v1/build3d/projects/{project_id}/stills` renders one still per stage; `GET .../stills/{name}` serves a still.

Deleting a project that is currently rendering is refused with HTTP 409.
