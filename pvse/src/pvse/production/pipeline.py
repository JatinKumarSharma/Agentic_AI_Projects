"""Production pipeline: idea -> script -> storyboard (SVG) -> VSDL -> Remotion MP4."""

from __future__ import annotations

import asyncio
import logging
import uuid
from pathlib import Path
from typing import Any

from pvse.production.design import PALETTES, design_scene_assets
from pvse.production.models import ProductionRequest
from pvse.production.model_router import select_for_task
from pvse.production.providers import detect_text_providers
from pvse.production.render import render_props
from pvse.production.scriptwriter import derive_title, generate_script
from pvse.production.store import ProductionStore, utc_now
from pvse.production.vsdl import build_vsdl, compile_to_props

logger = logging.getLogger(__name__)


class ProductionPipeline:
    def __init__(self, store: ProductionStore, data_dir: Path):
        self.store = store
        self.data_dir = data_dir
        self._tasks: set[asyncio.Task[Any]] = set()

    def recover_interrupted(self) -> int:
        return self.store.recover_interrupted()

    async def submit(self, request: ProductionRequest, *, authenticated: bool = False) -> dict[str, Any]:
        production_id = uuid.uuid4().hex[:12]
        now = utc_now()
        record = {
            "id": production_id,
            "title": derive_title(request.idea, request.title),
            "idea": request.idea,
            "duration_seconds": request.duration_seconds,
            "aspect": request.aspect,
            "style": request.style,
            "status": "queued",
            "stage": "script",
            "progress": 0,
            "error": None,
            "provider": None,
            "script_json": None,
            "scenes_json": None,
            "vsdl_json": None,
            "video_rel": None,
            "created_at": now,
            "updated_at": now,
        }
        self.store.create(record)
        task = asyncio.create_task(self._run(production_id, request, authenticated))
        self._tasks.add(task)
        task.add_done_callback(self._tasks.discard)
        return self.store.get(production_id)  # type: ignore[return-value]

    def workspace(self, production_id: str) -> Path:
        return self.data_dir / "productions" / production_id

    def preview_path(self, production_id: str, index: int) -> Path:
        return self.workspace(production_id) / "previews" / f"scene_{index + 1:02d}.svg"

    def video_path(self, record: dict[str, Any]) -> Path | None:
        rel = record.get("video_rel")
        return self.data_dir / rel if rel else None

    async def _run(self, production_id: str, request: ProductionRequest, authenticated: bool = False) -> None:
        try:
            self.store.update(production_id, status="running", stage="script", progress=3)

            providers = await asyncio.to_thread(detect_text_providers, authenticated)
            provider = await asyncio.to_thread(select_for_task, "script", providers) if providers else None
            script, provider_label = await asyncio.to_thread(generate_script, request, provider)
            scenes = [scene.model_dump() for scene in script.scenes]
            self.store.update(
                production_id,
                title=script.title,
                script_json=script.model_dump(),
                scenes_json=scenes,
                provider=provider_label,
                stage="storyboard",
                progress=20,
            )

            workspace = self.workspace(production_id)
            layouts: dict[int, dict[str, Any]] = {}
            total = len(script.scenes)
            for i, scene in enumerate(script.scenes):
                layouts[i] = await asyncio.to_thread(
                    design_scene_assets, scene, request.aspect, request.style, total, workspace
                )
                scenes[i]["preview_ready"] = True
                self.store.update(
                    production_id,
                    scenes_json=scenes,
                    progress=20 + int(28 * (i + 1) / total),
                )
                await asyncio.sleep(0)

            document, assets = await asyncio.to_thread(
                build_vsdl, production_id, script, request.aspect, layouts
            )
            self.store.update(production_id, vsdl_json=document, stage="render", progress=50)
            background = PALETTES.get(request.style, PALETTES["cinematic"])["bg_top"]
            props = compile_to_props(document, assets, background)

            last_progress = [50]

            async def on_progress(fraction: float, _stage: str) -> None:
                percent = 50 + int(48 * max(0.0, min(1.0, fraction)))
                if percent != last_progress[0]:
                    last_progress[0] = percent
                    self.store.update(production_id, progress=percent)

            output_path = self.data_dir / "outputs" / production_id / "video.mp4"
            await render_props(props, workspace, output_path, on_progress=on_progress)
            self.store.update(
                production_id,
                status="completed",
                stage="done",
                progress=100,
                video_rel=f"outputs/{production_id}/video.mp4",
                error=None,
            )
        except asyncio.CancelledError:
            self.store.update(production_id, status="failed", error="Production was cancelled")
            raise
        except Exception as exc:
            logger.exception("Production %s failed", production_id)
            self.store.update(production_id, status="failed", error=str(exc)[:800])
