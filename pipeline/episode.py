#!/usr/bin/env python3
"""Centralized episode plugin contract, path resolution, metadata parsing, and CLI scaffolding.

Zero ``sys.path`` mutations and zero eager ``manim`` imports.
"""
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import site
import sys
from collections.abc import Mapping
from dataclasses import dataclass, field
from pathlib import Path
from types import ModuleType
from typing import Any
from urllib.parse import urlparse

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline.common import (
    CHAPTER_LINE_MULTILINE_RE as _MD_CHAPTER_LINE_RE,
    CHAPTER_LINE_RE as _TXT_CHAPTER_LINE_RE,
    DEFAULT_FFMPEG_TIMEOUT as DEFAULT_FFMPEG_TIMEOUT,
    DEFAULT_FFPROBE_TIMEOUT as DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_MASTERING_FFMPEG_TIMEOUT as DEFAULT_MASTERING_FFMPEG_TIMEOUT,
    DEFAULT_PACKAGE_TIMEOUT as DEFAULT_PACKAGE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT as DEFAULT_QC_FFMPEG_TIMEOUT,
    _atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
)

_bootstrap_cli_package(__package__, __file__)

REPO_ROOT = Path(__file__).resolve().parent.parent
BUILD_DIR = REPO_ROOT / "build"
VIDEOS_DIR = REPO_ROOT / "videos"
DEFAULT_EPISODE_SLUG = "iraq-digital-govt"
DEFAULT_EPISODE = DEFAULT_EPISODE_SLUG
EPISODE_DIR = VIDEOS_DIR / DEFAULT_EPISODE_SLUG
DIST_DIR = EPISODE_DIR
DELIVER_DIR = DIST_DIR
DEFAULT_DUBBING_STEMS_DIR = DIST_DIR / "dubbing_stems"
SCRIPT_PATH = EPISODE_DIR / "script.txt"

_EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_EPISODE_CONFIG_CACHE: dict[tuple[str, str], ModuleType] = {}
_EPISODE_FACTS_CACHE: dict[tuple[str, str], ModuleType] = {}
_EPISODE_PLUGIN_CACHE: dict[tuple[str, str], EpisodePlugin] = {}

_MD_CHAPTER_SECTION_RE = re.compile(
    r"^الفصول الزمنية(?:\s*\((?:YouTube\s+)?Chapters\))?\s*\n(.*?)(?=\nالمصادر الموثّقة|\n---\s*$|\n## |\Z)",
    re.MULTILINE | re.DOTALL,
)

# Shared sources-export QA validation contract (decouples pipeline.qc_local from plan.sources_tool)
SOURCES_QA_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("SHA-256 hash", re.compile(r"SHA-?256", re.IGNORECASE)),
    ("script-round filename", re.compile(r"script-round\d*", re.IGNORECASE)),
    ("raw news-scan log", re.compile(r"مسح أخبار")),
    ("internal item marker", re.compile(r"(?:^|[\s(،؛])(?:بند[اَي]?\s*#?\d+|أصل بند|شطر من بند|نقطة\s+\d+\s+محسومة|محسوم الدليل)")),
    ("internal audit process note", re.compile(r"(?:فحص آلي|بهذا التشغيل|تحقق سكربت|تحقق الجولة\s+\d+|تدقيق تقييم السكربت|سجل تحقق الجولة|أضافها مصطفى بقائمة|بصيغة السكربت|في تدقيق أمثلة السكربت|تدقيق صياغات)")),
    ("audit-run log phrase", re.compile(r"(?:لم يكن له مصدر|مسجل بالسجل|قبل هذا التشغيل|بعد جولة ثالثة|بعد جولة جديدة|مهددة بالتقادم)")),
    ("negative/missing-source verdict", re.compile(r"(?:غير قابلة للتحقق|ما زال(?:ت|ا)?\s+(?:غير ظاهر|بلا\s+(?:أي\s+)?مصدر|بلا نص مقروء)|لم يُظهر أي|غير مدعومة|لا يغيّر أي ادعاء|بلا قراءة النص الكامل|غير مسندة|لا يُعتمد سنداً|قابل للدفاع|مع تنبيه تقدم|ولا يناقضه أي مصدر|مؤكد من ريلين)")),
)


