# Configuration reference

Every setting is local to your computer. This page lists where PVSE Studio stores data, which settings files and environment variables exist, and how HTTP authentication behaves.

## Files and folders

| Path | Purpose |
|---|---|
| `~/.pvse/settings.json` | User settings: `video` (preset, width, height), `storage.data_dir`, provider keys, routing, GPU render mode. Override the file location with `PVSE_SETTINGS_FILE`. |
| `<data root>/` | Runs (`runs/<run_id>/`), building projects (`build3d/`), 3D Studio projects (`studio3d/`), GPU ledger (`gpu/accounts.json`, `gpu/jobs.json`), provider connection files (`provider_connection.json`, `provider_pool.json`, `provider_models.json`, `routes.json`). |
| `PVSE_DATA_DIR` | Data root override. Takes precedence over the Studio's Storage setting; with it set, `PUT /api/v1/storage` returns HTTP 409. |
| `<repo>/data/` | Default data root in a source checkout when `PVSE_DATA_DIR` is unset and no storage folder was chosen. |
| `PVSE_DEFAULT_DATA_DIR` | Default data root used by the packaged app when neither `PVSE_DATA_DIR` nor a saved storage setting exists (the Electron main sets it to `%APPDATA%/PVSE Studio/data` on Windows). |
| `pvse-studio/bundle/engine/` | Engine copy bundled into the packaged app (`python/`, `pylib/`, `src/pvse`, `schemas/`, `renderer/`). |
| `pvse-studio/release/` | Built installers (`PVSE Studio Setup 1.0.0.exe`, `PVSE Studio-1.0.0.AppImage`, `pvse-studio_1.0.0_amd64.snap`). |

`src/pvse/paths.py` owns all path resolution. `data_root()` order: `PVSE_DATA_DIR` → `storage.data_dir` in the settings file → `PVSE_DEFAULT_DATA_DIR` → `<repo>/data`. `settings_file()` is `PVSE_SETTINGS_FILE` → `~/.pvse/settings.json`. Changing storage folder through `PUT /api/v1/storage` (`{"path": "...", "copy_existing": true|false}`) resets cached stores; with `copy_existing` the old files are copied to the new folder and the old folder is kept. Nested folder targets and empty paths are rejected.

## Engine and Studio environment variables

| Variable | Default | Meaning |
|---|---|---|
| `PVSE_API_PORT` | `8000` | Engine port used by `scripts/start-local.*` and the Electron shell |
| `PVSE_UI_PORT` | `3000` | Studio web port used by `scripts/start-local.*` |
| `PVSE_API_URL` | `http://127.0.0.1:8000` | Engine URL the Studio UI and Electron shell call |
| `PVSE_API_KEY` | unset | Owner key for the engine HTTP API; when set, requests need `X-API-Key` (or `?api_key=` on GET). Unset = local mode (loopback is the owner) |
| `VITE_PVSE_API_KEY` | unset | Key the Studio sends in `X-API-Key` when the engine requires one |
| `PVSE_ROOT` | auto-detected | Repository/engine root for Electron auto-start and bundled runtime |
| `PVSE_PYTHON` | `.venv`/bundled Python | Python executable the Electron shell uses to start the engine |
| `PVSE_NODE` | PATH / bundled | Node executable for the Remotion renderer |
| `PVSE_FFMPEG` | PATH / bundled | ffmpeg executable for encoding, joining segments and stills |
| `PVSE_BUNDLED` | unset | Set to `1` by the packaged Electron main |
| `PVSE_RENDERER_DIR` | `<repo>/renderer` | Remotion renderer project directory |
| `PVSE_RENDER_OUTPUT_DIR` | `/data/renders` | Default output folder for queue activities |
| `PVSE_RENDER_SEGMENT_SECONDS` | `1800` | Vector render segment length in seconds (30 min) |
| `PVSE_RENDER_DEVICE` | unset (pure Python) | `auto` / `cpu` / `cuda` selects the PyTorch rasterizer in `studio3d/gpu_raster.py` |
| `PVSE_RENDER_STRICT` | unset | Re-raise PyTorch rasterizer errors instead of falling back to pure Python |
| `PVSE_RENDER_WORKERS` | `min(8, cpu_count)` | Worker processes for parallel 3D frame rendering |
| `PVSE_BLENDER_EXE` | unset | Blender binary for the Blender renderer adapter |
| `PVSE_RATE_LIMIT_PER_MINUTE` | `600` | HTTP rate limit per client per minute |
| `PVSE_LEGACY_PRODUCTIONS` | unset | Set to `1` to mount the legacy `/api/v1/productions` routes |
| `PVSE_STUDIO3D_ROOT` | data root `/studio3d` | 3D Studio project folder override |

