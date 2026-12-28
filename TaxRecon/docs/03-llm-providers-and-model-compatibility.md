# TaxRecon — LLM Providers and Model Compatibility

**Status:** living document · **Last updated:** 2026-12-27
**Companion docs:** [`01-problem-landscape-and-differentiation.md`](./01-problem-landscape-and-differentiation.md) (problem, market) · [`02-architecture.md`](./02-architecture.md) (core architecture, ADR-0002 and ADR-0003) · [`04-deployment-and-editions.md`](./04-deployment-and-editions.md) (hosted demo and downloadable editions) · [`05-implementation-plan.md`](./05-implementation-plan.md) (implementation plan, hosted platform key, progress tracker)

---

## 1. What this document decides

TaxRecon's deterministic engine (ingest, match, decide, audit) needs no AI model and runs with the LLM switched off. The agent layer — diagnosis, supplier-message drafting, eligibility argument — needs a text model. This document defines:

1. The **two ways** an organisation supplies that model: a **local model** running on its own machine, or an **API key** for a hosted provider (§2).
2. The **minimum requirement** a model must meet, and why a parameter count alone is not enough (§3).
3. The **compatibility tiers** the product assigns to any model it finds (§4).
4. The **registry of smallest compatible models** — local and API — that the product lists and recommends (§5).
5. How the agent **recognises local models** that are already installed (§6).
6. How the **API key flow** works, and how keys are stored (§7).
7. **Limits, retries, fallbacks, cost caps and traces** (§8–§9).
8. The **evaluation gate**: how a model earns a place on the supported list, and the quality bar (§10).
9. What the **user is told** in the interface (§11).

The rule from ADR-0001 is unchanged: the model never touches match arithmetic or decision maths. Everything here concerns the agent layer only, and a failed or absent model never blocks the deterministic run.

## 2. Two modes, one interface

| Mode | What the user does | Where inference runs | Where invoice context goes |
|---|---|---|---|
| **Local model** | Installs a supported model in Ollama, LM Studio or llama.cpp/vLLM on the same machine (or lets TaxRecon pull it) | On the user's or organisation's own hardware | Nowhere — it stays on the machine |
| **API key** | Picks a provider, pastes a key, picks a supported model | The provider's servers | The minimal redacted exception context (evidence rows, GSTINs, invoice numbers, amounts) — never full registers |
| **No model** | Chooses "engine only" | Nowhere | Nowhere; exceptions are labelled `undiagnosed` with deterministic tier and tax-head notes |

- **Local model is offered wherever TaxRecon runs on the same machine as the runtime** — the self-host editions. On the hosted demo, local runtimes are not reachable, so the choices are API key, a capped platform key where the operator enables one, or engine only.
- **On the hosted demo the platform key is the owner's Groq key on Groq's free plan** (ADR-0005, doc 05 §1). Groq's free-plan limits (as of 2026-12-27: 10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day per model, organisation-wide) are therefore the binding constraint on live AI diagnosis, and the platform path is metered in requests and tokens, not dollars (§8.1).
- **One internal provider interface.** Every agent call goes through a single interface with two adapters: a local-runtime adapter (Ollama native API, or an OpenAI-compatible `/v1` endpoint for LM Studio, llama.cpp server and vLLM) and an API adapter (native clients for OpenAI, Anthropic, Google, Mistral, Groq and OpenRouter, plus any user-supplied OpenAI-compatible base URL for a company gateway). Agents never know which adapter served them.
- **No retrieval, no embedding model.** The diagnosis agent receives its evidence rows directly in the prompt (doc 02 §6.4). There is no vector store to configure and no embedding model to pick in v1.

**ADR-0002 (decision):** provider access is provider-agnostic and local-first — one interface, two adapters, a registry file that defines what is supported, and an evaluation gate that any model must pass before it is labelled supported.

**Per-task routing and fallbacks:**

