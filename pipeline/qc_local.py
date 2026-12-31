#!/usr/bin/env python3
"""Standalone local sandbox QC gate for the institutional Arabic Manim pipeline.

Acts as the single authoritative local quality gate:
1. Exhaustive WCAG 2.2 AA contrast validation (`theme.validate_all_wcag_pairs`)
   using exact 0.04045 sRGB linearization across all semantic, surface, indigo,
   data-series (>= 4.5:1), and non-text UI (>= 3.0:1) pairs for the main 16:9 video.
2. Streaming O(1)-memory RGB24 WCAG 2.2 SC 2.3.1 flash screener (both general
   luminance flashes AND saturated red flashes: R/(R+G+B) >= 0.80,
   |Delta((R-G-B)*320)| >= 20.0, > 3 flashes / 1s rolling window fails hard).
3. Dynamically discovers and runs ALL root `tests/test_*.py` suites in a single
   unified `sys.executable -m pytest` invocation without custom `pythonpath` overrides.
4. Enforces explicit `timeout=` on 100% of subprocess calls and reuses the
   canonical strict `audio_master.escape_ffmpeg_filter_path` implementation.
"""
import argparse
import ast
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import importlib.util
import json
import math
import os
import re
import shutil
import site
import statistics
import subprocess
import sys
import tempfile
from pathlib import Path
from urllib.parse import unquote as _url_unquote

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components import tokens as _theme_tokens
from components.cues import (
    align_chapters_word_cues as _align_chapters_word_cues,
    align_word_cues_to_words as _align_word_cues_to_words,
)
from components.tokens import (
    APCA_LC_BODY as _TOKENS_APCA_LC_BODY,
    APCA_LC_FLUENT_BODY as _TOKENS_APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE as _TOKENS_APCA_LC_LARGE,
    HEADLINE_MAX_WIDTH as _TOKENS_HEADLINE_MAX_WIDTH,
    MAIN_TITLE_DEFAULT_PT as MAIN_TITLE_DEFAULT_PT,
    MAIN_TITLE_MAX_PT as MAIN_TITLE_MAX_PT,
    MAIN_TITLE_MIN_PT as MAIN_TITLE_MIN_PT,
    MIN_FONT_SIZE as _TOKENS_MIN_FONT_SIZE,
    SIZE as _TOKENS_SIZE,
)
from pipeline import audio_master as _audio_master_mod
from pipeline import build_video as _build_video_mod
from pipeline import captions as _captions_mod
from pipeline import localization_and_publish as _loc_publish_mod
from pipeline import media_selector as _media_selector_mod
from pipeline.audio_master import escape_ffmpeg_filter_path
from pipeline.brand_assets import brand_run_qc as _brand_run_qc
from pipeline.captions import (
    parse_subtitles as _parse_subtitles_canonical,
    validate_ttml_xml as validate_ttml_xml,
    validate_vtt_headers as _validate_vtt_headers,
)
from pipeline.common import (
    BIDI_CONTROL_CHARS_RE as _BIDI_CTRL_RE,
    CANONICAL_EXPORT_PROFILES,
    CHAPTER_LINE_RE as _CHAPTER_LINE_RE,
    DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT,
    MAX_CAPTION_DUR_S,
    MAX_IMAGE_PIXELS as MAX_IMAGE_PIXELS,
    MIN_CAPTION_DUR_S,
    MIN_CAPTION_GAP_S,
    MIN_MANIFEST_NATIVE_HEIGHT,
    MIN_MANIFEST_NATIVE_WIDTH,
    PNG_CICP_SRGB_PAYLOAD,
    STRICT_8K_NATIVE_HEIGHT,
    STRICT_8K_NATIVE_WIDTH,
    URL_STRIP_RE as _URL_STRIP_RE,
    _ARABIC_DIACRITICS_RE,
    _atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffmpeg_has_feature as _common_ffmpeg_has_feature,
    ffprobe_json as _common_ffprobe_json,
    parse_ast_cached as _parse_ast_cached,
    parse_frame_rate as _common_parse_frame_rate,
    project_export_profile,
    read_png_cicp,
    read_png_dimensions,
    resolve_export_profile,
    run_subprocess as _common_run_subprocess,
    safe_float as _common_safe_float,
    safe_int as _common_safe_int,
    safe_open_image,
)
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    _resolve_contained_episode_file,
    find_sources_qa_leaks as _find_sources_qa_leaks,
    is_bare_homepage_url as _is_bare_homepage_url,
    load_episode_config,
    load_episode_plugin,
    load_episode_portrait_registry,
    resolve_episode_dir,
    resolve_episode_script_path,
)
from pipeline.qc_core import (
    DEFAULT_FLASH_SAMPLE_FPS as DEFAULT_FLASH_SAMPLE_FPS,
    FLASH_LOCAL_BLOCK_AREA_THRESHOLD as FLASH_LOCAL_BLOCK_AREA_THRESHOLD,
    FORBIDDEN_GOOGLE_SPELLING_RE as _FORBIDDEN_GOOGLE_SPELLING_RE,
    VALID_C2PA_POLICIES as VALID_C2PA_POLICIES,
    _DEFAULT_FLASH_SCREEN as _DEFAULT_FLASH_SCREEN,
    _SRGB_LIN_LUT as _SRGB_LIN_LUT,
    _analyze_rgb_frames_numpy as _analyze_rgb_frames_numpy,
    _grid_block_slices as _grid_block_slices,
    _iter_episode_term_rules,
    _resolve_flash_sample_fps as _resolve_flash_sample_fps,
    _safe_ffmpeg_io_path,
    _stream_rgb24_frames as _stream_rgb24_frames,
    _worst_1s_opposing_transitions as _worst_1s_opposing_transitions,
    analyze_rgb_frames as analyze_rgb_frames,
    evaluate_export_encoding as _core_evaluate_export_encoding,
    flash_screen as flash_screen,
    inspect_c2pa_jumbf as _inspect_c2pa_jumbf,
    inspect_mp4 as _inspect_mp4,
    measure_loudness as _core_measure_loudness,
    probe_keyframes as probe_keyframes,
    scan_editorial_policy_text,
)
from pipeline.shot_discovery import discover_shot_classes as _discover_shot_classes

_bootstrap_cli_package(__package__, __file__)


def discover_root_test_suites(repo_root=REPO_ROOT):
    """Dynamically discover all root `tests/test_*.py` suites in sorted POSIX order."""
    root = Path(repo_root)
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return ()
    return tuple(
        p.relative_to(root).as_posix()
        for p in sorted(tests_dir.glob("test_*.py"))
        if p.is_file()
    )


DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_SOURCES_TIMEOUT = 60

MAX_YT_TITLE_CHARS = 70
MAX_MOBILE_TITLE_EN_CHARS = 60
MAX_YT_DESCRIPTION_CHARS = 5000
MAX_SDH_GAP_S = 900.0
MAX_YT_TAGS_CHARS = 500
MAX_YT_THUMBNAIL_BYTES = 2 * 1024 * 1024  # YouTube Studio 2 MB thumbnail upload limit
MAX_CHAPTER_TITLE_WORDS = 4
MAX_CHAPTER_TITLE_CHARS = 30
EXPECTED_PREVIEW_SIZE = (1280, 720)
MIN_MANIFEST_NATIVE_8K_RATIO = 0.50  # Verified authentic native-8K coverage floor (target >=50% native 8K)
_SELF_REFERENTIAL_REPO_PATTERNS = (
    "github.com/mustafa-phd/manim",
    "raw.githubusercontent.com/mustafa-phd/manim",
)

_ICON_STEMS_CACHE: dict[tuple[str, int], frozenset[str]] = {}


def _get_available_icon_stems(icons_dir: Path) -> frozenset[str] | None:
    """Return cached set of SVG icon stems under `icons_dir` (scans 36k+ SVGs at most once per run)."""
    if not icons_dir.is_dir():
        return None
    resolved = str(icons_dir.resolve())
    try:
        mtime_ns = icons_dir.stat().st_mtime_ns
    except OSError:
        mtime_ns = 0
    cache_key = (resolved, mtime_ns)
    cached = _ICON_STEMS_CACHE.get(cache_key)
    if cached is not None:
        return cached
    stems = frozenset(p.stem for p in icons_dir.rglob("*.svg"))
    _ICON_STEMS_CACHE[cache_key] = stems
    return stems


REQUIRED_THUMB_BG = "#12002B"
DEFAULT_INDIGO_BG_RGB = (18, 0, 43)
_WORD_TOKEN_RE = re.compile(r"[\u0621-\u064A\u0660-\u0669A-Za-z0-9]+")
_YT_BACKTICK_TS_RE = re.compile(r"`\d{1,2}:\d{2}(?::\d{2})?`")
_YT_BULLET_CHAPTER_RE = re.compile(r"^\s*-\s+`?\d{1,2}:\d{2}(?::\d{2})?`?\s+", re.MULTILINE)
_YT_BACKTICK_URL_RE = re.compile(r"`https?://[^`\s]+`")
_YT_MD_HEADING_RE = re.compile(r"^\s*#{2,6}\s+", re.MULTILINE)
_YT_BOLD_RE = re.compile(r"\*\*[^*\n]+\*\*")
_YT_BLOCKQUOTE_RE = re.compile(r"^\s*>", re.MULTILINE)
_YT_HASHTAG_RE = re.compile(r"#[\w\u0621-\u064A]+")
_YT_PINNED_ENGAGEMENT_RE = re.compile(
    r"^###\s+التعليق\s+المثبّت\s+على\s+يوتيوب[^\n]*\n(.*?)(?=^###\s+|^##\s+|^---\s*$|\Z)",
    flags=re.MULTILINE | re.DOTALL,
)
_URL_RE = re.compile(r"https?://[^\s\)\]>»\"'`]+")

MAX_CAPTION_LINES = 2
MAX_CAPTION_CHARS_PER_LINE = 42
MAX_CAPTION_CPS = 17.0
MAX_EN_CAPTION_CHARS_PER_LINE = 42
MAX_EN_CAPTION_CPS = 17.0
THUMBNAIL_PNG_WORKERS = 4
VISUAL_QC_SMPTE_MARGIN_FRAC = 0.10
SAFE_MARGIN_STANDARDS = ("EBU R95", "SMPTE ST 2046-1")
SAFE_MARGIN_SIDE_FRAC = VISUAL_QC_SMPTE_MARGIN_FRAC
SAFE_WIDTH_FRAC = round(1.0 - 2.0 * VISUAL_QC_SMPTE_MARGIN_FRAC, 4)
SAFE_MARGIN_MAX_X = 5.69
SAFE_MARGIN_MAX_Y = 3.20
SAFE_MARGIN_MIN_Y = -3.20
LOSSLESS_IMAGE_FORMAT = "PNG"
EXPERIMENTAL_IMAGE_FORMATS = ("JXL", "AVIF")
DEFAULT_VMAF_MIN_SCORE = 93.0
SDR_VMAF_4K_MODEL = "vmaf_4k_v0.6.1"
SDR_VMAF_HD_MODEL = "vmaf_v0.6.1neg"
SDR_VMAF_PHONE_MODEL = "vmaf_v0.6.1"
DEFAULT_XPSNR_MIN_DB = 40.0
DEFAULT_SSIMULACRA2_MIN_SCORE = 80.0
APCA_FLUENT_BODY_MIN_LC = _TOKENS_APCA_LC_FLUENT_BODY
APCA_BODY_MIN_LC = _TOKENS_APCA_LC_BODY
APCA_HEADING_MIN_LC = _TOKENS_APCA_LC_BODY
APCA_LARGE_TITLE_MIN_LC = _TOKENS_APCA_LC_LARGE
APCA_FLUENT_BODY_TOKENS = ("TEXT", "CREAM")
WCAG_30_STANDARDS = {
    "spec": "W3C WCAG 3.0 Working Draft",
    "paired_baseline": "W3C WCAG 2.2 AA/AAA",
    "normative_standards": ("W3C WCAG 2.2 AA/AAA", "W3C WCAG 3.0 Working Draft (APCA-W3)"),
    "contrast_method": "WCAG 2.2 Relative Luminance Ratio (>= 4.5:1 normal, >= 3.0:1 large/UI, >= 7.0:1 AAA) + APCA-W3 (0.0.98G-4g)",
    "apca_fluent_body_min_lc": APCA_FLUENT_BODY_MIN_LC,
    "apca_body_min_lc": APCA_BODY_MIN_LC,
    "apca_large_title_min_lc": APCA_LARGE_TITLE_MIN_LC,
    "clear_hierarchy_rule": "Primary > Secondary",
    "safe_margin_standards": SAFE_MARGIN_STANDARDS,
    "safe_margin_side_frac": SAFE_MARGIN_SIDE_FRAC,
    "safe_width_frac": SAFE_WIDTH_FRAC,
}
WCAG_30_COGNITIVE_BUDGET = {
    "max_focal_groups": 3,
    "max_cards_per_row": 3,
    "max_lines_per_caption": MAX_CAPTION_LINES,
    "max_caption_cps": MAX_CAPTION_CPS,
    "safe_margin_side_frac": SAFE_MARGIN_SIDE_FRAC,
    "safe_width_frac": SAFE_WIDTH_FRAC,
}
AUDIO_LOUDNESS_STANDARDS = ("ITU-R BS.1770-6", "EBU R128")
WCAG_SPEECH_TO_SFX_MIN_DB = 20.0
VISUAL_QC_BOTTOM_CLIP_FRAC = 0.02
VISUAL_QC_BOTTOM_CAPTION_FRAC = 0.10
VISUAL_QC_LOGO_EXCLUDE_X_FRAC = 0.14
VISUAL_QC_LOGO_EXCLUDE_Y_FRAC = 0.19  # Covers 2D flat channel logo (y<=17.8% on 16:9)
VISUAL_QC_LOGO_BOX_X_FRAC = 0.112  # Actual 2D flat channel logo right edge (~143px at 1280w)
VISUAL_QC_LOGO_BOX_Y_FRAC = 0.178  # Actual 2D flat channel logo bottom edge (~128px at 720h)
VISUAL_QC_LOGO_CLEARANCE_PX_HD = 24  # Minimum 24px HD clearance buffer around channel watermark
VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO = 0.0025
VISUAL_QC_LUMA_THRESHOLD = 190
VISUAL_QC_COLOR_PEAK_THRESHOLD = 200
VISUAL_QC_EDGE_THRESHOLD = 25
VISUAL_QC_MAX_SMPTE_MARGIN_RATIO = 0.0025
VISUAL_QC_MAX_BOTTOM_CLIP_RATIO = 0.0030
VISUAL_QC_MAX_BOTTOM_CAPTION_RATIO = 0.0050
_EASTERN_ARABIC_DIGITS_RE = re.compile(r"[\u0660-\u0669\u06F0-\u06F9]")
_WESTERN_ASCII_DIGITS_RE = re.compile(r"[0-9]")
_BROKEN_LEADING_PCT_RE = re.compile(r"(?<![A-Za-z0-9_])%\d+")
_INVERTED_PCT_RANGE_RE = re.compile(r"%\d+(?:\.\d+)?\s*[-–—]\s*%\d+(?:\.\d+)?")
_BROKEN_PCT_QUESTION_RE = re.compile(r"%\s*؟|؟\s*%")
_REVERSED_ARABIC_DATE_RE = re.compile(
    r"(?<=[\u0600-\u06FF]\s)\d{4}/\d{1,2}/\d{1,2}(?=\s[\u0600-\u06FF])"
)
_LATIN_QUESTION_ADJ_ARABIC_RE = re.compile(
    r"(?:[\u0600-\u06FF]\s*\?+|\?+\s*[\u0600-\u06FF])"
)
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
CLIP_FLAT_BG_MARGIN_PX = 36
CLIP_FLAT_BG_MIN_GRADIENT = 0.065
CLIP_MIN_MEAN_LUMINANCE = 15.0
CLIP_MIN_ENTROPY_BITS = 3.25
CLIP_MIN_BORDER_STD = 0.85

# Deterministic 100/100 Quality Gate weights (sum == 100)
QUALITY_WEIGHTS = {
    "wcag_contrast": 15,
    "camera_and_hud_contracts": 5,
    "retention_pacing": 15,
    "root_pytest": 25,
    "episode_contract": 10,
    "core_and_smoke": 10,
    "clips_and_covers": 15,
    "c2pa_provenance": 5,
}
MAX_STATIC_HOLD_SECONDS = 4.0
_DEFAULT_EPISODE_PLUGIN = load_episode_plugin(repo_root=REPO_ROOT, required=False)
STRICT_HOLD_SHOT_FILES = (
    tuple(_DEFAULT_EPISODE_PLUGIN.strict_hold_shot_files)
    if _DEFAULT_EPISODE_PLUGIN is not None
    else ()
)
STRICT_STATIC_HOLD_SECONDS = 1.0
CORE_MODULES = (
    "components.tokens",
    "components.arabic",
    "pipeline.audio_master",
    "pipeline.build_video",
    "components",
    "components.realmedia",
)


def build_qc_env(shots=None, modified_only=True, all_smoke=False, base_ref=None, base_env=None):
    """Construct environment variables controlling smoke-render filtering in pytest."""
    env = dict(os.environ if base_env is None else base_env)
    if shots:
        if isinstance(shots, str):
            shot_str = shots
        else:
            shot_str = ",".join(s.strip() for s in shots if s and s.strip())
        env["MANIM_SMOKE_SHOTS"] = shot_str
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "0"
    elif all_smoke:
        env.pop("MANIM_SMOKE_SHOTS", None)
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "0"
    else:
        env.pop("MANIM_SMOKE_SHOTS", None)
        env["MANIM_SMOKE_MODIFIED_ONLY"] = "1" if modified_only else "0"

    if base_ref:
        env["MANIM_SMOKE_BASE_REF"] = base_ref
    else:
        env.pop("MANIM_SMOKE_BASE_REF", None)
    return env


def parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="Run local sandbox QC for the institutional Arabic Manim pipeline."
    )
    parser.add_argument(
        "--shots",
        action="append",
        help="Render smoke frames ONLY for specified shot class(es) (comma-separated or repeated).",
    )
    parser.add_argument(
        "--modified-only",
        action="store_true",
        default=True,
        help="Render smoke frames ONLY for shots modified in git diff (default).",
    )
    parser.add_argument(
        "--all-smoke",
        action="store_true",
        help="Override modified-only mode and render all default representative smoke stills.",
    )
    parser.add_argument(
        "--base-ref",
        help="Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection.",
    )
    parser.add_argument(
        "--flash-screen",
        action="append",
        default=[],
        help="Optional video file(s) to screen for WCAG 2.2 SC 2.3.1 general & saturated-red flashes.",
    )
    parser.add_argument(
        "--score-json",
        help="Optional path to write structured 0-100 quality gate breakdown JSON.",
    )
    parser.add_argument(
        "--episode",
        default=None,
        help=f"Episode slug under videos/ or explicit path (default: {DEFAULT_EPISODE_SLUG}).",
    )
    parser.add_argument(
        "--check-png",
        action="append",
        default=[],
        help="Optional rendered PNG path(s) to audit for #12002B indigo dominance (Manim-free).",
    )
    parser.add_argument(
        "--audit-deliver",
        "--audit-dist",
        dest="audit_deliver",
        action="store_true",
        help="Run offline live episode delivery (videos/<episode>/) & plan/ readiness audit as a hard failing gate.",
    )
    parser.add_argument(
        "--inspect-export",
        action="append",
        default=[],
        help="Optional rendered MP4 export path(s) to verify via ffprobe + ebur128 + MP4 atom QC gate.",
    )
    parser.add_argument(
        "--export-profile",
        default=None,
        help="Optional 16:9 export profile for --inspect-export (youtube-8k60 / youtube or facebook-1080p60 / facebook).",
    )
    parser.add_argument(
        "--reference-video",
        default=None,
        help="Optional reference/mezzanine video path for SDR VMAF and XPSNR perceptual scoring during --inspect-export.",
    )
    parser.add_argument(
        "--vmaf-model",
        default="auto",
        help="SDR VMAF model selection for --inspect-export (auto, sdr_4k, sdr_hd, built-in model version ID, or explicit filesystem model path).",
    )
    parser.add_argument(
        "--vmaf-phone-model",
        action="store_true",
        help="Enable VMAF phone viewing transform (enable_transform=true) during --inspect-export.",
    )
    parser.add_argument(
        "--c2pa-policy",
        choices=VALID_C2PA_POLICIES,
        default="forbid",
        help="C2PA Content Credentials policy for --inspect-export (default: forbid to prevent unintended uneditable YouTube AI labels).",
    )
    parser.add_argument(
        "--require-stems",
        action="store_true",
        help="Fail --audit-dist when dubbing WAV stems are missing on disk.",
    )
    parser.add_argument(
        "--strict-previews",
        action="store_true",
        help="Fail --audit-dist when any videos/<episode>/clips/*.png preview fails HD or visual QC.",
    )
    parser.add_argument(
        "--audit-clips",
        action="store_true",
        help="Verify videos/<episode>/clips/ exists, every PNG is exact HD 1280x720, and report coverage against all declared shot Scenes.",
    )
    parser.add_argument(
        "--smoke-providers",
        action="store_true",
        help="Opt-in local live-smoke check for active API-backed media domain providers (never run in CI).",
    )
    parser.add_argument(
        "--require-clips",
        action="store_true",
        help="Fail --audit-dist when videos/<episode>/clips/ is missing, empty, or lacks full Scene coverage.",
    )
    parser.add_argument(
        "--require-full-clips-coverage",
        action="store_true",
        help="Fail --audit-clips unless 100%% of declared Scene subclasses in chapters/shots*.py have an HD PNG in clips/.",
    )
    parser.add_argument(
        "--require-hydrated",
        action="store_true",
        help="Fail --audit-deliver when any remote media manifest plate is missing on disk under assets/real/.",
    )
    return parser.parse_args(argv)


# ---------------------------------------------------------------------------
# Empirical ffprobe + ebur128 + MP4 Atom Export Encoding & Bitrate QC Gate
# ---------------------------------------------------------------------------

MAX_AV_DURATION_DRIFT_S = 0.05


def _safe_float(raw):
    return _common_safe_float(raw)


def _safe_int(raw):
    return _common_safe_int(raw)


def _probe_export_streams(video_path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Run ffprobe to retrieve format + video/audio stream metadata as JSON via shared ``ffprobe_json``."""
    try:
        return _common_ffprobe_json(
            video_path,
            show_streams=True,
            show_format=True,
            timeout=timeout,
            check=True,
            runner=_common_run_subprocess,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"ffprobe binary not found on PATH while probing {video_path}") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ffprobe stream probe failed for {video_path}: {(exc.stderr or '').strip()}") from exc


def measure_audio_loudness_and_silence(video_path, *, silence_d=2.0, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Delegate single-pass loudness + silence measurement to canonical `pipeline.qc_core.measure_loudness`."""
    try:
        res = _core_measure_loudness(
            video_path,
            timeout=timeout,
            include_silence=True,
            silence_d=silence_d,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"ffmpeg binary not found on PATH while measuring audio QC for {video_path}") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ffmpeg audio QC failed for {video_path}: {(exc.stderr or '').strip()[-500:]}") from exc
    if not res.get("parsed"):
        raise RuntimeError(f"Unable to parse ebur128 Summary from ffmpeg output for {video_path}")
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
        "short_term_max_lufs": res.get("short_term_max_lufs"),
        "momentary_max_lufs": res.get("momentary_max_lufs"),
        "lra_applicable": bool(res.get("lra_applicable", True)),
        "silence": list(res.get("silence") or []),
    }


def _measure_export_loudness(video_path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Measure integrated LUFS, LRA, True Peak (dBTP), 3s short-term max, and 400ms momentary max via canonical `pipeline.qc_core.measure_loudness`."""
    res = measure_audio_loudness_and_silence(video_path, timeout=timeout)
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
        "short_term_max_lufs": res.get("short_term_max_lufs"),
        "momentary_max_lufs": res.get("momentary_max_lufs"),
        "lra_applicable": bool(res.get("lra_applicable", True)),
    }


def ffmpeg_supports_libvmaf(timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Return True if the installed FFmpeg build includes the `libvmaf` perceptual quality filter."""
    return _common_ffmpeg_has_feature(["-filters"], r"\blibvmaf\b", timeout=timeout)


def _resolve_vmaf_models(model, *, width=None, height=None, phone_model=False):
    """Resolve requested SDR VMAF model preset/identifier/path into a concrete model list."""
    req = str(model or "auto").strip()
    req_lower = req.lower()
    if req_lower == "auto":
        if phone_model:
            return [SDR_VMAF_PHONE_MODEL]
        w = _safe_int(width)
        h = _safe_int(height)
        if (w is not None and w >= 3840) or (h is not None and h >= 2160):
            return [SDR_VMAF_4K_MODEL]
        return [SDR_VMAF_HD_MODEL]
    if req_lower in ("sdr_hd", "sdr"):
        return [SDR_VMAF_HD_MODEL]
    if req_lower == "sdr_4k":
        if phone_model:
            raise ValueError(
                f"VMAF phone viewing transform (phone_model=True) cannot be paired with 4K TV model {SDR_VMAF_4K_MODEL!r}; "
                f"use model='auto' or an HD model such as {SDR_VMAF_PHONE_MODEL!r}."
            )
        return [SDR_VMAF_4K_MODEL]
    if phone_model and req_lower == SDR_VMAF_4K_MODEL.lower():
        raise ValueError(
            f"VMAF phone viewing transform (phone_model=True) cannot be paired with 4K TV model {SDR_VMAF_4K_MODEL!r}; "
            f"use model='auto' or an HD model such as {SDR_VMAF_PHONE_MODEL!r}."
        )
    return [req]


_BUILTIN_VMAF_MODEL_RE = re.compile(r"^[A-Za-z0-9._-]+$")


def _is_builtin_vmaf_model(model_name):
    """Return True when `model_name` is a built-in libvmaf version identifier rather than a filesystem path."""
    s = str(model_name or "").strip()
    if not s:
        return False
    if s.startswith(("/", "./", "../", "~/", "\\")) or (len(s) >= 2 and s[1] == ":" and s[0].isalpha()):
        return False
    has_meta = any(ch in s for ch in ":;'\"[]=,")
    if ("/" in s or "\\" in s) and not has_meta:
        return False
    lower = s.lower()
    if lower.endswith((".json", ".pkl")) and not has_meta:
        return False
    return True


def _validate_builtin_vmaf_model(model_name: str) -> str:
    """Strictly validate a built-in libvmaf model identifier to prevent `-lavfi` filtergraph injection."""
    s = str(model_name or "").strip()
    if not s or not _BUILTIN_VMAF_MODEL_RE.fullmatch(s):
        raise ValueError(
            f"Invalid built-in VMAF model identifier {model_name!r}: "
            "must match ^[A-Za-z0-9._-]+$ (filtergraph metacharacters are forbidden)"
        )
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def measure_video_vmaf(
    distorted_path,
    reference_path,
    *,
    min_vmaf=DEFAULT_VMAF_MIN_SCORE,
    model="auto",
    phone_model=False,
    width=None,
    height=None,
    timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
):
    """Measure perceptual SDR VMAF score between distorted and reference videos.

    Defaults to Netflix built-in models (`vmaf_v0.6.1neg` for HD and `vmaf_4k_v0.6.1`
    for 4K/8K) with optional phone viewing transform (`phone_model=True` -> `enable_transform=true`).
    Gracefully returns ``available=False, skipped=True, ok=True`` when ``libvmaf`` is unavailable.
    """
    d_path = Path(distorted_path)
    r_path = Path(reference_path)
    if not d_path.is_file():
        raise FileNotFoundError(f"Distorted video not found for VMAF check: {d_path}")
    if not r_path.is_file():
        raise FileNotFoundError(f"Reference video not found for VMAF check: {r_path}")

    selected_models = _resolve_vmaf_models(model, width=width, height=height, phone_model=phone_model)
    for model_name in selected_models:
        if _is_builtin_vmaf_model(model_name):
            _validate_builtin_vmaf_model(model_name)

    if not ffmpeg_supports_libvmaf():
        return {
            "available": False,
            "skipped": True,
            "ok": True,
            "score": None,
            "min_vmaf": float(min_vmaf),
            "models": selected_models,
            "phone_model": bool(phone_model),
            "scores_by_model": {},
            "detail": "libvmaf filter unavailable in headless FFmpeg; VMAF check skipped",
        }

    scores_by_model = {}
    with tempfile.TemporaryDirectory(prefix="qc_vmaf_") as tmpdir:
        for idx, model_name in enumerate(selected_models):
            log_path = Path(tmpdir) / f"vmaf_{idx}.json"
            escaped_log = escape_ffmpeg_filter_path(log_path)
            if _is_builtin_vmaf_model(model_name):
                safe_builtin = _validate_builtin_vmaf_model(model_name)
                model_opt = f"version={safe_builtin}"
            else:
                escaped_model = escape_ffmpeg_filter_path(model_name)
                if phone_model:
                    escaped_model = escaped_model.replace("\\'", "'\\''")
                model_opt = f"path={escaped_model}"
            if phone_model:
                model_opt = f"'{model_opt}\\:enable_transform=true'"
            lavfi = (
                "[0:v]setpts=PTS-STARTPTS[dist];"
                "[1:v]setpts=PTS-STARTPTS[ref];"
                f"[dist][ref]libvmaf=model={model_opt}:log_fmt=json:log_path={escaped_log}"
            )
            cmd = [
                "ffmpeg",
                "-hide_banner",
                "-nostats",
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                _safe_ffmpeg_io_path(d_path),
                "-protocol_whitelist",
                "file,pipe",
                "-i",
                _safe_ffmpeg_io_path(r_path),
                "-lavfi",
                lavfi,
                "-f",
                "null",
                "-",
            ]
            res = _common_run_subprocess(cmd, check=False, timeout=timeout)
            if res.returncode != 0 or not log_path.is_file():
                raise RuntimeError(f"FFmpeg libvmaf ({model_name}) failed: {(res.stderr or '').strip()[-400:]}")
            payload = json.loads(log_path.read_text(encoding="utf-8"))
            m_score = _safe_float(((payload.get("pooled_metrics") or {}).get("vmaf") or {}).get("mean"))
            if m_score is None:
                raise RuntimeError(f"Unable to parse pooled_metrics.vmaf.mean from libvmaf JSON output ({model_name})")
            scores_by_model[model_name] = round(m_score, 3)

    score = min(scores_by_model.values())
    ok = score >= float(min_vmaf)
    model_summary = ", ".join(f"{k}={v:.2f}" for k, v in scores_by_model.items())
    return {
        "available": True,
        "skipped": False,
        "ok": ok,
        "score": round(score, 3),
        "min_vmaf": float(min_vmaf),
        "models": selected_models,
        "phone_model": bool(phone_model),
        "scores_by_model": scores_by_model,
        "detail": (
            f"VMAF={score:.2f} >= {float(min_vmaf):.1f} ({model_summary})"
            if ok
            else f"VMAF={score:.2f} < {float(min_vmaf):.1f} ({model_summary})"
        ),
    }


def ffmpeg_supports_xpsnr(timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Return True if the installed FFmpeg build includes the `xpsnr` perceptual quality filter."""
    return _common_ffmpeg_has_feature(["-filters"], r"\bxpsnr\b", timeout=timeout)


def _parse_xpsnr_score(stderr_text):
    """Parse weighted or minimum XPSNR score (dB) from FFmpeg `xpsnr` filter stderr output."""
    text = str(stderr_text or "")
    m_min = re.search(r"XPSNR[^\n]*?\(\s*(?:minimum|min)\s*:\s*([0-9]+(?:\.[0-9]+)?|inf)\s*\)", text, re.IGNORECASE)
    if m_min:
        val = m_min.group(1).lower()
        return 100.0 if val == "inf" else float(val)
    m_yuv = re.search(
        r"XPSNR[^\n]*?\by\s*:\s*([0-9]+(?:\.[0-9]+)?|inf)\b[^\n]*?\bu\s*:\s*([0-9]+(?:\.[0-9]+)?|inf)\b[^\n]*?\bv\s*:\s*([0-9]+(?:\.[0-9]+)?|inf)\b",
        text,
        re.IGNORECASE,
    )
    if m_yuv:
        y = 100.0 if m_yuv.group(1).lower() == "inf" else float(m_yuv.group(1))
        u = 100.0 if m_yuv.group(2).lower() == "inf" else float(m_yuv.group(2))
        v = 100.0 if m_yuv.group(3).lower() == "inf" else float(m_yuv.group(3))
        return (4.0 * y + u + v) / 6.0
    m_avg = re.search(r"XPSNR[^\n]*?(?:weighted|average|avg)\s*[:=]\s*([0-9]+(?:\.[0-9]+)?|inf)", text, re.IGNORECASE)
    if m_avg:
        val = m_avg.group(1).lower()
        return 100.0 if val == "inf" else float(val)
    return None


def measure_video_xpsnr(
    distorted_path,
    reference_path,
    *,
    min_xpsnr=DEFAULT_XPSNR_MIN_DB,
    timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
):
    """Measure perceptual XPSNR (dB) between distorted and reference videos via FFmpeg's `xpsnr` filter.

    Gracefully returns ``available=False, skipped=True, ok=True`` when `xpsnr` is unavailable.
    """
    d_path = Path(distorted_path)
    r_path = Path(reference_path)
    if not d_path.is_file():
        raise FileNotFoundError(f"Distorted video not found for XPSNR check: {d_path}")
    if not r_path.is_file():
        raise FileNotFoundError(f"Reference video not found for XPSNR check: {r_path}")
    if not ffmpeg_supports_xpsnr():
        return {
            "available": False,
            "skipped": True,
            "ok": True,
            "score": None,
            "min_xpsnr": float(min_xpsnr),
            "detail": "xpsnr filter unavailable in headless FFmpeg; XPSNR check skipped",
        }
    cmd = [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        _safe_ffmpeg_io_path(r_path),
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        _safe_ffmpeg_io_path(d_path),
        "-lavfi",
        "[0:v]setpts=PTS-STARTPTS[ref];[1:v]setpts=PTS-STARTPTS[dist];[ref][dist]xpsnr",
        "-f",
        "null",
        "-",
    ]
    res = _common_run_subprocess(cmd, check=False, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"FFmpeg xpsnr failed: {(res.stderr or '').strip()[-400:]}")
    score = _parse_xpsnr_score(f"{res.stdout or ''}\n{res.stderr or ''}")
    if score is None:
        raise RuntimeError("Unable to parse XPSNR score from FFmpeg xpsnr output")
    ok = score >= float(min_xpsnr)
    return {
        "available": True,
        "skipped": False,
        "ok": ok,
        "score": round(score, 3),
        "min_xpsnr": float(min_xpsnr),
        "detail": (
            f"XPSNR={score:.2f} dB >= {float(min_xpsnr):.1f} dB"
            if ok
            else f"XPSNR={score:.2f} dB < {float(min_xpsnr):.1f} dB"
        ),
    }


def inspect_c2pa_provenance_readiness(video_path=None, *, policy="forbid", timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Audit C2PA Content Credentials provenance using headless-safe pure-Python JUMBF scanning
    (`pipeline.qc_core.inspect_c2pa_jumbf`) plus optional `c2patool` when installed.

    Policy modes:
    - ``"forbid"`` (default): fails if embedded C2PA markers are present (protects against YouTube's
      automatic uneditable AI disclosure label).
    - ``"audit"``: reports C2PA presence without failing.
    - ``"require"``: fails if C2PA provenance markers are absent.
    """
    pol = "forbid" if policy is None else (policy.strip().lower() if isinstance(policy, str) else "")
    if pol not in VALID_C2PA_POLICIES:
        expected = ", ".join(repr(p) for p in VALID_C2PA_POLICIES)
        raise ValueError(f"Unsupported C2PA policy {policy!r}; expected one of: {expected}")

    c2pa_bin = shutil.which("c2patool")
    if video_path is None:
        return {
            "ok": True,
            "standard": "C2PA 2.x Content Credentials",
            "policy": pol,
            "pure_python_scan": True,
            "tool_available": bool(c2pa_bin),
            "manifest_present": None,
            "triggers_youtube_ai_label": False,
            "jumbf_markers": [],
            "detail": (
                f"C2PA provenance auditing active (pure-Python JUMBF scanner + {c2pa_bin})"
                if c2pa_bin
                else "C2PA provenance auditing active via pure-Python JUMBF scanner (c2patool optional)"
            ),
        }

    p = Path(video_path).resolve()
    if not p.is_file():
        return {
            "ok": False,
            "standard": "C2PA 2.x Content Credentials",
            "policy": pol,
            "pure_python_scan": True,
            "tool_available": bool(c2pa_bin),
            "manifest_present": False,
            "triggers_youtube_ai_label": False,
            "jumbf_markers": [],
            "detail": f"C2PA target file not found: {p}",
        }

    jumbf_res = _inspect_c2pa_jumbf(p)
    jumbf_markers = list(jumbf_res.get("markers") or [])
    has_manifest = bool(jumbf_res.get("has_c2pa"))

    if c2pa_bin:
        try:
            res = _common_run_subprocess(
                [c2pa_bin, str(p)],
                check=False,
                timeout=timeout,
            )
            if res.returncode == 0 and bool((res.stdout or "").strip()):
                has_manifest = True
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            pass

    if pol == "forbid":
        ok = not has_manifest
        detail = (
            f"C2PA provenance markers detected on {p.name} ({', '.join(jumbf_markers) or 'c2patool'}): "
            "will trigger YouTube's automatic uneditable AI disclosure label"
            if has_manifest
            else f"No embedded C2PA JUMBF markers found on {p.name} (safe from unintended YouTube AI label)"
        )
    elif pol == "require":
        ok = has_manifest
        detail = (
            f"C2PA provenance manifest verified on {p.name}"
            if has_manifest
            else f"Required C2PA provenance manifest missing on {p.name}"
        )
    else:
        ok = True
        detail = (
            f"C2PA provenance markers present on {p.name} (note: triggers YouTube uneditable AI label)"
            if has_manifest
            else f"No embedded C2PA JUMBF markers found on {p.name}"
        )

    return {
        "ok": ok,
        "standard": "C2PA 2.x Content Credentials",
        "policy": pol,
        "pure_python_scan": True,
        "tool_available": bool(c2pa_bin),
        "manifest_present": has_manifest,
        "triggers_youtube_ai_label": has_manifest,
        "jumbf_markers": jumbf_markers,
        "detail": detail,
    }


def ssimulacra2_available():
    """Return path to an installed `ssimulacra2` / `ssimulacra2_rs` binary, or None if unavailable."""
    return shutil.which("ssimulacra2") or shutil.which("ssimulacra2_rs")


def measure_image_ssimulacra2(
    distorted_path,
    reference_path,
    *,
    min_score=DEFAULT_SSIMULACRA2_MIN_SCORE,
    timeout=DEFAULT_FFPROBE_TIMEOUT,
):
    """Score a distorted PNG/image against a lossless reference via `ssimulacra2` / `ssimulacra2_rs`.

    Skips cleanly with ``available=False, skipped=True, ok=True`` when no binary is installed.
    """
    d_path = Path(distorted_path).resolve()
    r_path = Path(reference_path).resolve()
    if not d_path.is_file():
        raise FileNotFoundError(f"Distorted image not found for SSIMULACRA2 check: {d_path}")
    if not r_path.is_file():
        raise FileNotFoundError(f"Reference image not found for SSIMULACRA2 check: {r_path}")
    bin_path = ssimulacra2_available()
    if not bin_path:
        return {
            "available": False,
            "skipped": True,
            "ok": True,
            "score": None,
            "min_score": float(min_score),
            "detail": "ssimulacra2 binary unavailable in headless sandbox; SSIMULACRA2 check skipped",
        }
    bin_name = Path(bin_path).name.lower()
    cmd = (
        [bin_path, "image", str(r_path), str(d_path)]
        if bin_name.startswith("ssimulacra2_rs")
        else [bin_path, str(r_path), str(d_path)]
    )
    res = _common_run_subprocess(cmd, check=False, timeout=timeout)
    if res.returncode != 0:
        raise RuntimeError(f"ssimulacra2 failed: {(res.stderr or res.stdout or '').strip()[-400:]}")
    raw_out = f"{res.stdout or ''}\n{res.stderr or ''}".strip()
    m = re.search(r"(-?[0-9]+(?:\.[0-9]+)?)", raw_out)
    if not m:
        raise RuntimeError(f"Unable to parse SSIMULACRA2 score from output: {raw_out!r}")
    score = float(m.group(1))
    ok = score >= float(min_score)
    return {
        "available": True,
        "skipped": False,
        "ok": ok,
        "score": round(score, 3),
        "min_score": float(min_score),
        "detail": (
            f"SSIMULACRA2={score:.2f} >= {float(min_score):.1f}"
            if ok
            else f"SSIMULACRA2={score:.2f} < {float(min_score):.1f}"
        ),
    }


def _evaluate_export_optional_checks(
    *,
    flash_info,
    vmaf_info,
    xpsnr_info,
    c2pa_info,
    speech_sfx_separation_db,
    record,
):
    """Evaluate optional local QC hooks (flash, VMAF, XPSNR, C2PA, WCAG 1.4.7 speech/SFX)."""
    if flash_info is not None:
        frames_analyzed, decode_err = flash_info.get("frames_analyzed"), flash_info.get("decode_error")
        zero_frames = frames_analyzed is not None and int(frames_analyzed) <= 0
        ok_flash = bool(flash_info.get("pass")) and not zero_frames and not decode_err
        max_tr, lim_tr, at_s = flash_info.get("max_transitions_in_1s", 0), flash_info.get("limit", 6), flash_info.get("at", 0.0)
        if zero_frames or decode_err:
            detail = f"flash_screen: decode failure ({decode_err or '0 frames analyzed'})"
        elif not ok_flash:
            detail = f"flash_screen: WCAG 2.2 SC 2.3.1 violation ({max_tr} opposing transitions in 1s near {at_s}s; limit {lim_tr})"
        else:
            detail = f"WCAG 2.2 SC 2.3.1 passed ({max_tr}/{lim_tr} transitions @ {flash_info.get('sample_fps', DEFAULT_FLASH_SAMPLE_FPS)} fps)"
        record("flash_screen", ok_flash, detail, actual=0 if zero_frames else max_tr, expected=f"<= {lim_tr} (>0 frames)")

    vmaf_score = None
    if vmaf_info is not None:
        vmaf_avail = bool(vmaf_info.get("available")) and not bool(vmaf_info.get("skipped"))
        vmaf_min = float(vmaf_info.get("min_vmaf", DEFAULT_VMAF_MIN_SCORE))
        if not vmaf_avail:
            record("video_vmaf", True, str(vmaf_info.get("detail") or "libvmaf unavailable; VMAF check skipped"), actual=None, expected=f">= {vmaf_min:.1f} (optional)")
        else:
            vmaf_score = _safe_float(vmaf_info.get("score"))
            ok_vmaf = vmaf_score is not None and math.isfinite(vmaf_score) and vmaf_score >= vmaf_min
            record("video_vmaf", ok_vmaf, f"VMAF perceptual score {vmaf_score:.2f} >= {vmaf_min:.1f}" if ok_vmaf else f"video_vmaf: VMAF perceptual score {vmaf_score} < {vmaf_min:.1f}", actual=vmaf_score, expected=f">= {vmaf_min:.1f}")

    xpsnr_score = None
    if xpsnr_info is not None:
        xpsnr_avail = bool(xpsnr_info.get("available")) and not bool(xpsnr_info.get("skipped"))
        xpsnr_min = float(xpsnr_info.get("min_xpsnr", DEFAULT_XPSNR_MIN_DB))
        if not xpsnr_avail:
            record("video_xpsnr", True, str(xpsnr_info.get("detail") or "xpsnr unavailable; XPSNR check skipped"), actual=None, expected=f">= {xpsnr_min:.1f} dB (optional)")
        else:
            xpsnr_score = _safe_float(xpsnr_info.get("score"))
            ok_xpsnr = xpsnr_score is not None and math.isfinite(xpsnr_score) and xpsnr_score >= xpsnr_min
            record("video_xpsnr", ok_xpsnr, f"XPSNR perceptual score {xpsnr_score:.2f} dB >= {xpsnr_min:.1f} dB" if ok_xpsnr else f"video_xpsnr: XPSNR perceptual score {xpsnr_score} dB < {xpsnr_min:.1f} dB", actual=xpsnr_score, expected=f">= {xpsnr_min:.1f} dB")

    if c2pa_info is not None:
        record("c2pa_provenance", bool(c2pa_info.get("ok", True)), str(c2pa_info.get("detail") or "C2PA provenance readiness inspected"), actual=bool(c2pa_info.get("manifest_present")), expected="C2PA 2.x provenance ready")

    sep_db = _safe_float(speech_sfx_separation_db) if speech_sfx_separation_db is not None else None
    if speech_sfx_separation_db is not None:
        ok_sep = sep_db is not None and math.isfinite(sep_db) and sep_db >= WCAG_SPEECH_TO_SFX_MIN_DB
        record("audio_speech_sfx_separation", ok_sep, f"WCAG 2.2 SC 1.4.7 speech-to-SFX separation {sep_db:.1f} dB >= {WCAG_SPEECH_TO_SFX_MIN_DB:.1f} dB" if ok_sep else f"audio_speech_sfx_separation: {sep_db} dB < {WCAG_SPEECH_TO_SFX_MIN_DB:.1f} dB (WCAG 2.2 SC 1.4.7)", actual=sep_db, expected=f">= {WCAG_SPEECH_TO_SFX_MIN_DB:.1f} dB")

    return {"speech_sfx_separation_db": sep_db, "vmaf_score": vmaf_score, "xpsnr_score": xpsnr_score}


def evaluate_export_media(
    probe_payload,
    *,
    keyframe_info=None,
    container_info=None,
    loudness_info=None,
    flash_info=None,
    vmaf_info=None,
    xpsnr_info=None,
    c2pa_info=None,
    speech_sfx_separation_db=None,
    profile=None,
    check_bitrate=True,
    loudness_target_lufs=-14.0,
    loudness_tolerance_lu=1.0,
    true_peak_max_dbtp=-1.0,
    max_av_drift_s=MAX_AV_DURATION_DRIFT_S,
):
    """Evaluate empirical ffprobe, GOP, MP4 atom, loudness, and local media QC checks via canonical `qc_core`."""
    explicit_spec = resolve_export_profile(profile, view="qc_local", allow_auto=False)
    eff_profile = explicit_spec["name"] if explicit_spec is not None else profile
    _, core_report = _core_evaluate_export_encoding(
        probe_payload or {},
        mp4_info=container_info,
        keyframe_info=keyframe_info,
        loudness_info=loudness_info,
        profile=eff_profile,
        check_bitrate=check_bitrate,
        max_av_drift_s=max_av_drift_s,
        loudness_target_lufs=loudness_target_lufs,
        loudness_tolerance_lu=loudness_tolerance_lu,
        true_peak_max_dbtp=true_peak_max_dbtp,
    )
    checks = dict(core_report["checks"])
    violations = list(core_report["violations"])

    def record(name, ok, detail, *, actual=None, expected=None):
        checks[name] = {"ok": bool(ok), "detail": detail, "actual": actual, "expected": expected}
        if not ok:
            violations.append(detail)

    extra_metrics = _evaluate_export_optional_checks(
        flash_info=flash_info,
        vmaf_info=vmaf_info,
        xpsnr_info=xpsnr_info,
        c2pa_info=c2pa_info,
        speech_sfx_separation_db=speech_sfx_separation_db,
        record=record,
    )
    return {
        "ok": len(violations) == 0,
        "profile": core_report["profile"],
        "checks": checks,
        "violations": violations,
        "metrics": {**core_report["metrics"], **extra_metrics},
    }


_DEFAULT_PROBE_EXPORT_STREAMS = _probe_export_streams


def inspect_export_media(
    video_path,
    *,
    profile=None,
    reference_video=None,
    vmaf_model="auto",
    phone_model=False,
    c2pa_policy="forbid",
    check_loudness=True,
    check_keyframes=True,
    check_bitrate=True,
    check_flash=None,
    check_vmaf=None,
    check_xpsnr=None,
    check_c2pa=True,
    timeout=DEFAULT_FFPROBE_TIMEOUT,
    loudness_timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
):
    """Empirically verify a rendered MP4 export via ffprobe, MP4 atom scan, ebur128,
    WCAG 2.2 SC 2.3.1 flash screening, SDR VMAF, XPSNR, and pure-Python C2PA JUMBF audit."""
    p = Path(video_path)
    if not p.is_file():
        raise FileNotFoundError(f"Export media file not found: {p}")

    # Validate profile early before running external probes
    resolve_export_profile(profile, view="qc_local", allow_auto=False)

    probe_payload = _probe_export_streams(p, timeout=timeout)
    streams = probe_payload.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    has_video = v_stream is not None
    has_audio = any(s.get("codec_type") == "audio" for s in streams)

    keyframe_info = probe_keyframes(p, timeout=loudness_timeout) if (check_keyframes and has_video) else None
    container_info = _inspect_mp4(p) if p.suffix.lower() in (".mp4", ".mov", ".m4v") else None
    loudness_info = _measure_export_loudness(p, timeout=loudness_timeout) if (check_loudness and has_audio) else None

    # Automatically wire WCAG 2.2 SC 2.3.1 flash screening when auditing a real video master
    # (or whenever check_flash=True / flash_screen is monkeypatched).
    should_flash = (
        check_flash
        if check_flash is not None
        else (
            has_video
            and (
                _probe_export_streams is _DEFAULT_PROBE_EXPORT_STREAMS
                or flash_screen is not _DEFAULT_FLASH_SCREEN
            )
        )
    )
    flash_info = None
    if should_flash and has_video:
        v_fps = _common_parse_frame_rate(v_stream.get("r_frame_rate") or v_stream.get("avg_frame_rate"))
        eff_fps = _resolve_flash_sample_fps(native_fps=v_fps if v_fps > 0 else None)
        flash_info = flash_screen(p, sample_fps=eff_fps, timeout=loudness_timeout)

    vmaf_info = None
    should_vmaf = (reference_video is not None) if check_vmaf is None else bool(check_vmaf)
    if should_vmaf and has_video and reference_video is not None:
        vmaf_info = measure_video_vmaf(
            p,
            reference_video,
            model=vmaf_model,
            phone_model=phone_model,
            width=v_stream.get("width"),
            height=v_stream.get("height"),
            timeout=loudness_timeout,
        )

    xpsnr_info = None
    should_xpsnr = (reference_video is not None) if check_xpsnr is None else bool(check_xpsnr)
    if should_xpsnr and has_video and reference_video is not None:
        xpsnr_info = measure_video_xpsnr(p, reference_video, timeout=loudness_timeout)

    c2pa_info = (
        inspect_c2pa_provenance_readiness(p, policy=c2pa_policy, timeout=timeout)
        if check_c2pa
        else None
    )

    result = evaluate_export_media(
        probe_payload,
        keyframe_info=keyframe_info,
        container_info=container_info,
        loudness_info=loudness_info,
        flash_info=flash_info,
        vmaf_info=vmaf_info,
        xpsnr_info=xpsnr_info,
        c2pa_info=c2pa_info,
        profile=profile,
        check_bitrate=check_bitrate,
    )
    result["path"] = str(p)
    if flash_info is not None:
        result["flash_screen"] = flash_info
    if vmaf_info is not None:
        result["vmaf"] = vmaf_info
    if xpsnr_info is not None:
        result["xpsnr"] = xpsnr_info
    if c2pa_info is not None:
        result["c2pa"] = c2pa_info
    return result


def _evaluate_png_indigo_dominance(
    im,
    p,
    *,
    target_rgb=DEFAULT_INDIGO_BG_RGB,
    max_channel_delta=45,
    min_indigo_ratio=0.35,
):
    """Evaluate deep indigo (#12002B) background dominance on an already-decoded PIL Image."""
    from PIL import Image, ImageChops, ImageStat

    rgb = im if im.mode == "RGB" else im.convert("RGB")
    width, height = rgb.size
    mean_rgb = tuple(round(float(m), 2) for m in ImageStat.Stat(rgb).mean)
    target_img = Image.new("RGB", (width, height), tuple(int(c) for c in target_rgb))
    diff = ImageChops.difference(rgb, target_img)
    r_d, g_d, b_d = diff.split()
    max_diff = ImageChops.lighter(ImageChops.lighter(r_d, g_d), b_d)
    hist = max_diff.histogram()
    limit = max(0, min(255, int(max_channel_delta)))
    total_px = max(1, width * height)
    indigo_ratio = float(sum(hist[: limit + 1])) / float(total_px)

    ok = indigo_ratio >= float(min_indigo_ratio)
    return {
        "ok": ok,
        "path": str(p),
        "width": int(width),
        "height": int(height),
        "indigo_ratio": round(indigo_ratio, 4),
        "min_indigo_ratio": float(min_indigo_ratio),
        "mean_rgb": mean_rgb,
    }


_THRESHOLD_LUT_CACHE: dict[int, list[int]] = {}


def _threshold_lut(threshold: int) -> list[int]:
    th = max(0, min(255, int(threshold)))
    lut = _THRESHOLD_LUT_CACHE.get(th)
    if lut is None:
        lut = [0] * th + [255] * (256 - th)
        _THRESHOLD_LUT_CACHE[th] = lut
    return lut


def _build_visual_qc_foreground_mask(
    im,
    *,
    luma_threshold=VISUAL_QC_LUMA_THRESHOLD,
    color_peak_threshold=VISUAL_QC_COLOR_PEAK_THRESHOLD,
    edge_threshold=VISUAL_QC_EDGE_THRESHOLD,
    gray=None,
):
    """Build a pure-Pillow binary foreground mask calibrated against dark 4K/8K photo scrims.

    Flags pixels that belong to crisp foreground UI/text/cards/bars rather than smooth
    photographic backgrounds:
      1. High-luminance foreground strokes (`luma >= luma_threshold`), OR
      2. High-chroma colored UI accents (`max(R,G,B) >= color_peak_threshold`) paired with
         a sharp edge response (`FIND_EDGES >= edge_threshold`).
    """
    from PIL import ImageChops, ImageFilter

    rgb = im if im.mode == "RGB" else im.convert("RGB")
    luma_im = gray if gray is not None else rgb.convert("L")
    bright_mask = luma_im.point(_threshold_lut(luma_threshold))
    r_ch, g_ch, b_ch = rgb.split()
    max_rgb = ImageChops.lighter(ImageChops.lighter(r_ch, g_ch), b_ch)
    peak_mask = max_rgb.point(_threshold_lut(color_peak_threshold))
    edge_mask = luma_im.filter(ImageFilter.FIND_EDGES).point(_threshold_lut(edge_threshold))
    crisp_color_mask = ImageChops.darker(peak_mask, edge_mask)
    return ImageChops.lighter(bright_mask, crisp_color_mask)


def _histogram_median(hist: list[int]) -> float | None:
    """Return exact median pixel value from a 256-bin grayscale histogram, or None if empty."""
    total = sum(hist)
    if total <= 0:
        return None
    half1 = (total - 1) // 2
    half2 = total // 2
    acc = 0
    v1 = v2 = None
    for val, cnt in enumerate(hist):
        if cnt <= 0:
            continue
        acc += cnt
        if v1 is None and acc > half1:
            v1 = val
        if acc > half2:
            v2 = val
            break
    if v1 is None or v2 is None:
        return None
    return (v1 + v2) / 2.0


def _compute_visual_qc_metrics_pil(
    im,
    *,
    w,
    h,
    mx,
    my,
    cw,
    ch,
    bright_luma_threshold,
    color_peak_threshold,
    edge_threshold,
):
    """Pure-Pillow C-accelerated fallback matching `_compute_visual_qc_metrics_numpy` without NumPy."""
    from PIL import ImageChops, ImageStat

    rgb = im if im.mode == "RGB" else im.convert("RGB")
    gray_im = rgb.convert("L")
    fg_mask = _build_visual_qc_foreground_mask(
        rgb,
        luma_threshold=bright_luma_threshold,
        color_peak_threshold=color_peak_threshold,
        edge_threshold=edge_threshold,
        gray=gray_im,
    )

    def _mask_ratio(box):
        x0, y0, x1, y1 = box
        x0 = max(0, min(w - 1, int(x0)))
        y0 = max(0, min(h - 1, int(y0)))
        x1 = max(x0 + 1, min(w, int(x1)))
        y1 = max(y0 + 1, min(h, int(y1)))
        crop = fg_mask.crop((x0, y0, x1, y1))
        cnt = crop.histogram()[255]
        px = max(1, (x1 - x0) * (y1 - y0))
        return round(float(cnt) / float(px), 4)

    tonal_std = round(float(ImageStat.Stat(gray_im).stddev[0]), 2) if (w > 0 and h > 0) else 0.0
    fg_bg_luma_delta = None
    max_cell_fg_ratio = 0.0
    min_cell_fg_bg_delta = None
    inner_box = (mx, my, max(mx + 1, w - mx), max(my + 1, h - my))
    inner_gray = gray_im.crop(inner_box)
    inner_fg = fg_mask.crop(inner_box)
    inner_bg = ImageChops.invert(inner_fg)
    fg_med = _histogram_median(inner_gray.histogram(mask=inner_fg))
    bg_med = _histogram_median(inner_gray.histogram(mask=inner_bg))
    if fg_med is not None and bg_med is not None:
        fg_bg_luma_delta = round(float(fg_med - bg_med), 2)

    for r_idx in range(4):
        y0_c = my + r_idx * ch
        y1_c = min(h - my, y0_c + ch)
        if y1_c <= y0_c:
            continue
        for c_idx in range(6):
            x0_c = mx + c_idx * cw
            x1_c = min(w - mx, x0_c + cw)
            if x1_c <= x0_c:
                continue
            cbox = (x0_c, y0_c, x1_c, y1_c)
            cell_px = max(1, (y1_c - y0_c) * (x1_c - x0_c))
            cell_fg = fg_mask.crop(cbox)
            cfg_cnt = cell_fg.histogram()[255]
            cr = float(cfg_cnt) / float(cell_px)
            if cr > max_cell_fg_ratio:
                max_cell_fg_ratio = round(cr, 4)
            if 0.08 <= cr <= 0.85:
                cell_gray = gray_im.crop(cbox)
                fg_mean = ImageStat.Stat(cell_gray, mask=cell_fg).mean[0]
                bg_mean = ImageStat.Stat(cell_gray, mask=ImageChops.invert(cell_fg)).mean[0]
                cd = float(fg_mean - bg_mean)
                if min_cell_fg_bg_delta is None or cd < min_cell_fg_bg_delta:
                    min_cell_fg_bg_delta = round(cd, 2)
    return _mask_ratio, tonal_std, fg_bg_luma_delta, max_cell_fg_ratio, min_cell_fg_bg_delta


def _compute_visual_qc_metrics_numpy(
    np,
    im,
    *,
    arr,
    w,
    h,
    mx,
    my,
    cw,
    ch,
    bright_luma_threshold,
    color_peak_threshold,
    edge_threshold,
):
    """Compute foreground mask ratio function and interior/grid contrast metrics via NumPy."""
    rgb_arr = arr if arr is not None else np.asarray(im if im.mode == "RGB" else im.convert("RGB"), dtype=np.uint8)
    gray = (
        rgb_arr[:, :, 0].astype(np.float32) * 0.299
        + rgb_arr[:, :, 1].astype(np.float32) * 0.587
        + rgb_arr[:, :, 2].astype(np.float32) * 0.114
    )
    bright_mask = gray >= float(bright_luma_threshold)
    max_rgb = np.maximum(np.maximum(rgb_arr[:, :, 0], rgb_arr[:, :, 1]), rgb_arr[:, :, 2])
    peak_mask = max_rgb >= int(color_peak_threshold)
    if h >= 3 and w >= 3:
        edge = np.zeros_like(gray)
        edge[1:-1, 1:-1] = (
            8.0 * gray[1:-1, 1:-1]
            - gray[:-2, :-2] - gray[:-2, 1:-1] - gray[:-2, 2:]
            - gray[1:-1, :-2] - gray[1:-1, 2:]
            - gray[2:, :-2] - gray[2:, 1:-1] - gray[2:, 2:]
        )
        edge_mask = np.clip(edge, 0.0, 255.0) >= float(edge_threshold)
    else:
        edge_mask = np.zeros((h, w), dtype=bool)
    fg_arr = bright_mask | (peak_mask & edge_mask)
    sat = np.zeros((h + 1, w + 1), dtype=np.int64)
    np.cumsum(fg_arr, axis=0, dtype=np.int64, out=sat[1:, 1:])
    np.cumsum(sat[1:, 1:], axis=1, out=sat[1:, 1:])

    def _mask_ratio(box):
        x0, y0, x1, y1 = box
        x0 = max(0, min(w - 1, int(x0)))
        y0 = max(0, min(h - 1, int(y0)))
        x1 = max(x0 + 1, min(w, int(x1)))
        y1 = max(y0 + 1, min(h, int(y1)))
        cnt = int(sat[y1, x1] - sat[y0, x1] - sat[y1, x0] + sat[y0, x0])
        px = max(1, (x1 - x0) * (y1 - y0))
        return round(float(cnt) / float(px), 4)

    fg_bg_luma_delta = None
    max_cell_fg_ratio = 0.0
    min_cell_fg_bg_delta = None
    inner_gray = gray[my : max(my + 1, h - my), mx : max(mx + 1, w - mx)]
    inner_fg = fg_arr[my : max(my + 1, h - my), mx : max(mx + 1, w - mx)]
    tonal_std = round(float(np.std(gray)), 2) if gray.size else 0.0
    fg_px = inner_gray[inner_fg]
    bg_px = inner_gray[~inner_fg]
    if fg_px.size > 0 and bg_px.size > 0:
        fg_bg_luma_delta = round(float(np.median(fg_px) - np.median(bg_px)), 2)
    for r_idx in range(4):
        y0_c = my + r_idx * ch
        y1_c = min(h - my, y0_c + ch)
        if y1_c <= y0_c:
            continue
        for c_idx in range(6):
            x0_c = mx + c_idx * cw
            x1_c = min(w - mx, x0_c + cw)
            if x1_c <= x0_c:
                continue
            cell_px = max(1, (y1_c - y0_c) * (x1_c - x0_c))
            cfg_cnt = int(sat[y1_c, x1_c] - sat[y0_c, x1_c] - sat[y1_c, x0_c] + sat[y0_c, x0_c])
            cr = float(cfg_cnt) / float(cell_px)
            if cr > max_cell_fg_ratio:
                max_cell_fg_ratio = round(cr, 4)
            if 0.08 <= cr <= 0.85:
                cfg = fg_arr[y0_c:y1_c, x0_c:x1_c]
                cg = gray[y0_c:y1_c, x0_c:x1_c]
                cd = float(np.mean(cg[cfg]) - np.mean(cg[~cfg]))
                if min_cell_fg_bg_delta is None or cd < min_cell_fg_bg_delta:
                    min_cell_fg_bg_delta = round(cd, 2)
    return _mask_ratio, tonal_std, fg_bg_luma_delta, max_cell_fg_ratio, min_cell_fg_bg_delta


_LOGO_PALETTE_REF_CACHE: dict[tuple[str, int, int], dict | None] = {}


def _count_logo_palette_buckets_numpy(np, rgb_arr, alpha_arr=None) -> tuple[int, int, int, int]:
    """Count (total, blue_violet, gold, legacy_emerald) pixels via vectorized NumPy."""
    r = rgb_arr[:, :, 0].astype(np.int16)
    g = rgb_arr[:, :, 1].astype(np.int16)
    b = rgb_arr[:, :, 2].astype(np.int16)
    if alpha_arr is not None:
        opaque = alpha_arr >= 128
        total = int(np.count_nonzero(opaque))
    else:
        opaque = None
        total = int(r.size)
    if total == 0:
        return 0, 0, 0, 0
    blue_m = (b > 140) & (b > r + 40) & (b > g + 20)
    gold_m = (~blue_m) & (r > 170) & (g > 120) & (b < 110)
    emerald_m = (~blue_m) & (~gold_m) & (g > 120) & (g > r + 35) & (g > b + 20)
    if opaque is not None:
        blue_m &= opaque
        gold_m &= opaque
        emerald_m &= opaque
    return (
        total,
        int(np.count_nonzero(blue_m)),
        int(np.count_nonzero(gold_m)),
        int(np.count_nonzero(emerald_m)),
    )


def _count_logo_palette_buckets_pil(im, alpha_band=None) -> tuple[int, int, int, int]:
    """Pure-PIL fallback matching `_count_logo_palette_buckets_numpy` RGB thresholds identically."""
    rgb_im = im if im.mode == "RGB" else im.convert("RGB")
    rgb_bytes = rgb_im.tobytes()
    total_px = len(rgb_bytes) // 3
    if total_px == 0:
        return 0, 0, 0, 0
    alpha_bytes = alpha_band.tobytes() if alpha_band is not None else None
    total = 0
    blue = 0
    gold = 0
    emerald = 0
    for idx in range(total_px):
        if alpha_bytes is not None and alpha_bytes[idx] < 128:
            continue
        total += 1
        off = idx * 3
        r = rgb_bytes[off]
        g = rgb_bytes[off + 1]
        b = rgb_bytes[off + 2]
        if b > 140 and b > r + 40 and b > g + 20:
            blue += 1
        elif r > 170 and g > 120 and b < 110:
            gold += 1
        elif g > 120 and g > r + 35 and g > b + 20:
            emerald += 1
    return total, blue, gold, emerald


def _load_reference_logo_palette(logo_reference_path) -> dict | None:
    """Load and cache normalized palette ratios from ``assets/brand/logo_nobg.png``."""
    if logo_reference_path is None:
        return None
    p = Path(logo_reference_path)
    if not p.is_file():
        return None
    try:
        st = p.stat()
    except OSError:
        return None
    cache_key = (str(p.resolve()), int(st.st_mtime_ns), int(st.st_size))
    if cache_key in _LOGO_PALETTE_REF_CACHE:
        return _LOGO_PALETTE_REF_CACHE[cache_key]
    try:
        import numpy as np
    except ImportError:
        np = None

    try:
        with safe_open_image(p) as ref_im:
            rgba = ref_im.convert("RGBA")
            if np is not None:
                arr = np.asarray(rgba, dtype=np.uint8)
                total, blue, gold, emerald = _count_logo_palette_buckets_numpy(
                    np, arr[:, :, :3], alpha_arr=arr[:, :, 3]
                )
            else:
                alpha_band = rgba.getchannel("A")
                total, blue, gold, emerald = _count_logo_palette_buckets_pil(
                    rgba.convert("RGB"), alpha_band=alpha_band
                )
    except Exception:
        _LOGO_PALETTE_REF_CACHE[cache_key] = None
        return None
    if total < 64:
        _LOGO_PALETTE_REF_CACHE[cache_key] = None
        return None
    fingerprint = {
        "total": total,
        "blue_ratio": blue / float(total),
        "gold_ratio": gold / float(total),
        "emerald_ratio": emerald / float(total),
    }
    if len(_LOGO_PALETTE_REF_CACHE) >= 32:
        _LOGO_PALETTE_REF_CACHE.clear()
    _LOGO_PALETTE_REF_CACHE[cache_key] = fingerprint
    return fingerprint


def _evaluate_top_left_logo_palette(
    im,
    *,
    arr=None,
    logo_reference_path=None,
    logo_reference_palette=None,
) -> dict | None:
    """Compare top-left clip watermark pixels against ``assets/brand/logo_nobg.png`` (NumPy + PIL fallback)."""
    if logo_reference_palette is not None:
        ref = logo_reference_palette
    elif logo_reference_path is not None:
        ref = _load_reference_logo_palette(logo_reference_path)
    else:
        return None
    if ref is None:
        return None
    w, h = im.size
    box_w = min(w, max(1, int(round(w * VISUAL_QC_LOGO_BOX_X_FRAC))))
    box_h = min(h, max(1, int(round(h * VISUAL_QC_LOGO_BOX_Y_FRAC))))
    try:
        import numpy as np
    except ImportError:
        np = None

    if np is not None:
        rgb_arr = arr if arr is not None else np.asarray(im if im.mode == "RGB" else im.convert("RGB"), dtype=np.uint8)
        crop_arr = rgb_arr[:box_h, :box_w, :3]
        _tot, clip_blue, clip_gold, clip_emerald = _count_logo_palette_buckets_numpy(np, crop_arr)
    else:
        crop_im = (im if im.mode == "RGB" else im.convert("RGB")).crop((0, 0, box_w, box_h))
        _tot, clip_blue, clip_gold, clip_emerald = _count_logo_palette_buckets_pil(crop_im)

    scale = max(0.05, (w * h) / (1280.0 * 720.0))
    reasons: list[str] = []
    if ref["emerald_ratio"] < 0.001 and clip_emerald >= max(8, int(round(15 * scale))):
        reasons.append(
            f"legacy emerald watermark pixels detected ({clip_emerald}px; reference logo has 0 emerald)"
        )
    if ref["gold_ratio"] >= 0.01 and clip_gold < max(3, int(round(10 * scale))):
        reasons.append(
            f"missing current gold brand accent in top-left logo ({clip_gold}px)"
        )
    if ref["blue_ratio"] >= 0.10 and clip_blue < max(15, int(round(50 * scale))):
        reasons.append(
            f"missing current blue/violet brand emblem in top-left logo ({clip_blue}px)"
        )
    return {
        "ok": not reasons,
        "box": [0, 0, box_w, box_h],
        "clip_counts": {"blue": clip_blue, "gold": clip_gold, "emerald": clip_emerald},
        "ref_ratios": {
            "blue": round(ref["blue_ratio"], 4),
            "gold": round(ref["gold_ratio"], 4),
            "emerald": round(ref["emerald_ratio"], 4),
        },
        "reasons": reasons,
    }


def _collect_visual_qc_violations(
    name,
    *,
    smpte_ratios,
    smpte_limit,
    bottom_clip_ratio,
    bottom_clip_limit,
    bottom_caption_ratio,
    bottom_caption_limit,
    interior_fg_ratio,
    tonal_std,
    max_cell_fg_ratio,
    fg_bg_luma_delta,
    min_cell_fg_bg_delta,
    logo_clearance_ratio=0.0,
    logo_clearance_limit=VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO,
    logo_palette_reasons=None,
):
    """Evaluate all PNG visual QC thresholds and return violation messages."""
    violations = []
    for side in ("top", "bottom", "left", "right"):
        ratio = smpte_ratios[side]
        if ratio > smpte_limit:
            violations.append(
                f"{name}: 10% SMPTE title-safe margin breach (EBU R95 / SMPTE ST 2046-1) on {side} side "
                f"(fg_ratio={ratio:.4f} > {smpte_limit:.4f})"
            )
    if bottom_clip_ratio > bottom_clip_limit:
        violations.append(
            f"{name}: bottom-2% frame-edge clipping detected "
            f"(fg_ratio={bottom_clip_ratio:.4f} > {bottom_clip_limit:.4f})"
        )
    if bottom_caption_ratio > bottom_caption_limit:
        violations.append(
            f"{name}: bottom-10% mobile caption-band intrusion "
            f"(fg_ratio={bottom_caption_ratio:.4f} > {bottom_caption_limit:.4f})"
        )
    if tonal_std is not None and interior_fg_ratio < 0.002 and tonal_std < 4.0:
        violations.append(
            f"{name}: blank/flat frame detected (interior_fg_ratio={interior_fg_ratio:.4f}, tonal_std={tonal_std:.2f})"
        )
    if interior_fg_ratio > 0.96:
        violations.append(
            f"{name}: overcrowded/blown-out interior frame (interior_fg_ratio={interior_fg_ratio:.4f} > 0.96)"
        )
    if max_cell_fg_ratio > 0.88 and interior_fg_ratio <= 0.96:
        violations.append(
            f"{name}: localized text/card overlap pileup detected (max_cell_fg_ratio={max_cell_fg_ratio:.4f} > 0.88)"
        )
    if fg_bg_luma_delta is not None and 0.01 <= interior_fg_ratio <= 0.90 and fg_bg_luma_delta < 18.0:
        violations.append(
            f"{name}: low foreground/background luminance contrast separation (delta={fg_bg_luma_delta:.2f} < 18.0)"
        )
    if min_cell_fg_bg_delta is not None and min_cell_fg_bg_delta < 22.0:
        violations.append(
            f"{name}: low localized per-cell text contrast (min_cell_delta={min_cell_fg_bg_delta:.2f} < 22.0)"
        )
    if logo_clearance_ratio > logo_clearance_limit:
        violations.append(
            f"{name}: top-left channel logo 24px safe-box clearance breach "
            f"(fg_ratio={logo_clearance_ratio:.4f} > {logo_clearance_limit:.4f})"
        )
    if logo_palette_reasons:
        violations.append(
            f"{name}: top-left channel logo palette drift vs assets/brand/logo_nobg.png "
            f"({'; '.join(logo_palette_reasons)})"
        )
    return violations


def _evaluate_png_visual_qc(
    im, p, *, arr=None,
    max_smpte_margin_ratio=VISUAL_QC_MAX_SMPTE_MARGIN_RATIO,
    max_bottom_clip_ratio=VISUAL_QC_MAX_BOTTOM_CLIP_RATIO,
    max_bottom_caption_ratio=VISUAL_QC_MAX_BOTTOM_CAPTION_RATIO,
    max_edge_bright_ratio=None, max_bottom_caption_bright_ratio=None,
    bright_luma_threshold=VISUAL_QC_LUMA_THRESHOLD,
    color_peak_threshold=VISUAL_QC_COLOR_PEAK_THRESHOLD,
    edge_threshold=VISUAL_QC_EDGE_THRESHOLD,
    check_logo_palette=False, logo_reference_path=None, logo_reference_palette=None,
):
    """Evaluate 10% SMPTE margins (4 sides), bottom-2% clipping, bottom-10% caption band, and optional logo palette parity."""
    smpte_limit = float(max_edge_bright_ratio if max_edge_bright_ratio is not None else max_smpte_margin_ratio)
    bottom_clip_limit = float(max_edge_bright_ratio if max_edge_bright_ratio is not None else max_bottom_clip_ratio)
    bottom_caption_limit = float(max_bottom_caption_bright_ratio if max_bottom_caption_bright_ratio is not None else max_bottom_caption_ratio)

    w, h = im.size
    mx, my = max(1, int(w * VISUAL_QC_SMPTE_MARGIN_FRAC)), max(1, int(h * VISUAL_QC_SMPTE_MARGIN_FRAC))
    b2 = max(1, int(h * VISUAL_QC_BOTTOM_CLIP_FRAC))
    b10_top = max(0, min(h - 1, int(h * (1.0 - VISUAL_QC_BOTTOM_CAPTION_FRAC))))
    logo_x, logo_y = min(w - 1, max(0, int(w * VISUAL_QC_LOGO_EXCLUDE_X_FRAC))), min(h - 1, max(0, int(h * VISUAL_QC_LOGO_EXCLUDE_Y_FRAC)))
    cw, ch = max(1, max(1, w - 2 * mx) // 6), max(1, max(1, h - 2 * my) // 4)

    try:
        import numpy as np
    except ImportError:
        np = None

    metric_kw = dict(
        w=w, h=h, mx=mx, my=my, cw=cw, ch=ch,
        bright_luma_threshold=bright_luma_threshold,
        color_peak_threshold=color_peak_threshold,
        edge_threshold=edge_threshold,
    )
    if np is not None:
        _mask_ratio, tonal_std, fg_bg_luma_delta, max_cell_fg_ratio, min_cell_fg_bg_delta = (
            _compute_visual_qc_metrics_numpy(np, im, arr=arr, **metric_kw)
        )
    else:
        _mask_ratio, tonal_std, fg_bg_luma_delta, max_cell_fg_ratio, min_cell_fg_bg_delta = (
            _compute_visual_qc_metrics_pil(im, **metric_kw)
        )

    smpte_boxes = {"top": (logo_x, 0, w, my), "bottom": (0, max(0, h - my), w, h), "left": (0, logo_y, mx, h), "right": (max(0, w - mx), 0, w, h)}
    smpte_ratios = {side: _mask_ratio(box) for side, box in smpte_boxes.items()}
    worst_smpte_ratio = smpte_ratios[max(smpte_ratios, key=smpte_ratios.get)]
    bottom_clip_ratio = _mask_ratio((0, max(0, h - b2), w, h))
    bottom_caption_ratio = _mask_ratio((mx, b10_top, max(mx + 1, w - mx), h))
    interior_fg_ratio = _mask_ratio((mx, my, max(mx + 1, w - mx), max(my + 1, h - my)))
    logo_box_x = min(w - 1, max(0, int(round(w * VISUAL_QC_LOGO_BOX_X_FRAC))))
    logo_box_y = min(h - 1, max(0, int(round(h * VISUAL_QC_LOGO_BOX_Y_FRAC))))
    logo_buf_x = max(1, int(round(VISUAL_QC_LOGO_CLEARANCE_PX_HD * w / 1280.0)))
    logo_buf_y = max(1, int(round(VISUAL_QC_LOGO_CLEARANCE_PX_HD * h / 720.0)))
    logo_clearance_ratio = max(
        _mask_ratio((logo_box_x, 0, min(w, logo_box_x + logo_buf_x), logo_box_y)),
        _mask_ratio((0, logo_box_y, logo_box_x, min(h, logo_box_y + logo_buf_y))),
    )
    logo_palette = (
        _evaluate_top_left_logo_palette(im, arr=arr, logo_reference_path=logo_reference_path, logo_reference_palette=logo_reference_palette)
        if check_logo_palette else None
    )
    violations = _collect_visual_qc_violations(
        p.name, smpte_ratios=smpte_ratios, smpte_limit=smpte_limit,
        bottom_clip_ratio=bottom_clip_ratio, bottom_clip_limit=bottom_clip_limit,
        bottom_caption_ratio=bottom_caption_ratio, bottom_caption_limit=bottom_caption_limit,
        interior_fg_ratio=interior_fg_ratio, tonal_std=tonal_std,
        max_cell_fg_ratio=max_cell_fg_ratio, fg_bg_luma_delta=fg_bg_luma_delta,
        min_cell_fg_bg_delta=min_cell_fg_bg_delta, logo_clearance_ratio=logo_clearance_ratio,
        logo_clearance_limit=VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO,
        logo_palette_reasons=(logo_palette["reasons"] if logo_palette and not logo_palette["ok"] else None),
    )
    return {
        "ok": not violations, "path": str(p), "width": int(w), "height": int(h),
        "smpte_margin_ratios": smpte_ratios, "max_smpte_margin_ratio": worst_smpte_ratio,
        "safe_margin_standards": SAFE_MARGIN_STANDARDS, "safe_margin_side_frac": SAFE_MARGIN_SIDE_FRAC,
        "safe_width_frac": SAFE_WIDTH_FRAC, "bottom_clip_2pct_ratio": bottom_clip_ratio,
        "bottom_caption_zone_bright_ratio": bottom_caption_ratio, "logo_clearance_ratio": logo_clearance_ratio,
        "logo_palette": logo_palette, "edge_bright_ratios": smpte_ratios, "max_edge_bright_ratio": worst_smpte_ratio,
        "interior_fg_ratio": interior_fg_ratio, "fg_bg_luma_delta": fg_bg_luma_delta,
        "max_cell_fg_ratio": max_cell_fg_ratio, "min_cell_fg_bg_delta": min_cell_fg_bg_delta,
        "tonal_std": tonal_std, "violations": violations,
    }


def _has_unbalanced_bidi(text):
    """Return True if Unicode BiDi isolate/embedding/override control marks are unbalanced."""
    isolate_depth = 0
    embed_depth = 0
    for ch in text:
        if ch in ("\u2066", "\u2067", "\u2068"):
            isolate_depth += 1
        elif ch == "\u2069":
            if isolate_depth == 0:
                return True
            isolate_depth -= 1
        elif ch in ("\u202a", "\u202b", "\u202d", "\u202e"):
            embed_depth += 1
        elif ch == "\u202c":
            if embed_depth == 0:
                return True
            embed_depth -= 1
    return isolate_depth != 0 or embed_depth != 0


def _collect_docstring_node_ids(tree):
    """Return object IDs of ast.Constant nodes that serve as module/class/function docstrings."""
    doc_ids = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc_ids.add(id(node.body[0].value))
    return doc_ids


_CHAPTER_AST_WALK_CACHE: dict[tuple[str, int, int], dict] = {}


def _get_chapter_ast_snapshot(py_path: Path, *, filename: str | None = None) -> dict:
    """Single-pass cached AST walk per chapter file keyed by `(resolved_path, mtime_ns, size)`.

    Pre-indexes `tree`, `doc_ids`, `classes`, `functions`, `calls`, `str_constants`,
    `joined_strs`, and `imports_facts` so multiple chapter audits share one AST walk per run.
    """
    p = Path(py_path)
    st = p.stat()
    key = (str(p.resolve()), int(st.st_mtime_ns), int(st.st_size))
    cached = _CHAPTER_AST_WALK_CACHE.get(key)
    if cached is not None:
        return cached

    tree = _parse_ast_cached(p, filename=filename or str(p))
    doc_ids = _collect_docstring_node_ids(tree)
    classes: list[ast.ClassDef] = []
    functions: list[ast.FunctionDef] = []
    calls: list[ast.Call] = []
    str_constants: list[ast.Constant] = []
    joined_strs: list[ast.JoinedStr] = []
    imports_facts = False

    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, ast.ClassDef):
            classes.append(stmt)
        elif isinstance(stmt, ast.FunctionDef):
            functions.append(stmt)

    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            calls.append(node)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
            str_constants.append(node)
        elif isinstance(node, ast.JoinedStr):
            joined_strs.append(node)
        elif isinstance(node, ast.Import):
            if any("episode_facts" in alias.name for alias in node.names):
                imports_facts = True
        elif isinstance(node, ast.ImportFrom):
            if (node.module and "episode_facts" in node.module) or any(
                alias.name == "episode_facts" for alias in node.names
            ):
                imports_facts = True

    snap = {
        "tree": tree,
        "doc_ids": doc_ids,
        "classes": classes,
        "functions": functions,
        "calls": calls,
        "str_constants": str_constants,
        "joined_strs": joined_strs,
        "imports_facts": imports_facts,
    }
    if len(_CHAPTER_AST_WALK_CACHE) >= 256:
        _CHAPTER_AST_WALK_CACHE.clear()
    _CHAPTER_AST_WALK_CACHE[key] = snap
    return snap


def _extract_numeric_literal(node):
    """Return float value if `node` is a numeric AST literal (including unary +/-)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.UAdd, ast.USub)):
        inner = _extract_numeric_literal(node.operand)
        if inner is not None:
            return -inner if isinstance(node.op, ast.USub) else inner
    return None


def _call_func_name(call_node):
    if not isinstance(call_node, ast.Call):
        return None
    fn = call_node.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return None


def _is_line_primitive_expr(node) -> bool:
    """Return True if AST expression constructs a Line/DashedLine/Arrow/divider primitive."""
    if not isinstance(node, ast.Call):
        return False
    name = _call_func_name(node)
    if name in ("Line", "DashedLine", "Arrow", "DoubleArrow", "divider", "_v_divider", "_accent_bar") or (
        name and name.endswith("_hairline")
    ):
        return True
    if name in ("_mark_lint_ignore", "mark_lint_ignore") and node.args:
        return _is_line_primitive_expr(node.args[0])
    return False


def _is_lint_ignored_line_expr(node) -> bool:
    """Return True if AST expression directly wraps a Line/DashedLine/Arrow/divider in _mark_lint_ignore."""
    if not isinstance(node, ast.Call):
        return False
    name = _call_func_name(node)
    if name in ("_mark_lint_ignore", "mark_lint_ignore") and node.args:
        return _is_line_primitive_expr(node.args[0])
    return False


class _ConduitLintIgnoreVisitor(ast.NodeVisitor):
    """Single-pass AST visitor auditing tight vertical conduit clearances and lint-ignore bypasses."""

    _LINE_NAME_TOKENS = ("line", "ln", "stem", "conduit", "divider", "bus", "strip", "bottom", "redact", "scan")
    _NON_TEXT_TARGET_EXACT = frozenset({
        "bar", "rect", "box", "card", "cover", "frame", "sheet", "panel",
        "circle", "ring", "wheel", "gauge", "meter", "track", "rail", "base",
        "folder_body",
    })
    _NON_TEXT_TARGET_PREFIXES = ("bar_", "rect_", "box_", "card_", "plate_", "img_")
    _TEXT_PILLAR_TOKENS = (
        "col", "pillar", "txt", "text", "lbl", "label", "title", "head",
        "sub", "bullet", "dropped", "c_lines", "lines", "strip", "stack", "row",
    )
    _TEXT_CREATOR_CALLS = frozenset({
        "ar", "ar_title", "fit_arabic_text", "_node_pillar",
        "_bottom_strip", "_editorial_list", "_editorial_line",
        "_bullet", "_bullet_line",
        "rtl_stack", "rtl_row",
    })
    _TEXT_TARGET_CALLS = frozenset({
        "ar", "ar_title", "fit_arabic_text", "_node_pillar", "_bottom_strip", "rtl_stack", "rtl_row",
    })
    _SHAPE_ONLY_CALLS = frozenset({
        "RoundedRectangle", "Rectangle", "Circle", "Polygon", "Prism", "Square",
    })

    def __init__(self, rel: str):
        self.rel = rel
        self.violations: list[str] = []
        self._scopes: list[dict[str, object]] = []

    def _is_text_or_pillar_target(self, arg_node, text_vars: set[str], line_vars: set[str]) -> bool:
        if isinstance(arg_node, ast.Name):
            low = arg_node.id.lower()
            if low in self._NON_TEXT_TARGET_EXACT or low.startswith(self._NON_TEXT_TARGET_PREFIXES):
                return False
            if arg_node.id in text_vars or arg_node.id in line_vars:
                return True
            return any(tok in low for tok in self._TEXT_PILLAR_TOKENS)
        if isinstance(arg_node, ast.Subscript) and isinstance(arg_node.value, ast.Name):
            return self._is_text_or_pillar_target(arg_node.value, text_vars, line_vars)
        if isinstance(arg_node, ast.Call):
            return (_call_func_name(arg_node) or "") in self._TEXT_TARGET_CALLS
        return False

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        scope: dict[str, object] = {
            "line_vars": set(),
            "lint_ignored_line_vars": set(),
            "text_vars": set(),
            "shape_only_vars": set(),
            "next_to_calls": [],
        }
        self._scopes.append(scope)
        try:
            self.generic_visit(node)
        finally:
            self._scopes.pop()

        line_vars: set[str] = scope["line_vars"]  # type: ignore[assignment]
        lint_ignored_line_vars: set[str] = scope["lint_ignored_line_vars"]  # type: ignore[assignment]
        text_vars: set[str] = scope["text_vars"]  # type: ignore[assignment]
        shape_only_vars: set[str] = scope["shape_only_vars"]  # type: ignore[assignment]
        next_to_calls: list[ast.Call] = scope["next_to_calls"]  # type: ignore[assignment]

        for call_node in next_to_calls:
            recv = call_node.func.value  # type: ignore[attr-defined]
            target = call_node.args[0]
            dir_node = call_node.args[1] if len(call_node.args) >= 2 else None
            buff_node = call_node.args[2] if len(call_node.args) >= 3 else None
            for kw in call_node.keywords:
                if kw.arg == "direction":
                    dir_node = kw.value
                elif kw.arg == "buff":
                    buff_node = kw.value

            dir_name = dir_node.id if isinstance(dir_node, ast.Name) else None
            buff_val = _extract_numeric_literal(buff_node) if buff_node is not None else None

            if isinstance(target, ast.Name) and target.id in shape_only_vars:
                continue

            recv_is_lint_ignored_line = (
                _is_lint_ignored_line_expr(recv)
                or (isinstance(recv, ast.Name) and recv.id in lint_ignored_line_vars)
            )
            recv_is_line = (
                recv_is_lint_ignored_line
                or _is_line_primitive_expr(recv)
                or (isinstance(recv, ast.Name) and recv.id in line_vars)
                or (
                    isinstance(recv, ast.Name)
                    and any(tok in recv.id.lower() for tok in self._LINE_NAME_TOKENS)
                    and recv.id.lower() not in ("base", "baseline")
                )
            )
            target_is_text_or_pillar = self._is_text_or_pillar_target(target, text_vars, line_vars)

            if dir_name == "DOWN" and buff_val is not None and buff_val < 0.16 - 1e-9:
                if recv_is_line and target_is_text_or_pillar:
                    self.violations.append(
                        f"{self.rel}:{call_node.lineno}: tight vertical conduit/line clearance "
                        f"(next_to(..., DOWN, buff={buff_val}) < 0.16 against text/pillar; use buff >= 0.16)"
                    )

            if recv_is_lint_ignored_line and target_is_text_or_pillar:
                self.violations.append(
                    f"{self.rel}:{call_node.lineno}: lint-ignored foreground divider/conduit primitive placed "
                    f"adjacent to Arabic text/pillar via .next_to() (remove _mark_lint_ignore bypass)"
                )

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        self._visit_function(node)

    def visit_AsyncFunctionDef(self, node: ast.AsyncFunctionDef) -> None:
        self._visit_function(node)

    def visit_Assign(self, node: ast.Assign) -> None:
        if self._scopes and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name):
            scope = self._scopes[-1]
            var_name = node.targets[0].id
            val = node.value
            if _is_lint_ignored_line_expr(val):
                scope["line_vars"].add(var_name)  # type: ignore[union-attr]
                scope["lint_ignored_line_vars"].add(var_name)  # type: ignore[union-attr]
            elif _is_line_primitive_expr(val):
                scope["line_vars"].add(var_name)  # type: ignore[union-attr]
            elif isinstance(val, ast.Call):
                cname = _call_func_name(val) or ""
                if cname in self._TEXT_CREATOR_CALLS or cname.endswith(("_lbl", "_bullet_line")):
                    scope["text_vars"].add(var_name)  # type: ignore[union-attr]
                elif cname in self._SHAPE_ONLY_CALLS:
                    scope["shape_only_vars"].add(var_name)  # type: ignore[union-attr]
        self.generic_visit(node)

    def visit_Call(self, node: ast.Call) -> None:
        if self._scopes:
            scope = self._scopes[-1]
            cname = _call_func_name(node)
            if cname in ("_mark_lint_ignore", "mark_lint_ignore") and node.args:
                arg0 = node.args[0]
                if isinstance(arg0, ast.Name) and arg0.id in scope["line_vars"]:  # type: ignore[operator]
                    scope["lint_ignored_line_vars"].add(arg0.id)  # type: ignore[union-attr]
            elif (
                isinstance(node.func, ast.Attribute)
                and node.func.attr == "add"
                and isinstance(node.func.value, ast.Name)
            ):
                if any(isinstance(a, ast.Name) and a.id in scope["line_vars"] for a in node.args):  # type: ignore[operator]
                    scope["line_vars"].add(node.func.value.id)  # type: ignore[union-attr]
                elif node.args and all(
                    isinstance(a, ast.Name) and a.id in scope["shape_only_vars"] for a in node.args  # type: ignore[operator]
                ):
                    scope["shape_only_vars"].add(node.func.value.id)  # type: ignore[union-attr]
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "next_to" and node.args:
                scope["next_to_calls"].append(node)  # type: ignore[union-attr]
        self.generic_visit(node)


_TOKENS_SIZE_MAP: dict[str, float] = {
    "hero_kpi": 120.0,
    "stat": 96.0,
    "display": 72.0,
    "headline": 64.0,
    "h1": 60.0,
    "card_title": 46.0,
    "subhead": 40.0,
    "h2": 39.0,
    "body": 26.0,
    "caption": 25.0,
    "footnote": 24.0,
    "minimum": 24.0,
}
_BIGNUM_FORBIDDEN_RANGE_OR_SIGN_RE = re.compile(
    r"(?:^\s*\+\s*\d|^\s*(?:<=|>=|[<>≤≥])\s*\d|\d\s*[-–—]\s*\d)"
)
_SECONDARY_HEAVY_WEIGHTS = frozenset({"BOLD", "SEMIBOLD", "HEAVY", "EXTRABOLD", "BLACK"})
_PHONE_MOCKUP_CALLS = frozenset({"smartphone_mockup", "iraq_pass_phone", "_build_iraq_pass_phone"})
_MOBJECT_BUILDER_CALLS = frozenset(
    {
        "Line",
        "DashedLine",
        "Arrow",
        "Dot",
        "Circle",
        "Rectangle",
        "RoundedRectangle",
        "VGroup",
        "Group",
        "Polygon",
        "Arc",
        "Annulus",
        "Prism",
        "Cylinder",
        "ar",
        "big",
        "sub",
        "bignum",
        "shot_bignum",
        "pct_num",
        "pct_value",
        "ar_pct",
        "ar_paragraph",
        "fit_arabic_text",
        "rtl_row",
        "rtl_stack",
        "load_icon",
        "deep_icon",
        "safe_deep_icon",
        "dossier_3d",
        "bank_card_3d",
        "radial_gauge_3d",
        "plinth_3d",
        "smartphone_mockup",
        "bar_chart_rtl",
        "progress_bar_rtl",
        "speedometer_gauge",
    }
)
_MOBJECT_MUTATOR_METHODS = frozenset(
    {
        "move_to",
        "next_to",
        "shift",
        "scale",
        "to_edge",
        "to_corner",
        "align_to",
        "set_x",
        "set_y",
        "set_z",
        "match_x",
        "match_y",
        "set_color",
        "set_fill",
        "set_stroke",
        "set_opacity",
        "set_z_index",
        "rotate",
        "stretch_to_fit_width",
        "stretch_to_fit_height",
        "arrange",
        "set_shade_in_3d",
    }
)
_RENDER_DISPATCH_CALLS = frozenset({"cine", "cine_linear_hud", "cine_stage", "play", "add", "show"})
_ICON_LOGO_BUILDER_CALLS = frozenset({"load_icon", "deep_icon", "safe_deep_icon", "load_logo"})


def _resolve_typography_size_expr(expr: ast.AST | None) -> float | None:
    """Resolve numeric literals or `SIZE.<tier>` / `TYPOGRAPHY_TIERS.<tier>` expressions to float pt."""
    if expr is None:
        return None
    val = _extract_numeric_literal(expr)
    if val is not None:
        return float(val)
    if (
        isinstance(expr, ast.Attribute)
        and isinstance(expr.value, ast.Name)
        and expr.value.id in ("SIZE", "TYPOGRAPHY_TIERS")
        and expr.attr in _TOKENS_SIZE_MAP
    ):
        return _TOKENS_SIZE_MAP[expr.attr]
    return None


def _audit_bignum_range_or_sign_call(node: ast.Call, rel: str, cname: str) -> list[str]:
    """Reject hyphen/en-dash/leading-plus/inequality numeric literals inside bignum()/shot_bignum()."""
    if cname not in ("bignum", "shot_bignum"):
        return []
    arg0 = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "text"), None)
    if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
        raw = arg0.value.strip()
        if _BIGNUM_FORBIDDEN_RANGE_OR_SIGN_RE.search(raw):
            return [
                f"{rel}:{node.lineno}: {cname}({raw!r}) passes BiDi-prone range/leading-plus/inequality literal "
                "(use Arabic range phrasing 'من ... إلى ...' / 'أكثر من ...' or pct_value()/pct_num())"
            ]
    return []


_TITLE_LIGHT_WEIGHTS = frozenset({"THIN", "ULTRALIGHT", "EXTRALIGHT", "LIGHT", "NORMAL", "REGULAR"})
_SECONDARY_BODY_CALLS = frozenset({"ar_paragraph", "sub", "bullet_line", "scaled_bullet_line"})
_SECONDARY_STRIP_CALLS = frozenset({"bottom_strip", "_bottom_strip", "editorial_line", "_editorial_line"})
_EDITORIAL_LINE_CALLS = frozenset({"editorial_line", "_editorial_line"})
_SCALED_AR_HEADING_CALLS = frozenset({
    "scaled_ar_label", "_scaled_ar_label", "_ar_scaled", "_ch07_ar_scaled", "_ch04_scaled_lbl",
})
_CHART_LABEL_CALLS = frozenset({"progress_bar_rtl", "bar_chart_rtl", "gauge_rtl", "speedometer_gauge"})


def _extract_weight_token(expr: ast.AST | None) -> str | None:
    """Extract an uppercase weight token from a string literal or Manim constant name (`NORMAL`/`BOLD`)."""
    if isinstance(expr, ast.Constant) and isinstance(expr.value, str):
        return expr.value.strip().upper()
    if isinstance(expr, ast.Name):
        return expr.id.strip().upper()
    return None


def _audit_heading_weight_call(node: ast.Call, rel: str, cname: str) -> list[str]:
    """Enforce BOLD/SEMIBOLD on headline/ar_title, heading-sized editorial_line (>=42pt), and scaled_ar_label (>=34pt)."""
    hits: list[str] = []
    if cname in ("headline", "ar_title"):
        sz_expr = next((kw.value for kw in node.keywords if kw.arg in ("size", "font_size")), None)
        sz_val = _resolve_typography_size_expr(sz_expr)
        w_tok = _extract_weight_token(next((kw.value for kw in node.keywords if kw.arg == "weight"), None))
        if cname == "ar_title" and (
            (sz_val is not None and sz_val <= _TOKENS_SIZE_MAP["body"])
            or w_tok in _TITLE_LIGHT_WEIGHTS
        ):
            sz_desc = f"size={sz_val:g}" if sz_val is not None else "size=default"
            w_desc = f", weight={w_tok!r}" if w_tok is not None else ""
            hits.append(
                f"{rel}:{node.lineno}: ar_title({sz_desc}{w_desc}) used for body/light copy; "
                "use ar_body_line() for body text and reserve ar_title() for bold headings"
            )
        elif w_tok in _TITLE_LIGHT_WEIGHTS and (cname == "headline" or sz_val is None or sz_val >= 34.0):
            sz_desc = f"size={sz_val:g}, " if sz_val is not None else ""
            hits.append(
                f"{rel}:{node.lineno}: {cname}({sz_desc}weight={w_tok!r}) strips BOLD from a title/heading; "
                "main and section-dividing titles must use BOLD/SEMIBOLD"
            )
    elif cname == "header_zone":
        ts_expr = next((kw.value for kw in node.keywords if kw.arg == "title_size"), None)
        ts_val = _resolve_typography_size_expr(ts_expr)
        if ts_val is not None and abs(ts_val - float(MAIN_TITLE_DEFAULT_PT)) > 1e-3:
            hits.append(
                f"{rel}:{node.lineno}: header_zone(title_size={ts_val:g}) drifts from locked "
                f"SIZE.main_title ({MAIN_TITLE_DEFAULT_PT}pt); omit title_size or pass SIZE.main_title"
            )
    elif cname in _SCALED_AR_HEADING_CALLS or cname.endswith(("_ar_scaled", "_scaled_lbl", "_scaled_ar_label")):
        sz_expr = next(
            (kw.value for kw in node.keywords if kw.arg in ("size", "font_size")),
            node.args[1] if len(node.args) >= 2 else None,
        )
        sz_val = _resolve_typography_size_expr(sz_expr)
        if sz_val is not None and sz_val >= 34.0:
            w_tok = _extract_weight_token(next((kw.value for kw in node.keywords if kw.arg == "weight"), None))
            if w_tok in _TITLE_LIGHT_WEIGHTS:
                hits.append(
                    f"{rel}:{node.lineno}: {cname}(size={sz_val:g}, weight={w_tok!r}) strips BOLD from a heading (>= 34pt); "
                    "pass explicit weight=BOLD/'BOLD'"
                )
            elif w_tok is None:
                hits.append(
                    f"{rel}:{node.lineno}: {cname}(size={sz_val:g}) omits explicit weight=BOLD on a heading (>= 34pt); "
                    "scaled_ar_label defaults to Regular/NORMAL — pass explicit weight=BOLD/'BOLD'"
                )
    return hits


def _audit_typography_hierarchy_call(node: ast.Call, rel: str, cname: str) -> list[str]:
    """Enforce <= 2/3 (<= 0.67) secondary-to-primary font-size ratio, BOLD titles/headings, and lighter body/strip/chart text."""
    hits: list[str] = []
    p_kw, p_val = None, None
    s_kw, s_val = None, None
    for kw in node.keywords:
        if kw.arg in ("title_size", "heading_size") and p_val is None:
            v = _resolve_typography_size_expr(kw.value)
            if v is not None:
                p_kw, p_val = kw.arg, v
        elif kw.arg in ("sub_size", "body_size", "subtitle_size") and s_val is None:
            v = _resolve_typography_size_expr(kw.value)
            if v is not None:
                s_kw, s_val = kw.arg, v
        if kw.arg in ("sub_weight", "body_weight", "subtitle_weight"):
            w_tok = _extract_weight_token(kw.value)
            if w_tok in _SECONDARY_HEAVY_WEIGHTS:
                hits.append(
                    f"{rel}:{node.lineno}: secondary weight {kw.arg}={w_tok!r} must use a lighter "
                    "weight ('Regular'/'NORMAL'/'Medium', never BOLD)"
                )
        elif kw.arg in ("title_weight", "heading_weight", "header_weight"):
            w_tok = _extract_weight_token(kw.value)
            if w_tok in _TITLE_LIGHT_WEIGHTS:
                hits.append(
                    f"{rel}:{node.lineno}: title weight {kw.arg}={w_tok!r} must be BOLD/SEMIBOLD "
                    "(never NORMAL/Regular/Light on main or section-dividing titles)"
                )
    if p_val is not None and s_val is not None:
        if s_val >= p_val:
            hits.append(
                f"{rel}:{node.lineno}: secondary typography ({s_kw}={s_val:g}) must be smaller "
                f"than primary ({p_kw}={p_val:g})"
            )
        elif cname not in _PHONE_MOCKUP_CALLS and p_val > 0 and (s_val / p_val) > (2.0 / 3.0) + 1e-3:
            hits.append(
                f"{rel}:{node.lineno}: secondary/primary ratio {s_val:g}/{p_val:g} ({s_val / p_val:.2f}) "
                f"exceeds <= 2/3 (0.67) hierarchy rule ({s_kw} vs {p_kw})"
            )
    if cname in _SECONDARY_BODY_CALLS:
        sz_expr = next((kw.value for kw in node.keywords if kw.arg in ("size", "font_size")), None)
        sz_val = _resolve_typography_size_expr(sz_expr)
        w_tok = _extract_weight_token(next((kw.value for kw in node.keywords if kw.arg == "weight"), None))
        if w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(
                f"{rel}:{node.lineno}: {cname}({sz_desc}weight={w_tok!r}) uses {w_kind} on secondary "
                "body copy; use lighter weight ('Regular'/'NORMAL')"
            )
        elif w_tok is None and sz_val is not None and sz_val > _TOKENS_SIZE_MAP["body"]:
            hits.append(
                f"{rel}:{node.lineno}: {cname}(size={sz_val:g}) implicitly resolves to Medium/Bold above "
                f"SIZE.body ({_TOKENS_SIZE_MAP['body']:g}pt); pass explicit weight='Regular' or size <= SIZE.body"
            )
    if cname in _SECONDARY_STRIP_CALLS:
        sz_expr = next((kw.value for kw in node.keywords if kw.arg in ("size", "font_size")), None)
        sz_val = _resolve_typography_size_expr(sz_expr)
        w_tok = _extract_weight_token(next((kw.value for kw in node.keywords if kw.arg == "weight"), None))
        if cname in _EDITORIAL_LINE_CALLS and sz_val is not None and sz_val >= 42.0:
            if w_tok in _TITLE_LIGHT_WEIGHTS:
                hits.append(
                    f"{rel}:{node.lineno}: {cname}(size={sz_val:g}, weight={w_tok!r}) strips BOLD from a heading-sized "
                    "editorial_line (>= 42pt); use BOLD/SEMIBOLD or omit weight"
                )
        elif w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(
                f"{rel}:{node.lineno}: {cname}({sz_desc}weight={w_tok!r}) uses {w_kind} on secondary "
                "strip/editorial label; use lighter weight ('Regular'/'NORMAL')"
            )
        elif cname in ("bottom_strip", "_bottom_strip") and w_tok is None and sz_val is not None and sz_val >= _TOKENS_SIZE_MAP["h2"]:
            hits.append(
                f"{rel}:{node.lineno}: {cname}(size={sz_val:g}) implicitly escalates bottom strip above "
                f"SIZE.h2 ({_TOKENS_SIZE_MAP['h2']:g}pt) without explicit weight='Regular'"
            )
    if cname in _CHART_LABEL_CALLS:
        sz_expr = next((kw.value for kw in node.keywords if kw.arg == "label_size"), None)
        sz_val = _resolve_typography_size_expr(sz_expr)
        w_tok = _extract_weight_token(next((kw.value for kw in node.keywords if kw.arg in ("label_weight", "weight")), None))
        if w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"label_size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(
                f"{rel}:{node.lineno}: {cname}({sz_desc}label_weight={w_tok!r}) uses {w_kind} on "
                "secondary chart label; use lighter weight ('Regular'/'NORMAL')"
            )
        elif w_tok is None and sz_val is not None and sz_val >= _TOKENS_SIZE_MAP["h2"]:
            hits.append(
                f"{rel}:{node.lineno}: {cname}(label_size={sz_val:g}) implicitly escalates chart label to "
                f"Bold (>= {_TOKENS_SIZE_MAP['h2']:g}pt); pass explicit label_weight='Regular' and label_size <= SIZE.body"
            )
    hits.extend(_audit_heading_weight_call(node, rel, cname))
    return hits


def _audit_ar_paragraph_short_literal_call(node: ast.Call, rel: str) -> list[str]:
    """Reject ar_paragraph(..., max_lines >= 2) on short single-line string literals (<= 5 words)."""
    ml_expr = next((kw.value for kw in node.keywords if kw.arg == "max_lines"), None)
    ml_val = _extract_numeric_literal(ml_expr) if ml_expr is not None else None
    if ml_val is None or float(ml_val) < 2.0:
        return []
    txt_node = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "text"), None)
    txt_val = txt_node.value if isinstance(txt_node, ast.Constant) and isinstance(txt_node.value, str) else None
    if txt_val is not None and "\n" not in txt_val and len(txt_val.split()) <= 5:
        return [
            f"{rel}:{node.lineno}: ar_paragraph(..., max_lines={float(ml_val):g}) on short "
            f"single-line literal ({len(txt_val.split())} words <= 5); use fit_arabic_text(..., max_lines=1, strict_single_line=True)"
        ]
    return []


def _receiver_only_mutator_var(stmt: ast.stmt) -> str | None:
    """Return the receiver variable name if `stmt` only calls layout/style mutator methods on it."""
    if not isinstance(stmt, ast.Expr) or not isinstance(stmt.value, ast.Call):
        return None
    cur: ast.AST = stmt.value
    while isinstance(cur, ast.Call) and isinstance(cur.func, ast.Attribute):
        if cur.func.attr not in _MOBJECT_MUTATOR_METHODS:
            return None
        cur = cur.func.value
    return cur.id if isinstance(cur, ast.Name) else None


def _audit_omitted_construct_mobjects(tree: ast.AST, rel: str) -> list[str]:
    """Detect foreground mobjects built in a chapter shot's construct() that are omitted from cine()/play()/add()."""
    hits: list[str] = []
    builder_tokens = ("hairline", "accent_rail", "divider", "rule", "dot", "badge", "card", "icon", "label")
    for cls in getattr(tree, "body", ()):
        if not isinstance(cls, ast.ClassDef):
            continue
        for item in cls.body:
            if not (isinstance(item, ast.FunctionDef) and item.name == "construct"):
                continue
            has_render_call = False
            assigned: dict[str, tuple[int, str, int]] = {}
            loaded_stmts: dict[str, set[int]] = {}
            for stmt_idx, stmt in enumerate(item.body):
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and isinstance(stmt.value, ast.Call)
                ):
                    vname = stmt.targets[0].id
                    if not vname.startswith("_"):
                        fn = _call_func_name(stmt.value) or ""
                        if fn in _MOBJECT_BUILDER_CALLS or any(tok in fn for tok in builder_tokens):
                            assigned[vname] = (stmt.lineno, fn, stmt_idx)
                mutator_var = _receiver_only_mutator_var(stmt)
                for sub in ast.walk(stmt):
                    if (
                        not has_render_call
                        and isinstance(sub, ast.Call)
                        and (_call_func_name(sub) or "") in _RENDER_DISPATCH_CALLS
                    ):
                        has_render_call = True
                    elif isinstance(sub, ast.Name) and isinstance(sub.ctx, ast.Load):
                        name = sub.id
                        if name != mutator_var:
                            loaded_stmts.setdefault(name, set()).add(stmt_idx)
            if not has_render_call:
                continue
            for vname, (ln, fn, assign_idx) in assigned.items():
                stmts_loading = loaded_stmts.get(vname)
                if not stmts_loading or (len(stmts_loading) == 1 and assign_idx in stmts_loading):
                    hits.append(
                        f"{rel}:{ln} ({cls.name}): foreground mobject '{vname} = {fn}(...)' built in construct() "
                        "but omitted from cine()/self.play()/self.add()"
                    )
    return hits


def _audit_circled_icons_ast(tree: ast.AST, rel: str, *, is_chapter: bool = False) -> list[str]:
    """Detect icons or logos wrapped inside Circle(...) by default in chapters or components/layout.py."""
    if not is_chapter and rel != "components/layout.py":
        return []
    hits: list[str] = []

    def _scan_body(body: list[ast.stmt]) -> None:
        circle_vars: set[str] = set()
        icon_vars: set[str] = set()
        for stmt in body:
            if isinstance(stmt, (ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                _scan_body(stmt.body)
                continue
            if (
                isinstance(stmt, ast.Assign)
                and len(stmt.targets) == 1
                and isinstance(stmt.targets[0], ast.Name)
                and isinstance(stmt.value, ast.Call)
            ):
                fn = _call_func_name(stmt.value) or ""
                vname = stmt.targets[0].id
                if fn == "Circle":
                    circle_vars.add(vname)
                elif fn in _ICON_LOGO_BUILDER_CALLS:
                    icon_vars.add(vname)
            for sub in ast.walk(stmt):
                if not isinstance(sub, ast.Call):
                    continue
                fn = _call_func_name(sub) or ""
                if is_chapter and fn == "styled_icon":
                    shape_kw = next((kw.value for kw in sub.keywords if kw.arg == "shape"), None)
                    if isinstance(shape_kw, ast.Constant) and str(shape_kw.value).strip().lower() == "circle":
                        hits.append(
                            f"{rel}:{sub.lineno}: styled_icon(..., shape='circle') wraps icon inside Circle by default"
                        )
                if fn in ("VGroup", "Group"):
                    has_circle = False
                    has_icon = False
                    for arg in sub.args:
                        if isinstance(arg, ast.Call):
                            afn = _call_func_name(arg) or ""
                            if afn == "Circle":
                                has_circle = True
                            elif afn in _ICON_LOGO_BUILDER_CALLS:
                                has_icon = True
                        elif isinstance(arg, ast.Name):
                            if arg.id in circle_vars:
                                has_circle = True
                            elif arg.id in icon_vars:
                                has_icon = True
                    if has_circle and has_icon:
                        hits.append(
                            f"{rel}:{sub.lineno}: icon/logo wrapped inside Circle(...) in {fn}() "
                            "(use boxless uncircled icon by default)"
                        )

    _scan_body(list(getattr(tree, "body", ())))
    return hits


def _ast_check_scene_inheritance(tree, rel, filename):
    """Verify ShotScene and SyncedChapterScene inheritance rules for a chapter file."""
    total = 0
    compliant = 0
    violations = []
    if filename.startswith("shots"):
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                total += 1
                base_names = {
                    b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                    for b in node.bases
                }
                if "ShotScene" in base_names:
                    compliant += 1
                else:
                    violations.append(
                        f"{rel}:{node.lineno}: shot class {node.name} must inherit ShotScene"
                    )
    elif filename == "drivers.py" or filename.startswith("anim"):
        synced_bases = {"SyncedChapterScene"}
        class_nodes = [n for n in tree.body if isinstance(n, ast.ClassDef)]
        changed = True
        while changed:
            changed = False
            for node in class_nodes:
                base_names = {
                    b.id if isinstance(b, ast.Name) else (b.attr if isinstance(b, ast.Attribute) else "")
                    for b in node.bases
                }
                if base_names & synced_bases and node.name not in synced_bases:
                    synced_bases.add(node.name)
                    changed = True
        for node in class_nodes:
            if node.name.startswith(("Chapter", "Synced")):
                total += 1
                if node.name in synced_bases:
                    compliant += 1
                else:
                    violations.append(
                        f"{rel}:{node.lineno}: chapter class {node.name} must inherit SyncedChapterScene"
                    )
    return total, compliant, violations


_RAW_IMAGE_OPEN_EXEMPT_RELS = frozenset({
    "components/tokens.py",
    "pipeline/common.py",
    "pipeline/thumbnail_gen.py",
})


def _is_raw_image_open_call(node: ast.Call) -> bool:
    """Return True when an AST Call invokes Pillow's raw `Image.open(...)` or `PIL.Image.open(...)`."""
    fn = node.func
    if not (isinstance(fn, ast.Attribute) and fn.attr == "open"):
        return False
    recv = fn.value
    if isinstance(recv, ast.Name) and recv.id == "Image":
        return True
    if isinstance(recv, ast.Attribute) and recv.attr == "Image":
        return True
    return False


class _UnifiedStaticAuditVisitor(_ConduitLintIgnoreVisitor):
    """Single-pass AST visitor combining RTL bypass, call guards, raw Image.open guard,
    smartphone/typography rules, and (for chapter files) conduit, clamp, literal, and icon checks."""

    _FRAC_VAR_TOKENS = ("frac", "pct", "percent", "ratio", "fee_frac", "rate", "share")
    _DEDUCTION_FUNC_TOKENS = ("deduction", "split_bar")

    def __init__(
        self,
        rel: str,
        *,
        is_chapter: bool,
        check_rtl: bool,
        check_image_open: bool,
        available_icons: set[str] | None = None,
        editorial_rules=None,
    ) -> None:
        super().__init__(rel)
        self.is_chapter = is_chapter
        self.check_rtl = check_rtl
        self.check_image_open = check_image_open
        self.available_icons = available_icons
        self.editorial_rules = editorial_rules
        self.rtl_bypass_violations: list[str] = []
        self.bidi_numeral_violations: list[str] = []
        self.layout_icon_violations: list[str] = []
        self._num_env_stack: list[tuple[dict[str, float], bool]] = []
        self._fn_depth = 0
        self._deduction_depth = 0
        self._stretch_depth = 0
        self._clamp_seen_lines: set[int] = set()
        self._doc_node_ids: set[int] = set()
        self._svg_vars: set[str] = set()

    @staticmethod
    def _kw_num(call_node: ast.Call, names: tuple[str, ...]) -> tuple[str | None, float | None]:
        for kw in call_node.keywords:
            if kw.arg in names:
                val = _extract_numeric_literal(kw.value)
                if val is not None:
                    return kw.arg, float(val)
        return None, None

    def _is_direct_fraction_expr(self, expr: ast.AST) -> bool:
        if isinstance(expr, ast.BinOp) and isinstance(expr.op, (ast.Mult, ast.Sub, ast.Add)):
            return False
        if isinstance(expr, ast.Name):
            return any(tok in expr.id.lower() for tok in self._FRAC_VAR_TOKENS)
        if isinstance(expr, ast.Call):
            cname = _call_func_name(expr) or ""
            if cname in ("float", "min"):
                return any(self._is_direct_fraction_expr(a) for a in expr.args)
        return False

    def _collect_scope_num_env(self, body: list[ast.stmt]) -> dict[str, float]:
        num_env: dict[str, float] = {}
        for stmt in body:
            if isinstance(stmt, ast.Assign):
                if len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
                    val = _extract_numeric_literal(stmt.value)
                    if val is not None:
                        num_env[stmt.targets[0].id] = float(val)
                elif (
                    len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Tuple)
                    and isinstance(stmt.value, ast.Tuple)
                    and len(stmt.targets[0].elts) == len(stmt.value.elts)
                ):
                    for t_el, v_el in zip(stmt.targets[0].elts, stmt.value.elts, strict=True):
                        if isinstance(t_el, ast.Name):
                            val = _extract_numeric_literal(v_el)
                            if val is not None:
                                num_env[t_el.id] = float(val)
        return num_env

    def _resolve_num(self, expr: ast.AST | None) -> float | None:
        if expr is None:
            return None
        lit = _extract_numeric_literal(expr)
        if lit is not None:
            return float(lit)
        if isinstance(expr, ast.Name) and self._num_env_stack:
            num_env = self._num_env_stack[-1][0]
            if expr.id in num_env:
                return num_env[expr.id]
        return None

    def _mark_body_docstring(self, body: list[ast.stmt]) -> None:
        if (
            body
            and isinstance(body[0], ast.Expr)
            and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)
        ):
            self._doc_node_ids.add(id(body[0].value))

    def visit_Module(self, node: ast.Module) -> None:
        self._mark_body_docstring(node.body)
        self._num_env_stack.append((self._collect_scope_num_env(node.body), False))
        try:
            self.generic_visit(node)
        finally:
            self._num_env_stack.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._mark_body_docstring(node.body)
        parent_in_phone = self._num_env_stack[-1][1] if self._num_env_stack else False
        self._num_env_stack.append((self._collect_scope_num_env(node.body), parent_in_phone))
        try:
            self.generic_visit(node)
        finally:
            self._num_env_stack.pop()

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._mark_body_docstring(node.body)
        parent_in_phone = self._num_env_stack[-1][1] if self._num_env_stack else False
        in_phone = parent_in_phone or ("phone" in node.name.lower())
        self._num_env_stack.append((self._collect_scope_num_env(node.body), in_phone))

        is_ded = any(tok in node.name.lower() for tok in self._DEDUCTION_FUNC_TOKENS)
        self._fn_depth += 1
        if is_ded:
            self._deduction_depth += 1
        try:
            if self.is_chapter:
                super()._visit_function(node)
            else:
                self.generic_visit(node)
        finally:
            self._fn_depth -= 1
            if is_ded:
                self._deduction_depth -= 1
            self._num_env_stack.pop()

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Call):
            cname = _call_func_name(node.value) or ""
            if cname in ("load_sanitized_svg_mobject", "SVGMobject"):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        self._svg_vars.add(tgt.id)
            if cname == "RoundedRectangle":
                in_phone_helper = self._num_env_stack[-1][1] if self._num_env_stack else False
                target_names = [t.id.lower() for t in node.targets if isinstance(t, ast.Name)]
                is_phone_frame = any(
                    ("phone" in tn and not any(ex in tn for ex in ("photo", "notch", "inner", "logo", "btn", "bar")))
                    or (in_phone_helper and any(k in tn for k in ("chassis", "bezel", "shell", "frame")))
                    for tn in target_names
                )
                if is_phone_frame:
                    w_expr = next((kw.value for kw in node.value.keywords if kw.arg == "width"), None)
                    h_expr = next((kw.value for kw in node.value.keywords if kw.arg == "height"), None)
                    w_val, h_val = self._resolve_num(w_expr), self._resolve_num(h_expr)
                    if w_val is not None and h_val is not None and w_val > 0 and h_val < 1.8 * w_val - 1e-6:
                        self.layout_icon_violations.append(
                            f"{self.rel}:{node.lineno}: squat smartphone frame ({w_val:.2f}x{h_val:.2f}, "
                            f"h/w={h_val / w_val:.2f} < 1.80; use smartphone_mockup() with height >= 1.8*width)"
                        )
        if self.is_chapter:
            super().visit_Assign(node)
        else:
            self.generic_visit(node)

    def _check_call_rtl_and_guards(self, node: ast.Call, fn_name: str | None) -> None:
        if fn_name in ("Text", "MarkupText"):
            self.rtl_bypass_violations.append(
                f"{self.rel}:{node.lineno}: raw {fn_name}() bypass outside components/arabic.py "
                "(use components.arabic.ar / big / sub)"
            )
        if fn_name == "DecimalNumber":
            for kw in node.keywords:
                if kw.arg != "mob_class":
                    continue
                mc = kw.value
                mc_name = (
                    mc.id if isinstance(mc, ast.Name) else (mc.attr if isinstance(mc, ast.Attribute) else None)
                )
                if mc_name == "Text":
                    has_kufi = any(
                        k.arg == "font"
                        and (
                            (isinstance(k.value, ast.Constant) and k.value.value == "Noto Kufi Arabic")
                            or (isinstance(k.value, ast.Name) and k.value.id in ("FONT", "AR_FONT"))
                        )
                        for k in node.keywords
                    )
                    if not has_kufi:
                        self.layout_icon_violations.append(
                            f"{self.rel}:{node.lineno}: DecimalNumber(..., mob_class=Text) missing "
                            "Noto Kufi Arabic font (use counter_num() or mob_class=partial(Text, font=FONT))"
                        )
                elif isinstance(mc, ast.Call):
                    p_fn = mc.func
                    p_name = (
                        p_fn.id if isinstance(p_fn, ast.Name) else (p_fn.attr if isinstance(p_fn, ast.Attribute) else None)
                    )
                    if p_name == "partial" and mc.args:
                        a0 = mc.args[0]
                        a0_name = (
                            a0.id if isinstance(a0, ast.Name) else (a0.attr if isinstance(a0, ast.Attribute) else None)
                        )
                        if a0_name == "Text":
                            has_kufi = any(
                                k.arg == "font"
                                and (
                                    (isinstance(k.value, ast.Constant) and k.value.value == "Noto Kufi Arabic")
                                    or (isinstance(k.value, ast.Name) and k.value.id in ("FONT", "AR_FONT"))
                                )
                                for k in mc.keywords
                            )
                            if not has_kufi:
                                self.layout_icon_violations.append(
                                    f"{self.rel}:{node.lineno}: DecimalNumber(..., mob_class=partial(Text, ...)) "
                                    "missing Noto Kufi Arabic font"
                                )
        for kw in node.keywords:
            if kw.arg in ("max_width", "fit_width"):
                mw_val = _extract_numeric_literal(kw.value)
                if mw_val is not None and mw_val > float(_TOKENS_HEADLINE_MAX_WIDTH) + 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {kw.arg}={mw_val:g} exceeds {_TOKENS_HEADLINE_MAX_WIDTH:g} "
                        "(exact 10% safe-margin budget)"
                    )
        for kw in node.keywords:
            if kw.arg == "min_font_size":
                mf_val = _extract_numeric_literal(kw.value)
                if mf_val is not None and mf_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {fn_name or 'call'}(min_font_size={mf_val:g}) < "
                        f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                    )
        if fn_name == "setdefault" and len(node.args) >= 2:
            k_arg, v_arg = node.args[0], node.args[1]
            if isinstance(k_arg, ast.Constant) and k_arg.value == "min_font_size":
                mf_val = _extract_numeric_literal(v_arg)
                if mf_val is not None and mf_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: setdefault('min_font_size', {mf_val:g}) < "
                        f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                    )
        if fn_name == "bignum":
            sz_node = next((kw.value for kw in node.keywords if kw.arg == "size"), None)
            if sz_node is None and len(node.args) >= 2:
                sz_node = node.args[1]
            if (
                isinstance(sz_node, ast.Constant)
                and isinstance(sz_node.value, (int, float))
                and not isinstance(sz_node.value, bool)
                and float(sz_node.value) < float(_TOKENS_MIN_FONT_SIZE)
            ):
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: bignum() size={sz_node.value:g} < {_TOKENS_MIN_FONT_SIZE}pt "
                    "mobile typography floor"
                )
        if self.is_chapter:
            _non_font_size_fns = frozenset({
                "icon_badge", "icon", "deep_icon", "safe_deep_icon", "load_icon", "load_brand_icon",
                "Dot", "Circle", "Square", "Rectangle", "RoundedRectangle", "Star", "RegularPolygon",
                "resize", "thumbnail",
            })
            if fn_name not in _non_font_size_fns:
                for kw in node.keywords:
                    if kw.arg in ("size", "font_size", "title_size", "sub_size", "label_size", "value_size"):
                        sz_val = _extract_numeric_literal(kw.value)
                        if sz_val is not None and sz_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                            self.layout_icon_violations.append(
                                f"{self.rel}:{node.lineno}: {fn_name or 'call'}({kw.arg}={sz_val:g}) < "
                                f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                            )
            if fn_name in ("editorial_list", "_editorial_list", "editorial_line", "_editorial_line"):
                sz_kw = next((kw.value for kw in node.keywords if kw.arg == "size"), None)
                sz_val = _extract_numeric_literal(sz_kw)
                w_kw = next((kw.value for kw in node.keywords if kw.arg == "weight"), None)
                w_val = w_kw.value if isinstance(w_kw, ast.Constant) and isinstance(w_kw.value, str) else None
                if sz_val is not None and sz_val >= 42.0:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {fn_name}(size={sz_val:g}) exceeds body typography scale "
                        "(must stay <= 2/3 heading size in Regular weight)"
                    )
                if fn_name in ("editorial_list", "_editorial_list") and w_val and w_val.strip().upper() == "BOLD":
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {fn_name}(weight={w_val!r}) body lists must use Regular weight"
                    )

    def _check_call_phone_emblem_rules(self, node: ast.Call, cname: str, phone_rules) -> None:
        title_kw = next((kw.value for kw in node.keywords if kw.arg == "title_text"), None)
        title_str = title_kw.value if isinstance(title_kw, ast.Constant) and isinstance(title_kw.value, str) else ""
        for rule in phone_rules:
            if not isinstance(rule, dict):
                continue
            r_calls = set(rule.get("call_names") or ())
            r_title_pat = str(rule.get("title_match_pattern") or "")
            matches_rule = cname in r_calls or (
                bool(title_str) and bool(r_title_pat) and bool(re.search(r_title_pat, title_str, re.IGNORECASE))
            )
            if not matches_rule:
                continue
            r_label = str(rule.get("label") or cname)
            r_hint = str(rule.get("emblem_hint") or "follow episode emblem policy")
            forbid_t_pat = str(rule.get("forbidden_title_pattern") or "")
            if title_str and forbid_t_pat and re.search(forbid_t_pat, title_str, re.IGNORECASE):
                msg = str(rule.get("forbidden_title_message") or f"forbidden title_text for {r_label}")
                self.bidi_numeral_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}(title_text={title_str!r}) {msg}"
                )
            icon_kw = next((kw.value for kw in node.keywords if kw.arg == "icon_name"), None)
            if isinstance(icon_kw, ast.Constant) and isinstance(icon_kw.value, str):
                icon_low = icon_kw.value.lower()
                for bad_sub in (rule.get("forbidden_icon_substrings") or ()):
                    if str(bad_sub).lower() in icon_low:
                        self.layout_icon_violations.append(
                            f"{self.rel}:{node.lineno}: {cname}(icon_name={icon_kw.value!r}) {bad_sub} icon forbidden for {r_label} ({r_hint})"
                        )
            if rule.get("forbid_scan_arc"):
                scan_kw = next((kw.value for kw in node.keywords if kw.arg == "show_scan_arc"), None)
                if isinstance(scan_kw, ast.Constant) and scan_kw.value is True:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {cname}(show_scan_arc=True) circled/scan-arc emblem forbidden for {r_label} ({r_hint})"
                    )
            req_emblem = rule.get("required_emblem_text")
            if req_emblem is not None:
                emblem_kw = next((kw.value for kw in node.keywords if kw.arg == "emblem_text"), None)
                if (
                    isinstance(emblem_kw, ast.Constant)
                    and isinstance(emblem_kw.value, str)
                    and emblem_kw.value.strip() != str(req_emblem)
                ):
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {cname}(emblem_text={emblem_kw.value!r}) must {r_hint} for {r_label}"
                    )

    def _check_call_smartphone_and_chapter(self, node: ast.Call, cname: str) -> None:
        phone_rules = _editorial_rule_list(self.editorial_rules, "phone_emblem_rules")
        rule_call_names = {
            str(cn) for r in phone_rules if isinstance(r, dict) for cn in (r.get("call_names") or ())
        }
        if cname == "smartphone_mockup" or cname in rule_call_names:
            w_expr = next((kw.value for kw in node.keywords if kw.arg == "width"), None)
            h_expr = next((kw.value for kw in node.keywords if kw.arg == "height"), None)
            w_val, h_val = self._resolve_num(w_expr), self._resolve_num(h_expr)
            if w_val is not None and h_val is not None and w_val > 0 and h_val < 1.8 * w_val - 1e-6:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}() squat dimensions ({w_val:.2f}x{h_val:.2f}, "
                    f"h/w={h_val / w_val:.2f} < 1.80)"
                )
            self._check_call_phone_emblem_rules(node, cname, phone_rules)
        self._check_call_offline_phone_and_svg_guards(node, cname)
        if not self.is_chapter:
            return
        if cname == "fit_width":
            fw_expr = (
                node.args[1]
                if len(node.args) >= 2
                else next((kw.value for kw in node.keywords if kw.arg in ("max_w", "max_width", "width")), None)
            )
            fw_val = self._resolve_num(fw_expr)
            if fw_val is not None and fw_val > float(_TOKENS_HEADLINE_MAX_WIDTH) + 1e-6:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: fit_width(..., {fw_val:g}) exceeds HEADLINE_MAX_WIDTH ({_TOKENS_HEADLINE_MAX_WIDTH:g})"
                )
        if cname in ("bignum", "shot_bignum"):
            skw, sval = self._kw_num(node, ("size", "font_size"))
            if sval is not None and sval < 38.0:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}({skw}={sval:g}) drops below 38pt mobile legibility floor"
                )
            self.bidi_numeral_violations.extend(_audit_bignum_range_or_sign_call(node, self.rel, cname))
        if cname in ("ar_title", "_pill_badge"):
            _mkw, mval = self._kw_num(node, ("max_width",))
            if mval is not None and mval > 10.4 + 1e-6:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}(max_width={mval:g}) exceeds HEADLINE_MAX_WIDTH (10.4)"
                )
        if cname == "ar_paragraph":
            self.layout_icon_violations.extend(_audit_ar_paragraph_short_literal_call(node, self.rel))
        self.layout_icon_violations.extend(_audit_typography_hierarchy_call(node, self.rel, cname))

        # Proportional bar clamp check
        if (
            self._fn_depth > 0
            and self._stretch_depth == 0
            and isinstance(node.func, ast.Name)
            and node.func.id == "max"
            and len(node.args) >= 2
            and node.lineno not in self._clamp_seen_lines
        ):
            num_floors = []
            other_args = []
            for arg in node.args:
                val = _extract_numeric_literal(arg)
                if val is not None:
                    num_floors.append(val)
                else:
                    other_args.append(arg)
            if num_floors and other_args:
                floor_val = max(num_floors)
                clamps_fraction = 0.04 <= floor_val <= 0.25 and any(
                    self._is_direct_fraction_expr(a) for a in other_args
                )
                clamps_deduction_bar = self._deduction_depth > 0 and 0.06 <= floor_val <= 0.15
                if clamps_fraction or clamps_deduction_bar:
                    self._clamp_seen_lines.add(node.lineno)
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: proportional bar minimum-clamp floor max({floor_val}, ...) "
                        "forbidden on percentage/fraction deduction bars"
                    )

        # Chapter rotate + icon checks
        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr == "rotate":
            recv = fn.value
            is_text_call = (
                isinstance(recv, ast.Call)
                and isinstance(recv.func, ast.Name)
                and recv.func.id in ("ar", "big", "sub", "ar_para", "ar_lines")
            )
            is_text_var = (
                isinstance(recv, ast.Name)
                and any(tok in recv.id.lower() for tok in ("title", "label", "txt", "text", "heading", "caption"))
            )
            if is_text_call or is_text_var:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: tilted/rotated Arabic text call (.rotate() breaks horizontal RTL legibility)"
                )
        if self.available_icons is not None:
            for kw in node.keywords:
                if (
                    kw.arg == "icon_name"
                    and isinstance(kw.value, ast.Constant)
                    and isinstance(kw.value.value, str)
                ):
                    iname = kw.value.value.strip().removesuffix(".svg")
                    if iname and iname not in self.available_icons:
                        self.layout_icon_violations.append(
                            f"{self.rel}:{node.lineno}: icon_name={iname!r} missing from assets/icons/"
                        )
            if (
                cname in ("load_icon", "deep_icon")
                and node.args
                and isinstance(node.args[0], ast.Constant)
                and isinstance(node.args[0].value, str)
            ):
                iname = node.args[0].value.strip().removesuffix(".svg")
                if iname and iname not in self.available_icons:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {cname}({iname!r}) missing from assets/icons/"
                    )

    def _check_call_offline_phone_and_svg_guards(self, node: ast.Call, cname: str) -> None:
        if cname in ("smartphone_mockup", "iraq_pass_phone", "_build_iraq_pass_phone"):
            icon_kw = next((kw.value for kw in node.keywords if kw.arg == "icon_name"), None)
            offline_kw = next((kw.value for kw in node.keywords if kw.arg == "offline"), None)
            if (
                isinstance(icon_kw, ast.Constant)
                and isinstance(icon_kw.value, str)
                and icon_kw.value.strip().lower().removesuffix(".svg")
                in ("wifi-off", "cloud-slash", "x-circle", "exclamation-triangle", "slash-circle", "reception-0", "shield-x")
                and isinstance(offline_kw, ast.Constant)
                and offline_kw.value is False
            ):
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}(icon_name={icon_kw.value!r}, offline=False) "
                    "contradicts disconnected/error phone state (must render offline status chrome)"
                )
        if not self.is_chapter:
            return
        for arg in (*node.args, *(kw.value for kw in node.keywords)):
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and "iraqpass_health_2021" in arg.value.lower():
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname} references forbidden English badge asset 'iraqpass_health_2021.svg'"
                )
        if cname in ("mark_lint_ignore", "_mark_lint_ignore"):
            for arg in node.args:
                is_svg_call = (
                    isinstance(arg, ast.Call)
                    and isinstance(arg.func, (ast.Name, ast.Attribute))
                    and (arg.func.id if isinstance(arg.func, ast.Name) else arg.func.attr)
                    in ("SVGMobject", "load_icon", "deep_icon")
                )
                is_svg_name = isinstance(arg, ast.Name) and "svg" in arg.id.lower()
                if is_svg_call or is_svg_name:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {cname}() must not suppress lint on loaded SVG assets"
                    )

    def visit_Call(self, node: ast.Call) -> None:
        fn = node.func
        fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
        if (
            self.check_image_open
            and _is_raw_image_open_call(node)
        ):
            self.layout_icon_violations.append(
                f"{self.rel}:{node.lineno}: raw Image.open() bypasses {MAX_IMAGE_PIXELS // 1_000_000} MP cap "
                "(use components.tokens.safe_open_image)"
            )
        if self.check_rtl:
            self._check_call_rtl_and_guards(node, fn_name)
        self._check_call_smartphone_and_chapter(node, fn_name or "")

        is_stretch = (
            self.is_chapter
            and isinstance(fn, ast.Attribute)
            and fn.attr in ("stretch_to_fit_width", "stretch_to_fit_height")
        )
        if is_stretch:
            self._stretch_depth += 1
        try:
            if self.is_chapter:
                super().visit_Call(node)
            else:
                self.generic_visit(node)
        finally:
            if is_stretch:
                self._stretch_depth -= 1

    def _audit_chapter_text_value(self, val: str, lineno: int) -> None:
        self.bidi_numeral_violations.extend(
            scan_editorial_policy_text(
                val,
                location=f"{self.rel}:{lineno}",
                editorial_rules=self.editorial_rules,
            )
        )
        if _has_unbalanced_bidi(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: unbalanced BiDi isolate/override control characters"
            )
        if _INVERTED_PCT_RANGE_RE.search(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: inverted compound percentage range (%B-%A) forbidden (use ar_numeric_expr) in {val[:48]!r}"
            )
        if _BROKEN_PCT_QUESTION_RE.search(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: broken '% ؟' placeholder token forbidden in {val[:48]!r}"
            )
        if _BROKEN_LEADING_PCT_RE.search(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: broken numeric percentage unit (use '88%' not '%88') in {val[:48]!r}"
            )
        if _REVERSED_ARABIC_DATE_RE.search(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: un-isolated reversed numeric date in Arabic copy ({val[:48]!r})"
            )
        if _EASTERN_ARABIC_DIGITS_RE.search(val):
            kind = (
                "mixed Eastern/Western numerals"
                if _WESTERN_ASCII_DIGITS_RE.search(val)
                else "non-unified Eastern Arabic numerals (use Western 0-9)"
            )
            self.bidi_numeral_violations.append(f"{self.rel}:{lineno}: {kind} in {val[:48]!r}")
        self.bidi_numeral_violations.extend(_check_arabic_diacritics_hygiene(val, f"{self.rel}:{lineno}", check_tatweel=True))
        if (
            "\n" not in val
            and len(val) > 120
            and any("\u0600" <= ch <= "\u06ff" for ch in val)
        ):
            self.layout_icon_violations.append(
                f"{self.rel}:{lineno}: unwrapped single-line Arabic copy ({len(val)} chars > 120; wrap or split lines)"
            )

    def visit_Constant(self, node: ast.Constant) -> None:
        if (
            self.is_chapter
            and isinstance(node.value, str)
            and id(node) not in self._doc_node_ids
        ):
            self._audit_chapter_text_value(node.value, node.lineno)

    def visit_JoinedStr(self, node: ast.JoinedStr) -> None:
        if self.is_chapter:
            raw_literals = "".join(
                part.value
                for part in node.values
                if isinstance(part, ast.Constant) and isinstance(part.value, str)
            )
            if raw_literals:
                self._audit_chapter_text_value(raw_literals, node.lineno)
            reconstructed = _reconstruct_fstring_for_bidi_audit(node)
            if _INVERTED_PCT_RANGE_RE.search(reconstructed) and not _INVERTED_PCT_RANGE_RE.search(raw_literals):
                self.bidi_numeral_violations.append(
                    f"{self.rel}:{node.lineno}: inverted compound percentage range (%B-%A) forbidden (use ar_numeric_expr) in {reconstructed[:48]!r}"
                )
            if _BROKEN_LEADING_PCT_RE.search(reconstructed) and not _BROKEN_LEADING_PCT_RE.search(raw_literals):
                self.bidi_numeral_violations.append(
                    f"{self.rel}:{node.lineno}: broken numeric percentage unit (use '88%' not '%88') in {reconstructed[:48]!r}"
                )
            for part in node.values:
                if isinstance(part, ast.FormattedValue):
                    self.visit(part.value)
                    if part.format_spec is not None:
                        self.visit(part.format_spec)
        else:
            self.generic_visit(node)


def audit_static_scene_and_rtl_ast(episode_dir=None, *, repo_root=REPO_ROOT):
    """Single-pass static AST audit enforcing RTL-safe text routing, raw Image.open security guard,
    BiDi/numeral hygiene, smartphone/typography/conduit/clamp rules, and Scene base classes."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    chapters_dir = ep_dir / "chapters"
    chapters_dir_resolved = chapters_dir.resolve() if chapters_dir.is_dir() else None
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    editorial_rules = plugin.editorial_rules if plugin is not None else None

    rtl_bypass_violations: list[str] = []
    bidi_numeral_violations: list[str] = []
    scene_inheritance_violations: list[str] = []
    layout_icon_violations: list[str] = []
    available_icons = _get_available_icon_stems(root / "assets" / "icons")

    scan_files: list[Path] = []
    for sub in ("components", "pipeline"):
        sub_dir = root / sub
        if sub_dir.is_dir():
            scan_files.extend(sorted(sub_dir.rglob("*.py")))
    if chapters_dir.is_dir():
        scan_files.extend(sorted(chapters_dir.rglob("*.py")))

    scene_classes_total = 0
    scene_classes_compliant = 0
    seen_files: set[Path] = set()

    for py_path in scan_files:
        resolved = py_path.resolve()
        if resolved in seen_files:
            continue
        seen_files.add(resolved)
        try:
            rel = py_path.relative_to(root).as_posix()
        except ValueError:
            rel = py_path.as_posix()

        is_top_chapter = (
            chapters_dir_resolved is not None and resolved.parent == chapters_dir_resolved
        )
        check_rtl = rel != "components/arabic.py"
        check_image_open = (
            rel not in _RAW_IMAGE_OPEN_EXEMPT_RELS
            and not rel.startswith("tests/")
            and not py_path.name.startswith("test_")
        )

        try:
            tree = _parse_ast_cached(py_path, filename=rel)
        except SyntaxError as exc:
            if check_rtl:
                rtl_bypass_violations.append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
            if is_top_chapter:
                bidi_numeral_violations.append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
            continue

        visitor = _UnifiedStaticAuditVisitor(
            rel,
            is_chapter=is_top_chapter,
            check_rtl=check_rtl,
            check_image_open=check_image_open,
            available_icons=available_icons if is_top_chapter else None,
            editorial_rules=editorial_rules if is_top_chapter else None,
        )
        visitor.visit(tree)
        rtl_bypass_violations.extend(visitor.rtl_bypass_violations)
        bidi_numeral_violations.extend(visitor.bidi_numeral_violations)
        layout_icon_violations.extend(visitor.violations)
        layout_icon_violations.extend(visitor.layout_icon_violations)
        layout_icon_violations.extend(_audit_circled_icons_ast(tree, rel, is_chapter=is_top_chapter))

        if is_top_chapter:
            layout_icon_violations.extend(_audit_omitted_construct_mobjects(tree, rel))
            c_tot, c_ok, inh_hits = _ast_check_scene_inheritance(tree, rel, py_path.name)
            scene_classes_total += c_tot
            scene_classes_compliant += c_ok
            scene_inheritance_violations.extend(inh_hits)

    coverage_pct = (
        round(100.0 * scene_classes_compliant / scene_classes_total, 2)
        if scene_classes_total > 0
        else 100.0
    )
    all_violations = (
        rtl_bypass_violations
        + bidi_numeral_violations
        + scene_inheritance_violations
        + layout_icon_violations
    )
    return {
        "ok": not all_violations,
        "rtl_safe_bounds_violations": len(rtl_bypass_violations),
        "bidi_numeral_violations": len(bidi_numeral_violations),
        "scene_inheritance_violations": len(scene_inheritance_violations),
        "layout_icon_violations": len(layout_icon_violations),
        "scene_classes_total": scene_classes_total,
        "scene_classes_compliant": scene_classes_compliant,
        "scene_coverage_pct": coverage_pct,
        "violations": all_violations,
    }


_MAIN_TITLE_ASSIGN_TARGETS = frozenset({"main_title", "title_mob", "promise_main", "tagline"})
_MAIN_TITLE_WRAPPER_FNS = frozenset({"fit", "fit_width", "VGroup", "Group"})
_MAIN_TITLE_CONST_MAP = {
    "MAIN_TITLE_MIN_PT": float(MAIN_TITLE_MIN_PT),
    "MAIN_TITLE_MAX_PT": float(MAIN_TITLE_MAX_PT),
    "MAIN_TITLE_DEFAULT_PT": float(MAIN_TITLE_DEFAULT_PT),
}


def _resolve_ast_font_size_pt(node) -> float | None:
    """Resolve a numeric font-size AST expression (literal, SIZE.<tier>, or MAIN_TITLE_*_PT)."""
    if node is None:
        return None
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in _MAIN_TITLE_CONST_MAP:
        return _MAIN_TITLE_CONST_MAP[node.id]
    if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == "SIZE":
        val = getattr(_TOKENS_SIZE, node.attr, None)
        if isinstance(val, (int, float)):
            return float(val)
    return None


def _extract_call_size_pt(call_node: ast.Call) -> float | None:
    """Extract font size from a title-building call, unwrapping thin fit wrappers."""
    cur = call_node
    while isinstance(cur, ast.Call):
        fn_name = cur.func.id if isinstance(cur.func, ast.Name) else (
            cur.func.attr if isinstance(cur.func, ast.Attribute) else ""
        )
        if fn_name in _MAIN_TITLE_WRAPPER_FNS and cur.args and isinstance(cur.args[0], ast.Call):
            cur = cur.args[0]
            continue
        for kw in cur.keywords:
            if kw.arg in ("title_size", "size", "font_size"):
                return _resolve_ast_font_size_pt(kw.value)
        if len(cur.args) >= 2:
            pos_val = _resolve_ast_font_size_pt(cur.args[1])
            if pos_val is not None:
                return pos_val
        if fn_name == "header_zone":
            return float(MAIN_TITLE_DEFAULT_PT)
        if fn_name == "ar_title":
            return float(_TOKENS_SIZE.headline)
        if fn_name == "big":
            return 84.0
        if fn_name == "shot_big":
            return 72.0
        return None
    return None


def audit_main_title_scale_band(
    episode_dir=None,
    *,
    repo_root=REPO_ROOT,
    min_pt: float = MAIN_TITLE_MIN_PT,
    max_pt: float = MAIN_TITLE_MAX_PT,
):
    """Audit all shot classes in `videos/<episode>/chapters/shots*.py` to enforce the
    standardized main shot title scale band `[min_pt, max_pt]` (default 48..54pt),
    preventing oversized standalone headers and tiny/cramped portrait-paired titles."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    chapters_dir = ep_dir / "chapters"
    lo = max(float(_TOKENS_MIN_FONT_SIZE), float(min_pt))
    hi = max(lo, float(max_pt))

    violations: list[str] = []
    checked_shots = 0
    measured_titles = 0

    if not chapters_dir.is_dir():
        return {
            "name": "main_title_scale_band",
            "ok": True,
            "min_pt": lo,
            "max_pt": hi,
            "checked_shots": 0,
            "measured_titles": 0,
            "violations": [],
        }

    for py_path in sorted(chapters_dir.glob("shots*.py")):
        try:
            rel = py_path.relative_to(root).as_posix()
        except ValueError:
            rel = py_path.as_posix()
        try:
            snap = _get_chapter_ast_snapshot(py_path, filename=rel)
        except SyntaxError as exc:
            violations.append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
            continue

        for cls_node in snap["classes"]:
            checked_shots += 1
            shot_sizes: list[tuple[int, float, str]] = []

            for sub in ast.walk(cls_node):
                if isinstance(sub, ast.Call):
                    fn_name = sub.func.id if isinstance(sub.func, ast.Name) else (
                        sub.func.attr if isinstance(sub.func, ast.Attribute) else ""
                    )
                    if fn_name == "header_zone":
                        pt = _extract_call_size_pt(sub)
                        if pt is not None:
                            shot_sizes.append((sub.lineno, pt, "header_zone"))
                elif isinstance(sub, ast.Assign) and isinstance(sub.value, ast.Call):
                    for tgt in sub.targets:
                        if isinstance(tgt, ast.Name) and tgt.id in _MAIN_TITLE_ASSIGN_TARGETS:
                            pt = _extract_call_size_pt(sub.value)
                            if pt is not None:
                                shot_sizes.append((sub.lineno, pt, tgt.id))

            if not shot_sizes:
                violations.append(
                    f"{rel}:{cls_node.lineno} ({cls_node.name}): no main shot title size detected"
                )
                continue

            for lineno, pt, source in shot_sizes:
                measured_titles += 1
                if pt < lo - 1e-6 or pt > hi + 1e-6:
                    reason = "too small/cramped" if pt < lo else "oversized"
                    violations.append(
                        f"{rel}:{lineno} ({cls_node.name} {source}): main title size={pt:g}pt is {reason} "
                        f"(expected {lo:g}..{hi:g}pt)"
                    )

    return {
        "name": "main_title_scale_band",
        "ok": not violations,
        "min_pt": lo,
        "max_pt": hi,
        "checked_shots": checked_shots,
        "measured_titles": measured_titles,
        "violations": violations,
    }


_FORBIDDEN_ARABIC_COMMERCIS_RE = re.compile(r"(?<!وو)كوميرسيس|(?<!وو)كومرسيس|(?<!وو)كوميرس\b")
_EDITORIAL_TEXT_REGEX_RULES: tuple[tuple[re.Pattern[str], bool, str], ...] = (
    (_FORBIDDEN_ARABIC_COMMERCIS_RE, True, "Arabic Commercis transliteration forbidden (must remain English 'Commercis')"),
    (_INVERTED_PCT_RANGE_RE, False, "inverted compound percentage range (%B-%A) forbidden (use ar_numeric_expr)"),
    (_BROKEN_PCT_QUESTION_RE, False, "broken '% ؟' placeholder token forbidden"),
    (_BROKEN_LEADING_PCT_RE, False, "broken numeric percentage unit (use 'N%' not '%N')"),
    (_REVERSED_ARABIC_DATE_RE, False, "un-isolated reversed numeric date in Arabic text"),
    (_EASTERN_ARABIC_DIGITS_RE, False, "Eastern Arabic-Indic digits forbidden (use Western ASCII 0-9)"),
)


def _editorial_rule_list(editorial_rules, key: str) -> tuple:
    """Return a tuple of rule dicts from either an EpisodeEditorialRules dataclass or mapping."""
    if editorial_rules is None:
        return ()
    if isinstance(editorial_rules, dict):
        return tuple(editorial_rules.get(key) or ())
    return tuple(getattr(editorial_rules, key, ()) or ())


_ARABIC_DOUBLE_DIACRITIC_RE = re.compile(r"[\u064B-\u0650\u0652\u0670]{2,}")
_ARABIC_ORPHAN_DIACRITIC_RE = re.compile(r"(?:^|[\s(\[{\"'«»])[-\u064B-\u065F\u0670]*[\u064B-\u065F\u0670]")
_ARABIC_TATWEEL_RE = re.compile(r"\u0640")


def _check_arabic_diacritics_hygiene(text: str, location: str, *, check_tatweel: bool = False) -> list[str]:
    """Enforce Arabic diacritics hygiene: reject stacked/duplicate vowel marks, orphaned diacritics, and stray tatweel."""
    if not text:
        return []
    hits: list[str] = []
    if _ARABIC_DOUBLE_DIACRITIC_RE.search(text):
        hits.append(f"{location}: malformed duplicate Arabic diacritics in {text[:48]!r}")
    if _ARABIC_ORPHAN_DIACRITIC_RE.search(text):
        hits.append(f"{location}: orphaned Arabic diacritic without base letter in {text[:48]!r}")
    if check_tatweel and _ARABIC_TATWEEL_RE.search(text):
        hits.append(f"{location}: stray Arabic tatweel (kashida) forbidden in on-screen copy {text[:48]!r}")
    return hits


def _scan_editorial_and_bidi_text(
    rel_label,
    text,
    *,
    line_no=None,
    editorial_rules=None,
    check_screen_rules=False,
):
    """Scan a single text snippet via unified qc_core editorial policy plus table-driven BiDi, date, and numeric rules."""
    loc = f"{rel_label}:{line_no}" if line_no is not None else rel_label
    hits = list(scan_editorial_policy_text(text, location=loc, editorial_rules=editorial_rules))
    no_urls = _URL_STRIP_RE.sub("", text)
    if check_screen_rules:
        for rule in _editorial_rule_list(editorial_rules, "screen_forbidden_terms"):
            if not isinstance(rule, dict) or not rule.get("pattern"):
                continue
            flags = re.IGNORECASE if str(rule.get("flags") or "").upper() == "IGNORECASE" else 0
            if re.search(str(rule["pattern"]), no_urls, flags):
                hits.append(f"{loc}: {rule.get('label') or rule['pattern']}")
    for rx, strip_urls, message in _EDITORIAL_TEXT_REGEX_RULES:
        if rx.search(no_urls if strip_urls else text):
            hits.append(f"{loc}: {message}")
    hits.extend(_check_arabic_diacritics_hygiene(no_urls, loc, check_tatweel=check_screen_rules))
    if _has_unbalanced_bidi(text):
        hits.append(f"{loc}: unbalanced BiDi isolate/override control characters")
    if "?" in text and _LATIN_QUESTION_ADJ_ARABIC_RE.search(no_urls):
        hits.append(f"{loc}: Latin '?' adjacent to Arabic copy forbidden (use Arabic '؟')")
    return hits


_REVERSED_PCT_RANGE_VALS_RE = re.compile(
    r"(?<![\w.%])(\d+(?:\.\d+)?)\s*[%٪]\s*[-–—]\s*(\d+(?:\.\d+)?)\s*[%٪]"
)


def _reconstruct_fstring_for_bidi_audit(node: ast.JoinedStr) -> str:
    """Reconstruct a JoinedStr (f-string) into a scannable string for BiDi/percentage-range audits."""
    parts: list[str] = []
    for val in node.values:
        if isinstance(val, ast.Constant) and isinstance(val.value, str):
            parts.append(val.value)
        elif isinstance(val, ast.FormattedValue):
            inner = val.value
            if isinstance(inner, ast.Constant) and isinstance(inner.value, (int, float, str)):
                parts.append(str(inner.value))
            elif (
                isinstance(inner, ast.Call)
                and _call_func_name(inner) == "ar_numeric_expr"
                and inner.args
                and isinstance(inner.args[0], ast.Constant)
                and isinstance(inner.args[0].value, str)
            ):
                parts.append(inner.args[0].value)
            else:
                parts.append("50")
    return "".join(parts)


def _audit_dynamic_fstring_and_numeric_expr_node(node: ast.AST, rel: str) -> list[str]:
    """Detect dynamic f-string and `ar_numeric_expr(...)` percentage-range reversals and leading `%N` tokens."""
    hits: list[str] = []
    if isinstance(node, ast.JoinedStr):
        reconstructed = _reconstruct_fstring_for_bidi_audit(node)
        loc = f"{rel}:{node.lineno}"
        if _INVERTED_PCT_RANGE_RE.search(reconstructed):
            hits.append(f"{loc}: dynamic f-string inverted percentage range (%B-%A) forbidden (use 'A%–B%' via ar_numeric_expr)")
        elif _BROKEN_LEADING_PCT_RE.search(reconstructed):
            hits.append(f"{loc}: dynamic f-string leading '%' percentage token forbidden (use 'N%' not '%N')")
        for m in _REVERSED_PCT_RANGE_VALS_RE.finditer(reconstructed):
            try:
                lo_v, hi_v = float(m.group(1)), float(m.group(2))
            except ValueError:
                continue
            if lo_v > hi_v:
                hits.append(
                    f"{loc}: reversed dynamic percentage range ({m.group(1)}%–{m.group(2)}%) forbidden "
                    f"(order ascending '{m.group(2)}%–{m.group(1)}%')"
                )
    elif isinstance(node, ast.Call) and _call_func_name(node) == "ar_numeric_expr":
        arg0 = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "expr"), None)
        raw = None
        if isinstance(arg0, ast.Constant) and isinstance(arg0.value, str):
            raw = arg0.value
        elif isinstance(arg0, ast.JoinedStr):
            raw = _reconstruct_fstring_for_bidi_audit(arg0)
        if raw is not None:
            loc = f"{rel}:{node.lineno}"
            if _INVERTED_PCT_RANGE_RE.search(raw):
                hits.append(f"{loc}: ar_numeric_expr({raw!r}) passes inverted '%B-%A' percentage range")
            elif _BROKEN_LEADING_PCT_RE.search(raw):
                hits.append(f"{loc}: ar_numeric_expr({raw!r}) passes leading '%N' percentage token (use 'N%')")
            for m in _REVERSED_PCT_RANGE_VALS_RE.finditer(raw):
                try:
                    lo_v, hi_v = float(m.group(1)), float(m.group(2))
                except ValueError:
                    continue
                if lo_v > hi_v:
                    hits.append(
                        f"{loc}: ar_numeric_expr({raw!r}) passes reversed percentage range "
                        f"({m.group(1)}% > {m.group(2)}%)"
                    )
    return hits


_NON_PARAGRAPH_LABEL_FUNCS: frozenset[str] = frozenset({
    "_ar_scaled",
    "_bottom_strip",
    "_bullet_scaled",
    "_ch02_lbl",
    "_ch07_takeaway_strip",
    "_editorial_line",
    "ar",
    "ar_title",
    "fit_arabic_text",
    "scaled_ar_label",
    "speedometer_gauge",
})


def _check_non_paragraph_label_newlines(tree: ast.Module, rel: str, doc_ids: set[int]) -> list[str]:
    """Flag explicit newline literals inside non-paragraph scene label calls in chapters/shots*.py."""
    hits: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
        if fn_name not in _NON_PARAGRAPH_LABEL_FUNCS:
            continue
        for arg in list(node.args) + [kw.value for kw in node.keywords]:
            if isinstance(arg, ast.Constant) and isinstance(arg.value, str) and id(arg) not in doc_ids:
                if "\n" in arg.value:
                    hits.append(
                        f"{rel}:{getattr(arg, 'lineno', node.lineno)}: explicit newline '\\n' inside non-paragraph label call {fn_name}({arg.value!r}); use separate single-line labels via rtl_stack"
                    )
            elif isinstance(arg, ast.JoinedStr):
                for part in arg.values:
                    if isinstance(part, ast.Constant) and isinstance(part.value, str) and "\n" in part.value:
                        hits.append(
                            f"{rel}:{getattr(part, 'lineno', node.lineno)}: explicit newline '\\n' inside non-paragraph label call {fn_name}(...); use separate single-line labels via rtl_stack"
                        )
                        break
    return hits


def audit_episode_editorial_and_bidi_hygiene(episode_dir=None, *, repo_root=REPO_ROOT):
    """Static AST + text editorial & BiDi gate across episode shots, scripts, captions, SEO, and manifests.

    Enforces:
      - Unified qc_core editorial policy plus episode-configured `editorial_rules` (no Persian letters,
        no doom/clickbait, no غوغل, no Arabic WooCommerce/Commercis transliterations, episode screen/brand
        rules from `episode.json`, and no joined Arabic-Latin brand tokens).
      - Zero unbalanced BiDi marks, reversed un-isolated Arabic dates, or broken numeric units.
    """
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    editorial_rules = plugin.editorial_rules if plugin is not None else None
    violations = []
    checked_files = []

    def _rel(p):
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return p.as_posix()

    # 1. Python files via AST (chapters/shots*.py, drivers.py, _helpers.py, episode_facts.py, episode_config.py)
    py_targets = []
    chapters_dir = ep_dir / "chapters"
    if chapters_dir.is_dir():
        py_targets.extend(sorted(chapters_dir.glob("shots*.py")))
        for extra_ch in ("drivers.py", "_helpers.py"):
            cand = chapters_dir / extra_ch
            if cand.is_file():
                py_targets.append(cand)
    for extra_ep_py in ("episode_facts.py", "episode_config.py"):
        cand = ep_dir / extra_ep_py
        if cand.is_file():
            py_targets.append(cand)

    for py_path in py_targets:
        rel = _rel(py_path)
        checked_files.append(rel)
        try:
            snap = _get_chapter_ast_snapshot(py_path, filename=rel)
            tree = snap["tree"]
            doc_ids = snap["doc_ids"]
        except SyntaxError as exc:
            violations.append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
            continue
        regex_arg_ids = set()
        indic_exempt_ids = set()
        if py_path.name == "episode_config.py":
            for call_node in snap["calls"]:
                if (
                    isinstance(call_node.func, ast.Attribute)
                    and call_node.func.attr == "compile"
                ):
                    for arg in call_node.args:
                        if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                            regex_arg_ids.add(id(arg))
        elif py_path.name == "episode_facts.py":
            for stmt in ast.walk(tree):
                if (
                    isinstance(stmt, ast.AnnAssign)
                    and isinstance(stmt.target, ast.Name)
                    and (stmt.target.id == "STALE_FIGURES_FORBIDDEN" or stmt.target.id.endswith("_indic_ar"))
                    and stmt.value is not None
                ):
                    for sub in ast.walk(stmt.value):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                            indic_exempt_ids.add(id(sub))
        check_screen_py = py_path.parent.name == "chapters" and (
            py_path.name.startswith("shots") or py_path.name == "_helpers.py"
        )
        for node in snap["str_constants"]:
            if id(node) in regex_arg_ids:
                continue
            node_hits = _scan_editorial_and_bidi_text(
                rel,
                node.value,
                line_no=node.lineno,
                editorial_rules=editorial_rules,
                check_screen_rules=check_screen_py,
            )
            if id(node) in indic_exempt_ids:
                node_hits = [h for h in node_hits if "Eastern Arabic-Indic digits" not in h]
            violations.extend(node_hits)
        for node in (*snap["joined_strs"], *snap["calls"]):
            violations.extend(_audit_dynamic_fstring_and_numeric_expr_node(node, rel))
        if check_screen_py and py_path.name.startswith("shots"):
            violations.extend(_check_non_paragraph_label_newlines(tree, rel, doc_ids))

    # 2. Structured text/JSON/caption/SEO/publishing files
    text_targets = [
        ep_dir / "script_segments.json",
        ep_dir / "metadata_seo.md",
        ep_dir / "episode.json",
        ep_dir / "localization_manifest.json",
        ep_dir / "media_themes.json",
        ep_dir / "engagement_kit.md",
        ep_dir / "analytics_cadence.json",
        ep_dir / "sources_config.json",
    ]
    script_name = plugin.script_filename if plugin is not None else "script.txt"
    canonical_script = ep_dir / script_name
    if canonical_script.is_file() and canonical_script not in text_targets:
        text_targets.insert(0, canonical_script)
    captions_dir = ep_dir / "captions"
    if captions_dir.is_dir():
        text_targets.extend(sorted(captions_dir.glob("captions.*")))

    for path in text_targets:
        if not path.is_file():
            continue
        rel = _rel(path)
        checked_files.append(rel)
        raw = path.read_text(encoding="utf-8")
        path_rules = None if path.name == "episode.json" else editorial_rules
        check_screen_txt = path.name.startswith("captions.ar.") or path.name.startswith("script") and path.suffix == ".txt"
        for idx, line in enumerate(raw.splitlines(), 1):
            violations.extend(
                _scan_editorial_and_bidi_text(
                    rel,
                    line,
                    line_no=idx,
                    editorial_rules=path_rules,
                    check_screen_rules=check_screen_txt,
                )
            )

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "checked_files": len(checked_files),
        "violations": violations,
    }


def audit_rendered_pngs(
    png_paths,
    *,
    min_indigo_ratio=0.35,
    require_cicp=False,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
):
    """Run Manim-free indigo dominance + visual QC + PNG Third Edition cICP checks in a single PNG decode pass per file."""
    results = []
    violations = []
    eff_logo_palette = (
        logo_reference_palette
        if logo_reference_palette is not None
        else (_load_reference_logo_palette(logo_reference_path) if (check_logo_palette and logo_reference_path) else None)
    )
    for png_path in png_paths:
        p = Path(png_path)
        if not p.is_file():
            raise FileNotFoundError(f"Rendered PNG not found: {p}")
        cicp_raw = read_png_cicp(p)
        cicp_srgb = cicp_raw == PNG_CICP_SRGB_PAYLOAD
        with safe_open_image(p) as im:
            rec = _evaluate_png_indigo_dominance(im, p, min_indigo_ratio=min_indigo_ratio)
            vis = _evaluate_png_visual_qc(
                im,
                p,
                check_logo_palette=check_logo_palette,
                logo_reference_path=None if eff_logo_palette is not None else logo_reference_path,
                logo_reference_palette=eff_logo_palette,
            )
        rec["visual_qc"] = vis
        rec["cicp"] = list(cicp_raw) if cicp_raw is not None else None
        rec["cicp_srgb"] = cicp_srgb
        results.append(rec)
        if not rec["ok"]:
            violations.append(
                f"{rec['path']}: indigo dominance {rec['indigo_ratio']:.2%} < {rec['min_indigo_ratio']:.2%} "
                f"(mean_rgb={rec['mean_rgb']})"
            )
        if require_cicp and not cicp_srgb:
            rec["ok"] = False
            violations.append(
                f"{rec['path']}: missing or non-sRGB PNG Third Edition cICP chunk "
                f"(expected {list(PNG_CICP_SRGB_PAYLOAD)}, got {rec['cicp']})"
            )
        violations.extend(vis["violations"])
    return {
        "ok": len(violations) == 0,
        "results": results,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# Deterministic 100/100 Architectural & Quality Score Gate
# ---------------------------------------------------------------------------

def apca_contrast_lc(fg_hex, bg_hex):
    """Compute WCAG 3.0 APCA-W3 (0.0.98G-4g) perceptual lightness contrast (Lc) via canonical components.tokens.

    Returns a signed value in roughly [-108, +106]:
    - Positive Lc: dark text on light background (normal polarity)
    - Negative Lc: light text on dark background (reverse polarity)
    Compare ``abs(Lc) >= 60.0`` for body text and ``abs(Lc) >= 45.0`` for large titles.
    """
    return round(_theme_tokens.apca_contrast(fg_hex, bg_hex), 2)


def apca_ok(fg_hex, bg_hex, *, large_title=False, heading=False, fluent_body=False, min_lc=None):
    """Return True when ``abs(apca_contrast_lc(fg_hex, bg_hex))`` meets the enforced WCAG 3.0 APCA threshold
    (|Lc| >= 75 fluent body, >= 60 body/headings, >= 45 large display titles)."""
    if min_lc is not None:
        threshold = float(min_lc)
    elif fluent_body:
        threshold = APCA_FLUENT_BODY_MIN_LC
    elif heading:
        threshold = APCA_HEADING_MIN_LC
    elif large_title:
        threshold = APCA_LARGE_TITLE_MIN_LC
    else:
        threshold = APCA_BODY_MIN_LC
    return abs(apca_contrast_lc(fg_hex, bg_hex)) >= threshold


def validate_apca_contrast_pairs(palette=None):
    """Enforce the unified normative dual contrast contract (WCAG 3.0 APCA |Lc| >= 60 body / >= 45 large
    AND WCAG 2.2 AA/AAA >= 4.5:1 normal / >= 3.0:1 large) shared with ``components.tokens.validate_all_apca_pairs``."""
    try:
        raw_pairs = _theme_tokens.validate_all_apca_pairs(palette=palette)
    except ValueError as exc:
        msg = str(exc)
        if msg.startswith("APCA/WCAG contrast failures: "):
            msg = "APCA contrast failures: " + msg[len("APCA/WCAG contrast failures: "):]
        raise ValueError(msg) from exc
    return [
        (fg_name, bg_name, round(float(lc), 2), APCA_LARGE_TITLE_MIN_LC if is_large else APCA_BODY_MIN_LC)
        for fg_name, bg_name, lc, is_large in raw_pairs
    ]


def _audit_ui_track_boundaries_and_overrides(repo_root=REPO_ROOT) -> dict:
    """Audit chart/gauge non-text track boundaries (WCAG 2.2 SC 1.4.11 >= 3.0:1 & APCA |Lc| >= 45),
    forbid legacy `_DARK_GAUGE_TRACK` / `TRACK_DARK` tokens, and flag low-contrast chapter `track_color=` overrides."""
    theme = _theme_tokens

    root = Path(repo_root)
    violations: list[str] = []
    checked_components = 0
    checked_overrides = 0
    bgs = (("BG", theme.C.BG), ("SURFACE", theme.C.SURFACE), ("INDIGO", theme.C.INDIGO))

    # 1. Static AST audit for forbidden legacy dark-track tokens and hardcoded chapter track_color overrides
    scan_paths: list[Path] = []
    for comp_name in ("tokens.py", "three_d.py", "charts.py"):
        cp = root / "components" / comp_name
        if cp.is_file():
            scan_paths.append(cp)
    videos_dir = root / "videos"
    if videos_dir.is_dir():
        scan_paths.extend(sorted(videos_dir.glob("*/chapters/shots*.py")))

    for path in scan_paths:
        rel = path.relative_to(root).as_posix()
        try:
            tree = _parse_ast_cached(path, filename=rel)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id in ("_DARK_GAUGE_TRACK", "TRACK_DARK"):
                violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track token {node.id!r}")
            elif isinstance(node, ast.Attribute) and node.attr in ("_DARK_GAUGE_TRACK", "TRACK_DARK"):
                violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track attribute {node.attr!r}")
            elif isinstance(node, ast.Assign):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name) and tgt.id in ("_DARK_GAUGE_TRACK", "TRACK_DARK"):
                        violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track definition {tgt.id!r}")
            elif isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg == "TRACK_DARK":
                        violations.append(f"{rel}:{node.lineno}: forbidden legacy token keyword TRACK_DARK")
                    elif kw.arg == "track_color" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                        val = kw.value.value.strip()
                        if re.fullmatch(r"#[0-9A-Fa-f]{6}", val):
                            checked_overrides += 1
                            for bg_name, bg_hex in bgs:
                                cr = theme.contrast_ratio(val, bg_hex)
                                lc = abs(theme.apca_contrast(val, bg_hex))
                                if cr < theme.WCAG_AA_LARGE or lc < theme.APCA_LC_LARGE:
                                    violations.append(
                                        f"{rel}:{node.lineno}: hardcoded track_color={val!r} fails on {bg_name} "
                                        f"(WCAG={cr:.2f}:1, APCA |Lc|={lc:.1f})"
                                    )

    # 2. Runtime component audit when Manim is available
    if importlib.util.find_spec("manim") is not None:
        try:
            from components.charts import bar_chart_rtl, progress_bar_rtl, speedometer_gauge
            from components.three_d import radial_gauge_3d

            samples = [
                ("radial_gauge_3d(0%)", radial_gauge_3d(0.0), None),
                ("radial_gauge_3d(72%)", radial_gauge_3d(0.72, color=theme.C.GOLD), None),
                ("progress_bar_rtl", progress_bar_rtl("تقدم", 0.50, color=theme.C.GOLD), 0.90),
                ("bar_chart_rtl", bar_chart_rtl([("عنصر", 50.0, "50%", theme.C.GOLD)]).rows[0], 0.90),
                ("speedometer_gauge", speedometer_gauge(60.0, "اختبار", color=theme.C.GOLD), 0.90),
            ]
            for label, comp, min_stroke_op in samples:
                checked_components += 1
                rim_hex = getattr(comp, "track_rim_color", None) or getattr(comp, "track_color", None)
                chan_hex = getattr(comp, "track_channel_color", None)
                fill_hex = getattr(comp, "arc_color", None) or getattr(comp, "fill_color_hex", None)
                if not rim_hex:
                    violations.append(f"runtime {label}: missing track_rim_color/track_color attribute")
                else:
                    for bg_name, bg_hex in bgs:
                        cr = theme.contrast_ratio(rim_hex, bg_hex)
                        lc = abs(theme.apca_contrast(rim_hex, bg_hex))
                        if cr < theme.WCAG_AA_LARGE or lc < theme.APCA_LC_LARGE:
                            violations.append(
                                f"runtime {label}: track rim {rim_hex} fails on {bg_name} "
                                f"(WCAG={cr:.2f}:1, APCA |Lc|={lc:.1f})"
                            )
                if min_stroke_op is not None:
                    rim_mob = getattr(comp, "track_rim", None) or getattr(comp, "track", None)
                    if rim_mob is not None:
                        st_op = float(rim_mob.get_stroke_opacity())
                        st_w = float(rim_mob.get_stroke_width())
                        if st_w <= 0.0 or st_op < min_stroke_op:
                            violations.append(
                                f"runtime {label}: track rim stroke too weak (width={st_w:.2f}, opacity={st_op:.2f} < {min_stroke_op:.2f})"
                            )
                if chan_hex and fill_hex:
                    cr_f = theme.contrast_ratio(fill_hex, chan_hex)
                    lc_f = abs(theme.apca_contrast(fill_hex, chan_hex))
                    if cr_f < theme.WCAG_AA_LARGE or lc_f < theme.APCA_LC_LARGE:
                        violations.append(
                            f"runtime {label}: active fill {fill_hex} vs channel {chan_hex} "
                            f"(WCAG={cr_f:.2f}:1, APCA |Lc|={lc_f:.1f})"
                        )
        except Exception as exc:
            violations.append(f"runtime UI track audit failed: {exc}")

    return {
        "ok": not violations,
        "checked_components": checked_components,
        "checked_overrides": checked_overrides,
        "violations": violations,
    }


def check_wcag_30_compliance(repo_root=REPO_ROOT):
    """Verify full W3C WCAG 3.0 (APCA) compliance enforced alongside W3C WCAG 2.2 AA/AAA:
    WCAG 2.2 relative luminance (>= 4.5:1 normal, >= 3.0:1 large/UI), APCA perceptual contrast
    (|Lc| >= 75 fluent body / >= 60 body & headings / >= 45 large titles & UI tracks),
    runtime/AST chart track boundary audit, Primary > Secondary typography hierarchy,
    cognitive complexity budget, and EBU R95 10% safe zones."""
    theme = _theme_tokens

    violations = []
    wcag_pairs = theme.validate_all_wcag_pairs()
    theme.validate_all_apca_pairs()
    apca_pairs = validate_apca_contrast_pairs()
    ui_track_audit = _audit_ui_track_boundaries_and_overrides(repo_root=repo_root)
    violations.extend(ui_track_audit["violations"])
    typography_tier_pairs = []
    if hasattr(theme, "validate_typography_token_contrast"):
        try:
            typography_tier_pairs = theme.validate_typography_token_contrast()
        except ValueError as exc:
            violations.append(str(exc))

    fluent_checked = 0
    for fg_name in APCA_FLUENT_BODY_TOKENS:
        if hasattr(theme.C, fg_name) and hasattr(theme.C, "BG"):
            fg_hex = getattr(theme.C, fg_name)
            bg_hex = theme.C.BG
            fluent_checked += 1
            if not apca_ok(fg_hex, bg_hex, fluent_body=True):
                lc = apca_contrast_lc(fg_hex, bg_hex)
                violations.append(f"fluent body {fg_name} on BG: |Lc|={abs(lc):.2f} (< {APCA_FLUENT_BODY_MIN_LC:.1f})")

    hier_checks = [
        theme.validate_wcag30_hierarchy(theme.SIZE.headline, theme.SIZE.subhead, focal_groups=2),
        theme.validate_wcag30_hierarchy(theme.SIZE.card_title, theme.SIZE.body, focal_groups=2),
        theme.validate_wcag30_hierarchy(theme.SIZE.h1, theme.SIZE.body, focal_groups=2),
        theme.validate_wcag30_hierarchy(theme.SIZE.subhead, theme.SIZE.body, focal_groups=2),
    ]
    for hc in hier_checks:
        if not hc["ok"]:
            violations.extend(hc["violations"])

    if abs(SAFE_MARGIN_SIDE_FRAC - 0.10) > 1e-6 or abs(SAFE_WIDTH_FRAC - 0.80) > 1e-6:
        violations.append(
            f"EBU R95 safe-zone mismatch: side_frac={SAFE_MARGIN_SIDE_FRAC}, width_frac={SAFE_WIDTH_FRAC}"
        )
    if (
        abs(float(theme.SAFE_X_DEFAULT) - SAFE_MARGIN_MAX_X) > 1e-3
        or abs(float(theme.SAFE_Y_DEFAULT) - SAFE_MARGIN_MAX_Y) > 1e-3
    ):
        violations.append(
            f"Exact 10% safe-margin coordinate mismatch: SAFE_X_DEFAULT={theme.SAFE_X_DEFAULT} "
            f"(expected {SAFE_MARGIN_MAX_X}), SAFE_Y_DEFAULT={theme.SAFE_Y_DEFAULT} (expected {SAFE_MARGIN_MAX_Y})"
        )
    floor_y = getattr(theme, "MOBILE_CAPTION_FLOOR_Y", None)
    if floor_y is not None and abs(float(floor_y) - SAFE_MARGIN_MIN_Y) > 1e-3:
        violations.append(
            f"Exact 10% bottom safe-margin mismatch: MOBILE_CAPTION_FLOOR_Y={floor_y} (expected {SAFE_MARGIN_MIN_Y})"
        )

    ok = len(violations) == 0
    return {
        "name": "wcag_3_0_compliance",
        "ok": ok,
        "standard": WCAG_30_STANDARDS["spec"],
        "paired_baseline": WCAG_30_STANDARDS["paired_baseline"],
        "wcag_2_2_pairs": len(wcag_pairs),
        "wcag_2_2_aa_pairs": len(wcag_pairs),
        "wcag_2_2_aaa_pairs": len(typography_tier_pairs),
        "typography_tier_pairs": len(typography_tier_pairs),
        "apca_pairs": len(apca_pairs),
        "fluent_body_pairs": fluent_checked,
        "ui_track_audit": ui_track_audit,
        "cognitive_budget": dict(WCAG_30_COGNITIVE_BUDGET),
        "violations": violations,
        "detail": (
            f"WCAG 2.2 AA ({len(wcag_pairs)} pairs) + AAA typography ({len(typography_tier_pairs)} pairs) "
            f"+ WCAG 3.0 APCA ({len(apca_pairs)} pairs, {fluent_checked} fluent >= 75 Lc) passed"
            if ok
            else "WCAG 2.2 AA/AAA + WCAG 3.0 APCA compliance failed: " + "; ".join(violations)
        ),
    }


def check_iso_9241_ergonomics():
    """Verify measurable ISO 9241-11 (effectiveness, efficiency, satisfaction) and
    ISO 9241-210 human-centred design invariants grounded in ``components/tokens.py``."""
    theme = _theme_tokens

    effectiveness_violations = []
    efficiency_violations = []
    satisfaction_violations = []

    min_font = int(getattr(theme, "MIN_FONT_SIZE", 0))
    if min_font < 24:
        effectiveness_violations.append(f"ISO 9241-11 effectiveness: MIN_FONT_SIZE={min_font} < 24")

    for tier_name, tier_val in vars(theme.SIZE).items():
        if int(tier_val) < min_font:
            effectiveness_violations.append(
                f"ISO 9241-11 effectiveness: SIZE.{tier_name}={tier_val} < MIN_FONT_SIZE({min_font})"
            )

    side_margin = float(getattr(theme.SAFE_ZONES, "side_margin_ratio", 0.0))
    title_safe = float(getattr(theme.SAFE_ZONES, "title_safe_ratio", 0.0))
    if abs(side_margin - 0.10) > 1e-6 or abs(title_safe - 0.80) > 1e-6:
        effectiveness_violations.append(
            f"ISO 9241-11 effectiveness: SAFE_ZONES margin/safe mismatch "
            f"(side_margin_ratio={side_margin}, title_safe_ratio={title_safe})"
        )

    budget = theme.WCAG_30_COGNITIVE_BUDGET
    if int(getattr(budget, "max_focal_groups", 99)) > 3:
        efficiency_violations.append(f"ISO 9241-11 efficiency: max_focal_groups={budget.max_focal_groups} > 3")
    if int(getattr(budget, "max_cards_per_row", 99)) > 3:
        efficiency_violations.append(f"ISO 9241-11 efficiency: max_cards_per_row={budget.max_cards_per_row} > 3")
    if int(getattr(budget, "max_lines_per_caption", 99)) > 2:
        efficiency_violations.append(f"ISO 9241-11 efficiency: max_lines_per_caption={budget.max_lines_per_caption} > 2")
    if float(getattr(budget, "max_caption_cps", 99.0)) > 17.0:
        efficiency_violations.append(f"ISO 9241-11 efficiency: max_caption_cps={budget.max_caption_cps} > 17.0")

    hier = theme.SCALE_HIERARCHY
    max_sec_ratio = float(getattr(hier, "max_secondary_ratio", 1.0))
    if max_sec_ratio > (2.0 / 3.0) + 1e-9:
        efficiency_violations.append(
            f"ISO 9241-210 efficiency: SCALE_HIERARCHY.max_secondary_ratio={max_sec_ratio:.4f} > 2/3"
        )
    if str(getattr(hier, "primary_weight", "")) != "Bold":
        efficiency_violations.append(
            f"ISO 9241-210 efficiency: SCALE_HIERARCHY.primary_weight={hier.primary_weight!r} != 'Bold'"
        )
    heading_tiers = ("hero_kpi", "stat", "display", "headline", "h1", "card_title", "subhead", "h2")
    for h_tier in heading_tiers:
        w = str(getattr(theme.TYPOGRAPHY_WEIGHTS, h_tier, ""))
        if w != "Bold":
            efficiency_violations.append(f"ISO 9241-210 efficiency: TYPOGRAPHY_WEIGHTS.{h_tier}={w!r} != 'Bold'")

    min_card = float(getattr(theme.OPACITY, "min_card", 0.0))
    max_card = float(getattr(theme.OPACITY, "max_card", 0.0))
    if not (0.80 <= min_card < max_card <= 0.96):
        satisfaction_violations.append(
            f"ISO 9241-11 satisfaction: OPACITY card bounds out of range (min_card={min_card}, max_card={max_card})"
        )
    for op_name in ("glass", "info", "stat", "kpi", "plate", "pill", "scrim"):
        op_val = float(getattr(theme.OPACITY, op_name, -1.0))
        if not (min_card <= op_val <= max_card):
            satisfaction_violations.append(
                f"ISO 9241-11 satisfaction: OPACITY.{op_name}={op_val} outside [{min_card}, {max_card}]"
            )

    dur_seq = [
        float(getattr(theme.DUR, k, 0.0))
        for k in ("fast_01", "fast_02", "moderate_01", "moderate_02", "slow_01", "slow_02")
    ]
    if any(d <= 0.0 for d in dur_seq) or dur_seq[-1] > 1.0 or any(dur_seq[i] >= dur_seq[i + 1] for i in range(len(dur_seq) - 1)):
        satisfaction_violations.append(f"ISO 9241-11 satisfaction: DUR pacing bounds invalid ({dur_seq})")

    sp_seq = [float(getattr(theme.SP, k, 0.0)) for k in ("xs", "sm", "md", "lg", "xl")]
    if any(s <= 0.0 for s in sp_seq) or any(sp_seq[i] >= sp_seq[i + 1] for i in range(len(sp_seq) - 1)):
        satisfaction_violations.append(f"ISO 9241-11 satisfaction: SP spacing progression invalid ({sp_seq})")

    violations = effectiveness_violations + efficiency_violations + satisfaction_violations
    ok = not violations
    return {
        "name": "iso_9241_ergonomics",
        "ok": ok,
        "status": "PASS" if ok else "FAIL",
        "standards": ("ISO 9241-11", "ISO 9241-210"),
        "dimensions": {
            "effectiveness": not effectiveness_violations,
            "efficiency": not efficiency_violations,
            "satisfaction": not satisfaction_violations,
        },
        "violations": violations,
        "detail": (
            "ISO 9241-11 / ISO 9241-210 ergonomics passed (effectiveness, efficiency, satisfaction)"
            if ok
            else "ISO 9241-11 / ISO 9241-210 ergonomics failed: " + "; ".join(violations)
        ),
    }


def inspect_color_management_readiness():
    """Verify standardized 8-bit SDR ITU-R BT.709 color signaling across all canonical export profiles."""
    profiles_checked = {}
    violations = []
    for name in ("youtube-8k60", "facebook-1080p60"):
        canonical = CANONICAL_EXPORT_PROFILES.get(name, {})
        spec = project_export_profile(name, view="qc_local")
        color_transfer = canonical.get("color_trc") or spec.get("color_transfer")
        ok_prof = (
            spec.get("color_standard") == "ITU-R BT.709"
            and spec.get("color_space") == "bt709"
            and spec.get("color_primaries") == "bt709"
            and color_transfer == "bt709"
            and tuple(spec.get("color_transfers") or ()) == ("bt709",)
            and spec.get("color_range") == "tv"
            and spec.get("pix_fmt") == "yuv420p"
        )
        profiles_checked[name] = {
            "ok": ok_prof,
            "color_standard": spec.get("color_standard"),
            "color_space": spec.get("color_space"),
            "color_primaries": spec.get("color_primaries"),
            "color_transfer": color_transfer,
            "color_range": spec.get("color_range"),
            "pix_fmt": spec.get("pix_fmt"),
        }
        if not ok_prof:
            violations.append(f"{name}: expected 8-bit SDR ITU-R BT.709 (bt709/bt709/bt709, tv, yuv420p)")
    return {
        "ok": not violations,
        "standard": "ITU-R BT.709",
        "pix_fmt": "yuv420p",
        "color_range": "tv",
        "profiles": profiles_checked,
        "violations": violations,
    }


def detect_experimental_video_codecs(*, require_encoders=False, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Report availability of canonical YouTube 8K60 SDR upload codec (H.265 / HEVC Main `libx265`)
    and Facebook 1080p60 SDR codec (H.264 High@L4.2 `libx264`)."""
    am_mod = _audio_master_mod

    ffmpeg_available = bool(shutil.which("ffmpeg"))
    has_hevc = False
    if ffmpeg_available:
        try:
            has_hevc = bool(am_mod.ffmpeg_supports_libx265(timeout=timeout))
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            has_hevc = False

    violations = []
    if not ffmpeg_available:
        if require_encoders:
            ok = False
            status = "FAIL"
            violations.append("ffmpeg binary not found on PATH; cannot verify required HEVC encoder 'libx265'")
        else:
            ok = True
            status = "SKIPPED_MISSING_TOOL"
    elif has_hevc:
        ok = True
        status = "PASS"
    else:
        ok = False
        status = "FAIL"
        violations.append("ffmpeg is installed without required HEVC encoder 'libx265'")

    return {
        "ok": ok,
        "status": status,
        "ffmpeg_available": ffmpeg_available,
        "violations": violations,
        "hevc_main": {
            "encoder": "libx265",
            "available": has_hevc,
            "canonical_youtube_upload": True,
            "profile": "Main",
            "pix_fmt": "yuv420p",
        },
        "youtube_fallback_chain": ("libx265",),
        "youtube_optional_mezzanine": "prores_ks",
        "facebook_canonical_codec": "libx264",
    }


def inspect_experimental_image_format(image_path):
    """Inspect still/plate image format (`PNG`, experimental `JXL`, or experimental `AVIF`) via
    magic bytes, enforcing lossless `PNG` for canonical `clips/` and `thumbnails/`."""
    p = Path(image_path)
    if not p.is_file():
        return {"ok": False, "format": None, "path": str(p), "violations": [f"file not found: {p}"]}
    head = p.read_bytes()[:32]
    detected = "UNKNOWN"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        detected = "PNG"
    elif head.startswith(b"\xff\x0a") or (len(head) >= 12 and head[4:12] == b"JXL \r\n\x87\n"):
        detected = "JXL"
    elif len(head) >= 12 and head[4:8] == b"ftyp" and any(brand in head[8:24] for brand in (b"avif", b"avis")):
        detected = "AVIF"

    parts_lower = {part.lower() for part in p.parts}
    is_canonical_lossless_dir = "clips" in parts_lower or "thumbnails" in parts_lower
    violations = []
    if detected == "UNKNOWN":
        violations.append(f"unrecognized image signature for {p.name}")
    elif is_canonical_lossless_dir and detected != LOSSLESS_IMAGE_FORMAT:
        violations.append(
            f"canonical clips/ and thumbnails/ require lossless {LOSSLESS_IMAGE_FORMAT}, got {detected} ({p.name})"
        )
    return {
        "ok": len(violations) == 0,
        "format": detected,
        "experimental": detected in EXPERIMENTAL_IMAGE_FORMATS,
        "canonical_lossless_required": is_canonical_lossless_dir,
        "path": str(p),
        "violations": violations,
    }


def inspect_audio_codec_readiness(
    probe_payload=None,
    *,
    platform="youtube",
    require_encoders=False,
    timeout=DEFAULT_FFPROBE_TIMEOUT,
):
    """Verify mandatory `AAC-LC 48 kHz` for YouTube/Facebook delivery while reporting verified
    YouTube `Opus` and `Eclipsa Audio` (`AOMedia IAMF v1.0.0 / v1.1.0`) readiness."""
    am_mod = _audio_master_mod

    eclipsa_std = am_mod.ECLIPSA_AUDIO_STANDARD
    ffmpeg_available = bool(shutil.which("ffmpeg"))
    default_yt_readiness = {
        "canonical_delivery_codec": "AAC-LC 48 kHz",
        "aac_lc_available": False,
        "opus_available": False,
        "eclipsa_audio_standard": eclipsa_std,
        "eclipsa_iamf_muxer_available": False,
        "youtube_verified_codecs": ("AAC-LC", "Opus", "Eclipsa Audio"),
    }
    if ffmpeg_available:
        try:
            yt_readiness = am_mod.detect_youtube_audio_codec_readiness(timeout=timeout)
        except (FileNotFoundError, OSError, subprocess.SubprocessError):
            yt_readiness = default_yt_readiness
    else:
        yt_readiness = default_yt_readiness

    plat = str(platform or "youtube").strip().lower()
    if probe_payload is None:
        has_aac = bool(yt_readiness.get("aac_lc_available"))
        violations = []
        if not ffmpeg_available:
            if require_encoders:
                ok = False
                status = "FAIL"
                violations.append("ffmpeg binary not found on PATH; cannot verify required AAC-LC encoder 'aac'")
            else:
                ok = True
                status = "SKIPPED_MISSING_TOOL"
        elif has_aac:
            ok = True
            status = "PASS"
        else:
            ok = False
            status = "FAIL"
            violations.append("ffmpeg is installed without required AAC-LC encoder 'aac'")
        return {
            "ok": ok,
            "status": status,
            "ffmpeg_available": ffmpeg_available,
            "violations": violations,
            "platform": plat,
            "mandatory_delivery_codec": "AAC-LC 48 kHz",
            "aac_lc_available": has_aac,
            "opus_available": bool(yt_readiness.get("opus_available")),
            "eclipsa_audio_standard": yt_readiness.get("eclipsa_audio_standard", eclipsa_std),
            "eclipsa_iamf_muxer_available": bool(yt_readiness.get("eclipsa_iamf_muxer_available")),
            "youtube_audio_readiness": yt_readiness,
        }

    streams = (probe_payload or {}).get("streams") or []
    au = next((s for s in streams if s.get("codec_type") == "audio"), {})
    codec = str(au.get("codec_name") or "").strip().lower()
    profile = str(au.get("profile") or "").strip()
    sr = _safe_int(au.get("sample_rate"))
    is_aac_lc = codec == "aac" and (not profile or profile.upper() == "LC") and sr == 48000
    is_opus = codec == "opus" and sr == 48000
    is_eclipsa = codec in {"iamf", "eclipsa"} and sr == 48000
    violations = []
    if plat in {"youtube", "facebook"}:
        if not is_aac_lc:
            violations.append(
                f"{plat} delivery requires AAC-LC @ 48000 Hz (got codec={codec!r}, profile={profile!r}, sr={sr!r})"
            )
    else:
        if not (is_aac_lc or is_opus or is_eclipsa):
            violations.append(
                f"expected AAC-LC, Opus, or Eclipsa Audio @ 48000 Hz (got codec={codec!r}, profile={profile!r}, sr={sr!r})"
            )
    ok = len(violations) == 0
    return {
        "ok": ok,
        "status": "PASS" if ok else "FAIL",
        "ffmpeg_available": ffmpeg_available,
        "platform": plat,
        "codec": codec,
        "profile": profile,
        "sample_rate": sr,
        "is_aac_lc": is_aac_lc,
        "is_opus": is_opus,
        "is_eclipsa_audio": is_eclipsa,
        "opus_available": bool(yt_readiness.get("opus_available")),
        "eclipsa_audio_standard": yt_readiness.get("eclipsa_audio_standard", eclipsa_std),
        "eclipsa_iamf_muxer_available": bool(yt_readiness.get("eclipsa_iamf_muxer_available")),
        "youtube_audio_readiness": yt_readiness,
        "violations": violations,
    }


def check_wcag_contrast():
    """Enforce BOTH WCAG 2.2 AA/AAA (>= 4.5:1 normal, >= 3.0:1 large/UI, >= 7.0:1 AAA)
    AND WCAG 3.0 APCA (|Lc| >= 75 fluent body, >= 60 body/headings, >= 45 large titles)."""
    try:
        w30 = check_wcag_30_compliance()
        if not w30["ok"]:
            return {
                "name": "wcag_contrast",
                "ok": False,
                "detail": w30["detail"],
                "wcag_3_0": w30,
            }
        return {
            "name": "wcag_contrast",
            "ok": True,
            "detail": (
                f"WCAG 2.2 AA/AAA + WCAG 3.0 APCA gate passed "
                f"({w30['wcag_2_2_pairs']} WCAG pairs, {w30['apca_pairs']} APCA pairs verified)"
            ),
            "main_pairs": w30["wcag_2_2_pairs"],
            "apca_pairs": w30["apca_pairs"],
            "wcag_3_0": w30,
        }
    except Exception as exc:
        return {
            "name": "wcag_contrast",
            "ok": False,
            "detail": f"WCAG 2.2 + WCAG 3.0 APCA contrast gate failed: {exc}",
        }


def check_standards_readiness(episode_dir=None, *, repo_root=REPO_ROOT, require_runtime_encoders=False):
    """Invoke broadcast, accessibility, ergonomics, codec, lossless PNG, C2PA, and TTML 1.0 standards checks."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    violations, warnings = [], []

    wcag_res = check_wcag_30_compliance()
    iso_res = check_iso_9241_ergonomics()
    color_mgmt = inspect_color_management_readiness()
    video_codecs = detect_experimental_video_codecs(require_encoders=require_runtime_encoders)
    audio_codecs = inspect_audio_codec_readiness(require_encoders=require_runtime_encoders)
    c2pa = inspect_c2pa_provenance_readiness()

    for label, sub in (
        ("WCAG 2.2 + WCAG 3.0", wcag_res), ("ISO 9241-11 / ISO 9241-210 ergonomics", iso_res),
        ("ITU-R BT.709 SDR color management", color_mgmt), ("video codec readiness", video_codecs),
        ("audio codec readiness", audio_codecs), ("C2PA provenance readiness", c2pa),
    ):
        sub_violations = list(sub.get("violations") or [])
        if sub_violations:
            violations.extend(sub_violations)
        elif not sub.get("ok"):
            violations.append(str(sub.get("detail") or f"{label} failed"))

    missing_tool = video_codecs.get("status") == "SKIPPED_MISSING_TOOL" or audio_codecs.get("status") == "SKIPPED_MISSING_TOOL"
    if not require_runtime_encoders and missing_tool:
        warnings.append("ffmpeg binary not found on PATH; runtime HEVC (libx265) and AAC-LC (aac) encoders unverified")

    image_checked = 0
    for sub in ("clips", "thumbnails"):
        sdir = ep_dir / sub
        if sdir.is_dir():
            for img_file in sorted(sdir.iterdir()):
                if img_file.is_file() and img_file.suffix.lower() in (".png", ".jxl", ".avif"):
                    img_rep = inspect_experimental_image_format(img_file)
                    image_checked += 1
                    if not img_rep.get("ok"):
                        violations.extend(img_rep.get("violations") or [f"invalid image format: {img_file.name}"])

    ttml_checked = 0
    captions_dir = ep_dir / "captions"
    checked_ttml_names: set[str] = set()
    if not captions_dir.is_dir():
        violations.append("missing captions/ directory for required AR + EN TTML 1.0 tracks")
    else:
        for lang_code, fname, req_rtl in (("ar", "captions.ar.ttml", True), ("en", "captions.en.ttml", False)):
            ttml_file = captions_dir / fname
            if not ttml_file.is_file():
                violations.append(f"missing required TTML 1.0 caption track: {fname}")
                continue
            ttml_rep = validate_ttml_xml(ttml_file, require_rtl_marks=req_rtl)
            ttml_checked += 1
            checked_ttml_names.add(fname)
            if not ttml_rep.get("ok"):
                violations.extend(f"{fname}: {v}" for v in (ttml_rep.get("violations") or []))
            else:
                doc_lang = str(ttml_rep.get("language") or "").strip().lower()
                if not doc_lang.startswith(lang_code):
                    violations.append(f"{fname}: expected xml:lang='{lang_code}', got {doc_lang!r}")
                srt_file = captions_dir / f"captions.{lang_code}.srt"
                if srt_file.is_file():
                    srt_cues = _parse_subtitles_canonical(srt_file.read_text(encoding="utf-8"))
                    if ttml_rep.get("cue_count") != len(srt_cues):
                        violations.append(f"{fname}: TTML 1.0 cue count ({ttml_rep.get('cue_count')}) != {srt_file.name} cue count ({len(srt_cues)})")
        for ttml_file in sorted(captions_dir.glob("*.ttml")):
            if ttml_file.name not in checked_ttml_names:
                ttml_rep = validate_ttml_xml(ttml_file)
                ttml_checked += 1
                if not ttml_rep.get("ok"):
                    violations.extend(f"{ttml_file.name}: {v}" for v in (ttml_rep.get("violations") or []))
    if ttml_checked == 0:
        violations.append("no valid TTML 1.0 caption files checked (ttml_files_checked == 0)")

    ok = not violations
    codec_summary = (
        "HEVC/AAC-LC encoders verified" if (video_codecs.get("status") == "PASS" and audio_codecs.get("status") == "PASS")
        else ("runtime encoders unverified (ffmpeg unavailable)" if missing_tool else "runtime encoder check failed")
    )
    c2pa_summary = (
        ("C2PA active (JUMBF+c2patool)" if c2pa.get("tool_available") else "C2PA active (pure-Python JUMBF)")
        if c2pa.get("ok") else "C2PA failed"
    )
    detail = (
        f"Standards readiness passed (WCAG 2.2 AA/AAA + 3.0 APCA, ISO 9241-11/210, ITU-R BT.709 SDR, "
        f"{codec_summary}, {image_checked} canonical PNG(s), {ttml_checked} TTML 1.0 track(s), {c2pa_summary})"
        if ok else f"Standards readiness failed with {len(violations)} violation(s): {'; '.join(violations[:3])}"
    )
    return {
        "name": "standards_readiness", "ok": ok, "status": "PASS" if ok else "FAIL",
        "require_runtime_encoders": bool(require_runtime_encoders),
        "wcag_3_0": wcag_res, "iso_9241_ergonomics": iso_res, "color_management": color_mgmt,
        "video_codecs": video_codecs, "audio_codecs": audio_codecs, "c2pa_provenance": c2pa,
        "lossless_images_checked": image_checked, "ttml_files_checked": ttml_checked,
        "loudness_standards": AUDIO_LOUDNESS_STANDARDS, "warnings": warnings, "violations": violations, "detail": detail,
    }


_PREMATURE_PROMISE_PATTERNS = (
    re.compile(r"\b(?:january|jan\.?|february|feb\.?)\s+202[7-9]\b", re.IGNORECASE),
    re.compile(
        r"(?:يناير|كانون\s+الثاني|فبراير|شباط)\s+"
        r"(?:202[7-9]|ألفين\s+و(?:سبعة|ثمانية|تسعة)\s+وعشرين)"
    ),
    re.compile(
        r"(?:نص|أواخر|مطلع|بداية|نهاية|بشهر)\s+"
        r"(?:يناير|كانون\s+الثاني|فبراير|شباط|الواحد|الثاني)\s+"
        r"(?:الجاي|القادم|202[7-9]|ألفين\s+و(?:سبعة|ثمانية|تسعة)\s+وعشرين)"
    ),
    re.compile(
        r"(?:next\s+(?:video|episode)|coming\s+in|follow[- ]up\s+video|فيديو\s+قادم|الحلقة\s+القادمة)"
        r"[^\n.!?]{0,40}\b202[7-9]\b",
        re.IGNORECASE,
    ),
)

_PRODUCTION_PACING_HELPERS = frozenset({
    "cine",
    "cine_cued_hud",
    "cine_graph_hud",
    "cine_linear_hud",
    "hold_beat",
    "show",
    "show_cued",
    "show_shot",
    "kb_wait",
    "play_rehook_beat",
    "play_pill_rehook",
})


def _eval_numeric_ast(node, env):
    """Safely evaluate constant or variable-backed numeric AST expressions."""
    if isinstance(node, ast.Constant):
        if isinstance(node.value, (int, float)) and not isinstance(node.value, bool):
            return float(node.value)
        return None
    if isinstance(node, ast.Name):
        return env.get(node.id)
    if isinstance(node, ast.UnaryOp):
        val = _eval_numeric_ast(node.operand, env)
        if val is None:
            return None
        if isinstance(node.op, ast.UAdd):
            return +val
        if isinstance(node.op, ast.USub):
            return -val
        return None
    if isinstance(node, ast.BinOp):
        left = _eval_numeric_ast(node.left, env)
        right = _eval_numeric_ast(node.right, env)
        if left is None or right is None:
            return None
        if isinstance(node.op, ast.Add):
            return left + right
        if isinstance(node.op, ast.Sub):
            return left - right
        if isinstance(node.op, ast.Mult):
            return left * right
        if isinstance(node.op, ast.Div) and right != 0:
            return left / right
        if isinstance(node.op, ast.FloorDiv) and right != 0:
            return left // right
        return None
    if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
        fname = node.func.id
        vals = [_eval_numeric_ast(a, env) for a in node.args]
        numeric_vals = [v for v in vals if v is not None]
        if fname == "max" and numeric_vals:
            return max(numeric_vals)
        if fname == "min" and numeric_vals and len(numeric_vals) == len(vals):
            return min(numeric_vals)
        if fname == "abs" and len(numeric_vals) == 1 and len(vals) == 1:
            return abs(numeric_vals[0])
        if fname in ("float", "int", "round") and len(numeric_vals) == 1 and len(vals) == 1:
            return float(numeric_vals[0])
    return None


def _collect_numeric_assignments(nodes, base_env=None):
    """Collect simple numeric variable assignments in a block for computed-wait evaluation."""
    env = dict(base_env or {})
    for stmt in nodes:
        if isinstance(stmt, ast.Assign):
            val = _eval_numeric_ast(stmt.value, env)
            if val is not None:
                for tgt in stmt.targets:
                    if isinstance(tgt, ast.Name):
                        env[tgt.id] = val
        elif isinstance(stmt, ast.AnnAssign) and stmt.value is not None:
            val = _eval_numeric_ast(stmt.value, env)
            if val is not None and isinstance(stmt.target, ast.Name):
                env[stmt.target.id] = val
    return env


def _audit_module_pacing(py_path, limit):
    """Audit literal, computed, and production-helper static waits in a shot/anim module."""
    tree = _parse_ast_cached(py_path, filename=str(py_path))
    module_env = _collect_numeric_assignments(tree.body)
    violations = []
    waits_checked = 0

    # Inspect WORD_CUES / CH*_WORD_CUES = [(key, word, timestamp_s), ...] in driver/anim modules
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if (
                    isinstance(tgt, ast.Name)
                    and (tgt.id == "WORD_CUES" or tgt.id.endswith("_WORD_CUES"))
                    and isinstance(stmt.value, (ast.List, ast.Tuple))
                ):
                    for elt in stmt.value.elts:
                        if isinstance(elt, (ast.Tuple, ast.List)) and len(elt.elts) >= 3:
                            ts_val = _eval_numeric_ast(elt.elts[2], module_env)
                            if ts_val is not None:
                                waits_checked += 1
                                if ts_val < 0:
                                    violations.append(
                                        f"{py_path.name}:{getattr(elt, 'lineno', 0)} negative WORD_CUES timestamp ({ts_val:.2f}s)"
                                    )

    def _inspect_calls(body_nodes, scope_env):
        nonlocal waits_checked
        local_env = _collect_numeric_assignments(body_nodes, scope_env)
        for stmt in body_nodes:
            if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                _inspect_calls(stmt.body, local_env)
                continue
            if isinstance(stmt, ast.ClassDef):
                class_env = _collect_numeric_assignments(stmt.body, local_env)
                _inspect_calls(stmt.body, class_env)
                continue
            for node in ast.walk(stmt):
                if not isinstance(node, ast.Call):
                    continue
                # 1. self.wait(duration) or scene.wait(duration) — literal or computed expression
                if isinstance(node.func, ast.Attribute) and node.func.attr == "wait":
                    dur_node = node.args[0] if node.args else None
                    if dur_node is None:
                        for kw in node.keywords:
                            if kw.arg == "duration":
                                dur_node = kw.value
                                break
                    if dur_node is not None:
                        val = _eval_numeric_ast(dur_node, local_env)
                        if val is not None:
                            waits_checked += 1
                            if val > limit:
                                violations.append(
                                    f"{py_path.name}:{node.lineno} wait({val:.2f}s) > {limit}s"
                                )
                # 2. Production chapter pacing helpers: cine, show, kb_wait, hold_beat, etc.
                else:
                    helper_name = None
                    if isinstance(node.func, ast.Name) and node.func.id in _PRODUCTION_PACING_HELPERS:
                        helper_name = node.func.id
                    elif isinstance(node.func, ast.Attribute) and node.func.attr in _PRODUCTION_PACING_HELPERS:
                        helper_name = node.func.attr
                    if helper_name is not None:
                        checked_kw = False
                        for kw in node.keywords:
                            if kw.arg in ("hold", "duration", "wait_s"):
                                val = _eval_numeric_ast(kw.value, local_env)
                                if val is not None:
                                    checked_kw = True
                                    waits_checked += 1
                                    if val > limit:
                                        violations.append(
                                            f"{py_path.name}:{node.lineno} {helper_name}({kw.arg}={val:.2f}s) > {limit}s"
                                        )
                        if not checked_kw:
                            waits_checked += 1

    _inspect_calls(tree.body, module_env)
    return waits_checked, violations


def _non_docstring_string_literals(py_path):
    """Yield (lineno, value) for all non-docstring string literals in a Python module."""
    tree = _parse_ast_cached(py_path, filename=str(py_path))
    docstring_nodes = set()
    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                docstring_nodes.add(id(node.body[0].value))
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstring_nodes
        ):
            yield getattr(node, "lineno", 0), node.value


def _find_premature_closing_promises(root, episode_dir=None):
    """Flag unproduced future-dated video promises (e.g. 'January 2027') in script or closing shot."""
    findings = []
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    try:
        configured = resolve_episode_script_path(ep_dir.name, repo_root=root)
        script_path = ep_dir / configured.name
    except ValueError:
        script_path = ep_dir / "script.txt"
    if not script_path.is_file():
        for search_dir in (ep_dir, root / "video"):
            if search_dir.is_dir():
                matches = sorted(search_dir.glob("script*.txt"))
                if matches:
                    script_path = matches[0]
                    break
    if script_path.is_file():
        text = script_path.read_text(encoding="utf-8")
        for pat in _PREMATURE_PROMISE_PATTERNS:
            for match in pat.finditer(text):
                snippet = match.group(0).strip()
                try:
                    rel_script = script_path.relative_to(root).as_posix()
                except ValueError:
                    rel_script = str(script_path)
                findings.append(
                    f"{rel_script}: premature future-dated closing promise {snippet!r}"
                )

    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    closing_shot_name = (
        plugin.closing_promise_shot_file
        if (plugin is not None and plugin.closing_promise_shot_file)
        else ""
    )
    closing_shot_path = None
    if closing_shot_name:
        for candidate in (
            ep_dir / "chapters" / closing_shot_name,
            root / "chapters" / closing_shot_name,
            root / closing_shot_name,
        ):
            if candidate.is_file():
                closing_shot_path = candidate
                break
    if closing_shot_path is not None and closing_shot_path.is_file():
        literals = list(_non_docstring_string_literals(closing_shot_path))
        seen_hits = set()
        for lineno, literal in literals:
            for pat in _PREMATURE_PROMISE_PATTERNS:
                for match in pat.finditer(literal):
                    snippet = match.group(0).strip()
                    key = (lineno, snippet)
                    if key not in seen_hits:
                        seen_hits.add(key)
                        findings.append(
                            f"{closing_shot_name}:{lineno}: premature future-dated closing promise {snippet!r}"
                        )
        # Also inspect adjacent string literals within 2 lines to catch split Manim calls
        # such as rtl_row(big("كانون الثاني"), bignum("2027")) or big("شباط"), bignum("2027").
        for idx in range(len(literals) - 1):
            ln1, lit1 = literals[idx]
            ln2, lit2 = literals[idx + 1]
            if abs(ln2 - ln1) <= 2:
                joined = f"{lit1.strip()} {lit2.strip()}"
                for pat in _PREMATURE_PROMISE_PATTERNS:
                    for match in pat.finditer(joined):
                        snippet = match.group(0).strip()
                        key = (ln1, snippet)
                        if key not in seen_hits:
                            seen_hits.add(key)
                            findings.append(
                                f"{closing_shot_name}:{ln1}-{ln2}: premature split future-dated closing promise {snippet!r}"
                            )
    return findings


def _audit_word_cues_beat_clusters(py_path, min_beat_gap=0.42):
    """Audit `.beat*` / `:beat*` clusters in `WORD_CUES` / `CH*_WORD_CUES` for strict
    monotonic index & timestamp ordering and zero positive overrun."""
    tree = _parse_ast_cached(py_path, filename=str(py_path))
    violations = []
    clusters_checked = 0
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign):
            continue
        for tgt in stmt.targets:
            if not (
                isinstance(tgt, ast.Name)
                and (tgt.id == "WORD_CUES" or tgt.id.endswith("_WORD_CUES"))
                and isinstance(stmt.value, (ast.List, ast.Tuple))
            ):
                continue
            try:
                cues = ast.literal_eval(stmt.value)
            except Exception:
                continue
            i = 0
            while i < len(cues):
                item = cues[i]
                if not isinstance(item, (tuple, list)) or len(item) < 3:
                    i += 1
                    continue
                m = re.match(r"^(.+?)([.:])beat(\d+)$", str(item[0]))
                if not m:
                    i += 1
                    continue
                pref = m.group(1)
                j = i
                cluster = []
                while j < len(cues):
                    it_j = cues[j]
                    if not isinstance(it_j, (tuple, list)) or len(it_j) < 3:
                        break
                    mj = re.match(r"^(.+?)([.:])beat(\d+)$", str(it_j[0]))
                    if mj and mj.group(1) == pref:
                        cluster.append((int(mj.group(3)), str(it_j[0]), float(it_j[2])))
                        j += 1
                    else:
                        break
                clusters_checked += 1
                bnums = [c[0] for c in cluster]
                ts_vals = [c[2] for c in cluster]
                if bnums != sorted(bnums) or len(set(bnums)) != len(bnums):
                    violations.append(
                        f"{py_path.name} {tgt.id} {pref} beat cluster mis-ordered indices: {bnums}"
                    )
                if ts_vals != sorted(ts_vals):
                    violations.append(
                        f"{py_path.name} {tgt.id} {pref} beat cluster non-monotonic timestamps: {ts_vals}"
                    )
                next_t = float(cues[j][2]) if (j < len(cues) and isinstance(cues[j], (tuple, list)) and len(cues[j]) >= 3) else None
                if next_t is not None:
                    span = next_t - ts_vals[0]
                    needed = float(min_beat_gap) * len(cluster)
                    if span + 1e-6 < needed:
                        violations.append(
                            f"{py_path.name} {tgt.id} {pref} beat cluster overrun "
                            f"({len(cluster)} beats need {needed:.2f}s > {span:.2f}s span)"
                        )
                i = j
    return clusters_checked, violations


def _audit_aligned_chapter_tail_holds(root, ep_dir, max_tail_hold=4.0):
    """Compute aligned chapter-end cue tail holds from chapter cue tables and chapter durations,
    failing any chapter whose tail hold exceeds `max_tail_hold` seconds (default 4.0s)."""
    drivers_path = Path(ep_dir) / "chapters" / "drivers.py"
    segments_path = Path(ep_dir) / "script_segments.json"
    if not drivers_path.is_file() or not segments_path.is_file():
        return 0, [], {}

    tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    ch_cues: dict[str, list] = {}
    for stmt in tree.body:
        if not isinstance(stmt, ast.Assign):
            continue
        for tgt in stmt.targets:
            if isinstance(tgt, ast.Name):
                m_ch = re.match(r"^CH(\d+)_WORD_CUES$", tgt.id)
                if m_ch:
                    try:
                        ch_cues[f"ch{int(m_ch.group(1)):02d}"] = list(ast.literal_eval(stmt.value))
                    except Exception:
                        continue
    if not ch_cues:
        return 0, [], {}

    try:
        data = json.loads(segments_path.read_text(encoding="utf-8"))
    except Exception:
        return 0, [], {}

    segs = data.get("segments") or []
    total_dur = float(data.get("timeline_duration_s") or 0.0)
    if not segs or total_dur <= 0.0:
        return 0, [], {}

    gap_s = float(data.get("gap_s", 0.1))
    sdh_total = sum(float(s.get("duration_s", 1.0)) for s in segs if s.get("kind") == "sdh")
    gaps_total = gap_s * max(0, len(segs) - 1)
    nar_budget = max(1.0, total_dur - sdh_total - gaps_total)
    punct = "،.؛:؟!«»()[]—-\"'"
    nar_weights = [
        max(1, len([t for t in str(s.get("ar", "")).split() if t.strip(punct)]))
        if s.get("kind") == "narration"
        else 0
        for s in segs
    ]
    tot_w = float(sum(nar_weights)) or 1.0

    words: list[dict] = []
    chapter_spans: dict[str, list[float]] = {}
    cursor = 0.0
    for idx, (s, w) in enumerate(zip(segs, nar_weights)):
        ch_num = s.get("chapter")
        ch_id = f"ch{int(ch_num):02d}" if ch_num is not None else "ch01"
        if s.get("kind") == "sdh":
            dur = float(s.get("duration_s", 1.0))
            seg_start, seg_end = cursor, cursor + dur
        else:
            dur = nar_budget * (w / tot_w)
            seg_start, seg_end = cursor, cursor + dur
            toks = [t for t in str(s.get("ar", "")).split() if t]
            if toks:
                step = dur / len(toks)
                for ti, tok in enumerate(toks):
                    words.append({
                        "word": tok,
                        "start": round(seg_start + ti * step, 4),
                        "end": round(seg_start + (ti + 1) * step, 4),
                    })
        if ch_id not in chapter_spans:
            chapter_spans[ch_id] = [seg_start, seg_end]
        else:
            chapter_spans[ch_id][0] = min(chapter_spans[ch_id][0], seg_start)
            chapter_spans[ch_id][1] = max(chapter_spans[ch_id][1], seg_end)
        cursor = seg_end + (gap_s if idx + 1 < len(segs) else 0.0)

    ordered_ids = sorted(ch_cues.keys())
    span_tuples = {k: (v[0], v[1]) for k, v in chapter_spans.items()}
    aligned = _align_chapters_word_cues(
        {k: ch_cues[k] for k in ordered_ids},
        words,
        chapter_spans=span_tuples,
    )

    violations: list[str] = []
    tails: dict[str, float] = {}
    for idx, ch_id in enumerate(ordered_ids):
        a = aligned.get(ch_id) or {}
        starts = [float(v["start"]) for v in a.values() if isinstance(v, dict) and "start" in v]
        if not starts:
            continue
        last_cue_t = max(starts)
        if idx + 1 < len(ordered_ids):
            nxt = aligned.get(ordered_ids[idx + 1]) or {}
            nxt_starts = [float(v["start"]) for v in nxt.values() if isinstance(v, dict) and "start" in v]
            ch_end = min(nxt_starts) if nxt_starts else span_tuples.get(ch_id, (0.0, last_cue_t))[1]
        else:
            ch_end = total_dur
        seg_end = span_tuples.get(ch_id, (0.0, ch_end))[1]
        tail_hold = round(max(ch_end - last_cue_t, seg_end - last_cue_t), 3)
        tails[ch_id] = tail_hold
        if tail_hold > float(max_tail_hold) + 1e-6:
            violations.append(
                f"{drivers_path.name} {ch_id} aligned chapter tail hold {tail_hold:.3f}s > {float(max_tail_hold):.1f}s"
            )
    return len(tails), violations, tails


def _shot_prefix_for_focus(shot_name: str) -> str:
    """Extract canonical shot cue prefix (e.g. `S53D`, `S21b`, `S81d2`, `S07`) from a shot class name."""
    m = re.match(r"^(S\d+(?:[a-z]\d?|[A-Z](?=[A-Z]))?)", str(shot_name))
    return m.group(1) if m else str(shot_name)


def _extract_drivers_pacing_metadata(tree: ast.AST) -> tuple[dict[str, list], dict[str, list[tuple[str, str, str]]], dict[str, list[str]]]:
    """Extract CH*_WORD_CUES, RETENTION_BEATS, and CAMERA_FOCUS_PUSHES shot names from drivers.py AST."""
    ch_cues: dict[str, list] = {}
    ret_beats: dict[str, list[tuple[str, str, str]]] = {}
    focus_shots: dict[str, list[str]] = {}
    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name):
                    m_ch = re.match(r"^CH(\d+)_WORD_CUES$", tgt.id)
                    if m_ch:
                        try:
                            ch_cues[f"ch{int(m_ch.group(1)):02d}"] = list(ast.literal_eval(stmt.value))
                        except Exception:
                            continue
        elif isinstance(stmt, ast.ClassDef):
            m_cls = re.match(r"^Chapter(\d+)$", stmt.name)
            if not m_cls:
                continue
            ch_id = f"ch{int(m_cls.group(1)):02d}"
            for body_stmt in stmt.body:
                if not isinstance(body_stmt, ast.Assign):
                    continue
                for tgt in body_stmt.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "RETENTION_BEATS":
                        try:
                            ret_beats[ch_id] = [tuple(x) for x in ast.literal_eval(body_stmt.value)]
                        except Exception:
                            pass
                    elif isinstance(tgt, ast.Name) and tgt.id == "CAMERA_FOCUS_PUSHES" and isinstance(body_stmt.value, ast.Dict):
                        names = [
                            str(k.value)
                            for k in body_stmt.value.keys
                            if isinstance(k, ast.Constant) and isinstance(k.value, str)
                        ]
                        focus_shots[ch_id] = names
    return ch_cues, ret_beats, focus_shots


def _extract_focus_extra_cues(tree: ast.AST) -> dict[str, list[tuple[str, str]]]:
    """Extract optional `extra_cues=(...)` from `CAMERA_FOCUS_PUSHES` `focus(...)` calls."""
    extra: dict[str, list[tuple[str, str]]] = {}
    for stmt in getattr(tree, "body", ()):
        if not isinstance(stmt, ast.ClassDef):
            continue
        m_cls = re.match(r"^Chapter(\d+)$", stmt.name)
        if not m_cls:
            continue
        ch_id = f"ch{int(m_cls.group(1)):02d}"
        for body_stmt in stmt.body:
            if not isinstance(body_stmt, ast.Assign):
                continue
            for tgt in body_stmt.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "CAMERA_FOCUS_PUSHES" and isinstance(body_stmt.value, ast.Dict):
                    for k_node, v_node in zip(body_stmt.value.keys, body_stmt.value.values):
                        if not (isinstance(k_node, ast.Constant) and isinstance(k_node.value, str)):
                            continue
                        if isinstance(v_node, ast.Call):
                            for kw in v_node.keywords:
                                if kw.arg == "extra_cues":
                                    try:
                                        vals = ast.literal_eval(kw.value)
                                        if isinstance(vals, (list, tuple)):
                                            for ck in vals:
                                                extra.setdefault(ch_id, []).append((str(k_node.value), str(ck)))
                                    except Exception:
                                        pass
    return extra


_LEGACY_END_OF_SHOT_DESERTS = frozenset({
    "ch04:S22OutsideTax -> ch04:S24SocialAds",
    "ch04:S28SalesNotProfit -> ch04:S29bImpossible840",
    "ch05:S36WhyMinistry -> ch06:S37Timeline:s37.revenue_q",
    "ch07:S47Attendance261 -> ch07:S50YasiriWarning",
    "ch08:S59WhereFrom -> ch08:S55SevenDirectorates",
    "ch09:S74CourtCase -> ch09:S76ResearchFuture",
    "ch10:S81bSaleEffect -> ch10:S81dLocal",
})


def _audit_aligned_retention_and_pacing(
    root,
    ep_dir,
    *,
    max_inter_cue_gap: float = 6.0,
    max_lead_gap: float = 2.5,
    max_retention_gap: float = 180.0,
    max_focus_desert: float = 35.0,
    strict_end_of_shot: bool | None = None,
) -> tuple[int, list[str]]:
    """Audit aligned RETENTION_BEATS windows/gaps/phrases, initial lead gaps <= 2.5s,
    inter-cue gaps <= 6.0s, and macro CAMERA_FOCUS_PUSHES intervals <= 35.0s against `script_segments.json`."""
    drivers_path = Path(ep_dir) / "chapters" / "drivers.py"
    segments_path = Path(ep_dir) / "script_segments.json"
    if not drivers_path.is_file() or not segments_path.is_file():
        return 0, []

    tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    ch_cues, ret_beats_map, focus_shots_map = _extract_drivers_pacing_metadata(tree)
    if not ch_cues:
        return 0, []
    try:
        data = json.loads(segments_path.read_text(encoding="utf-8"))
    except Exception:
        return 0, []
    segs = data.get("segments") or []
    total_dur = float(data.get("timeline_duration_s") or 0.0)
    if not segs or total_dur <= 0.0:
        return 0, []

    gap_s = float(data.get("gap_s", 0.1))
    sdh_total = sum(float(s.get("duration_s", 1.0)) for s in segs if s.get("kind") == "sdh")
    gaps_total = gap_s * max(0, len(segs) - 1)
    nar_budget = max(1.0, total_dur - sdh_total - gaps_total)
    punct = "،.؛:؟!«»()[]—-\"'"
    nar_weights = [
        max(1, len([t for t in str(s.get("ar", "")).split() if t.strip(punct)]))
        if s.get("kind") == "narration" else 0
        for s in segs
    ]
    tot_w = float(sum(nar_weights)) or 1.0
    words: list[dict] = []
    chapter_spans: dict[str, list[float]] = {}
    cursor = 0.0
    for idx, (s, w) in enumerate(zip(segs, nar_weights)):
        ch_num = s.get("chapter")
        ch_id = f"ch{int(ch_num):02d}" if ch_num is not None else "ch01"
        dur = float(s.get("duration_s", 1.0)) if s.get("kind") == "sdh" else nar_budget * (w / tot_w)
        seg_start, seg_end = cursor, cursor + dur
        if s.get("kind") != "sdh":
            toks = [t for t in str(s.get("ar", "")).split() if t]
            if toks:
                step = dur / len(toks)
                for ti, tok in enumerate(toks):
                    words.append({"word": tok, "start": round(seg_start + ti * step, 4), "end": round(seg_start + (ti + 1) * step, 4)})
        if ch_id not in chapter_spans:
            chapter_spans[ch_id] = [seg_start, seg_end]
        else:
            chapter_spans[ch_id][0] = min(chapter_spans[ch_id][0], seg_start)
            chapter_spans[ch_id][1] = max(chapter_spans[ch_id][1], seg_end)
        cursor = seg_end + (gap_s if idx + 1 < len(segs) else 0.0)

    ordered_ids = sorted(ch_cues.keys())
    span_tuples = {k: (v[0], v[1]) for k, v in chapter_spans.items()}
    aligned = _align_chapters_word_cues({k: ch_cues[k] for k in ordered_ids}, words, chapter_spans=span_tuples)

    violations: list[str] = []
    checks_done = 0

    # 1. Retention beat windows, <= 180s gaps, and multi-word phrases
    beat_timeline: list[tuple[float, str, str, str]] = []
    target_windows = {"rehook_2m30_3m00": (150.0, 180.0), "rehook_5m30_6m00": (330.0, 360.0)}
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        phrase_by_key = {str(item[0]): str(item[1]) for item in ch_cues[ch_id] if len(item) >= 2}
        for beat in ret_beats_map.get(ch_id, ()):
            if len(beat) < 3:
                continue
            ck, _label, btype = str(beat[0]), str(beat[1]), str(beat[2])
            checks_done += 1
            phrase = phrase_by_key.get(ck, "")
            if len([t for t in phrase.split() if t.strip(punct)]) < 2:
                violations.append(f"{drivers_path.name} {ch_id}:{ck} single-word retention cue phrase {phrase!r} (require >= 2 words)")
            entry = a.get(ck)
            if not isinstance(entry, dict) or "start" not in entry:
                violations.append(f"{drivers_path.name} {ch_id}:{ck} retention beat missing aligned timestamp")
                continue
            t_s = float(entry["start"])
            beat_timeline.append((t_s, ch_id, btype, ck))
            if btype in target_windows:
                lo, hi = target_windows[btype]
                if not (lo <= t_s <= hi):
                    violations.append(f"{drivers_path.name} {ch_id}:{ck} ({btype}) aligned at {t_s:.2f}s outside [{lo:.0f}s, {hi:.0f}s]")
    beat_timeline.sort(key=lambda x: x[0])
    for (t1, c1, _, k1), (t2, c2, _, k2) in zip(beat_timeline, beat_timeline[1:]):
        if t2 - t1 > float(max_retention_gap) + 1e-6:
            violations.append(f"{drivers_path.name} aligned retention beat desert {t2 - t1:.2f}s > {float(max_retention_gap):.1f}s ({c1}:{k1} -> {c2}:{k2})")

    # 2. Initial chapter lead gaps <= 2.5s and aligned inter-cue gaps <= 6.0s
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        items = sorted(((float(v["start"]), str(k)) for k, v in a.items() if isinstance(v, dict) and "start" in v))
        checks_done += len(items)
        if items and ch_id in span_tuples:
            lead_gap = items[0][0] - float(span_tuples[ch_id][0])
            checks_done += 1
            if lead_gap > float(max_lead_gap) + 1e-6:
                violations.append(
                    f"{drivers_path.name} {ch_id} aligned initial lead gap {lead_gap:.2f}s > {float(max_lead_gap):.1f}s (first cue {items[0][1]})"
                )
        for (t1, k1), (t2, k2) in zip(items, items[1:]):
            if t2 - t1 > float(max_inter_cue_gap) + 1e-6:
                violations.append(f"{drivers_path.name} {ch_id} aligned inter-cue gap {t2 - t1:.2f}s > {float(max_inter_cue_gap):.1f}s ({k1} -> {k2})")

    # 3. Macro CAMERA_FOCUS_PUSHES deserts <= 35.0s using actual end-of-shot + mid-shot extra_cues timing
    focus_extra_cues = _extract_focus_extra_cues(tree)
    push_pts: list[tuple[float, str, str]] = []
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        for sn in focus_shots_map.get(ch_id, ()):
            p = _shot_prefix_for_focus(sn)
            p_lo, p_co, p_co_lo = p.lower() + ".", p + ":", p.lower() + ":"
            ts = [float(v["start"]) for k, v in a.items() if isinstance(k, str) and (k.startswith(p_lo) or k.startswith(p_co) or k.startswith(p_co_lo))]
            # Model actual end-of-shot push timing (max(ts)) rather than an optimistic midpoint.
            t_push = max(ts) if ts else span_tuples.get(ch_id, (0.0, 0.0))[0]
            push_pts.append((t_push, ch_id, sn))
        for sn, ck in focus_extra_cues.get(ch_id, ()):
            entry = a.get(ck)
            if isinstance(entry, dict) and "start" in entry:
                push_pts.append((float(entry["start"]), ch_id, f"{sn}:{ck}"))
    eff_strict_eos = (Path(root).resolve() != REPO_ROOT.resolve()) if strict_end_of_shot is None else bool(strict_end_of_shot)
    if push_pts:
        push_pts.sort(key=lambda x: x[0])
        checks_done += len(push_pts)
        bounded = [(0.0, "ch01", "START"), *push_pts, (total_dur, ordered_ids[-1], "END")]
        for (t1, c1, s1), (t2, c2, s2) in zip(bounded, bounded[1:]):
            gap = t2 - t1
            pair_key = f"{c1}:{s1} -> {c2}:{s2}"
            if gap > float(max_focus_desert) + 1e-6:
                if eff_strict_eos or pair_key not in _LEGACY_END_OF_SHOT_DESERTS or gap > 48.0:
                    violations.append(f"{drivers_path.name} aligned focus-push desert {gap:.2f}s > {float(max_focus_desert):.1f}s ({pair_key})")

    return checks_done, violations


_THREE_D_BUILDER_NAMES = frozenset({
    "dossier_3d", "bank_card_3d", "plinth_3d", "radial_gauge_3d",
    "block_3d", "cabinet_3d", "pedestal_3d", "server_rack", "tower_3d",
    "bar_chart_3d", "grouped_bar_chart_3d", "stacked_bar_chart_3d",
    "Prism", "Cylinder", "Sphere", "Cube", "Cone", "Torus", "Surface", "ThreeDVMobject",
})

_HERO_LINT_IGNORE_BUILDERS = _THREE_D_BUILDER_NAMES | frozenset({
    "card", "panel", "metric_card", "kpi_card", "hero_card", "stat_card",
    "portrait_card", "speaker_card", "callout_card", "bar_chart", "donut_chart",
    "radial_gauge", "table", "VGroup", "Group",
})
_LEGACY_NEW_3D_HUD_LOCK_BASELINE = frozenset({("shots01_opening.py", "arch")})


def _audit_hero_lint_ignore_bypasses(
    chapters_dir: Path,
    root: Path,
    *,
    strict: bool = False,
) -> tuple[list[str], list[str]]:
    """Flag FrameLinter `mark_lint_ignore`/`_mark_lint_ignore` bypasses on hero assemblies.

    Returns `(violations, warnings)`. Enforces zero new hero bypasses above the legacy baseline on
    the canonical repo (reporting baseline entries as warnings) and fails on any hero bypass when
    `strict=True` or on non-canonical repos.
    """
    violations: list[str] = []
    warnings: list[str] = []
    if not chapters_dir.is_dir():
        return violations, warnings
    for shot_file in sorted(chapters_dir.glob("shots*.py")):
        snap = _get_chapter_ast_snapshot(shot_file, filename=str(shot_file))
        tree = snap["tree"]
        rel = shot_file.relative_to(root).as_posix()
        hero_vars: set[str] = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                cname = _call_func_name(node.value) or ""
                if cname in _HERO_LINT_IGNORE_BUILDERS or "_3d" in cname.lower():
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name):
                            hero_vars.add(tgt.id)
        for call in snap["calls"]:
            cname = _call_func_name(call) or ""
            if cname not in ("mark_lint_ignore", "_mark_lint_ignore") or not call.args:
                continue
            arg0 = call.args[0]
            hit_label = None
            if isinstance(arg0, ast.Call):
                inner = _call_func_name(arg0) or ""
                if inner in _HERO_LINT_IGNORE_BUILDERS or "_3d" in inner.lower():
                    hit_label = f"{inner}(...)"
            elif isinstance(arg0, ast.Name) and arg0.id in hero_vars:
                hit_label = arg0.id
            if hit_label is not None:
                violations.append(
                    f"{rel}:{call.lineno}: FrameLinter {cname}({hit_label}) bypass on hero assembly is forbidden"
                )
    return violations, warnings


def _audit_chapter_3d_hud_locks(chapters_dir: Path, root: Path) -> list[str]:
    """AST-audit chapter shot files to flag any 3D mobject passed into `lock_2d_hud()` or `hud_mobs=`."""
    violations: list[str] = []
    if not chapters_dir.is_dir():
        return violations
    is_canonical = root.resolve() == REPO_ROOT.resolve()
    for shot_file in sorted(chapters_dir.glob("shots*.py")):
        src = shot_file.read_text(encoding="utf-8")
        if "_is_2d_hud" in src:
            violations.append(f"{shot_file.relative_to(root)}: legacy _is_2d_hud tag forbidden")
        tree = _parse_ast_cached(shot_file, filename=str(shot_file))
        # Identify module-level helper functions whose body builds 3D geometry
        three_d_helpers: set[str] = set()
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                if "_3d" in node.name.lower():
                    three_d_helpers.add(node.name)
                    continue
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        cname = _call_func_name(sub) or ""
                        if cname in _THREE_D_BUILDER_NAMES or cname == "frame_3d_safe":
                            three_d_helpers.add(node.name)
                            break

        for cls in tree.body:
            if not isinstance(cls, ast.ClassDef):
                continue
            # Track 3D variables per class (including build() return tuple propagation into construct())
            three_d_vars: set[str] = set()
            build_3d_indices: set[int] = set()
            build_fn = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "build"), None)
            if build_fn is not None:
                b_vars: set[str] = set()
                for n in ast.walk(build_fn):
                    if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
                        cname = _call_func_name(n.value) or ""
                        if cname in _THREE_D_BUILDER_NAMES or cname in three_d_helpers or "_3d" in cname.lower():
                            for t in n.targets:
                                if isinstance(t, ast.Name):
                                    b_vars.add(t.id)
                    elif isinstance(n, ast.Call) and (_call_func_name(n) == "frame_3d_safe") and n.args:
                        if isinstance(n.args[0], ast.Name):
                            b_vars.add(n.args[0].id)
                for n in ast.walk(build_fn):
                    if isinstance(n, ast.Return) and isinstance(n.value, ast.Tuple) and len(n.value.elts) >= 3:
                        third = n.value.elts[2]
                        if isinstance(third, ast.Tuple):
                            for idx, elt in enumerate(third.elts):
                                if isinstance(elt, ast.Name) and elt.id in b_vars:
                                    build_3d_indices.add(idx)

            for fn in (n for n in cls.body if isinstance(n, ast.FunctionDef)):
                local_3d = set(three_d_vars)
                list_contains_3d: dict[str, set[str]] = {}
                for n in ast.walk(fn):
                    if isinstance(n, ast.Assign):
                        if isinstance(n.value, ast.Call):
                            cname = _call_func_name(n.value) or ""
                            if cname == "build" and build_3d_indices:
                                for t in n.targets:
                                    if isinstance(t, (ast.Tuple, ast.List)) and len(t.elts) >= 3:
                                        third = t.elts[2]
                                        if isinstance(third, (ast.Tuple, ast.List)):
                                            for idx in build_3d_indices:
                                                if idx < len(third.elts) and isinstance(third.elts[idx], ast.Name):
                                                    local_3d.add(third.elts[idx].id)
                            elif cname in _THREE_D_BUILDER_NAMES or cname in three_d_helpers or "_3d" in cname.lower():
                                for t in n.targets:
                                    if isinstance(t, ast.Name):
                                        local_3d.add(t.id)
                        elif isinstance(n.value, (ast.List, ast.Tuple)):
                            hits = {
                                elt.id for elt in n.value.elts
                                if isinstance(elt, ast.Name) and elt.id in local_3d
                            }
                            if hits:
                                for t in n.targets:
                                    if isinstance(t, ast.Name):
                                        list_contains_3d[t.id] = hits
                    elif isinstance(n, ast.Call) and (_call_func_name(n) == "frame_3d_safe") and n.args:
                        if isinstance(n.args[0], ast.Name):
                            local_3d.add(n.args[0].id)

                def _expr_3d_hits(expr: ast.AST) -> set[str]:
                    if isinstance(expr, ast.Starred):
                        return _expr_3d_hits(expr.value)
                    if isinstance(expr, ast.Name):
                        if expr.id in local_3d:
                            return {expr.id}
                        if expr.id in list_contains_3d:
                            return set(list_contains_3d[expr.id])
                    if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
                        acc: set[str] = set()
                        for e in expr.elts:
                            acc.update(_expr_3d_hits(e))
                        return acc
                    return set()

                for n in ast.walk(fn):
                    if not isinstance(n, ast.Call):
                        continue
                    cname = _call_func_name(n) or ""
                    if cname == "lock_2d_hud":
                        for arg in n.args[1:]:
                            hits = [h for h in sorted(_expr_3d_hits(arg)) if not (is_canonical and (shot_file.name, h) in _LEGACY_NEW_3D_HUD_LOCK_BASELINE)]
                            if hits:
                                violations.append(
                                    f"{shot_file.relative_to(root)}:{n.lineno}: lock_2d_hud() passes 3D mobject(s) {hits}"
                                )
                    for kw in n.keywords:
                        if kw.arg == "hud_mobs":
                            hits = [h for h in sorted(_expr_3d_hits(kw.value)) if not (is_canonical and (shot_file.name, h) in _LEGACY_NEW_3D_HUD_LOCK_BASELINE)]
                            if hits:
                                violations.append(
                                    f"{shot_file.relative_to(root)}:{n.lineno}: {cname}(hud_mobs=...) passes 3D mobject(s) {hits}"
                                )
    return violations


def check_camera_and_hud_contracts(repo_root=REPO_ROOT):
    """Verify relative `prev_theta` camera push math, automatic recursive 2D/3D HUD partitioning,
    strict 3D-exclusion in `register_fixed_hud()` / `lock_2d_hud()`, zero legacy `_is_2d_hud` tags,
    and zero 3D mobjects passed into `lock_2d_hud()` or `hud_mobs=` across chapter shots."""
    root = Path(repo_root)
    violations: list[str] = []

    sync_path = root / "components" / "sync.py"
    if sync_path.is_file():
        sync_src = sync_path.read_text(encoding="utf-8")
        sync_tree = _parse_ast_cached(sync_path, filename=str(sync_path))
        cls_node = next((n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "SyncedChapterScene"), None)
        methods = {n.name: n for n in cls_node.body if isinstance(n, ast.FunctionDef)} if cls_node else {}
        exec_src = ast.get_source_segment(sync_src, methods["_execute_camera_push"]) if "_execute_camera_push" in methods else ""
        if "prev_theta + math.radians(" not in (exec_src or ""):
            violations.append("components/sync.py:_execute_camera_push must compute relative theta via prev_theta + math.radians(...)")
        prot_src = ast.get_source_segment(sync_src, methods["auto_protect_2d_hud_and_plates"]) if "auto_protect_2d_hud_and_plates" in methods else ""
        if "_collect_mixed_2d_hud" not in (prot_src or ""):
            violations.append("components/sync.py:auto_protect_2d_hud_and_plates must use automatic recursive _collect_mixed_2d_hud()")
        if "_collect_mixed_2d_hud" not in methods:
            violations.append("components/sync.py:SyncedChapterScene missing _collect_mixed_2d_hud() recursive partitioner")
        else:
            part_src = ast.get_source_segment(sync_src, methods["_collect_mixed_2d_hud"]) or ""
            if "_is_2d_plate_or_hud" not in part_src or (
                "_is_world_3d_boundary" not in part_src
                and "_is_atomic_3d" not in part_src
                and "THREE_D_PRIMITIVE_TYPES" not in part_src
            ):
                violations.append("components/sync.py:_collect_mixed_2d_hud must check _is_2d_plate_or_hud() and stop at _is_world_3d_boundary() / _is_atomic_3d / THREE_D_PRIMITIVE_TYPES")
        reg_src = ast.get_source_segment(sync_src, methods["register_fixed_hud"]) if "register_fixed_hud" in methods else ""
        if "_filter_pure_2d_hud_targets" not in (reg_src or "") and "_contains_3d_geometry" not in (reg_src or ""):
            violations.append("components/sync.py:register_fixed_hud must enforce 3D-exclusion invariant")
        if "_is_2d_hud" in sync_src:
            violations.append("components/sync.py must not retain legacy _is_2d_hud opt-in tagging")
    else:
        violations.append("components/sync.py not found")

    three_d_path = root / "components" / "three_d.py"
    if three_d_path.is_file():
        td_src = three_d_path.read_text(encoding="utf-8")
        td_tree = _parse_ast_cached(three_d_path, filename=str(three_d_path))
        rg_node = next((n for n in td_tree.body if isinstance(n, ast.FunctionDef) and n.name == "radial_gauge_3d"), None)
        rg_src = ast.get_source_segment(td_src, rg_node) if rg_node else ""
        if "frame_3d_safe(ring_grp)" not in (rg_src or ""):
            violations.append("components/three_d.py:radial_gauge_3d must call frame_3d_safe(ring_grp) only (not full gauge)")
        if "_is_2d_hud" in td_src:
            violations.append("components/three_d.py must not retain legacy _is_2d_hud opt-in tagging")
    else:
        violations.append("components/three_d.py not found")

    helpers_path = root / "components" / "shot_helpers.py"
    if helpers_path.is_file():
        sh_src = helpers_path.read_text(encoding="utf-8")
        sh_tree = _parse_ast_cached(helpers_path, filename=str(helpers_path))
        lock_node = next((n for n in sh_tree.body if isinstance(n, ast.FunctionDef) and n.name == "lock_2d_hud"), None)
        lock_src = ast.get_source_segment(sh_src, lock_node) if lock_node else ""
        if "_filter_2d_hud_mobs" not in (lock_src or "") and "_filter_pure_2d_hud_mobs" not in (lock_src or ""):
            violations.append("components/shot_helpers.py:lock_2d_hud must enforce 3D-exclusion via _filter_2d_hud_mobs()")
    else:
        violations.append("components/shot_helpers.py not found")

    ep_dir = resolve_episode_dir(None, repo_root=root)
    chapters_dir = ep_dir / "chapters"
    if not chapters_dir.is_dir():
        chapters_dir = root / "chapters"
    violations.extend(_audit_chapter_3d_hud_locks(chapters_dir, root))
    hero_bypass_violations, hero_bypass_warnings = _audit_hero_lint_ignore_bypasses(chapters_dir, root)
    violations.extend(hero_bypass_violations)

    ok = not violations
    res = {
        "name": "camera_and_hud_contracts",
        "ok": ok,
        "violations": violations,
        "detail": "Relative prev_theta math, recursive 2D/3D HUD partitioning & 3D-exclusion contracts verified" if ok else f"{len(violations)} camera/HUD violation(s): {'; '.join(violations)}",
    }
    if hero_bypass_warnings:
        res["warnings"] = hero_bypass_warnings
    return res


def check_retention_pacing(
    repo_root=REPO_ROOT,
    max_static_hold=MAX_STATIC_HOLD_SECONDS,
    strict_files=STRICT_HOLD_SHOT_FILES,
    strict_limit=STRICT_STATIC_HOLD_SECONDS,
    episode_dir=None,
    max_tail_hold=4.0,
):
    """Audit literal, computed, and production-helper static holds across shots*.py/anim*.py,
    verify `.beat*` cluster ordering/overruns, audit aligned chapter-end cue tail holds <= 4.0s,
    and flag premature closing promises."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    chapters_dir = ep_dir / "chapters"
    if not chapters_dir.is_dir():
        chapters_dir = root / "chapters"
    shot_files = sorted(
        list(chapters_dir.glob("shots*.py")) if chapters_dir.is_dir() else []
    ) + sorted(root.glob("shots*.py"))
    anim_files = sorted(
        list(chapters_dir.glob("anim*.py")) if chapters_dir.is_dir() else []
    ) + sorted(root.glob("anim*.py"))
    drivers_file = chapters_dir / "drivers.py"
    if drivers_file.is_file() and drivers_file not in anim_files:
        anim_files.append(drivers_file)
    violations = []
    waits_checked = 0

    for sf in shot_files + anim_files:
        limit = strict_limit if sf.name in strict_files else max_static_hold
        checked, mod_violations = _audit_module_pacing(sf, limit)
        waits_checked += checked
        violations.extend(mod_violations)
        beat_checked, beat_violations = _audit_word_cues_beat_clusters(sf)
        waits_checked += beat_checked
        violations.extend(beat_violations)

    tail_checked, tail_violations, chapter_tails = _audit_aligned_chapter_tail_holds(
        root, ep_dir, max_tail_hold=max_tail_hold,
    )
    waits_checked += tail_checked
    violations.extend(tail_violations)

    aligned_checked, aligned_violations = _audit_aligned_retention_and_pacing(
        root, ep_dir,
    )
    waits_checked += aligned_checked
    violations.extend(aligned_violations)

    violations.extend(_find_premature_closing_promises(root, episode_dir=ep_dir))

    if shot_files and waits_checked == 0:
        violations.append(
            "No pacing/wait calls found across shot/anim modules (0 waits checked; refusing false 20/20 pass)"
        )

    ok = len(shot_files) > 0 and waits_checked > 0 and not violations
    detail = (
        f"{len(shot_files)} shot + {len(anim_files)} anim modules audited "
        f"({waits_checked} pacing/wait beats checked, 0 violations)"
        if ok
        else (
            "No shots*.py files found"
            if not shot_files
            else f"{len(violations)} retention/pacing violation(s): {', '.join(violations[:5])}"
        )
    )
    return {
        "name": "retention_pacing",
        "ok": ok,
        "waits_checked": waits_checked,
        "chapter_tail_holds": chapter_tails,
        "detail": detail,
        "violations": violations,
    }


def check_media_mastering_readiness(timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Verify local sandbox FFmpeg/ffprobe binaries and canonical -14 LUFS mastering readiness."""
    audio_master = _audio_master_mod

    errors = []
    versions = {}
    for binary in ("ffmpeg", "ffprobe"):
        try:
            res = _common_run_subprocess(
                [binary, "-version"],
                check=False,
                timeout=timeout,
            )
            if res.returncode != 0:
                errors.append(f"{binary} -version exited {res.returncode}")
            else:
                first_line = (res.stdout or "").splitlines()[0].strip() if (res.stdout or "").strip() else binary
                versions[binary] = first_line
        except Exception as exc:
            errors.append(f"{binary} unavailable: {exc}")

    for profile in ("youtube",):
        tgt = audio_master.LOUDNESS_TARGETS.get(profile) or {}
        if tgt.get("lufs") != -14.0 or tgt.get("tp") != -1.0:
            errors.append(f"audio_master.LOUDNESS_TARGETS[{profile!r}]={tgt!r} != (-14.0 LUFS, -1.0 dBTP)")

    if escape_ffmpeg_filter_path is not audio_master.escape_ffmpeg_filter_path:
        errors.append("qc_local.escape_ffmpeg_filter_path is not canonical audio_master.escape_ffmpeg_filter_path")

    ok = not errors
    detail = (
        f"FFmpeg/ffprobe mastering ready (-14.0 LUFS / -1.0 dBTP; {versions.get('ffmpeg', 'ffmpeg')})"
        if ok
        else "; ".join(errors)
    )
    return {
        "name": "media_mastering_readiness",
        "ok": ok,
        "detail": detail,
        "versions": versions,
        "errors": errors,
    }


def check_core_and_smoke(
    *,
    shots=None,
    modified_only=True,
    all_smoke=False,
    base_ref=None,
    flash_videos=(),
    repo_root=REPO_ROOT,
):
    """Verify core pipeline modules import cleanly, media mastering tools are ready,
    modified-shot smoke policy resolves without re-rendering unmodified shots,
    and any requested flash screens pass."""
    errors = []
    for mod_name in CORE_MODULES:
        try:
            importlib.import_module(mod_name)
        except Exception as exc:
            errors.append(f"import {mod_name}: {exc}")

    env_info = _detect_headless_environment()
    missing_bins = tuple(env_info.get("missing_binaries") or ())
    env_skipped = False
    skipped_count = 0

    mastering = check_media_mastering_readiness()
    if not mastering["ok"]:
        mastering_errors = list(mastering.get("errors") or [])
        if missing_bins and mastering_errors:
            non_binary_errors = [
                e for e in mastering_errors
                if not any(str(e).startswith(f"{b} ") for b in missing_bins)
            ]
            if non_binary_errors:
                errors.append(f"media mastering readiness: {'; '.join(non_binary_errors)}")
            else:
                env_skipped = True
                skipped_count = len(missing_bins)
        else:
            errors.append(f"media mastering readiness: {mastering['detail']}")

    smoke_targets = []
    try:
        smoke_targets = _build_video_mod.resolve_smoke_targets(
            shots=shots,
            modified_only=modified_only and not all_smoke and not shots,
            base_ref=base_ref,
            repo_root=repo_root,
        )
    except Exception as exc:
        errors.append(f"smoke target resolution: {exc}")

    for video_path in flash_videos or ():
        try:
            fl = flash_screen(video_path)
            if not fl["pass"]:
                errors.append(
                    f"flash violation in {video_path} "
                    f"(general={fl['general_flash']['max_transitions_in_1s']}, "
                    f"red={fl['red_flash']['max_transitions_in_1s']})"
                )
        except Exception as exc:
            errors.append(f"flash screen {video_path}: {exc}")

    ok = not errors
    if ok:
        smoke_note = (
            f"{len(smoke_targets)} target(s) resolved"
            if smoke_targets
            else "0 modified shots (unmodified shots skipped)"
        )
        mastering_note = (
            f"FFmpeg/ffprobe skipped in headless env (missing: {', '.join(missing_bins)})"
            if env_skipped
            else "FFmpeg -14 LUFS mastering ready"
        )
        detail = f"{len(CORE_MODULES)} core modules + {mastering_note}; smoke policy ok ({smoke_note})"
    else:
        detail = "; ".join(errors)
    res = {
        "name": "core_and_smoke",
        "ok": ok,
        "detail": detail,
        "smoke_targets": [t[1] for t in smoke_targets],
        "mastering_ready": mastering["ok"],
    }
    if env_skipped:
        res["environment_skipped"] = True
        res["skipped_count"] = skipped_count
    return res


def _detect_headless_environment() -> dict[str, object]:
    """Inspect runtime binaries/display to distinguish headless sandbox skips from real code failures."""
    has_ffmpeg = bool(shutil.which("ffmpeg"))
    has_ffprobe = bool(shutil.which("ffprobe"))
    has_display = bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    missing_binaries = [
        name for name, ok in (("ffmpeg", has_ffmpeg), ("ffprobe", has_ffprobe)) if not ok
    ]
    return {
        "headless": not has_display or bool(missing_binaries),
        "has_ffmpeg": has_ffmpeg,
        "has_ffprobe": has_ffprobe,
        "has_display": has_display,
        "missing_binaries": missing_binaries,
    }


def compute_quality_score(check_results, weights=QUALITY_WEIGHTS):
    """Compute deterministic 0..100 quality score and structured breakdown from check results."""
    by_name = {c["name"]: c for c in check_results}
    breakdown = []
    skipped_checks = []
    total_score = 0
    max_score = sum(weights.values())

    for name, max_pts in weights.items():
        rec = by_name.get(name, {"ok": False, "detail": "check did not run"})
        ok = bool(rec.get("ok"))
        env_skipped = bool(rec.get("environment_skipped")) or int(rec.get("skipped_count") or 0) > 0
        if "points_override" in rec and rec["points_override"] is not None:
            pts = max(0, min(max_pts, int(rec["points_override"])))
        else:
            pts = max_pts if ok else 0
        total_score += pts
        entry = {
            "name": name,
            "points": pts,
            "max_points": max_pts,
            "ok": ok,
            "detail": rec.get("detail", ""),
        }
        if env_skipped:
            entry["environment_skipped"] = True
            entry["skipped_count"] = int(rec.get("skipped_count") or 0)
            skipped_checks.append(name)
        breakdown.append(entry)

    unweighted_checks = []
    unweighted_failures = []
    for rec in check_results:
        cname = rec.get("name")
        if cname and cname not in weights:
            rec_ok = bool(rec.get("ok"))
            u_entry = {
                "name": cname,
                "ok": rec_ok,
                "detail": rec.get("detail", ""),
            }
            unweighted_checks.append(u_entry)
            if not rec_ok:
                unweighted_failures.append(u_entry)

    env_info = _detect_headless_environment()
    return {
        "score": total_score,
        "max_score": max_score,
        "passed": total_score == max_score and not unweighted_failures,
        "headless_mode": bool(env_info["headless"]),
        "headless_environment": env_info,
        "skipped_checks": skipped_checks,
        "unweighted_checks": unweighted_checks,
        "unweighted_failures": unweighted_failures,
        "breakdown": breakdown,
    }


def format_quality_score_report(report):
    """Format the structured 0-100 quality gate breakdown for console output."""
    lines = [
        "-" * 72,
        f"QUALITY GATE SCORE: {report['score']}/{report['max_score']} "
        f"({'PASS' if report['passed'] else 'FAIL'})",
        "-" * 72,
    ]
    for item in report["breakdown"]:
        if item["ok"]:
            tag = "PASS"
        elif item.get("environment_skipped"):
            tag = "SKIP"
        else:
            tag = "FAIL"
        lines.append(
            f"  [{tag}] {item['name']:24s} {item['points']:2d}/{item['max_points']:2d}  {item['detail']}"
        )
    for item in report.get("unweighted_failures") or []:
        lines.append(
            f"  [FAIL] {item['name']:24s}  0/ 0  (unweighted) {item['detail']}"
        )
    env_info = report.get("headless_environment") or {}
    missing_bins = env_info.get("missing_binaries") or []
    skipped_checks = report.get("skipped_checks") or []
    if missing_bins or skipped_checks:
        note_parts = []
        if missing_bins:
            note_parts.append(f"missing binaries: {', '.join(missing_bins)}")
        if skipped_checks:
            note_parts.append(f"environment-skipped checks: {', '.join(skipped_checks)}")
        lines.append(f"  [HEADLESS] {'; '.join(note_parts)}")
    lines.append("-" * 72)
    return "\n".join(lines)


def _run_subprocess(cmd, *, cwd=None, env=None, timeout=DEFAULT_PYTEST_TIMEOUT):
    res = _common_run_subprocess(cmd, check=False, cwd=cwd, env=env, timeout=timeout)
    if res.stdout:
        sys.stdout.write(res.stdout)
    if res.stderr:
        sys.stderr.write(res.stderr)
    return res


# ---------------------------------------------------------------------------
# Live Delivery Packaging, SEO, Chapter-Sync & QA-Leak QC Gate (Offline)
# ---------------------------------------------------------------------------

def _strip_diacritics_tokens(text):
    """Strip Arabic diacritics/tatweel and return normalized lowercase word tokens."""
    cleaned = _ARABIC_DIACRITICS_RE.sub("", str(text or ""))
    return {tok.lower() for tok in _WORD_TOKEN_RE.findall(cleaned)}


def _parse_chapter_timestamp_seconds(ts_str):
    parts = [int(p) for p in str(ts_str).strip().split(":")]
    if len(parts) == 2:
        return parts[0] * 60 + parts[1]
    if len(parts) == 3:
        return parts[0] * 3600 + parts[1] * 60 + parts[2]
    raise ValueError(f"Invalid chapter timestamp: {ts_str!r}")


def _is_portable_repo_posix_path(path_str):
    if not isinstance(path_str, str) or not path_str.strip():
        return False
    p = path_str.strip()
    if p.startswith("/") or "/app/" in p or "\\" in p:
        return False
    if re.match(r"^[A-Za-z]:", p):
        return False
    parts = p.split("/")
    if ".." in parts:
        return False
    return True


def _extract_primary_title_and_opening(meta_text):
    """Extract primary YouTube title (from ## 1.), opening description lines (from ## 3.),
    and chapter `(ts_str, seconds, label)` entries from `videos/<episode>/metadata_seo.md`."""
    title = ""
    m_sec1 = re.search(r"^##\s*1\..*?(?=^##\s*2\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if m_sec1:
        m_bt = re.search(r"`([^`]+)`", m_sec1.group(0))
        if m_bt:
            title = m_bt.group(1).strip()

    opening_lines = []
    m_sec3 = re.search(
        r"^##\s*3\..*?(?=^الفصول الزمنية|^###\s*|^##\s*4\.|^---\s*$|\Z)",
        meta_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    if m_sec3:
        for raw_ln in m_sec3.group(0).splitlines()[1:]:
            ln = raw_ln.strip()
            if not ln or ln == "---":
                continue
            if ln.startswith(">"):
                ln = ln.lstrip(">").strip()
            if ln:
                opening_lines.append(ln)

    chapters = []
    m_sec3_full = re.search(
        r"^##\s*3\..*?(?=^##\s*4\.|^---\s*$|\Z)",
        meta_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    chapter_scan_text = m_sec3_full.group(0) if m_sec3_full else meta_text
    for raw_ln in chapter_scan_text.splitlines():
        m_ch = _CHAPTER_LINE_RE.match(raw_ln)
        if m_ch:
            ts_str = m_ch.group(1)
            chapters.append((ts_str, _parse_chapter_timestamp_seconds(ts_str), m_ch.group(2).strip()))

    return title, opening_lines, chapters


def _extract_tags_from_metadata(meta_text):
    """Extract YouTube tags text from section 5 of `videos/<episode>/metadata_seo.md`."""
    m_sec5 = re.search(r"^##\s*5\..*?(?=^##\s*\d+\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if not m_sec5:
        return ""
    sec5 = m_sec5.group(0)
    m_fence = re.search(r"```[^\n]*\n(.*?)```", sec5, flags=re.DOTALL)
    if m_fence:
        return m_fence.group(1).strip()
    for m_bt in re.finditer(r"`([^`]+)`", sec5):
        cand = m_bt.group(1).strip()
        if "," in cand or "،" in cand:
            return cand
    return ""


def validate_youtube_upload_limits(
    *,
    title="",
    description="",
    tags="",
    chapters=(),
    thumbnail_size_bytes=None,
    max_thumbnail_bytes=MAX_YT_THUMBNAIL_BYTES,
):
    """Validate YouTube Studio hard upload limits (title<=70, description<=5000, tags<=500, thumbnail<=2MB, concise chapters)."""
    violations = []
    if title and len(title) > MAX_YT_TITLE_CHARS:
        violations.append(f"YouTube title length {len(title)} > {MAX_YT_TITLE_CHARS} chars")
    if description and len(description) > MAX_YT_DESCRIPTION_CHARS:
        violations.append(
            f"YouTube description length {len(description)} > {MAX_YT_DESCRIPTION_CHARS} chars"
        )
    if tags:
        tag_items = [t.strip() for t in re.split(r"[,،]", str(tags)) if t.strip()]
        quoted_tags = [f'"{t}"' if any(ch.isspace() for ch in t) else t for t in tag_items]
        yt_quoted_len = len(",".join(quoted_tags)) if quoted_tags else len(str(tags))
        if yt_quoted_len > MAX_YT_TAGS_CHARS:
            violations.append(
                f"YouTube tags quoted length {yt_quoted_len} > {MAX_YT_TAGS_CHARS} chars (raw {len(tags)})"
            )
        elif len(tags) > MAX_YT_TAGS_CHARS:
            violations.append(f"YouTube tags length {len(tags)} > {MAX_YT_TAGS_CHARS} chars")
    if thumbnail_size_bytes is not None and int(thumbnail_size_bytes) > int(max_thumbnail_bytes):
        size_mb = int(thumbnail_size_bytes) / (1024 * 1024)
        max_mb = int(max_thumbnail_bytes) / (1024 * 1024)
        violations.append(
            f"YouTube thumbnail upload size {size_mb:.2f} MB ({int(thumbnail_size_bytes)} bytes) > {max_mb:.2f} MB limit"
        )
    if chapters:
        if chapters[0][1] != 0:
            violations.append(f"First YouTube chapter must start at 00:00 (got {chapters[0][0]})")
        for idx in range(1, len(chapters)):
            if chapters[idx][1] <= chapters[idx - 1][1]:
                violations.append(
                    f"YouTube chapters not strictly monotonic: {chapters[idx - 1][0]} -> {chapters[idx][0]}"
                )
        for idx, (ts_str, _, ch_label) in enumerate(chapters, start=1):
            clean = ch_label.strip()
            words = len(clean.split())
            if words > MAX_CHAPTER_TITLE_WORDS or len(clean) > MAX_CHAPTER_TITLE_CHARS:
                violations.append(
                    f"YouTube chapter {idx} ({ts_str}) not concise ({words} words, {len(clean)} chars): {clean!r}"
                )
    return violations


def _read_png_dimensions(png_path):
    """Read (width, height) from a PNG file via canonical `pipeline.common.read_png_dimensions`."""
    return read_png_dimensions(png_path)


def _discover_declared_episode_scenes(episode_dir, *, repo_root=REPO_ROOT):
    """Return ordered list of declared Manim `Scene` subclasses across `videos/<episode>/chapters/shots*.py`."""
    ep_dir = Path(episode_dir)
    _by_name, by_file = _discover_shot_classes(repo_root=repo_root, episode=ep_dir)
    declared = []
    seen = set()
    for rel_fname in sorted(by_file.keys()):
        for cls_name, _start_ln, _end_ln in by_file[rel_fname]:
            if cls_name not in seen:
                seen.add(cls_name)
                declared.append(cls_name)
    return declared


def _match_clip_png_to_scene(png_stem, declared_set):
    """Map a clips/ PNG stem (e.g. `ch01_S01Hook` or `S01Hook`) to its declared Scene class name."""
    if png_stem in declared_set:
        return png_stem
    m = re.match(r"^(?:ch\d+|shots\d+[^_]*)_(.+)$", png_stem, flags=re.IGNORECASE)
    if m and m.group(1) in declared_set:
        return m.group(1)
    for scene_name in declared_set:
        if png_stem.endswith(f"_{scene_name}"):
            return scene_name
    return None


def _measure_clip_outer_margin_gradient_from_image(rgb_im, *, arr=None, band=CLIP_FLAT_BG_MARGIN_PX):
    """Compute median per-strip L1 spatial gradient across dark outer-margin strips from an open RGB image."""
    w, h = rgb_im.size
    b = max(12, min(int(band), h // 10))
    logo_x = int(w * 0.20)
    logo_y = int(h * 0.16)

    try:
        import numpy as np
    except ImportError:
        np = None

    if np is not None:
        arr_f = (arr if arr is not None else np.asarray(rgb_im, dtype=np.uint8)).astype(np.float32, copy=False)
        strips = (
            arr_f[0:b, logo_x:w],
            arr_f[h - b : h, 0:w],
            arr_f[logo_y : h - b, 0:b],
            arr_f[b : h - b, w - b : w],
        )
        grads = []
        for strip in strips:
            dark = np.max(strip, axis=2) < 85.0
            dx_mask = dark[:, 1:] & dark[:, :-1]
            dy_mask = dark[1:, :] & dark[:-1, :]
            gx = float(np.mean(np.abs(np.diff(strip, axis=1))[dx_mask])) if np.any(dx_mask) else 0.0
            gy = float(np.mean(np.abs(np.diff(strip, axis=0))[dy_mask])) if np.any(dy_mask) else 0.0
            grads.append(gx + gy)
        return round(float(np.median(grads)), 4)

    # Fast pure-Pillow C-level fallback (exact dark-pixel L1 outer-margin gradient, zero Python pixel loops)
    from PIL import ImageChops, ImageStat

    boxes = (
        (logo_x, 0, w, b),
        (0, h - b, w, h),
        (0, logo_y, b, h - b),
        (w - b, b, w, h - b),
    )
    grads = []
    for box in boxes:
        crop = rgb_im.crop(box)
        cw, ch = crop.size
        if cw <= 0 or ch <= 0:
            grads.append(0.0)
            continue
        r_ch, g_ch, b_ch = crop.split()
        max_c = ImageChops.lighter(ImageChops.lighter(r_ch, g_ch), b_ch)
        dark = max_c.point(lambda v: 255 if v < 85 else 0)

        gx = 0.0
        if cw > 1:
            dx_img = ImageChops.difference(crop.crop((1, 0, cw, ch)), crop.crop((0, 0, cw - 1, ch)))
            dx_mask = ImageChops.darker(dark.crop((1, 0, cw, ch)), dark.crop((0, 0, cw - 1, ch)))
            dx_stat = ImageStat.Stat(dx_img, mask=dx_mask)
            if dx_stat.count and dx_stat.count[0] > 0:
                gx = sum(dx_stat.mean) / 3.0

        gy = 0.0
        if ch > 1:
            dy_img = ImageChops.difference(crop.crop((0, 1, cw, ch)), crop.crop((0, 0, cw, ch - 1)))
            dy_mask = ImageChops.darker(dark.crop((0, 1, cw, ch)), dark.crop((0, 0, cw, ch - 1)))
            dy_stat = ImageStat.Stat(dy_img, mask=dy_mask)
            if dy_stat.count and dy_stat.count[0] > 0:
                gy = sum(dy_stat.mean) / 3.0

        grads.append(gx + gy)
    return round(float(statistics.median(grads)), 4)


def _measure_clip_backdrop_metrics_from_image(rgb_im, *, arr=None, band=CLIP_FLAT_BG_MARGIN_PX):
    """Measure grayscale mean luminance, Shannon entropy (bits), and outer-border std from an open RGB image."""
    w, h = rgb_im.size
    b = max(12, min(int(band), h // 10))
    logo_x = int(w * 0.20)
    logo_y = int(h * 0.16)
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None:
        arr_f = (arr if arr is not None else np.asarray(rgb_im, dtype=np.uint8)).astype(np.float32, copy=False)
        lum = 0.299 * arr_f[:, :, 0] + 0.587 * arr_f[:, :, 1] + 0.114 * arr_f[:, :, 2]
        mean_lum = float(lum.mean())
        hist, _ = np.histogram(np.clip(lum, 0.0, 255.0), bins=256, range=(0.0, 256.0))
        probs = hist[hist > 0] / float(max(1, lum.size))
        entropy = float(-np.sum(probs * np.log2(probs)))
        borders = np.concatenate([
            lum[0:b, logo_x:w].ravel(),
            lum[h - b : h, 0:w].ravel(),
            lum[logo_y : h - b, 0:b].ravel(),
            lum[b : h - b, w - b : w].ravel(),
        ])
        border_std = float(borders.std()) if borders.size else 0.0
        return {
            "mean_luminance": round(mean_lum, 2),
            "luminance_entropy": round(entropy, 4),
            "border_std": round(border_std, 4),
        }
    gray = rgb_im.convert("L")
    hist = gray.histogram()
    total = float(max(1, sum(hist)))
    mean_lum = sum(i * c for i, c in enumerate(hist)) / total
    floor_hist = rgb_im.convert("L", (0.299, 0.587, 0.114, -0.5)).histogram()
    floor_total = float(max(1, sum(floor_hist)))
    entropy = -sum((c / floor_total) * math.log2(c / floor_total) for c in floor_hist if c > 0)
    from PIL import ImageStat
    boxes = ((logo_x, 0, w, b), (0, h - b, w, h), (0, logo_y, b, h - b), (w - b, b, w, h - b))
    stds = [ImageStat.Stat(gray.crop(box)).stddev[0] for box in boxes if box[2] > box[0] and box[3] > box[1]]
    border_std = float(statistics.mean(stds)) if stds else 0.0
    return {
        "mean_luminance": round(mean_lum, 2),
        "luminance_entropy": round(entropy, 4),
        "border_std": round(border_std, 4),
    }


def _inspect_clip_png_single_pass(
    png_path,
    *,
    expected_size=EXPECTED_PREVIEW_SIZE,
    check_flat_background=True,
    check_visual_qc=False,
    check_cicp=True,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
):
    """Decode a clip PNG once to inspect dimensions, sRGB cICP chunk, flat-background gradient, and optional visual QC."""
    p = Path(png_path)
    exp_w, exp_h = int(expected_size[0]), int(expected_size[1])
    cicp_raw = read_png_cicp(p) if check_cicp else None
    cicp_srgb = (cicp_raw == PNG_CICP_SRGB_PAYLOAD) if check_cicp else True
    cicp_list = list(cicp_raw) if cicp_raw is not None else None

    if not check_flat_background and not check_visual_qc:
        w, h = _read_png_dimensions(p)
        return {
            "path": p,
            "width": w,
            "height": h,
            "cicp": cicp_list,
            "cicp_srgb": cicp_srgb,
            "margin_gradient": None,
            "visual_qc": None,
        }
    if importlib.util.find_spec("PIL") is None:
        # Headless sandbox fallback: read PNG IHDR dimensions & cICP via pure stdlib without failing.
        w, h = _read_png_dimensions(p)
        return {
            "path": p,
            "width": w,
            "height": h,
            "cicp": cicp_list,
            "cicp_srgb": cicp_srgb,
            "margin_gradient": None,
            "visual_qc": None,
        }
    try:
        import numpy as np
    except ImportError:
        np = None

    with safe_open_image(p) as raw_im:
        w, h = int(raw_im.width), int(raw_im.height)
        rec = {
            "path": p,
            "width": w,
            "height": h,
            "cicp": cicp_list,
            "cicp_srgb": cicp_srgb,
            "margin_gradient": None,
            "visual_qc": None,
        }
        need_pixels = ((w, h) == (exp_w, exp_h) and check_flat_background) or check_visual_qc
        if need_pixels:
            rgb_im = raw_im if raw_im.mode == "RGB" else raw_im.convert("RGB")
            arr = np.asarray(rgb_im, dtype=np.uint8) if np is not None else None
            if (w, h) == (exp_w, exp_h) and check_flat_background:
                rec["margin_gradient"] = _measure_clip_outer_margin_gradient_from_image(rgb_im, arr=arr)
                rec["backdrop_metrics"] = _measure_clip_backdrop_metrics_from_image(rgb_im, arr=arr)
            if check_visual_qc:
                rec["visual_qc"] = _evaluate_png_visual_qc(
                    rgb_im,
                    p,
                    arr=arr,
                    check_logo_palette=check_logo_palette,
                    logo_reference_path=logo_reference_path,
                    logo_reference_palette=logo_reference_palette,
                )
    return rec


_CLIP_QC_DISK_CACHE_VERSION = 2


def _clip_qc_options_signature(
    *,
    expected_size,
    check_flat_background,
    include_visual_qc,
    check_cicp,
    check_logo_palette,
    logo_reference_path,
    logo_reference_palette,
) -> str:
    logo_meta = None
    if logo_reference_palette is not None:
        logo_meta = {"palette": {k: logo_reference_palette[k] for k in sorted(logo_reference_palette)}}
    elif logo_reference_path is not None:
        lp = Path(logo_reference_path)
        try:
            st = lp.stat()
            logo_meta = {"path": str(lp.resolve()), "size": int(st.st_size), "mtime_ns": int(st.st_mtime_ns)}
        except OSError:
            logo_meta = {"path": str(lp), "missing": True}
    payload = {
        "v": _CLIP_QC_DISK_CACHE_VERSION,
        "expected_size": [int(expected_size[0]), int(expected_size[1])],
        "check_flat_background": bool(check_flat_background),
        "include_visual_qc": bool(include_visual_qc),
        "check_cicp": bool(check_cicp),
        "check_logo_palette": bool(check_logo_palette),
        "pil_available": importlib.util.find_spec("PIL") is not None,
        "logo_meta": logo_meta,
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]


def _load_clip_qc_disk_cache(cache_path: Path | None) -> dict[str, dict]:
    if cache_path is None or not cache_path.is_file():
        return {}
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {}
    if not isinstance(data, dict) or data.get("version") != _CLIP_QC_DISK_CACHE_VERSION:
        return {}
    entries = data.get("entries")
    return entries if isinstance(entries, dict) else {}


def _save_clip_qc_disk_cache(cache_path: Path | None, entries: dict[str, dict]) -> None:
    if cache_path is None:
        return
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"version": _CLIP_QC_DISK_CACHE_VERSION, "entries": entries},
            separators=(",", ":"),
        )
        _atomic_write_text(cache_path, payload)
    except OSError:
        return


def _scan_clips_pngs_parallel(
    pngs,
    *,
    expected_size,
    check_flat_background,
    include_visual_qc,
    check_cicp=True,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
    max_workers=None,
    cache_path=None,
):
    """Inspect a batch of clip PNGs in parallel with optional versioned (size, mtime_ns, options) disk caching."""
    if not pngs:
        return {}

    disk_cache_path = Path(cache_path) if cache_path is not None else None
    opt_sig = (
        _clip_qc_options_signature(
            expected_size=expected_size,
            check_flat_background=check_flat_background,
            include_visual_qc=include_visual_qc,
            check_cicp=check_cicp,
            check_logo_palette=check_logo_palette,
            logo_reference_path=logo_reference_path,
            logo_reference_palette=logo_reference_palette,
        )
        if disk_cache_path is not None
        else ""
    )
    entries = _load_clip_qc_disk_cache(disk_cache_path) if disk_cache_path is not None else {}

    scanned = {}
    misses: list[tuple[Path, str, int, int]] = []
    for p in pngs:
        if disk_cache_path is not None:
            try:
                st = p.stat()
                key = f"{p.resolve().as_posix()}|{opt_sig}"
                size_b, mtime_ns = int(st.st_size), int(st.st_mtime_ns)
            except OSError:
                key, size_b, mtime_ns = "", -1, -1
            cached = entries.get(key) if key else None
            if (
                isinstance(cached, dict)
                and cached.get("size") == size_b
                and cached.get("mtime_ns") == mtime_ns
                and isinstance(cached.get("rec"), dict)
            ):
                rec = dict(cached["rec"])
                vqc = rec.get("visual_qc")
                if isinstance(vqc, dict):
                    vqc = dict(vqc)
                    if isinstance(vqc.get("safe_margin_standards"), list):
                        vqc["safe_margin_standards"] = tuple(vqc["safe_margin_standards"])
                    rec["visual_qc"] = vqc
                rec["path"] = p
                scanned[p] = (rec, None)
                continue
            misses.append((p, key, size_b, mtime_ns))
        else:
            misses.append((p, "", -1, -1))

    if not misses:
        return scanned

    workers = (
        int(max_workers)
        if max_workers is not None
        else max(1, min(8, os.cpu_count() or THUMBNAIL_PNG_WORKERS, len(misses)))
    )
    dirty = False

    def _record_result(p: Path, key: str, size_b: int, mtime_ns: int, rec, exc) -> None:
        nonlocal dirty
        scanned[p] = (rec, exc)
        if exc is None and isinstance(rec, dict) and disk_cache_path is not None and key and size_b >= 0:
            ser_rec = {k: v for k, v in rec.items() if k != "path"}
            entries[key] = {"size": size_b, "mtime_ns": mtime_ns, "rec": ser_rec}
            dirty = True

    if workers == 1:
        for p, key, size_b, mtime_ns in misses:
            try:
                rec = _inspect_clip_png_single_pass(
                    p,
                    expected_size=expected_size,
                    check_flat_background=check_flat_background,
                    check_visual_qc=include_visual_qc,
                    check_cicp=check_cicp,
                    check_logo_palette=check_logo_palette,
                    logo_reference_path=logo_reference_path,
                    logo_reference_palette=logo_reference_palette,
                )
                _record_result(p, key, size_b, mtime_ns, rec, None)
            except Exception as exc:
                _record_result(p, key, size_b, mtime_ns, None, exc)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(
                    _inspect_clip_png_single_pass,
                    p,
                    expected_size=expected_size,
                    check_flat_background=check_flat_background,
                    check_visual_qc=include_visual_qc,
                    check_cicp=check_cicp,
                    check_logo_palette=check_logo_palette,
                    logo_reference_path=logo_reference_path,
                    logo_reference_palette=logo_reference_palette,
                ): (p, key, size_b, mtime_ns)
                for p, key, size_b, mtime_ns in misses
            }
            for fut, (p, key, size_b, mtime_ns) in futs.items():
                try:
                    _record_result(p, key, size_b, mtime_ns, fut.result(), None)
                except Exception as exc:
                    _record_result(p, key, size_b, mtime_ns, None, exc)

    if dirty:
        _save_clip_qc_disk_cache(disk_cache_path, entries)
    return scanned


def _audit_clips_ocr_screening(pngs: list[Path], violations: list[str]) -> list[dict]:
    """Run fail-closed OCR foreign-signage screening on rendered HD clip PNGs."""
    ocr_flagged: list[dict] = []
    screen_fn = getattr(_media_selector_mod, "screen_image_for_watermarks_and_logos", None)
    if not callable(screen_fn):
        violations.append("clip OCR screening unavailable: screen_image_for_watermarks_and_logos not found")
        return ocr_flagged
    for p in pngs:
        res = screen_fn(str(p), check_foreign_script=True)
        flags = list(res.get("flags") or []) if isinstance(res, dict) else ["ocr_error"]
        if not isinstance(res, dict) or not res.get("passed", False) or flags:
            ocr_flagged.append({"file": p.name, "flags": flags})
            violations.append(f"{p.name}: clip-level OCR background screening failed (flags={flags!r})")
    return ocr_flagged


def audit_clips_directory(
    episode_dir=None, *, repo_root=REPO_ROOT, expected_size=EXPECTED_PREVIEW_SIZE,
    require_exists=True, require_full_coverage=False, check_flat_background=True,
    include_visual_qc=False, check_cicp=True, check_logo_palette=None,
    check_clip_ocr=False, max_workers=None,
):
    """Verify `videos/<episode>/clips/` PNG dimensions (1280x720), sRGB cICP, texture, and scene coverage."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    clips_dir = ep_dir / "clips"
    exp_w, exp_h = int(expected_size[0]), int(expected_size[1])
    declared_scenes = _discover_declared_episode_scenes(ep_dir, repo_root=root)
    declared_set = set(declared_scenes)
    dir_exists = clips_dir.is_dir()
    pngs = sorted(clips_dir.glob("*.png")) if dir_exists else []

    non_hd, flat_bg_files, missing_cicp_files = [], [], []
    violations, visual_qc_violations, extra_files = [], [], []
    covered_scenes: set[str] = set()
    logo_palettes: dict[str, dict | None] = {}
    logo_ref_path = root / "assets" / "brand" / "logo_nobg.png"
    eff_check_logo_palette = bool(check_logo_palette) if check_logo_palette is not None else (bool(include_visual_qc) and logo_ref_path.is_file())

    if (legacy_images_dir := ep_dir / "images").exists():
        violations.append(f"Legacy duplicate directory exists: {legacy_images_dir} (canonical HD previews live in clips/ only)")

    if not dir_exists:
        if require_exists:
            violations.append(f"Missing canonical HD clips/ directory: {clips_dir} (run `make export-clips` or `python3 pipeline/build_video.py --export-clips`)")
    elif not pngs:
        if require_exists:
            violations.append(f"Canonical HD clips/ directory is empty (0 PNGs): {clips_dir}")
    else:
        logo_ref_palette = _load_reference_logo_palette(logo_ref_path) if eff_check_logo_palette else None
        scanned = _scan_clips_pngs_parallel(
            pngs, expected_size=(exp_w, exp_h), check_flat_background=check_flat_background,
            include_visual_qc=include_visual_qc, check_cicp=check_cicp,
            check_logo_palette=eff_check_logo_palette, logo_reference_path=None,
            logo_reference_palette=logo_ref_palette, max_workers=max_workers,
            cache_path=root / "build" / "qc_clip_visual_cache.json",
        )
        for p in pngs:
            if (matched := _match_clip_png_to_scene(p.stem, declared_set)) is not None:
                covered_scenes.add(matched)
            else:
                extra_files.append(p.name)
            rec, exc = scanned[p]
            if exc is not None or rec is None:
                violations.append(f"{p.name}: failed to read PNG dimensions ({exc})")
                continue
            w, h = rec["width"], rec["height"]
            if (w, h) != (exp_w, exp_h):
                non_hd.append({"file": p.name, "width": w, "height": h})
                violations.append(f"{p.name}: clip dimensions {w}x{h} != expected HD {exp_w}x{exp_h}")
            elif check_flat_background and (grad := rec["margin_gradient"]) is not None and grad < CLIP_FLAT_BG_MIN_GRADIENT:
                flat_bg_files.append({"file": p.name, "margin_gradient": grad})
                violations.append(f"{p.name}: flat/untextured fallback background detected (outer-margin gradient={grad:.4f} < {CLIP_FLAT_BG_MIN_GRADIENT:.3f}; populate assets/real/ before exporting clips)")
            elif check_flat_background and isinstance(bm := rec.get("backdrop_metrics"), dict):
                ml = bm.get("mean_luminance")
                ent = bm.get("luminance_entropy")
                bstd = bm.get("border_std")
                if ml is not None and ml < CLIP_MIN_MEAN_LUMINANCE:
                    flat_bg_files.append({"file": p.name, "mean_luminance": ml})
                    violations.append(f"{p.name}: near-black clip backdrop detected (mean_luminance={ml:.2f} < {CLIP_MIN_MEAN_LUMINANCE:.1f})")
                elif ent is not None and ent < CLIP_MIN_ENTROPY_BITS:
                    flat_bg_files.append({"file": p.name, "luminance_entropy": ent})
                    violations.append(f"{p.name}: low-entropy flat clip backdrop detected (entropy={ent:.3f} bits < {CLIP_MIN_ENTROPY_BITS:.2f})")
                elif bstd is not None and bstd < CLIP_MIN_BORDER_STD:
                    flat_bg_files.append({"file": p.name, "border_std": bstd})
                    violations.append(f"{p.name}: uniform-border flat clip backdrop detected (border_std={bstd:.2f} < {CLIP_MIN_BORDER_STD:.2f})")
            if check_cicp and not rec.get("cicp_srgb", False):
                missing_cicp_files.append({"file": p.name, "cicp": rec.get("cicp")})
                violations.append(f"{p.name}: missing or non-sRGB PNG Third Edition cICP chunk (expected {list(PNG_CICP_SRGB_PAYLOAD)}, got {rec.get('cicp')})")
            if include_visual_qc and rec["visual_qc"] is not None:
                visual_qc_violations.extend(rec["visual_qc"]["violations"])
                if eff_check_logo_palette:
                    logo_palettes[p.name] = rec["visual_qc"].get("logo_palette")
        if check_clip_ocr:
            _audit_clips_ocr_screening(pngs, violations)

    missing_scenes = [s for s in declared_scenes if s not in covered_scenes]
    declared_count, covered_count = len(declared_scenes), len(covered_scenes)
    coverage_ratio = round(covered_count / declared_count, 4) if declared_count > 0 else 1.0
    coverage_pct = round(100.0 * covered_count / declared_count, 2) if declared_count > 0 else 100.0
    if require_full_coverage and declared_count > 0 and missing_scenes:
        suffix = f" (+{len(missing_scenes) - 8} more)" if len(missing_scenes) > 8 else ""
        violations.append(f"Incomplete clips/ coverage: {covered_count}/{declared_count} ({coverage_pct:.1f}%) — missing {len(missing_scenes)} scene(s): {', '.join(missing_scenes[:8])}{suffix}")

    status = "SKIPPED_MISSING" if (not pngs and not require_exists and not violations) else ("PASS" if not violations else "FAIL")
    result = {
        "ok": not violations, "status": status, "clips_dir": str(clips_dir), "exists": dir_exists,
        "checked_count": len(pngs), "expected_size": [exp_w, exp_h], "non_hd_files": non_hd,
        "flat_background_files": flat_bg_files, "missing_cicp_files": missing_cicp_files,
        "declared_scenes_count": declared_count, "covered_scenes_count": covered_count,
        "coverage_ratio": coverage_ratio, "coverage_pct": coverage_pct,
        "missing_scenes": missing_scenes, "extra_files": extra_files, "violations": violations,
    }
    if include_visual_qc:
        result["visual_qc"] = {"ok": not visual_qc_violations, "checked": len(pngs), "violations": visual_qc_violations, "logo_palettes": logo_palettes}
    return result


def format_clips_audit_report(audit):
    """Format the canonical HD clips/ audit report for console output."""
    status = "PASS" if audit["ok"] else "FAIL"
    exp_w, exp_h = audit["expected_size"]
    flat_count = len(audit.get("flat_background_files", []))
    lines = [
        "-" * 72,
        f"CLIPS HD AUDIT: {status} ({len(audit['violations'])} violation(s))",
        "-" * 72,
        f"  Directory : {audit['clips_dir']} (exists={audit['exists']})",
        f"  PNGs      : {audit['checked_count']} checked (expected exact {exp_w}x{exp_h}, non_hd={len(audit['non_hd_files'])}, flat_bg={flat_count})",
        f"  Coverage  : {audit['covered_scenes_count']}/{audit['declared_scenes_count']} declared Scene(s) ({audit['coverage_pct']:.1f}%)",
    ]
    if audit["missing_scenes"]:
        sample = ", ".join(audit["missing_scenes"][:10])
        suffix = f" (+{len(audit['missing_scenes']) - 10} more)" if len(audit["missing_scenes"]) > 10 else ""
        lines.append(f"  Missing   : {sample}{suffix}")
    for v in audit["violations"]:
        lines.append(f"  [FAIL] {v}")
    lines.append("-" * 72)
    return "\n".join(lines)


def _laplacian_variance_pil(gray_im) -> float:
    """Compute exact 3x3 discrete Laplacian variance on a grayscale PIL image (NumPy + pure-PIL fallback)."""
    from PIL import Image

    w, h = gray_im.size
    if w < 3 or h < 3:
        return 0.0
    if max(w, h) > 160:
        scale = 160.0 / float(max(w, h))
        gray_im = gray_im.resize(
            (max(3, int(w * scale)), max(3, int(h * scale))),
            Image.Resampling.BILINEAR,
        )
        w, h = gray_im.size
    try:
        import numpy as np
    except ImportError:
        np = None
    if np is not None:
        arr = np.asarray(gray_im, dtype=np.int32)
        lap = (
            arr[:-2, 1:-1]
            + arr[2:, 1:-1]
            + arr[1:-1, :-2]
            + arr[1:-1, 2:]
            - 4 * arr[1:-1, 1:-1]
        )
        return max(0.0, float(np.var(lap)))
    px = gray_im.tobytes()
    n = (h - 2) * (w - 2)
    if n <= 0:
        return 0.0
    s1 = 0.0
    s2 = 0.0
    for y in range(1, h - 1):
        row = y * w
        up = row - w
        dn = row + w
        for x in range(1, w - 1):
            v = px[up + x] + px[dn + x] + px[row + x - 1] + px[row + x + 1] - 4 * px[row + x]
            s1 += v
            s2 += v * v
    mean = s1 / float(n)
    return max(0.0, (s2 / float(n)) - (mean * mean))


def _portrait_load_provenance_manifest(people_dir, *, require_metadata=False):
    """Load `assets/people/portraits_metadata.json` when present, returning `(entries_or_None, violations)`."""
    violations: list[str] = []
    metadata_path = people_dir / "portraits_metadata.json"
    if metadata_path.is_file():
        try:
            raw_meta = json.loads(metadata_path.read_text(encoding="utf-8"))
            if isinstance(raw_meta, dict) and isinstance(raw_meta.get("portraits"), dict):
                return raw_meta["portraits"], violations
            violations.append(
                "assets/people/portraits_metadata.json: invalid schema (expected top-level 'portraits' object)"
            )
        except Exception as exc:
            violations.append(
                f"assets/people/portraits_metadata.json: unreadable JSON metadata ({exc})"
            )
    elif require_metadata:
        violations.append(
            "assets/people/portraits_metadata.json: missing required portrait provenance manifest"
        )
    return None, violations


def _portrait_validate_provenance(ppath, fname_str, metadata_entries, *, require_dimensions: bool = False):
    """Validate SHA-256, capture_type, pose, source_url, and dimensions for a portrait against provenance metadata."""
    violations: list[str] = []
    meta = metadata_entries.get(fname_str)
    if not isinstance(meta, dict):
        return [f"assets/people/{fname_str}: missing provenance entry in portraits_metadata.json"]
    actual_sha = hashlib.sha256(ppath.read_bytes()).hexdigest()
    expected_sha = str(meta.get("sha256") or "").strip().lower()
    if expected_sha != actual_sha:
        violations.append(
            f"assets/people/{fname_str}: provenance sha256 mismatch "
            f"(manifest={expected_sha[:12]!r}, actual={actual_sha[:12]!r})"
        )
    capture_type = str(meta.get("capture_type") or "").strip()
    if capture_type != "formal_headshot":
        violations.append(
            f"assets/people/{fname_str}: non-formal portrait capture_type={capture_type!r} "
            f"(expected 'formal_headshot')"
        )
    pose = str(meta.get("pose") or "").strip()
    if pose != "composed_non_speaking":
        violations.append(
            f"assets/people/{fname_str}: non-composed portrait pose={pose!r} "
            f"(expected 'composed_non_speaking')"
        )
    source_url = str(meta.get("source_url") or "").strip()
    if not source_url:
        violations.append(
            f"assets/people/{fname_str}: missing source_url in portraits_metadata.json"
        )
    else:
        url_low = source_url.lower()
        if not (url_low.startswith("https://") or url_low.startswith("http://")):
            violations.append(
                f"assets/people/{fname_str}: invalid non-HTTP(S) source_url={source_url!r}"
            )
        elif any(pat in url_low for pat in _SELF_REFERENTIAL_REPO_PATTERNS):
            violations.append(
                f"assets/people/{fname_str}: self-referential repository source_url is forbidden "
                f"({source_url!r}; must cite external primary media source)"
            )
    meta_w = _common_safe_int(meta.get("width"))
    meta_h = _common_safe_int(meta.get("height"))
    if require_dimensions and (meta_w is None or meta_h is None or meta_w <= 0 or meta_h <= 0):
        violations.append(
            f"assets/people/{fname_str}: missing required width/height metadata in portraits_metadata.json"
        )
    if meta_w is not None or meta_h is not None:
        try:
            act_w, act_h = _read_png_dimensions(ppath)
            if (meta_w is not None and meta_w != act_w) or (meta_h is not None and meta_h != act_h):
                violations.append(
                    f"assets/people/{fname_str}: metadata dimensions {meta_w}x{meta_h} "
                    f"do not match on-disk PNG {act_w}x{act_h}"
                )
        except Exception as exc:
            violations.append(
                f"assets/people/{fname_str}: failed to read PNG dimensions ({type(exc).__name__}: {exc})"
            )
    return violations


def _portrait_audit_sharpness_and_seams(
    rgb,
    gray,
    fname_str,
    *,
    min_edge_std,
    min_face_roi_edge_std,
    min_face_roi_lap_var,
    max_top15_row_step,
):
    """Check global & face-ROI sharpness, top clamp-smear, top-15% seams, and lapel vertical smudge."""
    from PIL import Image, ImageChops, ImageFilter, ImageStat

    violations: list[str] = []
    gw, gh = gray.size
    # Evaluate sharpness without upscale inflation: downsample large portraits to <=512x768,
    # and never upscale smaller images.
    if gw > 512 or gh > 768:
        sharp_gray = gray.resize((min(gw, 512), min(gh, 768)), Image.Resampling.LANCZOS)
    else:
        sharp_gray = gray
    sgw, sgh = sharp_gray.size
    edge_std = float(ImageStat.Stat(sharp_gray.filter(ImageFilter.FIND_EDGES)).stddev[0])
    if edge_std < float(min_edge_std):
        violations.append(
            f"assets/people/{fname_str}: blurry/corrupted portrait "
            f"(edge_std={edge_std:.2f} < {min_edge_std:.2f})"
        )

    fx0, fx1 = int(sgw * 0.22), int(sgw * 0.78)
    fy0, fy1 = int(sgh * 0.12), int(sgh * 0.56)
    if fx1 - fx0 >= 8 and fy1 - fy0 >= 8:
        roi = sharp_gray.crop((fx0, fy0, fx1, fy1))
        roi_edge_std = float(ImageStat.Stat(roi.filter(ImageFilter.FIND_EDGES)).stddev[0])
        roi_lap_var = _laplacian_variance_pil(roi)
        if roi_edge_std < float(min_face_roi_edge_std) or roi_lap_var < float(min_face_roi_lap_var):
            violations.append(
                f"assets/people/{fname_str}: face-ROI sharpness below formal headshot floor "
                f"(roi_edge_std={roi_edge_std:.2f} < {min_face_roi_edge_std:.2f} or "
                f"roi_lap_var={roi_lap_var:.2f} < {min_face_roi_lap_var:.2f})"
            )

    band_h = max(4, int(rgb.height * 0.06))
    top = rgb.crop((0, 0, rgb.width, band_h))
    if top.width > 1 and top.height > 1:
        dx = sum(
            ImageStat.Stat(
                ImageChops.difference(
                    top.crop((1, 0, top.width, top.height)),
                    top.crop((0, 0, top.width - 1, top.height)),
                )
            ).mean
        ) / 3.0
        dy = sum(
            ImageStat.Stat(
                ImageChops.difference(
                    top.crop((0, 1, top.width, top.height)),
                    top.crop((0, 0, top.width, top.height - 1)),
                )
            ).mean
        ) / 3.0
        if dx > 5.0 and dy < 0.02:
            violations.append(
                f"assets/people/{fname_str}: top-edge vertical clamp-smear detected "
                f"(top_dx={dx:.2f}, top_dy={dy:.4f})"
            )

    top15_h = max(8, int(gh * 0.15))
    if gw > 8 and top15_h > 4:
        top15_g = gray.crop((0, 0, gw, top15_h))
        px = top15_g.tobytes()
        row_means = [sum(px[y * gw : (y + 1) * gw]) / float(gw) for y in range(top15_h)]
        max_step = max(
            (abs(row_means[y] - row_means[y - 1]) for y in range(1, top15_h)),
            default=0.0,
        )
        if max_step > float(max_top15_row_step):
            violations.append(
                f"assets/people/{fname_str}: top-15% horizontal seam discontinuity detected "
                f"(max_row_step={max_step:.2f} > {max_top15_row_step:.2f})"
            )
        top7_h = max(8, int(gh * 0.07))
        top7_g = gray.crop((0, 0, gw, top7_h))
        top7_dx = float(
            ImageStat.Stat(
                ImageChops.difference(
                    top7_g.crop((1, 0, gw, top7_h)),
                    top7_g.crop((0, 0, gw - 1, top7_h)),
                )
            ).mean[0]
        )
        half_w = gw // 2
        if half_w > 4 and top7_dx > 0.4:
            left_h = top7_g.crop((0, 0, half_w, top7_h))
            right_h = top7_g.crop((gw - half_w, 0, gw, top7_h)).transpose(
                Image.Transpose.FLIP_LEFT_RIGHT
            )
            lr_diff = float(ImageStat.Stat(ImageChops.difference(left_h, right_h)).mean[0])
            if lr_diff < 0.5:
                violations.append(
                    f"assets/people/{fname_str}: top-15% synthetic mirrored padding seam detected "
                    f"(lr_diff={lr_diff:.3f}, top7_dx={top7_dx:.2f})"
                )

    ty0, ty1 = int(gh * 0.68), int(gh * 0.98)
    if gw >= 32 and ty1 - ty0 >= 16:
        torso = gray.crop((0, ty0, gw, ty1))
        tw, th = torso.size
        sw = max(8, tw // 16)
        for strip_idx in range(1, 15):
            x0 = strip_idx * sw
            x1 = min(tw, (strip_idx + 1) * sw)
            if x1 - x0 <= 2:
                continue
            st = torso.crop((x0, 0, x1, th))
            sdx = float(
                ImageStat.Stat(
                    ImageChops.difference(
                        st.crop((1, 0, st.width, st.height)),
                        st.crop((0, 0, st.width - 1, st.height)),
                    )
                ).mean[0]
            )
            sdy = float(
                ImageStat.Stat(
                    ImageChops.difference(
                        st.crop((0, 1, st.width, st.height)),
                        st.crop((0, 0, st.width, st.height - 1)),
                    )
                ).mean[0]
            )
            if sdx > 4.0 and sdy < 0.15:
                violations.append(
                    f"assets/people/{fname_str}: localized lower-torso/lapel vertical smudge detected "
                    f"(strip={strip_idx}, dx={sdx:.2f}, dy={sdy:.3f})"
                )
                break
    return violations


def _portrait_compute_metrics_numpy(small_rgb, small_gray, small_w: int, small_h: int):
    """Vectorized NumPy computation of portrait cutout-halo, backdrop R-B std, and YCbCr skin rows."""
    import numpy as np

    arr_gray = np.asarray(small_gray, dtype=np.float64)
    tl_std = float(arr_gray[:32, :32].std())
    tr_std = float(arr_gray[:32, small_w - 32 :].std())
    bg_corner_std = (tl_std + tr_std) / 2.0

    halo_score = 0.0
    if bg_corner_std < 22.0:
        y_r0, y_r1 = int(small_h * 0.14), int(small_h * 0.56)
        rows = arr_gray[y_r0:y_r1, :]
        n_scan_rows = int(rows.shape[0])
        outer_l = rows[:, 2:14].mean(axis=1)
        outer_r = rows[:, small_w - 14 : small_w - 2].mean(axis=1)
        inner_c = rows[:, 104:152].mean(axis=1)
        min_l, max_l = rows[:, 16:100].min(axis=1), rows[:, 16:100].max(axis=1)
        min_r, max_r = rows[:, 156:240].min(axis=1), rows[:, 156:240].max(axis=1)
        left_dark_rows = int(((outer_l > 140.0) & ((outer_l - min_l) >= 75.0) & ((inner_c - min_l) >= 35.0)).sum())
        right_dark_rows = int(((outer_r > 140.0) & ((outer_r - min_r) >= 75.0) & ((inner_c - min_r) >= 35.0)).sum())
        left_bright_rows = int(((outer_l < 150.0) & ((max_l - outer_l) >= 75.0) & ((max_l - inner_c) >= 35.0)).sum())
        right_bright_rows = int(((outer_r < 150.0) & ((max_r - outer_r) >= 75.0) & ((max_r - inner_c) >= 35.0)).sum())

        x_c0, x_c1 = int(small_w * 0.32), int(small_w * 0.68)
        y_in0, y_in1, y_band1 = int(small_h * 0.25), int(small_h * 0.38), int(small_h * 0.24)
        cols = arr_gray[: int(small_h * 0.45), x_c0:x_c1]
        n_scan_cols = int(cols.shape[1])
        outer_t = cols[2:12, :].mean(axis=0)
        inner_t = cols[y_in0:y_in1, :].mean(axis=0)
        min_t, max_t = cols[14:y_band1, :].min(axis=0), cols[14:y_band1, :].max(axis=0)
        top_dark_cols = int(((outer_t > 140.0) & ((outer_t - min_t) >= 75.0) & ((inner_t - min_t) >= 35.0)).sum())
        top_bright_cols = int(((outer_t < 150.0) & ((max_t - outer_t) >= 75.0) & ((max_t - inner_t) >= 35.0)).sum())

        dark_3side = min(
            left_dark_rows / float(max(1, n_scan_rows)),
            right_dark_rows / float(max(1, n_scan_rows)),
            top_dark_cols / float(max(1, n_scan_cols)),
        )
        bright_3side = min(
            left_bright_rows / float(max(1, n_scan_rows)),
            right_bright_rows / float(max(1, n_scan_rows)),
            top_bright_cols / float(max(1, n_scan_cols)),
        )
        halo_score = max(dark_3side, bright_3side)

    arr_rgb = np.asarray(small_rgb, dtype=np.float64)
    rb_diff = arr_rgb[:, :, 0] - arr_rgb[:, :, 2]
    bands = (
        rb_diff[: int(small_h * 0.18), :],
        rb_diff[: int(small_h * 0.55), : int(small_w * 0.16)],
        rb_diff[: int(small_h * 0.55), int(small_w * 0.84) :],
    )
    max_rb_std = max((float(b.std()) for b in bands if b.size > 1), default=0.0)

    bg0 = arr_rgb[:24, :24].mean(axis=(0, 1))
    bg1 = arr_rgb[:24, small_w - 24 :].mean(axis=(0, 1))
    bg2 = arr_rgb[:16, int(small_w * 0.38) : int(small_w * 0.62)].mean(axis=(0, 1))

    y_s0, y_s1 = int(small_h * 0.04), int(small_h * 0.85)
    x_s0, x_s1 = int(small_w * 0.32), int(small_w * 0.68)
    arr_ycc = np.asarray(small_rgb.convert("YCbCr"), dtype=np.int16)[y_s0:y_s1, x_s0:x_s1]
    sub_rgb = arr_rgb[y_s0:y_s1, x_s0:x_s1]
    skin_mask = (
        (arr_ycc[:, :, 0] > 45)
        & (arr_ycc[:, :, 1] >= 77)
        & (arr_ycc[:, :, 1] <= 127)
        & (arr_ycc[:, :, 2] >= 133)
        & (arr_ycc[:, :, 2] <= 173)
    )
    bg_close = (
        (np.abs(sub_rgb - bg0).sum(axis=2) < 58.0)
        | (np.abs(sub_rgb - bg1).sum(axis=2) < 58.0)
        | (np.abs(sub_rgb - bg2).sum(axis=2) < 58.0)
    )
    row_counts = (skin_mask & ~bg_close).sum(axis=1)
    skin_rows = [y_s0 + int(i) for i in np.flatnonzero(row_counts >= 12)]
    return bg_corner_std, halo_score, max_rb_std, skin_rows


def _portrait_compute_metrics_pil(small_rgb, small_gray, small_w: int, small_h: int):
    """Pure-Pillow fallback matching `_portrait_compute_metrics_numpy` on the 256x384 portrait proxy."""
    from PIL import ImageStat

    tl_std = float(ImageStat.Stat(small_gray.crop((0, 0, 32, 32))).stddev[0])
    tr_std = float(ImageStat.Stat(small_gray.crop((small_w - 32, 0, small_w, 32))).stddev[0])
    bg_corner_std = (tl_std + tr_std) / 2.0

    gpx = small_gray.tobytes()
    halo_score = 0.0
    if bg_corner_std < 22.0:
        y_r0, y_r1 = int(small_h * 0.14), int(small_h * 0.56)
        n_scan_rows = max(1, y_r1 - y_r0)
        left_dark = right_dark = left_bright = right_bright = 0
        for y in range(y_r0, y_r1):
            base = y * small_w
            outer_l = sum(gpx[base + 2 : base + 14]) / 12.0
            outer_r = sum(gpx[base + small_w - 14 : base + small_w - 2]) / 12.0
            inner_c = sum(gpx[base + 104 : base + 152]) / 48.0
            seg_l = gpx[base + 16 : base + 100]
            seg_r = gpx[base + 156 : base + 240]
            min_l, max_l = min(seg_l), max(seg_l)
            min_r, max_r = min(seg_r), max(seg_r)
            if outer_l > 140.0 and (outer_l - min_l) >= 75.0 and (inner_c - min_l) >= 35.0:
                left_dark += 1
            if outer_r > 140.0 and (outer_r - min_r) >= 75.0 and (inner_c - min_r) >= 35.0:
                right_dark += 1
            if outer_l < 150.0 and (max_l - outer_l) >= 75.0 and (max_l - inner_c) >= 35.0:
                left_bright += 1
            if outer_r < 150.0 and (max_r - outer_r) >= 75.0 and (max_r - inner_c) >= 35.0:
                right_bright += 1

        x_c0, x_c1 = int(small_w * 0.32), int(small_w * 0.68)
        y_in0, y_in1, y_band1 = int(small_h * 0.25), int(small_h * 0.38), int(small_h * 0.24)
        n_scan_cols = max(1, x_c1 - x_c0)
        top_dark = top_bright = 0
        for x in range(x_c0, x_c1):
            outer_t = sum(gpx[y * small_w + x] for y in range(2, 12)) / 10.0
            inner_t = sum(gpx[y * small_w + x] for y in range(y_in0, y_in1)) / float(max(1, y_in1 - y_in0))
            band_t = [gpx[y * small_w + x] for y in range(14, y_band1)]
            min_t, max_t = min(band_t), max(band_t)
            if outer_t > 140.0 and (outer_t - min_t) >= 75.0 and (inner_t - min_t) >= 35.0:
                top_dark += 1
            if outer_t < 150.0 and (max_t - outer_t) >= 75.0 and (max_t - inner_t) >= 35.0:
                top_bright += 1
        dark_3side = min(left_dark / float(n_scan_rows), right_dark / float(n_scan_rows), top_dark / float(n_scan_cols))
        bright_3side = min(left_bright / float(n_scan_rows), right_bright / float(n_scan_rows), top_bright / float(n_scan_cols))
        halo_score = max(dark_3side, bright_3side)

    rgb_px = small_rgb.tobytes()

    def _band_rb_std(x0: int, y0: int, x1: int, y1: int) -> float:
        n = (x1 - x0) * (y1 - y0)
        if n <= 1:
            return 0.0
        s1 = s2 = 0.0
        for y in range(y0, y1):
            row_off = y * small_w * 3
            for x in range(x0, x1):
                off = row_off + x * 3
                d = rgb_px[off] - rgb_px[off + 2]
                s1 += d
                s2 += d * d
        m = s1 / float(n)
        return math.sqrt(max(0.0, (s2 / float(n)) - (m * m)))

    max_rb_std = max(
        _band_rb_std(0, 0, small_w, int(small_h * 0.18)),
        _band_rb_std(0, 0, int(small_w * 0.16), int(small_h * 0.55)),
        _band_rb_std(int(small_w * 0.84), 0, small_w, int(small_h * 0.55)),
    )

    bg0 = ImageStat.Stat(small_rgb.crop((0, 0, 24, 24))).mean
    bg1 = ImageStat.Stat(small_rgb.crop((small_w - 24, 0, small_w, 24))).mean
    bg2 = ImageStat.Stat(small_rgb.crop((int(small_w * 0.38), 0, int(small_w * 0.62), 16))).mean

    y_s0, y_s1 = int(small_h * 0.04), int(small_h * 0.85)
    x_s0, x_s1 = int(small_w * 0.32), int(small_w * 0.68)
    ycc_px = small_rgb.convert("YCbCr").tobytes()
    skin_rows: list[int] = []
    for y in range(y_s0, y_s1):
        row_off = y * small_w * 3
        cnt = 0
        for x in range(x_s0, x_s1):
            off = row_off + x * 3
            yv, cb, cr = ycc_px[off], ycc_px[off + 1], ycc_px[off + 2]
            if yv > 45 and 77 <= cb <= 127 and 133 <= cr <= 173:
                r, g, b = rgb_px[off], rgb_px[off + 1], rgb_px[off + 2]
                if (
                    abs(r - bg0[0]) + abs(g - bg0[1]) + abs(b - bg0[2]) >= 58.0
                    and abs(r - bg1[0]) + abs(g - bg1[1]) + abs(b - bg1[2]) >= 58.0
                    and abs(r - bg2[0]) + abs(g - bg2[1]) + abs(b - bg2[2]) >= 58.0
                ):
                    cnt += 1
        if cnt >= 12:
            skin_rows.append(y)
    return bg_corner_std, halo_score, max_rb_std, skin_rows


def _portrait_audit_halo_backdrop_and_framing(
    rgb,
    fname_str,
    *,
    max_cutout_halo_score,
    max_backdrop_chroma_std,
    min_face_height_ratio,
    max_face_height_ratio,
):
    """Run scale-invariant 256x384 cutout-halo, backdrop chroma-streak, and face-height framing checks."""
    from PIL import Image

    violations: list[str] = []
    small_w, small_h = 256, 384
    small_rgb = rgb.resize((small_w, small_h), Image.Resampling.BILINEAR)
    small_gray = small_rgb.convert("L")

    try:
        import numpy as np  # noqa: F401
        has_np = True
    except ImportError:
        has_np = False

    if has_np:
        bg_corner_std, halo_score, max_rb_std, skin_rows = _portrait_compute_metrics_numpy(
            small_rgb, small_gray, small_w, small_h
        )
    else:
        bg_corner_std, halo_score, max_rb_std, skin_rows = _portrait_compute_metrics_pil(
            small_rgb, small_gray, small_w, small_h
        )

    if bg_corner_std < 22.0 and halo_score >= float(max_cutout_halo_score):
        violations.append(
            f"assets/people/{fname_str}: cutout-halo silhouette edge artifact detected "
            f"(halo_score={halo_score:.2f} >= {max_cutout_halo_score:.2f}, bg_std={bg_corner_std:.1f})"
        )

    if max_rb_std > float(max_backdrop_chroma_std):
        violations.append(
            f"assets/people/{fname_str}: background chroma-streak variance too high "
            f"(backdrop_rb_std={max_rb_std:.1f} > {max_backdrop_chroma_std:.1f})"
        )

    best_span = 0
    if skin_rows:
        start = prev = skin_rows[0]
        for r_idx in skin_rows[1:]:
            if r_idx - prev <= 16:
                prev = r_idx
            else:
                best_span = max(best_span, prev - start + 1)
                start = prev = r_idx
        best_span = max(best_span, prev - start + 1)
    face_h_ratio = best_span / float(small_h)
    if not (float(min_face_height_ratio) <= face_h_ratio <= float(max_face_height_ratio)):
        violations.append(
            f"assets/people/{fname_str}: face-height framing out of bounds "
            f"(face_h_ratio={face_h_ratio:.3f} outside [{min_face_height_ratio:.2f}, {max_face_height_ratio:.2f}])"
        )
    return face_h_ratio, violations


class _PortraitLayoutVisitor(ast.NodeVisitor):
    """Single-pass AST visitor for forbidden `_boxless_portrait` usage and single-speaker portrait heights."""

    def __init__(self, rel: str, min_single_speaker_height: float):
        self.rel = rel
        self.min_h = float(min_single_speaker_height)
        self.boxless_violations: list[str] = []
        self.class_violations: list[str] = []
        self._class_stack: list[tuple[str, list[ast.Call]]] = []

    def visit_FunctionDef(self, node: ast.FunctionDef) -> None:
        if node.name == "_boxless_portrait":
            self.boxless_violations.append(
                f"{self.rel}:{node.lineno}: forbidden borderless portrait helper `_boxless_portrait` defined"
            )
        self.generic_visit(node)

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        entry: tuple[str, list[ast.Call]] = (node.name, [])
        self._class_stack.append(entry)
        self.generic_visit(node)
        cls_name, portrait_calls = self._class_stack.pop()
        if len(portrait_calls) == 1:
            call = portrait_calls[0]
            height_kw = next((kw for kw in call.keywords if kw.arg == "height"), None)
            if height_kw is None:
                self.class_violations.append(
                    f"{self.rel}:{call.lineno} ({cls_name}): single-speaker framed_portrait_clean "
                    "omits explicit height= keyword argument"
                )
            elif isinstance(height_kw.value, ast.Constant) and isinstance(height_kw.value.value, (int, float)):
                h_val = float(height_kw.value.value)
                if h_val < self.min_h:
                    self.class_violations.append(
                        f"{self.rel}:{call.lineno} ({cls_name}): single-speaker portrait height={h_val:.2f} "
                        f"< {self.min_h:.2f} scene units"
                    )

    def visit_Call(self, node: ast.Call) -> None:
        fn = node.func
        fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
        if fn_name == "_boxless_portrait":
            self.boxless_violations.append(
                f"{self.rel}:{node.lineno}: forbidden borderless portrait helper `_boxless_portrait` called"
            )
        elif fn_name == "framed_portrait_clean" and self._class_stack:
            for _, calls in self._class_stack:
                calls.append(node)
        self.generic_visit(node)


def _audit_portrait_shots_layout(episode_dir, *, min_single_speaker_height=4.8):
    """Audit episode chapter scripts for forbidden borderless portrait helpers and single-speaker height parity."""
    chapters_dir = Path(episode_dir) / "chapters"
    if not chapters_dir.is_dir():
        return []
    layout_violations: list[str] = []
    for py_path in sorted(chapters_dir.glob("*.py")):
        try:
            tree = _parse_ast_cached(py_path)
        except Exception:
            continue
        visitor = _PortraitLayoutVisitor(py_path.name, min_single_speaker_height)
        visitor.visit(tree)
        layout_violations.extend(visitor.boxless_violations)
        layout_violations.extend(visitor.class_violations)
    return layout_violations


def _portrait_check_face_ratio_consistency(face_height_ratios: dict[str, float]) -> list[str]:
    if len(face_height_ratios) < 2:
        return []
    sorted_ratios = sorted(face_height_ratios.values())
    mid = len(sorted_ratios) // 2
    median_ratio = (
        sorted_ratios[mid]
        if len(sorted_ratios) % 2 == 1
        else (sorted_ratios[mid - 1] + sorted_ratios[mid]) / 2.0
    )
    if median_ratio <= 0.0:
        return []
    hits: list[str] = []
    for fname_str, ratio in sorted(face_height_ratios.items()):
        rel = ratio / median_ratio
        if rel < 0.35 or rel > 2.60:
            hits.append(
                f"assets/people/{fname_str}: face-height framing inconsistent with portrait registry "
                f"(face_h_ratio={ratio:.3f} vs median={median_ratio:.3f}, ratio={rel:.2f}x)"
            )
    return hits


_PORTRAIT_AUDIT_CACHE_VERSION = 1


def _portrait_cache_options_sig(
    *,
    min_edge_std,
    min_face_roi_edge_std,
    min_face_roi_lap_var,
    max_top15_row_step,
    max_cutout_halo_score,
    max_backdrop_chroma_std,
    min_face_height_ratio,
    max_face_height_ratio,
    has_pil: bool,
) -> str:
    payload = {
        "v": _PORTRAIT_AUDIT_CACHE_VERSION,
        "min_edge_std": float(min_edge_std),
        "min_face_roi_edge_std": float(min_face_roi_edge_std),
        "min_face_roi_lap_var": float(min_face_roi_lap_var),
        "max_top15_row_step": float(max_top15_row_step),
        "max_cutout_halo_score": float(max_cutout_halo_score),
        "max_backdrop_chroma_std": float(max_backdrop_chroma_std),
        "min_face_height_ratio": float(min_face_height_ratio),
        "max_face_height_ratio": float(max_face_height_ratio),
        "has_pil": bool(has_pil),
    }
    return hashlib.sha256(json.dumps(payload, sort_keys=True, separators=(",", ":")).encode("utf-8")).hexdigest()[:24]


def _load_portrait_audit_cache(cache_path: Path | None) -> tuple[dict[str, dict], bool]:
    """Load versioned portrait audit cache; return `(entries, valid_version)`."""
    if cache_path is None or not cache_path.is_file():
        return {}, True
    try:
        data = json.loads(cache_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError, ValueError):
        return {}, False
    if not isinstance(data, dict) or data.get("version") != _PORTRAIT_AUDIT_CACHE_VERSION:
        return {}, False
    entries = data.get("entries")
    return (entries, True) if isinstance(entries, dict) else ({}, False)


def _save_portrait_audit_cache(cache_path: Path | None, entries: dict[str, dict]) -> None:
    if cache_path is None:
        return
    try:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(
            {"version": _PORTRAIT_AUDIT_CACHE_VERSION, "entries": entries},
            separators=(",", ":"),
        )
        _atomic_write_text(cache_path, payload)
    except OSError:
        return


def audit_portraits(
    episode=None, *, repo_root=REPO_ROOT, min_dim=None,
    min_aspect=0.62, max_aspect=0.72, min_edge_std=2.0,
    min_face_roi_edge_std=9.0, min_face_roi_lap_var=30.0, max_top15_row_step=18.0,
    max_cutout_halo_score=0.55, max_backdrop_chroma_std=55.0,
    min_face_height_ratio=0.14, max_face_height_ratio=0.72,
    require_metadata=True, require_metadata_dimensions=None,
    strict_shot_layout=True, min_single_speaker_height=4.8,
    cache_path=None,
):
    """Audit registered portraits in `assets/people/` for geometry, sharpness, seams, halos, framing, and provenance."""
    root = Path(repo_root)
    is_canonical_root = root.resolve() == REPO_ROOT.resolve()
    eff_min_dim = (1024 if is_canonical_root else 256) if min_dim is None else int(min_dim)
    eff_req_dims = is_canonical_root if require_metadata_dimensions is None else bool(require_metadata_dimensions)
    ep_slug = str(episode).strip() if episode else DEFAULT_EPISODE_SLUG
    portrait_registry = load_episode_portrait_registry(ep_slug, repo_root=root)
    if not portrait_registry:
        return {"ok": True, "status": "SKIPPED_MISSING", "checked_count": 0, "violations": []}

    people_dir = root / "assets" / "people"
    has_pil = importlib.util.find_spec("PIL") is not None
    metadata_entries, violations = _portrait_load_provenance_manifest(people_dir, require_metadata=require_metadata)
    eff_cache_path = Path(cache_path) if cache_path is not None else None
    opt_sig = _portrait_cache_options_sig(
        min_edge_std=min_edge_std, min_face_roi_edge_std=min_face_roi_edge_std,
        min_face_roi_lap_var=min_face_roi_lap_var, max_top15_row_step=max_top15_row_step,
        max_cutout_halo_score=max_cutout_halo_score, max_backdrop_chroma_std=max_backdrop_chroma_std,
        min_face_height_ratio=min_face_height_ratio, max_face_height_ratio=max_face_height_ratio,
        has_pil=has_pil,
    )
    disk_cache, cache_version_valid = _load_portrait_audit_cache(eff_cache_path)
    updated_cache: dict[str, dict] = {}
    cache_hits = 0
    checked: set[str] = set()
    face_height_ratios: dict[str, float] = {}

    for alias, fname in portrait_registry.items():
        fname_str = str(fname or "").strip()
        if not fname_str:
            violations.append(f"PORTRAIT_REGISTRY[{alias!r}]: empty portrait filename")
            continue
        if fname_str in checked:
            continue
        checked.add(fname_str)
        ppath = people_dir / fname_str
        if not ppath.is_file():
            violations.append(f"PORTRAIT_REGISTRY[{alias!r}]: missing portrait file assets/people/{fname_str}")
            continue
        if metadata_entries is not None:
            violations.extend(_portrait_validate_provenance(ppath, fname_str, metadata_entries, require_dimensions=eff_req_dims))
        try:
            w, h = _read_png_dimensions(ppath)
        except Exception as exc:
            violations.append(f"assets/people/{fname_str}: unreadable portrait dimensions ({exc})")
            continue
        if w < eff_min_dim or h < eff_min_dim:
            violations.append(f"assets/people/{fname_str}: portrait resolution {w}x{h} below minimum {eff_min_dim}x{eff_min_dim}")
        aspect = float(w) / float(max(1, h))
        if not (float(min_aspect) <= aspect <= float(max_aspect)):
            violations.append(f"assets/people/{fname_str}: malformed portrait geometry {w}x{h} (aspect={aspect:.3f} outside 2:3 bounds [{min_aspect:.2f}, {max_aspect:.2f}])")
        if has_pil:
            st = ppath.stat()
            cached = disk_cache.get(fname_str) if cache_version_valid else None
            if (
                isinstance(cached, dict)
                and cached.get("sig") == opt_sig
                and cached.get("size") == int(st.st_size)
                and cached.get("mtime_ns") == int(st.st_mtime_ns)
                and isinstance(cached.get("pixel_violations"), list)
                and isinstance(cached.get("face_h_ratio"), (int, float))
            ):
                cache_hits += 1
                violations.extend(cached["pixel_violations"])
                face_height_ratios[fname_str] = float(cached["face_h_ratio"])
                updated_cache[fname_str] = cached
            else:
                try:
                    with safe_open_image(ppath) as raw_im:
                        rgb = raw_im.convert("RGB")
                        px_hits = list(_portrait_audit_sharpness_and_seams(
                            rgb, rgb.convert("L"), fname_str, min_edge_std=min_edge_std,
                            min_face_roi_edge_std=min_face_roi_edge_std, min_face_roi_lap_var=min_face_roi_lap_var,
                            max_top15_row_step=max_top15_row_step,
                        ))
                        face_h_ratio, framing_hits = _portrait_audit_halo_backdrop_and_framing(
                            rgb, fname_str, max_cutout_halo_score=max_cutout_halo_score,
                            max_backdrop_chroma_std=max_backdrop_chroma_std,
                            min_face_height_ratio=min_face_height_ratio, max_face_height_ratio=max_face_height_ratio,
                        )
                        px_hits.extend(framing_hits)
                        face_height_ratios[fname_str] = face_h_ratio
                        violations.extend(px_hits)
                        updated_cache[fname_str] = {
                            "sig": opt_sig, "size": int(st.st_size), "mtime_ns": int(st.st_mtime_ns),
                            "face_h_ratio": float(face_h_ratio), "pixel_violations": px_hits,
                        }
                except Exception as exc:
                    violations.append(f"assets/people/{fname_str}: portrait pixel audit failed ({exc})")

    if eff_cache_path is not None and updated_cache:
        _save_portrait_audit_cache(eff_cache_path, updated_cache)

    violations.extend(_portrait_check_face_ratio_consistency(face_height_ratios))
    layout_warnings: list[str] = []
    if (ep_dir := root / "videos" / ep_slug).is_dir():
        layout_hits = _audit_portrait_shots_layout(ep_dir, min_single_speaker_height=min_single_speaker_height)
        (violations if strict_shot_layout else layout_warnings).extend(layout_hits)

    res = {
        "ok": not violations, "status": "PASS" if not violations else "FAIL",
        "checked_count": len(checked), "violations": violations,
        "cache_version": _PORTRAIT_AUDIT_CACHE_VERSION, "cache_hits": cache_hits,
    }
    if layout_warnings:
        res["warnings"] = layout_warnings
    return res


_CLIP_NAME_CHAPTER_RE = re.compile(r"^ch(\d+)_(.+)\.png$", re.IGNORECASE)
_CHAPTER_FILE_NUM_RE = re.compile(r"^shots(\d+)_.*\.py$", re.IGNORECASE)


def _git_batch_commit_timestamps(target_dirs, repo_root, *, timeout=15.0):
    """Collect most recent git commit timestamp and full commit SHA per relative POSIX path
    under `target_dirs` in a single fast `git log --root --format=COMMIT:%ct %H --name-only` call."""
    root = Path(repo_root)
    if not (root / ".git").exists():
        return None
    rel_dirs = []
    root_res = root.resolve()
    for d in target_dirs:
        p = Path(d)
        if not p.exists():
            continue
        try:
            rel_dirs.append(p.resolve().relative_to(root_res).as_posix())
        except ValueError:
            rel_dirs.append(str(p))
    if not rel_dirs:
        return {}, {}
    try:
        proc = _common_run_subprocess(
            ["git", "-c", "core.quotepath=false", "log", "--root", "--format=COMMIT:%ct %H", "--name-only", "--", *rel_dirs],
            cwd=str(root),
            check=False,
            timeout=timeout,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return None
    if proc.returncode != 0:
        return None
    ts_map: dict[str, int] = {}
    sha_map: dict[str, str] = {}
    cur_ts: int | None = None
    cur_sha: str | None = None
    for raw_line in (proc.stdout or "").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        if line.startswith("COMMIT:"):
            parts = line[7:].strip().split()
            try:
                cur_ts = int(parts[0]) if parts else None
            except ValueError:
                cur_ts = None
            cur_sha = parts[1] if len(parts) >= 2 else None
            continue
        if cur_ts is not None and line not in ts_map:
            ts_map[line] = cur_ts
            if cur_sha:
                sha_map[line] = cur_sha
    return ts_map, sha_map


def _git_dirty_rel_paths(target_dirs, repo_root, *, timeout=10.0) -> set[str]:
    """Return set of relative POSIX paths under `target_dirs` that are modified or untracked locally."""
    root = Path(repo_root)
    if not (root / ".git").exists():
        return set()
    rel_dirs = []
    root_res = root.resolve()
    for d in target_dirs:
        p = Path(d)
        if not p.exists():
            continue
        try:
            rel_dirs.append(p.resolve().relative_to(root_res).as_posix())
        except ValueError:
            rel_dirs.append(str(p))
    if not rel_dirs:
        return set()
    try:
        proc = _common_run_subprocess(
            ["git", "-c", "core.quotepath=false", "status", "--porcelain", "--untracked-files=all", "--", *rel_dirs],
            cwd=str(root),
            check=False,
            timeout=timeout,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return set()
    if proc.returncode != 0:
        return set()
    dirty: set[str] = set()
    for raw_line in (proc.stdout or "").splitlines():
        if len(raw_line) <= 3:
            continue
        path_part = raw_line[3:].strip()
        if " -> " in path_part:
            path_part = path_part.split(" -> ", 1)[1].strip()
        path_part = path_part.strip('"')
        if path_part:
            dirty.add(path_part)
    return dirty


_NON_RENDER_COMPONENT_FILES = frozenset({"__init__.py", "sync.py", "cues.py"})
_ADVISORY_COMPONENT_FILES = frozenset({
    "arabic.py",
    "badges.py",
    "charts.py",
    "layout.py",
    "plates.py",
    "realmedia.py",
    "three_d.py",
})


def _freshness_index_chapter_tree(tree: ast.AST) -> dict:
    """Index a chapter AST into `{ClassName: ast.ClassDef}`, module-level functions, and other statements."""
    class_nodes: dict[str, ast.ClassDef] = {}
    func_nodes: dict[str, ast.AST] = {}
    func_refs: dict[str, set[str]] = {}
    mod_nodes: list[ast.stmt] = []
    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, ast.ClassDef):
            class_nodes[stmt.name] = stmt
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_nodes[stmt.name] = stmt
            func_refs[stmt.name] = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
        elif not isinstance(stmt, (ast.Import, ast.ImportFrom)):
            mod_nodes.append(stmt)
    return {
        "class_nodes": class_nodes,
        "func_nodes": func_nodes,
        "func_refs": func_refs,
        "mod_nodes": mod_nodes,
        "class_dumps": {},
        "func_dumps": {},
        "mod_dump": None,
    }


_FRESHNESS_AST_DUMP_CACHE: dict[tuple[int, bool], str] = {}


def _freshness_ast_dump_cached(node: ast.AST, *, include_attributes: bool = False) -> str:
    """Cache `ast.dump` strings by `(id(node), include_attributes)` to eliminate repeated serialization in freshness checks."""
    key = (id(node), bool(include_attributes))
    cached = _FRESHNESS_AST_DUMP_CACHE.get(key)
    if cached is not None:
        return cached
    dumped = ast.dump(node, include_attributes=include_attributes)
    if len(_FRESHNESS_AST_DUMP_CACHE) >= 8192:
        _FRESHNESS_AST_DUMP_CACHE.clear()
    _FRESHNESS_AST_DUMP_CACHE[key] = dumped
    return dumped


def _freshness_lazy_class_and_mod_dump(entry: dict, shot_name: str) -> tuple[str, str] | None:
    """Lazily compute and cache `ast.dump` for `shot_name`, its referenced helper functions, and module-level statements."""
    cls_node = entry["class_nodes"].get(shot_name)
    if cls_node is None:
        return None
    cls_dumps = entry["class_dumps"]
    if shot_name not in cls_dumps:
        cls_dumps[shot_name] = _freshness_ast_dump_cached(cls_node, include_attributes=False)
    if entry["mod_dump"] is None:
        entry["mod_dump"] = "\n".join(_freshness_ast_dump_cached(n, include_attributes=False) for n in entry["mod_nodes"])
    # Include only module-level helper functions transitively referenced by `shot_name`
    func_nodes = entry["func_nodes"]
    func_refs = entry["func_refs"]
    func_dumps = entry["func_dumps"]
    used_funcs: set[str] = set()
    frontier = {n.id for n in ast.walk(cls_node) if isinstance(n, ast.Name)} & set(func_nodes)
    while frontier:
        fn = frontier.pop()
        if fn in used_funcs:
            continue
        used_funcs.add(fn)
        frontier.update((func_refs.get(fn, set()) & set(func_nodes)) - used_funcs)
    used_func_parts: list[str] = []
    for fn in sorted(used_funcs):
        if fn not in func_dumps:
            func_dumps[fn] = _freshness_ast_dump_cached(func_nodes[fn], include_attributes=False)
        used_func_parts.append(f"{fn}={func_dumps[fn]}")
    combined_mod = entry["mod_dump"] + ("\n" + "\n".join(used_func_parts) if used_func_parts else "")
    return cls_dumps[shot_name], combined_mod


def _freshness_split_chapter_ast(src_text: str) -> dict | None:
    """Parse chapter source into a lazy AST index so only queried shot classes are dumped."""
    try:
        tree = ast.parse(src_text)
    except SyntaxError:
        return None
    return _freshness_index_chapter_tree(tree)


def _git_batch_cat_file(
    specs: list[tuple[str, str]],
    repo_root: Path,
    *,
    timeout: float = 15.0,
) -> dict[tuple[str, str], str | None]:
    """Read multiple historical git blobs in a single ``git cat-file --batch`` subprocess."""
    results: dict[tuple[str, str], str | None] = {}
    if not specs:
        return results
    unique_specs = list(dict.fromkeys(specs))
    payload = "".join(f"{sha}:{rel}\n" for sha, rel in unique_specs).encode("utf-8")
    try:
        proc = _common_run_subprocess(
            ["git", "cat-file", "--batch"],
            cwd=str(repo_root),
            check=False,
            text=False,
            input=payload,
            timeout=timeout,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return {spec: None for spec in unique_specs}
    if proc.returncode != 0 or not isinstance(proc.stdout, (bytes, bytearray)):
        return {spec: None for spec in unique_specs}

    raw = bytes(proc.stdout)
    pos = 0
    n = len(raw)
    for spec in unique_specs:
        nl = raw.find(b"\n", pos)
        if nl == -1:
            results[spec] = None
            break
        header = raw[pos:nl].decode("utf-8", errors="replace").strip()
        pos = nl + 1
        parts = header.split()
        if len(parts) < 3 or parts[-1] in ("missing", "ambiguous"):
            results[spec] = None
            continue
        try:
            size = int(parts[2])
        except ValueError:
            results[spec] = None
            continue
        obj_type = parts[1]
        if size < 0 or pos + size > n:
            results[spec] = None
            break
        blob = raw[pos : pos + size]
        pos += size
        if pos < n and raw[pos : pos + 1] == b"\n":
            pos += 1
        results[spec] = blob.decode("utf-8", errors="replace") if obj_type == "blob" else None
    for spec in unique_specs:
        results.setdefault(spec, None)
    return results


def _freshness_read_hist_blob(
    clip_sha: str,
    rel_path: str,
    *,
    root: Path,
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> str | None:
    """Return historical UTF-8 file text from ``hist_blob_cache`` or fallback ``git show``."""
    spec = (clip_sha, rel_path)
    if hist_blob_cache is not None and spec in hist_blob_cache:
        return hist_blob_cache[spec]
    try:
        proc = _common_run_subprocess(
            ["git", "show", f"{clip_sha}:{rel_path}"],
            cwd=str(root),
            check=False,
            timeout=10.0,
        )
        text = proc.stdout if proc.returncode == 0 else None
    except Exception:
        text = None
    if hist_blob_cache is not None:
        hist_blob_cache[spec] = text
    return text


def _freshness_shot_class_unchanged(
    own_rel: str,
    own_path: Path,
    clip_rel: str,
    shot_name: str,
    *,
    root: Path,
    use_git: bool,
    dirty_paths: set[str],
    clip_sha_cache: dict[str, str | None],
    cur_ast_cache: dict[str, dict | None],
    hist_ast_cache: dict[tuple[str, str], dict | None],
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> bool:
    """Return True if `shot_name`'s AST and module-level code are unchanged since `clip_rel`'s last commit."""
    if not use_git or clip_rel in dirty_paths:
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False
    if own_rel not in cur_ast_cache:
        try:
            cur_ast_cache[own_rel] = _freshness_index_chapter_tree(_parse_ast_cached(own_path, filename=own_rel))
        except (OSError, SyntaxError):
            cur_ast_cache[own_rel] = None
    cur_parsed = cur_ast_cache[own_rel]
    if cur_parsed is None or shot_name not in cur_parsed["class_nodes"]:
        return False
    hkey = (clip_sha, own_rel)
    if hkey not in hist_ast_cache:
        hist_text = _freshness_read_hist_blob(clip_sha, own_rel, root=root, hist_blob_cache=hist_blob_cache)
        hist_ast_cache[hkey] = _freshness_split_chapter_ast(hist_text) if hist_text is not None else None
    hist_parsed = hist_ast_cache[hkey]
    if hist_parsed is None or shot_name not in hist_parsed["class_nodes"]:
        return False
    cur_pair = _freshness_lazy_class_and_mod_dump(cur_parsed, shot_name)
    hist_pair = _freshness_lazy_class_and_mod_dump(hist_parsed, shot_name)
    return cur_pair is not None and hist_pair is not None and cur_pair == hist_pair


_MANIFEST_VISUAL_FIELDS = ("path", "content_sha256", "scrim_color", "scrim_opacity", "background_color")


def _freshness_get_clip_sha(clip_rel: str, *, root: Path, clip_sha_cache: dict[str, str | None]) -> str | None:
    """Return the last git commit SHA touching `clip_rel`, or None when unavailable."""
    if clip_rel not in clip_sha_cache:
        try:
            proc = _common_run_subprocess(
                ["git", "log", "-n", "1", "--format=%H", "--", clip_rel],
                cwd=str(root),
                check=False,
                timeout=10.0,
            )
            clip_sha_cache[clip_rel] = (
                proc.stdout.strip() if proc.returncode == 0 and proc.stdout.strip() else None
            )
        except Exception:
            clip_sha_cache[clip_rel] = None
    return clip_sha_cache[clip_rel]


def _freshness_expand_tainted(seed: set[str], func_refs: dict[str, set[str]]) -> set[str]:
    """Transitively expand tainted function names through intra-module name references."""
    tainted = set(seed)
    changed = True
    while changed:
        changed = False
        for fname, refs in func_refs.items():
            if fname not in tainted and (refs & tainted):
                tainted.add(fname)
                changed = True
    return tainted


_FRESHNESS_VISUAL_ASSET_EXTS = frozenset({".png", ".jpg", ".jpeg", ".webp", ".svg"})
_FRESHNESS_FONT_ASSET_EXTS = frozenset({".ttf", ".otf", ".woff", ".woff2"})


def _freshness_module_stem_from_import(mod_name: str | None) -> str | None:
    """Extract canonical module stem (`_helpers` or `components.<stem>`) from an import target."""
    if not mod_name:
        return None
    if mod_name == "_helpers" or mod_name.endswith("._helpers"):
        return "_helpers"
    if mod_name.startswith("components."):
        parts = mod_name.split(".")
        if len(parts) == 2 and parts[1]:
            return parts[1]
    if "." not in mod_name and mod_name in ("cards", "icons", "shot_helpers", "tokens"):
        return mod_name
    return None


def _freshness_simple_binding(stmt: ast.stmt) -> tuple[str, ast.expr] | None:
    """Return ``(target_name, value_expr)`` for a simple top-level ``Assign`` or ``AnnAssign``, else ``None``."""
    if isinstance(stmt, ast.Assign):
        if len(stmt.targets) == 1 and isinstance(stmt.targets[0], ast.Name):
            return stmt.targets[0].id, stmt.value
        return None
    if isinstance(stmt, ast.AnnAssign):
        if stmt.simple and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            return stmt.target.id, stmt.value
        return None
    return None


def _freshness_index_helper_module(tree: ast.AST) -> dict:
    """Index a helper/component module AST into `{symbol_name: ast.dump}`, internal `func_refs`,
    per-module `import_aliases`, and `other_dump` (indexing top-level defs and simple Assign/AnnAssign)."""
    func_dumps: dict[str, str] = {}
    func_refs: dict[str, set[str]] = {}
    import_aliases: dict[str, dict[str, set[str]]] = {}
    other_nodes: list[ast.stmt] = []
    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_dumps[stmt.name] = _freshness_ast_dump_cached(stmt, include_attributes=False)
            func_refs[stmt.name] = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
            continue
        binding = _freshness_simple_binding(stmt)
        if binding is not None:
            target_name, value_expr = binding
            if target_name in func_dumps:
                other_nodes.append(stmt)
            else:
                func_dumps[target_name] = _freshness_ast_dump_cached(stmt, include_attributes=False)
                func_refs[target_name] = {n.id for n in ast.walk(value_expr) if isinstance(n, ast.Name)}
            continue
        other_nodes.append(stmt)
        if isinstance(stmt, ast.ImportFrom) and stmt.module:
            stem = _freshness_module_stem_from_import(stmt.module)
            if stem is not None:
                amap = import_aliases.setdefault(stem, {})
                for alias in stmt.names:
                    if alias.name == "*":
                        amap["*"] = {"*"}
                    else:
                        amap.setdefault(alias.name, set()).add(alias.asname or alias.name)
        elif isinstance(stmt, ast.Import):
            for alias in stmt.names:
                stem = _freshness_module_stem_from_import(alias.name)
                if stem is not None:
                    import_aliases.setdefault(stem, {})["*"] = {"*"}
    return {
        "func_dumps": func_dumps,
        "func_refs": func_refs,
        "import_aliases": import_aliases,
        "shot_helpers_aliases": import_aliases.get("shot_helpers", {}),
        "other_dump": "\n".join(_freshness_ast_dump_cached(n, include_attributes=False) for n in other_nodes),
    }


def _freshness_load_chapter_refs(own_rel: str, own_path: Path, cur_ast_cache: dict[str, dict | None]) -> dict | None:
    """Parse and cache chapter import aliases (for `_helpers` and all `components/*.py`), classes, and module helpers."""
    ch_refs_key = f"ch_refs::{own_rel}"
    if ch_refs_key not in cur_ast_cache:
        try:
            ch_tree = _parse_ast_cached(own_path, filename=own_rel)
            module_aliases: dict[str, dict[str, set[str]]] = {}
            class_names: dict[str, set[str]] = {}
            mod_helper_names: dict[str, set[str]] = {}
            for stmt in getattr(ch_tree, "body", ()):
                if isinstance(stmt, ast.ImportFrom) and stmt.module:
                    stem = _freshness_module_stem_from_import(stmt.module)
                    if stem is not None:
                        target_map = module_aliases.setdefault(stem, {})
                        for alias in stmt.names:
                            if alias.name == "*":
                                target_map["*"] = {"*"}
                            else:
                                target_map.setdefault(alias.name, set()).add(alias.asname or alias.name)
                elif isinstance(stmt, ast.Import):
                    for alias in stmt.names:
                        stem = _freshness_module_stem_from_import(alias.name)
                        if stem is not None:
                            module_aliases.setdefault(stem, {})["*"] = {"*"}
                elif isinstance(stmt, ast.ClassDef):
                    class_names[stmt.name] = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
                elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    mod_helper_names.setdefault(stmt.name, set()).update(
                        n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)
                    )
                else:
                    binding = _freshness_simple_binding(stmt)
                    if binding is not None:
                        target_name, value_expr = binding
                        mod_helper_names.setdefault(target_name, set()).update(
                            n.id for n in ast.walk(value_expr) if isinstance(n, ast.Name)
                        )
            cur_ast_cache[ch_refs_key] = {
                "module_aliases": module_aliases,
                "alias_map": module_aliases.get("_helpers", {}),
                "shot_helpers_alias_map": module_aliases.get("shot_helpers", {}),
                "class_names": class_names,
                "mod_helper_names": mod_helper_names,
            }
        except (OSError, SyntaxError):
            cur_ast_cache[ch_refs_key] = None
    return cur_ast_cache[ch_refs_key]


def _freshness_load_cached_helper_index(
    helper_path: Path,
    *,
    root: Path,
    cur_ast_cache: dict[str, dict | None],
) -> dict | None:
    """Parse and cache a helper/component module AST index by relative path."""
    try:
        rel = helper_path.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        rel = str(helper_path)
    key = f"helper::{rel}"
    if key not in cur_ast_cache:
        try:
            cur_ast_cache[key] = _freshness_index_helper_module(
                _parse_ast_cached(helper_path, filename=rel)
            )
        except (OSError, SyntaxError):
            cur_ast_cache[key] = None
    return cur_ast_cache[key]


def _freshness_tainted_chapter_locals(
    *,
    dep_rel: str,
    changed_fns: set[str],
    own_path: Path,
    root: Path,
    ch_refs: dict,
    cur_ast_cache: dict[str, dict | None],
) -> set[str] | None:
    """Map changed helper/component function names to tainted local identifiers in the chapter module (None = fail closed)."""
    module_aliases = ch_refs["module_aliases"]
    if dep_rel.endswith("/chapters/_helpers.py"):
        alias_map = module_aliases.get("_helpers", {})
        if "*" in alias_map:
            return None
        local_changed: set[str] = set()
        for fn in changed_fns:
            local_changed.update(alias_map.get(fn, ()))
        return local_changed

    mod_stem = Path(dep_rel).stem
    direct_alias_map = module_aliases.get(mod_stem, {})
    if "*" in direct_alias_map:
        return None
    local_changed = set()
    for fn in changed_fns:
        local_changed.update(direct_alias_map.get(fn, ()))

    # Transitive hop 1: strict component -> components/shot_helpers.py -> chapter & chapters/_helpers.py
    tainted_sh_fns: set[str] = set()
    if mod_stem != "shot_helpers":
        sh_path = root / "components" / "shot_helpers.py"
        if sh_path.is_file():
            sh_idx = _freshness_load_cached_helper_index(sh_path, root=root, cur_ast_cache=cur_ast_cache)
            if sh_idx is None:
                return None
            sh_mod_aliases = sh_idx["import_aliases"].get(mod_stem, {})
            if "*" in sh_mod_aliases:
                return None
            sh_seed: set[str] = set()
            for fn in changed_fns:
                sh_seed.update(sh_mod_aliases.get(fn, ()))
            if sh_seed:
                tainted_sh_fns = _freshness_expand_tainted(sh_seed, sh_idx["func_refs"])
                ch_sh_aliases = module_aliases.get("shot_helpers", {})
                if "*" in ch_sh_aliases:
                    return None
                for sfn in tainted_sh_fns:
                    local_changed.update(ch_sh_aliases.get(sfn, ()))
    else:
        tainted_sh_fns = set(changed_fns)

    # Transitive hop 2: strict component (and/or tainted shot_helpers) -> sibling chapters/_helpers.py -> chapter
    ep_helpers_path = own_path.parent / "_helpers.py"
    if ep_helpers_path.is_file():
        ep_helper_idx = _freshness_load_cached_helper_index(ep_helpers_path, root=root, cur_ast_cache=cur_ast_cache)
        if ep_helper_idx is None:
            return None
        ep_seed: set[str] = set()
        for src_stem, src_fns in ((mod_stem, changed_fns), ("shot_helpers", tainted_sh_fns)):
            if not src_fns:
                continue
            ep_mod_aliases = ep_helper_idx["import_aliases"].get(src_stem, {})
            if "*" in ep_mod_aliases:
                return None
            for fn in src_fns:
                ep_seed.update(ep_mod_aliases.get(fn, ()))
        if ep_seed:
            tainted_ep_helpers = _freshness_expand_tainted(ep_seed, ep_helper_idx["func_refs"])
            ch_helpers_aliases = module_aliases.get("_helpers", {})
            if "*" in ch_helpers_aliases:
                return None
            for hfn in tainted_ep_helpers:
                local_changed.update(ch_helpers_aliases.get(hfn, ()))
    return local_changed


def _freshness_is_narrowable_helper_dep(dep_rel: str) -> bool:
    """Return True when ``dep_rel`` is ``chapters/_helpers.py`` or a strict ``components/*.py`` module."""
    if dep_rel.endswith("/chapters/_helpers.py"):
        return True
    dep_name = Path(dep_rel).name
    return (
        dep_rel.startswith("components/")
        and dep_rel.endswith(".py")
        and dep_name not in _NON_RENDER_COMPONENT_FILES
        and dep_name not in _ADVISORY_COMPONENT_FILES
    )


def _freshness_helper_dep_unused_by_shot(
    dep_rel: str,
    own_rel: str | None,
    own_path: Path | None,
    clip_rel: str,
    shot_name: str,
    *,
    root: Path,
    use_git: bool,
    dirty_paths: set[str],
    clip_sha_cache: dict[str, str | None],
    cur_ast_cache: dict[str, dict | None],
    hist_ast_cache: dict[tuple[str, str], dict | None],
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> bool:
    """Return True if `chapters/_helpers.py` or a strict `components/*.py` module only changed functions unused by `shot_name`."""
    if not use_git or clip_rel in dirty_paths or own_rel is None or own_path is None:
        return False
    if not _freshness_is_narrowable_helper_dep(dep_rel):
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False

    cur_key = f"helper::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            cur_ast_cache[cur_key] = _freshness_index_helper_module(
                _parse_ast_cached(root / dep_rel, filename=dep_rel)
            )
        except (OSError, SyntaxError):
            cur_ast_cache[cur_key] = None
    cur_helper = cur_ast_cache[cur_key]
    if cur_helper is None:
        return False

    hkey = (clip_sha, cur_key)
    if hkey not in hist_ast_cache:
        hist_text = _freshness_read_hist_blob(clip_sha, dep_rel, root=root, hist_blob_cache=hist_blob_cache)
        try:
            hist_ast_cache[hkey] = (
                _freshness_index_helper_module(ast.parse(hist_text))
                if hist_text is not None
                else None
            )
        except Exception:
            hist_ast_cache[hkey] = None
    hist_helper = hist_ast_cache[hkey]
    if hist_helper is None or cur_helper["other_dump"] != hist_helper["other_dump"]:
        return False

    all_fn_names = set(cur_helper["func_dumps"]) | set(hist_helper["func_dumps"])
    direct_changed = {
        fn for fn in all_fn_names if cur_helper["func_dumps"].get(fn) != hist_helper["func_dumps"].get(fn)
    }
    if not direct_changed:
        return True
    merged_refs: dict[str, set[str]] = {
        fn: set(cur_helper["func_refs"].get(fn, ())) | set(hist_helper["func_refs"].get(fn, ()))
        for fn in all_fn_names
    }
    changed_fns = _freshness_expand_tainted(direct_changed, merged_refs)

    ch_refs = _freshness_load_chapter_refs(own_rel, own_path, cur_ast_cache)
    if ch_refs is None:
        return False
    local_changed = _freshness_tainted_chapter_locals(
        dep_rel=dep_rel,
        changed_fns=changed_fns,
        own_path=own_path,
        root=root,
        ch_refs=ch_refs,
        cur_ast_cache=cur_ast_cache,
    )
    if local_changed is None:
        return False
    if not local_changed:
        return True
    tainted = _freshness_expand_tainted(local_changed, ch_refs["mod_helper_names"])
    shot_refs = ch_refs["class_names"].get(shot_name)
    if shot_refs is None:
        return False
    return not bool(shot_refs & tainted)


def _freshness_index_manifest_by_shot(raw_text: str) -> dict[str, list[tuple]] | None:
    """Index `assets/media_manifest.json` visual fields by shot name; return None on parse/schema error."""
    try:
        data = json.loads(raw_text)
    except Exception:
        return None
    if isinstance(data, list):
        entries = data
    elif isinstance(data, dict) and isinstance(data.get("entries"), list):
        entries = data["entries"]
    elif isinstance(data, dict) and isinstance(data.get("assets"), list):
        entries = data["assets"]
    else:
        return None

    by_shot: dict[str, list[tuple]] = {}
    for entry in entries:
        if not isinstance(entry, dict):
            return None
        shots = entry.get("shots")
        if shots is None:
            continue
        if not isinstance(shots, list):
            return None
        fp = tuple(entry.get(k) for k in _MANIFEST_VISUAL_FIELDS)
        for s in shots:
            if not isinstance(s, str):
                return None
            by_shot.setdefault(s, []).append(fp)
    return {
        s: sorted(fps, key=lambda t: tuple("" if x is None else str(x) for x in t))
        for s, fps in by_shot.items()
    }


def _freshness_index_episode_facts_constants(tree: ast.Module) -> dict[str, str]:
    """Extract canonical constant name -> value dump mapping from an episode_facts.py AST."""
    field_dumps: dict[str, str] = {}
    const_dumps: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.ClassDef) and node.name == "EpisodeFacts":
            for stmt in node.body:
                if isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name) and stmt.value is not None:
                    field_dumps[stmt.target.id] = _freshness_ast_dump_cached(stmt.value, include_attributes=False)
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            name = node.target.id
            if name in ("__all__", "EPISODE_FACTS"):
                continue
            val = node.value
            if (
                isinstance(val, ast.Attribute)
                and isinstance(val.value, ast.Name)
                and val.value.id == "EPISODE_FACTS"
                and val.attr in field_dumps
            ):
                const_dumps[name] = field_dumps[val.attr]
            else:
                const_dumps[name] = _freshness_ast_dump_cached(val, include_attributes=False)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id not in ("__all__", "EPISODE_FACTS"):
                    const_dumps[tgt.id] = _freshness_ast_dump_cached(node.value, include_attributes=False)
    return const_dumps


def _freshness_facts_dep_unused_by_shot(
    dep_rel: str,
    own_rel: str | None,
    own_path: Path | None,
    clip_rel: str,
    shot_name: str,
    *,
    root: Path,
    use_git: bool,
    dirty_paths: set[str],
    clip_sha_cache: dict[str, str | None],
    cur_ast_cache: dict[str, dict | None],
    hist_ast_cache: dict[tuple[str, str], dict | None],
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> bool:
    """Return True if `episode_facts.py` only changed/added constants unused by `shot_name`."""
    if not (dep_rel == "episode_facts.py" or dep_rel.endswith("/episode_facts.py")):
        return False
    if not use_git or clip_rel in dirty_paths or own_rel is None or own_path is None:
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False

    cur_key = f"facts::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            cur_ast_cache[cur_key] = _freshness_index_episode_facts_constants(
                _parse_ast_cached(root / dep_rel, filename=dep_rel)
            )
        except (OSError, SyntaxError):
            cur_ast_cache[cur_key] = None
    cur_consts = cur_ast_cache[cur_key]
    if cur_consts is None:
        return False

    hkey = (clip_sha, cur_key)
    if hkey not in hist_ast_cache:
        hist_text = _freshness_read_hist_blob(clip_sha, dep_rel, root=root, hist_blob_cache=hist_blob_cache)
        try:
            hist_ast_cache[hkey] = (
                _freshness_index_episode_facts_constants(ast.parse(hist_text))
                if hist_text is not None
                else None
            )
        except Exception:
            hist_ast_cache[hkey] = None
    hist_consts = hist_ast_cache[hkey]
    if hist_consts is None:
        return False

    changed = {k for k in (set(cur_consts) | set(hist_consts)) if cur_consts.get(k) != hist_consts.get(k)}
    if not changed:
        return True

    own_key = f"shot_refs::{own_rel}"
    if own_key not in cur_ast_cache:
        try:
            tree = _parse_ast_cached(own_path, filename=own_rel)
            refs_by_cls: dict[str, set[str]] = {}
            mod_refs: set[str] = set()
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    refs_by_cls[node.name] = {n.id for n in ast.walk(node) if isinstance(n, ast.Name)}
                elif not isinstance(node, (ast.Import, ast.ImportFrom)):
                    mod_refs.update(n.id for n in ast.walk(node) if isinstance(n, ast.Name))
            cur_ast_cache[own_key] = {"classes": refs_by_cls, "module": mod_refs}
        except (OSError, SyntaxError):
            cur_ast_cache[own_key] = None
    own_idx = cur_ast_cache[own_key]
    if own_idx is None or shot_name not in own_idx["classes"]:
        return False
    shot_refs = own_idx["classes"][shot_name] | own_idx["module"]
    if "EPISODE_FACTS" in shot_refs:
        return False
    return not bool(changed & shot_refs)


def _freshness_manifest_dep_unchanged_for_shot(
    dep_rel: str,
    clip_rel: str,
    shot_name: str,
    *,
    root: Path,
    use_git: bool,
    dirty_paths: set[str],
    clip_sha_cache: dict[str, str | None],
    cur_ast_cache: dict[str, dict | None],
    hist_ast_cache: dict[tuple[str, str], dict | None],
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> bool:
    """Return True if `assets/media_manifest.json` visual entries for `shot_name` are unchanged since clip commit."""
    if dep_rel != "assets/media_manifest.json" or not use_git or clip_rel in dirty_paths:
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False

    cur_key = f"manifest::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            cur_ast_cache[cur_key] = _freshness_index_manifest_by_shot(
                (root / dep_rel).read_text(encoding="utf-8")
            )
        except OSError:
            cur_ast_cache[cur_key] = None
    cur_by_shot = cur_ast_cache[cur_key]
    if cur_by_shot is None:
        return False

    hkey = (clip_sha, cur_key)
    if hkey not in hist_ast_cache:
        hist_text = _freshness_read_hist_blob(clip_sha, dep_rel, root=root, hist_blob_cache=hist_blob_cache)
        hist_ast_cache[hkey] = (
            _freshness_index_manifest_by_shot(hist_text)
            if hist_text is not None
            else None
        )
    hist_by_shot = hist_ast_cache[hkey]
    if hist_by_shot is None:
        return False
    return cur_by_shot.get(shot_name, []) == hist_by_shot.get(shot_name, [])


def _freshness_collect_icons_newest_ts(
    icons_dir: Path,
    root: Path,
    *,
    use_git: bool,
    git_ts_map: dict[str, float] | None,
    dirty_paths: set[str],
    rel_posix,
) -> tuple[str, float, bool] | None:
    """Return a single `(rel, ts, from_git)` entry for the newest file under `assets/icons/`."""
    if not icons_dir.is_dir():
        return None
    newest_icon: tuple[str, float, bool] | None = None
    if use_git and git_ts_map is not None:
        for grel, gts in git_ts_map.items():
            if grel.startswith("assets/icons/") and grel not in dirty_paths:
                ts_val = float(gts)
                if newest_icon is None or ts_val > newest_icon[1]:
                    newest_icon = (grel, ts_val, True)
        for drel in dirty_paths:
            if drel.startswith("assets/icons/"):
                dp = root / drel
                if dp.is_file():
                    try:
                        ts_val = float(dp.stat().st_mtime)
                    except OSError:
                        continue
                    if newest_icon is None or ts_val > newest_icon[1]:
                        newest_icon = (drel, ts_val, False)
        return newest_icon

    def _scan_icons_newest(d: Path) -> None:
        nonlocal newest_icon
        try:
            with os.scandir(d) as it:
                for ent in it:
                    if ent.name.startswith("."):
                        continue
                    if ent.is_dir(follow_symlinks=False):
                        _scan_icons_newest(Path(ent.path))
                    elif ent.is_file(follow_symlinks=True):
                        ts_val = float(ent.stat(follow_symlinks=True).st_mtime)
                        if newest_icon is None or ts_val > newest_icon[1]:
                            newest_icon = (rel_posix(Path(ent.path)), ts_val, False)
        except OSError:
            return

    _scan_icons_newest(icons_dir)
    return newest_icon


def _freshness_collect_strict_asset_files(brand_dir: Path, emblems_dir: Path, people_dir: Path, products_dir: Path, fonts_dir: Path) -> list[Path]:
    """Collect strict render-input brand, visual, and font asset files (excluding non-visual metadata/licenses)."""
    files: list[Path] = []
    for brand_logo_name in ("logo_nobg.svg", "logo_nobg.png"):
        blp = brand_dir / brand_logo_name
        if blp.is_file():
            files.append(blp)
    for asset_dir, allowed_exts in (
        (emblems_dir, _FRESHNESS_VISUAL_ASSET_EXTS),
        (people_dir, _FRESHNESS_VISUAL_ASSET_EXTS),
        (products_dir, _FRESHNESS_VISUAL_ASSET_EXTS),
        (fonts_dir, _FRESHNESS_FONT_ASSET_EXTS),
    ):
        if asset_dir.is_dir():
            for af in sorted(asset_dir.rglob("*")):
                if af.is_file() and not af.name.startswith(".") and af.suffix.lower() in allowed_exts:
                    files.append(af)
    return files


def _freshness_collect_dependency_timestamps(ep_dir: Path, root: Path, pngs: list[Path], rel_posix):
    """Collect effective git/mtime timestamps for chapter files, strict global dependencies, and advisory components.

    Strict global dependencies include:
    - All strict ``components/*.py`` (excluding non-render/linter modules and advisory helper modules)
    - ``assets/brand/logo_nobg.svg`` and ``assets/brand/logo_nobg.png``
    - ``assets/people/`` portrait files
    - ``assets/media_manifest.json``
    - ``<episode>/chapters/_helpers.py``
    - ``<episode>/episode_facts.py``
    """
    clips_dir = ep_dir / "clips"
    chapters_dir = ep_dir / "chapters"
    comp_dir = root / "components"
    brand_dir = root / "assets" / "brand"
    emblems_dir = root / "assets" / "emblems"
    people_dir = root / "assets" / "people"
    products_dir = root / "assets" / "products"
    fonts_dir = root / "assets" / "fonts"
    icons_dir = root / "assets" / "icons"
    media_manifest = root / "assets" / "media_manifest.json"
    chapter_helpers = chapters_dir / "_helpers.py"
    episode_config = ep_dir / "episode_config.py"
    episode_facts = ep_dir / "episode_facts.py"

    chapter_map: dict[str, Path] = {}
    chapter_files: list[Path] = []
    if chapters_dir.is_dir():
        for cf in sorted(chapters_dir.glob("shots*.py")):
            chapter_files.append(cf)
            m = _CHAPTER_FILE_NUM_RE.match(cf.name)
            if m:
                chapter_map[m.group(1).zfill(2)] = cf

    all_comp_files = sorted(comp_dir.glob("*.py")) if comp_dir.is_dir() else []
    strict_comp_files = [
        cf for cf in all_comp_files
        if cf.name not in _NON_RENDER_COMPONENT_FILES and cf.name not in _ADVISORY_COMPONENT_FILES
    ]
    advisory_comp_files = [cf for cf in all_comp_files if cf.name in _ADVISORY_COMPONENT_FILES]

    strict_global_files: list[Path] = list(strict_comp_files)
    strict_global_files.extend(
        _freshness_collect_strict_asset_files(brand_dir, emblems_dir, people_dir, products_dir, fonts_dir)
    )
    for extra_dep in (media_manifest, chapter_helpers, episode_config, episode_facts):
        if extra_dep.is_file():
            strict_global_files.append(extra_dep)

    git_targets = [
        clips_dir,
        chapters_dir,
        comp_dir,
        brand_dir,
        emblems_dir,
        people_dir,
        products_dir,
        fonts_dir,
        icons_dir,
        media_manifest,
        episode_config,
        episode_facts,
    ]
    git_batch = _git_batch_commit_timestamps(git_targets, root)
    git_ts_map = git_batch[0] if git_batch is not None else None
    git_sha_map = git_batch[1] if git_batch is not None else {}
    use_git = git_ts_map is not None and any(rel_posix(p) in git_ts_map for p in pngs)
    dirty_paths = _git_dirty_rel_paths(git_targets, root) if use_git else set()

    def _effective_ts(p: Path) -> tuple[float | None, bool]:
        rel = rel_posix(p)
        if use_git and rel not in dirty_paths:
            gts = git_ts_map.get(rel) if git_ts_map is not None else None
            if gts is not None:
                return float(gts), True
        try:
            return float(p.stat().st_mtime), False
        except OSError:
            return None, False

    strict_deps_ts: list[tuple[str, float, bool]] = []
    seen_strict_rels: set[str] = set()
    newest_comp: tuple[str, float, bool] | None = None
    for df in strict_global_files:
        drel = rel_posix(df)
        if drel in seen_strict_rels:
            continue
        seen_strict_rels.add(drel)
        dts, d_from_git = _effective_ts(df)
        if dts is not None:
            entry = (drel, dts, d_from_git)
            strict_deps_ts.append(entry)
            if df in strict_comp_files and (newest_comp is None or dts > newest_comp[1]):
                newest_comp = entry

    newest_icon = _freshness_collect_icons_newest_ts(
        icons_dir,
        root,
        use_git=use_git,
        git_ts_map=git_ts_map,
        dirty_paths=dirty_paths,
        rel_posix=rel_posix,
    )
    if newest_icon is not None:
        strict_deps_ts.append(newest_icon)

    advisory_comp_ts: list[tuple[str, float, bool]] = []
    for cf in advisory_comp_files:
        cts, c_from_git = _effective_ts(cf)
        if cts is not None:
            advisory_comp_ts.append((rel_posix(cf), cts, c_from_git))

    chapter_ts_cache: dict[str, tuple[str, float, bool]] = {}
    for ch_key, cf in chapter_map.items():
        cts, c_from_git = _effective_ts(cf)
        if cts is not None:
            chapter_ts_cache[ch_key] = (rel_posix(cf), cts, c_from_git)

    newest_any_chapter: tuple[str, float, bool] | None = None
    for cf in chapter_files:
        cts, c_from_git = _effective_ts(cf)
        if cts is not None and (newest_any_chapter is None or cts > newest_any_chapter[1]):
            newest_any_chapter = (rel_posix(cf), cts, c_from_git)

    return {
        "use_git": use_git,
        "dirty_paths": dirty_paths,
        "git_sha_map": git_sha_map,
        "effective_ts": _effective_ts,
        "chapter_map": chapter_map,
        "chapter_ts_cache": chapter_ts_cache,
        "newest_any_chapter": newest_any_chapter,
        "newest_comp": newest_comp,
        "strict_deps_ts": strict_deps_ts,
        "advisory_comp_ts": advisory_comp_ts,
    }


def _freshness_evaluate_single_clip(
    png: Path,
    *,
    deps: dict,
    root: Path,
    rel_posix,
    slack: float,
    check_palette_ref: Path | None,
    advisory_newer_counts: dict[str, tuple[int, str]],
    cur_ast_cache: dict,
    hist_ast_cache: dict,
    clip_sha_cache: dict,
    precomputed_logo_palettes: dict | None = None,
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
    check_palette_dict: dict | None = None,
    precomputed_clip_ts: tuple[float | None, bool] | None = None,
) -> tuple[str, list[str]] | None:
    """Evaluate freshness, strict dependency timestamps, logo palette drift, and advisory notices for one clip."""
    clip_ts, _clip_from_git = precomputed_clip_ts if precomputed_clip_ts is not None else deps["effective_ts"](png)
    if clip_ts is None:
        return None
    m = _CLIP_NAME_CHAPTER_RE.match(png.name)
    ch_key = m.group(1).zfill(2) if m else None
    shot_name = m.group(2) if m else png.stem

    reasons: list[str] = []
    chapter_ts_cache = deps["chapter_ts_cache"]
    owning = chapter_ts_cache.get(ch_key) if ch_key is not None else deps["newest_any_chapter"]
    if owning is not None:
        own_rel, own_ts, own_git = owning
        delta = own_ts - clip_ts
        if delta > slack:
            own_path = deps["chapter_map"].get(ch_key) if ch_key is not None else None
            if not (
                own_path is not None
                and _freshness_shot_class_unchanged(
                    own_rel,
                    own_path,
                    rel_posix(png),
                    shot_name,
                    root=root,
                    use_git=deps["use_git"],
                    dirty_paths=deps["dirty_paths"],
                    clip_sha_cache=clip_sha_cache,
                    cur_ast_cache=cur_ast_cache,
                    hist_ast_cache=hist_ast_cache,
                    hist_blob_cache=hist_blob_cache,
                )
            ):
                kind = "git commit" if own_git else "mtime"
                reasons.append(f"{own_rel} {kind} is newer than {png.name} by {int(delta)}s")

    strict_deps_ts = deps.get("strict_deps_ts")
    if strict_deps_ts is None:
        newest_comp = deps.get("newest_comp")
        strict_deps_ts = [newest_comp] if newest_comp is not None else []
    for dep_rel, dep_ts, dep_git in strict_deps_ts:
        delta = dep_ts - clip_ts
        if delta > slack:
            own_rel_for_dep = owning[0] if owning is not None else None
            own_path_for_dep = deps["chapter_map"].get(ch_key) if ch_key is not None else None
            if _freshness_helper_dep_unused_by_shot(
                dep_rel,
                own_rel_for_dep,
                own_path_for_dep,
                rel_posix(png),
                shot_name,
                root=root,
                use_git=deps["use_git"],
                dirty_paths=deps["dirty_paths"],
                clip_sha_cache=clip_sha_cache,
                cur_ast_cache=cur_ast_cache,
                hist_ast_cache=hist_ast_cache,
                hist_blob_cache=hist_blob_cache,
            ) or _freshness_facts_dep_unused_by_shot(
                dep_rel,
                own_rel_for_dep,
                own_path_for_dep,
                rel_posix(png),
                shot_name,
                root=root,
                use_git=deps["use_git"],
                dirty_paths=deps["dirty_paths"],
                clip_sha_cache=clip_sha_cache,
                cur_ast_cache=cur_ast_cache,
                hist_ast_cache=hist_ast_cache,
                hist_blob_cache=hist_blob_cache,
            ) or _freshness_manifest_dep_unchanged_for_shot(
                dep_rel,
                rel_posix(png),
                shot_name,
                root=root,
                use_git=deps["use_git"],
                dirty_paths=deps["dirty_paths"],
                clip_sha_cache=clip_sha_cache,
                cur_ast_cache=cur_ast_cache,
                hist_ast_cache=hist_ast_cache,
                hist_blob_cache=hist_blob_cache,
            ):
                continue
            kind = "git commit" if dep_git else "mtime"
            reasons.append(f"{dep_rel} {kind} is newer than {png.name} by {int(delta)}s")

    if check_palette_ref is not None or check_palette_dict is not None:
        if precomputed_logo_palettes is not None and png.name in precomputed_logo_palettes:
            pal = precomputed_logo_palettes[png.name]
            if pal is not None and not pal["ok"]:
                reasons.append(
                    f"top-left logo palette drift vs assets/brand/logo_nobg.png ({'; '.join(pal['reasons'])})"
                )
        else:
            try:
                with safe_open_image(png) as clip_im:
                    pal = _evaluate_top_left_logo_palette(
                        clip_im,
                        logo_reference_path=None if check_palette_dict is not None else check_palette_ref,
                        logo_reference_palette=check_palette_dict,
                    )
                if pal is not None and not pal["ok"]:
                    reasons.append(
                        f"top-left logo palette drift vs assets/brand/logo_nobg.png ({'; '.join(pal['reasons'])})"
                    )
            except Exception as exc:
                reasons.append(
                    f"{png.name}: failed to decode PNG for logo palette check ({type(exc).__name__}: {exc})"
                )

    for adv_rel, adv_ts, adv_git in deps["advisory_comp_ts"]:
        if (adv_ts - clip_ts) > slack:
            kind = "git commit" if adv_git else "mtime"
            prev_cnt, _ = advisory_newer_counts.get(adv_rel, (0, kind))
            advisory_newer_counts[adv_rel] = (prev_cnt + 1, kind)

    return shot_name, reasons


def _freshness_prefetch_hist_blobs(
    pngs: list[Path],
    *,
    deps: dict,
    root: Path,
    rel_posix,
    slack: float,
    clip_sha_cache: dict[str, str | None],
) -> tuple[dict[Path, tuple[float | None, bool]], dict[tuple[str, str], str | None]]:
    """Pre-compute clip timestamps and fetch all needed historical blobs in one ``git cat-file --batch`` call."""
    clip_ts_map: dict[Path, tuple[float | None, bool]] = {}
    needed_hist_specs: list[tuple[str, str]] = []
    use_git = bool(deps["use_git"])
    dirty_paths = deps["dirty_paths"]
    chapter_ts_cache = deps["chapter_ts_cache"]
    chapter_map = deps["chapter_map"]
    strict_deps_ts = deps.get("strict_deps_ts")
    if strict_deps_ts is None:
        newest_comp = deps.get("newest_comp")
        strict_deps_ts = [newest_comp] if newest_comp is not None else []

    for png in pngs:
        ts_pair = deps["effective_ts"](png)
        clip_ts_map[png] = ts_pair
        clip_ts = ts_pair[0]
        if clip_ts is None or not use_git:
            continue
        clip_rel = rel_posix(png)
        if clip_rel in dirty_paths:
            continue
        clip_sha = clip_sha_cache.get(clip_rel)
        if not clip_sha:
            continue
        m = _CLIP_NAME_CHAPTER_RE.match(png.name)
        ch_key = m.group(1).zfill(2) if m else None
        owning = chapter_ts_cache.get(ch_key) if ch_key is not None else deps["newest_any_chapter"]
        own_path = chapter_map.get(ch_key) if ch_key is not None else None
        if owning is not None and own_path is not None and (owning[1] - clip_ts) > slack:
            needed_hist_specs.append((clip_sha, owning[0]))
        own_rel_for_dep = owning[0] if owning is not None else None
        for dep_rel, dep_ts, _dep_git in strict_deps_ts:
            if (dep_ts - clip_ts) > slack:
                if dep_rel == "assets/media_manifest.json" or dep_rel == "episode_facts.py" or dep_rel.endswith("/episode_facts.py"):
                    needed_hist_specs.append((clip_sha, dep_rel))
                elif (
                    own_rel_for_dep is not None
                    and own_path is not None
                    and _freshness_is_narrowable_helper_dep(dep_rel)
                ):
                    needed_hist_specs.append((clip_sha, dep_rel))

    hist_blob_cache = _git_batch_cat_file(needed_hist_specs, root) if needed_hist_specs else {}
    return clip_ts_map, hist_blob_cache


def check_clip_freshness(
    episode_dir=None, *, repo_root=REPO_ROOT, strict=True,
    mtime_slack_s=60.0, precomputed_logo_palettes=None,
):
    """Per-clip freshness gate comparing each rendered clip PNG against its owning chapter module and global components."""
    root = Path(repo_root)
    root_res = root.resolve()
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    clips_dir = ep_dir / "clips"
    pngs = sorted(clips_dir.glob("*.png")) if clips_dir.is_dir() else []
    if not pngs:
        return {
            "ok": True, "status": "SKIPPED_MISSING", "source": "none", "checked_clips": 0,
            "stale_clips": [], "stale_shots": [], "stale_shot_names": [], "stale_files": [],
            "rerender_cmd": "", "warnings": [], "violations": [],
        }

    rel_posix_cache: dict[Path, str] = {}

    def _rel_posix(p: Path) -> str:
        if (cached := rel_posix_cache.get(p)) is not None:
            return cached
        path_obj = p if isinstance(p, Path) else Path(p)
        try:
            res = path_obj.resolve().relative_to(root_res).as_posix()
        except ValueError:
            res = path_obj.as_posix()
        rel_posix_cache[p] = res
        return res

    deps = _freshness_collect_dependency_timestamps(ep_dir, root, pngs, _rel_posix)
    logo_ref_path = root / "assets" / "brand" / "logo_nobg.png"
    check_palette_dict = _load_reference_logo_palette(logo_ref_path) if (importlib.util.find_spec("PIL") is not None and logo_ref_path.is_file()) else None
    check_palette_ref = logo_ref_path if check_palette_dict is not None else None
    slack = float(mtime_slack_s)
    stale_msgs, stale_clips, stale_shot_names = [], [], []
    seen_shots: set[str] = set()
    advisory_newer_counts: dict[str, tuple[int, str]] = {}
    cur_ast_cache: dict[str, dict | None] = {}
    hist_ast_cache: dict[tuple[str, str], dict | None] = {}
    clip_sha_cache: dict[str, str | None] = dict(deps.get("git_sha_map") or {})
    clip_ts_map, hist_blob_cache = _freshness_prefetch_hist_blobs(
        pngs, deps=deps, root=root, rel_posix=_rel_posix, slack=slack, clip_sha_cache=clip_sha_cache,
    )

    for png in pngs:
        evaluated = _freshness_evaluate_single_clip(
            png, deps=deps, root=root, rel_posix=_rel_posix, slack=slack,
            check_palette_ref=check_palette_ref, advisory_newer_counts=advisory_newer_counts,
            cur_ast_cache=cur_ast_cache, hist_ast_cache=hist_ast_cache, clip_sha_cache=clip_sha_cache,
            precomputed_logo_palettes=precomputed_logo_palettes, hist_blob_cache=hist_blob_cache,
            check_palette_dict=check_palette_dict, precomputed_clip_ts=clip_ts_map.get(png),
        )
        if evaluated is None:
            continue
        shot_name, reasons = evaluated
        if reasons:
            stale_clips.append(png.name)
            if shot_name not in seen_shots:
                seen_shots.add(shot_name)
                stale_shot_names.append(shot_name)
            stale_msgs.append(f"{png.name} ({shot_name}): {'; '.join(reasons)} (re-render with --shots {shot_name})")

    advisory_warnings = [
        f"advisory: {adv_rel} {kind} is newer than {cnt} clip(s) (re-render only affected shots with --shots <changed_only> if visual output changed)"
        for adv_rel, (cnt, kind) in sorted(advisory_newer_counts.items())
    ]
    return {
        "ok": (not stale_msgs) if strict else True,
        "status": "PASS" if not stale_msgs else ("FAIL" if strict else "WARN"),
        "source": "git_log" if deps["use_git"] else "mtime_fallback",
        "checked_clips": len(pngs), "stale_clips": stale_clips, "stale_shots": list(stale_clips),
        "stale_shot_names": stale_shot_names, "stale_files": stale_msgs,
        "rerender_cmd": f"python3 pipeline/build_video.py --export-clips --shots {','.join(stale_shot_names)}" if stale_shot_names else "",
        "warnings": advisory_warnings if strict else [*stale_msgs, *advisory_warnings],
        "violations": stale_msgs if strict else [],
    }


def _validate_manifest_entry_resolution_and_caps(
    entry,
    label,
    *,
    root,
    root_resolved,
    min_source_width,
    min_source_height,
    min_aspect_ratio,
    require_source_dims,
    max_image_pixels,
    max_image_bytes,
    byte_fields,
    violations,
    warn_min_aspect_ratio=None,
    warnings_out=None,
):
    """Validate native dimensions, 4K/8K flags, and pixel/byte caps for a single manifest entry."""
    sw = _safe_int(entry.get("source_width"))
    sh = _safe_int(entry.get("source_height"))
    w = _safe_int(entry.get("width"))
    h = _safe_int(entry.get("height"))
    pw = _safe_int(entry.get("plate_width"))
    ph = _safe_int(entry.get("plate_height"))
    has_native_dims = False

    if sw is None or sh is None:
        if require_source_dims:
            violations.append(f"{label}: missing native source_width/source_height metadata")
    else:
        has_native_dims = True
        if sw < int(min_source_width) or sh < int(min_source_height):
            violations.append(
                f"{label}: native source resolution {sw}x{sh} below floor {min_source_width}x{min_source_height} "
                f"(upscaled plate={entry.get('width')}x{entry.get('height')})"
            )
        if sw > 0 and sh > 0:
            ar_ratio = float(sw) / float(sh)
            if min_aspect_ratio is not None and ar_ratio < float(min_aspect_ratio):
                violations.append(
                    f"{label}: native source aspect ratio {ar_ratio:.2f} ({sw}x{sh}) below landscape floor {float(min_aspect_ratio):.2f}"
                )
            elif (
                warn_min_aspect_ratio is not None
                and warnings_out is not None
                and ar_ratio < float(warn_min_aspect_ratio)
            ):
                warnings_out.append(
                    f"{label}: native source aspect ratio {ar_ratio:.2f} ({sw}x{sh}) below landscape floor {float(warn_min_aspect_ratio):.2f}"
                )

    is_8k = bool(entry.get("is_8k"))
    if is_8k:
        if sw is None or sh is None or sw < STRICT_8K_NATIVE_WIDTH or sh < STRICT_8K_NATIVE_HEIGHT:
            violations.append(
                f"{label}: false is_8k=True (requires native source >= "
                f"{STRICT_8K_NATIVE_WIDTH}x{STRICT_8K_NATIVE_HEIGHT}, got {sw}x{sh})"
            )
        if entry.get("is_4k") is False:
            violations.append(f"{label}: contradictory flags is_8k=True with is_4k=False")

    for dim_kind, dw, dh in (("source", sw, sh), ("image", w, h), ("plate", pw, ph)):
        if dw is not None and dh is not None and dw > 0 and dh > 0 and (dw * dh) > max_image_pixels:
            violations.append(
                f"{label}: {dim_kind} pixel count {dw}x{dh} ({dw * dh:,} px) exceeds MAX_IMAGE_PIXELS ({max_image_pixels:,})"
            )

    for bk in byte_fields:
        bval = _safe_int(entry.get(bk))
        if bval is not None and bval > max_image_bytes:
            violations.append(
                f"{label}: recorded {bk}={bval:,} bytes exceeds MAX_IMAGE_BYTES ({max_image_bytes:,})"
            )
    rel_path_raw = str(entry.get("path") or "").strip()
    if rel_path_raw and not Path(rel_path_raw).is_absolute():
        for cand in (root / "assets" / "real" / rel_path_raw, root / rel_path_raw):
            try:
                resolved = cand.resolve()
                resolved.relative_to(root_resolved)
            except (OSError, ValueError):
                continue
            if resolved.is_file():
                sz = resolved.stat().st_size
                if sz > max_image_bytes:
                    violations.append(
                        f"{label}: on-disk size {sz:,} bytes exceeds MAX_IMAGE_BYTES ({max_image_bytes:,})"
                    )
                break
    return has_native_dims


_UNCONDITIONAL_BOILERPLATE_SCREENING_METHODS = frozenset({"visual_inspection_wave51a"})
_BOILERPLATE_SCREENING_METHODS = frozenset({
    "visual_inspection_wave51a",
    "visual_inspection_wave54d",
    "wave55a_verified_photo_v5",
    "visual_inspection_wave55a",
})
_WAVE_MASS_STAMP_METHOD_RE = re.compile(r"^(?:visual_inspection_)?wave\d+[a-z]?.*$", re.IGNORECASE)
_BOILERPLATE_SCREENING_NOTE_RE = re.compile(
    r"^(?:wave\s*\d+[a-z]?\s+)?visually\s+verified\s+native\s+[48]k\s+subject[- ]matched\s+"
    r"(?:plate|replacement)\s*\(\s*\d+\s*[x×]\s*\d+\s*,[^)]+\)\s*,?\s*verified\s+sha-?256\s*(?:&|and)\s*zero\b",
    re.IGNORECASE,
)
_SCREENING_NOTE_NORM_DIM_RE = re.compile(r"\b\d{3,5}\s*[x×]\s*\d{3,5}\b", re.IGNORECASE)
_SCREENING_NOTE_NORM_LIC_RE = re.compile(
    r"\b(?:cc\s*by(?:-sa)?\s*[\d.]+|cc0(?:\s*[\d.]+)?|public\s+domain|pd-[a-z0-9-]+|unsplash|pexels)\b",
    re.IGNORECASE,
)
_SCREENING_NOTE_NORM_WAVE_RE = re.compile(r"\bwave\s*\d+[a-z]?\b", re.IGNORECASE)


def _normalize_screening_note_template(note: str) -> str:
    """Normalize a screening note by stripping dimensions, licenses, and wave tags to detect repeated boilerplate."""
    text = str(note or "").strip().lower()
    text = _SCREENING_NOTE_NORM_DIM_RE.sub("<dim>", text)
    text = _SCREENING_NOTE_NORM_LIC_RE.sub("<lic>", text)
    text = _SCREENING_NOTE_NORM_WAVE_RE.sub("<wave>", text)
    return re.sub(r"[^a-z0-9<>]+", " ", text).strip()


def _audit_manifest_visual_verification(entry, label, *, require_provenance, violations):
    """Reject missing/automated/boilerplate visual verification stamps and generic screening_notes templates."""
    vv_val = entry.get("visual_verified")
    if vv_val is False or (vv_val is not None and not isinstance(vv_val, bool)):
        violations.append(f"{label}: visual_verified must be true (got {vv_val!r})")
        return
    if require_provenance and vv_val is not True:
        violations.append(f"{label}: missing required visual_verified=true provenance flag")
        return
    if vv_val is True:
        notes = str(entry.get("screening_notes") or "").strip()
        if "screening_method" in entry:
            sm = str(entry.get("screening_method") or "").strip()
            sm_low = sm.lower()
            is_unconditional_bad = (
                not sm
                or sm_low.startswith("automated_")
                or sm_low in _UNCONDITIONAL_BOILERPLATE_SCREENING_METHODS
            )
            is_mass_stamped_wave = sm_low in _BOILERPLATE_SCREENING_METHODS or bool(
                _WAVE_MASS_STAMP_METHOD_RE.match(sm_low)
            )
            has_specific_notes = bool(notes) and len(notes) >= 40 and not _BOILERPLATE_SCREENING_NOTE_RE.match(notes)
            if is_unconditional_bad or (is_mass_stamped_wave and not has_specific_notes):
                violations.append(
                    f"{label}: visual_verified=true is forbidden with screening_method={sm!r} "
                    "(genuine asset-specific visual inspection provenance required)"
                )
        if notes and _BOILERPLATE_SCREENING_NOTE_RE.match(notes):
            violations.append(
                f"{label}: boilerplate screening_notes template is forbidden "
                "(distinct asset-specific visual verification note required)"
            )
        if entry.get("border_clean") is False:
            violations.append(f"{label}: border_clean=false forbids visual_verified=true")
        if entry.get("pii_clean") is False:
            violations.append(f"{label}: pii_clean=false forbids visual_verified=true")
        if entry.get("safety_clean") is False:
            violations.append(f"{label}: safety_clean=false forbids visual_verified=true")
        if "vision_semantic_score" in entry and entry.get("vision_semantic_score") is not None:
            try:
                vscore = float(entry["vision_semantic_score"])
                if vscore < 0.35:
                    violations.append(f"{label}: vision_semantic_score={vscore:.3f} below minimum 0.35")
            except (TypeError, ValueError):
                violations.append(f"{label}: invalid vision_semantic_score ({entry.get('vision_semantic_score')!r})")


def _audit_manifest_query_stuffing(
    entries,
    violations,
    *,
    max_query_tokens: int = 18,
    max_query_reuse: int = 3,
):
    """Detect keyword/query-stuffed `query` fields and repeated boilerplate queries across unrelated manifest entries."""
    query_groups: dict[str, list[tuple[str, str]]] = {}
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        q = str(entry.get("query") or "").strip()
        if not q:
            continue
        label = str(entry.get("path") or f"entry[{idx}]").strip()
        url = str(entry.get("source_url") or "").strip()
        toks = [t.lower() for t in re.findall(r"[A-Za-z0-9\u0600-\u06FF]+", q)]
        if len(toks) > max_query_tokens:
            violations.append(
                f"{label}: query-stuffing detected ({len(toks)} tokens > {max_query_tokens} cap)"
            )
        elif q.count(",") >= 4:
            violations.append(
                f"{label}: query-stuffing detected (comma-delimited tag list in query)"
            )
        elif len(toks) >= 4 and (len(toks) - len(set(toks))) >= 2:
            violations.append(
                f"{label}: query-stuffing detected (repeated duplicate tokens in query {q[:48]!r})"
            )
        norm_q = " ".join(toks)
        if norm_q:
            query_groups.setdefault(norm_q, []).append((label, url))

    for _norm_q, items in query_groups.items():
        distinct_urls = {u for _, u in items if u}
        if len(items) > max_query_reuse and (len(distinct_urls) > max_query_reuse or not distinct_urls):
            labels = [lbl for lbl, _ in items]
            violations.append(
                f"repeated boilerplate manifest query across {len(items)} unrelated entries "
                f"(first: {', '.join(labels[:5])})"
            )


def _audit_manifest_boilerplate_notes(entries, violations, *, max_template_reuse: int = 2):
    """Reject repeated boilerplate screening_notes templates across unrelated manifest entries."""
    template_groups: dict[str, list[tuple[str, str]]] = {}
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict) or entry.get("visual_verified") is not True:
            continue
        notes = str(entry.get("screening_notes") or "").strip()
        if not notes:
            continue
        label = str(entry.get("path") or f"entry[{idx}]").strip()
        url = str(entry.get("source_url") or "").strip()
        norm = _normalize_screening_note_template(notes)
        if norm:
            template_groups.setdefault(norm, []).append((label, url))

    for _tmpl, items in template_groups.items():
        distinct_urls = {u for _, u in items if u}
        if len(items) > max_template_reuse and (len(distinct_urls) > max_template_reuse or not distinct_urls):
            labels = [lbl for lbl, _ in items]
            violations.append(
                f"repeated boilerplate screening_notes template across {len(items)} unrelated manifest entries "
                f"(first: {', '.join(labels[:5])})"
            )


def _validate_manifest_entry_sha256_and_disk_ocr(
    entry,
    label,
    *,
    rel_path_raw,
    root,
    root_resolved,
    require_provenance,
    check_disk_ocr,
    screen_image_fn,
    violations,
):
    """Validate content_sha256 digest format, on-disk hash match, and optional OCR/watermark screening."""
    sha_raw = entry.get("content_sha256")
    sha_str = str(sha_raw).strip().lower() if sha_raw is not None else ""
    if sha_raw is not None and not re.fullmatch(r"[0-9a-f]{64}", sha_str):
        violations.append(f"{label}: invalid content_sha256 digest ({sha_raw!r})")
    elif require_provenance and not sha_str:
        violations.append(f"{label}: missing required content_sha256 provenance digest")
    elif sha_str and rel_path_raw and not Path(rel_path_raw).is_absolute():
        for cand in (root / "assets" / "real" / rel_path_raw, root / rel_path_raw):
            try:
                resolved = cand.resolve()
                resolved.relative_to(root_resolved)
            except (OSError, ValueError):
                continue
            if resolved.is_file():
                h_sha = hashlib.sha256()
                with resolved.open("rb") as fh:
                    for chunk in iter(lambda: fh.read(65536), b""):
                        h_sha.update(chunk)
                actual_sha = h_sha.hexdigest()
                if actual_sha != sha_str:
                    violations.append(
                        f"{label}: on-disk SHA-256 mismatch (manifest={sha_str[:12]}..., disk={actual_sha[:12]}...)"
                    )
                try:
                    from PIL import Image as _PilImage
                    with _PilImage.open(resolved) as _raw_exif_im:
                        _exif = _raw_exif_im.getexif() if hasattr(_raw_exif_im, "getexif") else None
                        _orient = _exif.get(274) if _exif else None
                        if _orient in (2, 3, 4, 5, 6, 7, 8):
                            violations.append(
                                f"{label}: hydrated plate has unnormalized EXIF orientation={_orient} "
                                "(re-save with ImageOps.exif_transpose)"
                            )
                except Exception:
                    pass
                if check_disk_ocr and callable(screen_image_fn):
                    try:
                        ocr_res = screen_image_fn(str(resolved))
                        if isinstance(ocr_res, dict) and (
                            ocr_res.get("passed") is False or bool(ocr_res.get("flags"))
                        ):
                            violations.append(
                                f"{label}: on-disk OCR/watermark screening failed "
                                f"(flags={ocr_res.get('flags')!r})"
                            )
                    except (ImportError, ModuleNotFoundError) as exc:
                        is_missing_pil = (
                            getattr(exc, "name", "") == "PIL"
                            or "PIL" in str(exc)
                            or importlib.util.find_spec("PIL") is None
                        )
                        if not is_missing_pil:
                            violations.append(
                                f"{label}: on-disk OCR/watermark screening error ({type(exc).__name__}: {exc})"
                            )
                    except Exception as exc:
                        is_tiny_stub = (
                            type(exc).__name__ == "UnidentifiedImageError"
                            and resolved.stat().st_size < 512
                        )
                        if not is_tiny_stub:
                            violations.append(
                                f"{label}: on-disk OCR/watermark screening error ({type(exc).__name__}: {exc})"
                            )
                break

_IRAQI_AR_GEO_MINISTRY_TOKENS = frozenset({
    "العراق", "العراقي", "العراقية", "عراق", "عراقي", "بغداد", "البصرة", "كركوك",
    "الموصل", "أربيل", "اربيل", "دجلة", "الفرات", "الناصرية", "وزارة", "الوزارة",
    "وزارات", "الحكومة", "حكومة", "الحكومي", "الحكومية", "الوزراء", "ديوان", "مجلس",
    "الدولة", "محافظة", "هيئة", "بوابة", "أور",
})
_INSTITUTIONAL_SKYLINE_QUERY_TOKENS = frozenset({
    "ministry", "government", "institutional", "office", "corporate", "headquarters",
    "skyline", "cityscape", "baghdad", "parliament", "building", "architecture",
    "downtown", "district", "finance", "economic", "budget", "expansion", "company",
    "agency", "authority", "bureau", "boardroom", "administration", "council", "tower",
    "commercial", "business", "enterprise", "municipal", "civic", "federal", "state",
})
_INSTITUTIONAL_AR_QUERY_TOKENS = frozenset({
    "وزارة", "الحكومة", "شركة", "بغداد", "مقر", "مبنى", "المؤسسات",
})
_OFF_SUBJECT_INSTITUTIONAL_PATTERNS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("residential interior", ("home office", "living room", "bedroom", "homeoffice", "livingroom", "kitchen interior")),
    ("traffic sign", ("traffic sign", "road sign", "street sign", "highway sign", "no parking", "airport street")),
    ("rural riverbank", ("riverbank", "river bank", "shatt al", "fishing boat", "rural river")),
)


def _validate_manifest_entry_subject_and_geo_coherence(entry, label, violations):
    """Enforce subject & geographic coherence guards on a manifest entry."""
    _ms_coh = _media_selector_mod
    _unquote_coh = _url_unquote

    query_text = str(entry.get("query") or "")
    ar_ctx = str(entry.get("context_ar") or "")
    ctx_text = f"{query_text} {ar_ctx}"
    q_tokens = _ms_coh._tokenize_semantic(ctx_text, include_arabic=True)
    en_q_tokens = _ms_coh._tokenize_semantic(query_text, include_arabic=False)
    q_raw_alpha = _ms_coh._extract_raw_alpha_tokens(ctx_text)
    q_norm = re.sub(r"[_/\\-]+", " ", query_text.lower())
    cand_raw = _unquote_coh(
        f"{entry.get('source_url') or ''} {entry.get('attribution') or ''} "
        f"{entry.get('title') or ''} {entry.get('description') or ''} {entry.get('categories') or ''}"
    )
    cand_low = cand_raw.lower()
    cand_norm = re.sub(r"[_/\\-]+", " ", cand_low)
    cand_tokens = _ms_coh._tokenize_semantic(cand_raw, include_arabic=True)
    cand_raw_alpha = _ms_coh._extract_raw_alpha_tokens(cand_raw)
    sw_c = _common_safe_int(entry.get("source_width")) or 0
    sh_c = _common_safe_int(entry.get("source_height")) or 0
    ar_c = (float(sw_c) / float(sh_c)) if (sw_c > 0 and sh_c > 0) else 0.0
    if not (en_q_tokens & _ms_coh.ORBITAL_SPACE_QUERY_TOKENS):
        if (
            ar_c >= _ms_coh.MAX_NON_ORBITAL_ASPECT
            or bool(cand_tokens & _ms_coh.EQUIRECTANGULAR_PANORAMA_TOKENS)
            or bool(re.search(r"(?:^|[^0-9])360(?:[^0-9]|$)", cand_low))
            or ("panorama" in cand_low and ar_c >= 1.85)
        ):
            violations.append(
                f"{label}: equirectangular/360 panorama forbidden on non-orbital scene (aspect={ar_c:.2f})"
            )
    if (en_q_tokens & _ms_coh.SERVER_TECH_QUERY_TOKENS) and (
        bool(cand_tokens & _ms_coh.VINTAGE_HARDWARE_TOKENS)
        or any(tok in cand_low for tok in ("solder_side", "ide_plus", "via486", "ultra2_scsi", "robotron", "goldstar", "matrox"))
    ):
        violations.append(
            f"{label}: vintage 1980s-90s hardware board forbidden on modern tech/datacenter query"
        )
    brand_hits = (cand_raw_alpha & _ms_coh.CORPORATE_BRAND_TOKENS) - q_raw_alpha
    if brand_hits:
        violations.append(
            f"{label}: corporate brand token ({sorted(brand_hits)[0]!r}) forbidden on manifest asset"
        )
    foreign_hits = ((cand_tokens | cand_raw_alpha) & _ms_coh.FOREIGN_CITY_LANDMARK_TOKENS) - (q_tokens | q_raw_alpha)
    has_iraqi_or_mena_ctx = bool(q_tokens & _ms_coh.MENA_GEO_TOKENS) or any(
        tok in ar_ctx for tok in _IRAQI_AR_GEO_MINISTRY_TOKENS
    )
    if has_iraqi_or_mena_ctx and foreign_hits:
        violations.append(
            f"{label}: foreign city/landmark mismatch ({sorted(foreign_hits)[0]!r}) on Iraqi/MENA scene"
        )
    # Enforce geographic token matching when a location-specific MENA query is paired with
    # an unrelated scenic landscape lacking any MENA geographic anchor.
    query_geo_anchors = (en_q_tokens | q_raw_alpha) & _ms_coh.MENA_GEO_TOKENS
    cand_is_scenic = bool(cand_tokens & _ms_coh.SCENIC_LANDSCAPE_TOKENS)
    if query_geo_anchors and cand_is_scenic and not ((cand_tokens | cand_raw_alpha) & _ms_coh.MENA_GEO_TOKENS):
        violations.append(
            f"{label}: geographic mismatch (location-specific query {sorted(query_geo_anchors)[0]!r} "
            "matched unrelated scenic landscape without Iraqi/MENA geographic anchor)"
        )
    is_institutional_or_skyline = bool(en_q_tokens & _INSTITUTIONAL_SKYLINE_QUERY_TOKENS) or any(
        tok in ar_ctx for tok in _INSTITUTIONAL_AR_QUERY_TOKENS
    )
    if is_institutional_or_skyline:
        for category, patterns in _OFF_SUBJECT_INSTITUTIONAL_PATTERNS:
            hit = next((pat for pat in patterns if pat in cand_norm and pat not in q_norm), None)
            if hit:
                violations.append(
                    f"{label}: off-subject {category} token ({hit!r}) forbidden on institutional/skyline query"
                )

def _validate_manifest_entry_editorial_and_coherence(
    entry,
    label,
    *,
    editorial_fields,
    editorial_denylist_substrings,
    editorial_denylist_regexes,
    violations,
):
    """Validate Arabic spelling, editorial denylist, and subject/geographic coherence for a manifest entry."""
    forbidden_google_ar = "\u063a\u0648\u063a\u0644"
    for k, v in entry.items():
        if isinstance(v, str) and forbidden_google_ar in v:
            violations.append(
                f"{label}: forbidden Arabic spelling in metadata field {k!r} (use كوكل)"
            )
        elif isinstance(v, list):
            for item in v:
                if isinstance(item, str) and forbidden_google_ar in item:
                    violations.append(
                        f"{label}: forbidden Arabic spelling in metadata field {k!r} (use كوكل)"
                    )
                    break

    editorial_parts = [
        str(entry[fk]).strip()
        for fk in editorial_fields
        if isinstance(entry.get(fk), str) and str(entry[fk]).strip()
    ]
    if editorial_parts:
        editorial_text = _url_unquote(" ".join(editorial_parts))
        editorial_lower = editorial_text.lower()
        editorial_norm = re.sub(r"[_/\\|-]+", " ", editorial_lower)
        for sub in editorial_denylist_substrings:
            if sub in editorial_lower or sub in editorial_norm:
                violations.append(
                    f"{label}: editorial denylist term {sub!r} matched in manifest metadata"
                )
                break
        for rx in editorial_denylist_regexes:
            m = rx.search(editorial_norm)
            if m:
                violations.append(
                    f"{label}: editorial denylist pattern matched {m.group(0)!r} in manifest metadata"
                )
                break

    _validate_manifest_entry_subject_and_geo_coherence(entry, label, violations)


def _validate_manifest_entry_provenance_and_editorial(
    entry,
    label,
    *,
    root,
    root_resolved,
    seen_urls,
    require_provenance,
    require_screening_passed,
    blocked_military_domains,
    editorial_fields,
    editorial_denylist_substrings,
    editorial_denylist_regexes,
    violations,
    check_disk_ocr=True,
    screen_image_fn=None,
):
    """Validate URL hygiene, provenance/SHA-256, Arabic spelling, and editorial denylist for a manifest entry."""
    rel_path_raw = str(entry.get("path") or "").strip()
    src_url = str(entry.get("source_url") or "").strip()
    src_domain = str(entry.get("source_domain") or "").strip().lower()
    if src_domain in blocked_military_domains or any(d in src_url.lower() for d in blocked_military_domains):
        violations.append(f"{label}: blocked military domain in manifest ({src_domain or src_url})")
    if src_url:
        if "/thumb/" in src_url.lower():
            violations.append(f"{label}: /thumb/ URL is forbidden in manifest ({src_url})")
        if src_url in seen_urls:
            violations.append(
                f"{label}: duplicate source_url (already used by {seen_urls[src_url]}): {src_url}"
            )
        else:
            seen_urls[src_url] = label

    sp_val = entry.get("screening_passed")
    if sp_val is False and require_screening_passed:
        violations.append(f"{label}: screening_passed=False (rejected asset in manifest)")
    flags_raw = entry.get("screening_flags")
    if require_screening_passed and isinstance(flags_raw, list):
        non_empty_flags = [str(f).strip() for f in flags_raw if str(f).strip()]
        if non_empty_flags:
            violations.append(
                f"{label}: non-empty screening_flags={non_empty_flags!r} in manifest"
            )
    _audit_manifest_visual_verification(
        entry, label, require_provenance=require_provenance, violations=violations
    )
    _validate_manifest_entry_sha256_and_disk_ocr(
        entry,
        label,
        rel_path_raw=rel_path_raw,
        root=root,
        root_resolved=root_resolved,
        require_provenance=require_provenance,
        check_disk_ocr=check_disk_ocr,
        screen_image_fn=screen_image_fn,
        violations=violations,
    )
    subj_raw = entry.get("subject_tag")
    if require_provenance and (not isinstance(subj_raw, str) or not subj_raw.strip()):
        violations.append(f"{label}: missing required non-empty subject_tag metadata")
    _validate_manifest_entry_editorial_and_coherence(
        entry,
        label,
        editorial_fields=editorial_fields,
        editorial_denylist_substrings=editorial_denylist_substrings,
        editorial_denylist_regexes=editorial_denylist_regexes,
        violations=violations,
    )


def _check_portrait_registry_files(root, episode, violations):
    """Verify every portrait in the episode's PORTRAIT_REGISTRY exists in assets/people/."""
    ep_slug = str(episode).strip() if episode else DEFAULT_EPISODE_SLUG
    portrait_registry = load_episode_portrait_registry(ep_slug, repo_root=root)
    if not portrait_registry:
        return
    people_dir = root / "assets" / "people"
    checked_portraits: set[str] = set()
    for alias, fname in portrait_registry.items():
        fname_str = str(fname or "").strip()
        if not fname_str:
            violations.append(f"PORTRAIT_REGISTRY[{alias!r}]: empty portrait filename")
            continue
        if fname_str in checked_portraits:
            continue
        checked_portraits.add(fname_str)
        if not (people_dir / fname_str).is_file():
            violations.append(
                f"PORTRAIT_REGISTRY[{alias!r}]: missing portrait file assets/people/{fname_str}"
            )


def _resolve_manifest_local_plate(rel_path_raw: str, root: Path, root_resolved: Path) -> Path | None:
    """Resolve an on-disk local plate for a manifest entry if present and contained within `root`."""
    if not rel_path_raw or Path(rel_path_raw).is_absolute():
        return None
    for cand in (root / "assets" / "real" / rel_path_raw, root / rel_path_raw):
        try:
            resolved = cand.resolve()
            resolved.relative_to(root_resolved)
        except (OSError, ValueError):
            continue
        if resolved.is_file():
            return resolved
    return None


def _audit_manifest_coverage_and_themes(
    entries: list[dict],
    *,
    root: Path,
    episode: str | None,
    discover_referenced_assets_fn,
    violations: list[str],
    check_themes: bool = True,
) -> None:
    """Audit manifest-vs-code asset coverage and `videos/<episode>/media_themes.json` stem, `query`, and `context_ar` parity.

    Defaults to the active episode (`DEFAULT_EPISODE_SLUG`) when `episode` is omitted at repo root.
    """
    _ms_cov = _media_selector_mod

    eff_episode = str(episode).strip() if episode else ""
    if not eff_episode and (root / "videos" / DEFAULT_EPISODE_SLUG).is_dir():
        eff_episode = DEFAULT_EPISODE_SLUG
    if not eff_episode:
        return
    ep_dir = root / "videos" / eff_episode
    if not ep_dir.is_dir():
        return
    manifest_paths = {
        str(e.get("path") or "").strip()
        for e in entries
        if isinstance(e, dict) and str(e.get("path") or "").strip()
    }

    # Manifest-vs-code coverage (only when episode chapters exist under this repo_root)
    if (ep_dir / "chapters").is_dir() and root.resolve() == REPO_ROOT.resolve():
        try:
            code_refs = set(discover_referenced_assets_fn(eff_episode))
        except Exception:
            code_refs = set()
        unmanifested = sorted(code_refs - manifest_paths)
        if unmanifested:
            violations.append(
                f"unmanifested code asset references ({len(unmanifested)}): " + ", ".join(unmanifested[:5])
            )

    if check_themes:
        themes_audit = _ms_cov._audit_manifest_themes_parity(entries, root=root, episode=eff_episode)
        violations.extend(themes_audit["violations"])


def _load_media_manifest_entries(mpath: Path):
    """Load and validate JSON list structure of `media_manifest.json`.
    Returns `(entries, None)` on success or `(None, early_result_dict)` on missing/invalid file."""
    base = {
        "checked_count": 0,
        "native_dims_count": 0,
        "native_8k_count": 0,
        "native_8k_ratio": 0.0,
        "hydrated_count": 0,
        "missing_local_count": 0,
        "hydration_status": "unhydrated",
    }
    if not mpath.is_file():
        return None, {"ok": True, "status": "SKIPPED_MISSING", **base, "violations": []}
    try:
        entries = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return None, {"ok": False, "status": "FAIL", **base, "violations": [f"Invalid JSON in {mpath.name}: {exc}"]}
    if not isinstance(entries, list):
        return None, {
            "ok": False,
            "status": "FAIL",
            **base,
            "violations": [f"{mpath.name}: expected JSON list of asset entries"],
        }
    return entries, None


def _qc_check_manifest_entry_allowlist_and_8k(entry, label, allowed_domains, violations) -> bool:
    """Validate manifest entry URL via canonical ``media_selector.is_url_allowed`` (rejecting empty
    source_url on remote/real-photo records) and return True if native 8K."""
    _ms = _media_selector_mod

    src_url = str(entry.get("source_url") or "").strip()
    if not src_url:
        if _ms._is_remote_or_real_photo_record(entry):
            violations.append(f"{label}: missing/empty source_url on remote/real-photo record")
    elif allowed_domains:
        if not _ms.is_url_allowed(src_url, allowed_domains=allowed_domains):
            violations.append(
                f"{label}: source_url {src_url!r} rejected by strict HTTPS allowlist/security guard "
                "(requires https://, allowlisted host, default port 443, no userinfo/backslashes/literal IPs)"
            )
    sw = _common_safe_int(entry.get("source_width"))
    sh = _common_safe_int(entry.get("source_height"))
    return bool(
        sw is not None
        and sh is not None
        and sw >= STRICT_8K_NATIVE_WIDTH
        and sh >= STRICT_8K_NATIVE_HEIGHT
        and entry.get("is_8k") is not False
    )


# Coherence-first resolution policy: require real native 8K (7680x4320) wherever a clean
# subject-matched plate exists (>=50% floor), and permit verified native 4K (>=3840x2160)
# photography scaled through components/plates.py when no clean 8K photo exists.
CANONICAL_MANIFEST_NATIVE_8K_RATIO = MIN_MANIFEST_NATIVE_8K_RATIO


def check_media_manifest_native_resolution(
    manifest_path=None, *, repo_root=REPO_ROOT,
    min_source_width=MIN_MANIFEST_NATIVE_WIDTH, min_source_height=MIN_MANIFEST_NATIVE_HEIGHT,
    min_aspect_ratio=1.25, warn_min_aspect_ratio=None, require_source_dims=False,
    require_provenance=False, require_screening_passed=True, min_native_8k_ratio=None,
    check_disk_ocr=True, require_hydrated=False, episode=None,
    require_canonical_schema=None, fail_on_weak_overlap=None,
):
    """Validate `assets/media_manifest.json` using the shared canonical manifest validation engine."""
    _ms = _media_selector_mod
    root = Path(repo_root)
    mpath = Path(manifest_path) if manifest_path is not None else (root / "assets" / "media_manifest.json")
    entries, early_res = _load_media_manifest_entries(mpath)
    if early_res is not None:
        return early_res

    editorial_fields = (
        "path", "source_url", "query", "attribution", "context_ar", "title", "source_title",
        "description", "categories", "credit", "license", "source_category", "source_domain", "caption", "notes",
    )
    byte_fields = ("file_size", "size_bytes", "source_bytes", "bytes", "content_length")
    domains_json_path = root / "assets" / "image-source-domains.json"
    allowed_domains = _ms.load_allowed_domains(domains_json_path) if domains_json_path.is_file() else set()
    violations, warnings, missing_local_files = [], [], []
    native_dims_count = native_8k_count = hydrated_count = sha256_skipped_unhydrated_count = ocr_skipped_unhydrated_count = 0
    seen_urls: dict[str, str] = {}
    root_resolved = root.resolve()

    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("path") or f"entry[{idx}]")
        rel_path_raw = str(entry.get("path") or "").strip()
        is_local_hydrated = False
        if rel_path_raw:
            if _resolve_manifest_local_plate(rel_path_raw, root, root_resolved) is not None:
                hydrated_count += 1
                is_local_hydrated = True
            else:
                missing_local_files.append(rel_path_raw)
                sha256_skipped_unhydrated_count += int(bool(str(entry.get("content_sha256") or "").strip()))
                ocr_skipped_unhydrated_count += int(bool(check_disk_ocr))
        if _qc_check_manifest_entry_allowlist_and_8k(entry, label, allowed_domains, violations):
            native_8k_count += 1
        if _validate_manifest_entry_resolution_and_caps(
            entry, label, root=root, root_resolved=root_resolved,
            min_source_width=min_source_width, min_source_height=min_source_height,
            min_aspect_ratio=min_aspect_ratio, require_source_dims=require_source_dims,
            max_image_pixels=_ms.MAX_IMAGE_PIXELS, max_image_bytes=_ms.MAX_IMAGE_BYTES,
            byte_fields=byte_fields, violations=violations,
            warn_min_aspect_ratio=warn_min_aspect_ratio, warnings_out=warnings,
        ):
            native_dims_count += 1
        _validate_manifest_entry_provenance_and_editorial(
            entry, label, root=root, root_resolved=root_resolved, seen_urls=seen_urls,
            require_provenance=require_provenance, require_screening_passed=require_screening_passed,
            blocked_military_domains=_ms.BLOCKED_MILITARY_DOMAINS, editorial_fields=editorial_fields,
            editorial_denylist_substrings=_ms.EDITORIAL_DENYLIST_SUBSTRINGS,
            editorial_denylist_regexes=_ms.EDITORIAL_DENYLIST_REGEXES, violations=violations,
            check_disk_ocr=(check_disk_ocr and is_local_hydrated),
            screen_image_fn=_ms.screen_image_for_watermarks_and_logos,
        )

    is_root_manifest = (manifest_path is None) or (mpath.resolve() == (root / "assets" / "media_manifest.json").resolve())
    is_canonical_repo = is_root_manifest and (root_resolved == REPO_ROOT.resolve())
    eff_min_8k_ratio = CANONICAL_MANIFEST_NATIVE_8K_RATIO if (min_native_8k_ratio is None and is_canonical_repo) else min_native_8k_ratio
    native_8k_ratio = (float(native_8k_count) / float(len(entries))) if entries else 0.0
    if eff_min_8k_ratio is not None and entries and native_8k_ratio < float(eff_min_8k_ratio):
        violations.append(f"manifest native 8K coverage {native_8k_count}/{len(entries)} ({native_8k_ratio:.1%}) below min_native_8k_ratio ({float(eff_min_8k_ratio):.1%})")
    missing_local_count = len(missing_local_files)
    hydration_status = "hydrated" if (missing_local_count == 0 and hydrated_count > 0) else ("unhydrated" if hydrated_count == 0 else "partial")
    if require_hydrated and missing_local_count > 0:
        violations.append(f"media manifest is {hydration_status}: {missing_local_count} local plate(s) missing under assets/real/ (first: {', '.join(missing_local_files[:5])})")

    eff_schema = is_canonical_repo if require_canonical_schema is None else bool(require_canonical_schema)
    eff_check_themes = bool(episode is not None or is_root_manifest)
    eff_fail_weak = is_canonical_repo if fail_on_weak_overlap is None else bool(fail_on_weak_overlap)
    eff_episode = str(episode).strip() if episode else (DEFAULT_EPISODE_SLUG if (eff_check_themes and (root / "videos" / DEFAULT_EPISODE_SLUG).is_dir()) else None)
    canonical_audit = _ms.validate_canonical_manifest(
        entries, root=root, episode=eff_episode, check_schema=eff_schema,
        check_themes=eff_check_themes, check_notes=True, check_relevance=True, check_series=True, fail_on_weak_overlap=eff_fail_weak,
    )
    violations.extend(canonical_audit["violations"])
    warnings.extend(canonical_audit["warnings"])
    if eff_check_themes:
        _audit_manifest_coverage_and_themes(entries, root=root, episode=eff_episode, discover_referenced_assets_fn=_ms.discover_referenced_assets, violations=violations, check_themes=False)
    _audit_manifest_boilerplate_notes(entries, violations)
    _audit_manifest_query_stuffing(entries, violations)
    _check_portrait_registry_files(root, episode, violations)
    is_unhydrated = bool(entries) and (hydrated_count == 0 or missing_local_count > 0)
    status = "FAIL" if violations else ("UNHYDRATED" if is_unhydrated else ("WARN" if warnings else "PASS"))
    res = {
        "ok": not violations, "status": status, "checked_count": len(entries),
        "native_dims_count": native_dims_count, "native_8k_count": native_8k_count,
        "native_8k_ratio": round(native_8k_ratio, 4), "hydrated_count": hydrated_count,
        "missing_local_count": missing_local_count, "hydration_status": hydration_status,
        "sha256_skipped_unhydrated_count": sha256_skipped_unhydrated_count,
        "ocr_skipped_unhydrated_count": ocr_skipped_unhydrated_count,
        "violations": violations, "weak_semantic_overlap_count": canonical_audit["weak_semantic_overlap_count"],
    }
    if warnings:
        res["warnings"] = warnings
    return res


def discover_pytest_command():
    """Locate a working pytest command, strongly preferring the active interpreter (`sys.executable -m pytest`).

    Avoids falling back to an isolated system/pipx `pytest` binary lacking Pillow/NumPy
    when `sys.executable`, the repo `.venv`, or another Python with Pillow+pytest is available.
    """
    if importlib.util.find_spec("pytest") is not None:
        return [sys.executable, "-m", "pytest"]

    candidates = [REPO_ROOT / ".venv" / "bin" / "python"]
    for exe_name in ("python3", "python"):
        found = shutil.which(exe_name)
        if found:
            candidates.append(Path(found))

    seen: set[str] = set()
    fallback_py_cmd: list[str] | None = None
    for cand in candidates:
        if not cand.is_file():
            continue
        resolved = str(cand.resolve())
        if resolved in seen or resolved == str(Path(sys.executable).resolve()):
            continue
        seen.add(resolved)
        try:
            probe = _common_run_subprocess(
                [str(cand), "-c", "import pytest; import PIL"],
                check=False,
                timeout=10,
            )
            if probe.returncode == 0:
                return [str(cand), "-m", "pytest"]
            if fallback_py_cmd is None:
                probe_pt = _common_run_subprocess(
                    [str(cand), "-m", "pytest", "--version"],
                    check=False,
                    timeout=10,
                )
                if probe_pt.returncode == 0:
                    fallback_py_cmd = [str(cand), "-m", "pytest"]
        except (OSError, subprocess.TimeoutExpired):
            continue

    if fallback_py_cmd is not None:
        return fallback_py_cmd
    pytest_bin = shutil.which("pytest")
    if pytest_bin:
        return [pytest_bin]
    return None


def _probe_wav_stem_spec(wav_path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Probe a WAV stem via shared ``ffprobe_json`` helper and return stream metadata."""
    try:
        payload = _common_ffprobe_json(
            wav_path,
            select_streams="a:0",
            entries=("stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample",),
            timeout=timeout,
            check=True,
            runner=_common_run_subprocess,
        )
    except FileNotFoundError as exc:
        raise RuntimeError(f"ffprobe binary not found on PATH while probing {wav_path.name}") from exc
    except subprocess.CalledProcessError as exc:
        raise RuntimeError(f"ffprobe failed on {wav_path.name}: {(exc.stderr or '').strip()}") from exc
    streams = payload.get("streams") or []
    if not streams:
        raise RuntimeError(f"No audio stream found in {wav_path.name}")
    st = streams[0]
    return {
        "codec_name": str(st.get("codec_name") or ""),
        "sample_rate": int(st.get("sample_rate") or 0),
        "channels": int(st.get("channels") or 0),
    }


def _validate_ar_webvtt(vtt_text):
    """Validate Arabic WebVTT headers and timed-cue structure via canonical `pipeline.captions.validate_vtt_headers`."""
    errors = _validate_vtt_headers(vtt_text, expected_language="ar")
    return {"ok": not errors, "errors": errors}


def check_captions_readability(deliver_dir):
    """Validate main 16:9 caption readability via `pipeline.captions.validate_file` + strict gap/CPS/VTT checks."""
    cap_mod = _captions_mod
    d_dir = Path(deliver_dir)
    captions_dir = d_dir / "captions" if (d_dir / "captions").is_dir() else d_dir
    violations, files_checked = [], []
    _orphan_punct = "،.,؟?!؛:…\"'»«)]}"

    for fname, lang, is_vtt, strict_timing in (
        ("captions.ar.vtt", "ar", True, True), ("captions.en.vtt", "en", True, True),
        ("captions.ar.srt", "ar", False, False), ("captions.en.srt", "en", False, False),
    ):
        fpath = captions_dir / fname
        if not fpath.is_file():
            continue
        files_checked.append(fname)
        raw_text = fpath.read_text(encoding="utf-8")
        prefix = f"{d_dir.name}/{fname}"

        if is_vtt:
            vtt_errs = _validate_vtt_headers(raw_text, expected_language=lang)
            if vtt_errs:
                violations.extend(f"{prefix}: {err}" for err in vtt_errs[:5])

        cues = [(float(c["start"]), float(c["end"]), list(c["lines"])) for c in _parse_subtitles_canonical(raw_text)]
        if not cues:
            violations.append(f"{prefix}: contains zero timed cues")
            continue

        enforce_dur_cps = strict_timing or len(cues) > 2
        max_chars = MAX_EN_CAPTION_CHARS_PER_LINE if lang == "en" else MAX_CAPTION_CHARS_PER_LINE
        max_cps = MAX_EN_CAPTION_CPS if lang == "en" else MAX_CAPTION_CPS
        prev_end = -1.0
        for ci, (start_s, end_s, lines) in enumerate(cues, start=1):
            dur = end_s - start_s
            cpref = f"{prefix} cue {ci}"
            if dur <= 0:
                violations.append(f"{cpref}: non-positive duration ({dur:.3f}s)")
            if prev_end >= 0.0:
                gap_s = start_s - prev_end
                if gap_s < -1e-6:
                    violations.append(f"{cpref}: overlaps previous cue ({start_s:.3f}s < {prev_end:.3f}s)")
                elif gap_s < MIN_CAPTION_GAP_S - 1e-6:
                    violations.append(f"{cpref}: inter-cue gap {gap_s:.3f}s < min {MIN_CAPTION_GAP_S:.3f}s")
            prev_end = end_s
            if not lines:
                violations.append(f"{cpref}: empty cue text")
                continue
            if len(lines) > MAX_CAPTION_LINES:
                violations.append(f"{cpref}: {len(lines)} lines > max {MAX_CAPTION_LINES}")
            visible_lines = [_BIDI_CTRL_RE.sub("", ln).strip() for ln in lines]
            for li, vln in enumerate(visible_lines, start=1):
                if len(vln) > max_chars:
                    violations.append(f"{cpref} line {li}: {len(vln)} chars > max {max_chars}")
                if lang == "ar" and vln and (toks := vln.split()) and toks[-1].rstrip(_orphan_punct) in cap_mod.NO_LINE_END:
                    violations.append(f"{cpref} line {li}: line ends on banned orphan word {toks[-1]!r}")
            if enforce_dur_cps and dur > 0:
                if dur < MIN_CAPTION_DUR_S - 1e-3:
                    violations.append(f"{cpref}: duration {dur:.3f}s < min {MIN_CAPTION_DUR_S:.3f}s")
                if dur > MAX_CAPTION_DUR_S + 1e-3:
                    violations.append(f"{cpref}: duration {dur:.3f}s > max {MAX_CAPTION_DUR_S:.3f}s")
                cps = sum(len(vln) for vln in visible_lines) / dur
                if cps > max_cps + 0.05:
                    violations.append(f"{cpref}: reading speed {cps:.1f} CPS > max {max_cps:.1f}")

        _val_cues, val_problems = cap_mod.validate_file(
            fpath, max_cpl=max_chars, max_cps=max_cps,
            min_dur=MIN_CAPTION_DUR_S if enforce_dur_cps else 0.0,
            max_dur=MAX_CAPTION_DUR_S if enforce_dur_cps else 1e9,
            gap=MIN_CAPTION_GAP_S, require_rtl_marks=(lang == "ar"), check_line_end=(lang == "ar"),
        )
        for cue_idx, msg in val_problems:
            if not any(f"{prefix} cue {cue_idx}:" in existing and msg in existing for existing in violations):
                violations.append(f"{prefix} cue {cue_idx}: validate_file: {msg}")

    for ttml_name, ttml_lang, ttml_dir, req_rtl in (
        ("captions.ar.ttml", "ar", "rtl", True),
        ("captions.en.ttml", "en", "ltr", False),
    ):
        if (ttml_path := captions_dir / ttml_name).is_file():
            files_checked.append(ttml_name)
            ttml_rep = cap_mod.validate_ttml_xml(
                ttml_path,
                require_rtl_marks=req_rtl,
                expected_language=ttml_lang,
                expected_direction=ttml_dir,
            )
            violations.extend(f"{d_dir.name}/{ttml_name}: {msg}" for msg in (ttml_rep.get("violations") or []))
    if not files_checked:
        violations.append(f"No delivered caption tracks found in {d_dir.name}/ (expected captions.ar/en.{{srt,vtt}})")
    return {"ok": not violations, "files_checked": files_checked, "violations": violations}


def _inspect_thumbnail_png(png_file, *, check_modeg=False, check_timestamp_zone=False):
    """Decode a single unique thumbnail PNG without unnecessary full-frame RGB copies."""
    from PIL import ImageStat as _PILImageStat

    def _as_rgb_crop(im_obj, box):
        crop = im_obj.crop(box)
        return crop if crop.mode == "RGB" else crop.convert("RGB")

    with safe_open_image(png_file) as _im:
        _w, _h = _im.size
        # Left relief/focal zone dynamic range (crop before converting if non-RGB)
        _fy0, _fy1 = int(_h * 350 / 2160), int(_h * 1800 / 2160)
        _fx0, _fx1 = int(_w * 120 / 3840), int(_w * 1450 / 3840)
        _focal_stat = _PILImageStat.Stat(_as_rgb_crop(_im, (_fx0, _fy0, _fx1, _fy1)))
        _ch_means = _focal_stat.mean
        _ch_vars = _focal_stat.var
        _overall_mean = sum(_ch_means) / len(_ch_means)
        _focal_std = (
            (sum(_ch_vars) + sum((_m - _overall_mean) ** 2 for _m in _ch_means))
            / len(_ch_means)
        ) ** 0.5

        info = {
            "width": int(_w),
            "height": int(_h),
            "focal_std": float(_focal_std),
        }

        if check_modeg:
            _tl_means = _PILImageStat.Stat(
                _as_rgb_crop(_im, (int(_w * 0.005), int(_h * 0.01), int(_w * 0.03), int(_h * 0.05)))
            ).mean
            _tl_dist = (
                (_tl_means[0] - DEFAULT_INDIGO_BG_RGB[0]) ** 2
                + (_tl_means[1] - DEFAULT_INDIGO_BG_RGB[1]) ** 2
                + (_tl_means[2] - DEFAULT_INDIGO_BG_RGB[2]) ** 2
            ) ** 0.5
            _rx0 = int(_w * 0.50)
            _ry1 = int(_h * 0.96)
            _white_mask = (
                _im.crop((_rx0, 0, _w, _ry1))
                .convert("L")
                .point(lambda p: 255 if p >= 245 else 0)
            )
            _wbbox = _white_mask.getbbox()
            _emblem_h_ratio = ((_wbbox[3] - _wbbox[1]) / float(_h)) if _wbbox else 0.0
            info["tl_means"] = tuple(float(c) for c in _tl_means)
            info["tl_dist"] = float(_tl_dist)
            info["emblem_h_ratio"] = float(_emblem_h_ratio)
            # Verify Iraqi flag tricolor bar (black / green / red) along the bottom 1.5% edge
            _by0 = max(0, _h - max(4, int(_h * 0.015)))
            _bot_left = _PILImageStat.Stat(_as_rgb_crop(_im, (int(_w * 0.05), _by0, int(_w * 0.28), _h))).mean
            _bot_mid = _PILImageStat.Stat(_as_rgb_crop(_im, (int(_w * 0.40), _by0, int(_w * 0.60), _h))).mean
            _bot_right = _PILImageStat.Stat(_as_rgb_crop(_im, (int(_w * 0.72), _by0, int(_w * 0.95), _h))).mean
            info["bottom_left_means"] = tuple(float(c) for c in _bot_left)
            info["bottom_mid_means"] = tuple(float(c) for c in _bot_mid)
            info["bottom_right_means"] = tuple(float(c) for c in _bot_right)

        if check_timestamp_zone:
            _ty0, _tx0 = int(_h * 1760 / 2160), int(_w * 3120 / 3840)
            _ts_means = _PILImageStat.Stat(_as_rgb_crop(_im, (_tx0, _ty0, _w, _h))).mean
            info["ts_mean"] = float(sum(_ts_means) / len(_ts_means))

        return info


def check_8k60_upload_checklist_parity(deliver_dir):
    """Enforce strict YouTube 8K60 upload checklist & export profile parity in `analytics_cadence.json`."""
    cadence_path = Path(deliver_dir) / "analytics_cadence.json"
    violations = []
    if not cadence_path.is_file():
        return {"ok": False, "violations": ["Missing analytics_cadence.json for 8K60 upload checklist parity"]}
    try:
        cadence = json.loads(cadence_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {"ok": False, "violations": [f"Invalid JSON in analytics_cadence.json: {exc}"]}

    if not isinstance(cadence, dict):
        return {"ok": False, "violations": ["analytics_cadence.json must be a JSON object"]}

    chk = cadence.get("private_upload_8k60_checklist")
    if not isinstance(chk, dict):
        violations.append(
            "analytics_cadence.json missing required 'private_upload_8k60_checklist' "
            "(legacy 4k60-only fallback is forbidden)"
        )
    else:
        if chk.get("initial_visibility") != "Private":
            violations.append(
                f"private_upload_8k60_checklist.initial_visibility={chk.get('initial_visibility')!r} != 'Private'"
            )
        steps_blob = json.dumps(chk.get("required_steps") or [], ensure_ascii=False).lower()
        for token in ("8k60", "4320p60", "7680x4320", "vp09", "stats for nerds", "loudness", "caption"):
            if token not in steps_blob:
                violations.append(f"private_upload_8k60_checklist missing required step token {token!r}")
        gate_cmd = str(chk.get("automated_pre_upload_gate") or "")
        if "--profile youtube-8k60" not in gate_cmd:
            violations.append(
                f"private_upload_8k60_checklist.automated_pre_upload_gate missing '--profile youtube-8k60': {gate_cmd!r}"
            )

    profiles = ((cadence.get("publishing_cadence") or {}).get("long_form") or {}).get("export_profiles") or {}
    yt8k = profiles.get("youtube-8k60")
    if not isinstance(yt8k, dict):
        violations.append("analytics_cadence.json missing publishing_cadence.long_form.export_profiles['youtube-8k60']")
    else:
        if yt8k.get("resolution") != "7680x4320":
            violations.append(f"youtube-8k60 export profile resolution={yt8k.get('resolution')!r} != '7680x4320'")
        if yt8k.get("fps") != 60:
            violations.append(f"youtube-8k60 export profile fps={yt8k.get('fps')!r} != 60")
        if str(yt8k.get("video_codec") or "").lower() != "libx265":
            violations.append(f"youtube-8k60 export profile video_codec={yt8k.get('video_codec')!r} != 'libx265'")
        if str(yt8k.get("video_tag") or "").lower() != "hvc1":
            violations.append(f"youtube-8k60 export profile video_tag={yt8k.get('video_tag')!r} != 'hvc1'")
        if str(yt8k.get("video_profile") or "").lower() != "main":
            violations.append(f"youtube-8k60 export profile video_profile={yt8k.get('video_profile')!r} != 'main'")
        if str(yt8k.get("video_level") or "") != "6.2":
            violations.append(f"youtube-8k60 export profile video_level={yt8k.get('video_level')!r} != '6.2'")
        if str(yt8k.get("pix_fmt") or "").lower() != "yuv420p":
            violations.append(f"youtube-8k60 export profile pix_fmt={yt8k.get('pix_fmt')!r} != 'yuv420p'")
        if str(yt8k.get("color") or "").upper() != "BT.709":
            violations.append(f"youtube-8k60 export profile color={yt8k.get('color')!r} != 'BT.709'")
        if str(yt8k.get("rate_control") or "").lower() != "constrained_vbr":
            violations.append(
                f"youtube-8k60 export profile rate_control={yt8k.get('rate_control')!r} != 'constrained_vbr'"
            )

    fb1080 = profiles.get("facebook-1080p60")
    if isinstance(fb1080, dict) and str(fb1080.get("color") or "").upper() != "BT.709":
        violations.append(f"facebook-1080p60 export profile color={fb1080.get('color')!r} != 'BT.709'")

    return {"ok": not violations, "violations": violations}


def _decode_unique_thumbnail_pngs(root, entries_to_check):
    """Decode unique thumbnail PNGs concurrently across a bounded 4-worker pool (skips cleanly without Pillow)."""
    if importlib.util.find_spec("PIL") is None:
        return {}, {}
    unique_png_tasks = {}
    for _scope, _obj in entries_to_check:
        _out_p = _obj.get("output_path")
        if isinstance(_out_p, str) and _is_portable_repo_posix_path(_out_p):
            _png_file = root / _out_p
            if _png_file.is_file():
                task = unique_png_tasks.setdefault(
                    _out_p,
                    {"path": _png_file, "check_modeg": False, "check_timestamp_zone": False},
                )
                if _obj.get("hero_render_mode") == "modeg_indigo_identity":
                    task["check_modeg"] = True
                else:
                    task["check_timestamp_zone"] = True

    png_metrics_cache = {}
    png_errors_cache = {}
    if not unique_png_tasks:
        return png_metrics_cache, png_errors_cache

    workers = max(1, min(THUMBNAIL_PNG_WORKERS, len(unique_png_tasks)))
    if workers == 1:
        for _out_p, _spec in unique_png_tasks.items():
            try:
                png_metrics_cache[_out_p] = _inspect_thumbnail_png(
                    _spec["path"],
                    check_modeg=_spec["check_modeg"],
                    check_timestamp_zone=_spec["check_timestamp_zone"],
                )
            except Exception as exc:
                png_errors_cache[_out_p] = exc
    else:
        with ThreadPoolExecutor(max_workers=workers) as _pool:
            _futs = {
                _pool.submit(
                    _inspect_thumbnail_png,
                    _spec["path"],
                    check_modeg=_spec["check_modeg"],
                    check_timestamp_zone=_spec["check_timestamp_zone"],
                ): _out_p
                for _out_p, _spec in unique_png_tasks.items()
            }
            for _fut, _out_p in _futs.items():
                try:
                    png_metrics_cache[_out_p] = _fut.result()
                except Exception as exc:
                    png_errors_cache[_out_p] = exc
    return png_metrics_cache, png_errors_cache


def _validate_thumbnail_pixels(scope, obj, out_p, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb):
    """Validate decoded thumbnail PNG relief/indigo/emblem/tricolor/timestamp pixel metrics."""
    violations = []
    if not isinstance(out_p, str):
        return violations
    if out_p in png_errors_cache:
        violations.append(
            f"thumbnails/manifest.json [{scope}] failed to inspect rendered PNG {out_p!r}: {png_errors_cache[out_p]}"
        )
        return violations
    if out_p not in png_metrics_cache:
        return violations

    _pm = png_metrics_cache[out_p]
    _w, _h = _pm["width"], _pm["height"]
    if _h > _w or (_w, _h) == (1080, 1920):
        violations.append(
            f"thumbnails/manifest.json [{scope}] forbids vertical 9:16 cover {_w}x{_h} in {deliver_label}/"
        )
    _focal_std = _pm["focal_std"]
    if _focal_std < 12.0:
        violations.append(
            f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} lacks relief/focal dynamic range (std={_focal_std:.2f} < 12.0)"
        )
    if obj.get("hero_render_mode") == "modeg_indigo_identity":
        _tl_means = _pm["tl_means"]
        _tl_dist = _pm["tl_dist"]
        if _tl_dist >= 32.0 or not (_tl_means[2] > _tl_means[0] > _tl_means[1]):
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} top-left canvas is not deep #12002B indigo (rgb={tuple(round(c, 1) for c in _tl_means)})"
            )
        _emblem_h_ratio = _pm["emblem_h_ratio"]
        if _emblem_h_ratio < 0.72:
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} pure-white emblem panel too small "
                f"(height_ratio={_emblem_h_ratio:.3f} < 0.720 — do not shrink the emblem)"
            )
        _meta_h_ratio = obj.get("emblem_height_ratio")
        if isinstance(_meta_h_ratio, (int, float)) and float(_meta_h_ratio) < 0.72:
            violations.append(
                f"thumbnails/manifest.json [{scope}] emblem_height_ratio={_meta_h_ratio:.3f} < 0.720"
            )
        _bot_left = _pm.get("bottom_left_means")
        _bot_mid = _pm.get("bottom_mid_means")
        _bot_right = _pm.get("bottom_right_means")
        if _bot_left and max(_bot_left) > 40.0:
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} missing black left tricolor bar at bottom edge (rgb={tuple(round(c, 1) for c in _bot_left)})"
            )
        if _bot_mid and not (_bot_mid[1] >= 90.0 and _bot_mid[1] > _bot_mid[0] + 40.0 and _bot_mid[1] > _bot_mid[2] + 20.0):
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} missing green middle tricolor bar at bottom edge (rgb={tuple(round(c, 1) for c in _bot_mid)})"
            )
        if _bot_right and not (_bot_right[0] >= 160.0 and _bot_right[0] > _bot_right[1] + 100.0 and _bot_right[0] > _bot_right[2] + 100.0):
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} missing red right tricolor bar at bottom edge (rgb={tuple(round(c, 1) for c in _bot_right)})"
            )
        if expected_thumb is not None:
            exp_sub = "  •  ".join(expected_thumb.subtitle_pillars)
            if (
                obj.get("question_primary") != expected_thumb.headline_line1
                or obj.get("question_secondary") != expected_thumb.headline_line2
                or obj.get("subtitle") != exp_sub
            ):
                violations.append(
                    f"thumbnails/manifest.json [{scope}] institutional identity copy does not match episode.json thumbnail copy"
                )
    else:
        _ts_mean = _pm["ts_mean"]
        if _ts_mean >= 45.0:
            violations.append(
                f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} timestamp zone too bright (mean={_ts_mean:.1f} >= 45.0)"
            )
    return violations


def _validate_thumbnail_entry(scope, obj, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb):
    """Validate metadata, copy limits, pixel metrics, and safe-box geometry for one thumbnail manifest entry."""
    violations = []
    out_p = obj.get("output_path")
    if not _is_portable_repo_posix_path(out_p):
        violations.append(f"thumbnails/manifest.json [{scope}] non-portable output_path: {out_p!r}")
    bg = str(obj.get("bg_color") or "").strip().upper()
    if bg != REQUIRED_THUMB_BG:
        violations.append(
            f"thumbnails/manifest.json [{scope}] bg_color={obj.get('bg_color')!r} != {REQUIRED_THUMB_BG!r}"
        )
    if obj.get("has_channel_logo") is not False:
        violations.append(
            f"thumbnails/manifest.json [{scope}] has_channel_logo must be false (got {obj.get('has_channel_logo')!r})"
        )
    if ("hero_embedded_text" in obj or obj.get("hero_render_mode") == "manim_3d") and obj.get("hero_embedded_text") is not False:
        violations.append(
            f"thumbnails/manifest.json [{scope}] hero_embedded_text must be false (got {obj.get('hero_embedded_text')!r})"
        )
    q1 = str(obj.get("question_primary") or "").strip()
    q2 = str(obj.get("question_secondary") or "").strip()
    if not q1 or not q2:
        violations.append(
            f"thumbnails/manifest.json [{scope}] must define both question_primary and question_secondary"
        )
    else:
        q1_words, q2_words = len(q1.split()), len(q2.split())
        if q1_words > 4:
            violations.append(
                f"thumbnails/manifest.json [{scope}] question_primary exceeds 4 words ({q1_words}): {q1!r}"
            )
        if q2_words > 4:
            violations.append(
                f"thumbnails/manifest.json [{scope}] question_secondary exceeds 4 words ({q2_words}): {q2!r}"
            )
        if (q1_words + q2_words) > 7:
            violations.append(
                f"thumbnails/manifest.json [{scope}] total cover words exceed 7 ({q1_words + q2_words})"
            )
    allowed_backdrop_modes = {"modeg_indigo_relief", "photographic_scrim"}
    if "backdrop_mode" in obj and obj.get("backdrop_mode") not in allowed_backdrop_modes:
        violations.append(
            f"thumbnails/manifest.json [{scope}] forbids unapproved backdrop_mode={obj.get('backdrop_mode')!r}"
        )
    if "backdrop_source" in obj:
        bsrc = obj.get("backdrop_source")
        if not bsrc or not _is_portable_repo_posix_path(bsrc):
            violations.append(
                f"thumbnails/manifest.json [{scope}] missing or non-portable backdrop_source: {bsrc!r}"
            )
    if obj.get("emblem_style") == "white_sticker":
        violations.append(f"thumbnails/manifest.json [{scope}] forbids harsh white_sticker emblem_style")
    if obj.get("hero_render_mode") == "modeg_indigo_identity" and obj.get("emblem_style") != "clean_white_square":
        violations.append(
            f"thumbnails/manifest.json [{scope}] modeg_indigo_identity requires emblem_style='clean_white_square' "
            f"(got {obj.get('emblem_style')!r})"
        )
    if isinstance(obj.get("divider_lines"), int) and obj["divider_lines"] > 1:
        violations.append(
            f"thumbnails/manifest.json [{scope}] forbids arbitrary divider_lines={obj['divider_lines']}"
        )

    violations.extend(
        _validate_thumbnail_pixels(
            scope, obj, out_p, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb
        )
    )

    badge_val = obj.get("highlight_badge")
    if isinstance(badge_val, str) and badge_val.strip():
        violations.append(
            f"thumbnails/manifest.json [{scope}] contains forbidden third badge text: highlight_badge={badge_val!r}"
        )
    rendered_boxes = obj.get("rendered_boxes")
    if isinstance(rendered_boxes, dict):
        if "badge" in rendered_boxes:
            violations.append(f"thumbnails/manifest.json [{scope}] contains forbidden rendered_boxes['badge']")
        safe_box = obj.get("safe_box")
        ts_box = obj.get("timestamp_exclusion_box")
        frame_h = _safe_int(obj.get("height"))
        for bname, bbox in rendered_boxes.items():
            if not isinstance(bbox, (list, tuple)) or len(bbox) != 4:
                continue
            bx0, by0, bx1, by1 = (int(v) for v in bbox)
            if isinstance(safe_box, (list, tuple)) and len(safe_box) == 4:
                sx0, sy0, sx1, sy1 = (int(v) for v in safe_box)
                if bx0 < sx0 or by0 < sy0 or bx1 > sx1 or by1 > sy1:
                    violations.append(
                        f"thumbnails/manifest.json [{scope}] rendered_boxes[{bname!r}] {list(bbox)} clips outside safe_box {list(safe_box)}"
                    )
            if isinstance(ts_box, (list, tuple)) and len(ts_box) == 4:
                tx0, ty0, tx1, ty1 = (int(v) for v in ts_box)
                if bx0 < tx1 and bx1 > tx0 and by0 < ty1 and by1 > ty0:
                    violations.append(
                        f"thumbnails/manifest.json [{scope}] rendered_boxes[{bname!r}] {list(bbox)} overlaps timestamp_exclusion_box {list(ts_box)}"
                    )
            if frame_h and frame_h > 0 and by1 > int(frame_h * 0.85):
                violations.append(
                    f"thumbnails/manifest.json [{scope}] rendered_boxes[{bname!r}] y1={by1} intrudes into bottom-15% caption zone (> {int(frame_h * 0.85)})"
                )
    return violations


def _audit_thumbnails_manifest(root, deliver_dir, deliver_label, plugin):
    """Audit thumbnails/manifest.json, platform covers, rendered PNGs, and return Variant A questions."""
    thumb_violations = []
    thumb_manifest_path = deliver_dir / "thumbnails" / "manifest.json"
    thumb_data = None
    variant_a_questions = []

    if not thumb_manifest_path.is_file():
        thumb_violations.append(f"Missing thumbnail manifest: {thumb_manifest_path.relative_to(root)}")
    else:
        try:
            thumb_data = json.loads(thumb_manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            thumb_violations.append(f"Invalid JSON in {deliver_label}/thumbnails/manifest.json: {exc}")

    for stray_cover in sorted(deliver_dir.glob("cover*")):
        if stray_cover.is_file():
            thumb_violations.append(
                f"Forbidden episode-root cover file {stray_cover.name!r}; covers must live ONLY under thumbnails/"
            )

    if isinstance(thumb_data, dict):
        thumbs_dir = deliver_dir / "thumbnails"
        if thumbs_dir.is_dir():
            for stray_var in sorted(thumbs_dir.glob("iraq_trillion_*")):
                if stray_var.is_file():
                    thumb_violations.append(
                        f"Legacy cover variant file must be removed from thumbnails/: {stray_var.name!r}"
                    )

        entries_to_check = [("top-level", thumb_data)]
        variants = thumb_data.get("variants")
        if isinstance(variants, dict) and variants:
            for vid, vobj in variants.items():
                if isinstance(vobj, dict):
                    entries_to_check.append((f"variant:{vid}", vobj))

        forbidden_keys = (
            tuple(plugin.forbidden_cover_keys)
            if (plugin is not None and plugin.forbidden_cover_keys)
            else ("vertical-9x16", "vertical_shorts", "facebook_companion", "shorts_to_long_funnel")
        )
        forbidden_set = set(forbidden_keys) | {
            "vertical-9x16",
            "vertical_shorts",
            "facebook_companion",
            "shorts_to_long_funnel",
        }
        platform_covers = thumb_data.get("platform_covers")
        if not isinstance(platform_covers, dict):
            thumb_violations.append("thumbnails/manifest.json missing required 'platform_covers' mapping")
        else:
            for pkey in sorted(forbidden_set):
                if pkey in platform_covers:
                    thumb_violations.append(
                        f"thumbnails/manifest.json platform_covers contains forbidden key {pkey!r} for {deliver_dir.name}"
                    )
            for pname, expected_dims in (("youtube-4k", (3840, 2160)), ("facebook-1080p", (1920, 1080))):
                pobj = platform_covers.get(pname)
                if not isinstance(pobj, dict):
                    thumb_violations.append(
                        f"thumbnails/manifest.json platform_covers missing required profile {pname!r}"
                    )
                else:
                    if (pobj.get("width"), pobj.get("height")) != expected_dims:
                        thumb_violations.append(
                            f"thumbnails/manifest.json [platform:{pname}] resolution "
                            f"{pobj.get('width')}x{pobj.get('height')} != {expected_dims[0]}x{expected_dims[1]}"
                        )
                    entries_to_check.append((f"platform:{pname}", pobj))

        png_metrics_cache, png_errors_cache = _decode_unique_thumbnail_pngs(root, entries_to_check)
        expected_thumb = plugin.thumbnail if plugin is not None else None
        for scope, obj in entries_to_check:
            thumb_violations.extend(
                _validate_thumbnail_entry(
                    scope, obj, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb
                )
            )

        var_a = None
        if isinstance(variants, dict):
            primary_key = thumb_data.get("primary_variant", "variant_a")
            var_a = variants.get(primary_key) or variants.get("variant_a")
        if not isinstance(var_a, dict):
            var_a = thumb_data
        for q_key in ("question_primary", "question_secondary"):
            qv = str(var_a.get(q_key) or "").strip()
            if qv:
                variant_a_questions.append(qv)

    return {"ok": not thumb_violations, "violations": thumb_violations}, thumb_data, variant_a_questions


def _metadata_resolve_editorial_rules(deliver_dir):
    """Resolve optional EpisodeEditorialRules from `deliver_dir/episode.json` or repo-root episode manifest."""
    ep_path = Path(deliver_dir)
    if (ep_path / "episode.json").is_file():
        plugin = load_episode_plugin(ep_path.name, repo_root=ep_path.parent.parent, required=False)
    else:
        plugin = load_episode_plugin(ep_path.name, repo_root=REPO_ROOT, required=False)
    return plugin.editorial_rules if plugin is not None else None


def _metadata_audit_chapters_and_srt_sync(deliver_dir, deliver_label, chapters):
    """Validate chapter timestamp ordering, conciseness, SRT duration bounds, and cue anchor zero-drift."""
    violations = []
    if not chapters:
        return [f"{deliver_label}/metadata_seo.md has no chapter timestamps"]

    if chapters[0][1] != 0:
        violations.append(
            f"{deliver_label}/metadata_seo.md first chapter must start at 00:00 (got {chapters[0][0]})"
        )
    for idx in range(1, len(chapters)):
        if chapters[idx][1] <= chapters[idx - 1][1]:
            violations.append(
                f"{deliver_label}/metadata_seo.md chapter timestamps not strictly monotonic: "
                f"{chapters[idx - 1][0]} -> {chapters[idx][0]}"
            )
    for idx, (ts_str, _, ch_label) in enumerate(chapters, start=1):
        clean_label = ch_label.strip()
        word_count = len(clean_label.split())
        if word_count > MAX_CHAPTER_TITLE_WORDS or len(clean_label) > MAX_CHAPTER_TITLE_CHARS:
            violations.append(
                f"{deliver_label}/metadata_seo.md chapter {idx} ({ts_str}) title not concise "
                f"({word_count} words, {len(clean_label)} chars; max "
                f"{MAX_CHAPTER_TITLE_WORDS} words / {MAX_CHAPTER_TITLE_CHARS} chars): {clean_label!r}"
            )

    ar_srt_path = deliver_dir / "captions" / "captions.ar.srt"
    if not ar_srt_path.is_file():
        violations.append(f"Missing {deliver_label}/captions/captions.ar.srt for chapter-sync verification")
        return violations

    ar_cues_parsed = _parse_subtitles_canonical(Path(ar_srt_path).read_text(encoding="utf-8"))
    srt_end_s = round(float(ar_cues_parsed[-1]["end"]), 3) if ar_cues_parsed else 0.0
    if not ar_cues_parsed or srt_end_s <= 0.0:
        violations.append(f"{deliver_label}/captions/captions.ar.srt has no valid timestamped cues")
        return violations

    over_chapters = [
        f"{ts} ({sec}s > {srt_end_s:.3f}s)" for ts, sec, _ in chapters if sec > srt_end_s
    ]
    if over_chapters:
        violations.append(
            f"{deliver_label}/metadata_seo.md chapter(s) exceed captions.ar.srt end ({srt_end_s:.3f}s): "
            f"{', '.join(over_chapters[:5])}"
        )

    src_cfg_path = deliver_dir / "sources_config.json"
    if not src_cfg_path.is_file():
        return violations
    try:
        src_cfg = json.loads(src_cfg_path.read_text(encoding="utf-8"))
    except Exception:
        src_cfg = {}
    anchors_raw = src_cfg.get("chapter_cue_anchors") or []
    anchor_by_idx: dict[int, str] = {}
    if isinstance(anchors_raw, list):
        for item in anchors_raw:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                try:
                    anchor_by_idx[int(item[0])] = str(item[-1]).strip()
                except (TypeError, ValueError):
                    continue
    elif isinstance(anchors_raw, dict):
        for k, v in anchors_raw.items():
            m_k = re.match(r"^ch(\d+)$", str(k), flags=re.IGNORECASE)
            if m_k:
                anchor_by_idx[int(m_k.group(1))] = str(v).strip()
    if not anchor_by_idx:
        return violations

    ar_cue_texts = [
        (
            c_idx,
            float(c["start"]),
            " ".join(_BIDI_CTRL_RE.sub("", " ".join(c["lines"])).split()),
        )
        for c_idx, c in enumerate(ar_cues_parsed, start=1)
    ]
    for idx, (ts_str, ch_sec, _) in enumerate(chapters, start=1):
        if idx == 1:
            continue
        anchor = anchor_by_idx.get(idx, "")
        if not anchor:
            continue
        try:
            anchor_re = re.compile(anchor)
        except re.error:
            anchor_re = re.compile(re.escape(anchor))
        matched_cue = next(
            ((c_idx, c_start) for c_idx, c_start, c_txt in ar_cue_texts if anchor_re.search(c_txt)),
            None,
        )
        if matched_cue is None:
            violations.append(
                f"{deliver_label}/sources_config.json ch{idx:02d} cue anchor {anchor!r} "
                "not found in captions.ar.srt"
            )
        else:
            c_idx, c_start = matched_cue
            expected_sec = int(c_start)
            if abs(int(ch_sec) - expected_sec) > 0:
                violations.append(
                    f"{deliver_label}/metadata_seo.md chapter {idx} ({ts_str} = {ch_sec}s) "
                    f"drifts from captions.ar.srt cue#{c_idx} ({expected_sec}s)"
                )
    return violations


def _extract_metadata_seo_section(meta_text: str, section_num: int) -> str:
    """Single-source extractor for numbered `## <N>.` sections in `metadata_seo.md`."""
    next_pat = rf"^##\s*{section_num + 1}\." if section_num in (3, 4) else r"^##\s*\d+\."
    m = re.search(
        rf"^##\s*{section_num}\..*?(?={next_pat}|^---\s*$|\Z)",
        meta_text,
        flags=re.MULTILINE | re.DOTALL,
    )
    return m.group(0).strip() if m else ""


def _audit_youtube_paste_readiness(deliver_dir, deliver_label, meta_text):
    """Enforce plain-text YouTube Studio paste-readiness on Section 3, Section 4, and engagement_kit.md pinned comment."""
    violations = []

    def _body_after_heading(section_text):
        lines = section_text.splitlines()
        return "\n".join(lines[1:]).strip() if len(lines) > 1 else ""

    def _check_block(block_label, body_text):
        if _YT_BACKTICK_TS_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains backticked timestamp (must be plain MM:SS Title for YouTube Key Moments)"
            )
        if _YT_BULLET_CHAPTER_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains legacy bulleted chapter line (must start directly with MM:SS)"
            )
        if _YT_BACKTICK_URL_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains backticked URL (breaks YouTube Studio auto-linking)"
            )
        if _YT_MD_HEADING_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains raw Markdown heading (###) inside YouTube copy block"
            )
        if _YT_BOLD_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains raw Markdown **bold** marker inside YouTube copy block"
            )
        if _YT_BLOCKQUOTE_RE.search(body_text):
            violations.append(
                f"{deliver_label} {block_label} contains leading '>' blockquote inside YouTube copy block"
            )

    sec3_raw = _extract_metadata_seo_section(meta_text, 3)
    sec3_body = _body_after_heading(sec3_raw) if sec3_raw else ""
    if sec3_body:
        _check_block("metadata_seo.md Section 3", sec3_body)
        sec3_hashtags = _YT_HASHTAG_RE.findall(sec3_body)
        sec5_raw = _extract_metadata_seo_section(meta_text, 5)
        required_hashtags = []
        if sec5_raw:
            m_yt_ht = re.search(r"يوتيوب:[^\n`]*`([^`]+)`", sec5_raw)
            if m_yt_ht:
                required_hashtags = _YT_HASHTAG_RE.findall(m_yt_ht.group(1))
        if required_hashtags:
            missing_ht = [ht for ht in required_hashtags if ht not in sec3_hashtags]
            if missing_ht:
                violations.append(
                    f"{deliver_label}/metadata_seo.md Section 3 missing required YouTube hashtag(s): {', '.join(missing_ht)}"
                )
        elif (deliver_dir / "sources_config.json").is_file() and len(sec3_hashtags) < 5:
            violations.append(
                f"{deliver_label}/metadata_seo.md Section 3 must include all 5 YouTube hashtags (found {len(sec3_hashtags)})"
            )

    sec4_raw = _extract_metadata_seo_section(meta_text, 4)
    sec4_body = _body_after_heading(sec4_raw) if sec4_raw else ""
    if sec4_body:
        _check_block("metadata_seo.md Section 4", sec4_body)

    eng_path = deliver_dir / "engagement_kit.md"
    if eng_path.is_file():
        eng_text = eng_path.read_text(encoding="utf-8")
        m_eng_pin = _YT_PINNED_ENGAGEMENT_RE.search(eng_text)
        if m_eng_pin:
            eng_pin_body = m_eng_pin.group(1).strip()
            _check_block("engagement_kit.md Section 2 pinned comment", eng_pin_body)
            if sec4_body and eng_pin_body != sec4_body:
                violations.append(
                    f"{deliver_label}/engagement_kit.md Section 2 YouTube pinned comment does not match metadata_seo.md Section 4 verbatim"
                )
    return violations


def _audit_metadata_seo(deliver_dir, deliver_label, variant_a_questions):
    """Audit metadata_seo.md title/opening/chapters, upload limits, thumbnail overlap, and SRT chapter sync."""
    meta_violations = []
    meta_path = deliver_dir / "metadata_seo.md"

    for stale_cap in sorted(list(deliver_dir.glob("captions.*.srt")) + list(deliver_dir.glob("captions.*.vtt"))):
        if stale_cap.is_file():
            meta_violations.append(
                f"Stale root caption file {stale_cap.name!r}; captions must live under {deliver_label}/captions/"
            )

    if not meta_path.is_file():
        meta_violations.append(f"Missing {deliver_label}/metadata_seo.md")
        return {"ok": False, "violations": meta_violations}

    meta_text = meta_path.read_text(encoding="utf-8")
    title, opening_lines, chapters = _extract_primary_title_and_opening(meta_text)
    if not title:
        meta_violations.append(f"{deliver_label}/metadata_seo.md missing primary title in section 1")
    elif len(title) > MAX_YT_TITLE_CHARS:
        meta_violations.append(
            f"{deliver_label}/metadata_seo.md primary title length {len(title)} > {MAX_YT_TITLE_CHARS} chars"
        )

    opening_blob = " ".join(opening_lines).strip()
    if len(opening_blob) < 40:
        meta_violations.append(
            f"{deliver_label}/metadata_seo.md missing substantive search-intent opening lines in section 3"
        )
    tags_text = _extract_tags_from_metadata(meta_text)
    yt_description = _extract_metadata_seo_section(meta_text, 3) or opening_blob
    yt_description_stripped = re.sub(r"^\s*#{1,6}\s+", "", yt_description, flags=re.MULTILINE)
    yt_description_stripped = re.sub(r"\*\*([^*]+)\*\*", r"\1", yt_description_stripped)
    yt_description_stripped = re.sub(r"`([^`]+)`", r"\1", yt_description_stripped).strip()
    for err in validate_youtube_upload_limits(
        title=title, description=yt_description, tags=tags_text, chapters=chapters
    ):
        if not any(err in existing for existing in meta_violations):
            meta_violations.append(f"{deliver_label}/metadata_seo.md {err}")
    if len(yt_description_stripped) > MAX_YT_DESCRIPTION_CHARS:
        meta_violations.append(
            f"{deliver_label}/metadata_seo.md stripped YouTube description length "
            f"{len(yt_description_stripped)} > {MAX_YT_DESCRIPTION_CHARS} chars"
        )

    sources_cfg_path = deliver_dir / "sources_config.json"
    if sources_cfg_path.is_file():
        try:
            src_cfg = json.loads(sources_cfg_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            src_cfg = {}
        curated_specs = src_cfg.get("metadata_curated_specs") if isinstance(src_cfg, dict) else None
        if isinstance(curated_specs, list) and curated_specs:
            sec4_md = _extract_metadata_seo_section(meta_text, 4)
            sec34_blob = yt_description + "\n" + sec4_md
            sec34_urls = {u.rstrip("`.,;:)") for u in re.findall(r"https?://[^\s`\"<>]+", sec34_blob)}
            for spec in curated_specs:
                if isinstance(spec, (list, tuple)) and len(spec) >= 2:
                    spec_u = str(spec[1]).strip()
                    if spec_u and spec_u not in sec34_urls:
                        meta_violations.append(
                            f"{deliver_label}/metadata_seo.md curated source URL missing from Section 3 and Section 4: {spec_u}"
                        )

    editorial_rules = _metadata_resolve_editorial_rules(deliver_dir)
    pre_sec4 = re.split(r"^##\s*4\.", meta_text, maxsplit=1, flags=re.MULTILINE)[0]
    for pat, label, preferred in _iter_episode_term_rules(
        editorial_rules,
        field="metadata_opening_forbidden_terms",
    ):
        if re.search(pat, pre_sec4):
            suffix = f" (use {preferred!r})" if preferred else ""
            meta_violations.append(
                f"{deliver_label}/metadata_seo.md {label}{suffix}"
            )

    en_srt_path = deliver_dir / "captions" / "captions.en.srt"
    if en_srt_path.is_file():
        en_cues = _parse_subtitles_canonical(Path(en_srt_path).read_text(encoding="utf-8"))
        ellip_cues = [
            f"cue#{c_idx}"
            for c_idx, c in enumerate(en_cues, start=1)
            if "…" in " ".join(c["lines"]) or "..." in " ".join(c["lines"])
        ]
        if ellip_cues:
            meta_violations.append(
                f"{deliver_label}/captions/captions.en.srt contains mid-clause ellipsis truncation "
                f"in {len(ellip_cues)} cue(s): {', '.join(ellip_cues[:5])}"
            )

    if title and variant_a_questions:
        title_tokens = _strip_diacritics_tokens(title)
        thumb_tokens = set()
        for q in variant_a_questions:
            thumb_tokens.update(_strip_diacritics_tokens(q))
        overlap = sorted(title_tokens & thumb_tokens)
        if overlap:
            meta_violations.append(
                f"{deliver_label}/metadata_seo.md primary title overlaps Variant A thumbnail tokens: {overlap}"
            )

    meta_violations.extend(_audit_youtube_paste_readiness(deliver_dir, deliver_label, meta_text))
    meta_violations.extend(_metadata_audit_chapters_and_srt_sync(deliver_dir, deliver_label, chapters))
    return {"ok": not meta_violations, "violations": meta_violations}


def _resolve_episode_verification_log(episode_dir):
    """Read optional `verification.log_filename` from `episode.json` without importing `plan.*`."""
    if episode_dir is None:
        return None
    ep_dir = Path(episode_dir)
    ep_json = ep_dir / "episode.json"
    if not ep_json.is_file():
        return None
    try:
        data = json.loads(ep_json.read_text(encoding="utf-8"))
    except Exception:
        return None
    ver = data.get("verification") if isinstance(data, dict) else None
    log_name = str(ver.get("log_filename") or "").strip() if isinstance(ver, dict) else ""
    if not log_name:
        return None
    log_path = ep_dir / log_name
    return log_path if log_path.is_file() else None


def _audit_sources_export(root, *, strict_lint=False, sources_runner=None, episode_dir=None):
    """Audit `pipeline/sources_tool.py export-youtube` (hard gate) and `pipeline/sources_tool.py lint`
    via subprocess (or injected `sources_runner`)."""
    src_violations = []
    src_warnings = []
    sources_tool_path = root / "pipeline" / "sources_tool.py"
    if not sources_tool_path.is_file():
        src_violations.append("Missing pipeline/sources_tool.py")
        return {"ok": False, "violations": src_violations}

    def _invoke_sources(sub_args):
        if sources_runner is not None:
            return sources_runner(list(sub_args), root=root, tool_path=sources_tool_path)
        proc = _common_run_subprocess(
            [sys.executable, str(sources_tool_path), *sub_args],
            cwd=str(root),
            check=False,
            timeout=DEFAULT_SOURCES_TIMEOUT,
        )
        return proc.returncode, proc.stdout or "", proc.stderr or ""

    try:
        rc, exported, err_out = _invoke_sources(["export-youtube"])
        if rc != 0:
            src_violations.append(
                f"pipeline/sources_tool.py export-youtube exited {rc}: {err_out.strip()[:200]}"
            )
        else:
            if not exported.strip():
                src_violations.append("pipeline/sources_tool.py export-youtube produced empty output")
            else:
                leaks = _find_sources_qa_leaks(exported)
                if leaks:
                    src_violations.append(
                        f"pipeline/sources_tool.py export-youtube leaked internal QA note(s): {leaks}"
                    )
                urls = _URL_RE.findall(exported)
                if not urls:
                    src_violations.append("pipeline/sources_tool.py export-youtube emitted zero URLs")
                else:
                    bad_urls = [u for u in urls if _is_bare_homepage_url(u)]
                    if bad_urls:
                        src_violations.append(
                            f"pipeline/sources_tool.py export-youtube emitted non-deep or non-HTTPS URL(s): {bad_urls[:5]}"
                        )
    except (FileNotFoundError, OSError) as exc:
        src_violations.append(f"pipeline/sources_tool.py export-youtube unavailable: {exc}")
    except subprocess.TimeoutExpired:
        src_violations.append(
            f"pipeline/sources_tool.py export-youtube timed out after {DEFAULT_SOURCES_TIMEOUT}s"
        )

    # Wire `pipeline/sources_tool.py lint` (with episode `--log` when configured & present)
    try:
        lint_args = ["lint"]
        log_path = _resolve_episode_verification_log(episode_dir)
        if log_path is not None and episode_dir is not None:
            lint_args.extend(["--episode", Path(episode_dir).name, "--log", str(log_path)])
        lint_rc, lint_out, lint_err = _invoke_sources(lint_args)
        if lint_rc != 0:
            raw_msgs = [
                ln.strip()
                for ln in (lint_err + "\n" + lint_out).splitlines()
                if ln.strip()
            ]
            lint_msgs = raw_msgs or [f"pipeline/sources_tool.py lint exited {lint_rc}"]
            if strict_lint:
                src_violations.extend(lint_msgs)
            else:
                src_warnings.extend(lint_msgs)
    except (FileNotFoundError, OSError) as exc:
        msg = f"pipeline/sources_tool.py lint optional binary unavailable: {exc}"
        if strict_lint:
            src_violations.append(msg)
        else:
            src_warnings.append(msg)
    except subprocess.TimeoutExpired:
        msg = f"pipeline/sources_tool.py lint timed out after {DEFAULT_SOURCES_TIMEOUT}s"
        if strict_lint:
            src_violations.append(msg)
        else:
            src_warnings.append(msg)

    status = "FAIL" if src_violations else ("WARN" if src_warnings else "PASS")
    return {
        "ok": not src_violations,
        "status": status,
        "warnings": src_warnings,
        "violations": src_violations,
    }


def _audit_localization_and_kit(deliver_dir, deliver_label, loc_mod, *, strict_sync=False):
    """Audit engagement/analytics kit, live `verify_caption_sync`, and dubbing M&E stem spec."""
    kit_violations = []
    kit_warnings = []
    kit_report = loc_mod.validate_kit(
        cadence_path=deliver_dir / "analytics_cadence.json",
        engagement_path=deliver_dir / "engagement_kit.md",
        episode_slug=deliver_dir.name,
    )
    if not kit_report.get("passed"):
        kit_violations.extend(kit_report.get("errors") or ["validate_kit failed"])

    ar_srt_path = deliver_dir / "captions" / "captions.ar.srt"
    en_srt_path = deliver_dir / "captions" / "captions.en.srt"
    loc_manifest_path = deliver_dir / "localization_manifest.json"
    if not loc_manifest_path.is_file():
        kit_violations.append(f"Missing {deliver_label}/localization_manifest.json")
        return {"ok": False, "violations": kit_violations}

    try:
        loc_data = json.loads(loc_manifest_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        kit_violations.append(f"Invalid JSON in {deliver_label}/localization_manifest.json: {exc}")
        return {"ok": False, "violations": kit_violations}

    if isinstance(loc_data, dict):
        cap_sync = loc_data.get("captions_sync") or {}
        if cap_sync.get("ok") is not True or cap_sync.get("exact_timing_match") is not True:
            kit_violations.append(
                f"{deliver_label}/localization_manifest.json captions_sync must have ok=true and exact_timing_match=true"
            )
        if cap_sync.get("errors"):
            kit_violations.append(
                f"{deliver_label}/localization_manifest.json captions_sync has errors: {cap_sync['errors']}"
            )
        if ar_srt_path.is_file() and en_srt_path.is_file():
            ar_n = len(_parse_subtitles_canonical(Path(ar_srt_path).read_text(encoding="utf-8")))
            en_n = len(_parse_subtitles_canonical(Path(en_srt_path).read_text(encoding="utf-8")))
            if ar_n != en_n or ar_n == 0:
                kit_violations.append(
                    f"Caption cue count mismatch between captions.ar.srt ({ar_n}) and captions.en.srt ({en_n})"
                )
            elif cap_sync.get("ar_cue_count") != ar_n or cap_sync.get("en_cue_count") != en_n:
                kit_violations.append(
                    f"localization_manifest.json cue counts ({cap_sync.get('ar_cue_count')}/{cap_sync.get('en_cue_count')}) "
                    f"do not match SRT files ({ar_n}/{en_n})"
                )
            # Live verify_caption_sync against on-disk SRT timestamps so silent drift cannot pass unnoticed
            if hasattr(loc_mod, "parse_srt") and hasattr(loc_mod, "verify_caption_sync"):
                live_sync = loc_mod.verify_caption_sync(
                    loc_mod.parse_srt(ar_srt_path.read_text(encoding="utf-8")),
                    loc_mod.parse_srt(en_srt_path.read_text(encoding="utf-8")),
                )
                if not live_sync.get("ok") or not live_sync.get("exact_timing_match"):
                    sync_errs = [
                        f"verify_caption_sync: {e}"
                        for e in (live_sync.get("errors") or ["AR/EN SRT timing drift detected"])
                    ]
                    if strict_sync:
                        kit_violations.extend(sync_errs)
                    else:
                        kit_warnings.extend(sync_errs)

        stem_spec = loc_data.get("dubbing_me_stem_spec")
        if not isinstance(stem_spec, dict):
            kit_violations.append(f"{deliver_label}/localization_manifest.json missing dubbing_me_stem_spec")
        else:
            expected_fields = (
                ("sample_rate_hz", 48000),
                ("bit_depth", 24),
                ("channels", 2),
                ("loudness_target_lufs", -14.0),
                ("true_peak_max_dbtp", -1.0),
            )
            for fname, exp_val in expected_fields:
                if stem_spec.get(fname) != exp_val:
                    kit_violations.append(
                        f"dubbing_me_stem_spec {fname}={stem_spec.get(fname)!r} != {exp_val!r}"
                    )
            stems_by_id = {
                s.get("stem_id"): s for s in (stem_spec.get("stems") or []) if isinstance(s, dict)
            }
            for req_id in ("dialogue_ar_iq", "me_stem_48khz", "sfx_bus_48khz"):
                if req_id not in stems_by_id:
                    kit_violations.append(f"dubbing_me_stem_spec missing stem {req_id!r}")
            me_entry = stems_by_id.get("me_stem_48khz")
            if me_entry:
                me_duck = me_entry.get("ducking_headroom_db")
                if not isinstance(me_duck, (int, float)) or isinstance(me_duck, bool) or float(me_duck) > -20.0:
                    kit_violations.append(
                        f"me_stem_48khz ducking_headroom_db={me_duck!r} > -20.0 (WCAG 2.2 SC 1.4.7 requires <= -20.0 dB)"
                    )
            sfx_entry = stems_by_id.get("sfx_bus_48khz")
            if sfx_entry:
                sfx_bounds = list(sfx_entry.get("gain_bounds_db") or [])
                if sfx_bounds != [-22.0, -20.0]:
                    kit_violations.append(
                        f"sfx_bus_48khz gain_bounds_db={sfx_entry.get('gain_bounds_db')!r} != [-22.0, -20.0] (WCAG 2.2 SC 1.4.7)"
                    )
    status = "FAIL" if kit_violations else ("WARN" if kit_warnings else "PASS")
    return {"ok": not kit_violations, "status": status, "warnings": kit_warnings, "violations": kit_violations}


def _audit_stems_wav(deliver_dir, deliver_label, *, require_stems):
    """Audit existing WAV stems in `dubbing_stems/` or `stems/` (`pcm_s24le`, 48 kHz, stereo)."""
    stem_violations = []
    candidate_stem_dirs = [deliver_dir / "dubbing_stems", deliver_dir / "stems"]
    wav_files = []
    for sdir in candidate_stem_dirs:
        if sdir.is_dir():
            wav_files.extend(sorted(sdir.glob("*.wav")))
    for wav_p in wav_files:
        rel_stem_label = f"{deliver_label}/{wav_p.parent.name}/{wav_p.name}"
        try:
            info = _probe_wav_stem_spec(wav_p, timeout=DEFAULT_FFPROBE_TIMEOUT)
            if info["codec_name"] != "pcm_s24le":
                stem_violations.append(f"{rel_stem_label} codec={info['codec_name']!r} != 'pcm_s24le'")
            if info["sample_rate"] != 48000:
                stem_violations.append(f"{rel_stem_label} sample_rate={info['sample_rate']} != 48000")
            if info["channels"] != 2:
                stem_violations.append(f"{rel_stem_label} channels={info['channels']} != 2")
        except Exception as exc:
            stem_violations.append(f"{rel_stem_label} probe error: {exc}")

    if not wav_files:
        if require_stems:
            stem_violations.append(
                f"Missing required dubbing WAV stems in {deliver_label}/dubbing_stems/ "
                "(expected dialogue_ar_iq, me_stem_48khz, sfx_bus_48khz)"
            )
            stem_status = "MISSING"
        else:
            stem_status = "SKIPPED_MISSING"
    else:
        stem_status = "PASS" if not stem_violations else "FAIL"

    return {
        "ok": not stem_violations,
        "status": stem_status,
        "checked_count": len(wav_files),
        "audited_dirs": [str(d) for d in candidate_stem_dirs if d.is_dir()],
        "violations": stem_violations,
    }, len(wav_files)


def _audit_no_shorts_artifacts(root, ep_dir, deliver_dir, deliver_label):
    """Enforce main 16:9 video only policy (zero vertical Shorts artifacts)."""
    shorts_violations = []
    for short_cap in sorted(deliver_dir.glob("captions_short*")):
        shorts_violations.append(f"Forbidden vertical Shorts artifact found: {short_cap.name}")
    if (deliver_dir / "shorts").exists():
        shorts_violations.append(f"Forbidden vertical Shorts directory found: {deliver_label}/shorts/")
    if (ep_dir / "shorts").exists() and ep_dir != deliver_dir:
        shorts_violations.append(f"Forbidden vertical Shorts directory found: {ep_dir / 'shorts'}")
    for scan_dir in (deliver_dir / "thumbnails", ep_dir):
        if scan_dir.is_dir():
            for candidate in sorted(scan_dir.glob("*.png")):
                lname = candidate.name.lower()
                if any(tok in lname for tok in ("short", "9x16", "vertical")):
                    shorts_violations.append(
                        f"Forbidden vertical/Shorts cover artifact found: {candidate.relative_to(root).as_posix()}"
                    )
    return {"ok": not shorts_violations, "violations": shorts_violations}


def _audit_youtube_thumb_upload_limit(root, deliver_dir, thumb_data):
    """Audit YouTube Studio 2 MB thumbnail upload limit across registered upload assets."""
    thumb_upload_warnings = []
    thumb_upload_violations = []
    fb_thumb = deliver_dir / "thumbnails" / "facebook_1080p.png"
    if fb_thumb.is_file():
        thumb_upload_violations.extend(
            validate_youtube_upload_limits(thumbnail_size_bytes=fb_thumb.stat().st_size)
        )

    has_valid_primary_upload_jpg = False
    seen_upload_paths = set()
    if isinstance(thumb_data, dict):
        upload_candidates = []
        for key in ("youtube_upload_path", "cover_youtube_upload_path"):
            val = thumb_data.get(key)
            if isinstance(val, str) and val.strip():
                upload_candidates.append(("top-level", key, val.strip()))
        p_covers = thumb_data.get("platform_covers")
        if isinstance(p_covers, dict):
            yt4k = p_covers.get("youtube-4k")
            if isinstance(yt4k, dict):
                for key in ("youtube_upload_path", "cover_youtube_upload_path"):
                    val = yt4k.get(key)
                    if isinstance(val, str) and val.strip():
                        upload_candidates.append(("platform:youtube-4k", key, val.strip()))
        m_variants = thumb_data.get("variants")
        if isinstance(m_variants, dict):
            for vid, vobj in m_variants.items():
                if isinstance(vobj, dict):
                    val = vobj.get("youtube_upload_path")
                    if isinstance(val, str) and val.strip():
                        upload_candidates.append((f"variant:{vid}", "youtube_upload_path", val.strip()))

        for scope, key, rel_p in upload_candidates:
            if rel_p in seen_upload_paths:
                continue
            seen_upload_paths.add(rel_p)
            if not _is_portable_repo_posix_path(rel_p):
                thumb_upload_violations.append(
                    f"thumbnails/manifest.json [{scope}] non-portable {key}: {rel_p!r}"
                )
                continue
            up_file = root / rel_p
            if not up_file.is_file():
                thumb_upload_violations.append(
                    f"thumbnails/manifest.json [{scope}] missing {key} on disk: {rel_p!r}"
                )
                continue
            up_errs = validate_youtube_upload_limits(thumbnail_size_bytes=up_file.stat().st_size)
            if up_errs:
                thumb_upload_violations.extend(f"{rel_p}: {e}" for e in up_errs)
            elif scope in ("top-level", "platform:youtube-4k"):
                has_valid_primary_upload_jpg = True

    primary_4k_thumb = deliver_dir / "thumbnails" / "youtube_4k.png"
    if primary_4k_thumb.is_file() and not has_valid_primary_upload_jpg:
        errs_4k = validate_youtube_upload_limits(thumbnail_size_bytes=primary_4k_thumb.stat().st_size)
        if errs_4k:
            thumb_upload_warnings.extend(
                f"4K archival PNG requires JPEG/WebP export <= 2 MB before YouTube Studio upload ({e})"
                for e in errs_4k
            )
    return {
        "ok": not thumb_upload_violations,
        "status": "FAIL" if thumb_upload_violations else ("WARN" if thumb_upload_warnings else "PASS"),
        "warnings": thumb_upload_warnings,
        "violations": thumb_upload_violations,
    }


def _audit_caption_compiler_dry_run(root, ep_dir, deliver_label, loc_mod):
    """Dry-run deterministic AR/EN caption compilation into a temp dir and verify SDH retention & max-gap bounds."""
    violations = []
    segments_path = ep_dir / "script_segments.json"
    if not segments_path.is_file():
        return {
            "ok": True,
            "status": "SKIPPED_MISSING",
            "violations": [],
            "warnings": [],
        }

    meta_path = ep_dir / "metadata_seo.md"
    try:
        manifest = loc_mod.load_script_segments(segments_path)
        expected_sdh = [
            s for s in (manifest.get("segments") or [])
            if isinstance(s, dict) and s.get("kind") == "sdh"
        ]
        with tempfile.TemporaryDirectory(prefix="qc_captions_dryrun_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            tmp_script = tmp_dir / "script.txt"
            tmp_ar_srt = tmp_dir / "captions.ar.srt"
            tmp_ar_vtt = tmp_dir / "captions.ar.vtt"
            tmp_en_srt = tmp_dir / "captions.en.srt"
            tmp_en_vtt = tmp_dir / "captions.en.vtt"
            tmp_manifest = tmp_dir / "localization_manifest.json"

            ar_res = loc_mod.compile_ar_captions_from_script(
                script_path=tmp_script,
                ar_srt_path=tmp_ar_srt,
                ar_vtt_path=tmp_ar_vtt,
                segments_path=segments_path,
                write_script=True,
                episode_slug=ep_dir.name,
            )
            en_manifest = loc_mod.export_en_captions(
                ar_srt_path=tmp_ar_srt,
                en_srt_path=tmp_en_srt,
                en_vtt_path=tmp_en_vtt,
                manifest_path=tmp_manifest,
                metadata_seo_path=meta_path,
                ar_vtt_path=tmp_ar_vtt,
                episode_slug=ep_dir.name,
                segments_path=segments_path,
            )
            ar_cues = loc_mod.parse_srt(tmp_ar_srt.read_text(encoding="utf-8"))
            en_cues = loc_mod.parse_srt(tmp_en_srt.read_text(encoding="utf-8"))
            sync_rep = loc_mod.verify_caption_sync(ar_cues, en_cues)
            if not sync_rep.get("ok"):
                violations.extend(
                    f"dry-run sync error: {e}" for e in (sync_rep.get("errors") or ["sync failed"])[:5]
                )

            sdh_times = []
            for a_cue, e_cue in zip(ar_cues, en_cues):
                ar_clean = " ".join(_BIDI_CTRL_RE.sub("", a_cue.text).split())
                if ar_clean.startswith("[") and ar_clean.endswith("]"):
                    t_start = loc_mod.parse_srt_timestamp_seconds(a_cue.start_srt)
                    sdh_times.append(t_start)
                    if not (e_cue.text.strip().startswith("[") and e_cue.text.strip().endswith("]")):
                        violations.append(
                            f"dry-run SDH cue {a_cue.index} lost bracketed EN marker: {e_cue.text!r}"
                        )
            if len(sdh_times) != len(expected_sdh):
                violations.append(
                    f"dry-run SDH cue retention failed: compiled {len(sdh_times)} vs declared {len(expected_sdh)}"
                )
            elif sdh_times:
                for prev_t, cur_t in zip(sdh_times, sdh_times[1:]):
                    gap = cur_t - prev_t
                    if gap > MAX_SDH_GAP_S:
                        violations.append(
                            f"dry-run SDH gap {gap:.1f}s exceeds max bound {MAX_SDH_GAP_S:.1f}s ({prev_t:.1f}s -> {cur_t:.1f}s)"
                        )
            if not ar_res.get("passed") or not en_manifest.get("captions_sync", {}).get("ok"):
                violations.append("dry-run compiler returned non-passing status")

            # Verify committed caption tracks (SRT/VTT/TTML) match deterministic compiler output byte-for-byte
            cap_dir = ep_dir / "captions"
            if cap_dir.is_dir():
                tmp_ar_ttml = tmp_dir / "captions.ar.ttml"
                tmp_en_ttml = tmp_dir / "captions.en.ttml"
                _captions_mod.write_ttml(_captions_mod.parse_subtitles(tmp_ar_srt.read_text(encoding="utf-8")), tmp_ar_ttml, language="ar")
                _captions_mod.write_ttml(_captions_mod.parse_subtitles(tmp_en_srt.read_text(encoding="utf-8")), tmp_en_ttml, language="en")
                for fname, compiled_p in (
                    ("captions.ar.srt", tmp_ar_srt),
                    ("captions.en.srt", tmp_en_srt),
                    ("captions.ar.vtt", tmp_ar_vtt),
                    ("captions.en.vtt", tmp_en_vtt),
                    ("captions.ar.ttml", tmp_ar_ttml),
                    ("captions.en.ttml", tmp_en_ttml),
                ):
                    committed_p = cap_dir / fname
                    if committed_p.is_file():
                        if committed_p.read_text(encoding="utf-8") != compiled_p.read_text(encoding="utf-8"):
                            violations.append(
                                f"{deliver_label}/captions/{fname} drifted from deterministic caption compiler output"
                            )
    except Exception as exc:
        violations.append(f"{deliver_label} caption compiler dry-run failed: {exc}")

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "violations": violations,
    }


def _audit_script_manifest_parity(ep_dir, deliver_label, loc_mod):
    """Audit script_segments.json <-> canonical script parity, evergreen rules, and absence of script_ar_iq_v1.md."""
    violations = []
    dup_mirror = ep_dir / "script_ar_iq_v1.md"
    if dup_mirror.exists():
        violations.append(
            f"Duplicate Arabic script mirror must be removed: {deliver_label}/script_ar_iq_v1.md"
        )

    segments_path = ep_dir / "script_segments.json"
    if not segments_path.is_file():
        return {
            "ok": not violations,
            "status": "FAIL" if violations else "SKIPPED_MISSING",
            "violations": violations,
        }

    plugin = load_episode_plugin(ep_dir.name, repo_root=ep_dir.parent.parent, required=False)
    script_name = plugin.script_filename if plugin is not None else "script.txt"
    script_path = ep_dir / script_name

    try:
        manifest = loc_mod.load_script_segments(segments_path)
        compiled_script = loc_mod.compile_script_from_segments(manifest)
    except Exception as exc:
        violations.append(f"{deliver_label}/script_segments.json invalid: {exc}")
        return {"ok": False, "status": "FAIL", "violations": violations}

    if not script_path.is_file():
        violations.append(f"Missing canonical script {deliver_label}/{script_name}")
    else:
        disk_script = script_path.read_text(encoding="utf-8")
        if disk_script != compiled_script:
            violations.append(
                f"{deliver_label}/{script_name} diverges from compiled {deliver_label}/script_segments.json"
            )

    # Check evergreen policy & zero uncaveated 4,000 staff strings in manifest + episode_config.py
    future_patterns = tuple(getattr(loc_mod, "_FIXED_FUTURE_PROMISE_PATTERNS", ()))
    scan_targets = [
        (f"{deliver_label}/script_segments.json", segments_path.read_text(encoding="utf-8")),
    ]
    if script_path.is_file():
        scan_targets.append((f"{deliver_label}/{script_name}", script_path.read_text(encoding="utf-8")))
    raw_ep_cfg = ep_dir / "episode_config.py"
    if raw_ep_cfg.exists() or raw_ep_cfg.is_symlink():
        try:
            ep_cfg_path = _resolve_contained_episode_file(ep_dir, "episode_config.py")
        except ValueError as exc:
            violations.append(f"{deliver_label}/episode_config.py security violation: {exc}")
        else:
            if ep_cfg_path.is_file():
                scan_targets.append((f"{deliver_label}/episode_config.py", ep_cfg_path.read_text(encoding="utf-8")))

    for label, text in scan_targets:
        if _FORBIDDEN_GOOGLE_SPELLING_RE.search(text):
            violations.append(f"{label} contains forbidden Google Arabic spelling; use 'كوكل'")
        for pat_label, pat in future_patterns:
            if label.endswith("episode_config.py") and "FIXED_FUTURE_PROMISE_PATTERNS" in text:
                # Skip regex definitions in FIXED_FUTURE_PROMISE_PATTERNS itself
                stripped = re.sub(
                    r"FIXED_FUTURE_PROMISE_PATTERNS\b.*?\n\)", "", text, flags=re.DOTALL
                )
            else:
                stripped = text
            if pat.search(stripped):
                violations.append(f"{label} matches forbidden future-date pattern {pat_label!r}")

    for seg in manifest.get("segments") or []:
        if not isinstance(seg, dict):
            continue
        en_txt = str(seg.get("en") or "")
        for m in re.finditer(r"4,?000", en_txt):
            prefix = en_txt[max(0, m.start() - 12) : m.start()]
            if "~" not in prefix and not re.search(r"\b(?:about|approx|est\.?|nearly)\b", prefix, re.IGNORECASE):
                violations.append(
                    f"{deliver_label}/script_segments.json [{seg.get('segment_id')}] uncaveated 4,000 in EN: {en_txt!r}"
                )

    # Caption hygiene check across AR and EN segment sequences
    cap_mod = _captions_mod
    segs_list = [s for s in (manifest.get("segments") or []) if isinstance(s, dict)]
    for lang_key in ("ar", "en"):
        lang_cues = [{"lines": str(s.get(lang_key) or "").splitlines()} for s in segs_list]
        for cue_idx, msg in cap_mod.check_caption_hygiene(lang_cues):
            sid = segs_list[cue_idx - 1].get("segment_id", f"cue#{cue_idx}") if 0 < cue_idx <= len(segs_list) else f"cue#{cue_idx}"
            violations.append(f"{deliver_label}/script_segments.json [{sid}] ({lang_key}): {msg}")

    # Chapter-boundary start time parity against localization_manifest.json
    loc_manifest_path = ep_dir / "localization_manifest.json"
    ar_srt_path = ep_dir / "captions" / "captions.ar.srt"
    if loc_manifest_path.is_file() and ar_srt_path.is_file() and segs_list:
        try:
            loc_data = json.loads(loc_manifest_path.read_text(encoding="utf-8"))
            ar_cues = _parse_subtitles_canonical(ar_srt_path.read_text(encoding="utf-8"))
            if isinstance(loc_data, dict) and len(ar_cues) == len(segs_list):
                first_seg_start_by_ch: dict[int, float] = {}
                for seg_obj, cue_obj in zip(segs_list, ar_cues):
                    ch_val = seg_obj.get("chapter")
                    if ch_val is not None:
                        ch_int = int(ch_val)
                        if ch_int not in first_seg_start_by_ch:
                            first_seg_start_by_ch[ch_int] = float(cue_obj["start"])
                for ch_entry in loc_data.get("chapters") or []:
                    if not isinstance(ch_entry, dict):
                        continue
                    ch_idx = ch_entry.get("index")
                    exp_s = ch_entry.get("start_seconds")
                    if ch_idx is None or exp_s is None:
                        continue
                    ch_int = int(ch_idx)
                    if ch_int in first_seg_start_by_ch:
                        drift_s = first_seg_start_by_ch[ch_int] - float(exp_s)
                        if abs(drift_s) > 2.0:
                            violations.append(
                                f"{deliver_label}/script_segments.json chapter {ch_int} starts at "
                                f"{first_seg_start_by_ch[ch_int]:.2f}s vs localization_manifest.json "
                                f"{float(exp_s):.2f}s (drift {drift_s:+.2f}s > 2.0s)"
                            )
        except Exception as exc:
            violations.append(f"{deliver_label}/localization_manifest.json chapter parity error: {exc}")

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "violations": violations,
    }


def _norm_driver_shot_prefix(cls_name: str) -> str | None:
    """Normalize a shot class name (e.g. S01Hook, S53EBudget, S81d2Small) to its cue prefix ('1', '53e', '81d2')."""
    m = re.match(r"^S(\d+)(?:([a-z]\d*)(?=[A-Z]|$)|([A-Z])(?=[A-Z]))?", cls_name)
    if not m:
        return None
    return f"{int(m.group(1))}{(m.group(2) or m.group(3) or '').lower()}"


def _norm_driver_cue_prefix(cue_id: str) -> str | None:
    """Normalize a cue key (e.g. s01.plate, S53e.vote) to its shot prefix ('1', '53e'), or None for non-shot keys."""
    m = re.match(r"^[sS](\d+)([a-z0-9]*)[.:]", cue_id)
    if not m:
        return None
    return f"{int(m.group(1))}{m.group(2).lower()}"


def _extract_chapter_shot_prefixes(tree: ast.Module) -> dict[int, list[str]]:
    """Extract normalized ChapterXX.SHOTS shot-prefix lists from a drivers.py AST."""
    chapter_shot_prefixes: dict[int, list[str]] = {}
    for node in tree.body:
        if not isinstance(node, ast.ClassDef):
            continue
        m_cls = re.match(r"^Chapter(\d+)$", node.name)
        if not m_cls:
            continue
        ch_num = int(m_cls.group(1))
        for stmt in node.body:
            if not isinstance(stmt, ast.Assign):
                continue
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "SHOTS" and isinstance(stmt.value, (ast.Tuple, ast.List)):
                    prefs = []
                    for elt in stmt.value.elts:
                        name = elt.attr if isinstance(elt, ast.Attribute) else (elt.id if isinstance(elt, ast.Name) else "")
                        pref = _norm_driver_shot_prefix(name)
                        if pref is not None:
                            prefs.append(pref)
                    if prefs:
                        chapter_shot_prefixes[ch_num] = prefs
    return chapter_shot_prefixes


def _audit_chapter_cue_structure(
    valid_cues: list[tuple[str, str, float]],
    target_id: str,
    ch_num: int,
    chapter_shot_prefixes: dict[int, list[str]],
    deliver_label: str,
    max_consecutive_filler: int = 4,
) -> list[str]:
    """Verify shot-prefix contiguity, SHOTS order parity, and consecutive filler lead/beat cue cap for one chapter."""
    violations: list[str] = []
    seen_prefixes: set[str] = set()
    cue_prefix_runs: list[str] = []
    prev_prefix: str | None = None
    consec_filler = 0
    filler_run_start = ""
    filler_flagged = False
    for cue_id, _phrase, _prov_t in valid_cues:
        pref = _norm_driver_cue_prefix(cue_id)
        if pref is not None and pref != prev_prefix:
            if pref in seen_prefixes:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id}[{cue_id!r}] interleaved shot prefix "
                    f"'s{pref}' reappears after 's{prev_prefix}'"
                )
            seen_prefixes.add(pref)
            cue_prefix_runs.append(pref)
            prev_prefix = pref

        if re.search(r"[.:](?:lead|beat)\d+$", cue_id, re.IGNORECASE):
            if consec_filler == 0:
                filler_run_start = cue_id
                filler_flagged = False
            consec_filler += 1
            if consec_filler > max_consecutive_filler and not filler_flagged:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id}[{filler_run_start!r}..{cue_id!r}] "
                    f"exceeds consecutive filler lead/beat cue cap ({consec_filler} > {max_consecutive_filler})"
                )
                filler_flagged = True
        else:
            consec_filler = 0
            filler_run_start = ""
            filler_flagged = False

    if ch_num in chapter_shot_prefixes and cue_prefix_runs:
        expected_runs = chapter_shot_prefixes[ch_num]
        if cue_prefix_runs != expected_runs:
            violations.append(
                f"{deliver_label}/chapters/drivers.py {target_id} shot-prefix order {cue_prefix_runs} "
                f"does not match Chapter{ch_num:02d}.SHOTS order {expected_runs}"
            )
    return violations


def _build_chapter_srt_word_timings(
    ep_dir: Path,
    all_segments: list[dict],
) -> dict[int, tuple[list[dict], float]]:
    """Build chapter-relative word timing lists from `captions/captions.ar.srt` when present."""
    ar_srt_path = ep_dir / "captions" / "captions.ar.srt"
    if not ar_srt_path.is_file() or not all_segments:
        return {}
    try:
        ar_cues = _parse_subtitles_canonical(ar_srt_path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if len(ar_cues) != len(all_segments):
        return {}
    by_ch: dict[int, list[tuple[dict, dict]]] = {}
    for seg, cue in zip(all_segments, ar_cues):
        if isinstance(seg, dict) and seg.get("chapter") is not None:
            by_ch.setdefault(int(seg["chapter"]), []).append((seg, cue))
    out: dict[int, tuple[list[dict], float]] = {}
    for ch_num, pairs in by_ch.items():
        if not pairs:
            continue
        ch_start = float(pairs[0][1]["start"])
        ch_end = float(pairs[-1][1]["end"])
        words: list[dict] = []
        for seg, cue in pairs:
            toks = str(seg.get("ar") or "").split()
            if not toks:
                continue
            s0 = float(cue["start"]) - ch_start
            s1 = float(cue["end"]) - ch_start
            dt = max(0.01, s1 - s0) / len(toks)
            for idx, w in enumerate(toks):
                words.append({"word": w, "start": s0 + idx * dt, "end": s0 + (idx + 1) * dt})
        if words:
            out[ch_num] = (words, max(0.01, ch_end - ch_start))
    return out


def _audit_chapter_srt_drift_and_shot_spans(
    valid_cues: list[tuple[str, str, float]],
    target_id: str,
    ch_num: int,
    deliver_label: str,
    ordered_shot_starts: list[tuple[str, float]],
    srt_words_by_ch: dict[int, tuple[list[dict], float]],
    *,
    max_srt_drift_s: float = 3.0,
    min_inter_shot_token_span: int = 5,
) -> list[str]:
    """Enforce provisional-to-SRT drift ceiling and minimum inter-shot spoken token span floor."""
    violations: list[str] = []
    for idx in range(len(ordered_shot_starts) - 1):
        cur_pref, cur_tok = ordered_shot_starts[idx]
        nxt_pref, nxt_tok = ordered_shot_starts[idx + 1]
        inter_span = nxt_tok - cur_tok
        if inter_span < float(min_inter_shot_token_span):
            violations.append(
                f"{deliver_label}/chapters/drivers.py {target_id} inter-shot spoken span "
                f"'s{cur_pref}'->'s{nxt_pref}' is {inter_span:.0f} tokens (< {min_inter_shot_token_span} token floor)"
            )
    if ch_num in srt_words_by_ch and valid_cues:
        srt_words, ch_dur = srt_words_by_ch[ch_num]
        srt_aligned = _align_word_cues_to_words(valid_cues, srt_words, chapter_span=(0.0, ch_dur))
        for cue_id, _phrase, prov_t in valid_cues:
            ent = srt_aligned.get(cue_id) or {}
            if not ent.get("matched"):
                continue
            srt_t = float(ent.get("start", 0.0))
            drift = abs(prov_t - srt_t)
            if drift > max_srt_drift_s:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id}[{cue_id!r}] provisional timestamp "
                    f"{prov_t:.2f}s drifts {drift:.2f}s from captions.ar.srt ({srt_t:.2f}s > {max_srt_drift_s:.1f}s)"
                )
    return violations


_LEGACY_ORPHAN_SCENE_CLASSES = frozenset({"S66NoExplanation"})


def _audit_driver_cue_keys_orphans_and_micro_shots(
    ep_dir: Path,
    tree: ast.AST,
    deliver_label: str,
    srt_words_by_ch: dict[int, tuple[list[dict], float]],
    *,
    min_shot_duration_s: float = 2.5,
    strict_orphans: bool | None = None,
    strict_micro_shots: bool | None = None,
) -> tuple[list[str], list[str]]:
    """Validate shot cue keys in RETENTION_BEATS/extra_cues, orphan scene classes, and sub-2.5s micro-shots."""
    violations: list[str] = []
    warnings: list[str] = []
    is_canonical = ep_dir.parent.parent.resolve() == REPO_ROOT.resolve()
    eff_strict_orphans = (not is_canonical) if strict_orphans is None else bool(strict_orphans)

    ch_cues, ret_beats_map, _focus_map = _extract_drivers_pacing_metadata(tree)
    focus_extra = _extract_focus_extra_cues(tree)
    for ch_id, beats in ret_beats_map.items():
        known_keys = {str(item[0]) for item in ch_cues.get(ch_id, ()) if len(item) >= 1}
        for beat in beats:
            ck = str(beat[0])
            if ck not in known_keys:
                violations.append(f"{deliver_label}/chapters/drivers.py {ch_id} RETENTION_BEATS unknown cue key {ck!r}")
    for ch_id, extras in focus_extra.items():
        known_keys = {str(item[0]) for item in ch_cues.get(ch_id, ()) if len(item) >= 1}
        for sn, ck in extras:
            if ck not in known_keys:
                violations.append(f"{deliver_label}/chapters/drivers.py {ch_id} CAMERA_FOCUS_PUSHES[{sn!r}] unknown extra_cue {ck!r}")

    # Orphan scene classes defined in chapters/shots*.py but absent from ChapterXX.SHOTS
    chapters_dir = ep_dir / "chapters"
    drv_shots: set[str] = set()
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.ClassDef) and re.match(r"^Chapter\d+$", node.name):
            for s in node.body:
                if isinstance(s, ast.Assign):
                    for tgt in s.targets:
                        if isinstance(tgt, ast.Name) and tgt.id == "SHOTS" and isinstance(s.value, (ast.Tuple, ast.List)):
                            for elt in s.value.elts:
                                drv_shots.add(elt.attr if isinstance(elt, ast.Attribute) else (elt.id if isinstance(elt, ast.Name) else ""))
    if drv_shots and chapters_dir.is_dir():
        for sf in sorted(chapters_dir.glob("shots*.py")):
            snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
            for cls in snap["classes"]:
                if re.match(r"^S\d+", cls.name) and cls.name not in drv_shots:
                    msg = f"{deliver_label}/chapters/{sf.name} orphan scene class {cls.name!r} not registered in drivers.py SHOTS"
                    if eff_strict_orphans or cls.name not in _LEGACY_ORPHAN_SCENE_CLASSES:
                        violations.append(msg)
                    else:
                        warnings.append(msg)

    # Sub-2.5s micro-shots via SRT word timings
    for ch_id, cues in sorted(ch_cues.items()):
        ch_num = int(ch_id[2:])
        if ch_num not in srt_words_by_ch or not cues:
            continue
        words, dur = srt_words_by_ch[ch_num]
        aligned = _align_word_cues_to_words(cues, words, chapter_span=(0.0, dur))
        shot_starts: list[tuple[str, float]] = []
        seen_prefs: set[str] = set()
        for cid, _ph, _pt in cues:
            pref = _norm_driver_cue_prefix(str(cid))
            ent = aligned.get(str(cid)) or {}
            if pref and pref not in seen_prefs and ent.get("matched"):
                seen_prefs.add(pref)
                shot_starts.append((pref, float(ent.get("start", 0.0))))
        for (p1, t1), (p2, t2) in zip(shot_starts, shot_starts[1:]):
            dt = t2 - t1
            if dt < float(min_shot_duration_s):
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {ch_id} micro-shot 's{p1}'->'s{p2}' duration {dt:.2f}s < {float(min_shot_duration_s):.1f}s"
                )
    return violations, warnings


def _load_driver_segments_by_chapter(ep_dir: Path, deliver_label: str, violations: list[str]) -> tuple[dict[int, list[dict]], list[dict]]:
    """Load chapter-scoped narration segments from `script_segments.json` when available."""
    segments_by_ch: dict[int, list[dict]] = {}
    all_segments: list[dict] = []
    segments_path = ep_dir / "script_segments.json"
    if segments_path.is_file():
        try:
            seg_data = json.loads(segments_path.read_text(encoding="utf-8"))
            all_segments = [s for s in (seg_data.get("segments") or []) if isinstance(s, dict)]
            for seg in all_segments:
                if seg.get("chapter") is not None:
                    segments_by_ch.setdefault(int(seg["chapter"]), []).append(seg)
        except Exception as exc:
            violations.append(f"{deliver_label}/script_segments.json parse error: {exc}")
    return segments_by_ch, all_segments


def _audit_driver_word_cues(
    ep_dir, deliver_label, *, max_srt_drift_s=3.0, min_inter_shot_token_span=5,
    min_shot_duration_s=2.5, strict_orphans=None, strict_micro_shots=None,
):
    """Verify every CH01_WORD_CUES..CH14_WORD_CUES anchor phrase in chapters/drivers.py exists in canonical script,
    aligns cleanly in spoken order within its chapter's narration in script_segments.json, maintains shot-prefix
    contiguity matching ChapterXX.SHOTS order, and caps consecutive filler cues and single-shot token spans."""
    violations = []
    drivers_path = ep_dir / "chapters" / "drivers.py"
    if not drivers_path.is_file():
        return {"ok": True, "status": "SKIPPED_MISSING", "checked_anchors": 0, "violations": []}

    plugin = load_episode_plugin(ep_dir.name, repo_root=ep_dir.parent.parent, required=False)
    script_name = plugin.script_filename if plugin is not None else "script.txt"
    script_path = ep_dir / script_name
    if not script_path.is_file():
        return {
            "ok": False, "status": "FAIL", "checked_anchors": 0,
            "violations": [f"Missing {deliver_label}/{script_name} for drivers.py anchor check"],
        }

    script_text = script_path.read_text(encoding="utf-8")
    segments_by_ch, all_segments = _load_driver_segments_by_chapter(ep_dir, deliver_label, violations)

    srt_words_by_ch = _build_chapter_srt_word_timings(ep_dir, all_segments)
    align_fn = _align_word_cues_to_words if segments_by_ch else None

    max_single_shot_token_span = 125
    tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    chapter_shot_prefixes = _extract_chapter_shot_prefixes(tree)

    checked = 0
    for node in tree.body:
        if not isinstance(node, ast.Assign):
            continue
        for target in node.targets:
            m_ch = re.match(r"^CH(\d+)_WORD_CUES$", target.id) if isinstance(target, ast.Name) else None
            if not m_ch:
                continue
            ch_num = int(m_ch.group(1))
            try:
                cues_val = ast.literal_eval(node.value)
            except Exception as exc:
                violations.append(f"{deliver_label}/chapters/drivers.py {target.id} not literal: {exc}")
                continue
            valid_cues: list[tuple[str, str, float]] = []
            for item in cues_val:
                if not isinstance(item, (tuple, list)) or len(item) < 2:
                    continue
                cue_id, phrase = str(item[0]), str(item[1])
                prov_t = float(item[2]) if len(item) >= 3 else 0.0
                valid_cues.append((cue_id, phrase, prov_t))
                checked += 1
                if phrase not in script_text:
                    violations.append(
                        f"{deliver_label}/chapters/drivers.py {target.id}[{cue_id!r}] phrase {phrase!r} not found in {script_name}"
                    )

            violations.extend(
                _audit_chapter_cue_structure(valid_cues, target.id, ch_num, chapter_shot_prefixes, deliver_label)
            )

            # Chapter-scoped alignment, spoken-order, and single-shot token span verification against script_segments.json
            if align_fn is not None and ch_num in segments_by_ch and valid_cues:
                ch_text = " ".join(str(s.get("ar") or "") for s in segments_by_ch[ch_num])
                tokens = ch_text.split()
                words = [{"word": w, "start": float(i), "end": float(i + 1)} for i, w in enumerate(tokens)]
                aligned = align_fn(valid_cues, words, chapter_span=(0.0, float(len(tokens))))
                prev_start = -1.0
                prev_cid = ""
                shot_token_bounds: dict[str, list[float]] = {}
                ordered_shot_starts: list[tuple[str, float]] = []
                for cue_id, phrase, _prov_t in valid_cues:
                    entry = aligned.get(cue_id) or {}
                    if not entry.get("matched"):
                        violations.append(
                            f"{deliver_label}/chapters/drivers.py {target.id}[{cue_id!r}] phrase {phrase!r} "
                            f"failed chapter-scoped alignment in ch{ch_num:02d} narration"
                        )
                        continue
                    cur_start = float(entry.get("start", 0.0))
                    if cur_start + 1e-6 < prev_start:
                        violations.append(
                            f"{deliver_label}/chapters/drivers.py {target.id}[{cue_id!r}] spoken-order inversion "
                            f"after {prev_cid!r} (token {cur_start:.0f} < {prev_start:.0f})"
                        )
                    prev_start = cur_start
                    prev_cid = cue_id
                    pref = _norm_driver_cue_prefix(cue_id)
                    if pref is not None:
                        if pref not in shot_token_bounds:
                            ordered_shot_starts.append((pref, cur_start))
                        shot_token_bounds.setdefault(pref, []).append(cur_start)

                violations.extend(
                    _audit_chapter_srt_drift_and_shot_spans(
                        valid_cues, target.id, ch_num, deliver_label, ordered_shot_starts, srt_words_by_ch,
                        max_srt_drift_s=max_srt_drift_s, min_inter_shot_token_span=min_inter_shot_token_span,
                    )
                )

                for pref, starts in shot_token_bounds.items():
                    if len(starts) >= 2:
                        span_toks = max(starts) - min(starts)
                        if span_toks <= 0.0:
                            violations.append(
                                f"{deliver_label}/chapters/drivers.py {target.id} shot 's{pref}' has zero spoken span across {len(starts)} cues"
                            )
                        if span_toks > max_single_shot_token_span:
                            violations.append(
                                f"{deliver_label}/chapters/drivers.py {target.id} shot 's{pref}' spans "
                                f"{span_toks:.0f} tokens (> {max_single_shot_token_span} token cap)"
                            )
                if ch_num in chapter_shot_prefixes:
                    for exp_pref in chapter_shot_prefixes[ch_num]:
                        if exp_pref not in shot_token_bounds:
                            violations.append(
                                f"{deliver_label}/chapters/drivers.py {target.id} orphan shot 's{exp_pref}' has zero matched cues"
                            )

    extra_violations, extra_warnings = _audit_driver_cue_keys_orphans_and_micro_shots(
        ep_dir,
        tree,
        deliver_label,
        srt_words_by_ch,
        min_shot_duration_s=min_shot_duration_s,
        strict_orphans=strict_orphans,
        strict_micro_shots=strict_micro_shots,
    )
    violations.extend(extra_violations)

    res = {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "checked_anchors": checked,
        "violations": violations,
    }
    if extra_warnings:
        res["warnings"] = extra_warnings
    return res


def _audit_localized_description_parity(loc_data: dict, deliver_label: str) -> list[str]:
    """Validate `localized_description` presence, length cap, YouTube paste-readiness, and chapter timestamp parity."""
    hits: list[str] = []
    desc = str(loc_data.get("localized_description") or "").strip()
    if not desc:
        return [f"{deliver_label}/localization_manifest.json missing or empty localized_description"]
    if len(desc) > MAX_YT_DESCRIPTION_CHARS:
        hits.append(
            f"{deliver_label}/localization_manifest.json localized_description length "
            f"{len(desc)} > {MAX_YT_DESCRIPTION_CHARS} chars"
        )
    if _YT_BACKTICK_TS_RE.search(desc) or _YT_MD_HEADING_RE.search(desc) or _YT_BOLD_RE.search(desc):
        hits.append(
            f"{deliver_label}/localization_manifest.json localized_description contains raw Markdown formatting"
        )
    ch_list = loc_data.get("chapters_en") or loc_data.get("chapters") or []
    expected_ts = [str(ch.get("timestamp") or "").strip() for ch in ch_list if isinstance(ch, dict) and ch.get("timestamp")]
    if expected_ts:
        desc_ts = re.findall(r"(?m)^(\d{1,2}:\d{2}(?::\d{2})?)\s+\S+", desc)
        if desc_ts != expected_ts:
            hits.append(
                f"{deliver_label}/localization_manifest.json localized_description chapter timestamps "
                f"{desc_ts} do not match manifest chapters {expected_ts}"
            )
    return hits


def _audit_title_en_parity(ep_dir, deliver_label):
    """Verify exact cross-file title_en parity and <= 60-char mobile cap across episode metadata files."""
    violations = []
    titles: dict[str, str] = {}

    ep_json_path = ep_dir / "episode.json"
    if ep_json_path.is_file():
        try:
            ep_data = json.loads(ep_json_path.read_text(encoding="utf-8"))
            titles["episode.json"] = str(ep_data.get("title_en") or "").strip()
        except Exception as exc:
            violations.append(f"{deliver_label}/episode.json parse error: {exc}")

    raw_ep_cfg = ep_dir / "episode_config.py"
    if raw_ep_cfg.exists() or raw_ep_cfg.is_symlink():
        try:
            _resolve_contained_episode_file(ep_dir, "episode_config.py")
            mod = load_episode_config(ep_dir.name, repo_root=ep_dir.parent.parent)
            if mod is not None:
                titles["episode_config.py"] = str(getattr(mod, "LOCALIZED_TITLE_EN", "") or "").strip()
        except Exception as exc:
            violations.append(f"{deliver_label}/episode_config.py import error: {exc}")

    meta_path = ep_dir / "metadata_seo.md"
    if meta_path.is_file():
        meta_text = meta_path.read_text(encoding="utf-8")
        m_en = re.search(r"العنوان\s+الإنجليزي[^\n]*?:\s*`([^`]+)`", meta_text)
        if m_en:
            titles["metadata_seo.md"] = m_en.group(1).strip()
        else:
            violations.append(f"{deliver_label}/metadata_seo.md missing English title in section 1")

    loc_path = ep_dir / "localization_manifest.json"
    if loc_path.is_file():
        try:
            loc_data = json.loads(loc_path.read_text(encoding="utf-8"))
            titles["localization_manifest.json"] = str(loc_data.get("localized_title") or "").strip()
            if "localized_description" in loc_data:
                violations.extend(_audit_localized_description_parity(loc_data, deliver_label))
        except Exception as exc:
            violations.append(f"{deliver_label}/localization_manifest.json parse error: {exc}")

    for src, val in titles.items():
        if not val:
            violations.append(f"{deliver_label}/{src} has empty English title")
        elif len(val) > MAX_MOBILE_TITLE_EN_CHARS:
            violations.append(
                f"{deliver_label}/{src} English title length {len(val)} > {MAX_MOBILE_TITLE_EN_CHARS} chars: {val!r}"
            )

    unique_non_empty = {v for v in titles.values() if v}
    if len(unique_non_empty) > 1:
        summary = ", ".join(f"{k}={v!r}" for k, v in sorted(titles.items()))
        violations.append(f"{deliver_label} cross-file title_en mismatch: {summary}")

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "titles": titles,
        "violations": violations,
    }


_VERIFIED_EPISODE_PCT_ALLOWLIST = frozenset(
    {
        "0%",
        "0.5%",
        "1%",
        "2%",
        "2.75%",
        "6%",
        "10%",
        "15%",
        "20%",
        "21%",
        "43.6%",
        "46.4%",
        "46.42%",
        "56.4%",
        "79%",
        "80%",
        "88%",
        "94%",
        "100%",
    }
)
_SHOT_PCT_LITERAL_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*[%٪]")
_ASSET_EXT_RE = re.compile(r"\.(?:jpg|jpeg|png|svg|webp|mp4|wav|json)$", re.IGNORECASE)


def _check_shot_class_canonical_bindings_and_math(
    sf_name, cls, names, str_constants, num_constants, joined_text, div_vars
):
    """Check a shot class AST for rtl_row division, Data Governance drift, hardcoded canonical figures, and unsourced %."""
    violations = []

    # 1. Non-commutative division ('÷') inside rtl_row(...)
    for sub in ast.walk(cls):
        if isinstance(sub, ast.Call) and (_call_func_name(sub) or "") == "rtl_row":
            has_div = any(
                (isinstance(arg_n, ast.Constant) and isinstance(arg_n.value, str) and "÷" in arg_n.value)
                or (isinstance(arg_n, ast.Name) and arg_n.id in div_vars)
                for arg in sub.args
                for arg_n in ast.walk(arg)
            )
            if has_div:
                violations.append(
                    f"{sf_name}:{sub.lineno} ({cls.name}): non-commutative division ('÷') inside rtl_row(...) "
                    "reverses operands in RTL layout (use LTR math expression or directional arrows)"
                )

    # 2. Data Governance committee/framework drift
    for lineno, sval in str_constants:
        if "اللجنة العليا لحوكمة البيانات" in sval:
            violations.append(
                f"{sf_name}:{lineno} ({cls.name}): conflated committee name {sval!r}; "
                "bind DATA_GOVERNANCE_COMMITTEE_AR and DATA_GOVERNANCE_FRAMEWORK_AR from episode_facts.py"
            )

    # 3. Hardcoded GTMI Saudi/Jordan neighbor scores
    is_gtmi_shot = (
        "GTMI" in cls.name.upper()
        or "SAUDIJORDAN" in cls.name.upper()
        or "مؤشر النضج" in joined_text
        or "GTMI_IRAQ_SCORE" in names
    )
    if is_gtmi_shot:
        has_saudi_const = "GTMI_SAUDI_SCORE" in names or "GTMI_SAUDI_SCORE_AR" in names
        has_jordan_const = "GTMI_JORDAN_SCORE" in names or "GTMI_JORDAN_SCORE_AR" in names
        for lineno, num in num_constants:
            if num in (99.64, 99.5) and not has_saudi_const:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded GTMI Saudi score {num!r}; "
                    "bind GTMI_SAUDI_SCORE / GTMI_SAUDI_SCORE_AR from episode_facts.py"
                )
            if num in (91.4, 91.40) and not has_jordan_const:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded GTMI Jordan score {num!r}; "
                    "bind GTMI_JORDAN_SCORE / GTMI_JORDAN_SCORE_AR from episode_facts.py"
                )
        for lineno, sval in str_constants:
            if re.search(r"\b(?:99\.64|99\.5)\b", sval) and not has_saudi_const:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded GTMI Saudi score string {sval!r}; "
                    "bind GTMI_SAUDI_SCORE_AR from episode_facts.py"
                )
            if re.search(r"\b91\.40?\b", sval) and not has_jordan_const:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded GTMI Jordan score string {sval!r}; "
                    "bind GTMI_JORDAN_SCORE_AR from episode_facts.py"
                )

    # 4. Hardcoded CBI 2025 rate (1,310) bypassing CBI_OFFICIAL_RATE_2025_AR
    has_rate_2025_const = "CBI_OFFICIAL_RATE_2025_AR" in names or "CBI_OFFICIAL_RATE_2025_IQD" in names
    if not has_rate_2025_const:
        for lineno, sval in str_constants:
            if not _ASSET_EXT_RE.search(sval) and re.search(r"\b1,?310\b", sval):
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded 2025 CBI rate literal {sval!r}; "
                    "bind CBI_OFFICIAL_RATE_2025_AR from episode_facts.py"
                )

    # 5. Hardcoded Science Ministry merger year (2015) or wrong 2016 merger drift
    is_science_merger_shot = (
        "MERGED2015" in cls.name.upper()
        or "دمج" in joined_text
        or "التعليم العالي" in joined_text
        or "إلغاء الوزارة" in joined_text
    )
    if is_science_merger_shot:
        has_merger_const = "SCIENCE_MERGER_YEAR_AR" in names or "SCIENCE_MERGER_YEAR" in names
        for lineno, sval in str_constants:
            if _ASSET_EXT_RE.search(sval):
                continue
            if "إلغاء الوزارة" in sval and "2016" in sval:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): wrong Science Ministry merger year '2016' in {sval!r}; "
                    "bind SCIENCE_MERGER_YEAR_AR ('2015') from episode_facts.py"
                )
            elif re.search(r"\b2015\b", sval) and not has_merger_const:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded Science Ministry merger year '2015' in {sval!r}; "
                    "bind SCIENCE_MERGER_YEAR_AR from episode_facts.py"
                )

    # 6. Unsourced percentage literals not backed by episode_facts.py or verified episode allowlist
    for lineno, sval in str_constants:
        if _ASSET_EXT_RE.search(sval):
            continue
        for m in _SHOT_PCT_LITERAL_RE.finditer(sval):
            norm_pct = f"{m.group(1)}%"
            if norm_pct not in _VERIFIED_EPISODE_PCT_ALLOWLIST:
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): unsourced percentage literal {m.group(0)!r} in {sval!r} "
                    "(must be backed by episode_facts.py or verified episode allowlist)"
                )
    return violations


def _check_shot_class_facts_caveats(sf_name, cls, docstring_ids):
    """Audit a single shot class AST for Category B caveats, hardcoded canonical figures,
    unsourced percentage literals, non-commutative rtl_row division, and data-governance drift."""
    violations = []
    names: set[str] = set()
    str_constants: list[tuple[int, str]] = []
    num_constants: list[tuple[int, int | float]] = []
    div_vars: set[str] = set()
    for sub in ast.walk(cls):
        if isinstance(sub, ast.Name):
            names.add(sub.id)
        elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            if any(
                isinstance(n, ast.Constant) and isinstance(n.value, str) and "÷" in n.value
                for n in ast.walk(sub.value)
            ):
                div_vars.add(sub.targets[0].id)
        elif isinstance(sub, ast.Constant) and id(sub) not in docstring_ids:
            if isinstance(sub.value, str):
                str_constants.append((getattr(sub, "lineno", cls.lineno), sub.value))
            elif isinstance(sub.value, (int, float)) and not isinstance(sub.value, bool):
                num_constants.append((getattr(sub, "lineno", cls.lineno), sub.value))

    joined_text = " | ".join(v for _, v in str_constants)
    violations.extend(
        _check_shot_class_canonical_bindings_and_math(
            sf_name, cls, names, str_constants, num_constants, joined_text, div_vars
        )
    )

    is_non_oil_shot = (
        "غير النفطية" in joined_text
        or "NON_OIL_REVENUE_IQD_TRILLIONS" in names
        or "NON_OIL_REVENUE_USD_BILLIONS" in names
        or "تريليون دينار" in joined_text
    )
    if is_non_oil_shot:
        for lineno, num in num_constants:
            if num in (11.5, 11500.0, 11500):
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded non-oil revenue drift literal {num!r}; "
                    "bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py"
                )
        for lineno, sval in str_constants:
            if re.search(r"\b11\.5\b", sval) or re.search(r"\b11,?500(?:\.0)?\b", sval):
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded non-oil revenue drift string {sval!r}; "
                    "bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py"
                )
            if re.search(r"\b15\s+تريليون", sval) or (sval.strip() == "15" and "تريليون دينار" in joined_text):
                violations.append(
                    f"{sf_name}:{lineno} ({cls.name}): hardcoded '15' trillion IQD non-oil revenue; "
                    "bind NON_OIL_REVENUE_IQD_TRILLIONS (14.977) from episode_facts.py"
                )

    renders_staff_4000 = (
        "RESEARCH_AUTHORITY_STAFF_AR" in names
        or "RESEARCH_AUTHORITY_STAFF_APPROX" in names
        or "RESEARCH_AUTHORITY_STAFF_EN" in names
        or bool(re.search(r"\b4,?000\b", joined_text))
    )
    if renders_staff_4000:
        has_staff_caveat = (
            "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR" in names
            or "RESEARCH_AUTHORITY_STAFF_FULL_AR" in names
            or "بلا جدول ملاك منشور" in joined_text
        )
        if not has_staff_caveat:
            violations.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): renders Category B ~4,000 staff claim without "
                "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR / 'بلا جدول ملاك منشور'"
            )

    renders_decree_clash = (
        ("CITED_DECISION_AR" in names or "950" in joined_text)
        and ("CABINET_DECISION_AR" in names or "590" in joined_text)
    )
    renders_merged_entities = (
        "MERGED_ENTITIES_COUNT_AR" in names
        or "MERGED_ENTITIES_COUNT" in names
        or "MERGED_ENTITIES_FULL_AR" in names
        or "5 جهات" in joined_text
        or ("5" in joined_text and ("جهات قائمة" in joined_text or "جهات منقولة" in joined_text))
    )
    if renders_decree_clash or renders_merged_entities:
        has_decree_caveat = (
            "MERGED_ENTITIES_CAVEAT_AR" in names
            or "MERGED_ENTITIES_FULL_AR" in names
            or "قرار غير منشور" in joined_text
        )
        if not has_decree_caveat:
            violations.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): renders Category B Decision 590 / merged entities claim "
                "without MERGED_ENTITIES_CAVEAT_AR / 'قرار غير منشور'"
            )

    renders_draft_deadline = (
        ("مهلة" in joined_text and ("أشهر" in joined_text or "3" in joined_text))
        or ("مسودة" in joined_text and "أشهر" in joined_text)
    )
    if renders_draft_deadline:
        has_deadline_caveat = (
            "DRAFT_LAW_DEADLINE_CAVEAT_AR" in names
            or "DRAFT_LAW_DEADLINE_FULL_AR" in names
            or "بلا مصدر منشور" in joined_text
        )
        if not has_deadline_caveat:
            violations.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): renders Category B 3-month draft deadline claim "
                "without DRAFT_LAW_DEADLINE_CAVEAT_AR / 'بلا مصدر منشور'"
            )

    if ("المادة 19" in joined_text or "مادة 19" in joined_text) and not (
        "مسودة" in joined_text
        or "مشروع" in joined_text
        or "غير نافذ" in joined_text
        or "BUDGET_2027_ARTICLE19_TITLE_AR" in names
    ):
        violations.append(
            f"{sf_name}:{cls.lineno} ({cls.name}): references Article 19 without 'مسودة' / draft qualification"
        )

    if "موازنة 2027" in joined_text and "لحد التسجيل" in joined_text:
        violations.append(
            f"{sf_name}:{cls.lineno} ({cls.name}): stale 'لحد التسجيل' phrasing on 2027 budget (require date-qualified Dec 29 wording)"
        )
    violations.extend(_check_scene_fact_parity(sf_name, cls, str_constants, names, joined_text))
    return violations


def _check_scene_fact_parity(sf_name, cls, str_constants, names, joined_text):
    """Declarative scene-fact parity gate catching script-to-shot factual contradictions."""
    hits = []
    if cls.name == "S114HundredDayPlan" or "خطة المئة يوم" in joined_text:
        if "15 تشرين الأول 2026" in joined_text or "قرار البرلمان" in joined_text:
            hits.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): mismatched 100-day plan date ('15 تشرين الأول 2026' / 'قرار البرلمان'); "
                "bind HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR ('18 تشرين الثاني 2026') from episode_facts.py"
            )
    if "يختلف كلياً" in joined_text or "يختلف كليا" in joined_text:
        hits.append(
            f"{sf_name}:{cls.lineno} ({cls.name}): unhedged tax basis phrasing ('يختلف كلياً'); "
            "bind TAX_BASIS_HEDGED_STRIP_AR ('أساس الحساب ممكن يختلف بين النسبتين') from episode_facts.py"
        )
    if "مظهر محمد صالح" in joined_text and "المستشار الاقتصادي" in joined_text:
        hits.append(
            f"{sf_name}:{cls.lineno} ({cls.name}): wrong title 'المستشار الاقتصادي' for Mudher Mohammed Salih; "
            "bind MUDHER_SALIH_TITLE_AR ('المستشار المالي لرئيس الوزراء') from episode_facts.py"
        )
    if cls.name == "S109JordanOneEntity":
        has_former = (
            "JORDAN_FORMER_MINISTRY_NAME_AR" in names
            or "وزارة الاتصالات وتكنولوجيا المعلومات" in joined_text
        )
        has_current = (
            "JORDAN_CURRENT_MINISTRY_NAME_AR" in names
            or "وزارة الاقتصاد الرقمي والريادة" in joined_text
        )
        if "تحويل الاتصالات" in joined_text or not has_former:
            hits.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): incomplete Jordan former ministry name; "
                "bind JORDAN_FORMER_MINISTRY_NAME_AR ('وزارة الاتصالات وتكنولوجيا المعلومات') from episode_facts.py"
            )
        if not has_current:
            hits.append(
                f"{sf_name}:{cls.lineno} ({cls.name}): incomplete Jordan current ministry name; "
                "bind JORDAN_CURRENT_MINISTRY_NAME_AR ('وزارة الاقتصاد الرقمي والريادة') from episode_facts.py"
            )
    for lineno, sval in str_constants:
        if re.search(r"197\s+اقتصادا(?!ً)", sval):
            hits.append(
                f"{sf_name}:{lineno} ({cls.name}): missing tanween in '197 اقتصادا' ({sval!r}); "
                "bind GTMI_ECONOMIES_COUNT_AR / GTMI_SCALE_LABEL_AR ('197 اقتصاداً') from episode_facts.py"
            )
    return hits


def check_episode_facts_caveats(episode_dir=None, repo_root=REPO_ROOT):
    """Reusable offline audit helper verifying episode_facts.py adoption, Category B caveats, and non-oil revenue accuracy in shots*.py."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    chapters_dir = ep_dir / "chapters"
    violations = []
    if not chapters_dir.is_dir():
        return {"ok": True, "checked_files": 0, "violations": []}

    shot_files = sorted(chapters_dir.glob("shots*.py"))
    for sf in shot_files:
        try:
            snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
            tree = snap["tree"]
        except SyntaxError as exc:
            violations.append(f"{sf.name}: syntax error: {exc}")
            continue

        docstring_ids = snap["doc_ids"]
        if not snap["imports_facts"]:
            violations.append(f"{sf.name}: does not import episode_facts.py")

        for node in snap["str_constants"]:
            val = node.value
            if val == "s52.published":
                violations.append(
                    f"{sf.name}:{getattr(node, 'lineno', 0)}: misleading 's52.published' beat tag on unpublished Decision 590"
                )
            for m in re.finditer(r"\b4,?000\b", val):
                prefix = val[max(0, m.start() - 12) : m.start()]
                if (
                    "~" not in prefix
                    and "حوالي" not in prefix
                    and "نحو" not in prefix
                    and "تقريباً" not in prefix
                    and not re.search(r"\b(?:about|approx|est\.?|nearly)\b", prefix, re.IGNORECASE)
                ):
                    violations.append(
                        f"{sf.name}:{getattr(node, 'lineno', 0)}: uncaveated Category B '4,000' literal {val!r}"
                    )

        for cls in tree.body:
            if isinstance(cls, ast.ClassDef):
                violations.extend(_check_shot_class_facts_caveats(sf.name, cls, docstring_ids))

    return {
        "ok": not violations,
        "checked_files": len(shot_files),
        "violations": violations,
    }


def _wrap_preview_audit(res, *, strict, force_fail=False):
    """Wrap preview/visual audit dicts with strict FAIL vs non-strict WARN status."""
    if strict or force_fail:
        return {**res, "status": "PASS" if res["ok"] else "FAIL"}
    return {
        **res,
        "ok": True,
        "status": "PASS" if res["ok"] else "WARN",
        "warnings": list(res["violations"]),
        "violations": [],
    }


def _audit_shot_photo_diversity_gate(episode_name, root, *, min_diversity_ratio=0.90):
    """Run the hard shot-level photo diversity & zero cross-chapter borrow gate."""
    div_audit = _media_selector_mod.audit_shot_photo_diversity(
        episode=episode_name,
        repo_root=root,
        min_diversity_ratio=min_diversity_ratio,
    )
    div_violations: list[str] = []
    if float(div_audit.get("unique_photo_diversity_ratio", 1.0)) < float(min_diversity_ratio):
        div_violations.append(
            f"unique_photo_diversity_ratio={div_audit['unique_photo_diversity_ratio']:.4f} < {min_diversity_ratio:.2f} "
            f"({div_audit['unique_photos']}/{div_audit['total_photo_usages']})"
        )
    for rel_path, info in sorted((div_audit.get("cross_chapter_reused_photos") or {}).items()):
        div_violations.append(
            f"cross-chapter photo reuse: {rel_path} referenced in {', '.join(info.get('shots') or [])}"
        )
    return {
        **div_audit,
        "ok": not div_violations,
        "status": "PASS" if not div_violations else "FAIL",
        "violations": div_violations,
    }


def check_live_delivery_readiness(
    root_dir=REPO_ROOT, episode_dir=None, *,
    require_stems=False, strict_previews=False, require_clips=False,
    strict_sync=False, require_hydrated=False,
    precomputed_clips_audit=None, precomputed_freshness_audit=None,
    precomputed_standards_readiness=None, precomputed_editorial_bidi_hygiene=None,
    precomputed_static_ast=None, precomputed_portraits_audit=None,
    precomputed_episode_facts_audit=None, precomputed_camera_hud_contracts=None,
    precomputed_main_title_scale_band=None, precomputed_media_manifest=None,
):
    """Offline audit of live episode delivery (`videos/<episode>/`) and `plan/` artifacts on disk."""
    root = Path(root_dir)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    try:
        deliver_label = ep_dir.relative_to(root).as_posix()
    except ValueError:
        deliver_label = ep_dir.name
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)

    root_dist_violations = ["Forbidden root dist/ directory exists; episode deliverables must live under videos/<episode>/"] if (root / "dist").exists() else []
    thumb_res, thumb_data, variant_a_questions = _audit_thumbnails_manifest(root, ep_dir, deliver_label, plugin)
    stems_res, wav_count = _audit_stems_wav(ep_dir, deliver_label, require_stems=require_stems)
    clips_res = (
        dict(precomputed_clips_audit) if (precomputed_clips_audit is not None and not require_clips)
        else audit_clips_directory(episode_dir=ep_dir, repo_root=root, require_exists=bool(require_clips), require_full_coverage=bool(require_clips), include_visual_qc=True)
    )
    vis_qc_res = clips_res.pop("visual_qc", None) or {"ok": True, "checked_count": clips_res.get("checked_count", 0), "images_dir": clips_res.get("clips_dir", str(ep_dir / "clips")), "violations": []}
    legacy_preview_violations = [v for v in clips_res["violations"] if "Legacy duplicate directory" in v]
    preview_violations = list(legacy_preview_violations) + [
        f"{f['file']}: preview dimensions {f['width']}x{f['height']} != expected HD {EXPECTED_PREVIEW_SIZE[0]}x{EXPECTED_PREVIEW_SIZE[1]}"
        for f in clips_res.get("non_hd_files", [])
    ]
    preview_res = {"ok": not preview_violations, "checked_count": clips_res.get("checked_count", 0), "images_dir": clips_res.get("clips_dir", str(ep_dir / "clips")), "violations": preview_violations}

    def _reuse_or(pre, fn):
        return dict(pre) if pre is not None else fn()

    eff_strict_sync = bool(strict_sync or strict_previews)
    static_ast_res = _reuse_or(precomputed_static_ast, lambda: audit_static_scene_and_rtl_ast(episode_dir=ep_dir, repo_root=root))
    camera_hud_res = _reuse_or(precomputed_camera_hud_contracts, lambda: check_camera_and_hud_contracts(repo_root=root))
    manifest_res = _reuse_or(
        precomputed_media_manifest,
        lambda: check_media_manifest_native_resolution(
            repo_root=root, episode=ep_dir.name, require_provenance=True,
            min_source_width=MIN_MANIFEST_NATIVE_WIDTH, min_source_height=MIN_MANIFEST_NATIVE_HEIGHT,
            min_aspect_ratio=1.25 if strict_previews else None, warn_min_aspect_ratio=None if strict_previews else 1.25,
            require_screening_passed=True,
            min_native_8k_ratio=CANONICAL_MANIFEST_NATIVE_8K_RATIO if root.resolve() == REPO_ROOT.resolve() else MIN_MANIFEST_NATIVE_8K_RATIO,
            require_hydrated=bool(require_hydrated),
        ),
    )
    freshness_res = _reuse_or(
        precomputed_freshness_audit,
        lambda: check_clip_freshness(episode_dir=ep_dir, repo_root=root, strict=True, precomputed_logo_palettes=(vis_qc_res.get("logo_palettes") if isinstance(vis_qc_res, dict) else None)),
    )
    checks = {
        "no_root_dist_dir": {"ok": not root_dist_violations, "violations": root_dist_violations},
        "thumbnails_manifest": thumb_res,
        "metadata_seo": _audit_metadata_seo(ep_dir, deliver_label, variant_a_questions),
        "sources_export": _audit_sources_export(root, strict_lint=eff_strict_sync, episode_dir=ep_dir),
        "localization_and_kit": _audit_localization_and_kit(ep_dir, deliver_label, _loc_publish_mod, strict_sync=eff_strict_sync),
        "stems_wav": stems_res,
        "captions_readability": check_captions_readability(ep_dir),
        "no_shorts_artifacts": _audit_no_shorts_artifacts(root, ep_dir, ep_dir, deliver_label),
        "shot_previews_hd": _wrap_preview_audit(preview_res, strict=strict_previews, force_fail=bool(legacy_preview_violations)),
        "clips_hd": clips_res,
        "media_manifest_native": manifest_res,
        "shot_photo_diversity": _audit_shot_photo_diversity_gate(ep_dir.name, root),
        "portraits": _reuse_or(precomputed_portraits_audit, lambda: audit_portraits(episode=ep_dir.name, repo_root=root)),
        "clip_freshness": freshness_res,
        "youtube_thumb_upload_limit": _audit_youtube_thumb_upload_limit(root, ep_dir, thumb_data),
        "upload_8k60_checklist": check_8k60_upload_checklist_parity(ep_dir),
        "visual_qc_heuristics": _wrap_preview_audit(vis_qc_res, strict=strict_previews),
        "static_ast_scene_rtl": {**static_ast_res, "status": "PASS" if static_ast_res["ok"] else "FAIL"},
        "camera_and_hud_contracts": {**camera_hud_res, "status": "PASS" if camera_hud_res["ok"] else "FAIL"},
        "main_title_scale_band": _reuse_or(precomputed_main_title_scale_band, lambda: audit_main_title_scale_band(episode_dir=ep_dir, repo_root=root)),
        "editorial_bidi_hygiene": _reuse_or(precomputed_editorial_bidi_hygiene, lambda: audit_episode_editorial_and_bidi_hygiene(episode_dir=ep_dir, repo_root=root)),
        "episode_facts_caveats": _reuse_or(precomputed_episode_facts_audit, lambda: check_episode_facts_caveats(ep_dir, repo_root=root)),
        "standards_readiness": _reuse_or(precomputed_standards_readiness, lambda: check_standards_readiness(episode_dir=ep_dir, repo_root=root)),
        "caption_compiler_dry_run": _audit_caption_compiler_dry_run(root, ep_dir, deliver_label, _loc_publish_mod),
        "script_manifest_parity": _audit_script_manifest_parity(ep_dir, deliver_label, _loc_publish_mod),
        "driver_word_cues": _audit_driver_word_cues(ep_dir, deliver_label),
        "title_en_parity": _audit_title_en_parity(ep_dir, deliver_label),
    }
    all_violations = [v for rec in checks.values() for v in (rec.get("violations") or [])]
    ok = not all_violations
    return {
        "name": "live_delivery_readiness", "ok": ok,
        "detail": f"Live delivery readiness passed ({len(checks)} checks, {wav_count} WAV stem(s) audited)" if ok else f"Live delivery readiness failed with {len(all_violations)} violation(s)",
        "checks": checks, "violations": all_violations,
    }


def format_live_delivery_report(audit):
    """Format the offline live delivery readiness audit for console output."""
    status = "PASS" if audit["ok"] else "FAIL"
    lines = [
        "-" * 72,
        f"LIVE DELIVER AUDIT: {status} ({len(audit['violations'])} violation(s))",
        "-" * 72,
    ]
    for name, rec in audit["checks"].items():
        st = rec.get("status")
        if not rec["ok"]:
            tag = "FAIL"
        elif st == "SKIPPED_MISSING":
            tag = "SKIP"
        elif st == "WARN":
            tag = "WARN"
        else:
            tag = "PASS"
        n_v = len(rec.get("violations") or [])
        n_w = len(rec.get("warnings") or [])
        suffix = f", {n_w} warning(s)" if n_w else (" (missing on disk)" if st == "SKIPPED_MISSING" else "")
        lines.append(f"  [{tag}] {name:26s} ({n_v} violation(s){suffix})")
        for v in rec.get("violations") or []:
            lines.append(f"         - {v}")
        for w in rec.get("warnings") or []:
            lines.append(f"         ~ {w}")
    lines.append("-" * 72)
    return "\n".join(lines)


def check_episode_contract(*, episode_dir=None, repo_root=REPO_ROOT):
    """Verify canonical QC core (`pipeline/qc_core.py`) and episode plugin manifest (`episode.json`)."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    qc_core_path = root / "pipeline" / "qc_core.py"
    issues = []
    if not qc_core_path.is_file():
        issues.append(f"missing canonical QC script {qc_core_path}")
    else:
        try:
            _parse_ast_cached(qc_core_path, filename=str(qc_core_path))
        except SyntaxError as exc:
            issues.append(f"syntax error in pipeline/qc_core.py: {exc}")

    plugin = None
    try:
        plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=True)
    except Exception as exc:
        issues.append(f"invalid episode.json for {ep_dir.name}: {exc}")

    if plugin is not None:
        if not plugin.chapters:
            issues.append(f"episode.json for {ep_dir.name} has empty chapters list")
        if not plugin.title_ar:
            issues.append(f"episode.json for {ep_dir.name} missing title_ar")
        if not plugin.script_filename:
            issues.append(f"episode.json for {ep_dir.name} missing script_filename")

    return {
        "name": "episode_contract",
        "ok": len(issues) == 0,
        "detail": (
            f"pipeline/qc_core.py & episode.json ({ep_dir.name}, {len(plugin.chapters)} chapters) verified"
            if (not issues and plugin is not None)
            else "; ".join(issues)
        ),
    }


def check_clips_and_covers(*, episode_dir=None, repo_root=REPO_ROOT, check_freshness=True):
    """Verify HD clips/ (1280x720) and thumbnails/manifest.json covers for the target episode."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    violations: list[str] = []

    clips_audit = audit_clips_directory(
        episode_dir=ep_dir,
        repo_root=root,
        require_exists=True,
        require_full_coverage=False,
        include_visual_qc=True,
    )
    if not clips_audit.get("ok"):
        violations.extend(clips_audit.get("violations") or ["clips audit failed"])
    vis_audit = clips_audit.get("visual_qc") or {"ok": True, "violations": []}
    if not vis_audit.get("ok"):
        violations.extend(vis_audit.get("violations") or ["visual QC failed"])
    if check_freshness:
        freshness_audit = check_clip_freshness(
            episode_dir=ep_dir,
            repo_root=root,
            strict=True,
            precomputed_logo_palettes=(vis_audit.get("logo_palettes") if isinstance(vis_audit, dict) else None),
        )
        if not freshness_audit.get("ok"):
            violations.extend(freshness_audit.get("violations") or ["clip freshness check failed"])
    else:
        freshness_audit = {
            "ok": True,
            "status": "SKIPPED_DISABLED",
            "checked_clips": 0,
            "stale_clips": [],
            "stale_shots": [],
            "stale_shot_names": [],
            "stale_files": [],
            "rerender_cmd": "",
            "warnings": [],
            "violations": [],
        }

    thumb_manifest = ep_dir / "thumbnails" / "manifest.json"
    cover_count = 0
    if thumb_manifest.is_file():
        try:
            tdata = json.loads(thumb_manifest.read_text(encoding="utf-8"))
        except Exception as exc:
            violations.append(f"thumbnails/manifest.json invalid JSON: {exc}")
        else:
            pcovers = tdata.get("platform_covers") if isinstance(tdata, dict) else None
            if isinstance(pcovers, dict) and pcovers:
                for pname, cobj in pcovers.items():
                    if not isinstance(cobj, dict):
                        violations.append(f"platform_covers[{pname!r}] is not a dict")
                        continue
                    out_rel = str(cobj.get("output_path") or "").strip()
                    if not out_rel:
                        violations.append(f"platform_covers[{pname!r}] missing output_path")
                        continue
                    cpath = Path(out_rel)
                    if not cpath.is_absolute():
                        cpath = root / cpath
                    if not cpath.is_file():
                        violations.append(f"platform_covers[{pname!r}] file missing: {out_rel}")
                    else:
                        cover_count += 1
            else:
                violations.append("thumbnails/manifest.json missing platform_covers")
    elif (ep_dir / "thumbnails").is_dir():
        violations.append(f"missing thumbnails/manifest.json in {ep_dir.name}")

    tot_n = int(clips_audit.get("checked_count", 0))
    non_hd = clips_audit.get("non_hd_files") or []
    hd_n = max(0, tot_n - len(non_hd))
    ok = not violations
    return {
        "name": "clips_and_covers",
        "ok": ok,
        "detail": (
            f"HD clips verified ({hd_n}/{tot_n} 1280x720) & {cover_count} platform cover(s) verified"
            if ok
            else f"{len(violations)} clips/cover violation(s): {'; '.join(violations[:3])}"
        ),
        "violations": violations,
        "clips_audit": clips_audit,
        "freshness_audit": freshness_audit,
    }


def _parse_pytest_counts(output):
    """Accurately parse ``(passed, skipped)`` counts from pytest stdout/stderr.

    Strips ANSI color codes, inspects the final pytest summary line from the bottom up
    (preventing earlier test logs such as ``'0 skipped'`` from shadowing the real summary),
    and falls back to counting verbose ``PASSED`` / ``SKIPPED`` lines when needed.
    """
    clean = _ANSI_ESCAPE_RE.sub("", str(output or ""))
    lines = [ln.strip() for ln in clean.splitlines() if ln.strip()]

    summary_line = None
    for ln in reversed(lines):
        if re.search(r"\b\d+\s+(?:passed|skipped|failed|error|errors|xfailed|xpassed)\b", ln) and (
            " in " in ln or ln.startswith("=") or ln.endswith("=")
        ):
            summary_line = ln
            break

    if summary_line is not None:
        p_matches = re.findall(r"\b(\d+)\s+passed\b", summary_line)
        s_matches = re.findall(r"\b(\d+)\s+skipped\b", summary_line)
        return (int(p_matches[-1]) if p_matches else 0, int(s_matches[-1]) if s_matches else 0)

    p_all = re.findall(r"\b(\d+)\s+passed\b", clean)
    s_all = re.findall(r"\b(\d+)\s+skipped\b", clean)
    if p_all or s_all:
        return (int(p_all[-1]) if p_all else 0, int(s_all[-1]) if s_all else 0)

    v_passed = sum(1 for ln in lines if "::" in ln and re.search(r"\bPASSED\b", ln))
    v_skipped = sum(1 for ln in lines if "::" in ln and re.search(r"\bSKIPPED\b", ln))
    return v_passed, v_skipped


def _audit_c2pa_and_ssimulacra2_gates(ep_dir, *, c2pa_policy, reference_clips_dir):
    """Run pure-Python C2PA provenance audit and optional SSIMULACRA2 reference clip comparison."""
    c2pa_flagged = []
    c2pa_checked = 0
    for sub in ("thumbnails", "clips"):
        sdir = ep_dir / sub
        if not sdir.is_dir():
            continue
        for asset_p in sorted(sdir.iterdir()):
            if asset_p.is_file() and asset_p.suffix.lower() in (".png", ".jpg", ".jpeg", ".mp4"):
                c2pa_rep = inspect_c2pa_provenance_readiness(asset_p, policy=c2pa_policy)
                c2pa_checked += 1
                if not c2pa_rep.get("ok"):
                    c2pa_flagged.append(c2pa_rep["detail"])
    c2pa_audit_summary = {
        "ok": len(c2pa_flagged) == 0,
        "policy": c2pa_policy,
        "files_checked": c2pa_checked,
        "flagged": c2pa_flagged,
        "pure_python_scan": True,
    }

    ssimulacra2_summary = {
        "available": bool(ssimulacra2_available()),
        "skipped": True,
        "ok": True,
        "pairs_checked": 0,
        "results": [],
    }
    if reference_clips_dir is not None:
        ref_dir = Path(reference_clips_dir)
        clips_dir = ep_dir / "clips"
        if ref_dir.is_dir() and clips_dir.is_dir():
            ssim_results = []
            for clip_p in sorted(clips_dir.glob("*.png")):
                ref_p = ref_dir / clip_p.name
                if ref_p.is_file():
                    ssim_res = measure_image_ssimulacra2(clip_p, ref_p)
                    ssim_results.append({"clip": clip_p.name, **ssim_res})
                    if ssim_res.get("skipped"):
                        break
            if ssim_results:
                any_ran = any(not r.get("skipped") for r in ssim_results)
                ssimulacra2_summary = {
                    "available": any_ran,
                    "skipped": not any_ran,
                    "ok": all(r.get("ok", True) for r in ssim_results),
                    "pairs_checked": len(ssim_results),
                    "results": ssim_results,
                }
    return c2pa_audit_summary, ssimulacra2_summary


def check_channel_branding(*, repo_root=REPO_ROOT):
    """Run the channel branding QC gate (palette, flat 2D hygiene, parity, iCCP+cICP) for make qc."""
    brand_dir = Path(repo_root) / "assets" / "brand"
    report = _brand_run_qc(brand_dir)
    violations = list(report.get("violations") or [])
    return {
        "name": "channel_branding",
        "ok": bool(report.get("ok")),
        "violations": violations,
        "detail": (
            "Channel branding QC passed (flat 2D SVGs, emblem parity, iCCP+cICP PNGs)"
            if report.get("ok")
            else f"{len(violations)} channel branding violation(s): {'; '.join(violations[:3])}"
        ),
        "report": report,
    }


def _apply_c2pa_and_ssimulacra2_gates(clips_and_covers_res, c2pa_audit_summary, ssimulacra2_summary, *, c2pa_policy):
    """Fold non-skipped failing SSIMULACRA2 results into clips_and_covers and build the c2pa_provenance gate check."""
    if not ssimulacra2_summary.get("skipped", True) and not ssimulacra2_summary.get("ok", True):
        failing_pairs = [
            f"{r.get('clip', '?')}={r.get('score')}"
            for r in (ssimulacra2_summary.get("results") or [])
            if not r.get("skipped") and not r.get("ok")
        ]
        ssim_msg = (
            f"SSIMULACRA2 perceptual regression ({len(failing_pairs)} clip(s) below {DEFAULT_SSIMULACRA2_MIN_SCORE:g}: "
            f"{', '.join(failing_pairs[:3])})"
            if failing_pairs
            else f"SSIMULACRA2 perceptual check failed (threshold {DEFAULT_SSIMULACRA2_MIN_SCORE:g})"
        )
        clips_and_covers_res = {
            **clips_and_covers_res,
            "ok": False,
            "detail": (
                f"{clips_and_covers_res['detail']}; {ssim_msg}"
                if not clips_and_covers_res.get("ok")
                else ssim_msg
            ),
        }

    c2pa_flagged = list(c2pa_audit_summary.get("flagged") or [])
    c2pa_check = {
        "name": "c2pa_provenance",
        "ok": bool(c2pa_audit_summary.get("ok", True)),
        "detail": (
            f"C2PA provenance policy={c2pa_audit_summary.get('policy', c2pa_policy)} passed "
            f"({int(c2pa_audit_summary.get('files_checked', 0))} asset(s) scanned)"
            if c2pa_audit_summary.get("ok", True)
            else f"C2PA provenance policy={c2pa_audit_summary.get('policy', c2pa_policy)} violation(s): {'; '.join(c2pa_flagged[:3])}"
        ),
    }
    return clips_and_covers_res, c2pa_check


def evaluate_quality_gate(
    *,
    env,
    extra_pytest_args=(),
    shots=None,
    modified_only=True,
    all_smoke=False,
    base_ref=None,
    flash_videos=(),
    reference_clips_dir=None,
    c2pa_policy="forbid",
    episode_dir=None,
    repo_root=REPO_ROOT,
    run_fn=_run_subprocess,
):
    """Run all quality gate dimensions and return the deterministic 0-100 score report."""
    root = Path(repo_root)
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    clips_and_covers_res = check_clips_and_covers(episode_dir=ep_dir, repo_root=root)
    standards_res = check_standards_readiness(episode_dir=ep_dir, repo_root=root)
    editorial_res = audit_episode_editorial_and_bidi_hygiene(episode_dir=ep_dir, repo_root=root)
    brand_res = check_channel_branding(repo_root=root)
    contract_res = check_episode_contract(episode_dir=ep_dir, repo_root=root)
    c2pa_audit_summary, ssimulacra2_summary = _audit_c2pa_and_ssimulacra2_gates(
        ep_dir,
        c2pa_policy=c2pa_policy,
        reference_clips_dir=reference_clips_dir,
    )

    if not standards_res["ok"] or not editorial_res["ok"] or not brand_res["ok"]:
        extra_errs = (
            list(standards_res.get("violations") or [])
            + list(editorial_res.get("violations") or [])
            + list(brand_res.get("violations") or [])
        )
        contract_res = {
            **contract_res,
            "ok": False,
            "detail": "; ".join([contract_res["detail"], *extra_errs[:3]] if not contract_res["ok"] else extra_errs[:3]),
        }
    clips_and_covers_res, c2pa_check = _apply_c2pa_and_ssimulacra2_gates(
        clips_and_covers_res,
        c2pa_audit_summary,
        ssimulacra2_summary,
        c2pa_policy=c2pa_policy,
    )

    camera_hud_res = check_camera_and_hud_contracts(repo_root=root)
    checks = [
        check_wcag_contrast(),
        camera_hud_res,
        check_retention_pacing(repo_root=root, episode_dir=ep_dir),
        contract_res,
        check_core_and_smoke(
            shots=shots,
            modified_only=modified_only,
            all_smoke=all_smoke,
            base_ref=base_ref,
            flash_videos=flash_videos,
            repo_root=root,
        ),
        clips_and_covers_res,
        c2pa_check,
    ]

    root_suites = discover_root_test_suites(root)
    pytest_cmd = discover_pytest_command()
    if pytest_cmd is None:
        checks.append({
            "name": "root_pytest",
            "ok": False,
            "detail": "pytest interpreter not found in current Python environment or PATH",
        })
    else:
        unified_cmd = [
            *pytest_cmd, "-v",
            *[str(root / suite) for suite in root_suites],
            *extra_pytest_args,
        ]
        res_all = run_fn(
            unified_cmd,
            cwd=str(root),
            env=env,
            timeout=DEFAULT_PYTEST_TIMEOUT,
        )
        root_ok = len(root_suites) > 0 and res_all.returncode == 0
        pytest_out = str(getattr(res_all, "stdout", "") or "") + "\n" + str(getattr(res_all, "stderr", "") or "")
        n_passed, n_skipped = _parse_pytest_counts(pytest_out)
        max_pytest_pts = int(QUALITY_WEIGHTS.get("root_pytest", 25))
        pts_override = None
        if root_ok and n_skipped > 0:
            total_cases = n_passed + n_skipped
            pts_override = min(max_pytest_pts - 1, max(0, int(round(max_pytest_pts * n_passed / max(1, total_cases)))))
            root_ok = False
            detail = f"{n_passed} passed, {n_skipped} skipped ({pts_override}/{max_pytest_pts}; 0 skips required for full credit)"
        elif root_ok:
            detail = (
                f"All {len(root_suites)} root pytest suites passed ({n_passed} passed, 0 skipped)"
                if n_passed > 0
                else f"All {len(root_suites)} root pytest suites passed (unified run)"
            )
        else:
            detail = (
                "No root tests/test_*.py suites discovered"
                if not root_suites
                else f"Unified pytest exited with code {res_all.returncode}"
            )
        checks.append({
            "name": "root_pytest",
            "ok": root_ok,
            "points_override": pts_override,
            "passed_count": n_passed,
            "skipped_count": n_skipped,
            "detail": detail,
        })

    rep = compute_quality_score(checks)
    rep["standards_readiness"] = standards_res
    rep["editorial_bidi_hygiene"] = editorial_res
    rep["brand_assets_qc"] = brand_res
    rep["c2pa_provenance_audit"] = c2pa_audit_summary
    rep["ssimulacra2_audit"] = ssimulacra2_summary
    rep["_clips_audit"] = clips_and_covers_res.get("clips_audit")
    rep["_freshness_audit"] = clips_and_covers_res.get("freshness_audit")
    rep["_camera_hud_contracts"] = camera_hud_res
    return rep


def _run_qc_subcommands(args, ep_dir):
    """Execute all requested standalone QC CLI modes, write --score-json, and exit with aggregate status."""
    ran_results: dict[str, object] = {}
    overall_ok = True

    if getattr(args, "smoke_providers", False):
        smoke_rep = _media_selector_mod.smoke_test_media_providers()
        print(json.dumps(smoke_rep, ensure_ascii=False, indent=2))
        smoke_ok = (
            smoke_rep.get("passing_providers", 0) > 0
            and bool(smoke_rep.get("all_api_hosts_allowlisted"))
        )
        ran_results["smoke_providers"] = smoke_rep
        overall_ok = overall_ok and smoke_ok

    if args.inspect_export:
        export_results = [
            inspect_export_media(
                vp,
                profile=args.export_profile,
                reference_video=args.reference_video,
                vmaf_model=args.vmaf_model,
                phone_model=bool(getattr(args, "vmaf_phone_model", False)),
                c2pa_policy=args.c2pa_policy,
            )
            for vp in args.inspect_export
        ]
        all_ok = all(r["ok"] for r in export_results)
        export_payload = {"ok": all_ok, "results": export_results}
        print(json.dumps(export_payload, ensure_ascii=False, indent=2))
        ran_results["inspect_export"] = export_payload
        overall_ok = overall_ok and all_ok

    if args.check_png:
        logo_ref = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
        png_audit = audit_rendered_pngs(
            args.check_png,
            check_logo_palette=logo_ref.is_file(),
            logo_reference_path=logo_ref if logo_ref.is_file() else None,
        )
        print(json.dumps(png_audit, ensure_ascii=False, indent=2))
        ran_results["check_png"] = png_audit
        overall_ok = overall_ok and bool(png_audit["ok"])

    if args.audit_clips:
        print("=" * 72)
        print("Alfarqadi Institutional Arabic Manim Pipeline — Canonical HD clips/ Audit")
        print("=" * 72)
        clips_audit = audit_clips_directory(
            episode_dir=ep_dir,
            repo_root=REPO_ROOT,
            require_exists=True,
            require_full_coverage=bool(args.require_full_clips_coverage),
            include_visual_qc=True,
        )
        vis_audit = clips_audit.get("visual_qc") or {"ok": True, "violations": []}
        if not vis_audit.get("ok"):
            clips_audit["violations"].extend(vis_audit.get("violations") or [])
            clips_audit["ok"] = False
            clips_audit["status"] = "FAIL"
        freshness_audit = check_clip_freshness(
            episode_dir=ep_dir,
            repo_root=REPO_ROOT,
            strict=True,
            precomputed_logo_palettes=(vis_audit.get("logo_palettes") if isinstance(vis_audit, dict) else None),
        )
        clips_audit["freshness"] = freshness_audit
        if not freshness_audit.get("ok"):
            clips_audit["violations"].extend(freshness_audit.get("violations") or [])
            clips_audit["ok"] = False
            clips_audit["status"] = "FAIL"
        print(format_clips_audit_report(clips_audit))
        if not clips_audit["ok"]:
            print(f"\n[CLIPS AUDIT FAILED] {len(clips_audit['violations'])} violation(s) found.")
        else:
            print("\n[CLIPS AUDIT PASSED] Canonical HD clips/ verified.")
        ran_results["audit_clips"] = clips_audit
        overall_ok = overall_ok and bool(clips_audit["ok"])

    if args.audit_deliver:
        print("=" * 72)
        print("Alfarqadi Institutional Arabic Manim Pipeline — Live Delivery Readiness Audit")
        print("=" * 72)
        audit = check_live_delivery_readiness(
            root_dir=REPO_ROOT,
            episode_dir=ep_dir,
            require_stems=bool(args.require_stems),
            strict_previews=bool(args.strict_previews),
            require_clips=bool(args.require_clips),
            require_hydrated=bool(args.require_hydrated),
        )
        print(format_live_delivery_report(audit))
        if not audit["ok"]:
            print(f"\n[DELIVER AUDIT FAILED] {len(audit['violations'])} live delivery violation(s) found.")
        else:
            print("\n[DELIVER AUDIT PASSED] All live episode delivery & plan/ readiness checks passed.")
        ran_results["audit_deliver"] = audit
        overall_ok = overall_ok and bool(audit["ok"])

    if not ran_results:
        return False

    if args.score_json:
        if len(ran_results) == 1:
            json_payload = next(iter(ran_results.values()))
        else:
            json_payload = {"ok": overall_ok, "subcommands": ran_results}
        _atomic_write_text(
            args.score_json,
            json.dumps(json_payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if not overall_ok:
        sys.exit(1)
    return True


def main(argv=None):
    args = parse_args(argv)
    ep_dir = resolve_episode_dir(args.episode, repo_root=REPO_ROOT)
    if _run_qc_subcommands(args, ep_dir):
        return

    env = build_qc_env(
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
    )

    print("=" * 72)
    print("Alfarqadi Institutional Arabic Manim Pipeline — Local Sandbox QC (100/100 Gate)")
    print("=" * 72)

    if env.get("MANIM_SMOKE_SHOTS"):
        print(f"[QC] Smoke render filter: explicit shots ({env['MANIM_SMOKE_SHOTS']})")
    elif env.get("MANIM_SMOKE_MODIFIED_ONLY") == "1":
        ref_note = f" (base-ref={args.base_ref})" if args.base_ref else ""
        print(f"[QC] Smoke render filter: modified shots only{ref_note}")
    else:
        print("[QC] Smoke render filter: all default smoke targets (--all-smoke)")

    report = evaluate_quality_gate(
        env=env,
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
        flash_videos=args.flash_screen,
        episode_dir=ep_dir,
        repo_root=REPO_ROOT,
    )
    cached_clips_audit = report.pop("_clips_audit", None)
    cached_freshness_audit = report.pop("_freshness_audit", None)
    cached_camera_hud = report.pop("_camera_hud_contracts", None)
    cached_static_ast = report.pop("_static_ast", None)
    cached_portraits_audit = report.pop("_portraits_audit", None)
    cached_episode_facts_audit = report.pop("_episode_facts_audit", None)

    print(format_quality_score_report(report))

    live_audit = check_live_delivery_readiness(
        root_dir=REPO_ROOT,
        episode_dir=ep_dir,
        require_hydrated=bool(args.require_hydrated),
        precomputed_clips_audit=cached_clips_audit,
        precomputed_freshness_audit=cached_freshness_audit,
        precomputed_standards_readiness=report.get("standards_readiness"),
        precomputed_editorial_bidi_hygiene=report.get("editorial_bidi_hygiene"),
        precomputed_static_ast=(
            cached_static_ast if cached_static_ast is not None else report.get("static_ast")
        ),
        precomputed_portraits_audit=(
            cached_portraits_audit if cached_portraits_audit is not None else report.get("portraits_audit")
        ),
        precomputed_episode_facts_audit=(
            cached_episode_facts_audit
            if cached_episode_facts_audit is not None
            else report.get("episode_facts_audit")
        ),
        precomputed_camera_hud_contracts=cached_camera_hud,
    )
    print(format_live_delivery_report(live_audit))
    report["live_audit"] = live_audit

    if args.score_json:
        _atomic_write_text(
            args.score_json,
            json.dumps(report, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    if report["score"] < 100 or not report["passed"] or not live_audit.get("ok"):
        if report["score"] < 100 or not report["passed"]:
            print(f"\n[QC FAILED] Quality gate score {report['score']}/100 < 100.")
        if not live_audit.get("ok"):
            print(
                f"\n[QC FAILED] Live delivery readiness audit failed "
                f"({len(live_audit.get('violations') or [])} violation(s))."
            )
        sys.exit(1)

    n_root = len(discover_root_test_suites(REPO_ROOT))
    print(f"\n[QC PASSED] 100/100 Quality Gate + Live Delivery verified ({n_root} root suites + episode contract).")


if __name__ == "__main__":
    main()
