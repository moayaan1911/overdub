"""Overdub: dub a YouTube video into English.

Takes a YouTube URL, downloads the video, translates its speech into English,
speaks it back with a natural voice, and writes a new video with the original
picture untouched and the audio replaced. Progress is written to stdout as each
stage runs.
"""

from __future__ import annotations

import argparse
import os
import sys
import time

from dubbing.align import align
from dubbing.fetch import fetch, probe
from dubbing.models import MediaInfo, PipelineError, Segment
from dubbing.mux import mux
from dubbing.synthesize import synthesize
from dubbing.transcribe import (
    DEFAULT_MERGE_GAP,
    DEFAULT_MAX_SPAN,
    merge_segments,
    transcribe,
)

DEFAULT_MODEL = "small"
DEFAULT_VOICE = "en-US-AndrewNeural"
TOTAL_STAGES = 5

EXIT_OK = 0
EXIT_FAILURE = 1


def build_parser() -> argparse.ArgumentParser:
    """Build the command line parser.

    Returns:
        argparse.ArgumentParser: parser carrying every supported option.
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
        help="output file path, default output/<video-id>_en.mp4",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="re-download the media even when it is already cached",
    )
    parser.add_argument(
        "--merge-gap",
        type=float,
        default=DEFAULT_MERGE_GAP,
        help="largest silence in seconds that still counts as one breath",
    )
    parser.add_argument(
        "--max-span",
        type=float,
        default=DEFAULT_MAX_SPAN,
        help="longest merged block in seconds",
    )
    return parser


def resolve_url(parser: argparse.ArgumentParser, url: str | None) -> str:
    """Return the URL to process, prompting when none was passed.

    Args:
        parser: parser used to report usage errors.
        url: the URL from the command line, or None.

    Returns:
        str: the URL to dub.

    Raises:
        SystemExit: if no URL is supplied on the command line or the prompt.
    """
    if url:
        return url
    answer = input("YouTube URL: ").strip()
    if not answer:
        parser.error("a YouTube URL is required")
    return answer


def banner(index: int, label: str, message: str) -> None:
    """Print one stage header so long runs show their position.

    Args:
        index: stage number, starting at one.
        label: short stage name.
        message: what the stage is about to do.
    """
    print("")
    print("[{}/{} {}] {}".format(index, TOTAL_STAGES, label, message))


def run(url: str, args: argparse.Namespace) -> int:
    """Run every stage for one URL.

    Args:
        url: the video to dub.
        args: parsed command line options.

    Returns:
        int: process exit code.
    """
    cache_dir = os.path.join(os.getcwd(), "cache")
    output_dir = os.path.join(os.getcwd(), "output")
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(output_dir, exist_ok=True)

    print("Overdub")
    print("  source: {}".format(url))
    print("  model:  {}".format(args.model))
    print("  voice:  {}".format(args.voice))
    started = time.time()

    banner(1, "fetch", "downloading and probing the source")
    media: MediaInfo = fetch(url, cache_dir, overwrite=args.force)

    banner(2, "transcribe", "transcribing and translating into English")
    segments: list[Segment] = transcribe(
        media.path, media.work_dir, model_size=args.model
    )

    fragments = len(segments)
    segments = merge_segments(
        segments, max_gap=args.merge_gap, max_span=args.max_span
    )
    if len(segments) != fragments:
        print(
            "[transcribe] merged {} fragments into {} blocks".format(
                fragments, len(segments)
            )
        )

    banner(3, "synthesize", "rendering {} English clips".format(len(segments)))
    clips = synthesize(segments, media.work_dir, args.voice)

    banner(4, "align", "placing lines on their original timestamps")
    track_path = align(clips, media.work_dir, media.duration)

    output_path = args.out or os.path.join(
        output_dir, "{}_en.mp4".format(media.video_id)
    )
    banner(5, "mux", "copying the video stream and swapping the audio")
    final_path = mux(media.path, track_path, output_path)

    result = probe(final_path)
    copied = result["video_codec"] == media.video_codec
    print("")
    print("done in {:.1f}s".format(time.time() - started))
    print("  output:  {}".format(final_path))
    print(
        "  result:  {:.1f}s {}x{} {} / {}".format(
            result["duration"],
            result["width"],
            result["height"],
            result["video_codec"],
            result["audio_codec"],
        )
    )
    print("  video stream copied: {}".format("yes" if copied else "NO"))
    return EXIT_OK if copied else EXIT_FAILURE


def main(argv: list[str] | None = None) -> int:
    """Parse arguments, run the pipeline, and translate failures to a code.

    Args:
        argv: argument list to parse, defaults to sys.argv[1:].

    Returns:
        int: process exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    url = resolve_url(parser, args.url)
    try:
        return run(url, args)
    except PipelineError as error:
        print("")
        print("failed: {}".format(error), file=sys.stderr)
        print("cached work is kept, so a re-run resumes from here.", file=sys.stderr)
        return EXIT_FAILURE
    except KeyboardInterrupt:
        print("")
        print("interrupted. cached work is kept.", file=sys.stderr)
        return EXIT_FAILURE


if __name__ == "__main__":
    sys.exit(main())
