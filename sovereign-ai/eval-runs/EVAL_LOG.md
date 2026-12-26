# Sovereign AI — evaluation log

Recorded: **2026-12-11** (baselines) and **2026-12-23** (LoRA fine-tune, int8
quantization benchmark).

This log summarizes the reproducible evaluation of the Sovereign AI repository
(`sovereign-ai/` in `JatinKumarSharma/Agentic_AI_Projects`). Every number below
comes from a committed JSON report in this folder; each report records the
config, git commit, dataset digest and all 1,000 per-item predictions. A copy
is also kept in the portfolio site repository for the public evaluation pages.

This is a closed-label classification evaluation (yes / no / maybe) of a small
local model. It is **not** a 5-D free-text response score and is not comparable
to the Financial Research Assistant or CVI logs.

## Scope and method

- **Task:** PubMedQA reasoning-question classification with a one-word
  `yes` / `no` / `maybe` answer, greedy decoding, `max_new_tokens=8`.
- **Dataset:** deterministic 50,000-example subset of the PubMedQA artificial
  pool for train/val (45,000 / 5,000); the 1,000-example expert-labeled split
  is held out for evaluation. Frozen eval-set digest: `cf1baeb44f3774af`.
- **Metrics:** accuracy, macro F1, per-class precision/recall/F1, latency
  p50/p95/p99, throughput (tok/s).
- **Environment:** one CPU-only machine, single seed (42), single run. Models
  and data are cached locally; `SOVEREIGN_OFFLINE=1` fails closed without them.
- **Tests:** 77 offline tests pass in CI
  (`.github/workflows/sovereign-ai-tests.yml`, Python 3.12).

## Results — same frozen 1,000-example eval set

| Run | Backend | Accuracy | Macro F1 | p95 ms | p99 ms | tok/s |
|---|---|---:|---:|---:|---:|---:|
| [Qwen3-0.6B base](20261211T193246Z_baseline-hf-qwen3-0_6B.json) | hf fp32 CPU | 0.155 | 0.1234 | 1,905 | 2,203 | 5.33 |
| [+ LoRA r=8 (2k examples)](20261223T070706Z_lora-r8-2k.json) | hf fp32 CPU | 0.655 | 0.419 | 1,234 | 1,450 | 2.23 |
| [int8 dynamic (base model)](20261223T095148Z_quant-int8.json) | hf int8 CPU | 0.425 | 0.282 | 1,057 | 1,183 | 9.83 |
| [llama3.2:3b zero-shot](20261211T181114Z_baseline-llama3_2-3b.json) | ollama:llama3.2:3b, Q4_K_M | 0.722 | 0.5013 | 2,577 | 3,077 | 1.72 |
| Majority ("yes", reference) | not a model run | 0.552 | 0.237 | — | — | — |

The majority reference is computed in the
[training report](20261223T065026Z_train-lora-r8-2k.json). Two smaller runs in
the same folder — a 200-example dummy smoke run and a 25-example Ollama probe —
are smoke checks, not part of the scored comparison.

## Fine-tune (LoRA)

Recorded in the
[training report](20261223T065026Z_train-lora-r8-2k.json):

- Qwen3-0.6B, LoRA `r=8` on q/v_proj, `alpha=16`, learning rate `0.0002`,
  1 epoch, `max_seq_len=768`, batch size 1 with gradient accumulation 8,
  seed 42.
- 2,000 training examples, 1,993 trainable features, 1,146,880 trainable
  parameters, 250 optimizer steps, 5,377.2 s on CPU. Checkpoint/resume is
  supported (`resumed_from_checkpoint: false` for this run).
- Result on the frozen eval set: accuracy **0.155 → 0.655**, macro F1
  **0.1234 → 0.419**, above the always-"yes" majority baseline
  (0.552 / 0.237).

## What these numbers do not claim

- **Mostly format recovery, not new biomedical knowledge.** The base model
  predicted "maybe" on 930 of 1,000 eval examples (yes recall 0.0888, no recall
  0.0059, maybe recall 0.9455). The adapter never predicts "maybe".
- **A structural cap.** The training split has 41,731 yes and 3,269 no labels
  and zero "maybe" labels, so any model trained on it has zero maybe recall by
  construction and macro F1 is capped at 0.667.
- **Not the best model in the table.** LoRA trails llama3.2:3b zero-shot on
  the same eval set (accuracy 0.722, macro F1 0.5013).
- **int8 shifted quality, it did not improve capability.** Benchmarked on the
  base model only (quantized + adapter is rejected by the backend by design):
  accuracy moved 0.155 → 0.425 and macro F1 0.1234 → 0.282, with 207 unknown
  answers. That is an output-distribution shift. The measurable result is speed
  and size: p95 1,736 → 1,057 ms (1.64× faster), p99 2,043 → 1,183 ms (1.73×),
  throughput 5.83 → 9.83 tok/s (1.69×), state dict 1.52 GB → 1.22 GB (0.80×;
  embeddings and norms stay fp32).
- **Latency is run-specific on CPU.** The standalone fp32 base run measured p95
  1,905 ms while the int8 benchmark's fp32 leg measured 1,736 ms on the same
  machine. Single seed, single run: no confidence intervals are claimed.
- **int8 is not a serving story.** 9.8 tok/s on CPU PyTorch is a measured
  tradeoff on this machine, not a production serving benchmark. GGUF /
  llama.cpp is untested.

## Links

- Project README: [`../README.md`](../README.md)
- Case study: https://jatin-sharma-portfolio-ten.vercel.app/case-study/sovereign-ai
- Repository: https://github.com/JatinKumarSharma/Agentic_AI_Projects/tree/main/sovereign-ai
- Demo video: https://jatin-sharma-portfolio-ten.vercel.app/sovereign-ai-demo.mp4
- Portfolio-site copy: https://github.com/JatinKumarSharma/Jatin_Sharma_Portfolio/blob/main/eval-runs/SOVEREIGN_AI_EVAL_LOG.md
