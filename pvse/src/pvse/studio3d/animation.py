"""Keyframe animation clips, easing and a small preset motion library."""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .math3d import Vec3
from .pose import Pose


def _clamp01(t: float) -> float:
    return 0.0 if t < 0.0 else 1.0 if t > 1.0 else t


def ease(kind: str, t: float) -> float:
    """Normalised easing on 0..1. Unknown kinds fall back to linear."""
    t = _clamp01(t)
    if kind == "inout":
        return t * t * (3.0 - 2.0 * t)
    if kind == "in":
        return t * t
    if kind == "out":
        return 1.0 - (1.0 - t) * (1.0 - t)
    return t


def _lerp(a: Vec3, b: Vec3, u: float) -> Vec3:
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


@dataclass
class Keyframe:
    t: float
    value: Vec3 = (0.0, 0.0, 0.0)
    ease: str = "linear"

    def to_dict(self) -> dict[str, Any]:
        return {"t": float(self.t), "value": [float(self.value[0]), float(self.value[1]), float(self.value[2])],
                "ease": self.ease}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Keyframe":
        v = data.get("value") or [0.0, 0.0, 0.0]
        return cls(t=float(data["t"]), value=(float(v[0]), float(v[1]), float(v[2])),
                   ease=data.get("ease", "linear"))


@dataclass
class Track:
    bone: str
    path: str = "rotation"
    keys: List[Keyframe] = field(default_factory=list)

    def sorted_keys(self) -> List[Keyframe]:
        return sorted(self.keys, key=lambda k: k.t)

    def evaluate(self, t: float) -> Vec3:
        keys = self.sorted_keys()
        if not keys:
            return (0.0, 0.0, 0.0)
        if t <= keys[0].t:
            return keys[0].value
        if t >= keys[-1].t:
            return keys[-1].value
        for i in range(len(keys) - 1):
            a, b = keys[i], keys[i + 1]
            if a.t <= t <= b.t:
                span = b.t - a.t
                u = 0.0 if span <= 0.0 else (t - a.t) / span
                return _lerp(a.value, b.value, ease(a.ease, u))
        return keys[-1].value

    def to_dict(self) -> dict[str, Any]:
        return {"bone": self.bone, "path": self.path, "keys": [k.to_dict() for k in self.sorted_keys()]}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Track":
        return cls(bone=data["bone"], path=data.get("path", "rotation"),
                   keys=[Keyframe.from_dict(k) for k in (data.get("keys") or [])])


@dataclass
class AnimationClip:
    id: str
    character: str = ""
    fps: int = 24
    duration: float = 3.0
    loop: bool = True
    tracks: List[Track] = field(default_factory=list)

    def frame_count(self) -> int:
        return max(1, int(round(self.duration * self.fps)))

    def time_at(self, frame: int) -> float:
        return frame / float(self.fps)

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "character": self.character,
            "fps": int(self.fps),
            "duration": float(self.duration),
            "loop": bool(self.loop),
            "tracks": [t.to_dict() for t in self.tracks],
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "AnimationClip":
        return cls(
            id=data["id"],
            character=data.get("character", ""),
            fps=int(data.get("fps", 24)),
            duration=float(data.get("duration", 3.0)),
            loop=bool(data.get("loop", True)),
            tracks=[Track.from_dict(t) for t in (data.get("tracks") or [])],
        )


def sample_pose(clip: AnimationClip, time: float) -> Pose:
    """Bone rotations and root motion at the given time."""
    local = time
    if clip.loop and clip.duration > 0.0:
        local = time % clip.duration
    pose = Pose(name="clip")
    for track in clip.tracks:
        value = track.evaluate(local)
        if track.path == "rotation":
            pose.bones[track.bone] = value
        elif track.path == "position" and track.bone == "root":
            pose.root_offset = value
    return pose


def _k(t: float, x: float, y: float = 0.0, z: float = 0.0, ease_kind: str = "inout") -> Keyframe:
    return Keyframe(t, (float(x), float(y), float(z)), ease_kind)


