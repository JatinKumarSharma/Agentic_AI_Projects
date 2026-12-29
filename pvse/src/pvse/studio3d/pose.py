"""Character poses (local Euler degrees per bone)."""

from dataclasses import dataclass, field
from typing import Any, Dict, Tuple

Vec3 = Tuple[float, float, float]


@dataclass
class Pose:
    name: str = "rest"
    bones: Dict[str, Vec3] = field(default_factory=dict)
    root_offset: Vec3 = (0.0, 0.0, 0.0)

    def set(self, bone: str, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> "Pose":
        self.bones[bone] = (float(x), float(y), float(z))
        return self

    def with_root(self, x: float = 0.0, y: float = 0.0, z: float = 0.0) -> "Pose":
        self.root_offset = (float(x), float(y), float(z))
        return self

    def to_dict(self) -> dict[str, Any]:
        return {
            "bones": {name: [float(v[0]), float(v[1]), float(v[2])] for name, v in self.bones.items()},
            "root_offset": [float(self.root_offset[0]), float(self.root_offset[1]),
                            float(self.root_offset[2])],
        }

    @classmethod
    def from_dict(cls, name: str, data: dict[str, Any]) -> "Pose":
        bones = {
            bone: (float(v[0]), float(v[1]), float(v[2]))
            for bone, v in (data.get("bones") or {}).items()
        }
        ro = data.get("root_offset") or [0.0, 0.0, 0.0]
        return cls(name=name, bones=bones, root_offset=(float(ro[0]), float(ro[1]), float(ro[2])))


def builtin_poses() -> Dict[str, Pose]:
    return {
        "rest": Pose("rest"),
        "arms_out": Pose("arms_out")
        .set("l_upper_arm", 0, 0, 75)
        .set("r_upper_arm", 0, 0, -75),
        "wave": Pose("wave")
        .set("r_upper_arm", 0, 0, -150)
        .set("r_forearm", 0, 0, -30),
        "sit": Pose("sit")
        .set("l_thigh", -85, 0, 0)
        .set("r_thigh", -85, 0, 0)
        .set("l_shin", 85, 0, 0)
        .set("r_shin", 85, 0, 0),
    }
