# Getting started

PVSE Studio makes videos locally: you write a brief (or fill a building form), the engine plans it with a language model you choose, shows checkpoints you can approve or ask to change, renders frames with Remotion/ffmpeg or a built-in 3D rasterizer, and gives you an MP4. No cloud account is required if you run a local model; free cloud providers are supported too.

## What you need

| Requirement | Notes |
|---|---|
| Python 3.13 | The repository's `.venv` uses it for the engine |
| Node.js 20+ | Builds the Studio UI (`pvse-studio/`) and the renderer (`renderer/`) |
| ffmpeg | Joins render segments and encodes MP4s; installed on PATH or via `PVSE_FFMPEG` |
| A language model | One of: a local runtime (Ollama, LM Studio, llama.cpp, Jan, …), a free provider key (Groq, OpenRouter, Google Gemini, Cerebras, SambaNova, Mistral, …), or a paid key. See [Settings and models](settings-and-models.md) |
| A GPU (optional) | Not required. 3D renders run on CPU; Kaggle GPU offload is optional |
| Disk space | Vector renders are small; 3D building renders keep stills and frames under the data root |

### Model choice, computer specs and the Kaggle key

- **One model is enough** for every station; a second is optional (fast model for planning, stronger model for scripts, set in **Settings → Routing**).
- **Cloud API key:** any 64-bit PC with 4 GB RAM and internet; no GPU. **Local model:** 8 GB RAM for 3–4 B dense Q4, 16 GB RAM + 8 GB VRAM recommended for 7–8 B dense Q4, 32 GB RAM for 30 B sparse/MoE Q4, 64 GB RAM for 70 B dense Q4. Dense activates every parameter per token; sparse (MoE, e.g. Qwen3-30B-A3B, Granite 4, Mixtral) activates a few experts and is faster on CPU for its size but needs more RAM and disk.
- **Kaggle GPU offload (optional):** create a Kaggle account and verify the phone number, open <https://www.kaggle.com/settings/api>, press **Create New Token** to download `kaggle.json` (`username` + `key`), then paste both in **Settings → GPU & offload** (or save as `~/.kaggle/kaggle.json` / set `KAGGLE_USERNAME` and `KAGGLE_KEY`). Each account gives about 30 GPU hours per week.
- The full illustrated guide ships with the app as `setup-guide.html` (in `dist/renderer/` inside the installed app, or `pvse-studio/public/setup-guide.html` in a checkout), opens from the Windows installer finish page and the Start Menu shortcut, and is linked from **Settings → Models & API keys** and **GPU & offload**.
- Demo videos are on the Home page under **Demo videos** and in `pvse-studio/public/demos/`; installed apps keep them in `resources/app/dist/renderer/demos/`.

## Start the app

On Windows, install the packaged app once and launch **PVSE Studio** from the Desktop shortcut. On any platform from a checkout:

```bash
# one-time: install the Python engine
python3.13 -m venv .venv
.venv/bin/pip install -e .

# start engine API (:8000) + Studio UI (:3000)
./scripts/start-local.sh
```

Open <http://127.0.0.1:3000> in a desktop browser. `scripts/start-local.sh --desktop` opens the Electron window instead; Electron starts the engine itself. On Windows PowerShell use `scripts/start-local.ps1 -OpenBrowser` or `-Desktop`. `make studio` is a shortcut for the same web start.

The engine API is on `http://127.0.0.1:8000` by default; set `PVSE_API_PORT` and `PVSE_UI_PORT` to change the ports, and `PVSE_API_KEY` to require an `X-API-Key` header on the engine API (off by default; loopback callers are the owner in local mode).

Confirm the engine is up:

```bash
curl -s http://127.0.0.1:8000/api/v1/health
```

## Your first video in five minutes

1. **Connect a model.** On first launch the Studio offers a model setup dialog. Pick "Start here" for a free cloud provider (you paste its key once) or a detected local runtime such as Ollama. You can change this later in **Settings → Models & keys**. With no model connected, the engine falls back to deterministic templates, so the app still runs.
2. **Open Produce** (the home page, route `/`). Enter an idea, for example `How a city water system works`. Set duration, aspect (`16:9`, `9:16` or `1:1`), narrative style and, if you like, the publishing platform. Pick one or more **Animation styles** from the 26 presets; optionally add scene rules (for example: "opening → Cosmic Nebula").
3. Press **Produce**. A run opens on `/runs/:id`. The **plan** station writes scenes and script; it stops at a checkpoint. Read the plan and press **Approve** (or request changes, which records a revision and reruns the station).
4. **Storyboard** stops at the next checkpoint — approve it to continue. **Render** then renders frames; a preview contact sheet (up to 24 scenes) shows before the full render.
5. When the run becomes **done**, play or download the MP4 from the run page. For videos longer than 1 minute the render works in short segments and shows **Pause**; a paused run can be resumed later from the same page, even after restarting the app.

Where things land: runs live under the data root (`data/runs/` in a source checkout) as `runs/<run_id>/`; each station's artifacts (script, VSDL, frames, preview, final MP4) are files inside that folder. `GET /api/v1/runs/{run_id}/file/{path}` serves them to the Studio.

## Build a house video instead

Open **Building Studio** (`/build3d`). Enter plot size, floors, floor height, structure type and the other fields (defaults are a 12 m × 10 m plot, 5 floors, 3.2 m floor height, RCC frame, 24-second video). The engine plans foundation → footings → plinth → per-floor columns/beams/slabs → brick walls with openings → lintels → plaster/finishes → roof parapet → services and doors/windows, then renders a stage-by-stage video with day labels. On a finished project press **Explore in 3D — walk inside** to open the same house as a first-person Three.js world. See [Building Studio](building-studio.md).

## Build a character video

Open **3D Studio** (`/studio3d`) or start the **character** line from **Review Runs**. A character is assembled from primitive parts (head, torso, arms, legs), optionally rigged, animated with a named preset (`idle`, `walk`, `run`, `wave`, `jump`, `nod`, `turn`, `dance`), rendered from a camera view to MP4 or a still, or exported as glTF. See [Character Studio](character-studio.md).

## Check the installation

```bash
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio run type-check
```

Expected on the current code: all tests pass with the 90% coverage gate reached, mypy reports no issues, and the Studio type check exits 0.

## Next steps

- [Vector animation guide](produce-vector.md) — styles, scene rules, long-form, pause/resume, resolution.
- [Settings and models](settings-and-models.md) — every provider, routing, storage, GPU offload, resolution.
- [Troubleshooting](troubleshooting.md) — when a model or a render fails.
