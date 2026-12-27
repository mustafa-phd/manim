#!/usr/bin/env python3
"""Centralized episode configuration, path resolution, shared timeouts, chapter metadata parsing, and scaffolding.

Zero ``sys.path`` mutations, zero eager ``manim`` imports, and zero runtime imports from ``template/``.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import sys
from pathlib import Path
from types import ModuleType
from typing import Any

REPO_ROOT = Path(__file__).resolve().parent.parent
VIDEOS_DIR = REPO_ROOT / "videos"
DEFAULT_EPISODE_SLUG = "iraq-digital-govt"
DEFAULT_EPISODE = DEFAULT_EPISODE_SLUG
EPISODE_DIR = VIDEOS_DIR / DEFAULT_EPISODE_SLUG

# Canonical FFmpeg / ffprobe timeout constants (seconds) shared across pipeline/
DEFAULT_FFPROBE_TIMEOUT = 30
DEFAULT_FFMPEG_TIMEOUT = 600
DEFAULT_QC_FFMPEG_TIMEOUT = 120

_EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_EPISODE_CONFIG_CACHE: dict[tuple[str, str], ModuleType] = {}

_MD_CHAPTER_SECTION_RE = re.compile(
    r"#{2,3}\s+[^\n]*\((?:YouTube\s+)?Chapters\)(.*?)(?=\n### |\n---\n|\n## |\Z)",
    re.S,
)
_MD_CHAPTER_LINE_RE = re.compile(r"-\s+`(\d{1,2}:\d{2}(?::\d{2})?)`\s+(.+)")
_TXT_CHAPTER_LINE_RE = re.compile(r"^(\d{1,2}:\d{2}(?::\d{2})?)\s+(.+)$")

_CANONICAL_TEMPLATE_FILES = (
    "Makefile",
    "README.md",
    "arabic_text.py",
    ".gitignore",
)
_CANONICAL_TEMPLATE_DIRS = (
    "brand",
    "scripts",
    "src",
    "data",
    "references",
)
_EMPTY_WORK_DIRS = (
    "chapters",
    "clips",
    "captions",
    "audio",
    "thumbnails",
    "qc",
)
_IGNORED_COPY_NAMES = frozenset({"__pycache__", ".DS_Store", ".pytest_cache"})


def _assert_inside_videos(
    candidate: Path,
    repo_root: str | Path,
    *,
    label: str = "episode path",
    allow_videos_root: bool = False,
) -> Path:
    """Resolve ``candidate`` and enforce strict containment under ``<repo_root>/videos/``."""
    videos_root = (Path(repo_root).resolve() / "videos").resolve()
    resolved = candidate.resolve()
    if not resolved.is_relative_to(videos_root):
        raise ValueError(
            f"Unsafe {label} {str(candidate)!r}: resolves to {resolved}, outside {videos_root}."
        )
    if not allow_videos_root and resolved == videos_root:
        raise ValueError(f"Unsafe {label} {str(candidate)!r}: must refer to an episode inside {videos_root}.")
    return resolved


def resolve_episode_dir(
    episode: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Resolve an episode slug or directory path to its absolute episode root strictly inside ``videos/``."""
    root = Path(repo_root).resolve()
    videos_root = (root / "videos").resolve()
    if episode is None or not str(episode).strip():
        return _assert_inside_videos(videos_root / DEFAULT_EPISODE_SLUG, root, label="episode path")
    raw = str(episode).strip()
    if "\x00" in raw or any(ord(ch) < 32 or ord(ch) == 127 for ch in raw):
        raise ValueError("Episode path contains a NUL byte or control character.")
    cand = Path(raw)
    if ".." in cand.parts:
        raise ValueError(f"Episode path must not contain '..' traversal segments: {raw!r}")
    if cand.is_absolute():
        return _assert_inside_videos(cand, root, label="episode path")
    if "/" in raw or "\\" in raw:
        return _assert_inside_videos(root / cand, root, label="episode path")
    return _assert_inside_videos(videos_root / raw, root, label="episode path")


