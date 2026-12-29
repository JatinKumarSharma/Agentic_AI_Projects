r"""Blender renderer adapter implementation.

Compiles VSDL scenes to a Blender IR and executes rendering via the
`blender` CLI binary, located from PVSE_BLENDER_EXE, PATH, or common install dirs.
"""

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any, Callable, Dict, List

from pvse.renderer.external_base import ExternalEngineAdapter
from pvse.renderer.interface import RenderEstimate, RenderProfile, RenderResult


def _blender_candidates() -> List[str]:
    repo_root = Path(__file__).resolve().parents[4]
    paths = [
        r"C:\Users\Jatin\AppData\Local\Temp\opencode\blender_install\blender-4.5.1-windows-x64\blender.exe",
        "/usr/bin/blender",
        "/usr/local/bin/blender",
        "/snap/bin/blender",
        "/opt/blender/blender",
        "/Applications/Blender.app/Contents/MacOS/Blender",
        str(Path(sys.executable).resolve().parent / "blender"),
        str(Path(sys.executable).parent / "blender"),
        str(Path.home() / ".local" / "bin" / "blender"),
    ]
    for tools_dir in (repo_root.parent / "tools", repo_root / "tools"):
        paths.extend(str(p) for p in sorted(tools_dir.glob("blender*/blender")))
    return paths


def _find_blender_exe() -> str | None:
    configured = os.environ.get("PVSE_BLENDER_EXE")
    if configured:
        return configured
    found = shutil.which("blender")
    if found:
        return found
    return next((c for c in _blender_candidates() if os.path.exists(c)), None)


