"""Declarative Pipeline Engine - YAML Pipeline → Executable DAG."""

import asyncio
import hashlib
import importlib
import inspect
import json
import logging
import tempfile
import uuid
from abc import ABC, abstractmethod
from collections import defaultdict, deque
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Set, Type, Union
import yaml  # type: ignore[import-untyped]

logger = logging.getLogger(__name__)


class StageStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    SKIPPED = "skipped"
    CANCELLED = "cancelled"


@dataclass
class StageConfig:
    name: str
    plugin: str
    depends_on: List[str] = field(default_factory=list)
    inputs: List[str] = field(default_factory=list)
    outputs: List[str] = field(default_factory=list)
    config: Dict[str, Any] = field(default_factory=dict)
    condition: Optional[str] = None  # Jinja2 expression
    retry: int = 0
    timeout: Optional[float] = None
    parallel: bool = False


@dataclass
class PipelineDefinition:
    name: str
    version: str = "1.0"
    description: str = ""
    triggers: List[Dict[str, Any]] = field(default_factory=list)
    stages: List[StageConfig] = field(default_factory=list)
    variables: Dict[str, Any] = field(default_factory=dict)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @classmethod
    def from_yaml(cls, yaml_str: str) -> 'PipelineDefinition':
        data = yaml.safe_load(yaml_str)
        # Convert stages from dict to StageConfig objects
        if 'stages' in data:
            data['stages'] = [StageConfig(**s) if isinstance(s, dict) else s for s in data['stages']]
        return cls(**data)
    
    def to_yaml(self) -> str:
        return str(yaml.dump(self.__dict__, default_flow_style=False, sort_keys=False))
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "name": self.name,
            "version": self.version,
            "description": self.description,
            "triggers": self.triggers,
            "stages": [s.__dict__ for s in self.stages],
            "variables": self.variables,
            "metadata": self.metadata,
        }


@dataclass
class StageResult:
    stage_name: str
    status: StageStatus
    outputs: Dict[str, Any] = field(default_factory=dict)
    error: Optional[str] = None
    duration_seconds: float = 0.0
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    metadata: Dict[str, Any] = field(default_factory=dict)


@dataclass
class PipelineContext:
    pipeline_name: str
    run_id: str
    variables: Dict[str, Any] = field(default_factory=dict)
    artifacts: Dict[str, Any] = field(default_factory=dict)
    stage_results: Dict[str, StageResult] = field(default_factory=dict)
    started_at: datetime = field(default_factory=datetime.utcnow)
    status: StageStatus = StageStatus.RUNNING
    metadata: Dict[str, Any] = field(default_factory=dict)


class StagePlugin(ABC):
    """Base class for pipeline stage plugins."""
    
    @property
    @abstractmethod
    def name(self) -> str:
        pass
    
    @property
    @abstractmethod
    def version(self) -> str:
        pass
    
    @abstractmethod
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        """Execute the stage. Returns outputs dict."""
        pass
    
    def validate_config(self, config: Dict[str, Any]) -> List[str]:
        return []