| Task | Needs | Routing |
|---|---|---|
| Diagnosis agent (label + cited evidence) | Best available structured-output reliability | Primary model chosen by the organisation |
| Supplier-message and explanation drafting | Good writing, weaker reasoning acceptable | Same primary model; optionally a cheaper/faster model on the same provider |
| Eligibility argument (S.17(5)) | Reasoning quality | Primary model |

Fallback chain on a failed call: retry → (optional) second provider the organisation configured → park the exception as `undiagnosed` with the deterministic notes and re-queue later. The deterministic engine result is never rolled back because a model failed. The agent may not switch provider or model on its own; routing is configuration set by an Admin.

## 3. Minimum requirement

### 3.1 The stated requirement

The product tells the user, before they pick a model, that a model must meet **all** of:

| Requirement | Threshold | Why |
|---|---|---|
| Parameters | **≥ 7B total** (and ≥ 3B active for mixture-of-experts models) | Below this, constrained diagnosis and tool use become unreliable |
| Tool calling | Supported by the model and the serving runtime | The agent calls deterministic tools; it must produce valid calls |
| Structured output | JSON-schema-constrained output enforced by the runtime or the adapter | Every diagnosis is parsed against a fixed schema; free-form labels are rejected |
| Context length | **≥ 32,000 tokens** | System prompt + taxonomy + evidence rows + schema |
| Licence | Permits the use (commercial use for organisational deployment) | Enterprise deployments |

### 3.2 Why a parameter count is a floor, not a promise

Parameter count correlates loosely with tool-calling and structured-output reliability. A public benchmark of small models on a 16 GB machine shows the overlap clearly (Berkeley Function Calling Leaderboard scores for the tool-use categories, one test harness):

| Model | Size (Q4, approx.) | BFCL avg | NexusRaven (API understanding) |
|---|---|---|---|
| Gemma 4 E4B-it | ~5 GB | 65.3% | 60.4% |
| Qwen3.5-9B | ~5 GB | 64.0% | 77.1% |
| Qwen2.5-7B | ~4.7 GB | 63.3% | 70.8% |
| Gemma 4 E2B-it | ~3 GB | 62.0% | 47.9% |
| Gemma 3 12B | ~7.3 GB | 62.0% | 68.8% |
| Llama 3.1 8B | ~4.7 GB | 51.3% | 66.7% |
| Mistral-Nemo 12B | ~7.1 GB | 49.3% | 66.7% |

A 4.5B-effective model can outscore a 12B one on tool use, and two 8B–12B models sit below 52%. Those are third-party figures on a general benchmark, not our task — so TaxRecon adds a **compatibility check** on top of the floor (ADR-0003).

### 3.3 The compatibility check (smoke test)

On first connect of any model — local or API — TaxRecon runs a fixed 10-case smoke test taken from the frozen gold set (doc 02 §6.7): 10 exceptions spanning the main diagnosis labels, including at least one case whose correct answer is "insufficient evidence → unknown". It measures:

- **Schema-valid output rate** — share of cases returning parseable output on the first attempt and after one repair retry.
- **Diagnosis accuracy** — top-1 label against the gold label.
- **Citation faithfulness** — every cited evidence id exists in the supplied evidence (validated deterministically, never by a model).

The check uses the organisation's own chosen model and costs a few thousand tokens. Its result is stored with the model configuration and shown on the model's card. A local model on slow hardware may take a minute; the test is optional to skip, but skipping leaves the model marked **Unverified** (§4).

## 4. Compatibility tiers

