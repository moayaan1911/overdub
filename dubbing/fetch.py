"""Stage one: download a video and read its media facts."""

import json
import os
import subprocess
import sys

# H.264 preferred over AV1 for the finished dub, since the file has to play in
# a reviewer's browser and in Drive preview without a codec surprise.
VIDEO_FORMAT = (
    "bv*[vcodec^=avc1][height<=720]+ba[ext=m4a]"
    "/bv*[vcodec^=avc1][height<=720]+ba"
    "/b[height<=720]"
)


def yt_dlp_binary():
    """Return the yt-dlp binary that belongs to the running interpreter.

    Returns:
        str: path to the yt-dlp executable inside this virtual environment.
    """
    candidate = os.path.join(os.path.dirname(sys.executable), "yt-dlp")
    if os.path.exists(candidate):
        return candidate
    return "yt-dlp"


def probe(path):
    """Read the media facts for a file with ffprobe.

    Args:
        path: path to the media file.

    Returns:
        dict: duration in seconds, width, height, codecs, sample rate, size.
    """
    cmd = [
        "ffprobe",
        "-v",
        "error",
        "-print_format",
        "json",
        "-show_format",
        "-show_streams",
        path,
    ]
    raw = subprocess.check_output(cmd)
    data = json.loads(raw.decode("utf-8"))
    video = next(s for s in data["streams"] if s.get("codec_type") == "video")
    audio = next((s for s in data["streams"] if s.get("codec_type") == "audio"), {})
    return {
        "duration": float(data["format"]["duration"]),
        "width": video.get("width"),
        "height": video.get("height"),
        "video_codec": video.get("codec_name"),
        "audio_codec": audio.get("codec_name"),
        "sample_rate": int(audio["sample_rate"]) if audio.get("sample_rate") else None,
        "size": int(data["format"].get("size", 0)),
    }


def fetch(url, cache_dir, force=False):
    """Download the video and audio for a URL into the cache.

    Args:
        url: the YouTube URL to download.
        cache_dir: root directory the media is written into.
        force: re-download even when the media is already cached.

    Returns:
        dict: the media path, duration, resolution, codecs and file size.
    """
    binary = yt_dlp_binary()
    video_id = (
        subprocess.check_output([binary, "--no-playlist", "--get-id", url])
        .decode("utf-8")
        .strip()
        .splitlines()[-1]
    )
    work_dir = os.path.join(cache_dir, video_id)
    os.makedirs(work_dir, exist_ok=True)
    media_path = os.path.join(work_dir, video_id + ".mp4")

    if os.path.exists(media_path) and not force:
        print("[fetch] cached media reused for " + video_id)
    else:
        print("[fetch] downloading " + video_id)
        cmd = [binary, "--no-playlist", "--no-progress", "--rm-cache-dir"]
        if force:
            cmd.append("--force-overwrites")
        cmd += [
            "-f",
            VIDEO_FORMAT,
            "--merge-output-format",
            "mp4",
            "-o",
            os.path.join(work_dir, "%(id)s.%(ext)s"),
            url,
        ]
        subprocess.run(cmd, check=True)
        if not os.path.exists(media_path):
            raise RuntimeError("download finished but " + media_path + " is missing")

    info = probe(media_path)
    info["id"] = video_id
    info["path"] = media_path
    info["work_dir"] = work_dir
    info["url"] = url
    print(
        "[fetch] {:.1f}s {}x{} {} / {} {:.1f} MB".format(
            info["duration"],
            info["width"],
            info["height"],
            info["video_codec"],
            info["audio_codec"],
            info["size"] / 1e6,
        )
    )
    return info