## Language model environment variables

| Variable | Default | Meaning |
|---|---|---|
| `<PROVIDER>_API_KEY` (and aliases) | unset | Provider API keys, detected automatically. See the provider table in [Settings and models](../guides/settings-and-models.md) for every variable name and base URL |
| `PVSE_LLM_BASE_URL`, `PVSE_LLM_MODEL`, `PVSE_LLM_API_KEY` | unset | Direct OpenAI-compatible endpoint used when no provider is selected (for a gateway such as a local proxy) |
| `PVSE_LLM_TIMEOUT` | provider default | Request timeout in seconds for model calls |
| `PVSE_LLM_MAX_TOKENS` | `2048` | Maximum output tokens per model call |
| `PVSE_<PROVIDER>_MODEL` | provider default | Default model override, e.g. `PVSE_OPENAI_MODEL`, `PVSE_GROQ_MODEL`, `PVSE_GEMINI_MODEL`, `PVSE_CEREBRAS_MODEL`, `PVSE_MISTRAL_MODEL`, `PVSE_DEEPSEEK_MODEL`, `PVSE_ANTHROPIC_MODEL`, `PVSE_TOGETHER_MODEL`, `PVSE_FIREWORKS_MODEL`, `PVSE_XAI_MODEL`, `PVSE_GITHUB_MODEL`, `PVSE_HUGGINGFACE_MODEL`, `PVSE_NVIDIA_MODEL`, `PVSE_SAMBANOVA_MODEL`, `PVSE_COHERE_MODEL`, `PVSE_ZAI_MODEL`, `PVSE_HYPERBOLIC_MODEL`, `PVSE_DASHSCOPE_MODEL`, `PVSE_MOONSHOT_MODEL`, `PVSE_OPENROUTER_MODEL`, `PVSE_OMNIROUTER_MODEL`, `PVSE_UNOROUTER_MODEL` |
| `PVSE_PROVIDER_CONNECTION`, `PVSE_PROVIDER_POOL`, `PVSE_PROVIDER_MODELS` | files under data root | Override the saved connection, connection pool and model-override JSON files |
| `PVSE_MODEL_ROUTES` | unset | JSON map of task → `{provider, model}` overriding `routes.json` |
| `PVSE_MODEL_DIRS` | user model folder | Extra folders searched for GGUF model files |
| `PVSE_PROVIDER_SETUP_DIR` | unset | Folder where installed local models are placed |
| `PVSE_OLLAMA_URL`, `PVSE_LMSTUDIO_URL`, `PVSE_LLAMACPP_URL`, `PVSE_LOCAL_ROUTER_URL` | runtime defaults | Override local runtime probe URLs | 
| `PVSE_OLLAMA_MODEL` | unset | Preferred Ollama model |

## Colony layer variables

| Variable | Default | Meaning |
|---|---|---|
| `PVSE_COLONY` | on | `0`/`false`/`off`/`no` disables colony sampling and uses a single plan call |
| `PVSE_COLONY_K` | 3 | Candidate samples per unit |
| `PVSE_COLONY_CRITICS` | 2 | Critics voting on each candidate |
| `PVSE_COLONY_PARALLEL` | 3 | Parallel candidate requests |
| `PVSE_COLONY_REPAIRS` | 1 | Repair attempts for a failing unit |
| `PVSE_COLONY_UNIT_TIMEOUT` | 90 | Seconds per unit |
| `PVSE_COLONY_TOKEN_BUDGET` | 60000 | Token budget per unit |
| `PVSE_EVAL_LIVE` | unset | Run colony evaluation against live models (used by `scripts/blind_compare.py` / colony eval) |

## GPU offload variables

