"""Unit tests for the Audio Narration Pipeline (TTS, lip-sync, audio cues)."""

import pytest

from pvse.domain.audio_narration import (
    TTSService,
    CharacterVoice,
    VoiceStyle,
    AudioCue,
    VISEME_NAMES,
    create_tts_service,
    DEFAULT_VOICES,
)


def test_create_tts_service():
    """Test TTS service creation with default voices."""
    service = create_tts_service()
    assert service is not None
    assert len(service._character_voices) >= len(DEFAULT_VOICES)
    for name in DEFAULT_VOICES:
        assert name in service._character_voices


def test_character_voice_config():
    """Test CharacterVoice configuration."""
    voice = CharacterVoice(
        character_name="hero",
        voice_id="en-US-GuyNeural",
        style=VoiceStyle.DRAMATIC,
        rate="-10%",
        pitch="-5Hz",
        volume="+0%",
    )
    assert voice.character_name == "hero"
    assert voice.voice_id == "en-US-GuyNeural"
    assert voice.style == VoiceStyle.DRAMATIC
    assert voice.rate == "-10%"


def test_viseme_names():
    """Test standard viseme names list."""
    assert len(VISEME_NAMES) == 22
    assert VISEME_NAMES[0] == "sil"
    assert VISEME_NAMES[1] == "ae"
    assert VISEME_NAMES[21] == "t"


def test_audio_cue_creation():
    """Test AudioCue dataclass."""
    cue = AudioCue(
        asset_id="audio_123.mp3",
        start_frame=10,
        duration_frames=60,
        volume=0.8,
        fade_in_frames=5,
        fade_out_frames=5,
    )
    assert cue.asset_id == "audio_123.mp3"
    assert cue.start_frame == 10
    assert cue.duration_frames == 60
    assert cue.volume == 0.8


def test_tts_service_set_get_voice():
    """Test setting and getting character voices."""
    service = TTSService()
    voice = CharacterVoice("test_char", "en-US-AriaNeural", VoiceStyle.CALM)
    service.set_character_voice("test_char", voice)
    retrieved = service.get_character_voice("test_char")
    assert retrieved is not None
    assert retrieved.voice_id == "en-US-AriaNeural"
    assert retrieved.style == VoiceStyle.CALM


def test_ssml_generation():
    """Test SSML generation with different styles."""
    service = TTSService()
    voice = CharacterVoice("test", "en-US-AriaNeural", VoiceStyle.DRAMATIC, rate="-10%")
    ssml = service._build_ssml("Hello world", voice)
    assert "en-US-AriaNeural" in ssml
    assert 'style="dramatic"' in ssml
    assert 'rate="-10%"' in ssml
    assert "Hello world" in ssml


def test_viseme_to_lip_sync():
    """Test viseme to lip-sync frame conversion."""
    service = TTSService()
    visemes = [
        type('VisemeEvent', (), {'offset_ms': 0, 'duration_ms': 500, 'viseme_id': 1})(),
        type('VisemeEvent', (), {'offset_ms': 500, 'duration_ms': 300, 'viseme_id': 5})(),
    ]
    lip_sync = service.visemes_to_lip_sync(visemes, frame_rate=30)
    assert len(lip_sync) == 2
    assert lip_sync[0]["start_frame"] == 0
    assert lip_sync[0]["end_frame"] == 15  # 500ms * 30fps / 1000 = 15
    assert lip_sync[0]["viseme_name"] == "ae"


@pytest.mark.asyncio
async def test_tts_synthesize_basic():
    """Test basic TTS synthesis (requires network)."""
    service = TTSService()
    result = await service.synthesize("Hello world", "test_char")
    assert result.text == "Hello world"
    assert result.voice == "en-US-AriaNeural"  # default voice
    # Audio file should be created
    import os
    assert os.path.exists(result.audio_path)
    assert os.path.getsize(result.audio_path) > 0
    # Metadata may be empty depending on voice/engine support
    # Just verify structure exists
    assert isinstance(result.visemes, list)
    assert isinstance(result.word_boundaries, list)


__all__ = [
    "test_create_tts_service",
    "test_character_voice_config",
    "test_viseme_names",
    "test_audio_cue_creation",
    "test_tts_service_set_get_voice",
    "test_ssml_generation",
    "test_viseme_to_lip_sync",
    "test_tts_synthesize_basic",
]
