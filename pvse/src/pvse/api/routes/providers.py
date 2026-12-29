"""Model provider discovery, setup assistant and connection endpoints."""

from __future__ import annotations

import asyncio
from typing import Any

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel, Field

from pvse.api.middleware.auth import is_local_host
from pvse.config import get_settings
from pvse.production import model_guide, model_router, model_setup
from pvse.production.providers import (
    LOCAL_RUNTIMES,
    PROVIDER_PRESETS,
    _valid_model_id,
    clear_connection,
    connection_pool_summary,
    connection_summary,
    detect_text_providers,
    list_provider_models,
    load_connection,
    load_pool,
    preset_api_key,
    save_connection,
    save_model_override,
    update_pool_model,
    verify_connection,
)

router = APIRouter(tags=["providers"])


class ConnectRequest(BaseModel):
    provider: str = Field(min_length=1)
    api_key: str = Field(min_length=1)
    base_url: str | None = None
    model: str | None = None


class SetupConnectRequest(BaseModel):
    provider: str = Field(min_length=1)
    api_key: str | None = None
    use_env: bool = False
    base_url: str | None = None
    model: str | None = None


class InstallRequest(BaseModel):
    model: str = Field(min_length=1, max_length=80)
    runtime: str = "ollama"


class ModelSelectRequest(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    model: str | None = Field(default=None, max_length=160)


class BatchKeyItem(BaseModel):
    provider: str = Field(min_length=1, max_length=64)
    api_key: str | None = Field(default=None, max_length=400)
    use_env: bool = False
    base_url: str | None = Field(default=None, max_length=400)
    model: str | None = Field(default=None, max_length=160)


class ConnectBatchRequest(BaseModel):
    keys: list[BatchKeyItem] = Field(min_length=1, max_length=40)


class DisconnectRequest(BaseModel):
    provider: str | None = Field(default=None, max_length=64)


class RouteRequest(BaseModel):
    task: str = Field(min_length=1, max_length=64)
    provider: str | None = Field(default=None, max_length=64)
    model: str | None = Field(default=None, max_length=160)


class SeriesPlanRequest(BaseModel):
    tasks: list[str] = Field(min_length=1, max_length=24)


def _is_authenticated(request: Request) -> bool:
    return bool(getattr(request.state, "authenticated", False))


def _require_authenticated(request: Request) -> None:
    if not _is_authenticated(request):
        raise HTTPException(
            status_code=401,
            detail="Authenticate with the owner API key before connecting an LLM provider",
        )


def _is_local_owner(request: Request) -> bool:
    """True when the owner key is unset and the caller is on this computer."""
    host = request.client.host if request.client else ""
    return not get_settings().api_key and is_local_host(host)


def _require_setup_access(request: Request) -> None:
    if _is_authenticated(request) or _is_local_owner(request):
        return
    raise HTTPException(
        status_code=401,
        detail="Authenticate with the owner API key or use the Studio on this computer",
    )


def _runtime_spec(runtime_id: str) -> dict[str, Any] | None:
    return next((spec for spec in LOCAL_RUNTIMES if spec["id"] == runtime_id), None)


@router.get("/api/v1/model-guide")
async def get_model_guide() -> dict[str, Any]:
    """Computer specs, local/API model guidance and the Kaggle GPU guide for Settings."""
    return model_guide.model_guide()


@router.get("/api/v1/providers")
async def list_providers(request: Request) -> dict[str, Any]:
    authenticated = _is_authenticated(request)
    providers = await asyncio.to_thread(detect_text_providers, authenticated)
    summary = await asyncio.to_thread(connection_summary)
    return {
        "active": providers[0].id if providers else "template",
        "fallback": "template",
        "authenticated": authenticated,
        "providers": [provider.public() for provider in providers],
        "connection": summary,
        "connections": await asyncio.to_thread(connection_pool_summary),
    }


@router.get("/api/v1/providers/setup")
async def provider_setup(request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    return await asyncio.to_thread(
        model_setup.build_setup_state, _is_authenticated(request), _is_local_owner(request)
    )


@router.get("/api/v1/providers/model-catalog")
async def provider_model_catalog(request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    state = await asyncio.to_thread(
        model_setup.build_setup_state, _is_authenticated(request), _is_local_owner(request)
    )
    catalog: dict[str, Any] = state["catalog"]
    return catalog


@router.post("/api/v1/providers/onboarding/complete")
async def complete_onboarding(request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    await asyncio.to_thread(model_setup.mark_onboarded)
    return await asyncio.to_thread(
        model_setup.build_setup_state, _is_authenticated(request), _is_local_owner(request)
    )


@router.post("/api/v1/providers/connect")
async def connect_provider(body: ConnectRequest, request: Request) -> dict[str, Any]:
    _require_authenticated(request)
    try:
        connection = await asyncio.to_thread(
            verify_connection, body.provider, body.api_key, body.base_url, body.model
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    await asyncio.to_thread(save_connection, connection)
    return {"connected": True, "connection": await asyncio.to_thread(connection_summary)}


@router.post("/api/v1/providers/setup/connect")
async def setup_connect(body: SetupConnectRequest, request: Request) -> dict[str, Any]:
    authenticated = _is_authenticated(request)
    local_owner = _is_local_owner(request)
    _require_setup_access(request)

    runtime = _runtime_spec(body.provider)
    if runtime is not None:
        base = (body.base_url or runtime["base_url"]).strip().rstrip("/")
        if not body.model or not body.model.strip():
            raise HTTPException(status_code=400, detail="Pick a model installed in that runtime")
        connection = {
            "provider": runtime["id"],
            "label": runtime["label"],
            "base_url": base,
            "model": body.model.strip(),
            "api_key": "local",
        }
        if local_owner:
            connection["local_consent"] = True
        await asyncio.to_thread(save_connection, connection)
        return {"connected": True, "connection": await asyncio.to_thread(connection_summary)}

    preset = PROVIDER_PRESETS.get(body.provider)
    if body.provider != "custom" and preset is None:
        raise HTTPException(status_code=400, detail=f"Unknown provider {body.provider!r}")

    api_key = (body.api_key or "").strip()
    if body.use_env:
        if preset is None:
            raise HTTPException(status_code=400, detail="Only built-in providers can use an environment key")
        key, _ = preset_api_key(preset)
        if not key:
            names = ", ".join(preset.get("env_vars", []))
            raise HTTPException(status_code=400, detail=f"None of {names} is set in the environment")
        api_key = key
    if not api_key:
        raise HTTPException(status_code=400, detail="Missing API key")

    try:
        connection = await asyncio.to_thread(
            verify_connection, body.provider, api_key, body.base_url, body.model
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if local_owner:
        connection["local_consent"] = True
    await asyncio.to_thread(save_connection, connection)
    return {"connected": True, "connection": await asyncio.to_thread(connection_summary)}


@router.get("/api/v1/providers/{provider_id}/models")
async def provider_models(provider_id: str, request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    if len(provider_id) > 64 or not provider_id.isascii():
        raise HTTPException(status_code=400, detail="Unknown provider")
    authenticated = _is_authenticated(request)
    try:
        return await asyncio.to_thread(list_provider_models, provider_id, authenticated)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/v1/providers/model")
async def select_provider_model(body: ModelSelectRequest, request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    authenticated = _is_authenticated(request)
    local_owner = _is_local_owner(request)
    active_ids = {
        provider.id
        for provider in await asyncio.to_thread(detect_text_providers, authenticated)
    }
    if body.provider not in PROVIDER_PRESETS and body.provider not in active_ids:
        raise HTTPException(status_code=404, detail=f"Unknown provider {body.provider!r}")
    try:
        await asyncio.to_thread(save_model_override, body.provider, body.model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    connection = await asyncio.to_thread(load_connection)
    if connection is not None and connection.get("provider") == body.provider:
        chosen = (body.model or "").strip()
        if chosen:
            connection["model"] = chosen
        elif body.provider in PROVIDER_PRESETS:
            connection["model"] = PROVIDER_PRESETS[body.provider]["model"]
        await asyncio.to_thread(save_connection, connection)
    else:
        stored = next(
            (item for item in await asyncio.to_thread(load_pool) if item.get("provider") == body.provider),
            None,
        )
        if stored is not None:
            chosen = (body.model or "").strip() or (
                PROVIDER_PRESETS[body.provider]["model"] if body.provider in PROVIDER_PRESETS else stored["model"]
            )
            await asyncio.to_thread(update_pool_model, body.provider, chosen)
    return await asyncio.to_thread(model_setup.build_setup_state, authenticated, local_owner)


@router.post("/api/v1/providers/setup/install")
async def setup_install(body: InstallRequest, request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    try:
        return await asyncio.to_thread(model_setup.start_install, body.model, body.runtime)
    except model_setup.SetupError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/api/v1/providers/setup/disconnect")
async def setup_disconnect(request: Request, body: DisconnectRequest | None = None) -> dict[str, Any]:
    target = body.provider if body is not None and body.provider else None
    if not _is_authenticated(request):
        pool = await asyncio.to_thread(load_pool)
        if target is not None:
            candidates = [item for item in pool if item.get("provider") == target]
        else:
            candidates = pool
        is_local = _is_local_owner(request) and any(
            item.get("local_consent") is True for item in candidates
        )
        if not is_local:
            raise HTTPException(
                status_code=401,
                detail="Authenticate with the owner API key before disconnecting an LLM provider",
            )
    removed = await asyncio.to_thread(clear_connection, target)
    return {
        "connected": False,
        "removed": removed,
        "connection": await asyncio.to_thread(connection_summary),
        "connections": await asyncio.to_thread(connection_pool_summary),
    }


@router.delete("/api/v1/providers/connect")
async def disconnect_provider(request: Request) -> dict[str, Any]:
    _require_authenticated(request)
    removed = await asyncio.to_thread(clear_connection)
    return {"connected": False, "removed": removed}


def _batch_connection(
    item: BatchKeyItem, local_owner: bool
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """Verify one batch key; returns (connection, label, error). Never echoes the key."""
    if _runtime_spec(item.provider) is not None:
        return None, None, "Local runtimes are detected automatically, not connected with a key"
    preset = PROVIDER_PRESETS.get(item.provider)
    if item.provider != "custom" and preset is None:
        return None, None, f"Unknown provider {item.provider!r}"
    label = str((preset or {}).get("label") or "Custom endpoint")
    api_key = (item.api_key or "").strip()
    try:
        if item.use_env:
            if preset is None:
                return None, label, "Only built-in providers can use an environment key"
            key, _ = preset_api_key(preset)
            if not key:
                names = ", ".join(preset.get("env_vars", []))
                return None, label, f"None of {names} is set in the environment"
            api_key = key
        if not api_key:
            return None, label, "Missing API key"
        connection = verify_connection(item.provider, api_key, item.base_url, item.model)
    except Exception as exc:
        return None, label, str(exc)
    if local_owner:
        connection["local_consent"] = True
    return connection, label, None


@router.post("/api/v1/providers/connect-batch")
async def connect_provider_batch(body: ConnectBatchRequest, request: Request) -> dict[str, Any]:
    """Verify and save several provider keys in one request (blank keys are omitted by the UI)."""
    _require_setup_access(request)
    local_owner = _is_local_owner(request)
    verified = await asyncio.gather(
        *(asyncio.to_thread(_batch_connection, item, local_owner) for item in body.keys)
    )
    results: list[dict[str, Any]] = []
    for item, (connection, label, error) in zip(body.keys, verified):
        if connection is None:
            results.append({"provider": item.provider, "label": label, "ok": False, "error": error})
            continue
        try:
            await asyncio.to_thread(save_connection, connection)
        except OSError as exc:
            results.append(
                {"provider": item.provider, "label": label, "ok": False, "error": f"Could not save: {exc}"}
            )
            continue
        results.append(
            {
                "provider": item.provider,
                "label": connection.get("label") or label,
                "ok": True,
                "model": connection.get("model"),
                "error": None,
            }
        )
    return {
        "results": results,
        "connections": await asyncio.to_thread(connection_pool_summary),
        "state": await asyncio.to_thread(
            model_setup.build_setup_state, _is_authenticated(request), local_owner
        ),
    }


async def _routing_state(authenticated: bool) -> dict[str, Any]:
    providers = await asyncio.to_thread(detect_text_providers, authenticated)
    return await asyncio.to_thread(model_router.describe, providers)


@router.get("/api/v1/providers/routing")
async def get_routing(request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    return await _routing_state(_is_authenticated(request))


@router.post("/api/v1/providers/routing")
async def set_routing(body: RouteRequest, request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    authenticated = _is_authenticated(request)
    provider = (body.provider or "").strip() or None
    if provider not in (None, "auto"):
        active_ids = {
            item.id for item in await asyncio.to_thread(detect_text_providers, authenticated)
        }
        known = provider is not None and (
            provider in PROVIDER_PRESETS or provider in active_ids or _runtime_spec(provider) is not None
        )
        if not known:
            raise HTTPException(status_code=400, detail=f"Unknown provider {provider!r}")
    model = (body.model or "").strip() or None
    if model is not None and not _valid_model_id(model):
        raise HTTPException(status_code=400, detail="That model id is not valid")
    try:
        await asyncio.to_thread(model_router.save_route, body.task, provider, model)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return await _routing_state(authenticated)


@router.post("/api/v1/providers/routing/plan")
async def plan_routing(body: SeriesPlanRequest, request: Request) -> dict[str, Any]:
    _require_setup_access(request)
    providers = await asyncio.to_thread(detect_text_providers, _is_authenticated(request))
    rows = await asyncio.to_thread(model_router.allocate_series, body.tasks, providers)
    return {"plan": rows}
