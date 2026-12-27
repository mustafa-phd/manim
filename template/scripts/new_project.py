#!/usr/bin/env python3
"""Studio episode scaffolder extending ``pipeline.episode.scaffold_project``.

Preserves all CLI flags, path-traversal protections, self-overwrite protections,
and ``--in-videos`` / ``videos/<slug>`` scaffolding behavior while also generating
a ready-to-render starter ``chapters/shots01_intro.py``, ``episode_config.py``,
``episode_facts.py``, and ``clips/`` directory so ``build_video.py --episode <slug>``
and ``qc_local.py --episode <slug>`` work out of the box.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

if __name__ == "__main__" and __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

from pipeline.episode import (
    _CANONICAL_TEMPLATE_DIRS as _CANONICAL_DIRS,
    _CANONICAL_TEMPLATE_FILES as _CANONICAL_FILES,
    _EMPTY_WORK_DIRS as _BASE_EMPTY_WORK_DIRS,
    _EPISODE_SLUG_RE as _SLUG_RE,
    _IGNORED_COPY_NAMES as _IGNORED_NAMES,
    _apply_customizations,
    _copy_channel_brand_assets,
    _ignore_copy,
    _validate_dest,
    _validate_slug,
    resolve_episode_dest,
    scaffold_project as _base_scaffold_project,
)

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
_EMPTY_WORK_DIRS = tuple(dict.fromkeys((*_BASE_EMPTY_WORK_DIRS, "clips", "captions")))


def _render_starter_shot_intro(slug: str, title: str) -> str:
    """Return a ready-to-render starter ``chapters/shots01_intro.py`` module."""
    safe_title = json.dumps(title, ensure_ascii=False)
    safe_slug = json.dumps(slug, ensure_ascii=False)
    return f'''"""Chapter 1 starter shot for episode {safe_slug}.

Ready-to-render Manim scene discovered automatically by ``pipeline/build_video.py``
and audited by ``pipeline/qc_local.py --episode <slug>``.
"""
from __future__ import annotations

from manim import DOWN, ORIGIN, UP, Scene, VGroup, config

from components.arabic import ar, pop_in
from components.tokens import C
from template.scripts.synced_scene import SyncedScene

EPISODE_SLUG = {safe_slug}
EPISODE_TITLE = {safe_title}


class S01Intro(SyncedScene):
    """Opening title shot built with canonical studio components and SyncedScene."""

    audio_duration = 4.0

    def build(self):
        config.background_color = C.BG
        title_mob = ar(EPISODE_TITLE, size=64, color=C.TEXT)
        subtitle_mob = ar("الحلقة جاهزة للإنتاج", size=40, color=C.ACCENT)
        stack = VGroup(title_mob, subtitle_mob).arrange(DOWN, buff=0.35)
        stack.move_to(ORIGIN)
        return stack

    def construct(self):
        stack = self.build()
        self.play(pop_in(stack, shift=UP * 0.18), run_time=0.8)
        self.wait(0.8)


__all__ = ["EPISODE_SLUG", "EPISODE_TITLE", "S01Intro", "Scene"]
'''


def _render_starter_chapter_anim(slug: str) -> str:
    """Return a ready-to-render starter ``chapters/anim01_intro.py`` chapter module."""
    safe_slug = json.dumps(slug, ensure_ascii=False)
    return f'''"""Chapter 1 starter assembly for episode {safe_slug}.

