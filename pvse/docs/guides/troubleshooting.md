# Troubleshooting

This page lists the errors the engine and Studio actually raise, what causes each one, and the fix.

## The engine does not start or the Studio cannot reach it

- **`[Errno 98] address already in use` / "Port 8000 is already in use."** Another engine is already listening. The launcher reuses an existing healthy API on the configured port; otherwise set `PVSE_API_PORT` to a free port and start again, or stop the old process. The Studio reads the API URL from `PVSE_API_URL` (default `http://127.0.0.1:8000`).
- **`Invalid host header` (HTTP 400)** — the engine rejects requests whose `Host` header is not loopback (`127.0.0.1`, `::1`, `localhost`). Open the Studio through the local address or the Electron shell instead of a forwarded host name; tests should use `base_url="http://127.0.0.1:8000"`.
- **HTTP 401** — `PVSE_API_KEY` is set and the request has no matching `X-API-Key` header (or `?api_key=` on GET). In local mode (key unset) loopback callers are the owner and no header is needed; remote callers always get 401. In the Studio set `VITE_PVSE_API_KEY` to send the header.
- **Model setup failed in this sandbox** — if `.venv/bin/pip` is missing, the virtual environment was not created with pip. Recreate it: `python3.13 -m venv .venv && .venv/bin/pip install -e .`. The engine requires Python 3.13.

## A run is stuck or a model is not used

- **"No AI model connected — scripts use the built-in template."** No provider key, setting or local runtime model is available. Open **Settings → Models & keys** and add a free key (Groq, OpenRouter, Gemini, SambaNova, …) or start Ollama/LM Studio and pick a model under **Advanced → Local runtimes → Use**. Runs still work on the deterministic template.
- **A station failed with a provider error.** Click **Retry** on the run page (`POST /api/v1/runs/{run_id}/retry`) or press **Regenerate** on the station to rerun it with a revision. Check the key is valid and has quota; if several keys are stored the engine tries the next one automatically.
- **Run shows `paused`.** That is intentional. Press **Resume** (`POST /api/v1/runs/{run_id}/resume`) — it continues from the next unfinished chunk. Pausing and resuming works after closing and reopening the app; if the engine was killed mid-render it restores the run as paused on startup.
- **Run is `running` after the engine crashed.** On startup the runner marks stations that were `running` as failed with "Engine restarted before this station finished", so the run can be retried rather than hanging.
- **"Could not pause the run."** Pausing is only allowed on a `running` run; an already paused or finished run returns a conflict (HTTP 409). Wait for the checkpoint or approval instead.
- **A run cannot be deleted.** Only finished (`done`/`failed`) runs can be deleted; deleting a running or paused run returns HTTP 409.

## The video is the wrong size or resolution

- **A saved resolution is rejected.** Presets are `480p`, `720p`, `1080p`, `1440p`, `2160p`; custom width and height must be **even** numbers between 240 and 4320. `PUT /api/v1/settings/video` returns HTTP 400 with the exact rule.
- **The resolution setting did not change a render.** Each render reads the saved resolution when it starts; start a new run or render after saving. Character Studio uses named profiles (`draft` 480×270 … `fullhd` 1920×1080) when the saved setting is `custom`.
- **3D render is slow.** The default renderer is pure Python. Lower the resolution, shorten the video, or enable GPU offload (Settings → GPU offload) or a PyTorch device (`PVSE_RENDER_DEVICE=cuda` on a machine with a CUDA GPU). `PVSE_RENDER_WORKERS` controls parallel worker processes for long 3D renders.

## Building Studio

- **Plan validation issues** (`bay_size`, `clear_height`, `opening_width`, `door_fit`, `window_fit`, `schema`): a bay width/depth is outside 2.5–6.0 m, the clear height is below 2.4 m, an opening is wider than its wall or a door/window does not fit. Adjust the form values in Building Studio; the engine retries the plan and falls back to a deterministic plan after the repair limit.
- **"Could not load the 3D world."** The walkthrough is built from a finalized plan. Re-open the project and press **Explore in 3D — walk inside** again; if the page says WebGL is not available, open the Studio in a browser or Electron window with hardware-accelerated WebGL.
- **Walkthrough controls do nothing.** Click the canvas first to capture the pointer; use `W A S D`/arrows to move, `Shift` to run, `E`/`Q` for stairs, and click a room in the list to jump.

## Storage and files

- **Changing the storage folder returns HTTP 409.** `PVSE_DATA_DIR` is set, so the environment variable owns the data root. Unset it (or restart without it) to choose a folder in Settings → Everyday.
- **"The new folder is inside the current storage folder"** — pick a separate folder; the engine refuses nested data roots so files are not copied recursively.
- **Changing the storage folder deletes nothing.** Old files are left in the old folder; the new folder receives a copy when `copy_existing` is chosen.
- **A file download from a run returns 404 "File not found in this run".** Paths are served only inside that run's directory and must name an existing artifact.

## Rendering and ffmpeg

- **Render fails joining segments ("No rendered video segments to join" / "Could not join rendered video segments").** Check that ffmpeg is installed on PATH or pointed to by `PVSE_FFMPEG`, and that the station produced segment files. `verify` reports `probe: "unavailable"` when ffprobe cannot run; install ffmpeg to get the duration/size check.
- **Remotion / browser errors during frame rendering.** The renderer uses Remotion 4.0.551 with a headless Chromium (a bundled `chrome-headless-shell` in the packaged app, or Chrome on the machine). Set `REMOTION_BROWSER_EXECUTABLE` to a Chrome/Chromium binary if the default cannot be found. `PVSE_NODE` and `PVSE_FFMPEG` override the Node and ffmpeg binaries used by the packaged engine.

## Settings and the Studio UI

- **Animation styles dropdown lists presets but rules are rejected.** Rules require at least one selected style, and every rule's style must be one of the selected styles. Remove the rule or tick that style.
- **The installed `.exe` does not show a new feature.** The packaged app ships its own engine copy in `pvse-studio/bundle/engine`; features added after the installer was built appear only in a newer build or when running from source.
- **No buttons are red.** The theme is warm paper, ink and golden yellow (`#EAB308`); if an old build shows red accents it predates the theme change.

## Checks to run before reporting a bug

```bash
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio run type-check
```

Current expected result: 825 tests pass, 90.57% coverage (the 90% gate is enforced), mypy clean, Studio type check exit 0.
