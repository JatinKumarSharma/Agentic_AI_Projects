# 3D Character Studio — Implementation Plan

Status: in progress. Living document: tick a box in `§10 Progress tracker` as each item lands;
update `Status:` per milestone. Every implementation step references an ID (`M1.2`, `M4.1`, …).

## 1. Goal

A **separate subsystem** from the vector-animation pipeline (`src/pvse/production`). It builds
3D characters **part by part** (head, neck, torso, pelvis, arms, hands, legs, feet, and optional
extras), makes them **movable** (rigged with a skeleton, posed, animated with keyframes), and
renders them to **videos or single images** of any length. It runs fully locally on CPU with no
GPU and no external binary except `ffmpeg` (already on PATH on this machine).

The user drives it for one particular project, so projects are first-class: everything lives
under `data/studio3d/<project_id>/`, never inside `data/productions/`.

### Non-goals for v1
- Photoreal skin/cloth simulation, sculpting brush tools, free-form mesh editing.
- Running Blender headless (Blender is not installed; a glTF export gives that path later).
- Mixing 3D characters into vector-animation VSDL scenes (separate subsystem by request).

## 2. Environment facts (verified)

| Item | Value |
|---|---|
| Blender | not installed (the path in `renderer/blender/adapter.py` does not exist) |
| ffmpeg | 9.1-full_build, on PATH (`ffmpeg -version` works) |
| Python | 3.14.7, project `.venv` |
| numpy / Pillow / trimesh | not installed — subsystem uses **stdlib only** |
| Existing 3D hook | `src/pvse/renderer/blender/adapter.py` (adapter only, not touched) |

Consequence: the renderer is a **pure-Python software rasterizer** writing PNG frames with a
zlib-based encoder, then ffmpeg encodes H.264 MP4. No new dependency needed.

## 3. Architecture (package layout)

New package `src/pvse/studio3d/` (importable as `pvse.studio3d`):

```
src/pvse/studio3d/
  __init__.py          # public exports
  math3d.py            # Vec3, Mat4 (4x4 row-major), helpers
  mesh.py              # Mesh (verts, faces, per-face material), transforms, merge, normals, bounds
  primitives.py        # ellipsoid, capsule, box, cylinder, cone, sphere
  material.py          # Material (base color, roughness/metalness for glTF)
  skeleton.py          # Bone, Skeleton, forward kinematics
  pose.py              # Pose (per-bone euler degrees + root offset), PoseLibrary
  character.py         # CharacterDef + CharacterBuilder: part-by-part assembly + validation
  skinning.py          # bind parts to bones (rigid or blend); skin vertex transform
  animation.py         # Track/Keyframe, clip evaluation, easing, preset ActionLibrary
  camera.py            # Camera (position, target, fov, up), look_at, projection
  raster.py            # software renderer: z-buffer, flat shading, culling
  png.py               # PNG encoder (stdlib zlib + struct)
  renderer.py          # Scene -> frames -> PNG files -> ffmpeg mp4; still image helper
  gltf.py              # glTF 2.0 (.gltf + .bin) export of character + skeleton + skin weights
  store.py             # ProjectStore: projects, characters, animations, renders on disk
  service.py           # high-level facade used by CLI/API/UI
  cli.py               # `python -m pvse.studio3d.cli` commands
```

Tests: `tests/unit/test_studio3d.py`.

## 4. Data model (JSON, all stored inside the project)

```
data/studio3d/
  <project_id>/
    project.json                  # {id, name, description, created_at, updated_at}
    characters/
      <char_id>.json              # CharacterDef: parts[], skeleton[], materials{}, poses{}
    characters/<char_id>.gltf     # exported glTF (+ <char_id>.bin)
    animations/<anim_id>.json     # Animation clip bound to a character
    renders/<render_id>/
        render.json               # {id, char_id, anim_id, camera, profile, status, frames, fps, output}
        frames/frame_0000.png ...
        video.mp4
```

