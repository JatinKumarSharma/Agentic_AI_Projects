"""Model, computer-spec and Kaggle setup guide data.

Single source for the guide shown in Settings (Models & API keys / GPU & offload)
and the static page shipped with the app as ``pvse-studio/public/setup-guide.html``.
"""

from __future__ import annotations

from typing import Any, Final

GUIDE_PAGE: Final = "/setup-guide.html"
KAGGLE_API_URL: Final = "https://www.kaggle.com/settings/api"
KAGGLE_WEEKLY_GPU_HOURS: Final = 30

API_MINIMUM: Final[dict[str, Any]] = {
    "ram_gb": 4,
    "disk_gb": 1,
    "gpu_required": False,
    "internet_required": True,
    "os": "Windows 10/11, macOS 12+ or a modern Linux desktop (64-bit)",
    "note": (
        "Any modern 64-bit computer with internet works with a cloud API key; "
        "no GPU is needed. Rendering uses the CPU or a free Kaggle GPU."
    ),
    "free_providers": [
        "OmniRouter",
        "OpenRouter (free models)",
        "Groq",
        "SambaNova",
        "Google Gemini",
        "Cerebras",
        "GitHub Models",
        "Hugging Face",
        "NVIDIA NIM",
    ],
    "paid_providers": [
        "OpenAI",
        "Anthropic",
        "DeepSeek",
        "Mistral",
        "Together",
        "Fireworks",
        "xAI",
        "Cohere",
        "Azure OpenAI",
    ],
}

LOCAL_MODEL_SPECS: Final[list[dict[str, Any]]] = [
    {
        "id": "3-4b-dense",
        "label": "3–4 B dense (Q4 GGUF)",
        "kind": "dense",
        "quantization": "Q4",
        "min_ram_gb": 8,
        "recommended_vram_gb": 4,
        "vram_required": False,
        "disk_gb": 2.5,
        "cpu_friendly": True,
        "recommended": False,
        "note": "Runs on most laptops; short simple scripts, slow on CPU.",
    },
    {
        "id": "7-8b-dense",
        "label": "7–8 B dense (Q4 GGUF)",
        "kind": "dense",
        "quantization": "Q4",
        "min_ram_gb": 16,
        "recommended_vram_gb": 8,
        "vram_required": True,
        "disk_gb": 5.0,
        "cpu_friendly": False,
        "recommended": True,
        "note": "Recommended minimum for good scripts on this computer.",
    },
    {
        "id": "14b-dense",
        "label": "14 B dense (Q4 GGUF)",
        "kind": "dense",
        "quantization": "Q4",
        "min_ram_gb": 32,
        "recommended_vram_gb": 16,
        "vram_required": True,
        "disk_gb": 9.0,
        "cpu_friendly": False,
        "recommended": False,
        "note": "Better writing and reasoning; needs a capable GPU.",
    },
    {
        "id": "30-32b-moe",
        "label": "30–32 B sparse / MoE (Q4 GGUF)",
        "kind": "sparse",
        "quantization": "Q4",
        "min_ram_gb": 32,
        "recommended_vram_gb": 16,
        "vram_required": False,
        "disk_gb": 18.0,
        "cpu_friendly": True,
        "recommended": False,
        "note": "Only a few experts run per token — fast for its size on CPU.",
    },
    {
        "id": "70b-dense",
        "label": "70 B dense (Q4 GGUF)",
        "kind": "dense",
        "quantization": "Q4",
        "min_ram_gb": 64,
        "recommended_vram_gb": 48,
        "vram_required": True,
        "disk_gb": 40.0,
        "cpu_friendly": False,
        "recommended": False,
        "note": "Highest local quality, workstation class.",
    },
]

DENSE_VS_SPARSE: Final[dict[str, Any]] = {
    "dense": (
        "Dense: every parameter is used for every token. Simple and predictable, but needs more "
        "compute and VRAM for the same size (Llama 3.1 8 B, Qwen2.5 7 B, Gemma 3 4 B / 12 B, "
        "Mistral 7 B, Phi-4 14 B)."
    ),
    "sparse": (
        "Sparse / MoE: many parameters in total, only a few experts active per token "
        "(Qwen3-30B-A3B, Granite 4, Mixtral, DeepSeek-MoE). Much faster than its size suggests on "
        "CPU or small VRAM, but needs more RAM and disk."
    ),
    "rule_of_thumb": (
        "8–16 GB machine → 7–8 B dense Q4; 32 GB RAM on CPU → 30 B sparse/MoE Q4; "
        "12+ GB VRAM → 8–14 B dense Q4; 64 GB RAM → 70 B dense Q4."
    ),
}

ONE_OR_TWO_MODELS: Final[dict[str, Any]] = {
    "one_is_enough": True,
    "summary": (
        "One model (API or local) runs every station: plan, script, storyboard and review. "
        "A second model is optional — connect two and assign a fast one to planning and a "
        "stronger one to scripts in Settings → Routing."
    ),
    "can_mix": (
        "You can also mix: a cloud API model for text with no local model, or a local model only "
        "for fully offline work."
    ),
}

KAGGLE: Final[dict[str, Any]] = {
    "settings_url": KAGGLE_API_URL,
    "weekly_gpu_hours": KAGGLE_WEEKLY_GPU_HOURS,
    "gpu": "T4 or P100, 16 GB VRAM",
    "file": "kaggle.json",
    "credential_types": ["Legacy API key", "API token"],
    "steps": [
        "Create a free account at kaggle.com and verify your phone number.",
        "Open kaggle.com/settings/api (profile menu → Settings → API).",
        "Press Create New Token — this downloads kaggle.json with your username and key.",
        "Paste the username and key in Settings → GPU & offload, press Add Kaggle account, then Check connection.",
        "Alternatively save the file as ~/.kaggle/kaggle.json or set KAGGLE_USERNAME and KAGGLE_KEY before starting PVSE.",
        "Each account gives about 30 GPU hours per week; add more accounts for more hours.",
    ],
    "note": (
        "Keys are stored only on this computer. Render mode Auto uses Kaggle and falls back to "
        "this computer; without a Kaggle account videos still render on the CPU."
    ),
}


def model_guide() -> dict[str, Any]:
    """Return the full model, hardware and Kaggle guide payload."""
    return {
        "version": 1,
        "one_model_enough": ONE_OR_TWO_MODELS["one_is_enough"],
        "api_minimum": dict(API_MINIMUM),
        "local_models": [dict(spec) for spec in LOCAL_MODEL_SPECS],
        "dense_vs_sparse": dict(DENSE_VS_SPARSE),
        "two_models": dict(ONE_OR_TWO_MODELS),
        "kaggle": {**KAGGLE, "steps": list(KAGGLE["steps"])},
        "guide_page": GUIDE_PAGE,
    }
