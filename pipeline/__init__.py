"""Production pipeline library modules (audio mastering, media sourcing, thumbnails, facts, facades).

DAG layer: ``components.tokens`` -> ``components.*`` -> ``pipeline.*`` -> ``chapters.*`` / ``shorts.*`` -> ``pipeline/build_video.py`` / ``pipeline/qc_local.py``.
PEP 562 lazy package initializer so importing ``pipeline`` never eagerly loads ``manim``.
"""
from __future__ import annotations

import importlib
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
VIDEOS_DIR = REPO_ROOT / "videos"
DEFAULT_EPISODE = "iraq-digital-govt"
EPISODE_DIR = VIDEOS_DIR / DEFAULT_EPISODE


def ensure_episode_on_sys_path(episode_dir: Path | str = EPISODE_DIR) -> Path:
    """Ensure the active episode directory (``videos/<episode>/``) is on ``sys.path``."""
    ep = Path(episode_dir).resolve()
    ep_str = str(ep)
    if ep_str not in sys.path:
        insert_idx = 1 if str(REPO_ROOT) in sys.path else 0
        sys.path.insert(insert_idx, ep_str)
    return ep


ensure_episode_on_sys_path()

_SUBMODULES = frozenset({
    "arabic_text",
    "audio_master",
    "build_video",
    "common",
    "episode_facts",
    "localization_and_publish",
    "media_selector",
    "qc_local",
    "realmedia",
    "theme",
    "thumbnail_gen",
})

__all__ = sorted(
    _SUBMODULES
    | {"DEFAULT_EPISODE", "EPISODE_DIR", "REPO_ROOT", "VIDEOS_DIR", "ensure_episode_on_sys_path"}
)


def __getattr__(name: str):
    if name in _SUBMODULES:
        mod = importlib.import_module(f"pipeline.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(_SUBMODULES))
