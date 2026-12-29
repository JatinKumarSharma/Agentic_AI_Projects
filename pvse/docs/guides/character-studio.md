# Character Studio guide

Character Studio builds a 3D human character from primitive parts, lets you pose and animate it with named presets, renders still or video from four cameras, and exports the result as glTF. It has two entry points: the **3D Studio** page (`/studio3d`, project/part editor backed by `/api/v1/studio3d/*`) and the **character** production line (`line: "character"` in `/api/v1/runs`, which produces a checkpointed video run).

## Build a character

1. On **3D Studio**, create a **project** (a name is enough).
2. Create a **character** — `create_character` seeds a default human built from the primitive part list, with a height field (base human height 1.75 m).
3. Adjust the character by adding, editing or removing **parts**. Each part has:
   - `id` and `name`
   - `primitive`: `capsule` (limbs/torso: radius, length), `ellipsoid` (head/belly: rx, ry, rz), `sphere` (joint/ball: radius), `cylinder` (neck/hat: radius, height), `cone` (nose/spike: radius, height), `box` (block/shoe: sx, sy, sz) — see `SHAPES` in `Studio3DPage.tsx` and `src/pvse/studio3d/primitives.py`
   - a `bone` it is attached to (so moving a bone moves the part)
   - a `material` from the palette (skin, hair, shirt, trousers, shoes, …)
   - position (`x`, `y`, `z`) and size fields
4. The character is saved per project; `PUT /projects/{project}/characters/{character}` persists edits, `POST .../parts` adds a part and `DELETE .../parts/{part_id}` removes one.

## Rig, skin and animation

- `skeleton.py` defines the bone hierarchy (root, hips, spine, chest, neck, head, shoulders, arms, forearms, hands, thighs, shins, feet). `skinning.py` binds part vertices to bones; `pose.py` evaluates a pose from joint rotations.
- `animation.py` builds clips from named presets: **`idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`**. A clip is a list of keyframes per joint; `ease(kind, t)` applies `linear`, `smooth`, `ease_in`, `ease_out` or `back` (see the module for the exact curve set). `make_preset(name, duration_seconds, fps)` rejects unknown names with `ValueError`.
- The 3D Studio form defaults to preset `wave` with a 2-second duration; the character line defaults to `idle`, 12 fps (allowed 6–30), view `three_quarter`.

## Cameras and render profiles

- Camera views (`camera.VIEWS`): `front`, `three_quarter`, `side`, `back`.
- Render profiles (`renderer.PROFILES`): `draft` 480×270 @ 12 fps, `preview` 640×360 @ 24 fps, `hd` 1280×720 @ 24 fps, `fullhd` 1920×1080 @ 24 fps, plus resolution-named profiles `480p` 854×480, `720p` 1280×720, `1080p` 1920×1080, `1440p` 2560×1440, `2160p` 3840×2160 (all 24 fps). Pick any profile in 3D Studio; it defaults to `draft`.
- 3D Studio initialises the render profile from the saved video resolution when it is `480p`, `720p`, `1080p`, `1440p` or `2160p`; a custom saved size leaves it at the `draft` default.
- The character production line renders its video at the `preview` profile (640×360, 24 fps) with ground and shadows; stills are 480×270.
- Rendering runs on the pure-Python rasterizer, the PyTorch rasterizer when `PVSE_RENDER_DEVICE` is `auto`/`cpu`/`cuda`, or Kaggle GPU offload. `parallel.py` splits long animations across processes; `PVSE_RENDER_WORKERS` caps workers. `gpu_raster.py` is the PyTorch path; torch is imported lazily so the default install needs no torch.
- Output formats: MP4 animation, PNG still at the current pose, and glTF (`POST /projects/{project}/characters/{character}/export`, built by `gltf.py`, with a `.gltf` or `.glb`).

## Production-line runs

`build_character_line` (`src/pvse/studio3d/line.py`) has four stations:

| Station | Kind | Checkpoint | Output |
|---|---|---|---|
| `plan` | assisted | yes | Character definition, animation preset, camera view, fps |
| `stills` | deterministic | yes | 480×270 stills of the character |
| `render` | deterministic | no | MP4 of the preset animation (with ground and shadows) |
| `verify` | deterministic | no | Duration/frame probe of the rendered video |

The line validates the brief: an unknown animation preset, unknown view, or fps outside 6–30 is reported as an issue before rendering.

## API surface

All under `/api/v1/studio3d` (19 routes, see the [API index](../api/openapi.yaml)):

| Method & path | Purpose |
|---|---|
| `GET/POST /projects` | List and create 3D projects |
| `GET/DELETE /projects/{project}` | Project detail (characters, animations, renders) and delete |
| `GET/POST /projects/{project}/characters` | List and create characters |
| `GET/PUT /projects/{project}/characters/{character}` | Read and save a character |
| `POST /projects/{project}/characters/{character}/parts` | Add a part |
| `DELETE /projects/{project}/characters/{character}/parts/{part_id}` | Remove a part |
| `POST /projects/{project}/characters/{character}/export` | Export glTF |
| `GET/POST /projects/{project}/animations` | List and create animation clips |
| `GET/POST /projects/{project}/renders` | List and start renders |
| `GET /projects/{project}/renders/{render_id}` | Render status |
| `GET /projects/{project}/renders/{render_id}/still` | Final still image |
| `GET /projects/{project}/renders/{render_id}/video` | Render MP4 |

The engine CLI also exposes character rendering (`src/pvse/studio3d/cli.py`), and `pytest tests/unit/test_studio3d.py` covers geometry, skinning, presets and rendering.
