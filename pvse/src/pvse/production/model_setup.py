"""Model setup assistant.

Turns what is on this computer (local runtimes, model files, environment API
keys) into a list of concrete questions the Studio can ask the user: connect a
free router, enable a key that is already in the environment, use a local
model, or install one with Ollama. Also runs Ollama model downloads in the
background. Key values are never returned or logged.
"""

from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from pvse import paths
from pvse.production import model_catalog, model_router, providers

FREE_ROUTER_ORDER = [
    "unorouter",
    "openrouter",
    "groq",
    "gemini",
    "cerebras",
    "mistral",
    "github",
    "huggingface",
    "nvidia",
    "sambanova",
    "cohere",
    "zai",
]
PAID_PROVIDER_ORDER = ["omnirouter", "openai", "anthropic", "deepseek", "together", "fireworks", "xai", "hyperbolic"]

LOCAL_MODEL_CATALOG = [
    {
        "id": model_catalog.MODEL_BY_ID[model_id]["ollama_tag"],
        "label": f"{model_catalog.MODEL_BY_ID[model_id]['name']} "
        f"({model_catalog.MODEL_BY_ID[model_id]['size_gb']} GB)",
        "size_gb": model_catalog.MODEL_BY_ID[model_id]["size_gb"],
        "note": model_catalog.MODEL_BY_ID[model_id]["best_for"],
    }
    for model_id in model_catalog.INSTALL_PICKS
    if model_id in model_catalog.MODEL_BY_ID and model_catalog.MODEL_BY_ID[model_id].get("ollama_tag")
]

_MODEL_TAG = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/-]{0,79}$")
_LOCK = threading.Lock()
_SERVE_PROCESS: subprocess.Popen[bytes] | None = None


class SetupError(ValueError):
    """The requested setup action cannot run; the message is shown to the user."""


def setup_dir() -> Path:
    configured = os.environ.get("PVSE_PROVIDER_SETUP_DIR")
    if configured:
        return Path(configured).expanduser()
    return paths.data_root() / "provider_setup"


def _installs_path() -> Path:
    return setup_dir() / "installs.json"


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _load_installs() -> list[dict[str, Any]]:
    try:
        data = json.loads(_installs_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return data if isinstance(data, list) else []


def _save_installs(items: list[dict[str, Any]]) -> None:
    path = _installs_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(items), encoding="utf-8")
    os.replace(tmp, path)


def list_installs() -> list[dict[str, Any]]:
    with _LOCK:
        items = _load_installs()
    return sorted(items, key=lambda item: item.get("started_at") or "", reverse=True)[:20]


def _onboarding_path() -> Path:
    return setup_dir() / "onboarding.json"


def onboarding_done() -> bool:
    try:
        data = json.loads(_onboarding_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return bool(isinstance(data, dict) and data.get("completed_at"))


def mark_onboarded() -> dict[str, Any]:
    path = _onboarding_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps({"completed_at": _now()}), encoding="utf-8")
    os.replace(tmp, path)
    return {"onboarded": True, "completed_at": _now()}


def install_instructions() -> dict[str, Any]:
    """How to install Ollama on this machine. Never runs the installer."""
    system = platform.system().lower()
    if system == "windows":
        return {
            "os": "windows",
            "title": "Install Ollama on Windows",
            "url": "https://ollama.com/download/windows",
            "command": None,
            "steps": [
                "Download and run the Ollama installer from ollama.com/download/windows.",
                "After it starts, come back here and click Install model.",
            ],
        }
    if system == "darwin":
        return {
            "os": "macos",
            "title": "Install Ollama on macOS",
            "url": "https://ollama.com/download/mac",
            "command": "brew install ollama && brew services start ollama",
            "steps": [
                "Install the app from ollama.com/download/mac, or run the Homebrew command.",
                "Come back here and click Install model.",
            ],
        }
    return {
        "os": "linux",
        "title": "Install Ollama on Linux",
        "url": "https://ollama.com/download/linux",
        "command": "curl -fsSL https://ollama.com/install.sh | sh",
        "steps": [
            "Run the install command in a terminal, then run: ollama serve",
            "Come back here and click Install model.",
        ],
    }