def find_sources_qa_leaks(text: str) -> list[str]:
    """Return QA/audit-log leak labels found in exported source text."""
    return [label for label, pat in SOURCES_QA_LEAK_PATTERNS if pat.search(text)]


def is_bare_homepage_url(url: str | None) -> bool:
    """Return True if URL is empty, non-HTTPS, or points to a bare domain root."""
    if not url or not isinstance(url, str):
        return True
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return True
    return parsed.path in ("", "/")

_CANONICAL_WORK_DIRS = (
    "chapters",
    "clips",
    "captions",
    "audio",
    "thumbnails",
    "qc",
)


def _validate_plugin_relpath(
    raw: Any,
    *,
    label: str,
    base_dir: Path | None = None,
    allow_empty: bool = False,
    allow_slash: bool = True,
) -> str:
    """Validate a relative path declared inside ``episode.json`` against traversal and absolute escapes."""
    text = str(raw or "").strip()
    if not text:
        if allow_empty:
            return ""
        raise ValueError(f"Empty {label} in episode.json is forbidden.")
    if "\x00" in text or any(ord(ch) < 32 or ord(ch) == 127 for ch in text):
        raise ValueError(f"Unsafe {label} {raw!r}: contains NUL byte or control character.")
    has_drive = len(text) >= 2 and text[1] == ":" and text[0].isascii() and text[0].isalpha()
    if text.startswith(("/", "\\")) or has_drive or Path(text).is_absolute():
        raise ValueError(f"Absolute path is forbidden in {label}: {raw!r}")
    norm = text.replace("\\", "/")
    if not allow_slash and "/" in norm:
        raise ValueError(f"Path separator is forbidden in {label}: {raw!r}")
    parts = [p for p in norm.split("/") if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal is forbidden in {label}: {raw!r}")
    cleaned = "/".join(parts)
    if base_dir is not None:
        base_resolved = Path(base_dir).resolve()
        resolved = (base_resolved / cleaned).resolve()
        if not resolved.is_relative_to(base_resolved):
            raise ValueError(
                f"Unsafe {label} {raw!r}: resolves to {resolved}, outside {base_resolved}."
            )
    return cleaned


@dataclass(frozen=True)
class EpisodeChapterSpec:
    """Typed chapter declaration loaded from ``videos/<slug>/episode.json``."""

    index: int
    driver: str
    scene: str
    title_ar: str
    title_en: str = ""
    shot_deps: tuple[str, ...] = ()

    def __post_init__(self) -> None:
        _validate_plugin_relpath(self.driver, label="chapter.driver")
        for dep in self.shot_deps:
            _validate_plugin_relpath(dep, label="chapter.shot_deps")


@dataclass(frozen=True)
class EpisodeThumbnailSpec:
    """Typed thumbnail cover copy, font, and emblem configuration from ``episode.json``."""

    headline_line1: str = ""
    headline_line2: str = ""
    subtitle_pillars: tuple[str, ...] = ()
    emblem_path: str = ""
    banner_path: str = ""
    hero_render_mode: str = "editorial_indigo"
    font_family: str = ""

    def __post_init__(self) -> None:
        _validate_plugin_relpath(self.emblem_path, label="thumbnail.emblem_path", allow_empty=True)
        _validate_plugin_relpath(self.banner_path, label="thumbnail.banner_path", allow_empty=True)


@dataclass(frozen=True)
class EpisodeForbiddenTermRule:
    """Episode-scoped forbidden term regex rule declared in ``episode.json``."""

    pattern: str
    label: str
    replacement: str = ""

    def __post_init__(self) -> None:
        if not self.pattern or not self.pattern.strip():
            raise ValueError("editorial_rules pattern must be non-empty")
        re.compile(self.pattern)
        if not self.label or not self.label.strip():
            raise ValueError("editorial_rules label must be non-empty")


@dataclass(frozen=True)
class EpisodeEditorialRules:
    """Optional episode-specific editorial terminology rules loaded from ``episode.json``."""

    forbidden_terms: tuple[EpisodeForbiddenTermRule, ...] = ()
    metadata_opening_forbidden_terms: tuple[EpisodeForbiddenTermRule, ...] = ()
    screen_forbidden_terms: tuple[dict[str, object], ...] = ()
    phone_emblem_rules: tuple[dict[str, object], ...] = ()


@dataclass(frozen=True)
class EpisodePlugin:
    """Strict typed plugin contract for any episode under ``videos/<slug>/``."""

    slug: str
    episode_id: str
    title_ar: str
    title_en: str = ""
    channel_name: str = "Alfarqadi Aliraqi"
    channel_handle: str = "@alfarqadiiraq"
    source_language: str = "ar-IQ"
    target_language: str = "en"
    script_filename: str = "script.txt"
    output_stem: str = ""
    chapters_dir: str = "chapters"
    clips_dir: str = "clips"
    captions_dir: str = "captions"
    thumbnails_dir: str = "thumbnails"
    strict_hold_shot_files: tuple[str, ...] = ()
    closing_promise_shot_file: str = ""
    forbidden_cover_keys: tuple[str, ...] = ("vertical-9x16", "shorts", "vertical")
    smoke_targets: tuple[tuple[str, str, str], ...] = ()
    chapters: tuple[EpisodeChapterSpec, ...] = ()
    thumbnail: EpisodeThumbnailSpec = field(default_factory=EpisodeThumbnailSpec)
    media_asset_bases: Mapping[str, str] = field(default_factory=dict)
    phone_tiles: tuple[str, ...] = ()
    editorial_rules: EpisodeEditorialRules = field(default_factory=EpisodeEditorialRules)
    schema_version: int = 1

    def __post_init__(self) -> None:
        _validate_plugin_relpath(self.script_filename, label="script_filename")
        if self.output_stem:
            _validate_plugin_relpath(self.output_stem, label="output_stem", allow_slash=False)
        _validate_plugin_relpath(self.chapters_dir, label="chapters_dir")
        _validate_plugin_relpath(self.clips_dir, label="clips_dir")
        _validate_plugin_relpath(self.captions_dir, label="captions_dir")
        _validate_plugin_relpath(self.thumbnails_dir, label="thumbnails_dir")
        for f in self.strict_hold_shot_files:
            _validate_plugin_relpath(f, label="strict_hold_shot_files")
        _validate_plugin_relpath(
            self.closing_promise_shot_file, label="closing_promise_shot_file", allow_empty=True
        )
        for rel_src, _scene, png in self.smoke_targets:
            _validate_plugin_relpath(rel_src, label="smoke_targets.source")
            _validate_plugin_relpath(png, label="smoke_targets.png", allow_slash=False)
        for k, v in self.media_asset_bases.items():
            _validate_plugin_relpath(k, label="media_asset_bases.key", allow_slash=False)
            _validate_plugin_relpath(v, label="media_asset_bases.value", allow_empty=True)

    def chapter_tuples(self, episode_rel: str) -> list[tuple[int, str, str, str]]:
        return [
            (ch.index, f"{episode_rel}/{ch.driver}", ch.scene, ch.title_ar)
            for ch in self.chapters
        ]

    def chapter_shot_deps_map(self, episode_rel: str) -> dict[int, tuple[str, ...]]:
        return {
            ch.index: tuple(f"{episode_rel}/{dep}" for dep in ch.shot_deps)
            for ch in self.chapters
            if ch.shot_deps
        }

    def smoke_target_tuples(self, episode_rel: str) -> list[tuple[str, str, str]]:
        return [
            (f"{episode_rel}/{rel_src}", scene, png)
            for rel_src, scene, png in self.smoke_targets
        ]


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
    raw_candidate = ep_resolved / filename
    if raw_candidate.is_symlink():
        raise ValueError(
            f"Unsafe {label} {filename!r}: symlinks are forbidden inside episode directory {ep_resolved}."
        )
    target = raw_candidate.resolve()
    if not target.is_relative_to(ep_resolved):
        raise ValueError(
            f"Unsafe {label} {filename!r}: resolves to {target}, outside episode directory {ep_resolved}."
        )
    return target


def _validate_slug(name: str) -> str:
    cleaned = str(name or "").strip()
    if not _EPISODE_SLUG_RE.match(cleaned):
        raise ValueError(
            f"Project name {name!r} must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$ (letters, digits, _, -)."
        )
    return cleaned


def _parse_plugin_chapters(
    raw_chapters: Any,
    *,
    slug: str,
    ep_base: Path | None,
) -> tuple[EpisodeChapterSpec, ...]:
    chapters: list[EpisodeChapterSpec] = []
    for item in (raw_chapters or ()):
        if not isinstance(item, Mapping):
            raise ValueError(f"episode.json for {slug!r} has non-object chapter entry")
        driver = _validate_plugin_relpath(item["driver"], label="chapter.driver", base_dir=ep_base)
        shot_deps = tuple(
            _validate_plugin_relpath(d, label="chapter.shot_deps", base_dir=ep_base)
            for d in (item.get("shot_deps") or ())
            if str(d).strip()
        )
        chapters.append(
            EpisodeChapterSpec(
                index=int(item["index"]),
                driver=driver,
                scene=str(item["scene"]).strip(),
                title_ar=str(item.get("title_ar") or "").strip(),
                title_en=str(item.get("title_en") or "").strip(),
                shot_deps=shot_deps,
            )
        )
    return tuple(chapters)


def _parse_plugin_thumbnail(raw_thumb: Any, *, repo_base: Path | None) -> EpisodeThumbnailSpec:
    thumb = raw_thumb if isinstance(raw_thumb, Mapping) else {}
    return EpisodeThumbnailSpec(
        headline_line1=str(thumb.get("headline_line1") or "").strip(),
        headline_line2=str(thumb.get("headline_line2") or "").strip(),
        subtitle_pillars=tuple(
            str(p).strip() for p in (thumb.get("subtitle_pillars") or ()) if str(p).strip()
        ),
        emblem_path=_validate_plugin_relpath(
            thumb.get("emblem_path") or "",
            label="thumbnail.emblem_path",
            base_dir=repo_base,
            allow_empty=True,
        ),
        banner_path=_validate_plugin_relpath(
            thumb.get("banner_path") or "",
            label="thumbnail.banner_path",
            base_dir=repo_base,
            allow_empty=True,
        ),
        hero_render_mode=str(thumb.get("hero_render_mode") or "editorial_indigo").strip(),
        font_family=str(thumb.get("font_family") or "").strip(),
    )


def _parse_plugin_media_bases(raw_bases: Any, *, repo_base: Path | None) -> dict[str, str]:
    media_bases: dict[str, str] = {}
    if not isinstance(raw_bases, Mapping):
        return media_bases
    assets_real_base = (repo_base / "assets" / "real") if repo_base is not None else None
    for k, v in raw_bases.items():
        if not str(k).strip():
            continue
        clean_k = _validate_plugin_relpath(k, label="media_asset_bases.key", allow_slash=False)
        clean_v = _validate_plugin_relpath(
            v,
            label=f"media_asset_bases[{clean_k!r}]",
            base_dir=assets_real_base,
            allow_empty=True,
        )
        media_bases[clean_k] = clean_v
    return media_bases


def _parse_plugin_term_rules(items: Any) -> tuple[EpisodeForbiddenTermRule, ...]:
    parsed: list[EpisodeForbiddenTermRule] = []
    for entry in (items or ()):
        if not isinstance(entry, Mapping):
            continue
        pat = str(entry.get("pattern") or "").strip()
        lbl = str(entry.get("label") or "").strip()
        repl = str(entry.get("replacement") or "").strip()
        if pat and lbl:
            parsed.append(EpisodeForbiddenTermRule(pattern=pat, label=lbl, replacement=repl))
    return tuple(parsed)


def _parse_episode_plugin_dict(
    data: Mapping[str, Any],
    *,
    expected_slug: str | None = None,
    repo_root: Path | None = None,
    episode_dir: Path | None = None,
) -> EpisodePlugin:
    if not isinstance(data, Mapping):
        raise ValueError("episode.json root must be a JSON object")
    slug = _validate_slug(str(data.get("slug") or expected_slug or ""))
    if expected_slug and slug != expected_slug:
        raise ValueError(f"episode.json slug {slug!r} does not match directory {expected_slug!r}")
    title_ar = str(data.get("title_ar") or "").strip()
    if not title_ar:
        raise ValueError(f"episode.json for {slug!r} missing required non-empty 'title_ar'")
    if "\u063a\u0648\u063a\u0644" in title_ar:
        raise ValueError("episode.json must use 'كوكل' (never 'غوغل').")

    ep_base = Path(episode_dir).resolve() if episode_dir is not None else None
    repo_base = Path(repo_root).resolve() if repo_root is not None else None
    chapters = _parse_plugin_chapters(data.get("chapters"), slug=slug, ep_base=ep_base)
    smoke_targets = tuple(
        (
            _validate_plugin_relpath(t[0], label="smoke_targets.source", base_dir=ep_base),
            str(t[1]).strip(),
            _validate_plugin_relpath(t[2], label="smoke_targets.png", allow_slash=False),
        )
        for t in (data.get("smoke_targets") or ())
        if isinstance(t, (list, tuple)) and len(t) == 3
    )
    thumbnail = _parse_plugin_thumbnail(data.get("thumbnail"), repo_base=repo_base)
    media_bases = _parse_plugin_media_bases(data.get("media_asset_bases"), repo_base=repo_base)
    raw_editorial = data.get("editorial_rules") if isinstance(data.get("editorial_rules"), Mapping) else {}
    editorial_rules = EpisodeEditorialRules(
        forbidden_terms=_parse_plugin_term_rules(raw_editorial.get("forbidden_terms")),
        metadata_opening_forbidden_terms=_parse_plugin_term_rules(
            raw_editorial.get("metadata_opening_forbidden_terms")
        ),
        screen_forbidden_terms=tuple(
            dict(r) for r in (raw_editorial.get("screen_forbidden_terms") or ()) if isinstance(r, Mapping)
        ),
        phone_emblem_rules=tuple(
            dict(r) for r in (raw_editorial.get("phone_emblem_rules") or ()) if isinstance(r, Mapping)
        ),
    )

    return EpisodePlugin(
        slug=slug,
        episode_id=str(data.get("episode_id") or slug).strip(),
        title_ar=title_ar,
        title_en=str(data.get("title_en") or title_ar).strip(),
        channel_name=str(data.get("channel_name") or "Alfarqadi Aliraqi").strip(),
        channel_handle=str(data.get("channel_handle") or "@alfarqadiiraq").strip(),
        source_language=str(data.get("source_language") or "ar-IQ").strip(),
        target_language=str(data.get("target_language") or "en").strip(),
        script_filename=_validate_plugin_relpath(
            data.get("script_filename") or "script.txt", label="script_filename", base_dir=ep_base
        ),
        output_stem=_validate_plugin_relpath(
            data.get("output_stem") or slug.replace("-", "_"), label="output_stem", allow_slash=False
        ),
        chapters_dir=_validate_plugin_relpath(
            data.get("chapters_dir") or "chapters", label="chapters_dir", base_dir=ep_base
        ),
        clips_dir=_validate_plugin_relpath(
            data.get("clips_dir") or "clips", label="clips_dir", base_dir=ep_base
        ),
        captions_dir=_validate_plugin_relpath(
            data.get("captions_dir") or "captions", label="captions_dir", base_dir=ep_base
        ),
        thumbnails_dir=_validate_plugin_relpath(
            data.get("thumbnails_dir") or "thumbnails", label="thumbnails_dir", base_dir=ep_base
        ),
        strict_hold_shot_files=tuple(
            _validate_plugin_relpath(x, label="strict_hold_shot_files", base_dir=ep_base)
            for x in (data.get("strict_hold_shot_files") or ())
            if str(x).strip()
        ),
        closing_promise_shot_file=_validate_plugin_relpath(
            data.get("closing_promise_shot_file") or "",
            label="closing_promise_shot_file",
            base_dir=ep_base,
            allow_empty=True,
        ),
        forbidden_cover_keys=tuple(
            str(x).strip()
            for x in (data.get("forbidden_cover_keys") or ("vertical-9x16", "shorts", "vertical"))
            if str(x).strip()
        ),
        smoke_targets=smoke_targets,
        chapters=chapters,
        thumbnail=thumbnail,
        media_asset_bases=media_bases,
        phone_tiles=tuple(str(x).strip() for x in (data.get("phone_tiles") or ()) if str(x).strip()),
        editorial_rules=editorial_rules,
        schema_version=int(data.get("schema_version") or 1),
    )


def load_episode_plugin(
    episode: str | Path | None = None,
    *,
    repo_root: str | Path = REPO_ROOT,
    required: bool = True,
) -> EpisodePlugin | None:
    """Load and validate ``videos/<slug>/episode.json`` into a typed ``EpisodePlugin``."""
    fast_slug: str | None = None
    if episode is None:
        fast_slug = DEFAULT_EPISODE_SLUG
    elif isinstance(episode, str):
        stripped = episode.strip()
        if not stripped:
            fast_slug = DEFAULT_EPISODE_SLUG
        elif _EPISODE_SLUG_RE.match(stripped):
            fast_slug = stripped
    if fast_slug is not None:
        cached = _EPISODE_PLUGIN_CACHE.get((str(repo_root), fast_slug))
        if cached is not None:
            return cached

    root = Path(repo_root).resolve()
    ep_dir = resolve_episode_dir(episode, repo_root=root)
    slug = ep_dir.name
    cache_key = (str(root), slug)
    cached = _EPISODE_PLUGIN_CACHE.get(cache_key)
    if cached is not None:
        return cached
    manifest_path = _resolve_contained_episode_file(ep_dir, "episode.json", label="episode manifest")
    if not manifest_path.is_file():
        if required:
            raise FileNotFoundError(f"Episode plugin manifest not found for {slug!r}: {manifest_path}")
        return None
    raw_text = manifest_path.read_text(encoding="utf-8")
    if "\u063a\u0648\u063a\u0644" in raw_text:
        raise ValueError(f"Forbidden spelling in {manifest_path}: use 'كوكل' instead of 'غوغل'.")
    payload = json.loads(raw_text)
    plugin = _parse_episode_plugin_dict(payload, expected_slug=slug, repo_root=root, episode_dir=ep_dir)
    _EPISODE_PLUGIN_CACHE[cache_key] = plugin
    return plugin


def _load_episode_python_module(
    slug: str,
    *,
    filename: str,
    label: str,
    mod_prefix: str,
    cache: dict[tuple[str, str], ModuleType],
    repo_root: str | Path = REPO_ROOT,
    required: bool = True,
) -> ModuleType | None:
    """Dynamically load an episode Python module strictly inside ``videos/<slug>/``."""
    cleaned = _validate_slug(slug)
    root = Path(repo_root).resolve()
    ep_dir = resolve_episode_dir(cleaned, repo_root=root)
    mod_path = _resolve_contained_episode_file(ep_dir, filename, label=label)
    cache_key = (str(root), cleaned)
    cached = cache.get(cache_key)
    if cached is not None:
        return cached
    if not mod_path.is_file():
        if required:
            raise FileNotFoundError(f"{label.capitalize()} not found for slug {cleaned!r}: {mod_path}")
        return None
    mod_name = f"{mod_prefix}{cleaned.replace('-', '_')}"
    spec = importlib.util.spec_from_file_location(mod_name, mod_path)
    if spec is None or spec.loader is None:  # pragma: no cover
        raise ImportError(f"Unable to load {label} module from {mod_path}")
    mod = importlib.util.module_from_spec(spec)
    sys.modules[mod_name] = mod
    spec.loader.exec_module(mod)
    cache[cache_key] = mod
    return mod


def load_episode_config(
    slug: str = DEFAULT_EPISODE_SLUG, *, repo_root: str | Path = REPO_ROOT, required: bool = True,
) -> ModuleType | None:
    """Dynamically load ``videos/<slug>/episode_config.py`` with strict symlink and traversal protection."""
    return _load_episode_python_module(
        slug, filename="episode_config.py", label="episode config",
        mod_prefix="_episode_config_", cache=_EPISODE_CONFIG_CACHE, repo_root=repo_root, required=required,
    )


def load_episode_facts(
    slug: str = DEFAULT_EPISODE_SLUG, *, repo_root: str | Path = REPO_ROOT, required: bool = True,
) -> ModuleType | None:
    """Dynamically load ``videos/<slug>/episode_facts.py`` with strict symlink and traversal protection."""
    return _load_episode_python_module(
        slug, filename="episode_facts.py", label="episode facts",
        mod_prefix="_episode_facts_", cache=_EPISODE_FACTS_CACHE, repo_root=repo_root, required=required,
    )


def resolve_episode_script_path(
    slug: str = DEFAULT_EPISODE_SLUG,
    *,
    repo_root: str | Path = REPO_ROOT,
) -> Path:
    """Resolve the canonical narration script path for ``slug`` strictly inside its episode directory."""
    ep_dir = resolve_episode_dir(slug, repo_root=repo_root)
    plugin = load_episode_plugin(slug, repo_root=repo_root, required=False)
    if plugin is not None and plugin.script_filename:
        return _resolve_contained_episode_file(ep_dir, plugin.script_filename, label="episode script")
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    script_name = (
        str(getattr(cfg, "CANONICAL_SCRIPT_FILENAME", "script.txt"))
        if cfg is not None
        else "script.txt"
    )
    return _resolve_contained_episode_file(ep_dir, script_name, label="episode script")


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
    """Parse plain YouTube ``MM:SS Title`` / ``HH:MM:SS Title`` chapters from ``الفصول الزمنية (Chapters)``."""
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
# Episode Scaffolder (pure embedded scaffolding)
# ---------------------------------------------------------------------------

def _validate_dest(dest_dir: str | Path, base_dir: str | Path | None) -> Path:
    """Validate destination path against NUL bytes and traversal escapes."""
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
        return candidate

    if ".." in dest_path.parts:
        raise ValueError(f"Destination path must not contain '..' traversal segments: {dest_dir!r}")
    return dest_path.resolve()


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


def _render_episode_json(slug: str, title: str) -> str:
    payload = {
        "schema_version": 1,
        "slug": slug,
        "episode_id": slug,
        "title_ar": title,
        "title_en": title,
        "channel_name": "Alfarqadi Aliraqi",
        "channel_handle": "@alfarqadiiraq",
        "source_language": "ar-IQ",
        "target_language": "en",
        "script_filename": "script.txt",
        "output_stem": slug.replace("-", "_"),
        "chapters_dir": "chapters",
        "clips_dir": "clips",
        "captions_dir": "captions",
        "thumbnails_dir": "thumbnails",
        "strict_hold_shot_files": [],
        "closing_promise_shot_file": "",
        "forbidden_cover_keys": ["vertical-9x16", "shorts", "vertical"],
        "smoke_targets": [
            ["chapters/shots01_intro.py", "S01Intro", "smoke_S01Intro.png"],
        ],
        "chapters": [
            {
                "index": 1,
                "driver": "chapters/drivers.py",
                "scene": "Chapter01",
                "title_ar": title,
                "title_en": "Intro",
                "shot_deps": ["chapters/shots01_intro.py"],
            }
        ],
        "thumbnail": {
            "headline_line1": title,
            "headline_line2": "",
            "subtitle_pillars": [],
            "emblem_path": "",
            "banner_path": "",
            "hero_render_mode": "editorial_indigo",
        },
        "media_asset_bases": {
            "shots01_intro.py": "",
            "realmedia.py": "",
        },
        "phone_tiles": [],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _render_starter_shot_intro(slug: str, title: str) -> str:
    """Return a ready-to-render starter ``chapters/shots01_intro.py`` importing only ``components``."""
    safe_title = json.dumps(title, ensure_ascii=False)
    safe_slug = json.dumps(slug, ensure_ascii=False)
    return f'''"""Chapter 1 starter shot for episode {safe_slug}.

Ready-to-render Manim scene discovered automatically by ``pipeline/build_video.py``
and audited by ``pipeline/qc_local.py --episode <slug>``.
"""
from __future__ import annotations

from manim import DOWN, ORIGIN, UP, VGroup, config

from components.arabic import ar, pop_in
from components.sync import ShotScene
from components.tokens import C

EPISODE_SLUG = {safe_slug}
EPISODE_TITLE = {safe_title}


class S01Intro(ShotScene):
    """Opening title shot built with canonical studio components and ShotScene."""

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


__all__ = ["EPISODE_SLUG", "EPISODE_TITLE", "S01Intro"]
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

from components.arabic import pop_in
from components.sync import SyncedChapterScene

try:
    from .shots01_intro import EPISODE_SLUG, EPISODE_TITLE, S01Intro
except ImportError:
    from shots01_intro import EPISODE_SLUG, EPISODE_TITLE, S01Intro


class Chapter01(SyncedChapterScene):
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


def scaffold_project(
    dest_dir: str | Path,
    *,
    title: str | None = None,
    name: str | None = None,
    base_dir: str | Path | None = None,
    force: bool = False,
    in_videos: bool = False,
    repo_root: Path | None = None,
) -> Path:
    """Create a ready-to-render episode workspace under ``videos/<slug>/``."""
    root_dir = (repo_root or REPO_ROOT).resolve()
    target_dir = resolve_episode_dest(dest_dir, in_videos=in_videos, repo_root=root_dir)
    dest = _validate_dest(target_dir, base_dir=base_dir)
    validated_name = _validate_slug(name) if name is not None else (
        _validate_slug(str(dest_dir)) if in_videos else _validate_slug(dest.name)
    )
    clean_title = " ".join((title or "حلقة جديدة بالقالب المؤسسي").splitlines()).strip()
    if "\u063a\u0648\u063a\u0644" in clean_title:
        raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")

    if dest.exists():
        if not dest.is_dir():
            raise FileExistsError(f"Destination exists and is not a directory: {dest}")
        if any(dest.iterdir()) and not force:
            raise FileExistsError(
                f"Destination directory is not empty: {dest} (pass --force to overwrite)"
            )

    dest.mkdir(parents=True, exist_ok=True)
    for work_dir in _CANONICAL_WORK_DIRS:
        target = dest / work_dir
        target.mkdir(parents=True, exist_ok=True)
        gitkeep = target / ".gitkeep"
        if not gitkeep.exists():
            _atomic_write_text(gitkeep, "", encoding="utf-8")

    chapters_dir = dest / "chapters"
    starter_files = {
        dest / "episode.json": _render_episode_json(validated_name, clean_title),
        chapters_dir / "shots01_intro.py": _render_starter_shot_intro(validated_name, clean_title),
        chapters_dir / "drivers.py": _render_starter_chapter_drivers(validated_name),
        dest / "episode_config.py": _render_episode_config(validated_name, clean_title),
        dest / "episode_facts.py": _render_episode_facts(validated_name, clean_title),
        dest / "script.txt": f"S01Intro\t{clean_title}\n",
    }
    for path, content in starter_files.items():
        if not path.exists() or force:
            _atomic_write_text(path, content, encoding="utf-8")

    return dest


def new_episode_main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting ``python -m pipeline.episode new <slug>`` and ``manim-new-episode <slug>``."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    subcommand_new = bool(raw_argv and raw_argv[0] == "new")
    if subcommand_new:
        raw_argv = raw_argv[1:]

    parser = argparse.ArgumentParser(
        description="Scaffold a ready-to-render Manim studio episode workspace."
    )
    parser.add_argument("dest_dir", help="Episode slug (under videos/<slug>/) or destination directory.")
    parser.add_argument("--title", default=None, help="Episode title (applied to episode.json & script.txt).")
    parser.add_argument("--name", default=None, help="Explicit episode slug override.")
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Optional base directory containment boundary; rejects any destination escaping it.",
    )
    parser.add_argument(
        "--repo-root",
        default=None,
        help="Optional repository root override (default: detected repo root).",
    )
    parser.add_argument(
        "--in-videos",
        action="store_true",
        help="Interpret dest_dir as a video slug and scaffold under videos/<slug>/.",
    )
    parser.add_argument("--force", action="store_true", help="Allow scaffolding into a non-empty directory.")
    args = parser.parse_args(raw_argv)

    in_videos = bool(args.in_videos or (subcommand_new and "/" not in args.dest_dir and "\\" not in args.dest_dir))
    repo_root = Path(args.repo_root).resolve() if args.repo_root else None
    try:
        dest = scaffold_project(
            args.dest_dir,
            title=args.title,
            name=args.name,
            base_dir=args.base_dir,
            force=args.force,
            in_videos=in_videos,
            repo_root=repo_root,
        )
    except (ValueError, FileExistsError, OSError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    print(f"Scaffolded Manim studio episode at: {dest}")
    print("Next steps:")
    print(f"  python3 pipeline/build_video.py --episode {dest.name} --chapter 1 --draft")
    print(f"  python3 pipeline/qc_local.py --episode {dest.name} --audit-dist")
    return 0


if __name__ == "__main__":
    raise SystemExit(new_episode_main())
