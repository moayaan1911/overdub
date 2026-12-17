"""Overdub pipeline stages.

Each stage owns one step of the dub and writes its artifact into the per video
cache, so a later stage can be re-run without repeating earlier work.
"""

from dubbing.align import align
from dubbing.fetch import fetch, probe
from dubbing.models import MediaInfo, PipelineError, Segment
from dubbing.mux import mux
from dubbing.synthesize import synthesize
from dubbing.transcribe import merge_segments, transcribe

__all__ = [
    "MediaInfo",
    "PipelineError",
    "Segment",
    "align",
    "fetch",
    "merge_segments",
    "mux",
    "probe",
    "synthesize",
    "transcribe",
]
