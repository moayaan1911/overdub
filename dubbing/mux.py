"""Stage five: put the English track onto the original video."""

from __future__ import annotations

import os
import subprocess

from dubbing.models import PipelineError

AUDIO_BITRATE = "192k"


def mux(media_path: str, audio_path: str, output_path: str) -> str:
    """Replace the audio track and copy the video stream untouched.

    The video stream is copied rather than re-encoded, which keeps the picture
    and its timing exactly as the source had them and keeps the run cheap. Only
    the audio is rebuilt, because that is the part the dub changed.

    Args:
        media_path: path to the original downloaded media.
        audio_path: path to the assembled English track.
        output_path: path the dubbed video is written to.

    Returns:
        str: path to the dubbed video.

    Raises:
        PipelineError: if ffmpeg fails to write the output.
    """
    directory = os.path.dirname(output_path)
    if directory:
        os.makedirs(directory, exist_ok=True)

    command = [
        "ffmpeg",
        "-y",
        "-v",
        "error",
        "-i",
        media_path,
        "-i",
        audio_path,
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        AUDIO_BITRATE,
        output_path,
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError("mux failed: " + result.stderr.strip()[-800:])
    print("[mux] wrote " + output_path)
    return output_path
