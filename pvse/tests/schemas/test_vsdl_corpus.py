"""VSDL JSON Schema corpus tests.

Tests valid and invalid VSDL documents against the JSON Schema
and semantic validation rules (SV-001 through SV-015).
"""

import json
from pathlib import Path

import pytest

from pvse.domain.vsdl.validator import VsdlValidator

SCHEMA_DIR = Path(__file__).parent.parent.parent / "schemas" / "vsdl" / "test-corpus"

VALID_CASES = [
    "valid/minimal_scene.json",
    "valid/single_shot_static.json",
    "valid/multi_shot_camera_moves.json",
]

INVALID_CASES = {
    # filename -> SV codes that must appear among the reported errors
    # (a case with [] must fail structurally; no specific semantic code)
    "invalid/missing_required.json": [],
    "invalid/frame_range_invalid.json": ["SV-003"],
    "invalid/z_index_conflict.json": ["SV-005"],
    "invalid/keyframe_out_of_bounds.json": ["SV-006"],
    "invalid/audio_exceeds_duration.json": ["SV-012"],
}


def _load_case(path: Path) -> dict:
    with open(path) as f:
        return json.load(f)


def _get_valid_cases():
    """Discover valid test cases from the corpus directory."""
    valid_dir = SCHEMA_DIR / "valid"
    cases = []
    if valid_dir.exists():
        for f in sorted(valid_dir.glob("*.json")):
            cases.append(f.name)
    return cases


def _get_invalid_cases():
    """Discover invalid test cases from the corpus directory."""
    invalid_dir = SCHEMA_DIR / "invalid"
    cases = []
    if invalid_dir.exists():
        for f in sorted(invalid_dir.glob("*.json")):
            cases.append(f.name)
    return cases


@pytest.fixture
def validator():
    return VsdlValidator()


@pytest.mark.parametrize("case_name", _get_valid_cases())
def test_valid_vsdl_cases(validator, case_name):
    """All valid corpus cases should pass validation."""
    doc = _load_case(SCHEMA_DIR / "valid" / case_name)
    is_valid, errors = validator.validate(doc)
    assert is_valid is True, f"Valid case {case_name} failed: {errors}"


@pytest.mark.parametrize("case_name,expected_codes", sorted(INVALID_CASES.items()))
def test_invalid_vsdl_cases(validator, case_name, expected_codes):
    """All invalid corpus cases should fail with expected error codes."""
    doc = _load_case(SCHEMA_DIR / case_name)
    is_valid, errors = validator.validate(doc)
    assert is_valid is False, f"Invalid case {case_name} should have failed"
    found_codes = [e.split(":")[0] for e in errors if ":" in e]
    for expected_code in expected_codes:
        assert expected_code in found_codes, (
            f"Case {case_name} missing expected error {expected_code}. "
            f"Found: {found_codes}"
        )


def test_schema_is_valid_json(validator):
    """Test that the VSDL schema file itself is valid JSON."""
    assert Path(validator.schema_path).exists()
    with open(validator.schema_path) as f:
        schema = json.load(f)
    assert schema["$id"] == "https://pvse.dev/schemas/vsdl/scene-1.0.0.json"
    assert schema["title"] == "PVSE Scene Document"


__all__ = [
    "test_valid_vsdl_cases",
    "test_invalid_vsdl_cases",
    "test_schema_is_valid_json",
]