# Renderer Adapter Guide

Renderer adapters convert a compiled VSDL intermediate representation into renderer-specific output. Each adapter implements the `RendererAdapter` interface in `src/pvse/renderer/interface.py`. The platform service layer selects an adapter through the registry; the Studio's vector, building and character lines call their own rendering paths directly (`production/render.py` for Remotion, `scene3d/` and `studio3d/` for 3D).

## Creating a new adapter

1. Implement `RendererAdapter` (or subclass `ExternalAdapter` in `src/pvse/renderer/external_base.py` for an external command-line renderer).
2. Declare `renderer_id`, `supported_profiles` and `capabilities`.
3. Implement `validate(scene_doc)`, `estimate(scene_doc, profile)`, `compile(scene_doc, asset_resolver)`, `render_preview(...)`, `render_final(...)`, `cancel(job_id)`, `get_status(job_id)` and `cleanup(job_id)`.
4. Register it in `create_default_registry()` (`src/pvse/renderer/registry.py`) or supply it to `RendererRegistry(adapters=[...])`.

`select_renderer(scene_doc, profile, adapters)` (`selection.py`) filters to adapters that support the profile, penalises adapters with unsupported features from `validate()`, prefers adapters that meet the profile's width, and returns the highest score; it raises `ValueError` when no adapter supports the profile.

## Available adapters

| Adapter id | Module | Supported profiles | Best for |
|---|---|---|---|
| `remotion` | `src/pvse/renderer/remotion/` (`adapter.py`, `compiler.py`, `resolver.py`) | `draft`, `preview`, `review`, `production`, `master` | 2D vector, timeline composition, VSDL motion graphics |
| `rive` | `src/pvse/renderer/rive/adapter.py` | `draft`, `preview`, `production` | Pre-built Rive animations |
| `blender` | `src/pvse/renderer/blender/adapter.py` | `draft`, `preview`, `production` | 3D procedural scenes (`PVSE_BLENDER_EXE`) |
| `manim` | `src/pvse/renderer/manim/adapter.py` | `draft`, `preview`, `production` | Mathematical diagrams and explainers |

The registry also exposes `get(renderer_id)`, `list()` and `select(profile_name)`. Render jobs are cached through `renderer/cache.py`.

## Platform render profiles

Profiles are `RenderProfile(name, width, height, frame_rate, quality_preset, enable_effects, enable_shadows)`; the defaults created by the platform services (`core/render_service.py`, `declarative/pipeline.py`, `queue/activities.py`) map:

| Profile | Resolution | Purpose |
|---|---|---|
| `draft` | 540p | Fast creative iteration |
| `preview` | 720p | Scene approval |
| `review` | 1080p | Complete video review (Remotion only) |
| `production` | 1440p | High-quality intermediate |
| `master` | 2160p | 4K delivery (Remotion only) |

## Studio renderers (separate from the adapter registry)

- **Vector** — `src/pvse/production/render.py` drives the Remotion worker (`renderer/src/render-worker.ts`); frames are rendered at the saved video resolution (`GET/PUT /api/v1/settings/video`, default 1920×1080 at 30 fps) and encoded/joined with ffmpeg.
- **Building** — `src/pvse/scene3d/` software rasterizer (16:9 at the saved resolution, 24 fps), PyTorch rasterizer via `PVSE_RENDER_DEVICE`, or Kaggle GPU offload.
- **Characters** — `src/pvse/studio3d/renderer.py` profiles: `draft` 480×270 @ 12 fps, `preview` 640×360 @ 24 fps, `hd` 1280×720, `fullhd` 1920×1080 and resolution profiles `480p` 854×480, `720p`, `1080p`, `1440p`, `2160p` (24 fps).
