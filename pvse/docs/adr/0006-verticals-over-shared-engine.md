# ADR 0006: Verticals as Domain Packages over One Engine

## Status
Proposed — 2026-12-24

## Context

PVSE is moving from one content type (vector animation) to three: vector animation,
3D characters, and 3D construction/building sequences. Today the code has two working flows
that do not share structure:

- `src/pvse/production/` — vector pipeline (idea → script → storyboard → VSDL → Remotion MP4),
  with its own store and its own route file.
- `src/pvse/studio3d/` — 3D character subsystem (parts → rig → clip → software-raster MP4),
  with its own store, its own render-job record, its own service and route file (18 routes).

A platform layer from `MASTER_PLAN.md` (`src/pvse/domain`, `storage`, `queue`, `codegen`,
platform routers) also exists but is not on either working flow's request path. ADR 0001 and
ADR 0005 say VSDL is the single source of truth for scene composition, and VSDL is a 2D canvas
format (screen-space layers, shots, audio cues — `docs/spec/vsdl-1.0.md`).

The new vertical (V2B, building construction) needs geometry, timeline, camera motion, text
overlays and staged visibility — most of which the character renderer lacks — and should reuse
the existing Python/ffmpeg stack without paid services.

## Decision

Adopt **one engine with vertical domain packages and a shared 3D scene runtime**:

- Each vertical is a package that owns its input model, planner, scene producer, store and API
  router: `production` (V1), `studio3d` (V2A), `build3d` (V2B, new).
- 3D verticals share one runtime package, `src/pvse/scene3d/` (geometry, camera track, timeline,
  text overlay, rasterizer, ffmpeg encode, `SceneRenderer` protocol). Verticals build a `Scene`;
  they never call the rasterizer directly.
- Every 3D render is a `Scene` evaluated at time `t` and given to a `SceneRenderer`. The
  software rasterizer is the first backend; other backends are adapters (ADR 0007).
- Verticals do not import each other. Shared helpers move down into `scene3d` (or into
  `core/` if non-3D).
- The LLM boundary stays a separate, authentication-gated adapter
  (`src/pvse/production/providers.py`, `src/pvse/api/routes/providers.py`); verticals may use
  it for optional text assistance but must work without it.
- V2B reports render jobs in one common shape `{id, status, progress, stage, output_path,
  error}` used by all new code; V1/V2A are not migrated for now.
- The UI stays one shell (`pvse-studio`) with one page per vertical and a home that asks what
  to make.

## Consequences

Positive
- V2B can start in a new package + new route file + new data root without changing V1 or V2A.
- The character renderer gains scenes, camera motion and overlays through `scene3d` instead of a
  fork; character tests stay valid because public signatures are kept.
- A better 3D backend later is one class implementing `SceneRenderer`.

Negative
- A refactor of `studio3d` (P1) is needed before V2B renders: extra work up front, mitigated by
  delegating functions one at a time and keeping re-exports.
- Two scene description approaches now coexist: VSDL for 2D vector, `Scene` for 3D. They are not
  unified.
- The platform domain layer (VSDL models, platform routers, queue, codegen) remains partly
  unused; the debt is acknowledged and deferred, not paid now.

## Alternatives considered

**A. Extend VSDL to cover 3D and building scenes (single format for everything).**
Aligned with ADR 0001/0005 in spirit, but VSDL is screen-space (canvas, layers, shots, frame
indexes) and the JSON schema would need a 3D scene graph, skinning references, camera keys and
construction schedules — a schema rewrite that would also break the V1 pipeline and the
Remotion compiler. Rejected now; if `Scene` stabilises, a VSDL 2.0 3D section could map onto
it later.

**B. A separate standalone app per vertical (own server, UI, storage).**
Simplest per vertical, but duplicates auth, progress, LLM boundary, packaging and three UIs
for a single user, and blocks later web deployment where one API behind one login is needed.
Rejected.

**C. One monolith package with feature flags (`src/pvse/verticals/...` in one package).**
Less structure noise than three packages, but the existing `production` and `studio3d` are
already separate and tested; moving them adds risk for no gain. Rejected.

**D. Shared engine, vertical packages, shared 3D runtime (chosen).**

## Related

- ADR 0001: VSDL Renderer Independence (VSDL remains the 2D scene format)
- ADR 0005: Remotion as Primary Compositor (V1 renderer)
- ADR 0007: Building Studio render backend
- `docs/plan/architecture-roadmap.md` §4, §8
