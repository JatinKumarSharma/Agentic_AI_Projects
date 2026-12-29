# Settings and models

Open **Settings** from the sidebar (`/settings`; `/models` is an alias). It has five tabs: **Everyday**, **Models & keys**, **Routing**, **GPU offload** and **Advanced**. Everything here is stored on your computer: provider keys live in the settings file (or environment variables), video resolution and the data folder live in `~/.pvse/settings.json` (override the file with `PVSE_SETTINGS_FILE`).

## Everyday

- **Resolution** — the default output size for new videos across landscape, portrait and square formats. Presets: `480p` (854×480), `720p` (1280×720), `1080p` (1920×1080, default), `1440p` (2560×1440), `2160p` (3840×2160), or `custom` with even width and height between 240 and 4320. Saved through `PUT /api/v1/settings/video`; invalid values return HTTP 400 with a message naming the allowed presets or the even-dimension rule. Vector runs use the saved value when the brief does not override it; Building Studio pre-fills its resolution control from it; 3D Studio selects the matching profile (`480p`–`2160p`) or stays at `draft` for a custom size; the character production line renders its `preview` profile (640×360). The resolution panel is also shown beside the Produce and Building forms.
- **Language & region** — chooses the interface language and the default video language from 47 languages (the 23 requested ones first, including English, French, Spanish, Hindi, German, Japanese, Chinese, Russian, Polish, Swedish, Bengali, Telugu, Tamil, Gujarati, Marathi, Punjabi, Assamese, Kannada, Malayalam, Arabic, Mizo, Naga and Bhojpuri), saved through `GET/PUT /api/v1/settings/preferences` (`ui_language`, `video_language`); the catalogue is `GET /api/v1/languages`. Arabic switches the interface and generated titles to right-to-left. The top bar has a quick interface-language switch, and Produce has a video-language selector. New videos write their script, plan, VSDL and on-screen text in the chosen language.
- **Active model** — shows the currently selected provider and model, with a **Change model** button that opens the model picker. If nothing is connected the panel says scripts use the built-in template; answering any model question turns a real model on.
- **Storage location** — the data root that holds runs, building projects, 3D projects and the GPU ledger. Choose any folder; `copy_existing` copies existing files to the new folder and keeps the old one. When `PVSE_DATA_DIR` is set, changing the folder here is refused with HTTP 409 (the environment variable wins). The folder browser is `GET /api/v1/storage/browse`; the current path and change are `GET/PUT /api/v1/storage`.

## Models & keys

This tab lists every way to connect a language model. Keys can be set here (stored in the settings file) or supplied through environment variables — the engine detects environment keys automatically.

### Free and paid API providers (22 presets)

