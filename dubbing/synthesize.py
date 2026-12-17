"""Stage three: generate one English audio clip per segment."""

import asyncio
import os
import time


async def render_clip(text, voice, path):
    """Render one piece of text to an audio file.

    Args:
        text: the English text to speak.
        voice: the edge-tts voice identifier.
        path: where the audio file is written.

    Returns:
        None
    """
    import edge_tts

    await edge_tts.Communicate(text, voice).save(path)


def synthesize(segments, work_dir, voice, retries=3):
    """Render each segment to an English audio clip.

    Args:
        segments: segments from the transcript stage.
        work_dir: per video cache directory the clips are written into.
        voice: the voice identifier used for every clip.
        retries: attempts per clip before giving up.

    Returns:
        list: segments paired with the path of their rendered clip.
    """
    segment_dir = os.path.join(work_dir, "segments")
    os.makedirs(segment_dir, exist_ok=True)

    started = time.time()
    total = len(segments)
    output = []
    failures = 0

    for index, segment in enumerate(segments, start=1):
        clip_path = os.path.join(segment_dir, "{:05d}.mp3".format(index))
        usable = os.path.exists(clip_path) and os.path.getsize(clip_path) > 1024
        if not usable:
            for attempt in range(1, retries + 1):
                try:
                    asyncio.run(render_clip(segment["text"], voice, clip_path))
                    break
                except Exception as error:
                    if attempt == retries:
                        failures += 1
                        print(
                            "[synthesize] gave up on segment {}: {}".format(
                                index, error
                            )
                        )
                    else:
                        time.sleep(1.5 * attempt)
        output.append(dict(segment, clip=clip_path))
        if index % 10 == 0 or index == total:
            print("[synthesize] {}/{} clips".format(index, total))

    print(
        "[synthesize] done in {:.1f}s, {} clips, {} failures".format(
            time.time() - started, total, failures
        )
    )
    return output
