"""Code Generation from VSDL Schema - Generates Python, TypeScript, Go, CLI, OpenAPI."""

import asyncio
import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set
from typing import Union
import textwrap

from pvse.domain.vsdl.validator import VsdlValidator


@dataclass
class CodegenConfig:
    schema_path: Path
    output_dir: Path
    languages: List[str] = field(default_factory=lambda: ["python", "typescript", "go"])
    generate_cli: bool = True
    generate_openapi: bool = True
    generate_validators: bool = True
    package_name: str = "pvse"
    module_name: str = "pvse"
    namespace: str = "pvse"


class CodeGenerator:
    """Generates code from VSDL JSON Schema."""
    
    def __init__(self, config: CodegenConfig):
        self.config = config
        self.schema: Dict[str, Any] = {}
        self.validator = VsdlValidator()
        
    async def load_schema(self) -> None:
        with open(self.config.schema_path) as f:
            self.schema = json.load(f)
        # Don't validate the schema itself as a VSDL document
        # The schema IS the JSON Schema, not a VSDL document
    
    async def generate_all(self) -> None:
        """Generate all configured outputs."""
        await self.load_schema()
        
        self.config.output_dir.mkdir(parents=True, exist_ok=True)
        
        if "python" in self.config.languages:
            await self._generate_python()
        
        if "typescript" in self.config.languages:
            await self._generate_typescript()
        
        if "go" in self.config.languages:
            await self._generate_go()
        
        if self.config.generate_openapi:
            await self._generate_openapi()
        
        if self.config.generate_cli:
            await self._generate_python_cli()
        
        # Generate index files
        await self._generate_index_files()
    
    def _get_type_mapping(self) -> Dict[str, Dict[str, str]]:
        """Map JSON Schema types to language types."""
        return {
            "string": {"python": "str", "typescript": "string", "go": "string"},
            "integer": {"python": "int", "typescript": "number", "go": "int"},
            "number": {"python": "float", "typescript": "number", "go": "float64"},
            "boolean": {"python": "bool", "typescript": "boolean", "go": "bool"},
            "array": {"python": "List", "typescript": "Array", "go": "[]"},
            "object": {"python": "Dict", "typescript": "Record", "go": "map"},
        }
    
    def _json_type_to_python(self, prop: Dict[str, Any], required: bool = True) -> str:
        """Convert JSON Schema property to Python type annotation."""
        type_map = self._get_type_mapping()
        json_type = prop.get("type", "string")
        
        if json_type == "array":
            items = prop.get("items", {})
            item_type = self._json_type_to_python(items, required=True)
            return f"List[{item_type}]"
        elif json_type == "object":
            if "properties" in prop:
                # Inline object - would need nested class
                return "Dict[str, Any]"
            return "Dict[str, Any]"
        elif json_type == "string":
            if prop.get("format") == "uuid":
                return "UUID"
            elif prop.get("format") == "date-time":
                return "datetime"
            return "str"
        elif json_type == "integer":
            return "int"
        elif json_type == "number":
            return "float"
        elif json_type == "boolean":
            return "bool"
        else:
            return "Any"
    
    def _json_type_to_ts(self, prop: Dict[str, Any]) -> str:
        """Convert JSON Schema property to TypeScript type."""
        json_type = prop.get("type", "string")
        
        if json_type == "array":
            items = prop.get("items", {})
            item_type = self._json_type_to_ts(items)
            return f"{item_type}[]"
        elif json_type == "object":
            if "properties" in prop:
                return "{ }"  # Would need interface
            return "Record<string, any>"
        elif json_type == "string":
            if prop.get("format") == "uuid":
                return "string"
            elif prop.get("format") == "date-time":
                return "Date"
            return "string"
        elif json_type == "integer":
            return "number"
        elif json_type == "number":
            return "number"
        elif json_type == "boolean":
            return "boolean"
        else:
            return "any"
    
    def _json_type_to_go(self, prop: Dict[str, Any]) -> str:
        """Convert JSON Schema property to Go type."""
        json_type = prop.get("type", "string")
        
        if json_type == "array":
            items = prop.get("items", {})
            item_type = self._json_type_to_go(items)
            return f"[]{item_type}"
        elif json_type == "object":
            return "map[string]interface{}"
        elif json_type == "string":
            if prop.get("format") == "uuid":
                return "string"
            elif prop.get("format") == "date-time":
                return "time.Time"
            return "string"
        elif json_type == "integer":
            return "int"
        elif json_type == "number":
            return "float64"
        elif json_type == "boolean":
            return "bool"
        else:
            return "interface{}"
    
    async def _generate_python(self) -> None:
        """Generate Python models and validators."""
        py_dir = self.config.output_dir / "python" / self.config.package_name / "generated"
        py_dir.mkdir(parents=True, exist_ok=True)
        
        # Generate models.py
        models_content = self._generate_python_models()
        (py_dir / "models.py").write_text(models_content)
        
        # Generate validators.py
        validators_content = self._generate_python_validators()
        (py_dir / "validators.py").write_text(validators_content)
        
        # Generate client.py
        client_content = await self._generate_python_client()
        (py_dir / "client.py").write_text(client_content)
        
        # Generate cli.py
        if self.config.generate_cli:
            cli_content = await self._generate_python_cli()
            (py_dir / "cli.py").write_text(cli_content)
        
        # __init__.py
        init_content = self._generate_python_init()
        (py_dir / "__init__.py").write_text(init_content)
        
        # pyproject.toml for generated package
        pyproject = self._generate_pyproject_toml()
        (self.config.output_dir / "python" / "pyproject.toml").write_text(pyproject)
    
    def _generate_python_models(self) -> str:
        """Generate Pydantic models from schema definitions."""
        lines = [
            '"""Generated Pydantic models from VSDL Schema."""',
            "",
            "from datetime import datetime",
            "from typing import Any, Dict, List, Optional, Union",
            "from uuid import UUID",
            "from pydantic import BaseModel, Field, validator",
            "from enum import Enum",
            "",
        ]
        
        defs = self.schema.get("$defs", {})
        for name, defn in defs.items():
            class_name = self._to_pascal_case(name)
            lines.append(f"class {class_name}(BaseModel):")
            
            properties = defn.get("properties", {})
            required = set(defn.get("required", []))
            
            for prop_name, prop in properties.items():
                field_name = self._to_snake_case(prop_name)
                py_type = self._json_type_to_python(prop)
                is_required = prop_name in required
                
                if not is_required:
                    py_type = f"Optional[{py_type}]"
                    default = " = None"
                else:
                    default = ""
                
                # Add field metadata
                field_args = []
                if "description" in prop:
                    field_args.append(f'description="{prop["description"]}"')
                if "default" in prop:
                    field_args.append(f'default={json.dumps(prop["default"])}')
                
                field_str = f"Field({', '.join(field_args)})" if field_args else "Field()"
                lines.append(f"    {field_name}: {py_type}{default} = {field_str}")
            
            # Add validators for enums, patterns, etc.
            for prop_name, prop in properties.items():
                if "enum" in prop:
                    field_name = self._to_snake_case(prop_name)
                    enum_values = prop["enum"]
                    lines.append(f"")
                    lines.append(f"    @validator('{field_name}')")
                    lines.append(f"    def validate_{field_name}(cls, v):")
                    lines.append(f"        if v not in {enum_values}:")
                    lines.append(f'            raise ValueError(f"{{v}} not in {enum_values}")')
                    lines.append(f"        return v")
            
            lines.append("")
        
        return "\n".join(lines)
    
    def _generate_python_validators(self) -> str:
        """Generate fast validators with error codes."""
        return '''"""Fast VSDL validators with error codes."""

from typing import Any, Dict, List, Tuple
from pvse.generated.models import *

# Error codes matching VSDL schema validation
ERROR_CODES = {
    "SV-001": "Missing required field",
    "SV-002": "Invalid type",
    "SV-003": "Value not in enum",
    "SV-004": "String too short",
    "SV-005": "String too long",
    "SV-006": "Number too small",
    "SV-007": "Number too large",
    "SV-008": "Invalid UUID format",
    "SV-009": "Invalid datetime format",
    "SV-010": "Array too short",
    "SV-011": "Array too long",
    "SV-012": "Missing required property",
    "SV-013": "Additional properties not allowed",
    "SV-014": "Invalid regex pattern",
    "SV-015": "Invalid email format",
    "SV-016": "Invalid URL format",
    "SV-017": "Invalid IP address",
    "SV-018": "Invalid color format",
    "SV-019": "Invalid duration",
    "SV-020": "Invalid frame rate",
}

def validate_vsdl(document: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Validate VSDL document against schema."""
    errors = []
    
    # Check required top-level fields
    required = ["schema_version", "project_id", "scene_id", "canvas", "duration_frames", "shots"]
    for field in required:
        if field not in document:
            errors.append({
                "code": "SV-012",
                "message": f"Missing required field: {field}",
                "path": field,
            })
    
    # Validate canvas
    if "canvas" in document:
        canvas = document["canvas"]
        required_canvas = ["width", "height", "frame_rate"]
        for field in required_canvas:
            if field not in canvas:
                errors.append({
                    "code": "SV-012",
                    "message": f"Canvas missing required field: {field}",
                    "path": f"canvas.{field}",
                })
    
    # Validate shots
    if "shots" in document:
        for i, shot in enumerate(document["shots"]):
            shot_path = f"shots[{i}]"
            required_shot = ["shot_id", "start_frame", "end_frame", "camera", "layers"]
            for field in required_shot:
                if field not in shot:
                    errors.append({
                        "code": "SV-012",
                        "message": f"Shot missing required field: {field}",
                        "path": f"{shot_path}.{field}",
                    })
            
            # Validate layers
            if "layers" in shot:
                for j, layer in enumerate(shot["layers"]):
                    layer_path = f"{shot_path}.layers[{j}]"
                    if "layer_id" not in layer:
                        errors.append({
                            "code": "SV-012",
                            "message": "Layer missing layer_id",
                            "path": layer_path,
                        })
                    if "asset_ref" not in layer:
                        errors.append({
                            "code": "SV-012",
                            "message": "Layer missing asset_ref",
                            "path": layer_path,
                        })
    
    return len(errors) == 0, errors


def validate_vsdl_fast(document: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Fast path validation using Pydantic models."""
    from pvse.generated.models import SceneDocument
    try:
        SceneDocument(**document)
        return True, []
    except Exception as e:
        return False, [{"code": "SV-001", "message": str(e), "path": "root"}]
'''
    
    async def _generate_python_client(self) -> str:
        return '''"""Auto-generated async client for PVSE API."""

import asyncio
from typing import Any, Dict, List, Optional
from uuid import UUID
import httpx
from pydantic import BaseModel

from pvse.generated.models import *

class PVSEClient:
    """Async client for PVSE API."""
    
    def __init__(self, base_url: str = "http://localhost:8000", api_key: str = ""):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            headers={"Authorization": f"Bearer {api_key}"} if api_key else {},
            timeout=30.0,
        )
    
    async def __aenter__(self):
        return self
    
    async def __aexit__(self, *args):
        await self._client.aclose()
    
    # Projects
    async def create_project(self, name: str, slug: str, description: str = "") -> Project:
        response = await self._client.post("/api/v1/projects", json={
            "name": name,
            "slug": slug,
            "description": description,
        })
        return Project(**response.json())
    
    async def get_project(self, project_id: UUID) -> Project:
        response = await self._client.get(f"/api/v1/projects/{project_id}")
        return Project(**response.json())
    
    async def list_projects(self, skip: int = 0, limit: int = 100) -> List[Project]:
        response = await self._client.get("/api/v1/projects", params={"skip": skip, "limit": limit})
        return [Project(**p) for p in response.json()]
    
    # Scenes
    async def create_scene(self, project_id: UUID, scene_data: Dict) -> Scene:
        response = await self._client.post(f"/api/v1/projects/{project_id}/scenes", json=scene_data)
        return Scene(**response.json())
    
    async def get_scene(self, scene_id: UUID) -> Scene:
        response = await self._client.get(f"/api/v1/scenes/{scene_id}")
        return Scene(**response.json())
    
    # Render Jobs
    async def submit_render(self, job: RenderJobRequest) -> RenderJob:
        response = await self._client.post("/api/v1/render-jobs", json=job.dict())
        return RenderJob(**response.json())
    
    async def get_render_status(self, job_id: UUID) -> RenderJob:
        response = await self._client.get(f"/api/v1/render-jobs/{job_id}")
        return RenderJob(**response.json())
    
    async def wait_for_render(self, job_id: UUID, timeout: float = 3600) -> RenderJob:
        """Wait for render to complete."""
        while True:
            job = await self.get_render_status(job_id)
            if job.status in ("completed", "failed", "cancelled"):
                return job
            await asyncio.sleep(5)
    
    # Assets
    async def upload_asset(self, project_id: UUID, file_path: str, asset_type: str) -> Asset:
        with open(file_path, "rb") as f:
            files = {"file": (Path(file_path).name, f, "application/octet-stream")}
            response = await self._client.post(
                f"/api/v1/projects/{project_id}/assets",
                data={"asset_type": asset_type},
                files=files,
            )
        return Asset(**response.json())
    
    async def close(self):
        await self._client.aclose()
'''

    async def _generate_python_cli(self) -> str:
        return '''"""PVSE CLI - Auto-generated from VSDL Schema."""

import typer
from typing import Optional, List
from pathlib import Path
from uuid import UUID

from pvse.generated.client import PVSEClient
from pvse.generated.models import *

app = typer.Typer(name="pvse", help="PVSE CLI - Generated from VSDL Schema")

# Projects
@app.command()
def create_project(
    name: str,
    slug: str,
    description: str = "",
    base_url: str = "http://localhost:8000",
    api_key: str = "",
):
    """Create a new project."""
    async def _create():
        async with PVSEClient(base_url, api_key) as client:
            project = await client.create_project(name, slug, description)
            typer.echo(f"Created project: {project.project_id}")
    
    asyncio.run(_create())

@app.command()
def list_projects(
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    skip: int = 0,
    limit: int = 100,
):
    """List projects."""
    async def _list():
        async with PVSEClient(base_url, api_key) as client:
            projects = await client.list_projects(skip, limit)
            for p in projects:
                typer.echo(f"{p.project_id} | {p.name} | {p.slug}")
    
    asyncio.run(_list())

# Scenes
@app.command()
def create_scene(
    project_id: UUID,
    title: str,
    duration_frames: int,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
):
    """Create a scene."""
    async def _create():
        async with PVSEClient(base_url, api_key) as client:
            scene = await client.create_scene(project_id, {
                "title": title,
                "duration_frames": duration_frames,
            })
            typer.echo(f"Created scene: {scene.scene_id}")
    
    asyncio.run(_create())

# Render Jobs
@app.command()
def submit_render(
    scene_id: UUID,
    renderer: str = "remotion",
    profile: str = "preview",
    base_url: str = "http://localhost:8000",
    api_key: str = "",
):
    """Submit a render job."""
    async def _submit():
        async with PVSEClient(base_url, api_key) as client:
            job = await client.submit_render(RenderJobRequest(
                scene_id=scene_id,
                renderer_id=renderer,
                profile_name=profile,
            ))
            typer.echo(f"Submitted render job: {job.job_id}")
    
    asyncio.run(_submit())

@app.command()
def wait_render(
    job_id: UUID,
    base_url: str = "http://localhost:8000",
    api_key: str = "",
    timeout: int = 3600,
):
    """Wait for render to complete."""
    async def _wait():
        async with PVSEClient(base_url, api_key) as client:
            job = await client.wait_for_render(job_id, timeout)
            typer.echo(f"Render {job.status}: {job.output_uri}")
    
    asyncio.run(_wait())

if __name__ == "__main__":
    app()
'''
    
    def _generate_python_init(self) -> str:
        return '''"""PVSE Generated Package - Auto-generated from VSDL Schema."""

from pvse.generated.models import *
from pvse.generated.validators import validate_vsdl, validate_vsdl_fast
from pvse.generated.client import PVSEClient

__all__ = [
    "PVSEClient",
    "validate_vsdl",
    "validate_vsdl_fast",
]
'''
    
    def _generate_pyproject_toml(self) -> str:
        return f'''[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "{self.config.package_name}-generated"
version = "0.1.0"
description = "Auto-generated PVSE models and client from VSDL Schema"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
    "pydantic>=2.0",
    "httpx>=0.25",
    "typing-extensions>=4.0",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "black>=23.0",
    "ruff>=0.1",
]

[tool.setuptools.packages.find]
where = ["."]
include = ["pvse*"]

[tool.black]
line-length = 100
target-version = ["py310"]

[tool.ruff]
line-length = 100
target-version = "py310"
'''
    
    async def _generate_typescript(self) -> None:
        """Generate TypeScript types and client."""
        ts_dir = self.config.output_dir / "typescript" / self.config.package_name
        ts_dir.mkdir(parents=True, exist_ok=True)
        
        # types.ts
        types_content = self._generate_ts_types()
        (ts_dir / "types.ts").write_text(types_content)
        
        # client.ts
        client_content = self._generate_ts_client()
        (ts_dir / "client.ts").write_text(client_content)
        
        # hooks.ts (React Query)
        hooks_content = self._generate_ts_hooks()
        (ts_dir / "hooks.ts").write_text(hooks_content)
        
        # package.json
        pkg_content = self._generate_ts_package_json()
        (self.config.output_dir / "typescript" / "package.json").write_text(pkg_content)
        
        # tsconfig.json
        tsconfig = self._generate_tsconfig()
        (self.config.output_dir / "typescript" / "tsconfig.json").write_text(tsconfig)
    
    def _generate_ts_types(self) -> str:
        lines = [
            "// Generated TypeScript types from VSDL Schema",
            "",
            "export interface SceneDocument {",
            "  schema_version: string;",
            "  project_id: string;",
            "  sequence_id?: string;",
            "  scene_id: string;",
            "  canvas: Canvas;",
            "  duration_frames: number;",
            "  shots: Shot[];",
            "  audio_cues?: AudioCue[];",
            "  constraints?: Constraint[];",
            "  metadata?: SceneMetadata;",
            "}",
            "",
        ]
        
        defs = self.schema.get("$defs", {})
        for name, defn in defs.items():
            interface_name = self._to_pascal_case(name)
            lines.append(f"export interface {interface_name} {{")
            
            properties = defn.get("properties", {})
            required = set(defn.get("required", []))
            
            for prop_name, prop in properties.items():
                ts_type = self._json_type_to_ts(prop)
                is_required = prop_name in required
                optional = "" if is_required else "?"
                
                # Add JSDoc
                if "description" in prop:
                    lines.append(f"  /** {prop['description']} */")
                
                lines.append(f"  {prop_name}{optional}: {ts_type};")
            
            lines.append("}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _generate_ts_client(self) -> str:
        return '''// Generated TypeScript client for PVSE API
import axios, { AxiosInstance, AxiosRequestConfig } from 'axios';
import {
  SceneDocument, Scene, Shot, Project, RenderJob,
  Asset, AssetVersion, RenderJobRequest, RenderProfile
} from './types';

export interface PVSEClientConfig {
  baseUrl: string;
  apiKey?: string;
  timeout?: number;
}

export class PVSEClient {
  private client: AxiosInstance;

  constructor(config: PVSEClientConfig) {
    this.client = axios.create({
      baseURL: config.baseUrl,
      headers: {
        'Authorization': config.apiKey ? `Bearer ${config.apiKey}` : '',
        'Content-Type': 'application/json',
      },
      timeout: config.timeout || 30000,
    });
  }

  // Projects
  async createProject(name: string, slug: string, description?: string): Promise<Project> {
    const res = await this.client.post('/api/v1/projects', { name, slug, description });
    return res.data;
  }

  async getProject(id: string): Promise<Project> {
    const res = await this.client.get(`/api/v1/projects/${id}`);
    return res.data;
  }

  async listProjects(skip = 0, limit = 100): Promise<Project[]> {
    const res = await this.client.get('/api/v1/projects', { params: { skip, limit } });
    return res.data;
  }

  // Scenes
  async createScene(projectId: string, data: Partial<Scene>): Promise<Scene> {
    const res = await this.client.post(`/api/v1/projects/${projectId}/scenes`, data);
    return res.data;
  }

  async getScene(id: string): Promise<Scene> {
    const res = await this.client.get(`/api/v1/scenes/${id}`);
    return res.data;
  }

  // Render Jobs
  async submitRender(job: RenderJobRequest): Promise<RenderJob> {
    const res = await this.client.post('/api/v1/render-jobs', job);
    return res.data;
  }

  async getRenderStatus(id: string): Promise<RenderJob> {
    const res = await this.client.get(`/api/v1/render-jobs/${id}`);
    return res.data;
  }

  async waitForRender(id: string, timeout = 3600000): Promise<RenderJob> {
    const start = Date.now();
    while (Date.now() - start < timeout) {
      const job = await this.getRenderStatus(id);
      if (['completed', 'failed', 'cancelled'].includes(job.status)) {
        return job;
      }
      await new Promise(r => setTimeout(r, 5000));
    }
    throw new Error('Render timeout');
  }

  // Assets
  async uploadAsset(projectId: string, file: File, assetType: string): Promise<Asset> {
    const form = new FormData();
    form.append('file', file);
    form.append('asset_type', assetType);
    const res = await this.client.post(`/api/v1/projects/${projectId}/assets`, form, {
      headers: { 'Content-Type': 'multipart/form-data' }
    });
    return res.data;
  }
}

export const pvseClient = (config: PVSEClientConfig) => new PVSEClient(config);
'''
    
    def _generate_ts_hooks(self) -> str:
        return '''// React Query hooks for PVSE API
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { pvseClient, PVSEClient } from './client';
import { Project, Scene, RenderJob, Asset } from './types';

// Query keys
export const queryKeys = {
  projects: () => ['projects'] as const,
  project: (id: string) => ['projects', id] as const,
  scenes: (projectId: string) => ['scenes', projectId] as const,
  scene: (id: string) => ['scenes', id] as const,
  renderJobs: (projectId: string) => ['render-jobs', projectId] as const,
  renderJob: (id: string) => ['render-jobs', id] as const,
  assets: (projectId: string) => ['assets', projectId] as const,
};

// Project hooks
export function useProjects(skip = 0, limit = 100) {
  return useQuery({
    queryKey: queryKeys.projects(),
    queryFn: () => pvseClient.listProjects({ skip, limit }),
    staleTime: 30000,
  });
}

export function useProject(id: string) {
  return useQuery({
    queryKey: queryKeys.project(id),
    queryFn: () => pvseClient.getProject(id),
    enabled: !!id,
  });
}

export function useCreateProject() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (data: { name: string; slug: string; description?: string }) => 
      pvseClient.createProject(data.name, data.slug, data.description),
    onSuccess: () => {
      queryClient.invalidateQueries({ queryKey: queryKeys.projects() });
    },
  });
}

// Scene hooks
export function useScenes(projectId: string) {
  return useQuery({
    queryKey: queryKeys.scenes(projectId),
    queryFn: () => pvseClient.getProject(projectId).then(p => p.scenes || []),
    enabled: !!projectId,
  });
}

export function useScene(id: string) {
  return useQuery({
    queryKey: queryKeys.scene(id),
    queryFn: () => pvseClient.getScene(id),
    enabled: !!id,
  });
}

// Render hooks
export function useRenderJob(id: string, options?: { enabled?: boolean }) {
  return useQuery({
    queryKey: queryKeys.renderJob(id),
    queryFn: () => pvseClient.getRenderStatus(id),
    enabled: options?.enabled ?? true,
    refetchInterval: (data) => 
      ['queued', 'running'].includes(data?.status) ? 5000 : false,
  });
}

export function useSubmitRender() {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (job: any) => pvseClient.submitRender(job),
    onSuccess: (job) => {
      queryClient.invalidateQueries({ queryKey: queryKeys.renderJobs(job.project_id) });
    },
  );
}

export function useWaitForRender(jobId: string, timeout = 3600000) {
  return useQuery({
    queryKey: ['render-job-wait', jobId],
    queryFn: () => pvseClient.waitForRender(jobId),
    enabled: !!jobId,
    refetchInterval: 5000,
    retry: 3,
  });
}
'''
    
    def _generate_ts_package_json(self) -> str:
        return json.dumps({
            "name": f"@pvse/client",
            "version": "0.1.0",
            "description": "PVSE TypeScript Client - Auto-generated from VSDL Schema",
            "main": "dist/client.js",
            "types": "dist/types.d.ts",
            "files": ["dist"],
            "scripts": {
                "build": "tsc",
                "dev": "tsc --watch",
                "test": "jest",
                "lint": "eslint src --ext .ts"
            },
            "peerDependencies": {
                "axios": "^1.6",
                "@tanstack/react-query": "^5.0"
            },
            "devDependencies": {
                "typescript": "^5.3",
                "@types/node": "^20.0",
                "jest": "^29.0",
                "@types/jest": "^29.0"
            },
            "keywords": ["pvse", "client", "api", "video", "animation"],
            "license": "MIT"
        }, indent=2)
    
    def _generate_tsconfig(self) -> str:
        return json.dumps({
            "compilerOptions": {
                "target": "ES2022",
                "module": "ESNext",
                "moduleResolution": "bundler",
                "lib": ["ES2022", "DOM"],
                "declaration": True,
                "declarationMap": True,
                "sourceMap": True,
                "outDir": "./dist",
                "rootDir": ".",
                "strict": True,
                "esModuleInterop": True,
                "skipLibCheck": True,
                "forceConsistentCasingInFileNames": True,
                "resolveJsonModule": True,
                "isolatedModules": True,
                "noEmit": False,
            },
            "include": ["*.ts"],
            "exclude": ["node_modules", "dist"]
        }, indent=2)
    
    async def _generate_go(self) -> None:
        """Generate Go models and client."""
        go_dir = self.config.output_dir / "go" / self.config.package_name
        go_dir.mkdir(parents=True, exist_ok=True)
        
        models_content = self._generate_go_models()
        (go_dir / "models.go").write_text(models_content)
        
        client_content = self._generate_go_client()
        (go_dir / "client.go").write_text(client_content)
        
        # go.mod
        go_mod = f'''module {self.config.package_name}

go 1.21

require (
    github.com/google/uuid v1.5.0
    github.com/go-resty/resty/v2 v2.11.0
)
'''
        (self.config.output_dir / "go" / "go.mod").write_text(go_mod)
    
    def _generate_go_models(self) -> str:
        lines = [
            f"package {self.config.package_name}",
            "",
            "import (",
            '    "time"',
            '    "github.com/google/uuid"',
            ")",
            "",
        ]
        
        defs = self.schema.get("$defs", {})
        for name, defn in defs.items():
            struct_name = self._to_pascal_case(name)
            lines.append(f"type {struct_name} struct {{")
            
            properties = defn.get("properties", {})
            for prop_name, prop in properties.items():
                field_name = self._to_pascal_case(prop_name)
                go_type = self._json_type_to_go(prop)
                tag = f'`json:"{prop_name}"`'
                lines.append(f"    {field_name} {go_type} {tag}")
            
            lines.append("}")
            lines.append("")
        
        return "\n".join(lines)
    
    def _generate_go_client(self) -> str:
        return f'''package {self.config.package_name}

import (
    "context"
    "fmt"
    "time"
    "github.com/go-resty/resty/v2"
)

type Client struct {{
    client *resty.Client
    baseURL string
}}

func NewClient(baseURL, apiKey string) *Client {{
    c := resty.New()
    c.SetBaseURL(baseURL)
    c.SetHeader("Authorization", "Bearer "+apiKey)
    c.SetTimeout(30 * time.Second)
    return &Client{{client: c, baseURL: baseURL}}
}}

func (c *Client) CreateProject(ctx context.Context, name, slug, description string) (*Project, error) {{
    var result Project
    _, err := c.client.R().
        SetContext(ctx).
        SetBody(map[string]string{{"name": name, "slug": slug, "description": description}}).
        SetResult(&result).
        Post("/api/v1/projects")
    return &result, err
}}

func (c *Client) GetProject(ctx context.Context, id string) (*Project, error) {{
    var result Project
    _, err := c.client.R().
        SetContext(ctx).
        SetResult(&result).
        Get(fmt.Sprintf("/api/v1/projects/%s", id))
    return &result, err
}}

func (c *Client) SubmitRender(ctx context.Context, job RenderJobRequest) (*RenderJob, error) {{
    var result RenderJob
    _, err := c.client.R().
        SetContext(ctx).
        SetBody(job).
        SetResult(&result).
        Post("/api/v1/render-jobs")
    return &result, err
}}

func (c *Client) GetRenderStatus(ctx context.Context, id string) (*RenderJob, error) {{
    var result RenderJob
    _, err := c.client.R().
        SetContext(ctx).
        SetResult(&result).
        Get(fmt.Sprintf("/api/v1/render-jobs/%s", id))
    return &result, err
}}

func (c *Client) WaitForRender(ctx context.Context, id string, timeout time.Duration) (*RenderJob, error) {{
    start := time.Now()
    for time.Since(start) < timeout {{
        job, err := c.GetRenderStatus(ctx, id)
        if err != nil {{
            return nil, err
        }}
        if job.Status == "completed" || job.Status == "failed" || job.Status == "cancelled" {{
            return job, nil
        }}
        time.Sleep(5 * time.Second)
    }}
    return nil, fmt.Errorf("render timeout")
}}
'''

    async def _generate_openapi(self) -> None:
        """Generate OpenAPI 3.1 spec from VSDL schema."""
        openapi: Dict[str, Any] = {
            "openapi": "3.1.0",
            "info": {
                "title": "PVSE API",
                "version": "1.0.0",
                "description": "Programmatic Visual Storytelling Engine API",
                "contact": {"name": "PVSE Team"},
            },
            "servers": [{"url": "http://localhost:8000", "description": "Development server"}],
            "paths": {},
            "components": {
                "schemas": {},
                "securitySchemes": {
                    "BearerAuth": {"type": "http", "scheme": "bearer"},
                },
            },
            "security": [{"BearerAuth": []}],
        }
        
        # Generate paths from schema
        paths = self._generate_openapi_paths()
        openapi["paths"] = paths
        
        # Generate schemas from $defs
        schemas = self._generate_openapi_schemas()
        openapi["components"]["schemas"] = schemas
        
        output_path = self.config.output_dir / "openapi.yaml"
        import yaml  # type: ignore[import-untyped]
        output_path.write_text(yaml.dump(openapi, sort_keys=False, default_flow_style=False))
    
    def _generate_openapi_paths(self) -> Dict[str, Any]:
        return {
            "/api/v1/projects": {
                "get": {
                    "summary": "List projects",
                    "parameters": [
                        {"name": "skip", "in": "query", "schema": {"type": "integer"}},
                        {"name": "limit", "in": "query", "schema": {"type": "integer"}},
                    ],
                    "responses": {"200": {"description": "List of projects"}},
                },
                "post": {
                    "summary": "Create project",
                    "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/ProjectCreate"}}}},
                    "responses": {"201": {"description": "Created project"}},
                },
            },
            "/api/v1/projects/{project_id}": {
                "get": {
                    "summary": "Get project",
                    "parameters": [{"name": "project_id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}],
                    "responses": {"200": {"description": "Project found"}},
                },
            },
            "/api/v1/scenes": {
                "post": {
                    "summary": "Create scene",
                    "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/SceneCreate"}}}},
                    "responses": {"201": {"description": "Created scene"}},
                },
            },
            "/api/v1/scenes/{scene_id}": {
                "get": {
                    "summary": "Get scene",
                    "parameters": [{"name": "scene_id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}],
                    "responses": {"200": {"description": "Scene found"}},
                },
            },
            "/api/v1/render-jobs": {
                "post": {
                    "summary": "Submit render job",
                    "requestBody": {"content": {"application/json": {"schema": {"$ref": "#/components/schemas/RenderJobRequest"}}}},
                    "responses": {"201": {"description": "Render job created"}},
                },
            },
            "/api/v1/render-jobs/{job_id}": {
                "get": {
                    "summary": "Get render job status",
                    "parameters": [{"name": "job_id", "in": "path", "required": True, "schema": {"type": "string", "format": "uuid"}}],
                    "responses": {"200": {"description": "Render job status"}},
                },
            },
        }
    
    def _generate_openapi_schemas(self) -> Dict[str, Any]:
        schemas = {}
        
        # Convert $defs to OpenAPI schemas
        defs = self.schema.get("$defs", {})
        for name, defn in defs.items():
            schema_name = self._to_pascal_case(name)
            schemas[schema_name] = self._jsonschema_to_openapi(defn)
        
        # Add request/response wrappers
        schemas["ProjectCreate"] = {
            "type": "object",
            "required": ["name", "slug"],
            "properties": {
                "name": {"type": "string"},
                "slug": {"type": "string"},
                "description": {"type": "string"},
            },
        }
        
        schemas["SceneCreate"] = {
            "type": "object",
            "required": ["title", "duration_frames"],
            "properties": {
                "title": {"type": "string"},
                "duration_frames": {"type": "integer"},
                "frame_rate": {"type": "integer", "default": 30},
            },
        }
        
        schemas["RenderJobRequest"] = {
            "type": "object",
            "required": ["scene_id", "renderer_id", "profile_name"],
            "properties": {
                "scene_id": {"type": "string", "format": "uuid"},
                "renderer_id": {"type": "string"},
                "profile_name": {"type": "string"},
                "priority": {"type": "integer", "default": 0},
            },
        }
        
        return schemas
    
    def _jsonschema_to_openapi(self, schema: Dict[str, Any]) -> Dict[str, Any]:
        """Convert JSON Schema to OpenAPI schema."""
        # Simplified conversion
        result = {"type": schema.get("type", "object")}
        
        if "properties" in schema:
            result["properties"] = {}
            for k, v in schema["properties"].items():
                result["properties"][k] = self._jsonschema_to_openapi(v)
        
        if "required" in schema:
            result["required"] = schema["required"]
        
        if "enum" in schema:
            result["enum"] = schema["enum"]
        
        if "format" in schema:
            result["format"] = schema["format"]
        
        if "description" in schema:
            result["description"] = schema["description"]
        
        return result
    
    async def _generate_index_files(self) -> None:
        """Generate index files for each language."""
        # Python
        py_init = self.config.output_dir / "python" / self.config.package_name / "generated" / "__init__.py"
        if py_init.parent.exists():
            py_init.write_text(self._generate_python_init())
        
        # TypeScript
        ts_index = self.config.output_dir / "typescript" / self.config.package_name / "index.ts"
        if ts_index.parent.exists():
            ts_index.write_text("export * from './types';\nexport * from './client';\nexport * from './hooks';\n")
        
        # Go - already has package structure
    
    # Helper methods
    def _to_pascal_case(self, s: str) -> str:
        return ''.join(word.capitalize() for word in s.replace('-', '_').split('_'))
    
    def _to_snake_case(self, s: str) -> str:
        s1 = re.sub('(.)([A-Z][a-z]+)', r'\1_\2', s)
        return re.sub('([a-z0-9])([A-Z])', r'\1_\2', s1).lower()
    
    async def generate_from_prompt(self, prompt: str) -> Dict[str, Any]:
        """Generate pipeline from natural language prompt using AI."""
        # This would integrate with an LLM
        # For now, return a template based on keywords
        pipeline: Dict[str, Any] = {
            "name": "generated-pipeline",
            "version": "1.0",
            "triggers": [{"type": "manual"}],
            "stages": [],
        }
        
        # Simple keyword-based generation
        prompt_lower = prompt.lower()
        
        if "script" in prompt_lower or "story" in prompt_lower:
            pipeline["stages"].append({
                "name": "parse_script",
                "plugin": "script_parser",
            })
        
        if "storyboard" in prompt_lower:
            pipeline["stages"].append({
                "name": "generate_storyboard",
                "plugin": "storyboard_generator",
            })
        
        if "render" in prompt_lower or "video" in prompt_lower:
            pipeline["stages"].append({
                "name": "render",
                "plugin": "renderer_dispatcher",
            })
        
        if "audio" in prompt_lower or "voice" in prompt_lower or "tts" in prompt_lower:
            pipeline["stages"].append({
                "name": "generate_audio",
                "plugin": "tts_generator",
            })
        
        return pipeline


# CLI for code generation
class CodegenCLI:
    """Command-line interface for code generation."""
    
    def __init__(self) -> None:
        self.generator: Optional["CodeGenerator"] = None
    
    async def run(self, args: List[str]) -> int:
        import argparse
        
        parser = argparse.ArgumentParser(description="PVSE Code Generator")
        parser.add_argument("--schema", required=True, help="Path to VSDL schema JSON")
        parser.add_argument("--output", required=True, help="Output directory")
        parser.add_argument("--languages", default="python,typescript,go", help="Comma-separated languages")
        parser.add_argument("--package", default="pvse", help="Package name")
        parser.add_argument("--no-cli", action="store_true", help="Skip CLI generation")
        parser.add_argument("--no-openapi", action="store_true", help="Skip OpenAPI generation")
        parser.add_argument("--prompt", help="Generate from natural language prompt")
        
        parsed = parser.parse_args(args)
        
        config = CodegenConfig(
            schema_path=Path(parsed.schema),
            output_dir=Path(parsed.output),
            languages=parsed.languages.split(","),
            package_name=parsed.package,
            generate_cli=not parsed.no_cli,
            generate_openapi=not parsed.no_openapi,
        )
        
        generator = CodeGenerator(config)
        
        if parsed.prompt:
            result = await generator.generate_from_prompt(parsed.prompt)
            print(json.dumps(result, indent=2))
        else:
            await generator.generate_all()
            print(f"Generated code in {parsed.output}")
        
        return 0


async def main() -> int:
    import sys
    cli = CodegenCLI()
    return await cli.run(sys.argv[1:])


if __name__ == "__main__":
    asyncio.run(main())