class PipelineEngine:
    """Executes declarative pipelines as DAGs."""
    
    def __init__(self, plugins: Optional[Dict[str, StagePlugin]] = None):
        self.plugins: Dict[str, StagePlugin] = plugins or {}
        self._running_pipelines: Dict[str, PipelineContext] = {}
    
    def register_plugin(self, plugin: StagePlugin) -> 'PipelineEngine':
        self.plugins[plugin.name] = plugin
        return self
    
    def load_plugin(self, module_path: str, class_name: str) -> 'PipelineEngine':
        module = importlib.import_module(module_path)
        plugin_class = getattr(module, class_name)
        plugin = plugin_class()
        self.register_plugin(plugin)
        return self
    
    def register_plugins_from_entry_points(self, group: str = "pvse.pipeline_stages") -> Any:
        import importlib.metadata
        try:
            eps = importlib.metadata.entry_points(group=group)
            for ep in eps:
                plugin_class = ep.load()
                plugin = plugin_class()
                self.register_plugin(plugin)
        except Exception:
            pass
    
    def validate_pipeline(self, pipeline: PipelineDefinition) -> List[str]:
        """Validate pipeline definition. Returns list of errors."""
        errors = []
        
        # Check for duplicate stage names
        stage_names = [s.name for s in pipeline.stages]
        if len(stage_names) != len(set(stage_names)):
            errors.append("Duplicate stage names found")
        
        # Check all dependencies exist
        stage_names_set = set(stage_names)
        for stage in pipeline.stages:
            for dep in stage.depends_on:
                if dep not in stage_names_set:
                    errors.append(f"Stage '{stage.name}' depends on unknown stage: {dep}")
        
        # Check for cycles
        if self._has_cycles(pipeline):
            errors.append("Pipeline contains circular dependencies")
        
        # Check plugins exist
        for stage in pipeline.stages:
            if stage.plugin not in self.plugins:
                errors.append(f"Stage '{stage.name}' references unknown plugin: {stage.plugin}")
            else:
                plugin = self.plugins[stage.plugin]
                errors.extend(plugin.validate_config(stage.config))
        
        return errors
    
    def _has_cycles(self, pipeline: PipelineDefinition) -> bool:
        """Check for cycles using Kahn's algorithm."""
        # Build adjacency list
        graph: Dict[str, List[str]] = {s.name: [] for s in pipeline.stages}
        in_degree = {s.name: 0 for s in pipeline.stages}
        
        for stage in pipeline.stages:
            for dep in stage.depends_on:
                if dep in graph:
                    graph[dep].append(stage.name)
                    in_degree[stage.name] += 1
        
        # Kahn's algorithm
        queue = deque([n for n, d in in_degree.items() if d == 0])
        processed = 0
        
        while queue:
            node = queue.popleft()
            processed += 1
            for neighbor in graph[node]:
                in_degree[neighbor] -= 1
                if in_degree[neighbor] == 0:
                    queue.append(neighbor)
        
        return processed != len(in_degree)
    
    def get_execution_order(self, pipeline: PipelineDefinition) -> List[List[str]]:
        """Get execution order as list of parallel stage groups."""
        # Build graph
        graph: Dict[str, List[str]] = {s.name: [] for s in pipeline.stages}
        in_degree = {s.name: 0 for s in pipeline.stages}
        
        for stage in pipeline.stages:
            for dep in stage.depends_on:
                if dep in graph:
                    graph[dep].append(stage.name)
                    in_degree[stage.name] += 1
        
        # Kahn's algorithm with level grouping
        result = []
        current_level = [n for n, d in in_degree.items() if d == 0]
        
        while current_level:
            result.append(current_level)
            next_level = []
            
            for node in current_level:
                for neighbor in graph[node]:
                    in_degree[neighbor] -= 1
                    if in_degree[neighbor] == 0:
                        next_level.append(neighbor)
            
            current_level = next_level
        
        return result
    
    async def execute(
        self,
        pipeline: PipelineDefinition,
        initial_variables: Optional[Dict[str, Any]] = None,
        run_id: Optional[str] = None,
    ) -> PipelineContext:
        """Execute pipeline."""
        # Validate
        errors = self.validate_pipeline(pipeline)
        if errors:
            raise ValueError(f"Pipeline validation failed: {errors}")
        
        run_id = run_id or str(uuid.uuid4())
        context = PipelineContext(
            pipeline_name=pipeline.name,
            run_id=run_id,
            variables={**pipeline.variables, **(initial_variables or {})},
        )
        
        self._running_pipelines[run_id] = context
        
        try:
            # Get execution order
            execution_order = self.get_execution_order(pipeline)
            
            # Create stage map
            stage_map = {s.name: s for s in pipeline.stages}
            
            # Execute stages in order
            for level in execution_order:
                # Execute stages in this level in parallel
                tasks = []
                for stage_name in level:
                    stage = stage_map[stage_name]
                    task = self._execute_stage(context, stage)
                    tasks.append(task)
                
                if tasks:
                    await asyncio.gather(*tasks)
                
                # Check for failures
                for stage_name in level:
                    result = context.stage_results[stage_name]
                    if result.status == StageStatus.FAILED:
                        context.status = StageStatus.FAILED
                        raise RuntimeError(f"Stage {stage_name} failed: {result.error}")
            
            context.status = StageStatus.COMPLETED
            return context
            
        except Exception as e:
            context.status = StageStatus.FAILED
            logger.error(f"Pipeline {pipeline.name} failed: {e}")
            raise
        finally:
            self._running_pipelines.pop(run_id, None)
    
    async def _execute_stage(self, context: PipelineContext, stage: StageConfig) -> None:
        plugin = self.plugins[stage.plugin]
        stage_start = datetime.utcnow()
        
        # Evaluate condition
        if stage.condition:
            if not self._evaluate_condition(stage.condition, context):
                result = StageResult(
                    stage_name=stage.name,
                    status=StageStatus.SKIPPED,
                    started_at=stage_start,
                    completed_at=datetime.utcnow(),
                )
                context.stage_results[stage.name] = result
                return
        
        # Prepare inputs
        inputs = {}
        for input_name in stage.inputs:
            # Try to get from artifacts first, then variables
            if input_name in context.artifacts:
                inputs[input_name] = context.artifacts[input_name]
            elif input_name in context.variables:
                inputs[input_name] = context.variables[input_name]
            elif input_name in context.stage_results:
                inputs[input_name] = context.stage_results[input_name].outputs
        
        # Execute with retries
        last_error = None
        for attempt in range(stage.retry + 1):
            try:
                outputs: Dict[str, Any] = await asyncio.wait_for(
                    plugin.execute(context, {**stage.config, **inputs}),
                    timeout=stage.timeout,
                )
                
                # Store outputs
                for key, value in outputs.items():
                    context.artifacts[key] = value
                
                result_obj = StageResult(
                    stage_name=stage.name,
                    status=StageStatus.COMPLETED,
                    outputs=outputs,
                    started_at=stage_start,
                    completed_at=datetime.utcnow(),
                    duration_seconds=(datetime.utcnow() - stage_start).total_seconds(),
                )
                context.stage_results[stage.name] = result_obj
                return
                
            except Exception as e:
                last_error = e
                logger.warning(f"Stage {stage.name} attempt {attempt + 1} failed: {e}")
                if attempt < stage.retry:
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
        
        # All retries failed
        result_obj = StageResult(
            stage_name=stage.name,
            status=StageStatus.FAILED,
            error=str(last_error),
            started_at=stage_start,
            completed_at=datetime.utcnow(),
            duration_seconds=(datetime.utcnow() - stage_start).total_seconds(),
        )
        context.stage_results[stage.name] = result_obj
    
    def _evaluate_condition(self, condition: str, context: PipelineContext) -> bool:
        """Evaluate Jinja2 condition."""
        try:
            from jinja2 import Template
            template = Template(condition)
            result = template.render(**context.variables, **context.artifacts)
            return result.strip().lower() in ("true", "1", "yes")
        except Exception:
            return False
    
    def get_pipeline_status(self, run_id: str) -> Optional[PipelineContext]:
        return self._running_pipelines.get(run_id)
    
    async def cancel(self, run_id: str) -> bool:
        context = self._running_pipelines.get(run_id)
        if context:
            context.status = StageStatus.CANCELLED
            return True
        return False


