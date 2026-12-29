# Vector animation guide

The vector line turns an idea into scripted, storyboarded, VSDL-compiled scenes and an MP4 rendered by the Remotion worker (`renderer/`) and ffmpeg. It is the default production line on the **Produce** page (`/`).

## Create a run

The Produce form sends a brief to `POST /api/v1/runs` with `line: "vector"`. Fields:

| Field | Values | Notes |
|---|---|---|
| `idea` | free text | The story required in the video |
| `title` | free text | Optional title |
| `duration_seconds` | 8 s – 3 h (10800 s), default 20 s | Plan station answers carry the per-scene breakdown; videos do not need to be short |
| `aspect` | `16:9`, `9:16`, `1:1` | 16:9 default |
| `style` | `cinematic`, `documentary`, `minimal`, `ad` | Narrative tone |
| `platform` | see table below | Asked in the run form; platform guidance is written to `answers.platform_guidance` when accepted |
| `accept_platform_advice` | boolean | When false, the brief stays exactly as entered |
| `vector_styles` | one or more of the 26 preset ids | Shown in the **Animation styles** dropdown (open by default, with loading/error/retry states); unknown ids are rejected |
| `language` | any of the 47 supported language codes (default `en`) | Chosen in the **Video language** selector; the script, plan, VSDL, titles, wrapping, fonts and RTL direction all follow it |
| `style_rules` | list of `{style, scene_kind, keywords}` | Each rule's style must be one of the selected presets; at least one style must be selected before rules can be added |

Scene length and count are computed by `scene_count_for` (`src/pvse/production/vector_line.py`): videos up to 32 s use one scene per 4 s, longer videos use 8 scenes plus one per 10 s beyond 32 s; the plan station may supply its own `scene_count`. Frame rate is fixed at 30 fps, minimum scene length is 1 s (30 frames). Hard ceiling: `MAX_SCENES = 1080`.

## Publishing platform advice

`src/pvse/production/platforms.py` holds the platform profiles: `tiktok`, `youtube_shorts`, `instagram_reels`, `youtube`, `linkedin`, `facebook`, `x`, and `none` (see `GET /api/v1/platforms`). Each profile carries aspect, suggested duration, a 3-second hook and tips. `POST /api/v1/platforms/recommend` returns advice for the form without changing the brief.

`apply_choice` applies the advice only when `accept_platform_advice` is true. Durations inside the vector line's bounds (8 s – 3 h) are kept as entered, so a 3-hour request stays 3 hours; only a missing or out-of-bounds duration is replaced by the platform's suggestion. The chosen platform's guidance is stored in `answers.platform_guidance`, which the plan-station prompts read.

## Animation styles (26 presets)

`GET /api/v1/vector-styles` returns the presets and scene kinds used by the Produce dropdown. Presets are defined in `src/pvse/production/vector_styles.py`; their SVG background art is drawn by `src/pvse/production/vector_looks.py` and their per-effect values are compiled into the scene props by `vsdl.py` and rendered in `renderer/src/SceneComposition.tsx`.

