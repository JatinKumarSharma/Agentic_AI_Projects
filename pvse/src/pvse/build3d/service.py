"""Building Studio service: stores plans, stills and render jobs under data/build3d."""

from __future__ import annotations

import json
import os
import shutil
import uuid
from pathlib import Path
from typing import Any

from pvse import paths
from pvse.build3d.geometry import RenderJob, render_stage_stills
from pvse.build3d.models import RESOLUTIONS, BuildingBrief, ConstructionPlan
from pvse.build3d.planner import build_plan, check_plan, plan_preview_svg


def build3d_root() -> Path:
    return paths.data_root() / "build3d"


def _render_size(brief: BuildingBrief) -> tuple[int, int]:
    if brief.resolution == "custom":
        if brief.width is None or brief.height is None:
            raise ValueError("Custom resolution needs both width and height")
        return brief.width, brief.height
    return RESOLUTIONS[brief.resolution]


class BuildStore:
    def __init__(self, root: Path | None = None):
        self.root = root or build3d_root()
        self.jobs: dict[str, RenderJob] = {}

    def project_dir(self, project_id: str) -> Path:
        if not project_id or any(ch not in "0123456789abcdef" for ch in project_id):
            raise ValueError("Invalid project id")
        return self.root / project_id

    def save_plan(self, plan: ConstructionPlan) -> str:
        project_id = uuid.uuid4().hex[:12]
        directory = self.project_dir(project_id)
        directory.mkdir(parents=True, exist_ok=True)
        (directory / "plan.json").write_text(plan.model_dump_json(indent=2), encoding="utf-8")
        (directory / "preview.svg").write_text(plan_preview_svg(plan), encoding="utf-8")
        return project_id

    def get_plan(self, project_id: str) -> ConstructionPlan:
        path = self.project_dir(project_id) / "plan.json"
        if not path.exists():
            raise FileNotFoundError(project_id)
        return ConstructionPlan.model_validate_json(path.read_text(encoding="utf-8"))

    def create(self, brief: BuildingBrief, title: str | None = None) -> tuple[str, ConstructionPlan]:
        plan = build_plan(brief, title)
        issues = check_plan(plan)
        errors = [issue for issue in issues if issue.severity == "error"]
        if errors:
            raise ValueError("; ".join(issue.message for issue in errors))
        project_id = self.save_plan(plan)
        return project_id, plan

    def render_stills(
        self, project_id: str, width: int | None = None, height: int | None = None
    ) -> list[str]:
        plan = self.get_plan(project_id)
        default_width, default_height = _render_size(plan.brief)
        return render_stage_stills(
            plan,
            self.project_dir(project_id) / "stills",
            width or default_width,
            height or default_height,
        )

    def start_render(self, project_id: str, width: int | None = None, height: int | None = None) -> RenderJob:
        plan = self.get_plan(project_id)
        default_width, default_height = _render_size(plan.brief)
        width = width or default_width
        height = height or default_height
        directory = self.project_dir(project_id)
        directory.mkdir(parents=True, exist_ok=True)
        job = RenderJob(
            job_id=project_id,
            plan=plan,
            out_path=directory / "build.mp4",
            width=width,
            height=height,
        )
        self.jobs[project_id] = job
        job.start()
        return job

    def get_job(self, project_id: str) -> RenderJob | None:
        return self.jobs.get(project_id)

    def delete_project(self, project_id: str) -> bool:
        job = self.jobs.get(project_id)
        if job is not None and job.status in ("queued", "rendering"):
            raise RuntimeError("Render is still running; cancel it before deleting the project")
        directory = self.project_dir(project_id)
        if not (directory / "plan.json").exists():
            return False
        shutil.rmtree(directory, ignore_errors=True)
        self.jobs.pop(project_id, None)
        return not directory.exists()

    def list_projects(self) -> list[dict[str, Any]]:
        if not self.root.exists():
            return []
        items: list[dict[str, Any]] = []
        for directory in sorted(self.root.iterdir(), key=lambda p: p.stat().st_mtime, reverse=True):
            plan_path = directory / "plan.json"
            if not plan_path.exists():
                continue
            try:
                plan = ConstructionPlan.model_validate_json(plan_path.read_text(encoding="utf-8"))
            except ValueError:
                continue
            items.append(
                {
                    "id": directory.name,
                    "title": plan.title,
                    "floors": plan.brief.floors,
                    "duration_frames": plan.duration_frames,
                    "stages": len(plan.stages),
                    "elements": len(plan.elements),
                    "has_video": (directory / "build.mp4").exists(),
                }
            )
        return items


_default_store: BuildStore | None = None


def get_store() -> BuildStore:
    global _default_store
    if _default_store is None:
        _default_store = BuildStore()
    return _default_store


def reset_store() -> None:
    global _default_store
    _default_store = None
