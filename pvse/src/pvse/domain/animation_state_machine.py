"""Animation State Machine - Manages character/prop animation states with keyframes.

Provides a state machine for layered animation: characters have states (idle, walk,
speak, gesture) with transitions, and each state has keyframed animation tracks.
All animation data is VSDL-compliant and traceable to script elements.
"""

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional
from uuid import uuid4
from enum import Enum


class EasingType(Enum):
    """Named easing presets (match VSDL schema)."""
    LINEAR = "linear"
    EASE_IN = "ease_in"
    EASE_OUT = "ease_out"
    EASE_IN_OUT = "ease_in_out"
    SPRING = "spring"
    BOUNCE = "bounce"
    ELASTIC = "elastic"


class AnimationProperty(Enum):
    """Animatable properties (match VSDL animationTrack.property enum)."""
    POSITION_X = "transform.position.x"
    POSITION_Y = "transform.position.y"
    ROTATION = "transform.rotation"
    SCALE_X = "transform.scale.x"
    SCALE_Y = "transform.scale.y"
    ANCHOR_X = "transform.anchor.x"
    ANCHOR_Y = "transform.anchor.y"
    OPACITY = "opacity"
    CAMERA_ZOOM = "camera.zoom"
    CAMERA_POSITION_X = "camera.position.x"
    CAMERA_POSITION_Y = "camera.position.y"
    CAMERA_ROTATION = "camera.rotation"
    FIELD_OF_VIEW = "field_of_view"


@dataclass
class Keyframe:
    """A single keyframe with frame number, value, easing, and hold."""
    frame: int
    value: Any
    easing: str = "linear"  # EasingType value or cubic-bezier array
    hold_frames: int = 0

    def to_vsdl(self) -> Dict[str, Any]:
        kf = {"frame": self.frame, "value": self.value}
        if self.easing != "linear":
            kf["easing"] = self.easing
        if self.hold_frames:
            kf["hold_frames"] = self.hold_frames
        return kf


@dataclass
class AnimationTrack:
    """A single animation track for one property on a layer/camera."""
    track_id: str = field(default_factory=lambda: str(uuid4()))
    property: str = ""  # AnimationProperty value
    keyframes: List[Keyframe] = field(default_factory=list)
    loop: bool = False
    loop_start_frame: int = 0

    def to_vsdl(self) -> Dict[str, Any]:
        return {
            "property": self.property,
            "keyframes": [kf.to_vsdl() for kf in self.keyframes],
            "loop": self.loop,
            "loop_start_frame": self.loop_start_frame,
        }

    @classmethod
    def from_keyframe_dicts(cls, property: str, keyframes: List[Dict[str, Any]],
                             loop: bool = False, loop_start_frame: int = 0) -> "AnimationTrack":
        track = cls(property=property, loop=loop, loop_start_frame=loop_start_frame)
        for kf in keyframes:
            track.keyframes.append(Keyframe(
                frame=kf["frame"],
                value=kf["value"],
                easing=kf.get("easing", "linear"),
                hold_frames=kf.get("hold_frames", 0),
            ))
        return track


class AnimationState(Enum):
    """High-level animation states for characters/props."""
    IDLE = "idle"
    ENTER = "enter"
    EXIT = "exit"
    SPEAK = "speak"
    LISTEN = "listen"
    GESTURE = "gesture"
    WALK = "walk"
    RUN = "run"
    JUMP = "jump"
    REACT = "react"
    EMOTE = "emote"
    CUSTOM = "custom"


@dataclass
class AnimationStateDefinition:
    """Definition of an animation state with its tracks."""
    state: AnimationState
    name: str = ""
    tracks: List[AnimationTrack] = field(default_factory=list)
    duration_frames: int = 0
    transitions: Dict[AnimationState, int] = field(default_factory=dict)  # target_state -> blend_frames