| Variable | Default | Meaning |
|---|---|---|
| `PVSE_GPU_BACKEND` | unset (uses saved mode) | Override: `local`/`off`/`cpu`/`none`/`disabled` force `off`; `kaggle`/`on`/`remote`/`gpu` force `kaggle` |
| `PVSE_KAGGLE_WEEKLY_HOURS` | 30 | Weekly GPU hour budget per Kaggle account |
| `PVSE_KAGGLE_POLL_SECONDS` | 8 | Poll interval for a remote job |
| `PVSE_KAGGLE_JOB_TIMEOUT` | 1800 | Remote job timeout in seconds |
| `PVSE_WORKER_DIR` | kernel working folder | Working folder for the Kaggle worker |
| `PVSE_RESULT` | — | Prefix written by the worker (`PVSE_RESULT {...}`) for result parsing |

GPU state lives in `<data root>/gpu/accounts.json` (Kaggle accounts, mode 600), `<data root>/gpu/jobs.json` (quota ledger) and `<data root>/gpu/settings.json` (`mode` = `auto` | `off` | `kaggle`, `kernel_slug` default `pvse-render-gpu`, `weekly_hours` default 30). The GPU tab calls `GET /api/v1/gpu/status`, `POST /api/v1/gpu/settings`, `POST /api/v1/gpu/accounts`, `POST /api/v1/gpu/accounts/{username}/verify`, `DELETE /api/v1/gpu/accounts/{username}` and `POST /api/v1/gpu/verify` (see the [API index](../api/openapi.yaml)).

## Settings file shape

`~/.pvse/settings.json` is JSON. The keys written by the engine and Studio:

```json
{
  "video": {"preset": "1080p", "width": 1920, "height": 1080},
  "storage": {"data_dir": "/path/to/data"},
  "providers": {"..." : "keys and chosen models"},
  "routing": {"vector_plan": {"provider": "groq", "model": "..."}},
  "gpu": {"mode": "auto", "kernel_slug": "..."}
}
```

Exact provider/routing keys are managed by the Settings UI; edit keys through **Settings → Models & keys** rather than hand-editing the file where possible.

## HTTP API conventions

- Base path: `/api/v1`. Every path is listed in [docs/api/openapi.yaml](../api/openapi.yaml) (85 paths, 104 method routes).
- Auth: local mode (no `PVSE_API_KEY`) treats loopback callers (`127.0.0.1`, `::1`, `localhost`, `testclient`) as the authenticated owner; other callers get 401. With `PVSE_API_KEY` set, every protected route needs a matching `X-API-Key` header or `?api_key=` on GET. Public paths: `/api/v1/health`, `/api/v1/version`, `/api/v1/docs`, `/api/v1/redoc`, `/api/v1/openapi.json`, `/metrics`, `/docs`, `/redoc`, `/openapi.json`.
- Host check: a non-loopback `Host` header is rejected with HTTP 400 "Invalid host header".
- Errors: most routes return FastAPI style `{"detail": "..."}`; platform resource routes use the structured error shape from `api/errors.py`; domain errors map `NotFound` → 404, `Conflict` → 409, `InputError`/validation → 422 or 400, authentication → 401.
- Rate limit: `PVSE_RATE_LIMIT_PER_MINUTE` (default 600 per minute) from `api/middleware/rate_limit.py`.
- Request logging: JSON lines with method, path, status code, duration and client host.
- OpenAPI 3.1 JSON: `GET /api/v1/openapi.json`; interactive docs at `/docs`.

## Local runtime defaults

| Runtime | Endpoint |
|---|---|
| Ollama | `http://127.0.0.1:11434` |
| LM Studio | `http://127.0.0.1:1234/v1` |
| Jan | `http://127.0.0.1:1337/v1` |
| text-generation-webui | `http://127.0.0.1:5000/v1` |
| KoboldCpp | `http://127.0.0.1:5001/v1` |
| GPT4All | `http://127.0.0.1:4891/v1` |
| Local LLM router | `http://127.0.0.1:20128/v1` |
| llama.cpp server | `http://127.0.0.1:8080/v1`, `:8081/v1`, `:8089/v1` (first answer wins); override with `PVSE_LLAMACPP_URL` |

Redis: the Docker stack uses Redis at `127.0.0.1:6379` (`REDIS_URL`, `REDIS_HOST`, `REDIS_PORT`) for the optional queue backend; the local single-user Studio runs the in-process queue instead.