| Tier | Condition | What the product does |
|---|---|---|
| **Supported** | Meets the floor (§3.1), is in the registry (§5), and its last full gold-set evaluation met the quality bar (§10) | Recommended; selectable with no warning |
| **Compatible with warning** | Meets the floor, is in the registry, but has not been fully evaluated, or the full evaluation was below the bar | Selectable after the warning; smoke-test result shown |
| **Unverified** | Meets the floor, not in the registry (e.g. an unknown API model id or a newly released local model) | Smoke test required before selection; shown as unverified |
| **Not supported** | Below the floor (e.g. under 7B, no tool calling, no structured output, context under 32K) | Cannot be selected for the agent layer; the message names the failed requirement and points to the list in §5. Engine-only mode still works |

A model never moves tiers on a vendor claim. It moves when a recorded evaluation says so, and each registry entry carries a `verified_on` date.

## 5. Registry of smallest compatible models

The registry is a versioned file in the repository (`registry/models.yaml` at build time), not text hard-coded in the interface. Each entry holds: id, display name, provider or runtime, API model id or local pull tag, total and active parameters, context length, tool calling (yes/no), structured-output mode, licence, approximate price (API) or download size (local), hardware guidance, `verified_on`, and the latest evaluation score.

The tables below are the **candidate list as of December 2026**; the supported list is settled by the evaluation gate (§10) and published in the registry with scores. Prices and model ids change — each is re-verified before an entry is marked Supported.

### 5.1 Local models (install locally, run on own hardware)

Ordered smallest-first. "Fits" is the approximate Q4 download size.

| Model (Ollama tag) | Parameters | Context | Tools | Licence | Fits | Note |
|---|---|---|---|---|---|---|
| Gemma 4 E4B (`gemma4:e4b`) | 4.5B effective | 128K | Yes | Apache 2.0 | ~5 GB | Smallest candidate; parameter count is effective, not total — confirm on model card before listing |
| Qwen3.5-9B (`qwen3.5:9b`) | 9.7B | 262K | Yes | Apache 2.0 | ~5 GB | Strongest API-understanding score in the benchmark above |
| Qwen3 8B (`qwen3:8b`) | 8B | 128K | Yes | Apache 2.0 | ~5 GB | Current default pick for 8 GB cards |
| Qwen2.5 7B (`qwen2.5:7b`) | 7.6B | 128K | Yes | Apache 2.0 | ~4.7 GB | Strong JSON adherence at 8 GB tier |
| Mistral-Nemo 12B (`mistral-nemo:12b`) | 12.3B | 128K | Yes | Apache 2.0 | ~7.1 GB | Multilingual |
| Gemma 4 12B (`gemma4:12b`) | 12B | 256K | Yes | Apache 2.0 | ~8 GB | Step-up tier |
| Llama 3.1 8B (`llama3.1:8b`) | 8B | 128K | Yes | Llama licence | ~4.9 GB | Compatibility baseline only — scored 51% in the benchmark above |
| Gemma 4 E2B / 3B-class models | < 5B effective or 3B | — | varies | — | ~2–3 GB | **Not recommended** for the diagnosis agent (below floor or unverified parameters); engine-only or drafting helper |

**Hardware guidance shown with the list:** 16 GB RAM minimum; an 8 GB GPU (or 16 GB unified memory on a Mac) for the ~5 GB tier to be usable interactively; CPU-only works but expect roughly 5–20 s per diagnosis call.

### 5.2 API models (get a key and enter it)

The provider list is fixed; the model ids come from the registry and, where the provider exposes a models list, from the provider itself.