def discover_local_environment() -> dict[str, Any]:
    runtimes = providers.discover_local_runtimes()
    ollama = next((runtime for runtime in runtimes if runtime["id"] == "ollama"), None)
    return {
        "runtimes": runtimes,
        "binaries": providers.detect_local_binaries(),
        "model_files": providers.scan_model_files(),
        "runtime_install": install_instructions(),
        "ollama_ready": bool(ollama and (ollama["running"] or ollama["binary"])),
    }


def _provider_ref(row: dict[str, Any]) -> dict[str, Any]:
    return {
        "id": row["id"],
        "label": row["label"],
        "kind": row["kind"],
        "free": row["free"],
        "base_url": row["base_url"],
        "default_model": row["default_model"],
        "signup_url": row.get("signup_url"),
        "env_vars": row["env_vars"],
        "env_present": row["env_present"],
        "note": row.get("note"),
    }


def _build_questions(
    discovered: dict[str, Any],
    active_providers: list[providers.TextProvider],
    authenticated: bool,
    preset_rows: list[dict[str, Any]],
    installs: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    questions: list[dict[str, Any]] = []
    rows_by_id = {row["id"]: row for row in preset_rows}
    connected_ids = {row["id"] for row in preset_rows if row["connected"]}

    runtimes = discovered["runtimes"]
    usable_local = [
        (runtime, model)
        for runtime in runtimes
        if runtime.get("running")
        for model in runtime["models"]
        if model.get("usable")
    ]
    usable_local.sort(key=lambda pair: (pair[1].get("size_bytes") or 0, pair[1]["name"]))
    local_active = any(provider.kind == "local" for provider in active_providers)

    if usable_local and not local_active:
        runtime, model = usable_local[0]
        size_gb = (model.get("size_bytes") or 0) / (1024**3)
        size_note = f" ({size_gb:.1f} GB)" if size_gb >= 0.1 else ""
        questions.append(
            {
                "id": f"use_local:{runtime['id']}:{model['name']}",
                "kind": "use_local",
                "title": f"Use {model['name']} on this computer?",
                "detail": f"{runtime['label']} is running{size_note} at {runtime['base_url']}. Scripts run offline on it.",
                "runtime": runtime["id"],
                "model": model["name"],
                "base_url": runtime["base_url"],
                "provider": None,
                "env_var": None,
                "options": [],
            }
        )

    running_install = any(item.get("status") == "running" for item in installs)
    ollama = next((runtime for runtime in runtimes if runtime["id"] == "ollama"), None)
    ollama_ready = bool(ollama and (ollama["running"] or ollama["binary"]))
    if ollama_ready and not running_install:
        questions.append(
            {
                "id": "install_model:ollama",
                "kind": "install_model",
                "title": "Install an LLM model on this computer?",
                "detail": "Downloads a model for Ollama so the Studio can write scripts offline. You can type any Ollama model name.",
                "runtime": "ollama",
                "model": None,
                "provider": None,
                "env_var": None,
                "options": [dict(option) for option in LOCAL_MODEL_CATALOG],
            }
        )
    elif not ollama_ready:
        questions.append(
            {
                "id": "install_runtime:ollama",
                "kind": "install_runtime",
                "title": "Install Ollama to run an LLM on this computer?",
                "detail": "Ollama runs open models locally with no API key. Installing it takes a few minutes.",
                "runtime": "ollama",
                "model": None,
                "provider": None,
                "env_var": None,
                "options": [],
                "install": discovered["runtime_install"],
            }
        )

    if ollama_ready and not running_install:
        installed_tags = [
            model["name"]
            for runtime in runtimes
            if runtime["id"] == "ollama"
            for model in runtime.get("models", [])
        ]
        questions.extend(model_catalog.install_questions(installed_tags, True))

    for row in preset_rows:
        if not row["env_present"] or row["connected"]:
            continue
        if authenticated:
            continue
        questions.append(
            {
                "id": f"enable_env:{row['id']}",
                "kind": "enable_env",
                "title": f"Use {row['label']} with {row['env_name']} from your environment?",
                "detail": f"{row['env_name']} is set on this computer. Enable {row['label']} without typing the key here.",
                "provider": _provider_ref(row),
                "env_var": row["env_name"],
                "model": row["default_model"],
                "runtime": None,
                "options": [],
            }
        )

    ordered_router_ids = [pid for pid in FREE_ROUTER_ORDER if pid in rows_by_id]
    ordered_router_ids += [
        pid for pid, row in rows_by_id.items() if row["free"] and pid not in ordered_router_ids
    ]
    for provider_id in ordered_router_ids:
        row = rows_by_id[provider_id]
        if row["connected"] or row["env_present"]:
            continue
        questions.append(
            {
                "id": f"connect:{provider_id}",
                "kind": "connect_router",
                "title": f"Connect {row['label']} (free)?",
                "detail": row.get("note") or "Free key; no payment required.",
                "provider": _provider_ref(row),
                "env_var": None,
                "model": row["default_model"],
                "runtime": None,
                "options": [],
            }
        )

    ordered_paid_ids = [pid for pid in PAID_PROVIDER_ORDER if pid in rows_by_id]
    for provider_id in ordered_paid_ids:
        row = rows_by_id[provider_id]
        if row["free"] or row["connected"] or row["env_present"]:
            continue
        questions.append(
            {
                "id": f"connect:{provider_id}",
                "kind": "connect_key",
                "title": f"Connect {row['label']}?",
                "detail": row.get("note") or "Uses your own API key.",
                "provider": _provider_ref(row),
                "env_var": None,
                "model": row["default_model"],
                "runtime": None,
                "options": [],
            }
        )

    return questions


def build_setup_state(authenticated: bool, local_owner: bool) -> dict[str, Any]:
    active_providers = providers.detect_text_providers(authenticated)
    discovered = discover_local_environment()
    preset_rows = providers.public_presets()
    installs = list_installs()
    env_keys = [
        {
            "env_var": name,
            "provider": row["id"],
            "label": row["label"],
            "set": bool(os.environ.get(name)),
        }
        for row in preset_rows
        for name in row["env_vars"]
    ]
    if os.environ.get("PVSE_LLM_BASE_URL") and os.environ.get("PVSE_LLM_MODEL"):
        env_keys.append(
            {
                "env_var": "PVSE_LLM_BASE_URL",
                "provider": "custom",
                "label": "Custom OpenAI-compatible endpoint",
                "set": True,
            }
        )
    questions = _build_questions(discovered, active_providers, authenticated, preset_rows, installs)
    installed_ollama = [
        model["name"]
        for runtime in discovered["runtimes"]
        if runtime["id"] == "ollama"
        for model in runtime.get("models", [])
    ]
    connected_ids = [provider.id for provider in active_providers]
    connected_ids += [item.get("provider", "") for item in providers.connection_pool_summary()]
    connected_ids += [row["id"] for row in preset_rows if row.get("connected") or row.get("env_present")]
    return {
        "needs_setup": not active_providers,
        "onboarded": onboarding_done(),
        "catalog": model_catalog.catalog_payload(installed_ollama, connected_ids),
        "active": active_providers[0].id if active_providers else "template",
        "local_mode": local_owner,
        "authenticated": authenticated,
        "providers": [provider.public() for provider in active_providers],
        "connection": providers.connection_summary(),
        "connections": providers.connection_pool_summary(),
        "routing": model_router.describe(active_providers),
        "env_keys": env_keys,
        "other_env_keys": providers.unrecognized_env_keys(),
        "presets": preset_rows,
        "local": {
            "runtimes": discovered["runtimes"],
            "binaries": discovered["binaries"],
            "model_files": discovered["model_files"],
            "runtime_install": discovered["runtime_install"],
        },
        "installs": installs,
        "questions": questions,
    }


def _ollama_daemon_up(base: str | None = None) -> bool:
    target = (base or providers.ollama_base()).rstrip("/")
    try:
        response = providers.http_get(f"{target}/api/tags", timeout=0.5)
        response.raise_for_status()
        return True
    except Exception:
        return False


def _ensure_ollama_daemon(binary: str, wait_seconds: float = 8.0) -> None:
    global _SERVE_PROCESS
    if _ollama_daemon_up():
        return
    try:
        _SERVE_PROCESS = subprocess.Popen(
            [binary, "serve"],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
            start_new_session=True,
        )
    except OSError as exc:
        raise SetupError("Could not start Ollama. Open the Ollama app, then try again.") from exc
    deadline = time.monotonic() + wait_seconds
    while time.monotonic() < deadline:
        if _ollama_daemon_up():
            return
        time.sleep(0.25)
    raise SetupError("Ollama did not start its local service. Run `ollama serve` in a terminal, then try again.")


def _update_install(install_id: str, **changes: Any) -> None:
    with _LOCK:
        items = _load_installs()
        for item in items:
            if item.get("id") == install_id:
                item.update(changes)
                break
        _save_installs(items)


def _run_pull(install_id: str, binary: str, model: str) -> None:
    tail: list[str] = []
    try:
        process = subprocess.Popen(
            [binary, "pull", model],
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
        )
        if process.stdout is not None:
            for line in process.stdout:
                tail.append(line.rstrip())
                tail = tail[-20:]
        code = process.wait()
        _update_install(
            install_id,
            status="done" if code == 0 else "failed",
            returncode=code,
            finished_at=_now(),
            output_tail="\n".join(tail)[-2000:],
        )
    except Exception as exc:  # noqa: BLE001 - surface the error in the install record
        _update_install(install_id, status="failed", finished_at=_now(), output_tail=str(exc)[-2000:])


def start_install(model: str, runtime: str = "ollama") -> dict[str, Any]:
    """Start `ollama pull <model>` in the background and return its status record."""
    if runtime != "ollama":
        raise SetupError("Automatic model install is only available for Ollama; follow the instructions for this runtime.")
    tag = (model or "").strip()
    if not tag or not _MODEL_TAG.match(tag) or ".." in tag or tag.startswith("/"):
        raise SetupError("That is not a valid model name. Example: qwen2.5:3b")
    binary = providers.runtime_binary("ollama")
    if not binary:
        raise SetupError("Ollama is not installed. Install it from https://ollama.com/download, then try again.")

    with _LOCK:
        items = _load_installs()
        for item in items:
            if item.get("runtime") == "ollama" and item.get("model") == tag and item.get("status") == "running":
                return dict(item)
        record = {
            "id": uuid.uuid4().hex[:12],
            "runtime": "ollama",
            "model": tag,
            "status": "running",
            "started_at": _now(),
            "finished_at": None,
            "returncode": None,
            "output_tail": "",
        }
        items.append(record)
        _save_installs(items[-50:])

    try:
        _ensure_ollama_daemon(binary)
    except SetupError as exc:
        _update_install(str(record["id"]), status="failed", finished_at=_now(), output_tail=str(exc))
        raise

    thread = threading.Thread(target=_run_pull, args=(record["id"], binary, tag), daemon=True)
    thread.start()
    return record


def remove_install(install_id: str) -> bool:
    with _LOCK:
        items = _load_installs()
        kept = [item for item in items if item.get("id") != install_id]
        _save_installs(kept)
        return len(kept) != len(items)
