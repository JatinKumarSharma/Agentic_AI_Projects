"""Curated LLM catalogue: free small/medium open-source models and paid models.

Two categories are listed: open-source models that are free to run locally with
Ollama (small to medium sizes), and paid models — hosted open-weight models and
closed flagship models — for each Studio task. Model facts come from public
catalogues (Ollama library, models.dev, provider pricing pages) checked in
December 2026; model ids and prices change, so every entry carries its source.
"""

from __future__ import annotations

from typing import Any

TASKS: list[dict[str, str]] = [
    {
        "id": "script_writing",
        "label": "Script writing",
        "description": "Video scripts, storyboards, prompts and narration",
    },
    {
        "id": "video_analysis",
        "label": "Video analysis",
        "description": "Shot planning, scene review and video QA (needs a vision model)",
    },
    {
        "id": "image_analysis",
        "label": "Image analysis",
        "description": "Reference images, stills and storyboard review (needs a vision model)",
    },
    {
        "id": "small_tasks",
        "label": "Small tasks",
        "description": "Classification, extraction, JSON repair and quick edits",
    },
    {
        "id": "general",
        "label": "General & planning",
        "description": "Project planning, reasoning and chat",
    },
]

OLLAMA_SOURCE = "https://ollama.com/library"
MODELS_DEV_SOURCE = "https://models.dev"