| id | Label | Category | Look | Effect tags |
|---|---|---|---|---|
| `vector` | Clean Vector | Core vector | clean | — |
| `motion_graphics` | Kinetic Motion Graphics | Motion | clean | Glow / bloom, Directional light sweep, Smear frames on fast moves |
| `simple` | Simple Flat | Minimal | clean | — |
| `flat` | Flat Design | Minimal | clean | — |
| `cutout` | Paper Cutout | Paper & craft | paper | Animated film grain, 2.5D parallax depth, Depth of field |
| `whiteboard` | Whiteboard Animation | Hand-drawn | paper | Animated film grain, Line boil (12 fps) |
| `silhouette` | Silhouette | High contrast | clean | Glow / bloom, Directional light sweep, Vignette |
| `line_art` | Ink Line Art | Hand-drawn | sketch | Animated film grain, Line boil (12 fps) |
| `isometric` | Isometric 2.5D | 3D-like | isometric | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field |
| `claymation` | Claymation | 3D-like | clay | Vignette, Animated film grain, Line boil (12 fps), 2.5D parallax depth, Depth of field |
| `paper` | Paper Craft | Paper & craft | paper | Animated film grain, 2.5D parallax depth, Depth of field |
| `pop_up` | Pop-Up Book | Paper & craft | paper | Glow / bloom, Animated film grain, 2.5D parallax depth, Depth of field |
| `cel_shaded` | Cel Shaded (Anime) | Anime | cel | Glow / bloom, Directional light sweep, Animated film grain, 2.5D parallax depth, Depth of field |
| `watercolor` | Watercolor | Hand-drawn | watercolor | Animated film grain, 2.5D parallax depth, Depth of field |
| `sketch` | Pencil Sketch | Hand-drawn | sketch | Animated film grain, Line boil (12 fps) |
| `retro` | Retro Pixel | Retro & digital | retro | Glow / bloom, Animated film grain, Halftone texture |
| `glitch` | Digital Glitch | Retro & digital | glitch | Glow / bloom, Directional light sweep, Animated film grain, Halftone texture, Smear frames on fast moves |
| `neon` | Neon Cyberpunk | Retro & digital | neon | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field, Smear frames on fast moves |
| `abstract` | Abstract Geometric | Abstract | clean | Directional light sweep, Smear frames on fast moves |
| `particle` | Particle System | Abstract | clean | Glow / bloom, Directional light sweep, Animated film grain, 2.5D parallax depth, Depth of field |
| `data_viz` | Data Visualization | Data | clean | Glow / bloom |
| `cosmic_nebula` | Cosmic Nebula | Cinematic FX | cosmic | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field, Smear frames on fast moves |
| `glass_morphism` | Glass Morphism | Cinematic FX | glass | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field, Smear frames on fast moves |
| `liquid_gradient` | Liquid Gradient | Cinematic FX | liquid | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field, Smear frames on fast moves |
| `risograph` | Grainy Risograph | Paper & craft | riso | Animated film grain, Halftone texture, Line boil (12 fps), 2.5D parallax depth, Depth of field |
| `bold_action` | Bold Flat Action | Hand-drawn | action | Glow / bloom, Directional light sweep, Vignette, Animated film grain, 2.5D parallax depth, Depth of field, Smear frames on fast moves |

Every preset also sets an easing curve (`cubic_out` by default; `expo_out` and `back_out` on kinetic/cinematic presets). The remainder motion starts in `domain/animation_styles.py`.

## Scene rules: how one style is picked per scene

`resolve_scene_styles(scenes, styles, rules)` in `vector_styles.py`:

1. If no valid style is selected, every scene falls back to `cinematic`.
2. If no targeted rules exist, the selected styles alternate scene by scene in the order chosen.
3. Otherwise each scene gets a kind from `scene_kind_for`: first scene = `opening`, last scene = `ending`; an interior scene whose text contains a digit or a data word (percent, growth, million, half, ratio, …) = `data`; text containing a turn/danger word (but, suddenly, problem, crisis, collapse, storm, …) = `climax`; everything else = `explainer`.
4. Resolution order: a rule whose `scene_kind` equals the scene's kind wins; then a rule whose `keywords` appear in the scene text; then an `any` catch-all rule; remaining scenes use the first selected style. Rules with a style not in the selected list are ignored.

Scene kinds in the API payload: `any`, `opening`, `data`, `climax`, `explainer`, `ending`.

## Cinematic effects in the renderer

`SceneComposition.tsx` implements the effect values (`bloom`, `light_sweep`, `vignette`, `grain`, `halftone`, `boil`, `parallax`, `depth_of_field`, `smear`, `easing`):

