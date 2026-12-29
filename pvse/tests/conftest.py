"""Pytest configuration and shared fixtures."""

import asyncio
from typing import Any, Dict
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient

from pvse.api.main import create_app
from pvse.config import Settings, get_settings
from pvse.domain.script_analyzer import ScriptAnalyzer


@pytest.fixture(scope="session")
def event_loop():
    """Create an event loop for the test session."""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture(autouse=True)
def _ensure_current_event_loop():
    """Python 3.13 leaves no current loop after asyncio.run; async tests need one."""
    try:
        asyncio.get_event_loop()
    except RuntimeError:
        asyncio.set_event_loop(asyncio.new_event_loop())
    yield


@pytest.fixture
def app_settings() -> Settings:
    """Test application settings."""
    return Settings(
        app_env="testing",
        app_debug=True,
        database_url="postgresql+asyncpg://pvse:pvse@localhost:5432/pvse_test",
        redis_url="redis://localhost:6379/1",
        log_level="DEBUG",
    )


@pytest.fixture
def test_client(monkeypatch):
    """FastAPI TestClient with test configuration."""
    # Set test environment variables before creating app
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("PVSE_APP_DEBUG", "true")
    monkeypatch.setenv("PVSE_DATABASE_URL", "postgresql+asyncpg://pvse:pvse@localhost:5432/pvse_test")
    monkeypatch.setenv("PVSE_REDIS_URL", "redis://localhost:6379/1")
    monkeypatch.setenv("PVSE_LOG_LEVEL", "DEBUG")
    monkeypatch.setenv("PVSE_API_KEY_SALT", "test-salt")
    monkeypatch.setenv("PVSE_SESSION_SECRET_KEY", "test-secret")
    
    # Clear the settings cache to pick up new env vars
    import pvse.config
    pvse.config.reset_settings()
    
    app = create_app()
    return TestClient(app)


@pytest.fixture
def sample_vsdl_document() -> Dict[str, Any]:
    """A minimal valid VSDL document for testing."""
    return {
        "schema_version": "1.0.0",
        "project_id": str(uuid4()),
        "scene_id": str(uuid4()),
        "canvas": {
            "width": 1920,
            "height": 1080,
            "frame_rate": 30,
            "background_color": "#000000",
        },
        "duration_frames": 90,
        "shots": [
            {
                "shot_id": str(uuid4()),
                "start_frame": 0,
                "end_frame": 89,
                "camera": {
                    "type": "orthographic",
                    "transform": {
                        "position": {"x": 0.5, "y": 0.5},
                        "rotation": 0,
                        "scale": {"x": 1.0, "y": 1.0},
                    },
                    "movement": {
                        "type": "static",
                    },
                },
                "layers": [
                    {
                        "layer_id": "background",
                        "asset_ref": {
                            "asset_id": str(uuid4()),
                            "version": "v1.0.0",
                            "z_index": 0,
                        },
                        "opacity": 1.0,
                    },
                ],
            },
        ],
        "audio_cues": [],
        "constraints": [],
    }


@pytest.fixture
def invalid_vsdl_documents() -> list:
    """A list of invalid VSDL documents for testing."""
    return [
        # Missing required field
        {"schema_version": "1.0.0"},
        # Invalid frame range
        {
            "schema_version": "1.0.0",
            "project_id": str(uuid4()),
            "scene_id": str(uuid4()),
            "canvas": {"width": 1920, "height": 1080, "frame_rate": 30},
            "duration_frames": 90,
            "shots": [
                {
                    "shot_id": str(uuid4()),
                    "start_frame": 89,
                    "end_frame": 0,
                    "camera": {"type": "orthographic"},
                    "layers": [],
                },
            ],
        },
    ]


@pytest.fixture
def mock_asset_registry():
    """Mock asset registry for testing."""
    class MockRegistry:
        def __init__(self):
            self._assets = {}

        def get_asset_version(self, asset_id: str, version: str) -> dict:
            key = f"{asset_id}:{version}"
            if key not in self._assets:
                raise KeyError(f"Asset {key} not found")
            return self._assets[key]

        def add_approved_asset(self, asset_id: str, version: str):
            self._assets[f"{asset_id}:{version}"] = {
                "version_id": str(uuid4()),
                "asset_id": asset_id,
                "version": version,
                "status": "approved",
                "metadata": {},
            }

    return MockRegistry()


@pytest.fixture
def script_analyzer():
    """Create a script analyzer with test databases."""
    analyzer = ScriptAnalyzer()
    # Populate test databases
    analyzer._character_db = {"arjuna": {}, "krishna": {}}
    analyzer._environment_db = {"kurukshetra": {}, "battlefield": {}}
    analyzer._prop_db = {"gandiva_bow": {}, "bow": {}}
    return analyzer


__all__ = [
    "event_loop",
    "app_settings",
    "test_client",
    "sample_vsdl_document",
    "invalid_vsdl_documents",
    "mock_asset_registry",
    "script_analyzer",
]