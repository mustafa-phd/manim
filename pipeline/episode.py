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

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from pipeline.common import (
    CANONICAL_EXPORT_PROFILES,
    CHAPTER_LINE_MULTILINE_RE as _MD_CHAPTER_LINE_RE,
    CHAPTER_LINE_RE as _TXT_CHAPTER_LINE_RE,
    DEFAULT_FFMPEG_TIMEOUT as DEFAULT_FFMPEG_TIMEOUT,
    DEFAULT_FFPROBE_TIMEOUT as DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_MASTERING_FFMPEG_TIMEOUT as DEFAULT_MASTERING_FFMPEG_TIMEOUT,
    DEFAULT_PACKAGE_TIMEOUT as DEFAULT_PACKAGE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT as DEFAULT_QC_FFMPEG_TIMEOUT,
    DUBBING_SFX_GAIN_BOUNDS_DB,
    WCAG_BG_HEADROOM_DB,
    SubtitleCue,
    atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
    format_srt,
    format_vtt,
    is_bare_homepage_url as is_bare_homepage_url,
    project_export_profile,
    wrap_simple_rtl_marks,
    write_ttml,
)
from pipeline.qc_core import scan_editorial_policy_text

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
DEFAULT_CAPTIONS_DIR = DIST_DIR / "captions"
DEFAULT_AR_SRT = DEFAULT_CAPTIONS_DIR / "captions.ar.srt"
DEFAULT_LOCALIZATION_MANIFEST = DIST_DIR / "localization_manifest.json"
SCRIPT_PATH = EPISODE_DIR / "script.txt"

EPISODE_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_EPISODE_CONFIG_CACHE: dict[tuple[str, str], ModuleType] = {}
_EPISODE_FACTS_CACHE: dict[tuple[str, str], ModuleType] = {}
_EPISODE_PLUGIN_CACHE: dict[tuple[str, str], EpisodePlugin] = {}

_MD_CHAPTER_SECTION_RE = re.compile(
    r"^الفصول الزمنية(?:\s*\((?:YouTube\s+)?Chapters\))?\s*\n(.*?)(?=\nالمصادر الموثّقة|\n---\s*$|\n## |\Z)",
    re.MULTILINE | re.DOTALL,
)

# Shared sources-export QA validation contract (decouples pipeline.qc_local from pipeline.sources_tool)
SOURCES_QA_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("SHA-256 hash", re.compile(r"SHA-?256", re.IGNORECASE)),
    ("script-round filename", re.compile(r"script-round\d*", re.IGNORECASE)),
    ("raw news-scan log", re.compile(r"مسح أخبار")),
    ("internal item marker", re.compile(r"(?:^|[\s(،؛])(?:بند[اَي]?\s*#?\d+|أصل بند|شطر من بند|نقطة\s+\d+\s+محسومة|محسوم الدليل)")),
    ("internal audit process note", re.compile(r"(?:فحص آلي|بهذا التشغيل|تحقق سكربت|تحقق الجولة\s+\d+|تدقيق تقييم السكربت|سجل تحقق الجولة|بصيغة السكربت|في تدقيق أمثلة السكربت|تدقيق صياغات)")),
    ("audit-run log phrase", re.compile(r"(?:لم يكن له مصدر|مسجل بالسجل|قبل هذا التشغيل|بعد جولة ثالثة|بعد جولة جديدة|مهددة بالتقادم)")),
    ("negative/missing-source verdict", re.compile(r"(?:غير قابلة للتحقق|ما زال(?:ت|ا)?\s+(?:غير ظاهر|بلا\s+(?:أي\s+)?مصدر|بلا نص مقروء)|لم يُظهر أي|غير مدعومة|لا يغيّر أي ادعاء|بلا قراءة النص الكامل|غير مسندة|لا يُعتمد سنداً|قابل للدفاع|مع تنبيه تقدم|ولا يناقضه أي مصدر|مؤكد من ريلين)")),
)


def find_sources_qa_leaks(
    text: str,
    *,
    episode: str | Path | None = None,
    repo_root: str | Path = REPO_ROOT,
) -> list[str]:
    """Return QA/audit-log leak labels found in exported source text (including episode-scoped leak rules)."""
    hits = [label for label, pat in SOURCES_QA_LEAK_PATTERNS if pat.search(text)]
    plugin = load_episode_plugin(episode, repo_root=repo_root, required=False)
    if plugin is not None:
        for rule in plugin.editorial_rules.extra_qa_leak_patterns:
            if re.search(rule.pattern, text) and rule.label not in hits:
                hits.append(rule.label)
    return hits

_CANONICAL_WORK_DIRS = ("chapters", "clips", "captions", "audio", "thumbnails", "qc",)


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
            raise ValueError(f"Unsafe {label} {raw!r}: resolves to {resolved}, outside {base_resolved}.")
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
    extra_qa_leak_patterns: tuple[EpisodeForbiddenTermRule, ...] = ()
    brand_transliteration_guidance: str = ""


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
    approved_english_phrases: tuple[str, ...] = ()
    approved_english_terms: tuple[str, ...] = ()
    forbidden_asset_substrings: tuple[str, ...] = ()
    legacy_end_of_shot_deserts: tuple[str, ...] = ()
    canonical_asset_prefixes: tuple[str, ...] = ()
    portrait_shot_boxes: Mapping[str, tuple[tuple[float, float, float, float], ...]] = field(default_factory=dict)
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
        _validate_plugin_relpath(self.closing_promise_shot_file, label="closing_promise_shot_file", allow_empty=True)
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
        raise ValueError(f"Unsafe {label} {str(candidate)!r}: resolves to {resolved}, outside {videos_root}.")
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


def resolve_contained_episode_file(
    ep_dir: Path,
    filename: str,
    *,
    label: str = "episode file",
) -> Path:
    """Resolve a file inside ``ep_dir`` and reject symlinks or paths escaping ``ep_dir``."""
    ep_resolved = ep_dir.resolve()
    raw_candidate = ep_resolved / filename
    if raw_candidate.is_symlink():
        raise ValueError(f"Unsafe {label} {filename!r}: symlinks are forbidden inside episode directory {ep_resolved}.")
    target = raw_candidate.resolve()
    if not target.is_relative_to(ep_resolved):
        raise ValueError(f"Unsafe {label} {filename!r}: resolves to {target}, outside episode directory {ep_resolved}.")
    return target


def _validate_slug(name: str) -> str:
    cleaned = str(name or "").strip()
    if not EPISODE_SLUG_RE.match(cleaned):
        raise ValueError(f"Project name {name!r} must match ^[A-Za-z0-9][A-Za-z0-9_-]{{0,63}}$ (letters, digits, _, -).")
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
        subtitle_pillars=tuple(str(p).strip() for p in (thumb.get("subtitle_pillars") or ()) if str(p).strip()),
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
        clean_v = _validate_plugin_relpath(v, label=f"media_asset_bases[{clean_k!r}]", base_dir=assets_real_base, allow_empty=True)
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