# Built-in Stage Plugins
class ScriptParserStage(StagePlugin):
    name = "script_parser"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        from pvse.domain.script_analyzer import ScriptAnalyzer
        
        script = config.get("script", context.variables.get("script", ""))
        if not script:
            raise ValueError("No script provided")
        
        analyzer = ScriptAnalyzer()
        elements = analyzer.analyze_script(script)
        
        # Create scene visual plans
        scene_numbers = sorted(set(e.scene_number for e in elements if e.scene_number))
        scenes = []
        for scene_num in scene_numbers:
            plan = analyzer.create_visual_plan(elements, scene_num)
            scenes.append({
                "scene_number": scene_num,
                "plan": plan.__dict__,
            })
        
        return {
            "script_elements": [e.__dict__ for e in elements],
            "scenes": scenes,
        }


class StoryboardGeneratorStage(StagePlugin):
    name = "storyboard_generator"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        from pvse.domain.storyboard_generator import StoryboardGenerator
        from pvse.domain.visual_bible import VisualBible
        from pvse.domain.consistency_validator import ConsistencyValidator
        from pvse.domain.approval_workflow import ApprovalWorkflow
        from pvse.domain.script_analyzer import ScriptAnalyzer
        
        script = config.get("script", context.variables.get("script", ""))
        style_preset = config.get("style_preset", "clean_vector")
        
        visual_bible = VisualBible(project_id=context.variables.get("project_id", "default"))
        
        # Apply style if specified
        from pvse.domain.animation_styles import StyleLibrary, apply_style_to_visual_bible
        style_lib = StyleLibrary()
        preset = style_lib.get_preset_by_name(style_preset)
        if preset:
            apply_style_to_visual_bible(visual_bible, preset)
        
        generator = StoryboardGenerator(
            script_analyzer=ScriptAnalyzer(),
            visual_bible=visual_bible,
            consistency_validator=ConsistencyValidator(visual_bible),
            approval_workflow=ApprovalWorkflow(project_id=context.variables.get("project_id", "default")),
        )
        
        plan = generator.generate(
            project_id=context.variables.get("project_id", "default"),
            script_text=script,
            title=config.get("title", "Generated Storyboard"),
        )
        
        return {
            "storyboard_plan": plan.to_dict(),
            "vsdl_documents": [scene.to_vsdl_document() for scene in plan.scenes],
            "style_preset": style_preset,
        }


