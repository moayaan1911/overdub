"""Stage four: place every clip on its original timestamp."""

from __future__ import annotations

import os
import subprocess
import wave

import numpy as np

from dubbing.models import PipelineError, Segment

SAMPLE_RATE = 24000
TARGET_RMS = 0.06
PEAK_CEILING = 0.98
DEFAULT_MAX_SPEEDUP = 1.25
MIN_AUDIBLE_RMS = 1e-5

TRACK_FILENAME = "english_track.wav"


def media_duration(path: str) -> float:
    """Return the duration of an audio file in seconds.

    Args:
        path: path to the audio file.

    Returns:
        float: duration in seconds.

    Raises:
        PipelineError: if ffprobe cannot read the file.
    """
    command = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        path,
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError("could not read duration of " + path)
    return float(result.stdout.strip())


def fit_clip(
    clip_path: str, out_path: str, slot: float, max_speedup: float
) -> float:
    """Render a clip into exactly one speech slot as mono PCM.

    Compression is capped rather than solved for. Pushing a line past the cap
    to make it fit would make the voice sound unnatural, so an overlong line is
    allowed to run into the next one instead.

    Args:
        clip_path: source clip from the synthesize stage.
        out_path: wav file written by ffmpeg.
        slot: slot length in seconds available for this line.
        max_speedup: ceiling for the atempo speed up factor.

    Returns:
        float: the tempo factor that was applied.

    Raises:
        PipelineError: if ffmpeg fails to render the fitted clip.
    """
    duration = media_duration(clip_path)
    tempo = 1.0
    if duration > slot + 0.02:
        tempo = min(max_speedup, duration / slot)

    filters = []
    if abs(tempo - 1.0) > 0.01:
        filters.append("atempo={:.4f}".format(tempo))
    filters.append("apad=whole_dur={:.3f}".format(slot))

    command = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        clip_path,
        "-af",
        ",".join(filters),
        "-ar",
        str(SAMPLE_RATE),
        "-ac",
        "1",
        out_path,
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError(
            "clip fit failed for {}: {}".format(
                os.path.basename(clip_path), result.stderr.strip()[-400:]
            )
        )
    return tempo


def read_pcm(path: str) -> np.ndarray:
    """Read a 16 bit mono wav into float samples.

    Args:
        path: wav file path.

    Returns:
        numpy.ndarray: samples scaled into the minus one to one range.
    """
    with wave.open(path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def write_pcm(path: str, samples: np.ndarray) -> None:
    """Write float samples to a 16 bit mono wav file.

    Args:
        path: destination wav path.
        samples: float samples in the minus one to one range.
    """
    clipped = np.clip(samples, -1.0, 1.0)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes((clipped * 32767.0).astype(np.int16).tobytes())


def _normalise(samples: np.ndarray) -> np.ndarray:
    """Lift or lower one clip towards a consistent level.

    Levels are matched per line because the voice service returns clips at
    slightly different loudness, and a track that jumps in volume sounds
    broken even when the timing is right.

    Args:
        samples: mono float samples for one line.

    Returns:
        numpy.ndarray: the same samples with adjusted gain.
    """
    rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
    if rms <= MIN_AUDIBLE_RMS:
        return samples
    gain = TARGET_RMS / rms
    peak = float(np.max(np.abs(samples)))
    if peak * gain > PEAK_CEILING:
        gain = PEAK_CEILING / peak if peak > 0 else 1.0
    return samples * gain


def align(
    segments: list[Segment],
    work_dir: str,
    duration: float,
    max_speedup: float = DEFAULT_MAX_SPEEDUP,
) -> str:
    """Assemble one continuous English track at the original duration.

    Args:
        segments: segments carrying rendered clip paths, in playback order.
        work_dir: cache directory the track is written into.
        duration: length of the source media in seconds.
        max_speedup: ceiling for time compression of an overlong line.

    Returns:
        str: path to the assembled English track.

    Raises:
        PipelineError: if no line could be placed.
    """
    print("[align] placing {} lines".format(len(segments)))

    fitted_dir = os.path.join(work_dir, "fitted")
    os.makedirs(fitted_dir, exist_ok=True)

    # The buffer is the full source length, so a line that would run past the
    # end is truncated by the same rule the player applies anyway.
    total_samples = int(round(float(duration) * SAMPLE_RATE))
    track = np.zeros(total_samples, dtype=np.float32)

    placed = 0
    tempo_hits = 0
    overlaps = 0
    previous_end = 0

    for index, segment in enumerate(segments, start=1):
        if not segment.clip_path or not os.path.exists(segment.clip_path):
            continue

        fitted_path = os.path.join(fitted_dir, "{:05d}.wav".format(index))
        tempo = fit_clip(segment.clip_path, fitted_path, segment.span, max_speedup)
        if tempo > 1.01:
            tempo_hits += 1

        samples = _normalise(read_pcm(fitted_path))
        start_sample = int(round(segment.start * SAMPLE_RATE))
        end_sample = min(start_sample + samples.size, total_samples)
        span = end_sample - start_sample
        if span <= 0:
            continue

        if start_sample < previous_end:
            overlaps += 1
        previous_end = end_sample
        track[start_sample:end_sample] += samples[:span]
        placed += 1

        if index % 25 == 0:
            print(
                "[align] {}/{} placed, at {:.0f}s".format(
                    index, len(segments), segment.start
                )
            )

    if placed == 0:
        raise PipelineError("no lines could be placed on the track")

    peak = float(np.max(np.abs(track))) if track.size else 0.0
    if peak > PEAK_CEILING:
        track = track * (PEAK_CEILING / peak)

    audio_path = os.path.join(work_dir, TRACK_FILENAME)
    write_pcm(audio_path, track)

    print(
        "[align] placed {} lines, {} speed ups, {} overlaps".format(
            placed, tempo_hits, overlaps
        )
    )
    print(
        "[align] track {:.1f}s against video {:.1f}s".format(
            track.size / SAMPLE_RATE, duration
        )
    )
    return audio_path
