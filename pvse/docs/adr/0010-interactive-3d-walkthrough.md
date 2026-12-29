# ADR 0010: Interactive First-Person 3D Walkthrough for Building Plans

## Status
Accepted — 2026-12-27

## Context

Building Studio renders a staged construction video from a `ConstructionPlan`
(`src/pvse/build3d/planner.py`, `geometry.py`). The owner asked for one more output from the same
finalized plan: an interactive 3D world of the finished structure that the user can walk around,
enter, pass through every room and climb between floors on a GPU-less PC (the app must stay
local-first and free).

What existed before this decision (verified in code):

- `src/pvse/studio3d/raster.py` renders stills and video frames server-side with a pure-Python
  rasterizer; `src/pvse/scene3d/` holds the shared scene, camera, timeline and encoder.
- The plan (`ConstructionPlan`) lists every element as an oriented box with a kind, material,
  floor, position and size. Openings are holes in the wall panels, not filled geometry.
- No interior partitions, room names, stair geometry, collider data or client-side 3D code
  existed; `pvse-studio` had no `three` dependency.
- The `build3d` pages show the plan SVG, stills and the rendered video only.

Requirements (values the request left open are marked assumed):

| Requirement | Target |
|---|---|
| Interaction | First-person movement inside the finished structure: look around, walk through doorways, change floors, jump to a room |
| Fidelity | Same finalized plan the user approved and rendered — shell, structure, finishes, openings; no second authoring step |
| Hardware | Runs in a normal browser/Electron window on a PC with no GPU; no server round-trip per frame |
| Cost | Free, no new service; `three` is the only new npm dependency |
| Scope | Assumed: interior layout derived from the structural grid (one room per bay, 0.9 m doorways, one stair hall in a back corner); read-only viewer, edits still happen in the plan form |
| Failure | Unknown project → 404; WebGL unavailable → readable message; walking disabled never affects the video render |

## Options compared

| Option | Latency / feel | Fidelity to plan | Cost / new code | Risks | Verdict |
|---|---|---|---|---|---|
| **A. Server-built world JSON + Three.js first-person viewer in the renderer** | Real-time in the browser (WebGL), no per-frame network | High: boxes from the plan plus derived partitions, doors and stairs | One npm package (`three`), one pure function (`build_walkthrough`), one route, one page | Interior layout is an interpretation (partitions, stair hall) not stored in the plan; WebGL on old drivers | **Chosen** |
| B. Render walk frames on the server (extend scene3d rasterizer) | 1–6 s per frame at 1080p (`docs/plan/architecture-roadmap.md` §3.3); not interactive | Exact to the renderer | Reuses rasterizer and camera; needs a control loop, streaming and caching | Unusable feel on CPU; heavy server load | Rejected |
| C. Export glTF and view in an external viewer / `<model-viewer>` | Smooth to orbit the exterior | Exterior only; glTF has no colliders, room names or stairs for walking | Small exporter | Cannot walk inside rooms or across floors; second tool for the user | Rejected |
| D. Blender headless walkthrough export | Interactive in Blender/Unreal | Highest visual quality | Blender not installed, large install, approval needed | Breaks the no-install rule; offline tool outside the app | Later option |

## Decision

- **Server (`src/pvse/build3d/world.py`, `build_walkthrough(plan)`)** derives the walkthrough from
  a finalized `ConstructionPlan` on demand: every finished element as a box, partition walls with
  one 0.9 m doorway per shared bay edge, a stair hall with slab openings and landings between
  floors, room rectangles with names (`Floor N · Room`, `Stair hall`), solid-wall colliders per
  floor, an entrance spawn point, materials/colours and background. It is a pure function and
  never modifies the plan, the store or the rendered video.
- **Contract: `GET /api/v1/build3d/projects/{project_id}/world`** (`src/pvse/api/routes/build3d.py`)
  returns `{footprint, background, ground_color, materials, elements, rooms, colliders, stairs,
  spawn, floor_height_m}`; unknown id → 404, same owner-key auth as the other build3d routes.
- **Client (`pvse-studio/src/renderer/pages/Build3DWalkthroughPage.tsx`, route
  `/build3d/:projectId/walk`, opened from the "Explore in 3D — walk inside" button on
  `/build3d`)** builds a Three.js scene from the JSON: eye height 1.62 m, radius 0.28 m, mouse/drag
  look, WASD/arrows, per-floor collider sliding, E/Q for stairs, click-to-jump room buttons and
  a HUD with floor and room. The page is lazy-loaded so the main bundle only grows on demand.

## Consequences

- The walkthrough and the video share one source of truth (the plan); a plan fix appears in
  both with no migration.
- `world.py` makes layout assumptions the plan does not carry (partition placement, doorway
  width, stair cell choice); if the planner later records interior layout explicitly,
  `build_walkthrough` should read it instead of deriving it.
- Clients must handle large worlds for multi-storey plans (element and collider arrays grow with
  bays × floors); the viewer uses shared box geometry and builds meshes once.
- Rollback: remove the route, the page and its link; no stored data is affected.
