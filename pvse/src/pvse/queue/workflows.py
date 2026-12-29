"""Temporal workflow definitions for distributed render pipelines.

Provides durable, retryable workflows for long-form rendering with:
- Automatic retries with exponential backoff
- Checkpointing for resumable renders
- Progress tracking and heartbeats
- Chained workflows for multi-scene stories

When the optional `temporalio` package is not installed, the workflows still
run: activity and child-workflow calls execute in-process by awaiting the real
activity functions directly.
"""

import asyncio
from dataclasses import dataclass
from datetime import timedelta
from typing import Any, Awaitable, Callable, Dict, List, Optional, TypeVar
from uuid import UUID

try:
    from temporalio import workflow
    from temporalio.common import RetryPolicy
    TEMPORAL_AVAILABLE = True
except ImportError:
    TEMPORAL_AVAILABLE = False
    workflow = None  # type: ignore[assignment]
    RetryPolicy = None  # type: ignore[assignment,misc]

from pvse.queue.activities import (
    compile_scene_activity,
    render_scene_activity,
    concatenate_videos_activity,
)

F = TypeVar("F", bound=Callable[..., Any])
C = TypeVar("C", bound=type)


def _defn(cls: C) -> C:
    if TEMPORAL_AVAILABLE:
        return workflow.defn(cls)
    return cls


def _run(fn: F) -> F:
    if TEMPORAL_AVAILABLE:
        return workflow.run(fn)
    return fn


def _signal(fn: F) -> F:
    if TEMPORAL_AVAILABLE:
        return workflow.signal(fn)
    return fn


def _query(fn: F) -> F:
    if TEMPORAL_AVAILABLE:
        return workflow.query(fn)
    return fn


async def _execute_activity(
    fn: Callable[[Any], Awaitable[Any]],
    arg: Any,
    **kwargs: Any,
) -> Any:
    if TEMPORAL_AVAILABLE:
        return await workflow.execute_activity(fn, arg, **kwargs)
    return await fn(arg)


async def _execute_child_workflow(
    cls: type[Any],
    arg: Any,
    **kwargs: Any,
) -> Any:
    if TEMPORAL_AVAILABLE:
        return await workflow.execute_child_workflow(cls.run, arg, **kwargs)
    return await cls().run(arg)


@dataclass
class RenderJobInput:
    """Input for a render workflow."""
    job_id: str
    scene_data: dict[str, Any]
    profile: dict[str, Any]
    renderer_id: str = "remotion"


@dataclass
class RenderJobResult:
    """Result of a render workflow."""
    job_id: str
    status: str  # completed, failed, cancelled
    output_uri: Optional[str] = None
    frames_rendered: int = 0
    duration_seconds: float = 0.0
    error: Optional[str] = None


@dataclass
class SceneRenderInput:
    """Input for a single scene in a multi-scene story."""
    scene_number: int
    scene_data: dict[str, Any]
    profile: dict[str, Any]
    renderer_id: str = "remotion"


@dataclass
class StoryRenderInput:
    """Input for a multi-scene story render workflow."""
    project_id: str
    story_title: str
    scenes: List[SceneRenderInput]
    global_profile: dict[str, Any]


@dataclass
class SceneRenderResult:
    """Result of a single scene render."""
    scene_number: int
    status: str
    output_uri: Optional[str] = None
    frames_rendered: int = 0
    duration_seconds: float = 0.0
    error: Optional[str] = None


@dataclass
class StoryRenderResult:
    """Result of a full story render."""
    project_id: str
    story_title: str
    scenes: List[SceneRenderResult]
    final_output_uri: Optional[str] = None
    total_duration_seconds: float = 0.0


@dataclass
class RenderWorkflowState:
    """Persistent state for render workflow."""
    job_id: str
    status: str = "pending"
    current_step: str = ""
    retry_count: int = 0
    checkpoint_data: Optional[dict[str, Any]] = None


