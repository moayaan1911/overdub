"""Stage five: put the English track onto the original video."""

import os
import subprocess


def mux(media_path, audio_path, output_path):
    """Replace the audio track and copy the video stream untouched.

    Args:
        media_path: path to the original downloaded media.
        audio_path: path to the assembled English track.
        output_path: path the dubbed video is written to.

    Returns:
        str: path to the dubbed video.
    """
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    cmd = [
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
        "192k",
        output_path,
    ]
    subprocess.run(cmd, check=True)
    print("[mux] wrote " + output_path)
    return output_path
