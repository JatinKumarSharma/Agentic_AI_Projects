"""Fast VSDL validators with error codes."""

from typing import Any, Dict, List, Tuple
from pvse.generated.models import *

# Error codes matching VSDL schema validation
ERROR_CODES = {
    "SV-001": "Missing required field",
    "SV-002": "Invalid type",
    "SV-003": "Value not in enum",
    "SV-004": "String too short",
    "SV-005": "String too long",
    "SV-006": "Number too small",
    "SV-007": "Number too large",
    "SV-008": "Invalid UUID format",
    "SV-009": "Invalid datetime format",
    "SV-010": "Array too short",
    "SV-011": "Array too long",
    "SV-012": "Missing required property",
    "SV-013": "Additional properties not allowed",
    "SV-014": "Invalid regex pattern",
    "SV-015": "Invalid email format",
    "SV-016": "Invalid URL format",
    "SV-017": "Invalid IP address",
    "SV-018": "Invalid color format",
    "SV-019": "Invalid duration",
    "SV-020": "Invalid frame rate",
}

def validate_vsdl(document: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Validate VSDL document against schema."""
    errors = []
    
    # Check required top-level fields
    required = ["schema_version", "project_id", "scene_id", "canvas", "duration_frames", "shots"]
    for field in required:
        if field not in document:
            errors.append({
                "code": "SV-012",
                "message": f"Missing required field: {field}",
                "path": field,
            })
    
    # Validate canvas
    if "canvas" in document:
        canvas = document["canvas"]
        required_canvas = ["width", "height", "frame_rate"]
        for field in required_canvas:
            if field not in canvas:
                errors.append({
                    "code": "SV-012",
                    "message": f"Canvas missing required field: {field}",
                    "path": f"canvas.{field}",
                })
    
    # Validate shots
    if "shots" in document:
        for i, shot in enumerate(document["shots"]):
            shot_path = f"shots[{i}]"
            required_shot = ["shot_id", "start_frame", "end_frame", "camera", "layers"]
            for field in required_shot:
                if field not in shot:
                    errors.append({
                        "code": "SV-012",
                        "message": f"Shot missing required field: {field}",
                        "path": f"{shot_path}.{field}",
                    })
            
            # Validate layers
            if "layers" in shot:
                for j, layer in enumerate(shot["layers"]):
                    layer_path = f"{shot_path}.layers[{j}]"
                    if "layer_id" not in layer:
                        errors.append({
                            "code": "SV-012",
                            "message": "Layer missing layer_id",
                            "path": layer_path,
                        })
                    if "asset_ref" not in layer:
                        errors.append({
                            "code": "SV-012",
                            "message": "Layer missing asset_ref",
                            "path": layer_path,
                        })
    
    return len(errors) == 0, errors


def validate_vsdl_fast(document: Dict[str, Any]) -> Tuple[bool, List[Dict[str, Any]]]:
    """Fast path validation using Pydantic models."""
    from pvse.generated.models import SceneDocument
    try:
        SceneDocument(**document)
        return True, []
    except Exception as e:
        return False, [{"code": "SV-001", "message": str(e), "path": "root"}]
