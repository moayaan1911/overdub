"""Stage four: place every clip on its original timestamp."""


def align(clips, cache_dir, duration):
    """Assemble one continuous English track at the original duration.

    Args:
        clips: segments paired with their rendered clip paths.
        cache_dir: directory the assembled track is written into.
        duration: length of the source media in seconds.

    Returns:
        str: path to the assembled English track.
    """
    raise NotImplementedError("align stage lands in the pipeline build")