| Provider | Adapter | Small compatible models (candidate) | Approx. price per 1M tokens, in / out (Dec 2026) | Notes |
|---|---|---|---|---|
| Mistral | Native | Ministral 3 8B, Mistral Nemo (12.3B), Mistral Small 24B | Nemo ~$0.029 / $0.030; Small ~$0.05 / $0.08 | Cheapest verified tool-calling models |
| OpenRouter | Native | Llama 3.1 8B Instruct, Mistral Nemo, Gemma 3 12B, GPT-OSS-20B, Qwen2.5 7B, and provider small tiers | Llama 3.1 8B ~$0.02 / $0.04; GPT-OSS-20B ~$0.085 out | One key, many models; model names include a provider prefix |
| Groq | Native | GPT-OSS 120B, GPT-OSS 20B — the only chat models on Groq's free plan as of 2026-12-27; paid tier adds others (ids pinned in the registry at build time) | Free plan: 10 requests/min, 100 requests/day, 8K tokens/min, 200K tokens/day per model, organisation-wide | Very fast; Llama models left Groq's free tier (enterprise-only since Aug 2026) and must not be recommended to a free-plan user. Hosted platform default: GPT-OSS 120B |
| OpenAI | Native | Smallest GPT tier that meets the floor; GPT-OSS-20B/120B where offered | Per provider list | Registry records the current small-tier id at build time |
| Anthropic | Native | Smallest Claude tier that meets the floor (Haiku class) | Per provider list | Registry records the current id at build time |
| Google | Native | Smallest Gemini Flash tier that meets the floor | Per provider list | Registry records the current id at build time |
| Custom (OpenAI-compatible) | OpenAI-compatible | Any company gateway, Azure OpenAI, vLLM, llama.cpp server | Organisation's own | Requires base URL + key (key optional for a local gateway) |

General-floor API models below the threshold (e.g. Llama 3.2 3B, Ministral 3 3B, Gemma 4 E2B) are listed under "Not recommended" so a user who already owns a key for them understands why.

The model ids for OpenAI, Anthropic and Google small tiers are deliberately recorded as "current small tier, pinned in the registry at build time" rather than guessed in a document — provider catalogues changed several times in 2026, and the registry plus its `verified_on` date exists exactly so the product never recommends a retired id.

### 5.3 How a model is identified for the parameter check

- **Local:** the runtime reports it — Ollama `/api/show` gives `details.parameter_size` (e.g. `8.0B`) and `model_info` context length and capabilities; LM Studio's model list reports architecture and context; for llama.cpp/vLLM the registry matches the served model name and falls back to Unverified.
- **API (native providers):** the provider does not expose parameter counts. The registry maps known model ids to their parameters; an id not in the registry is **Unverified** and must pass the smoke test.
- **API (OpenRouter-style hosts):** where the models endpoint publishes metadata, it is used as a hint only; the registry remains the authority.

## 6. Recognising local models (local-model discovery)

1. **Detect the runtime.** The backend probes, in order: Ollama (`GET /api/tags`, then `GET /api/show` per model for capabilities, parameter size, context), LM Studio (`GET /v1/models` and its local model-info endpoint), and any OpenAI-compatible server on the standard local ports (llama.cpp server 8080, vLLM 8000). Probes go only to loopback addresses and, when TaxRecon runs in Docker, the Docker host gateway (`host.docker.internal`) — never an arbitrary LAN or internet host (SSRF guard).
2. **Refresh and list.** Discovery runs at startup, on "Refresh", and in the background every few minutes while the settings page is open. Each found model appears as a card: name, parameter count, quantisation, context length, tools badge, and the tier from §4 computed against the floor.
3. **Select.** A model that meets the floor becomes the diagnosis model in one click. A model below the floor is shown greyed with the reason ("no tools capability", "7B floor not met", "context 8K < 32K").
4. **Nothing installed.** The page lists the exact install-and-pull commands for the smallest candidates, e.g. `ollama pull qwen3:8b`, with the download size. A "Pull model" button runs the pull through the local runtime if the operator enables it; otherwise the user runs the command.
5. **Runtime not running.** A clear state: "Ollama is not running — start it, or choose an API key, or run engine-only." Detection retries on demand only; no busy polling.
6. **Changing model mid-period.** Switching the diagnosis model does not rewrite past diagnoses; each `agent_runs` row records the model that produced it, and re-diagnosis is an explicit user action.

## 7. The API key flow

