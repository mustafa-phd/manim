#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.episode`` episode scaffolder.

Preserves all CLI flags, path-traversal protections, self-overwrite protections,
and ``--in-videos`` / ``videos/<slug>`` scaffolding behavior without duplicating code.
"""
from __future__ import annotations

from pathlib import Path

from pipeline.episode import (
    _CANONICAL_TEMPLATE_DIRS as _CANONICAL_DIRS,
    _CANONICAL_TEMPLATE_FILES as _CANONICAL_FILES,
    _EMPTY_WORK_DIRS,
    _EPISODE_SLUG_RE as _SLUG_RE,
    _IGNORED_COPY_NAMES as _IGNORED_NAMES,
    _apply_customizations,
    _copy_channel_brand_assets,
    _ignore_copy,
    _validate_dest,
    _validate_slug,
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
    "_validate_dest",
    "_validate_slug",
    "main",
    "resolve_episode_dest",
    "scaffold_project",
]

if __name__ == "__main__":
    raise SystemExit(main())