| id | Provider | Cost | Environment variable(s) | Default model | Base URL |
|---|---|---|---|---|---|
| `openai` | OpenAI | paid | `OPENAI_API_KEY` | `gpt-4o-mini` | `https://api.openai.com/v1` |
| `groq` | Groq | free | `GROQ_API_KEY` | `llama-3.3-70b-versatile` | `https://api.groq.com/openai/v1` |
| `openrouter` | OpenRouter | free | `OPENROUTER_API_KEY` | `openrouter/free` | `https://openrouter.ai/api/v1` |
| `omnirouter` | OmniRouter | paid | `OMNIROUTER_API_KEY`, `OMNI_API_KEY`, `OMNIROUTER_KEY` | `openai/gpt-6-luna` | `https://omnirouter.app/api/v1` |
| `unorouter` | UnoRouter | free | `UNOROUTER_API_KEY`, `UNO_API_KEY`, `UNOROUTER_KEY` | `gpt-oss-120b:free` | `https://api.unorouter.com/v1` |
| `gemini` | Google Gemini | free | `GEMINI_API_KEY`, `GOOGLE_API_KEY`, `GOOGLE_GENAI_API_KEY` | `gemini-2.5-flash` | `https://generativelanguage.googleapis.com/v1beta/openai` |
| `cerebras` | Cerebras | free | `CEREBRAS_API_KEY` | `llama-3.3-70b` | `https://api.cerebras.ai/v1` |
| `mistral` | Mistral | free | `MISTRAL_API_KEY` | `mistral-small-latest` | `https://api.mistral.ai/v1` |
| `deepseek` | DeepSeek | paid | `DEEPSEEK_API_KEY` | `deepseek-chat` | `https://api.deepseek.com/v1` |
| `anthropic` | Anthropic Claude | paid | `ANTHROPIC_API_KEY` | `claude-haiku-4-5` | `https://api.anthropic.com/v1` |
| `together` | Together AI | free | `TOGETHER_API_KEY`, `TOGETHERAI_API_KEY` | `meta-llama/Llama-3.3-70B-Instruct-Turbo` | `https://api.together.xyz/v1` |
| `fireworks` | Fireworks AI | paid | `FIREWORKS_API_KEY` | `accounts/fireworks/models/llama-v3p3-70b-instruct` | `https://api.fireworks.ai/inference/v1` |
| `xai` | xAI Grok | paid | `XAI_API_KEY` | `grok-3-mini` | `https://api.x.ai/v1` |
| `github` | GitHub Models | free | `GITHUB_MODELS_TOKEN`, `GITHUB_TOKEN` | `openai/gpt-4o-mini` | `https://models.github.ai/inference` |
| `huggingface` | Hugging Face Router | free | `HF_TOKEN`, `HUGGINGFACE_HUB_TOKEN`, `HUGGINGFACE_API_KEY`, `HF_API_KEY` | `meta-llama/Llama-3.1-8B-Instruct` | `https://router.huggingface.co/v1` |
| `nvidia` | NVIDIA NIM | free | `NVIDIA_API_KEY`, `NVIDIA_NIM_API_KEY`, `NGC_API_KEY` | `meta/llama-3.3-70b-instruct` | `https://integrate.api.nvidia.com/v1` |
| `sambanova` | SambaNova | free | `SAMBANOVA_API_KEY` | `Meta-Llama-3.3-70B-Instruct` | `https://api.sambanova.ai/v1` |
| `cohere` | Cohere | free | `COHERE_API_KEY` | `command-r7b-12-2024` | `https://api.cohere.ai/compatibility/v1` |
| `zai` | Z.AI (GLM) | free | `ZAI_API_KEY`, `ZHIPU_API_KEY` | `glm-4.5-flash` | `https://api.z.ai/api/paas/v4` |
| `hyperbolic` | Hyperbolic | paid | `HYPERBOLIC_API_KEY` | `meta-llama/Meta-Llama-3.1-8B-Instruct` | `https://api.hyperbolic.xyz/v1` |
| `dashscope` | Alibaba Qwen (DashScope) | paid | `DASHSCOPE_API_KEY`, `QWEN_API_KEY` | `qwen-plus` | `https://dashscope-intl.aliyuncs.com/compatible-mode/v1` |
| `moonshot` | Moonshot Kimi | paid | `MOONSHOT_API_KEY`, `KIMI_API_KEY` | `moonshot-v1-8k` | `https://api.moonshot.ai/v1` |

A provider can have several keys, connected in one request with `POST /api/v1/providers/connect-batch`; the engine keeps a connection pool and fails over to the next key when one is rate-limited or rejected. A single key is verified before saving with `POST /api/v1/providers/connect` (it is never echoed back). Per-provider model overrides use the `<PROVIDER>_MODEL` environment variables (for example `PVSE_SAMBANOVA_MODEL`, `PVSE_GROQ_MODEL`, `PVSE_GEMINI_MODEL`), and task routing overrides can be supplied as JSON in `PVSE_MODEL_ROUTES` — see [Configuration](../reference/configuration.md). Listing a provider's models is `GET /api/v1/providers/{provider_id}/models`; choosing a model is `POST /api/v1/providers/model`.

A `custom` provider entry is also accepted when both a base URL and a model id are supplied, stored as a connection of its own.

### Local runtimes (8)

The engine probes loopback runtimes automatically and lists them in **Advanced → Local runtimes** with their models, sizes and whether they are running. Click **Use** beside any chat model to activate it — no API key needed.

| Runtime | Default endpoint |
|---|---|
| Ollama | `http://127.0.0.1:11434` |
| LM Studio | `http://127.0.0.1:1234/v1` |
| llama.cpp server | probed (OpenAI-compatible) |
| Jan | `http://127.0.0.1:1337/v1` |
| text-generation-webui | `http://127.0.0.1:5000/v1` |
| KoboldCpp | `http://127.0.0.1:5001/v1` |
| GPT4All | `http://127.0.0.1:4891/v1` |
| Local LLM router | `http://127.0.0.1:20128/v1` |

### Model setup and catalog

- `GET /api/v1/providers/setup` reports what is installed/running and which environment keys are present; the first-run **ModelSetupModal** offers one "Start here" free option with the rest folded under "More ways to connect".
- `GET /api/v1/providers/model-catalog` lists curated small models from `model_catalog.py` (source: ollama.com/library and models.dev) with size and fit for this computer. `ModelQuestionCard` shows gigabytes and asks before downloading anything.
- `GET /api/v1/providers` lists the presets above with connection state. Key checks (`POST`) test a key without storing it.

