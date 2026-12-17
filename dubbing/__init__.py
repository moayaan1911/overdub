"""Overdub pipeline stages.

Each module owns one stage of the dub and writes its artifact to the local
cache, so a later stage can be re-run without repeating earlier work.
"""

__all__ = ["fetch", "transcribe", "synthesize", "align", "mux"]