1. **Settings → AI model → API key.**
2. **Pick a provider** from §5.2, or "Custom (OpenAI-compatible)" with a base URL.
3. **Paste the key.** The field is write-only; after saving, the UI shows only a masked hint (e.g. `sk-…7f2a`).
4. **Test connection.** A minimal real call (a few tokens) confirms the key works and the base URL is reachable. Failure messages distinguish: invalid key, no credit/quota, model not available on this key, network unreachable, timeout.
5. **Pick a model** from the provider's registry entries (or type an id; then it is Unverified). The card for each model shows the floor check (§3.1) and the tier (§4).
6. **Smoke test** (§3.3) runs automatically on selection; the result is shown and stored.
7. **Optional second provider** as the fallback in §2.

**Key storage.** Keys are encrypted at rest with authenticated encryption (AES-GCM or Fernet) using a master key from the environment (`TAXRECON_SECRET_KEY`) or, on a self-hosted install, a generated secret file readable only by the service account. On the hosted edition each organisation's key is stored encrypted under the platform master key and is never readable back through any API. Keys are never written to logs, traces, audit payloads or error messages; adapters redact them from any outbound error text before logging. Losing the master key makes stored provider keys unrecoverable — they are re-entered; nothing else is affected.

## 8. Limits, retries and cost control

| Control | Default | Configurable |
|---|---|---|
| Max output tokens per call | 1,200 (diagnosis), 2,000 (drafting) | Per organisation |
| Request timeout | 60 s local, 30 s API | Per provider |
| Retries | 2, exponential backoff with jitter, on 429/5xx/timeout/network only; never on 4xx validation | Fixed |
| Repair retry on invalid schema output | 1 (re-ask with the validation error), then park as `diagnosis_failed` | Fixed |
| Per-request cost ceiling (BYOK API) | Refuse calls estimated above $0.05 | Per organisation |
| Monthly spend cap (BYOK API) | $5 per organisation (estimate; $0 = no cap; engine-only is always free). Never applies to the platform key | Per organisation, in settings |
| Concurrency | Bounded worker pool for diagnosis (default 2 local / 4 API; platform path 1–3 under the global token bucket) | Per organisation |
| Circuit breaker | Open after 5 consecutive provider failures; half-open probe after 60 s | Fixed |

### 8.1 Platform key on the hosted demo — quotas in requests and tokens

The platform key is the owner's Groq key on the free plan, so the controls are the provider's own limits (10 RPM, 100 RPD, 8K TPM, 200K TPD as of 2026-12-27) with headroom kept inside each one:

| Control | Default | Configurable |
|---|---|---|
| Tokens per platform diagnosis call | Input ≤ 1,800 + output ≤ 700 (≈ 2,500 tokens worst case); drafting ≤ 400 output | Operator env |
| Global daily call quota | 60 live diagnosis calls/day (of 100 RPD), counted in rows, reset 00:00 UTC | Operator env |
| Global daily token budget | 180,000 tokens/day (90% of 200K TPD), counted from provider-reported usage | Operator env |
| Global pacing | Token bucket 8 requests/min (under 10 RPM), max 3 in flight, minimum spacing ~7.5 s | Operator env |
| Per visitor | 1 live diagnosis request/day, up to 2 exceptions per request (max 2 calls) | Operator env |
| Per signed-in organisation (no own key) | 10 live diagnoses/month | Operator env |
| Demo page | Diagnoses for the seeded demo exceptions are precomputed from a real model run at seed time and stored with their `agent_runs` rows; the daily reset restores them without calling the provider; they do not count against the daily quota | Seed manifest |
| Counter storage | `usage_ledger` + `platform_quota` rows in Postgres, incremented under `pg_advisory_xact_lock`, so counters survive sleep, restart and redeploy | Fixed |

When the global daily quota is reached (or the operator removes the key, or Groq returns 429), the platform path refuses new calls with `quota_exhausted` and the reset time; the remaining live requests stay undiagnosed, the precomputed demo diagnoses and each organisation's own key keep working, and the deterministic engine, decision maths, exports and approvals are unaffected. The BYOK monthly cap behaves the same way for a single organisation's own key.