def _loop_clip(clip_id: str, duration: float, tracks: List[Track], fps: int = 24) -> AnimationClip:
    for track in tracks:
        keys = track.sorted_keys()
        if keys:
            track.keys = keys
    return AnimationClip(id=clip_id, fps=fps, duration=duration, loop=True, tracks=tracks)


def make_preset(name: str, duration: Optional[float] = None, fps: int = 24) -> AnimationClip:
    """Build a named preset clip. Unknown names raise ValueError."""
    key = name.strip().lower()
    if key == "idle":
        d = duration or 4.0
        tracks = [
            Track("spine", "rotation", [_k(0, 0, 0, 0), _k(d / 2, 2.0, 0, 1.0), _k(d, 0, 0, 0)]),
            Track("chest", "rotation", [_k(0, 0, 0, 0), _k(d / 2, -1.5, 0, 0), _k(d, 0, 0, 0)]),
            Track("head", "rotation", [_k(0, 0, 0, 0), _k(d / 2, 0, 4.0, 0), _k(d, 0, 0, 0)]),
            Track("l_upper_arm", "rotation", [_k(0, 0, 0, 0), _k(d / 2, 0, 0, 3.0), _k(d, 0, 0, 0)]),
            Track("r_upper_arm", "rotation", [_k(0, 0, 0, 0), _k(d / 2, 0, 0, -3.0), _k(d, 0, 0, 0)]),
        ]
        return _loop_clip("idle", d, tracks, fps)
    if key in ("walk", "run"):
        d = duration or (1.0 if key == "walk" else 0.7)
        amp = 28.0 if key == "walk" else 46.0
        arm = 22.0 if key == "walk" else 40.0
        bob = 0.02 if key == "walk" else 0.05
        tracks = [
            Track("l_thigh", "rotation", [_k(0, amp, 0, 0), _k(d / 2, -amp, 0, 0), _k(d, amp, 0, 0)]),
            Track("r_thigh", "rotation", [_k(0, -amp, 0, 0), _k(d / 2, amp, 0, 0), _k(d, -amp, 0, 0)]),
            Track("l_shin", "rotation", [_k(0, -10.0, 0, 0), _k(d / 2, 0.0, 0, 0), _k(d, -10.0, 0, 0)]),
            Track("r_shin", "rotation", [_k(0, 0.0, 0, 0), _k(d / 2, -10.0, 0, 0), _k(d, 0.0, 0, 0)]),
            Track("l_upper_arm", "rotation", [_k(0, -arm, 0, 0), _k(d / 2, arm, 0, 0), _k(d, -arm, 0, 0)]),
            Track("r_upper_arm", "rotation", [_k(0, arm, 0, 0), _k(d / 2, -arm, 0, 0), _k(d, arm, 0, 0)]),
            Track("root", "position", [_k(0, 0, 0, 0), _k(d / 4, 0, bob, 0), _k(d / 2, 0, 0, 0),
                                       _k(3 * d / 4, 0, bob, 0), _k(d, 0, 0, 0)]),
        ]
        return _loop_clip(key, d, tracks, fps)
    if key == "wave":
        d = duration or 2.0
        tracks = [
            Track("r_upper_arm", "rotation", [_k(0, 0, 0, 0), _k(0.25 * d, 0, 0, -150.0),
                                              _k(0.75 * d, 0, 0, -150.0), _k(d, 0, 0, 0)]),
            Track("r_forearm", "rotation", [_k(0.25 * d, 0, 0, -30.0), _k(0.375 * d, 0, 0, -55.0),
                                            _k(0.5 * d, 0, 0, -10.0), _k(0.625 * d, 0, 0, -55.0),
                                            _k(0.75 * d, 0, 0, -30.0)]),
        ]
        return AnimationClip(id="wave", fps=fps, duration=d, loop=True, tracks=tracks)
    if key == "jump":
        d = duration or 1.2
        tracks = [
            Track("root", "position", [_k(0, 0, 0, 0), _k(0.25 * d, 0, -0.12, 0), _k(0.5 * d, 0, 0.35, 0),
                                       _k(0.75 * d, 0, -0.10, 0), _k(d, 0, 0, 0)]),
            Track("l_thigh", "rotation", [_k(0, 0, 0, 0), _k(0.25 * d, -45.0, 0, 0), _k(0.5 * d, -10.0, 0, 0),
                                          _k(0.75 * d, -40.0, 0, 0), _k(d, 0, 0, 0)]),
            Track("r_thigh", "rotation", [_k(0, 0, 0, 0), _k(0.25 * d, -45.0, 0, 0), _k(0.5 * d, -10.0, 0, 0),
                                          _k(0.75 * d, -40.0, 0, 0), _k(d, 0, 0, 0)]),
            Track("l_shin", "rotation", [_k(0, 0, 0, 0), _k(0.25 * d, 70.0, 0, 0), _k(0.5 * d, 0.0, 0, 0),
                                         _k(0.75 * d, 60.0, 0, 0), _k(d, 0, 0, 0)]),
            Track("r_shin", "rotation", [_k(0, 0, 0, 0), _k(0.25 * d, 70.0, 0, 0), _k(0.5 * d, 0.0, 0, 0),
                                         _k(0.75 * d, 60.0, 0, 0), _k(d, 0, 0, 0)]),
            Track("l_upper_arm", "rotation", [_k(0, 0, 0, 0), _k(0.5 * d, 0, 0, 120.0), _k(d, 0, 0, 0)]),
            Track("r_upper_arm", "rotation", [_k(0, 0, 0, 0), _k(0.5 * d, 0, 0, -120.0), _k(d, 0, 0, 0)]),
        ]
        return AnimationClip(id="jump", fps=fps, duration=d, loop=True, tracks=tracks)
    if key == "nod":
        d = duration or 1.0
        tracks = [
            Track("head", "rotation", [_k(0, 0, 0, 0), _k(0.3 * d, 18.0, 0, 0), _k(0.6 * d, -5.0, 0, 0),
                                       _k(d, 0, 0, 0)]),
        ]
        return AnimationClip(id="nod", fps=fps, duration=d, loop=True, tracks=tracks)
    if key == "turn":
        d = duration or 1.5
        tracks = [
            Track("root", "rotation", [_k(0, 0, 0, 0), _k(d, 0, 180.0, 0)]),
            Track("head", "rotation", [_k(0, 0, -30.0, 0), _k(0.4 * d, 0, 0, 0), _k(d, 0, 0, 0)]),
        ]
        return AnimationClip(id="turn", fps=fps, duration=d, loop=False, tracks=tracks)
    if key == "dance":
        d = duration or 2.0
        tracks = [
            Track("pelvis", "rotation", [_k(0, 0, 0, 8.0), _k(d / 2, 0, 0, -8.0), _k(d, 0, 0, 8.0)]),
            Track("spine", "rotation", [_k(0, 0, 0, -6.0), _k(d / 2, 0, 0, 6.0), _k(d, 0, 0, -6.0)]),
            Track("l_upper_arm", "rotation", [_k(0, 0, 0, 100.0), _k(d / 2, 0, 0, 35.0), _k(d, 0, 0, 100.0)]),
            Track("r_upper_arm", "rotation", [_k(0, 0, 0, -35.0), _k(d / 2, 0, 0, -100.0), _k(d, 0, 0, -35.0)]),
            Track("l_forearm", "rotation", [_k(0, 0, 0, 40.0), _k(d / 2, 0, 0, 10.0), _k(d, 0, 0, 40.0)]),
            Track("r_forearm", "rotation", [_k(0, 0, 0, -10.0), _k(d / 2, 0, 0, -40.0), _k(d, 0, 0, -10.0)]),
            Track("head", "rotation", [_k(0, 0, 10.0, 0), _k(d / 2, 0, -10.0, 0), _k(d, 0, 10.0, 0)]),
            Track("root", "position", [_k(0, 0, 0, 0), _k(d / 4, 0, 0.04, 0), _k(d / 2, 0, 0, 0),
                                       _k(3 * d / 4, 0, 0.04, 0), _k(d, 0, 0, 0)]),
        ]
        return _loop_clip("dance", d, tracks, fps)
    raise ValueError(f"Unknown animation preset: {name}")


PRESET_NAMES: Tuple[str, ...] = ("idle", "walk", "run", "wave", "jump", "nod", "turn", "dance")
