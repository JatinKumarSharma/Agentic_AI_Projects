"""Audio/Narration Pipeline - TTS generation, lip-sync metadata, and audio cue integration.

Provides text-to-speech for dialogue, viseme-based lip-sync timing,
and audio cue integration into VSDL scenes.
"""

import asyncio
import json
import os
import tempfile
import uuid
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional
from enum import Enum

try:
    import edge_tts
except ImportError:  # optional: only needed for Edge TTS synthesis
    edge_tts = None  # type: ignore[assignment]


class VoiceStyle(Enum):
    """Voice style presets for different character types."""
    NEUTRAL = "neutral"
    DRAMATIC = "dramatic"
    CALM = "calm"
    EXCITED = "excited"
    WHISPER = "whisper"
    SHOUT = "shout"


@dataclass
class VisemeEvent:
    """A single viseme (mouth shape) event from TTS."""
    offset_ms: int
    viseme_id: int  # 0-21 standard viseme set
    duration_ms: int = 0


@dataclass
class AudioCue:
    """An audio cue for a shot/scene (matches VSDL audioCue)."""
    cue_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    asset_id: str = ""
    start_frame: int = 0
    duration_frames: int = 0
    volume: float = 1.0
    fade_in_frames: int = 0
    fade_out_frames: int = 0
    pan: float = 0.0
    loop: bool = False


@dataclass
class TTSResult:
    """Result of TTS generation."""
    audio_path: str
    duration_ms: int
    visemes: List[VisemeEvent]
    word_boundaries: List[Dict[str, Any]]
    voice: str
    text: str


@dataclass
class CharacterVoice:
    """Voice configuration for a character."""
    character_name: str
    voice_id: str  # edge-tts voice ID (e.g., "en-US-AriaNeural")
    style: VoiceStyle = VoiceStyle.NEUTRAL
    rate: str = "+0%"  # e.g., "+10%", "-20%"
    pitch: str = "+0Hz"  # e.g., "+10Hz", "-5Hz"
    volume: str = "+0%"


# Standard Microsoft viseme set (22 visemes)
VISEME_NAMES = [
    "sil", "ae", "ax", "ah", "ao", "eh", "ey", "f", "iy", "jh",
    "k", "l", "m", "n", "ng", "ow", "oy", "p", "r", "s", "sh", "t",
]