# category: "open_source_free" (runs locally with Ollama, no key, no cost)
#        or "paid" (needs a provider key; open_weights marks hosted open models)
MODELS: list[dict[str, Any]] = [
    # ── Open-source free, small to medium, local via Ollama ───────────────
    {
        "id": "qwen3.5-2b",
        "name": "Qwen3.5 2B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "2B",
        "provider": "ollama",
        "model_id": "qwen3.5:2b",
        "ollama_tag": "qwen3.5:2b",
        "size_gb": 1.8,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["small_tasks", "general", "image_analysis"],
        "best_for": "Fastest local all-rounder on modest PCs; text and images.",
        "strengths": ["Multimodal (text + image)", "256K context", "Runs on 4 GB RAM"],
        "alternatives": ["gemma4-e2b", "qwen3.5-4b", "gemma4-e4b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3.5-4b",
        "name": "Qwen3.5 4B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "4B",
        "provider": "ollama",
        "model_id": "qwen3.5:4b",
        "ollama_tag": "qwen3.5:4b",
        "size_gb": 3.4,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["script_writing", "small_tasks", "general", "image_analysis"],
        "best_for": "Best small open model for scripts and everyday tasks on a PC without a GPU.",
        "strengths": ["Multimodal", "Strong instruction following for its size", "256K context"],
        "alternatives": ["gemma4-e4b", "qwen3.5-9b", "phi4-mini"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3.5-9b",
        "name": "Qwen3.5 9B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "9B",
        "provider": "ollama",
        "model_id": "qwen3.5:9b",
        "ollama_tag": "qwen3.5:9b",
        "size_gb": 6.6,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["script_writing", "general", "small_tasks", "image_analysis"],
        "best_for": "Best local pick for full video scripts and planning when 8 GB RAM is free.",
        "strengths": ["Multimodal", "Near-flagship writing quality for a 9B", "256K context"],
        "alternatives": ["gemma4-12b", "qwen3.5-4b", "gpt-oss-20b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "gemma4-e2b",
        "name": "Gemma 4 E2B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "2.3B effective",
        "provider": "ollama",
        "model_id": "gemma4:e2b",
        "ollama_tag": "gemma4:e2b",
        "size_gb": 2.3,
        "context": "128K",
        "license": "Gemma Terms of Use",
        "tasks": ["small_tasks", "image_analysis", "general"],
        "best_for": "Tiny multimodal model for quick summaries, JSON and image questions on any laptop.",
        "strengths": ["Text + image + audio", "Very low memory", "128K context"],
        "alternatives": ["qwen3.5-2b", "gemma4-e4b", "llama3.2-3b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "gemma4-e4b",
        "name": "Gemma 4 E4B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "4.5B effective",
        "provider": "ollama",
        "model_id": "gemma4:e4b",
        "ollama_tag": "gemma4:e4b",
        "size_gb": 4.8,
        "context": "128K",
        "license": "Gemma Terms of Use",
        "tasks": ["image_analysis", "small_tasks", "script_writing"],
        "best_for": "Best small local model for image and storyboard analysis.",
        "strengths": ["Strong vision understanding", "Text + image + audio", "128K context"],
        "alternatives": ["qwen3.5-4b", "gemma4-12b", "qwen3-vl-4b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "gemma4-12b",
        "name": "Gemma 4 12B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "12B",
        "provider": "ollama",
        "model_id": "gemma4:12b",
        "ollama_tag": "gemma4:12b",
        "size_gb": 7.6,
        "context": "128K",
        "license": "Gemma Terms of Use",
        "tasks": ["image_analysis", "script_writing", "general"],
        "best_for": "Best medium local model for detailed image analysis and polished writing.",
        "strengths": ["Dense multimodal", "Strong image reasoning", "128K context"],
        "alternatives": ["qwen3.5-9b", "qwen3-vl-8b", "mistral-small3.2-24b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "gemma4-26b",
        "name": "Gemma 4 26B-A4B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "26B MoE (3.8B active)",
        "provider": "ollama",
        "model_id": "gemma4:26b",
        "ollama_tag": "gemma4:26b",
        "size_gb": 15.6,
        "context": "128K",
        "license": "Gemma Terms of Use",
        "tasks": ["general", "image_analysis", "script_writing"],
        "best_for": "MoE model with large-model quality at medium-model speed on 16 GB RAM.",
        "strengths": ["Fast for its quality", "Multimodal", "128K context"],
        "alternatives": ["gpt-oss-20b", "qwen3.5-27b", "gemma4-12b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3-vl-4b",
        "name": "Qwen3-VL 4B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "4B",
        "provider": "ollama",
        "model_id": "qwen3-vl:4b",
        "ollama_tag": "qwen3-vl:4b",
        "size_gb": 3.3,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["video_analysis", "image_analysis"],
        "best_for": "Smallest local vision-language model that handles video frame analysis.",
        "strengths": ["Video understanding", "OCR and UI reading", "256K context"],
        "alternatives": ["qwen3-vl-8b", "gemma4-e4b", "qwen2.5-vl-7b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3-vl-8b",
        "name": "Qwen3-VL 8B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "8B",
        "provider": "ollama",
        "model_id": "qwen3-vl:8b",
        "ollama_tag": "qwen3-vl:8b",
        "size_gb": 6.1,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["video_analysis", "image_analysis"],
        "best_for": "Best local model for video and image analysis.",
        "strengths": ["Long video understanding", "Frame-accurate grounding", "256K context"],
        "alternatives": ["qwen2.5-vl-7b", "gemma4-12b", "qwen3-vl-4b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen2.5-vl-7b",
        "name": "Qwen2.5-VL 7B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "7B",
        "provider": "ollama",
        "model_id": "qwen2.5vl:7b",
        "ollama_tag": "qwen2.5vl:7b",
        "size_gb": 6.0,
        "context": "128K",
        "license": "Apache-2.0",
        "tasks": ["video_analysis", "image_analysis"],
        "best_for": "Proven fallback for video frame and image questions.",
        "strengths": ["Strong object grounding", "Mature tooling", "128K context"],
        "alternatives": ["qwen3-vl-8b", "gemma4-12b", "qwen3-vl-4b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "phi4-mini",
        "name": "Phi-4 mini 3.8B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "3.8B",
        "provider": "ollama",
        "model_id": "phi4-mini:3.8b",
        "ollama_tag": "phi4-mini:3.8b",
        "size_gb": 2.5,
        "context": "128K",
        "license": "MIT",
        "tasks": ["small_tasks", "general"],
        "best_for": "Best tiny local model for JSON, extraction and classification.",
        "strengths": ["Reliable structured output", "Fast on CPU", "MIT license"],
        "alternatives": ["gemma4-e2b", "qwen3.5-4b", "llama3.2-3b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "llama3.2-3b",
        "name": "Llama 3.2 3B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "3B",
        "provider": "ollama",
        "model_id": "llama3.2:3b",
        "ollama_tag": "llama3.2:3b",
        "size_gb": 2.0,
        "context": "128K",
        "license": "Llama Community License",
        "tasks": ["small_tasks", "general"],
        "best_for": "Very light local model for short replies and quick edits.",
        "strengths": ["Tiny footprint", "Fast", "Wide tooling support"],
        "alternatives": ["qwen3.5-4b", "phi4-mini", "gemma4-e2b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3-8b",
        "name": "Qwen3 8B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "8B",
        "provider": "ollama",
        "model_id": "qwen3:8b",
        "ollama_tag": "qwen3:8b",
        "size_gb": 5.2,
        "context": "128K",
        "license": "Apache-2.0",
        "tasks": ["general", "small_tasks", "script_writing"],
        "best_for": "Strong reasoning toggle (thinking mode) in a small local model.",
        "strengths": ["Thinking mode", "Solid reasoning", "128K context"],
        "alternatives": ["qwen3.5-9b", "gemma4-12b", "deepseek-r1-8b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "deepseek-r1-8b",
        "name": "DeepSeek-R1 Distill 8B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "8B",
        "provider": "ollama",
        "model_id": "deepseek-r1:8b",
        "ollama_tag": "deepseek-r1:8b",
        "size_gb": 4.9,
        "context": "128K",
        "license": "MIT",
        "tasks": ["general", "script_writing"],
        "best_for": "Local step-by-step reasoning for plans and multi-step tasks.",
        "strengths": ["Visible reasoning", "Good at planning", "MIT license"],
        "alternatives": ["qwen3-8b", "qwen3.5-9b", "gpt-oss-20b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "gpt-oss-20b",
        "name": "gpt-oss 20B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "20B MoE (3.6B active)",
        "provider": "ollama",
        "model_id": "gpt-oss:20b",
        "ollama_tag": "gpt-oss:20b",
        "size_gb": 13.0,
        "context": "128K",
        "license": "Apache-2.0",
        "tasks": ["general", "script_writing", "small_tasks"],
        "best_for": "Best medium local model for tool-style tasks and planning on 16 GB RAM.",
        "strengths": ["Strong reasoning", "Fast MoE decode", "Apache-2.0"],
        "alternatives": ["qwen3.5-27b", "gemma4-26b", "qwen3.5-9b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "qwen3.5-27b",
        "name": "Qwen3.5 27B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "27B",
        "provider": "ollama",
        "model_id": "qwen3.5:27b",
        "ollama_tag": "qwen3.5:27b",
        "size_gb": 17.0,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["general", "script_writing", "image_analysis"],
        "best_for": "Largest small-PC local model for near-paid script quality.",
        "strengths": ["Multimodal", "256K context", "Strong writing"],
        "alternatives": ["gpt-oss-20b", "gemma4-26b", "qwen3.5-9b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    {
        "id": "mistral-small3.2-24b",
        "name": "Mistral Small 3.2 24B",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "medium",
        "params": "24B",
        "provider": "ollama",
        "model_id": "mistral-small3.2:24b",
        "ollama_tag": "mistral-small3.2:24b",
        "size_gb": 14.8,
        "context": "128K",
        "license": "Apache-2.0",
        "tasks": ["image_analysis", "general", "small_tasks"],
        "best_for": "Local vision + function calling alternative from Mistral.",
        "strengths": ["Multimodal", "Function calling", "Apache-2.0"],
        "alternatives": ["gemma4-12b", "qwen3.5-27b", "qwen3-vl-8b"],
        "pricing": "Free (local)",
        "source": OLLAMA_SOURCE,
    },
    # ── Paid: hosted open-weight models ───────────────────────────────────
    {
        "id": "deepseek-chat",
        "name": "DeepSeek V3.2",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "671B MoE (37B active)",
        "provider": "deepseek",
        "model_id": "deepseek-chat",
        "ollama_tag": None,
        "size_gb": None,
        "context": "128K",
        "license": "MIT",
        "tasks": ["script_writing", "general", "small_tasks"],
        "best_for": "Cheapest high-quality paid open-weight model for scripts and general work.",
        "strengths": ["Very low token cost", "Strong writing", "Open weights"],
        "alternatives": ["qwen3.5-122b", "gpt-oss-120b", "deepseek-r1"],
        "pricing": "≈ $0.27 / $1.10 per 1M tokens (cache miss in/out)",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "deepseek-r1",
        "name": "DeepSeek R1",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "671B MoE (37B active)",
        "provider": "deepseek",
        "model_id": "deepseek-reasoner",
        "ollama_tag": None,
        "size_gb": None,
        "context": "128K",
        "license": "MIT",
        "tasks": ["general", "script_writing"],
        "best_for": "Paid open-weight reasoning model for hard planning and analysis.",
        "strengths": ["Deep reasoning", "Open weights", "Low cost"],
        "alternatives": ["deepseek-chat", "qwen3.5-122b", "gpt-oss-120b"],
        "pricing": "≈ $0.55 / $2.19 per 1M tokens",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "qwen3.5-122b",
        "name": "Qwen3.5 122B-A10B",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "122B MoE (10B active)",
        "provider": "openrouter",
        "model_id": "qwen/qwen3.5-122b-a10b",
        "ollama_tag": None,
        "size_gb": None,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["script_writing", "image_analysis", "video_analysis", "general"],
        "best_for": "Hosted open-weight multimodal model close to flagship writing and vision.",
        "strengths": ["Multimodal", "256K context", "No vendor lock-in"],
        "alternatives": ["deepseek-chat", "qwen3-vl-235b", "gemma4-26b"],
        "pricing": "Pay per token via OpenRouter / Together",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "gpt-oss-120b",
        "name": "gpt-oss 120B",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "117B MoE (5.1B active)",
        "provider": "groq",
        "model_id": "openai/gpt-oss-120b",
        "ollama_tag": None,
        "size_gb": None,
        "context": "128K",
        "license": "Apache-2.0",
        "tasks": ["general", "small_tasks", "script_writing"],
        "best_for": "Very fast hosted open-weight model for small tasks and agents.",
        "strengths": ["Very high speed", "Low cost", "Apache-2.0"],
        "alternatives": ["deepseek-chat", "qwen3.5-122b", "qwen3-235b"],
        "pricing": "≈ $0.04 / $0.17 per 1M tokens (OpenRouter) · Groq fast tier",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "llama-3.3-70b",
        "name": "Llama 3.3 70B Instruct",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "70B",
        "provider": "openrouter",
        "model_id": "meta-llama/llama-3.3-70b-instruct",
        "ollama_tag": None,
        "size_gb": None,
        "context": "128K",
        "license": "Llama Community License",
        "tasks": ["script_writing", "general"],
        "best_for": "Stable hosted open-weight model widely available across providers.",
        "strengths": ["Broad availability", "Good writing", "Low cost"],
        "alternatives": ["qwen3.5-122b", "deepseek-chat", "gpt-oss-120b"],
        "pricing": "≈ $0.10 / $0.32 per 1M tokens",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "qwen3-vl-235b",
        "name": "Qwen3-VL 235B-A22B",
        "category": "paid",
        "open_weights": True,
        "tier": "large",
        "params": "235B MoE (22B active)",
        "provider": "openrouter",
        "model_id": "qwen/qwen3-vl-235b-a22b-instruct",
        "ollama_tag": None,
        "size_gb": None,
        "context": "256K",
        "license": "Apache-2.0",
        "tasks": ["video_analysis", "image_analysis"],
        "best_for": "Best paid open-weight vision model for video and image analysis.",
        "strengths": ["Long video understanding", "256K context", "Open weights"],
        "alternatives": ["qwen3.5-122b", "gemini-3.8-flash", "qwen3-vl-8b"],
        "pricing": "≈ $0.20 / $0.80 per 1M tokens",
        "source": MODELS_DEV_SOURCE,
    },
    {
        "id": "openrouter-free",
        "name": "OpenRouter free router",
        "category": "open_source_free",
        "open_weights": True,
        "tier": "small",
        "params": "varies",
        "provider": "openrouter",
        "model_id": "openrouter/free",
        "ollama_tag": None,
        "size_gb": None,
        "context": "varies",
        "license": "varies by model",
        "tasks": ["general", "small_tasks"],
        "best_for": "Free hosted open-model fallback when no local model is installed.",
        "strengths": ["No cost", "Free OpenRouter key only", "Auto-picks a free model"],
        "alternatives": ["qwen3.5-4b", "gpt-oss-120b", "deepseek-chat"],
        "pricing": "Free (rate limited)",
        "source": "https://openrouter.ai/models?max_price=0",
    },
    # ── Paid: closed flagship models ──────────────────────────────────────
    {
        "id": "claude-opus-5-6",
        "name": "Claude Opus 5.6",
        "category": "paid",
        "open_weights": False,
        "tier": "flagship",
        "params": "proprietary",
        "provider": "anthropic",
        "model_id": "claude-opus-5-6",
        "ollama_tag": None,
        "size_gb": None,
        "context": "1M",
        "license": "Proprietary",
        "tasks": ["script_writing", "general", "video_analysis", "image_analysis", "small_tasks"],
        "best_for": "Best overall for long scripts, careful planning and review.",
        "strengths": ["Top writing and reasoning", "1M context", "Strong vision"],
        "alternatives": ["gpt-5.2", "gemini-3.1-pro", "claude-sonnet-5-5"],
        "pricing": "≈ $5 / $25 per 1M tokens",
        "source": "https://www.anthropic.com/pricing",
    },
    {
        "id": "claude-sonnet-5-5",
        "name": "Claude Sonnet 5.5",
        "category": "paid",
        "open_weights": False,
        "tier": "flagship",
        "params": "proprietary",
        "provider": "anthropic",
        "model_id": "claude-sonnet-5-5",
        "ollama_tag": None,
        "size_gb": None,
        "context": "1M",
        "license": "Proprietary",
        "tasks": ["script_writing", "general", "small_tasks"],
        "best_for": "Balanced paid model: near-Opus writing at a lower price.",
        "strengths": ["1M context", "Fast", "Strong writing"],
        "alternatives": ["claude-opus-5-6", "gpt-5.2", "gemini-3.8-flash"],
        "pricing": "≈ $3 / $15 per 1M tokens",
        "source": "https://www.anthropic.com/pricing",
    },
    {
        "id": "claude-haiku-4-5",
        "name": "Claude Haiku 4.5",
        "category": "paid",
        "open_weights": False,
        "tier": "large",
        "params": "proprietary",
        "provider": "anthropic",
        "model_id": "claude-haiku-4-5",
        "ollama_tag": None,
        "size_gb": None,
        "context": "200K",
        "license": "Proprietary",
        "tasks": ["small_tasks", "image_analysis"],
        "best_for": "Fast paid model for small tasks and image checks.",
        "strengths": ["Fast", "Cheap for a Claude model", "Good vision"],
        "alternatives": ["gemini-3.8-flash", "phi4-mini", "gpt-5.2"],
        "pricing": "≈ $1 / $5 per 1M tokens",
        "source": "https://www.anthropic.com/pricing",
    },
    {
        "id": "gpt-5.2",
        "name": "GPT-5.2",
        "category": "paid",
        "open_weights": False,
        "tier": "flagship",
        "params": "proprietary",
        "provider": "openai",
        "model_id": "gpt-5.2",
        "ollama_tag": None,
        "size_gb": None,
        "context": "400K",
        "license": "Proprietary",
        "tasks": ["script_writing", "general", "image_analysis", "video_analysis", "small_tasks"],
        "best_for": "Flagship all-rounder for scripts, planning and structured JSON.",
        "strengths": ["Strong reasoning", "Reliable JSON", "Good cost per quality"],
        "alternatives": ["claude-opus-5-6", "gemini-3.1-pro", "gemini-3.8-flash"],
        "pricing": "≈ $1.75 / $14 per 1M tokens",
        "source": "https://platform.openai.com/docs/pricing",
    },
    {
        "id": "gemini-3.1-pro",
        "name": "Gemini 3.1 Pro",
        "category": "paid",
        "open_weights": False,
        "tier": "flagship",
        "params": "proprietary",
        "provider": "gemini",
        "model_id": "gemini-3.1-pro-preview",
        "ollama_tag": None,
        "size_gb": None,
        "context": "1M",
        "license": "Proprietary",
        "tasks": ["video_analysis", "image_analysis", "general", "script_writing"],
        "best_for": "Best paid model for native video and image analysis.",
        "strengths": ["Native video + audio understanding", "1M context", "Strong reasoning"],
        "alternatives": ["gemini-3.8-flash", "claude-opus-5-6", "gpt-5.2"],
        "pricing": "≈ $2 / $12 per 1M tokens",
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
    },
    {
        "id": "gemini-3.8-flash",
        "name": "Gemini 3.8 Flash",
        "category": "paid",
        "open_weights": False,
        "tier": "large",
        "params": "proprietary",
        "provider": "gemini",
        "model_id": "gemini-3.8-flash",
        "ollama_tag": None,
        "size_gb": None,
        "context": "1M",
        "license": "Proprietary",
        "tasks": ["small_tasks", "video_analysis", "image_analysis", "script_writing"],
        "best_for": "Best value paid pick: fast multimodal model with a free tier.",
        "strengths": ["Free API tier", "Native video + image", "1M context", "Low price"],
        "alternatives": ["gemini-3.1-pro", "claude-haiku-4-5", "qwen3-vl-235b"],
        "pricing": "≈ $0.75 / $3.75 per 1M tokens (promo to 2026-12-31) · free tier",
        "source": "https://ai.google.dev/gemini-api/docs/pricing",
    },
]

MODEL_BY_ID: dict[str, dict[str, Any]] = {model["id"]: model for model in MODELS}

# Per task: the primary free local pick, a paid open-weight pick and a paid
# flagship pick. Alternatives come from each model's `alternatives` list.
RECOMMENDATIONS: dict[str, dict[str, str]] = {
    "script_writing": {
        "free": "qwen3.5-9b",
        "paid_open_source": "qwen3.5-122b",
        "paid_flagship": "claude-opus-5-6",
    },
    "video_analysis": {
        "free": "qwen3-vl-8b",
        "paid_open_source": "qwen3-vl-235b",
        "paid_flagship": "gemini-3.1-pro",
    },
    "image_analysis": {
        "free": "gemma4-12b",
        "paid_open_source": "qwen3.5-122b",
        "paid_flagship": "gemini-3.1-pro",
    },
    "small_tasks": {
        "free": "phi4-mini",
        "paid_open_source": "gpt-oss-120b",
        "paid_flagship": "gemini-3.8-flash",
    },
    "general": {
        "free": "qwen3.5-9b",
        "paid_open_source": "deepseek-chat",
        "paid_flagship": "gpt-5.2",
    },
}

# Recommended local models offered for one-tap Ollama install during onboarding.
INSTALL_PICKS = ["qwen3.5-4b", "qwen3.5-9b", "qwen3-vl-8b", "gemma4-12b", "phi4-mini", "gpt-oss-20b"]


def _model_keys(value: str) -> list[str]:
    text = str(value or "").strip().lower()
    if not text:
        return []
    keys = [text.removesuffix(":latest")]
    if "/" in keys[0]:
        keys.append(keys[0].rsplit("/", 1)[-1])
    for key in list(keys):
        if key.endswith(":free"):
            keys.append(key[: -len(":free")])
    for key in list(keys):
        if ":" in key:
            name, tag = key.split(":", 1)
            base_tag = tag.split("-", 1)[0]
            if name and base_tag:
                keys.append(f"{name}-{base_tag}")
    return keys


_MODEL_INDEX: dict[str, dict[str, Any]] = {}
for _model in MODELS:
    for _raw in (_model["id"], _model["model_id"], _model.get("ollama_tag")):
        for _key in _model_keys(_raw or ""):
            _MODEL_INDEX.setdefault(_key, _model)


def match_model(model_id: str) -> dict[str, Any] | None:
    """Catalogue entry for a runtime model id (provider prefix, :latest and :free ignored)."""
    for key in _model_keys(model_id):
        entry = _MODEL_INDEX.get(key)
        if entry is not None:
            return entry
    return None


def task_label(task: str) -> str:
    for item in TASKS:
        if item["id"] == task:
            return item["label"]
    return task


def catalog_role(model_id: str, task: str) -> str | None:
    """How a model ranks for a catalogue task: pick, alternative, listed or None."""
    entry = match_model(model_id)
    if entry is None:
        return None
    picks = RECOMMENDATIONS.get(task) or {}
    if entry["id"] in picks.values():
        return "pick"
    for pick_id in picks.values():
        pick = MODEL_BY_ID.get(pick_id)
        if pick and entry["id"] in (pick.get("alternatives") or []):
            return "alternative"
    if task in (entry.get("tasks") or []):
        return "listed"
    return None


def _tag_installed(tag: str, installed_tags: set[str]) -> bool:
    if not tag:
        return False
    normalized = tag.lower()
    if normalized in installed_tags:
        return True
    base, _, version = normalized.partition(":")
    base = base.removesuffix(":latest")
    if not version or version == "latest":
        return any(item.removesuffix(":latest") == base for item in installed_tags)
    return False


def catalog_payload(
    installed_ollama: list[str] | None = None,
    connected_providers: list[str] | None = None,
) -> dict[str, Any]:
    installed_tags = {name.lower() for name in (installed_ollama or [])}
    connected = {name.lower() for name in (connected_providers or [])}
    models: list[dict[str, Any]] = []
    for model in MODELS:
        entry = dict(model)
        tag = model.get("ollama_tag")
        entry["installed"] = _tag_installed(tag, installed_tags) if tag else False
        provider = model.get("provider")
        entry["provider_connected"] = bool(provider and provider.lower() in connected)
        entry["alternative_names"] = [
            MODEL_BY_ID[alt]["name"] for alt in model.get("alternatives", []) if alt in MODEL_BY_ID
        ]
        models.append(entry)

    recommendations: list[dict[str, Any]] = []
    for task in TASKS:
        picks = RECOMMENDATIONS.get(task["id"], {})
        rows: list[dict[str, Any]] = []
        for role, role_label in (
            ("free", "Free open-source (local)"),
            ("paid_open_source", "Paid · open-weight"),
            ("paid_flagship", "Paid · flagship"),
        ):
            picked_model = MODEL_BY_ID.get(picks.get(role, ""))
            if not picked_model:
                continue
            model = picked_model
            rows.append(
                {
                    "role": role,
                    "role_label": role_label,
                    "model_id": model["id"],
                    "name": model["name"],
                    "best_for": model["best_for"],
                    "pricing": model["pricing"],
                    "alternatives": list(model.get("alternatives", [])),
                    "alternative_names": [
                        MODEL_BY_ID[alt]["name"] for alt in model.get("alternatives", []) if alt in MODEL_BY_ID
                    ],
                }
            )
        recommendations.append({**task, "picks": rows})

    return {
        "tasks": TASKS,
        "models": models,
        "recommendations": recommendations,
        "install_picks": [MODEL_BY_ID[item] for item in INSTALL_PICKS if item in MODEL_BY_ID],
    }


def install_questions(
    installed_ollama: list[str],
    ollama_ready: bool,
    hosts_vision_video: bool = False,
) -> list[dict[str, Any]]:
    """Onboarding questions offering to install recommended free models.

    Each task's free pick is offered unless already installed. Hosted keys do
    not remove the offer: a local model keeps scripts running offline.
    """
    if not ollama_ready:
        return []
    installed_tags = {name.lower() for name in installed_ollama}
    by_model: dict[str, list[str]] = {}
    for task in TASKS:
        picks = RECOMMENDATIONS.get(task["id"], {})
        model = MODEL_BY_ID.get(picks.get("free", ""))
        if not model or not model.get("ollama_tag"):
            continue
        if _tag_installed(model["ollama_tag"], installed_tags):
            continue
        by_model.setdefault(model["id"], []).append(task["label"].lower())
    questions: list[dict[str, Any]] = []
    for model_id, task_labels in by_model.items():
        model = MODEL_BY_ID[model_id]
        alternatives = ", ".join(
            MODEL_BY_ID[alt]["name"] for alt in model.get("alternatives", []) if alt in MODEL_BY_ID
        )
        questions.append(
            {
                "id": f"install_recommended:{model_id}",
                "kind": "install_model",
                "title": f"Install {model['name']} for {' & '.join(task_labels)}?",
                "detail": (
                    f"Best free open-source pick: {model['best_for']} "
                    f"~{model['size_gb']} GB, no API key. Alternatives: {alternatives}."
                ),
                "runtime": "ollama",
                "model": model["ollama_tag"],
                "provider": None,
                "env_var": None,
                "options": [
                    {
                        "id": MODEL_BY_ID[alt_id]["ollama_tag"],
                        "label": MODEL_BY_ID[alt_id]["name"],
                        "size_gb": MODEL_BY_ID[alt_id]["size_gb"],
                        "note": MODEL_BY_ID[alt_id]["best_for"],
                    }
                    for alt_id in [model["id"], *model.get("alternatives", [])]
                    if alt_id in MODEL_BY_ID and MODEL_BY_ID[alt_id].get("ollama_tag")
                ],
            }
        )
    return questions
