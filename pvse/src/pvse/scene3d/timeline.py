"""Frame-based timeline helpers."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class Timeline:
    fps: int = 24
    duration_frames: int = 0

    @property
    def duration_seconds(self) -> float:
        return self.duration_frames / float(self.fps)

    def seconds(self, frame: int) -> float:
        return frame / float(self.fps)

    def frame_at(self, seconds: float) -> int:
        return max(0, min(self.duration_frames, round(seconds * self.fps)))
