"""Tests for choosing where PVSE stores its files."""

from __future__ import annotations

import os

import pytest
from fastapi.testclient import TestClient

import pvse.config
from pvse import paths
from pvse.api.main import create_app
from pvse.build3d import service as build_service
from pvse.gpu import config as gpu_config
from pvse.line import api as line_api
from pvse.production import model_router, model_setup, providers
from pvse.studio3d import store as studio_store

PATH_ENV_VARS = (
    "PVSE_PROVIDER_CONNECTION",
    "PVSE_PROVIDER_POOL",
    "PVSE_PROVIDER_MODELS",
    "PVSE_PROVIDER_SETUP_DIR",
    "PVSE_STUDIO3D_ROOT",
    "PVSE_MODEL_ROUTES",
)


@pytest.fixture
def isolated(monkeypatch, tmp_path):
    monkeypatch.delenv("PVSE_DATA_DIR", raising=False)
    monkeypatch.delenv("PVSE_DEFAULT_DATA_DIR", raising=False)
    monkeypatch.delenv("PVSE_API_KEY", raising=False)
    monkeypatch.setenv("PVSE_APP_ENV", "testing")
    monkeypatch.setenv("PVSE_SETTINGS_FILE", str(tmp_path / "settings.json"))
    for name in PATH_ENV_VARS:
        monkeypatch.delenv(name, raising=False)
    pvse.config.reset_settings()
    yield tmp_path
    try:
        paths.set_storage(None)
    except PermissionError:
        pass
    line_api.reset_engine()
    build_service.reset_store()


def test_data_root_defaults_to_project_data(isolated):
    info = paths.storage_info()
    assert info["source"] == "default"
    assert info["current"] == str(paths.default_data_root())
    assert info["locked_by_env"] is False


def test_packaged_default_data_dir_env(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_DEFAULT_DATA_DIR", str(tmp_path / "packaged-data"))
    monkeypatch.delenv("PVSE_DATA_DIR", raising=False)
    assert paths.default_data_root() == tmp_path / "packaged-data"


def test_data_dir_env_overrides_saved_setting_and_blocks_changes(monkeypatch, tmp_path):
    monkeypatch.setenv("PVSE_DATA_DIR", str(tmp_path / "env-data"))
    assert paths.data_root() == tmp_path / "env-data"
    assert paths.storage_info()["source"] == "environment"
    with pytest.raises(PermissionError, match="PVSE_DATA_DIR"):
        paths.set_storage(str(tmp_path / "other"))


def test_saved_root_drives_every_engine_path(isolated):
    target = isolated / "pvse-store"
    info = paths.set_storage(str(target))
    assert info["current"] == str(target)
    assert info["source"] == "settings"
    assert target.is_dir()
    assert paths.data_root() == target
    assert providers.connection_path().parent == target
    assert providers.pool_path().parent == target
    assert providers.overrides_path().parent == target
    assert model_router.routes_path().parent == target
    assert model_setup.setup_dir() == target / "provider_setup"
    assert gpu_config.data_dir() == target / "gpu"
    assert studio_store.default_root() == target / "studio3d"
    assert build_service.build3d_root() == target / "build3d"
    assert line_api.data_dir() == target


def test_reset_returns_to_default_location(isolated):
    paths.set_storage(str(isolated / "custom"))
    info = paths.set_storage(None)
    assert info["source"] == "default"
    assert paths.data_root() == paths.default_data_root()
    assert "storage" not in paths._read_settings()


def test_copy_existing_moves_previous_files(isolated):
    first = isolated / "first"
    paths.set_storage(str(first))
    (first / "runs").mkdir()
    (first / "runs" / "run1.json").write_text("{}", encoding="utf-8")
    second = isolated / "second"
    info = paths.set_storage(str(second), copy_existing=True)
    assert info["copied"] == 1
    assert (second / "runs" / "run1.json").read_text(encoding="utf-8") == "{}"
    assert (first / "runs" / "run1.json").exists()


def test_rejects_file_path_and_posix_rejects_windows_drive(isolated):
    target = isolated / "store"
    paths.set_storage(str(target))
    file_path = isolated / "notes.txt"
    file_path.write_text("x", encoding="utf-8")
    with pytest.raises(ValueError, match="not a folder"):
        paths.set_storage(str(file_path))
    if os.name != "nt":
        with pytest.raises(ValueError, match="Drive D:"):
            paths.set_storage("D:\\PVSE\\data")


def test_relative_path_is_resolved_under_current_root(isolated):
    target = isolated / "store"
    paths.set_storage(str(target))
    info = paths.set_storage("videos")
    assert info["current"] == str(target / "videos")


def test_storage_api_get_put_and_browse(isolated):
    client = TestClient(create_app())
    current = client.get("/api/v1/storage")
    assert current.status_code == 200
    body = current.json()
    assert body["locked_by_env"] is False
    assert "locations" in body and "default" in body

    target = isolated / "studio-data"
    updated = client.put("/api/v1/storage", json={"path": str(target)})
    assert updated.status_code == 200, updated.text
    assert updated.json()["current"] == str(target)
    assert paths.data_root() == target

    listed = client.get("/api/v1/storage/browse", params={"path": str(isolated)})
    assert listed.status_code == 200
    assert str(target) in listed.json()["folders"]

    bad = isolated / "file.bin"
    bad.write_bytes(b"x")
    rejected = client.put("/api/v1/storage", json={"path": str(bad)})
    assert rejected.status_code == 400

    reset = client.put("/api/v1/storage", json={"path": None})
    assert reset.status_code == 200
    assert reset.json()["source"] == "default"


def test_storage_api_refuses_when_env_lock_is_set(isolated, monkeypatch):
    client = TestClient(create_app())
    monkeypatch.setenv("PVSE_DATA_DIR", str(isolated / "env-root"))
    response = client.put("/api/v1/storage", json={"path": str(isolated / "wanted")})
    assert response.status_code == 409
    assert "PVSE_DATA_DIR" in response.json()["detail"]
