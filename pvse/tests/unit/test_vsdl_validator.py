"""Unit tests for VSDL validator."""

import json
from pathlib import Path
from uuid import uuid4

import pytest

from pvse.domain.vsdl.validator import VsdlValidator
from pvse.domain.registry.asset_registry import AssetRegistry
from pvse.domain.registry.asset_registry import AssetRegistry


class MockAssetRegistry:
    """Mock asset registry that approves all assets."""
    
    def __init__(self):
        self._assets = {}
    
    def get_asset_version(self, asset_id: str, version: str) -> dict:
        key = f"{asset_id}:{version}"
        if key not in self._assets:
            self._assets[key] = {
                "version_id": str(uuid4()),
                "asset_id": asset_id,
                "version": version,
                "status": "approved",
                "metadata": {},
            }
        return self._assets[key]


@pytest.fixture
def mock_registry():
    """Create a mock asset registry that approves all assets."""
    return MockAssetRegistry()


@pytest.fixture
def validator(mock_registry):
    """Create a VSDL validator instance with mock registry."""
    return VsdlValidator(asset_registry=mock_registry)


def test_valid_minimal_scene(validator, sample_vsdl_document):
    """Test that a minimal valid scene passes validation."""
    is_valid, errors = validator.validate(sample_vsdl_document)
    assert is_valid is True
    assert len(errors) == 0


def test_invalid_frame_range(validator, invalid_vsdl_documents):
    """Test that invalid frame ranges are caught."""
    invalid = invalid_vsdl_documents[1]
    is_valid, errors = validator.validate(invalid)
    assert is_valid is False
    # Structural validation catches frame range errors
    assert any("end_frame" in e or "minimum" in e for e in errors)


def test_missing_required_fields(validator):
    """Test that missing required fields are caught."""
    doc = {"schema_version": "1.0.0"}
    is_valid, errors = validator.validate(doc)
    assert is_valid is False
    assert len(errors) > 0


def test_schema_file_exists(validator):
    """Test that the VSDL schema file exists and is valid JSON."""
    assert Path(validator.schema_path).exists()
    with open(validator.schema_path) as f:
        schema = json.load(f)
    assert "$schema" in schema
    assert "title" in schema


def test_empty_shots_rejected(validator, sample_vsdl_document):
    """Test that scenes with no shots are rejected."""
    doc = sample_vsdl_document.copy()
    doc["shots"] = []
    is_valid, errors = validator.validate(doc)
    assert is_valid is False


def test_duplicate_z_index(validator, sample_vsdl_document):
    """Test that duplicate z_index values in a shot are rejected."""
    doc = sample_vsdl_document.copy()
    shot = doc["shots"][0]
    shot["layers"] = [
        {
            "layer_id": "layer1",
            "asset_ref": {
                "asset_id": "11111111-1111-1111-1111-111111111111",
                "version": "v1.0.0",
                "z_index": 0,
            },
        },
        {
            "layer_id": "layer2",
            "asset_ref": {
                "asset_id": "22222222-2222-2222-2222-222222222222",
                "version": "v1.0.0",
                "z_index": 0,
            },
        },
    ]
    is_valid, errors = validator.validate(doc)
    assert is_valid is False
    assert any("SV-005" in e for e in errors)


__all__ = [
    "test_valid_minimal_scene",
    "test_invalid_frame_range",
    "test_missing_required_fields",
    "test_schema_file_exists",
    "test_empty_shots_rejected",
    "test_duplicate_z_index",
]