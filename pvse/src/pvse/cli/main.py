"""PVSE CLI - Command line interface for PVSE."""

import asyncio
import json
import math
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional, Union
from uuid import UUID

import typer
from typing_extensions import Annotated

app = typer.Typer(
    name="pvse",
    help="PVSE - Programmatic Visual Storytelling Engine",
    add_completion=False,
)

# Sub-apps - define once
generate_app = typer.Typer(name="generate", help="Generate code, pipelines, styles, plugins")
run_app = typer.Typer(name="run", help="Run pipelines")
validate_app = typer.Typer(name="validate", help="Validate VSDL documents")
asset_app = typer.Typer(name="asset", help="Asset management")
style_app = typer.Typer(name="style", help="Style management")
codegen_app = typer.Typer(name="codegen", help="Code generation from VSDL schema")
dev_app = typer.Typer(name="dev", help="Development server with hot reload")
scaffold_app = typer.Typer(name="scaffold", help="Scaffold commands")

# =============================================================================
# Imports needed for commands
# =============================================================================
from pvse.declarative.pipeline import PIPELINE_TEMPLATES
from pvse.domain.animation_styles import (
    AnimationStylePreset,
    StyleLibrary,
    StyleProperties,
    AnimationStyleType as StyleType,
)

# =============================================================================
# Generate Commands
# =============================================================================

@generate_app.command("pipeline")
def generate_pipeline(
    name: str = typer.Argument(..., help="Pipeline name (e.g., story-to-video)"),
    template: str = typer.Option("story_to_video", "--template", "-t", help="Template to use"),
    output: Path = typer.Option(Path("./pipelines"), "--output", "-o", help="Output directory"),
    style: str = typer.Option("clean_vector", "--style", "-s", help="Style preset"),
    renderer: str = typer.Option("remotion", "--renderer", "-r", help="Renderer"),
    profile: str = typer.Option("preview", "--profile", "-p", help="Render profile"),
) -> None:
    """Generate a new pipeline from template."""
    if template not in PIPELINE_TEMPLATES:
        typer.echo(f"Unknown template: {template}", err=True)
        typer.echo(f"Available: {', '.join(PIPELINE_TEMPLATES.keys())}")
        raise typer.Exit(1)

    template_content = PIPELINE_TEMPLATES[template]

    # Substitute variables
    import string
    template_obj = string.Template(template_content)
    content = template_obj.safe_substitute(
        name=name,
        style=style,
        renderer=renderer,
        profile=profile,
    )

    output.mkdir(parents=True, exist_ok=True)
    output_path = output / f"{name}.yaml"
    output_path.write_text(content)

    typer.echo(f"Generated pipeline: {output_path}")

    # Also create a config.yaml for the pipeline
    config = {
        "name": name,
        "style_preset": style,
        "renderer": renderer,
        "profile": profile,
    }
    config_path = output / f"{name}.config.yaml"
    import yaml  # type: ignore[import-untyped]
    config_path.write_text(yaml.dump(config, default_flow_style=False))
    typer.echo(f"Generated config: {config_path}")


# =============================================================================
# Run Commands
# =============================================================================

@run_app.command("pipeline")
def run_pipeline(
    pipeline: Path = typer.Argument(..., help="Path to pipeline YAML file"),
    variables: List[str] = typer.Option([], "--variables", "-v", help="Variables as key=value"),
    profile: str = typer.Option("preview", "--profile", "-p", help="Render profile"),
    output: Path = typer.Option(Path("./output"), "--output", "-o", help="Output directory"),
    renderer: str = typer.Option("remotion", "--renderer", "-r", help="Renderer to use"),
    async_mode: bool = typer.Option(False, "--async", "-a", help="Run asynchronously"),
) -> None:
    """Run a pipeline."""
    from pvse.declarative.pipeline import load_pipeline_from_file, create_pipeline_engine

    pipeline_obj = load_pipeline_from_file(pipeline)

    # Parse variables
    var_dict = {}
    for var in variables:
        if "=" in var:
            key, value = var.split("=", 1)
            var_dict[key] = value

    typer.echo(f"Running pipeline: {pipeline_obj.name}")
    typer.echo(f"Profile: {profile}, Renderer: {renderer}")

    if async_mode:
        typer.echo("Running asynchronously")
    engine = create_pipeline_engine()
    asyncio.run(engine.execute(pipeline_obj, var_dict))

    typer.echo(f"Pipeline completed. Output: {output}")


