"""Overdub command line entry point."""

import argparse
import os
import sys
import time

from dubbing import align as align_stage
from dubbing import fetch as fetch_stage
from dubbing import mux as mux_stage
from dubbing import synthesize as synthesize_stage
from dubbing import transcribe as transcribe_stage

DEFAULT_MODEL = "small"
DEFAULT_VOICE = "en-US-AndrewNeural"


def build_parser():
    """Build the argument parser for the Overdub command.

    Returns:
        argparse.ArgumentParser: the configured parser.
    """
    parser = argparse.ArgumentParser(
        prog="dub",
        description="Dub a YouTube video into English: same video, English audio.",
    )
    parser.add_argument(
        "url",
        nargs="?",
        help="YouTube URL of the video to dub. Prompted for when omitted.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help="Whisper model size, default " + DEFAULT_MODEL,
    )
    parser.add_argument(
        "--voice",
        default=DEFAULT_VOICE,
        help="edge-tts voice for the English track, default " + DEFAULT_VOICE,
    )
    parser.add_argument(
        "--out",
        default=None,
        help="output file path, defaults to output/<video-id>_en.mp4",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-download the media even when it is already cached",
    )
    return parser


def resolve_url(parser, url):
    """Return the URL to process, prompting when none was passed.

    Args:
        parser: the parser used for usage errors.
        url: the URL from the command line, or None.

    Returns:
        str: the URL to dub.
    """
    if url:
        return url
    url = input("YouTube URL: ").strip()
    if not url:
        parser.error("a YouTube URL is required")
    return url


def banner(step, message):
    """Print one stage header with the elapsed time so far.

    Args:
        step: short stage label.
        message: what is starting.

    Returns:
        None
    """
    print("")
    print("[{}] {}".format(step, message))


def main(argv=None):
    """Run the full dub pipeline for one URL.

    Args:
        argv: argument list to parse, defaults to sys.argv[1:].

    Returns:
        int: process exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    url = resolve_url(parser, args.url)

    cache_dir = os.path.join(os.getcwd(), "cache")
    output_dir = os.path.join(os.getcwd(), "output")
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    print("Overdub")
    print("  source: {}".format(url))
    print("  model:  {}".format(args.model))
    print("  voice:  {}".format(args.voice))
    started = time.time()

    banner("1/5 fetch", "downloading and probing the source")
    media = fetch_stage.fetch(url, cache_dir, force=args.force)
    work_dir = media["work_dir"]

    banner("2/5 transcribe", "transcribing and translating into English")
    segments = transcribe_stage.transcribe(
        media["path"], work_dir, model_size=args.model
    )
    if not segments:
        print("[transcribe] no speech found, nothing to dub")
        return 2

    banner("3/5 synthesize", "rendering {} English clips".format(len(segments)))
    clips = synthesize_stage.synthesize(segments, work_dir, args.voice)

    banner("4/5 align", "placing lines on their original timestamps")
    track_path = align_stage.align(clips, work_dir, media["duration"])

    output_path = args.out or os.path.join(
        output_dir, "{}_en.mp4".format(media["id"])
    )
    banner("5/5 mux", "copying the video stream and swapping the audio")
    final_path = mux_stage.mux(media["path"], track_path, output_path)

    check = fetch_stage.probe(final_path)
    elapsed = time.time() - started
    print("")
    print("done in {:.1f}s".format(elapsed))
    print("  output:  {}".format(final_path))
    print(
        "  result:  {:.1f}s {}x{} {} / {}".format(
            check["duration"],
            check["width"],
            check["height"],
            check["video_codec"],
            check["audio_codec"],
        )
    )
    print(
        "  video stream copied: {}".format(
            "yes" if check["video_codec"] == media["video_codec"] else "NO"
        )
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