Discovered automatically by ``pipeline.build_video.discover_episode_chapters()``
so ``python3 pipeline/build_video.py --episode <slug> --chapter 1 --draft`` works out of the box.
"""
from __future__ import annotations

from manim import UP

from components.arabic import pop_in
from template.scripts.synced_scene import SyncedScene

try:
    from .shots01_intro import EPISODE_SLUG, EPISODE_TITLE, S01Intro
except ImportError:
    from shots01_intro import EPISODE_SLUG, EPISODE_TITLE, S01Intro


class Chapter01(SyncedScene):
    """Starter chapter assembling ``S01Intro``."""

    audio_duration = 4.0

    def construct(self):
        shot = S01Intro()
        stack = shot.build()
        self.play(pop_in(stack, shift=UP * 0.18), run_time=0.8)
        self.wait(0.8)


__all__ = ["Chapter01", "EPISODE_SLUG", "EPISODE_TITLE", "S01Intro"]
'''


def _render_episode_config(slug: str, title: str) -> str:
    """Return a starter ``episode_config.py`` compatible with ``pipeline.episode.load_episode_config``."""
    stem = slug.replace("-", "_")
    safe_slug = json.dumps(slug, ensure_ascii=False)
    safe_stem = json.dumps(stem, ensure_ascii=False)
    safe_title = json.dumps(title, ensure_ascii=False)
    return f'''"""Episode-specific configuration and localization metadata for ``{slug}``."""
from __future__ import annotations

EPISODE_SLUG = {safe_slug}
EPISODE_ID = {safe_slug}
CHANNEL_NAME = "Alfarqadi Aliraqi"
CHANNEL_HANDLE = "@alfarqadiiraq"
SOURCE_LANGUAGE = "ar-IQ"
TARGET_LANGUAGE = "en"
CANONICAL_SCRIPT_FILENAME = "script.txt"
DEFAULT_OUTPUT_STEM = {safe_stem}

CANONICAL_PRIMARY_TITLE_AR = {safe_title}
LOCALIZED_TITLE_EN = {safe_title}
LOCALIZED_DESCRIPTION_EN = {safe_title}

CHAPTER_TITLES_EN: tuple[str, ...] = (
    "Intro",
)

CANONICAL_EN_BY_AR_KEY_PAIRS: tuple[tuple[str, str], ...] = ()
'''


def _render_episode_facts(slug: str, title: str) -> str:
    """Return a starter ``episode_facts.py`` single source of truth for episode statistics."""
    safe_slug = json.dumps(slug, ensure_ascii=False)
    safe_title = json.dumps(title, ensure_ascii=False)
    return f'''"""Canonical frozen episode facts and Arabic figure labels for ``{slug}``."""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class EpisodeFacts:
    """Immutable canonical facts for this episode."""

    episode_slug: str = {safe_slug}
    episode_title_ar: str = {safe_title}


EPISODE_FACTS: EpisodeFacts = EpisodeFacts()
'''


def _write_episode_starter_files(
    dest: Path,
    *,
    slug: str,
    title: str,
    force: bool = False,
) -> None:
    """Populate ready-to-render chapter, config, facts, and ``clips/`` scaffolding."""
    clips_dir = dest / "clips"
    clips_dir.mkdir(parents=True, exist_ok=True)
    clips_keep = clips_dir / ".gitkeep"
    if not clips_keep.exists():
        clips_keep.write_text("", encoding="utf-8")

    chapters_dir = dest / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    starter_files = {
        chapters_dir / "shots01_intro.py": _render_starter_shot_intro(slug, title),
        chapters_dir / "anim01_intro.py": _render_starter_chapter_anim(slug),
        dest / "episode_config.py": _render_episode_config(slug, title),
        dest / "episode_facts.py": _render_episode_facts(slug, title),
    }
    for path, content in starter_files.items():
        if not path.exists() or force:
            path.write_text(content, encoding="utf-8")


def scaffold_project(
    dest_dir: str | Path,
    *,
    title: str | None = None,
    name: str | None = None,
    base_dir: str | Path | None = None,
    force: bool = False,
    in_videos: bool = False,
    template_root: Path | None = None,
    repo_root: Path | None = None,
) -> Path:
    """Create a ready-to-render episode workspace with starter chapter, config, facts, and ``clips/``."""
    dest = _base_scaffold_project(
        dest_dir,
        title=title,
        name=name,
        base_dir=base_dir,
        force=force,
        in_videos=in_videos,
        template_root=template_root,
        repo_root=repo_root,
    )
    ep_slug = _validate_slug(name) if name is not None else dest.name
    ep_title = " ".join((title or "حلقة جديدة بالقالب المؤسسي").splitlines()).strip()
    _write_episode_starter_files(dest, slug=ep_slug, title=ep_title, force=force)
    return dest


def main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for scaffolding a new episode workspace."""
    parser = argparse.ArgumentParser(
        description="Scaffold a ready-to-render Manim studio episode workspace."
    )
    parser.add_argument("dest_dir", help="Destination directory (or bare slug with --in-videos).")
    parser.add_argument(
        "--title",
        default=None,
        help="Episode title (applied to data/script_ar.txt, episode.toml, episode_config.py & starter shot).",
    )
    parser.add_argument("--name", default=None, help="Short project slug for Makefile NAME (e.g. ep02_cloud).")
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Optional base directory containment boundary; rejects any destination escaping it.",
    )
    parser.add_argument(
        "--in-videos",
        action="store_true",
        help="Interpret dest_dir as a video slug and scaffold under videos/<slug>/.",
    )
    parser.add_argument("--force", action="store_true", help="Allow scaffolding into a non-empty directory.")
    args = parser.parse_args(argv)

    try:
        dest = scaffold_project(
            args.dest_dir,
            title=args.title,
            name=args.name,
            base_dir=args.base_dir,
            force=args.force,
            in_videos=args.in_videos,
        )
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Scaffolded Manim studio project at: {dest}")
    print("Next steps:")
    print(f"  cd {dest}")
    print("  make preflight")
    print("  make demo")
    return 0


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
