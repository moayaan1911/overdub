"""Stage two: transcribe the speech and translate it into English."""

import json
import os
import subprocess
import time
import wave

import numpy as np

WHISPER_SAMPLE_RATE = 16000


def load_audio(media_path, work_dir):
    """Decode the audio track to 16 kHz mono float samples for Whisper.

    ffmpeg does the decoding rather than PyAV, because faster-whisper 1.2.1
    passes a metadata_errors argument that current PyAV releases no longer
    accept, and the library path fails before any speech is read.

    Args:
        media_path: path to the downloaded media.
        work_dir: per video cache directory holding the decoded wav.

    Returns:
        numpy.ndarray: mono float32 samples at 16 kHz.
    """
    wav_path = os.path.join(work_dir, "whisper_input.wav")
    if not os.path.exists(wav_path):
        cmd = [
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
        subprocess.run(cmd, check=True)
        print("[transcribe] decoded audio to " + wav_path)
    with wave.open(wav_path, "rb") as handle:
        frames = handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype=np.int16).astype(np.float32) / 32768.0


def transcribe(media_path, work_dir, model_size="small"):
    """Produce English text with per segment timestamps.

    Args:
        media_path: path to the downloaded media.
        work_dir: per video cache directory the transcript is written into.
        model_size: Whisper model size to load.

    Returns:
        list: segments, each with a start, an end and its English text.
    """
    transcript_path = os.path.join(work_dir, "transcript.json")
    if os.path.exists(transcript_path):
        with open(transcript_path, "r", encoding="utf-8") as handle:
            segments = json.load(handle)
        print("[transcribe] cached transcript reused, {} segments".format(len(segments)))
        return segments

    from faster_whisper import WhisperModel

    started = time.time()
    print("[transcribe] loading model " + model_size)
    model = WhisperModel(model_size, device="cpu", compute_type="int8")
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

    segments = []
    for index, segment in enumerate(segment_iter, start=1):
        text = segment.text.strip()
        if not text:
            continue
        segments.append(
            {
                "start": round(segment.start, 3),
                "end": round(segment.end, 3),
                "text": text,
            }
        )
        if index % 10 == 0:
            print(
                "[transcribe] {} segments, at {:.0f}s of {:.0f}s".format(
                    len(segments), segment.end, info.duration
                )
            )

    with open(transcript_path, "w", encoding="utf-8") as handle:
        json.dump(segments, handle, ensure_ascii=False, indent=1)

    print(
        "[transcribe] done, {} segments in {:.1f}s".format(
            len(segments), time.time() - started
        )
    )
    return segments