@dataclass
class LayerAnimation:
    """Complete animation data for a layer in a shot."""
    layer_id: str
    asset_ref: Dict[str, str] = field(default_factory=dict)
    tracks: List[AnimationTrack] = field(default_factory=list)
    state_sequence: List[AnimationState] = field(default_factory=list)
    shot_start_frame: int = 0
    shot_end_frame: int = 0

    def to_vsdl_layer_instance(self) -> Dict[str, Any]:
        return {
            "layer_id": self.layer_id,
            "asset_ref": self.asset_ref,
            "animations": [t.to_vsdl() for t in self.tracks],
        }


class AnimationStateMachine:
    """Manages animation states and transitions for a character/prop.

    Usage:
        machine = AnimationStateMachine("arjuna")
        machine.add_state(AnimationState.IDLE, idle_tracks)
        machine.add_state(AnimationState.SPEAK, speak_tracks)
        machine.set_transition(AnimationState.IDLE, AnimationState.SPEAK, 8)
        tracks = machine.get_tracks_for_sequence([AnimationState.IDLE, AnimationState.SPEAK], start_frame=0)
    """

    def __init__(self, entity_name: str):
        self.entity_name = entity_name
        self._states: Dict[AnimationState, AnimationStateDefinition] = {}
        self._default_state = AnimationState.IDLE

    def add_state(self, state: AnimationState, tracks: List[AnimationTrack],
                  name: str = "", duration_frames: int = 0) -> None:
        """Register an animation state with its tracks."""
        duration = duration_frames
        if not duration and tracks:
            duration = max(kf.frame for t in tracks for kf in t.keyframes)
        self._states[state] = AnimationStateDefinition(
            state=state, name=name or state.value, tracks=tracks, duration_frames=duration
        )

    def set_transition(self, from_state: AnimationState, to_state: AnimationState,
                       blend_frames: int = 0) -> None:
        """Define a transition between states."""
        if from_state in self._states:
            self._states[from_state].transitions[to_state] = blend_frames

    def get_state(self, state: AnimationState) -> Optional[AnimationStateDefinition]:
        return self._states.get(state)

    def get_tracks_for_sequence(self, state_sequence: List[AnimationState],
                                 start_frame: int = 0) -> List[AnimationTrack]:
        """Generate concatenated tracks for a sequence of states."""
        if not state_sequence:
            return []

        merged: Dict[str, AnimationTrack] = {}
        current_frame = start_frame

        for i, state in enumerate(state_sequence):
            defn = self._states.get(state)
            if not defn:
                continue

            blend = 0
            if i > 0:
                prev_state = state_sequence[i - 1]
                prev_defn = self._states.get(prev_state)
                if prev_defn:
                    blend = prev_defn.transitions.get(state, 0)

            for track in defn.tracks:
                key = track.property
                if key not in merged:
                    merged[key] = AnimationTrack(property=key, loop=track.loop, loop_start_frame=track.loop_start_frame)

                # Offset keyframes by current_frame - blend
                offset = current_frame - blend
                for kf in track.keyframes:
                    merged[key].keyframes.append(Keyframe(
                        frame=kf.frame + offset,
                        value=kf.value,
                        easing=kf.easing,
                        hold_frames=kf.hold_frames,
                    ))

            current_frame += defn.duration_frames - blend

        return list(merged.values())


