"""Stage three: generate one English audio clip per segment."""

from __future__ import annotations

import asyncio
import hashlib
import os
import time

from dubbing.models import PipelineError, Segment

DEFAULT_VOICE = "en-US-AndrewNeural"
MIN_CLIP_BYTES = 1024
RETRY_DELAY_SECONDS = 1.5


async def _render(text: str, voice: str, path: str) -> None:
    """Render one piece of text to an audio file.

    Args:
        text: the English text to speak.
        voice: the edge-tts voice identifier.
        path: destination audio file.
    """
    import edge_tts

    await edge_tts.Communicate(text, voice).save(path)


def _clip_name(text: str) -> str:
    """Return a cache file name derived from the text being spoken.

    Naming clips by content rather than by position means a change to the
    merge settings, and therefore to where the lines fall, cannot silently
    reuse a clip that was rendered for different words.

    Args:
        text: the English text to speak.

    Returns:
        str: a stable file name for this line.
    """
    digest = hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]
    return digest + ".mp3"


def _is_usable(path: str) -> bool:
    """Report whether a cached clip exists and holds real audio.

    Args:
        path: candidate clip path.

    Returns:
        bool: True when the file is present and not a truncated write.
    """
    return os.path.exists(path) and os.path.getsize(path) > MIN_CLIP_BYTES


def _render_with_retries(text: str, voice: str, path: str, attempts: int) -> bool:
    """Render a clip, retrying transient service failures.

    edge-tts talks to a remote service, so a single failure is not a reason to
    drop a line. Backing off a little between attempts clears most of them.

    Args:
        text: the English text to speak.
        voice: the edge-tts voice identifier.
        path: destination audio file.
        attempts: how many times to try before giving up.

    Returns:
        bool: True when a clip was written.
    """
    for attempt in range(1, attempts + 1):
        try:
            asyncio.run(_render(text, voice, path))
            return True
        except Exception as error:
            if attempt == attempts:
                print("[synthesize] gave up on a line: {}".format(error))
                return False
            time.sleep(RETRY_DELAY_SECONDS * attempt)
    return False


def synthesize(
    segments: list[Segment], work_dir: str, voice: str = DEFAULT_VOICE, retries: int = 3
) -> list[Segment]:
    """Render each segment to an English audio clip.

    Args:
        segments: segments from the transcribe stage, in playback order.
        work_dir: cache directory the clips are written into.
        voice: the voice identifier used for every clip.
        retries: attempts per clip before the line is left silent.

    Returns:
        list[Segment]: the same segments with clip_path filled in.

    Raises:
        PipelineError: if every line failed to render.
    """
    segment_dir = os.path.join(work_dir, "segments")
    os.makedirs(segment_dir, exist_ok=True)

    started = time.time()
    total = len(segments)
    failures = 0
    rendered: list[Segment] = []

    for index, segment in enumerate(segments, start=1):
        clip_path = os.path.join(segment_dir, _clip_name(segment.text))
        if not _is_usable(clip_path):
            if not _render_with_retries(segment.text, voice, clip_path, retries):
                failures += 1
        rendered.append(
            Segment(
                start=segment.start,
                end=segment.end,
                text=segment.text,
                clip_path=clip_path if _is_usable(clip_path) else None,
            )
        )
        if index % 10 == 0 or index == total:
            print("[synthesize] {}/{} clips".format(index, total))

    if failures >= total:
        raise PipelineError("every line failed to render")

    print(
        "[synthesize] done in {:.1f}s, {} clips, {} failures".format(
            time.time() - started, total, failures
        )
    )
    return rendered