class VSDLCompilerStage(StagePlugin):
    name = "vsdl_compiler"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        from pvse.domain.vsdl.validator import VsdlValidator
        
        docs = config.get("vsdl_documents", context.artifacts.get("vsdl_documents"))
        if not docs:
            raise ValueError("No storyboard provided")
        
        validator = VsdlValidator()
        validated = []
        for doc in docs:
            is_valid, errors = validator.validate(doc)
            if not is_valid:
                raise ValueError(f"VSDL validation failed: {errors}")
            validated.append(doc)
        
        return {
            "vsdl_document": validated[0],
            "vsdl_documents": validated,
            "validation_errors": [],
        }


class RenderDispatcherStage(StagePlugin):
    name = "renderer_dispatcher"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        from pvse.renderer.registry import create_default_registry
        from pvse.renderer.interface import RenderProfile
        
        vsdl_doc = config.get("vsdl_document", context.artifacts.get("vsdl_document"))
        if vsdl_doc is None:
            raise ValueError("No VSDL document provided")
        
        profile_name = config.get("profile", "preview")
        renderer_id = config.get("renderer", "auto")
        
        registry = create_default_registry()
        
        if renderer_id == "auto":
            adapter = registry.select(profile_name)
            if not adapter:
                raise ValueError(f"No renderer supports profile: {profile_name}")
            renderer_id = adapter.renderer_id
        else:
            adapter = registry.get(renderer_id)
            if not adapter:
                raise ValueError(f"Renderer not found: {renderer_id}")
        
        profile = RenderProfile(
            name=profile_name,
            width=config.get("width", 1920),
            height=config.get("height", 1080),
            frame_rate=config.get("frame_rate", 30),
            quality_preset=profile_name,
            enable_effects=config.get("effects", False),
            enable_shadows=config.get("shadows", True),
        )
        
        # Compile for adapter
        compiled = adapter.compile(vsdl_doc, lambda aid, ver: f"/assets/{aid}/{ver}")
        
        # Render
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmpdir:
            output_dir = Path(tmpdir)
            result = await adapter.render_final(
                job_id=str(uuid.uuid4()),
                compiled=compiled,
                profile=profile,
                output_dir=output_dir,
            )
            
            if result.status != "completed":
                raise RuntimeError(f"Render failed: {result.errors}")
            
            # Copy to final location
            output_path = Path(config.get("output_dir", "/tmp")) / f"{context.run_id}.mp4"
            output_path.parent.mkdir(parents=True, exist_ok=True)
            import shutil
            if result.output_uri is None:
                raise RuntimeError("Render produced no output file")
            shutil.copy2(result.output_uri, output_path)
            
            return {
                "output_path": str(output_path),
                "frames_rendered": result.frames_rendered,
                "duration_seconds": result.duration_seconds,
            }