# Pre-built animation presets for common use cases
def create_idle_tracks(entity_name: str, duration: int = 60) -> List[AnimationTrack]:
    """Subtle breathing idle animation."""
    return [
        AnimationTrack(
            property=AnimationProperty.POSITION_Y.value,
            keyframes=[
                Keyframe(frame=0, value=0.0, easing="ease_in_out"),
                Keyframe(frame=duration // 2, value=-2.0, easing="ease_in_out"),
                Keyframe(frame=duration, value=0.0, easing="ease_in_out"),
            ],
            loop=True,
        ),
        AnimationTrack(
            property=AnimationProperty.ROTATION.value,
            keyframes=[
                Keyframe(frame=0, value=0.0, easing="ease_in_out"),
                Keyframe(frame=duration // 2, value=0.5, easing="ease_in_out"),
                Keyframe(frame=duration, value=0.0, easing="ease_in_out"),
            ],
            loop=True,
        ),
    ]


def create_speak_tracks(entity_name: str, duration: int = 120) -> List[AnimationTrack]:
    """Speaking animation: jaw movement + subtle head nod."""
    return [
        AnimationTrack(
            property=AnimationProperty.SCALE_Y.value,
            keyframes=[
                Keyframe(frame=0, value=1.0, easing="linear"),
                Keyframe(frame=5, value=0.85, easing="ease_out"),
                Keyframe(frame=15, value=1.0, easing="ease_in"),
                Keyframe(frame=25, value=0.85, easing="ease_out"),
                Keyframe(frame=35, value=1.0, easing="ease_in"),
                Keyframe(frame=duration, value=1.0, easing="linear"),
            ],
            loop=False,
        ),
        AnimationTrack(
            property=AnimationProperty.ROTATION.value,
            keyframes=[
                Keyframe(frame=0, value=0.0, easing="linear"),
                Keyframe(frame=duration // 3, value=-1.0, easing="ease_in_out"),
                Keyframe(frame=2 * duration // 3, value=1.0, easing="ease_in_out"),
                Keyframe(frame=duration, value=0.0, easing="ease_in_out"),
            ],
            loop=False,
        ),
    ]


def create_enter_tracks(entity_name: str, duration: int = 60, from_side: str = "left") -> List[AnimationTrack]:
    """Enter from off-screen."""
    start_x = -200 if from_side == "left" else 200
    return [
        AnimationTrack(
            property=AnimationProperty.POSITION_X.value,
            keyframes=[
                Keyframe(frame=0, value=start_x, easing="ease_out"),
                Keyframe(frame=duration, value=0, easing="ease_out"),
            ],
            loop=False,
        ),
        AnimationTrack(
            property=AnimationProperty.OPACITY.value,
            keyframes=[
                Keyframe(frame=0, value=0.0, easing="linear"),
                Keyframe(frame=10, value=1.0, easing="ease_out"),
                Keyframe(frame=duration, value=1.0, easing="linear"),
            ],
            loop=False,
        ),
    ]


def create_exit_tracks(entity_name: str, duration: int = 60, to_side: str = "right") -> List[AnimationTrack]:
    """Exit to off-screen."""
    end_x = 200 if to_side == "right" else -200
    return [
        AnimationTrack(
            property=AnimationProperty.POSITION_X.value,
            keyframes=[
                Keyframe(frame=0, value=0, easing="ease_in"),
                Keyframe(frame=duration, value=end_x, easing="ease_in"),
            ],
            loop=False,
        ),
        AnimationTrack(
            property=AnimationProperty.OPACITY.value,
            keyframes=[
                Keyframe(frame=0, value=1.0, easing="linear"),
                Keyframe(frame=duration - 10, value=1.0, easing="linear"),
                Keyframe(frame=duration, value=0.0, easing="ease_in"),
            ],
            loop=False,
        ),
    ]


def create_gesture_tracks(entity_name: str, gesture: str = "point_right",
                           duration: int = 45) -> List[AnimationTrack]:
    """Hand/arm gesture (simplified as rotation + position)."""
    return [
        AnimationTrack(
            property=AnimationProperty.ROTATION.value,
            keyframes=[
                Keyframe(frame=0, value=0.0, easing="ease_out"),
                Keyframe(frame=duration // 3, value=15.0 if "right" in gesture else -15.0, easing="ease_out"),
                Keyframe(frame=2 * duration // 3, value=0.0, easing="ease_in"),
                Keyframe(frame=duration, value=0.0, easing="linear"),
            ],
            loop=False,
        ),
    ]


__all__ = [
    "EasingType",
    "AnimationProperty",
    "Keyframe",
    "AnimationTrack",
    "AnimationState",
    "AnimationStateDefinition",
    "LayerAnimation",
    "AnimationStateMachine",
    "create_idle_tracks",
    "create_speak_tracks",
    "create_enter_tracks",
    "create_exit_tracks",
    "create_gesture_tracks",
]