- Glow / bloom — additive radial glow layers behind bright shapes.
- Directional light sweep — a soft highlight band that moves across the frame.
- Vignette — darkened frame corners.
- Animated film grain — per-frame noise overlay.
- Halftone texture — dot-pattern shading.
- Line boil (12 fps) — outline wobble that steps at 12 changes per second.
- 2.5D parallax depth and depth of field — layers offset in Z-space with background blur.
- Smear frames on fast moves — stretched shapes on 1–2 frame transitions.
- Easing — cubic out, expo out or back out on entrances.

## Stations and checkpoints

The vector line has six stations in order:

| Station | Kind | Checkpoint | What it produces |
|---|---|---|---|
| `plan` | assisted (LLM / colony / template) | yes | Script and scene beats, scene count and durations |
| `storyboard` | deterministic | yes | Per-scene SVG layers, captions and layout (`design.py`) |
| `vsdl` | deterministic | no | VSDL document validated against the schema and semantic rules |
| `preview` | deterministic | yes | Contact sheet of up to 24 sampled scenes (`PREVIEW_MAX = 24`) |
| `render` | deterministic | no | Frames, segments, final MP4 joining |
| `verify` | deterministic | no | ffprobe check of duration, width, height and `probe: "mp4"` |

The colony layer (`src/pvse/colony/`, `production/vector_colony.py`) wraps the plan station: it splits the plan into checkable units (outline, title, scene writers, background motif, captions), samples `k` candidates per unit, runs critic votes and repairs failed units. Settings are environment-driven (`settings_from_env` in `colony/sampler.py`): `PVSE_COLONY` (default on; `0`/`false`/`off`/`no` disables), `PVSE_COLONY_K` (samples per unit, default 3), `PVSE_COLONY_CRITICS` (default 2), `PVSE_COLONY_PARALLEL` (default 3), `PVSE_COLONY_REPAIRS` (repairs per failed unit, default 1), `PVSE_COLONY_UNIT_TIMEOUT` (seconds, default 90) and `PVSE_COLONY_TOKEN_BUDGET` (default 60,000). When only one local model is available and no explicit `K`/critics are set, the layer switches to its `single_local` profile (1 sample, 1 critic).

Approving a checkpoint advances the run; requesting changes records a revision and reruns the station; `POST /api/v1/runs/{run_id}/retry` retries a failed run.

## Long renders, segments and pause/resume

- The output resolution is read from the saved video setting (`GET/PUT /api/v1/settings/video`, default `1080p` = 1920×1080). Presets: `480p` (854×480), `720p` (1280×720), `1080p` (1920×1080), `1440p` (2560×1440), `2160p` (3840×2160), or custom even dimensions from 240 to 4320. Set it in **Settings → Everyday → Resolution** or the resolution control beside the Produce/build forms.
- A render longer than 30 minutes (`RENDER_SEGMENT_SECONDS = 1800`) is rendered in 30-minute segments and joined with ffmpeg. `PVSE_RENDER_SEGMENT_SECONDS` overrides the segment length.
- Any output longer than 1 minute (`PAUSE_GRANULARITY_SECONDS = 60`) is rendered in 60-second chunks so a pause takes effect within about one chunk. `POST /api/v1/runs/{run_id}/pause` sets the pause request; the runner finishes the current chunk, saves finished segments and marks the run `paused`. `POST /api/v1/runs/{run_id}/resume` continues from the next unfinished segment. A paused run stays paused after the app restarts; a station interrupted mid-render is recovered on engine startup.
- On completion the run record reports `duration_seconds`, expected duration, width, height and an ffprobe check (`probe: "mp4"` or `"unavailable"`).

## Output files

Each run directory (`<data root>/runs/<run_id>/`) contains the station artifacts. The final video is served at:

```text
GET /api/v1/runs/{run_id}/file/{path}
```

and shown on the run page (`/runs/:runId`) with play/download controls. The **Review Runs** page (`/runs`) lists all runs with filters and allows deleting finished runs (`DELETE /api/v1/runs/{run_id}`; running work returns 409).
