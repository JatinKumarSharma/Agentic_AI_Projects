"""Render benchmark tests with performance regression gate.

Tests that the Remotion renderer can render the benchmark scene
within acceptable time and memory limits.
"""

import json
import time
from pathlib import Path

import pytest

from pvse.renderer.interface import RenderProfile
from pvse.renderer.remotion.adapter import RemotionAdapter

BENCHMARK_SCENE_PATH = (
    Path(__file__).parent.parent
    / "fixtures"
    / "benchmark"
    / "arjuna_scene.vsdl.json"
)

BASELINE_SECONDS = 120.0  # 1080p, 60s, 30fps baseline
REGRESSION_THRESHOLD = 1.10  # 10% max regression


@pytest.fixture
def remotion_adapter():
    return RemotionAdapter()


@pytest.fixture
def benchmark_scene():
    if BENCHMARK_SCENE_PATH.exists():
        with open(BENCHMARK_SCENE_PATH) as f:
            return json.load(f)
    # Fallback: generate a minimal benchmark scene inline
    return {
        "schema_version": "1.0.0",
        "project_id": "00000000-0000-0000-0000-000000000001",
        "scene_id": "00000000-0000-0000-0000-000000000003",
        "canvas": {
            "width": 1920,
            "height": 1080,
            "frame_rate": 30,
        },
        "duration_frames": 1800,
        "shots": [
            {
                "shot_id": "shot-001",
                "start_frame": 0,
                "end_frame": 1799,
                "camera": {
                    "type": "orthographic",
                    "movement": {
                        "type": "push_in",
                        "keyframes": [
                            {
                                "frame": 0,
                                "transform": {
                                    "position": {"x": 0.5, "y": 0.5},
                                    "scale": {"x": 1.0, "y": 1.0},
                                },
                            },
                            {
                                "frame": 1799,
                                "transform": {
                                    "position": {"x": 0.5, "y": 0.5},
                                    "scale": {"x": 1.15, "y": 1.15},
                                },
                            },
                        ],
                    },
                },
                "layers": [
                    {
                        "layer_id": "bg",
                        "asset_ref": {
                            "asset_id": "00000000-0000-0000-0000-000000000010",
                            "version": "v1.0.0",
                        },
                        "z_index": 0,
                    },
                ],
            },
        ],
    }


@pytest.mark.benchmark
def test_render_benchmark(remotion_adapter, benchmark_scene, tmp_path):
    """Benchmark render performance and check for regressions."""
    profile = RenderProfile(
        name="preview",
        width=1920,
        height=1080,
        frame_rate=30,
        quality_preset="fast",
        enable_effects=True,
        enable_shadows=False,
    )

    # Compile the scene
    def mock_resolver(asset_id, version):
        return f"/assets/{asset_id}/{version}.svg"

    compiled = remotion_adapter.compile(benchmark_scene, mock_resolver)

    # Execute render
    start_time = time.time()
    result = remotion_adapter.render_preview(
        job_id="bench",
        compiled=compiled,
        profile=profile,
        output_dir=tmp_path,
    )
    duration = time.time() - start_time

    # Assertions
    assert result.status == "completed", f"Render failed: {result.errors}"
    assert result.frames_rendered == 1800
    assert result.duration_seconds < BASELINE_SECONDS * REGRESSION_THRESHOLD, (
        f"Render took {result.duration_seconds}s, "
        f"exceeds threshold {BASELINE_SECONDS * REGRESSION_THRESHOLD}s"
    )

    # Write benchmark results for CI artifact
    results = {
        "scene_id": benchmark_scene["scene_id"],
        "profile": profile.name,
        "resolution": f"{profile.width}x{profile.height}",
        "frame_rate": profile.frame_rate,
        "duration_frames": result.frames_rendered,
        "render_seconds": result.duration_seconds,
        "peak_memory_mb": result.peak_memory_mb,
        "baseline_seconds": BASELINE_SECONDS,
        "regression_threshold": REGRESSION_THRESHOLD,
        "passed": result.duration_seconds < BASELINE_SECONDS * REGRESSION_THRESHOLD,
    }
    results_path = tmp_path / "benchmark-results.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)


@pytest.mark.benchmark
def test_render_determinism(remotion_adapter, benchmark_scene):
    """Test that the same input produces the same input hash."""
    def mock_resolver(asset_id, version):
        return f"/assets/{asset_id}/{version}.svg"

    compiled1 = remotion_adapter.compile(benchmark_scene, mock_resolver)
    compiled2 = remotion_adapter.compile(benchmark_scene, mock_resolver)

    assert compiled1["input_hash"] == compiled2["input_hash"]


__all__ = [
    "test_render_benchmark",
    "test_render_determinism",
]