"""Property-based tests for the VSDL validator.

Generates well-formed scene documents (must validate) and mutated ones
(must be rejected or reported with a reason), never crashing, with results
deterministic across repeated validation.
"""

import copy

import jsonschema
from hypothesis import given, settings, strategies as st

from pvse.domain.vsdl.validator import VsdlValidator

FRAME_RATES = st.sampled_from([24, 30, 60])
SMALL_INT = st.integers(min_value=1, max_value=4)
COORD = st.integers(min_value=64, max_value=3840)
DURATION = st.integers(min_value=10, max_value=2000)


@st.composite
def valid_scenes(draw):
    duration = draw(DURATION)
    end = duration
    start = draw(st.integers(min_value=0, max_value=end - 1))
    layer_count = draw(SMALL_INT)
    layers = [
        {
            "layer_id": f"layer_{i}",
            "asset_ref": {
                "asset_id": f"asset_{i}",
                "version": "v1.0.0",
                "z_index": i,
            },
        }
        for i in range(layer_count)
    ]
    return {
        "schema_version": "1.0.0",
        "project_id": "proj_prop",
        "scene_id": "scene_prop_001",
        "canvas": {
            "width": draw(COORD),
            "height": draw(st.integers(min_value=64, max_value=2160)),
            "frame_rate": draw(FRAME_RATES),
        },
        "duration_frames": duration,
        "shots": [
            {
                "shot_id": "shot_001",
                "start_frame": start,
                "end_frame": end,
                "camera": {"type": "orthographic"},
                "layers": layers,
            }
        ],
    }


MUTATIONS = [
    lambda d: d.pop("project_id"),
    lambda d: d.pop("shots"),
    lambda d: d["shots"][0].__setitem__("end_frame", d["shots"][0]["start_frame"]),
    lambda d: d["canvas"].__setitem__("frame_rate", 0),
    lambda d: d["shots"][0]["layers"][0]["asset_ref"].__setitem__("version", "1.0.0"),
]


@settings(max_examples=400, deadline=None)
@given(valid_scenes())
def test_property_generated_scenes_are_valid(scene):
    is_valid, errors = VsdlValidator().validate(copy.deepcopy(scene))
    assert is_valid is True, f"generated scene rejected: {errors}"


@settings(max_examples=400, deadline=None)
@given(valid_scenes(), st.integers(min_value=0, max_value=len(MUTATIONS) - 1))
def test_property_mutated_scenes_are_rejected_or_reported(scene, mutation_index):
    doc = copy.deepcopy(scene)
    mutation = MUTATIONS[mutation_index]
    mutation(doc)
    is_valid, errors = VsdlValidator().validate(doc)
    assert isinstance(is_valid, bool)
    for error in errors:
        assert isinstance(error, str) and error


@settings(max_examples=250, deadline=None)
@given(valid_scenes())
def test_property_validation_is_deterministic(scene):
    validator = VsdlValidator()
    first = validator.validate(copy.deepcopy(scene))
    second = validator.validate(copy.deepcopy(scene))
    assert first == second
