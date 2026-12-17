"""Stage two: transcribe the speech and translate it into English."""

from __future__ import annotations

import json
import os
import subprocess
import time
import wave

import numpy as np

from dubbing.models import PipelineError, Segment

WHISPER_SAMPLE_RATE = 16000
TRANSCRIPT_FILENAME = "transcript.json"

DEFAULT_MERGE_GAP = 0.35
DEFAULT_MAX_SPAN = 12.0


def load_audio(media_path: str, work_dir: str) -> np.ndarray:
    """Decode the audio track to mono float samples for Whisper.

    ffmpeg does the decoding rather than PyAV. faster-whisper 1.2.1 passes a
    metadata_errors argument that current PyAV releases reject, so its own
    decoder raises before any speech is read. Handing it an array skips that
    path entirely and keeps the decode step inside a tool we already require.

    Args:
        media_path: path to the downloaded media.
        work_dir: cache directory holding the decoded wav.

    Returns:
        numpy.ndarray: mono float32 samples at 16 kHz.

    Raises:
        PipelineError: if ffmpeg cannot decode the audio track.
    """
    wav_path = os.path.join(work_dir, "whisper_input.wav")
    if not os.path.exists(wav_path):
        command = [
            "ffmpeg",
            "-y",
            "-v",
            "error",
            "-i",
            media_path,
            "-vn",
            "-ac",
            "1",
            "-ar",
            str(WHISPER_SAMPLE_RATE),
            "-c:a",
            "pcm_s16le",
            wav_path,
        ]
        result = subprocess.run(command, capture_output=True, text=True)
        if result.returncode != 0:
            raise PipelineError(
                "audio decode failed: " + result.stderr.strip()[-800:]
            )
        print("[transcribe] decoded audio to " + wav_path)
    with wave.open(wav_path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def _load_cached(transcript_path: str) -> list[Segment]:
    """Read a transcript file written by an earlier run.

    Args:
        transcript_path: path to the transcript JSON file.

    Returns:
        list[Segment]: the persisted segments, without rendered clips.
    """
    with open(transcript_path, "r", encoding="utf-8") as handle:
        payload = json.load(handle)
    return [Segment.from_dict(entry) for entry in payload]


def _save(transcript_path: str, segments: list[Segment]) -> None:
    """Write segments to the transcript file.

    Args:
        transcript_path: destination path.
        segments: segments to persist.
    """
    payload = [segment.to_dict() for segment in segments]
    with open(transcript_path, "w", encoding="utf-8") as handle:
        json.dump(payload, handle, ensure_ascii=False, indent=1)


def transcribe(
    media_path: str, work_dir: str, model_size: str = "small"
) -> list[Segment]:
    """Transcribe the speech and translate it into English.

    Args:
        media_path: path to the downloaded media.
        work_dir: cache directory the transcript is written into.
        model_size: Whisper model size to load.

    Returns:
        list[Segment]: English lines with their original timestamps.

    Raises:
        PipelineError: if the model cannot be loaded or the audio has no speech.
    """
    transcript_path = os.path.join(work_dir, TRANSCRIPT_FILENAME)
    if os.path.exists(transcript_path):
        segments = _load_cached(transcript_path)
        print("[transcribe] cached transcript reused, {} lines".format(len(segments)))
        return segments

    from faster_whisper import WhisperModel

    started = time.time()
    print("[transcribe] loading model " + model_size)
    try:
        model = WhisperModel(model_size, device="cpu", compute_type="int8")
    except Exception as error:
        raise PipelineError("could not load whisper model: {}".format(error))
    print("[transcribe] model ready in {:.1f}s".format(time.time() - started))

    audio = load_audio(media_path, work_dir)
    segment_iter, info = model.transcribe(
        audio,
        task="translate",
        beam_size=1,
        vad_filter=True,
    )
    print(
        "[transcribe] source language {} (p={:.2f})".format(
            info.language, info.language_probability
        )
    )

    segments: list[Segment] = []
    for index, chunk in enumerate(segment_iter, start=1):
        text = chunk.text.strip()
        if not text:
            continue
        segments.append(
            Segment(start=round(chunk.start, 3), end=round(chunk.end, 3), text=text)
        )
        if index % 10 == 0:
            print(
                "[transcribe] {} lines, at {:.0f}s of {:.0f}s".format(
                    len(segments), chunk.end, info.duration
                )
            )

    if not segments:
        raise PipelineError("no speech detected in " + media_path)

    _save(transcript_path, segments)
    print(
        "[transcribe] done, {} lines in {:.1f}s".format(
            len(segments), time.time() - started
        )
    )
    return segments


def merge_segments(
    segments: list[Segment],
    max_gap: float = DEFAULT_MERGE_GAP,
    max_span: float = DEFAULT_MAX_SPAN,
) -> list[Segment]:
    """Combine neighbouring segments that belong to the same breath.

    Whisper splits on short pauses, so continuous speech arrives as fragments
    of a couple of seconds. Every fragment then has to be spoken inside its own
    tiny slot, which forces the voice to speed up and spill into the next line.
    Merging fragments that sit close together gives the voice the whole span to
    speak into, which reads better and renders cheaper.

    Args:
        segments: segments from the transcribe stage, in playback order.
        max_gap: largest silence in seconds that still counts as one breath.
        max_span: longest merged block in seconds, so timing stays responsive.

    Returns:
        list[Segment]: merged segments carrying joined text.
    """
    merged: list[Segment] = []
    for segment in segments:
        if merged:
            previous = merged[-1]
            gap = segment.start - previous.end
            span = segment.end - previous.start
            if gap <= max_gap and span <= max_span:
                previous.end = round(segment.end, 3)
                previous.text = (previous.text + " " + segment.text).strip()
                continue
        merged.append(Segment(start=segment.start, end=segment.end, text=segment.text))
    return merged
