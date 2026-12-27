"""Production pipeline library modules (audio mastering, media sourcing, thumbnails, facts, facades).

DAG layer: ``components.tokens`` -> ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` / ``shorts.*`` -> ``build_video.py`` / ``qc_local.py``.
PEP 562 lazy package initializer so importing ``pipeline`` never eagerly loads ``manim``.
"""
from __future__ import annotations

import importlib

_SUBMODULES = frozenset({
    "arabic_text",
    "audio_master",
    "common",
    "episode_facts",
    "media_selector",
    "realmedia",
    "theme",
    "thumbnail_gen",
})

__all__ = sorted(_SUBMODULES)


def __getattr__(name: str):
    if name in _SUBMODULES:
        mod = importlib.import_module(f"pipeline.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_SUBMODULES))