## Routing

**Routing** (`RoutingPanel`, backed by `model_router.py`) maps each engine task to a specific provider/model instead of one global model, and shows per-task recommendations ("Model routing", "Routers & API keys", "Model downloads"). Every task in `TASK_CATALOG`:

| Task id | Label | Used by |
|---|---|---|
| `vector_plan` | Vector plan & scenes | Vector line · Plan station |
| `building_plan` | Building plan & structure | Building line · Plan station |
| `character_plan` | Character plan & look | Character line · Plan station |
| `script` | Script & narration | Vector pipeline · Scriptwriter |
| `video_analysis` | Video analysis | Review & QA |
| `image_analysis` | Image analysis | Review & QA |
| `small_tasks` | Small tasks | Any fast helper step |
| `general` | General & planning | Any general request |
| `colony_outline` | Colony · outline | Colony · vector outline unit |
| `colony_title` | Colony · title & logline | Colony · vector title unit |
| `colony_scene_writer` | Colony · scene writer | Colony · vector scene units |
| `colony_background` | Colony · background motif | Colony · vector background units |
| `colony_caption` | Colony · captions & look lines | Colony · building & character units |
| `colony_critic` | Colony · critic | Colony · critic casts |
| `colony_repair` | Colony · repair | Colony · repair unit |
| `vector_edit` | Vector · change request | Vector line · edit helper |

Each task has a needs vector for quality, structure, speed and cost (`_NEEDS_DEFAULT = {quality: 2.4, structure: 1.8, speed: 0.7, cost: 0.9}`); `score_model` ranks connected models against those needs, and an explicit per-task route saved in `routes.json` wins. Overrides can be seeded from `PVSE_MODEL_ROUTES` (JSON).

## GPU offload

**GPU offload** configures Kaggle rendering for 3D building and character videos (about 30 free GPU hours per week per account). It manages:

- One or more Kaggle accounts (`data/gpu/accounts.json` under the data root); credentials are the username + API key pair from Kaggle, saved locally and never sent anywhere except Kaggle.
- A weekly quota ledger (`data/gpu/jobs.json`) tracking used hours per account (0–168); failover goes to the next account when one is out of quota or its key is rejected.
- A self-contained kernel bundle (`bundle.py`, `worker.py`) that runs the same renderer on Kaggle; `dispatcher.py` uploads the job, polls it, downloads frames and verifies `result.json`.
- Render modes: `auto` (try remote, fall back to local CPU on failure — default), `off` (never offload; local CPU only) and `kaggle` (remote only; raises on failure). Settings are stored in `<data root>/gpu/settings.json` (mode, `kernel_slug` default `pvse-render-gpu`, `weekly_hours` default 30). `PVSE_RENDER_DEVICE` separately selects the local rasterizer: unset/empty = pure Python, `auto`/`cpu`/`cuda` = PyTorch (`studio3d/gpu_raster.py`), with CUDA used when present in `auto`.

## Advanced

The **Advanced** tab has four sections:

- **Local runtimes** — all eight runtime endpoints with running status, binary path, model list and **Use** buttons.
- **Model files on disk** — GGUF/LoRA files found on this computer (searched in `PVSE_MODEL_DIRS`, the provider setup dir and the user model folder) with sizes.
- **Environment variables** — which provider and runtime environment variables are currently set (names only, never values).
- **All providers** — the full preset list with signup links and environment-variable names.

Model downloads live in **Routing → Model downloads** (`POST /api/v1/providers/setup/install` starts an install; `GET /api/v1/providers/setup` reports progress and what is installed).

## Appearance

The interface uses the warm paper and ink theme with golden-yellow (`--primary: 45 93% 47%`, `#EAB308`) buttons, highlights and focus rings; older red/vermilion accents were replaced. Light and dark modes are both supported (`ThemeContext`).

## Settings files

| File | What it stores | Override |
|---|---|---|
| `~/.pvse/settings.json` | `video` (resolution preset + size), `storage.data_dir`, provider keys, routing choices, GPU render mode | `PVSE_SETTINGS_FILE` |
| `<data root>/gpu/accounts.json` | Kaggle account list | — |
| `<data root>/gpu/jobs.json` | Weekly GPU quota ledger | — |
| Environment variables | `PVSE_DATA_DIR`, `PVSE_API_KEY`, `PVSE_LLM_*`, `<PROVIDER>_API_KEY`, … | — |

See [Configuration](../reference/configuration.md) for the complete variable list and defaults.
