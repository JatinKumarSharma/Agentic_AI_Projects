"""Unit tests for the Animation State Machine."""

from pvse.domain.animation_state_machine import (
    AnimationStateMachine,
    AnimationState,
    AnimationTrack,
    Keyframe,
    AnimationProperty,
    create_idle_tracks,
    create_speak_tracks,
    create_enter_tracks,
    create_exit_tracks,
    create_gesture_tracks,
)


def test_animation_state_machine_basic():
    """Test basic state machine setup and track generation."""
    machine = AnimationStateMachine("test_char")
    idle = create_idle_tracks("test_char", duration=60)
    speak = create_speak_tracks("test_char", duration=120)

    machine.add_state(AnimationState.IDLE, idle)
    machine.add_state(AnimationState.SPEAK, speak)
    machine.set_transition(AnimationState.IDLE, AnimationState.SPEAK, 8)
    machine.set_transition(AnimationState.SPEAK, AnimationState.IDLE, 8)

    # Get tracks for IDLE -> SPEAK sequence
    tracks = machine.get_tracks_for_sequence(
        [AnimationState.IDLE, AnimationState.SPEAK], start_frame=0
    )

    # idle has pos_y + rotation, speak has scale_y + rotation
    # rotation tracks are merged -> 3 unique properties
    assert len(tracks) == 3
    props = {t.property for t in tracks}
    assert "transform.position.y" in props
    assert "transform.rotation" in props
    assert "transform.scale.y" in props


def test_animation_state_machine_three_states():
    """Test sequence of three states with blending."""
    machine = AnimationStateMachine("test_char")
    machine.add_state(AnimationState.IDLE, create_idle_tracks("test_char", 60))
    machine.add_state(AnimationState.SPEAK, create_speak_tracks("test_char", 120))
    machine.add_state(AnimationState.GESTURE, create_gesture_tracks("test_char", gesture="point_right", duration=45))

    machine.set_transition(AnimationState.IDLE, AnimationState.SPEAK, 6)
    machine.set_transition(AnimationState.SPEAK, AnimationState.GESTURE, 6)
    machine.set_transition(AnimationState.GESTURE, AnimationState.IDLE, 6)

    tracks = machine.get_tracks_for_sequence(
        [AnimationState.IDLE, AnimationState.SPEAK, AnimationState.GESTURE], start_frame=0
    )

    # Should have tracks from all three states
    prop_names = {t.property for t in tracks}
    assert "transform.position.y" in prop_names  # from idle
    assert "transform.scale.y" in prop_names     # from speak
    assert "transform.rotation" in prop_names    # from all


def test_create_idle_tracks():
    """Test idle track factory."""
    tracks = create_idle_tracks("arjuna", duration=60)
    assert len(tracks) == 2
    # position.y and rotation
    props = {t.property for t in tracks}
    assert "transform.position.y" in props
    assert "transform.rotation" in props
    # Should loop
    for t in tracks:
        assert t.loop is True


def test_create_speak_tracks():
    """Test speak track factory."""
    tracks = create_speak_tracks("arjuna", duration=120)
    assert len(tracks) == 2
    props = {t.property for t in tracks}
    assert "transform.scale.y" in props  # jaw movement
    assert "transform.rotation" in props  # head nod
    for t in tracks:
        assert t.loop is False


def test_create_enter_exit_tracks():
    """Test enter/exit track factories."""
    enter = create_enter_tracks("arjuna", duration=60, from_side="left")
    exit_ = create_exit_tracks("arjuna", duration=60, to_side="right")

    assert len(enter) == 2  # position.x, opacity
    assert len(exit_) == 2

    # Enter from left should start negative
    pos_x = next(t for t in enter if t.property == "transform.position.x")
    assert pos_x.keyframes[0].value < 0
    assert pos_x.keyframes[-1].value == 0

    # Exit to right should end positive
    pos_x_exit = next(t for t in exit_ if t.property == "transform.position.x")
    assert pos_x_exit.keyframes[0].value == 0
    assert pos_x_exit.keyframes[-1].value > 0


def test_create_gesture_tracks():
    """Test gesture track factory."""
    tracks = create_gesture_tracks("arjuna", gesture="point_right", duration=45)
    assert len(tracks) == 1
    assert tracks[0].property == "transform.rotation"
    assert not tracks[0].loop


def test_keyframe_easing_and_hold():
    """Test Keyframe with easing and hold_frames."""
    kf = Keyframe(frame=10, value=1.0, easing="ease_in_out", hold_frames=5)
    assert kf.frame == 10
    assert kf.value == 1.0
    assert kf.easing == "ease_in_out"
    assert kf.hold_frames == 5

    vsdl = kf.to_vsdl()
    assert vsdl["frame"] == 10
    assert vsdl["value"] == 1.0
    assert vsdl["easing"] == "ease_in_out"
    assert vsdl["hold_frames"] == 5


def test_animation_track_to_vsdl():
    """Test AnimationTrack VSDL conversion."""
    track = AnimationTrack(
        property="transform.position.x",
        keyframes=[
            Keyframe(frame=0, value=0.0),
            Keyframe(frame=30, value=100.0, easing="ease_out"),
        ],
        loop=False,
    )
    vsdl = track.to_vsdl()
    assert vsdl["property"] == "transform.position.x"
    assert len(vsdl["keyframes"]) == 2
    assert vsdl["loop"] is False


__all__ = [
    "test_animation_state_machine_basic",
    "test_animation_state_machine_three_states",
    "test_create_idle_tracks",
    "test_create_speak_tracks",
    "test_create_enter_exit_tracks",
    "test_create_gesture_tracks",
    "test_keyframe_easing_and_hold",
    "test_animation_track_to_vsdl",
]
