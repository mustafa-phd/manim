"""Production pipeline library modules (audio mastering, media sourcing, thumbnails, facts, facades).

DAG layer: ``components.tokens`` -> ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` -> ``pipeline/build_video.py`` / ``pipeline/qc_local.py``.
PEP 562 lazy package initializer so importing ``pipeline`` never eagerly loads ``manim``.
"""
from __future__ import annotations

import importlib
from pathlib import Path

from pipeline.episode import (
    DEFAULT_EPISODE as DEFAULT_EPISODE,
    DEFAULT_EPISODE_SLUG as DEFAULT_EPISODE_SLUG,
    DEFAULT_FFMPEG_TIMEOUT as DEFAULT_FFMPEG_TIMEOUT,
    DEFAULT_FFPROBE_TIMEOUT as DEFAULT_FFPROBE_TIMEOUT,
    EPISODE_DIR as EPISODE_DIR,
    REPO_ROOT as REPO_ROOT,
    VIDEOS_DIR as VIDEOS_DIR,
    resolve_episode_dir as resolve_episode_dir,
)


def ensure_episode_on_sys_path(episode_dir: Path | str = EPISODE_DIR) -> Path:
    """Return the resolved episode directory (no-op on ``sys.path``; episode modules load via importlib)."""
    return Path(episode_dir).resolve()


_SUBMODULES = frozenset({
    "align",
    "align_sentences",
    "arabic_text",
    "audio_master",
    "build_video",
    "captions",
    "common",
    "episode",
    "episode_facts",
    "finalize",
    "localization_and_publish",
    "media_selector",
    "package_delivery",
    "qc_core",
    "qc_local",
    "realmedia",
    "shot_discovery",
    "theme",
    "thumbnail_gen",
})

__all__ = sorted(
    _SUBMODULES
    | {
        "DEFAULT_EPISODE",
        "DEFAULT_EPISODE_SLUG",
        "DEFAULT_FFMPEG_TIMEOUT",
        "DEFAULT_FFPROBE_TIMEOUT",
        "EPISODE_DIR",
        "REPO_ROOT",
        "VIDEOS_DIR",
        "ensure_episode_on_sys_path",
        "resolve_episode_dir",
    }
)


def __getattr__(name: str):
    if name in _SUBMODULES:
        mod = importlib.import_module(f"pipeline.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_SUBMODULES))
