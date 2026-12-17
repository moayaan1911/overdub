"""Overdub command line entry point."""

import argparse
import sys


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


def main(argv=None):
    """Run the Overdub command.

    Args:
        argv: argument list to parse, defaults to sys.argv[1:].

    Returns:
        int: process exit code.
    """
    parser = build_parser()
    args = parser.parse_args(argv)
    url = resolve_url(parser, args.url)
    print("Overdub")
    print("  source: {}".format(url))
    print("  stages: fetch, transcribe, synthesize, align, mux")
    print("  pipeline not wired yet, stages land as the build progresses")
    return 0


if __name__ == "__main__":
    sys.exit(main())
