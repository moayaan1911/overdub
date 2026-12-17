"""Stage two: transcribe the speech and translate it into English."""


def transcribe(media_path, cache_dir, model_size):
    """Produce English text with per segment timestamps.

    Args:
        media_path: path to the downloaded media.
        cache_dir: directory the transcript is written into.
        model_size: Whisper model size to load.

    Returns:
        list: segments, each with a start, an end and its English text.
    """
    raise NotImplementedError("transcribe stage lands in the pipeline build")
