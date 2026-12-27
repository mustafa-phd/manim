#!/usr/bin/env python3
"""Studio episode scaffolder delegating cleanly to ``pipeline.episode.scaffold_project``.

Generates a ready-to-render episode workspace with ``chapters/shots01_intro.py``,
``chapters/drivers.py`` (exposing ``Chapter01``), ``episode_config.py``,
``episode_facts.py``, ``clips/``, and ``captions/``.
"""
from __future__ import annotations

import sys
from pathlib import Path

if __name__ == "__main__" and __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from pipeline.episode import (
    _CANONICAL_TEMPLATE_DIRS as _CANONICAL_DIRS,
    _CANONICAL_TEMPLATE_FILES as _CANONICAL_FILES,
    _EMPTY_WORK_DIRS,
    _EPISODE_SLUG_RE as _SLUG_RE,
    _IGNORED_COPY_NAMES as _IGNORED_NAMES,
    _apply_customizations,
    _copy_channel_brand_assets,
    _ignore_copy,
    _render_episode_config,
    _render_episode_facts,
    _render_starter_chapter_drivers,
    _render_starter_shot_intro,
    _validate_dest,
    _validate_slug,
    _write_episode_starter_files,
    new_episode_main as main,
    resolve_episode_dest,
    scaffold_project,
)

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent

__all__ = [
    "TEMPLATE_ROOT",
    "_CANONICAL_DIRS",
    "_CANONICAL_FILES",
    "_EMPTY_WORK_DIRS",
    "_IGNORED_NAMES",
    "_SLUG_RE",
    "_apply_customizations",
    "_copy_channel_brand_assets",
    "_ignore_copy",
    "_render_episode_config",
    "_render_episode_facts",
    "_render_starter_chapter_drivers",
    "_render_starter_shot_intro",
    "_validate_dest",
    "_validate_slug",
    "_write_episode_starter_files",
    "main",
    "resolve_episode_dest",
    "scaffold_project",
]


if __name__ == "__main__":
    raise SystemExit(main())