class TTSService:
    """Text-to-speech service with lip-sync metadata generation."""

    def __init__(self, output_dir: Optional[Path] = None):
        self.output_dir = output_dir or Path(tempfile.gettempdir()) / "pvse_audio"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._character_voices: Dict[str, CharacterVoice] = {}

    def set_character_voice(self, character_name: str, voice: CharacterVoice) -> None:
        """Register a voice for a character."""
        self._character_voices[character_name.lower()] = voice

    def get_character_voice(self, character_name: str) -> Optional[CharacterVoice]:
        """Get voice config for a character."""
        return self._character_voices.get(character_name.lower())

    async def synthesize(
        self,
        text: str,
        character_name: str = "narrator",
        voice_override: Optional[CharacterVoice] = None,
    ) -> TTSResult:
        """Generate speech audio and viseme metadata for text."""
        voice = voice_override or self.get_character_voice(character_name)
        if not voice:
            # Default voice
            voice = CharacterVoice(
                character_name=character_name,
                voice_id="en-US-AriaNeural",
                style=VoiceStyle.NEUTRAL,
            )

        # Build SSML with style
        ssml = self._build_ssml(text, voice)

        # Generate audio and metadata in a single stream pass
        audio_filename = f"{character_name}_{uuid.uuid4().hex[:8]}.mp3"
        audio_path = self.output_dir / audio_filename

        if edge_tts is None:
            raise RuntimeError("edge_tts is not installed; install it to use Edge TTS narration")
        proxy = os.environ.get("HTTPS_PROXY") or os.environ.get("https_proxy")
        communicate: Any = edge_tts.Communicate(ssml, voice.voice_id, proxy=proxy)
        
        # Save audio and collect metadata in one pass
        word_boundaries = []
        visemes = []
        
        with open(audio_path, "wb") as audio_file:
            async for chunk in communicate.stream():
                if chunk["type"] == "audio":
                    audio_file.write(chunk["data"])
                elif chunk["type"] == "WordBoundary":
                    word_boundaries.append({
                        "text": chunk["text"],
                        "offset_ms": chunk["offset"] // 10000,  # 100ns -> ms
                        "duration_ms": chunk["duration"] // 10000,
                    })
                elif chunk["type"] == "Viseme":
                    visemes.append(VisemeEvent(
                        offset_ms=chunk["offset"] // 10000,
                        viseme_id=chunk["viseme_id"],
                        duration_ms=0,  # Will compute from next viseme
                    ))

        # Compute viseme durations
        for i in range(len(visemes) - 1):
            visemes[i].duration_ms = visemes[i + 1].offset_ms - visemes[i].offset_ms
        if visemes:
            visemes[-1].duration_ms = 100  # Default for last

        # Get audio duration (approximate from last word boundary)
        duration_ms = word_boundaries[-1]["offset_ms"] + word_boundaries[-1]["duration_ms"] if word_boundaries else 0

        return TTSResult(
            audio_path=str(audio_path),
            duration_ms=duration_ms,
            visemes=visemes,
            word_boundaries=word_boundaries,
            voice=voice.voice_id,
            text=text,
        )

    def _build_ssml(self, text: str, voice: CharacterVoice) -> str:
        """Build SSML with voice style and prosody."""
        style_map = {
            VoiceStyle.NEUTRAL: "",
            VoiceStyle.DRAMATIC: ' style="dramatic"',
            VoiceStyle.CALM: ' style="calm"',
            VoiceStyle.EXCITED: ' style="excited"',
            VoiceStyle.WHISPER: ' style="whisper"',
            VoiceStyle.SHOUT: ' style="shout"',
        }
        style_attr = style_map.get(voice.style, "")
        
        return f'''<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="en-US">
    <voice name="{voice.voice_id}"{style_attr}>
        <prosody rate="{voice.rate}" pitch="{voice.pitch}" volume="{voice.volume}">
            {text}
        </prosody>
    </voice>
</speak>'''

    def visemes_to_lip_sync(
        self,
        visemes: List[VisemeEvent],
        frame_rate: int = 30,
    ) -> List[Dict[str, Any]]:
        """Convert viseme events to per-frame lip-sync data for animation."""
        if not visemes:
            return []

        frames = []
        for v in visemes:
            start_frame = int((v.offset_ms / 1000.0) * frame_rate)
            end_frame = start_frame + int((v.duration_ms / 1000.0) * frame_rate)
            frames.append({
                "start_frame": start_frame,
                "end_frame": end_frame,
                "viseme_id": v.viseme_id,
                "viseme_name": VISEME_NAMES[v.viseme_id] if v.viseme_id < len(VISEME_NAMES) else "unknown",
            })
        return frames


# Default voice presets for common character archetypes
DEFAULT_VOICES = {
    "hero_male": CharacterVoice("hero_male", "en-US-GuyNeural", VoiceStyle.DRAMATIC, rate="-10%"),
    "hero_female": CharacterVoice("hero_female", "en-US-AriaNeural", VoiceStyle.DRAMATIC, rate="-5%"),
    "villain": CharacterVoice("villain", "en-US-DavisNeural", VoiceStyle.DRAMATIC, rate="-15%", pitch="-10Hz"),
    "wise_mentor": CharacterVoice("wise_mentor", "en-US-TonyNeural", VoiceStyle.CALM, rate="-20%"),
    "child": CharacterVoice("child", "en-US-AnaNeural", VoiceStyle.EXCITED, rate="+10%", pitch="+20Hz"),
    "narrator": CharacterVoice("narrator", "en-US-ChristopherNeural", VoiceStyle.NEUTRAL),
    "old_wise": CharacterVoice("old_wise", "en-US-RogerNeural", VoiceStyle.CALM, rate="-25%", pitch="-15Hz"),
    "robot": CharacterVoice("robot", "en-US-EricNeural", VoiceStyle.NEUTRAL, rate="-10%", pitch="-5Hz"),
}


def create_tts_service(output_dir: Optional[Path] = None) -> TTSService:
    """Factory function to create a TTS service with default voices."""
    service = TTSService(output_dir)
    for name, voice in DEFAULT_VOICES.items():
        service.set_character_voice(name, voice)
    return service


__all__ = [
    "VoiceStyle",
    "VisemeEvent",
    "AudioCue",
    "TTSResult",
    "CharacterVoice",
    "VISEME_NAMES",
    "TTSService",
    "DEFAULT_VOICES",
    "create_tts_service",
]
