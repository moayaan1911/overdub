"""Stage three: generate one English audio clip per segment."""


def synthesize(segments, cache_dir, voice):
    """Render each segment to an English audio clip.

    Args:
        segments: segments from the transcript stage.
        cache_dir: directory the clips are written into.
        voice: the voice identifier used for every clip.

    Returns:
        list: segments paired with the path of their rendered clip.
    """
    raise NotImplementedError("synthesize stage lands in the pipeline build")
