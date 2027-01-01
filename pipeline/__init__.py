"""Production pipeline library modules (audio mastering, media sourcing, thumbnails, facts, facades).

DAG layer: ``components.tokens`` -> ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` -> ``pipeline/build_video.py`` / ``pipeline/qc_local.py``.
PEP 562 lazy package initializer so importing ``pipeline`` never eagerly loads ``manim``.
"""
from __future__ import annotations

import importlib

_EPISODE_EXPORTS = frozenset({
    "DEFAULT_EPISODE",
    "DEFAULT_EPISODE_SLUG",
    "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FFPROBE_TIMEOUT",
    "EPISODE_DIR",
    "REPO_ROOT",
    "VIDEOS_DIR",
    "resolve_episode_dir",
})

_SUBMODULES = frozenset({
    "align",
    "audio_master",
    "brand_assets",
    "build_video",
    "captions",
    "common",
    "episode",
    "localization_and_publish",
    "media_selector",
    "package_delivery",
    "qc_core",
    "qc_local",
    "shot_discovery",
    "sources_tool",
    "thumbnail_gen",
})

__all__ = sorted(_SUBMODULES | _EPISODE_EXPORTS)


def __getattr__(name: str):
    if name in _EPISODE_EXPORTS:
        ep_mod = importlib.import_module("pipeline.episode")
        val = getattr(ep_mod, name)
        globals()[name] = val
        return val
    if name in _SUBMODULES:
        mod = importlib.import_module(f"pipeline.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_SUBMODULES))
