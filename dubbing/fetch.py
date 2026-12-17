"""Stage one: download a video and read its media facts."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from typing import Any

from dubbing.models import MediaInfo, PipelineError

# H.264 is preferred over AV1 because the finished dub has to play in a
# reviewer's browser and in Drive preview, where AV1 support is not a given.
VIDEO_FORMAT = (
    "bv*[vcodec^=avc1][height<=720]+ba[ext=m4a]"
    "/bv*[vcodec^=avc1][height<=720]+ba"
    "/b[height<=720]"
)

MAX_HEIGHT = 720


def yt_dlp_binary() -> str:
    """Return the yt-dlp executable that belongs to this interpreter.

    Resolving it from the running interpreter keeps downloads inside the
    project environment, so the pinned version is the one that runs.

    Returns:
        str: path to the yt-dlp executable, or the bare name as a fallback.
    """
    candidate = os.path.join(os.path.dirname(sys.executable), "yt-dlp")
    return candidate if os.path.exists(candidate) else "yt-dlp"


def _run(command: list[str]) -> subprocess.CompletedProcess:
    """Run a command and surface its failure as a pipeline error.

    Args:
        command: argv list to execute.

    Returns:
        subprocess.CompletedProcess: the finished process.

    Raises:
        PipelineError: if the command exits non zero.
    """
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise PipelineError(
            "command failed: {}\n{}".format(
                " ".join(command[:3]), result.stderr.strip()[-800:]
            )
        )
    return result


def probe(path: str) -> dict[str, Any]:
    """Read media facts for a file with ffprobe.

    Args:
        path: Path to the media file.

    Returns:
        dict: duration, width, height, codecs, sample rate and size.

    Raises:
        PipelineError: if the file has no video stream or cannot be probed.
    """
    command = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        path,
    ]
    payload = json.loads(_run(command).stdout)
    streams = payload.get("streams", [])
    video = next((s for s in streams if s.get("codec_type") == "video"), None)
    if video is None:
        raise PipelineError("no video stream found in " + path)
    audio = next((s for s in streams if s.get("codec_type") == "audio"), {})
    return {
        "duration": float(payload["format"]["duration"]),
        "width": int(video.get("width") or 0),
        "height": int(video.get("height") or 0),
        "video_codec": str(video.get("codec_name") or "unknown"),
        "audio_codec": str(audio.get("codec_name") or "none"),
        "sample_rate": int(audio["sample_rate"]) if audio.get("sample_rate") else None,
        "size": int(payload["format"].get("size") or 0),
    }


def _resolve_video_id(binary: str, url: str) -> str:
    """Return the source video identifier for a URL.

    Args:
        binary: yt-dlp executable to call.
        url: the URL to resolve.

    Returns:
        str: the video identifier.

    Raises:
        PipelineError: if no identifier could be read.
    """
    result = _run([binary, "--no-playlist", "--get-id", url])
    lines = [line.strip() for line in result.stdout.splitlines() if line.strip()]
    if not lines:
        raise PipelineError("could not resolve a video id for " + url)
    return lines[-1]


def _download(binary: str, url: str, work_dir: str, overwrite: bool) -> None:
    """Download the media for a URL into the work directory.

    Args:
        binary: yt-dlp executable to call.
        url: the URL to download.
        work_dir: directory the media is written into.
        overwrite: replace an existing download instead of reusing it.
    """
    command = [binary, "--no-playlist", "--no-progress", "--rm-cache-dir"]
    if overwrite:
        command.append("--force-overwrites")
    command += [
        "-f",
        VIDEO_FORMAT,
        "--merge-output-format",
        "mp4",
        "-o",
        os.path.join(work_dir, "%(id)s.%(ext)s"),
        url,
    ]
    _run(command)


def fetch(url: str, cache_dir: str, overwrite: bool = False) -> MediaInfo:
    """Download the video and audio for a URL into the cache.

    Args:
        url: the YouTube URL to download.
        cache_dir: root directory the media is written into.
        overwrite: replace an existing download instead of reusing it.

    Returns:
        MediaInfo: the media path, duration, resolution, codecs and size.

    Raises:
        PipelineError: if the download did not produce a usable file.
    """
    binary = yt_dlp_binary()
    video_id = _resolve_video_id(binary, url)
    work_dir = os.path.join(cache_dir, video_id)
    os.makedirs(work_dir, exist_ok=True)
    media_path = os.path.join(work_dir, video_id + ".mp4")

    if os.path.exists(media_path) and not overwrite:
        print("[fetch] cached media reused for " + video_id)
    else:
        print("[fetch] downloading " + video_id)
        _download(binary, url, work_dir, overwrite)
        if not os.path.exists(media_path):
            raise PipelineError("download finished without " + media_path)

    facts = probe(media_path)
    info = MediaInfo(
        video_id=video_id,
        path=media_path,
        work_dir=work_dir,
        url=url,
        duration=facts["duration"],
        width=facts["width"],
        height=facts["height"],
        video_codec=facts["video_codec"],
        audio_codec=facts["audio_codec"],
        sample_rate=facts["sample_rate"],
        size_bytes=facts["size"],
    )
    print(
        "[fetch] {:.1f}s {} {} / {} {:.1f} MB".format(
            info.duration,
            info.resolution,
            info.video_codec,
            info.audio_codec,
            info.size_bytes / 1e6,
        )
    )
    return info
