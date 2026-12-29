# ADR 0007: Building Studio (V2B) and Its Render Backend

## Status
Proposed — 2026-12-24

## Context

The owner wants a second 3D vertical: the user describes a plot and a house (4–5 storeys
typical), and PVSE renders a 3D video that shows the house being built stage by stage —
excavation, footings, columns, beams, slabs, walls laid course by course, plaster, finishing —
with camera movement and stage labels.

What exists to build on:
- `src/pvse/studio3d/` builds one character from primitives, rigs, animates with keyframes and
  rasterizes frames in pure Python (`raster.py:render_scene`: z-buffered, flat-shaded, light
  from one direction), then encodes with ffmpeg. No multi-object scenes, no camera track, no
  text, no shadows, no transparency matrix variant beyond 3-channel colour.
- Measured rasterizer speed on this machine: 1,800 faces at 1280×720 → 0.16 s/frame; 4,800
  faces → 0.34 s/frame; 640×360 is about 3× faster.
- `renderer/` (Remotion in Node) renders V1 vector scenes and could host three.js in Chromium.
- `src/pvse/renderer/blender/adapter.py` is a shell; its Blender path does not exist and no
  `blender` is on PATH. No Pillow in `.venv`. ffmpeg is installed.
- Rule from the owner: no paid tools or services; LLM only when the user connects one behind
  authentication.

## Decision

1. **New vertical package `src/pvse/build3d/`**, separate from `studio3d` and `production`:
   `BuildingSpec → ConstructionPlan → ConstructionSchedule → Scene(s) → frames → MP4`.
   Storage root `data/build3d/<project_id>/`; API prefix `/api/v1/build3d`; UI route `/build3d`
   ("Building Studio"). It uses the shared runtime from ADR 0006.
2. **Deterministic geometry first, LLM optional.** A form + presets fully define the house; a
   connected LLM may only fill the form from a sentence, and the user confirms it.
3. **Element generators emit box-based nodes** for: site outline, excavation pit, PCC bed,
   footing, column starter, plinth beam, column, beam, slab, wall with openings, lintel,
   stair flight, plaster layer, parapet. Detail levels `stage | floor | course | brick`; default
   `course` (walls in ~0.5 m bands). Budget: keep visible faces ≤ ~5,000 per frame at 720p.
4. **Timeline and overlays live in the Scene**: stage time windows, per-element appear order,
   camera keyframes (orbit per stage + final reveal), overlays (stage title, "Day N") drawn with
   a built-in 8×8 bitmap font (`scene3d/text.py`) — no Pillow, no new dependency.
5. **Renderer behind the `SceneRenderer` port.** For v1 the backend is the extended in-repo
   software rasterizer. Other backends can be added without changing `build3d`.
6. **Phase 0 spike gates Phase 1.** Before building the domain, render a hardcoded 5-storey box
   house (~300–600 boxes), 144 frames at 720p, with stage visibility, camera keyframes and a
   text label. Pass: ≤ 1 s/frame and a clearly readable building. Fail: switch to Option C.
7. **glTF export per stage** (reuse `studio3d/gltf.py`) is kept as an output for external tools.

### Renderer options compared

| Option | Visual quality | Runtime / adoption cost | Constraints | Risk |
|---|---|---|---|---|
| **A. Extend in-repo software rasterizer** (chosen for v1) | Stylized flat shading, crisp silhouettes; no shadows; transparency via per-face alpha possible | None; measured 0.16–0.34 s/frame at 720p for 1.8–4.8k faces; 60 s clip ≈ 4–8 min CPU | Pure Python, CPU-only, 3-channel output | Perceived quality; face budget |
| B. Blender headless (Cycles CPU; Eevee needs GPU/GL) | Photoreal lighting, shadows, materials | Blender install + owner approval; second scene format + exporter; Cycles CPU minutes per frame at 720p | Free/open-source (allowed by policy) but not installed | Render time makes multi-minute videos impractical on CPU |
| C. three.js inside the existing Remotion/Chromium worker | Good lighting and shadows; HTML text overlays free; camera via three | npm packages (`three`, `@remotion/three`); scene description in JS/TS; SwiftShader software WebGL speed unknown; debugging WebGL in headless Chromium | Free; needs owner approval for npm install | Frame-time unknown until measured; two languages for one scene |
| D. Project 3D faces to SVG and reuse V1 Remotion pipeline | Clean vector look, text trivial | Painter's-algorithm depth sorting of thousands of moving polygons is fragile and slow | Reuses V1 | Visual artefacts (sorting errors) in dense scenes |

**Why A now:** it is the only option with zero new dependencies and measured speed that keeps a
1–5 minute video within minutes of CPU time, and it already exists and is tested. The main
weakness (no shadows / flat look) is exactly what the Phase 0 spike lets the owner judge on real
stills before more code is written. Options B and C remain reachable as `SceneRenderer`
implementations; C is the first fallback if the spike fails on quality or speed.

### Revisit triggers

- Spike frame time > 1 s/frame at 720p, or owner judges the look unacceptable → Option C.
- A requirement appears for realistic materials, shadows, glass or night scenes → Option C/B.
- A requirement appears for brick-level close-ups → render close-ups outside the software
  rasterizer (B/C) while keeping stage-level video on A.

## Consequences

Positive
- The vertical adds a new package, route file and data root; V1 and V2A behaviour is untouched.
- No new dependency; offline; deterministic output for the same spec.
- Stage stills can be produced early (P2) before video support, giving quick feedback.

Negative
- Default video will look like a clean architectural massing model, not a photoreal render.
- The 5,000-face budget rules out per-brick animation of the whole house on this backend.
- Text limited to ASCII bitmap glyphs; no rupee/unicode labels without a wider font table.

## Open questions (defaults assumed)

- Inputs: plot size, floors, floor height, structure preset, finishes (assumed). A plot or
  floor-plan image is out of scope for v1.
- "Finished" state: plaster, paint, floor finish, door/window frames (assumed).
- Camera: orbit per stage + final reveal orbit (assumed).

## Related

- ADR 0006: Verticals as domain packages over one engine
- ADR 0001 / ADR 0005: VSDL and Remotion for V1
- `docs/plan/architecture-roadmap.md` §5, §6, §8
