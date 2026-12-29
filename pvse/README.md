# PVSE — Programmatic Visual Storytelling Engine

> Turn ideas, scripts and building plans into editable, rendered videos on your own computer.

PVSE Studio is a local production studio: a FastAPI engine (`src/pvse/`) and a React/Electron app (`pvse-studio/`) for three production lines — **vector animation**, **building visualisation with a first-person 3D walkthrough**, and **3D characters**. It separates creative planning (language models, colony sampling, checkpoints where you approve or request changes) from deterministic rendering (Remotion + ffmpeg for vector; a shared 3D rasterizer for building and characters).

## What it can do today

- **Vector animation** — idea → script → storyboard → VSDL → preview → MP4. Videos from 8 seconds up to **3 hours**, split into 30-minute render segments and joined into one MP4. **26 animation style presets** (Clean Vector, Kinetic Motion Graphics, Isometric 2.5D, Claymation, Watercolor, Cel Shaded, Neon Cyberpunk, Cosmic Nebula, Glass Morphism, Liquid Gradient, Grainy Risograph, Bold Flat Action …) with **per-scene rules** (opening / data / climax / explainer / ending or keywords) and cinematic effects in the renderer: glow/bloom, light sweep, vignette, animated film grain, halftone, 12 fps line boil, 2.5D parallax with depth of field, smear frames and expo/back easing.
- **Pause and resume** — every output longer than 1 minute renders in 60-second chunks. Pause stops after the current chunk and saves finished segments; resume continues from the next one, even after closing and reopening the app.
- **Resolution setting** — 480p, 720p, 1080p (default), 1440p, 2160p or any even custom size from 240 to 4320: the default for new vector videos and pre-filled into Building Studio and 3D Studio's profile.
- **Building Studio** — plot/floor form → plan, elevation preview, stage stills, and a day-by-day construction video (excavation, PCC/footings/plinth, columns/beams/slabs, brick walls and lintels, plaster/finishes, roof, services, doors/windows) with workers, X-ray walls and stage ghosting. After the plan is finalized, **Explore in 3D — walk inside** opens the finished house as a first-person Three.js world.
- **3D characters** — assemble a human from primitive parts, rig and animate with 8 presets (`idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`), render stills/MP4 from four cameras or export glTF.
- **Complete Settings** — Everyday (resolution, language & region, storage folder, active model), Models & keys (22 API providers including SambaNova, Groq, OpenRouter, Gemini, Cerebras, Mistral and 8 auto-detected local runtimes; multi-key failover; curated small-model catalogue), Routing (per-task model choices), GPU offload (multi-account Kaggle, about 30 free hours/week each, modes `auto`/`kaggle`/`off`), Advanced (local runtimes, model files, environment, all providers). First-run setup shows one "Start here" free option.
- **Multilingual UI and videos** — 47 languages (the 23 requested ones first, including English, French, Spanish, Hindi, German, Japanese, Chinese, Russian, Polish, Swedish, Bengali, Telugu, Tamil, Gujarati, Marathi, Punjabi, Assamese, Kannada, Malayalam, Arabic, Mizo, Naga and Bhojpuri), RTL support for Arabic and script-aware fonts, word wrapping and text checks; the video language carries through script, plan, VSDL, SVG titles and subtitles.
- **Platform advice** — the run form asks where the video goes (TikTok, Shorts, Reels, YouTube, LinkedIn, Facebook, X); guidance reaches the plan station when accepted, and durations you enter within the line's bounds (8 s – 3 h) are kept as entered.
- **Checkpointed assembly-line runs** — approve or request changes at each station; failed stations can be retried; runs survive restarts.
- **Yellow theme** — warm paper, ink and golden-yellow (`#EAB308`) buttons and accents in light and dark modes.

## Quick start

**Windows installer:** run `pvse-studio/release/PVSE Studio Setup 1.0.0.exe`, then launch **PVSE Studio** from the Desktop shortcut. The installer bundles the engine, Node, ffmpeg and headless Chromium.

**From source (any OS):**

```bash
# Python 3.13 and Node.js 20+ are required
python3.13 -m venv .venv
.venv/bin/pip install -e .

# one command starts the engine API (:8000) and the Studio web UI (:3000)
./scripts/start-local.sh            # Windows: scripts\start-local.cmd
```

Open <http://127.0.0.1:3000>. `./scripts/start-local.sh --desktop` opens the Electron window instead; `make studio` is the same web start. On Windows, `scripts\install-desktop-shortcut.cmd` adds a Desktop/Start Menu launcher with the app icon. `cd pvse-studio && npm run electron` runs the desktop window directly; `npm run electron-dev` adds hot reload. `scripts/dev-setup.sh` + `make dev` start the optional Docker stack (PostgreSQL 16, Redis 7, API on :8000) for the multi-user platform services.

First run: connect a model in the setup dialog (a free provider key or a local runtime such as Ollama; with no model the engine still produces videos from deterministic templates), then use **Produce** to create a video. See [docs/guides/getting-started.md](docs/guides/getting-started.md) for the five-minute walkthrough.

## App pages

| Route | Page | What it does |
|---|---|---|
| `/` | **Produce** | Create a vector (or building/character) run: idea, duration, aspect, narrative style, platform, **Animation styles** dropdown (26 presets + scene rules), resolution; then follow the run with checkpoint cards, Pause/Resume, preview, play and download |
| `/runs` | **Review Runs** | All runs with filters; open a run, retry or delete finished ones |
| `/runs/:runId` | Run detail | Station timeline, review dialog, artifacts, final MP4 |
| `/build3d` | **Building Studio** | Plot/floor/structure form, plan preview, stills, render, **Explore in 3D — walk inside** |
| `/build3d/:projectId/walk` | 3D walkthrough | First-person Three.js world of a finalized building: mouse look, WASD/arrows, `Shift` run, `E`/`Q` stairs, collision, click-to-jump rooms |
| `/studio3d` | **3D Studio** | Projects, characters, parts, animations, renders, glTF export |
| `/settings` (alias `/models`) | **Settings** | Tabs: Everyday (resolution, language & region, storage, active model), Models & keys, Routing, GPU offload, Advanced |