# =============================================================================
# Validate Commands
# =============================================================================

@validate_app.command("vsdl")
def validate_vsdl(
    file: Path = typer.Argument(..., help="VSDL file to validate"),
    strict: bool = typer.Option(False, "--strict", help="Strict validation mode"),
) -> None:
    """Validate a VSDL document."""
    from pvse.domain.vsdl.validator import VsdlValidator
    import yaml

    data = yaml.safe_load(file.read_text())
    ok, errors = VsdlValidator().validate(data)
    if strict and not ok:
        errors = list(errors)

    if errors:
        typer.echo("Validation failed:", err=True)
        for error in errors:
            typer.echo(f"  - {error}", err=True)
        raise typer.Exit(1)
    else:
        typer.echo("Validation passed!")


@validate_app.command("pipeline")
def validate_pipeline(
    file: Path = typer.Argument(..., help="Pipeline YAML file to validate"),
) -> None:
    """Validate a pipeline definition."""
    from pvse.declarative.pipeline import load_pipeline_from_file

    try:
        pipeline = load_pipeline_from_file(file)
        typer.echo(f"Pipeline '{pipeline.name}' is valid!")
        typer.echo(f"  Stages: {len(pipeline.stages)}")
        typer.echo(f"  Duration: {pipeline.metadata.get('duration_frames', 0)} frames")
    except Exception as e:
        typer.echo(f"Validation failed: {e}", err=True)
        raise typer.Exit(1)