### 4.1 CharacterDef (part by part)
```json
{
  "id": "hero",
  "name": "Hero",
  "units": "meters",
  "height": 1.8,
  "parts": [
    {"id": "torso", "primitive": "capsule", "bone": "spine",
     "size": {"radius": 0.16, "length": 0.42}, "position": [0, 1.18, 0],
     "rotation": [0, 0, 0], "material": "skin", "blend": 0},
    {"id": "head", "primitive": "ellipsoid", "bone": "head",
     "size": {"rx": 0.11, "ry": 0.13, "rz": 0.12}, "position": [0, 1.62, 0],
     "material": "skin"}
  ],
  "skeleton": [
    {"name": "root", "parent": null, "head": [0, 0.95, 0], "tail": [0, 1.0, 0]},
    {"name": "spine", "parent": "root", "head": [0, 1.0, 0], "tail": [0, 1.38, 0]},
    {"name": "neck", "parent": "spine", "head": [0, 1.38, 0], "tail": [0, 1.52, 0]},
    {"name": "head", "parent": "neck", "head": [0, 1.52, 0], "tail": [0, 1.78, 0]},
    ...
  ],
  "materials": {"skin": {"color": "#e0ac69"}, "shirt": {"color": "#3b6ea5"}},
  "poses": {"T": {"bones": {...}}, "idle": {"bones": {...}}}
}
```
`Part.blend` (0..1) optionally blends a part between its own bone and its parent bone.
Primitives v1: ellipsoid, capsule, box, cylinder, cone.

### 4.2 Skeleton
- Bone: `name`, `parent` (name or null), rest `head`/`tail` world-space points (Y-up, meters,
  character stands on y=0 facing +Z). Length = |tail-head|.
- World transform of a bone = parent_world · T(head_local) · R(local rotation) where
  `head_local` is the rest head in parent-bone space. A pose supplies **Euler XYZ degrees**
  (x=pitch, y=yaw, z=roll) per bone; unposed bones inherit parent transform.
- Apply order per frame: pose → forward kinematics → skin every part's vertices by its bone's
  (bone_world · inverse(rest_world)) delta so rest mesh stays at rest when pose is zero.

### 4.3 Animation clip
```json
{"id": "wave", "character": "hero", "fps": 24, "duration": 3.0, "loop": true,
 "tracks": [
   {"bone": "r_upper_arm", "path": "rotation", "keys": [
      {"t": 0.0, "value": [0, 0, 0], "ease": "inout"},
      {"t": 0.6, "value": [0, 0, -120], "ease": "inout"},
      {"t": 1.2, "value": [0, 0, 0], "ease": "linear"}]}
 ],
 "root_motion": {"path": "position", "keys": [{"t":0,"value":[0,0,0]}, {"t":3,"value":[0,0,2]}]}}
```
- `path` ∈ {rotation, position (root offset only), scale}.
- Easing: `linear`, `inout` (smoothstep), `in` (t²), `out` (1-(1-t)²).
- Built-in actions in code: `idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`.
- Interpolation: piecewise after easing; missing bone tracks keep rest pose.

### 4.4 Camera and profiles
- Camera: `position [x,y,z]`, `target [x,y,z]`, `fov_deg` (vertical, default 40), `up` = +Y,
  `ortho` optional; helper `frame_character(character, view="front"|"three_quarter"|"side")`.
- Profiles: `draft` 480×270 @ 12 fps, `preview` 640×360 @ 24 fps, `hd` 1280×720 @ 24 fps.
  Renderer fields: `background` (hex), `light` direction + intensity, `ambient`.

## 5. Algorithms (minute detail, so implementation is mechanical)

### 5.1 Math (`math3d.py`)
- `Vec3` = tuple[float,float,float]; add, sub, mul, dot, cross, length, normalize, lerp.
- `Mat4` = 16-tuple row-major; `mat_mul`, `mat_vec_point` (w=1), `mat_vec_dir` (w=0),
  `translate`, `scale`, `rotate_x/y/z(deg)`, `rotate_euler(x,y,z)` = Rz·Ry·Rx,
  `look_at(eye, target, up)`, `perspective(fov_y, aspect, near, far)`, `inverse(m)` general 4x4.

### 5.2 Primitives (`primitives.py`)
Each returns `Mesh` centred at origin, Y-up, counter-clockwise faces (outward normal):
- `ellipsoid(rx, ry, rz, seg=16, rings=10)` — lat/long grid, poles as triangles.
- `capsule(radius, length, seg=16, rings=4)` — cylinder along Y with hemispherical caps;
  total height = length + 2*radius.
- `cylinder(radius, height, seg=16, cap=True)`; `cone(radius, height, seg=16)`.
- `box(sx, sy, sz)` — 8 verts, 6 quads.
- `Mesh.transform(mat)` applies to vertices; `Mesh.merge(other)`; `Mesh.bounds()`;
  `Mesh.triangulate()` for the rasterizer.

### 5.3 Character assembly (`character.py`)
- `CharacterDef` dataclass + `from_dict/to_dict`.
- `CharacterBuilder`: `from_humanoid(height=1.8, build="average")` seeds default humanoid parts +
  skeleton; `set_part(id, ...)`, `add_part(Part)`, `remove_part(id)`, `attach(part_id, bone)`,
  `mirror_part(id, suffix="_r")`, `build() -> CharacterDef`.
