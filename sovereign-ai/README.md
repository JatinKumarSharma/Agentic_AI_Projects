# sovereign-ai

[![sovereign-ai tests](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml/badge.svg?branch=main)](https://github.com/JatinKumarSharma/Agentic_AI_Projects/actions/workflows/sovereign-ai-tests.yml)
[![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)](https://www.python.org/downloads/)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-lightgrey)](LICENSE)

A **local-first, evals-first** portfolio project: fine-tune a small open-weight
model on biomedical QA (PubMedQA), quantize it, and serve it locally — with every
claim backed by a reproducible metrics report committed under `eval-runs/`.

Everything runs on your own machine. No paid APIs, no secrets, no auto-publish.
The only network use is one-time, free downloads (HuggingFace dataset + model)
that are then cached locally; `SOVEREIGN_OFFLINE=1` makes the pipeline fail
closed without them.

The constraint is the point: weights, data, evaluation and serving stay on
your machine. For the narrative version — design decisions, caveats and next
steps — see the [portfolio case study](https://jatin-sharma-portfolio-ten.vercel.app/case-study/sovereign-ai).

## Results at a glance

| run | accuracy | macro F1 | p95 ms | tok/s |
|-----|----------|----------|--------|-------|
| [Qwen3-0.6B base](eval-runs/20261211T193246Z_baseline-hf-qwen3-0_6B.json) | 0.155 | 0.1234 | 1,905 | 5.33 |
| [+ LoRA r=8 (2k examples)](eval-runs/20261223T070706Z_lora-r8-2k.json) | 0.655 | 0.419 | 1,234 | 2.23 |
| [int8 dynamic (base model)](eval-runs/20261223T095148Z_quant-int8.json) | 0.425 | 0.282 | 1,057 | 9.83 |
| [llama3.2:3b zero-shot](eval-runs/20261211T181114Z_baseline-llama3_2-3b.json) | 0.722 | 0.5013 | 2,577 | 1.72 |
| majority ("yes", reference) | 0.552 | 0.237 | — | — |

All rows use the same frozen 1,000-example eval set (digest
`cf1baeb44f3774af`), single seed and one CPU-only machine. The full table and
caveats are in [Results](#results); int8's 0.425 accuracy is a distribution
shift, not a capability gain.

## Demo video

A ~40-second edited terminal recording of the offline test suite, a 10-example
eval run (model load, metrics, report written to `eval-runs/`), and a loopback
server answering a question over HTTP:

[![Sovereign AI demo — terminal frame of the smoke eval results](assets/sovereign-ai-demo-poster.jpg)](assets/sovereign-ai-demo.mp4)

Click the frame to watch, or open [sovereign-ai-demo.mp4](assets/sovereign-ai-demo.mp4).

Edited for length and privacy: idle waits are sped up, held frames keep the
results readable, OS clipboard overlays were cut, and local file paths are
redacted. No audio.

## What it does

1. **Dataset** — PubMedQA: a deterministic 50k subset of the artificial pool for
   train/val (45k/5k), and the 1k expert-labeled split as a held-out eval set
   (never trained on). Cached as JSONL under `data/`.
2. **Baseline** — zero-shot eval of the base model (`Qwen/Qwen3-0.6B`, Apache-2.0)
   with greedy decoding: accuracy, per-class precision/recall/F1 over
   yes/no/maybe, latency p50/p95/p99, throughput.
3. **Fine-tune** — LoRA adapter on the train split (QLoRA on GPU is the noted
   scale-up path; this box is CPU-only, stated plainly below).
4. **Quantize + serve** — int8 dynamic quantization, then re-run the same eval:
   quality delta vs baseline, latency/throughput delta. Every number lands in
   `eval-runs/*.json` and in the results table below.

## Results

Every row links to its raw report. Reports record the config, git commit,
dataset digest and all 1,000 per-item predictions. The narrative version with
the same caveats is in [`eval-runs/EVAL_LOG.md`](eval-runs/EVAL_LOG.md).

| run | backend | n | accuracy | macro F1 | p95 ms | p99 ms | tok/s |
|-----|---------|---|----------|----------|--------|--------|-------|
| [smoke](eval-runs/20261211T165613Z_smoke.json) | dummy | 200 | 0.355 | 0.347 | 0.003 | 0.005 | 281k |
| [ollama-probe](eval-runs/20261211T174102Z_ollama-probe.json) | ollama:llama3.2:3b (local) | 25 | 0.76 | 0.4625 | 2843 | 7215 | 1.39 |
| [baseline-llama3.2-3b](eval-runs/20261211T181114Z_baseline-llama3_2-3b.json) | ollama:llama3.2:3b (local, Q4_K_M) | 1000 | 0.722 | 0.5013 | 2577 | 3077 | 1.72 |
| [baseline-hf-qwen3-0.6B](eval-runs/20261211T193246Z_baseline-hf-qwen3-0_6B.json) | hf:Qwen3-0.6B base (fp32 CPU) | 1000 | 0.155 | 0.1234 | 1905 | 2203 | 5.33 |
| [lora-r8-2k](eval-runs/20261223T070706Z_lora-r8-2k.json) | hf:Qwen3-0.6B + LoRA r=8 (fp32 CPU) | 1000 | 0.655 | 0.419 | 1234 | 1450 | 2.23 |
| [quant-int8](eval-runs/20261223T095148Z_quant-int8.json) | hf:Qwen3-0.6B base + int8 dynamic (fp32 CPU) | 1000 | 0.425 | 0.282 | 1057 | 1183 | 9.83 |
| majority (always "yes", reference) | — | 1000 | 0.552 | 0.237 | — | — | — |

The majority reference is computed in
[`train-lora-r8-2k.json`](eval-runs/20261223T065026Z_train-lora-r8-2k.json),
not a model run.

Note: the 0.6B **base** model barely follows the one-word format zero-shot
(it predicts "maybe" on 930 of 1,000 eval examples). After LoRA fine-tuning on 2,000 train
examples (r=8 on q/v_proj, 1,146,880 trainable params, 250 optimizer steps),
accuracy rises 0.155 → 0.655 and macro F1 0.1234 → 0.419 on the same frozen
1,000-example eval set (`cf1baeb44f3774af`), above the always-"yes" majority
baseline (accuracy 0.552, macro F1 0.237). The adapter never predicts "maybe":
the train split has no "maybe" labels (41,731 yes / 3,269 no), so "maybe"
recall is 0 by construction and macro F1 is capped at 0.667 for any model
trained on it. Training metrics for that run (recipe, 1,993 trainable
features, 5,377 s on CPU, loss curve, seed 42) are recorded in
`eval-runs/20261223T065026Z_train-lora-r8-2k.json`.

int8 dynamic quantization was benchmarked on the base model only (quantized +
adapter is rejected by the backend) on the same 1,000 examples
(`eval-runs/20261223T095148Z_quant-int8.json`): p95 latency 1,736 → 1,057 ms
(1.64× faster), throughput 5.83 → 9.83 tok/s (1.69×), state dict 1.52 GB →
1.22 GB (0.80×; embeddings and norms stay fp32). The base model's measured
accuracy rose 0.155 → 0.425 (macro F1 0.1234 → 0.282) with 207 unknown answers:
quantization shifts the zero-shot output distribution rather than improving
capability, so treat this as a speed/size result, not a quality gain.

## Architecture

```mermaid
flowchart LR
  DS[dataset.py<br/>PubMedQA cache] --> EV[evaluate.py]
  BK[backends.py<br/>dummy / ollama / hf] --> EV
  EV --> RP[eval-runs/*.json<br/>config + commit + digest + per-item predictions]
  DS --> TR[train.py<br/>LoRA + checkpoint/resume]
  TR --> AD[LoRA adapter]
  AD --> EV
  QT[quantize.py<br/>int8 dynamic] --> QM[quantized state dict]
  QM --> EV
  QM --> BM[benchmark.py<br/>fp32 vs int8]
  BM --> RP
  SV[serve.py<br/>loopback HTTP] --> BK
```

## Layout

```
sovereign/
  config.py     env-driven settings, no secrets, offline flag fails closed
  dataset.py    PubMedQA loader, deterministic subset, local cache, synthetic fallback
  metrics.py    accuracy / per-class P-R-F1 / latency pXX / throughput / deltas
  backends.py   Backend protocol + DummyBackend (tests) + HFBackend (local model)
  evaluate.py   eval harness CLI -> eval-runs/<ts>_<tag>.json
  train.py      LoRA fine-tune CLI (training, checkpoint/resume)
  quantize.py   int8 dynamic quantization of the base model
  benchmark.py  fp32-vs-int8 benchmark CLI -> eval-runs/<ts>_<tag>.json
  serve.py      loopback-only HTTP server (GET /health, POST /answer)
eval-runs/      committed JSON reports + EVAL_LOG.md (the portfolio evidence)
tests/          pytest suite (77 tests), fully offline
.env.example    optional environment overrides (no secrets, no auto-loaded .env)
data/ models/   gitignored local caches
```

## Quickstart

Requires Python 3.12+. Dependencies are pinned in `requirements.txt`
(`torch==2.15.0+cpu` comes from the PyTorch CPU index). Test tooling is in
`requirements-dev.txt`.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
# CPU-only torch must come from the PyTorch index (the +cpu wheel is not on PyPI):
.\.venv\Scripts\python.exe -m pip install torch==2.15.0+cpu --index-url https://download.pytorch.org/whl/cpu
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
```

If you already have CPU torch installed in your system Python, you can instead
create the venv with `python -m venv --system-site-packages .venv` and skip the
explicit torch install.

```powershell
# offline smoke (no downloads):
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe -m sovereign.evaluate --backend dummy --synthetic 200 --tag smoke

# real runs — local ollama model first (no download; dataset cached):
.\.venv\Scripts\python.exe -m sovereign.evaluate --backend ollama --model-name llama3.2:3b --eval-size 1000 --tag baseline

# fully offline afterwards (loopback ollama + cached dataset):
$env:SOVEREIGN_OFFLINE = "1"
.\.venv\Scripts\python.exe -m sovereign.evaluate --backend ollama --tag baseline-offline
$env:SOVEREIGN_OFFLINE = "0"

# HF backend (downloads Qwen/Qwen3-0.6B once; needed for the fine-tune slice):
.\.venv\Scripts\python.exe -m sovereign.evaluate --backend hf --tag baseline-hf
```

The test suite runs without network access and without model downloads
(`DummyBackend` + synthetic examples). CI runs the same `pytest -q` command on a
clean Python 3.12 environment (`.github/workflows/sovereign-ai-tests.yml`).

## Serve locally

```powershell
$env:SOVEREIGN_OFFLINE = "1"
.\.venv\Scripts\python.exe -m sovereign.serve --backend hf --model-path models/Qwen3-0.6B --adapter-path models/lora-r8-2k/adapter --port 8000

# in a second terminal (Windows PowerShell 5.1 strips quotes from `curl.exe -d`,
# so use Invoke-RestMethod there; curl works on bash / PowerShell 7+):
Invoke-RestMethod http://127.0.0.1:8000/health
Invoke-RestMethod http://127.0.0.1:8000/answer -Method Post -ContentType "application/json" -Body '{"question":"Does aspirin reduce heart attack risk?","context":"A randomized trial of 1000 patients."}'
```

`POST /answer` uses the same prompt template, greedy decoding and answer parser
as the eval harness and returns `label`, `answer`, `completion_tokens` and
`latency_ms`; `GET /health` reports the loaded backend. The server binds
`127.0.0.1` and refuses non-loopback hosts. Swap the backend flags for
`--backend ollama --model-name llama3.2:3b` or `--backend hf --quantized`.

## Limitations and next steps

- **No "maybe" examples in training.** The train split has only yes/no, so
  "maybe" recall is structurally 0 and macro F1 is capped at 0.667. Next step:
  source labeled "maybe" examples for training (keeping the frozen 1k eval set
  untouched).
- **The accuracy jump is mostly format recovery, not new knowledge.** The base
  model predicts "maybe" on 930 of 1,000 eval examples; LoRA mainly teaches the
  one-word answer format. It still trails `llama3.2:3b` zero-shot (0.722) on
  this task.
- **Quantization was only benchmarked on the base model.** Quantized + adapter
  is rejected by design (`sovereign/backends.py`); merging the adapter and then
  quantizing is the obvious next slice.
- **Single seed, single run, no confidence intervals.** Latency is CPU-load
  dependent, so numbers vary run to run: the standalone fp32 base run measured
  p95 1,905 ms, while the fp32 leg of the int8 benchmark measured 1,736 ms.
- **CPU int8 throughput (9.8 tok/s) is a measured tradeoff on this machine,
  not a production serving story.** A realistic serving path would be
  GGUF/llama.cpp rather than CPU PyTorch int8.
- **Windows pytest quirk.** `conftest.py` works around a temp-dir ACL issue
  with `0o700` directory modes; Linux CI runs the same suite unmodified.

## Try it yourself

```powershell
# 1. offline test suite (no downloads, ~10s)
.\.venv\Scripts\python.exe -m pytest -q

# 2. offline end-to-end eval with the deterministic dummy backend
.\.venv\Scripts\python.exe -m sovereign.evaluate --backend dummy --synthetic 200 --tag smoke

# 3. loopback server + health check (see "Serve locally" above)
```

## License and attribution

- Project code: Apache License 2.0 — see [`LICENSE`](LICENSE) and
  [`NOTICE`](NOTICE).
- Base model: `Qwen/Qwen3-0.6B` (Apache-2.0), downloaded at runtime.
- Dataset: PubMedQA (`qiaojin/PubMedQA`), downloaded at runtime into the
  gitignored `data/` cache and not redistributed here; review the upstream
  dataset terms before redistributing any portion of it.
- Model weights, adapters and datasets are not committed to this repository.

## Scope and hosting

This project is published as a folder in the
[`Agentic_AI_Projects`](https://github.com/JatinKumarSharma/Agentic_AI_Projects)
monorepo. It is **local-first by design**: there is no hosted demo, and the
root Render deployment shims in the monorepo do not build or serve this folder.
A hosted endpoint would be added only deliberately (and would need to be framed
as a convenience, not the core artifact). The narrative walkthrough — design
decisions, results with caveats and next steps — is on the
[portfolio case study](https://jatin-sharma-portfolio-ten.vercel.app/case-study/sovereign-ai).
