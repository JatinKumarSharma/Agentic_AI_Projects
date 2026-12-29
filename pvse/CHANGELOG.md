# Changelog

All notable changes to PVSE will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased]

### Changed (documentation)
- Full documentation set brought up to the current architecture: getting started, vector animation (26 styles, scene rules, cinematic looks, long-form, pause/resume), Building Studio with the 3D walkthrough, Character Studio, Settings and models, troubleshooting, configuration reference, module map, how-runs-work explanation, complete 83-path API index (101 routes), updated local deployment runbook, README and changelog.
- `docs/plan/architecture-roadmap.md` §3.0 refreshed with the 2026-12-28 subsystems (styles/looks, resolution, pause/resume, settings, theme), tracker row T40.

## [1.0.0] - 2026-12-28

### Added
- **Vector animation styles and scene rules**: 26 presets with per-scene rules (opening, data, climax, explainer, ending or keywords) selectable from the **Animation styles** dropdown in Produce; `GET /api/v1/vector-styles`.
- **Cinematic vector looks and effects**: per-style SVG background/title art (`vector_looks.py`) and a renderer effect layer — glow/bloom, directional light sweep, vignette, animated film grain, halftone, 12 fps line boil, 2.5D parallax with depth of field, smear frames, and cubic/expo/back easing — across all 26 presets.
- **Video resolution setting**: 480p, 720p, 1080p (default), 1440p, 2160p or custom even sizes 240–4320; `GET/PUT /api/v1/settings/video`, panel in Settings → Everyday and beside render forms.
- **Complete Settings page** with tabs Everyday, Models & keys, Routing, GPU offload and Advanced: all 22 provider presets (including SambaNova), multi-key connections, local runtime detection (8 runtimes), curated model catalog, task-based routing, model downloads, storage folder, GPU accounts and quota, model files on disk, environment overview.
- **Pause and resume for long renders**: outputs longer than 1 minute render in 60-second chunks; `POST /api/v1/runs/{run_id}/pause` and `/resume`; paused runs survive app restarts and resume from the next unfinished segment.
- **Platform advice for run forms**: 8 platform profiles, `POST /api/v1/platforms/recommend`, accepted advice written to `answers.platform_guidance`; durations inside a line's bounds (8 s – 3 h) are kept as entered.
- **Building Studio walkthrough**: "Explore in 3D — walk inside" opens the finalized building as a first-person Three.js world (`/build3d/:projectId/walk`, `GET /api/v1/build3d/projects/{project_id}/world`).
- **Long building videos**: parallel workers (`PVSE_RENDER_WORKERS`, up to 8 by default) and segmented rendering.
- **Kaggle GPU offload** (optional): multi-account credentials, weekly quota ledger, self-contained kernel bundle, modes `auto` / `kaggle` / `off`, local CPU fallback.
- **3D characters**: primitives-based character builder, rig and skinning, 8 animation presets (`idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`), 4 camera views, render profiles up to 2160p, glTF export.
- **Math proof register** (`tests/unit/test_math_proofs.py`, `docs/plan/math-proofs.md`) and schema corpus tests.
- **Self-contained Windows installer**, desktop shortcuts and app icon.

### Changed
- UI theme switched to warm paper, ink and golden yellow (`#EAB308`) for buttons and accents; removed red/vermilion accents.
- Vector line now renders in 30-minute segments for long films (up to 3 hours) and verifies output with ffprobe.

### Fixed
- Platform advice no longer shrinks a long requested duration that is within the line's bounds.
- Vector resolution tests isolated from the user's saved settings via a temporary `PVSE_SETTINGS_FILE`.

## [0.1.0] - 2026-12-15

### Added
- Initial project scaffolding
- VSDL v1.0 schema, validator and test corpus
- Asset registry, renderer adapter interface, FastAPI API, PostgreSQL storage, CI pipeline
- Initial docs: ADRs 0001–0005, VSDL spec, guides
