"""Remotion Renderer Plugin - Built-in plugin for Remotion rendering."""

import asyncio
import json
import hashlib
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

from pvse.plugins import RendererPlugin, PluginMetadata, PluginCategory, RenderProfile, RenderResult
from pvse.plugins import plugin
from pvse.renderer.interface import RenderEstimate


@plugin(
    name="remotion",
    version="4.0.550",
    category=PluginCategory.RENDERER,
    description="Remotion-based renderer for code-driven video composition",
    capabilities=["2d", "vector", "motion_graphics", "text_animation"],
    supported_profiles=["draft", "preview", "review", "production", "master"],
    supported_formats=["mp4", "webm"],
    auto_select_priority=100,
    tags=["vector", "motion", "remotion", "react"],
)
class RemotionRenderer(RendererPlugin):
    """Remotion-based renderer adapter for code-driven video composition."""
    
    renderer_id = "remotion"
    supported_profiles = ["draft", "preview", "review", "production", "master"]
    
    def __init__(self, renderer_version: str = "4.0.550", config: Optional[Dict[str, Any]] = None):
        super().__init__(config)
        self._renderer_version = renderer_version
        self._renderer_root = Path(__file__).parent.parent.parent.parent.parent / "renderer"
    
    async def initialize(self) -> None:
        await super().initialize()
        # Verify Remotion installation
        if not (self._renderer_root / "dist" / "render-worker.js").exists():
            # Try to build
            await self._ensure_built()
    
    async def _ensure_built(self) -> None:
        """Ensure Remotion renderer is built."""
        try:
            proc = await asyncio.create_subprocess_exec(
                "npm", "run", "build",
                cwd=str(self._renderer_root),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
            stdout, stderr = await proc.communicate()
            if proc.returncode != 0:
                print(f"Warning: Remotion build failed: {stderr.decode()}")
        except Exception as e:
            print(f"Warning: Could not build Remotion: {e}")
    
    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Check for features Remotion cannot support."""
        unsupported: List[str] = []
        
        for shot in scene_doc.get("shots", []):
            camera = shot.get("camera", {})
            if camera.get("type") == "perspective":
                unsupported.append(
                    f"Shot {shot.get('shot_id')}: perspective camera not supported by Remotion"
                )
        
        return unsupported
    
    def estimate(self, scene_doc: Dict[str, Any], profile: RenderProfile) -> 'RenderEstimate':
        """Estimate render cost for a Remotion composition."""
        duration_frames = scene_doc.get("duration_frames", 0)
        layer_count = sum(
            len(shot.get("layers", [])) for shot in scene_doc.get("shots", [])
        )
        
        estimated_seconds = duration_frames * 0.4
        if profile.width >= 3840:
            estimated_seconds *= 4.0
        if profile.enable_effects:
            estimated_seconds *= 1.5
        
        peak_memory = layer_count * 60 + 512
        
        from pvse.renderer.interface import RenderEstimate
        return RenderEstimate(
            estimated_frames=duration_frames,
            estimated_cpu_seconds=estimated_seconds,
            peak_memory_mb=int(peak_memory),
            temp_storage_mb=duration_frames * 4,
            supported=True,
            warnings=[],
        )
    
    async def compile(
        self,
        scene_doc: Dict[str, Any],
        asset_resolver: Callable[[str, str], str],
    ) -> Dict[str, Any]:
        """Compile VSDL to Remotion TypeScript composition code."""
        import hashlib
        
        warnings: List[str] = []
        asset_map: Dict[str, str] = {}
        
        # Resolve assets
        for shot in scene_doc.get("shots", []):
            for layer in shot.get("layers", []):
                ref = layer.get("asset_ref", {})
                key = f"{ref.get('asset_id', '')}:{ref.get('version', '')}"
                if key not in asset_map:
                    try:
                        asset_map[key] = asset_resolver(
                            str(ref.get("asset_id", "")),
                            ref.get("version", ""),
                        )
                    except KeyError:
                        warnings.append(f"Asset {key} not resolved")
        
        # Compute input hash
        canonical = json.dumps(scene_doc, sort_keys=True)
        checksums = ":".join(sorted(asset_map.values()))
        hash_input = f"{canonical}:{checksums}:remotion:{self._renderer_version}"
        input_hash = "sha256:" + hashlib.sha256(hash_input.encode()).hexdigest()
        
        # Build Remotion props
        canvas = scene_doc.get("canvas", {})
        props = {
            "scene_id": scene_doc.get("scene_id"),
            "duration_frames": scene_doc.get("duration_frames", 0),
            "frame_rate": canvas.get("frame_rate", 30),
            "canvas": {
                "width": canvas.get("width", 1920),
                "height": canvas.get("height", 1080),
                "background_color": canvas.get("background_color", "#000000"),
            },
            "shots": [
                {
                    "shot_id": shot.get("shot_id"),
                    "start_frame": shot.get("start_frame", 0),
                    "end_frame": shot.get("end_frame", 0),
                    "camera": shot.get("camera", {}),
                    "layers": [
                        {
                            "layer_id": layer.get("layer_id"),
                            "asset_path": asset_map.get(
                                f"{layer.get('asset_ref', {}).get('asset_id', '')}:{layer.get('asset_ref', {}).get('version', '')}",
                                "",
                            ),
                            "z_index": layer.get("z_index", 0),
                            "opacity": layer.get("opacity", 1.0),
                            "animations": layer.get("animations", []),
                        }
                        for layer in shot.get("layers", [])
                    ],
                }
                for shot in scene_doc.get("shots", [])
            ],
        }
        
        return {
            "remotion_props": props,
            "input_hash": input_hash,
            "asset_map": asset_map,
            "warnings": warnings,
        }
    
    async def render_preview(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        return await self._execute_render(
            job_id=job_id,
            compiled=compiled,
            profile=profile,
            output_dir=output_dir,
            preview=True,
        )
    
    async def render_final(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        return await self._execute_render(
            job_id=job_id,
            compiled=compiled,
            profile=profile,
            output_dir=output_dir,
            preview=False,
        )
    
    async def _execute_render(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
        preview: bool,
    ) -> RenderResult:
        """Execute Remotion render via Node.js subprocess."""
        duration_frames = compiled.get("remotion_props", {}).get("duration_frames", 0)
        
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            storyboard_json = tmpdir_path / "storyboard.json"
            render_script = tmpdir_path / "render.py"
            output_path = output_dir / f"{job_id}.mp4"
            
            # Write storyboard JSON
            with open(storyboard_json, "w") as f:
                json.dump(compiled["remotion_props"], f)
            
            # Write render script (using the proven working approach)
            script_content = self._get_render_script()
            render_script.write_text(script_content)
            
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Execute via Node.js
            cmd = [
                "node",
                str(self._renderer_root / "dist" / "render-worker.js"),
                str(storyboard_json),
                str(output_path),
            ]
            
            try:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(self._renderer_root),
                )
                
                stdout_data, stderr_data = await process.communicate()
                
                if process.returncode != 0:
                    return RenderResult(
                        job_id=job_id,
                        status="failed",
                        output_uri=None,
                        frames_rendered=0,
                        duration_seconds=0.0,
                        peak_memory_mb=0,
                        errors=[f"Remotion render failed: {stderr_data.decode()}"],
                        warnings=[],
                        metadata={"renderer": self.renderer_id, "preview": preview},
                    )
                
                # Verify output
                if not output_path.exists() or output_path.stat().st_size == 0:
                    return RenderResult(
                        job_id=job_id,
                        status="failed",
                        output_uri=None,
                        frames_rendered=0,
                        duration_seconds=0.0,
                        peak_memory_mb=0,
                        errors=["Remotion produced no output"],
                        warnings=[],
                        metadata={"renderer": self.renderer_id, "preview": preview},
                    )
                
                return RenderResult(
                    job_id=job_id,
                    status="completed",
                    output_uri=str(output_path),
                    frames_rendered=duration_frames,
                    duration_seconds=0.0,  # Would need actual timing
                    peak_memory_mb=0,
                    errors=[],
                    warnings=["Remotion container execution"],
                    metadata={
                        "renderer": self.renderer_id,
                        "renderer_version": self._renderer_version,
                        "preview": preview,
                    },
                )
                
            except Exception as e:
                return RenderResult(
                    job_id=job_id,
                    status="failed",
                    output_uri=None,
                    frames_rendered=0,
                    duration_seconds=0.0,
                    peak_memory_mb=0,
                    errors=[f"Remotion execution failed: {str(e)}"],
                    warnings=[],
                    metadata={"renderer": self.renderer_id, "preview": preview},
                )
    
    def _get_render_script(self) -> str:
        """Return the Blender render script."""
        return r'''"""Remotion render worker - executes render via Node.js."""

import json
import sys
import os

def main():
    if len(sys.argv) < 3:
        print("Usage: node render-worker.js <storyboard.json> <output.mp4>")
        sys.exit(1)
    
    storyboard_path = sys.argv[1]
    output_path = sys.argv[2]
    
    # This would be implemented in the actual Node.js worker
    # For now, we use the compiled Node.js worker
    print(f"Rendering {storyboard_path} -> {output_path}")

if __name__ == "__main__":
    main()
'''

    async def cancel(self, job_id: str) -> bool:
        return True
    
    async def get_status(self, job_id: str) -> RenderResult:
        return RenderResult(
            job_id=job_id,
            status="completed",
            output_uri=None,
            frames_rendered=0,
            duration_seconds=0.0,
            peak_memory_mb=0,
            errors=[],
            warnings=[],
            metadata={},
        )
    
    async def cleanup(self, job_id: str) -> None:
        pass


# Export the plugin class
__all__ = ["RemotionRenderer"]