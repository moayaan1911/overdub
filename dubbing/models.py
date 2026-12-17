"""Typed records that move between pipeline stages."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Mapping

MIN_SLOT_SECONDS = 0.12
"""Shortest slot a line may be placed in, so a zero width segment cannot
produce a zero length audio block."""


class PipelineError(RuntimeError):
    """Raised when a pipeline stage cannot complete its work.

    Stages raise this instead of a bare exception so callers can tell a failed
    stage apart from a programming error, and so the message can carry the
    command or path that failed.
    """


@dataclass(slots=True)
class Segment:
    """A span of English speech and the timing it has to keep.

    Attributes:
        start: Offset in seconds from the start of the source video.
        end: Offset in seconds where the source stops speaking this line.
        text: English text to be spoken.
        clip_path: Rendered audio for this line, once the voice stage has run.
    """

    start: float
    end: float
    text: str
    clip_path: str | None = None

    @property
    def span(self) -> float:
        """Slot length available to speak this line, in seconds."""
        return max(MIN_SLOT_SECONDS, self.end - self.start)

    def to_dict(self) -> dict[str, float | str]:
        """Return the entry shape persisted in the transcript file."""
        return {"start": self.start, "end": self.end, "text": self.text}

    @classmethod
    def from_dict(cls, payload: Mapping[str, Any]) -> "Segment":
        """Build a segment from a persisted transcript entry.

        Args:
            payload: One entry read from the transcript JSON file.

        Returns:
            Segment: the parsed segment, without a rendered clip.
        """
        return cls(
            start=float(payload["start"]),
            end=float(payload["end"]),
            text=str(payload["text"]),
        )


@dataclass(slots=True)
class MediaInfo:
    """Facts about a downloaded media file.

    Attributes:
        video_id: Identifier of the source video, used as the cache key.
        path: Absolute path to the downloaded file.
        work_dir: Cache directory holding every artifact for this video.
        url: The source URL this media was fetched from.
        duration: Length in seconds.
        width: Video width in pixels.
        height: Video height in pixels.
        video_codec: Video codec name reported by ffprobe.
        audio_codec: Audio codec name reported by ffprobe.
        sample_rate: Audio sample rate in hertz, when an audio stream exists.
        size_bytes: Size of the file on disk.
    """

    video_id: str
    path: str
    work_dir: str
    url: str
    duration: float
    width: int
    height: int
    video_codec: str
    audio_codec: str
    sample_rate: int | None
    size_bytes: int

    @property
    def resolution(self) -> str:
        """Resolution as a display string, for logs and the README."""
        return "{}x{}".format(self.width, self.height)