@validate_app.command("assets")
def validate_assets_cmd(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Validate all assets in project."""
    typer.echo("Asset validation not yet implemented")


# =============================================================================
# Asset Commands
# =============================================================================

@asset_app.command("create")
def asset_create(
    name: str = typer.Argument(..., help="Asset name"),
    type: str = typer.Option("character", "--type", "-t", help="Asset type: character, environment, prop"),
    path: Path = typer.Argument(..., help="Path to asset file"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Create a new asset."""
    assets_dir = project / "assets" / f"{type}s"
    assets_dir.mkdir(parents=True, exist_ok=True)

    import shutil
    dest = assets_dir / path.name
    shutil.copy2(path, dest)

    # Create metadata
    metadata = {
        "name": name,
        "type": type,
        "file": path.name,
        "version": "1.0.0",
    }
    import yaml
    meta_path = assets_dir / f"{name}.meta.yaml"
    meta_path.write_text(yaml.dump(metadata, default_flow_style=False))

    typer.echo(f"Created asset: {dest}")
    typer.echo(f"Metadata: {meta_path}")


@asset_app.command("list")
def asset_list(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
    type: Optional[str] = typer.Option(None, "--type", "-t", help="Filter by type"),
) -> None:
    """List all assets in project."""
    assets_dir = project / "assets"
    if not assets_dir.exists():
        typer.echo("No assets directory found")
        return

    types = ["characters", "environments", "props"]
    if type:
        types = [f"{type}s"] if f"{type}s" in types else []

    for t in types:
        type_dir = assets_dir / t
        if type_dir.exists():
            typer.echo(f"\n{t.title()}:")
            for meta_file in type_dir.glob("*.meta.yaml"):
                import yaml
                meta = yaml.safe_load(meta_file.read_text())
                typer.echo(f"  - {meta.get('name', 'Unknown')} ({meta.get('file', 'No file')})")


@asset_app.command("validate")
def asset_validate(
    name: str = typer.Argument(..., help="Asset name to validate"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Validate a specific asset."""
    typer.echo(f"Validating asset: {name}")
    typer.echo("Asset validation not yet implemented")


# =============================================================================
# Style Commands
# =============================================================================

@style_app.command("list")
def style_list(
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """List available style presets."""
    library = StyleLibrary()

    typer.echo("Built-in Styles:")
    for style_type in StyleType:
        presets = library.list_presets(style_type=style_type)
        if presets:
            typer.echo(f"\n  {style_type.value}:")
            for preset in presets:
                typer.echo(f"    - {preset.name}")

    # Project styles
    styles_dir = project / "styles"
    if styles_dir.exists():
        typer.echo("\nProject Styles:")
        for style_file in styles_dir.glob("*.yaml"):
            typer.echo(f"  - {style_file.stem}")


@style_app.command("show")
def style_show(
    name: str = typer.Argument(..., help="Style name to show"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Show style preset details."""
    library = StyleLibrary()
    preset = library.get_preset_by_name(name)

    if not preset:
        # Check project styles
        styles_dir = project / "styles"
        style_file = styles_dir / f"{name}.yaml"
        if style_file.exists():
            import yaml
            data = yaml.safe_load(style_file.read_text())
            typer.echo(json.dumps(data, indent=2))
            return
        typer.echo(f"Style not found: {name}", err=True)
        raise typer.Exit(1)

    typer.echo(json.dumps(preset.to_dict(), indent=2))


@style_app.command("create")
def style_create(
    name: str = typer.Argument(..., help="Style name"),
    base: str = typer.Option("Clean Vector", "--base", "-b", help="Base style to extend"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Create a custom style preset."""
    library = StyleLibrary()
    base_preset = library.get_preset_by_name(base)
    if not base_preset:
        typer.echo(f"Base style not found: {base}", err=True)
        raise typer.Exit(1)

    props = StyleProperties(**base_preset.properties.to_dict())

    preset = AnimationStylePreset(
        name=name.replace("_", " ").title(),
        description=f"Custom style based on {base}",
        style_type=base_preset.style_type,
        properties=props,
        tags=["custom", base_preset.style_type.value],
    )

    styles_dir = project / "styles"
    styles_dir.mkdir(parents=True, exist_ok=True)
    preset_path = styles_dir / f"{name}.yaml"
    import yaml
    preset_path.write_text(yaml.dump(preset.to_dict(), default_flow_style=False))

    typer.echo(f"Created style: {preset_path}")


@style_app.command("export")
def style_export(
    name: str = typer.Argument(..., help="Style name to export"),
    output: Path = typer.Argument(..., help="Output file path"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Export a style preset to file."""
    library = StyleLibrary()
    preset = library.get_preset_by_name(name)

    if not preset:
        styles_dir = project / "styles"
        style_file = styles_dir / f"{name}.yaml"
        if style_file.exists():
            import shutil
            shutil.copy2(style_file, output)
            typer.echo(f"Exported: {output}")
            return
        typer.echo(f"Style not found: {name}", err=True)
        raise typer.Exit(1)

    import yaml
    output.write_text(yaml.dump(preset.to_dict(), default_flow_style=False))
    typer.echo(f"Exported: {output}")


@style_app.command("import")
def style_import(
    file: Path = typer.Argument(..., help="Style file to import"),
    project: Path = typer.Option(Path("."), "--project", "-p", help="Project directory"),
) -> None:
    """Import a style preset from file."""
    import yaml
    import shutil

    data = yaml.safe_load(file.read_text())
    name = data.get("name", file.stem).lower().replace(" ", "_")

    styles_dir = project / "styles"
    styles_dir.mkdir(parents=True, exist_ok=True)
    dest = styles_dir / f"{name}.yaml"
    shutil.copy2(file, dest)

    typer.echo(f"Imported style: {dest}")


# =============================================================================
# Codegen Commands
# =============================================================================

@codegen_app.command("generate")
def codegen_generate(
    schema: Path = typer.Argument(..., help="VSDL schema file"),
    language: str = typer.Option("python", "--language", "-l", help="Target language: python, typescript, go"),
    output: Path = typer.Option(Path("./generated"), "--output", "-o", help="Output directory"),
) -> None:
    """Generate code from VSDL schema."""
    from pvse.codegen.generator import CodeGenerator, CodegenConfig

    config = CodegenConfig(
        schema_path=schema,
        output_dir=output,
        languages=[language],
        generate_cli=False,
        generate_openapi=False,
        generate_validators=False,
    )
    asyncio.run(CodeGenerator(config).generate_all())
    typer.echo(f"Generated {language} code in: {output}")


@codegen_app.command("pipeline")
def codegen_pipeline(
    pipeline: Path = typer.Argument(..., help="Pipeline YAML file"),
    language: str = typer.Option("python", "--language", "-l", help="Target language: python, typescript, go"),
    output: Path = typer.Option(Path("./generated"), "--output", "-o", help="Output directory"),
) -> None:
    """Generate pipeline execution code."""
    typer.echo("Pipeline code generation not yet implemented")


# =============================================================================
# Dev Commands
# =============================================================================

@dev_app.command("server")
def dev_server(
    host: str = typer.Option("127.0.0.1", "--host", help="Host to bind"),
    port: int = typer.Option(8000, "--port", help="Port to bind"),
    reload: bool = typer.Option(True, "--reload/--no-reload", help="Enable hot reload"),
) -> None:
    """Start development server with hot reload."""
    typer.echo(f"Starting dev server on {host}:{port}")
    typer.echo("Development server not yet implemented")


# =============================================================================
# Scaffold Commands
# =============================================================================

@scaffold_app.command("project")
def generate_project(
    name: str = typer.Argument(..., help="Project name"),
    output: Path = typer.Option(Path("."), "--output", "-o", help="Output directory"),
) -> None:
    """Generate a new PVSE project structure."""
    project_dir = output / name
    project_dir.mkdir(parents=True, exist_ok=True)

    # Create directory structure
    dirs = [
        "pipelines",
        "styles",
        "assets/characters",
        "assets/environments",
        "assets/props",
        "scripts",
        "config",
        "tests",
        "plugins/renderers",
        "plugins/styles",
        "plugins/exporters",
    ]
    for d in dirs:
        (project_dir / d).mkdir(parents=True, exist_ok=True)

    # Create pyproject.toml
    pyproject = f'''[build-system]
requires = ["setuptools>=61.0", "wheel"]
build-backend = "setuptools.build_meta"

[project]
name = "{name}"
version = "0.1.0"
description = "PVSE Project"
readme = "README.md"
requires-python = ">=3.10"
dependencies = [
    "pvse>=1.0",
    "pydantic>=2.0",
    "httpx>=0.25",
    "typer>=0.9",
    "pyyaml>=6.0",
    "jinja2>=3.1",
]

[project.optional-dependencies]
dev = [
    "pytest>=7.0",
    "pytest-asyncio>=0.21",
    "black>=23.0",
    "ruff>=0.1",
    "mypy>=1.0",
]

[tool.setuptools.packages.find]
where = ["."]
include = ["*"]

[tool.black]
line-length = 100
target-version = ["py310"]

[tool.ruff]
line-length = 100
target-version = "py310"

[tool.mypy]
python_version = "3.10"
warn_return_any = true
warn_unused_configs = true
'''
    (project_dir / "pyproject.toml").write_text(pyproject)

    # Create README
    readme = f'''# {name}

PVSE Project - Programmatic Visual Storytelling Engine

## Structure
```
{name}/
|-- pipelines/        # Pipeline definitions (YAML)
|-- styles/           # Style presets
|-- assets/           # Characters, environments, props
|-- scripts/          # Script files (Markdown/Fountain)
|-- config/           # Configuration files
|-- tests/            # Test files
`-- plugins/          # Custom plugins
```

## Quick Start
```bash
# Install dependencies
pip install -e ".[dev]"

# Create a pipeline
pvse generate pipeline my_story --template story_to_video

# Run pipeline
pvse run pipelines/my_story.yaml --variables script="scripts/my_story.md"
```

## Development
```bash
# Run tests
pytest

# Format code
black .
ruff check .

# Type check
mypy .
```
'''
    (project_dir / "README.md").write_text(readme, encoding="utf-8")

    # Create default config
    config = {
        "project": {"name": name},
        "render": {"default_renderer": "remotion", "default_profile": "preview"},
        "style": {"default_preset": "clean_vector"},
    }
    import yaml
    (project_dir / "config" / "default.yaml").write_text(yaml.dump(config, default_flow_style=False))

    # Create example pipeline
    typer.echo(f"Created project: {project_dir}")


@scaffold_app.command("style")
def generate_style(
    name: str = typer.Argument(..., help="Style name (e.g., my_brand_style)"),
    base: str = typer.Option("Clean Vector", "--base", "-b", help="Base style to extend"),
    colors: str = typer.Option("", "--colors", "-c", help="Comma-separated hex colors"),
    output: Path = typer.Option(Path("./styles"), "--output", "-o", help="Output directory"),
) -> None:
    """Generate a custom style preset."""
    library = StyleLibrary()
    base_preset = library.get_preset_by_name(base)
    if not base_preset:
        typer.echo(f"Base style not found: {base}", err=True)
        raise typer.Exit(1)

    # Create custom preset
    props = StyleProperties(**base_preset.properties.to_dict())

    palette: Dict[str, Dict[str, str]] | None = None
    if colors:
        color_list = [c.strip() for c in colors.split(",")]
        if len(color_list) >= 1:
            palette = {
                "primary": {"custom_primary": color_list[0]},
            }
            if len(color_list) >= 2:
                palette["secondary"] = {"custom_secondary": color_list[1]}

    preset = AnimationStylePreset(
        name=name.replace("_", " ").title(),
        description=f"Custom style based on {base}",
        style_type=base_preset.style_type,
        properties=props,
        color_palette_override=palette,
        tags=["custom", base_preset.style_type.value],
    )

    output.mkdir(parents=True, exist_ok=True)
    preset_path = output / f"{name}.yaml"
    import yaml
    preset_path.write_text(yaml.dump(preset.to_dict(), default_flow_style=False))

    typer.echo(f"Generated style: {preset_path}")


@scaffold_app.command("renderer")
def generate_renderer(
    name: str = typer.Argument(..., help="Renderer name (e.g., my_custom_renderer)"),
    base: str = typer.Option("remotion", "--base", "-b", help="Base renderer to extend"),
    output: Path = typer.Option(Path("./plugins/renderers"), "--output", "-o", help="Output directory"),
) -> None:
    """Generate a new renderer plugin."""
    class_name = "".join(word.capitalize() for word in name.split("_")) + "Renderer"
    content = (
        '"""{{name}} Renderer Plugin."""\n\n'
        'import asyncio\n'
        'import json\n'
        'import tempfile\n'
        'from pathlib import Path\n'
        'from typing import Any, Callable, Dict, List, Optional\n\n'
        'from pvse.plugins import RendererPlugin, PluginMetadata, PluginCategory, RenderProfile, RenderResult, plugin\n'
        'from pvse.renderer.interface import RenderEstimate\n\n\n'
        '@plugin(\n'
        '    name="{name}",\n'
        '    version="1.0.0",\n'
        '    category=PluginCategory.RENDERER,\n'
        '    description="Custom renderer based on {base}",\n'
        '    capabilities=["2d", "vector"],\n'
        '    supported_profiles=["draft", "preview", "production"],\n'
        '    auto_select_priority=50,\n'
        ')\n'
        'class {class_name}(RendererPlugin):\n'
        '    """Custom renderer based on {base}."""\n\n'
        '    renderer_id = "{name}"\n'
        '    supported_profiles = ["draft", "preview", "production"]\n\n'
        '    def __init__(self, renderer_version: str = "1.0.0", config: Optional[Dict[str, Any]] = None):\n'
        '        super().__init__(config)\n'
        '        self._renderer_version = renderer_version\n'
        '        self._renderer_root = Path(__file__).resolve().parent.parent\n\n'
        '    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:\n'
        '        return []\n\n'
        '    def estimate(self, scene_doc: Dict[str, Any], profile: RenderProfile) -> RenderEstimate:\n'
        '        from pvse.renderer.interface import RenderEstimate\n'
        '        duration_frames = scene_doc.get("duration_frames", 0)\n'
        '        layer_count = sum(\n'
        '            len(shot.get("layers", [])) for shot in scene_doc.get("shots", [])\n'
        '        )\n\n'
        '        estimated_seconds = duration_frames * 0.4\n'
        '        if profile.width >= 3840:\n'
        '            estimated_seconds *= 4.0\n'
        '        if profile.enable_effects:\n'
        '            estimated_seconds *= 1.5\n\n'
        '        peak_memory = layer_count * 60 + 512\n\n'
        '        return RenderEstimate(\n'
        '            estimated_frames=duration_frames,\n'
        '            estimated_cpu_seconds=estimated_seconds,\n'
        '            peak_memory_mb=int(peak_memory),\n'
        '            temp_storage_mb=duration_frames * 4,\n'
        '            supported=True,\n'
        '            warnings=[],\n'
        '        )\n\n'
        '    def compile(\n'
        '        self,\n'
        '        scene_doc: Dict[str, Any],\n'
        '        asset_resolver: Callable[[str, str], str],\n'
        '    ) -> Dict[str, Any]:\n'
        '        import hashlib\n\n'
        '        warnings: List[str] = []\n'
        '        asset_map: Dict[str, str] = {{}}\n\n'
        '        for shot in scene_doc.get("shots", []):\n'
        '            for layer in shot.get("layers", []):\n'
        '                ref = layer.get("asset_ref", {{}})\n'
        '                key = f"{{ref.get(\'asset_id\', \'\')}}:{{ref.get(\'version\', \'\')}}" \n'
        '                if key not in asset_map:\n'
        '                    try:\n'
        '                        asset_map[key] = asset_resolver(\n'
        '                            str(ref.get("asset_id", "")),\n'
        '                            ref.get("version", ""),\n'
        '                        )\n'
        '                    except KeyError:\n'
        '                        warnings.append(f"Asset {{key}} not resolved")\n\n'
        '        canonical = json.dumps(scene_doc, sort_keys=True)\n'
        '        checksums = ":".join(sorted(asset_map.values()))\n'
        '        hash_input = f"{{canonical}}:{{checksums}}:custom_renderer:{{self._renderer_version}}"\n'
        '        input_hash = "sha256:" + hashlib.sha256(hash_input.encode()).hexdigest()\n\n'
        '        canvas = scene_doc.get("canvas", {{}})\n'
        '        props = {{\n'
        '            "scene_id": scene_doc.get("scene_id"),\n'
        '            "duration_frames": scene_doc.get("duration_frames", 0),\n'
        '            "frame_rate": canvas.get("frame_rate", 30),\n'
        '            "canvas": {{\n'
        '                "width": canvas.get("width", 1920),\n'
        '                "height": canvas.get("height", 1080),\n'
        '                "background_color": canvas.get("background_color", "#000000"),\n'
        '            }},\n'
        '            "shots": [\n'
        '                {{\n'
        '                    "shot_id": shot.get("shot_id"),\n'
        '                    "start_frame": shot.get("start_frame", 0),\n'
        '                    "end_frame": shot.get("end_frame", 0),\n'
        '                    "camera": shot.get("camera", {{}}),\n'
        '                    "layers": [\n'
        '                        {{\n'
        '                            "layer_id": layer.get("layer_id"),\n'
        '                            "asset_path": asset_map.get(\n'
        '                                f"{{layer.get(\'asset_ref\', {{}}).get(\'asset_id\', \'\')}}:{{layer.get(\'asset_ref\', {{}}).get(\'version\', \'\')}}",\n'
        '                                "",\n'
        '                            ),\n'
        '                            "z_index": layer.get("z_index", 0),\n'
        '                            "opacity": layer.get("opacity", 1.0),\n'
        '                            "animations": layer.get("animations", []),\n'
        '                        }}\n'
        '                        for layer in shot.get("layers", [])\n'
        '                    ],\n'
        '                }}\n'
        '                for shot in scene_doc.get("shots", [])\n'
        '            ],\n'
        '        }}\n\n'
        '        return {{\n'
        '            "engine": "custom_renderer",\n'
        '            "props": props,\n'
        '            "input_hash": input_hash,\n'
        '            "asset_map": asset_map,\n'
        '            "warnings": warnings,\n'
        '        }}\n\n'
        '    async def render_preview(\n'
        '        self,\n'
        '        job_id: str,\n'
        '        compiled: Dict[str, Any],\n'
        '        profile: RenderProfile,\n'
        '        output_dir: Path,\n'
        '    ) -> RenderResult:\n'
        '        return await self._execute_render(\n'
        '            job_id=job_id,\n'
        '            compiled=compiled,\n'
        '            profile=profile,\n'
        '            output_dir=output_dir,\n'
        '            preview=True,\n'
        '        )\n\n'
        '    async def render_final(\n'
        '        self,\n'
        '        job_id: str,\n'
        '        compiled: Dict[str, Any],\n'
        '        profile: RenderProfile,\n'
        '        output_dir: Path,\n'
        '    ) -> RenderResult:\n'
        '        return await self._execute_render(\n'
        '            job_id=job_id,\n'
        '            compiled=compiled,\n'
        '            profile=profile,\n'
        '            output_dir=output_dir,\n'
        '            preview=False,\n'
        '        )\n\n'
        '    async def _execute_render(\n'
        '        self,\n'
        '        job_id: str,\n'
        '        compiled: Dict[str, Any],\n'
        '        profile: RenderProfile,\n'
        '        output_dir: Path,\n'
        '        preview: bool,\n'
        '    ) -> RenderResult:\n'
        '        duration_frames = compiled.get("props", {{}}).get("duration_frames", 0)\n'
        '        preview = False\n\n'
        '        with tempfile.TemporaryDirectory() as tmpdir:\n'
        '            tmpdir_path = Path(tmpdir)\n'
        '            storyboard_json = tmpdir_path / "storyboard.json"\n'
        '            render_script = tmpdir_path / "render.py"\n'
        '            frames_dir = tmpdir_path / "frames"\n'
        '            frames_dir.mkdir(exist_ok=True)\n\n'
        '            with open(storyboard_json, "w") as f:\n'
        '                json.dump(compiled["props"], f)\n\n'
        '            output_path = output_dir / f"{{job_id}}.mp4"\n'
        '            output_dir.mkdir(parents=True, exist_ok=True)\n\n'
        '            cmd = [\n'
        '                "node",\n'
        '                str(self._renderer_root / "dist" / "render-worker.js"),\n'
        '                str(storyboard_json),\n'
        '                str(output_path),\n'
        '            ]\n\n'
        '            try:\n'
        '                process = await asyncio.create_subprocess_exec(\n'
        '                    *cmd,\n'
        '                    stdout=asyncio.subprocess.PIPE,\n'
        '                    stderr=asyncio.subprocess.PIPE,\n'
        '                    cwd=str(self._renderer_root),\n'
        '                )\n\n'
        '                stdout_data, stderr_data = await process.communicate()\n\n'
        '                if process.returncode != 0:\n'
        '                    return RenderResult(\n'
        '                        job_id=job_id,\n'
        '                        status="failed",\n'
        '                        output_uri=None,\n'
        '                        frames_rendered=0,\n'
        '                        duration_seconds=0.0,\n'
        '                        peak_memory_mb=0,\n'
        '                        errors=[f"Remotion render failed: {{stderr_data.decode()}}"],\n'
        '                        warnings=[],\n'
        '                        metadata={{"renderer": self.renderer_id, "preview": preview}},\n'
        '                    )\n\n'
        '                if not output_path.exists() or output_path.stat().st_size == 0:\n'
        '                    return RenderResult(\n'
        '                        job_id=job_id,\n'
        '                        status="failed",\n'
        '                        output_uri=None,\n'
        '                        frames_rendered=0,\n'
        '                        duration_seconds=0.0,\n'
        '                        peak_memory_mb=0,\n'
        '                        errors=["Remotion produced no output"],\n'
        '                        warnings=[],\n'
        '                        metadata={{"renderer": self.renderer_id, "preview": preview}},\n'
        '                    )\n\n'
        '                return RenderResult(\n'
        '                    job_id=job_id,\n'
        '                    status="completed",\n'
        '                    output_uri=str(output_path),\n'
        '                    frames_rendered=duration_frames,\n'
        '                    duration_seconds=0.0,\n'
        '                    peak_memory_mb=0,\n'
        '                    errors=[],\n'
        '                    warnings=["Remotion container execution"],\n'
        '                    metadata={{\n'
        '                        "renderer": self.renderer_id,\n'
        '                        "renderer_version": self._renderer_version,\n'
        '                        "preview": preview,\n'
        '                    }},\n'
        '                )\n'
        '            except Exception as exc:\n'
        '                return RenderResult(\n'
        '                    job_id=job_id,\n'
        '                    status="failed",\n'
        '                    output_uri=None,\n'
        '                    frames_rendered=0,\n'
        '                    duration_seconds=0.0,\n'
        '                    peak_memory_mb=0,\n'
        '                    errors=[f"Render failed: {{exc}}"],\n'
        '                    warnings=[],\n'
        '                    metadata={{"renderer": self.renderer_id, "preview": preview}},\n'
        '                )\n\n'
        '    async def initialize(self) -> None:\n'
        '        pass\n\n'
        '    async def shutdown(self) -> None:\n'
        '        pass\n\n'
        '    async def cancel(self, job_id: str) -> bool:\n'
        '        return True\n\n'
        '    async def get_status(self, job_id: str) -> RenderResult:\n'
        '        return RenderResult(\n'
        '        job_id=job_id,\n'
        '        status="completed",\n'
        '        output_uri=None,\n'
        '        frames_rendered=0,\n'
        '        duration_seconds=0.0,\n'
        '        peak_memory_mb=0,\n'
        '        errors=[],\n'
        '        warnings=[],\n'
        '        metadata={{}},\n'
        '        )\n\n'
        '    async def cleanup(self, job_id: str) -> None:\n'
        '        pass\n\n'
        '    def _get_render_script(self) -> str:\n'
        '        return "// render script for {name}\\n"\n\n'
    ).format(
        name=name,
        base=base,
        class_name=class_name,
    )

    output.mkdir(parents=True, exist_ok=True)
    plugin_dir = output / name
    plugin_dir.mkdir(exist_ok=True)

    (plugin_dir / "__init__.py").write_text(f'from .{name} import {class_name}\n\n__all__ = ["{class_name}"]\n')
    (plugin_dir / f"{name}.py").write_text(content)

    # Create plugin.yaml manifest
    manifest = {
        "name": name,
        "version": "1.0.0",
        "category": "renderer",
        "base": base,
        "entry_point": f"{name}.{class_name}",
        "description": f"Custom renderer based on {base}",
    }
    import yaml
    (plugin_dir / "plugin.yaml").write_text(yaml.dump(manifest, default_flow_style=False))

    typer.echo(f"Generated renderer plugin: {plugin_dir}")


# =============================================================================
# Register sub-apps using add_typer (Typer 0.29+)
# =============================================================================
app.add_typer(generate_app, name="generate")
app.add_typer(run_app, name="run")
app.add_typer(validate_app, name="validate")
app.add_typer(asset_app, name="asset")
app.add_typer(style_app, name="style")
app.add_typer(codegen_app, name="codegen")
app.add_typer(dev_app, name="dev")
app.add_typer(scaffold_app, name="scaffold")


# =============================================================================
# Main entry point
# =============================================================================

if __name__ == "__main__":
    app()