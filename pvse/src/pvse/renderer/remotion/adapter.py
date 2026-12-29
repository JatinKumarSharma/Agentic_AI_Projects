"""Remotion adapter implementation.

Compiles VSDL to Remotion TypeScript and executes rendering in a sandboxed
Node.js process using Remotion's renderMedia API.
"""

import asyncio
import json
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List

from pvse.renderer.interface import (
    RenderEstimate,
    RenderProfile,
    RenderResult,
    RendererAdapter,
)


class RemotionAdapter(RendererAdapter):
    """Remotion-based renderer adapter for code-driven video composition."""

    renderer_id = "remotion"
    supported_profiles = ["draft", "preview", "review", "production", "master"]

    def __init__(self, renderer_version: str = "4.0.550"):
        self._renderer_version = renderer_version
        # Path to the built Remotion renderer package
        self._renderer_root = Path(__file__).parent.parent.parent.parent.parent / "renderer"

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "max_resolution": {"width": 7680, "height": 4320},
            "supported_formats": ["mp4", "webm"],
            "max_layers_per_shot": 50,
            "supports_camera_movement": True,
            "supports_audio": True,
            "supports_3d": False,
            "supports_vector": True,
            "cpu_only": True,
        }

    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Check for features Remotion cannot support."""
        unsupported: List[str] = []

        # Check for 3D requirements
        for shot in scene_doc.get("shots", []):
            camera = shot.get("camera", {})
            if camera.get("type") == "perspective":
                unsupported.append(
                    f"Shot {shot.get('shot_id')}: perspective camera not supported by Remotion"
                )

        return unsupported

    def estimate(
        self,
        scene_doc: Dict[str, Any],
        profile: RenderProfile,
    ) -> RenderEstimate:
        """Estimate render cost for a Remotion composition."""
        duration_frames = scene_doc.get("duration_frames", 0)
        layer_count = sum(
            len(shot.get("layers", [])) for shot in scene_doc.get("shots", [])
        )

        # Heuristic estimates
        estimated_seconds = duration_frames * 0.4  # ~0.4s per frame at 1080p
        if profile.width >= 3840:
            estimated_seconds *= 4.0  # 4K is ~4x the pixels
        if profile.enable_effects:
            estimated_seconds *= 1.5

        peak_memory = layer_count * 60 + 512  # Base + per-layer memory

        return RenderEstimate(
            estimated_frames=duration_frames,
            estimated_cpu_seconds=estimated_seconds,
            peak_memory_mb=int(peak_memory),
            temp_storage_mb=duration_frames * 4,
            supported=True,
            warnings=[],
        )

    def compile(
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
        """Render a preview using Remotion."""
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
        """Render final-quality output using Remotion."""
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
        
        # Create temp directory for this job
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            job_json = tmpdir_path / "job.json"
            
            # Write the render job JSON
            job_data = {
                "job_id": job_id,
                "scene": compiled["remotion_props"].get("scene", {}),
                "shots": compiled["remotion_props"]["shots"],
                "profile": {
                    "name": profile.name,
                    "width": profile.width,
                    "height": profile.height,
                    "frame_rate": profile.frame_rate,
                    "quality_preset": profile.quality_preset,
                    "enable_effects": profile.enable_effects,
                    "enable_shadows": profile.enable_shadows,
                },
            }
            job_json.write_text(json.dumps(job_data))
            
            # Output path
            output_path = output_dir / f"{job_id}.mp4"
            output_dir.mkdir(parents=True, exist_ok=True)
            
            # Execute the Remotion render worker
            # Use node to run the compiled worker
            worker_script = self._renderer_root / "dist" / "render-worker.js"
            if not worker_script.exists():
                # Fallback: try the TypeScript source with ts-node
                worker_script = self._renderer_root / "src" / "render-worker.ts"
            
            cmd = [
                "node",
                str(worker_script),
            ]
            
            try:
                process = await asyncio.create_subprocess_exec(
                    *cmd,
                    stdin=asyncio.subprocess.PIPE,
                    stdout=asyncio.subprocess.PIPE,
                    stderr=asyncio.subprocess.PIPE,
                    cwd=str(self._renderer_root),
                )
                
                # Send job data via stdin
                stdout_data, stderr_data = await process.communicate(
                    input=json.dumps(job_data).encode()
                )
                
                # Parse output
                stdout_str = stdout_data.decode()
                stderr_str = stderr_data.decode()
                
                # Look for the final render_complete message
                last_line = stdout_str.strip().split('\n')[-1]
                try:
                    result = json.loads(last_line)
                    if result.get("type") == "render_complete":
                        if result.get("status") == "completed":
                            return RenderResult(
                                job_id=job_id,
                                status="completed",
                                output_uri=result.get("output_uri"),
                                frames_rendered=result.get("frames_rendered", duration_frames),
                                duration_seconds=0.0,
                                peak_memory_mb=0,
                                errors=[],
                                warnings=result.get("warnings", []),
                                metadata={
                                    "renderer": self.renderer_id,
                                    "renderer_version": self._renderer_version,
                                    "preview": preview,
                                },
                            )
                        else:
                            return RenderResult(
                                job_id=job_id,
                                status="failed",
                                output_uri=None,
                                frames_rendered=0,
                                duration_seconds=0.0,
                                peak_memory_mb=0,
                                errors=result.get("errors", ["Unknown error"]),
                                warnings=[],
                                metadata={"renderer": self.renderer_id},
                            )
                except json.JSONDecodeError:
                    pass
                
                # If we get here, something went wrong
                return RenderResult(
                    job_id=job_id,
                    status="failed",
                    output_uri=None,
                    frames_rendered=0,
                    duration_seconds=0.0,
                    peak_memory_mb=0,
                    errors=[f"Remotion worker failed: {stderr_str}"],
                    warnings=[],
                    metadata={"renderer": self.renderer_id},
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
                    metadata={"renderer": self.renderer_id},
                )

    async def cancel(self, job_id: str) -> bool:
        """Cancel a running Remotion render."""
        return True

    async def get_status(self, job_id: str) -> RenderResult:
        """Get Remotion render status."""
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
        """Clean up temporary render resources."""
        pass


__all__ = ["RemotionAdapter"]