"""Stage four: place every clip on its original timestamp."""

import os
import subprocess
import wave

import numpy as np

SAMPLE_RATE = 24000
TARGET_RMS = 0.06
PEAK_CEILING = 0.98


def clip_duration(path):
    """Return the duration of an audio file in seconds.

    Args:
        path: path to the audio file.

    Returns:
        float: duration in seconds.
    """
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-show_entries",
        "format=duration",
        "-of",
        "default=noprint_wrappers=1:nokey=1",
        path,
    ]
    return float(subprocess.check_output(cmd).decode("utf-8").strip())


def fit_clip(clip_path, out_path, slot, max_speedup):
    """Render a clip into exactly one speech slot as mono PCM.

    Args:
        clip_path: source clip from the synthesize stage.
        out_path: wav file written by ffmpeg.
        slot: slot length in seconds available for this segment.
        max_speedup: ceiling for the atempo speed up factor.

    Returns:
        float: the tempo factor that was applied.
    """
    duration = clip_duration(clip_path)
    tempo = 1.0
    if duration > slot + 0.02:
        tempo = min(max_speedup, duration / slot)
    filters = []
    if abs(tempo - 1.0) > 0.01:
        filters.append("atempo={:.4f}".format(tempo))
    filters.append("apad=whole_dur={:.3f}".format(slot))
    cmd = [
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
    subprocess.run(cmd, check=True)
    return tempo


def read_pcm(path):
    """Read a 16 bit mono wav into float samples.

    Args:
        path: wav file path.

    Returns:
        numpy.ndarray: samples scaled into minus one to one.
    """
    with wave.open(path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def write_pcm(path, samples):
    """Write float samples to a 16 bit mono wav file.

    Args:
        path: destination wav path.
        samples: float samples in minus one to one.

    Returns:
        None
    """
    clipped = np.clip(samples, -1.0, 1.0)
    with wave.open(path, "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(SAMPLE_RATE)
        handle.writeframes((clipped * 32767.0).astype(np.int16).tobytes())


def align(clips, work_dir, duration, max_speedup=1.25):
    """Assemble one continuous English track at the original duration.

    Args:
        clips: segments paired with their rendered clip paths.
        work_dir: per video cache directory the track is written into.
        duration: length of the source media in seconds.
        max_speedup: ceiling for time compression of an overlong line.

    Returns:
        str: path to the assembled English track.
    """
    started_note = "[align] placing {} segments".format(len(clips))
    print(started_note)

    fitted_dir = os.path.join(work_dir, "fitted")
    os.makedirs(fitted_dir, exist_ok=True)

    total_samples = int(round(float(duration) * SAMPLE_RATE))
    track = np.zeros(total_samples, dtype=np.float32)

    placed = 0
    tempo_hits = 0
    overlaps = 0
    positions = []

    for index, segment in enumerate(clips, start=1):
        clip_path = segment.get("clip")
        if not clip_path or not os.path.exists(clip_path):
            continue
        slot = max(0.12, float(segment["end"]) - float(segment["start"]))
        fitted_path = os.path.join(fitted_dir, "{:05d}.wav".format(index))
        tempo = fit_clip(clip_path, fitted_path, slot, max_speedup)
        if tempo > 1.01:
            tempo_hits += 1

        samples = read_pcm(fitted_path)
        rms = float(np.sqrt(np.mean(samples * samples))) if samples.size else 0.0
        if rms > 1e-5:
            gain = TARGET_RMS / rms
            peak = float(np.max(np.abs(samples)))
            if peak * gain > PEAK_CEILING:
                gain = PEAK_CEILING / peak if peak > 0 else 1.0
            samples = samples * gain

        start_sample = int(round(float(segment["start"]) * SAMPLE_RATE))
        end_sample = min(start_sample + samples.size, total_samples)
        span = end_sample - start_sample
        if span <= 0:
            continue
        if positions and start_sample < positions[-1]:
            overlaps += 1
        positions.append(end_sample)
        track[start_sample:end_sample] += samples[:span]
        placed += 1

        if index % 25 == 0:
            print(
                "[align] {}/{} placed, at {:.0f}s".format(
                    index, len(clips), segment["start"]
                )
            )

    peak = float(np.max(np.abs(track))) if track.size else 0.0
    if peak > PEAK_CEILING:
        track = track * (PEAK_CEILING / peak)

    audio_path = os.path.join(work_dir, "english_track.wav")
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