## 9. Traces

Every agent call writes an `agent_runs` row (doc 02 §7) with: organisation, exception, agent, provider, model, prompt template version and hash, the rendered prompt and raw response (stored encrypted-or-local like all data, viewable by an Admin), tool calls and outputs, input/output tokens, latency, estimated cost, retry count and whether a fallback provider served it. The trace view under an exception shows the diagnosis next to the evidence ids it cited, and lets the reviewer see exactly what was sent and what came back. Prompts live in versioned files in the repository with named variables, not in code strings.

## 10. Evaluation gate and quality bar

**Gold set.** The frozen gold set from doc 02 §6.7: hand-labelled exceptions across the taxonomy in doc 01 §5, with the correct label, the acceptable evidence ids, and at least one "insufficient evidence → unknown" case per batch. It grows with each release; versions are frozen so scores are comparable.

**Gate run (full).** Run before a model is labelled Supported and whenever the registry entry, prompt version or model id changes: the whole gold set through the diagnosis agent on that model. Reported per model:

| Metric | Bar to be Supported |
|---|---|
| Schema-valid output (after 1 repair) | ≥ 99% |
| Diagnosis accuracy (top-1 vs gold label) | ≥ 85% |
| "Unknown" behaviour — correctly abstains on the insufficient-evidence cases | ≥ 80% |
| Citation faithfulness (every cited id exists in supplied evidence) | 100% (deterministic check) |
| Estimated cost per 100 diagnoses | Reported, no bar (API); reported for all |
| Median latency per diagnosis | Reported; local models also on the three reference machines (CPU-only 16 GB, 8 GB GPU laptop, 24 GB GPU) |

**Smoke test (short).** 10 cases for the user's first connection (§3.3): requires schema-valid ≥ 9/10 and accuracy ≥ 7/10 to pass; a fail shows the model as Compatible with warning and the full gate score if one exists.

**Smoke test vs gate.** Smoke tests use the user's key and never ship results outward; they are stored in the user's own database. Gate runs are run by maintainers, and the results table (one row per model, with date and gold-set version) is published in the repository and in doc 03's successor table per release. Thresholds are initial values and are changed only with a recorded reason.

**Why this is a differentiator.** The market (doc 01 §10) sells "AI reconciliation" without saying which model, or with what measured quality. TaxRecon lets an organisation pick the model it trusts — local or API — and shows the score of that exact model on a published, frozen test set.

## 11. What the user is told (interface copy)

- **Before choosing a model:** "TaxRecon's diagnosis agent needs a model with at least 7 billion parameters, tool calling, JSON-schema structured output and at least 32K context. Smaller or weaker models can produce unreliable diagnoses. You can run the engine without any model — matching, decisions and exports always work."
- **On the model list:** each model shows parameters, context, tools, licence, size (local) or price (API), tier badge and, where evaluated, its accuracy on our test set.
- **On connect:** the smoke-test result in plain numbers ("12 of 12 schema-valid, 9 of 10 diagnoses correct, 0 uncited references") with a one-line verdict.
- **On a below-floor model:** "Not supported for diagnosis: [reason]. Choose a model from the listed compatible models, or run engine-only."
- **On the hosted demo before the first AI diagnosis:** "AI diagnosis on this demo is powered by Groq on its free plan, provided by the project owner, and limited to 1 live diagnosis request per visitor per day (up to 2 exceptions; signed-in organisations: 10 per month), with a shared daily limit across the whole demo. When the shared limit is used, you still see precomputed example diagnoses. Only the exception's minimal context — invoice numbers, GSTINs, amounts — is sent for diagnosis, never your full files. Matching, decisions and exports never use AI."
- **On the hosted demo when the allowance is used or no platform key is configured:** "Live AI diagnosis is not available right now — the demo's daily AI allowance has been used (it resets at 00:00 UTC), or no key is configured. You can still see the precomputed example diagnoses, and all deterministic features work. Sign up and add your own API key for diagnosis within your own provider's limits."
- **On the demo exception cards:** a precomputed diagnosis is labelled with the model that produced it and the date ("GPT-OSS 120B via Groq, 2026-12-27"), so a stored example is never presented as a live call.

