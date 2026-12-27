"""Episode-specific video package: chapters, vertical Shorts, episode facts, and rendered shot images.

General/shared reusable framework code lives outside ``video/`` in ``components/`` and ``pipeline/``.
DAG layer: ``components.tokens`` -> ``components.*`` -> ``pipeline.*`` -> ``video.episode_facts`` / ``video.chapters.*`` / ``video.shorts.*`` -> ``build_video.py`` / ``qc_local.py``.
"""
from __future__ import annotations

__all__ = ["chapters", "episode_facts", "shorts"]
