# Local Deployment Runbook

Two ways run PVSE Studio locally: the **single-user Studio** (no Docker; engine + web UI) and the **Docker dev stack** (PostgreSQL, Redis, API, Prometheus) used by the platform services and CI.

## Prerequisites

- Python 3.13 and Node.js 20+ (single-user Studio)
- Docker and Docker Compose (optional dev stack)
- `ffmpeg` on PATH or `PVSE_FFMPEG` (vector/building/character encoding)
- `uv` (optional; Makefile shortcuts call `uv run`)

## Start the Studio (single user, no Docker)

```bash
python3.13 -m venv .venv
.venv/bin/pip install -e .
./scripts/start-local.sh
```

This starts:
- PVSE engine API on `http://127.0.0.1:8000` (override with `PVSE_API_PORT`)
- Studio web UI on `http://127.0.0.1:3000` (override with `PVSE_UI_PORT`)

Variants:

```bash
./scripts/start-local.sh --desktop     # Electron window; starts the engine itself if needed
make studio                            # same as ./scripts/start-local.sh
cd pvse-studio && npm run electron     # desktop window directly (set PVSE_ROOT if installed elsewhere)
cd pvse-studio && npm run electron-dev # hot reload
```

On Windows use `scripts\start-local.cmd` or `powershell -ExecutionPolicy Bypass -File scripts\start-local.ps1 -OpenBrowser` (`-Desktop` for the Electron window). `scripts\install-desktop-shortcut.cmd` / `.ps1` / `.sh` adds a **PVSE Studio** launcher to the Desktop and applications menu.

Stop with `Ctrl+C` in the terminal, or close the Electron window. The launcher reuses an engine that is already answering on the port ("Engine API is already running on ...").

## Data, settings and output

- Data root: `PVSE_DATA_DIR` → `storage.data_dir` in the settings file → `PVSE_DEFAULT_DATA_DIR` → `<repo>/data`. Change it in **Settings → Everyday → Storage** (`PUT /api/v1/storage`); when `PVSE_DATA_DIR` is set the change returns 409.
- Settings file: `~/.pvse/settings.json` (`PVSE_SETTINGS_FILE` overrides); stores video resolution, storage folder, provider keys, routing and GPU mode.
- Runs: `<data root>/runs/<run_id>/`; building projects: `<data root>/build3d/`; 3D Studio: `<data root>/studio3d/`; GPU ledger: `<data root>/gpu/`.
- On Windows the packaged app writes the engine log to `%APPDATA%\PVSE Studio\logs\engine.log`.

## Start the Docker dev stack (optional platform services)

```bash
make dev
# or: docker compose -f docker/docker-compose.yml up -d
#     uv run alembic upgrade head
#     uv run uvicorn pvse.api.main:app --reload --host 0.0.0.0 --port 8000
```

This starts:
- PostgreSQL 16 (port 5432)
- Redis 7 (port 6379)
- PVSE API (port 8000)
- Prometheus metrics (port 9090)

Run migrations and stop:

```bash
make migrate                                                  # alembic upgrade head
docker compose -f docker/docker-compose.yml down              # stop
make clean                                                    # stop + remove caches
```

## Verify the installation

```bash
.venv/bin/python -m pytest tests/unit tests/integration tests/schemas -q -p no:cacheprovider
.venv/bin/python -m mypy --strict src/pvse
npm --prefix pvse-studio run type-check
```

Expected on the current code: 825 tests pass with the 90% coverage gate reached (90.57%), mypy clean, Studio type check exit 0. `make verify` also runs lint, schema tests, integration tests, benchmark and bandit.

Check the running engine:

```bash
curl -s http://127.0.0.1:8000/api/v1/health
curl -s http://127.0.0.1:8000/api/v1/version
curl -s http://127.0.0.1:8000/api/v1/vector-styles    # 26 presets + scene kinds
curl -s http://127.0.0.1:8000/api/v1/settings/video    # saved resolution
```

## Build the desktop app / installer

```bash
cd pvse-studio
npm run build          # electron-builder output in pvse-studio/release/
npm run electron       # build web+main and open the desktop window
```

`scripts/stage-engine.mjs [--platform win32|linux]` builds the bundled engine in `pvse-studio/bundle/engine` (python-build-standalone 3.13.18, wheels from `packaging/engine-requirements.txt`, `src/pvse`, `schemas`, renderer, Node, ffmpeg, `chrome-headless-shell`; cache in `.bundle-cache/`); `scripts/build-windows-installer.mjs` produces `pvse-studio/release/PVSE Studio Setup 1.0.0.exe` (NSIS, no wine needed because the executable sign/edit step is disabled and `patch-win-exe.mjs` patches icon/version resources).

## Troubleshooting

| Issue | Solution |
|---|---|
| `[Errno 98] address already in use` on start | Another engine is on the port; the launcher reports "Engine API is already running on ..." and reuses it. Otherwise set `PVSE_API_PORT` (and `PVSE_API_URL` for the Studio) to a free port |
| Studio loads but API calls fail | Check the engine answers on `PVSE_API_URL` (default `http://127.0.0.1:8000/api/v1/health`) and that the Host header is loopback (`Invalid host header` = non-loopback host) |
| HTTP 401 from the API | `PVSE_API_KEY` is set: send `X-API-Key`, or set `VITE_PVSE_API_KEY` for the Studio, or unset the key for local mode |
| `No AI model connected` | Add a free provider key in Settings → Models & keys, or start Ollama/LM Studio and click **Use** in Advanced → Local runtimes. Runs still work from deterministic templates |
| DB connection refused (Docker stack) | `docker compose -f docker/docker-compose.yml ps`; ensure PostgreSQL 16 is healthy |
| Migration fails (Docker stack) | Check `DATABASE_URL` in `.env`; run `make migrate` |
| Resolution save rejected (HTTP 400) | Use a preset (`480p`, `720p`, `1080p`, `1440p`, `2160p`) or even custom width/height between 240 and 4320 |
| Storage change rejected (HTTP 409) | `PVSE_DATA_DIR` is set and owns the data root; unset it or remove it from the environment |
| Render join fails | Install `ffmpeg` or set `PVSE_FFMPEG`; re-run the `render` station / retry the run |
| Paused run does nothing | Press **Resume** on the run page (`POST /api/v1/runs/{run_id}/resume`); a paused run stays paused across restarts by design |
| Python venv broken (`.venv/bin/pip` missing) | Recreate: `python3.13 -m venv .venv && .venv/bin/pip install -e .` |
