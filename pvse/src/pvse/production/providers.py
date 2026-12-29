"""Detects locally available text model providers.

Local providers (ollama, LM Studio, llama.cpp, Jan and other loopback
OpenAI-compatible runtimes) are detected automatically. Cloud providers — from
environment keys or a connection saved through an authenticated connect
endpoint or the local setup flow — need the caller to be authenticated, unless
the connection was saved by the local owner with explicit consent
(``local_consent``). Nothing here ever returns or logs a key value.
"""

from __future__ import annotations

import concurrent.futures
import json
import os
import re
import shutil
import time
from dataclasses import dataclass, replace
from pathlib import Path
from urllib.parse import urlparse

import httpx

from typing import Any

from pvse import paths

PROVIDER_PRESETS: dict[str, dict[str, Any]] = {
    "openai": {
        "label": "OpenAI",
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o-mini",
        "model_env": "PVSE_OPENAI_MODEL",
        "base_env": "OPENAI_BASE_URL",
        "env_vars": ["OPENAI_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://platform.openai.com/api-keys",
        "note": "Paid API key.",
    },
    "groq": {
        "label": "Groq",
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
        "model_env": "PVSE_GROQ_MODEL",
        "env_vars": ["GROQ_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://console.groq.com/keys",
        "note": "Free tier with fast open models.",
    },
    "openrouter": {
        "label": "OpenRouter",
        "base_url": "https://openrouter.ai/api/v1",
        "model": "openrouter/free",
        "model_env": "PVSE_OPENROUTER_MODEL",
        "env_vars": ["OPENROUTER_API_KEY"],
        "kind": "router",
        "free": True,
        "signup_url": "https://openrouter.ai/keys",
        "note": "One key for many models; models tagged :free cost nothing (rate-limited).",
    },
    "omnirouter": {
        "label": "OmniRouter",
        "base_url": "https://omnirouter.app/api/v1",
        "model": "openai/gpt-6-luna",
        "model_env": "PVSE_OMNIROUTER_MODEL",
        "env_vars": ["OMNIROUTER_API_KEY", "OMNI_API_KEY", "OMNIROUTER_KEY"],
        "kind": "router",
        "free": False,
        "public_models": True,
        "signup_url": "https://omnirouter.app",
        "note": "Pay per token (from $0.05 per 1M input tokens); model ids look like provider/model, keys start with sk-omni-.",
    },
    "unorouter": {
        "label": "UnoRouter",
        "base_url": "https://api.unorouter.com/v1",
        "model": "gpt-oss-120b:free",
        "model_env": "PVSE_UNOROUTER_MODEL",
        "env_vars": ["UNOROUTER_API_KEY", "UNO_API_KEY", "UNOROUTER_KEY"],
        "kind": "router",
        "free": True,
        "signup_url": "https://unorouter.com",
        "note": "OpenAI-compatible router; :free models need no payment.",
    },
    "gemini": {
        "label": "Google Gemini",
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-2.5-flash",
        "model_env": "PVSE_GEMINI_MODEL",
        "env_vars": ["GEMINI_API_KEY", "GOOGLE_API_KEY", "GOOGLE_GENAI_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://aistudio.google.com/apikey",
        "note": "Free API key from Google AI Studio.",
    },
    "cerebras": {
        "label": "Cerebras",
        "base_url": "https://api.cerebras.ai/v1",
        "model": "llama-3.3-70b",
        "model_env": "PVSE_CEREBRAS_MODEL",
        "env_vars": ["CEREBRAS_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://cloud.cerebras.ai",
        "note": "Free tier for open models.",
    },
    "mistral": {
        "label": "Mistral",
        "base_url": "https://api.mistral.ai/v1",
        "model": "mistral-small-latest",
        "model_env": "PVSE_MISTRAL_MODEL",
        "env_vars": ["MISTRAL_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://console.mistral.ai/api-keys",
        "note": "Free experiment tier.",
    },
    "deepseek": {
        "label": "DeepSeek",
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
        "model_env": "PVSE_DEEPSEEK_MODEL",
        "env_vars": ["DEEPSEEK_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://platform.deepseek.com/api_keys",
        "note": "Low-cost paid API.",
    },
    "anthropic": {
        "label": "Anthropic Claude",
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-haiku-4-5",
        "model_env": "PVSE_ANTHROPIC_MODEL",
        "env_vars": ["ANTHROPIC_API_KEY"],
        "kind": "provider",
        "free": False,
        "auth": "anthropic",
        "signup_url": "https://console.anthropic.com/settings/keys",
        "note": "Paid API key.",
    },
    "together": {
        "label": "Together AI",
        "base_url": "https://api.together.xyz/v1",
        "model": "meta-llama/Llama-3.3-70B-Instruct-Turbo",
        "model_env": "PVSE_TOGETHER_MODEL",
        "env_vars": ["TOGETHER_API_KEY", "TOGETHERAI_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://api.together.ai/settings/api-keys",
        "note": "Free starter credit; some models are free.",
    },
    "fireworks": {
        "label": "Fireworks AI",
        "base_url": "https://api.fireworks.ai/inference/v1",
        "model": "accounts/fireworks/models/llama-v3p3-70b-instruct",
        "model_env": "PVSE_FIREWORKS_MODEL",
        "env_vars": ["FIREWORKS_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://fireworks.ai/account/api-keys",
        "note": "Paid API key.",
    },
    "xai": {
        "label": "xAI Grok",
        "base_url": "https://api.x.ai/v1",
        "model": "grok-3-mini",
        "model_env": "PVSE_XAI_MODEL",
        "env_vars": ["XAI_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://console.x.ai",
        "note": "Paid API key.",
    },
    "github": {
        "label": "GitHub Models",
        "base_url": "https://models.github.ai/inference",
        "model": "openai/gpt-4o-mini",
        "model_env": "PVSE_GITHUB_MODEL",
        "env_vars": ["GITHUB_MODELS_TOKEN", "GITHUB_TOKEN"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://github.com/settings/tokens",
        "note": "Free with a GitHub personal access token (models scope).",
    },
    "huggingface": {
        "label": "Hugging Face Router",
        "base_url": "https://router.huggingface.co/v1",
        "model": "meta-llama/Llama-3.1-8B-Instruct",
        "model_env": "PVSE_HUGGINGFACE_MODEL",
        "env_vars": ["HF_TOKEN", "HUGGINGFACE_HUB_TOKEN", "HUGGINGFACE_API_KEY", "HF_API_KEY"],
        "kind": "router",
        "free": True,
        "signup_url": "https://huggingface.co/settings/tokens",
        "note": "Free monthly credit across many hosted models.",
    },
    "nvidia": {
        "label": "NVIDIA NIM",
        "base_url": "https://integrate.api.nvidia.com/v1",
        "model": "meta/llama-3.3-70b-instruct",
        "model_env": "PVSE_NVIDIA_MODEL",
        "env_vars": ["NVIDIA_API_KEY", "NVIDIA_NIM_API_KEY", "NGC_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://build.nvidia.com",
        "note": "Free developer credits.",
    },
    "sambanova": {
        "label": "SambaNova",
        "base_url": "https://api.sambanova.ai/v1",
        "model": "Meta-Llama-3.3-70B-Instruct",
        "model_env": "PVSE_SAMBANOVA_MODEL",
        "env_vars": ["SAMBANOVA_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://cloud.sambanova.ai",
        "note": "Free tier for open models.",
    },
    "cohere": {
        "label": "Cohere",
        "base_url": "https://api.cohere.ai/compatibility/v1",
        "model": "command-r7b-12-2024",
        "model_env": "PVSE_COHERE_MODEL",
        "env_vars": ["COHERE_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://dashboard.cohere.com/api-keys",
        "note": "Free trial keys.",
    },
    "zai": {
        "label": "Z.AI (GLM)",
        "base_url": "https://api.z.ai/api/paas/v4",
        "model": "glm-4.5-flash",
        "model_env": "PVSE_ZAI_MODEL",
        "env_vars": ["ZAI_API_KEY", "ZHIPU_API_KEY"],
        "kind": "provider",
        "free": True,
        "signup_url": "https://z.ai/manage-apikey/apikey-list",
        "note": "GLM flash models are free.",
    },
    "hyperbolic": {
        "label": "Hyperbolic",
        "base_url": "https://api.hyperbolic.xyz/v1",
        "model": "meta-llama/Meta-Llama-3.1-8B-Instruct",
        "model_env": "PVSE_HYPERBOLIC_MODEL",
        "env_vars": ["HYPERBOLIC_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://app.hyperbolic.xyz/settings",
        "note": "Low-cost paid API.",
    },
    "dashscope": {
        "label": "Alibaba Qwen (DashScope)",
        "base_url": "https://dashscope-intl.aliyuncs.com/compatible-mode/v1",
        "model": "qwen-plus",
        "model_env": "PVSE_DASHSCOPE_MODEL",
        "base_env": "DASHSCOPE_BASE_URL",
        "env_vars": ["DASHSCOPE_API_KEY", "QWEN_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://bailian.console.alibabacloud.com/?apiKey=1",
        "note": "Paid API with a free trial quota.",
    },
    "moonshot": {
        "label": "Moonshot Kimi",
        "base_url": "https://api.moonshot.ai/v1",
        "model": "moonshot-v1-8k",
        "model_env": "PVSE_MOONSHOT_MODEL",
        "env_vars": ["MOONSHOT_API_KEY", "KIMI_API_KEY"],
        "kind": "provider",
        "free": False,
        "signup_url": "https://platform.moonshot.ai/console/api-keys",
        "note": "Paid API key.",
    },
}

LOCAL_RUNTIMES: list[dict[str, Any]] = [
    {
        "id": "ollama",
        "label": "Ollama",
        "protocol": "ollama",
        "base_url": "http://127.0.0.1:11434",
        "env": "PVSE_OLLAMA_URL",
        "binary": "ollama",
        "install_url": "https://ollama.com/download",
    },
    {
        "id": "lmstudio",
        "label": "LM Studio",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:1234/v1",
        "env": "PVSE_LMSTUDIO_URL",
        "binary": "lms",
        "install_url": "https://lmstudio.ai/download",
    },
    {
        "id": "llamacpp",
        "label": "llama.cpp server",
        "protocol": "openai",
        "bases": [
            "http://127.0.0.1:8080/v1",
            "http://127.0.0.1:8081/v1",
            "http://127.0.0.1:8089/v1",
        ],
        "env": "PVSE_LLAMACPP_URL",
        "binary": "llama-server",
        "install_url": "https://github.com/ggml-org/llama.cpp/blob/master/docs/install.md",
    },
    {
        "id": "jan",
        "label": "Jan",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:1337/v1",
        "binary": "jan",
        "install_url": "https://jan.ai/download",
    },
    {
        "id": "textgen",
        "label": "text-generation-webui",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:5000/v1",
        "install_url": "https://github.com/oobabooga/text-generation-webui",
    },
    {
        "id": "koboldcpp",
        "label": "KoboldCpp",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:5001/v1",
        "binary": "koboldcpp",
        "install_url": "https://github.com/LostRuins/koboldcpp",
    },
    {
        "id": "gpt4all",
        "label": "GPT4All",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:4891/v1",
        "install_url": "https://www.nomic.ai/gpt4all",
    },
    {
        "id": "localrouter",
        "label": "Local LLM router",
        "protocol": "openai",
        "base_url": "http://127.0.0.1:20128/v1",
        "env": "PVSE_LOCAL_ROUTER_URL",
        "install_url": "https://omniroute.online",
    },
]

_MODEL_FILE_CACHE: dict[str, tuple[float, list[dict[str, Any]]]] = {}
_MODEL_FILE_TTL = 15.0


@dataclass(frozen=True)
class TextProvider:
    id: str
    label: str
    kind: str
    base_url: str
    model: str
    api_key: str | None = None

    def public(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "label": self.label,
            "kind": self.kind,
            "model": self.model,
            "available": True,
        }


def _is_local(url: str) -> bool:
    host = (urlparse(url).hostname or "").lower()
    return host in {"127.0.0.1", "localhost", "::1", "0.0.0.0"}


def http_get(
    url: str, *, headers: dict[str, Any] | None = None, timeout: float = 10.0
) -> httpx.Response:
    """httpx GET that still works when proxy env vars are malformed."""
    kwargs: dict[str, Any] = {"timeout": timeout}
    if headers is not None:
        kwargs["headers"] = headers
    try:
        return httpx.get(url, **kwargs)
    except (httpx.InvalidURL, ValueError):
        return httpx.get(url, trust_env=False, **kwargs)


def _http_client(timeout: float) -> httpx.Client:
    try:
        return httpx.Client(timeout=timeout)
    except (httpx.InvalidURL, ValueError):
        return httpx.Client(timeout=timeout, trust_env=False)


def ollama_base() -> str:
    """Base URL of the local Ollama service, honouring PVSE_OLLAMA_URL and OLLAMA_HOST."""
    raw = (
        os.environ.get("PVSE_OLLAMA_URL")
        or os.environ.get("OLLAMA_HOST")
        or "http://127.0.0.1:11434"
    ).strip()
    if "://" not in raw:
        raw = f"http://{raw}"
    parsed = urlparse(raw)
    host = parsed.hostname or "127.0.0.1"
    if host in {"0.0.0.0", "::", "[::]"}:
        host = "127.0.0.1"
    if ":" in host and not host.startswith("["):
        host = f"[{host}]"
    port = parsed.port or 11434
    prefix = parsed.path.rstrip("/")
    return f"{parsed.scheme or 'http'}://{host}:{port}{prefix}"


def ollama_models_dir() -> Path:
    configured = os.environ.get("OLLAMA_MODELS")
    if configured:
        return Path(configured).expanduser()
    return Path.home() / ".ollama" / "models"


def installed_ollama_models() -> list[dict[str, Any]]:
    """Models present in Ollama's manifests folder, even when its service is stopped."""
    manifests = ollama_models_dir() / "manifests"
    if not manifests.is_dir():
        return []
    rows: list[dict[str, Any]] = []
    try:
        for manifest in sorted(manifests.rglob("*")):
            if not manifest.is_file():
                continue
            parts = manifest.relative_to(manifests).parts
            if len(parts) < 2:
                continue
            name = parts[-2]
            tag = parts[-1]
            if parts[:2] == ("registry.ollama.ai", "library"):
                display = f"{name}:{tag}"
            else:
                display = f"{'/'.join(parts[:-1])}:{tag}"
            lowered = display.lower()
            if "embed" in lowered or "ocr" in lowered:
                usable = False
            else:
                usable = True
            size = 0
            try:
                data = json.loads(manifest.read_text(encoding="utf-8"))
                layers = data.get("layers") if isinstance(data, dict) else None
                if isinstance(layers, list):
                    size = sum(int(layer.get("size") or 0) for layer in layers if isinstance(layer, dict))
            except (OSError, ValueError):
                pass
            rows.append({"name": display, "size_bytes": size, "usable": usable, "details": {"installed": True}})
            if len(rows) >= 300:
                break
    except OSError:
        return rows
    return rows


def _eligible_ollama_model(entry: dict[str, Any]) -> bool:
    if not entry.get("name") or entry.get("remote_host"):
        return False
    capabilities = entry.get("capabilities") or []
    if capabilities and "completion" not in capabilities:
        return False
    lowered = entry["name"].lower()
    if "embed" in lowered or "ocr" in lowered:
        return False
    return True


def _ollama_models(base: str) -> list[dict[str, Any]] | None:
    """All Ollama models on the machine, or None when the daemon is unreachable."""
    try:
        response = http_get(f"{base}/api/tags", timeout=0.5)
        response.raise_for_status()
        models = response.json().get("models", [])
    except Exception:
        return None
    rows = []
    for entry in models if isinstance(models, list) else []:
        name = entry.get("name")
        if not name:
            continue
        rows.append(
            {
                "name": name,
                "size_bytes": int(entry.get("size") or 0),
                "usable": _eligible_ollama_model(entry),
                "details": entry.get("details") or {},
            }
        )
    return rows


def _ollama_provider() -> TextProvider | None:
    base = ollama_base()
    models = _ollama_models(base)
    if models is None:
        return None

    local_models: list[tuple[int, str]] = []
    for entry in models:
        if not entry["usable"]:
            continue
        local_models.append((entry["size_bytes"], entry["name"]))
    local_models.sort()

    configured = os.environ.get("PVSE_OLLAMA_MODEL")
    if configured:
        model = configured
    elif local_models:
        model = local_models[0][1]
    else:
        return None

    return TextProvider(
        id="ollama",
        label="Ollama (local)",
        kind="local",
        base_url=f"{base}/v1",
        model=model,
        api_key="ollama",
    )


def preset_api_key(preset: dict[str, Any]) -> tuple[str | None, str | None]:
    for name in preset.get("env_vars", []):
        value = os.environ.get(name)
        if value:
            return value, name
    return None, None


def public_presets() -> list[dict[str, Any]]:
    """Preset metadata for the setup UI with env/key presence; never key values."""
    connected_providers = {str(item.get("provider")) for item in load_pool()}
    rows = []
    for provider_id, preset in PROVIDER_PRESETS.items():
        key, env_name = preset_api_key(preset)
        rows.append(
            {
                "id": provider_id,
                "label": preset["label"],
                "kind": preset["kind"],
                "free": bool(preset.get("free")),
                "base_url": preset["base_url"],
                "default_model": preset["model"],
                "signup_url": preset.get("signup_url"),
                "env_vars": list(preset.get("env_vars", [])),
                "env_present": bool(key),
                "env_name": env_name,
                "note": preset.get("note"),
                "connected": provider_id in connected_providers,
            }
        )
    return rows


def connection_path() -> Path:
    configured = os.environ.get("PVSE_PROVIDER_CONNECTION")
    if configured:
        return Path(configured).expanduser()
    return paths.data_root() / "provider_connection.json"


def pool_path() -> Path:
    """Saved connections besides the primary one; keeps several keys at once."""
    configured = os.environ.get("PVSE_PROVIDER_POOL")
    if configured:
        return Path(configured).expanduser()
    return connection_path().with_name("provider_pool.json")


def _valid_connection(data: object) -> dict[str, Any] | None:
    if not isinstance(data, dict):
        return None
    if not (data.get("provider") and data.get("base_url") and data.get("model") and data.get("api_key")):
        return None
    return data


def load_connection() -> dict[str, Any] | None:
    """Read the primary user-connected provider, if one was saved. Never logged."""
    try:
        data = json.loads(connection_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return _valid_connection(data)


def _read_pool_raw() -> list[dict[str, Any]]:
    try:
        data = json.loads(pool_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    if not isinstance(data, list):
        return []
    return [item for item in (_valid_connection(entry) for entry in data) if item is not None]


def _write_pool_raw(connections: list[dict[str, Any]]) -> None:
    path = pool_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(connections), encoding="utf-8")
    _restrict(tmp)
    os.replace(tmp, path)
    _restrict(path)


def load_pool() -> list[dict[str, Any]]:
    """Every saved connection: the primary first, then the rest of the pool."""
    rows: list[dict[str, Any]] = []
    seen: set[str] = set()
    for connection in [load_connection(), *_read_pool_raw()]:
        if connection is None:
            continue
        provider_id = str(connection.get("provider"))
        if provider_id in seen:
            continue
        seen.add(provider_id)
        rows.append(connection)
    return rows


def _restrict(path: Path) -> None:
    try:
        os.chmod(path, 0o600)
    except OSError:
        pass


def save_connection(connection: dict[str, Any]) -> None:
    path = connection_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(connection), encoding="utf-8")
    _restrict(tmp)
    os.replace(tmp, path)
    _restrict(path)
    provider_id = str(connection.get("provider"))
    pool = [item for item in _read_pool_raw() if item.get("provider") != provider_id]
    pool.append(connection)
    _write_pool_raw(pool)


def clear_connection(provider: str | None = None) -> bool:
    """Forget every saved connection, or only the one for ``provider``."""
    removed = False
    primary = load_connection()
    if provider is None:
        try:
            connection_path().unlink()
            removed = True
        except FileNotFoundError:
            pass
        try:
            pool_path().unlink()
            removed = True
        except FileNotFoundError:
            pass
        return removed
    pool = _read_pool_raw()
    kept = [item for item in pool if item.get("provider") != provider]
    if len(kept) != len(pool):
        _write_pool_raw(kept)
        removed = True
    if primary is not None and primary.get("provider") == provider:
        try:
            connection_path().unlink()
            removed = True
        except FileNotFoundError:
            pass
    return removed


def connection_pool_summary() -> list[dict[str, Any]]:
    """Public list of saved connections; never includes keys."""
    return [
        {
            "provider": connection.get("provider"),
            "label": connection.get("label") or connection.get("provider"),
            "base_url": connection.get("base_url"),
            "model": connection.get("model"),
            "kind": "local" if _is_local(str(connection.get("base_url") or "")) else "cloud",
        }
        for connection in load_pool()
    ]


def provider_source(provider_id: str, connected_ids: set[str] | None = None) -> str:
    """Where a provider's key came from: local runtime, env var, or saved key."""
    if provider_id == "ollama" or provider_id in {item["id"] for item in LOCAL_RUNTIMES}:
        return "local"
    if provider_id == "custom":
        return "env" if os.environ.get("PVSE_LLM_BASE_URL") else "key"
    ids = connected_ids if connected_ids is not None else {str(item.get("provider")) for item in load_pool()}
    if provider_id in ids:
        return "key"
    preset = PROVIDER_PRESETS.get(provider_id)
    if preset and preset_api_key(preset)[0]:
        return "env"
    return "key"


def update_pool_model(provider_id: str, model: str) -> bool:
    """Change the model stored on a non-primary connection, if one exists."""
    pool = _read_pool_raw()
    changed = False
    for item in pool:
        if item.get("provider") == provider_id and item.get("model") != model:
            item["model"] = model
            changed = True
    if changed:
        _write_pool_raw(pool)
    return changed


_ENV_LLM_KEY_RE = re.compile(r"^[A-Z][A-Z0-9_]*(?:_API_KEY|_API_TOKEN|_LLM_KEY)$")


def unrecognized_env_keys() -> list[str]:
    """Names (never values) of env API-key-looking variables with no preset."""
    known = {"PVSE_API_KEY", "PVSE_LLM_API_KEY"}
    for preset in PROVIDER_PRESETS.values():
        known.update(preset.get("env_vars", []))
    return sorted(
        name for name in os.environ if name not in known and _ENV_LLM_KEY_RE.match(name)
    )


def connection_summary() -> dict[str, Any]:
    """Public view of the saved connection; never includes the key."""
    connection = load_connection()
    if connection is None:
        return {"connected": False}
    return {
        "connected": True,
        "provider": connection.get("provider"),
        "label": connection.get("label"),
        "base_url": connection.get("base_url"),
        "model": connection.get("model"),
    }


def overrides_path() -> Path:
    configured = os.environ.get("PVSE_PROVIDER_MODELS")
    if configured:
        return Path(configured).expanduser()
    return paths.data_root() / "provider_models.json"


_MODEL_ID_RE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:/@+~-]{0,159}")
_NON_CHAT_MODEL_TAGS = ("embed", "whisper", "tts-", "dall-e", "moderation", "rerank", "transcribe")


def _valid_model_id(model: str) -> bool:
    return bool(_MODEL_ID_RE.fullmatch(model)) and model.lower() != "auto"


def load_model_overrides() -> dict[str, str]:
    """Model ids chosen in the Studio for a provider; never holds keys."""
    try:
        data = json.loads(overrides_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    return {
        str(provider_id): str(model)
        for provider_id, model in data.items()
        if isinstance(provider_id, str) and isinstance(model, str) and _valid_model_id(model)
    }


def save_model_override(provider_id: str, model: str | None) -> dict[str, str]:
    """Set (or clear, with None/"") the model the Studio should use for a provider."""
    overrides = load_model_overrides()
    if model is None or not model.strip():
        overrides.pop(provider_id, None)
    else:
        cleaned = model.strip()
        if not _valid_model_id(cleaned):
            raise ValueError("That model id is not valid")
        overrides[provider_id] = cleaned
    path = overrides_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(overrides, indent=2), encoding="utf-8")
    os.replace(tmp, path)
    return overrides


def _provider_access(provider_id: str, authenticated: bool = True) -> tuple[dict[str, Any] | None, dict[str, Any] | None, str, str | None, str, str]:
    """Resolve (preset, saved connection, base url, key, label, current model) for a provider.

    Uses the active provider when one is detected (env key, saved connection,
    generic endpoint or local runtime), else falls back to a known preset.
    """
    preset = PROVIDER_PRESETS.get(provider_id)
    connection = load_connection()
    saved = connection if connection and connection.get("provider") == provider_id else None
    active = next(
        (provider for provider in detect_text_providers(authenticated) if provider.id == provider_id),
        None,
    )
    if active is not None:
        current = load_model_overrides().get(provider_id) or active.model
        return preset, saved, active.base_url.rstrip("/"), active.api_key, active.label, current
    if preset:
        base = os.environ.get(preset.get("base_env", ""), preset["base_url"]) if preset.get("base_env") else preset["base_url"]
        key, _ = preset_api_key(preset)
        if saved:
            base = saved.get("base_url") or base
            key = key or saved.get("api_key")
        current = (
            load_model_overrides().get(provider_id)
            or (os.environ.get(preset["model_env"]) if preset.get("model_env") else None)
            or preset["model"]
        )
        return preset, saved, str(base).rstrip("/"), key, preset["label"], current
    if saved and saved.get("base_url"):
        current = load_model_overrides().get(provider_id) or str(saved.get("model") or "")
        return preset, saved, str(saved["base_url"]).rstrip("/"), saved.get("api_key"), str(saved.get("label") or provider_id), current
    raise ValueError(f"Unknown provider {provider_id!r}")


def list_provider_models(provider_id: str, authenticated: bool = True) -> dict[str, Any]:
    """Fetch the live model ids for a provider with the key already configured for it."""
    preset, saved, base, key, label, current = _provider_access(provider_id, authenticated)
    public = bool(preset and preset.get("public_models"))
    if not key and not public and not _is_local(base):
        raise ValueError(f"Connect a key for {label} first")
    headers = _auth_headers(provider_id, str(key)) if key and str(key) != "ollama" else None
    try:
        response = http_get(f"{base}/models", headers=headers, timeout=15.0)
        response.raise_for_status()
        payload = response.json()
    except Exception as exc:
        raise ValueError(f"Could not list models from {label}") from exc
    ids = _listed_model_ids(payload)
    if not ids and isinstance(payload, dict) and isinstance(payload.get("models"), list):
        ids = [
            value
            for entry in payload["models"]
            if isinstance(entry, dict)
            for value in (entry.get("id") or entry.get("name"),)
            if isinstance(value, str)
        ]
    cleaned = []
    for model_id in ids:
        if not isinstance(model_id, str) or not model_id.strip():
            continue
        name = model_id.strip()
        if name.startswith("models/"):
            name = name[len("models/") :]
        if not _valid_model_id(name):
            continue
        if any(tag in name.lower() for tag in _NON_CHAT_MODEL_TAGS):
            continue
        cleaned.append(name)
    ordered = sorted(dict.fromkeys(cleaned))[:200]
    return {
        "provider": provider_id,
        "label": label,
        "current": current,
        "models": [{"id": model_id, "free": model_id.endswith(":free")} for model_id in ordered],
    }


def _auth_headers(provider_id: str, key: str) -> dict[str, str]:
    preset = PROVIDER_PRESETS.get(provider_id) or {}
    if preset.get("auth") == "anthropic":
        return {
            "Authorization": f"Bearer {key}",
            "x-api-key": key,
            "anthropic-version": "2023-06-01",
        }
    return {"Authorization": f"Bearer {key}"}


def _listed_model_ids(payload: Any) -> list[str]:
    data = payload.get("data") if isinstance(payload, dict) else None
    if not isinstance(data, list):
        return []
    ids = []
    for entry in data:
        model_id = entry.get("id") if isinstance(entry, dict) else None
        if isinstance(model_id, str) and model_id.strip():
            ids.append(model_id.strip())
    return ids


def _verify_public_models_router(
    preset: dict[str, Any], base: str, provider_id: str, key: str, chosen_model: str, label: str
) -> str:
    """Resolve a callable model id and prove the key with one minimal chat call.

    Routers such as OmniRouter serve /models without a key, so a successful
    /models read cannot tell a valid key from an invalid one. A one-token chat
    request against the cheapest default model is the smallest real check.
    """
    listed: list[str] = []
    try:
        listing = http_get(f"{base}/models", timeout=10.0)
        listing.raise_for_status()
        listed = _listed_model_ids(listing.json())
    except Exception:
        listed = []
    if listed:
        if chosen_model not in listed:
            chosen_model = preset["model"] if preset["model"] in listed else listed[0]
    elif not chosen_model or chosen_model == "auto":
        chosen_model = preset["model"]
    headers = {"Content-Type": "application/json"}
    headers.update(_auth_headers(provider_id, key))
    payload = {
        "model": chosen_model,
        "messages": [{"role": "user", "content": "ping"}],
        "max_tokens": 1,
    }
    try:
        with _http_client(15.0) as client:
            response = client.post(f"{base}/chat/completions", headers=headers, json=payload)
    except httpx.HTTPError as exc:
        raise ValueError(f"Could not verify the {label} API key") from exc
    if response.status_code in {401, 403}:
        raise ValueError(f"{label} rejected that API key")
    if response.status_code == 402:
        raise ValueError(f"{label} accepted the key but the account has no credit")
    if response.status_code >= 400:
        raise ValueError(f"Could not verify the {label} API key (HTTP {response.status_code})")
    return chosen_model


def verify_connection(
    provider_id: str, api_key: str, base_url: str | None = None, model: str | None = None
) -> dict[str, Any]:
    """Check the key against the provider's /models endpoint, then return the record to save."""
    preset = PROVIDER_PRESETS.get(provider_id)
    if provider_id == "custom":
        if not base_url or not model:
            raise ValueError("A custom endpoint needs both base_url and model")
        base = base_url.strip().rstrip("/")
        label = "Custom OpenAI-compatible endpoint"
        chosen_model = model.strip()
    elif preset:
        base = (base_url or preset["base_url"]).strip().rstrip("/")
        label = preset["label"]
        chosen_model = (model or "").strip() or os.environ.get(preset["model_env"]) or preset["model"]
    else:
        names = ", ".join(list(PROVIDER_PRESETS) + ["custom"])
        raise ValueError(f"Unknown provider {provider_id!r}; use one of: {names}")

    key = api_key.strip()
    if not key:
        raise ValueError("Missing API key")
    if preset and preset.get("public_models"):
        resolved = _verify_public_models_router(preset, base, provider_id, key, chosen_model, label)
        return {"provider": provider_id, "label": label, "base_url": base, "model": resolved, "api_key": key}
    try:
        response = http_get(f"{base}/models", headers=_auth_headers(provider_id, key), timeout=10.0)
        response.raise_for_status()
    except Exception as exc:
        raise ValueError(f"Could not verify the {label} API key") from exc

    return {"provider": provider_id, "label": label, "base_url": base, "model": chosen_model, "api_key": key}


def _connection_provider(connection: dict[str, Any], overrides: dict[str, str]) -> TextProvider:
    base = str(connection["base_url"]).rstrip("/")
    provider_id = str(connection["provider"])
    preset = PROVIDER_PRESETS.get(provider_id) or {}
    configured = os.environ.get(preset["model_env"]) if preset.get("model_env") else None
    model = overrides.get(provider_id) or configured or str(connection["model"])
    return TextProvider(
        id=provider_id,
        label=str(connection.get("label") or preset.get("label") or "Connected provider"),
        kind="local" if _is_local(base) else "cloud",
        base_url=base,
        model=model,
        api_key=str(connection["api_key"]),
    )


def _saved_providers(authenticated: bool, overrides: dict[str, str] | None = None) -> list[TextProvider]:
    result: list[TextProvider] = []
    seen: set[str] = set()
    for connection in load_pool():
        if not authenticated and connection.get("local_consent") is not True:
            continue
        provider = _connection_provider(connection, overrides or {})
        if provider.id in seen:
            continue
        seen.add(provider.id)
        result.append(provider)
    return result


def _saved_provider(authenticated: bool) -> TextProvider | None:
    saved = _saved_providers(authenticated)
    return saved[0] if saved else None


def runtime_binary(name: str) -> str | None:
    found = shutil.which(name)
    if found:
        return found
    home = Path.home()
    candidates = [
        home / ".local" / "bin" / name,
        Path("/usr/local/bin") / name,
        Path("/opt/homebrew/bin") / name,
    ]
    if name == "ollama":
        candidates += [
            Path("/Applications/Ollama.app/Contents/Resources/ollama"),
            Path("/usr/local/bin/ollama"),
        ]
        local_app_data = os.environ.get("LOCALAPPDATA")
        if local_app_data:
            candidates.append(Path(local_app_data) / "Programs" / "Ollama" / "ollama.exe")
    elif name == "lms":
        candidates.append(home / ".lmstudio" / "bin" / "lms")
    elif name == "jan":
        candidates.append(Path("/Applications/Jan.app/Contents/MacOS/Jan"))
    for candidate in candidates:
        if candidate.exists():
            return str(candidate)
    return None


def _probe_openai_runtime(base: str, timeout: float) -> list[dict[str, Any]] | None:
    try:
        response = http_get(f"{base.rstrip('/')}/models", timeout=timeout)
        response.raise_for_status()
        payload = response.json()
    except Exception:
        return None
    data = payload.get("data") if isinstance(payload, dict) else None
    if data is None and isinstance(payload, dict) and isinstance(payload.get("models"), list):
        data = payload["models"]
    rows = []
    for entry in data if isinstance(data, list) else []:
        model_id = entry.get("id") if isinstance(entry, dict) else None
        if not model_id and isinstance(entry, dict):
            model_id = entry.get("name") or entry.get("model")
        if isinstance(model_id, str) and model_id.strip():
            lowered = model_id.lower()
            usable = not any(tag in lowered for tag in ("embed", "rerank", "whisper", "tts"))
            rows.append({"name": model_id.strip(), "size_bytes": 0, "usable": usable, "details": {}})
    return rows


def _probe_runtime(spec: dict[str, Any], timeout: float) -> dict[str, Any]:
    if spec["id"] == "ollama":
        bases = [ollama_base()]
    else:
        env_base = os.environ.get(spec.get("env", ""), "").strip() if spec.get("env") else ""
        bases = [env_base.rstrip("/")] if env_base else [b.rstrip("/") for b in spec.get("bases") or [spec["base_url"]]]
    binary_name = spec.get("binary")
    binary = runtime_binary(binary_name) if binary_name else None
    result = {
        "id": spec["id"],
        "label": spec["label"],
        "protocol": spec["protocol"],
        "base_url": bases[0],
        "running": False,
        "models": [],
        "binary": binary,
        "install_url": spec.get("install_url"),
    }
    for base in bases:
        if spec["protocol"] == "ollama":
            models = _ollama_models(base)
        else:
            models = _probe_openai_runtime(base, timeout)
        if models is not None:
            result["base_url"] = base
            result["running"] = True
            result["models"] = models
            return result
    if spec["id"] == "ollama":
        result["models"] = installed_ollama_models()
    return result


def discover_local_runtimes(timeout: float = 0.3) -> list[dict[str, Any]]:
    """Probe known local LLM runtimes and list the models they expose."""
    specs = list(LOCAL_RUNTIMES)
    with concurrent.futures.ThreadPoolExecutor(max_workers=len(specs)) as pool:
        futures = [pool.submit(_probe_runtime, spec, timeout) for spec in specs]
        return [future.result() for future in futures]


def detect_local_binaries() -> dict[str, str | None]:
    names = ["ollama", "llama-server", "llama-cli", "lms", "vllm", "jan", "koboldcpp"]
    return {name: runtime_binary(name) for name in names}


def model_dirs() -> list[Path]:
    configured = os.environ.get("PVSE_MODEL_DIRS")
    if configured:
        return [Path(item).expanduser() for item in configured.split(os.pathsep) if item.strip()]
    home = Path.home()
    return [
        ollama_models_dir(),
        home / ".cache" / "lm-studio" / "models",
        home / ".lmstudio" / "models",
        home / ".cache" / "huggingface" / "hub",
        home / ".cache" / "llama.cpp",
        home / "models",
    ]


def scan_model_files(max_entries: int = 2000) -> list[dict[str, Any]]:
    """Find downloaded model weights in common local folders (bounded scan)."""
    dirs = [str(path) for path in model_dirs()]
    cache_key = "|".join(dirs)
    now = time.monotonic()
    cached = _MODEL_FILE_CACHE.get(cache_key)
    if cached and now - cached[0] < _MODEL_FILE_TTL:
        return cached[1]

    found: list[dict[str, Any]] = []
    seen = 0
    extensions = (".gguf", ".safetensors")
    for root in model_dirs():
        if not root.is_dir():
            continue
        root_depth = len(root.parts)
        for current, dirs_, files in os.walk(root, followlinks=False):
            if len(Path(current).parts) - root_depth >= 4:
                dirs_[:] = []
            dirs_[:] = [name for name in dirs_ if not name.startswith(".")][:40]
            for name in files:
                seen += 1
                if seen > max_entries:
                    break
                if not name.lower().endswith(extensions):
                    continue
                path = Path(current) / name
                try:
                    size = path.stat().st_size
                except OSError:
                    continue
                found.append(
                    {
                        "name": name,
                        "path": str(path),
                        "size_bytes": size,
                        "format": path.suffix.lower().lstrip("."),
                    }
                )
            if seen > max_entries:
                break
        if seen > max_entries:
            break
    found.sort(key=lambda item: (-item["size_bytes"], item["name"]))
    result = found[:100]
    _MODEL_FILE_CACHE[cache_key] = (now, result)
    return result


def _other_local_providers() -> list[TextProvider]:
    """Running loopback runtimes other than Ollama, each with its best local model."""
    providers: list[TextProvider] = []
    try:
        runtimes = discover_local_runtimes()
    except Exception:
        return providers
    for runtime in runtimes:
        if runtime["id"] == "ollama" or not runtime["running"]:
            continue
        usable = sorted(
            (model for model in runtime["models"] if model.get("usable")),
            key=lambda item: (item.get("size_bytes") or 0, item["name"]),
        )
        if not usable:
            continue
        providers.append(
            TextProvider(
                id=runtime["id"],
                label=f"{runtime['label']} (local)",
                kind="local",
                base_url=runtime["base_url"],
                model=usable[0]["name"],
                api_key="local",
            )
        )
    return providers


def detect_text_providers(authenticated: bool = False) -> list[TextProvider]:
    """Return available text providers, best first. Cloud providers need authentication."""
    providers: list[TextProvider] = []
    overrides = load_model_overrides()

    saved = _saved_providers(authenticated, overrides)
    providers.extend(saved)
    connected_ids = {item.id for item in saved}

    generic_base = os.environ.get("PVSE_LLM_BASE_URL")
    generic_model = os.environ.get("PVSE_LLM_MODEL")
    if generic_base and generic_model:
        local = _is_local(generic_base)
        if local or authenticated:
            providers.append(
                TextProvider(
                    id="custom",
                    label="Custom OpenAI-compatible endpoint",
                    kind="local" if local else "cloud",
                    base_url=generic_base.rstrip("/"),
                    model=overrides.get("custom") or generic_model,
                    api_key=os.environ.get("PVSE_LLM_API_KEY"),
                )
            )

    for provider_id, preset in PROVIDER_PRESETS.items():
        if not authenticated or provider_id in connected_ids:
            continue
        key, _ = preset_api_key(preset)
        if not key:
            continue
        base = os.environ.get(preset.get("base_env", ""), preset["base_url"]) if preset.get("base_env") else preset["base_url"]
        providers.append(
            TextProvider(
                id=provider_id,
                label=preset["label"],
                kind="cloud",
                base_url=base.rstrip("/"),
                model=overrides.get(provider_id) or os.environ.get(preset["model_env"]) or preset["model"],
                api_key=key,
            )
        )

    ollama = _ollama_provider()
    if ollama is not None:
        if overrides.get("ollama"):
            ollama = replace(ollama, model=overrides["ollama"])
        providers.append(ollama)
        connected_ids.add("ollama")

    for extra in _other_local_providers():
        if extra.id not in connected_ids:
            if overrides.get(extra.id):
                extra = replace(extra, model=overrides[extra.id])
            providers.append(extra)

    return providers


def _retry_after_seconds(response: httpx.Response, attempt: int) -> float:
    headers = getattr(response, "headers", None) or {}
    raw = headers.get("Retry-After") if hasattr(headers, "get") else None
    if raw:
        try:
            return min(max(float(raw), 0.0), 5.0)
        except (TypeError, ValueError):
            pass
    return 0.5 * (attempt + 1)


DEFAULT_LLM_TIMEOUT = 180.0


def default_llm_timeout() -> float:
    """Seconds a model call may take; local CPU models need more than hosted ones."""
    raw = os.environ.get("PVSE_LLM_TIMEOUT", "").strip()
    if raw:
        try:
            value = float(raw)
        except ValueError:
            value = 0.0
        if value > 0:
            return value
    return DEFAULT_LLM_TIMEOUT


def chat_json(
    provider: TextProvider,
    system: str,
    user: str,
    timeout: float | None = None,
    *,
    temperature: float | None = None,
    seed: int | None = None,
    max_tokens: int | None = None,
) -> str:
    """Call an OpenAI-compatible chat completions endpoint and return the text."""
    if timeout is None:
        timeout = default_llm_timeout()
    headers = {"Content-Type": "application/json"}
    if provider.api_key:
        headers.update(_auth_headers(provider.id, provider.api_key))
    messages = [
        {"role": "system", "content": system},
        {"role": "user", "content": user},
    ]
    if max_tokens is None:
        try:
            max_tokens = int(os.environ.get("PVSE_LLM_MAX_TOKENS", "2048"))
        except ValueError:
            max_tokens = 2048
    payload: dict[str, Any] = {
        "model": provider.model,
        "messages": messages,
        "temperature": 0.7 if temperature is None else temperature,
        "max_tokens": max_tokens,
        "response_format": {"type": "json_object"},
    }
    if seed is not None:
        payload["seed"] = seed
    url = f"{provider.base_url}/chat/completions"
    transient = {429, 500, 502, 503, 504}
    attempts = 3
    with _http_client(timeout) as client:
        for attempt in range(attempts):
            try:
                response = client.post(url, headers=headers, json=payload)
            except httpx.TransportError:
                if attempt == attempts - 1:
                    raise
                time.sleep(0.5 * (attempt + 1))
                continue
            if (
                "response_format" in payload
                and 400 <= response.status_code < 500
                and response.status_code not in {401, 403, 429}
            ):
                payload.pop("response_format", None)
                response = client.post(url, headers=headers, json=payload)
            if response.status_code in transient and attempt < attempts - 1:
                time.sleep(_retry_after_seconds(response, attempt))
                continue
            response.raise_for_status()
            data = response.json()
            return str(data["choices"][0]["message"]["content"])
    raise RuntimeError("chat_json exhausted retries without a response")