class AudioGeneratorStage(StagePlugin):
    name = "audio_generator"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        from pvse.domain.audio_narration import create_tts_service
        
        tts = create_tts_service()
        script = config.get("script", context.variables.get("script", ""))
        character = config.get("character", "narrator")
        
        result = await tts.synthesize(
            text=script,
            character_name=character,
        )
        
        # Convert visemes to lip-sync data
        lip_sync = tts.visemes_to_lip_sync(result.visemes, frame_rate=30)
        
        return {
            "audio_path": result.audio_path,
            "duration_ms": result.duration_ms,
            "lip_sync": lip_sync,
            "word_boundaries": result.word_boundaries,
        }


class VideoEncoderStage(StagePlugin):
    name = "video_encoder"
    version = "1.0.0"
    
    async def execute(self, context: PipelineContext, config: Dict[str, Any]) -> Dict[str, Any]:
        import subprocess
        import tempfile
        from pathlib import Path
        
        frames_dir = config.get("frames_dir", context.artifacts.get("rendered_frames"))
        if not frames_dir:
            raise ValueError("video_encoder needs frames_dir or rendered_frames")
        audio_path = config.get("audio_path", context.artifacts.get("audio_path"))
        output_path = config.get("output_path", f"/tmp/{uuid.uuid4()}.mp4")
        
        cmd = [
            "ffmpeg", "-y",
            "-framerate", str(config.get("framerate", 30)),
            "-i", str(Path(frames_dir) / "frame_%04d.png"),
        ]
        
        if audio_path:
            cmd.extend(["-i", str(audio_path)])
            cmd.extend(["-c:a", "aac", "-b:a", "128k"])
        
        cmd.extend([
            "-c:v", "libx264",
            "-preset", "medium",
            "-crf", str(config.get("crf", 18)),
            "-pix_fmt", "yuv420p",
            str(output_path),
        ])
        
        proc = await asyncio.create_subprocess_exec(
            *cmd,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        stdout, stderr = await proc.communicate()
        
        if proc.returncode != 0:
            raise RuntimeError(f"FFmpeg failed: {stderr.decode()}")
        
        return {"output_path": output_path}


# Plugin registry for easy access
BUILTIN_STAGE_PLUGINS = {
    "script_parser": ScriptParserStage(),
    "storyboard_generator": StoryboardGeneratorStage(),
    "vsdl_compiler": VSDLCompilerStage(),
    "renderer_dispatcher": RenderDispatcherStage(),
    "audio_generator": AudioGeneratorStage(),
    "video_encoder": VideoEncoderStage(),
}


def get_builtin_plugins() -> Dict[str, StagePlugin]:
    return BUILTIN_STAGE_PLUGINS.copy()


def create_pipeline_engine(plugins: Optional[Dict[str, StagePlugin]] = None) -> PipelineEngine:
    """Create a pipeline engine with built-in plugins."""
    engine = PipelineEngine()
    if plugins:
        for name, plugin in plugins.items():
            engine.register_plugin(plugin)
    else:
        for name, plugin in BUILTIN_STAGE_PLUGINS.items():
            engine.register_plugin(plugin)
    return engine


# YAML loading utilities
def load_pipeline_from_file(path: Union[str, Path]) -> PipelineDefinition:
    with open(path) as f:
        return PipelineDefinition.from_yaml(f.read())


def load_pipeline_from_string(yaml_str: str) -> PipelineDefinition:
    return PipelineDefinition.from_yaml(yaml_str)


# CLI for pipeline execution
class PipelineCLI:
    def __init__(self, engine: PipelineEngine):
        self.engine = engine
    
    async def run(
        self,
        pipeline_path: str,
        variables: Optional[Dict[str, Any]] = None,
        run_id: Optional[str] = None,
    ) -> PipelineContext:
        pipeline = load_pipeline_from_file(pipeline_path)
        return await self.engine.execute(pipeline, variables, run_id)


# Visualization
def visualize_pipeline(pipeline: PipelineDefinition) -> str:
    """Generate Mermaid diagram for pipeline."""
    lines = ["```mermaid", "graph TD"]
    
    for stage in pipeline.stages:
        lines.append(f'    {stage.name}["{stage.name}\\n({stage.plugin})"]')
        for dep in stage.depends_on:
            lines.append(f"    {dep} --> {stage.name}")
    
    lines.append("```")
    return "\n".join(lines)


# Pipeline templates
PIPELINE_TEMPLATES = {
    "story_to_video": """
name: "Story to Video"
version: "1.0"
description: "Convert script to complete video with audio"
triggers:
  - type: "script_uploaded"
variables:
  style_preset: "clean_vector"
  renderer: "remotion"
  profile: "preview"
stages:
  - name: "parse_script"
    plugin: "script_parser"
    config:
      script: "{{ script }}"
    outputs: ["script_elements", "scenes"]
  
  - name: "generate_storyboard"
    plugin: "storyboard_generator"
    depends_on: ["parse_script"]
    config:
      style_preset: "{{ style_preset }}"
    outputs: ["storyboard_plan"]
  
  - name: "compile_vsdl"
    plugin: "vsdl_compiler"
    depends_on: ["generate_storyboard"]
    outputs: ["vsdl_document"]
  
  - name: "render"
    plugin: "renderer_dispatcher"
    depends_on: ["compile_vsdl"]
    config:
      profile: "{{ profile }}"
      renderer: "{{ renderer }}"
    outputs: ["rendered_frames"]
  
  - name: "generate_audio"
    plugin: "audio_generator"
    depends_on: ["parse_script"]
    config:
      script: "{{ script }}"
    outputs: ["audio_path", "lip_sync"]
  
  - name: "encode_video"
    plugin: "video_encoder"
    depends_on: ["render", "generate_audio"]
    config:
      frames_dir: "{{ rendered_frames }}"
      audio_path: "{{ audio_path }}"
    outputs: ["final_video"]
""",
    
    "data_viz": """
name: "Data Visualization"
version: "1.0"
stages:
  - name: "load_data"
    plugin: "data_loader"
    config:
      source: "{{ data_source }}"
    outputs: ["dataset"]
  
  - name: "generate_charts"
    plugin: "chart_generator"
    depends_on: ["load_data"]
    config:
      chart_type: "{{ chart_type }}"
    outputs: ["chart_specs"]
  
  - name: "animate_charts"
    plugin: "chart_animator"
    depends_on: ["generate_charts"]
    outputs: ["animated_charts"]
  
  - name: "render"
    plugin: "renderer_dispatcher"
    depends_on: ["animate_charts"]
    outputs: ["video"]
""",
}


__all__ = [
    'StageStatus',
    'StageConfig',
    'PipelineDefinition',
    'StageResult',
    'PipelineContext',
    'StagePlugin',
    'PipelineEngine',
    'ScriptParserStage',
    'StoryboardGeneratorStage',
    'VSDLCompilerStage',
    'RenderDispatcherStage',
    'AudioGeneratorStage',
    'VideoEncoderStage',
    'PipelineEngine',
    'create_pipeline_engine',
    'load_pipeline_from_file',
    'load_pipeline_from_string',
    'PipelineCLI',
    'visualize_pipeline',
    'PIPELINE_TEMPLATES',
    'BUILTIN_STAGE_PLUGINS',
    'get_builtin_plugins',
]