"""Task-aware model routing: pick the best available model for each task.

Every detected provider+model is scored against the task's needs (reasoning
quality, structured-output reliability, speed and cost), so strong models take
planning work while small local models take simple structured work. A user
override per task always wins; when the chosen model is not connected or its
call fails, the next best provider is tried automatically.
"""

from __future__ import annotations

import json
import os
import re
from dataclasses import replace
from pathlib import Path
from typing import Any

from pvse.production import model_catalog
from pvse.production import providers as _providers
from pvse.production.providers import TextProvider, chat_json

TASK_CATALOG: list[dict[str, Any]] = [
    {
        "id": "vector_plan",
        "label": "Vector plan & scenes",
        "detail": "Turn an idea into scene titles and narration for the vector animation line.",
        "used_by": "Vector line · Plan station",
        "needs": {"quality": 2.6, "structure": 1.6, "speed": 0.6, "cost": 0.9},
    },
    {
        "id": "building_plan",
        "label": "Building plan & structure",
        "detail": "Choose storeys, bay sizes, materials and stages for the 3D building line.",
        "used_by": "Building line · Plan station",
        "needs": {"quality": 2.8, "structure": 2.2, "speed": 0.5, "cost": 0.7},
    },
    {
        "id": "character_plan",
        "label": "Character plan & look",
        "detail": "Pick colours, proportions, animation and camera for a 3D character.",
        "used_by": "Character line · Plan station",
        "needs": {"quality": 1.4, "structure": 2.4, "speed": 1.4, "cost": 2.0},
    },
    {
        "id": "script",
        "label": "Script & narration",
        "detail": "Write scene text and narration for the classic vector pipeline.",
        "used_by": "Vector pipeline · Scriptwriter",
        "needs": {"quality": 2.4, "structure": 1.2, "speed": 0.8, "cost": 0.8},
    },
    {
        "id": "video_analysis",
        "label": "Video analysis",
        "detail": "Shot planning, scene review and video QA (prefers a vision-capable model).",
        "used_by": "Review & QA",
        "needs": {"quality": 1.8, "structure": 1.0, "speed": 1.0, "cost": 1.2},
    },
    {
        "id": "image_analysis",
        "label": "Image analysis",
        "detail": "Reference images, stills and storyboard review (prefers a vision-capable model).",
        "used_by": "Review & QA",
        "needs": {"quality": 1.7, "structure": 1.1, "speed": 1.1, "cost": 1.3},
    },
    {
        "id": "small_tasks",
        "label": "Small tasks",
        "detail": "Classification, extraction, JSON repair and quick edits.",
        "used_by": "Any fast helper step",
        "needs": {"quality": 1.2, "structure": 2.0, "speed": 1.8, "cost": 2.2},
    },
    {
        "id": "general",
        "label": "General & planning",
        "detail": "Project planning, reasoning and chat.",
        "used_by": "Any general request",
        "needs": {"quality": 2.2, "structure": 1.4, "speed": 1.0, "cost": 1.0},
    },
    {
        "id": "colony_outline",
        "label": "Colony · outline",
        "detail": "Write the beat outline for a vector production (one short claim per beat).",
        "used_by": "Colony · vector outline unit",
        "needs": {"quality": 2.4, "structure": 2.0, "speed": 1.0, "cost": 1.1},
    },
    {
        "id": "colony_title",
        "label": "Colony · title & logline",
        "detail": "Write a short title and one-line logline for a vector production.",
        "used_by": "Colony · vector title unit",
        "needs": {"quality": 2.4, "structure": 1.4, "speed": 1.2, "cost": 1.2},
    },
    {
        "id": "colony_scene_writer",
        "label": "Colony · scene writer",
        "detail": "Write one short scene: on-screen text and one narration line.",
        "used_by": "Colony · vector scene units",
        "needs": {"quality": 2.2, "structure": 1.8, "speed": 1.6, "cost": 1.6},
    },
    {
        "id": "colony_background",
        "label": "Colony · background motif",
        "detail": "Choose the background motif for one scene.",
        "used_by": "Colony · vector background units",
        "needs": {"quality": 1.2, "structure": 1.8, "speed": 2.0, "cost": 2.2},
    },
    {
        "id": "colony_caption",
        "label": "Colony · captions & look lines",
        "detail": "Write short stage captions or a one-line visual description.",
        "used_by": "Colony · building & character units",
        "needs": {"quality": 1.4, "structure": 1.8, "speed": 1.8, "cost": 2.0},
    },
    {
        "id": "colony_critic",
        "label": "Colony · critic",
        "detail": "Answer yes/no rubric questions with verbatim quotes from one candidate.",
        "used_by": "Colony · critic casts",
        "needs": {"quality": 1.8, "structure": 2.2, "speed": 1.4, "cost": 1.8},
    },
    {
        "id": "colony_repair",
        "label": "Colony · repair",
        "detail": "Return only the changed fields that fix the exact problems reported.",
        "used_by": "Colony · repair unit",
        "needs": {"quality": 1.2, "structure": 2.0, "speed": 1.8, "cost": 2.2},
    },
    {
        "id": "vector_edit",
        "label": "Vector · change request",
        "detail": "Turn a free-form change request into per-scene edits.",
        "used_by": "Vector line · edit helper",
        "needs": {"quality": 1.8, "structure": 2.0, "speed": 1.2, "cost": 1.4},
    },
]
_NEEDS_DEFAULT = {"quality": 2.4, "structure": 1.8, "speed": 0.7, "cost": 0.9}