- Validation (`validate_character(def) -> list[str]`): non-empty parts, unique part ids, every
  part.bone exists, parents exist, no cycles, materials exist, sizes > 0, exactly one root bone.
- `assemble_rest_mesh(def) -> AssembledMesh`: transform each part primitive by position/rotation,
  merge, keep per-face material and per-vertex ownership (bone index + blend + parent index).
- Default humanoid constants `DEFAULT_HUMAN_PARTS` / `DEFAULT_HUMAN_BONES` in `character.py`:
  pelvis, torso, neck, head, 2 eyes, 2 upper arms, 2 forearms, 2 hands, 2 thighs, 2 shins, 2 feet;
  bones: root → pelvis → spine → chest → neck → head; chest → l_/r_upper_arm → forearm → hand;
  pelvis → l_/r_thigh → shin → foot.

### 5.4 Skinning (`skinning.py`)
- Per vertex: `bone`, optional `blend` w toward parent bone.
- For pose P: `M_b = fk(P)[bone] @ inverse(rest_world[bone])`.
- vertex' = lerp(M_bone · v, M_parent · v, blend). Normals recomputed from deformed faces.
- Shoulders and hips use blend ~0.3; hands, feet, head rigid.

### 5.5 Renderer (`raster.py` + `renderer.py`)
- Per frame: build posed world mesh; transform by `view @ projection`; reject triangles behind
  near plane; back-face cull; flat shading `I = ambient + intensity * max(0, dot(n, light))`;
  rasterize with edge functions + 1/z z-buffer into RGB buffer; encode PNG.
- Still image: `render_still(scene, path)`.
- Video: ffmpeg `-y -framerate <fps> -i frames/frame_%04d.png -c:v libx264 -pix_fmt yuv420p
  -crf 18 -movflags +faststart video.mp4`; non-zero exit raises with stderr tail.
- Target: preview 640×360, ≤ 4 000 triangles at ≥ 4 fps; optimization via per-triangle bbox
  and local bindings.
- Cancellation hook: optional `should_cancel()` callback checked per frame.

### 5.6 glTF export (`gltf.py`)
- glTF 2.0 JSON + external `.bin`: mesh primitives per material, POSITION/NORMAL accessors,
  indices, nodes + joints, `skins` with `inverseBindMatrices`, PBR baseColorFactor materials.
- Self-validated structurally in tests (byte lengths, accessor counts).

### 5.7 Store and service (`store.py`, `service.py`)
- `ProjectStore(root=Path("data/studio3d"))`: create/list/get/delete project, save/load
  character, save/load animation, render dir + render.json status (`queued`/`rendering`/
  `completed`/`failed`), list renders.
- `Studio3DService(store)`: create project, create character (template human), add/remove part,
  apply pose, create animation (preset), render (sync for CLI/tests; `render_async` via
  `asyncio.to_thread`), render still.

## 6. API endpoints (`src/pvse/api/routes/studio3d.py`)

All under `/api/v1/studio3d`:
```
GET    /projects
POST   /projects {name, description?}
GET    /projects/{pid}
GET    /projects/{pid}/characters
POST   /projects/{pid}/characters {name, template="human"}
GET    /projects/{pid}/characters/{cid}
PUT    /projects/{pid}/characters/{cid}          # validated replacement
POST   /projects/{pid}/characters/{cid}/export   -> {"path": ...gltf}
GET    /projects/{pid}/animations
POST   /projects/{pid}/animations {character, name, preset, duration?}
POST   /projects/{pid}/renders {character, animation?, camera?, profile="preview", duration?}
GET    /projects/{pid}/renders
GET    /projects/{pid}/renders/{rid}
GET    /projects/{pid}/renders/{rid}/video
```
Wired into `src/pvse/api/main.py` next to existing routers.

## 7. CLI (`src/pvse/studio3d/cli.py`)

```
py -m pvse.studio3d.cli project new <name>
py -m pvse.studio3d.cli character new <project> <name> [--template human] [--height 1.8]
py -m pvse.studio3d.cli character parts <project> <name>
py -m pvse.studio3d.cli character export <project> <name> [--out file.gltf]
py -m pvse.studio3d.cli anim new <project> <character> <name> [--preset idle|walk|run|wave|jump|dance] [--duration 3]
py -m pvse.studio3d.cli render <project> <character> --anim <name|-> --profile preview|draft|hd --view front|three_quarter|side --duration 3
py -m pvse.studio3d.cli still <project> <character> --view three_quarter --out file.png
```
Concise output line per command; non-zero exit on validation error.

