"""Stage five: put the English track onto the original video."""


def mux(media_path, audio_path, output_path):
    """Replace the audio track and copy the video stream untouched.

    Args:
        media_path: path to the original downloaded media.
        audio_path: path to the assembled English track.
        output_path: path the dubbed video is written to.

    Returns:
        str: path to the dubbed video.
    """
    raise NotImplementedError("mux stage lands in the pipeline build")