def resolve_episode_clips_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the canonical repo-stored HD shot preview directory (``videos/<slug>/clips/``)."""
    return resolve_episode_dir(episode, repo_root=repo_root) / "clips"


def resolve_episode_images_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Backward-compatible alias for ``resolve_episode_clips_dir`` (``videos/<slug>/clips/``)."""
    return resolve_episode_clips_dir(episode, repo_root=repo_root)


def resolve_episode_captions_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the canonical episode captions directory (``videos/<slug>/captions/``)."""
    return resolve_episode_dir(episode, repo_root=repo_root) / "captions"


def episode_slug(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> str:
    """Return the normalized episode slug (defaults to ``DEFAULT_EPISODE_SLUG``)."""
    if episode is None or not str(episode).strip():
        return DEFAULT_EPISODE_SLUG
    return resolve_episode_dir(episode, repo_root=repo_root).name


def is_default_episode(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> bool:
    """Return True when ``episode`` resolves to the default episode directory."""
    if episode is None or not str(episode).strip():
        return True
    root = Path(repo_root)
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    default_ep = (root / "videos" / DEFAULT_EPISODE_SLUG).resolve()
    try:
        return ep_dir.resolve() == default_ep
    except OSError:
        return ep_dir.name == DEFAULT_EPISODE_SLUG


def resolve_episode_build_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the episode-isolated build directory (``build/`` for default, ``build/<slug>/`` otherwise)."""
    root = Path(repo_root)
    if is_default_episode(episode, repo_root=root):
        return root / "build"
    return root / "build" / episode_slug(episode, repo_root=root)