class BlenderAdapter(ExternalEngineAdapter):
    """Blender-based renderer adapter for 3D scene composition."""

    renderer_id = "blender"
    supported_profiles = ["draft", "preview", "production"]

    # Resolved from PVSE_BLENDER_EXE, PATH, common install dirs or workspace tools.
    BLENDER_EXE = _find_blender_exe()

    @property
    def capabilities(self) -> Dict[str, Any]:
        return {
            "max_resolution": {"width": 7680, "height": 4320},
            "supported_formats": ["mp4", "exr", "blend"],
            "max_layers_per_shot": 50,
            "supports_camera_movement": True,
            "supports_audio": False,
            "supports_3d": True,
            "supports_vector": False,
            "cpu_only": False,
        }

    def validate(self, scene_doc: Dict[str, Any]) -> List[str]:
        """Check for features Blender cannot support."""
        unsupported: List[str] = []
        for shot in scene_doc.get("shots", []):
            for layer in shot.get("layers", []):
                asset_ref = layer.get("asset_ref") or {}
                asset_format = asset_ref.get("format")
                if asset_format and asset_format not in self.capabilities["supported_formats"]:
                    unsupported.append(
                        f"Shot {shot.get('shot_id')}: asset format {asset_format} not supported by Blender"
                    )
        return unsupported

    def estimate(
        self,
        scene_doc: Dict[str, Any],
        profile: RenderProfile,
    ) -> RenderEstimate:
        """Estimate render cost for a Blender scene."""
        duration_frames = scene_doc.get("duration_frames", 0)
        # Blender scenes are more expensive per frame (3D)
        estimated_seconds = duration_frames * 2.0
        if profile.width >= 3840:
            estimated_seconds *= 4.0  # 4K is ~4x the pixels

        layer_count = sum(len(shot.get("layers", [])) for shot in scene_doc.get("shots", []))
        peak_memory = layer_count * 120 + 512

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
        """Compile VSDL to a Blender IR."""
        canonical = json.dumps(scene_doc, sort_keys=True)
        input_hash = "sha256:" + hashlib.sha256(canonical.encode()).hexdigest()
        return {
            "engine": "blender",
            "scene": scene_doc,
            "input_hash": input_hash,
            "warnings": [],
        }

    def _render_with_blender(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
        preview: bool,
    ) -> RenderResult:
        """Execute Blender render in background mode."""
        scene_doc = compiled["scene"]
        duration_frames = scene_doc.get("duration_frames", 0)

        # Create temp files for the storyboard JSON and render script
        with tempfile.TemporaryDirectory() as tmpdir:
            tmpdir_path = Path(tmpdir)
            storyboard_json = tmpdir_path / "storyboard.json"
            render_script = tmpdir_path / "render.py"
            frames_dir = tmpdir_path / "frames"
            frames_dir.mkdir(exist_ok=True)

            # Write storyboard JSON
            with open(storyboard_json, "w") as f:
                json.dump(scene_doc, f)

            # Write Blender render script (uses the proven approach)
            script_content = self._blender_render_script()
            render_script.write_text(script_content)

            # Output video path
            output_video = output_dir / f"{job_id}.mp4"

            # Run Blender
            cmd = [
                self.BLENDER_EXE or "blender",
                "--background",
                "--python", str(render_script),
                "--", str(storyboard_json), str(output_video)
            ]

            try:
                result = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=max(300, duration_frames * 15),
                )
            except subprocess.TimeoutExpired:
                return RenderResult(
                    job_id=job_id,
                    status="failed",
                    output_uri=None,
                    frames_rendered=0,
                    duration_seconds=0.0,
                    peak_memory_mb=0,
                    errors=["Blender render timed out"],
                    warnings=[],
                    metadata={"renderer": self.renderer_id, "preview": preview},
                )

            if result.returncode != 0:
                return RenderResult(
                    job_id=job_id,
                    status="failed",
                    output_uri=None,
                    frames_rendered=0,
                    duration_seconds=0.0,
                    peak_memory_mb=0,
                    errors=[f"Blender failed: {result.stderr[-2000:]}"],
                    warnings=[],
                    metadata={"renderer": self.renderer_id, "preview": preview},
                )

            # Verify output exists
            if not output_video.exists() or output_video.stat().st_size == 0:
                return RenderResult(
                    job_id=job_id,
                    status="failed",
                    output_uri=None,
                    frames_rendered=0,
                    duration_seconds=0.0,
                    peak_memory_mb=0,
                    errors=["Blender produced no output video"],
                    warnings=[],
                    metadata={"renderer": self.renderer_id, "preview": preview},
                )

            return RenderResult(
                job_id=job_id,
                status="completed",
                output_uri=str(output_video),
                frames_rendered=duration_frames,
                duration_seconds=0.0,  # would need to parse logs for actual time
                peak_memory_mb=0,
                errors=[],
                warnings=[],
                metadata={
                    "renderer": self.renderer_id,
                    "renderer_version": "4.5.1",
                    "preview": preview,
                },
            )

    def _blender_render_script(self) -> str:
        """Return the Blender Python script for storyboard rendering."""
        # Use raw string to avoid unicode escape issues with Windows paths
        return r'''"""Blender script: compose a storyboard (2D vector layers via 2D curves,
3D element layers via mesh primitives) and render it to an MP4.
Usage: blender --background --python <this_script.py> -- <input.json> <output.mp4>
"""

import json
import math
import sys
import os

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
input_json = argv[0] if len(argv) > 0 else "storyboard.json"
output_video = argv[1] if len(argv) > 1 else "storyboard.mp4"

with open(input_json) as f:
    data = json.load(f)

# ---------------------------------------------------------------- scene reset
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene

scene.render.engine = "BLENDER_EEVEE_NEXT"
scene.render.resolution_x = data["canvas"]["width"]
scene.render.resolution_y = data["canvas"]["height"]
scene.render.resolution_percentage = 100
scene.frame_start = 1
scene.frame_end = data["duration_frames"]
scene.render.image_settings.file_format = "PNG"
frames_dir = os.path.dirname(output_video) or "."
os.makedirs(frames_dir, exist_ok=True)
scene.render.filepath = os.path.join(frames_dir, "frame_####.png")

# world background
world = bpy.data.worlds.new("World")
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.05, 0.05, 0.08, 1)
bg.inputs[1].default_value = 1.0
scene.world = world


# ---------------------------------------------------------------- helpers
def rect_points(x, y, w, h):
    return [(x, y), (x + w, y), (x + w, y + h), (x, y + h), (x, y)]


def ellipse_points(cx, cy, rx, ry, n=48):
    pts = []
    for i in range(n):
        ang = 2 * math.pi * i / n
        pts.append((cx + rx * math.cos(ang), cy + ry * math.sin(ang)))
    return pts


def add_2d_layer(layer):
    """Add a 2D vector layer (2D curve with poly spline)."""
    shape = layer.get("shape")
    if shape == "rect":
        pts = rect_points(layer["x"], layer["y"], layer["w"], layer["h"])
    elif shape == "ellipse":
        pts = ellipse_points(layer["cx"], layer["cy"], layer["rx"], layer["ry"])
    else:
        raise ValueError(f"Unsupported 2D shape: {shape}")

    cu = bpy.data.curves.new(layer["layer_id"], type="CURVE")
    cu.dimensions = "2D"
    spl = cu.splines.new("POLY")
    spl.points.add(len(pts) - 1)
    for i, co in enumerate(pts):
        spl.points[i].co = (co[0], co[1], 0.0, 1.0)
    obj = bpy.data.objects.new(layer["layer_id"], cu)
    scene.collection.objects.link(obj)


def add_3d_layer(layer):
    shape = layer.get("shape")
    layer_id = layer["layer_id"]
    if shape == "cube":
        size = layer.get("size", 2.0)
        bpy.ops.mesh.primitive_cube_add(size=size, location=layer.get("location", (0, 0, 0)))
    elif shape == "sphere":
        radius = layer.get("radius", 1.0)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=radius, location=layer.get("location", (0, 0, 0)))
    elif shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=4.0, location=(0, 0, -0.5))
    else:
        raise ValueError(f"Unsupported 3D shape: {shape}")

    # Rename the created object to layer_id
    obj = bpy.context.active_object
    if obj:
        obj.name = layer_id


# ---------------------------------------------------------------- camera
cam_data = bpy.data.cameras.new("Camera")
cam = bpy.data.objects.new("Camera", cam_data)
scene.collection.objects.link(cam)
cam.location = (0.0, 0.0, 6.0)
cam.rotation_euler = (0.0, 0.0, 0.0)
scene.camera = cam

# keyframe camera dolly per shot
for shot in data["shots"]:
    z_start = shot["camera"]["z_start"]
    z_end = shot["camera"]["z_end"]
    cam.location = (0.0, 0.0, z_start)
    cam.keyframe_insert(data_path="location", frame=shot["start_frame"])
    cam.location = (0.0, 0.0, z_end)
    cam.keyframe_insert(data_path="location", frame=shot["end_frame"])

# ---------------------------------------------------------------- layers
for shot in data["shots"]:
    for layer in shot.get("layers", []):
        if layer["type"] == "2d":
            add_2d_layer(layer)
        else:
            add_3d_layer(layer)

# Camera interpolation
if cam.animation_data and cam.animation_data.action:
    for fcurve in cam.animation_data.action.fcurves:
        for kp in fcurve.keyframe_points:
            kp.interpolation = "LINEAR"

# ---------------------------------------------------------------- layer animations
def apply_animation_tracks(shot_data, scene):
    """Apply animation tracks to layer objects in the shot."""
    animations = shot_data.get("animations", {})
    for layer_id, tracks in animations.items():
        obj = bpy.data.objects.get(layer_id)
        if not obj:
            print(f"Warning: Layer object '{layer_id}' not found for animation")
            continue

        for track in tracks:
            prop = track.get("property")
            keyframes = track.get("keyframes", [])
            if not keyframes:
                continue

            # Map VSDL property to Blender property path
            prop_map = {
                "transform.position.x": "location",
                "transform.position.y": "location",
                "transform.rotation": "rotation_euler",
                "transform.scale.x": "scale",
                "transform.scale.y": "scale",
                "transform.anchor.x": "location",  # approximate
                "transform.anchor.y": "location",
                "opacity": "color",  # would need material setup
            }

            if prop not in prop_map:
                print(f"Warning: Unsupported animation property '{prop}'")
                continue

            blender_prop = prop_map[prop]
            is_rotation = prop == "transform.rotation"
            is_scale = prop in ("transform.scale.x", "transform.scale.y")

            for kf in keyframes:
                frame = kf.get("frame")
                value = kf.get("value")
                if frame is None or value is None:
                    continue

                # For vector properties, we need to handle component-wise
                if blender_prop == "location" and prop == "transform.position.x":
                    obj.location.x = value
                    obj.keyframe_insert(data_path="location", frame=frame, index=0)
                elif blender_prop == "location" and prop == "transform.position.y":
                    obj.location.y = value
                    obj.keyframe_insert(data_path="location", frame=frame, index=1)
                elif blender_prop == "rotation_euler" and prop == "transform.rotation":
                    obj.rotation_euler.z = math.radians(value)
                    obj.keyframe_insert(data_path="rotation_euler", frame=frame, index=2)
                elif blender_prop == "scale":
                    if prop == "transform.scale.x":
                        obj.scale.x = value
                        obj.keyframe_insert(data_path="scale", frame=frame, index=0)
                    elif prop == "transform.scale.y":
                        obj.scale.y = value
                        obj.keyframe_insert(data_path="scale", frame=frame, index=1)

                # Set interpolation
                easing = kf.get("easing", "linear")
                if easing != "linear" and obj.animation_data and obj.animation_data.action:
                    for fcurve in obj.animation_data.action.fcurves:
                        for kp in fcurve.keyframe_points:
                            if kp.co.x == frame:
                                kp.interpolation = "BEZIER"
                                if easing == "ease_in":
                                    kp.handle_left_type = "AUTO_CLAMPED"
                                    kp.handle_right_type = "AUTO_CLAMPED"
                                elif easing == "ease_out":
                                    kp.handle_left_type = "AUTO_CLAMPED"
                                    kp.handle_right_type = "AUTO_CLAMPED"
                                elif easing == "ease_in_out":
                                    kp.handle_left_type = "AUTO_CLAMPED"
                                    kp.handle_right_type = "AUTO_CLAMPED"

# Apply animations for each shot
for shot in data["shots"]:
    apply_animation_tracks(shot, scene)

print("Blender storyboard scene built: %d frames" % (scene.frame_end - scene.frame_start + 1))

# render animation to frames
bpy.ops.render.render(animation=True)
print("Blender render finished:", output_video)

'''

    async def render_preview(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render a preview using Blender."""
        return self._render_with_blender(job_id, compiled, profile, output_dir, preview=True)

    async def render_final(
        self,
        job_id: str,
        compiled: Dict[str, Any],
        profile: RenderProfile,
        output_dir: Path,
    ) -> RenderResult:
        """Render final-quality output using Blender."""
        return self._render_with_blender(job_id, compiled, profile, output_dir, preview=False)


__all__ = ["BlenderAdapter"]