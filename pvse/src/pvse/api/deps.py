"""Dependency injection for FastAPI endpoints.

Provides database sessions, settings, and other shared dependencies.
"""

from functools import lru_cache
from pathlib import Path
from uuid import UUID

from fastapi import Depends

from pvse.config import Settings, get_settings
from pvse.core.approval_service import ApprovalService
from pvse.core.asset_service import AssetService
from pvse.core.project_service import ProjectService
from pvse.core.render_service import RenderService
from pvse.core.scene_service import SceneService
from pvse.domain.cache.content_cache import ContentCache
from pvse.domain.vsdl.validator import VsdlValidator
from pvse.renderer.registry import RendererRegistry, create_default_registry
from pvse.storage.repositories.approval_repository import ApprovalRepository
from pvse.storage.repositories.asset_file_repository import AssetFileRepository
from pvse.storage.repositories.asset_repository import AssetRepository
from pvse.storage.repositories.asset_version_repository import AssetVersionRepository
from pvse.storage.repositories.project_repository import ProjectRepository
from pvse.storage.repositories.render_job_repository import RenderJobRepository
from pvse.storage.repositories.scene_repository import SceneRepository
from pvse.storage.repositories.sequence_repository import SequenceRepository
from pvse.storage.repositories.shot_repository import ShotRepository

# Single-user local mode: projects created without an explicit owner belong here.
LOCAL_OWNER_ID = UUID("00000000-0000-0000-0000-000000000000")

_SCHEMA_PATH = Path(__file__).resolve().parents[3] / "schemas" / "vsdl" / "scene-1.0.0.json"


def get_project_repository() -> ProjectRepository:
    return ProjectRepository()


def get_sequence_repository() -> SequenceRepository:
    return SequenceRepository()


def get_scene_repository() -> SceneRepository:
    return SceneRepository()


def get_shot_repository() -> ShotRepository:
    return ShotRepository()


def get_asset_repository() -> AssetRepository:
    return AssetRepository()


def get_asset_version_repository() -> AssetVersionRepository:
    return AssetVersionRepository()


def get_asset_file_repository() -> AssetFileRepository:
    return AssetFileRepository()


def get_render_job_repository() -> RenderJobRepository:
    return RenderJobRepository()


def get_approval_repository() -> ApprovalRepository:
    return ApprovalRepository()


def get_project_service(
    repository: ProjectRepository = Depends(get_project_repository),
) -> ProjectService:
    return ProjectService(repository)


def get_scene_service(
    scenes: SceneRepository = Depends(get_scene_repository),
    shots: ShotRepository = Depends(get_shot_repository),
) -> SceneService:
    return SceneService(scenes, shots, VsdlValidator(schema_path=_SCHEMA_PATH))


def get_asset_service(
    assets: AssetRepository = Depends(get_asset_repository),
    versions: AssetVersionRepository = Depends(get_asset_version_repository),
) -> AssetService:
    return AssetService(assets, versions)


def get_content_cache(
    jobs: RenderJobRepository = Depends(get_render_job_repository),
) -> ContentCache:
    return ContentCache(jobs)


@lru_cache(maxsize=1)
def get_renderer_registry() -> RendererRegistry:
    return create_default_registry()


def get_render_service(
    jobs: RenderJobRepository = Depends(get_render_job_repository),
    cache: ContentCache = Depends(get_content_cache),
) -> RenderService:
    return RenderService(jobs, cache, get_renderer_registry())


def get_approval_service(
    repository: ApprovalRepository = Depends(get_approval_repository),
) -> ApprovalService:
    return ApprovalService(repository)


__all__ = [
    "get_settings",
    "Settings",
    "LOCAL_OWNER_ID",
    "get_project_repository",
    "get_sequence_repository",
    "get_scene_repository",
    "get_shot_repository",
    "get_asset_repository",
    "get_asset_version_repository",
    "get_asset_file_repository",
    "get_render_job_repository",
    "get_approval_repository",
    "get_project_service",
    "get_scene_service",
    "get_asset_service",
    "get_content_cache",
    "get_renderer_registry",
    "get_render_service",
    "get_approval_service",
]