def resolve_episode_dist_dir(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Return the canonical episode delivery directory (``videos/<slug>/`` directly)."""
    return resolve_episode_dir(episode, repo_root=repo_root)


def _resolve_contained_episode_file(
    ep_dir: Path,
    filename: str,
    *,
    label: str = "episode file",
) -> Path:
    """Resolve a file inside ``ep_dir`` and reject symlinks or paths escaping ``ep_dir``."""
    ep_resolved = ep_dir.resolve()
    target = (ep_resolved / filename).resolve()
    if not target.is_relative_to(ep_resolved):
        raise ValueError(
            f"Unsafe {label} {filename!r}: resolves to {target}, outside episode directory {ep_resolved}."
        )
    return target


def load_episode_config(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
    required: bool = True,
) -> ModuleType | None:
    """Dynamically load ``videos/<slug>/episode_config.py`` with strict symlink and traversal protection."""
    cleaned = str(slug or "").strip()
    if not _EPISODE_SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid episode slug {slug!r}; expected [A-Za-z0-9][A-Za-z0-9_-]*")
    root = Path(repo_root).resolve()
    ep_dir = resolve_episode_dir(cleaned, repo_root=root)
    cfg_path = _resolve_contained_episode_file(ep_dir, "episode_config.py", label="episode config")
    cache_key = (str(root), cleaned)
    cached = _EPISODE_CONFIG_CACHE.get(cache_key)
    if cached is not None:
        return cached
    if not cfg_path.is_file():
        if required:
            raise FileNotFoundError(f"Episode config not found for slug {cleaned!r}: {cfg_path}")
        return None
    mod_name = f"_episode_config_{cleaned.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, cfg_path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"Unable to load episode config module from {cfg_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    _EPISODE_CONFIG_CACHE[cache_key] = mod
    return mod


_EPISODE_FACTS_CACHE: dict[tuple[str, str], ModuleType] = {}


def load_episode_facts(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
    required: bool = True,
) -> ModuleType | None:
    """Dynamically load ``videos/<slug>/episode_facts.py`` with strict symlink and traversal protection."""
    cleaned = str(slug or "").strip()
    if not _EPISODE_SLUG_RE.match(cleaned):
        raise ValueError(f"Invalid episode slug {slug!r}; expected [A-Za-z0-9][A-Za-z0-9_-]*")
    root = Path(repo_root).resolve()
    ep_dir = resolve_episode_dir(cleaned, repo_root=root)
    facts_path = _resolve_contained_episode_file(ep_dir, "episode_facts.py", label="episode facts")
    cache_key = (str(root), cleaned)
    cached = _EPISODE_FACTS_CACHE.get(cache_key)
    if cached is not None:
        return cached
    if not facts_path.is_file():
        if required:
            raise FileNotFoundError(f"Episode facts not found for slug {cleaned!r}: {facts_path}")
        return None
    mod_name = f"_episode_facts_{cleaned.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, facts_path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"Unable to load episode facts module from {facts_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    _EPISODE_FACTS_CACHE[cache_key] = mod
    return mod


def resolve_episode_script_path(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Resolve the canonical narration script path for ``slug`` strictly inside its episode directory."""
    ep_dir = resolve_episode_dir(slug, repo_root=repo_root)
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    script_name = (
        str(getattr(cfg, "CANONICAL_SCRIPT_FILENAME", "script.txt"))
        if cfg is not None
        else "script.txt"
    )
    return _resolve_contained_episode_file(ep_dir, script_name, label="episode script")


def resolve_episode_output_stem(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> str:
    """Resolve the canonical output filename stem for ``slug``."""
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    if cfg is not None and getattr(cfg, "DEFAULT_OUTPUT_STEM", None):
        return str(cfg.DEFAULT_OUTPUT_STEM)
    return str(slug).strip().replace("-", "_")


def load_episode_translations(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> tuple[tuple[str, str], ...]:
    """Load Arabic-to-English subtitle translation pairs for ``slug`` (empty tuple for new episodes)."""
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    if cfg is None:
        return ()
    pairs = getattr(cfg, "CANONICAL_EN_BY_AR_KEY_PAIRS", ())
    return tuple(pairs) if pairs else ()


def load_episode_portrait_registry(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> dict[str, str]:
    """Load the episode-specific portrait registry for ``slug`` (empty dict for new episodes)."""
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    if cfg is None:
        return {}
    reg = getattr(cfg, "PORTRAIT_REGISTRY", None)
    return dict(reg) if isinstance(reg, dict) else {}


def parse_timestamp_seconds(ts: str) -> int:
    """Parse ``MM:SS`` or ``HH:MM:SS`` timestamp into integer seconds."""
    parts = ts.strip().split(":")
    if len(parts) == 2:
        mm, ss = int(parts[0]), int(parts[1])
        if mm < 0 or not (0 <= ss < 60):
            raise ValueError(f"Invalid chapter timestamp: {ts!r}")
        return mm * 60 + ss
    if len(parts) == 3:
        hh, mm, ss = int(parts[0]), int(parts[1]), int(parts[2])
        if hh < 0 or not (0 <= mm < 60) or not (0 <= ss < 60):
            raise ValueError(f"Invalid chapter timestamp: {ts!r}")
        return hh * 3600 + mm * 60 + ss
    raise ValueError(f"Unsupported chapter timestamp format: {ts!r}")


def parse_chapters_from_markdown(meta_text: str) -> list[dict[str, Any]]:
    """Parse chapters from ``### الفصول الزمنية (Chapters)`` stopping at ``###``, ``---``, or ``##``.

    Supports both ``MM:SS`` and ``HH:MM:SS`` timestamps.
    """
    m_sec = _MD_CHAPTER_SECTION_RE.search(meta_text)
    if not m_sec:
        return []
    chapters: list[dict[str, Any]] = []
    for idx, m in enumerate(_MD_CHAPTER_LINE_RE.finditer(m_sec.group(1)), start=1):
        ts_str = m.group(1).strip()
        title_ar = m.group(2).strip()
        chapters.append(
            {
                "index": idx,
                "timestamp": ts_str,
                "start_seconds": parse_timestamp_seconds(ts_str),
                "title": title_ar,
                "title_ar": title_ar,
            }
        )
    return chapters


def parse_chapters_file(path: Path | str) -> list[dict[str, object]]:
    """Parse and validate monotonic chapters from Markdown, JSON, or plain text."""
    src = Path(path)
    if not src.exists():
        raise FileNotFoundError(f"Chapters file not found: {src}")
    if not src.is_file():
        raise ValueError(f"Chapters path is not a regular file: {src}")

    raw_text = src.read_text(encoding="utf-8")
    chapters: list[dict[str, object]] = []

    if src.suffix.lower() == ".json":
        payload = json.loads(raw_text)
        raw_items = payload.get("chapters", []) if isinstance(payload, dict) else payload
        if not isinstance(raw_items, list):
            raise ValueError(f"Invalid chapters JSON structure in {src}")
        for idx, item in enumerate(raw_items, start=1):
            if not isinstance(item, dict) or "timestamp" not in item:
                raise ValueError(f"Malformed chapter entry #{idx} in {src}")
            ts_str = str(item["timestamp"]).strip()
            sec = parse_timestamp_seconds(ts_str)
            title = str(item.get("title_ar") or item.get("title") or item.get("title_en") or "").strip()
            if not title:
                raise ValueError(f"Empty chapter title at entry #{idx} in {src}")
            entry: dict[str, object] = {
                "index": idx,
                "timestamp": ts_str,
                "start_seconds": sec,
                "title": title,
            }
            if item.get("title_en"):
                entry["title_en"] = str(item["title_en"]).strip()
            chapters.append(entry)
    else:
        md_chapters = parse_chapters_from_markdown(raw_text)
        if md_chapters:
            for ch in md_chapters:
                chapters.append(
                    {
                        "index": ch["index"],
                        "timestamp": ch["timestamp"],
                        "start_seconds": ch["start_seconds"],
                        "title": ch["title"],
                    }
                )
        else:
            for raw_line in raw_text.splitlines():
                line = raw_line.strip()
                if not line or line.startswith("#"):
                    continue
                m = _TXT_CHAPTER_LINE_RE.match(line)
                if not m:
                    raise ValueError(f"Malformed chapter line in {src}: {line!r}")
                ts_str = m.group(1).strip()
                title = m.group(2).strip()
                chapters.append(
                    {
                        "index": len(chapters) + 1,
                        "timestamp": ts_str,
                        "start_seconds": parse_timestamp_seconds(ts_str),
                        "title": title,
                    }
                )

    if not chapters:
        raise ValueError(f"No chapters found in {src}")
    if chapters[0]["start_seconds"] != 0:
        raise ValueError(
            f"First chapter must start at 00:00, got {chapters[0]['timestamp']!r} in {src}"
        )
    for i in range(1, len(chapters)):
        if int(chapters[i]["start_seconds"]) <= int(chapters[i - 1]["start_seconds"]):
            raise ValueError(
                f"Chapters are not strictly monotonic at chapter {i + 1}: "
                f"{chapters[i]['timestamp']} <= {chapters[i - 1]['timestamp']}"
            )
    return chapters


# ---------------------------------------------------------------------------
# Episode Scaffolder (copies static starter files from template/ safely)
# ---------------------------------------------------------------------------

def _validate_dest(dest_dir: str | Path, base_dir: str | Path | None, template_root: Path) -> Path:
    """Validate destination path against NUL bytes, traversal escapes, and template self-overwrite."""
    raw = str(dest_dir)
    if not raw or not raw.strip():
        raise ValueError("Destination directory must not be empty.")
    if "\x00" in raw:
        raise ValueError("Destination path contains a NUL byte.")

    dest_path = Path(raw)
    if base_dir is not None:
        base_resolved = Path(base_dir).resolve()
        candidate = (base_resolved / dest_path).resolve() if not dest_path.is_absolute() else dest_path.resolve()
        try:
            candidate.relative_to(base_resolved)
        except ValueError as exc:
            raise ValueError(
                f"Destination {dest_dir!r} escapes allowed base directory {base_resolved}"
            ) from exc
    else:
        if ".." in dest_path.parts:
            raise ValueError(f"Destination path must not contain '..' traversal segments: {dest_dir!r}")
        candidate = dest_path.resolve()

    tpl_resolved = template_root.resolve()
    if candidate == tpl_resolved or tpl_resolved in candidate.parents:
        raise ValueError(
            f"Destination {candidate} cannot be inside the template source directory {tpl_resolved}."
        )
    return candidate


def _validate_slug(name: str) -> str:
    cleaned = name.strip()
    if not _EPISODE_SLUG_RE.match(cleaned):
        raise ValueError(
            f"Project name {name!r} must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$ (letters, digits, _, -)."
        )
    return cleaned


def _ignore_copy(_src_dir: str, names: list[str]) -> set[str]:
    return {n for n in names if n in _IGNORED_COPY_NAMES or n.endswith((".pyc", ".pyo"))}


def _copy_channel_brand_assets(dest: Path, repo_root: Path) -> list[str]:
    """Copy channel logos from repo_root/assets/brand/ when present."""
    src_brand = repo_root / "assets" / "brand"
    if not src_brand.is_dir():
        return []
    dst_brand = dest / "brand"
    dst_brand.mkdir(parents=True, exist_ok=True)
    copied: list[str] = []

    logo_png = src_brand / "logo_nobg.png"
    if logo_png.is_file():
        shutil.copy2(logo_png, dst_brand / logo_png.name)
        copied.append(f"brand/{logo_png.name}")

    for svg_file in sorted(src_brand.glob("*.svg")):
        if svg_file.is_file():
            shutil.copy2(svg_file, dst_brand / svg_file.name)
            copied.append(f"brand/{svg_file.name}")
    return copied


def _apply_customizations(dest: Path, title: str | None, name: str | None) -> None:
    """Apply optional --name and --title customizations to the scaffolded project."""
    if name:
        mk_path = dest / "Makefile"
        if mk_path.is_file():
            content = mk_path.read_text(encoding="utf-8")
            updated = re.sub(r"^NAME\s*\?=\s*.*$", f"NAME ?= {name}", content, count=1, flags=re.MULTILINE)
            mk_path.write_text(updated, encoding="utf-8")

    if title:
        clean_title = " ".join(title.splitlines()).strip()
        if "غوغل" in clean_title:
            raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")
        if clean_title:
            script_path = dest / "data" / "script_ar.txt"
            if script_path.is_file():
                lines = script_path.read_text(encoding="utf-8").splitlines()
                if lines:
                    parts = lines[0].split("\t")
                    if len(parts) >= 2:
                        lines[0] = f"{parts[0]}\t{clean_title}"
                    else:
                        lines[0] = f"{clean_title}\t{clean_title}"
                    script_path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def resolve_episode_dest(
    dest_dir: str | Path,
    *,
    in_videos: bool = False,
    repo_root: str | Path | None = None,
) -> Path:
    """Resolve an episode destination directory, optionally placing bare slugs under ``videos/<slug>/``."""
    raw = str(dest_dir).strip()
    if not raw:
        raise ValueError("Destination directory must not be empty.")
    if in_videos:
        slug = _validate_slug(raw)
        root = Path(repo_root).resolve() if repo_root is not None else REPO_ROOT.resolve()
        return root / "videos" / slug
    return Path(raw)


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

try:
    from components.arabic import ar, pop_in
    from components.tokens import C
    from template.scripts.synced_scene import SyncedScene
except ImportError:
    from brand.motion import pop_in
    from brand.theme import C, ar
    from scripts.synced_scene import SyncedScene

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


def _render_starter_chapter_drivers(slug: str) -> str:
    """Return a ready-to-render starter ``chapters/drivers.py`` module exposing ``Chapter01``."""
    safe_slug = json.dumps(slug, ensure_ascii=False)
    return f'''"""Chapter driver assembly for episode {safe_slug}.

Discovered automatically by ``pipeline.build_video.discover_episode_chapters()``
so ``python3 pipeline/build_video.py --episode <slug> --chapter 1 --draft`` works out of the box.
"""
from __future__ import annotations

from manim import UP

try:
    from components.arabic import pop_in
    from template.scripts.synced_scene import SyncedScene
except ImportError:
    from brand.motion import pop_in
    from scripts.synced_scene import SyncedScene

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
    """Populate ready-to-render chapter drivers, config, facts, and ``clips/`` scaffolding."""
    chapters_dir = dest / "chapters"
    chapters_dir.mkdir(parents=True, exist_ok=True)
    starter_files = {
        chapters_dir / "shots01_intro.py": _render_starter_shot_intro(slug, title),
        chapters_dir / "drivers.py": _render_starter_chapter_drivers(slug),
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
    """Create a ready-to-render episode workspace from static studio template files."""
    root_dir = (repo_root or (template_root.parent if template_root else REPO_ROOT)).resolve()
    tpl = (template_root or (root_dir / "template")).resolve()
    target_dir = resolve_episode_dest(dest_dir, in_videos=in_videos, repo_root=root_dir)
    dest = _validate_dest(target_dir, base_dir=base_dir, template_root=tpl)
    validated_name = _validate_slug(name) if name is not None else (
        _validate_slug(str(dest_dir)) if in_videos else None
    )
    if title and "غوغل" in title:
        raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")

    if dest.exists():
        if not dest.is_dir():
            raise FileExistsError(f"Destination exists and is not a directory: {dest}")
        if any(dest.iterdir()) and not force:
            raise FileExistsError(
                f"Destination directory is not empty: {dest} (pass --force to overwrite)"
            )

    dest.mkdir(parents=True, exist_ok=True)

    for rel_file in _CANONICAL_TEMPLATE_FILES:
        src_file = tpl / rel_file
        if src_file.is_file():
            shutil.copy2(src_file, dest / rel_file)

    for rel_dir in _CANONICAL_TEMPLATE_DIRS:
        src_dir = tpl / rel_dir
        if src_dir.is_dir():
            shutil.copytree(src_dir, dest / rel_dir, ignore=_ignore_copy, dirs_exist_ok=True)

    _copy_channel_brand_assets(dest, root_dir)

    for work_dir in _EMPTY_WORK_DIRS:
        target = dest / work_dir
        target.mkdir(parents=True, exist_ok=True)
        gitkeep = target / ".gitkeep"
        if not gitkeep.exists():
            gitkeep.write_text("", encoding="utf-8")

    _apply_customizations(dest, title=title, name=validated_name)

    script_ar = dest / "data" / "script_ar.txt"
    canonical_script = dest / "script.txt"
    if script_ar.is_file() and (not canonical_script.exists() or force):
        shutil.copy2(script_ar, canonical_script)

    ep_slug = validated_name or dest.name
    ep_title = " ".join((title or "حلقة جديدة بالقالب المؤسسي").splitlines()).strip()
    _write_episode_starter_files(dest, slug=ep_slug, title=ep_title, force=force)
    ep_toml = dest / "episode.toml"
    if not ep_toml.exists() or force:
        ep_toml.write_text(
            f'slug = {json.dumps(ep_slug, ensure_ascii=False)}\n'
            f'title = {json.dumps(ep_title, ensure_ascii=False)}\n'
            f'script = "script.txt"\n'
            f'chapters_dir = "chapters"\n'
            f'clips_dir = "clips"\n'
            f'captions_dir = "captions"\n'
            f'output_prefix = {json.dumps(ep_slug.replace("-", "_"), ensure_ascii=False)}\n',
            encoding="utf-8",
        )
    return dest


def new_episode_main(argv: list[str] | None = None) -> int:
    """CLI entrypoint for scaffolding a new episode workspace (``manim-new-episode``)."""
    parser = argparse.ArgumentParser(
        description="Scaffold a ready-to-render Manim studio episode workspace."
    )
    parser.add_argument("dest_dir", help="Destination directory (or bare slug with --in-videos).")
    parser.add_argument("--title", default=None, help="Episode title (applied to data/script_ar.txt & episode.toml).")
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


if __name__ == "__main__":
    raise SystemExit(new_episode_main())