def _parse_plugin_editorial_rules(raw: Any) -> EpisodeEditorialRules:
    raw_ed = raw if isinstance(raw, Mapping) else {}
    return EpisodeEditorialRules(
        forbidden_terms=_parse_plugin_term_rules(raw_ed.get("forbidden_terms")),
        metadata_opening_forbidden_terms=_parse_plugin_term_rules(raw_ed.get("metadata_opening_forbidden_terms")),
        screen_forbidden_terms=tuple(dict(r) for r in (raw_ed.get("screen_forbidden_terms") or ()) if isinstance(r, Mapping)),
        phone_emblem_rules=tuple(dict(r) for r in (raw_ed.get("phone_emblem_rules") or ()) if isinstance(r, Mapping)),
        extra_qa_leak_patterns=_parse_plugin_term_rules(raw_ed.get("extra_qa_leak_patterns")),
        brand_transliteration_guidance=str(raw_ed.get("brand_transliteration_guidance") or "").strip(),
    )


def _parse_plugin_portrait_shot_boxes(raw: Any) -> dict[str, tuple[tuple[float, float, float, float], ...]]:
    boxes: dict[str, tuple[tuple[float, float, float, float], ...]] = {}
    if not isinstance(raw, Mapping):
        return boxes
    for k, v in raw.items():
        key_s = str(k or "").strip()
        if not key_s or not isinstance(v, (list, tuple)):
            continue
        parsed = tuple((float(b[0]), float(b[1]), float(b[2]), float(b[3])) for b in v if isinstance(b, (list, tuple)) and len(b) == 4)
        if parsed:
            boxes[key_s] = parsed
    return boxes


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
    editorial_rules = _parse_plugin_editorial_rules(data.get("editorial_rules"))
    portrait_shot_boxes = _parse_plugin_portrait_shot_boxes(data.get("portrait_shot_boxes"))

    return EpisodePlugin(
        slug=slug,
        episode_id=str(data.get("episode_id") or slug).strip(),
        title_ar=title_ar,
        title_en=str(data.get("title_en") or title_ar).strip(),
        channel_name=str(data.get("channel_name") or "Alfarqadi Aliraqi").strip(),
        channel_handle=str(data.get("channel_handle") or "@alfarqadiiraq").strip(),
        source_language=str(data.get("source_language") or "ar-IQ").strip(),
        target_language=str(data.get("target_language") or "en").strip(),
        script_filename=_validate_plugin_relpath(data.get("script_filename") or "script.txt", label="script_filename", base_dir=ep_base),
        output_stem=_validate_plugin_relpath(data.get("output_stem") or slug.replace("-", "_"), label="output_stem", allow_slash=False),
        chapters_dir=_validate_plugin_relpath(data.get("chapters_dir") or "chapters", label="chapters_dir", base_dir=ep_base),
        clips_dir=_validate_plugin_relpath(data.get("clips_dir") or "clips", label="clips_dir", base_dir=ep_base),
        captions_dir=_validate_plugin_relpath(data.get("captions_dir") or "captions", label="captions_dir", base_dir=ep_base),
        thumbnails_dir=_validate_plugin_relpath(data.get("thumbnails_dir") or "thumbnails", label="thumbnails_dir", base_dir=ep_base),
        strict_hold_shot_files=tuple(
            _validate_plugin_relpath(x, label="strict_hold_shot_files", base_dir=ep_base)
            for x in (data.get("strict_hold_shot_files") or ())
            if str(x).strip()
        ),
        closing_promise_shot_file=_validate_plugin_relpath(
            data.get("closing_promise_shot_file") or "", label="closing_promise_shot_file", base_dir=ep_base, allow_empty=True,
        ),
        forbidden_cover_keys=tuple(
            str(x).strip() for x in (data.get("forbidden_cover_keys") or ("vertical-9x16", "shorts", "vertical")) if str(x).strip()
        ),
        smoke_targets=smoke_targets,
        chapters=chapters,
        thumbnail=thumbnail,
        media_asset_bases=media_bases,
        phone_tiles=tuple(str(x).strip() for x in (data.get("phone_tiles") or ()) if str(x).strip()),
        editorial_rules=editorial_rules,
        approved_english_phrases=tuple(str(x).strip() for x in (data.get("approved_english_phrases") or ()) if str(x).strip()),
        approved_english_terms=tuple(str(x).strip().lower() for x in (data.get("approved_english_terms") or ()) if str(x).strip()),
        forbidden_asset_substrings=tuple(str(x).strip().lower() for x in (data.get("forbidden_asset_substrings") or ()) if str(x).strip()),
        legacy_end_of_shot_deserts=tuple(str(x).strip() for x in (data.get("legacy_end_of_shot_deserts") or ()) if str(x).strip()),
        canonical_asset_prefixes=tuple(str(x).strip() for x in (data.get("canonical_asset_prefixes") or ()) if str(x).strip()),
        portrait_shot_boxes=portrait_shot_boxes,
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
        elif EPISODE_SLUG_RE.match(stripped):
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
    manifest_path = resolve_contained_episode_file(ep_dir, "episode.json", label="episode manifest")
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
    mod_path = resolve_contained_episode_file(ep_dir, filename, label=label)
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
        return resolve_contained_episode_file(ep_dir, plugin.script_filename, label="episode script")
    cfg = load_episode_config(slug, repo_root=repo_root, required=False)
    script_name = (
        str(getattr(cfg, "CANONICAL_SCRIPT_FILENAME", "script.txt"))
        if cfg is not None
        else "script.txt"
    )
    return resolve_contained_episode_file(ep_dir, script_name, label="episode script")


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


_default_ep_plugin = load_episode_plugin(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
_default_ep_cfg = load_episode_config(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
DEFAULT_OUTPUT_STEM: str = (
    _default_ep_plugin.output_stem
    if (_default_ep_plugin is not None and _default_ep_plugin.output_stem)
    else (
        str(getattr(_default_ep_cfg, "DEFAULT_OUTPUT_STEM", "") or "")
        or DEFAULT_EPISODE_SLUG.replace("-", "_")
    )
)
EXPORT_PROFILES: dict[str, dict[str, object]] = {
    name: project_export_profile(name, view="mastering", output_stem=DEFAULT_OUTPUT_STEM)
    for name in CANONICAL_EXPORT_PROFILES
}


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
            entry: dict[str, object] = {"index": idx, "timestamp": ts_str, "start_seconds": sec, "title": title}
            if item.get("title_en"):
                entry["title_en"] = str(item["title_en"]).strip()
            chapters.append(entry)
    else:
        md_chapters = parse_chapters_from_markdown(raw_text)
        if md_chapters:
            for ch in md_chapters:
                chapters.append(
                    {"index": ch["index"], "timestamp": ch["timestamp"], "start_seconds": ch["start_seconds"], "title": ch["title"]}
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
        raise ValueError(f"First chapter must start at 00:00, got {chapters[0]['timestamp']!r} in {src}")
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
            raise ValueError(f"Destination {dest_dir!r} escapes allowed base directory {base_resolved}") from exc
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


_MAX_LOCALIZED_TITLE_EN_CHARS = 60


def _derive_localized_title_en(slug: str) -> str:
    """Return a canonical, non-empty <=60-char English title shared across all episode metadata files."""
    clean_slug = " ".join(str(slug).replace("_", " ").replace("-", " ").split()).strip()
    human = clean_slug.title() if clean_slug else "Episode"
    prefix = "Analytical Episode: "
    candidate = f"{prefix}{human}"
    if len(candidate) <= _MAX_LOCALIZED_TITLE_EN_CHARS:
        return candidate
    max_body = _MAX_LOCALIZED_TITLE_EN_CHARS - len(prefix)
    trimmed = human[:max_body].rstrip(" -:")
    return f"{prefix}{trimmed}" if trimmed else "Analytical Episode"


DEFAULT_STARTER_BG_PHOTO = "baghdad_clean.jpg"
_STARTER_CHAPTER_DURATION_S = 4.0


def derive_end_screen_window_seconds(
    closing_duration_s: float | None,
    *,
    min_window: int = 5,
    max_window: int = 20,
) -> int:
    """Derive a YouTube Studio end-screen window (5..20s) from the closing shot duration."""
    if closing_duration_s is None or closing_duration_s <= 0.0:
        return min_window
    floored = int(float(closing_duration_s) // 1)
    return max(min_window, min(max_window, floored))


def _normalize_bg_photo_asset(bg_photo: str | Path | None, *, repo_root: Path) -> str:
    """Validate and normalize a `--bg-photo` asset path strictly under `assets/real/`."""
    if bg_photo is None:
        return DEFAULT_STARTER_BG_PHOTO
    raw = str(bg_photo).strip()
    if not raw:
        raise ValueError("bg_photo must be a non-empty asset path under assets/real/.")
    real_root = (repo_root / "assets" / "real").resolve()
    cand = Path(raw)
    if cand.is_absolute():
        resolved = cand.resolve()
        if not resolved.is_relative_to(real_root) or resolved == real_root:
            raise ValueError(f"bg_photo must reside under assets/real/: {raw!r}")
        return resolved.relative_to(real_root).as_posix()
    norm = raw.replace("\\", "/")
    if ".." in Path(norm).parts:
        raise ValueError(f"Invalid bg_photo asset path under assets/real/: {raw!r}")
    while norm.startswith("./"):
        norm = norm[2:]
    if norm.startswith("assets/real/"):
        norm = norm[len("assets/real/"):]
    if not norm or norm.startswith("/"):
        raise ValueError(f"Invalid bg_photo asset path under assets/real/: {raw!r}")
    resolved = (real_root / norm).resolve()
    if not resolved.is_relative_to(real_root) or resolved == real_root:
        raise ValueError(f"bg_photo escapes assets/real/: {raw!r}")
    return resolved.relative_to(real_root).as_posix()


def _render_episode_json(slug: str, title: str, *, bg_photo: str = DEFAULT_STARTER_BG_PHOTO) -> str:
    title_en = _derive_localized_title_en(slug)
    bg_parent = Path(bg_photo).parent.as_posix()
    intro_media_base = "" if bg_parent in ("", ".") else bg_parent
    payload = {
        "schema_version": 1,
        "slug": slug,
        "episode_id": slug,
        "title_ar": title,
        "title_en": title_en,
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
        "smoke_targets": [["chapters/shots01_intro.py", "S01Intro", "smoke_S01Intro.png"]],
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
        "media_asset_bases": {"shots01_intro.py": intro_media_base, "realmedia.py": ""},
        "phone_tiles": [],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


_EP_STARTER_SHOT_INTRO_CLASS_BODY = '''

class S01Intro(ShotScene):
    """Opening title shot with graded photographic plate, 52pt RTL header, and contrast-safe orbital visual."""

    audio_duration = 4.0

    def _build_orbital_visual(self) -> tuple[VGroup, VGroup, Circle]:
        """Construct a boxless, high-contrast 2D institutional data-ring emblem inside the body canvas."""
        outer_ring = Circle(radius=1.28, color=ui_color(C.GOLD, C.BG), stroke_width=3.2)
        inner_ring = Circle(radius=0.78, color=ui_color(C.TEAL, C.BG), stroke_width=2.6)
        accent_ring_color = ui_color(C.ACCENT, C.BG)
        accent_ring = Circle(radius=1.03, color=accent_ring_color, stroke_width=2.2)
        accent_ring.set_stroke(opacity=ACCENT_RING_BASE_OPACITY)

        axis_h = Line([-1.52, 0.0, 0.0], [1.52, 0.0, 0.0], color=C.TEXT_MUTED, stroke_width=1.6)
        axis_v = Line([0.0, -1.52, 0.0], [0.0, 1.52, 0.0], color=C.TEXT_MUTED, stroke_width=1.6)
        core = Dot(ORIGIN, radius=0.13, color=C.GOLD)

        orbit_nodes = VGroup(
            *[
                Dot(
                    [1.28 * math.cos(angle), 1.28 * math.sin(angle), 0.0],
                    radius=0.09,
                    color=C.TEAL if idx % 2 else C.GOLD,
                )
                for idx, angle in enumerate((0.0, math.pi * 0.5, math.pi, math.pi * 1.5))
            ]
        )
        orbit_ring = VGroup(outer_ring, orbit_nodes)
        visual = VGroup(axis_h, axis_v, inner_ring, accent_ring, orbit_ring, core)
        return visual, orbit_ring, accent_ring

    def build(self):
        plate = bg(
            BG_PHOTO_ASSET,
            darken=0.46,
            tint=0.34,
            scrims=(("top", 0.86, 0.40), ("bottom", 0.88, 0.46)),
        )
        grid = rtl_grid()
        header = grid.header_zone(
            EPISODE_TITLE,
            subtitle=INTRO_SUBTITLE_AR,
            title_size=SIZE.main_title,
            sub_size=SIZE.body,
            accent=C.GOLD,
            bg=C.BG,
        )
        visual, orbit_ring, accent_ring = self._build_orbital_visual()
        grid.place_in_body(visual, header_mob=header, gap=0.35)
        scene_group = Group(plate, header, visual)
        scene_group.plate = plate
        scene_group.header = header
        scene_group.visual = visual
        scene_group.orbit_ring = orbit_ring
        scene_group.accent_ring = accent_ring
        return scene_group

    def construct(self):
        scene_group = self.build()
        plate = scene_group.plate
        header = scene_group.header
        visual = scene_group.visual
        orbit_ring = scene_group.orbit_ring
        accent_ring = scene_group.accent_ring

        self.add(plate)
        self.play(
            pop_in(header, shift=UP * 0.16),
            GrowFromCenter(visual),
            run_time=0.8,
        )
        attach_fg_float(self, visual, amp=0.035, freq=1.4)
        attach_fg_pulse(
            self,
            accent_ring,
            base_opacity=ACCENT_RING_BASE_OPACITY,
            amp=ACCENT_RING_PULSE_AMP,
            freq=2.0,
        )
        rem = max(0.5, float(self.audio_duration) - 0.8)
        self.play(
            Rotate(orbit_ring, angle=0.32 * rem * PI / 2.0, rate_func=linear),
            run_time=rem,
        )


__all__ = [
    "ACCENT_RING_BASE_OPACITY",
    "ACCENT_RING_PULSE_AMP",
    "BG_PHOTO_ASSET",
    "EPISODE_SLUG",
    "EPISODE_TITLE",
    "INTRO_SUBTITLE_AR",
    "S01Intro",
]
'''


def _render_starter_shot_intro(
    slug: str,
    title: str,
    *,
    bg_photo: str = DEFAULT_STARTER_BG_PHOTO,
) -> str:
    """Return a ready-to-render starter ``chapters/shots01_intro.py`` built to studio visual standards."""
    del title  # Canonical Arabic title is sourced directly from episode_facts.EPISODE_FACTS.
    safe_slug = json.dumps(slug, ensure_ascii=False)
    safe_bg_photo = json.dumps(bg_photo, ensure_ascii=False)
    subtitle_ar = json.dumps("قراءة تحليلية هادئة مبنية على البيانات والوثائق الرسمية", ensure_ascii=False)
    header = f'''"""Chapter 1 starter shot for episode {safe_slug}.

Ready-to-render Manim scene discovered automatically by ``pipeline/build_video.py``
and audited by ``pipeline/qc_local.py --episode <slug>``.
"""
from __future__ import annotations

import math

from manim import (
    ORIGIN,
    PI,
    UP,
    Circle,
    Dot,
    Group,
    GrowFromCenter,
    Line,
    Rotate,
    VGroup,
    linear,
)

from components.arabic import pop_in
from components.cards import rtl_grid
from components.realmedia import bg
from components.shot_helpers import attach_fg_float, attach_fg_pulse
from components.sync import ShotScene
from components.tokens import C, SIZE, ui_color

try:
    from episode_facts import EPISODE_FACTS
except ImportError:
    from ..episode_facts import EPISODE_FACTS

EPISODE_SLUG = EPISODE_FACTS.episode_slug
EPISODE_TITLE = EPISODE_FACTS.episode_title_ar
INTRO_SUBTITLE_AR = {subtitle_ar}
BG_PHOTO_ASSET = {safe_bg_photo}
ACCENT_RING_BASE_OPACITY = 0.92
ACCENT_RING_PULSE_AMP = 0.08
'''
    return header + _EP_STARTER_SHOT_INTRO_CLASS_BODY


def _render_starter_chapter_drivers(slug: str) -> str:
    """Return a ready-to-render starter ``chapters/drivers.py`` module exposing ``Chapter01``."""
    safe_slug = json.dumps(slug, ensure_ascii=False)
    return f'''"""Chapter driver assembly for episode {safe_slug}.

Discovered automatically by ``pipeline.build_video.discover_episode_chapters()``
so ``python3 pipeline/build_video.py --episode <slug> --chapter 1 --draft`` works out of the box.
"""
from __future__ import annotations

from manim import PI, UP, GrowFromCenter, Rotate, linear

from components.arabic import pop_in
from components.shot_helpers import attach_fg_float, attach_fg_pulse
from components.sync import SyncedChapterScene

try:
    from .shots01_intro import (
        ACCENT_RING_BASE_OPACITY,
        ACCENT_RING_PULSE_AMP,
        EPISODE_SLUG,
        EPISODE_TITLE,
        S01Intro,
    )
except ImportError:
    from shots01_intro import (
        ACCENT_RING_BASE_OPACITY,
        ACCENT_RING_PULSE_AMP,
        EPISODE_SLUG,
        EPISODE_TITLE,
        S01Intro,
    )


class Chapter01(SyncedChapterScene):
    """Starter chapter assembling ``S01Intro`` as a full 4.0s animated shot."""

    audio_duration = 4.0

    def construct(self):
        shot = S01Intro()
        stack = shot.build()
        self.add(stack.plate)
        self.play(
            pop_in(stack.header, shift=UP * 0.18),
            GrowFromCenter(stack.visual),
            run_time=0.8,
        )
        attach_fg_float(self, stack.visual, amp=0.035, freq=1.4)
        attach_fg_pulse(
            self,
            stack.accent_ring,
            base_opacity=ACCENT_RING_BASE_OPACITY,
            amp=ACCENT_RING_PULSE_AMP,
            freq=2.0,
        )
        rem = max(0.5, float(self.audio_duration) - 1.05)
        self.play(
            Rotate(stack.orbit_ring, angle=0.32 * rem * PI / 2.0, rate_func=linear),
            run_time=rem,
        )
        self.wait(0.25)
        self.lint_frame()


__all__ = ["Chapter01", "EPISODE_SLUG", "EPISODE_TITLE", "S01Intro"]
'''


_STARTER_NARRATION_AR = "مرحبا بكم في هذه الحلقة التحليلية."
_STARTER_NARRATION_EN = "Welcome to this analytical episode."
_STARTER_SDH_AR = "[موسيقى تمهيدية]"
_STARTER_SDH_EN = "[SFX: Intro music]"


def _render_episode_config(slug: str, title: str) -> str:
    """Return a starter ``episode_config.py`` compatible with ``pipeline.episode.load_episode_config``."""
    stem = slug.replace("-", "_")
    safe_slug = json.dumps(slug, ensure_ascii=False)
    safe_stem = json.dumps(stem, ensure_ascii=False)
    safe_title = json.dumps(title, ensure_ascii=False)
    safe_en_title = json.dumps(_derive_localized_title_en(slug), ensure_ascii=False)
    safe_en_desc = json.dumps(f"Data-driven institutional analysis episode ({slug}).", ensure_ascii=False)
    safe_ar_nar = json.dumps(_STARTER_NARRATION_AR, ensure_ascii=False)
    safe_en_nar = json.dumps(_STARTER_NARRATION_EN, ensure_ascii=False)
    safe_ar_sdh = json.dumps(_STARTER_SDH_AR, ensure_ascii=False)
    safe_en_sdh = json.dumps(_STARTER_SDH_EN, ensure_ascii=False)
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
LOCALIZED_TITLE_EN = {safe_en_title}
LOCALIZED_DESCRIPTION_EN = {safe_en_desc}

CHAPTER_TITLES_EN: tuple[str, ...] = (
    "Intro",
)

CANONICAL_EN_BY_AR_KEY_PAIRS: tuple[tuple[str, str], ...] = (
    ({safe_ar_nar}, {safe_en_nar}),
    ({safe_ar_sdh}, {safe_en_sdh}),
)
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


def _render_metadata_seo(slug: str, title: str) -> str:
    """Return a clean, parameterized starter ``metadata_seo.md`` within all YouTube/Facebook limits."""
    title_en = _derive_localized_title_en(slug)
    return (
        f"# بيانات النشر وتحسين البحث — {slug}\n\n"
        "## 1. العنوان الرئيسي على يوتيوب\n\n"
        f"`{title}`\n\n"
        f"*(العنوان الإنجليزي المعتمد: `{title_en}`)*\n\n"
        "## 2. ملخص الحلقة\n\n"
        f"حلقة تحليلية مبنية على البيانات والوثائق الرسمية حول موضوع: {title}.\n\n"
        "## 3. وصف الحلقة على يوتيوب\n\n"
        f"{title}\n\n"
        "تحليل مؤسسي هادئ يعتمد على المصادر الرسمية والبيانات الموثقة لفهم السياق والنتائج العملية.\n\n"
        "الفصول الزمنية (YouTube Chapters)\n"
        "00:00 المقدمة\n\n"
        "المصادر الموثّقة\n"
        "- تضاف الروابط الرسمية المباشرة هنا بعد تثبيت نص الحلقة.\n\n"
        "---\n\n"
        "## 4. الوسوم المقترحة\n\n"
        "#العراق #تحليل_البيانات #الاقتصاد #الحوكمة\n\n"
        "---\n\n"
        "## 5. الكلمات المفتاحية\n\n"
        "YouTube Tags\n"
        "`تحليل بيانات, العراق, اقتصاد, حوكمة, قراءة مؤسسية`\n\n"
        "---\n\n"
        "## 6. منشور فيسبوك (16:9)\n\n"
        "عنوان منشور فيسبوك\n"
        f"`{title}`\n\n"
        "نص منشور فيسبوك المرافق:\n"
        f"{title} — عرض مرئي تحليلي بصيغة 16:9 مع ترجمة عربية كاملة ومصادر موثقة.\n"
    )


def _render_engagement_kit(slug: str, title: str) -> str:
    """Return a clean, parameterized starter ``engagement_kit.md`` with Facebook 1080p60 funnel guidance."""
    return (
        f"# دليل التفاعل المجتمعي — {slug}\n\n"
        f"العنوان المعتمد للحلقة: {title}\n\n"
        "## 1. Facebook 1080p60 Cross-Platform Funnel & Meta Business Suite\n\n"
        "- ارفع نسخة العرض الرئيسية 16:9 بصيغة Facebook 1080p60 كمسودة داخل Meta Business Suite.\n"
        f"- أرفق ملف الترجمة العربية `videos/{slug}/captions/captions.ar.srt` مع إشارات المؤثرات الصوتية.\n"
        "- استخدم روابط نظيفة خالية من معاملات التتبع عند الإحالة إلى نسخة يوتيوب 8K60.\n\n"
        "### التعليق الأول المثبّت على فيسبوك (Pinned First Comment)\n\n"
        "أهلا بكم في هذا التحليل. يمكنكم مشاهدة النسخة الكاملة بدقة 8K60 على يوتيوب عبر الرابط الرسمي للحلقة:\n"
        "`https://www.youtube.com/watch?v=<YOUTUBE_VIDEO_ID>`\n\n"
        "## 2. Pinned Community Follow-Up Prompts\n\n"
        "- ما الجانب العملي الأكثر أهمية برأيكم في هذا الموضوع؟\n"
        "- هل لديكم مؤشرات رسمية أو تجارب ميدانية تودون مناقشتها في التعليقات؟\n\n"
        "## 3. Viewer Satisfaction Survey\n\n"
        "- تقييم وضوح الرسوم البيانية وسلاسة الشرح (من 1 إلى 5).\n"
        "- تقييم كفاية المصادر الرسمية والأرقام المعروضة.\n\n"
        "## 4. Comment-Reply Playbook\n\n"
        "### Technical Questions\n"
        "- أجب بدقة مع الإشارة إلى المصدر الرسمي ورقم الفصل الزمني داخل الحلقة.\n\n"
        "### Skeptic & Data-Source Challenges\n"
        "- رحّب بالتدقيق، واذكر الوثيقة الرسمية وتاريخها مع توضيح حدود البيانات.\n\n"
        "### Appreciation Replies\n"
        "- اشكر المتابع بهدوء واطرح سؤالا مفتوحا يعزز النقاش البناء.\n\n"
        "### Next-Episode Suggestions\n"
        "- دوّن المقترحات في قائمة البحث التحريري دون إعطاء مواعيد نشر ثابتة مسبقا.\n"
    )


def _analytics_cadence_export_profiles() -> dict[str, dict[str, object]]:
    """Return canonical YouTube 8K60 and Facebook 1080p60 export profile specs for analytics_cadence.json."""
    tts_yt = {
        "source_model": "gemini-3.8-flash-tts",
        "ingest": "24 kHz 16-bit mono PCM WAV (zero lossy intermediate)",
        "resample": "48 kHz soxr precision=28 triangular dither (fallback filter_size=256)",
        "voice_chain": (
            "highpass=80Hz -> de-harsh/presence EQ -> deesser -> transparent acompressor "
            "-> -3.0 dBFS premix safety alimiter -> 2-pass EBU R128 loudnorm "
            "(-14.0 LUFS / -1.5 dBTP AAC headroom) -> -1.5 dBFS AAC peak alimiter"
        ),
        "delivery": "AAC-LC (-profile:a aac_low) 48 kHz stereo 384k",
    }
    common = {
        "aspect_ratio": "16:9", "fps": 60, "scan_type": "progressive", "entropy_coding": "cabac",
        "rate_control": "constrained_vbr", "supports_two_pass": True, "pix_fmt": "yuv420p",
        "closed_gop": True, "gop_seconds": 2, "gop_frames": 120,
        "color": "BT.709", "color_space": "bt709", "color_primaries": "bt709",
        "color_transfer": "bt709", "color_range": "tv", "faststart": True,
    }
    return {
        "youtube-8k60": {
            "platform": "YouTube", **common, "resolution": "7680x4320",
            "video_codec": "libx265", "video_tag": "hvc1", "video_profile": "main", "video_level": "6.2",
            "min_bitrate": "2M", "target_bitrate": "80M", "max_bitrate": "120M", "bufsize": "240M",
            "audio": "AAC-LC 48 kHz stereo 384k (-14 LUFS, <= -1.0 dBTP)", "tts_mastering": tts_yt,
        },
        "facebook-1080p60": {
            "platform": "Facebook", **common, "resolution": "1920x1080",
            "video_codec": "libx264", "video_tag": "avc1", "video_profile": "high", "video_level": "4.2",
            "min_bitrate": "0.5M", "target_bitrate": "10M", "max_bitrate": "12M", "bufsize": "20M",
            "audio": "AAC-LC 48 kHz stereo 256k (-14 LUFS, <= -1.0 dBTP)",
            "tts_mastering": {**tts_yt, "delivery": "AAC-LC (-profile:a aac_low) 48 kHz stereo 256k"},
        },
    }


def _analytics_cadence_checklists(
    slug: str,
    *,
    closing_duration_s: float = _STARTER_CHAPTER_DURATION_S,
) -> tuple[dict[str, object], dict[str, object]]:
    """Return YouTube 8K60 and Facebook 1080p60 pre-upload checklist blocks."""
    end_screen_window_s = derive_end_screen_window_seconds(closing_duration_s)
    yt_checklist: dict[str, object] = {
        "initial_visibility": "Private",
        "required_steps": [
            {"step_id": "upload_private", "description": "Upload the finalized 8K60 H.265 Main ITU-R BT.709 SDR master as Private ahead of the 16:00 Asia/Baghdad slot."},
            {"step_id": "verify_sdr_4320p60", "description": "Open Stats for Nerds on the Private watch page and confirm 4320p60 (7680x4320@60) SDR BT.709 playback with AV1 or vp09 allocation."},
            {"step_id": "verify_audio_loudness", "description": "Confirm Stats for Nerds Content Loudness is aligned to -14 LUFS / <= -1.0 dBTP with zero clipping."},
            {"step_id": "verify_captions_and_chapters", "description": "Verify Arabic (ar) and English (en) caption tracks sync cleanly and chapter timestamps resolve."},
            {"step_id": "configure_youtube_end_screen", "description": f"Configure the YouTube Studio end screen (final {end_screen_window_s}s inside the closing shot): 1 Best-for-viewer/follow-up video element + 1 subscribe element inside safe margins, and confirm containsSyntheticMedia disclosure."},
        ],
        "youtube_end_screen": {
            "enabled": True, "window_seconds_before_end": end_screen_window_s, "avoid_caption_overlap": True,
            "elements": [
                {"type": "video", "mode": "best_for_viewer", "position": "bottom_left"},
                {"type": "subscribe", "channel_handle": "@alfarqadiiraq", "position": "bottom_right"},
            ],
        },
        "synthetic_media_disclosure": {
            "containsSyntheticMedia": True,
            "rationale": "Narration synthesized with Gemini 3.8 Flash TTS; embedded C2PA metadata remains forbidden (c2pa_policy='forbid').",
        },
        "automated_pre_upload_gate": "python3 pipeline/localization_and_publish.py --verify-master <master_video_path> --profile youtube-8k60",
    }
    fb_checklist: dict[str, object] = {
        "platform": "Facebook", "aspect_ratio": "16:9", "export_profile": "facebook-1080p60", "initial_visibility": "Draft",
        "required_steps": [
            {"step_id": "verify_facebook_1080p60_master", "description": "Run --verify-master <facebook_video_path> --profile facebook-1080p60 to verify 1920x1080@60fps H.264 High@L4.2 BT.709 SDR and -14 LUFS audio."},
            {"step_id": "upload_draft_with_captions", "description": f"Upload the 16:9 1080p60 master as a Draft in Meta Business Suite, attach videos/{slug}/captions/captions.ar.srt, and select the approved 16:9 thumbnail."},
            {"step_id": "publish_and_pin_comment", "description": "Publish at 16:00 Asia/Baghdad (Tuesday or Saturday) and pin the first comment with the clean tracking-free YouTube watch URL placeholder (https://www.youtube.com/watch?v=<YOUTUBE_VIDEO_ID>)."},
        ],
        "automated_pre_upload_gate": "python3 pipeline/localization_and_publish.py --verify-master <facebook_video_path> --profile facebook-1080p60",
    }
    return yt_checklist, fb_checklist


def _analytics_cadence_iteration_schema() -> dict[str, object]:
    """Return the 48h/7d single-variable analytics iteration schema."""
    def _m(label: str, floor: float, target: float, action: str) -> dict[str, object]:
        return {"label": label, "unit": "percent", "floor_threshold": floor, "target_threshold": target, "single_variable_action_if_below_floor": action}

    return {
        "policy": {
            "single_variable_rule": "Change strictly ONE variable per subsequent episode so cause and effect remain measurable.",
            "editorial_guardrail": "Never cut substantive facts, sources, or caveats to chase short-term metrics.",
        },
        "review_windows": {
            "48h": {
                "window_hours": 48, "purpose": "Early packaging (CTR), 0:30 intro retention, and initial APV signal.",
                "metrics": {
                    "ctr": _m("Click-Through Rate (CTR)", 4.5, 6.5, "Keep the approved thumbnail locked and test only a clearer Arabic title phrasing."),
                    "retention_0_30": _m("0:30 Intro Retention", 60.0, 75.0, "Tighten the opening 0-15s visual-to-question pacing in the next episode."),
                    "apv": _m("Average Percentage Viewed (APV)", 26.0, 45.0, "Add a clearer visual transition at the steepest mid-video drop-off point in the next episode."),
                },
            },
            "7d": {
                "window_hours": 168, "purpose": "Sustained browse/suggested performance and long-form APV durability.",
                "metrics": {
                    "ctr": _m("7-Day Browse & Suggested CTR", 4.0, 6.0, "Iterate strictly on search-intent clarity in the next episode title."),
                    "retention_0_30": _m("7-Day 0:30 Intro Retention", 60.0, 75.0, "Provide earlier visual context in seconds 5-15 of the next episode."),
                    "apv": _m("7-Day Average Percentage Viewed (APV)", 26.0, 45.0, "Upgrade visual pacing in the single lowest-retention chapter template on the next episode."),
                },
            },
        },
    }


def _render_analytics_cadence(slug: str) -> str:
    """Return a clean, parameterized starter ``analytics_cadence.json`` for main 16:9 long-form video only."""
    yt_checklist, fb_checklist = _analytics_cadence_checklists(slug)
    payload = {
        "schema_version": "1.0.0",
        "platform_brand": "Alfarqadi Aliraqi",
        "handle": "@alfarqadiiraq",
        "timezone": "Asia/Baghdad",
        "episode_id": slug,
        "publishing_cadence": {
            "long_form": {
                "days": ["Tuesday", "Saturday"],
                "publish_time_local": "16:00",
                "timezone": "Asia/Baghdad",
                "format": "16:9 Main Long-Form Video — YouTube 8K60 SDR BT.709 & Facebook 1080p60 SDR BT.709",
                "export_profiles": _analytics_cadence_export_profiles(),
            }
        },
        "private_upload_8k60_checklist": yt_checklist,
        "facebook_1080p60_publish_checklist": fb_checklist,
        "analytics_iteration_schema": _analytics_cadence_iteration_schema(),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _render_starter_script() -> str:
    """Return the canonical starter ``script.txt`` synchronized with ``script_segments.json``."""
    return f"{_STARTER_NARRATION_AR}\n"


def _render_script_segments(slug: str) -> str:
    """Return a starter ``script_segments.json`` sized to ``Chapter01.audio_duration`` (4.0s)."""
    payload = {
        "schema_version": 1,
        "episode_slug": slug,
        "source_language": "ar-IQ",
        "target_language": "en",
        "timeline_duration_s": 4.0,
        "gap_s": 0.1,
        "segments": [
            {
                "segment_id": "seg_0001",
                "kind": "narration",
                "chapter": 1,
                "paragraph": 1,
                "ar": _STARTER_NARRATION_AR,
                "en": _STARTER_NARRATION_EN,
            },
            {"segment_id": "sdh_01", "kind": "sdh", "chapter": 1, "duration_s": 1.1, "ar": _STARTER_SDH_AR, "en": _STARTER_SDH_EN},
        ],
    }
    return json.dumps(payload, ensure_ascii=False, indent=2) + "\n"


def _build_scaffold_localization_manifest(
    validated_name: str,
    root_dir: Path,
    *,
    clean_title: str,
) -> dict[str, object]:
    slug_title = " ".join(part.capitalize() for part in re.split(r"[-_]+", validated_name) if part)
    ep_cfg = load_episode_config(validated_name, repo_root=root_dir, required=False)
    localized_title = str(getattr(ep_cfg, "LOCALIZED_TITLE_EN", f"Analytical Episode: {slug_title}"))
    base_desc_en = str(getattr(ep_cfg, "LOCALIZED_DESCRIPTION_EN", f"Data-driven institutional analysis episode ({validated_name})."))
    chapters = [{"index": 1, "timestamp": "00:00", "start_seconds": 0, "title_ar": "المقدمة", "title_en": "Intro"}]
    chapters_en = [{"index": 1, "timestamp": "00:00", "start_seconds": 0, "title": "Intro"}]
    chapters_en_text = "00:00 Intro"
    return {
        "schema_version": "1.0.0",
        "episode_slug": validated_name,
        "episode_id": validated_name,
        "channel": "Alfarqadi Aliraqi",
        "handle": "@alfarqadiiraq",
        "source_language": "ar-IQ",
        "target_language": "en",
        "master_locked": True,
        "containsSyntheticMedia": True,
        "synthetic_media_disclosure": {
            "containsSyntheticMedia": True,
            "rationale": "Arabic narration synthesized with Gemini 3.8 Flash TTS; embedded C2PA provenance metadata remains forbidden (c2pa_policy='forbid').",
            "c2pa_policy": "forbid",
        },
        "youtube_end_screen": {
            "enabled": True,
            "window_seconds_before_end": derive_end_screen_window_seconds(_STARTER_CHAPTER_DURATION_S),
            "elements": [
                {"type": "video", "mode": "best_for_viewer", "position": "bottom_left"},
                {"type": "subscribe", "channel_handle": "@alfarqadiiraq", "position": "bottom_right"},
            ],
            "avoid_caption_overlap": True,
        },
        "primary_title_ar": clean_title,
        "localized_title": localized_title,
        "localized_description": f"{base_desc_en}\n\nChapters\n{chapters_en_text}",
        "chapters": chapters,
        "chapters_en": chapters_en,
        "chapters_en_text": chapters_en_text,
        "captions_sync": {
            "ok": True,
            "ar_cue_count": 2,
            "en_cue_count": 2,
            "first_timestamp": "00:00:00,000",
            "last_timestamp": "00:00:04,000",
            "exact_timing_match": True,
            "errors": [],
        },
        "caption_tracks": {
            "ar_srt": "captions/captions.ar.srt",
            "ar_vtt": "captions/captions.ar.vtt",
            "ar_ttml": "captions/captions.ar.ttml",
            "ar_vtt_headers": ["WEBVTT", "Kind: captions", "Language: ar"],
            "en_srt": "captions/captions.en.srt",
            "en_vtt": "captions/captions.en.vtt",
            "en_ttml": "captions/captions.en.ttml",
            "en_vtt_headers": ["WEBVTT", "Kind: captions", "Language: en"],
            "cue_count": 2,
        },
        "mla_audio_spec": {
            "delivery_mode": "standalone_youtube_studio_mla",
            "codec": "aac",
            "audio_profile": "aac_low",
            "container": "m4a",
            "sample_rate_hz": 48000,
            "channels": 2,
            "channel_layout": "stereo",
            "audio_bitrate": "256k",
            "loudness_target_lufs": -14.0,
            "true_peak_max_dbtp": -1.0,
            "two_pass_loudnorm": True,
            "cli_command": f"python3 pipeline/audio_master.py --export-mla --dub-lang en --voice <dub.wav> --out videos/{validated_name}/mla_audio_en.m4a",
        },
        "dubbing_me_stem_spec": {
            "sample_rate_hz": 48000,
            "resampler": "aresample=48000:resampler=soxr:precision=28:dither_method=triangular",
            "bit_depth": 24,
            "channels": 2,
            "channel_layout": "stereo",
            "container_format": "WAV (PCM_S24LE)",
            "loudness_target_lufs": -14.0,
            "loudness_tolerance_lu": 1.0,
            "true_peak_max_dbtp": -1.0,
            "stems": [
                {"stem_id": "dialogue_ar_iq", "role": "Locked Iraqi Arabic master narration (dry mono-centered in 48 kHz stereo bus)", "sample_rate_hz": 48000, "target_lufs": -14.0},
                {"stem_id": "me_stem_48khz", "role": "Full Music & Effects (M&E) minus dialogue for multi-language YouTube Audio Track dubbing", "sample_rate_hz": 48000, "ducking_headroom_db": WCAG_BG_HEADROOM_DB},
                {"stem_id": "sfx_bus_48khz", "role": "Procedural institutional SFX bus (transition, hero_pop, counter_tick, alert, stinger) synced to master timecode", "sample_rate_hz": 48000, "gain_bounds_db": list(DUBBING_SFX_GAIN_BOUNDS_DB)},
                {"stem_id": "dub_en_guide", "role": f"English dubbing reference track timed strictly to videos/{validated_name}/captions/captions.en.srt boundaries", "sample_rate_hz": 48000, "target_lufs": -14.0},
            ],
            "editorial_rules": [
                "Dubbing and localization begin strictly after the Arabic master video and audio are locked.",
                "No dubbed track or translated subtitle may alter any figure, date, source attribution, or caveat.",
                "All dubbed stems must match the exact 48 kHz master duration and frame grid (60 fps) with zero drift.",
            ],
        },
    }


def _compile_scaffold_captions(
    dest: Path,
    validated_name: str,
    root_dir: Path,
    *,
    clean_title: str,
    force: bool,
) -> None:
    """Compile starter bilingual AR/EN SRT, WebVTT, TTML 1.0, and localization_manifest.json."""
    captions_dir = dest / "captions"
    ar_srt, ar_vtt, ar_ttml = captions_dir / "captions.ar.srt", captions_dir / "captions.ar.vtt", captions_dir / "captions.ar.ttml"
    en_srt, en_vtt, en_ttml = captions_dir / "captions.en.srt", captions_dir / "captions.en.vtt", captions_dir / "captions.en.ttml"
    manifest_path = dest / "localization_manifest.json"
    required_compiled = (ar_srt, ar_vtt, ar_ttml, en_srt, en_vtt, en_ttml, manifest_path)
    if not force and all(p.is_file() for p in required_compiled):
        return

    ar_cues = [
        SubtitleCue(1, "00:00:00,000", "00:00:02,800", wrap_simple_rtl_marks(_STARTER_NARRATION_AR)),
        SubtitleCue(2, "00:00:02,900", "00:00:04,000", wrap_simple_rtl_marks(_STARTER_SDH_AR)),
    ]
    en_cues = [
        SubtitleCue(1, "00:00:00,000", "00:00:02,800", _STARTER_NARRATION_EN),
        SubtitleCue(2, "00:00:02,900", "00:00:04,000", _STARTER_SDH_EN),
    ]
    ar_ttml_rows = [
        {"start": 0.0, "end": 2.8, "lines": [wrap_simple_rtl_marks(_STARTER_NARRATION_AR)]},
        {"start": 2.9, "end": 4.0, "lines": [wrap_simple_rtl_marks(_STARTER_SDH_AR)]},
    ]
    en_ttml_rows = [
        {"start": 0.0, "end": 2.8, "lines": [_STARTER_NARRATION_EN]},
        {"start": 2.9, "end": 4.0, "lines": [_STARTER_SDH_EN]},
    ]
    atomic_write_text(ar_srt, format_srt(ar_cues), encoding="utf-8")
    atomic_write_text(ar_vtt, format_vtt(ar_cues, language="ar", kind="captions"), encoding="utf-8")
    write_ttml(ar_ttml_rows, ar_ttml, language="ar", direction="rtl", apply_rtl=True)
    atomic_write_text(en_srt, format_srt(en_cues), encoding="utf-8")
    atomic_write_text(en_vtt, format_vtt(en_cues, language="en", kind="captions"), encoding="utf-8")
    write_ttml(en_ttml_rows, en_ttml, language="en", direction="ltr", apply_rtl=False)

    manifest = _build_scaffold_localization_manifest(validated_name, root_dir, clean_title=clean_title)
    atomic_write_text(manifest_path, json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def scaffold_project(
    dest_dir: str | Path,
    *,
    title: str | None = None,
    name: str | None = None,
    base_dir: str | Path | None = None,
    force: bool = False,
    in_videos: bool = False,
    repo_root: Path | None = None,
    bg_photo: str | Path | None = None,
) -> Path:
    """Create a ready-to-render episode workspace under ``videos/<slug>/``."""
    root_dir = (repo_root or REPO_ROOT).resolve()
    target_dir = resolve_episode_dest(dest_dir, in_videos=in_videos, repo_root=root_dir)
    dest = _validate_dest(target_dir, base_dir=base_dir)
    validated_name = _validate_slug(name) if name is not None else (
        _validate_slug(str(dest_dir)) if in_videos else _validate_slug(dest.name)
    )
    clean_bg_photo = _normalize_bg_photo_asset(bg_photo, repo_root=root_dir)
    clean_title = " ".join((title or "حلقة جديدة بالقالب المؤسسي").splitlines()).strip()
    if "\u063a\u0648\u063a\u0644" in clean_title:
        raise ValueError("Episode title must use 'كوكل' (never 'غوغل').")

    title_policy_hits = scan_editorial_policy_text(clean_title, location="episode title")
    if title_policy_hits:
        raise ValueError(title_policy_hits[0])

    if dest.exists():
        if not dest.is_dir():
            raise FileExistsError(f"Destination exists and is not a directory: {dest}")
        if any(dest.iterdir()) and not force:
            raise FileExistsError(f"Destination directory is not empty: {dest} (pass --force to overwrite)")

    dest.mkdir(parents=True, exist_ok=True)
    for work_dir in _CANONICAL_WORK_DIRS:
        target = dest / work_dir
        target.mkdir(parents=True, exist_ok=True)
        gitkeep = target / ".gitkeep"
        if not gitkeep.exists():
            atomic_write_text(gitkeep, "", encoding="utf-8")

    chapters_dir = dest / "chapters"
    starter_files = {
        dest / "episode.json": _render_episode_json(validated_name, clean_title, bg_photo=clean_bg_photo),
        chapters_dir / "shots01_intro.py": _render_starter_shot_intro(
            validated_name, clean_title, bg_photo=clean_bg_photo,
        ),
        chapters_dir / "drivers.py": _render_starter_chapter_drivers(validated_name),
        dest / "episode_config.py": _render_episode_config(validated_name, clean_title),
        dest / "episode_facts.py": _render_episode_facts(validated_name, clean_title),
        dest / "script.txt": _render_starter_script(),
        dest / "metadata_seo.md": _render_metadata_seo(validated_name, clean_title),
        dest / "engagement_kit.md": _render_engagement_kit(validated_name, clean_title),
        dest / "analytics_cadence.json": _render_analytics_cadence(validated_name),
        dest / "script_segments.json": _render_script_segments(validated_name),
    }
    for path, content in starter_files.items():
        if not path.exists() or force:
            atomic_write_text(path, content, encoding="utf-8")

    _compile_scaffold_captions(dest, validated_name, root_dir, clean_title=clean_title, force=force)
    return dest


def new_episode_main(argv: list[str] | None = None) -> int:
    """CLI entrypoint supporting ``python -m pipeline.episode new <slug>`` and ``manim-new-episode <slug>``."""
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    subcommand_new = bool(raw_argv and raw_argv[0] == "new")
    if subcommand_new:
        raw_argv = raw_argv[1:]

    parser = argparse.ArgumentParser(description="Scaffold a ready-to-render Manim studio episode workspace.")
    parser.add_argument("dest_dir", help="Episode slug (under videos/<slug>/) or destination directory.")
    parser.add_argument("--title", default=None, help="Episode title (applied to episode.json & script.txt).")
    parser.add_argument("--name", default=None, help="Explicit episode slug override.")
    parser.add_argument(
        "--bg-photo",
        default=None,
        help="Photographic background plate path under assets/real/ for S01Intro.",
    )
    parser.add_argument(
        "--base-dir",
        default=None,
        help="Optional base directory containment boundary; rejects any destination escaping it.",
    )
    parser.add_argument("--repo-root", default=None, help="Optional repository root override (default: detected repo root).")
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
            bg_photo=args.bg_photo,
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