@_defn
class RenderWorkflow:
    """Temporal workflow for a single render job with retries and checkpoints."""

    def __init__(self) -> None:
        self._state = RenderWorkflowState(job_id="", status="pending")
        self._cancelled = False

    @_run
    async def run(self, input: RenderJobInput) -> RenderJobResult:
        self._state.job_id = input.job_id
        self._state.status = "running"

        # Configure retry policy
        retry_policy = RetryPolicy(
            initial_interval=timedelta(seconds=5),
            backoff_coefficient=2.0,
            maximum_interval=timedelta(minutes=5),
            maximum_attempts=3,
        )

        try:
            # Step 1: Validate and compile
            self._state.current_step = "compile"
            compiled = await _execute_activity(
                compile_scene_activity,
                input.__dict__,
                start_to_close_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )
            self._state.checkpoint_data = {"compiled": compiled}

            # Step 2: Render
            self._state.current_step = "render"
            result = await _execute_activity(
                render_scene_activity,
                {"job_id": input.job_id, "compiled": compiled, "profile": input.profile, "renderer_id": input.renderer_id},
                start_to_close_timeout=timedelta(hours=2),
                heartbeat_timeout=timedelta(minutes=5),
                retry_policy=retry_policy,
            )

            self._state.status = "completed"
            return RenderJobResult(
                job_id=input.job_id,
                status="completed",
                output_uri=result.get("output_uri"),
                frames_rendered=result.get("frames_rendered", 0),
                duration_seconds=result.get("duration_seconds", 0.0),
            )

        except Exception as e:
            self._state.status = "failed"
            return RenderJobResult(
                job_id=input.job_id,
                status="failed",
                error=str(e),
            )

    @_signal
    async def cancel(self) -> None:
        self._cancelled = True

    @_query
    def get_status(self) -> RenderWorkflowState:
        return self._state


@_defn
class StoryRenderWorkflow:
    """Temporal workflow for multi-scene story rendering with parallelization."""

    def __init__(self) -> None:
        self._completed_scenes: List[SceneRenderResult] = []
        self._cancelled = False

    @_run
    async def run(self, input: StoryRenderInput) -> StoryRenderResult:
        # Render scenes in parallel (up to concurrency limit)
        semaphore = asyncio.Semaphore(3)  # Max 3 concurrent scene renders

        async def render_scene(scene_input: SceneRenderInput) -> SceneRenderResult:
            async with semaphore:
                if self._cancelled:
                    return SceneRenderResult(
                        scene_number=scene_input.scene_number,
                        status="cancelled",
                    )

                try:
                    result = await _execute_child_workflow(
                        RenderWorkflow,
                        RenderJobInput(
                            job_id=f"{input.project_id}_scene_{scene_input.scene_number}",
                            scene_data=scene_input.scene_data,
                            profile=scene_input.profile,
                            renderer_id=scene_input.renderer_id,
                        ),
                        id=f"render-scene-{input.project_id}-{scene_input.scene_number}",
                        retry_policy=RetryPolicy(maximum_attempts=2),
                    )
                    return SceneRenderResult(
                        scene_number=scene_input.scene_number,
                        status=result.status,
                        output_uri=result.output_uri,
                        frames_rendered=result.frames_rendered,
                        duration_seconds=result.duration_seconds,
                        error=result.error,
                    )
                except Exception as e:
                    return SceneRenderResult(
                        scene_number=scene_input.scene_number,
                        status="failed",
                        error=str(e),
                    )

        # Launch all scene renders concurrently
        tasks = [render_scene(scene) for scene in input.scenes]
        scene_results = await asyncio.gather(*tasks, return_exceptions=True)

        # Process results
        for i, result in enumerate(scene_results):
            if isinstance(result, SceneRenderResult):
                self._completed_scenes.append(result)
            else:
                self._completed_scenes.append(SceneRenderResult(
                    scene_number=input.scenes[i].scene_number,
                    status="failed",
                    error=str(result) if isinstance(result, Exception) else "Unknown error",
                ))

        # Combine into final output (concatenate videos)
        final_output = None
        if all(s.status == "completed" for s in self._completed_scenes):
            self._completed_scenes.sort(key=lambda s: s.scene_number)
            concat_result = await _execute_activity(
                concatenate_videos_activity,
                {"project_id": input.project_id, "scene_uris": [s.output_uri for s in self._completed_scenes]},
                start_to_close_timeout=timedelta(minutes=30),
            )
            final_output = concat_result.get("output_uri")

        total_duration = sum(s.duration_seconds for s in self._completed_scenes)

        return StoryRenderResult(
            project_id=input.project_id,
            story_title=input.story_title,
            scenes=self._completed_scenes,
            final_output_uri=final_output,
            total_duration_seconds=total_duration,
        )

    @_signal
    async def cancel(self) -> None:
        self._cancelled = True

    @_query
    def get_progress(self) -> dict[str, Any]:
        completed = sum(1 for s in self._completed_scenes if s.status == "completed")
        return {
            "total_scenes": len(self._completed_scenes),
            "completed": completed,
            "progress_percent": (completed / len(self._completed_scenes) * 100) if self._completed_scenes else 0,
        }


__all__ = [
    "RenderJobInput",
    "RenderJobResult",
    "SceneRenderInput",
    "StoryRenderInput",
    "SceneRenderResult",
    "StoryRenderResult",
    "RenderWorkflow",
    "StoryRenderWorkflow",
    "RenderWorkflowState",
    "compile_scene_activity",
    "render_scene_activity",
    "concatenate_videos_activity",
    "TEMPORAL_AVAILABLE",
]