# Router task -> catalogue task used for recommended-model bonus.
_TASK_TO_CATALOG = {
    "vector_plan": "script_writing",
    "building_plan": "general",
    "character_plan": "small_tasks",
    "script": "script_writing",
    "video_analysis": "video_analysis",
    "image_analysis": "image_analysis",
    "small_tasks": "small_tasks",
    "general": "general",
    "colony_outline": "script_writing",
    "colony_title": "script_writing",
    "colony_scene_writer": "script_writing",
    "colony_background": "small_tasks",
    "colony_caption": "small_tasks",
    "colony_critic": "video_analysis",
    "colony_repair": "small_tasks",
    "vector_edit": "script_writing",
}
_CATALOG_BONUS = {"pick": 0.35, "alternative": 0.2, "listed": 0.1}

_TIER_BASE = {
    "strong": {"quality": 0.90, "structure": 0.90, "speed": 0.50},
    "balanced": {"quality": 0.65, "structure": 0.72, "speed": 0.75},
    "light": {"quality": 0.38, "structure": 0.45, "speed": 1.00},
}
_LIGHT_TOKENS = ("mini", "nano", "flash", "haiku", "small", "lite", "tiny", "instant", "micro")
_STRONG_TOKENS = (
    "gpt-5",
    "gpt-6",
    "gpt-4.1",
    "gpt-4o",
    "opus",
    "sonnet",
    "deepseek-r1",
    "deepseek-reasoner",
    "deepseek-chat",
    "deepseek-v3",
    "grok-3",
    "grok-4",
    "kimi",
    "glm-4.5",
    "glm-4.6",
    "magistral",
    "command-r-plus",
    "command-a",
    "nemotron",
    "ultra",
    "-pro",
    "pro-",
    "max",
    "-r1",
    "reasoner",
    "large",
    "coder",
    "o1",
    "o3",
    "o4",
)
_SIZE_RE = re.compile(r"(?:^|[^a-z0-9]|r)(\d+(?:\.\d+)?)b(?![a-z0-9])")
_TASK_ID_RE = re.compile(r"[a-z][a-z0-9_-]{0,63}")


def routes_path() -> Path:
    configured = os.environ.get("PVSE_MODEL_ROUTES")
    if configured:
        return Path(configured).expanduser()
    return _providers.overrides_path().with_name("model_routes.json")


