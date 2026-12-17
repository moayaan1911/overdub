"""Stage one: download a video and read its media facts."""


def fetch(url, cache_dir):
    """Download the video and audio for a URL into the cache.

    Args:
        url: the YouTube URL to download.
        cache_dir: directory the media is written into.

    Returns:
        dict: the media path, duration, resolution and file size.
    """
    raise NotImplementedError("fetch stage lands in the pipeline build")