## 12. Failure handling

| Failure | Behaviour |
|---|---|
| No model configured | Engine-only; exceptions labelled `undiagnosed`; UI says AI diagnosis is off and how to turn it on |
| Local runtime not running / model removed | Provider marked unavailable; queued items stay `undiagnosed`; retry on demand |
| Invalid or revoked API key | Clear error naming the provider; no retry storm; model marked unavailable until the key is updated |
| Rate limited (429) | Backoff retries then fallback provider then park |
| Free-plan daily quota reached (100 requests or 200K tokens) | Platform calls refused with `quota_exhausted` and the reset time; circuit stays open until 00:00 UTC; own keys, precomputed demo diagnoses and the engine keep working |
| Free-plan tokens-per-minute reached (8K TPM) | Token bucket paces calls (≈ 2,500 tokens per diagnosis, ≥ 7.5 s spacing); a burst queues and answers `retry_after`; retries never fire inside the same minute |
| Provider free tier changes (model removed from free plan, limits cut) | Registry entry updated and re-verified (the live check is part of the §10 gate); platform quota defaults lowered by env; kill switch `PLATFORM_LLM_ENABLED=false` leaves engine-only running. Llama leaving Groq's free tier in 2026 is the worked example |
| Model returns invalid schema twice | Exception parked `diagnosis_failed`; never a guessed label |
| Model cites an evidence id not supplied | Deterministic validator strips the citation; if the explanation then has no valid citation, the diagnosis is rejected and parked |
| Monthly cost cap reached | New calls refused; queue waits until next period or cap raised; engine unaffected |
| Model below the floor or smoke test failed | Warning or block per §4; the user can still choose engine-only |
| Provider deprecates a model id | Registry entry flagged `retired` with the replacement id; configuration prompts the Admin to switch |

## 13. Sources for the figures in this document

- Small-model tool-use benchmark (`Manojb/small-llm-tool-use-bench`, Hugging Face, accessed 2026-12-27): https://huggingface.co/Manojb/small-llm-tool-use-bench
- "Best Small Language Models (2026): SLMs Compared by Task", VDF AI (2026-10-06): https://vdf.ai/blog/best-small-language-models/
- "Cheapest API Models with Tool Calling (Dec 2026)", LiteLLM models board (2026-12-27): https://models.litellm.ai/rankings/cheapest-models-with-tool-calling
- OpenRouter tool-calling price snapshot (2026-12-25): https://agentdataco.com/compare/cheapest-llm-api-with-tool-calling
- Cheapest open-weights tool-calling models, prices checked 2026-12-26: https://openweightsleaderboard.com/cheapest/tool-calling
- Ollama model library (tools badge and download sizes): https://ollama.com/library
- Groq rate-limit documentation (free-plan RPM/RPD/TPM/TPD per model; gpt-oss models on the free tier; Llama enterprise-only): https://console.groq.com/docs/rate-limits
- Groq free-tier summary and the 14 Dec 2026 rate-limit change: https://klymentiev.com/blog/groq-pricing

Third-party benchmark figures are single-harness results, not TaxRecon's task; they justify the floor and the gate, and are not used as the supported-list score. Prices are as listed on those pages in December 2026 and must be re-checked when a registry entry is verified. Provider free-tier limits are checked the same way: the registry's `verified_on` date and the §10 gate exist so a changed limit or a model removed from a free plan is caught by re-verification rather than by a failed visitor request.