def load_routes() -> dict[str, dict[str, Any]]:
    """Per-task model choices saved in the Studio; never holds keys."""
    try:
        data = json.loads(routes_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    routes: dict[str, dict[str, Any]] = {}
    for task, entry in data.items():
        if not isinstance(task, str) or not _TASK_ID_RE.fullmatch(task) or not isinstance(entry, dict):
            continue
        provider_id = entry.get("provider")
        if not isinstance(provider_id, str) or not provider_id.strip():
            continue
        model = entry.get("model")
        route: dict[str, str] = {"provider": provider_id.strip()}
        if isinstance(model, str) and model.strip():
            route["model"] = model.strip()
        routes[task] = route
    return routes


def save_route(task: str, provider: str | None, model: str | None = None) -> dict[str, dict[str, Any]]:
    """Set (or clear, when provider is None/'auto') the model for one task."""
    if not _TASK_ID_RE.fullmatch(task):
        raise ValueError("That task id is not valid")
    routes = load_routes()
    if provider is None or provider == "auto":
        routes.pop(task, None)
    else:
        route = {"provider": provider}
        if model:
            route["model"] = model
        routes[task] = route
    path = routes_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_text(json.dumps(routes), encoding="utf-8")
    try:
        os.chmod(tmp, 0o600)
    except OSError:
        pass
    os.replace(tmp, path)
    return routes


def task_spec(task: str) -> dict[str, Any]:
    for entry in TASK_CATALOG:
        if entry["id"] == task:
            return entry
    pretty = task.replace("_", " ").strip() or "task"
    return {
        "id": task,
        "label": pretty[:1].upper() + pretty[1:],
        "detail": "Assisted station task.",
        "used_by": None,
        "needs": dict(_NEEDS_DEFAULT),
    }


def model_tier(model: str) -> str:
    """Coarse capability tier from the model id (strong / balanced / light)."""
    name = model.lower()
    sizes = [float(value) for value in _SIZE_RE.findall(name)]
    if sizes:
        biggest = max(sizes)
        if biggest >= 60:
            return "strong"
        if biggest >= 12:
            return "balanced"
        return "light"
    if any(token in name for token in _LIGHT_TOKENS):
        return "light"
    if any(token in name for token in _STRONG_TOKENS):
        return "strong"
    return "balanced"


def profile_model(provider: TextProvider, connected_ids: set[str] | None = None) -> dict[str, Any]:
    tier = model_tier(provider.model)
    preset = _providers.PROVIDER_PRESETS.get(provider.id) or {}
    lower = provider.model.lower()
    free = (
        provider.kind == "local"
        or bool(preset.get("free"))
        or ":free" in lower
        or lower == "openrouter/free"
    )
    base = _TIER_BASE[tier]
    speed = base["speed"]
    if provider.kind == "local" and tier == "strong":
        speed = min(speed, 0.4)
    catalog_entry = model_catalog.match_model(provider.model)
    return {
        "provider": provider.id,
        "provider_label": provider.label,
        "model": provider.model,
        "kind": provider.kind,
        "tier": tier,
        "quality": base["quality"],
        "structure": base["structure"],
        "speed": speed,
        "free": free,
        "local": provider.kind == "local",
        "source": _providers.provider_source(provider.id, connected_ids),
        "catalog_id": catalog_entry["id"] if catalog_entry else None,
        "catalog_tasks": list(catalog_entry.get("tasks") or []) if catalog_entry else [],
    }


def _catalog_task(task: str) -> str:
    return _TASK_TO_CATALOG.get(task, task)


def _catalog_role(profile: dict[str, Any], task: str) -> str | None:
    catalog_id = profile.get("catalog_id")
    if not catalog_id:
        return None
    return model_catalog.catalog_role(catalog_id, _catalog_task(task))


def score_model(profile: dict[str, Any], task: str) -> float:
    needs = task_spec(task)["needs"]
    cost = 1.0 if profile["free"] else 0.35
    score = (
        needs["quality"] * profile["quality"]
        + needs["structure"] * profile["structure"]
        + needs["speed"] * profile["speed"]
        + needs["cost"] * cost
        + _CATALOG_BONUS.get(_catalog_role(profile, task) or "", 0.0)
    )
    return float(round(score, 3))


def _connected_ids() -> set[str]:
    return {str(item.get("provider")) for item in _providers.load_pool()}


def rank_providers(
    task: str,
    providers: list[TextProvider],
    routes: dict[str, dict[str, Any]] | None = None,
    connected_ids: set[str] | None = None,
) -> list[TextProvider]:
    """Best provider first for ``task``; a manual choice leads, then auto order."""
    if not providers:
        return []
    chosen_routes = load_routes() if routes is None else routes
    override = chosen_routes.get(task)
    ordered: list[TextProvider] = []
    used: set[str] = set()
    if override and override.get("provider"):
        for provider in providers:
            if provider.id == override["provider"]:
                ordered.append(replace(provider, model=override.get("model") or provider.model))
                used.add(provider.id)
                break
    connected = connected_ids if connected_ids is not None else _connected_ids()
    rest = [provider for provider in providers if provider.id not in used]
    rest.sort(
        key=lambda provider: (
            -score_model(profile_model(provider, connected), task),
            provider.label.lower(),
            provider.model.lower(),
        )
    )
    return ordered + rest


def select_for_task(task: str, providers: list[TextProvider]) -> TextProvider | None:
    ranked = rank_providers(task, providers)
    return ranked[0] if ranked else None


def _catalog_note(profile: dict[str, Any], task: str) -> str | None:
    role = _catalog_role(profile, task)
    if role not in ("pick", "alternative"):
        return None
    label = model_catalog.task_label(_catalog_task(task)).lower()
    prefix = "Top catalogue pick" if role == "pick" else "Catalogue alternative"
    return f"{prefix} for {label}."


def _reason(profile: dict[str, Any], spec: dict[str, Any], overridden: bool) -> str:
    if overridden:
        return "Chosen by you for this task; other models stay on as fallback."
    tier = {"strong": "Strong reasoning model", "balanced": "Balanced model", "light": "Light, fast model"}[
        profile["tier"]
    ]
    if profile["local"]:
        access = "on this computer — free and private"
    elif profile["free"]:
        access = "free to use"
    else:
        access = "paid per token"
    needs = spec["needs"]
    focus = max(("quality", "structure", "speed", "cost"), key=lambda key: needs[key])
    focus_text = {
        "quality": "best fit for this harder reasoning task",
        "structure": "best fit for structured output",
        "speed": "quick for this focused task",
        "cost": "keeps a routine task free",
    }[focus]
    text = f"{tier}, {access} — {focus_text}."
    note = _catalog_note(profile, spec["id"])
    return f"{note} {text}" if note else text


def effective_route(
    task: str,
    providers: list[TextProvider],
    routes: dict[str, dict[str, Any]] | None = None,
    connected_ids: set[str] | None = None,
) -> dict[str, Any]:
    """What would run this task right now, and why."""
    spec = task_spec(task)
    chosen_routes = load_routes() if routes is None else routes
    override = chosen_routes.get(task)
    connected = connected_ids if connected_ids is not None else _connected_ids()
    ranked = rank_providers(task, providers, chosen_routes, connected)
    auto_ranked = rank_providers(task, providers, {}, connected)
    chosen = ranked[0] if ranked else None
    override_available = override is not None and bool(chosen and chosen.id == override.get("provider"))
    out: dict[str, Any] = {
        "task": spec["id"],
        "label": spec["label"],
        "detail": spec["detail"],
        "used_by": spec.get("used_by"),
        "source": "manual" if override_available else "auto",
        "assigned": override if override else None,
        "provider": None,
        "provider_label": None,
        "model": None,
        "kind": None,
        "score": None,
        "reason": None,
        "catalog_match": None,
        "note": None,
    }
    if chosen is not None:
        profile = profile_model(chosen, connected)
        score = score_model(profile, task)
        auto_choice = auto_ranked[0] if auto_ranked else None
        out.update(
            {
                "provider": chosen.id,
                "provider_label": chosen.label,
                "model": chosen.model,
                "kind": chosen.kind,
                "score": score,
                "reason": _reason(profile, spec, override_available),
                "catalog_match": None if override_available else _catalog_role(profile, task),
                "auto_provider": auto_choice.id if auto_choice else None,
                "auto_provider_label": auto_choice.label if auto_choice else None,
                "auto_model": auto_choice.model if auto_choice else None,
                "alternatives": [
                    {"provider": item.id, "provider_label": item.label, "model": item.model, "kind": item.kind}
                    for item in ranked[:4]
                ],
            }
        )
        if override and not override_available:
            missing_label = override["provider"]
            for item in _providers.connection_pool_summary():
                if item.get("provider") == override["provider"]:
                    missing_label = str(item.get("label") or missing_label)
                    break
            out["note"] = (
                f"The model you chose ({missing_label}) is not connected right now, "
                f"so runs fall back to {chosen.label} · {chosen.model}."
            )
    elif override:
        out["note"] = "No model is available; connect a key or start a local model."
    return out


def describe(providers: list[TextProvider]) -> dict[str, Any]:
    """Everything the Studio needs to show and edit the per-task routes."""
    routes = load_routes()
    connected = _connected_ids()
    profiles = [profile_model(provider, connected) for provider in providers]
    tasks = [effective_route(entry["id"], providers, routes, connected) for entry in TASK_CATALOG]
    preferred: dict[str, list[str]] = {provider.id: [] for provider in providers}
    for entry in TASK_CATALOG:
        chosen = select_for_task(entry["id"], providers)
        if chosen is not None and chosen.id in preferred:
            preferred[chosen.id].append(entry["id"])
    models = []
    for provider, profile in zip(providers, profiles):
        row = dict(profile)
        row["preferred_for"] = preferred.get(provider.id, [])
        models.append(row)
    return {
        "tasks": tasks,
        "models": models,
        "any_manual": bool(routes),
        "manual_tasks": sorted(routes),
    }


def allocate_series(tasks: list[str], providers: list[TextProvider]) -> list[dict[str, Any]]:
    """Planned allocation for a series of tasks (one row per task, in order)."""
    routes = load_routes()
    connected = _connected_ids()
    cleaned = [task for task in tasks if isinstance(task, str) and _TASK_ID_RE.fullmatch(task)]
    return [effective_route(task, providers, routes, connected) for task in cleaned]


class TaskLLM:
    """Callable for one task: tries the ranked providers in order until one answers."""

    def __init__(self, task: str, providers: list[TextProvider], routes: dict[str, dict[str, Any]] | None = None):
        self.task = task
        self._providers = list(providers)
        self._routes = routes
        self.last_used: str | None = None
        self.last_provider: str | None = None
        self.last_model: str | None = None
        self.attempts: list[dict[str, Any]] = []

    def __call__(self, system: str, user: str, timeout: float | None = None) -> str:
        routes = load_routes() if self._routes is None else self._routes
        ordered = rank_providers(self.task, self._providers, routes)
        if not ordered:
            raise RuntimeError("No model provider is available for this task")
        if timeout is None:
            timeout = _providers.default_llm_timeout()
        self.attempts = []
        last_error: Exception | None = None
        for provider in ordered:
            try:
                reply = chat_json(provider, system, user, timeout)
            except Exception as exc:
                self.attempts.append({"provider": provider.id, "model": provider.model, "error": str(exc)[:200]})
                last_error = exc
                continue
            self.attempts.append({"provider": provider.id, "model": provider.model, "error": None})
            self.last_used = f"{provider.label} · {provider.model}"
            self.last_provider = provider.id
            self.last_model = provider.model
            return reply
        raise RuntimeError(f"Every model failed for task {self.task!r}: {str(last_error)[:200]}")

    def for_task(self, task: str | None) -> "TaskLLM":
        return TaskLLM(task or self.task, self._providers, self._routes)

    def describe(self) -> dict[str, Any]:
        names = [f"{provider.kind}:{provider.model}" for provider in self._providers]
        local_only = bool(self._providers) and all(_providers._is_local(provider.base_url) for provider in self._providers)
        return {"providers": len(self._providers), "local_only": local_only, "signature": "|".join(names) or "none"}

    def sample(
        self,
        system: str,
        user: str,
        *,
        n: int = 1,
        timeout: float | None = None,
        temperatures: list[float] | None = None,
        seeds: list[int] | None = None,
    ) -> list[dict[str, Any]]:
        """Up to n replies: one from each of the top n providers, else n samples from the best."""
        import concurrent.futures

        if timeout is None:
            timeout = _providers.default_llm_timeout()
        routes = load_routes() if self._routes is None else self._routes
        ordered = rank_providers(self.task, self._providers, routes)
        if not ordered:
            raise RuntimeError("No model provider is available for this task")
        count = max(1, int(n))
        temps = list(temperatures or [0.2 + 0.25 * index for index in range(count)])
        seed_list = list(seeds or [11 + index for index in range(count)])
        jobs: list[tuple[TextProvider, float, int | None]] = []
        for index in range(count):
            if len(ordered) >= count:
                provider = ordered[index]
                temperature = temps[0] if temps else 0.2
            else:
                provider = ordered[index % len(ordered)]
                temperature = temps[index] if index < len(temps) else 0.7
            seed = seed_list[index] if index < len(seed_list) else None
            jobs.append((provider, temperature, seed))

        def run_job(job: tuple[TextProvider, float, int | None]) -> dict[str, Any]:
            provider, temperature, seed = job
            try:
                text = chat_json(provider, system, user, timeout, temperature=temperature, seed=seed)
                return {
                    "text": str(text or ""),
                    "provider": provider.id,
                    "model": provider.model,
                    "error": None,
                    "tokens": 0,
                }
            except Exception as exc:
                return {
                    "text": "",
                    "provider": provider.id,
                    "model": provider.model,
                    "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                    "tokens": 0,
                }

        if len(jobs) == 1:
            results = [run_job(jobs[0])]
        else:
            with concurrent.futures.ThreadPoolExecutor(max_workers=len(jobs)) as pool:
                results = list(pool.map(run_job, jobs))
        first = next((item for item in results if not item["error"]), None)
        if first is not None:
            self.last_used = f"{first['provider']} · {first['model']}"
            self.last_provider = first["provider"]
            self.last_model = first["model"]
        return results


class RoutedLLM:
    """LLM caller bound to a provider snapshot; routes each station task separately."""

    def __init__(self, providers: list[TextProvider], task: str | None = None):
        self._providers = list(providers)
        self.task = task or TASK_CATALOG[0]["id"]

    def for_task(self, task: str | None) -> TaskLLM:
        return TaskLLM(task or self.task, self._providers)

    def __call__(self, system: str, user: str, timeout: float | None = None) -> str:
        return self.for_task(self.task)(system, user, timeout)