## Demo videos

Seven 8-second 1080p demos of one topic ("the school that runs on solar power") ship in `pvse-studio/public/demos/` and are served by the Studio at `/demos/<file>`: Spanish `es-solar-school-spanish.mp4`, French `fr-solar-school-french.mp4`, Japanese `ja-solar-school-japanese.mp4`, Hindi `hi-solar-school-hindi.mp4`, Bengali `bn-solar-school-bengali.mp4`, Tamil `ta-solar-school-tamil.mp4`, Marathi `mr-solar-school-marathi.mp4`. All are 1920×1080 H.264 at 30 fps (240 frames, no audio). The same folder also holds a Building Studio film of a 4-floor L-plot house (`building-l-house-build.mp4`, 16 s, 1280×720) with two first-person walkthrough stills, and a 3D Studio character showcase (`studio3d-character-showcase.mp4`, 12.7 s, 1920×1080). Details are in `pvse-studio/public/demos/README.md`.

## Configuration at a glance

| Setting | Where |
|---|---|
| Video resolution | Settings → Everyday → Resolution, or `GET/PUT /api/v1/settings/video` |
| Storage folder | Settings → Everyday → Storage, or `PVSE_DATA_DIR` (environment wins; `PUT /api/v1/storage` then returns 409) |
| Settings file | `~/.pvse/settings.json` (`PVSE_SETTINGS_FILE` overrides) |
| Provider keys | Settings → Models & keys, or environment variables such as `SAMBANOVA_API_KEY`, `GROQ_API_KEY`, `GEMINI_API_KEY` |
| Engine port / URL | `PVSE_API_PORT` (default 8000), `PVSE_API_URL` |
| Owner key | `PVSE_API_KEY` (unset = local mode, loopback callers are the owner) |
| 3D rasterizer | `PVSE_RENDER_DEVICE` unset = pure Python; `auto`/`cpu`/`cuda` = PyTorch |
| Parallel 3D workers | `PVSE_RENDER_WORKERS` (default up to 8) |
| Kaggle GPU offload | Settings → GPU offload; modes `auto`, `kaggle`, `off` |

Every variable, settings key, file path and auth rule is listed in [docs/reference/configuration.md](docs/reference/configuration.md).

## Documentation

Start at [docs/README.md](docs/README.md).

- Guides: [Getting started](docs/guides/getting-started.md) · [Vector animation](docs/guides/produce-vector.md) · [Building Studio](docs/guides/building-studio.md) · [Character Studio](docs/guides/character-studio.md) · [Settings and models](docs/guides/settings-and-models.md) · [Troubleshooting](docs/guides/troubleshooting.md)
- Reference: [Configuration](docs/reference/configuration.md) · [Module map](docs/reference/modules.md) · [API endpoint index](docs/api/openapi.yaml)
- Explanation: [How runs work](docs/explanation/how-runs-work.md) · [Architecture roadmap](docs/plan/architecture-roadmap.md) · [Math proof register](docs/plan/math-proofs.md) · ADRs in `docs/adr/` (0001–0010)
- Runbook: [Local deployment](docs/runbook/deploy-local.md) · Spec: [VSDL 1.0](docs/spec/vsdl-1.0.md)

## API

The engine serves **86 paths / 105 method routes** under `/api/v1/`:

| Area | Paths | Highlights |
|---|---|---|
| Assembly-line runs (all lines) | `/runs`, `/lines`, `/approvals` | create, list, get, decide (approve/change), regenerate, retry, **pause**, **resume**, artifact, file, delete |
| Settings & presets | `/settings/video`, `/settings/preferences`, `/languages`, `/vector-styles`, `/platforms` | resolution get/save, UI and video language preferences, 47 languages, 26 style presets + scene kinds, platform profiles and advice |
| Building Studio | `/build3d/*` | catalog, plan, projects, preview.svg, world, render/cancel/video, stills |
| Character Studio | `/studio3d/*` | projects, characters, parts, animations, renders, export |
| Model routing & keys | `/providers/*` | setup, connect, connect-batch, disconnect, model catalogue, models, routing, model files |
| Kaggle GPU offload | `/gpu/*` | accounts, settings, status, verify |
| Storage, health, version | `/storage`, `/health`, `/version` | data root setting and folder browser |

The live OpenAPI 3.1 document is at `GET /api/v1/openapi.json`; `docs/api/openapi.yaml` is the readable index of every endpoint.

## Testing and checks

```bash
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio run type-check
```

On the current code (2026-12-29): 832 tests pass, coverage gate 90% reached (90.58%), mypy reports no issues, Studio type check exits 0. `make test`, `make unit-tests`, `make schema-tests`, `make typecheck` and `make verify` wrap the same commands for a `uv`-based environment.

## Requirements

- Python 3.13 (`pyproject.toml` requires `>=3.13`) and Node.js 20+ for source runs; the Windows installer bundles both.
- `ffmpeg` on PATH or via `PVSE_FFMPEG` (bundled in the installer).
- A Chromium browser for Remotion vector renders (downloaded once on first render when not bundled).
- No GPU required; Kaggle GPU offload is optional.

## License

MIT License. See `LICENSE` for details.