## 8. Studio UI (M7, pvse-studio)

- New sidebar entry **"3D Studio"** (route `/studio3d`), separate from Produce.
- Project list → project view with:
  - Character card: part list (name, bone, primitive, colour swatch), Add part / Remove,
    height slider, template picker, "Export glTF".
  - Motion card: preset picker, duration, fps.
  - Render card: view buttons (Front, Three-quarter, Side), profile (Draft/Preview/HD), Render
    button, progress line, result `<video controls>`.
- Thin `api.ts` methods; no new deps; one-line plain-English explanation under each card.
- `npm run type-check` and `npm run build:main` must pass.

## 9. Milestones, acceptance criteria, risks

- **M1 geometry** — math + mesh + primitives. *Accept*: mat4 inverse/look_at tests, outward
  winding, primitive bounds, assembled ellipsoid radii.
- **M2 character** — builder, default human, validation, assemble. *Accept*: full part + bone
  set; every part maps to a bone; validation catches each error class; height ≈ requested.
- **M3 rig** — FK, pose, skinning. *Accept*: zero pose = rest; rotating an arm bone moves arm
  and hand only; blended part moves partially.
- **M4 animation** — tracks, easing, presets. *Accept*: exact key-time values, loop wrap,
  every preset non-empty; root motion moves whole character.
- **M5 renderer** — raster + PNG + ffmpeg. *Accept*: still PNG valid and non-uniform; 24-frame
  MP4 is h264 with expected frame count; timing printed (no wall-clock assert).
- **M6 export/store/CLI/API** — glTF valid structure; store roundtrip; CLI help + end-to-end CLI
  render; API routes via TestClient on tmp store root.
- **M7 UI** — type-check + build:main pass; page checked at 390/1280 if browser available, else
  HTTP only and say so.
- **Final check** — full pytest with coverage gate (≥ 90%), studio type-check/build:main, smoke
  render of `data/studio3d/demo/...` mp4.

Risks / mitigations:
- Pure-Python rasterizer speed → small preview profiles by default, culling, bbox rastering,
  background tasks for long renders.
- glTF correctness → structural self-check; documented as Blender/three.js import path.
- No Blender locally → glTF bridge documented.

## 10. Progress tracker

- [x] Survey environment
- [x] This plan document
- M1:
  - [x] M1.1 `math3d.py`
  - [x] M1.2 `mesh.py`, `material.py`
  - [x] M1.3 `primitives.py`
  - [x] M1.4 tests for M1 (in `tests/unit/test_scene_production.py`, `TestStudio3DMath` + `TestStudio3DPrimitives`; a new test file was not created because new files needed approval)
- M2:
  - [x] M2.1 `character.py` dataclasses + default human table
  - [x] M2.2 `CharacterBuilder` + validation
  - [x] M2.3 `assemble_rest_mesh` with vertex ownership
  - [x] M2.4 tests for M2 (`TestStudio3DCharacter`)
- M3:
  - [x] M3.1 `skeleton.py` FK
  - [x] M3.2 `pose.py` + `skinning.py`
  - [x] M3.3 tests for M3 (`TestStudio3DSkeleton`)
- M4:
  - [x] M4.1 `animation.py` tracks/easing/evaluate
  - [x] M4.2 preset action library (`idle, walk, run, wave, jump, nod, turn, dance`)
  - [x] M4.3 tests for M4 (`TestStudio3DAnimation`)
- M5:
  - [x] M5.1 `camera.py`
  - [x] M5.2 `png.py`
  - [x] M5.3 `raster.py`
  - [x] M5.4 `renderer.py` (still, frames, ffmpeg)
  - [x] M5.5 tests for M5 + timing measure (`TestStudio3DRender`, `TestStudio3DGltfStore`)
- M6:
  - [x] M6.1 `gltf.py`
  - [x] M6.2 `store.py` + `service.py`
  - [x] M6.3 `cli.py`
  - [x] M6.4 API routes + router wiring
  - [x] M6.5 tests for M6 (`TestStudio3DService`, `TestStudio3DCli`, `TestStudio3DApi`)
- M7:
  - [x] M7.1 studio API client methods
  - [x] M7.2 3D Studio page + sidebar entry
  - [x] M7.3 type-check + build:main
- [x] Final: full pytest + coverage gate (93.51% with the studio3d tests; 278 passed, 2 skipped, 1 unrelated failure `test_blender_render_preview_stub` because the temp Blender exe is missing on disk), end-to-end demo render written to `data/studio3d/demo/`
