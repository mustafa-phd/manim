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
import contextlib
import copy
from concurrent.futures import ThreadPoolExecutor
import hashlib
import importlib
import importlib.util
import io
import json
import math
import os
import re
import shutil
import site
import statistics
import struct
import subprocess
import sys
import tempfile
import weakref
from pathlib import Path

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components import tokens as _theme_tokens
from components.cues import (
    _next_shot_boundary as _next_shot_boundary,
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
from pipeline.localization_and_publish import (
    audit_localized_description_parity as _audit_localized_description_parity,
    audit_youtube_paste_readiness as _audit_youtube_paste_readiness,
    extract_metadata_seo_section as _extract_metadata_seo_section,
    extract_primary_title_and_opening as _extract_primary_title_and_opening,
    extract_tags_from_metadata as _extract_tags_from_metadata,
    validate_youtube_upload_limits,
)
from pipeline import media_selector as _media_selector_mod
from pipeline import sources_tool as _sources_tool_mod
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
    CANONICAL_MANIFEST_NATIVE_8K_RATIO,
    DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT,
    MAX_CAPTION_DUR_S,
    MAX_CHAPTER_TITLE_CHARS,
    MAX_CHAPTER_TITLE_WORDS,
    MAX_IMAGE_PIXELS as MAX_IMAGE_PIXELS,
    MAX_YT_DESCRIPTION_CHARS,
    MAX_YT_TAGS_CHARS as MAX_YT_TAGS_CHARS,
    MAX_YT_THUMBNAIL_BYTES as MAX_YT_THUMBNAIL_BYTES,
    MAX_YT_TITLE_CHARS,
    MIN_CAPTION_DUR_S,
    MIN_CAPTION_GAP_S,
    MIN_MANIFEST_NATIVE_8K_RATIO,
    MIN_MANIFEST_NATIVE_HEIGHT,
    MIN_MANIFEST_NATIVE_WIDTH,
    PNG_CICP_SRGB_PAYLOAD,
    STRICT_8K_NATIVE_HEIGHT,  # noqa: F401
    STRICT_8K_NATIVE_WIDTH,  # noqa: F401
    URL_STRIP_RE as _URL_STRIP_RE,
    ARABIC_DIACRITICS_RE,
    atomic_write_json,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffmpeg_has_feature as _common_ffmpeg_has_feature,
    ffprobe_json as _common_ffprobe_json,
    parse_ast_and_source_cached as _parse_ast_and_source_cached,
    parse_ast_cached as _parse_ast_cached,
    parse_frame_rate as _common_parse_frame_rate,
    project_export_profile,
    read_json_file,
    read_png_dimensions,
    resolve_export_profile,
    run_subprocess as _common_run_subprocess,
    safe_float as _common_safe_float,
    safe_int as _common_safe_int,
    safe_open_image,
    sha256_file,
    stable_json_digest,
)
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    resolve_contained_episode_file,
    find_sources_qa_leaks as _find_sources_qa_leaks,
    is_bare_homepage_url as _is_bare_homepage_url,
    load_episode_config,
    load_episode_facts,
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
    DEFAULT_FLASH_SCREEN as DEFAULT_FLASH_SCREEN,
    SRGB_LIN_LUT as SRGB_LIN_LUT,
    analyze_rgb_frames_numpy as analyze_rgb_frames_numpy,
    grid_block_slices as grid_block_slices,
    iter_episode_term_rules,
    resolve_flash_sample_fps as resolve_flash_sample_fps,
    safe_ffmpeg_io_path,
    stream_rgb24_frames as stream_rgb24_frames,
    worst_1s_opposing_transitions as worst_1s_opposing_transitions,
    analyze_rgb_frames as analyze_rgb_frames,
    evaluate_export_encoding as _core_evaluate_export_encoding,
    flash_screen as flash_screen,
    inspect_c2pa_jumbf as _inspect_c2pa_jumbf,
    inspect_mp4 as _inspect_mp4,
    measure_loudness as _core_measure_loudness,
    probe_keyframes as probe_keyframes,
    get_compiled_episode_term_rules as _core_get_compiled_episode_term_rules,
    scan_editorial_policy_text,
)
from pipeline.shot_discovery import (
    discover_shot_classes as _discover_shot_classes,
    extract_episode_shot_cuts as _extract_episode_shot_cuts,
)

_bootstrap_cli_package(__package__, __file__)


def _resolve_ep_dir(episode_dir, root: Path) -> Path:
    """Resolve explicit `episode_dir` or fall back to the repo's default episode directory."""
    return Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)


def _audit_result(violations, *, warnings=None, **extra) -> dict:
    """Build a canonical QC audit result dictionary with consistent ok/status/violations keys."""
    if warnings is not None:
        status = "FAIL" if violations else ("WARN" if warnings else "PASS")
        return {"ok": not violations, "status": status, "warnings": warnings, **extra, "violations": violations}
    return {"ok": not violations, "status": "PASS" if not violations else "FAIL", **extra, "violations": violations}


def _qc_rel_dirs(target_dirs, root: Path) -> list[str]:
    """Normalize existing target paths to POSIX paths relative to `root` for git CLI invocations."""
    rel_dirs: list[str] = []
    root_res = root.resolve()
    for d in target_dirs:
        p = Path(d)
        if not p.exists():
            continue
        try:
            rel_dirs.append(p.resolve().relative_to(root_res).as_posix())
        except ValueError:
            rel_dirs.append(str(p))
    return rel_dirs


def _qc_git_run(args: list[str], repo_root: Path, *, timeout: float = 10.0, text: bool = True, input_bytes=None):
    """Run a git subprocess under `repo_root`, returning None on OS/subprocess error or non-zero exit."""
    try:
        proc = _common_run_subprocess(
            ["git", *args],
            cwd=str(repo_root),
            check=False,
            text=text,
            input=input_bytes,
            timeout=timeout,
        )
    except (FileNotFoundError, OSError, subprocess.SubprocessError):
        return None
    return proc if proc.returncode == 0 else None


def discover_root_test_suites(repo_root=REPO_ROOT):
    """Dynamically discover all root `tests/test_*.py` suites in sorted POSIX order."""
    root = Path(repo_root)
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return ()
    return tuple(p.relative_to(root).as_posix() for p in sorted(tests_dir.glob("test_*.py")) if p.is_file())


DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_SOURCES_TIMEOUT = 60

MAX_MOBILE_TITLE_EN_CHARS = 60
MAX_SDH_GAP_S = 900.0
EXPECTED_PREVIEW_SIZE = (1280, 720)
_SELF_REFERENTIAL_REPO_PATTERNS = ("github.com/mustafa-phd/manim", "raw.githubusercontent.com/mustafa-phd/manim",)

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
_REVERSED_ARABIC_DATE_RE = re.compile(r"(?<=[\u0600-\u06FF]\s)\d{4}/\d{1,2}/\d{1,2}(?=\s[\u0600-\u06FF])")
_LATIN_QUESTION_ADJ_ARABIC_RE = re.compile(r"(?:[\u0600-\u06FF]\s*\?+|\?+\s*[\u0600-\u06FF])")
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
_ARABIC_CUE_PUNCT = "،.؛:؟!«»()[]—-\"'"
_CHAPTER_CLASS_RE = re.compile(r"^Chapter(\d+)$")
_CH_WORD_CUES_NAME_RE = re.compile(r"^CH(\d+)_WORD_CUES$")
_BEAT_CUE_KEY_RE = re.compile(r"^(.+?)([.:])beat(\d+)$")
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}")
_STEP_CUE_KEY_RE = re.compile(r"^(?:[Ss]\d+[A-Za-z]?\d*[:.]|ch\d+\.)")
CLIP_FLAT_BG_MARGIN_PX = 36
CLIP_FLAT_BG_MIN_GRADIENT = 0.065
CLIP_MIN_MEAN_LUMINANCE = 15.0
CLIP_MIN_OUTER_MARGIN_LUMINANCE = 10.0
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


_QC_CLI_ARG_SPECS = (
    (("--shots",), {"action": "append", "help": "Render smoke frames ONLY for specified shot class(es) (comma-separated or repeated)."}),
    (("--modified-only",), {"action": "store_true", "default": True, "help": "Render smoke frames ONLY for shots modified in git diff (default)."}),
    (("--all-smoke",), {"action": "store_true", "help": "Override modified-only mode and render all default representative smoke stills."}),
    (("--base-ref",), {"help": "Optional git ref (e.g. HEAD, origin/main, HEAD~1) for modified-shot detection."}),
    (("--flash-screen",), {"action": "append", "default": [], "help": "Optional video file(s) to screen for WCAG 2.2 SC 2.3.1 general & saturated-red flashes."}),
    (("--score-json",), {"help": "Optional path to write structured 0-100 quality gate breakdown JSON."}),
    (("--episode",), {"default": None, "help": f"Episode slug under videos/ or explicit path (default: {DEFAULT_EPISODE_SLUG})."}),
    (("--check-png",), {"action": "append", "default": [], "help": "Optional rendered PNG path(s) to audit for #12002B indigo dominance (Manim-free)."}),
    (("--audit-deliver", "--audit-dist"), {"dest": "audit_deliver", "action": "store_true", "help": "Run offline live episode delivery (videos/<episode>/) & plan/ readiness audit as a hard failing gate."}),
    (("--inspect-export",), {"action": "append", "default": [], "help": "Optional rendered MP4 export path(s) to verify via ffprobe + ebur128 + MP4 atom QC gate."}),
    (("--export-profile",), {"default": None, "help": "Optional 16:9 export profile for --inspect-export (youtube-8k60 / youtube or facebook-1080p60 / facebook)."}),
    (("--reference-video",), {"default": None, "help": "Optional reference/mezzanine video path for SDR VMAF and XPSNR perceptual scoring during --inspect-export."}),
    (("--vmaf-model",), {"default": "auto", "help": "SDR VMAF model selection for --inspect-export (auto, sdr_4k, sdr_hd, built-in model version ID, or explicit filesystem model path)."}),
    (("--vmaf-phone-model",), {"action": "store_true", "help": "Enable VMAF phone viewing transform (enable_transform=true) during --inspect-export."}),
    (("--c2pa-policy",), {"choices": VALID_C2PA_POLICIES, "default": "forbid", "help": "C2PA Content Credentials policy for --inspect-export (default: forbid to prevent unintended uneditable YouTube AI labels)."}),
    (("--require-stems",), {"action": "store_true", "help": "Fail --audit-dist when dubbing WAV stems are missing on disk."}),
    (("--strict-previews",), {"action": "store_true", "help": "Fail --audit-dist when any videos/<episode>/clips/*.png preview fails HD or visual QC."}),
    (("--audit-clips",), {"action": "store_true", "help": "Verify videos/<episode>/clips/ exists, every PNG is exact HD 1280x720, and report coverage against all declared shot Scenes."}),
    (("--smoke-providers",), {"action": "store_true", "help": "Opt-in local live-smoke check for active API-backed media domain providers (never run in CI)."}),
    (("--require-clips",), {"action": "store_true", "help": "Fail --audit-dist when videos/<episode>/clips/ is missing, empty, or lacks full Scene coverage."}),
    (("--require-full-clips-coverage",), {"action": "store_true", "help": "Fail --audit-clips unless 100%% of declared Scene subclasses in chapters/shots*.py have an HD PNG in clips/."}),
    (("--check-clip-ocr",), {"action": "store_true", "default": None, "help": "Force fail-closed OCR foreign-signage screening on rendered HD clip PNGs during --audit-clips / --audit-deliver (enabled by default for --audit-deliver and when tesseract is on PATH)."}),
    (("--no-check-clip-ocr",), {"dest": "check_clip_ocr", "action": "store_false", "help": "Explicitly opt out of clip-level OCR screening for local dev runs."}),
    (("--require-hydrated",), {"action": "store_true", "default": None, "help": "Fail --audit-deliver when any remote media manifest plate is missing on disk under assets/real/ (enabled by default for --audit-deliver)."}),
    (("--no-require-hydrated",), {"dest": "require_hydrated", "action": "store_false", "help": "Explicitly opt out of local assets/real/ hydration enforcement during --audit-deliver for local dev runs."}),
    (("--static-only",), {"action": "store_true", "help": "Explicitly opt out of runtime media binaries (manim UI tracks, ffmpeg libx265/aac encoders, tesseract clip OCR) during --audit-deliver for fast static-only local iteration."}),
)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run local sandbox QC for the institutional Arabic Manim pipeline.")
    for flags, kwargs in _QC_CLI_ARG_SPECS:
        parser.add_argument(*flags, **kwargs)
    args = parser.parse_args(argv)
    if args.audit_deliver:
        if args.static_only:
            if args.check_clip_ocr is None:
                args.check_clip_ocr = False
            if args.require_hydrated is None:
                args.require_hydrated = False
        else:
            if args.check_clip_ocr is None:
                args.check_clip_ocr = True
            if args.require_hydrated is None:
                args.require_hydrated = True
    else:
        if args.check_clip_ocr is None:
            args.check_clip_ocr = False if args.static_only else (True if args.audit_clips else bool(shutil.which("tesseract")))
        if args.require_hydrated is None:
            args.require_hydrated = False
    return args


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
        res = _core_measure_loudness(video_path, timeout=timeout, include_silence=True, silence_d=silence_d)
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
        "phase_correlation_mean": res.get("phase_correlation_mean"),
        "dc_offset": res.get("dc_offset"),
        "flat_factor": res.get("flat_factor"),
        "peak_level_db": res.get("peak_level_db"),
        "silence": list(res.get("silence") or []),
    }


def _measure_export_loudness(video_path, timeout=DEFAULT_QC_FFMPEG_TIMEOUT):
    """Measure integrated LUFS, LRA, True Peak, short-term/momentary max, phase, DC offset, and clipping via `qc_core`."""
    res = measure_audio_loudness_and_silence(video_path, timeout=timeout)
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
        "short_term_max_lufs": res.get("short_term_max_lufs"),
        "momentary_max_lufs": res.get("momentary_max_lufs"),
        "lra_applicable": bool(res.get("lra_applicable", True)),
        "phase_correlation_mean": res.get("phase_correlation_mean"),
        "dc_offset": res.get("dc_offset"),
        "flat_factor": res.get("flat_factor"),
        "peak_level_db": res.get("peak_level_db"),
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


def _build_perceptual_qc_filtergraph(
    *,
    metric_filter: str,
    dist_input: str,
    ref_input: str,
    metric_input_order: tuple[str, str],
) -> str:
    """Build a canonical SDR BT.709 cross-resolution perceptual QC filtergraph.

    Normalizes both distorted and reference streams with ``settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p``,
    scales distorted to reference via ``scale2ref=flags=bicubic``, and wires the final metric filter
    using the requested pad order (``('dist', 'ref')`` for ``libvmaf``, ``('ref', 'dist')`` for ``xpsnr``).
    """
    norm = "settb=AVTB,setpts=PTS-STARTPTS,format=yuv420p"
    first_pad, second_pad = metric_input_order
    return (
        f"[{dist_input}]{norm}[dist0];"
        f"[{ref_input}]{norm}[ref0];"
        "[dist0][ref0]scale2ref=flags=bicubic[dist][ref];"
        f"[{first_pad}][{second_pad}]{metric_filter}"
    )


def measure_video_vmaf(
    distorted_path, reference_path, *, min_vmaf=DEFAULT_VMAF_MIN_SCORE, model="auto",
    phone_model=False, width=None, height=None, timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
):
    """Measure perceptual SDR VMAF score between distorted and reference videos."""
    d_path, r_path = Path(distorted_path), Path(reference_path)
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
            "available": False, "skipped": True, "ok": True, "score": None, "min_vmaf": float(min_vmaf),
            "models": selected_models, "phone_model": bool(phone_model), "scores_by_model": {},
            "detail": "libvmaf filter unavailable in headless FFmpeg; VMAF check skipped",
        }

    scores_by_model = {}
    with tempfile.TemporaryDirectory(prefix="qc_vmaf_") as tmpdir:
        for idx, model_name in enumerate(selected_models):
            log_path = Path(tmpdir) / f"vmaf_{idx}.json"
            escaped_log = escape_ffmpeg_filter_path(log_path)
            if _is_builtin_vmaf_model(model_name):
                model_opt = f"version={_validate_builtin_vmaf_model(model_name)}"
            else:
                escaped_model = escape_ffmpeg_filter_path(model_name)
                if phone_model:
                    escaped_model = escaped_model.replace("\\'", "'\\''")
                model_opt = f"path={escaped_model}"
            if phone_model:
                model_opt = f"'{model_opt}\\:enable_transform=true'"
            lavfi = _build_perceptual_qc_filtergraph(
                metric_filter=f"libvmaf=model={model_opt}:log_fmt=json:log_path={escaped_log}",
                dist_input="0:v",
                ref_input="1:v",
                metric_input_order=("dist", "ref"),
            )
            cmd = [
                "ffmpeg", "-hide_banner", "-nostats",
                "-protocol_whitelist", "file,pipe", "-i", safe_ffmpeg_io_path(d_path),
                "-protocol_whitelist", "file,pipe", "-i", safe_ffmpeg_io_path(r_path),
                "-lavfi", lavfi, "-f", "null", "-",
            ]
            res = _common_run_subprocess(cmd, check=False, timeout=timeout)
            if res.returncode != 0 or not log_path.is_file():
                raise RuntimeError(f"FFmpeg libvmaf ({model_name}) failed: {(res.stderr or '').strip()[-400:]}")
            payload = read_json_file(log_path)
            m_score = _safe_float(((payload.get("pooled_metrics") or {}).get("vmaf") or {}).get("mean"))
            if m_score is None:
                raise RuntimeError(f"Unable to parse pooled_metrics.vmaf.mean from libvmaf JSON output ({model_name})")
            scores_by_model[model_name] = round(m_score, 3)

    score = min(scores_by_model.values())
    ok = score >= float(min_vmaf)
    model_summary = ", ".join(f"{k}={v:.2f}" for k, v in scores_by_model.items())
    return {
        "available": True, "skipped": False, "ok": ok, "score": round(score, 3), "min_vmaf": float(min_vmaf),
        "models": selected_models, "phone_model": bool(phone_model), "scores_by_model": scores_by_model,
        "detail": f"VMAF={score:.2f} {'>=' if ok else '<'} {float(min_vmaf):.1f} ({model_summary})",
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
        safe_ffmpeg_io_path(r_path),
        "-protocol_whitelist",
        "file,pipe",
        "-i",
        safe_ffmpeg_io_path(d_path),
        "-lavfi",
        _build_perceptual_qc_filtergraph(
            metric_filter="xpsnr",
            dist_input="1:v",
            ref_input="0:v",
            metric_input_order=("ref", "dist"),
        ),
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
    """Audit C2PA Content Credentials provenance via pure-Python JUMBF scanning + optional `c2patool`."""
    pol = "forbid" if policy is None else (policy.strip().lower() if isinstance(policy, str) else "")
    if pol not in VALID_C2PA_POLICIES:
        raise ValueError(f"Unsupported C2PA policy {policy!r}; expected one of: {', '.join(repr(p) for p in VALID_C2PA_POLICIES)}")

    c2pa_bin = shutil.which("c2patool")
    base_res = {"standard": "C2PA 2.x Content Credentials", "policy": pol, "pure_python_scan": True, "tool_available": bool(c2pa_bin)}
    if video_path is None:
        return {
            **base_res, "ok": True, "manifest_present": None, "triggers_youtube_ai_label": False, "jumbf_markers": [],
            "detail": (
                f"C2PA provenance auditing active (pure-Python JUMBF scanner + {c2pa_bin})"
                if c2pa_bin else "C2PA provenance auditing active via pure-Python JUMBF scanner (c2patool optional)"
            ),
        }

    p = Path(video_path).resolve()
    if not p.is_file():
        return {
            **base_res, "ok": False, "manifest_present": False, "triggers_youtube_ai_label": False,
            "jumbf_markers": [], "detail": f"C2PA target file not found: {p}",
        }

    jumbf_res = _inspect_c2pa_jumbf(p)
    jumbf_markers = list(jumbf_res.get("markers") or [])
    has_manifest = bool(jumbf_res.get("has_c2pa"))
    if c2pa_bin:
        with contextlib.suppress(FileNotFoundError, OSError, subprocess.SubprocessError):
            res = _common_run_subprocess([c2pa_bin, str(p)], check=False, timeout=timeout)
            if res.returncode == 0 and bool((res.stdout or "").strip()):
                has_manifest = True

    if pol == "forbid":
        ok = not has_manifest
        detail = (
            f"C2PA provenance markers detected on {p.name} ({', '.join(jumbf_markers) or 'c2patool'}): "
            "will trigger YouTube's automatic uneditable AI disclosure label"
            if has_manifest else f"No embedded C2PA JUMBF markers found on {p.name} (safe from unintended YouTube AI label)"
        )
    elif pol == "require":
        ok = has_manifest
        detail = f"C2PA provenance manifest verified on {p.name}" if has_manifest else f"Required C2PA provenance manifest missing on {p.name}"
    else:
        ok = True
        detail = (
            f"C2PA provenance markers present on {p.name} (note: triggers YouTube uneditable AI label)"
            if has_manifest else f"No embedded C2PA JUMBF markers found on {p.name}"
        )
    return {
        **base_res, "ok": ok, "manifest_present": has_manifest,
        "triggers_youtube_ai_label": has_manifest, "jumbf_markers": jumbf_markers, "detail": detail,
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
        "warnings": list(core_report.get("warnings") or []),
        "metrics": {**core_report["metrics"], **extra_metrics},
    }


_DEFAULT_PROBE_EXPORT_STREAMS = _probe_export_streams


def inspect_export_media(
    video_path, *, profile=None, reference_video=None, vmaf_model="auto", phone_model=False,
    c2pa_policy="forbid", check_loudness=True, check_keyframes=True, check_bitrate=True,
    check_flash=None, check_vmaf=None, check_xpsnr=None, check_c2pa=True,
    timeout=DEFAULT_FFPROBE_TIMEOUT, loudness_timeout=DEFAULT_QC_FFMPEG_TIMEOUT,
):
    """Empirically verify a rendered MP4 export via ffprobe, MP4 atom scan, ebur128,
    WCAG 2.2 SC 2.3.1 flash screening, SDR VMAF, XPSNR, and pure-Python C2PA JUMBF audit."""
    p = Path(video_path)
    if not p.is_file():
        raise FileNotFoundError(f"Export media file not found: {p}")
    resolve_export_profile(profile, view="qc_local", allow_auto=False)

    probe_payload = _probe_export_streams(p, timeout=timeout)
    streams = probe_payload.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    has_video = v_stream is not None
    has_audio = any(s.get("codec_type") == "audio" for s in streams)

    keyframe_info = probe_keyframes(p, timeout=loudness_timeout) if (check_keyframes and has_video) else None
    container_info = _inspect_mp4(p) if p.suffix.lower() in (".mp4", ".mov", ".m4v") else None
    loudness_info = _measure_export_loudness(p, timeout=loudness_timeout) if (check_loudness and has_audio) else None

    should_flash = (
        check_flash if check_flash is not None
        else (has_video and (_probe_export_streams is _DEFAULT_PROBE_EXPORT_STREAMS or flash_screen is not DEFAULT_FLASH_SCREEN))
    )
    flash_info = None
    if should_flash and has_video:
        v_fps = _common_parse_frame_rate(v_stream.get("r_frame_rate") or v_stream.get("avg_frame_rate"))
        flash_info = flash_screen(p, sample_fps=resolve_flash_sample_fps(native_fps=v_fps if v_fps > 0 else None), timeout=loudness_timeout)

    vmaf_info = None
    if ((reference_video is not None) if check_vmaf is None else bool(check_vmaf)) and has_video and reference_video is not None:
        vmaf_width, vmaf_height = v_stream.get("width"), v_stream.get("height")
        try:
            ref_probe = _probe_export_streams(Path(reference_video), timeout=timeout)
        except Exception:
            ref_probe = None
        if isinstance(ref_probe, dict):
            ref_v = next(
                (s for s in (ref_probe.get("streams") or []) if isinstance(s, dict) and s.get("codec_type") == "video"),
                None,
            )
            if ref_v is not None:
                ref_w, ref_h = _safe_int(ref_v.get("width")), _safe_int(ref_v.get("height"))
                if ref_w and ref_h:
                    vmaf_width, vmaf_height = ref_w, ref_h
        vmaf_info = measure_video_vmaf(
            p, reference_video, model=vmaf_model, phone_model=phone_model,
            width=vmaf_width, height=vmaf_height, timeout=loudness_timeout,
        )
    xpsnr_info = (
        measure_video_xpsnr(p, reference_video, timeout=loudness_timeout)
        if (((reference_video is not None) if check_xpsnr is None else bool(check_xpsnr)) and has_video and reference_video is not None)
        else None
    )
    c2pa_info = inspect_c2pa_provenance_readiness(p, policy=c2pa_policy, timeout=timeout) if check_c2pa else None

    result = evaluate_export_media(
        probe_payload, keyframe_info=keyframe_info, container_info=container_info,
        loudness_info=loudness_info, flash_info=flash_info, vmaf_info=vmaf_info,
        xpsnr_info=xpsnr_info, c2pa_info=c2pa_info, profile=profile, check_bitrate=check_bitrate,
    )
    result["path"] = str(p)
    for k, val in (("flash_screen", flash_info), ("vmaf", vmaf_info), ("xpsnr", xpsnr_info), ("c2pa", c2pa_info)):
        if val is not None:
            result[k] = val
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
    return (total, int(np.count_nonzero(blue_m)), int(np.count_nonzero(gold_m)), int(np.count_nonzero(emerald_m)),)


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
                total, blue, gold, emerald = _count_logo_palette_buckets_numpy(np, arr[:, :, :3], alpha_arr=arr[:, :, 3])
            else:
                alpha_band = rgba.getchannel("A")
                total, blue, gold, emerald = _count_logo_palette_buckets_pil(rgba.convert("RGB"), alpha_band=alpha_band)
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
        reasons.append(f"legacy emerald watermark pixels detected ({clip_emerald}px; reference logo has 0 emerald)")
    if ref["gold_ratio"] >= 0.01 and clip_gold < max(3, int(round(10 * scale))):
        reasons.append(f"missing current gold brand accent in top-left logo ({clip_gold}px)")
    if ref["blue_ratio"] >= 0.10 and clip_blue < max(15, int(round(50 * scale))):
        reasons.append(f"missing current blue/violet brand emblem in top-left logo ({clip_blue}px)")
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
        violations.append(f"{name}: overcrowded/blown-out interior frame (interior_fg_ratio={interior_fg_ratio:.4f} > 0.96)")
    if max_cell_fg_ratio > 0.88 and interior_fg_ratio <= 0.96:
        violations.append(f"{name}: localized text/card overlap pileup detected (max_cell_fg_ratio={max_cell_fg_ratio:.4f} > 0.88)")
    if fg_bg_luma_delta is not None and 0.01 <= interior_fg_ratio <= 0.90 and fg_bg_luma_delta < 18.0:
        violations.append(f"{name}: low foreground/background luminance contrast separation (delta={fg_bg_luma_delta:.2f} < 18.0)")
    if min_cell_fg_bg_delta is not None and min_cell_fg_bg_delta < 22.0:
        violations.append(f"{name}: low localized per-cell text contrast (min_cell_delta={min_cell_fg_bg_delta:.2f} < 22.0)")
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
    if not text or text.isascii():
        return False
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


_CHAPTER_AST_WALK_CACHE: dict[tuple[str, int, int], dict] = {}


def _get_chapter_ast_snapshot(py_path: Path, *, filename: str | None = None) -> dict:
    """Single-pass cached AST walk per chapter file keyed by `(resolved_path, mtime_ns, size)`.

    Pre-indexes `tree`, `text`, `doc_ids`, `classes`, `functions`, `calls`, `str_constants`,
    `joined_strs`, and `imports_facts` in one AST walk without re-reading disk.
    """
    p = Path(py_path)
    st = p.stat()
    key = (str(p.resolve()), int(st.st_mtime_ns), int(st.st_size))
    cached = _CHAPTER_AST_WALK_CACHE.get(key)
    if cached is not None:
        return cached

    tree, src_text = _parse_ast_and_source_cached(p, filename=filename or str(p))
    doc_ids: set[int] = set()
    classes: list[ast.ClassDef] = []
    functions: list[ast.FunctionDef] = []
    calls: list[ast.Call] = []
    assigns: list[ast.Assign] = []
    ann_assigns: list[ast.AnnAssign] = []
    str_constants: list[ast.Constant] = []
    joined_strs: list[ast.JoinedStr] = []
    imports_facts = False

    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, ast.ClassDef):
            classes.append(stmt)
        elif isinstance(stmt, ast.FunctionDef):
            functions.append(stmt)

    for node in ast.walk(tree):
        if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if (
                node.body
                and isinstance(node.body[0], ast.Expr)
                and isinstance(node.body[0].value, ast.Constant)
                and isinstance(node.body[0].value.value, str)
            ):
                doc_ids.add(id(node.body[0].value))
        elif isinstance(node, ast.Call):
            calls.append(node)
        elif isinstance(node, ast.Assign):
            assigns.append(node)
        elif isinstance(node, ast.AnnAssign):
            ann_assigns.append(node)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in doc_ids:
            str_constants.append(node)
        elif isinstance(node, ast.JoinedStr):
            joined_strs.append(node)
        elif isinstance(node, ast.Import):
            if any("episode_facts" in alias.name for alias in node.names):
                imports_facts = True
        elif isinstance(node, ast.ImportFrom):
            if (node.module and "episode_facts" in node.module) or any(alias.name == "episode_facts" for alias in node.names):
                imports_facts = True

    snap = {
        "tree": tree, "text": src_text, "doc_ids": doc_ids,
        "classes": classes, "functions": functions, "calls": calls,
        "assigns": assigns, "ann_assigns": ann_assigns,
        "str_constants": str_constants, "joined_strs": joined_strs,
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


def _is_truthy_lint_ignore_expr(node: ast.AST) -> bool:
    """Return True if an AST value node represents a truthy lint_ignore flag (e.g. True, 1)."""
    return isinstance(node, ast.Constant) and bool(node.value) is True


def _call_has_truthy_lint_ignore_kw(call_node: ast.Call) -> bool:
    """Return True if `call_node` passes `lint_ignore=True` (or `_lint_ignore=True`)."""
    return any(kw.arg in ("lint_ignore", "_lint_ignore") and _is_truthy_lint_ignore_expr(kw.value) for kw in call_node.keywords)


def _is_lint_ignored_line_expr(node) -> bool:
    """Return True if AST expression wraps a Line/DashedLine/Arrow/divider in _mark_lint_ignore or lint_ignore=True."""
    if not isinstance(node, ast.Call):
        return False
    name = _call_func_name(node)
    if name in ("_mark_lint_ignore", "mark_lint_ignore") and node.args:
        return _is_line_primitive_expr(node.args[0])
    return _is_line_primitive_expr(node) and _call_has_truthy_lint_ignore_kw(node)


class _ConduitScopeTrackerMixin:
    """Scope-tracking mixin for conduit/line/text/pillar variable bindings and next_to clearance audits."""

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
    _TEXT_TARGET_CALLS = frozenset({"ar", "ar_title", "fit_arabic_text", "_node_pillar", "_bottom_strip", "rtl_stack", "rtl_row"})
    _SHAPE_ONLY_CALLS = frozenset({"RoundedRectangle", "Rectangle", "Circle", "Polygon", "Prism", "Square"})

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
        if self._scopes and len(node.targets) == 1:
            scope = self._scopes[-1]
            tgt = node.targets[0]
            val = node.value
            if isinstance(tgt, ast.Name):
                var_name = tgt.id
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
            elif (
                isinstance(tgt, ast.Attribute)
                and tgt.attr in ("lint_ignore", "_lint_ignore")
                and isinstance(tgt.value, ast.Name)
                and tgt.value.id in scope["line_vars"]  # type: ignore[operator]
                and _is_truthy_lint_ignore_expr(val)
            ):
                scope["lint_ignored_line_vars"].add(tgt.value.id)  # type: ignore[union-attr]
        self.generic_visit(node)


class _ConduitLintIgnoreVisitor(_ConduitScopeTrackerMixin, ast.NodeVisitor):
    """Single-pass AST visitor auditing tight vertical conduit clearances and lint-ignore bypasses."""

    def __init__(self, rel: str):
        self.rel = rel
        self.violations: list[str] = []
        self._scopes: list[dict[str, object]] = []

    def visit_Call(self, node: ast.Call) -> None:
        if self._scopes:
            scope = self._scopes[-1]
            cname = _call_func_name(node)
            if cname in ("_mark_lint_ignore", "mark_lint_ignore") and node.args:
                arg0 = node.args[0]
                if isinstance(arg0, ast.Name) and arg0.id in scope["line_vars"]:  # type: ignore[operator]
                    scope["lint_ignored_line_vars"].add(arg0.id)  # type: ignore[union-attr]
            elif (
                cname == "setattr"
                and len(node.args) >= 3
                and isinstance(node.args[0], ast.Name)
                and node.args[0].id in scope["line_vars"]  # type: ignore[operator]
                and isinstance(node.args[1], ast.Constant)
                and node.args[1].value in ("lint_ignore", "_lint_ignore")
                and _is_truthy_lint_ignore_expr(node.args[2])
            ):
                scope["lint_ignored_line_vars"].add(node.args[0].id)  # type: ignore[union-attr]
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
_BIGNUM_FORBIDDEN_RANGE_OR_SIGN_RE = re.compile(r"(?:^\s*\+\s*\d|^\s*(?:<=|>=|[<>≤≥])\s*\d|\d\s*[-–—]\s*\d)")
_SECONDARY_HEAVY_WEIGHTS = frozenset({"BOLD", "SEMIBOLD", "HEAVY", "EXTRABOLD", "BLACK"})
_PHONE_MOCKUP_CALLS = frozenset({"smartphone_mockup"})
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
_SCALED_AR_HEADING_CALLS = frozenset({"scaled_ar_label", "_scaled_ar_label", "_ar_scaled", "_ch07_ar_scaled", "_ch04_scaled_lbl"})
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


def _audit_typography_hierarchy_call(
    node: ast.Call, rel: str, cname: str, phone_mockup_calls: frozenset[str] = _PHONE_MOCKUP_CALLS
) -> list[str]:
    """Enforce <= 2/3 (<= 0.67) secondary-to-primary font-size ratio, BOLD titles/headings, and lighter body/strip/chart text."""
    hits: list[str] = []
    p_kw = p_val = s_kw = s_val = None
    for kw in node.keywords:
        if kw.arg in ("title_size", "heading_size") and p_val is None and (v := _resolve_typography_size_expr(kw.value)) is not None:
            p_kw, p_val = kw.arg, v
        elif kw.arg in ("sub_size", "body_size", "subtitle_size") and s_val is None and (v := _resolve_typography_size_expr(kw.value)) is not None:
            s_kw, s_val = kw.arg, v
        if kw.arg in ("sub_weight", "body_weight", "subtitle_weight") and (w_tok := _extract_weight_token(kw.value)) in _SECONDARY_HEAVY_WEIGHTS:
            hits.append(f"{rel}:{node.lineno}: secondary weight {kw.arg}={w_tok!r} must use a lighter weight ('Regular'/'NORMAL'/'Medium', never BOLD)")
        elif kw.arg in ("title_weight", "heading_weight", "header_weight") and (w_tok := _extract_weight_token(kw.value)) in _TITLE_LIGHT_WEIGHTS:
            hits.append(f"{rel}:{node.lineno}: title weight {kw.arg}={w_tok!r} must be BOLD/SEMIBOLD (never NORMAL/Regular/Light on main or section-dividing titles)")
    if p_val is not None and s_val is not None:
        if s_val >= p_val:
            hits.append(f"{rel}:{node.lineno}: secondary typography ({s_kw}={s_val:g}) must be smaller than primary ({p_kw}={p_val:g})")
        elif cname not in phone_mockup_calls and p_val > 0 and (s_val / p_val) > (2.0 / 3.0) + 1e-3:
            hits.append(f"{rel}:{node.lineno}: secondary/primary ratio {s_val:g}/{p_val:g} ({s_val / p_val:.2f}) exceeds <= 2/3 (0.67) hierarchy rule ({s_kw} vs {p_kw})")

    def _kw_val(names: tuple[str, ...]):
        return next((kw.value for kw in node.keywords if kw.arg in names), None)

    if cname in _SECONDARY_BODY_CALLS:
        sz_val = _resolve_typography_size_expr(_kw_val(("size", "font_size")))
        w_tok = _extract_weight_token(_kw_val(("weight",)))
        if w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(f"{rel}:{node.lineno}: {cname}({sz_desc}weight={w_tok!r}) uses {w_kind} on secondary body copy; use lighter weight ('Regular'/'NORMAL')")
        elif w_tok is None and sz_val is not None and sz_val > _TOKENS_SIZE_MAP["body"]:
            hits.append(f"{rel}:{node.lineno}: {cname}(size={sz_val:g}) implicitly resolves to Medium/Bold above SIZE.body ({_TOKENS_SIZE_MAP['body']:g}pt); pass explicit weight='Regular' or size <= SIZE.body")
    if cname in _SECONDARY_STRIP_CALLS:
        sz_val = _resolve_typography_size_expr(_kw_val(("size", "font_size")))
        w_tok = _extract_weight_token(_kw_val(("weight",)))
        if cname in _EDITORIAL_LINE_CALLS and sz_val is not None and sz_val >= 42.0:
            if w_tok in _TITLE_LIGHT_WEIGHTS:
                hits.append(f"{rel}:{node.lineno}: {cname}(size={sz_val:g}, weight={w_tok!r}) strips BOLD from a heading-sized editorial_line (>= 42pt); use BOLD/SEMIBOLD or omit weight")
        elif w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(f"{rel}:{node.lineno}: {cname}({sz_desc}weight={w_tok!r}) uses {w_kind} on secondary strip/editorial label; use lighter weight ('Regular'/'NORMAL')")
        elif cname in ("bottom_strip", "_bottom_strip") and w_tok is None and sz_val is not None and sz_val >= _TOKENS_SIZE_MAP["h2"]:
            hits.append(f"{rel}:{node.lineno}: {cname}(size={sz_val:g}) implicitly escalates bottom strip above SIZE.h2 ({_TOKENS_SIZE_MAP['h2']:g}pt) without explicit weight='Regular'")
    if cname in _CHART_LABEL_CALLS:
        sz_val = _resolve_typography_size_expr(_kw_val(("label_size",)))
        w_tok = _extract_weight_token(_kw_val(("label_weight", "weight")))
        if w_tok in _SECONDARY_HEAVY_WEIGHTS or w_tok == "MEDIUM":
            sz_desc = f"label_size={sz_val:g}, " if sz_val is not None else ""
            w_kind = "BOLD" if w_tok in _SECONDARY_HEAVY_WEIGHTS else "Medium"
            hits.append(f"{rel}:{node.lineno}: {cname}({sz_desc}label_weight={w_tok!r}) uses {w_kind} on secondary chart label; use lighter weight ('Regular'/'NORMAL')")
        elif w_tok is None and sz_val is not None and sz_val >= _TOKENS_SIZE_MAP["h2"]:
            hits.append(f"{rel}:{node.lineno}: {cname}(label_size={sz_val:g}) implicitly escalates chart label to Bold (>= {_TOKENS_SIZE_MAP['h2']:g}pt); pass explicit label_weight='Regular' and label_size <= SIZE.body")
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


_SINGLE_LINE_HEADING_CALLS = frozenset({"fit_arabic_text", "ar_title", "ar_body_line", "scaled_ar_label"})
_PORTRAIT_SUBTITLE_TOKENS = ("role_sub", "role_lbl", "role_mob", "speaker_role", "speaker_sub", "subtitle", "sub_role")
_PORTRAIT_TEXT_BUILDERS = frozenset({"fit_arabic_text", "ar_title", "ar_body_line", "ar", "scaled_ar_label", "_editorial_line", "editorial_line"})


def _audit_heading_max_lines_call(node: ast.Call, rel: str, cname: str) -> list[str]:
    """Reject max_lines >= 2 on prominent single-line Arabic headings and labels."""
    if cname not in _SINGLE_LINE_HEADING_CALLS:
        return []
    ml_expr = next((kw.value for kw in node.keywords if kw.arg == "max_lines"), None)
    ml_val = _extract_numeric_literal(ml_expr) if ml_expr is not None else None
    if ml_val is not None and float(ml_val) >= 2.0:
        return [
            f"{rel}:{node.lineno}: {cname}(..., max_lines={float(ml_val):g}) wraps single-line "
            "heading/label on mobile (use max_lines=1, strict_single_line=True)"
        ]
    return []


def _audit_3d_bar_label_pitch_in_func(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef, rel: str, *, margin: float = 0.25,
) -> list[str]:
    """Flag 3D bar/tower labels whose max_width exceeds horizontal center-to-center pitch minus margin."""
    bar_widths: dict[str, float] = {}
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call):
            fn_name = _call_func_name(node.value) or ""
            if fn_name in ("tower_3d", "block_3d"):
                w_expr = next((kw.value for kw in node.value.keywords if kw.arg == "width"), node.value.args[0] if fn_name == "block_3d" and node.value.args else None)
                w_val = _extract_numeric_literal(w_expr) if w_expr is not None else None
                if w_val is not None and float(w_val) > 0:
                    bar_widths[node.targets[0].id] = float(w_val)
    if len(bar_widths) < 2:
        return []
    bar_min_pitch: dict[str, float] = {}
    for node in ast.walk(fn_node):
        if not isinstance(node, ast.Call):
            continue
        fn_name = _call_func_name(node) or ""
        items: list[str] = []
        if fn_name == "rtl_row":
            items = [a.id for a in node.args if isinstance(a, ast.Name) and a.id in bar_widths]
        elif fn_name == "arrange" and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Call):
            if (_call_func_name(node.func.value) or "") in ("VGroup", "Group"):
                dir_expr = node.args[0] if node.args else next((kw.value for kw in node.keywords if kw.arg == "direction"), None)
                if dir_expr is None or (isinstance(dir_expr, ast.Name) and dir_expr.id in ("RIGHT", "LEFT")):
                    items = [a.id for a in node.func.value.args if isinstance(a, ast.Name) and a.id in bar_widths]
        if len(items) < 2:
            continue
        buff_expr = next((kw.value for kw in node.keywords if kw.arg == "buff"), None)
        buff = _extract_numeric_literal(buff_expr) if buff_expr is not None else None
        if buff is None:
            continue
        for a, b in zip(items, items[1:]):
            pitch = (bar_widths[a] + bar_widths[b]) / 2.0 + float(buff)
            bar_min_pitch[a] = min(bar_min_pitch.get(a, pitch), pitch)
            bar_min_pitch[b] = min(bar_min_pitch.get(b, pitch), pitch)
    if not bar_min_pitch:
        return []
    hits: list[str] = []
    seen: set[tuple[int, str]] = set()
    for node in ast.walk(fn_node):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in ("next_to", "match_x"):
            continue
        anchored: set[str] = set()
        cur: ast.AST = node
        base_call: ast.Call | None = None
        while isinstance(cur, ast.Call):
            if isinstance(cur.func, ast.Attribute) and cur.func.attr in ("next_to", "match_x"):
                if cur.args and isinstance(cur.args[0], ast.Name) and cur.args[0].id in bar_min_pitch:
                    anchored.add(cur.args[0].id)
                cur = cur.func.value
            else:
                base_call = cur
                break
        if not anchored or base_call is None:
            continue
        mw_expr = next((kw.value for kw in base_call.keywords if kw.arg == "max_width"), None)
        mw_val = _extract_numeric_literal(mw_expr) if mw_expr is not None else None
        if mw_val is None:
            continue
        for bname in sorted(anchored):
            key = (base_call.lineno, bname)
            if key in seen:
                continue
            seen.add(key)
            pitch = bar_min_pitch[bname]
            budget = pitch - margin
            if float(mw_val) > budget + 1e-6:
                hits.append(
                    f"{rel}:{base_call.lineno}: 3D bar label max_width={float(mw_val):.2f} exceeds safe mobile "
                    f"pitch budget for {bname} ({pitch:.2f} - {margin:.2f} = {budget:.2f})"
                )
    return hits


def _audit_portrait_subtitle_scale_in_func(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef, rel: str,
) -> list[str]:
    """Ensure portrait shot role/subtitle text stays <= 2/3 of main_title size and uses lighter weight."""
    has_portrait_layout = any(
        isinstance(n, ast.Call) and (_call_func_name(n) or "").endswith("layout_portrait_shot")
        for n in ast.walk(fn_node)
    )
    if not has_portrait_layout:
        return []
    main_title_pt = float(_TOKENS_SIZE.main_title)
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call):
            if node.targets[0].id in ("title_mob", "main_title"):
                sz = _extract_call_size_pt(node.value)
                if sz is not None and sz > 0:
                    main_title_pt = float(sz)
    max_sub_pt = (2.0 / 3.0) * main_title_pt
    hits: list[str] = []
    for node in ast.walk(fn_node):
        if not (isinstance(node, ast.Assign) and len(node.targets) == 1 and isinstance(node.targets[0], ast.Name) and isinstance(node.value, ast.Call)):
            continue
        tname = node.targets[0].id
        if not any(tok in tname.lower() for tok in _PORTRAIT_SUBTITLE_TOKENS):
            continue
        cname = _call_func_name(node.value) or ""
        if cname not in _PORTRAIT_TEXT_BUILDERS:
            continue
        sz_expr = next((kw.value for kw in node.value.keywords if kw.arg in ("size", "font_size")), None)
        sz_val = _resolve_ast_font_size_pt(sz_expr) if sz_expr is not None else None
        if sz_val is None and sz_expr is not None:
            sz_val = _resolve_typography_size_expr(sz_expr)
        w_expr = next((kw.value for kw in node.value.keywords if kw.arg == "weight"), None)
        w_tok = _extract_weight_token(w_expr)
        if sz_val is not None and sz_val > max_sub_pt + 1e-6:
            hits.append(
                f"{rel}:{node.lineno}: portrait subtitle {tname} (size={sz_val:g}) exceeds <= 2/3 of "
                f"main_title ({main_title_pt:g}pt; max {max_sub_pt:.1f}pt)"
            )
        if w_tok in _SECONDARY_HEAVY_WEIGHTS:
            hits.append(
                f"{rel}:{node.lineno}: portrait subtitle {tname} (weight={w_tok!r}) must use lighter "
                "secondary weight ('NORMAL'/'Regular')"
            )
    return hits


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


_MOBJECT_BUILDER_TOKENS = ("hairline", "accent_rail", "divider", "rule", "dot", "badge", "card", "icon", "label")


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
                    violations.append(f"{rel}:{node.lineno}: shot class {node.name} must inherit ShotScene")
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
                    violations.append(f"{rel}:{node.lineno}: chapter class {node.name} must inherit SyncedChapterScene")
    return total, compliant, violations


_RAW_IMAGE_OPEN_EXEMPT_RELS = frozenset({"components/tokens.py", "pipeline/common.py", "pipeline/thumbnail_gen.py"})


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


class _StaticNumericScopeMixin:
    """Numeric literal/environment resolution, docstring tracking, and construct() lifecycle checks."""

    _FRAC_VAR_TOKENS = ("frac", "pct", "percent", "ratio", "fee_frac", "rate", "share")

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

    def _finalize_construct_ctx(self, ctx: dict[str, object]) -> None:
        if not ctx["has_render_call"]:
            return
        cls_name = ctx["cls_name"]
        assigned: dict[str, tuple[int, str, int]] = ctx["assigned"]  # type: ignore[assignment]
        loaded_stmts: dict[str, set[int]] = ctx["loaded_stmts"]  # type: ignore[assignment]
        for vname, (ln, fn, assign_idx) in assigned.items():
            stmts_loading = loaded_stmts.get(vname)
            if not stmts_loading or (len(stmts_loading) == 1 and assign_idx in stmts_loading):
                self.layout_icon_violations.append(
                    f"{self.rel}:{ln} ({cls_name}): foreground mobject '{vname} = {fn}(...)' built in construct() "
                    "but omitted from cine()/self.play()/self.add()"
                )


class _StaticRtlBidiMixin:
    """RTL routing, BiDi/numeral hygiene, editorial forbidden-term, and Kufi font AST checks."""

    def _check_decimal_number_kufi(self, node: ast.Call) -> None:
        def _expr_name(expr) -> str | None:
            return expr.id if isinstance(expr, ast.Name) else (expr.attr if isinstance(expr, ast.Attribute) else None)

        def _has_kufi(keywords) -> bool:
            return any(
                k.arg == "font"
                and (
                    (isinstance(k.value, ast.Constant) and k.value.value == "Noto Kufi Arabic")
                    or (isinstance(k.value, ast.Name) and k.value.id in ("FONT", "AR_FONT"))
                )
                for k in keywords
            )

        for kw in node.keywords:
            if kw.arg != "mob_class":
                continue
            mc = kw.value
            if _expr_name(mc) == "Text":
                if not _has_kufi(node.keywords):
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: DecimalNumber(..., mob_class=Text) missing "
                        "Noto Kufi Arabic font (use counter_num() or mob_class=partial(Text, font=FONT))"
                    )
            elif isinstance(mc, ast.Call) and _expr_name(mc.func) == "partial" and mc.args:
                if _expr_name(mc.args[0]) == "Text" and not _has_kufi(mc.keywords):
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: DecimalNumber(..., mob_class=partial(Text, ...)) "
                        "missing Noto Kufi Arabic font"
                    )

    def _check_call_rtl_and_guards(self, node: ast.Call, fn_name: str | None) -> None:
        if fn_name in ("Text", "MarkupText"):
            self.rtl_bypass_violations.append(
                f"{self.rel}:{node.lineno}: raw {fn_name}() bypass outside components/arabic.py "
                "(use components.arabic.ar / big / sub)"
            )
        if fn_name == "DecimalNumber":
            self._check_decimal_number_kufi(node)
        for kw in node.keywords:
            if kw.arg in ("max_width", "fit_width"):
                mw_val = _extract_numeric_literal(kw.value)
                if mw_val is not None and mw_val > float(_TOKENS_HEADLINE_MAX_WIDTH) + 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {kw.arg}={mw_val:g} exceeds {_TOKENS_HEADLINE_MAX_WIDTH:g} "
                        "(exact 10% safe-margin budget)"
                    )
            elif kw.arg == "min_font_size":
                mf_val = _extract_numeric_literal(kw.value)
                if mf_val is not None and mf_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: {fn_name or 'call'}(min_font_size={mf_val:g}) < "
                        f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                    )
        if fn_name == "setdefault" and len(node.args) >= 2:
            if isinstance(node.args[0], ast.Constant) and node.args[0].value == "min_font_size":
                mf_val = _extract_numeric_literal(node.args[1])
                if mf_val is not None and mf_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: setdefault('min_font_size', {mf_val:g}) < "
                        f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                    )
        if fn_name == "bignum":
            sz_node = next((kw.value for kw in node.keywords if kw.arg == "size"), node.args[1] if len(node.args) >= 2 else None)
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
            if fn_name not in self._NON_FONT_SIZE_FNS:
                for kw in node.keywords:
                    if kw.arg in ("size", "font_size", "title_size", "sub_size", "label_size", "value_size"):
                        sz_val = _extract_numeric_literal(kw.value)
                        if sz_val is not None and sz_val < float(_TOKENS_MIN_FONT_SIZE) - 1e-9:
                            self.layout_icon_violations.append(
                                f"{self.rel}:{node.lineno}: {fn_name or 'call'}({kw.arg}={sz_val:g}) < "
                                f"{_TOKENS_MIN_FONT_SIZE}pt mobile typography floor"
                            )
            if fn_name in ("editorial_list", "_editorial_list", "editorial_line", "_editorial_line"):
                sz_val = _extract_numeric_literal(next((kw.value for kw in node.keywords if kw.arg == "size"), None))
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

    def _audit_chapter_text_value(self, val: str, lineno: int) -> None:
        self.bidi_numeral_violations.extend(
            scan_editorial_policy_text(
                val,
                location=f"{self.rel}:{lineno}",
                editorial_rules=self.editorial_rules,
                compiled_forbidden_terms=self._compiled_forbidden_terms,
            )
        )
        if _has_unbalanced_bidi(val):
            self.bidi_numeral_violations.append(f"{self.rel}:{lineno}: unbalanced BiDi isolate/override control characters")
        if _INVERTED_PCT_RANGE_RE.search(val):
            self.bidi_numeral_violations.append(
                f"{self.rel}:{lineno}: inverted compound percentage range (%B-%A) forbidden (use ar_numeric_expr) in {val[:48]!r}"
            )
        if _BROKEN_PCT_QUESTION_RE.search(val):
            self.bidi_numeral_violations.append(f"{self.rel}:{lineno}: broken '% ؟' placeholder token forbidden in {val[:48]!r}")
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


class _StaticLayoutPhoneMixin:
    """Smartphone/phone-emblem, chapter clamp, SVG/icon hygiene, and circled-icon AST checks."""

    _NON_FONT_SIZE_FNS = frozenset({
        "icon_badge", "icon", "deep_icon", "safe_deep_icon", "load_icon", "load_brand_icon",
        "Dot", "Circle", "Square", "Rectangle", "RoundedRectangle", "Star", "RegularPolygon",
        "resize", "thumbnail",
    })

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
                self.bidi_numeral_violations.append(f"{self.rel}:{node.lineno}: {cname}(title_text={title_str!r}) {msg}")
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

    def _check_call_chapter_clamp_and_icons(self, node: ast.Call, cname: str) -> None:
        if (
            self._fn_depth > 0
            and self._stretch_depth == 0
            and isinstance(node.func, ast.Name)
            and node.func.id == "max"
            and len(node.args) >= 2
            and node.lineno not in self._clamp_seen_lines
        ):
            num_floors, other_args = [], []
            for arg in node.args:
                val = _extract_numeric_literal(arg)
                (num_floors.append(val) if val is not None else other_args.append(arg))
            if num_floors and other_args:
                floor_val = max(num_floors)
                clamps_fraction = 0.04 <= floor_val <= 0.25 and any(self._is_direct_fraction_expr(a) for a in other_args)
                if clamps_fraction or (self._deduction_depth > 0 and 0.06 <= floor_val <= 0.15):
                    self._clamp_seen_lines.add(node.lineno)
                    self.layout_icon_violations.append(
                        f"{self.rel}:{node.lineno}: proportional bar minimum-clamp floor max({floor_val}, ...) "
                        "forbidden on percentage/fraction deduction bars"
                    )

        fn = node.func
        if isinstance(fn, ast.Attribute) and fn.attr == "rotate":
            recv = fn.value
            is_text_call = (
                isinstance(recv, ast.Call)
                and isinstance(recv.func, ast.Name)
                and recv.func.id in ("ar", "big", "sub", "ar_para", "ar_lines")
            )
            is_text_var = isinstance(recv, ast.Name) and any(
                tok in recv.id.lower() for tok in ("title", "label", "txt", "text", "heading", "caption")
            )
            if is_text_call or is_text_var:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: tilted/rotated Arabic text call (.rotate() breaks horizontal RTL legibility)"
                )
        if self.available_icons is not None:
            for kw in node.keywords:
                if kw.arg == "icon_name" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    iname = kw.value.value.strip().removesuffix(".svg")
                    if iname and iname not in self.available_icons:
                        self.layout_icon_violations.append(f"{self.rel}:{node.lineno}: icon_name={iname!r} missing from assets/icons/")
            if cname in ("load_icon", "deep_icon") and node.args and isinstance(node.args[0], ast.Constant) and isinstance(node.args[0].value, str):
                iname = node.args[0].value.strip().removesuffix(".svg")
                if iname and iname not in self.available_icons:
                    self.layout_icon_violations.append(f"{self.rel}:{node.lineno}: {cname}({iname!r}) missing from assets/icons/")

    def _check_call_smartphone_and_chapter(self, node: ast.Call, cname: str) -> None:
        if cname == "smartphone_mockup" or cname in self._phone_rule_call_names:
            w_expr = next((kw.value for kw in node.keywords if kw.arg == "width"), None)
            h_expr = next((kw.value for kw in node.keywords if kw.arg == "height"), None)
            w_val, h_val = self._resolve_num(w_expr), self._resolve_num(h_expr)
            if w_val is not None and h_val is not None and w_val > 0 and h_val < 1.8 * w_val - 1e-6:
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: {cname}() squat dimensions ({w_val:.2f}x{h_val:.2f}, h/w={h_val / w_val:.2f} < 1.80)"
                )
            self._check_call_phone_emblem_rules(node, cname, self._phone_rules)
        self._check_call_offline_phone_and_svg_guards(node, cname)
        if not self.is_chapter:
            return
        if cname == "fit_width":
            fw_expr = (
                node.args[1] if len(node.args) >= 2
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
                self.layout_icon_violations.append(f"{self.rel}:{node.lineno}: {cname}({skw}={sval:g}) drops below 38pt mobile legibility floor")
            self.bidi_numeral_violations.extend(_audit_bignum_range_or_sign_call(node, self.rel, cname))
        if cname in ("ar_title", "_pill_badge"):
            _mkw, mval = self._kw_num(node, ("max_width",))
            if mval is not None and mval > 10.4 + 1e-6:
                self.layout_icon_violations.append(f"{self.rel}:{node.lineno}: {cname}(max_width={mval:g}) exceeds HEADLINE_MAX_WIDTH (10.4)")
        if cname == "ar_paragraph":
            self.layout_icon_violations.extend(_audit_ar_paragraph_short_literal_call(node, self.rel))
        if cname == "layout_portrait_shot":
            for kw in node.keywords:
                if kw.arg == "portrait_side" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                    if kw.value.value.strip().upper() != "RIGHT":
                        self.rtl_bypass_violations.append(
                            f"{self.rel}:{node.lineno}: layout_portrait_shot(portrait_side={kw.value.value!r}) "
                            "violates Arabic RTL portrait placement (must be 'RIGHT')"
                        )
        if cname in (
            "speedometer_gauge", "gauge_rtl", "bar_chart_rtl", "progress_bar_rtl",
            "fixed_slot_timeline_rtl", "towers_3d_rtl", "step_row_rtl", "RTLGrid",
        ):
            for kw in node.keywords:
                if kw.arg == "rtl" and isinstance(kw.value, ast.Constant) and kw.value.value is False:
                    self.rtl_bypass_violations.append(
                        f"{self.rel}:{node.lineno}: {cname}(..., rtl=False) disables Arabic RTL layout direction"
                    )
        self.layout_icon_violations.extend(_audit_heading_max_lines_call(node, self.rel, cname))
        self.layout_icon_violations.extend(
            _audit_typography_hierarchy_call(node, self.rel, cname, self._phone_mockup_calls)
        )
        self._check_call_chapter_clamp_and_icons(node, cname)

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
        if self._forbidden_asset_substrings:
            for arg in (*node.args, *(kw.value for kw in node.keywords)):
                if isinstance(arg, ast.Constant) and isinstance(arg.value, str):
                    low = arg.value.lower()
                    for sub in self._forbidden_asset_substrings:
                        if sub in low:
                            self.layout_icon_violations.append(
                                f"{self.rel}:{node.lineno}: {cname} references forbidden asset {arg.value!r}"
                            )
                            break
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
        elif cname in ("SVGMobject", "load_icon", "deep_icon") and _call_has_truthy_lint_ignore_kw(node):
            self.layout_icon_violations.append(
                f"{self.rel}:{node.lineno}: {cname}(..., lint_ignore=True) must not suppress lint on loaded SVG assets"
            )
        elif (
            cname == "setattr"
            and len(node.args) >= 3
            and isinstance(node.args[0], ast.Name)
            and "svg" in node.args[0].id.lower()
            and isinstance(node.args[1], ast.Constant)
            and node.args[1].value in ("lint_ignore", "_lint_ignore")
            and _is_truthy_lint_ignore_expr(node.args[2])
        ):
            self.layout_icon_violations.append(
                f"{self.rel}:{node.lineno}: setattr({node.args[0].id}, {node.args[1].value!r}, True) must not suppress lint on loaded SVG assets"
            )

    def _check_call_circled_icon(self, node: ast.Call, fn: str) -> None:
        if self.is_chapter and fn == "styled_icon":
            shape_kw = next((kw.value for kw in node.keywords if kw.arg == "shape"), None)
            if isinstance(shape_kw, ast.Constant) and str(shape_kw.value).strip().lower() == "circle":
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: styled_icon(..., shape='circle') wraps icon inside Circle by default"
                )
        if fn in ("VGroup", "Group") and self._icon_scope_stack:
            circle_vars, icon_vars = self._icon_scope_stack[-1]
            has_circle = False
            has_icon = False
            for arg in node.args:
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
                self.layout_icon_violations.append(
                    f"{self.rel}:{node.lineno}: icon/logo wrapped inside Circle(...) in {fn}() "
                    "(use boxless uncircled icon by default)"
                )


class _UnifiedStaticAuditVisitor(
    _StaticNumericScopeMixin, _StaticRtlBidiMixin, _StaticLayoutPhoneMixin, _ConduitLintIgnoreVisitor
):
    """Single-pass AST visitor combining RTL bypass, call guards, raw Image.open guard,
    smartphone/typography rules, and (for chapter files) conduit, clamp, literal, and icon checks."""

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
        forbidden_asset_substrings: tuple[str, ...] = (),
    ) -> None:
        super().__init__(rel)
        self.is_chapter = is_chapter
        self.check_rtl = check_rtl
        self.check_image_open = check_image_open
        self.available_icons = available_icons
        self.editorial_rules = editorial_rules
        self._compiled_forbidden_terms = _core_get_compiled_episode_term_rules(editorial_rules, "forbidden_terms")
        self._phone_rules = _editorial_rule_list(editorial_rules, "phone_emblem_rules")
        self._phone_rule_call_names = frozenset(
            str(cn) for r in self._phone_rules if isinstance(r, dict) for cn in (r.get("call_names") or ())
        )
        self._phone_mockup_calls = _PHONE_MOCKUP_CALLS | self._phone_rule_call_names
        self._forbidden_asset_substrings = tuple(
            str(s).strip().lower() for s in forbidden_asset_substrings if str(s).strip()
        )
        self.rtl_bypass_violations: list[str] = []
        self.bidi_numeral_violations: list[str] = []
        self.layout_icon_violations: list[str] = []
        self._num_env_stack: list[tuple[dict[str, float], bool]] = []
        self._check_circled_icons = self.is_chapter or self.rel == "components/layout.py"
        self._icon_scope_stack: list[tuple[set[str], set[str]]] = []
        self._top_class_name: str | None = None
        self._construct_ctx: dict[str, object] | None = None
        self._fn_depth = 0
        self._deduction_depth = 0
        self._stretch_depth = 0
        self._clamp_seen_lines: set[int] = set()
        self._doc_node_ids: set[int] = set()
        self._svg_vars: set[str] = set()

    def generic_visit(self, node: ast.AST) -> None:
        ctx = self._construct_ctx
        if ctx is not None and node is ctx["node"]:
            for arg_node in (node.args, *node.decorator_list, *( (node.returns,) if node.returns is not None else () )):
                self.visit(arg_node)
            assigned: dict[str, tuple[int, str, int]] = ctx["assigned"]  # type: ignore[assignment]
            for stmt_idx, stmt in enumerate(node.body):  # type: ignore[attr-defined]
                if (
                    isinstance(stmt, ast.Assign)
                    and len(stmt.targets) == 1
                    and isinstance(stmt.targets[0], ast.Name)
                    and isinstance(stmt.value, ast.Call)
                ):
                    vname = stmt.targets[0].id
                    if not vname.startswith("_"):
                        fn = _call_func_name(stmt.value) or ""
                        if fn in _MOBJECT_BUILDER_CALLS or any(tok in fn for tok in _MOBJECT_BUILDER_TOKENS):
                            assigned[vname] = (stmt.lineno, fn, stmt_idx)
                ctx["stmt_idx"] = stmt_idx
                ctx["mutator_var"] = _receiver_only_mutator_var(stmt)
                self.visit(stmt)
            ctx["stmt_idx"] = -1
            ctx["mutator_var"] = None
            return
        super().generic_visit(node)

    def visit_Module(self, node: ast.Module) -> None:
        self._mark_body_docstring(node.body)
        self._num_env_stack.append((self._collect_scope_num_env(node.body), False))
        if self._check_circled_icons:
            self._icon_scope_stack.append((set(), set()))
        try:
            self.generic_visit(node)
        finally:
            if self._check_circled_icons:
                self._icon_scope_stack.pop()
            self._num_env_stack.pop()

    def visit_ClassDef(self, node: ast.ClassDef) -> None:
        self._mark_body_docstring(node.body)
        parent_in_phone = self._num_env_stack[-1][1] if self._num_env_stack else False
        self._num_env_stack.append((self._collect_scope_num_env(node.body), parent_in_phone))
        if self._check_circled_icons:
            self._icon_scope_stack.append((set(), set()))
        prev_top_cls = self._top_class_name
        if self._fn_depth == 0 and prev_top_cls is None:
            self._top_class_name = node.name
        try:
            self.generic_visit(node)
        finally:
            self._top_class_name = prev_top_cls
            if self._check_circled_icons:
                self._icon_scope_stack.pop()
            self._num_env_stack.pop()

    def _visit_function(self, node: ast.FunctionDef | ast.AsyncFunctionDef) -> None:
        self._mark_body_docstring(node.body)
        parent_in_phone = self._num_env_stack[-1][1] if self._num_env_stack else False
        in_phone = parent_in_phone or ("phone" in node.name.lower())
        self._num_env_stack.append((self._collect_scope_num_env(node.body), in_phone))
        if self._check_circled_icons:
            self._icon_scope_stack.append((set(), set()))

        is_ded = any(tok in node.name.lower() for tok in self._DEDUCTION_FUNC_TOKENS)
        started_construct = (
            self.is_chapter
            and self._top_class_name is not None
            and self._fn_depth == 0
            and self._construct_ctx is None
            and isinstance(node, ast.FunctionDef)
            and node.name == "construct"
        )
        construct_ctx: dict[str, object] | None = None
        if started_construct:
            construct_ctx = {
                "cls_name": self._top_class_name, "node": node, "has_render_call": False,
                "assigned": {}, "loaded_stmts": {}, "stmt_idx": -1, "mutator_var": None,
            }
            self._construct_ctx = construct_ctx
        self._fn_depth += 1
        if is_ded:
            self._deduction_depth += 1
        try:
            if self.is_chapter:
                self.layout_icon_violations.extend(_audit_3d_bar_label_pitch_in_func(node, self.rel))
                self.layout_icon_violations.extend(_audit_portrait_subtitle_scale_in_func(node, self.rel))
                super()._visit_function(node)
            else:
                self.generic_visit(node)
        finally:
            self._fn_depth -= 1
            if is_ded:
                self._deduction_depth -= 1
            if started_construct:
                self._construct_ctx = None
            if self._check_circled_icons:
                self._icon_scope_stack.pop()
            self._num_env_stack.pop()
        if construct_ctx is not None:
            self._finalize_construct_ctx(construct_ctx)

    def visit_Name(self, node: ast.Name) -> None:
        ctx = self._construct_ctx
        if ctx is not None and ctx["stmt_idx"] >= 0 and isinstance(node.ctx, ast.Load):  # type: ignore[operator]
            if node.id != ctx["mutator_var"]:
                ctx["loaded_stmts"].setdefault(node.id, set()).add(ctx["stmt_idx"])  # type: ignore[union-attr]

    def visit_Assign(self, node: ast.Assign) -> None:
        if isinstance(node.value, ast.Call):
            cname = _call_func_name(node.value) or ""
            if (
                self._check_circled_icons
                and self._icon_scope_stack
                and len(node.targets) == 1
                and isinstance(node.targets[0], ast.Name)
            ):
                if cname == "Circle":
                    self._icon_scope_stack[-1][0].add(node.targets[0].id)
                elif cname in _ICON_LOGO_BUILDER_CALLS:
                    self._icon_scope_stack[-1][1].add(node.targets[0].id)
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

    def visit_Call(self, node: ast.Call) -> None:
        fn = node.func
        fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
        ctx = self._construct_ctx
        if ctx is not None and ctx["stmt_idx"] >= 0 and not ctx["has_render_call"] and (fn_name or "") in _RENDER_DISPATCH_CALLS:  # type: ignore[operator]
            ctx["has_render_call"] = True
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
        if self._check_circled_icons:
            self._check_call_circled_icon(node, fn_name or "")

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


def _collect_static_ast_scan_files(root: Path, chapters_dir: Path) -> list[Path]:
    scan_files: list[Path] = []
    for sub in ("components", "pipeline"):
        sub_dir = root / sub
        if sub_dir.is_dir():
            scan_files.extend(sorted(sub_dir.rglob("*.py")))
    if chapters_dir.is_dir():
        scan_files.extend(sorted(chapters_dir.rglob("*.py")))
    return scan_files


_STATIC_AST_FILE_CACHE: dict[tuple, tuple] = {}


def _canonicalize_rule_value(obj: object) -> object:
    """Convert nested mappings, dataclasses, sequences, and sets into deterministic JSON-serializable values."""
    if obj is None or isinstance(obj, (bool, int, float, str)):
        return obj
    if isinstance(obj, dict):
        return {str(k): _canonicalize_rule_value(v) for k, v in sorted(obj.items(), key=lambda kv: str(kv[0]))}
    if isinstance(obj, (list, tuple)):
        return [_canonicalize_rule_value(v) for v in obj]
    if isinstance(obj, (set, frozenset)):
        return sorted((_canonicalize_rule_value(v) for v in obj), key=lambda x: json.dumps(x, sort_keys=True))
    if hasattr(obj, "__dict__"):
        return {str(k): _canonicalize_rule_value(v) for k, v in sorted(vars(obj).items()) if not str(k).startswith("_")}
    return repr(obj)


def _editorial_rules_value_key(editorial_rules: object) -> str:
    """Return a deterministic content digest for `editorial_rules` so equal deepcopies share cache entries."""
    if editorial_rules is None:
        return ""
    payload = json.dumps(_canonicalize_rule_value(editorial_rules), sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()[:24]


def _audit_single_static_ast_file(
    py_path: Path,
    root: Path,
    chapters_dir_resolved: Path | None,
    available_icons: set[str],
    editorial_rules,
    buckets: dict[str, list[str]],
    *,
    forbidden_asset_substrings: tuple[str, ...] = (),
) -> tuple[int, int]:
    try:
        rel = py_path.relative_to(root).as_posix()
    except ValueError:
        rel = py_path.as_posix()
    resolved = py_path.resolve()
    is_top_chapter = chapters_dir_resolved is not None and resolved.parent == chapters_dir_resolved
    check_rtl = rel != "components/arabic.py"
    check_image_open = (
        rel not in _RAW_IMAGE_OPEN_EXEMPT_RELS
        and not rel.startswith("tests/")
        and not py_path.name.startswith("test_")
    )
    try:
        st = resolved.stat()
        cache_key = (
            str(resolved), st.st_mtime_ns, st.st_size, rel, is_top_chapter, check_rtl, check_image_open,
            frozenset(available_icons) if (is_top_chapter and available_icons is not None) else None,
            _editorial_rules_value_key(editorial_rules) if is_top_chapter else "",
            forbidden_asset_substrings if is_top_chapter else (),
        )
    except OSError:
        cache_key = None
    if cache_key is not None and cache_key in _STATIC_AST_FILE_CACHE:
        c_rtl, c_bidi, c_layout, c_scene, c_tot, c_ok = _STATIC_AST_FILE_CACHE[cache_key]
        buckets["rtl"].extend(c_rtl)
        buckets["bidi"].extend(c_bidi)
        buckets["layout"].extend(c_layout)
        buckets["scene"].extend(c_scene)
        return c_tot, c_ok
    try:
        tree, src_text = _parse_ast_and_source_cached(py_path, filename=rel)
    except SyntaxError as exc:
        if check_rtl:
            buckets["rtl"].append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
        if is_top_chapter:
            buckets["bidi"].append(f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})")
        return 0, 0

    visitor = _UnifiedStaticAuditVisitor(
        rel, is_chapter=is_top_chapter, check_rtl=check_rtl, check_image_open=check_image_open,
        available_icons=available_icons if is_top_chapter else None,
        editorial_rules=editorial_rules if is_top_chapter else None,
        forbidden_asset_substrings=forbidden_asset_substrings if is_top_chapter else (),
    )
    needs_full_visitor = (
        is_top_chapter
        or "RoundedRectangle" in src_text
        or (rel == "components/layout.py" and ("Circle" in src_text or "styled_icon" in src_text))
    )
    if not needs_full_visitor:
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func
                fn_name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
                if check_image_open and _is_raw_image_open_call(node):
                    visitor.layout_icon_violations.append(
                        f"{rel}:{node.lineno}: raw Image.open() bypasses {MAX_IMAGE_PIXELS // 1_000_000} MP cap "
                        "(use components.tokens.safe_open_image)"
                    )
                if check_rtl:
                    visitor._check_call_rtl_and_guards(node, fn_name)
                visitor._check_call_smartphone_and_chapter(node, fn_name or "")
    else:
        visitor.visit(tree)

    f_rtl = list(visitor.rtl_bypass_violations)
    f_bidi = list(visitor.bidi_numeral_violations)
    f_layout = [*visitor.violations, *visitor.layout_icon_violations]
    f_scene: list[str] = []
    c_tot = c_ok = 0
    if is_top_chapter:
        c_tot, c_ok, f_scene = _ast_check_scene_inheritance(tree, rel, py_path.name)
    if cache_key is not None:
        if len(_STATIC_AST_FILE_CACHE) >= 512:
            _STATIC_AST_FILE_CACHE.clear()
        _STATIC_AST_FILE_CACHE[cache_key] = (tuple(f_rtl), tuple(f_bidi), tuple(f_layout), tuple(f_scene), c_tot, c_ok)
    buckets["rtl"].extend(f_rtl)
    buckets["bidi"].extend(f_bidi)
    buckets["layout"].extend(f_layout)
    buckets["scene"].extend(f_scene)
    return c_tot, c_ok


def audit_static_scene_and_rtl_ast(episode_dir=None, *, repo_root=REPO_ROOT):
    """Single-pass static AST audit enforcing RTL-safe text routing, raw Image.open security guard,
    BiDi/numeral hygiene, smartphone/typography/conduit/clamp rules, and Scene base classes."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    chapters_dir = ep_dir / "chapters"
    chapters_dir_resolved = chapters_dir.resolve() if chapters_dir.is_dir() else None
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    editorial_rules = plugin.editorial_rules if plugin is not None else None
    forbidden_asset_substrings = (
        plugin.forbidden_asset_substrings
        if plugin is not None
        else (_DEFAULT_EPISODE_PLUGIN.forbidden_asset_substrings if _DEFAULT_EPISODE_PLUGIN is not None else ())
    )
    available_icons = _get_available_icon_stems(root / "assets" / "icons")

    buckets: dict[str, list[str]] = {"rtl": [], "bidi": [], "scene": [], "layout": []}
    scene_classes_total = 0
    scene_classes_compliant = 0
    seen_files: set[Path] = set()
    for py_path in _collect_static_ast_scan_files(root, chapters_dir):
        resolved = py_path.resolve()
        if resolved in seen_files:
            continue
        seen_files.add(resolved)
        c_tot, c_ok = _audit_single_static_ast_file(
            py_path,
            root,
            chapters_dir_resolved,
            available_icons,
            editorial_rules,
            buckets,
            forbidden_asset_substrings=forbidden_asset_substrings,
        )
        scene_classes_total += c_tot
        scene_classes_compliant += c_ok

    coverage_pct = round(100.0 * scene_classes_compliant / scene_classes_total, 2) if scene_classes_total > 0 else 100.0
    all_violations = buckets["rtl"] + buckets["bidi"] + buckets["scene"] + buckets["layout"]
    return {
        "ok": not all_violations,
        "rtl_safe_bounds_violations": len(buckets["rtl"]),
        "bidi_numeral_violations": len(buckets["bidi"]),
        "scene_inheritance_violations": len(buckets["scene"]),
        "layout_icon_violations": len(buckets["layout"]),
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
    ep_dir = _resolve_ep_dir(episode_dir, root)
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
                violations.append(f"{rel}:{cls_node.lineno} ({cls_node.name}): no main shot title size detected")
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


_COMPILED_SCREEN_RULES_CACHE: dict[tuple[tuple[str, str, int], ...], tuple[tuple[re.Pattern[str], str], ...]] = {}


def _get_compiled_screen_term_rules(editorial_rules: object) -> tuple[tuple[re.Pattern[str], str], ...]:
    """Compile and cache `screen_forbidden_terms` regexes keyed by deterministic rule content."""
    if editorial_rules is None:
        return ()
    specs: list[tuple[str, str, int]] = []
    for rule in _editorial_rule_list(editorial_rules, "screen_forbidden_terms"):
        if not isinstance(rule, dict) or not rule.get("pattern"):
            continue
        pat = str(rule["pattern"])
        label = str(rule.get("label") or pat)
        flags = re.IGNORECASE if str(rule.get("flags") or "").upper() == "IGNORECASE" else 0
        specs.append((pat, label, flags))
    if not specs:
        return ()
    key = tuple(specs)
    cached = _COMPILED_SCREEN_RULES_CACHE.get(key)
    if cached is not None:
        return cached
    compiled = tuple((re.compile(pat, flags), label) for pat, label, flags in specs)
    if len(_COMPILED_SCREEN_RULES_CACHE) >= 256:
        _COMPILED_SCREEN_RULES_CACHE.clear()
    _COMPILED_SCREEN_RULES_CACHE[key] = compiled
    return compiled


def _scan_editorial_and_bidi_text(
    rel_label,
    text,
    *,
    line_no=None,
    editorial_rules=None,
    check_screen_rules=False,
    compiled_forbidden_terms=None,
    compiled_screen_terms=None,
):
    """Scan a single text snippet via unified qc_core editorial policy plus table-driven BiDi, date, and numeric rules."""
    loc = f"{rel_label}:{line_no}" if line_no is not None else rel_label
    hits = list(
        scan_editorial_policy_text(
            text,
            location=loc,
            editorial_rules=editorial_rules,
            compiled_forbidden_terms=compiled_forbidden_terms,
        )
    )
    no_urls = _URL_STRIP_RE.sub("", text)
    if check_screen_rules:
        screen_rules = (
            compiled_screen_terms
            if compiled_screen_terms is not None
            else _get_compiled_screen_term_rules(editorial_rules)
        )
        for compiled_rx, label in screen_rules:
            if compiled_rx.search(no_urls):
                hits.append(f"{loc}: {label}")
    for rx, strip_urls, message in _EDITORIAL_TEXT_REGEX_RULES:
        if rx.search(no_urls if strip_urls else text):
            hits.append(f"{loc}: {message}")
    hits.extend(_check_arabic_diacritics_hygiene(no_urls, loc, check_tatweel=check_screen_rules))
    if _has_unbalanced_bidi(text):
        hits.append(f"{loc}: unbalanced BiDi isolate/override control characters")
    if "?" in text and _LATIN_QUESTION_ADJ_ARABIC_RE.search(no_urls):
        hits.append(f"{loc}: Latin '?' adjacent to Arabic copy forbidden (use Arabic '؟')")
    return hits


_REVERSED_PCT_RANGE_VALS_RE = re.compile(r"(?<![\w.%])(\d+(?:\.\d+)?)\s*[%٪]\s*[-–—]\s*(\d+(?:\.\d+)?)\s*[%٪]")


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


def _check_non_paragraph_label_newlines(
    tree: ast.Module,
    rel: str,
    doc_ids: set[int],
    *,
    calls: list[ast.Call] | None = None,
) -> list[str]:
    """Flag explicit newline literals inside non-paragraph scene label calls in chapters/shots*.py."""
    hits: list[str] = []
    iter_calls = calls if calls is not None else [n for n in ast.walk(tree) if isinstance(n, ast.Call)]
    for node in iter_calls:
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


def _qc_audit_py_editorial_file(
    py_path: Path,
    rel: str,
    editorial_rules,
    *,
    compiled_forbidden_terms=None,
    compiled_screen_terms=None,
) -> list[str]:
    """Audit one episode Python file via AST for editorial, BiDi, f-string, and label-newline hygiene."""
    try:
        snap = _get_chapter_ast_snapshot(py_path, filename=rel)
    except SyntaxError as exc:
        return [f"{rel}:{exc.lineno or 1}: SyntaxError ({exc.msg})"]
    tree, doc_ids = snap["tree"], snap["doc_ids"]
    regex_arg_ids: set[int] = set()
    indic_exempt_ids: set[int] = set()
    if py_path.name == "episode_config.py":
        for call_node in snap["calls"]:
            if isinstance(call_node.func, ast.Attribute) and call_node.func.attr == "compile":
                regex_arg_ids.update(
                    id(arg) for arg in call_node.args if isinstance(arg, ast.Constant) and isinstance(arg.value, str)
                )
    elif py_path.name == "episode_facts.py":
        for stmt in snap["ann_assigns"]:
            if (
                isinstance(stmt.target, ast.Name)
                and (stmt.target.id == "STALE_FIGURES_FORBIDDEN" or stmt.target.id.endswith("_indic_ar"))
                and stmt.value is not None
            ):
                indic_exempt_ids.update(
                    id(sub) for sub in ast.walk(stmt.value) if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
                )
    check_screen_py = py_path.parent.name == "chapters" and (
        py_path.name.startswith("shots") or py_path.name == "_helpers.py"
    )
    eff_forbidden = (
        compiled_forbidden_terms
        if compiled_forbidden_terms is not None
        else _core_get_compiled_episode_term_rules(editorial_rules, "forbidden_terms")
    )
    eff_screen = (
        compiled_screen_terms
        if compiled_screen_terms is not None
        else (_get_compiled_screen_term_rules(editorial_rules) if check_screen_py else ())
    )
    hits: list[str] = []
    for node in snap["str_constants"]:
        if id(node) in regex_arg_ids:
            continue
        node_hits = _scan_editorial_and_bidi_text(
            rel,
            node.value,
            line_no=node.lineno,
            editorial_rules=editorial_rules,
            check_screen_rules=check_screen_py,
            compiled_forbidden_terms=eff_forbidden,
            compiled_screen_terms=eff_screen,
        )
        if id(node) in indic_exempt_ids:
            node_hits = [h for h in node_hits if "Eastern Arabic-Indic digits" not in h]
        hits.extend(node_hits)
    for node in (*snap["joined_strs"], *snap["calls"]):
        hits.extend(_audit_dynamic_fstring_and_numeric_expr_node(node, rel))
    if check_screen_py and py_path.name.startswith("shots"):
        hits.extend(_check_non_paragraph_label_newlines(tree, rel, doc_ids, calls=snap["calls"]))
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
    ep_dir = _resolve_ep_dir(episode_dir, root)
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    editorial_rules = plugin.editorial_rules if plugin is not None else None
    compiled_forbidden = _core_get_compiled_episode_term_rules(editorial_rules, "forbidden_terms")
    compiled_screen = _get_compiled_screen_term_rules(editorial_rules)
    violations: list[str] = []
    checked_files: list[str] = []

    def _rel(p: Path) -> str:
        try:
            return p.relative_to(root).as_posix()
        except ValueError:
            return p.as_posix()

    chapters_dir = ep_dir / "chapters"
    py_targets = sorted(chapters_dir.glob("shots*.py")) if chapters_dir.is_dir() else []
    py_targets.extend(
        c for c in (chapters_dir / "drivers.py", chapters_dir / "_helpers.py", ep_dir / "episode_facts.py", ep_dir / "episode_config.py")
        if c.is_file()
    )
    for py_path in py_targets:
        rel = _rel(py_path)
        checked_files.append(rel)
        violations.extend(
            _qc_audit_py_editorial_file(
                py_path,
                rel,
                editorial_rules,
                compiled_forbidden_terms=compiled_forbidden,
                compiled_screen_terms=compiled_screen,
            )
        )

    text_targets = [
        ep_dir / name for name in (
            "script_segments.json", "metadata_seo.md", "episode.json", "localization_manifest.json",
            "media_themes.json", "engagement_kit.md", "analytics_cadence.json", "sources_config.json",
        )
    ]
    canonical_script = ep_dir / (plugin.script_filename if plugin is not None else "script.txt")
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
        is_ep_json = path.name == "episode.json"
        path_rules = None if is_ep_json else editorial_rules
        path_forbidden = () if is_ep_json else compiled_forbidden
        path_screen = () if is_ep_json else compiled_screen
        check_screen_txt = path.name.startswith("captions.ar.") or (path.name.startswith("script") and path.suffix == ".txt")
        for idx, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            violations.extend(
                _scan_editorial_and_bidi_text(
                    rel,
                    line,
                    line_no=idx,
                    editorial_rules=path_rules,
                    check_screen_rules=check_screen_txt,
                    compiled_forbidden_terms=path_forbidden,
                    compiled_screen_terms=path_screen,
                )
            )

    return _audit_result(violations, checked_files=len(checked_files))


def _read_png_color_chunks(png_path: str | Path) -> dict[str, object]:
    """Streamingly inspect PNG color chunks (`cICP`, `iCCP`, `sRGB`) prior to `IDAT` in O(1) RAM."""
    cicp: bytes | None = None
    has_iccp = False
    has_srgb = False
    srgb_intent: int | None = None
    with open(png_path, "rb") as fh:
        sig = fh.read(8)
        if sig != b"\x89PNG\r\n\x1a\n":
            return {"cicp": None, "has_iccp": False, "has_srgb": False, "srgb_intent": None, "dual_iccp_srgb": False}
        while True:
            hdr = fh.read(8)
            if len(hdr) < 8:
                break
            length, ch_type = struct.unpack(">I4s", hdr)
            if ch_type == b"cICP" and length == 4:
                cicp = fh.read(4)
                fh.seek(4, 1)
                continue
            if ch_type == b"iCCP":
                has_iccp = True
            elif ch_type == b"sRGB":
                has_srgb = True
                if length == 1:
                    raw_intent = fh.read(1)
                    if len(raw_intent) == 1:
                        srgb_intent = raw_intent[0]
                    fh.seek(4, 1)
                    continue
            if ch_type in (b"IDAT", b"IEND"):
                break
            fh.seek(length + 4, 1)
    return {
        "cicp": cicp,
        "has_iccp": has_iccp,
        "has_srgb": has_srgb,
        "srgb_intent": srgb_intent,
        "dual_iccp_srgb": bool(has_iccp and has_srgb),
    }


def _validate_png_color_chunks(
    label: str,
    chunks: dict[str, object],
    *,
    require_cicp: bool = False,
    require_srgb_fallback: bool = True,
) -> list[str]:
    """Return color-chunk violations for missing/invalid cICP, sRGB fallback, or illegal dual iCCP+sRGB."""
    errs: list[str] = []
    cicp_raw = chunks.get("cicp")
    cicp_srgb = cicp_raw == PNG_CICP_SRGB_PAYLOAD
    if chunks.get("dual_iccp_srgb"):
        errs.append(f"{label}: invalid PNG with both iCCP and sRGB chunks (W3C PNG forbids dual iCCP+sRGB)")
    if require_cicp and not cicp_srgb:
        cicp_list = list(cicp_raw) if isinstance(cicp_raw, (bytes, bytearray)) else None
        errs.append(
            f"{label}: missing or non-sRGB PNG Third Edition cICP chunk "
            f"(expected {list(PNG_CICP_SRGB_PAYLOAD)}, got {cicp_list})"
        )
    if require_srgb_fallback:
        has_srgb = bool(chunks.get("has_srgb"))
        intent = chunks.get("srgb_intent")
        if not has_srgb or not isinstance(intent, int) or not (0 <= intent <= 3):
            errs.append(f"{label}: missing or invalid PNG sRGB fallback chunk (expected rendering intent 0..3, got {intent!r})")
    return errs


def audit_rendered_pngs(
    png_paths,
    *,
    min_indigo_ratio=0.35,
    require_cicp=False,
    require_srgb_fallback=True,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
):
    """Run Manim-free indigo dominance + visual QC + PNG Third Edition cICP/sRGB checks in a single PNG decode pass per file."""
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
        chunks = _read_png_color_chunks(p)
        cicp_raw = chunks["cicp"]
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
        rec["cicp"] = list(cicp_raw) if isinstance(cicp_raw, (bytes, bytearray)) else None
        rec["cicp_srgb"] = cicp_srgb
        rec["has_iccp"] = bool(chunks["has_iccp"])
        rec["has_srgb"] = bool(chunks["has_srgb"])
        rec["srgb_intent"] = chunks["srgb_intent"]
        rec["dual_iccp_srgb"] = bool(chunks["dual_iccp_srgb"])
        results.append(rec)
        if not rec["ok"]:
            violations.append(
                f"{rec['path']}: indigo dominance {rec['indigo_ratio']:.2%} < {rec['min_indigo_ratio']:.2%} "
                f"(mean_rgb={rec['mean_rgb']})"
            )
        chunk_errs = _validate_png_color_chunks(
            str(rec["path"]),
            chunks,
            require_cicp=bool(require_cicp),
            require_srgb_fallback=bool(require_srgb_fallback),
        )
        if chunk_errs:
            rec["ok"] = False
            violations.extend(chunk_errs)
        violations.extend(vis["violations"])
    return {"ok": len(violations) == 0, "results": results, "violations": violations}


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


def _qcl_audit_runtime_ui_tracks(theme, check_fg_on_bgs, violations: list[str]) -> int:
    if importlib.util.find_spec("manim") is None:
        return 0
    checked_components = 0
    try:
        from components.charts import bar_chart_rtl, progress_bar_rtl, speedometer_gauge
        from components.three_d import radial_gauge_3d

        samples = (
            ("radial_gauge_3d(0%)", radial_gauge_3d(0.0), None),
            ("radial_gauge_3d(72%)", radial_gauge_3d(0.72, color=theme.C.GOLD), None),
            ("progress_bar_rtl", progress_bar_rtl("تقدم", 0.50, color=theme.C.GOLD), 0.90),
            ("bar_chart_rtl", bar_chart_rtl([("عنصر", 50.0, "50%", theme.C.GOLD)]).rows[0], 0.90),
            ("speedometer_gauge", speedometer_gauge(60.0, "اختبار", color=theme.C.GOLD), 0.90),
        )
        for label, comp, min_stroke_op in samples:
            checked_components += 1
            rim_hex = getattr(comp, "track_rim_color", None) or getattr(comp, "track_color", None)
            chan_hex = getattr(comp, "track_channel_color", None)
            fill_hex = getattr(comp, "arc_color", None) or getattr(comp, "fill_color_hex", None)
            if not rim_hex:
                violations.append(f"runtime {label}: missing track_rim_color/track_color attribute")
            else:
                check_fg_on_bgs(rim_hex, f"runtime {label}: track rim {rim_hex}")
            if min_stroke_op is not None and (rim_mob := getattr(comp, "track_rim", None) or getattr(comp, "track", None)) is not None:
                st_op, st_w = float(rim_mob.get_stroke_opacity()), float(rim_mob.get_stroke_width())
                if st_w <= 0.0 or st_op < min_stroke_op:
                    violations.append(
                        f"runtime {label}: track rim stroke too weak (width={st_w:.2f}, opacity={st_op:.2f} < {min_stroke_op:.2f})"
                    )
            if chan_hex and fill_hex:
                cr_f, lc_f = theme.contrast_ratio(fill_hex, chan_hex), abs(theme.apca_contrast(fill_hex, chan_hex))
                if cr_f < theme.WCAG_AA_LARGE or lc_f < theme.APCA_LC_LARGE:
                    violations.append(
                        f"runtime {label}: active fill {fill_hex} vs channel {chan_hex} (WCAG={cr_f:.2f}:1, APCA |Lc|={lc_f:.1f})"
                    )
    except Exception as exc:
        violations.append(f"runtime UI track audit failed: {exc}")
    return checked_components


def _audit_ui_track_boundaries_and_overrides(repo_root=REPO_ROOT, *, require_runtime_components: bool = False) -> dict:
    """Audit chart/gauge non-text track boundaries (WCAG 2.2 SC 1.4.11 >= 3.0:1 & APCA |Lc| >= 45),
    forbid legacy `_DARK_GAUGE_TRACK` / `TRACK_DARK` tokens, and flag low-contrast chapter `track_color=` overrides."""
    theme = _theme_tokens
    root = Path(repo_root)
    violations: list[str] = []
    checked_files = checked_overrides = 0
    bgs = (("BG", theme.C.BG), ("SURFACE", theme.C.SURFACE), ("INDIGO", theme.C.INDIGO))
    legacy_tokens = ("_DARK_GAUGE_TRACK", "TRACK_DARK")

    def _check_fg_on_bgs(fg_hex: str, prefix: str) -> None:
        for bg_name, bg_hex in bgs:
            cr, lc = theme.contrast_ratio(fg_hex, bg_hex), abs(theme.apca_contrast(fg_hex, bg_hex))
            if cr < theme.WCAG_AA_LARGE or lc < theme.APCA_LC_LARGE:
                violations.append(f"{prefix} fails on {bg_name} (WCAG={cr:.2f}:1, APCA |Lc|={lc:.1f})")

    def _scan_call_kws(call: ast.Call, rel: str) -> None:
        nonlocal checked_overrides
        for kw in call.keywords:
            if kw.arg == "TRACK_DARK":
                violations.append(f"{rel}:{call.lineno}: forbidden legacy token keyword TRACK_DARK")
            elif kw.arg == "track_color" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, str):
                val = kw.value.value.strip()
                if _HEX_COLOR_RE.fullmatch(val):
                    checked_overrides += 1
                    _check_fg_on_bgs(val, f"{rel}:{call.lineno}: hardcoded track_color={val!r}")

    scan_paths = [p for n in ("tokens.py", "three_d.py", "charts.py") if (p := root / "components" / n).is_file()]
    if (videos_dir := root / "videos").is_dir():
        scan_paths.extend(sorted(videos_dir.glob("*/chapters/shots*.py")))

    for path in scan_paths:
        rel = path.relative_to(root).as_posix()
        try:
            is_chapter_shot = path.parent.name == "chapters" and path.name.startswith("shots")
            snap = _get_chapter_ast_snapshot(path, filename=rel) if is_chapter_shot else None
            tree = snap["tree"] if snap is not None else _parse_ast_cached(path, filename=rel)
        except SyntaxError:
            continue
        checked_files += 1
        if snap is not None:
            for assign in snap["assigns"]:
                for tgt in assign.targets:
                    if isinstance(tgt, ast.Name) and tgt.id in legacy_tokens:
                        violations.append(f"{rel}:{assign.lineno}: forbidden legacy dark track definition {tgt.id!r}")
            for call in snap["calls"]:
                _scan_call_kws(call, rel)
            src_txt = snap.get("text") if isinstance(snap.get("text"), str) else path.read_text(encoding="utf-8")
            if "_DARK_GAUGE_TRACK" in src_txt or "TRACK_DARK" in src_txt:
                for node in ast.walk(tree):
                    if isinstance(node, ast.Name) and node.id in legacy_tokens:
                        violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track token {node.id!r}")
                    elif isinstance(node, ast.Attribute) and node.attr in legacy_tokens:
                        violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track attribute {node.attr!r}")
        else:
            for node in ast.walk(tree):
                if isinstance(node, ast.Name) and node.id in legacy_tokens:
                    violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track token {node.id!r}")
                elif isinstance(node, ast.Attribute) and node.attr in legacy_tokens:
                    violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track attribute {node.attr!r}")
                elif isinstance(node, ast.Assign):
                    for tgt in node.targets:
                        if isinstance(tgt, ast.Name) and tgt.id in legacy_tokens:
                            violations.append(f"{rel}:{node.lineno}: forbidden legacy dark track definition {tgt.id!r}")
                elif isinstance(node, ast.Call):
                    _scan_call_kws(node, rel)

    checked_components = _qcl_audit_runtime_ui_tracks(theme, _check_fg_on_bgs, violations)
    if require_runtime_components and checked_components == 0:
        violations.append(
            "runtime Manim UI track contrast audit checked 0 components "
            "(manim unavailable; fail-closed during --audit-deliver; pass --static-only to opt out)"
        )
    elif checked_files == 0 and checked_components == 0 and checked_overrides == 0:
        violations.append("headless UI track contrast audit checked 0 files, 0 components, and 0 overrides (fail-closed)")
    return {
        "ok": not violations, "checked_files": checked_files,
        "checked_components": checked_components, "checked_overrides": checked_overrides, "violations": violations,
    }


def check_wcag_30_compliance(repo_root=REPO_ROOT, *, require_runtime_components: bool = False):
    """Verify full W3C WCAG 3.0 (APCA) compliance enforced alongside W3C WCAG 2.2 AA/AAA:
    WCAG 2.2 relative luminance (>= 4.5:1 normal, >= 3.0:1 large/UI), APCA perceptual contrast
    (|Lc| >= 75 fluent body / >= 60 body & headings / >= 45 large titles & UI tracks),
    runtime/AST chart track boundary audit, Primary > Secondary typography hierarchy,
    cognitive complexity budget, and EBU R95 10% safe zones."""
    theme = _theme_tokens

    violations = []
    wcag_pairs = theme.validate_all_wcag_pairs()
    apca_pairs = validate_apca_contrast_pairs()
    if not wcag_pairs:
        violations.append("headless WCAG 2.2 contrast audit checked 0 token pairs (fail-closed)")
    if not apca_pairs:
        violations.append("headless WCAG 3.0 APCA contrast audit checked 0 token pairs (fail-closed)")
    ui_track_audit = _audit_ui_track_boundaries_and_overrides(
        repo_root=repo_root, require_runtime_components=require_runtime_components,
    )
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
    if fluent_checked == 0:
        violations.append("headless WCAG 3.0 fluent-body contrast audit checked 0 pairs (fail-closed)")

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
        violations.append(f"EBU R95 safe-zone mismatch: side_frac={SAFE_MARGIN_SIDE_FRAC}, width_frac={SAFE_WIDTH_FRAC}")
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
        violations.append(f"Exact 10% bottom safe-margin mismatch: MOBILE_CAPTION_FLOOR_Y={floor_y} (expected {SAFE_MARGIN_MIN_Y})")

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
            effectiveness_violations.append(f"ISO 9241-11 effectiveness: SIZE.{tier_name}={tier_val} < MIN_FONT_SIZE({min_font})")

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
        efficiency_violations.append(f"ISO 9241-210 efficiency: SCALE_HIERARCHY.max_secondary_ratio={max_sec_ratio:.4f} > 2/3")
    if str(getattr(hier, "primary_weight", "")) != "Bold":
        efficiency_violations.append(f"ISO 9241-210 efficiency: SCALE_HIERARCHY.primary_weight={hier.primary_weight!r} != 'Bold'")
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
            satisfaction_violations.append(f"ISO 9241-11 satisfaction: OPACITY.{op_name}={op_val} outside [{min_card}, {max_card}]")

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
        violations.append(f"canonical clips/ and thumbnails/ require lossless {LOSSLESS_IMAGE_FORMAT}, got {detected} ({p.name})")
    return {
        "ok": len(violations) == 0,
        "format": detected,
        "experimental": detected in EXPERIMENTAL_IMAGE_FORMATS,
        "canonical_lossless_required": is_canonical_lossless_dir,
        "path": str(p),
        "violations": violations,
    }


def inspect_audio_codec_readiness(
    probe_payload=None, *, platform="youtube", require_encoders=False, timeout=DEFAULT_FFPROBE_TIMEOUT,
):
    """Verify mandatory `AAC-LC 48 kHz` for YouTube/Facebook delivery while reporting verified
    YouTube `Opus` and `Eclipsa Audio` (`AOMedia IAMF v1.0.0 / v1.1.0`) readiness."""
    am_mod = _audio_master_mod
    eclipsa_std = am_mod.ECLIPSA_AUDIO_STANDARD
    ffmpeg_available = bool(shutil.which("ffmpeg"))
    default_yt_readiness = {
        "canonical_delivery_codec": "AAC-LC 48 kHz", "aac_lc_available": False, "opus_available": False,
        "eclipsa_audio_standard": eclipsa_std, "eclipsa_iamf_muxer_available": False,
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
    common_fields = {
        "ffmpeg_available": ffmpeg_available, "platform": plat,
        "opus_available": bool(yt_readiness.get("opus_available")),
        "eclipsa_audio_standard": yt_readiness.get("eclipsa_audio_standard", eclipsa_std),
        "eclipsa_iamf_muxer_available": bool(yt_readiness.get("eclipsa_iamf_muxer_available")),
        "youtube_audio_readiness": yt_readiness,
    }
    if probe_payload is None:
        has_aac = bool(yt_readiness.get("aac_lc_available"))
        violations = []
        if not ffmpeg_available:
            ok, status = (False, "FAIL") if require_encoders else (True, "SKIPPED_MISSING_TOOL")
            if require_encoders:
                violations.append("ffmpeg binary not found on PATH; cannot verify required AAC-LC encoder 'aac'")
        elif has_aac:
            ok, status = True, "PASS"
        else:
            ok, status = False, "FAIL"
            violations.append("ffmpeg is installed without required AAC-LC encoder 'aac'")
        return {
            **common_fields, "ok": ok, "status": status, "violations": violations,
            "mandatory_delivery_codec": "AAC-LC 48 kHz", "aac_lc_available": has_aac,
        }

    streams = (probe_payload or {}).get("streams") or []
    au = next((s for s in streams if s.get("codec_type") == "audio"), {})
    codec, profile, sr = str(au.get("codec_name") or "").strip().lower(), str(au.get("profile") or "").strip(), _safe_int(au.get("sample_rate"))
    is_aac_lc = codec == "aac" and (not profile or profile.upper() == "LC") and sr == 48000
    is_opus = codec == "opus" and sr == 48000
    is_eclipsa = codec in {"iamf", "eclipsa"} and sr == 48000
    violations = []
    if plat in {"youtube", "facebook"}:
        if not is_aac_lc:
            violations.append(f"{plat} delivery requires AAC-LC @ 48000 Hz (got codec={codec!r}, profile={profile!r}, sr={sr!r})")
    elif not (is_aac_lc or is_opus or is_eclipsa):
        violations.append(f"expected AAC-LC, Opus, or Eclipsa Audio @ 48000 Hz (got codec={codec!r}, profile={profile!r}, sr={sr!r})")
    ok = not violations
    return {
        **common_fields, "ok": ok, "status": "PASS" if ok else "FAIL", "codec": codec, "profile": profile,
        "sample_rate": sr, "is_aac_lc": is_aac_lc, "is_opus": is_opus, "is_eclipsa_audio": is_eclipsa, "violations": violations,
    }


def check_wcag_contrast(*, precomputed_wcag_30=None):
    """Enforce BOTH WCAG 2.2 AA/AAA (>= 4.5:1 normal, >= 3.0:1 large/UI, >= 7.0:1 AAA)
    AND WCAG 3.0 APCA (|Lc| >= 75 fluent body, >= 60 body/headings, >= 45 large titles)."""
    try:
        w30 = dict(precomputed_wcag_30) if isinstance(precomputed_wcag_30, dict) else check_wcag_30_compliance()
        if not w30["ok"]:
            return {"name": "wcag_contrast", "ok": False, "detail": w30["detail"], "wcag_3_0": w30}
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
        return {"name": "wcag_contrast", "ok": False, "detail": f"WCAG 2.2 + WCAG 3.0 APCA contrast gate failed: {exc}"}


_DEFAULT_CHECK_WCAG_CONTRAST = check_wcag_contrast


def _audit_standards_ttml_tracks(ep_dir: Path, violations: list[str]) -> int:
    ttml_checked = 0
    captions_dir = ep_dir / "captions"
    checked_ttml_names: set[str] = set()
    if not captions_dir.is_dir():
        violations.append("missing captions/ directory for required AR + EN TTML 1.0 tracks")
        return 0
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
            continue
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
    return ttml_checked


def check_standards_readiness(
    episode_dir=None, *, repo_root=REPO_ROOT, require_runtime_encoders=False, require_runtime_components=False,
):
    """Invoke broadcast, accessibility, ergonomics, codec, lossless PNG, C2PA, and TTML 1.0 standards checks."""
    ep_dir = _resolve_ep_dir(episode_dir, Path(repo_root))
    violations, warnings = [], []
    wcag_res = check_wcag_30_compliance(require_runtime_components=require_runtime_components)
    iso_res, color_mgmt = check_iso_9241_ergonomics(), inspect_color_management_readiness()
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
    ui_checked_comp = int((wcag_res.get("ui_track_audit") or {}).get("checked_components", 0))
    runtime_ui_skipped = not require_runtime_components and ui_checked_comp == 0

    image_checked = 0
    for sub in ("clips", "thumbnails"):
        if (sdir := ep_dir / sub).is_dir():
            for img_file in sorted(sdir.iterdir()):
                if img_file.is_file() and img_file.suffix.lower() in (".png", ".jxl", ".avif"):
                    img_rep = inspect_experimental_image_format(img_file)
                    image_checked += 1
                    if not img_rep.get("ok"):
                        violations.extend(img_rep.get("violations") or [f"invalid image format: {img_file.name}"])

    ttml_checked = _audit_standards_ttml_tracks(ep_dir, violations)
    if ttml_checked == 0:
        violations.append("no valid TTML 1.0 caption files checked (ttml_files_checked == 0)")

    ok = not violations
    codec_summary = (
        "HEVC/AAC-LC encoders verified" if (video_codecs.get("status") == "PASS" and audio_codecs.get("status") == "PASS")
        else ("runtime encoders unverified (ffmpeg unavailable)" if missing_tool else "runtime encoder check failed")
    )
    c2pa_summary = ("C2PA active (JUMBF+c2patool)" if c2pa.get("tool_available") else "C2PA active (pure-Python JUMBF)") if c2pa.get("ok") else "C2PA failed"
    detail = (
        f"Standards readiness passed (WCAG 2.2 AA/AAA + 3.0 APCA, ISO 9241-11/210, ITU-R BT.709 SDR, "
        f"{codec_summary}, {image_checked} canonical PNG(s), {ttml_checked} TTML 1.0 track(s), {c2pa_summary})"
        if ok else f"Standards readiness failed with {len(violations)} violation(s): {'; '.join(violations[:3])}"
    )
    return {
        "name": "standards_readiness", "ok": ok, "status": "PASS" if ok else "FAIL",
        "require_runtime_encoders": bool(require_runtime_encoders),
        "require_runtime_components": bool(require_runtime_components),
        "runtime_ui_tracks_skipped": runtime_ui_skipped,
        "wcag_3_0": wcag_res, "iso_9241_ergonomics": iso_res, "color_management": color_mgmt,
        "video_codecs": video_codecs, "audio_codecs": audio_codecs, "c2pa_provenance": c2pa,
        "lossless_images_checked": image_checked, "ttml_files_checked": ttml_checked,
        "loudness_standards": AUDIO_LOUDNESS_STANDARDS, "warnings": warnings, "violations": violations, "detail": detail,
    }


_PREMATURE_PROMISE_PATTERNS = (
    re.compile(r"\b(?:january|jan\.?|february|feb\.?)\s+202[7-9]\b", re.IGNORECASE),
    re.compile(r"(?:يناير|كانون\s+الثاني|فبراير|شباط)\s+" r"(?:202[7-9]|ألفين\s+و(?:سبعة|ثمانية|تسعة)\s+وعشرين)"),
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
                                violations.append(f"{py_path.name}:{node.lineno} wait({val:.2f}s) > {limit}s")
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
    snap = _get_chapter_ast_snapshot(Path(py_path), filename=str(py_path))
    for node in snap["str_constants"]:
        yield getattr(node, "lineno", 0), node.value


def _find_premature_closing_promises(root, episode_dir=None):
    """Flag unproduced future-dated video promises (e.g. 'January 2027') in script or closing shot."""
    findings = []
    ep_dir = _resolve_ep_dir(episode_dir, root)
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
                findings.append(f"{rel_script}: premature future-dated closing promise {snippet!r}")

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
                        findings.append(f"{closing_shot_name}:{lineno}: premature future-dated closing promise {snippet!r}")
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
                m = _BEAT_CUE_KEY_RE.match(str(item[0]))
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
                    mj = _BEAT_CUE_KEY_RE.match(str(it_j[0]))
                    if mj and mj.group(1) == pref:
                        cluster.append((int(mj.group(3)), str(it_j[0]), float(it_j[2])))
                        j += 1
                    else:
                        break
                clusters_checked += 1
                bnums = [c[0] for c in cluster]
                ts_vals = [c[2] for c in cluster]
                if bnums != sorted(bnums) or len(set(bnums)) != len(bnums):
                    violations.append(f"{py_path.name} {tgt.id} {pref} beat cluster mis-ordered indices: {bnums}")
                if ts_vals != sorted(ts_vals):
                    violations.append(f"{py_path.name} {tgt.id} {pref} beat cluster non-monotonic timestamps: {ts_vals}")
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


def _load_aligned_episode_cues(ep_dir) -> dict | None:
    """Parse `drivers.py` + `script_segments.json` and align chapter word cues via the canonical compiled timeline."""
    ep_path = Path(ep_dir)
    drivers_path = ep_path / "chapters" / "drivers.py"
    segments_path = ep_path / "script_segments.json"
    if not drivers_path.is_file() or not segments_path.is_file():
        return None
    tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    ch_cues, ret_beats_map, focus_shots_map = _extract_drivers_pacing_metadata(tree)
    if not ch_cues:
        return None
    try:
        data = read_json_file(segments_path)
    except Exception:
        return None
    raw_segs = data.get("segments") or []
    total_dur = float(data.get("timeline_duration_s") or 0.0)
    if not raw_segs or total_dur <= 0.0:
        return None
    has_en = all(isinstance(s, dict) and bool(s.get("en")) for s in raw_segs)
    if has_en:
        shot_cuts = None
        try:
            shot_cuts = _loc_publish_mod.extract_episode_shot_cuts(
                ep_path.name,
                repo_root=ep_path.parent.parent,
                total_duration_s=total_dur,
            ) or None
        except Exception:
            shot_cuts = None
        timeline = _loc_publish_mod.compile_canonical_episode_timeline(
            data,
            total_duration_s=total_dur,
            shot_cuts=shot_cuts,
        )
        words = list(timeline["words"])  # type: ignore[arg-type]
        span_tuples: dict[str, tuple[float, float]] = dict(timeline["chapter_spans"])  # type: ignore[arg-type]
        total_dur = float(timeline["total_duration_s"])  # type: ignore[arg-type]
    else:
        # Synthetic AR-only unit-test fixture without English translations
        gap_s = float(data.get("gap_s", 0.1))
        sdh_total = sum(float(s.get("duration_s", 1.0)) for s in raw_segs if s.get("kind") == "sdh")
        nar_budget = max(1.0, total_dur - sdh_total - gap_s * max(0, len(raw_segs) - 1))
        weights = [
            max(1, len([t for t in str(s.get("ar", "")).split() if t.strip(_ARABIC_CUE_PUNCT)]))
            if s.get("kind") == "narration" else 0
            for s in raw_segs
        ]
        tot_w = float(sum(weights)) or 1.0
        words = []
        ch_spans: dict[str, list[float]] = {}
        cursor = 0.0
        for idx, (s, w) in enumerate(zip(raw_segs, weights)):
            ch_id = f"ch{int(s.get('chapter') or 1):02d}"
            dur = float(s.get("duration_s", 1.0)) if s.get("kind") == "sdh" else nar_budget * (w / tot_w)
            seg_start, seg_end = cursor, cursor + dur
            if s.get("kind") != "sdh":
                toks = [t for t in str(s.get("ar", "")).split() if t]
                if toks:
                    step = dur / len(toks)
                    for ti, tok in enumerate(toks):
                        words.append({"word": tok, "start": round(seg_start + ti * step, 4), "end": round(seg_start + (ti + 1) * step, 4)})
            if ch_id not in ch_spans:
                ch_spans[ch_id] = [seg_start, seg_end]
            else:
                ch_spans[ch_id][0] = min(ch_spans[ch_id][0], seg_start)
                ch_spans[ch_id][1] = max(ch_spans[ch_id][1], seg_end)
            cursor = seg_end + (gap_s if idx + 1 < len(raw_segs) else 0.0)
        span_tuples = {k: (v[0], v[1]) for k, v in ch_spans.items()}
    ordered_ids = sorted(ch_cues.keys())
    if not ordered_ids or not span_tuples:
        return None
    aligned = _align_chapters_word_cues({k: ch_cues[k] for k in ordered_ids}, words, chapter_spans=span_tuples)
    return {
        "drivers_name": drivers_path.name,
        "tree": tree,
        "ch_cues": ch_cues,
        "ret_beats_map": ret_beats_map,
        "focus_shots_map": focus_shots_map,
        "ordered_ids": ordered_ids,
        "span_tuples": span_tuples,
        "aligned": aligned,
        "total_dur": total_dur,
    }


def _audit_aligned_chapter_tail_holds(root, ep_dir, max_tail_hold=4.0, *, precomputed_alignment: dict | None = None):
    """Compute aligned chapter-end cue tail holds from chapter cue tables and chapter durations,
    failing any chapter whose tail hold exceeds `max_tail_hold` seconds (default 4.0s)."""
    bundle = precomputed_alignment if precomputed_alignment is not None else _load_aligned_episode_cues(ep_dir)
    if not bundle:
        return 0, [], {}
    drivers_name = bundle["drivers_name"]
    ordered_ids = bundle["ordered_ids"]
    span_tuples = bundle["span_tuples"]
    aligned = bundle["aligned"]
    total_dur = bundle["total_dur"]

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
            violations.append(f"{drivers_name} {ch_id} aligned chapter tail hold {tail_hold:.3f}s > {float(max_tail_hold):.1f}s")
    return len(tails), violations, tails


def _shot_prefix_for_focus(shot_name: str) -> str:
    """Extract canonical shot cue prefix (e.g. `S53D`, `S21b`, `S81d2`, `S07`) from a shot class name."""
    m = re.match(r"^(S\d+(?:[a-z]\d?|[A-Z](?=[A-Z]))?)", str(shot_name))
    return m.group(1) if m else str(shot_name)


def _eval_ast_retention_value(node: ast.AST):
    """Safely evaluate a RETENTION_BEATS AST node, allowing color constants like `C.GOLD`."""
    if isinstance(node, ast.Constant):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, (ast.USub, ast.UAdd)):
        val = _eval_ast_retention_value(node.operand)
        return -val if isinstance(node.op, ast.USub) else +val
    if isinstance(node, ast.Tuple):
        return tuple(_eval_ast_retention_value(e) for e in node.elts)
    if isinstance(node, ast.List):
        return [_eval_ast_retention_value(e) for e in node.elts]
    if isinstance(node, ast.Dict):
        return {
            _eval_ast_retention_value(k): _eval_ast_retention_value(v)
            for k, v in zip(node.keys, node.values)
            if k is not None
        }
    if isinstance(node, ast.Attribute):
        base = _eval_ast_retention_value(node.value)
        return f"{base}.{node.attr}"
    if isinstance(node, ast.Name):
        return node.id
    raise ValueError(f"Unsupported AST node in RETENTION_BEATS: {type(node).__name__}")


def _extract_drivers_pacing_metadata(tree: ast.AST) -> tuple[dict[str, list], dict[str, list[tuple]], dict[str, list[str]]]:
    """Extract CH*_WORD_CUES, RETENTION_BEATS, and CAMERA_FOCUS_PUSHES shot names from drivers.py AST."""
    ch_cues: dict[str, list] = {}
    ret_beats: dict[str, list[tuple]] = {}
    focus_shots: dict[str, list[str]] = {}
    for stmt in getattr(tree, "body", ()):
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name):
                    m_ch = _CH_WORD_CUES_NAME_RE.match(tgt.id)
                    if m_ch:
                        try:
                            ch_cues[f"ch{int(m_ch.group(1)):02d}"] = list(ast.literal_eval(stmt.value))
                        except Exception:
                            continue
        elif isinstance(stmt, ast.ClassDef):
            m_cls = _CHAPTER_CLASS_RE.match(stmt.name)
            if not m_cls:
                continue
            ch_id = f"ch{int(m_cls.group(1)):02d}"
            for body_stmt in stmt.body:
                if not isinstance(body_stmt, ast.Assign):
                    continue
                for tgt in body_stmt.targets:
                    if isinstance(tgt, ast.Name) and tgt.id == "RETENTION_BEATS":
                        try:
                            raw = _eval_ast_retention_value(body_stmt.value)
                            ret_beats[ch_id] = [tuple(x) for x in raw]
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
        m_cls = _CHAPTER_CLASS_RE.match(stmt.name)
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


_FORBIDDEN_IMPERATIVE_REHOOK_CALLS = frozenset({"play_rehook_beat", "_play_rehook_beat", "play_pill_rehook", "_play_cta_beat"})

_REVEAL_BODY_FUNCS = ("_reveal_show_body", "_reveal_cued_body", "_reveal_graph_body", "_reveal_linear_body",)


def _audit_rehook_and_reveal_ast_parity(root, ep_dir) -> tuple[int, list[str]]:
    """Verify zero imperative re-hook calls in chapters/shots*.py and reveal-mode focus-push hooks."""
    checks_done = 0
    violations: list[str] = []
    chapters_dir = Path(ep_dir) / "chapters"
    if chapters_dir.is_dir():
        for sf in sorted(chapters_dir.glob("shots*.py")):
            snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
            checks_done += 1
            for call in snap["calls"]:
                cname = _call_func_name(call) or ""
                if cname in _FORBIDDEN_IMPERATIVE_REHOOK_CALLS:
                    violations.append(
                        f"{sf.name}:{call.lineno}: imperative re-hook call {cname}() is forbidden; "
                        f"declare visual config in RETENTION_BEATS"
                    )

    shot_helpers_path = Path(root) / "components" / "shot_helpers.py"
    if shot_helpers_path.is_file():
        sh_tree = _parse_ast_cached(shot_helpers_path, filename=str(shot_helpers_path))
        fn_map = {n.name: n for n in getattr(sh_tree, "body", ()) if isinstance(n, ast.FunctionDef)}
        for fn_name in _REVEAL_BODY_FUNCS:
            checks_done += 1
            fn_node = fn_map.get(fn_name)
            if fn_node is None:
                continue
            has_hook = any(
                isinstance(n, ast.Call) and (_call_func_name(n) or "") in ("_complete_revealed_cue", "_maybe_fire_extra_focus_cue")
                for n in ast.walk(fn_node)
            )
            if not has_hook:
                violations.append(
                    f"components/shot_helpers.py {fn_name} missing _complete_revealed_cue hook for extra_cues focus pushes"
                )
    return checks_done, violations


_SHOT_BOUNDARY_CUE_RE = re.compile(r"^([sS]\d+(?:[a-z]\d?)?)([.:]).+")


def _audit_retention_shot_boundaries(
    drivers_name: str,
    ordered_ids,
    ret_beats_map: dict,
    aligned: dict,
    root: Path | None = None,
) -> tuple[int, list[str]]:
    """Verify no `RETENTION_BEATS` cue causes `_next_shot_boundary` to skip the next shot's first cue."""
    from types import SimpleNamespace

    _ = root
    checks = 0
    violations: list[str] = []
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        cue_times = {str(k): float(v["start"]) for k, v in a.items() if isinstance(v, dict) and "start" in v}
        pending = [
            {"cue_key": str(b[0]), "t": cue_times[str(b[0])]}
            for b in ret_beats_map.get(ch_id, ())
            if len(b) >= 4 and isinstance(b[3], dict) and str(b[0]) in cue_times
        ]
        shots: dict[str, dict] = {}
        for ck, t_s in cue_times.items():
            m = _SHOT_BOUNDARY_CUE_RE.match(ck)
            if not m:
                continue
            owner = m.group(1).lower()
            rec = shots.setdefault(owner, {"owner": owner, "raw_id": m.group(1), "sep": m.group(2), "cues": []})
            rec["cues"].append((ck, t_s))
        ordered_shots = sorted(shots.values(), key=lambda r: min(t for _, t in r["cues"]))
        for rec in ordered_shots:
            rec["cues"].sort(key=lambda item: item[1])
        for prev_s, next_s in zip(ordered_shots, ordered_shots[1:]):
            next_ck, next_t = next_s["cues"][0]
            prev_ts = [t for _, t in prev_s["cues"] if t < next_t - 1e-6]
            if not prev_ts:
                continue
            prev_t = max(prev_ts)
            consumed = {ck for ck, t in cue_times.items() if t <= prev_t + 1e-6}
            sc = SimpleNamespace(now=prev_t, cue_times=cue_times, _pending_visual_rehooks=pending)
            if prev_s["sep"] == ":":
                bound = _next_shot_boundary(sc, consumed, shot_id=prev_s["raw_id"])
            else:
                bound = _next_shot_boundary(sc, consumed, shot_prefixes=(f"{prev_s['owner']}.",))
            checks += 1
            if bound is None or float(bound) > next_t + 1e-4:
                b_txt = "None" if bound is None else f"{float(bound):.3f}s"
                violations.append(
                    f"{drivers_name} {ch_id}:{next_ck} retention beat causes _next_shot_boundary overrun "
                    f"({b_txt} > {next_t:.3f}s) from {prev_s['raw_id']} to {next_s['raw_id']}"
                )
            elif float(bound) < next_t - 1e-4:
                violations.append(
                    f"{drivers_name} {ch_id}:{next_ck} premature _next_shot_boundary truncation "
                    f"({float(bound):.3f}s < {next_t:.3f}s) from {prev_s['raw_id']} to {next_s['raw_id']}"
                )
    return checks, violations


def _qc_audit_retention_beats(
    drivers_name: str,
    ordered_ids,
    ch_cues,
    ret_beats_map,
    aligned,
    max_retention_gap: float,
    *,
    root: Path | None = None,
) -> tuple[int, list[str]]:
    """Validate aligned retention beats' visual configs, phrase lengths, target windows, deserts, and shot boundaries."""
    target_windows = {"rehook_2m30_3m00": (150.0, 180.0), "rehook_5m30_6m00": (330.0, 360.0)}
    beat_timeline: list[tuple[float, str, str, str]] = []
    violations: list[str] = []
    checks = 0
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        phrase_by_key = {str(item[0]): str(item[1]) for item in ch_cues[ch_id] if len(item) >= 2}
        for beat in ret_beats_map.get(ch_id, ()):
            if len(beat) < 3:
                continue
            ck, _label, btype = str(beat[0]), str(beat[1]), str(beat[2])
            checks += 1
            visual_cfg = beat[3] if len(beat) >= 4 else None
            valid_visual = visual_cfg == "custom" or (
                isinstance(visual_cfg, dict)
                and isinstance(visual_cfg.get("text"), str)
                and bool(visual_cfg["text"].strip())
                and "\n" not in visual_cfg["text"]
            )
            if not valid_visual:
                violations.append(
                    f"{drivers_name} {ch_id}:{ck} retention beat missing declarative visual config "
                    "(require single-line dict or 'custom')"
                )
            phrase = phrase_by_key.get(ck, "")
            if len([t for t in phrase.split() if t.strip(_ARABIC_CUE_PUNCT)]) < 2:
                violations.append(f"{drivers_name} {ch_id}:{ck} single-word retention cue phrase {phrase!r} (require >= 2 words)")
            entry = a.get(ck)
            if not isinstance(entry, dict) or "start" not in entry:
                violations.append(f"{drivers_name} {ch_id}:{ck} retention beat missing aligned timestamp")
                continue
            t_s = float(entry["start"])
            beat_timeline.append((t_s, ch_id, btype, ck))
            if btype in target_windows:
                lo, hi = target_windows[btype]
                if not (lo <= t_s <= hi):
                    violations.append(f"{drivers_name} {ch_id}:{ck} ({btype}) aligned at {t_s:.2f}s outside [{lo:.0f}s, {hi:.0f}s]")
    beat_timeline.sort(key=lambda x: x[0])
    for (t1, c1, _, k1), (t2, c2, _, k2) in zip(beat_timeline, beat_timeline[1:]):
        if t2 - t1 > float(max_retention_gap) + 1e-6:
            violations.append(f"{drivers_name} aligned retention beat desert {t2 - t1:.2f}s > {float(max_retention_gap):.1f}s ({c1}:{k1} -> {c2}:{k2})")
    b_checks, b_viols = _audit_retention_shot_boundaries(drivers_name, ordered_ids, ret_beats_map, aligned, root=root)
    return checks + b_checks, violations + b_viols


def _check_live_beats_engine_contracts(root: Path) -> tuple[int, list[str], bool]:
    """Verify `_cine_engine` chains micro-beats after `live_beats`, `_reveal_show_body` syncs `_consumed_cues`,
    and `_derive_live_beats_budget` does not exclude overlay re-hooks."""
    sh_path = Path(root) / "components" / "shot_helpers.py"
    if not sh_path.is_file():
        return 0, [], False
    sh_tree = _parse_ast_cached(sh_path, filename=str(sh_path))
    fn_map = {n.name: n for n in getattr(sh_tree, "body", ()) if isinstance(n, ast.FunctionDef)}
    checks, violations, blocked = 0, [], False
    cine_fn = fn_map.get("_cine_engine")
    if cine_fn is not None:
        checks += 1
        for node in ast.walk(cine_fn):
            if not isinstance(node, ast.If) or not node.orelse:
                continue
            test_names = {n.id for n in ast.walk(node.test) if isinstance(n, ast.Name)}
            if "live_beats" not in test_names:
                continue
            orelse_calls = {
                (_call_func_name(c) or "")
                for st in node.orelse
                for c in ast.walk(st)
                if isinstance(c, ast.Call)
            }
            if "_run_budgeted_micro_beats" in orelse_calls:
                blocked = True
                violations.append(
                    "components/shot_helpers.py _cine_engine places _run_budgeted_micro_beats in live_beats else-branch "
                    "(blocks extra_cues and trailing cues)"
                )
    show_fn = fn_map.get("_reveal_show_body")
    if show_fn is not None:
        checks += 1
        show_names = {n.id for n in ast.walk(show_fn) if isinstance(n, ast.Name)} | {
            n.attr for n in ast.walk(show_fn) if isinstance(n, ast.Attribute)
        }
        if "_consumed_cues" not in show_names and "_scene_consumed_cues" not in show_names:
            violations.append("components/shot_helpers.py _reveal_show_body does not sync consumed cues to scene._consumed_cues")
    budget_fn = fn_map.get("_derive_live_beats_budget")
    if budget_fn is not None:
        checks += 1
        budget_calls = {(_call_func_name(c) or "") for c in ast.walk(budget_fn) if isinstance(c, ast.Call)}
        if "_is_overlay_cue_key" in budget_calls:
            violations.append(
                "components/shot_helpers.py _derive_live_beats_budget excludes overlay cues via _is_overlay_cue_key"
            )
    return checks, violations, blocked


def _audit_live_beats_reachability(
    root,
    ep_dir,
    drivers_name: str,
    ordered_ids,
    aligned: dict,
    focus_extra_cues: dict[str, list[tuple[str, str]]],
) -> tuple[int, list[str]]:
    """Verify runtime reachability of `extra_cues` and trailing cues on shots configuring `live_beats`."""
    checks, violations, blocked = _check_live_beats_engine_contracts(Path(root))
    live_beats_shots: set[str] = set()
    chapters_dir = Path(ep_dir) / "chapters"
    if chapters_dir.is_dir():
        for sf in sorted(chapters_dir.glob("shots*.py")):
            snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
            for cls in snap["classes"]:
                for node in ast.walk(cls):
                    if isinstance(node, ast.Call) and any(kw.arg == "live_beats" for kw in node.keywords):
                        live_beats_shots.add(cls.name)
                        break
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        for sn, ck in focus_extra_cues.get(ch_id, ()):
            checks += 1
            if blocked and sn in live_beats_shots:
                violations.append(
                    f"{drivers_name} {ch_id}:{sn} extra_cue {ck!r} is unreachable because live_beats blocks _run_budgeted_micro_beats"
                )
            entry = a.get(ck)
            if isinstance(entry, dict) and "start" in entry:
                ck_t = float(entry["start"])
                owner = _shot_prefix_for_focus(sn).lower()
                later_other = [
                    float(v["start"])
                    for k, v in a.items()
                    if isinstance(k, str)
                    and isinstance(v, dict)
                    and "start" in v
                    and _SHOT_BOUNDARY_CUE_RE.match(k)
                    and _SHOT_BOUNDARY_CUE_RE.match(k).group(1).lower() != owner
                    and float(v["start"]) < ck_t - 1e-4
                    and any(
                        float(pv["start"]) < float(v["start"])
                        for pk, pv in a.items()
                        if isinstance(pk, str)
                        and isinstance(pv, dict)
                        and "start" in pv
                        and _SHOT_BOUNDARY_CUE_RE.match(pk)
                        and _SHOT_BOUNDARY_CUE_RE.match(pk).group(1).lower() == owner
                    )
                ]
                if later_other:
                    violations.append(
                        f"{drivers_name} {ch_id}:{sn} extra_cue {ck!r} ({ck_t:.2f}s) falls after next shot start ({min(later_other):.2f}s)"
                    )
    return checks, violations


def _audit_aligned_retention_and_pacing(
    root,
    ep_dir,
    *,
    max_inter_cue_gap: float = 7.5,
    max_lead_gap: float = 2.5,
    max_retention_gap: float = 180.0,
    max_focus_desert: float = 35.0,
    strict_end_of_shot: bool | None = None,
    precomputed_alignment: dict | None = None,
) -> tuple[int, list[str]]:
    """Audit aligned RETENTION_BEATS windows/gaps/phrases, initial lead gaps <= 2.5s,
    inter-cue gaps <= 6.0s, and macro CAMERA_FOCUS_PUSHES intervals <= 35.0s against `script_segments.json`."""
    bundle = precomputed_alignment if precomputed_alignment is not None else _load_aligned_episode_cues(ep_dir)
    if not bundle:
        return 0, []

    drivers_name = bundle["drivers_name"]
    tree = bundle["tree"]
    ch_cues = bundle["ch_cues"]
    ret_beats_map = bundle["ret_beats_map"]
    focus_shots_map = bundle["focus_shots_map"]
    ordered_ids = bundle["ordered_ids"]
    span_tuples = bundle["span_tuples"]
    aligned = bundle["aligned"]
    total_dur = bundle["total_dur"]

    checks_done, violations = _qc_audit_retention_beats(
        drivers_name, ordered_ids, ch_cues, ret_beats_map, aligned, max_retention_gap, root=Path(root),
    )

    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        items = sorted(((float(v["start"]), str(k)) for k, v in a.items() if isinstance(v, dict) and "start" in v))
        checks_done += len(items)
        if items and ch_id in span_tuples:
            lead_gap = items[0][0] - float(span_tuples[ch_id][0])
            checks_done += 1
            if lead_gap > float(max_lead_gap) + 1e-6:
                violations.append(
                    f"{drivers_name} {ch_id} aligned initial lead gap {lead_gap:.2f}s > {float(max_lead_gap):.1f}s (first cue {items[0][1]})"
                )
        for (t1, k1), (t2, k2) in zip(items, items[1:]):
            if t2 - t1 > float(max_inter_cue_gap) + 1e-6:
                violations.append(f"{drivers_name} {ch_id} aligned inter-cue gap {t2 - t1:.2f}s > {float(max_inter_cue_gap):.1f}s ({k1} -> {k2})")

    focus_extra_cues = _extract_focus_extra_cues(tree)
    push_pts: list[tuple[float, str, str]] = []
    for ch_id in ordered_ids:
        a = aligned.get(ch_id) or {}
        for sn in focus_shots_map.get(ch_id, ()):
            p = _shot_prefix_for_focus(sn)
            prefixes = (p.lower() + ".", p + ":", p.lower() + ":")
            ts = [float(v["start"]) for k, v in a.items() if isinstance(k, str) and k.startswith(prefixes)]
            push_pts.append((max(ts) if ts else span_tuples.get(ch_id, (0.0, 0.0))[0], ch_id, sn))
        for sn, ck in focus_extra_cues.get(ch_id, ()):
            entry = a.get(ck)
            if isinstance(entry, dict) and "start" in entry:
                push_pts.append((float(entry["start"]), ch_id, f"{sn}:{ck}"))
            else:
                violations.append(f"{drivers_name} {ch_id}:{sn} extra_cue {ck!r} not found in aligned chapter cues")
    del strict_end_of_shot  # Strict end-of-shot focus-push desert ceiling is always enforced.
    if push_pts:
        push_pts.sort(key=lambda x: x[0])
        checks_done += len(push_pts)
        bounded = [(0.0, "ch01", "START"), *push_pts, (total_dur, ordered_ids[-1], "END")]
        for (t1, c1, s1), (t2, c2, s2) in zip(bounded, bounded[1:]):
            gap, pair_key = t2 - t1, f"{c1}:{s1} -> {c2}:{s2}"
            if gap > float(max_focus_desert) + 1e-6:
                violations.append(f"{drivers_name} aligned focus-push desert {gap:.2f}s > {float(max_focus_desert):.1f}s ({pair_key})")

    ast_checks, ast_viols = _audit_rehook_and_reveal_ast_parity(root, ep_dir)
    lb_checks, lb_viols = _audit_live_beats_reachability(root, ep_dir, drivers_name, ordered_ids, aligned, focus_extra_cues)
    return checks_done + ast_checks + lb_checks, violations + ast_viols + lb_viols


_THREE_D_BUILDER_NAMES = frozenset({
    "dossier_3d", "bank_card_3d", "plinth_3d", "radial_gauge_3d",
    "block_3d", "cabinet_3d", "pedestal_3d", "server_rack", "tower_3d",
    "bar_chart_3d", "grouped_bar_chart_3d", "stacked_bar_chart_3d",
    "Prism", "Cylinder", "Sphere", "Cube", "Cone", "Torus", "Surface", "ThreeDVMobject",
})

_ALLOWED_LINT_IGNORE_CALLS = frozenset({"flow_conduit"})

_ALLOWED_COMPONENT_LINT_IGNORE_FUNCS: dict[str, frozenset[str]] = {
    "components/cards.py": frozenset({"_phone_emblem_header", "smartphone_mockup"}),
    "components/icons.py": frozenset({"header"}),
    "components/layout.py": frozenset({"bounded_scan_line", "mark_lint_ignore", "mini_meter", "flow_conduit", "balance_scale"}),
    "components/shot_helpers.py": frozenset({"attach_fg_flow_packets"}),
}


def _audit_component_lint_ignore_tree(
    tree: ast.AST,
    rel: str,
    allowed_funcs: frozenset[str],
    violations: list[str],
) -> None:
    """Scan a `components/*.py` AST and flag any `lint_ignore` bypass outside `allowed_funcs`."""

    def _walk(node: ast.AST, fn_name: str | None) -> None:
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            cur_fn = node.name
            for child in ast.iter_child_nodes(node):
                _walk(child, cur_fn)
            return
        in_allowed = fn_name is not None and fn_name in allowed_funcs
        if not in_allowed:
            if isinstance(node, ast.Assign) and _is_truthy_lint_ignore_expr(node.value):
                for tgt in node.targets:
                    if isinstance(tgt, ast.Attribute) and tgt.attr in ("lint_ignore", "_lint_ignore"):
                        hit_label = _lint_bypass_target_label(tgt.value)
                        violations.append(
                            f"{rel}:{node.lineno}: unauthorized component FrameLinter "
                            f"{hit_label}.{tgt.attr} = True bypass in {fn_name or '<module>'}"
                        )
            elif isinstance(node, ast.Call):
                cname = _call_func_name(node) or ""
                if cname in ("mark_lint_ignore", "_mark_lint_ignore") and node.args:
                    hit_label = _lint_bypass_target_label(node.args[0])
                    violations.append(
                        f"{rel}:{node.lineno}: unauthorized component FrameLinter "
                        f"{cname}({hit_label}) bypass in {fn_name or '<module>'}"
                    )
                elif (
                    cname == "setattr"
                    and len(node.args) >= 3
                    and isinstance(node.args[1], ast.Constant)
                    and node.args[1].value in ("lint_ignore", "_lint_ignore")
                    and _is_truthy_lint_ignore_expr(node.args[2])
                ):
                    hit_label = _lint_bypass_target_label(node.args[0])
                    violations.append(
                        f"{rel}:{node.lineno}: unauthorized component FrameLinter "
                        f"setattr({hit_label}, {node.args[1].value!r}, True) bypass in {fn_name or '<module>'}"
                    )
                elif cname not in _ALLOWED_LINT_IGNORE_CALLS and _call_has_truthy_lint_ignore_kw(node):
                    violations.append(
                        f"{rel}:{node.lineno}: unauthorized component FrameLinter "
                        f"{cname}(..., lint_ignore=True) bypass in {fn_name or '<module>'}"
                    )
        for child in ast.iter_child_nodes(node):
            _walk(child, fn_name)

    _walk(tree, None)


def _is_flow_conduit_target(expr: ast.AST, conduit_vars: set[str]) -> bool:
    """Return True only if `expr` is an invisible `flow_conduit` track call or variable."""
    if isinstance(expr, ast.Call):
        return (_call_func_name(expr) or "") in _ALLOWED_LINT_IGNORE_CALLS
    return isinstance(expr, ast.Name) and expr.id in conduit_vars


def _lint_bypass_target_label(expr: ast.AST) -> str:
    """Return a concise readable label for an AST target expression in lint-bypass violations."""
    if isinstance(expr, ast.Call):
        inner = _call_func_name(expr) or "call"
        return f"{inner}(...)"
    if isinstance(expr, ast.Name):
        return expr.id
    if isinstance(expr, ast.Attribute):
        return f"{_lint_bypass_target_label(expr.value)}.{expr.attr}"
    return ast.unparse(expr)


def _audit_hero_lint_ignore_bypasses(
    chapters_dir: Path,
    root: Path,
    *,
    strict: bool = False,
) -> tuple[list[str], list[str]]:
    """Flag all FrameLinter `mark_lint_ignore`, `_mark_lint_ignore`, `.lint_ignore`/`._lint_ignore`
    attribute, `setattr(...)`, and `lint_ignore=True` keyword bypasses in `shots*.py` files,
    allowing only invisible `flow_conduit` tracks."""
    del strict  # Blanket chapter lint-ignore ban is always enforced.
    violations: list[str] = []
    warnings: list[str] = []
    if not chapters_dir.is_dir():
        return violations, warnings
    for shot_file in sorted(chapters_dir.glob("shots*.py")):
        snap = _get_chapter_ast_snapshot(shot_file, filename=str(shot_file))
        rel = shot_file.relative_to(root).as_posix()
        conduit_vars: set[str] = set()
        for node in snap["assigns"]:
            if isinstance(node.value, ast.Call) and (_call_func_name(node.value) or "") in _ALLOWED_LINT_IGNORE_CALLS:
                for tgt in node.targets:
                    if isinstance(tgt, ast.Name):
                        conduit_vars.add(tgt.id)
        for node in snap.get("ann_assigns", ()):
            if (
                isinstance(node.target, ast.Name)
                and isinstance(node.value, ast.Call)
                and (_call_func_name(node.value) or "") in _ALLOWED_LINT_IGNORE_CALLS
            ):
                conduit_vars.add(node.target.id)
        for node in snap["assigns"]:
            if not _is_truthy_lint_ignore_expr(node.value):
                continue
            for tgt in node.targets:
                if (
                    isinstance(tgt, ast.Attribute)
                    and tgt.attr in ("lint_ignore", "_lint_ignore")
                    and not _is_flow_conduit_target(tgt.value, conduit_vars)
                ):
                    hit_label = _lint_bypass_target_label(tgt.value)
                    violations.append(
                        f"{rel}:{node.lineno}: FrameLinter {hit_label}.{tgt.attr} = True bypass on hero assembly is forbidden"
                    )
        for call in snap["calls"]:
            cname = _call_func_name(call) or ""
            if cname in ("mark_lint_ignore", "_mark_lint_ignore") and call.args:
                if not _is_flow_conduit_target(call.args[0], conduit_vars):
                    hit_label = _lint_bypass_target_label(call.args[0])
                    violations.append(f"{rel}:{call.lineno}: FrameLinter {cname}({hit_label}) bypass on hero assembly is forbidden")
            elif (
                cname == "setattr"
                and len(call.args) >= 3
                and isinstance(call.args[1], ast.Constant)
                and call.args[1].value in ("lint_ignore", "_lint_ignore")
                and _is_truthy_lint_ignore_expr(call.args[2])
            ):
                if not _is_flow_conduit_target(call.args[0], conduit_vars):
                    hit_label = _lint_bypass_target_label(call.args[0])
                    violations.append(
                        f"{rel}:{call.lineno}: FrameLinter setattr({hit_label}, {call.args[1].value!r}, True) bypass on hero assembly is forbidden"
                    )
            elif cname not in _ALLOWED_LINT_IGNORE_CALLS and _call_has_truthy_lint_ignore_kw(call):
                violations.append(
                    f"{rel}:{call.lineno}: FrameLinter {cname}(..., lint_ignore=True) bypass on hero assembly is forbidden"
                )
    components_dir = root / "components"
    if components_dir.is_dir():
        for comp_file in sorted(components_dir.glob("*.py")):
            rel = comp_file.relative_to(root).as_posix()
            try:
                comp_tree = _parse_ast_cached(comp_file, filename=rel)
            except SyntaxError:
                continue
            allowed = _ALLOWED_COMPONENT_LINT_IGNORE_FUNCS.get(rel, frozenset())
            _audit_component_lint_ignore_tree(comp_tree, rel, allowed, violations)
    return violations, warnings


def _qcl_collect_build_3d_indices(cls: ast.ClassDef, three_d_helpers: set[str]) -> set[int]:
    build_3d_indices: set[int] = set()
    build_fn = next((n for n in cls.body if isinstance(n, ast.FunctionDef) and n.name == "build"), None)
    if build_fn is None:
        return build_3d_indices
    b_vars: set[str] = set()
    build_returns: list[ast.Return] = []
    for n in ast.walk(build_fn):
        if isinstance(n, ast.Assign) and isinstance(n.value, ast.Call):
            cname = _call_func_name(n.value) or ""
            if cname in _THREE_D_BUILDER_NAMES or cname in three_d_helpers or "_3d" in cname.lower():
                b_vars.update(t.id for t in n.targets if isinstance(t, ast.Name))
        elif isinstance(n, ast.Call) and _call_func_name(n) == "frame_3d_safe" and n.args and isinstance(n.args[0], ast.Name):
            b_vars.add(n.args[0].id)
        elif isinstance(n, ast.Return):
            build_returns.append(n)
    for n in build_returns:
        if isinstance(n.value, ast.Tuple) and len(n.value.elts) >= 3 and isinstance(n.value.elts[2], ast.Tuple):
            for idx, elt in enumerate(n.value.elts[2].elts):
                if isinstance(elt, ast.Name) and elt.id in b_vars:
                    build_3d_indices.add(idx)
    return build_3d_indices


def _qcl_audit_fn_3d_hud_locks(
    fn: ast.FunctionDef,
    build_3d_indices: set[int],
    three_d_helpers: set[str],
    shot_file: Path,
    root: Path,
    violations: list[str],
) -> None:
    local_3d: set[str] = set()
    list_contains_3d: dict[str, set[str]] = {}
    fn_calls: list[ast.Call] = []
    for n in ast.walk(fn):
        if isinstance(n, ast.Assign):
            if isinstance(n.value, ast.Call):
                cname = _call_func_name(n.value) or ""
                if cname == "build" and build_3d_indices:
                    for t in n.targets:
                        if isinstance(t, (ast.Tuple, ast.List)) and len(t.elts) >= 3 and isinstance(t.elts[2], (ast.Tuple, ast.List)):
                            for idx in build_3d_indices:
                                if idx < len(t.elts[2].elts) and isinstance(t.elts[2].elts[idx], ast.Name):
                                    local_3d.add(t.elts[2].elts[idx].id)
                elif cname in _THREE_D_BUILDER_NAMES or cname in three_d_helpers or "_3d" in cname.lower():
                    local_3d.update(t.id for t in n.targets if isinstance(t, ast.Name))
            elif isinstance(n.value, (ast.List, ast.Tuple)):
                hits = {elt.id for elt in n.value.elts if isinstance(elt, ast.Name) and elt.id in local_3d}
                if hits:
                    for t in n.targets:
                        if isinstance(t, ast.Name):
                            list_contains_3d[t.id] = hits
        elif isinstance(n, ast.Call):
            fn_calls.append(n)
            if _call_func_name(n) == "frame_3d_safe" and n.args and isinstance(n.args[0], ast.Name):
                local_3d.add(n.args[0].id)

    def _expr_3d_hits(expr: ast.AST) -> set[str]:
        if isinstance(expr, ast.Starred):
            return _expr_3d_hits(expr.value)
        if isinstance(expr, ast.Name):
            return {expr.id} if expr.id in local_3d else (set(list_contains_3d[expr.id]) if expr.id in list_contains_3d else set())
        if isinstance(expr, (ast.List, ast.Tuple, ast.Set)):
            return {h for e in expr.elts for h in _expr_3d_hits(e)}
        return set()

    rel_shot = shot_file.relative_to(root)
    for n in fn_calls:
        cname = _call_func_name(n) or ""
        if cname == "lock_2d_hud":
            for arg in n.args[1:]:
                hits = sorted(_expr_3d_hits(arg))
                if hits:
                    violations.append(f"{rel_shot}:{n.lineno}: lock_2d_hud() passes 3D mobject(s) {hits}")
        for kw in n.keywords:
            if kw.arg == "hud_mobs":
                hits = sorted(_expr_3d_hits(kw.value))
                if hits:
                    violations.append(f"{rel_shot}:{n.lineno}: {cname}(hud_mobs=...) passes 3D mobject(s) {hits}")


_HUD_LOCK_FILE_CACHE: dict[tuple[str, int, int, str], tuple[str, ...]] = {}


def _audit_chapter_3d_hud_locks(chapters_dir: Path, root: Path) -> list[str]:
    """AST-audit chapter shot files to flag any 3D mobject passed into `lock_2d_hud()` or `hud_mobs=`."""
    violations: list[str] = []
    if not chapters_dir.is_dir():
        return violations
    for shot_file in sorted(chapters_dir.glob("shots*.py")):
        resolved = shot_file.resolve()
        try:
            st = resolved.stat()
            hkey = (str(resolved), st.st_mtime_ns, st.st_size, str(root))
        except OSError:
            hkey = None
        if hkey is not None and hkey in _HUD_LOCK_FILE_CACHE:
            violations.extend(_HUD_LOCK_FILE_CACHE[hkey])
            continue
        file_hits: list[str] = []
        src = shot_file.read_text(encoding="utf-8")
        if "_is_2d_hud" in src:
            file_hits.append(f"{shot_file.relative_to(root)}: legacy _is_2d_hud tag forbidden")
        if "lock_2d_hud" in src or "hud_mobs" in src:
            snap = _get_chapter_ast_snapshot(shot_file, filename=str(shot_file))
            three_d_helpers: set[str] = set()
            for node in snap["functions"]:
                if "_3d" in node.name.lower() or any(
                    isinstance(sub, ast.Call) and ((_call_func_name(sub) or "") in _THREE_D_BUILDER_NAMES or _call_func_name(sub) == "frame_3d_safe")
                    for sub in ast.walk(node)
                ):
                    three_d_helpers.add(node.name)
            for cls in snap["classes"]:
                build_3d_indices = _qcl_collect_build_3d_indices(cls, three_d_helpers)
                for fn in (n for n in cls.body if isinstance(n, ast.FunctionDef)):
                    _qcl_audit_fn_3d_hud_locks(fn, build_3d_indices, three_d_helpers, shot_file, root, file_hits)
        if hkey is not None:
            _HUD_LOCK_FILE_CACHE[hkey] = tuple(file_hits)
        violations.extend(file_hits)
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


def _extract_shot_cue_calls(cls: ast.ClassDef, cue_map: dict[str, float]) -> list[tuple[int, str, float]]:
    """Extract ordered (lineno, cue_key, timestamp) pairs from `cine`/`show` calls inside a shot class."""
    seq: list[tuple[int, str, float]] = []
    assigns: dict[str, ast.AST] = {}
    for fn in (b for b in cls.body if isinstance(b, ast.FunctionDef) and b.name == "construct"):
        for st in fn.body:
            if isinstance(st, ast.Assign) and len(st.targets) == 1 and isinstance(st.targets[0], ast.Name):
                assigns[st.targets[0].id] = st.value
        for node in ast.walk(fn):
            if not isinstance(node, ast.Call):
                continue
            fname = _call_func_name(node) or ""
            if fname not in ("cine", "show", "show_shot"):
                continue
            kw = {k.arg: k.value for k in node.keywords if k.arg}
            mode = "show" if fname in ("show", "show_shot") else (
                kw["mode"].value if ("mode" in kw and isinstance(kw["mode"], ast.Constant)) else "cued"
            )
            if mode == "cued":
                items_n = kw.get("payload") or kw.get("items") or (node.args[2] if len(node.args) >= 3 else None)
                if isinstance(items_n, ast.Name) and items_n.id in assigns:
                    items_n = assigns[items_n.id]
                if isinstance(items_n, (ast.List, ast.Tuple)):
                    for elt in items_n.elts:
                        if isinstance(elt, (ast.Tuple, ast.List)) and len(elt.elts) >= 3:
                            c = elt.elts[2]
                            if isinstance(c, ast.Constant) and isinstance(c.value, str) and c.value in cue_map:
                                seq.append((elt.lineno, c.value, cue_map[c.value]))
                mc = kw.get("motion_cue")
                if isinstance(mc, ast.Constant) and isinstance(mc.value, str) and mc.value in cue_map:
                    seq.append((mc.lineno, mc.value, cue_map[mc.value]))
            elif mode == "show":
                sid_n = kw.get("shot_id") or (node.args[1] if len(node.args) >= 2 else None)
                sid = sid_n.value if isinstance(sid_n, ast.Constant) and isinstance(sid_n.value, str) else None
                steps_n = kw.get("payload") or kw.get("steps") or (node.args[4] if len(node.args) >= 5 else None)
                if isinstance(steps_n, ast.Name) and steps_n.id in assigns:
                    steps_n = assigns[steps_n.id]
                if sid and isinstance(steps_n, (ast.List, ast.Tuple)):
                    for elt in steps_n.elts:
                        if isinstance(elt, (ast.Tuple, ast.List)) and elt.elts:
                            c = elt.elts[0]
                            if isinstance(c, ast.Constant) and isinstance(c.value, str):
                                key = f"{sid}:{c.value}"
                                if key in cue_map:
                                    seq.append((elt.lineno, key, cue_map[key]))
    return seq


def _audit_shot_cue_monotonicity(ep_dir: Path, aligned_bundle: dict | None) -> tuple[int, list[str]]:
    """Audit every `cine`/`show` item list in `chapters/shots*.py` for monotonic cue order."""
    chapters_dir = Path(ep_dir) / "chapters"
    if not chapters_dir.is_dir() or not aligned_bundle:
        return 0, []
    aligned = aligned_bundle.get("aligned") or {}
    ch_cues = aligned_bundle.get("ch_cues") or {}
    checks, violations = 0, []
    tol = (1.0 / 60.0) + 1e-6
    for sf in sorted(chapters_dir.glob("shots*.py")):
        m_ch = re.match(r"shots(\d+)", sf.name)
        if not m_ch:
            continue
        ch_id = f"ch{m_ch.group(1)}"
        cue_map: dict[str, float] = {}
        for item in ch_cues.get(ch_id, ()):
            if len(item) >= 3:
                cue_map[str(item[0])] = float(item[2])
        for k, v in (aligned.get(ch_id) or {}).items():
            if isinstance(v, dict) and "start" in v:
                cue_map[str(k)] = float(v["start"])
        snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
        for cls in snap["classes"]:
            seq = _extract_shot_cue_calls(cls, cue_map)
            if len(seq) < 2:
                continue
            checks += len(seq)
            min_l, min_k, min_t = min(seq, key=lambda x: x[2])
            if seq[0][2] > min_t + tol:
                violations.append(
                    f"{sf.name}:{cls.name} L{seq[0][0]} late opening cue {seq[0][1]!r} ({seq[0][2]:.2f}s) > "
                    f"earliest cue {min_k!r} ({min_t:.2f}s at L{min_l})"
                )
            for (l1, k1, t1), (l2, k2, t2) in zip(seq, seq[1:]):
                if t2 < t1 - tol:
                    violations.append(
                        f"{sf.name}:{cls.name} non-monotonic cue order L{l1}:{k1}({t1:.2f}s) -> L{l2}:{k2}({t2:.2f}s)"
                    )
    return checks, violations


def _audit_linear_shot_budgets(root: Path, ep_dir: Path, aligned_bundle: dict | None) -> tuple[int, list[str]]:
    """Verify `_reveal_linear_body` uses adaptive concurrent grouping and linear shots fit aligned windows."""
    checks, violations = 0, []
    sh_path = Path(root) / "components" / "shot_helpers.py"
    has_adaptive = False
    if sh_path.is_file():
        sh_tree = _parse_ast_cached(sh_path, filename=str(sh_path))
        fn_map = {n.name: n for n in getattr(sh_tree, "body", ()) if isinstance(n, ast.FunctionDef)}
        lin_fn = fn_map.get("_reveal_linear_body")
        checks += 1
        if lin_fn is not None:
            calls = {(_call_func_name(c) or "") for c in ast.walk(lin_fn) if isinstance(c, ast.Call)}
            has_adaptive = "_play_linear_concurrent_segment" in calls and "_next_shot_boundary" in calls
            if not has_adaptive:
                violations.append(
                    "components/shot_helpers.py _reveal_linear_body missing window-bounded adaptive concurrent grouping"
                )
    chapters_dir = Path(ep_dir) / "chapters"
    if not chapters_dir.is_dir() or not aligned_bundle:
        return checks, violations
    aligned = aligned_bundle.get("aligned") or {}
    span_tuples = aligned_bundle.get("span_tuples") or {}
    for sf in sorted(chapters_dir.glob("shots*.py")):
        m_ch = re.match(r"shots(\d+)", sf.name)
        if not m_ch:
            continue
        ch_id = f"ch{m_ch.group(1)}"
        a = aligned.get(ch_id) or {}
        if not a:
            continue
        ch_end = float(span_tuples[ch_id][1]) if ch_id in span_tuples else max(float(v["start"]) for v in a.values() if isinstance(v, dict) and "start" in v) + 2.0
        snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
        for cls in snap["classes"]:
            m_p = re.match(r"^([sS]\d+[a-z]?)", cls.name)
            if not m_p:
                continue
            pref = m_p.group(1).lower() + "."
            for node in ast.walk(cls):
                if not isinstance(node, ast.Call) or (_call_func_name(node) or "") not in ("cine", "cine_linear_hud"):
                    continue
                kw = {k.arg: k.value for k in node.keywords if k.arg}
                mode_v = kw["mode"].value if ("mode" in kw and isinstance(kw["mode"], ast.Constant)) else None
                is_linear = (_call_func_name(node) == "cine_linear_hud") or (mode_v == "linear") or (mode_v is None and len(node.args) >= 4)
                if not is_linear:
                    continue
                steps_n = kw.get("payload") or kw.get("steps") or (node.args[3] if len(node.args) >= 4 else None)
                if not isinstance(steps_n, (ast.List, ast.Tuple)):
                    continue
                shot_ts = sorted(float(v["start"]) for k, v in a.items() if isinstance(k, str) and k.lower().startswith(pref) and isinstance(v, dict) and "start" in v)
                if not shot_ts:
                    continue
                later_other = [float(v["start"]) for k, v in a.items() if isinstance(k, str) and not k.lower().startswith(pref) and not k.lower().startswith(("rehook.", "cta.")) and isinstance(v, dict) and "start" in v and float(v["start"]) > shot_ts[0] + 1e-4]
                win = (min(later_other) if later_other else ch_end) - shot_ts[0]
                n_steps = sum(1 for e in steps_n.elts if isinstance(e, (ast.Tuple, ast.List)) and len(e.elts) >= 2)
                min_dur = (0.55 + 0.45 + 0.35) if has_adaptive else (0.55 + 1.0 + n_steps * 0.60)
                checks += 1
                if min_dur > win + 0.05:
                    violations.append(
                        f"{sf.name}:{cls.name} linear reveal floor {min_dur:.2f}s exceeds aligned window {win:.2f}s ({n_steps} steps)"
                    )
    return checks, violations


def _audit_runtime_tail_and_outro_budgets(root: Path, ep_dir: Path, aligned_bundle: dict | None) -> tuple[int, list[str]]:
    """Simulate runtime shot-tail, `live_beats`, `CAMERA_FOCUS_PUSHES`, and `outro_focus` budgets across chapters."""
    checks, violations = 0, []
    sh_path = Path(root) / "components" / "shot_helpers.py"
    sync_path = Path(root) / "components" / "sync.py"
    if sh_path.is_file():
        sh_tree = _parse_ast_cached(sh_path, filename=str(sh_path))
        sh_fns = {n.name for n in getattr(sh_tree, "body", ()) if isinstance(n, ast.FunctionDef)}
        checks += 2
        if "_allocate_tail_budgets" not in sh_fns:
            violations.append("components/shot_helpers.py missing proportional tail allocator _allocate_tail_budgets")
        if "_plan_mid_shot_gap_dispatch" not in sh_fns:
            violations.append("components/shot_helpers.py missing inter-cue gap dispatcher _plan_mid_shot_gap_dispatch")
    if sync_path.is_file():
        sync_tree = _parse_ast_cached(sync_path, filename=str(sync_path))
        sync_attrs = {n.attr for n in ast.walk(sync_tree) if isinstance(n, ast.Attribute)}
        checks += 1
        if "_final_shot_outro_reserve_s" not in sync_attrs:
            violations.append("components/sync.py run_chapter_shots missing _final_shot_outro_reserve_s outro reservation")
    chapters_dir = Path(ep_dir) / "chapters"
    if not chapters_dir.is_dir() or not aligned_bundle:
        return checks, violations
    focus_shots_map = aligned_bundle.get("focus_shots_map") or {}
    aligned = aligned_bundle.get("aligned") or {}
    all_focus = {sn for shots in focus_shots_map.values() for sn in shots}
    for sf in sorted(chapters_dir.glob("shots*.py")):
        m_ch = re.match(r"shots(\d+)", sf.name)
        ch_id = f"ch{m_ch.group(1)}" if m_ch else ""
        a = aligned.get(ch_id) or {}
        snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
        for cls in snap["classes"]:
            if cls.name not in all_focus:
                continue
            m_p = re.match(r"^([sS]\d+[a-z]?)", cls.name)
            pref = (m_p.group(1).lower() + ".") if m_p else ""
            if not pref or f"{pref}out" not in a:
                continue
            for node in ast.walk(cls):
                if isinstance(node, ast.Call) and (_call_func_name(node) or "") == "cine":
                    kw = {k.arg: k.value for k in node.keywords if k.arg}
                    if isinstance(kw.get("mode"), ast.Constant) and kw["mode"].value == "custom":
                        checks += 1
                        if "end_cue" not in kw or (isinstance(kw["end_cue"], ast.Constant) and kw["end_cue"].value is None):
                            violations.append(
                                f"{sf.name}:{cls.name} custom shot with CAMERA_FOCUS_PUSHES and {pref}out omits end_cue"
                            )
    return checks, violations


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
    ep_dir = _resolve_ep_dir(episode_dir, root)
    chapters_dir = ep_dir / "chapters"
    if not chapters_dir.is_dir():
        chapters_dir = root / "chapters"
    shot_files = sorted(list(chapters_dir.glob("shots*.py")) if chapters_dir.is_dir() else []) + sorted(root.glob("shots*.py"))
    anim_files = sorted(list(chapters_dir.glob("anim*.py")) if chapters_dir.is_dir() else []) + sorted(root.glob("anim*.py"))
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

    aligned_bundle = _load_aligned_episode_cues(ep_dir)
    tail_checked, tail_violations, chapter_tails = _audit_aligned_chapter_tail_holds(
        root, ep_dir, max_tail_hold=max_tail_hold, precomputed_alignment=aligned_bundle,
    )
    waits_checked += tail_checked
    violations.extend(tail_violations)

    aligned_checked, aligned_violations = _audit_aligned_retention_and_pacing(root, ep_dir, precomputed_alignment=aligned_bundle)
    waits_checked += aligned_checked
    violations.extend(aligned_violations)

    mono_checked, mono_violations = _audit_shot_cue_monotonicity(ep_dir, aligned_bundle)
    waits_checked += mono_checked
    violations.extend(mono_violations)

    lin_checked, lin_violations = _audit_linear_shot_budgets(root, ep_dir, aligned_bundle)
    waits_checked += lin_checked
    violations.extend(lin_violations)

    sim_checked, sim_violations = _audit_runtime_tail_and_outro_budgets(root, ep_dir, aligned_bundle)
    waits_checked += sim_checked
    violations.extend(sim_violations)

    violations.extend(_find_premature_closing_promises(root, episode_dir=ep_dir))

    if shot_files and waits_checked == 0:
        violations.append("No pacing/wait calls found across shot/anim modules (0 waits checked; refusing false 20/20 pass)")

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
            res = _common_run_subprocess([binary, "-version"], check=False, timeout=timeout)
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
    return {"name": "media_mastering_readiness", "ok": ok, "detail": detail, "versions": versions, "errors": errors}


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
        entry = {"name": name, "points": pts, "max_points": max_pts, "ok": ok, "detail": rec.get("detail", "")}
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
            u_entry = {"name": cname, "ok": rec_ok, "detail": rec.get("detail", "")}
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
        lines.append(f"  [{tag}] {item['name']:24s} {item['points']:2d}/{item['max_points']:2d}  {item['detail']}")
    for item in report.get("unweighted_failures") or []:
        lines.append(f"  [FAIL] {item['name']:24s}  0/ 0  (unweighted) {item['detail']}")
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
    cleaned = ARABIC_DIACRITICS_RE.sub("", str(text or ""))
    return {tok.lower() for tok in _WORD_TOKEN_RE.findall(cleaned)}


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
        strips = (arr_f[0:b, logo_x:w], arr_f[h - b : h, 0:w], arr_f[logo_y : h - b, 0:b], arr_f[b : h - b, w - b : w],)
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

    boxes = ((logo_x, 0, w, b), (0, h - b, w, h), (0, logo_y, b, h - b), (w - b, b, w, h - b),)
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
    """Measure grayscale mean luminance, outer-margin luminance, Shannon entropy (bits), and outer-border std."""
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
        outer_margin_lum = float(borders.mean()) if borders.size else 0.0
        border_std = float(borders.std()) if borders.size else 0.0
        return {
            "mean_luminance": round(mean_lum, 2),
            "outer_margin_luminance": round(outer_margin_lum, 2),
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
    stds = []
    border_px = 0
    border_sum = 0.0
    for box in boxes:
        if box[2] > box[0] and box[3] > box[1]:
            st = ImageStat.Stat(gray.crop(box))
            stds.append(st.stddev[0])
            border_px += int(st.count[0])
            border_sum += float(st.sum[0])
    outer_margin_lum = (border_sum / float(border_px)) if border_px > 0 else 0.0
    border_std = float(statistics.mean(stds)) if stds else 0.0
    return {
        "mean_luminance": round(mean_lum, 2),
        "outer_margin_luminance": round(outer_margin_lum, 2),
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
    check_srgb_fallback=True,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
):
    """Decode a clip PNG once to inspect dimensions, sRGB cICP/sRGB/iCCP chunks, flat-background gradient, and optional visual QC."""
    p = Path(png_path)
    exp_w, exp_h = int(expected_size[0]), int(expected_size[1])
    color_chunks = _read_png_color_chunks(p) if (check_cicp or check_srgb_fallback) else {
        "cicp": None, "has_iccp": False, "has_srgb": False, "srgb_intent": None, "dual_iccp_srgb": False,
    }
    cicp_raw = color_chunks["cicp"] if check_cicp else None
    cicp_srgb = (cicp_raw == PNG_CICP_SRGB_PAYLOAD) if check_cicp else True
    cicp_list = list(cicp_raw) if isinstance(cicp_raw, (bytes, bytearray)) else None
    base_meta = {
        "path": p,
        "cicp": cicp_list,
        "cicp_srgb": cicp_srgb,
        "has_iccp": bool(color_chunks["has_iccp"]),
        "has_srgb": bool(color_chunks["has_srgb"]),
        "srgb_intent": color_chunks["srgb_intent"],
        "dual_iccp_srgb": bool(color_chunks["dual_iccp_srgb"]),
        "margin_gradient": None,
        "visual_qc": None,
    }

    if (not check_flat_background and not check_visual_qc) or importlib.util.find_spec("PIL") is None:
        w, h = _read_png_dimensions(p)
        return {**base_meta, "width": w, "height": h}
    try:
        import numpy as np
    except ImportError:
        np = None

    with safe_open_image(p) as raw_im:
        w, h = int(raw_im.width), int(raw_im.height)
        rec = {**base_meta, "width": w, "height": h}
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


_CLIP_QC_DISK_CACHE_VERSION = 4


def _load_versioned_json_cache(cache_path: Path | None, version: int) -> tuple[dict[str, dict], bool]:
    """Load versioned JSON disk cache (`{"version": v, "entries": {...}}`); return `(entries, valid)`."""
    if cache_path is None or not cache_path.is_file():
        return {}, True
    try:
        data = read_json_file(cache_path)
    except (OSError, json.JSONDecodeError, ValueError):
        return {}, False
    if not isinstance(data, dict) or data.get("version") != version:
        return {}, False
    entries = data.get("entries")
    return (entries, True) if isinstance(entries, dict) else ({}, False)


def _save_versioned_json_cache(cache_path: Path | None, version: int, entries: dict[str, dict]) -> None:
    if cache_path is None:
        return
    try:
        atomic_write_json(cache_path, {"version": version, "entries": entries}, indent=None, separators=(",", ":"))
    except OSError:
        return


def _clip_qc_options_signature(
    *,
    expected_size,
    check_flat_background,
    include_visual_qc,
    check_cicp,
    check_srgb_fallback=True,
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
        "check_srgb_fallback": bool(check_srgb_fallback),
        "check_logo_palette": bool(check_logo_palette),
        "pil_available": importlib.util.find_spec("PIL") is not None,
        "logo_meta": logo_meta,
    }
    return stable_json_digest(payload)


def _load_clip_qc_disk_cache(cache_path: Path | None) -> dict[str, dict]:
    return _load_versioned_json_cache(cache_path, _CLIP_QC_DISK_CACHE_VERSION)[0]


def _save_clip_qc_disk_cache(cache_path: Path | None, entries: dict[str, dict]) -> None:
    _save_versioned_json_cache(cache_path, _CLIP_QC_DISK_CACHE_VERSION, entries)


def _qc_clip_cache_lookup(pngs, disk_cache_path: Path | None, opt_sig: str, entries: dict):
    """Partition `pngs` into disk-cache hits and uncached misses."""
    scanned = {}
    misses: list[tuple[Path, str, int, int]] = []
    for p in pngs:
        if disk_cache_path is None:
            misses.append((p, "", -1, -1))
            continue
        try:
            st = p.stat()
            key, size_b, mtime_ns = f"{p.resolve().as_posix()}|{opt_sig}", int(st.st_size), int(st.st_mtime_ns)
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
    return scanned, misses


def _scan_clips_pngs_parallel(
    pngs,
    *,
    expected_size,
    check_flat_background,
    include_visual_qc,
    check_cicp=True,
    check_srgb_fallback=True,
    check_logo_palette=False,
    logo_reference_path=None,
    logo_reference_palette=None,
    max_workers=None,
    cache_path=None,
):
    """Inspect a batch of clip PNGs in parallel with optional versioned (size, mtime_ns, options) disk caching."""
    if not pngs:
        return {}
    inspect_kw = dict(
        expected_size=expected_size,
        check_flat_background=check_flat_background,
        check_cicp=check_cicp,
        check_srgb_fallback=check_srgb_fallback,
        check_logo_palette=check_logo_palette,
        logo_reference_path=logo_reference_path,
        logo_reference_palette=logo_reference_palette,
    )
    disk_cache_path = Path(cache_path) if cache_path is not None else None
    opt_sig = _clip_qc_options_signature(include_visual_qc=include_visual_qc, **inspect_kw) if disk_cache_path is not None else ""
    entries = _load_clip_qc_disk_cache(disk_cache_path) if disk_cache_path is not None else {}
    scanned, misses = _qc_clip_cache_lookup(pngs, disk_cache_path, opt_sig, entries)
    if not misses:
        return scanned

    workers = int(max_workers) if max_workers is not None else max(1, min(8, os.cpu_count() or THUMBNAIL_PNG_WORKERS, len(misses)))
    dirty = False

    def _record_result(p: Path, key: str, size_b: int, mtime_ns: int, rec, exc) -> None:
        nonlocal dirty
        scanned[p] = (rec, exc)
        if exc is None and isinstance(rec, dict) and disk_cache_path is not None and key and size_b >= 0:
            entries[key] = {"size": size_b, "mtime_ns": mtime_ns, "rec": {k: v for k, v in rec.items() if k != "path"}}
            dirty = True

    if workers == 1:
        for p, key, size_b, mtime_ns in misses:
            try:
                _record_result(p, key, size_b, mtime_ns, _inspect_clip_png_single_pass(p, check_visual_qc=include_visual_qc, **inspect_kw), None)
            except Exception as exc:
                _record_result(p, key, size_b, mtime_ns, None, exc)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(_inspect_clip_png_single_pass, p, check_visual_qc=include_visual_qc, **inspect_kw): (p, key, size_b, mtime_ns)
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


_PORTRAIT_BOX_SINGLE: tuple[tuple[float, float, float, float], ...] = ((0.55, 0.14, 0.96, 0.92),)
_PORTRAIT_BOX_DUAL: tuple[tuple[float, float, float, float], ...] = (
    (0.06, 0.16, 0.44, 0.90),
    (0.56, 0.16, 0.94, 0.90),
)
_PORTRAIT_AST_CALLS: frozenset[str] = frozenset({
    "framed_portrait_clean",
    "framed_portrait",
    "framed_portrait_pair",
    "portrait_card",
    "dual_portrait",
})


def _discover_portrait_shot_boxes(ep_dir: Path | None = None) -> dict[str, tuple[tuple[float, float, float, float], ...]]:
    """Dynamically discover all portrait shots and their normalized OCR mask boxes via AST."""
    target_ep = Path(ep_dir) if ep_dir is not None else (REPO_ROOT / "videos" / "iraq-digital-govt")
    chapters_dir = target_ep / "chapters"
    if not chapters_dir.is_dir():
        return {}
    boxes: dict[str, tuple[tuple[float, float, float, float], ...]] = {}
    for sf in sorted(chapters_dir.glob("shots*.py")):
        snap = _get_chapter_ast_snapshot(sf, filename=str(sf))
        for cls in snap["classes"]:
            p_calls = [
                (_call_func_name(n) or "")
                for n in ast.walk(cls)
                if isinstance(n, ast.Call) and (_call_func_name(n) or "") in _PORTRAIT_AST_CALLS
            ]
            if not p_calls:
                continue
            is_dual = ("framed_portrait_pair" in p_calls) or ("dual_portrait" in p_calls) or (len(p_calls) >= 2)
            boxes[cls.name] = _PORTRAIT_BOX_DUAL if is_dual else _PORTRAIT_BOX_SINGLE
    return boxes


_OFFICIAL_PORTRAIT_SHOT_BOXES: dict[str, tuple[tuple[float, float, float, float], ...]] = _discover_portrait_shot_boxes()


_CLIP_OCR_MEM_CACHE: dict[tuple[str, int, int, tuple[str, ...]], dict] = {}


def _resolve_episode_ocr_approved_terms(ep_dir: Path, root: Path) -> tuple[str, ...]:
    """Collect approved on-screen English terms and phrases from `EpisodePlugin` for clip OCR."""
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)
    if plugin is None:
        return ()
    seen: set[str] = set()
    terms: list[str] = []
    for raw in (*plugin.approved_english_terms, *plugin.approved_english_phrases):
        tok = str(raw or "").strip().lower()
        if tok and tok not in seen:
            seen.add(tok)
            terms.append(tok)
    return tuple(terms)


def _screen_single_clip_for_ocr(
    p: Path,
    screen_fn,
    *,
    use_cache: bool = False,
    approved_terms: tuple[str, ...] | None = None,
) -> tuple[Path, dict]:
    terms_tuple = tuple(sorted({str(t).strip().lower() for t in (approved_terms or ()) if str(t).strip()}))
    cache_key = None
    if use_cache:
        try:
            st = p.stat()
            cache_key = (str(p.resolve()), st.st_mtime_ns, st.st_size, terms_tuple)
            cached = _CLIP_OCR_MEM_CACHE.get(cache_key)
            if cached is not None:
                return p, cached
        except OSError:
            cache_key = None
    stem = p.stem.split("_", 1)[1] if "_" in p.stem else p.stem
    pboxes = _OFFICIAL_PORTRAIT_SHOT_BOXES.get(stem, ())
    call_terms = terms_tuple or None
    try:
        res = screen_fn(
            str(p), check_foreign_script=True, approved_terms=call_terms, check_bright_wash=True,
            check_bg_faces=True, portrait_boxes=pboxes, clip_mode=True,
        )
    except TypeError:
        try:
            res = screen_fn(str(p), check_foreign_script=True, approved_terms=call_terms)
        except TypeError:
            try:
                res = screen_fn(str(p), check_foreign_script=True)
            except (OSError, ValueError):
                return p, {"passed": False, "flags": ["unreadable_png"], "unreadable": True}
        except (OSError, ValueError):
            return p, {"passed": False, "flags": ["unreadable_png"], "unreadable": True}
    except (OSError, ValueError):
        return p, {"passed": False, "flags": ["unreadable_png"], "unreadable": True}
    out = res if isinstance(res, dict) else {"passed": False, "flags": ["ocr_error"]}
    if cache_key is not None and out.get("ocr_used"):
        _CLIP_OCR_MEM_CACHE[cache_key] = out
    return p, out


def _audit_clips_ocr_screening(
    pngs: list[Path],
    violations: list[str],
    warnings: list[str] | None = None,
    *,
    strict_ocr: bool = True,
    approved_terms: tuple[str, ...] | list[str] | set[str] | None = None,
) -> list[dict]:
    """Run fail-closed OCR foreign-signage, bright-wash, and unmasked-face screening on rendered HD clip PNGs."""
    ocr_flagged: list[dict] = []
    screen_fn = getattr(_media_selector_mod, "screen_image_for_watermarks_and_logos", None)
    if not callable(screen_fn):
        violations.append("clip OCR screening unavailable: screen_image_for_watermarks_and_logos not found")
        return ocr_flagged
    is_real_screen = getattr(screen_fn, "__name__", "") == "screen_image_for_watermarks_and_logos"
    if is_real_screen:
        if not shutil.which("tesseract"):
            if not strict_ocr:
                if warnings is not None:
                    warnings.append("tesseract binary not found on PATH; clip-level OCR screening skipped (pass --check-clip-ocr to fail closed)")
                return ocr_flagged
            violations.append(
                "clip-level OCR screening failed (ocr_unavailable: tesseract binary not found on PATH; "
                "install tesseract or pass --no-check-clip-ocr / --static-only to opt out)"
            )
            return ocr_flagged
        get_langs = getattr(_media_selector_mod, "_get_tesseract_langs", None)
        if callable(get_langs):
            try:
                get_langs(strict=True)
            except RuntimeError as exc:
                if not strict_ocr:
                    if warnings is not None:
                        warnings.append(f"tesseract multi-script traineddata unavailable ({exc}); clip-level OCR skipped")
                    return ocr_flagged
                violations.append(f"clip-level OCR screening failed (ocr_unavailable: {exc})")
                return ocr_flagged
    norm_terms = tuple(str(t).strip().lower() for t in (approved_terms or ()) if str(t).strip())
    use_cache = is_real_screen and bool(shutil.which("tesseract"))
    workers = max(1, min(8, len(pngs), os.cpu_count() or 4))
    if workers > 1 and len(pngs) > 1:
        with ThreadPoolExecutor(max_workers=workers) as ex:
            results = list(
                ex.map(
                    lambda item: _screen_single_clip_for_ocr(item, screen_fn, use_cache=use_cache, approved_terms=norm_terms),
                    pngs,
                )
            )
    else:
        results = [_screen_single_clip_for_ocr(p, screen_fn, use_cache=use_cache, approved_terms=norm_terms) for p in pngs]
    for p, res in results:
        flags = list(res.get("flags") or [])
        if res.get("unreadable") and not strict_ocr:
            if warnings is not None:
                warnings.append(f"{p.name}: clip-level OCR skipped on unreadable/truncated PNG")
            continue
        if not res.get("passed", False) or flags:
            ocr_flagged.append({"file": p.name, "flags": flags})
            violations.append(f"{p.name}: clip-level OCR background screening failed (flags={flags!r})")
    return ocr_flagged


def _audit_single_scanned_clip_record(
    p: Path, rec: dict | None, exc: Exception | None, *, exp_w: int, exp_h: int,
    check_flat_background: bool, check_cicp: bool, check_srgb_fallback: bool,
    include_visual_qc: bool, eff_check_logo_palette: bool,
    non_hd: list, flat_bg_files: list, missing_cicp_files: list,
    violations: list, visual_qc_violations: list, logo_palettes: dict,
) -> None:
    if exc is not None or rec is None:
        violations.append(f"{p.name}: failed to read PNG dimensions ({exc})")
        return
    w, h = rec["width"], rec["height"]
    if (w, h) != (exp_w, exp_h):
        non_hd.append({"file": p.name, "width": w, "height": h})
        violations.append(f"{p.name}: clip dimensions {w}x{h} != expected HD {exp_w}x{exp_h}")
    elif check_flat_background and (grad := rec["margin_gradient"]) is not None and grad < CLIP_FLAT_BG_MIN_GRADIENT:
        flat_bg_files.append({"file": p.name, "margin_gradient": grad})
        violations.append(f"{p.name}: flat/untextured fallback background detected (outer-margin gradient={grad:.4f} < {CLIP_FLAT_BG_MIN_GRADIENT:.3f}; populate assets/real/ before exporting clips)")
    elif check_flat_background and isinstance(bm := rec.get("backdrop_metrics"), dict):
        ml, oml = bm.get("mean_luminance"), bm.get("outer_margin_luminance")
        ent, bstd = bm.get("luminance_entropy"), bm.get("border_std")
        if ml is not None and ml < CLIP_MIN_MEAN_LUMINANCE:
            flat_bg_files.append({"file": p.name, "mean_luminance": ml})
            violations.append(f"{p.name}: near-black clip backdrop detected (mean_luminance={ml:.2f} < {CLIP_MIN_MEAN_LUMINANCE:.1f})")
        elif oml is not None and oml < CLIP_MIN_OUTER_MARGIN_LUMINANCE:
            flat_bg_files.append({"file": p.name, "outer_margin_luminance": oml})
            violations.append(
                f"{p.name}: crushed dark outer-margin clip backdrop detected "
                f"(outer_margin_luminance={oml:.2f} < {CLIP_MIN_OUTER_MARGIN_LUMINANCE:.1f})"
            )
        elif ent is not None and ent < CLIP_MIN_ENTROPY_BITS:
            flat_bg_files.append({"file": p.name, "luminance_entropy": ent})
            violations.append(f"{p.name}: low-entropy flat clip backdrop detected (entropy={ent:.3f} bits < {CLIP_MIN_ENTROPY_BITS:.2f})")
        elif bstd is not None and bstd < CLIP_MIN_BORDER_STD:
            flat_bg_files.append({"file": p.name, "border_std": bstd})
            violations.append(f"{p.name}: uniform-border flat clip backdrop detected (border_std={bstd:.2f} < {CLIP_MIN_BORDER_STD:.2f})")
    if check_cicp and not rec.get("cicp_srgb", False):
        missing_cicp_files.append({"file": p.name, "cicp": rec.get("cicp")})
        violations.append(f"{p.name}: missing or non-sRGB PNG Third Edition cICP chunk (expected {list(PNG_CICP_SRGB_PAYLOAD)}, got {rec.get('cicp')})")
    if rec.get("dual_iccp_srgb"):
        violations.append(f"{p.name}: invalid PNG with both iCCP and sRGB chunks (W3C PNG forbids dual iCCP+sRGB)")
    if check_srgb_fallback and (not rec.get("has_srgb") or not isinstance(rec.get("srgb_intent"), int) or not (0 <= rec["srgb_intent"] <= 3)):
        violations.append(f"{p.name}: missing or invalid PNG sRGB fallback chunk (expected rendering intent 0..3, got {rec.get('srgb_intent')!r})")
    if include_visual_qc and rec["visual_qc"] is not None:
        visual_qc_violations.extend(rec["visual_qc"]["violations"])
        if eff_check_logo_palette:
            logo_palettes[p.name] = rec["visual_qc"].get("logo_palette")


def audit_clips_directory(
    episode_dir=None, *, repo_root=REPO_ROOT, expected_size=EXPECTED_PREVIEW_SIZE,
    require_exists=True, require_full_coverage=False, check_flat_background=True,
    include_visual_qc=False, check_cicp=True, check_srgb_fallback=True, check_logo_palette=None,
    check_clip_ocr=None, max_workers=None,
):
    """Verify `videos/<episode>/clips/` PNG dimensions (1280x720), sRGB cICP/sRGB, texture, and scene coverage."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    clips_dir = ep_dir / "clips"
    exp_w, exp_h = int(expected_size[0]), int(expected_size[1])
    declared_scenes = _discover_declared_episode_scenes(ep_dir, repo_root=root)
    declared_set = set(declared_scenes)
    dir_exists = clips_dir.is_dir()
    pngs = sorted(clips_dir.glob("*.png")) if dir_exists else []

    non_hd, flat_bg_files, missing_cicp_files = [], [], []
    violations, visual_qc_violations, extra_files, warnings = [], [], [], []
    covered_scenes: set[str] = set()
    logo_palettes: dict[str, dict | None] = {}
    clip_ocr_status = "SKIPPED_NO_CLIPS"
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
            include_visual_qc=include_visual_qc, check_cicp=check_cicp, check_srgb_fallback=check_srgb_fallback,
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
            _audit_single_scanned_clip_record(
                p, rec, exc, exp_w=exp_w, exp_h=exp_h, check_flat_background=check_flat_background,
                check_cicp=check_cicp, check_srgb_fallback=check_srgb_fallback,
                include_visual_qc=include_visual_qc, eff_check_logo_palette=eff_check_logo_palette,
                non_hd=non_hd, flat_bg_files=flat_bg_files, missing_cicp_files=missing_cicp_files,
                violations=violations, visual_qc_violations=visual_qc_violations, logo_palettes=logo_palettes,
            )
        clip_ocr_status = "SKIPPED_OPT_OUT"
        if check_clip_ocr is not False:
            ep_approved_terms = _resolve_episode_ocr_approved_terms(ep_dir, root)
            ocr_before_v = len(violations)
            ocr_before_w = len(warnings)
            _audit_clips_ocr_screening(
                pngs,
                violations,
                warnings,
                strict_ocr=bool(check_clip_ocr is True),
                approved_terms=ep_approved_terms,
            )
            if len(violations) > ocr_before_v:
                ocr_new_v = violations[ocr_before_v:]
                clip_ocr_status = (
                    "OCR_UNAVAILABLE"
                    if any("ocr_unavailable" in v.lower() or "tesseract" in v.lower() for v in ocr_new_v)
                    else "FAIL"
                )
            elif any("tesseract" in w.lower() for w in warnings[ocr_before_w:]):
                clip_ocr_status = "OCR_UNAVAILABLE"
            else:
                clip_ocr_status = "PASS"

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
        "clip_ocr_status": clip_ocr_status,
        **({"warnings": warnings} if warnings else {}),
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
        gray_im = gray_im.resize((max(3, int(w * scale)), max(3, int(h * scale))), Image.Resampling.BILINEAR)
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
            raw_meta = read_json_file(metadata_path)
            if isinstance(raw_meta, dict) and isinstance(raw_meta.get("portraits"), dict):
                return raw_meta["portraits"], violations
            violations.append("assets/people/portraits_metadata.json: invalid schema (expected top-level 'portraits' object)")
        except Exception as exc:
            violations.append(f"assets/people/portraits_metadata.json: unreadable JSON metadata ({exc})")
    elif require_metadata:
        violations.append("assets/people/portraits_metadata.json: missing required portrait provenance manifest")
    return None, violations


def _portrait_validate_provenance(ppath, fname_str, metadata_entries, *, require_dimensions: bool = False):
    """Validate SHA-256, capture_type, pose, source_url, and dimensions for a portrait against provenance metadata."""
    violations: list[str] = []
    meta = metadata_entries.get(fname_str)
    if not isinstance(meta, dict):
        return [f"assets/people/{fname_str}: missing provenance entry in portraits_metadata.json"]
    actual_sha = sha256_file(ppath)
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
        violations.append(f"assets/people/{fname_str}: non-composed portrait pose={pose!r} " f"(expected 'composed_non_speaking')")
    source_url = str(meta.get("source_url") or "").strip()
    if not source_url:
        violations.append(f"assets/people/{fname_str}: missing source_url in portraits_metadata.json")
    else:
        url_low = source_url.lower()
        if not (url_low.startswith("https://") or url_low.startswith("http://")):
            violations.append(f"assets/people/{fname_str}: invalid non-HTTP(S) source_url={source_url!r}")
        elif any(pat in url_low for pat in _SELF_REFERENTIAL_REPO_PATTERNS):
            violations.append(
                f"assets/people/{fname_str}: self-referential repository source_url is forbidden "
                f"({source_url!r}; must cite external primary media source)"
            )
    meta_w = _common_safe_int(meta.get("width"))
    meta_h = _common_safe_int(meta.get("height"))
    if require_dimensions and (meta_w is None or meta_h is None or meta_w <= 0 or meta_h <= 0):
        violations.append(f"assets/people/{fname_str}: missing required width/height metadata in portraits_metadata.json")
    if meta_w is not None or meta_h is not None:
        try:
            act_w, act_h = _read_png_dimensions(ppath)
            if (meta_w is not None and meta_w != act_w) or (meta_h is not None and meta_h != act_h):
                violations.append(
                    f"assets/people/{fname_str}: metadata dimensions {meta_w}x{meta_h} "
                    f"do not match on-disk PNG {act_w}x{act_h}"
                )
        except Exception as exc:
            violations.append(f"assets/people/{fname_str}: failed to read PNG dimensions ({type(exc).__name__}: {exc})")
    return violations


def _qc_img_grad_mean(img, axis: str) -> float:
    """Compute mean absolute adjacent-pixel gradient along 'x' or 'y' across all bands of a PIL image."""
    from PIL import ImageChops, ImageStat

    w, h = img.size
    a, b = (img.crop((1, 0, w, h)), img.crop((0, 0, w - 1, h))) if axis == "x" else (img.crop((0, 1, w, h)), img.crop((0, 0, w, h - 1)))
    means = ImageStat.Stat(ImageChops.difference(a, b)).mean
    return float(sum(means) / max(1, len(means)))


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
    sharp_gray = gray.resize((min(gw, 512), min(gh, 768)), Image.Resampling.LANCZOS) if (gw > 512 or gh > 768) else gray
    sgw, sgh = sharp_gray.size
    edge_std = float(ImageStat.Stat(sharp_gray.filter(ImageFilter.FIND_EDGES)).stddev[0])
    if edge_std < float(min_edge_std):
        violations.append(f"assets/people/{fname_str}: blurry/corrupted portrait (edge_std={edge_std:.2f} < {min_edge_std:.2f})")

    fx0, fx1, fy0, fy1 = int(sgw * 0.22), int(sgw * 0.78), int(sgh * 0.12), int(sgh * 0.56)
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

    top = rgb.crop((0, 0, rgb.width, max(4, int(rgb.height * 0.06))))
    if top.width > 1 and top.height > 1:
        dx, dy = _qc_img_grad_mean(top, "x"), _qc_img_grad_mean(top, "y")
        if dx > 5.0 and dy < 0.02:
            violations.append(f"assets/people/{fname_str}: top-edge vertical clamp-smear detected (top_dx={dx:.2f}, top_dy={dy:.4f})")

    top15_h = max(8, int(gh * 0.15))
    if gw > 8 and top15_h > 4:
        px = gray.crop((0, 0, gw, top15_h)).tobytes()
        row_means = [sum(px[y * gw : (y + 1) * gw]) / float(gw) for y in range(top15_h)]
        max_step = max((abs(row_means[y] - row_means[y - 1]) for y in range(1, top15_h)), default=0.0)
        if max_step > float(max_top15_row_step):
            violations.append(
                f"assets/people/{fname_str}: top-15% horizontal seam discontinuity detected "
                f"(max_row_step={max_step:.2f} > {max_top15_row_step:.2f})"
            )
        top7_h = max(8, int(gh * 0.07))
        top7_g = gray.crop((0, 0, gw, top7_h))
        top7_dx, half_w = _qc_img_grad_mean(top7_g, "x"), gw // 2
        if half_w > 4 and top7_dx > 0.4:
            left_h = top7_g.crop((0, 0, half_w, top7_h))
            right_h = top7_g.crop((gw - half_w, 0, gw, top7_h)).transpose(Image.Transpose.FLIP_LEFT_RIGHT)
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
            x0, x1 = strip_idx * sw, min(tw, (strip_idx + 1) * sw)
            if x1 - x0 <= 2:
                continue
            st = torso.crop((x0, 0, x1, th))
            sdx, sdy = _qc_img_grad_mean(st, "x"), _qc_img_grad_mean(st, "y")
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


def _portrait_compute_halo_pil(gpx: bytes, small_w: int, small_h: int) -> float:
    y_r0, y_r1 = int(small_h * 0.14), int(small_h * 0.56)
    n_scan_rows = max(1, y_r1 - y_r0)
    left_dark = right_dark = left_bright = right_bright = 0
    for y in range(y_r0, y_r1):
        base = y * small_w
        outer_l = sum(gpx[base + 2 : base + 14]) / 12.0
        outer_r = sum(gpx[base + small_w - 14 : base + small_w - 2]) / 12.0
        inner_c = sum(gpx[base + 104 : base + 152]) / 48.0
        seg_l, seg_r = gpx[base + 16 : base + 100], gpx[base + 156 : base + 240]
        min_l, max_l, min_r, max_r = min(seg_l), max(seg_l), min(seg_r), max(seg_r)
        left_dark += int(outer_l > 140.0 and (outer_l - min_l) >= 75.0 and (inner_c - min_l) >= 35.0)
        right_dark += int(outer_r > 140.0 and (outer_r - min_r) >= 75.0 and (inner_c - min_r) >= 35.0)
        left_bright += int(outer_l < 150.0 and (max_l - outer_l) >= 75.0 and (max_l - inner_c) >= 35.0)
        right_bright += int(outer_r < 150.0 and (max_r - outer_r) >= 75.0 and (max_r - inner_c) >= 35.0)

    x_c0, x_c1 = int(small_w * 0.32), int(small_w * 0.68)
    y_in0, y_in1, y_band1 = int(small_h * 0.25), int(small_h * 0.38), int(small_h * 0.24)
    n_scan_cols = max(1, x_c1 - x_c0)
    top_dark = top_bright = 0
    for x in range(x_c0, x_c1):
        outer_t = sum(gpx[y * small_w + x] for y in range(2, 12)) / 10.0
        inner_t = sum(gpx[y * small_w + x] for y in range(y_in0, y_in1)) / float(max(1, y_in1 - y_in0))
        band_t = [gpx[y * small_w + x] for y in range(14, y_band1)]
        min_t, max_t = min(band_t), max(band_t)
        top_dark += int(outer_t > 140.0 and (outer_t - min_t) >= 75.0 and (inner_t - min_t) >= 35.0)
        top_bright += int(outer_t < 150.0 and (max_t - outer_t) >= 75.0 and (max_t - inner_t) >= 35.0)
    dark_3side = min(left_dark / float(n_scan_rows), right_dark / float(n_scan_rows), top_dark / float(n_scan_cols))
    bright_3side = min(left_bright / float(n_scan_rows), right_bright / float(n_scan_rows), top_bright / float(n_scan_cols))
    return max(dark_3side, bright_3side)


def _portrait_compute_metrics_pil(small_rgb, small_gray, small_w: int, small_h: int):
    """Pure-Pillow fallback matching `_portrait_compute_metrics_numpy` on the 256x384 portrait proxy."""
    from PIL import ImageStat

    tl_std = float(ImageStat.Stat(small_gray.crop((0, 0, 32, 32))).stddev[0])
    tr_std = float(ImageStat.Stat(small_gray.crop((small_w - 32, 0, small_w, 32))).stddev[0])
    bg_corner_std = (tl_std + tr_std) / 2.0
    halo_score = _portrait_compute_halo_pil(small_gray.tobytes(), small_w, small_h) if bg_corner_std < 22.0 else 0.0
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
    ycc_px = small_rgb.convert("YCbCr").tobytes()
    skin_rows: list[int] = []
    for y in range(int(small_h * 0.04), int(small_h * 0.85)):
        row_off = y * small_w * 3
        cnt = 0
        for x in range(int(small_w * 0.32), int(small_w * 0.68)):
            off = row_off + x * 3
            yv, cb, cr = ycc_px[off], ycc_px[off + 1], ycc_px[off + 2]
            if yv > 45 and 77 <= cb <= 127 and 133 <= cr <= 173:
                r, g, b = rgb_px[off], rgb_px[off + 1], rgb_px[off + 2]
                if all(abs(r - bg[0]) + abs(g - bg[1]) + abs(b - bg[2]) >= 58.0 for bg in (bg0, bg1, bg2)):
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
        bg_corner_std, halo_score, max_rb_std, skin_rows = _portrait_compute_metrics_numpy(small_rgb, small_gray, small_w, small_h)
    else:
        bg_corner_std, halo_score, max_rb_std, skin_rows = _portrait_compute_metrics_pil(small_rgb, small_gray, small_w, small_h)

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
    return stable_json_digest(payload)


def _load_portrait_audit_cache(cache_path: Path | None) -> tuple[dict[str, dict], bool]:
    """Load versioned portrait audit cache; return `(entries, valid_version)`."""
    return _load_versioned_json_cache(cache_path, _PORTRAIT_AUDIT_CACHE_VERSION)


def _save_portrait_audit_cache(cache_path: Path | None, entries: dict[str, dict]) -> None:
    _save_versioned_json_cache(cache_path, _PORTRAIT_AUDIT_CACHE_VERSION, entries)


def _qcl_audit_portrait_pixels(
    ppath: Path,
    fname_str: str,
    *,
    opt_sig: str,
    disk_cache: dict,
    cache_version_valid: bool,
    updated_cache: dict[str, dict],
    face_height_ratios: dict[str, float],
    violations: list[str],
    min_edge_std: float,
    min_face_roi_edge_std: float,
    min_face_roi_lap_var: float,
    max_top15_row_step: float,
    max_cutout_halo_score: float,
    max_backdrop_chroma_std: float,
    min_face_height_ratio: float,
    max_face_height_ratio: float,
) -> int:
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
        violations.extend(cached["pixel_violations"])
        face_height_ratios[fname_str] = float(cached["face_h_ratio"])
        updated_cache[fname_str] = cached
        return 1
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
    return 0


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
            cache_hits += _qcl_audit_portrait_pixels(
                ppath, fname_str, opt_sig=opt_sig, disk_cache=disk_cache,
                cache_version_valid=cache_version_valid, updated_cache=updated_cache,
                face_height_ratios=face_height_ratios, violations=violations,
                min_edge_std=min_edge_std, min_face_roi_edge_std=min_face_roi_edge_std,
                min_face_roi_lap_var=min_face_roi_lap_var, max_top15_row_step=max_top15_row_step,
                max_cutout_halo_score=max_cutout_halo_score, max_backdrop_chroma_std=max_backdrop_chroma_std,
                min_face_height_ratio=min_face_height_ratio, max_face_height_ratio=max_face_height_ratio,
            )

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
    rel_dirs = _qc_rel_dirs(target_dirs, root)
    if not rel_dirs:
        return {}, {}
    proc = _qc_git_run(
        ["-c", "core.quotepath=false", "log", "--root", "--format=COMMIT:%ct %H", "--name-only", "--", *rel_dirs],
        root,
        timeout=timeout,
    )
    if proc is None:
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
    rel_dirs = _qc_rel_dirs(target_dirs, root)
    if not rel_dirs:
        return set()
    proc = _qc_git_run(
        ["-c", "core.quotepath=false", "status", "--porcelain", "--untracked-files=all", "--", *rel_dirs],
        root,
        timeout=timeout,
    )
    if proc is None:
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
_VISUAL_COMPONENT_FILES = frozenset({"arabic.py", "badges.py", "charts.py", "layout.py", "plates.py", "realmedia.py", "three_d.py"})
_ADVISORY_COMPONENT_FILES: frozenset[str] = frozenset()
def _freshness_index_chapter_tree(tree: ast.AST, *, src_text: str | None = None) -> dict:
    """Index a chapter AST in one pass into class/function/import maps, name refs, and lazy dump slots."""
    class_nodes: dict[str, ast.ClassDef] = {}
    class_names: dict[str, set[str]] = {}
    func_nodes: dict[str, ast.AST] = {}
    func_refs: dict[str, set[str]] = {}
    mod_nodes: list[ast.stmt] = []
    module_aliases: dict[str, dict[str, set[str]]] = {}
    mod_helper_names: dict[str, set[str]] = {}
    for stmt in getattr(tree, "body", ()):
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
            class_nodes[stmt.name] = stmt
            class_names[stmt.name] = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
        elif isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            refs = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
            func_nodes[stmt.name] = stmt
            func_refs[stmt.name] = refs
            mod_helper_names.setdefault(stmt.name, set()).update(refs)
        else:
            mod_nodes.append(stmt)
            bindings = _freshness_simple_binding(stmt)
            if bindings:
                for target_name, value_expr in bindings:
                    mod_helper_names.setdefault(target_name, set()).update(
                        n.id for n in ast.walk(value_expr) if isinstance(n, ast.Name)
                    )
    return {
        "class_nodes": class_nodes,
        "class_names": class_names,
        "func_nodes": func_nodes,
        "func_refs": func_refs,
        "mod_nodes": mod_nodes,
        "module_aliases": module_aliases,
        "alias_map": module_aliases.get("_helpers", {}),
        "shot_helpers_alias_map": module_aliases.get("shot_helpers", {}),
        "mod_helper_names": mod_helper_names,
        "src_lines": src_text.splitlines() if src_text is not None else None,
        "class_dumps": {},
        "func_dumps": {},
        "mod_dump": None,
    }


_FRESHNESS_AST_DUMP_CACHE: dict[tuple[int, bool], tuple[weakref.ReferenceType[ast.AST], str]] = {}
_FRESHNESS_CONTENT_DUMP_CACHE: dict[tuple[str, bool], str] = {}


def _freshness_node_source_segment(node: ast.AST, src_lines: list[str] | None) -> str | None:
    """Extract a 1-indexed line slice for an AST node from `src_lines` in O(1) without reparsing."""
    if src_lines is None:
        return None
    lineno = getattr(node, "lineno", None)
    end_lineno = getattr(node, "end_lineno", None)
    if lineno is None or end_lineno is None or lineno < 1 or end_lineno > len(src_lines) or end_lineno < lineno:
        return None
    return "\n".join(src_lines[lineno - 1 : end_lineno])


def _freshness_dump_node_content_cached(
    node: ast.AST,
    src_lines: list[str] | None = None,
    *,
    include_attributes: bool = False,
) -> str:
    """Memoize `ast.dump` by source content when available, falling back to weakref-validated cache."""
    seg = _freshness_node_source_segment(node, src_lines)
    if seg is not None:
        ckey = (seg, bool(include_attributes))
        cached = _FRESHNESS_CONTENT_DUMP_CACHE.get(ckey)
        if cached is not None:
            return cached
        dumped = ast.dump(node, include_attributes=include_attributes)
        if len(_FRESHNESS_CONTENT_DUMP_CACHE) >= 8192:
            _FRESHNESS_CONTENT_DUMP_CACHE.clear()
        _FRESHNESS_CONTENT_DUMP_CACHE[ckey] = dumped
        return dumped
    return _freshness_ast_dump_cached(node, include_attributes=include_attributes)


def _freshness_ast_dump_cached(node: ast.AST, *, include_attributes: bool = False) -> str:
    """Cache `ast.dump` strings keyed by `(id(node), include_attributes)` with weakref identity validation.

    Auto-evicts entries when `node` is garbage-collected and verifies `ref() is node` on hit so
    reused object IDs after GC can never return a stale dump for a different AST node.
    """
    key = (id(node), bool(include_attributes))
    entry = _FRESHNESS_AST_DUMP_CACHE.get(key)
    if entry is not None:
        ref, cached = entry
        if ref() is node:
            return cached
    dumped = ast.dump(node, include_attributes=include_attributes)
    if len(_FRESHNESS_AST_DUMP_CACHE) >= 8192:
        _FRESHNESS_AST_DUMP_CACHE.clear()

    def _evict(_dead_ref, _key=key) -> None:
        cur = _FRESHNESS_AST_DUMP_CACHE.get(_key)
        if cur is not None and cur[0] is _dead_ref:
            _FRESHNESS_AST_DUMP_CACHE.pop(_key, None)

    _FRESHNESS_AST_DUMP_CACHE[key] = (weakref.ref(node, _evict), dumped)
    return dumped


def _freshness_used_chapter_funcs(entry: dict, shot_name: str) -> list[str]:
    """Return sorted module-level helper function names transitively referenced by `shot_name`."""
    func_nodes = entry["func_nodes"]
    func_refs = entry["func_refs"]
    used_funcs: set[str] = set()
    cls_refs = entry.get("class_names", {}).get(shot_name)
    if cls_refs is None:
        cls_refs = {n.id for n in ast.walk(entry["class_nodes"][shot_name]) if isinstance(n, ast.Name)}
    frontier = set(cls_refs & set(func_nodes))
    while frontier:
        fn = frontier.pop()
        if fn in used_funcs:
            continue
        used_funcs.add(fn)
        frontier.update((func_refs.get(fn, set()) & set(func_nodes)) - used_funcs)
    return sorted(used_funcs)


def _freshness_lazy_class_and_mod_dump(entry: dict, shot_name: str) -> tuple[str, str] | None:
    """Lazily compute and cache `ast.dump` for `shot_name`, its referenced helper functions, and module-level statements."""
    cls_node = entry["class_nodes"].get(shot_name)
    if cls_node is None:
        return None
    src_lines = entry.get("src_lines")
    cls_dumps = entry["class_dumps"]
    if shot_name not in cls_dumps:
        cls_dumps[shot_name] = _freshness_dump_node_content_cached(cls_node, src_lines, include_attributes=False)
    if entry["mod_dump"] is None:
        entry["mod_dump"] = "\n".join(
            _freshness_dump_node_content_cached(n, src_lines, include_attributes=False) for n in entry["mod_nodes"]
        )
    func_nodes = entry["func_nodes"]
    func_dumps = entry["func_dumps"]
    used_func_parts: list[str] = []
    for fn in _freshness_used_chapter_funcs(entry, shot_name):
        if fn not in func_dumps:
            func_dumps[fn] = _freshness_dump_node_content_cached(func_nodes[fn], src_lines, include_attributes=False)
        used_func_parts.append(f"{fn}={func_dumps[fn]}")
    combined_mod = entry["mod_dump"] + ("\n" + "\n".join(used_func_parts) if used_func_parts else "")
    return cls_dumps[shot_name], combined_mod


def _freshness_split_chapter_ast(src_text: str) -> dict | None:
    """Parse chapter source into a lazy AST index so only queried shot classes are dumped."""
    try:
        tree = ast.parse(src_text)
    except SyntaxError:
        return None
    return _freshness_index_chapter_tree(tree, src_text=src_text)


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
    proc = _qc_git_run(["cat-file", "--batch"], Path(repo_root), timeout=timeout, text=False, input_bytes=payload)
    if proc is None or not isinstance(proc.stdout, (bytes, bytearray)):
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
        proc = _common_run_subprocess(["git", "show", f"{clip_sha}:{rel_path}"], cwd=str(root), check=False, timeout=10.0)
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
    cur_parsed = _freshness_load_chapter_refs(own_rel, own_path, cur_ast_cache)
    if cur_parsed is None or shot_name not in cur_parsed["class_nodes"]:
        return False
    hist_text = _freshness_read_hist_blob(clip_sha, own_rel, root=root, hist_blob_cache=hist_blob_cache)
    if hist_text is None:
        return False
    hist_hash = hashlib.sha256(hist_text.encode("utf-8")).hexdigest()
    hkey = ("chap_blob_idx", hist_hash)
    if hkey not in hist_ast_cache:
        hist_ast_cache[hkey] = _freshness_split_chapter_ast(hist_text)
    hist_parsed = hist_ast_cache[hkey]
    if hist_parsed is None or shot_name not in hist_parsed["class_nodes"]:
        return False
    cur_lines, hist_lines = cur_parsed.get("src_lines"), hist_parsed.get("src_lines")
    if cur_lines is not None and hist_lines is not None:
        c_cls = _freshness_node_source_segment(cur_parsed["class_nodes"][shot_name], cur_lines)
        h_cls = _freshness_node_source_segment(hist_parsed["class_nodes"][shot_name], hist_lines)
        if c_cls is not None and c_cls == h_cls and len(cur_parsed["mod_nodes"]) == len(hist_parsed["mod_nodes"]):
            c_mods = [_freshness_node_source_segment(n, cur_lines) for n in cur_parsed["mod_nodes"]]
            h_mods = [_freshness_node_source_segment(n, hist_lines) for n in hist_parsed["mod_nodes"]]
            if c_mods == h_mods:
                c_fns = _freshness_used_chapter_funcs(cur_parsed, shot_name)
                h_fns = _freshness_used_chapter_funcs(hist_parsed, shot_name)
                if c_fns == h_fns and all(
                    _freshness_node_source_segment(cur_parsed["func_nodes"][fn], cur_lines)
                    == _freshness_node_source_segment(hist_parsed["func_nodes"][fn], hist_lines)
                    for fn in c_fns
                ):
                    return True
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


_FRESHNESS_ANIM_ONLY_KW_PARAMS = frozenset({
    "live_beats", "live_beats_max_budget", "live_beats_min_rt", "hold",
    "fg_motion", "lock_hud", "head_cue", "motion", "motion_cue",
    "pre_motion", "cues", "begin_cue", "end_cue", "animate_fn", "hud_mobs",
})
_FRESHNESS_DYNAMIC_DISPATCH_CALLS = frozenset({
    "eval", "exec", "__import__", "globals", "locals", "vars", "setattr", "delattr",
})
_FRESHNESS_MUTATING_METHODS = frozenset({
    "append", "extend", "insert", "pop", "remove", "clear", "update",
    "setdefault", "add", "discard", "sort", "reverse",
})


def _freshness_is_animate_mode_expr(expr: ast.expr) -> bool:
    """Return True if `expr` reads `animate_mode` (via `getattr(..., 'animate_mode', False/None)` or `.animate_mode`)."""
    if isinstance(expr, ast.Attribute) and expr.attr == "animate_mode":
        return True
    if (
        isinstance(expr, ast.Call)
        and isinstance(expr.func, ast.Name)
        and expr.func.id == "getattr"
        and 2 <= len(expr.args) <= 3
        and isinstance(expr.args[1], ast.Constant)
        and expr.args[1].value == "animate_mode"
    ):
        if len(expr.args) == 2:
            return True
        default_arg = expr.args[2]
        return isinstance(default_arg, ast.Constant) and default_arg.value in (False, None)
    return False


def _freshness_is_not_animate_mode_guard(test: ast.expr) -> bool:
    """Return True if `test` is guaranteed True when `animate_mode=False`."""
    if isinstance(test, ast.UnaryOp) and isinstance(test.op, ast.Not):
        return _freshness_is_animate_mode_expr(test.operand)
    if isinstance(test, ast.BoolOp) and isinstance(test.op, ast.Or):
        return any(_freshness_is_not_animate_mode_guard(v) for v in test.values)
    return False


def _freshness_project_static_stmts(stmts: list[ast.stmt]) -> tuple[list[ast.stmt], bool]:
    """Strip statements unreachable in static-still (`animate_mode=False`) execution without mutating the source AST."""
    out: list[ast.stmt] = []
    changed = False
    for idx, stmt in enumerate(stmts):
        if isinstance(stmt, ast.If):
            if _freshness_is_not_animate_mode_guard(stmt.test):
                proj_body, b_chg = _freshness_project_static_stmts(stmt.body)
                if b_chg or stmt.orelse:
                    changed = True
                    new_if = copy.copy(stmt)
                    new_if.body = proj_body
                    new_if.orelse = []
                    out.append(new_if)
                else:
                    out.append(stmt)
                if proj_body and isinstance(proj_body[-1], ast.Return):
                    if idx + 1 < len(stmts):
                        changed = True
                    break
                continue
            if _freshness_is_animate_mode_expr(stmt.test):
                changed = True
                if stmt.orelse:
                    proj_else, _ = _freshness_project_static_stmts(stmt.orelse)
                    out.extend(proj_else)
                continue
            proj_body, b_chg = _freshness_project_static_stmts(stmt.body)
            proj_else, e_chg = _freshness_project_static_stmts(stmt.orelse)
            if b_chg or e_chg:
                changed = True
                new_if = copy.copy(stmt)
                new_if.body, new_if.orelse = proj_body, proj_else
                out.append(new_if)
            else:
                out.append(stmt)
            continue
        if isinstance(stmt, (ast.For, ast.AsyncFor, ast.While, ast.With, ast.AsyncWith)):
            proj_body, b_chg = _freshness_project_static_stmts(stmt.body)
            has_orelse = hasattr(stmt, "orelse")
            proj_else, e_chg = _freshness_project_static_stmts(stmt.orelse) if has_orelse else ([], False)
            if b_chg or e_chg:
                changed = True
                new_s = copy.copy(stmt)
                new_s.body = proj_body
                if has_orelse:
                    new_s.orelse = proj_else
                out.append(new_s)
            else:
                out.append(stmt)
            continue
        if isinstance(stmt, ast.Try):
            proj_body, b_chg = _freshness_project_static_stmts(stmt.body)
            proj_else, e_chg = _freshness_project_static_stmts(stmt.orelse)
            proj_fin, f_chg = _freshness_project_static_stmts(stmt.finalbody)
            new_handlers: list[ast.ExceptHandler] = []
            h_chg = False
            for h in stmt.handlers:
                hb, chg = _freshness_project_static_stmts(h.body)
                if chg:
                    h_chg = True
                    nh = copy.copy(h)
                    nh.body = hb
                    new_handlers.append(nh)
                else:
                    new_handlers.append(h)
            if b_chg or e_chg or f_chg or h_chg:
                changed = True
                new_t = copy.copy(stmt)
                new_t.body, new_t.orelse, new_t.finalbody, new_t.handlers = proj_body, proj_else, proj_fin, new_handlers
                out.append(new_t)
            else:
                out.append(stmt)
            continue
        out.append(stmt)
    return out, changed


def _freshness_clone_strip_anim_kwargs(node: ast.AST) -> ast.AST:
    """Copy-on-write clone stripping pure animation-only forwarding kwargs from `ast.Call` nodes."""
    new_n = copy.copy(node)
    for field, val in ast.iter_fields(node):
        if field == "keywords" and isinstance(node, ast.Call):
            setattr(
                new_n,
                field,
                [
                    _freshness_clone_strip_anim_kwargs(k)
                    for k in val
                    if not (k.arg in _FRESHNESS_ANIM_ONLY_KW_PARAMS and isinstance(k.value, (ast.Name, ast.Constant)))
                ],
            )
        elif isinstance(val, list):
            setattr(
                new_n,
                field,
                [_freshness_clone_strip_anim_kwargs(item) if isinstance(item, ast.AST) else item for item in val],
            )
        elif isinstance(val, ast.AST):
            setattr(new_n, field, _freshness_clone_strip_anim_kwargs(val))
    return new_n


def _freshness_root_name(expr: ast.AST) -> str | None:
    """Unwrap nested `Subscript`/`Attribute` chains to the base `ast.Name` identifier, else `None`."""
    cur = expr
    while isinstance(cur, (ast.Subscript, ast.Attribute)):
        cur = cur.value
    return cur.id if isinstance(cur, ast.Name) else None


def _freshness_strip_anim_params_with_names(
    args: ast.arguments,
    effective_body_names: set[str],
) -> tuple[ast.arguments, bool]:
    """Drop animation-only keyword parameters from `args` when unreferenced in `effective_body_names`."""
    if not any(a.arg in _FRESHNESS_ANIM_ONLY_KW_PARAMS for a in (*args.kwonlyargs, *args.args)):
        return args, False
    new_kwonly: list[ast.arg] = []
    new_kwdefaults: list[ast.expr | None] = []
    changed = False
    for ka, kd in zip(args.kwonlyargs, args.kw_defaults):
        if ka.arg in _FRESHNESS_ANIM_ONLY_KW_PARAMS and ka.arg not in effective_body_names:
            changed = True
            continue
        new_kwonly.append(ka)
        new_kwdefaults.append(kd)
    n_pos, n_def = len(args.args), len(args.defaults)
    def_offset = n_pos - n_def
    new_pos: list[ast.arg] = []
    new_defs: list[ast.expr] = []
    for idx, pa in enumerate(args.args):
        has_def = idx >= def_offset
        if has_def and pa.arg in _FRESHNESS_ANIM_ONLY_KW_PARAMS and pa.arg not in effective_body_names:
            changed = True
            continue
        new_pos.append(pa)
        if has_def:
            new_defs.append(args.defaults[idx - def_offset])
    if not changed:
        return args, False
    new_args = copy.copy(args)
    new_args.args = new_pos
    new_args.defaults = new_defs
    new_args.kwonlyargs = new_kwonly
    new_args.kw_defaults = new_kwdefaults
    return new_args, True


def _freshness_project_func_single_pass(
    fn_node: ast.FunctionDef | ast.AsyncFunctionDef,
    *,
    mod_globals: set[str],
    full_refs: set[str],
    has_star_import: bool,
) -> tuple[ast.FunctionDef | ast.AsyncFunctionDef, set[str], bool]:
    """Unified single-pass AST visitor computing `(projected_node, static_refs, fail_closed)` for a helper function."""
    if has_star_import:
        return fn_node, full_refs, True

    proj_body, body_changed = _freshness_project_static_stmts(fn_node.body)
    proj_ids = {id(s) for s in proj_body}
    param_names = {a.arg for a in (*fn_node.args.posonlyargs, *fn_node.args.args, *fn_node.args.kwonlyargs)}
    if fn_node.args.vararg:
        param_names.add(fn_node.args.vararg.arg)
    if fn_node.args.kwarg:
        param_names.add(fn_node.args.kwarg.arg)

    local_assigned: set[str] = set()
    mutated_roots: set[str] = set()
    proj_body_names: set[str] = set()
    has_anim_kw = False
    fail_closed = False

    def _scan_subtree(root_node: ast.AST, *, in_proj_body: bool) -> None:
        nonlocal has_anim_kw, fail_closed
        stack: list[ast.AST] = [root_node]
        while stack:
            n = stack.pop()
            if isinstance(n, ast.Name):
                if isinstance(n.ctx, ast.Store):
                    local_assigned.add(n.id)
                if in_proj_body:
                    proj_body_names.add(n.id)
            elif isinstance(n, ast.Global) or (isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)):
                fail_closed = True
                return
            elif mod_globals and isinstance(n, (ast.Assign, ast.AugAssign, ast.AnnAssign, ast.Delete)):
                targets = n.targets if isinstance(n, (ast.Assign, ast.Delete)) else [n.target]
                for t in targets:
                    if isinstance(t, (ast.Subscript, ast.Attribute)) and (rname := _freshness_root_name(t.value)) in mod_globals:
                        mutated_roots.add(rname)
            elif isinstance(n, ast.Call):
                fn = n.func
                if mod_globals and isinstance(fn, ast.Attribute) and fn.attr in _FRESHNESS_MUTATING_METHODS:
                    if (rname := _freshness_root_name(fn.value)) in mod_globals:
                        mutated_roots.add(rname)
                if in_proj_body:
                    if not has_anim_kw and any(
                        k.arg in _FRESHNESS_ANIM_ONLY_KW_PARAMS and isinstance(k.value, (ast.Name, ast.Constant))
                        for k in n.keywords
                    ):
                        has_anim_kw = True
                    if (
                        (isinstance(fn, ast.Name) and (
                            fn.id in _FRESHNESS_DYNAMIC_DISPATCH_CALLS
                            or (fn.id == "getattr" and len(n.args) >= 2 and not (isinstance(n.args[1], ast.Constant) and isinstance(n.args[1].value, str)))
                        ))
                        or (isinstance(fn, ast.Attribute) and fn.attr == "import_module")
                        or (isinstance(fn, ast.Call) and isinstance(fn.func, ast.Name) and fn.func.id == "getattr")
                    ):
                        fail_closed = True
                        return
            stack.extend(ast.iter_child_nodes(n))

    for stmt in proj_body:
        _scan_subtree(stmt, in_proj_body=True)
        if fail_closed:
            return fn_node, full_refs, True
    if body_changed:
        for stmt in fn_node.body:
            if id(stmt) not in proj_ids:
                _scan_subtree(stmt, in_proj_body=False)
                if fail_closed:
                    return fn_node, full_refs, True
    for dec in fn_node.decorator_list:
        _scan_subtree(dec, in_proj_body=True)
        if fail_closed:
            return fn_node, full_refs, True
    for extra in (fn_node.args, fn_node.returns):
        if extra is not None:
            _scan_subtree(extra, in_proj_body=False)
            if fail_closed:
                return fn_node, full_refs, True

    if mutated_roots and (mutated_roots & (mod_globals - param_names - local_assigned)):
        return fn_node, full_refs, True

    stripped_body = [_freshness_clone_strip_anim_kwargs(s) for s in proj_body] if has_anim_kw else proj_body
    eff_names = {n.id for s in stripped_body for n in ast.walk(s) if isinstance(n, ast.Name)} if has_anim_kw else proj_body_names
    new_args, args_changed = _freshness_strip_anim_params_with_names(fn_node.args, eff_names)

    if not (body_changed or has_anim_kw or args_changed):
        return fn_node, full_refs, False
    proj_fn = copy.copy(fn_node)
    proj_fn.body = stripped_body
    proj_fn.args = new_args
    static_refs = (
        {n.id for n in ast.walk(proj_fn) if isinstance(n, ast.Name)}
        if (has_anim_kw or args_changed)
        else (proj_body_names | {n.id for extra in (new_args, fn_node.returns) if extra is not None for n in ast.walk(extra) if isinstance(n, ast.Name)})
    )
    return proj_fn, static_refs, False


def _freshness_materialize_static_func(helper_idx: dict, fn_name: str) -> None:
    """Lazily compute and cache static-still projection for `fn_name` in `helper_idx` on demand."""
    projected = helper_idx.get("_static_projected")
    if projected is None or fn_name in projected:
        return
    projected.add(fn_name)
    if helper_idx.get("has_star_import"):
        return
    fn_node = helper_idx.get("func_nodes", {}).get(fn_name)
    if not isinstance(fn_node, (ast.FunctionDef, ast.AsyncFunctionDef)):
        return
    full_refs = helper_idx["func_refs"].get(fn_name, set())
    proj_node, s_refs, failed_closed = _freshness_project_func_single_pass(
        fn_node,
        mod_globals=helper_idx.get("mod_globals", set()),
        full_refs=full_refs,
        has_star_import=False,
    )
    helper_idx["static_func_nodes"][fn_name] = proj_node
    helper_idx["static_func_refs"][fn_name] = s_refs
    if failed_closed:
        helper_idx["static_fail_closed"].add(fn_name)


def _freshness_expand_tainted_lazy(
    seed: set[str],
    helper_indices: tuple[dict, ...],
    *,
    use_static: bool = True,
) -> set[str]:
    """Transitively expand tainted symbols, materializing static-still projections ONLY for candidate callers."""
    if not seed:
        return set()
    all_names: set[str] = set()
    full_callers_of: dict[str, set[str]] = {}
    for h_idx in helper_indices:
        frefs = h_idx["func_refs"]
        all_names.update(frefs)
        for fname, refs in frefs.items():
            for ref in refs:
                full_callers_of.setdefault(ref, set()).add(fname)
    tainted = set(seed)
    stack = list(seed)
    while stack:
        cur = stack.pop()
        for caller in full_callers_of.get(cur, ()):
            if caller in tainted:
                continue
            if not use_static:
                tainted.add(caller)
                stack.append(caller)
                continue
            is_edge = False
            for h_idx in helper_indices:
                if caller not in h_idx["func_refs"]:
                    continue
                if h_idx.get("has_star_import"):
                    if cur in h_idx["func_refs"][caller]:
                        is_edge = True
                        break
                    continue
                _freshness_materialize_static_func(h_idx, caller)
                if caller in h_idx.get("static_fail_closed", ()):
                    eff_refs = h_idx["func_refs"][caller]
                else:
                    eff_refs = h_idx["static_func_refs"].get(caller, h_idx["func_refs"][caller])
                if cur in eff_refs:
                    is_edge = True
                    break
            if is_edge:
                tainted.add(caller)
                stack.append(caller)
    return tainted


def _freshness_expand_tainted(
    seed: set[str],
    func_refs: dict[str, set[str]],
    *,
    fail_closed_fns: set[str] | frozenset[str] = frozenset(),
    full_func_refs: dict[str, set[str]] | None = None,
) -> set[str]:
    """Transitively expand tainted function names through intra-module reference edges (O(V+E) worklist)."""
    if not seed:
        return set()
    callers_of: dict[str, list[str]] = {}
    all_names = set(func_refs) | (set(full_func_refs) if full_func_refs is not None else set())
    for fname in all_names:
        refs = (
            full_func_refs.get(fname, func_refs.get(fname, ()))
            if (full_func_refs is not None and fname in fail_closed_fns)
            else func_refs.get(fname, ())
        )
        for ref in refs:
            callers_of.setdefault(ref, []).append(fname)
    tainted = set(seed)
    stack = list(seed)
    while stack:
        cur = stack.pop()
        for caller in callers_of.get(cur, ()):
            if caller not in tainted:
                tainted.add(caller)
                stack.append(caller)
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


def _freshness_is_pure_const_expr(expr: ast.AST) -> bool:
    """Return True if `expr` is a pure literal constant (or unary +/- constant, or nested tuple/list of constants)."""
    if isinstance(expr, ast.Constant):
        return True
    if isinstance(expr, ast.UnaryOp) and isinstance(expr.op, (ast.UAdd, ast.USub, ast.Not, ast.Invert)):
        return _freshness_is_pure_const_expr(expr.operand)
    if isinstance(expr, (ast.Tuple, ast.List)):
        return all(_freshness_is_pure_const_expr(elt) for elt in expr.elts)
    return False


def _freshness_simple_binding(stmt: ast.stmt) -> list[tuple[str, ast.expr]] | None:
    """Return ``[(target_name, value_expr), ...]`` for a simple top-level ``Assign``/``AnnAssign`` or
    tuple-unpacking constant assignment, else ``None``."""
    if isinstance(stmt, ast.Assign):
        if len(stmt.targets) != 1:
            return None
        tgt = stmt.targets[0]
        if isinstance(tgt, ast.Name):
            return [(tgt.id, stmt.value)]
        if (
            isinstance(tgt, (ast.Tuple, ast.List))
            and isinstance(stmt.value, (ast.Tuple, ast.List))
            and len(tgt.elts) >= 2
            and len(tgt.elts) == len(stmt.value.elts)
            and all(isinstance(el, ast.Name) for el in tgt.elts)
            and all(_freshness_is_pure_const_expr(v) for v in stmt.value.elts)
        ):
            pairs = [(el.id, val) for el, val in zip(tgt.elts, stmt.value.elts) if isinstance(el, ast.Name)]
            if len({name for name, _ in pairs}) == len(pairs):
                return pairs
        return None
    if isinstance(stmt, ast.AnnAssign):
        if stmt.simple and isinstance(stmt.target, ast.Name) and stmt.value is not None:
            return [(stmt.target.id, stmt.value)]
        return None
    return None


def _freshness_classdef_is_narrowable(cls_node: ast.ClassDef) -> bool:
    """Return True when a top-level `ClassDef` has no decorators/metaclasses/keywords and no top-level side effects."""
    if cls_node.decorator_list or cls_node.keywords:
        return False
    for stmt in cls_node.body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Pass)):
            continue
        if isinstance(stmt, (ast.Assign, ast.AnnAssign)):
            continue
        if isinstance(stmt, ast.Expr) and isinstance(stmt.value, ast.Constant) and isinstance(stmt.value.value, str):
            continue
        if isinstance(stmt, ast.ClassDef) and _freshness_classdef_is_narrowable(stmt):
            continue
        return False
    return True


def _freshness_index_nonfunc_stmt(
    stmt: ast.stmt,
    *,
    func_nodes: dict[str, ast.AST],
    func_dumps: dict[str, str],
    func_refs: dict[str, set[str]],
    static_func_nodes: dict[str, ast.AST],
    static_func_dumps: dict[str, str],
    static_func_refs: dict[str, set[str]],
    static_projected: set[str],
    import_aliases: dict[str, dict[str, set[str]]],
    other_nodes: list[ast.stmt],
    src_lines: list[str] | None,
    lazy: bool,
) -> None:
    """Index a non-function top-level helper statement (`ClassDef`, binding, `ImportFrom`, `Import`, or `other_nodes`)."""
    if isinstance(stmt, ast.ClassDef):
        if _freshness_classdef_is_narrowable(stmt) and stmt.name not in func_nodes and stmt.name not in func_dumps:
            func_nodes[stmt.name] = static_func_nodes[stmt.name] = stmt
            c_refs = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
            func_refs[stmt.name] = static_func_refs[stmt.name] = c_refs
            static_projected.add(stmt.name)
            if not lazy:
                func_dumps[stmt.name] = static_func_dumps[stmt.name] = _freshness_dump_node_content_cached(
                    stmt, src_lines, include_attributes=False
                )
            return
        other_nodes.append(stmt)
        return
    bindings = _freshness_simple_binding(stmt)
    if bindings is not None:
        if len(bindings) == 1:
            target_name, value_expr = bindings[0]
            if target_name in func_nodes or target_name in func_dumps:
                other_nodes.append(stmt)
                return
            func_nodes[target_name] = static_func_nodes[target_name] = stmt
            b_refs = {n.id for n in ast.walk(value_expr) if isinstance(n, ast.Name)}
            func_refs[target_name] = static_func_refs[target_name] = b_refs
            static_projected.add(target_name)
            if not lazy:
                func_dumps[target_name] = static_func_dumps[target_name] = _freshness_dump_node_content_cached(
                    stmt, src_lines, include_attributes=False
                )
            return
        if any(name in func_nodes or name in func_dumps for name, _ in bindings):
            other_nodes.append(stmt)
            return
        for target_name, val_expr in bindings:
            sig = f"TupleConst({target_name!r},{_freshness_ast_dump_cached(val_expr, include_attributes=False)})"
            func_dumps[target_name] = static_func_dumps[target_name] = sig
            func_refs[target_name] = static_func_refs[target_name] = set()
            static_projected.add(target_name)
        return
    if isinstance(stmt, ast.ImportFrom) and stmt.module:
        if (stem := _freshness_module_stem_from_import(stmt.module)) is not None:
            amap = import_aliases.setdefault(stem, {})
            for alias in stmt.names:
                if alias.name == "*":
                    amap["*"] = {"*"}
                else:
                    amap.setdefault(alias.name, set()).add(alias.asname or alias.name)
        local_names = [a.asname or a.name for a in stmt.names]
        if (
            stmt.module != "__future__" and stmt.names and len(set(local_names)) == len(local_names)
            and all(a.name != "*" and (a.asname or a.name) not in func_nodes and (a.asname or a.name) not in func_dumps for a in stmt.names)
        ):
            for alias, local_name in zip(stmt.names, local_names):
                imp_sig = f"ImportFrom({stmt.level},{stmt.module!r},{alias.name!r},{local_name!r})"
                func_dumps[local_name] = static_func_dumps[local_name] = imp_sig
                func_refs[local_name] = static_func_refs[local_name] = set()
                static_projected.add(local_name)
            return
    if isinstance(stmt, ast.Import):
        for alias in stmt.names:
            if (stem := _freshness_module_stem_from_import(alias.name)) is not None:
                import_aliases.setdefault(stem, {})["*"] = {"*"}
        local_names = [a.asname or a.name.split(".", 1)[0] for a in stmt.names]
        if (
            stmt.names and len(set(local_names)) == len(local_names)
            and all(ln not in func_nodes and ln not in func_dumps for ln in local_names)
        ):
            for alias, local_name in zip(stmt.names, local_names):
                imp_sig = f"Import({alias.name!r},{local_name!r})"
                func_dumps[local_name] = static_func_dumps[local_name] = imp_sig
                func_refs[local_name] = static_func_refs[local_name] = set()
                static_projected.add(local_name)
            return
    other_nodes.append(stmt)


def _freshness_index_helper_module(tree: ast.AST, *, src_text: str | None = None, lazy: bool = False) -> dict:
    """Index a helper/component module AST into full symbol nodes/dumps/refs alongside static-still AST projections,
    per-module `import_aliases`, and `other_dump` (with lazy single-pass static projection when `lazy=True`)."""
    src_lines = src_text.splitlines() if src_text is not None else None
    body = getattr(tree, "body", ())
    mod_globals: set[str] = set()
    has_star_import = False
    for stmt in body:
        if isinstance(stmt, ast.ImportFrom) and any(a.name == "*" for a in stmt.names):
            has_star_import = True
        elif isinstance(stmt, ast.Assign):
            for t in stmt.targets:
                if isinstance(t, ast.Name):
                    mod_globals.add(t.id)
                elif isinstance(t, (ast.Tuple, ast.List)):
                    mod_globals.update(el.id for el in t.elts if isinstance(el, ast.Name))
        elif isinstance(stmt, ast.AnnAssign) and isinstance(stmt.target, ast.Name):
            mod_globals.add(stmt.target.id)
    func_nodes: dict[str, ast.AST] = {}
    func_dumps: dict[str, str] = {}
    func_refs: dict[str, set[str]] = {}
    static_func_nodes: dict[str, ast.AST] = {}
    static_func_dumps: dict[str, str] = {}
    static_func_refs: dict[str, set[str]] = {}
    static_fail_closed: set[str] = set()
    static_projected: set[str] = set()
    import_aliases: dict[str, dict[str, set[str]]] = {}
    other_nodes: list[ast.stmt] = []
    for stmt in body:
        if isinstance(stmt, (ast.FunctionDef, ast.AsyncFunctionDef)):
            func_nodes[stmt.name] = stmt
            full_refs = {n.id for n in ast.walk(stmt) if isinstance(n, ast.Name)}
            func_refs[stmt.name] = full_refs
            if has_star_import:
                static_func_nodes[stmt.name] = stmt
                static_func_refs[stmt.name] = full_refs
                static_fail_closed.add(stmt.name)
                static_projected.add(stmt.name)
                if not lazy:
                    func_dumps[stmt.name] = static_func_dumps[stmt.name] = _freshness_dump_node_content_cached(
                        stmt, src_lines, include_attributes=False
                    )
            elif not lazy:
                proj_node, s_refs, failed_closed = _freshness_project_func_single_pass(
                    stmt, mod_globals=mod_globals, full_refs=full_refs, has_star_import=False,
                )
                static_func_nodes[stmt.name] = proj_node
                static_func_refs[stmt.name] = s_refs
                if failed_closed:
                    static_fail_closed.add(stmt.name)
                static_projected.add(stmt.name)
                full_dump = _freshness_dump_node_content_cached(stmt, src_lines, include_attributes=False)
                func_dumps[stmt.name] = full_dump
                static_func_dumps[stmt.name] = full_dump if proj_node is stmt else _freshness_ast_dump_cached(proj_node, include_attributes=False)
            continue
        _freshness_index_nonfunc_stmt(
            stmt, func_nodes=func_nodes, func_dumps=func_dumps, func_refs=func_refs,
            static_func_nodes=static_func_nodes, static_func_dumps=static_func_dumps,
            static_func_refs=static_func_refs, static_projected=static_projected,
            import_aliases=import_aliases, other_nodes=other_nodes, src_lines=src_lines, lazy=lazy,
        )
    other_dump = (
        None
        if lazy
        else "\n".join(_freshness_dump_node_content_cached(n, src_lines, include_attributes=False) for n in other_nodes)
    )
    return {
        "func_nodes": func_nodes, "func_dumps": func_dumps, "func_refs": func_refs,
        "static_func_nodes": static_func_nodes, "static_func_dumps": static_func_dumps,
        "static_func_refs": static_func_refs, "static_fail_closed": static_fail_closed,
        "has_star_import": has_star_import, "import_aliases": import_aliases,
        "shot_helpers_aliases": import_aliases.get("shot_helpers", {}),
        "other_nodes": other_nodes, "other_dump": other_dump, "src_lines": src_lines,
        "mod_globals": mod_globals, "_static_projected": static_projected,
    }


def _freshness_helper_other_equal(cur_helper: dict, hist_helper: dict) -> bool:
    """Compare non-symbol top-level statements between two helper indices, skipping `ast.dump` when source matches."""
    cur_lines, hist_lines = cur_helper.get("src_lines"), hist_helper.get("src_lines")
    c_nodes, h_nodes = cur_helper.get("other_nodes", ()), hist_helper.get("other_nodes", ())
    if cur_lines is not None and hist_lines is not None and len(c_nodes) == len(h_nodes):
        c_segs = [_freshness_node_source_segment(n, cur_lines) for n in c_nodes]
        h_segs = [_freshness_node_source_segment(n, hist_lines) for n in h_nodes]
        if c_segs == h_segs:
            return True
    if cur_helper["other_dump"] is None:
        cur_helper["other_dump"] = "\n".join(
            _freshness_dump_node_content_cached(n, cur_lines, include_attributes=False) for n in c_nodes
        )
    if hist_helper["other_dump"] is None:
        hist_helper["other_dump"] = "\n".join(
            _freshness_dump_node_content_cached(n, hist_lines, include_attributes=False) for n in h_nodes
        )
    return cur_helper["other_dump"] == hist_helper["other_dump"]


_IMPORT_FROM_COMP_RE = re.compile(r"^ImportFrom\(0,'components\.([a-zA-Z0-9_]+)','([a-zA-Z0-9_]+)','([a-zA-Z0-9_]+)'\)$")


def _freshness_resolve_reexported_node(
    imp_sig: str | None, *, root: Path | None, cur_ast_cache: dict[str, dict | None] | None,
) -> tuple[ast.AST | None, list[str] | None]:
    if not imp_sig or root is None or cur_ast_cache is None or not (m := _IMPORT_FROM_COMP_RE.match(imp_sig)):
        return None, None
    mod_path = root / "components" / f"{m.group(1)}.py"
    mod_idx = _freshness_load_cached_helper_index(mod_path, root=root, cur_ast_cache=cur_ast_cache) if mod_path.is_file() else None
    return (mod_idx.get("func_nodes", {}).get(m.group(2)), mod_idx.get("src_lines")) if mod_idx else (None, None)


def _freshness_helper_symbol_changed(
    fn: str,
    cur_helper: dict,
    hist_helper: dict,
    *,
    static_still: bool = False,
    root: Path | None = None,
    cur_ast_cache: dict[str, dict | None] | None = None,
) -> bool:
    """Return True if symbol `fn` differs between `cur_helper` and `hist_helper`, optionally comparing static-still projections."""
    c_nodes, h_nodes = cur_helper.get("func_nodes", {}), hist_helper.get("func_nodes", {})
    c_node, h_node = c_nodes.get(fn), h_nodes.get(fn)
    c_src_lines = cur_helper.get("src_lines")
    if c_node is None and h_node is not None:
        re_node, re_lines = _freshness_resolve_reexported_node(
            cur_helper["func_dumps"].get(fn), root=root, cur_ast_cache=cur_ast_cache
        )
        if re_node is not None:
            c_node, c_src_lines = re_node, re_lines
    if (c_node is None) != (h_node is None):
        return True
    if c_node is None and h_node is None:
        return cur_helper["func_dumps"].get(fn) != hist_helper["func_dumps"].get(fn)
    c_seg = _freshness_node_source_segment(c_node, c_src_lines)
    h_seg = _freshness_node_source_segment(h_node, hist_helper.get("src_lines"))
    if c_seg is not None and c_seg == h_seg:
        return False
    if static_still and not cur_helper.get("has_star_import") and not hist_helper.get("has_star_import"):
        _freshness_materialize_static_func(cur_helper, fn)
        _freshness_materialize_static_func(hist_helper, fn)
    use_static = (
        static_still
        and not cur_helper.get("has_star_import")
        and not hist_helper.get("has_star_import")
        and fn not in cur_helper.get("static_fail_closed", ())
        and fn not in hist_helper.get("static_fail_closed", ())
        and "static_func_nodes" in cur_helper
        and "static_func_nodes" in hist_helper
    )
    if use_static:
        c_sdumps, h_sdumps = cur_helper["static_func_dumps"], hist_helper["static_func_dumps"]
        c_snode, h_snode = cur_helper["static_func_nodes"].get(fn), hist_helper["static_func_nodes"].get(fn)
        if fn not in c_sdumps and c_snode is not None:
            c_sdumps[fn] = (
                _freshness_dump_node_content_cached(c_snode, cur_helper.get("src_lines"), include_attributes=False)
                if c_snode is c_node
                else _freshness_ast_dump_cached(c_snode, include_attributes=False)
            )
        if fn not in h_sdumps and h_snode is not None:
            h_sdumps[fn] = (
                _freshness_dump_node_content_cached(h_snode, hist_helper.get("src_lines"), include_attributes=False)
                if h_snode is h_node
                else _freshness_ast_dump_cached(h_snode, include_attributes=False)
            )
        return c_sdumps.get(fn) != h_sdumps.get(fn)
    c_dumps, h_dumps = cur_helper["func_dumps"], hist_helper["func_dumps"]
    if fn not in c_dumps:
        c_dumps[fn] = _freshness_dump_node_content_cached(c_node, cur_helper.get("src_lines"), include_attributes=False)
    if fn not in h_dumps:
        h_dumps[fn] = _freshness_dump_node_content_cached(h_node, hist_helper.get("src_lines"), include_attributes=False)
    return c_dumps.get(fn) != h_dumps.get(fn)


def _freshness_load_chapter_refs(own_rel: str, own_path: Path, cur_ast_cache: dict[str, dict | None]) -> dict | None:
    """Parse and cache the unified chapter AST index once per chapter file."""
    if own_rel not in cur_ast_cache:
        try:
            ch_tree, src_text = _parse_ast_and_source_cached(own_path, filename=own_rel)
            cur_ast_cache[own_rel] = _freshness_index_chapter_tree(ch_tree, src_text=src_text)
        except (OSError, SyntaxError):
            cur_ast_cache[own_rel] = None
    return cur_ast_cache[own_rel]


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
            tree, src_text = _parse_ast_and_source_cached(helper_path, filename=rel)
            cur_ast_cache[key] = _freshness_index_helper_module(tree, src_text=src_text, lazy=True)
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
                tainted_sh_fns = _freshness_expand_tainted_lazy(
                    sh_seed, (sh_idx,), use_static=not sh_idx.get("has_star_import"),
                )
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
            tainted_ep_helpers = _freshness_expand_tainted_lazy(
                ep_seed, (ep_helper_idx,), use_static=not ep_helper_idx.get("has_star_import"),
            )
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


def _freshness_mtime_visual_dep_unused_by_shot(
    dep_rel: str,
    own_rel: str,
    own_path: Path,
    shot_name: str,
    *,
    root: Path,
    cur_ast_cache: dict[str, dict | None],
) -> bool:
    """In mtime mode, return True if a visual component module is not imported/referenced by `shot_name`."""
    if Path(dep_rel).name not in _VISUAL_COMPONENT_FILES:
        return False
    ch_refs = _freshness_load_chapter_refs(own_rel, own_path, cur_ast_cache)
    if ch_refs is None:
        return False
    mod_stem = Path(dep_rel).stem
    all_symbols: set[str] = set()
    cur_key = f"helper::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            cur_ast_cache[cur_key] = _freshness_index_helper_module(_parse_ast_cached(root / dep_rel, filename=dep_rel))
        except (OSError, SyntaxError):
            cur_ast_cache[cur_key] = None
    cur_helper = cur_ast_cache[cur_key]
    if cur_helper is not None:
        all_symbols.update(cur_helper["func_dumps"])
    all_symbols.update(ch_refs["module_aliases"].get(mod_stem, {}).keys())
    for helper_path in (root / "components" / "shot_helpers.py", own_path.parent / "_helpers.py"):
        if helper_path.is_file():
            h_idx = _freshness_load_cached_helper_index(helper_path, root=root, cur_ast_cache=cur_ast_cache)
            if h_idx is None:
                return False
            all_symbols.update(h_idx["import_aliases"].get(mod_stem, {}).keys())
    all_symbols.discard("*")
    local_changed = _freshness_tainted_chapter_locals(
        dep_rel=dep_rel,
        changed_fns=all_symbols,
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


def _freshness_helper_dep_unused_by_shot(
    dep_rel: str, own_rel: str | None, own_path: Path | None, clip_rel: str, shot_name: str, *,
    root: Path, use_git: bool, dirty_paths: set[str], clip_sha_cache: dict[str, str | None],
    cur_ast_cache: dict[str, dict | None], hist_ast_cache: dict[tuple[str, str], dict | None],
    hist_blob_cache: dict[tuple[str, str], str | None] | None = None,
) -> bool:
    """Return True if `chapters/_helpers.py` or a strict `components/*.py` module only changed static-unreachable or unused symbols."""
    if own_rel is None or own_path is None or not _freshness_is_narrowable_helper_dep(dep_rel):
        return False
    if not use_git:
        return _freshness_mtime_visual_dep_unused_by_shot(dep_rel, own_rel, own_path, shot_name, root=root, cur_ast_cache=cur_ast_cache)
    if clip_rel in dirty_paths:
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False

    cur_key = f"helper::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            tree, src_text = _parse_ast_and_source_cached(root / dep_rel, filename=dep_rel)
            cur_ast_cache[cur_key] = _freshness_index_helper_module(tree, src_text=src_text, lazy=True)
        except (OSError, SyntaxError):
            cur_ast_cache[cur_key] = None
    cur_helper = cur_ast_cache[cur_key]
    if cur_helper is None:
        return False

    hist_text = _freshness_read_hist_blob(clip_sha, dep_rel, root=root, hist_blob_cache=hist_blob_cache)
    if hist_text is None:
        return False
    hist_hash = hashlib.sha256(hist_text.encode("utf-8")).hexdigest()
    hkey = ("blob_idx", hist_hash)
    if hkey not in hist_ast_cache:
        try:
            hist_ast_cache[hkey] = _freshness_index_helper_module(ast.parse(hist_text), src_text=hist_text, lazy=True)
        except Exception:
            hist_ast_cache[hkey] = None
    hist_helper = hist_ast_cache[hkey]
    if hist_helper is None or not _freshness_helper_other_equal(cur_helper, hist_helper):
        return False

    cf_key = (f"changed_fns::{dep_rel}", hist_hash)
    if cf_key not in hist_ast_cache:
        use_static = not (cur_helper.get("has_star_import") or hist_helper.get("has_star_import"))
        all_fn_names = set(cur_helper["func_refs"]) | set(hist_helper["func_refs"])
        direct_changed = {
            fn for fn in all_fn_names
            if _freshness_helper_symbol_changed(
                fn, cur_helper, hist_helper, static_still=use_static, root=root, cur_ast_cache=cur_ast_cache
            )
        }
        if not direct_changed:
            hist_ast_cache[cf_key] = frozenset()
        else:
            hist_ast_cache[cf_key] = frozenset(
                _freshness_expand_tainted_lazy(direct_changed, (cur_helper, hist_helper), use_static=use_static)
            )
    changed_fns = hist_ast_cache[cf_key]
    if not changed_fns:
        return True

    ch_refs = _freshness_load_chapter_refs(own_rel, own_path, cur_ast_cache)
    if ch_refs is None:
        return False
    tainted_key = ("tainted", changed_fns, dep_rel, own_rel)
    if tainted_key not in cur_ast_cache:
        local_changed = _freshness_tainted_chapter_locals(
            dep_rel=dep_rel, changed_fns=changed_fns, own_path=own_path,
            root=root, ch_refs=ch_refs, cur_ast_cache=cur_ast_cache,
        )
        cur_ast_cache[tainted_key] = (
            None if local_changed is None else (frozenset() if not local_changed else frozenset(_freshness_expand_tainted(local_changed, ch_refs["mod_helper_names"])))
        )
    tainted = cur_ast_cache[tainted_key]
    if tainted is None:
        return False
    if not tainted:
        return True
    shot_refs = ch_refs["class_names"].get(shot_name)
    return False if shot_refs is None else not bool(shot_refs & tainted)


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
                    dump = _freshness_ast_dump_cached(stmt.value, include_attributes=False)
                    field_dumps[stmt.target.id] = dump
                    const_dumps[f"EPISODE_FACTS.{stmt.target.id}"] = dump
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
            cur_ast_cache[cur_key] = _freshness_index_episode_facts_constants(_parse_ast_cached(root / dep_rel, filename=dep_rel))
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

    own_key = f"facts_shot_refs::{own_rel}"
    if own_key not in cur_ast_cache:
        try:
            tree = _parse_ast_cached(own_path, filename=own_rel)
            def _collect_refs(root_node: ast.AST) -> tuple[set[str], bool]:
                refs: set[str] = set()
                bare_ef = False
                attr_ef_nodes: set[int] = set()
                for n in ast.walk(root_node):
                    if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "EPISODE_FACTS":
                        refs.add(f"EPISODE_FACTS.{n.attr}")
                        attr_ef_nodes.add(id(n.value))
                for n in ast.walk(root_node):
                    if isinstance(n, ast.Name):
                        if n.id == "EPISODE_FACTS":
                            if id(n) not in attr_ef_nodes:
                                bare_ef = True
                        else:
                            refs.add(n.id)
                return refs, bare_ef

            refs_by_cls: dict[str, set[str]] = {}
            bare_by_cls: dict[str, bool] = {}
            mod_refs: set[str] = set()
            mod_bare = False
            for node in tree.body:
                if isinstance(node, ast.ClassDef):
                    c_refs, c_bare = _collect_refs(node)
                    refs_by_cls[node.name] = c_refs
                    bare_by_cls[node.name] = c_bare
                elif not isinstance(node, (ast.Import, ast.ImportFrom)):
                    m_refs, m_bare = _collect_refs(node)
                    mod_refs.update(m_refs)
                    mod_bare = mod_bare or m_bare
            cur_ast_cache[own_key] = {"classes": refs_by_cls, "bare": bare_by_cls, "module": mod_refs, "mod_bare": mod_bare}
        except (OSError, SyntaxError):
            cur_ast_cache[own_key] = None
    own_idx = cur_ast_cache[own_key]
    if own_idx is None or shot_name not in own_idx["classes"]:
        return False
    if own_idx["bare"].get(shot_name) or own_idx["mod_bare"]:
        return False
    shot_refs = own_idx["classes"][shot_name] | own_idx["module"]
    return not bool(changed & shot_refs)


_NON_VISUAL_EPISODE_CONFIG_SYMBOLS: frozenset[str] = frozenset({
    "LOCALIZED_SOURCES_EN",
    "LOCALIZED_DESCRIPTION_EN",
    "LOCALIZED_HASHTAGS_EN",
    "LOCALIZED_TITLE_EN",
    "BANNED_CAPTION_CLAIM_PATTERNS",
    "BILINGUAL_ENTITY_ANCHORS",
    "WAVE9_REQUIRED_AR_PHRASES",
    "FIXED_FUTURE_PROMISE_PATTERNS",
    "CANONICAL_AR_SCRIPT_REPLACEMENTS",
    "EPISODE_SLUG",
    "EPISODE_ID",
    "SOURCE_LANGUAGE",
    "TARGET_LANGUAGE",
    "CANONICAL_SCRIPT_FILENAME",
    "DEFAULT_OUTPUT_STEM",
    "CHANNEL_HANDLE",
    "CHANNEL_NAME",
    "CHAPTER_TITLES_EN",
})

_PORTRAIT_HELPER_CALL_NAMES: frozenset[str] = frozenset({
    "PORTRAIT_REGISTRY",
    "framed_portrait",
    "framed_portrait_clean",
    "portrait_card",
    "dual_portrait",
    "resolve_portrait_path",
    "load_portrait_registry",
})


def _freshness_index_episode_config_symbols(tree: ast.Module) -> dict[str, str]:
    """Index top-level symbol assignments in `episode_config.py` to normalized AST dumps."""
    sym_dumps: dict[str, str] = {}
    for node in tree.body:
        if isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name) and node.value is not None:
            name = node.target.id
            if name != "__all__" and not name.startswith("_"):
                sym_dumps[name] = _freshness_ast_dump_cached(node.value, include_attributes=False)
        elif isinstance(node, ast.Assign):
            for tgt in node.targets:
                if isinstance(tgt, ast.Name) and tgt.id != "__all__" and not tgt.id.startswith("_"):
                    sym_dumps[tgt.id] = _freshness_ast_dump_cached(node.value, include_attributes=False)
    return sym_dumps


def _freshness_episode_config_dep_unused_by_shot(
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
    """Return True if `episode_config.py` only changed non-visual metadata or symbols unused by `shot_name`."""
    if not (dep_rel == "episode_config.py" or dep_rel.endswith("/episode_config.py")):
        return False
    if not use_git or clip_rel in dirty_paths or own_rel is None or own_path is None:
        return False
    clip_sha = _freshness_get_clip_sha(clip_rel, root=root, clip_sha_cache=clip_sha_cache)
    if not clip_sha:
        return False

    cur_key = f"ep_cfg::{dep_rel}"
    if cur_key not in cur_ast_cache:
        try:
            cur_ast_cache[cur_key] = _freshness_index_episode_config_symbols(_parse_ast_cached(root / dep_rel, filename=dep_rel))
        except (OSError, SyntaxError):
            cur_ast_cache[cur_key] = None
    cur_syms = cur_ast_cache[cur_key]
    if cur_syms is None:
        return False

    hkey = (clip_sha, cur_key)
    if hkey not in hist_ast_cache:
        hist_text = _freshness_read_hist_blob(clip_sha, dep_rel, root=root, hist_blob_cache=hist_blob_cache)
        try:
            hist_ast_cache[hkey] = (
                _freshness_index_episode_config_symbols(ast.parse(hist_text))
                if hist_text is not None
                else None
            )
        except Exception:
            hist_ast_cache[hkey] = None
    hist_syms = hist_ast_cache[hkey]
    if hist_syms is None:
        return False

    changed = {
        k for k in (set(cur_syms) | set(hist_syms))
        if cur_syms.get(k) != hist_syms.get(k) and k not in _NON_VISUAL_EPISODE_CONFIG_SYMBOLS
    }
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
    if "episode_config" in shot_refs:
        return False
    if "PORTRAIT_REGISTRY" in changed and (shot_refs & _PORTRAIT_HELPER_CALL_NAMES or shot_name in _OFFICIAL_PORTRAIT_SHOT_BOXES):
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
            cur_ast_cache[cur_key] = _freshness_index_manifest_by_shot((root / dep_rel).read_text(encoding="utf-8"))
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
    """Collect effective git/mtime timestamps for chapter files, strict global dependencies, and advisory components."""
    clips_dir, chapters_dir, comp_dir = ep_dir / "clips", ep_dir / "chapters", root / "components"
    assets_dir = root / "assets"
    brand_dir, emblems_dir, people_dir = assets_dir / "brand", assets_dir / "emblems", assets_dir / "people"
    products_dir, fonts_dir, icons_dir = assets_dir / "products", assets_dir / "fonts", assets_dir / "icons"
    media_manifest = assets_dir / "media_manifest.json"
    chapter_helpers, episode_config, episode_facts = chapters_dir / "_helpers.py", ep_dir / "episode_config.py", ep_dir / "episode_facts.py"

    chapter_files = sorted(chapters_dir.glob("shots*.py")) if chapters_dir.is_dir() else []
    chapter_map = {
        m.group(1).zfill(2): cf
        for cf in chapter_files
        if (m := _CHAPTER_FILE_NUM_RE.match(cf.name)) is not None
    }
    all_comp_files = sorted(comp_dir.glob("*.py")) if comp_dir.is_dir() else []
    strict_comp_files = [
        cf for cf in all_comp_files
        if cf.name not in _NON_RENDER_COMPONENT_FILES and cf.name not in _ADVISORY_COMPONENT_FILES
    ]
    advisory_comp_files = [cf for cf in all_comp_files if cf.name in _ADVISORY_COMPONENT_FILES]
    strict_global_files = [
        *strict_comp_files,
        *_freshness_collect_strict_asset_files(brand_dir, emblems_dir, people_dir, products_dir, fonts_dir),
        *(d for d in (media_manifest, chapter_helpers, episode_config, episode_facts) if d.is_file()),
    ]

    git_targets = [
        clips_dir, chapters_dir, comp_dir, brand_dir, emblems_dir, people_dir,
        products_dir, fonts_dir, icons_dir, media_manifest, episode_config, episode_facts,
    ]
    git_batch = _git_batch_commit_timestamps(git_targets, root)
    git_ts_map = git_batch[0] if git_batch is not None else None
    git_sha_map = git_batch[1] if git_batch is not None else {}
    use_git = git_ts_map is not None and any(rel_posix(p) in git_ts_map for p in pngs)
    dirty_paths = _git_dirty_rel_paths(git_targets, root) if use_git else set()

    def _effective_ts(p: Path) -> tuple[float | None, bool]:
        rel = rel_posix(p)
        if use_git and rel not in dirty_paths and git_ts_map is not None and (gts := git_ts_map.get(rel)) is not None:
            return float(gts), True
        try:
            return float(p.stat().st_mtime), False
        except OSError:
            return None, False

    strict_deps_ts: list[tuple[str, float, bool]] = []
    seen_strict_rels: set[str] = set()
    newest_comp: tuple[str, float, bool] | None = None
    strict_comp_set = set(strict_comp_files)
    for df in strict_global_files:
        drel = rel_posix(df)
        if drel in seen_strict_rels:
            continue
        seen_strict_rels.add(drel)
        dts, d_from_git = _effective_ts(df)
        if dts is None:
            continue
        entry = (drel, dts, d_from_git)
        strict_deps_ts.append(entry)
        if df in strict_comp_set and (newest_comp is None or dts > newest_comp[1]):
            newest_comp = entry

    newest_icon = _freshness_collect_icons_newest_ts(
        icons_dir, root, use_git=use_git, git_ts_map=git_ts_map, dirty_paths=dirty_paths, rel_posix=rel_posix,
    )
    if newest_icon is not None:
        strict_deps_ts.append(newest_icon)

    advisory_comp_ts = [(rel_posix(cf), cts, fg) for cf in advisory_comp_files if (res := _effective_ts(cf))[0] is not None for cts, fg in (res,)]
    chapter_ts_cache = {k: (rel_posix(cf), cts, fg) for k, cf in chapter_map.items() if (res := _effective_ts(cf))[0] is not None for cts, fg in (res,)}
    chapter_entries = [(rel_posix(cf), cts, fg) for cf in chapter_files if (res := _effective_ts(cf))[0] is not None for cts, fg in (res,)]
    newest_any_chapter = max(chapter_entries, key=lambda e: e[1], default=None)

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
    png_rel = rel_posix(png)
    dep_ctx = dict(
        root=root, use_git=deps["use_git"], dirty_paths=deps["dirty_paths"],
        clip_sha_cache=clip_sha_cache, cur_ast_cache=cur_ast_cache,
        hist_ast_cache=hist_ast_cache, hist_blob_cache=hist_blob_cache,
    )

    reasons: list[str] = []
    owning = deps["chapter_ts_cache"].get(ch_key) if ch_key is not None else deps["newest_any_chapter"]
    own_path = deps["chapter_map"].get(ch_key) if ch_key is not None else None
    if owning is not None:
        own_rel, own_ts, own_git = owning
        delta = own_ts - clip_ts
        if delta > slack and not (
            own_path is not None and _freshness_shot_class_unchanged(own_rel, own_path, png_rel, shot_name, **dep_ctx)
        ):
            reasons.append(f"{own_rel} {'git commit' if own_git else 'mtime'} is newer than {png.name} by {int(delta)}s")

    strict_deps_ts = deps.get("strict_deps_ts")
    if strict_deps_ts is None:
        newest_comp = deps.get("newest_comp")
        strict_deps_ts = [newest_comp] if newest_comp is not None else []
    own_rel_for_dep = owning[0] if owning is not None else None
    for dep_rel, dep_ts, dep_git in strict_deps_ts:
        delta = dep_ts - clip_ts
        if delta > slack:
            if (
                _freshness_helper_dep_unused_by_shot(dep_rel, own_rel_for_dep, own_path, png_rel, shot_name, **dep_ctx)
                or _freshness_facts_dep_unused_by_shot(dep_rel, own_rel_for_dep, own_path, png_rel, shot_name, **dep_ctx)
                or _freshness_episode_config_dep_unused_by_shot(dep_rel, own_rel_for_dep, own_path, png_rel, shot_name, **dep_ctx)
                or _freshness_manifest_dep_unchanged_for_shot(dep_rel, png_rel, shot_name, **dep_ctx)
            ):
                continue
            reasons.append(f"{dep_rel} {'git commit' if dep_git else 'mtime'} is newer than {png.name} by {int(delta)}s")

    if check_palette_ref is not None or check_palette_dict is not None:
        pal = None
        if precomputed_logo_palettes is not None and png.name in precomputed_logo_palettes:
            cached_val = precomputed_logo_palettes[png.name]
            if isinstance(cached_val, Exception):
                reasons.append(f"{png.name}: failed to decode PNG for logo palette check ({type(cached_val).__name__}: {cached_val})")
            else:
                pal = cached_val
        else:
            try:
                with safe_open_image(png, apply_exif_transpose=False) as clip_im:
                    pal = _evaluate_top_left_logo_palette(
                        clip_im,
                        logo_reference_path=None if check_palette_dict is not None else check_palette_ref,
                        logo_reference_palette=check_palette_dict,
                    )
            except Exception as exc:
                reasons.append(f"{png.name}: failed to decode PNG for logo palette check ({type(exc).__name__}: {exc})")
        if pal is not None and not pal["ok"]:
            reasons.append(f"top-left logo palette drift vs assets/brand/logo_nobg.png ({'; '.join(pal['reasons'])})")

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
                if (
                    dep_rel == "assets/media_manifest.json"
                    or dep_rel == "episode_facts.py"
                    or dep_rel.endswith("/episode_facts.py")
                    or dep_rel == "episode_config.py"
                    or dep_rel.endswith("/episode_config.py")
                ):
                    needed_hist_specs.append((clip_sha, dep_rel))
                elif (
                    own_rel_for_dep is not None
                    and own_path is not None
                    and _freshness_is_narrowable_helper_dep(dep_rel)
                ):
                    needed_hist_specs.append((clip_sha, dep_rel))

    hist_blob_cache = _git_batch_cat_file(needed_hist_specs, root) if needed_hist_specs else {}
    return clip_ts_map, hist_blob_cache


def _freshness_eval_one_logo_palette(
    png: Path,
    check_palette_ref: Path | None,
    check_palette_dict: dict | None,
) -> tuple[dict | None, Exception | None]:
    try:
        with safe_open_image(png, apply_exif_transpose=False) as clip_im:
            return (
                _evaluate_top_left_logo_palette(
                    clip_im,
                    logo_reference_path=None if check_palette_dict is not None else check_palette_ref,
                    logo_reference_palette=check_palette_dict,
                ),
                None,
            )
    except Exception as exc:
        return None, exc


def _freshness_lookup_cached_logo_palettes(
    pngs: list[Path],
    entries: dict[str, dict],
    visual_sig: str,
    pal_sig: str,
) -> tuple[dict[str, dict | Exception | None], list[tuple[Path, str, int, int]]]:
    """Partition `pngs` into disk-cache logo-palette hits and uncached misses."""
    resolved_palettes: dict[str, dict | Exception | None] = {}
    misses: list[tuple[Path, str, int, int]] = []
    for p in pngs:
        try:
            st = p.stat()
            rpath, size_b, mtime_ns = p.resolve().as_posix(), int(st.st_size), int(st.st_mtime_ns)
        except OSError:
            misses.append((p, "", -1, -1))
            continue
        vis_cached = entries.get(f"{rpath}|{visual_sig}")
        if (
            isinstance(vis_cached, dict)
            and vis_cached.get("size") == size_b
            and vis_cached.get("mtime_ns") == mtime_ns
            and isinstance(vis_cached.get("rec"), dict)
            and isinstance((vqc := vis_cached["rec"].get("visual_qc")), dict)
            and isinstance(vqc.get("logo_palette"), dict)
        ):
            resolved_palettes[p.name] = vqc["logo_palette"]
            continue
        pal_key = f"{rpath}|{pal_sig}"
        pal_cached = entries.get(pal_key)
        if (
            isinstance(pal_cached, dict)
            and pal_cached.get("size") == size_b
            and pal_cached.get("mtime_ns") == mtime_ns
            and isinstance(pal_cached.get("rec"), dict)
            and isinstance(pal_cached["rec"].get("logo_palette"), dict)
        ):
            resolved_palettes[p.name] = pal_cached["rec"]["logo_palette"]
            continue
        misses.append((p, pal_key, size_b, mtime_ns))
    return resolved_palettes, misses


def _freshness_resolve_logo_palettes(
    pngs: list[Path],
    *,
    root: Path,
    check_palette_ref: Path | None,
    check_palette_dict: dict | None,
    precomputed_logo_palettes: dict | None,
) -> dict[str, dict | Exception | None] | None:
    """Reuse `build/qc_clip_visual_cache.json` for standalone `check_clip_freshness` and evaluate misses in parallel."""
    if precomputed_logo_palettes is not None:
        return precomputed_logo_palettes
    if check_palette_ref is None and check_palette_dict is None:
        return None
    disk_cache_path = root / "build" / "qc_clip_visual_cache.json"
    entries = _load_clip_qc_disk_cache(disk_cache_path)
    visual_sig = _clip_qc_options_signature(
        expected_size=EXPECTED_PREVIEW_SIZE, check_flat_background=True, include_visual_qc=True,
        check_cicp=True, check_srgb_fallback=True, check_logo_palette=True,
        logo_reference_path=None, logo_reference_palette=check_palette_dict,
    )
    pal_sig = _clip_qc_options_signature(
        expected_size=(0, 0), check_flat_background=False, include_visual_qc=False,
        check_cicp=False, check_srgb_fallback=False, check_logo_palette=True,
        logo_reference_path=None if check_palette_dict is not None else check_palette_ref,
        logo_reference_palette=check_palette_dict,
    )
    resolved_palettes, misses = _freshness_lookup_cached_logo_palettes(pngs, entries, visual_sig, pal_sig)
    if not misses:
        return resolved_palettes

    workers = max(1, min(8, os.cpu_count() or THUMBNAIL_PNG_WORKERS, len(misses)))
    dirty = False

    def _record(p: Path, key: str, size_b: int, mtime_ns: int, pal: dict | None, exc: Exception | None) -> None:
        nonlocal dirty
        resolved_palettes[p.name] = exc if exc is not None else pal
        if exc is None and isinstance(pal, dict) and key and size_b >= 0:
            entries[key] = {"size": size_b, "mtime_ns": mtime_ns, "rec": {"logo_palette": pal}}
            dirty = True

    if workers == 1:
        for p, key, size_b, mtime_ns in misses:
            pal, exc = _freshness_eval_one_logo_palette(p, check_palette_ref, check_palette_dict)
            _record(p, key, size_b, mtime_ns, pal, exc)
    else:
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(_freshness_eval_one_logo_palette, p, check_palette_ref, check_palette_dict): (p, key, size_b, mtime_ns)
                for p, key, size_b, mtime_ns in misses
            }
            for fut, (p, key, size_b, mtime_ns) in futs.items():
                pal, exc = fut.result()
                _record(p, key, size_b, mtime_ns, pal, exc)

    if dirty:
        _save_clip_qc_disk_cache(disk_cache_path, entries)
    return resolved_palettes


def check_clip_freshness(
    episode_dir=None, *, repo_root=REPO_ROOT, strict=True,
    mtime_slack_s=60.0, precomputed_logo_palettes=None,
):
    """Per-clip freshness gate comparing each rendered clip PNG against its owning chapter module and global components."""
    root = Path(repo_root)
    root_res = root.resolve()
    ep_dir = _resolve_ep_dir(episode_dir, root)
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
    eff_logo_palettes = _freshness_resolve_logo_palettes(
        pngs,
        root=root,
        check_palette_ref=check_palette_ref,
        check_palette_dict=check_palette_dict,
        precomputed_logo_palettes=precomputed_logo_palettes,
    )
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
            precomputed_logo_palettes=eff_logo_palettes, hist_blob_cache=hist_blob_cache,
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


def check_media_manifest_native_resolution(*args, **kwargs):
    """Delegate manifest native-resolution and provenance audit directly to ``pipeline.media_selector``."""
    return _media_selector_mod.audit_media_manifest_native_resolution(*args, **kwargs)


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
            probe = _common_run_subprocess([str(cand), "-c", "import pytest; import PIL"], check=False, timeout=10)
            if probe.returncode == 0:
                return [str(cand), "-m", "pytest"]
            if fallback_py_cmd is None:
                probe_pt = _common_run_subprocess([str(cand), "-m", "pytest", "--version"], check=False, timeout=10)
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


probe_wav_info = _probe_wav_stem_spec


def check_captions_readability(deliver_dir, *, shot_cuts=None):
    """Validate main 16:9 caption readability via `pipeline.captions.validate_file` + strict gap/CPS/VTT/parity checks."""
    cap_mod = _captions_mod
    d_dir = Path(deliver_dir)
    captions_dir = d_dir / "captions" if (d_dir / "captions").is_dir() else d_dir
    violations, files_checked = [], []
    _orphan_punct = "،.,؟?!؛:…\"'»«)]}"
    parity_tracks: dict[str, list[tuple[str, list[tuple[float, float, str]]]]] = {"ar": [], "en": []}

    timeline_duration_s: float | None = None
    seg_manifest_path = d_dir / "script_segments.json"
    if seg_manifest_path.is_file():
        try:
            raw_dur = read_json_file(seg_manifest_path).get("timeline_duration_s")
            if isinstance(raw_dur, (int, float)) and not isinstance(raw_dur, bool) and float(raw_dur) > 0.0:
                timeline_duration_s = float(raw_dur)
        except Exception:
            timeline_duration_s = None

    def _norm_cue_text(lines: list[str]) -> str:
        return "\n".join(_BIDI_CTRL_RE.sub("", ln).strip() for ln in lines)

    for fname, lang, is_vtt in (
        ("captions.ar.vtt", "ar", True), ("captions.en.vtt", "en", True),
        ("captions.ar.srt", "ar", False), ("captions.en.srt", "en", False),
    ):
        if not (fpath := captions_dir / fname).is_file():
            continue
        files_checked.append(fname)
        raw_text, prefix = fpath.read_text(encoding="utf-8"), f"{d_dir.name}/{fname}"
        if is_vtt and (vtt_errs := _validate_vtt_headers(raw_text, expected_language=lang)):
            violations.extend(f"{prefix}: {err}" for err in vtt_errs[:5])

        cues = [(float(c["start"]), float(c["end"]), list(c["lines"])) for c in _parse_subtitles_canonical(raw_text)]
        if not cues:
            violations.append(f"{prefix}: contains zero timed cues")
            continue

        parity_tracks[lang].append((fname, [(s, e, _norm_cue_text(lines)) for s, e, lines in cues]))
        max_chars = MAX_EN_CAPTION_CHARS_PER_LINE if lang == "en" else MAX_CAPTION_CHARS_PER_LINE
        max_cps = MAX_EN_CAPTION_CPS if lang == "en" else MAX_CAPTION_CPS
        prev_end = -1.0
        for ci, (start_s, end_s, lines) in enumerate(cues, start=1):
            dur, cpref = end_s - start_s, f"{prefix} cue {ci}"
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
            if dur > 0:
                if dur < MIN_CAPTION_DUR_S - 1e-3:
                    violations.append(f"{cpref}: duration {dur:.3f}s < min {MIN_CAPTION_DUR_S:.3f}s")
                if dur > MAX_CAPTION_DUR_S + 1e-3:
                    violations.append(f"{cpref}: duration {dur:.3f}s > max {MAX_CAPTION_DUR_S:.3f}s")
                if (cps := sum(len(vln) for vln in visible_lines) / dur) > max_cps + 0.05:
                    violations.append(f"{cpref}: reading speed {cps:.1f} CPS > max {max_cps:.1f}")
            if timeline_duration_s is not None and end_s > timeline_duration_s + 1e-3:
                violations.append(
                    f"{cpref}: end {end_s:.3f}s exceeds episode timeline {timeline_duration_s:.3f}s"
                )

        _val_cues, val_problems = cap_mod.validate_file(
            fpath, max_cpl=max_chars, max_cps=max_cps, min_dur=MIN_CAPTION_DUR_S,
            max_dur=MAX_CAPTION_DUR_S, gap=MIN_CAPTION_GAP_S,
            require_rtl_marks=(lang == "ar"), check_line_end=(lang == "ar"), shot_cuts=shot_cuts,
            max_total_s=timeline_duration_s,
        )
        for cue_idx, msg in val_problems:
            if not any(f"{prefix} cue {cue_idx}:" in existing and msg in existing for existing in violations):
                violations.append(f"{prefix} cue {cue_idx}: validate_file: {msg}")

    for ttml_name, ttml_lang, ttml_dir, req_rtl in (("captions.ar.ttml", "ar", "rtl", True), ("captions.en.ttml", "en", "ltr", False)):
        if (ttml_path := captions_dir / ttml_name).is_file():
            files_checked.append(ttml_name)
            ttml_rep = cap_mod.validate_ttml_xml(ttml_path, require_rtl_marks=req_rtl, expected_language=ttml_lang, expected_direction=ttml_dir)
            violations.extend(f"{d_dir.name}/{ttml_name}: {msg}" for msg in (ttml_rep.get("violations") or []))
            ttml_cues, ttml_val_problems = cap_mod.validate_file(
                ttml_path, max_cpl=MAX_EN_CAPTION_CHARS_PER_LINE if ttml_lang == "en" else MAX_CAPTION_CHARS_PER_LINE,
                max_cps=MAX_EN_CAPTION_CPS if ttml_lang == "en" else MAX_CAPTION_CPS,
                min_dur=MIN_CAPTION_DUR_S, max_dur=MAX_CAPTION_DUR_S, gap=MIN_CAPTION_GAP_S,
                require_rtl_marks=req_rtl, check_line_end=(ttml_lang == "ar"), shot_cuts=shot_cuts,
                max_total_s=timeline_duration_s,
            )
            if ttml_cues:
                parity_tracks[ttml_lang].append(
                    (ttml_name, [(float(c["start"]), float(c["end"]), _norm_cue_text(list(c["lines"]))) for c in ttml_cues])
                )
            ttml_prefix = f"{d_dir.name}/{ttml_name}"
            for cue_idx, msg in ttml_val_problems:
                if not any(ttml_prefix in existing and msg in existing for existing in violations):
                    violations.append(f"{ttml_prefix} cue {cue_idx}: validate_file: {msg}")

    # Cross-format SRT / WebVTT / TTML parity per language (exact cue count, timestamps within 5ms, normalized text)
    for _lang, tracks in parity_tracks.items():
        if len(tracks) < 2:
            continue
        ref_name, ref_cues = tracks[0]
        for cmp_name, cmp_cues in tracks[1:]:
            if len(cmp_cues) != len(ref_cues):
                violations.append(
                    f"{d_dir.name}/{cmp_name}: cross-format parity cue count mismatch vs {ref_name} "
                    f"({len(cmp_cues)} != {len(ref_cues)})"
                )
                continue
            for idx, ((rs, re_, rt), (cs, ce, ct)) in enumerate(zip(ref_cues, cmp_cues), start=1):
                if abs(rs - cs) > 0.005 or abs(re_ - ce) > 0.005:
                    violations.append(
                        f"{d_dir.name}/{cmp_name} cue {idx}: cross-format timestamp drift vs {ref_name} "
                        f"({cs:.3f}..{ce:.3f}s != {rs:.3f}..{re_:.3f}s)"
                    )
                    break
                if rt != ct:
                    violations.append(
                        f"{d_dir.name}/{cmp_name} cue {idx}: cross-format normalized text mismatch vs {ref_name}"
                    )
                    break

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

        info = {"width": int(_w), "height": int(_h), "focal_std": float(_focal_std)}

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
                _im.crop((_rx0, 0, _w, _ry1)) .convert("L") .point(lambda p: 255 if p >= 245 else 0)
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
        cadence = read_json_file(cadence_path)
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
            violations.append(f"private_upload_8k60_checklist.initial_visibility={chk.get('initial_visibility')!r} != 'Private'")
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
            violations.append(f"youtube-8k60 export profile rate_control={yt8k.get('rate_control')!r} != 'constrained_vbr'")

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
                task = unique_png_tasks.setdefault(_out_p, {"path": _png_file, "check_modeg": False, "check_timestamp_zone": False})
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
        violations.append(f"thumbnails/manifest.json [{scope}] failed to inspect rendered PNG {out_p!r}: {png_errors_cache[out_p]}")
        return violations
    if out_p not in png_metrics_cache:
        return violations

    _pm = png_metrics_cache[out_p]
    _w, _h = _pm["width"], _pm["height"]
    if _h > _w or (_w, _h) == (1080, 1920):
        violations.append(f"thumbnails/manifest.json [{scope}] forbids vertical 9:16 cover {_w}x{_h} in {deliver_label}/")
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
            violations.append(f"thumbnails/manifest.json [{scope}] emblem_height_ratio={_meta_h_ratio:.3f} < 0.720")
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
        violations.append(f"thumbnails/manifest.json [{scope}] bg_color={obj.get('bg_color')!r} != {REQUIRED_THUMB_BG!r}")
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
        violations.append(f"thumbnails/manifest.json [{scope}] must define both question_primary and question_secondary")
    else:
        q1_words, q2_words = len(q1.split()), len(q2.split())
        if q1_words > 4:
            violations.append(f"thumbnails/manifest.json [{scope}] question_primary exceeds 4 words ({q1_words}): {q1!r}")
        if q2_words > 4:
            violations.append(f"thumbnails/manifest.json [{scope}] question_secondary exceeds 4 words ({q2_words}): {q2!r}")
        if (q1_words + q2_words) > 7:
            violations.append(f"thumbnails/manifest.json [{scope}] total cover words exceed 7 ({q1_words + q2_words})")
    allowed_backdrop_modes = {"modeg_indigo_relief", "photographic_scrim"}
    if "backdrop_mode" in obj and obj.get("backdrop_mode") not in allowed_backdrop_modes:
        violations.append(f"thumbnails/manifest.json [{scope}] forbids unapproved backdrop_mode={obj.get('backdrop_mode')!r}")
    if "backdrop_source" in obj:
        bsrc = obj.get("backdrop_source")
        if not bsrc or not _is_portable_repo_posix_path(bsrc):
            violations.append(f"thumbnails/manifest.json [{scope}] missing or non-portable backdrop_source: {bsrc!r}")
    if obj.get("emblem_style") == "white_sticker":
        violations.append(f"thumbnails/manifest.json [{scope}] forbids harsh white_sticker emblem_style")
    if obj.get("hero_render_mode") == "modeg_indigo_identity" and obj.get("emblem_style") != "clean_white_square":
        violations.append(
            f"thumbnails/manifest.json [{scope}] modeg_indigo_identity requires emblem_style='clean_white_square' "
            f"(got {obj.get('emblem_style')!r})"
        )
    if isinstance(obj.get("divider_lines"), int) and obj["divider_lines"] > 1:
        violations.append(f"thumbnails/manifest.json [{scope}] forbids arbitrary divider_lines={obj['divider_lines']}")

    violations.extend(
        _validate_thumbnail_pixels(scope, obj, out_p, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb)
    )

    badge_val = obj.get("highlight_badge")
    if isinstance(badge_val, str) and badge_val.strip():
        violations.append(f"thumbnails/manifest.json [{scope}] contains forbidden third badge text: highlight_badge={badge_val!r}")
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
            thumb_data = read_json_file(thumb_manifest_path)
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
                    thumb_violations.append(f"Legacy cover variant file must be removed from thumbnails/: {stray_var.name!r}")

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
                    thumb_violations.append(f"thumbnails/manifest.json platform_covers missing required profile {pname!r}")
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
                _validate_thumbnail_entry(scope, obj, deliver_label, png_metrics_cache, png_errors_cache, expected_thumb)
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
    if not chapters:
        return [f"{deliver_label}/metadata_seo.md has no chapter timestamps"]
    violations = []
    if chapters[0][1] != 0:
        violations.append(f"{deliver_label}/metadata_seo.md first chapter must start at 00:00 (got {chapters[0][0]})")
    for idx in range(1, len(chapters)):
        if chapters[idx][1] <= chapters[idx - 1][1]:
            violations.append(f"{deliver_label}/metadata_seo.md chapter timestamps not strictly monotonic: {chapters[idx - 1][0]} -> {chapters[idx][0]}")
    for idx, (ts_str, _, ch_label) in enumerate(chapters, start=1):
        clean_label = ch_label.strip()
        word_count = len(clean_label.split())
        if word_count > MAX_CHAPTER_TITLE_WORDS or len(clean_label) > MAX_CHAPTER_TITLE_CHARS:
            violations.append(
                f"{deliver_label}/metadata_seo.md chapter {idx} ({ts_str}) title not concise "
                f"({word_count} words, {len(clean_label)} chars; max {MAX_CHAPTER_TITLE_WORDS} words / {MAX_CHAPTER_TITLE_CHARS} chars): {clean_label!r}"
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
    if over_chapters := [f"{ts} ({sec}s > {srt_end_s:.3f}s)" for ts, sec, _ in chapters if sec > srt_end_s]:
        violations.append(f"{deliver_label}/metadata_seo.md chapter(s) exceed captions.ar.srt end ({srt_end_s:.3f}s): {', '.join(over_chapters[:5])}")

    src_cfg_path = deliver_dir / "sources_config.json"
    if not src_cfg_path.is_file():
        return violations
    try:
        anchors_raw = read_json_file(src_cfg_path).get("chapter_cue_anchors") or []
    except Exception:
        anchors_raw = []
    anchor_by_idx: dict[int, str] = {}
    if isinstance(anchors_raw, list):
        for item in anchors_raw:
            if isinstance(item, (list, tuple)) and len(item) >= 2:
                with contextlib.suppress(TypeError, ValueError):
                    anchor_by_idx[int(item[0])] = str(item[-1]).strip()
    elif isinstance(anchors_raw, dict):
        for k, v in anchors_raw.items():
            if m_k := re.match(r"^ch(\d+)$", str(k), flags=re.IGNORECASE):
                anchor_by_idx[int(m_k.group(1))] = str(v).strip()
    if not anchor_by_idx:
        return violations

    ar_cue_texts = [(c_idx, float(c["start"]), " ".join(_BIDI_CTRL_RE.sub("", " ".join(c["lines"])).split())) for c_idx, c in enumerate(ar_cues_parsed, start=1)]
    for idx, (ts_str, ch_sec, _) in enumerate(chapters, start=1):
        if idx == 1 or not (anchor := anchor_by_idx.get(idx, "")):
            continue
        try:
            anchor_re = re.compile(anchor)
        except re.error:
            anchor_re = re.compile(re.escape(anchor))
        matched_cue = next(((c_idx, c_start) for c_idx, c_start, c_txt in ar_cue_texts if anchor_re.search(c_txt)), None)
        if matched_cue is None:
            violations.append(f"{deliver_label}/sources_config.json ch{idx:02d} cue anchor {anchor!r} not found in captions.ar.srt")
        elif abs(int(ch_sec) - int(matched_cue[1])) > 2:
            violations.append(f"{deliver_label}/metadata_seo.md chapter {idx} ({ts_str} = {ch_sec}s) drifts from captions.ar.srt cue#{matched_cue[0]} ({int(matched_cue[1])}s)")
    return violations


def _audit_metadata_seo(deliver_dir, deliver_label, variant_a_questions):
    """Audit metadata_seo.md title/opening/chapters, upload limits, thumbnail overlap, and SRT chapter sync."""
    meta_violations = [
        f"Stale root caption file {stale_cap.name!r}; captions must live under {deliver_label}/captions/"
        for stale_cap in sorted(list(deliver_dir.glob("captions.*.srt")) + list(deliver_dir.glob("captions.*.vtt")))
        if stale_cap.is_file()
    ]
    meta_path = deliver_dir / "metadata_seo.md"
    if not meta_path.is_file():
        meta_violations.append(f"Missing {deliver_label}/metadata_seo.md")
        return {"ok": False, "violations": meta_violations}

    meta_text = meta_path.read_text(encoding="utf-8")
    title, opening_lines, chapters = _extract_primary_title_and_opening(meta_text)
    if not title:
        meta_violations.append(f"{deliver_label}/metadata_seo.md missing primary title in section 1")
    elif len(title) > MAX_YT_TITLE_CHARS:
        meta_violations.append(f"{deliver_label}/metadata_seo.md primary title length {len(title)} > {MAX_YT_TITLE_CHARS} chars")

    opening_blob = " ".join(opening_lines).strip()
    if len(opening_blob) < 40:
        meta_violations.append(f"{deliver_label}/metadata_seo.md missing substantive search-intent opening lines in section 3")
    tags_text = _extract_tags_from_metadata(meta_text)
    yt_description = _extract_metadata_seo_section(meta_text, 3) or opening_blob
    yt_description_stripped = re.sub(r"`([^`]+)`", r"\1", re.sub(r"\*\*([^*]+)\*\*", r"\1", re.sub(r"^\s*#{1,6}\s+", "", yt_description, flags=re.MULTILINE))).strip()
    for err in validate_youtube_upload_limits(title=title, description=yt_description, tags=tags_text, chapters=chapters):
        if not any(err in existing for existing in meta_violations):
            meta_violations.append(f"{deliver_label}/metadata_seo.md {err}")
    if len(yt_description_stripped) > MAX_YT_DESCRIPTION_CHARS:
        meta_violations.append(f"{deliver_label}/metadata_seo.md stripped YouTube description length {len(yt_description_stripped)} > {MAX_YT_DESCRIPTION_CHARS} chars")

    if (sources_cfg_path := deliver_dir / "sources_config.json").is_file():
        try:
            src_cfg = read_json_file(sources_cfg_path)
        except json.JSONDecodeError:
            src_cfg = {}
        curated_specs = src_cfg.get("metadata_curated_specs") if isinstance(src_cfg, dict) else None
        if isinstance(curated_specs, list) and curated_specs:
            sec34_urls = {u.rstrip("`.,;:)") for u in re.findall(r"https?://[^\s`\"<>]+", yt_description + "\n" + _extract_metadata_seo_section(meta_text, 4))}
            for spec in curated_specs:
                if isinstance(spec, (list, tuple)) and len(spec) >= 2 and (spec_u := str(spec[1]).strip()) and spec_u not in sec34_urls:
                    meta_violations.append(f"{deliver_label}/metadata_seo.md curated source URL missing from Section 3 and Section 4: {spec_u}")

    editorial_rules = _metadata_resolve_editorial_rules(deliver_dir)
    pre_sec4 = re.split(r"^##\s*4\.", meta_text, maxsplit=1, flags=re.MULTILINE)[0]
    for pat, label, preferred in iter_episode_term_rules(editorial_rules, field="metadata_opening_forbidden_terms"):
        if re.search(pat, pre_sec4):
            meta_violations.append(f"{deliver_label}/metadata_seo.md {label}{f' (use {preferred!r})' if preferred else ''}")

    if (en_srt_path := deliver_dir / "captions" / "captions.en.srt").is_file():
        en_cues = _parse_subtitles_canonical(Path(en_srt_path).read_text(encoding="utf-8"))
        if ellip_cues := [f"cue#{c_idx}" for c_idx, c in enumerate(en_cues, start=1) if "…" in " ".join(c["lines"]) or "..." in " ".join(c["lines"])]:
            meta_violations.append(f"{deliver_label}/captions/captions.en.srt contains mid-clause ellipsis truncation in {len(ellip_cues)} cue(s): {', '.join(ellip_cues[:5])}")

    if title and variant_a_questions:
        thumb_tokens = {t for q in variant_a_questions for t in _strip_diacritics_tokens(q)}
        if overlap := sorted(_strip_diacritics_tokens(title) & thumb_tokens):
            meta_violations.append(f"{deliver_label}/metadata_seo.md primary title overlaps Variant A thumbnail tokens: {overlap}")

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
        data = read_json_file(ep_json)
    except Exception:
        return None
    ver = data.get("verification") if isinstance(data, dict) else None
    log_name = str(ver.get("log_filename") or "").strip() if isinstance(ver, dict) else ""
    if not log_name:
        return None
    log_path = ep_dir / log_name
    return log_path if log_path.is_file() else None


def _audit_sources_export(root, *, strict_lint=True, sources_runner=None, episode_dir=None):
    """Audit `pipeline/sources_tool.py export-youtube` and `pipeline/sources_tool.py lint` as hard gates."""
    src_violations = []
    sources_tool_path = root / "pipeline" / "sources_tool.py"
    if not sources_tool_path.is_file():
        src_violations.append("Missing pipeline/sources_tool.py")
        return {"ok": False, "violations": src_violations}

    def _invoke_sources(sub_args):
        if sources_runner is not None:
            return sources_runner(list(sub_args), root=root, tool_path=sources_tool_path)
        if root.resolve() == REPO_ROOT.resolve():
            out_buf, err_buf = io.StringIO(), io.StringIO()
            try:
                with contextlib.redirect_stdout(out_buf), contextlib.redirect_stderr(err_buf):
                    rc = _sources_tool_mod.main(list(sub_args))
            except SystemExit as exc:
                rc = exc.code if isinstance(exc.code, int) else 1
            return int(rc), out_buf.getvalue(), err_buf.getvalue()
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
            src_violations.append(f"pipeline/sources_tool.py export-youtube exited {rc}: {err_out.strip()[:200]}")
        elif not exported.strip():
            src_violations.append("pipeline/sources_tool.py export-youtube produced empty output")
        else:
            if (leaks := _find_sources_qa_leaks(exported)):
                src_violations.append(f"pipeline/sources_tool.py export-youtube leaked internal QA note(s): {leaks}")
            urls = _URL_RE.findall(exported)
            if not urls:
                src_violations.append("pipeline/sources_tool.py export-youtube emitted zero URLs")
            elif (bad_urls := [u for u in urls if _is_bare_homepage_url(u)]):
                src_violations.append(
                    f"pipeline/sources_tool.py export-youtube emitted non-deep or non-HTTPS URL(s): {bad_urls[:5]}"
                )
    except (FileNotFoundError, OSError) as exc:
        src_violations.append(f"pipeline/sources_tool.py export-youtube unavailable: {exc}")
    except subprocess.TimeoutExpired:
        src_violations.append(f"pipeline/sources_tool.py export-youtube timed out after {DEFAULT_SOURCES_TIMEOUT}s")

    try:
        lint_args = ["lint"]
        log_path = _resolve_episode_verification_log(episode_dir)
        if log_path is not None and episode_dir is not None:
            lint_args.extend(["--episode", Path(episode_dir).name, "--log", str(log_path)])
        lint_rc, lint_out, lint_err = _invoke_sources(lint_args)
        if lint_rc != 0:
            raw_msgs = [ln.strip() for ln in (lint_err + "\n" + lint_out).splitlines() if ln.strip()]
            src_violations.extend(raw_msgs or [f"pipeline/sources_tool.py lint exited {lint_rc}"])
    except (FileNotFoundError, OSError) as exc:
        src_violations.append(f"pipeline/sources_tool.py lint unavailable: {exc}")
    except subprocess.TimeoutExpired:
        src_violations.append(f"pipeline/sources_tool.py lint timed out after {DEFAULT_SOURCES_TIMEOUT}s")

    return _audit_result(src_violations)


def _audit_localization_and_kit(deliver_dir, deliver_label, loc_mod, *, strict_sync=False):
    """Audit engagement/analytics kit, live `verify_caption_sync`, and dubbing M&E stem spec."""
    kit_violations, kit_warnings = [], []
    kit_report = loc_mod.validate_kit(
        cadence_path=deliver_dir / "analytics_cadence.json",
        engagement_path=deliver_dir / "engagement_kit.md",
        episode_slug=deliver_dir.name,
    )
    if not kit_report.get("passed"):
        kit_violations.extend(kit_report.get("errors") or ["validate_kit failed"])

    ar_srt_path, en_srt_path = deliver_dir / "captions" / "captions.ar.srt", deliver_dir / "captions" / "captions.en.srt"
    loc_manifest_path = deliver_dir / "localization_manifest.json"
    if not loc_manifest_path.is_file():
        kit_violations.append(f"Missing {deliver_label}/localization_manifest.json")
        return {"ok": False, "violations": kit_violations}
    try:
        loc_data = read_json_file(loc_manifest_path)
    except json.JSONDecodeError as exc:
        kit_violations.append(f"Invalid JSON in {deliver_label}/localization_manifest.json: {exc}")
        return {"ok": False, "violations": kit_violations}

    if isinstance(loc_data, dict):
        cap_sync = loc_data.get("captions_sync") or {}
        if cap_sync.get("ok") is not True or cap_sync.get("exact_timing_match") is not True:
            kit_violations.append(f"{deliver_label}/localization_manifest.json captions_sync must have ok=true and exact_timing_match=true")
        if cap_sync.get("errors"):
            kit_violations.append(f"{deliver_label}/localization_manifest.json captions_sync has errors: {cap_sync['errors']}")
        if ar_srt_path.is_file() and en_srt_path.is_file():
            ar_raw, en_raw = ar_srt_path.read_text(encoding="utf-8"), en_srt_path.read_text(encoding="utf-8")
            ar_n, en_n = len(_parse_subtitles_canonical(ar_raw)), len(_parse_subtitles_canonical(en_raw))
            if ar_n != en_n or ar_n == 0:
                kit_violations.append(f"Caption cue count mismatch between captions.ar.srt ({ar_n}) and captions.en.srt ({en_n})")
            elif cap_sync.get("ar_cue_count") != ar_n or cap_sync.get("en_cue_count") != en_n:
                kit_violations.append(f"localization_manifest.json cue counts ({cap_sync.get('ar_cue_count')}/{cap_sync.get('en_cue_count')}) do not match SRT files ({ar_n}/{en_n})")
            if hasattr(loc_mod, "parse_srt") and hasattr(loc_mod, "verify_caption_sync"):
                live_sync = loc_mod.verify_caption_sync(loc_mod.parse_srt(ar_raw), loc_mod.parse_srt(en_raw))
                if not live_sync.get("ok") or not live_sync.get("exact_timing_match"):
                    sync_errs = [f"verify_caption_sync: {e}" for e in (live_sync.get("errors") or ["AR/EN SRT timing drift detected"])]
                    (kit_violations if strict_sync else kit_warnings).extend(sync_errs)

        stem_spec = loc_data.get("dubbing_me_stem_spec")
        if not isinstance(stem_spec, dict):
            kit_violations.append(f"{deliver_label}/localization_manifest.json missing dubbing_me_stem_spec")
        else:
            for fname, exp_val in (("sample_rate_hz", 48000), ("bit_depth", 24), ("channels", 2), ("loudness_target_lufs", -14.0), ("true_peak_max_dbtp", -1.0)):
                if stem_spec.get(fname) != exp_val:
                    kit_violations.append(f"dubbing_me_stem_spec {fname}={stem_spec.get(fname)!r} != {exp_val!r}")
            stems_by_id = {s.get("stem_id"): s for s in (stem_spec.get("stems") or []) if isinstance(s, dict)}
            for req_id in ("dialogue_ar_iq", "me_stem_48khz", "sfx_bus_48khz"):
                if req_id not in stems_by_id:
                    kit_violations.append(f"dubbing_me_stem_spec missing stem {req_id!r}")
            if me_entry := stems_by_id.get("me_stem_48khz"):
                me_duck = me_entry.get("ducking_headroom_db")
                if not isinstance(me_duck, (int, float)) or isinstance(me_duck, bool) or float(me_duck) > -20.0:
                    kit_violations.append(f"me_stem_48khz ducking_headroom_db={me_duck!r} > -20.0 (WCAG 2.2 SC 1.4.7 requires <= -20.0 dB)")
            if sfx_entry := stems_by_id.get("sfx_bus_48khz"):
                if list(sfx_entry.get("gain_bounds_db") or []) != [-22.0, -20.0]:
                    kit_violations.append(f"sfx_bus_48khz gain_bounds_db={sfx_entry.get('gain_bounds_db')!r} != [-22.0, -20.0] (WCAG 2.2 SC 1.4.7)")
    return {"ok": not kit_violations, "status": "FAIL" if kit_violations else ("WARN" if kit_warnings else "PASS"), "warnings": kit_warnings, "violations": kit_violations}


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
    thumb_upload_warnings, thumb_upload_violations = [], []
    fb_thumb = deliver_dir / "thumbnails" / "facebook_1080p.png"
    if fb_thumb.is_file():
        thumb_upload_violations.extend(validate_youtube_upload_limits(thumbnail_size_bytes=fb_thumb.stat().st_size))

    has_valid_primary_upload_jpg = False
    seen_upload_paths: set[str] = set()
    if isinstance(thumb_data, dict):
        upload_candidates: list[tuple[str, str, str]] = []
        scopes: list[tuple[str, dict, tuple[str, ...]]] = [("top-level", thumb_data, ("youtube_upload_path", "cover_youtube_upload_path"))]
        if isinstance(p_covers := thumb_data.get("platform_covers"), dict) and isinstance(yt4k := p_covers.get("youtube-4k"), dict):
            scopes.append(("platform:youtube-4k", yt4k, ("youtube_upload_path", "cover_youtube_upload_path")))
        if isinstance(m_variants := thumb_data.get("variants"), dict):
            scopes.extend((f"variant:{vid}", vobj, ("youtube_upload_path",)) for vid, vobj in m_variants.items() if isinstance(vobj, dict))
        for scope, obj, keys in scopes:
            for key in keys:
                if isinstance(val := obj.get(key), str) and val.strip():
                    upload_candidates.append((scope, key, val.strip()))

        for scope, key, rel_p in upload_candidates:
            if rel_p in seen_upload_paths:
                continue
            seen_upload_paths.add(rel_p)
            if not _is_portable_repo_posix_path(rel_p):
                thumb_upload_violations.append(f"thumbnails/manifest.json [{scope}] non-portable {key}: {rel_p!r}")
                continue
            up_file = root / rel_p
            if not up_file.is_file():
                thumb_upload_violations.append(f"thumbnails/manifest.json [{scope}] missing {key} on disk: {rel_p!r}")
                continue
            up_errs = validate_youtube_upload_limits(thumbnail_size_bytes=up_file.stat().st_size)
            if up_errs:
                thumb_upload_violations.extend(f"{rel_p}: {e}" for e in up_errs)
            elif scope in ("top-level", "platform:youtube-4k"):
                has_valid_primary_upload_jpg = True

    primary_4k_thumb = deliver_dir / "thumbnails" / "youtube_4k.png"
    if primary_4k_thumb.is_file() and not has_valid_primary_upload_jpg:
        errs_4k = validate_youtube_upload_limits(thumbnail_size_bytes=primary_4k_thumb.stat().st_size)
        thumb_upload_warnings.extend(
            f"4K archival PNG requires JPEG/WebP export <= 2 MB before YouTube Studio upload ({e})" for e in errs_4k
        )
    return _audit_result(thumb_upload_violations, warnings=thumb_upload_warnings)


def _audit_caption_compiler_dry_run(root, ep_dir, deliver_label, loc_mod):
    """Dry-run deterministic AR/EN caption compilation into a temp dir and verify SDH retention & max-gap bounds."""
    violations: list[str] = []
    warnings: list[str] = []
    segments_path = ep_dir / "script_segments.json"
    if not segments_path.is_file():
        return {"ok": True, "status": "SKIPPED_MISSING", "violations": [], "warnings": []}

    meta_path = ep_dir / "metadata_seo.md"
    try:
        manifest = loc_mod.load_script_segments(segments_path)
        expected_sdh = [s for s in (manifest.get("segments") or []) if isinstance(s, dict) and s.get("kind") == "sdh"]
        with tempfile.TemporaryDirectory(prefix="qc_captions_dryrun_") as tmp_dir_str:
            tmp_dir = Path(tmp_dir_str)
            tmp_script = tmp_dir / "script.txt"
            tmp_ar_srt, tmp_ar_vtt = tmp_dir / "captions.ar.srt", tmp_dir / "captions.ar.vtt"
            tmp_en_srt, tmp_en_vtt = tmp_dir / "captions.en.srt", tmp_dir / "captions.en.vtt"
            tmp_manifest = tmp_dir / "localization_manifest.json"

            dry_cuts = None
            try:
                dry_cuts = _extract_episode_shot_cuts(ep_dir.name, repo_root=root) or None
            except Exception:
                dry_cuts = None
            ar_res = loc_mod.compile_ar_captions_from_script(
                script_path=tmp_script, ar_srt_path=tmp_ar_srt, ar_vtt_path=tmp_ar_vtt,
                segments_path=segments_path, write_script=True, episode_slug=ep_dir.name,
                shot_cuts=dry_cuts,
            )
            en_manifest = loc_mod.export_en_captions(
                ar_srt_path=tmp_ar_srt, en_srt_path=tmp_en_srt, en_vtt_path=tmp_en_vtt,
                manifest_path=tmp_manifest, metadata_seo_path=meta_path, ar_vtt_path=tmp_ar_vtt,
                episode_slug=ep_dir.name, segments_path=segments_path, shot_cuts=dry_cuts,
            )
            ar_cues = loc_mod.parse_srt(tmp_ar_srt.read_text(encoding="utf-8"))
            en_cues = loc_mod.parse_srt(tmp_en_srt.read_text(encoding="utf-8"))
            sync_rep = loc_mod.verify_caption_sync(ar_cues, en_cues)
            if not sync_rep.get("ok"):
                violations.extend(f"dry-run sync error: {e}" for e in (sync_rep.get("errors") or ["sync failed"])[:5])

            sdh_times = []
            for a_cue, e_cue in zip(ar_cues, en_cues):
                ar_clean = " ".join(_BIDI_CTRL_RE.sub("", a_cue.text).split())
                if ar_clean.startswith("[") and ar_clean.endswith("]"):
                    sdh_times.append(loc_mod.parse_srt_timestamp_seconds(a_cue.start_srt))
                    if not (e_cue.text.strip().startswith("[") and e_cue.text.strip().endswith("]")):
                        violations.append(f"dry-run SDH cue {a_cue.index} lost bracketed EN marker: {e_cue.text!r}")
            if len(sdh_times) != len(expected_sdh):
                violations.append(f"dry-run SDH cue retention failed: compiled {len(sdh_times)} vs declared {len(expected_sdh)}")
            else:
                for prev_t, cur_t in zip(sdh_times, sdh_times[1:]):
                    if (gap := cur_t - prev_t) > MAX_SDH_GAP_S:
                        violations.append(f"dry-run SDH gap {gap:.1f}s exceeds max bound {MAX_SDH_GAP_S:.1f}s ({prev_t:.1f}s -> {cur_t:.1f}s)")
            if not ar_res.get("passed") or not en_manifest.get("captions_sync", {}).get("ok"):
                violations.append("dry-run compiler returned non-passing status")

            cap_dir = ep_dir / "captions"
            if cap_dir.is_dir():
                tmp_ar_ttml, tmp_en_ttml = tmp_dir / "captions.ar.ttml", tmp_dir / "captions.en.ttml"
                _captions_mod.write_ttml(_captions_mod.parse_subtitles(tmp_ar_srt.read_text(encoding="utf-8")), tmp_ar_ttml, language="ar")
                _captions_mod.write_ttml(_captions_mod.parse_subtitles(tmp_en_srt.read_text(encoding="utf-8")), tmp_en_ttml, language="en")
                def _norm_cap_text(raw: str, suffix: str) -> str:
                    raw = _BIDI_CTRL_RE.sub("", raw)
                    if suffix == ".ttml":
                        return " ".join(re.sub(r"<[^>]+>", " ", raw).split())
                    lines = [
                        ln.strip() for ln in raw.splitlines()
                        if ln.strip() and not ln.strip().isdigit() and "-->" not in ln and not ln.strip().startswith("WEBVTT")
                    ]
                    return " ".join(lines)

                for fname, compiled_p in (
                    ("captions.ar.srt", tmp_ar_srt), ("captions.en.srt", tmp_en_srt),
                    ("captions.ar.vtt", tmp_ar_vtt), ("captions.en.vtt", tmp_en_vtt),
                    ("captions.ar.ttml", tmp_ar_ttml), ("captions.en.ttml", tmp_en_ttml),
                ):
                    committed_p = cap_dir / fname
                    if not committed_p.is_file():
                        continue
                    c_raw, g_raw = committed_p.read_text(encoding="utf-8"), compiled_p.read_text(encoding="utf-8")
                    if c_raw != g_raw:
                        if _norm_cap_text(c_raw, committed_p.suffix) == _norm_cap_text(g_raw, committed_p.suffix):
                            warnings.append(f"{deliver_label}/captions/{fname} timing boundary drift after shot-cut reorder")
                        else:
                            violations.append(f"{deliver_label}/captions/{fname} drifted from deterministic caption compiler output")
    except Exception as exc:
        violations.append(f"{deliver_label} caption compiler dry-run failed: {exc}")

    return _audit_result(violations, warnings=warnings)


def _qc_audit_chapter_start_parity(ep_dir: Path, deliver_label: str, segs_list: list[dict]) -> list[str]:
    """Verify chapter-boundary start times between script_segments.json/captions.ar.srt and localization_manifest.json."""
    loc_manifest_path = ep_dir / "localization_manifest.json"
    ar_srt_path = ep_dir / "captions" / "captions.ar.srt"
    if not (loc_manifest_path.is_file() and ar_srt_path.is_file() and segs_list):
        return []
    violations: list[str] = []
    try:
        loc_data = read_json_file(loc_manifest_path)
        ar_cues = _parse_subtitles_canonical(ar_srt_path.read_text(encoding="utf-8"))
        if isinstance(loc_data, dict) and len(ar_cues) == len(segs_list):
            first_seg_start_by_ch: dict[int, float] = {}
            for seg_obj, cue_obj in zip(segs_list, ar_cues):
                ch_val = seg_obj.get("chapter")
                if ch_val is not None:
                    first_seg_start_by_ch.setdefault(int(ch_val), float(cue_obj["start"]))
            for ch_entry in loc_data.get("chapters") or []:
                if not isinstance(ch_entry, dict):
                    continue
                ch_idx, exp_s = ch_entry.get("index"), ch_entry.get("start_seconds")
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
    return violations


def _audit_script_manifest_parity(ep_dir, deliver_label, loc_mod):
    """Audit script_segments.json <-> canonical script parity, evergreen rules, and absence of script_ar_iq_v1.md."""
    violations = []
    if (ep_dir / "script_ar_iq_v1.md").exists():
        violations.append(f"Duplicate Arabic script mirror must be removed: {deliver_label}/script_ar_iq_v1.md")

    segments_path = ep_dir / "script_segments.json"
    if not segments_path.is_file():
        return {"ok": not violations, "status": "FAIL" if violations else "SKIPPED_MISSING", "violations": violations}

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
    elif script_path.read_text(encoding="utf-8") != compiled_script:
        violations.append(f"{deliver_label}/{script_name} diverges from compiled {deliver_label}/script_segments.json")

    future_patterns = tuple(getattr(loc_mod, "_FIXED_FUTURE_PROMISE_PATTERNS", ()))
    scan_targets = [(f"{deliver_label}/script_segments.json", segments_path.read_text(encoding="utf-8"))]
    if script_path.is_file():
        scan_targets.append((f"{deliver_label}/{script_name}", script_path.read_text(encoding="utf-8")))
    raw_ep_cfg = ep_dir / "episode_config.py"
    if raw_ep_cfg.exists() or raw_ep_cfg.is_symlink():
        try:
            ep_cfg_path = resolve_contained_episode_file(ep_dir, "episode_config.py")
        except ValueError as exc:
            violations.append(f"{deliver_label}/episode_config.py security violation: {exc}")
        else:
            if ep_cfg_path.is_file():
                scan_targets.append((f"{deliver_label}/episode_config.py", ep_cfg_path.read_text(encoding="utf-8")))

    for label, text in scan_targets:
        if _FORBIDDEN_GOOGLE_SPELLING_RE.search(text):
            violations.append(f"{label} contains forbidden Google Arabic spelling; use 'كوكل'")
        stripped = (
            re.sub(r"FIXED_FUTURE_PROMISE_PATTERNS\b.*?\n\)", "", text, flags=re.DOTALL)
            if label.endswith("episode_config.py") and "FIXED_FUTURE_PROMISE_PATTERNS" in text
            else text
        )
        for pat_label, pat in future_patterns:
            if pat.search(stripped):
                violations.append(f"{label} matches forbidden future-date pattern {pat_label!r}")

    segs_list = [s for s in (manifest.get("segments") or []) if isinstance(s, dict)]
    for seg in segs_list:
        en_txt = str(seg.get("en") or "")
        for m in re.finditer(r"4,?000", en_txt):
            prefix = en_txt[max(0, m.start() - 12) : m.start()]
            if "~" not in prefix and not re.search(r"\b(?:about|approx|est\.?|nearly)\b", prefix, re.IGNORECASE):
                violations.append(
                    f"{deliver_label}/script_segments.json [{seg.get('segment_id')}] uncaveated 4,000 in EN: {en_txt!r}"
                )

    for lang_key in ("ar", "en"):
        lang_cues = [{"lines": str(s.get(lang_key) or "").splitlines()} for s in segs_list]
        for cue_idx, msg in _captions_mod.check_caption_hygiene(lang_cues):
            sid = segs_list[cue_idx - 1].get("segment_id", f"cue#{cue_idx}") if 0 < cue_idx <= len(segs_list) else f"cue#{cue_idx}"
            violations.append(f"{deliver_label}/script_segments.json [{sid}] ({lang_key}): {msg}")

    violations.extend(_qc_audit_chapter_start_parity(ep_dir, deliver_label, segs_list))
    return _audit_result(violations)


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
    valid_cues: list[tuple[str, str, float]], target_id: str, ch_num: int, deliver_label: str,
    ordered_shot_starts: list[tuple[str, float]], srt_words_by_ch: dict[int, tuple[list[dict], float]],
    *, max_srt_drift_s: float = 3.0, min_inter_shot_token_span: int = 5,
    srt_aligned_cache: dict[int, dict] | None = None,
) -> list[str]:
    """Enforce provisional-to-SRT drift ceiling and minimum inter-shot spoken token span floor."""
    violations: list[str] = []
    for (cur_pref, cur_tok), (nxt_pref, nxt_tok) in zip(ordered_shot_starts, ordered_shot_starts[1:]):
        inter_span = nxt_tok - cur_tok
        if inter_span < float(min_inter_shot_token_span):
            violations.append(
                f"{deliver_label}/chapters/drivers.py {target_id} inter-shot spoken span "
                f"'s{cur_pref}'->'s{nxt_pref}' is {inter_span:.0f} tokens (< {min_inter_shot_token_span} token floor)"
            )
    if ch_num in srt_words_by_ch and valid_cues:
        if srt_aligned_cache is not None and ch_num in srt_aligned_cache:
            srt_aligned = srt_aligned_cache[ch_num]
        else:
            srt_words, ch_dur = srt_words_by_ch[ch_num]
            srt_aligned = _align_word_cues_to_words(valid_cues, srt_words, chapter_span=(0.0, ch_dur))
            if srt_aligned_cache is not None:
                srt_aligned_cache[ch_num] = srt_aligned
        for cue_id, _phrase, prov_t in valid_cues:
            ent = srt_aligned.get(cue_id) or {}
            if not ent.get("matched"):
                continue
            srt_t = float(ent.get("start", 0.0))
            if (drift := abs(prov_t - srt_t)) > max_srt_drift_s:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id}[{cue_id!r}] provisional timestamp "
                    f"{prov_t:.2f}s drifts {drift:.2f}s from captions.ar.srt ({srt_t:.2f}s > {max_srt_drift_s:.1f}s)"
                )
    return violations


def _audit_driver_cue_keys_orphans_and_micro_shots(
    ep_dir: Path, tree: ast.AST, deliver_label: str, srt_words_by_ch: dict[int, tuple[list[dict], float]], *,
    min_shot_duration_s: float = 2.5, max_shot_duration_s: float = 35.0,
    strict_orphans: bool | None = None, strict_micro_shots: bool | None = None,
    strict_max_hold: bool = False, srt_aligned_cache: dict[int, dict] | None = None,
) -> tuple[list[str], list[str]]:
    """Validate shot cue keys, orphan scene classes, sub-2.5s micro-shots, and >35s single-shot holds."""
    violations, warnings = [], []
    ch_cues, ret_beats_map, _focus_map = _extract_drivers_pacing_metadata(tree)
    focus_extra = _extract_focus_extra_cues(tree)
    known_by_ch = {ch_id: {str(item[0]) for item in items if len(item) >= 1} for ch_id, items in ch_cues.items()}
    for ch_id, beats in ret_beats_map.items():
        known = known_by_ch.get(ch_id, set())
        for beat in beats:
            if (ck := str(beat[0])) not in known:
                violations.append(f"{deliver_label}/chapters/drivers.py {ch_id} RETENTION_BEATS unknown cue key {ck!r}")
    for ch_id, extras in focus_extra.items():
        known = known_by_ch.get(ch_id, set())
        for sn, ck in extras:
            if ck not in known:
                violations.append(f"{deliver_label}/chapters/drivers.py {ch_id} CAMERA_FOCUS_PUSHES[{sn!r}] unknown extra_cue {ck!r}")

    chapters_dir = ep_dir / "chapters"
    drv_shots: set[str] = set()
    shot_to_ch_id: dict[str, str] = {}
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.ClassDef) and (m_ch := _CHAPTER_CLASS_RE.match(node.name)):
            ch_id = f"ch{int(m_ch.group(1)):02d}"
            for s in node.body:
                if isinstance(s, ast.Assign) and isinstance(s.value, (ast.Tuple, ast.List)):
                    if any(isinstance(t, ast.Name) and t.id == "SHOTS" for t in s.targets):
                        for elt in s.value.elts:
                            sname = elt.attr if isinstance(elt, ast.Attribute) else (elt.id if isinstance(elt, ast.Name) else "")
                            drv_shots.add(sname)
                            if sname:
                                shot_to_ch_id[sname] = ch_id
    if drv_shots and chapters_dir.is_dir():
        for sf in sorted(chapters_dir.glob("shots*.py")):
            for cls in _get_chapter_ast_snapshot(sf, filename=str(sf))["classes"]:
                if re.match(r"^S\d+", cls.name) and cls.name not in drv_shots:
                    violations.append(f"{deliver_label}/chapters/{sf.name} orphan scene class {cls.name!r} not registered in drivers.py SHOTS")
                elif cls.name in shot_to_ch_id and (known_keys := known_by_ch.get(ch_id := shot_to_ch_id[cls.name])):
                    for sub in ast.walk(cls):
                        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
                            val = sub.value.strip()
                            if _STEP_CUE_KEY_RE.match(val) and " " not in val and "/" not in val and not val.endswith((".jpg", ".png", ".svg", ".mp4", ".wav")) and val not in known_keys:
                                violations.append(f"{deliver_label}/chapters/{sf.name}:{sub.lineno} {cls.name} references unknown {ch_id} cue key {val!r}")

    for ch_id, cues in sorted(ch_cues.items()):
        ch_num = int(ch_id[2:])
        if not cues:
            continue
        has_srt = ch_num in srt_words_by_ch
        if has_srt:
            if srt_aligned_cache is not None and ch_num in srt_aligned_cache:
                aligned = srt_aligned_cache[ch_num]
            else:
                words, dur = srt_words_by_ch[ch_num]
                aligned = _align_word_cues_to_words(cues, words, chapter_span=(0.0, dur))
        else:
            aligned = {}
        shot_starts: list[tuple[str, float]] = []
        seen_prefs: set[str] = set()
        for cid, _ph, pt in cues:
            pref = _norm_driver_cue_prefix(str(cid))
            if not pref or pref in seen_prefs:
                continue
            if has_srt:
                ent = aligned.get(str(cid)) or {}
                if not ent.get("matched"):
                    continue
                t_start = float(ent.get("start", 0.0))
            else:
                t_start = float(pt)
            seen_prefs.add(pref)
            shot_starts.append((pref, t_start))
        for (p1, t1), (p2, t2) in zip(shot_starts, shot_starts[1:]):
            dt = t2 - t1
            if has_srt and dt < float(min_shot_duration_s):
                violations.append(f"{deliver_label}/chapters/drivers.py {ch_id} micro-shot 's{p1}'->'s{p2}' duration {dt:.2f}s < {float(min_shot_duration_s):.1f}s")
            if dt > float(max_shot_duration_s):
                msg = f"{deliver_label}/chapters/drivers.py {ch_id} max-hold 's{p1}'->'s{p2}' duration {dt:.2f}s > {float(max_shot_duration_s):.1f}s"
                (violations if strict_max_hold else warnings).append(msg)
    return violations, warnings


def _load_driver_segments_by_chapter(ep_dir: Path, deliver_label: str, violations: list[str]) -> tuple[dict[int, list[dict]], list[dict]]:
    """Load chapter-scoped narration segments from `script_segments.json` when available."""
    segments_by_ch: dict[int, list[dict]] = {}
    all_segments: list[dict] = []
    segments_path = ep_dir / "script_segments.json"
    if segments_path.is_file():
        try:
            seg_data = read_json_file(segments_path)
            all_segments = [s for s in (seg_data.get("segments") or []) if isinstance(s, dict)]
            for seg in all_segments:
                if seg.get("chapter") is not None:
                    segments_by_ch.setdefault(int(seg["chapter"]), []).append(seg)
        except Exception as exc:
            violations.append(f"{deliver_label}/script_segments.json parse error: {exc}")
    return segments_by_ch, all_segments


def _qc_audit_chapter_word_alignment(
    valid_cues, target_id: str, ch_num: int, ch_segments, chapter_shot_prefixes, deliver_label: str,
    srt_words_by_ch, *, max_srt_drift_s: float, min_inter_shot_token_span: int, max_single_shot_token_span: int = 138,
    srt_aligned_cache: dict[int, dict] | None = None,
) -> list[str]:
    """Audit chapter-scoped word alignment, spoken order, SRT drift, and shot token spans for one CHxx_WORD_CUES table."""
    violations: list[str] = []
    tokens = " ".join(str(s.get("ar") or "") for s in ch_segments).split()
    words = [{"word": w, "start": float(i), "end": float(i + 1)} for i, w in enumerate(tokens)]
    aligned = _align_word_cues_to_words(valid_cues, words, chapter_span=(0.0, float(len(tokens))))
    prev_start, prev_cid = -1.0, ""
    shot_token_bounds: dict[str, list[float]] = {}
    ordered_shot_starts: list[tuple[str, float]] = []
    for cue_id, phrase, _prov_t in valid_cues:
        entry = aligned.get(cue_id) or {}
        if not entry.get("matched"):
            violations.append(
                f"{deliver_label}/chapters/drivers.py {target_id}[{cue_id!r}] phrase {phrase!r} "
                f"failed chapter-scoped alignment in ch{ch_num:02d} narration"
            )
            continue
        cur_start = float(entry.get("start", 0.0))
        if cur_start + 1e-6 < prev_start:
            violations.append(
                f"{deliver_label}/chapters/drivers.py {target_id}[{cue_id!r}] spoken-order inversion "
                f"after {prev_cid!r} (token {cur_start:.0f} < {prev_start:.0f})"
            )
        prev_start, prev_cid = cur_start, cue_id
        pref = _norm_driver_cue_prefix(cue_id)
        if pref is not None:
            if pref not in shot_token_bounds:
                ordered_shot_starts.append((pref, cur_start))
            shot_token_bounds.setdefault(pref, []).append(cur_start)

    violations.extend(
        _audit_chapter_srt_drift_and_shot_spans(
            valid_cues, target_id, ch_num, deliver_label, ordered_shot_starts, srt_words_by_ch,
            max_srt_drift_s=max_srt_drift_s, min_inter_shot_token_span=min_inter_shot_token_span,
            srt_aligned_cache=srt_aligned_cache,
        )
    )
    for pref, starts in shot_token_bounds.items():
        if len(starts) >= 2:
            span_toks = max(starts) - min(starts)
            if span_toks <= 0.0:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id} shot 's{pref}' has zero spoken span across {len(starts)} cues"
                )
            if span_toks > max_single_shot_token_span:
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {target_id} shot 's{pref}' spans "
                    f"{span_toks:.0f} tokens (> {max_single_shot_token_span} token cap)"
                )
    for exp_pref in chapter_shot_prefixes.get(ch_num, ()):
        if exp_pref not in shot_token_bounds:
            violations.append(f"{deliver_label}/chapters/drivers.py {target_id} orphan shot 's{exp_pref}' has zero matched cues")
    return violations


_DEFAULT_SHOT_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "S55SevenDirectorates": ("سبع", "دوائر", "مجالات"),
    "S60StandaloneOrMerged": ("دائرة", "وحدها", "مدموج", "دمج"),
    "S56TheCompany": ("الشركة", "الأنظمة", "مصيرها"),
    "S57TransferScope": ("تنتقل", "ملاكاتها", "أصولها", "مقراتها", "الصناعة"),
}


def _audit_driver_shot_topic_alignment(
    tree: ast.AST,
    segments_by_ch: dict[int, list[dict]],
    deliver_label: str,
    shot_topic_keywords: dict[str, tuple[str, ...]] | None = None,
) -> list[str]:
    """Verify key shot titles/topics match their mapped chapter narration window."""
    kw_map = _DEFAULT_SHOT_TOPIC_KEYWORDS if shot_topic_keywords is None else shot_topic_keywords
    if not kw_map or not segments_by_ch:
        return []
    ch_shots: dict[int, list[tuple[str, str]]] = {}
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.ClassDef) and (m_ch := _CHAPTER_CLASS_RE.match(node.name)):
            ch_num = int(m_ch.group(1))
            for stmt in node.body:
                if isinstance(stmt, ast.Assign) and isinstance(stmt.value, (ast.Tuple, ast.List)):
                    if any(isinstance(t, ast.Name) and t.id == "SHOTS" for t in stmt.targets):
                        pairs = []
                        for elt in stmt.value.elts:
                            sn = elt.attr if isinstance(elt, ast.Attribute) else (elt.id if isinstance(elt, ast.Name) else "")
                            if (pref := _norm_driver_shot_prefix(sn)) is not None:
                                pairs.append((pref, sn))
                        ch_shots[ch_num] = pairs
    ch_cues, _, _ = _extract_drivers_pacing_metadata(tree)
    violations: list[str] = []
    for ch_id, cues in sorted(ch_cues.items()):
        ch_num = int(ch_id[2:])
        if ch_num not in segments_by_ch or ch_num not in ch_shots:
            continue
        pref_to_name = dict(ch_shots[ch_num])
        tokens = " ".join(str(s.get("ar") or "") for s in segments_by_ch[ch_num]).split()
        words = [{"word": w, "start": float(i), "end": float(i + 1)} for i, w in enumerate(tokens)]
        aligned = _align_word_cues_to_words(cues, words, chapter_span=(0.0, float(len(tokens))))
        ordered_starts: list[tuple[str, int]] = []
        seen: set[str] = set()
        for cid, _ph, _pt in cues:
            pref, ent = _norm_driver_cue_prefix(str(cid)), aligned.get(str(cid)) or {}
            if pref and pref not in seen and ent.get("matched"):
                seen.add(pref)
                ordered_starts.append((pref, int(ent.get("start", 0.0))))
        for idx, (pref, start_tok) in enumerate(ordered_starts):
            sname = pref_to_name.get(pref, "")
            req_kws = kw_map.get(sname)
            if not req_kws:
                continue
            end_tok = ordered_starts[idx + 1][1] if idx + 1 < len(ordered_starts) else len(tokens)
            window_text = " ".join(tokens[start_tok:end_tok])
            if not any(kw in window_text for kw in req_kws):
                violations.append(
                    f"{deliver_label}/chapters/drivers.py {ch_id} shot {sname!r} narration window "
                    f"lacks expected topic keywords {list(req_kws)!r}"
                )
    return violations


def _audit_driver_word_cues(
    ep_dir, deliver_label, *, max_srt_drift_s=3.0, min_inter_shot_token_span=5,
    min_shot_duration_s=2.5, max_shot_duration_s=35.0, strict_orphans=None,
    strict_micro_shots=None, strict_max_hold=False, shot_topic_keywords=None,
):
    """Verify every CH01_WORD_CUES..CH14_WORD_CUES anchor phrase in chapters/drivers.py exists in canonical script,
    aligns cleanly in spoken order within its chapter's narration in script_segments.json, maintains shot-prefix
    contiguity matching ChapterXX.SHOTS order, caps consecutive filler cues and single-shot spans/holds, and
    checks key shot-title vs narration-window keyword alignment."""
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
    tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    chapter_shot_prefixes = _extract_chapter_shot_prefixes(tree)

    checked = 0
    srt_aligned_cache: dict[int, dict] = {}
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
                valid_cues.append((cue_id, phrase, float(item[2]) if len(item) >= 3 else 0.0))
                checked += 1
                if phrase not in script_text:
                    violations.append(
                        f"{deliver_label}/chapters/drivers.py {target.id}[{cue_id!r}] phrase {phrase!r} not found in {script_name}"
                    )
            violations.extend(_audit_chapter_cue_structure(valid_cues, target.id, ch_num, chapter_shot_prefixes, deliver_label))
            if segments_by_ch and ch_num in segments_by_ch and valid_cues:
                violations.extend(
                    _qc_audit_chapter_word_alignment(
                        valid_cues, target.id, ch_num, segments_by_ch[ch_num], chapter_shot_prefixes,
                        deliver_label, srt_words_by_ch, max_srt_drift_s=max_srt_drift_s,
                        min_inter_shot_token_span=min_inter_shot_token_span, srt_aligned_cache=srt_aligned_cache,
                    )
                )

    extra_violations, extra_warnings = _audit_driver_cue_keys_orphans_and_micro_shots(
        ep_dir, tree, deliver_label, srt_words_by_ch,
        min_shot_duration_s=min_shot_duration_s, max_shot_duration_s=max_shot_duration_s,
        strict_orphans=strict_orphans, strict_micro_shots=strict_micro_shots,
        strict_max_hold=strict_max_hold, srt_aligned_cache=srt_aligned_cache,
    )
    violations.extend(extra_violations)
    violations.extend(_audit_driver_shot_topic_alignment(tree, segments_by_ch, deliver_label, shot_topic_keywords))
    res = _audit_result(violations, checked_anchors=checked)
    if extra_warnings:
        res["warnings"] = extra_warnings
    return res


def _audit_episode_shot_deps_parity(ep_dir: Path, deliver_label: str) -> dict:
    """Offline AST check ensuring every shot module referenced in ChapterXX.SHOTS is declared in episode.json shot_deps."""
    drivers_path = ep_dir / "chapters" / "drivers.py"
    ep_json_path = ep_dir / "episode.json"
    if not drivers_path.is_file() or not ep_json_path.is_file():
        return {"ok": True, "status": "SKIPPED_MISSING", "checked_chapters": 0, "violations": []}
    try:
        ep_data = read_json_file(ep_json_path)
        tree = _parse_ast_cached(drivers_path, filename=str(drivers_path))
    except Exception as exc:
        return {"ok": False, "status": "FAIL", "checked_chapters": 0, "violations": [f"{deliver_label}: parse error: {exc}"]}

    alias_to_rel: dict[str, str] = {}
    for node in getattr(tree, "body", ()):
        if isinstance(node, ast.ImportFrom) and node.module == "chapters":
            for alias in node.names:
                if alias.name.startswith("shots"):
                    alias_to_rel[alias.asname or alias.name] = f"chapters/{alias.name}.py"
        elif isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name.startswith("chapters.shots"):
                    mod_leaf = alias.name.split(".", 1)[1]
                    alias_to_rel[alias.asname or alias.name] = f"chapters/{mod_leaf}.py"

    declared_by_scene: dict[str, set[str]] = {}
    for ch in ep_data.get("chapters") or []:
        if isinstance(ch, dict) and ch.get("scene"):
            declared_by_scene[str(ch["scene"])] = {str(p).replace("\\", "/") for p in (ch.get("shot_deps") or [])}

    violations: list[str] = []
    checked = 0
    for node in getattr(tree, "body", ()):
        if not isinstance(node, ast.ClassDef) or not _CHAPTER_CLASS_RE.match(node.name):
            continue
        checked += 1
        referenced: set[str] = set()
        for stmt in node.body:
            if isinstance(stmt, ast.Assign) and isinstance(stmt.value, (ast.Tuple, ast.List)):
                if any(isinstance(t, ast.Name) and t.id == "SHOTS" for t in stmt.targets):
                    for elt in stmt.value.elts:
                        if isinstance(elt, ast.Attribute) and isinstance(elt.value, ast.Name):
                            if (rel := alias_to_rel.get(elt.value.id)):
                                referenced.add(rel)
        declared = declared_by_scene.get(node.name, set())
        for missing in sorted(referenced - declared):
            violations.append(
                f"{deliver_label}/episode.json {node.name}.shot_deps missing referenced shot module {missing!r}"
            )
    return _audit_result(violations, checked_chapters=checked)


def _audit_title_en_parity(ep_dir, deliver_label):
    """Verify exact cross-file title_en parity and <= 60-char mobile cap across episode metadata files."""
    violations = []
    titles: dict[str, str] = {}

    ep_json_path = ep_dir / "episode.json"
    if ep_json_path.is_file():
        try:
            ep_data = read_json_file(ep_json_path)
            titles["episode.json"] = str(ep_data.get("title_en") or "").strip()
        except Exception as exc:
            violations.append(f"{deliver_label}/episode.json parse error: {exc}")

    raw_ep_cfg = ep_dir / "episode_config.py"
    if raw_ep_cfg.exists() or raw_ep_cfg.is_symlink():
        try:
            resolve_contained_episode_file(ep_dir, "episode_config.py")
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
            loc_data = read_json_file(loc_path)
            titles["localization_manifest.json"] = str(loc_data.get("localized_title") or "").strip()
            if "localized_description" in loc_data:
                violations.extend(_audit_localized_description_parity(loc_data, deliver_label))
        except Exception as exc:
            violations.append(f"{deliver_label}/localization_manifest.json parse error: {exc}")

    for src, val in titles.items():
        if not val:
            violations.append(f"{deliver_label}/{src} has empty English title")
        elif len(val) > MAX_MOBILE_TITLE_EN_CHARS:
            violations.append(f"{deliver_label}/{src} English title length {len(val)} > {MAX_MOBILE_TITLE_EN_CHARS} chars: {val!r}")

    unique_non_empty = {v for v in titles.values() if v}
    if len(unique_non_empty) > 1:
        summary = ", ".join(f"{k}={v!r}" for k, v in sorted(titles.items()))
        violations.append(f"{deliver_label} cross-file title_en mismatch: {summary}")

    return {"ok": not violations, "status": "PASS" if not violations else "FAIL", "titles": titles, "violations": violations}


def _check_shot_class_rtl_division(sf_name, cls, joined_text, div_vars):
    """Generic RTL check: non-commutative division ('÷') inside rtl_row(...) reverses operands."""
    violations = []
    if "÷" in joined_text or div_vars:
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
    return violations


def _check_shot_class_facts_caveats(sf_name, cls, docstring_ids, *, episode_class_auditor=None):
    """Audit a single shot class AST for generic rtl_row division plus optional episode_facts.py rules."""
    names: set[str] = set()
    str_constants: list[tuple[int, str]] = []
    num_constants: list[tuple[int, int | float]] = []
    div_vars: set[str] = set()
    assign_nodes: list[ast.Assign] = []
    for sub in ast.walk(cls):
        if isinstance(sub, ast.Name):
            names.add(sub.id)
        elif isinstance(sub, ast.Assign) and len(sub.targets) == 1 and isinstance(sub.targets[0], ast.Name):
            assign_nodes.append(sub)
        elif isinstance(sub, ast.Constant) and id(sub) not in docstring_ids:
            if isinstance(sub.value, str):
                str_constants.append((getattr(sub, "lineno", cls.lineno), sub.value))
            elif isinstance(sub.value, (int, float)) and not isinstance(sub.value, bool):
                num_constants.append((getattr(sub, "lineno", cls.lineno), sub.value))

    joined_text = " | ".join(v for _, v in str_constants)
    if "÷" in joined_text:
        for sub in assign_nodes:
            if any(isinstance(n, ast.Constant) and isinstance(n.value, str) and "÷" in n.value for n in ast.walk(sub.value)):
                div_vars.add(sub.targets[0].id)

    violations = _check_shot_class_rtl_division(sf_name, cls, joined_text, div_vars)
    if callable(episode_class_auditor):
        violations.extend(
            episode_class_auditor(sf_name, cls.name, cls.lineno, names, str_constants, num_constants, joined_text)
        )
    return violations


def check_episode_facts_caveats(episode_dir=None, repo_root=REPO_ROOT):
    """Reusable offline audit helper verifying episode_facts.py adoption, generic RTL math safety,
    and episode-scoped fact/caveat/parity hooks declared in `videos/<episode>/episode_facts.py`."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    chapters_dir = ep_dir / "chapters"
    violations = []
    if not chapters_dir.is_dir():
        return {"ok": True, "checked_files": 0, "violations": []}

    facts_mod = load_episode_facts(ep_dir.name, repo_root=root, required=False)
    if facts_mod is None:
        facts_mod = load_episode_facts(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
    file_auditor = getattr(facts_mod, "audit_shot_file_facts", None) if facts_mod is not None else None
    class_auditor = getattr(facts_mod, "audit_shot_class_facts", None) if facts_mod is not None else None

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

        if callable(file_auditor):
            violations.extend(file_auditor(sf.name, snap["str_constants"]))

        for cls in tree.body:
            if isinstance(cls, ast.ClassDef):
                violations.extend(
                    _check_shot_class_facts_caveats(sf.name, cls, docstring_ids, episode_class_auditor=class_auditor)
                )

    return {"ok": not violations, "checked_files": len(shot_files), "violations": violations}


def _wrap_preview_audit(res, *, strict, force_fail=False):
    """Wrap preview/visual audit dicts with strict FAIL vs non-strict WARN status."""
    if strict or force_fail:
        return {**res, "status": "PASS" if res["ok"] else "FAIL"}
    return {**res, "ok": True, "status": "PASS" if res["ok"] else "WARN", "warnings": list(res["violations"]), "violations": []}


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
        div_violations.append(f"cross-chapter photo reuse: {rel_path} referenced in {', '.join(info.get('shots') or [])}")
    return {**div_audit, "ok": not div_violations, "status": "PASS" if not div_violations else "FAIL", "violations": div_violations}


def _audit_delivery_branding_and_pacing(
    root: Path,
    ep_dir: Path,
    *,
    precomputed_channel_branding=None,
    precomputed_retention_pacing=None,
) -> tuple[dict, dict]:
    """Run or reuse channel branding and retention pacing gates for live delivery readiness."""
    is_canonical = root.resolve() == REPO_ROOT.resolve()
    if precomputed_channel_branding is not None:
        branding_res = dict(precomputed_channel_branding)
    elif is_canonical or (root / "assets" / "brand").is_dir():
        branding_res = check_channel_branding(repo_root=root)
    else:
        branding_res = {"name": "channel_branding", "ok": True, "status": "SKIPPED_MISSING", "violations": []}

    chapters_dir = ep_dir / "chapters"
    has_shots = (
        (chapters_dir.is_dir() and any(chapters_dir.glob("shots*.py")))
        or any(root.glob("shots*.py"))
    )
    if precomputed_retention_pacing is not None:
        pacing_res = dict(precomputed_retention_pacing)
    elif is_canonical or has_shots:
        pacing_res = check_retention_pacing(repo_root=root, episode_dir=ep_dir)
    else:
        pacing_res = {"name": "retention_pacing", "ok": True, "status": "SKIPPED_MISSING", "violations": []}
    return branding_res, pacing_res


def _qcl_prepare_delivery_clips_and_previews(
    ep_dir: Path,
    root: Path,
    *,
    require_clips: bool,
    check_clip_ocr: bool | None,
    precomputed_clips_audit,
) -> tuple[dict, dict, dict, list[str]]:
    clips_res = (
        dict(precomputed_clips_audit) if (precomputed_clips_audit is not None and not require_clips and check_clip_ocr is not True)
        else audit_clips_directory(
            episode_dir=ep_dir, repo_root=root, require_exists=bool(require_clips),
            require_full_coverage=bool(require_clips), include_visual_qc=True,
            check_clip_ocr=check_clip_ocr,
        )
    )
    clips_dir = clips_res.get("clips_dir", str(ep_dir / "clips"))
    checked_count = clips_res.get("checked_count", 0)
    vis_qc_res = clips_res.pop("visual_qc", None) or {"ok": True, "checked_count": checked_count, "images_dir": clips_dir, "violations": []}
    legacy_preview_violations = [v for v in clips_res["violations"] if "Legacy duplicate directory" in v]
    preview_violations = list(legacy_preview_violations) + [
        f"{f['file']}: preview dimensions {f['width']}x{f['height']} != expected HD {EXPECTED_PREVIEW_SIZE[0]}x{EXPECTED_PREVIEW_SIZE[1]}"
        for f in clips_res.get("non_hd_files", [])
    ]
    preview_res = {"ok": not preview_violations, "checked_count": checked_count, "images_dir": clips_dir, "violations": preview_violations}
    return clips_res, vis_qc_res, preview_res, legacy_preview_violations


def check_live_delivery_readiness(
    root_dir=REPO_ROOT, episode_dir=None, *, require_stems=False, strict_previews=False, require_clips=False,
    strict_sync=False, require_hydrated=False, check_clip_ocr=None, static_only=False,
    require_runtime_encoders=False, require_runtime_components=False, precomputed_clips_audit=None,
    precomputed_freshness_audit=None, precomputed_standards_readiness=None, precomputed_editorial_bidi_hygiene=None,
    precomputed_static_ast=None, precomputed_portraits_audit=None, precomputed_episode_facts_audit=None,
    precomputed_camera_hud_contracts=None, precomputed_main_title_scale_band=None, precomputed_media_manifest=None,
    precomputed_channel_branding=None, precomputed_retention_pacing=None,
):
    """Offline audit of live episode delivery (`videos/<episode>/`) and `plan/` artifacts on disk."""
    root = Path(root_dir)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    try:
        deliver_label = ep_dir.relative_to(root).as_posix()
    except ValueError:
        deliver_label = ep_dir.name
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)

    root_dist_violations = ["Forbidden root dist/ directory exists; episode deliverables must live under videos/<episode>/"] if (root / "dist").exists() else []
    thumb_res, thumb_data, variant_a_questions = _audit_thumbnails_manifest(root, ep_dir, deliver_label, plugin)
    stems_res, wav_count = _audit_stems_wav(ep_dir, deliver_label, require_stems=require_stems)
    clips_res, vis_qc_res, preview_res, legacy_preview_violations = _qcl_prepare_delivery_clips_and_previews(
        ep_dir, root, require_clips=require_clips, check_clip_ocr=check_clip_ocr, precomputed_clips_audit=precomputed_clips_audit,
    )

    def _reuse_or(pre, fn):
        return dict(pre) if pre is not None else fn()

    eff_strict_sync = bool(strict_sync or strict_previews)
    static_ast_res = _reuse_or(precomputed_static_ast, lambda: audit_static_scene_and_rtl_ast(episode_dir=ep_dir, repo_root=root))
    camera_hud_res = _reuse_or(precomputed_camera_hud_contracts, lambda: check_camera_and_hud_contracts(repo_root=root))
    branding_res, pacing_res = _audit_delivery_branding_and_pacing(
        root, ep_dir, precomputed_channel_branding=precomputed_channel_branding, precomputed_retention_pacing=precomputed_retention_pacing,
    )
    manifest_res = _reuse_or(precomputed_media_manifest, lambda: check_media_manifest_native_resolution(
        repo_root=root, episode=ep_dir.name, require_provenance=True, min_source_width=MIN_MANIFEST_NATIVE_WIDTH,
        min_source_height=MIN_MANIFEST_NATIVE_HEIGHT, min_aspect_ratio=1.25 if strict_previews else None,
        warn_min_aspect_ratio=None if strict_previews else 1.25, require_screening_passed=True,
        min_native_8k_ratio=CANONICAL_MANIFEST_NATIVE_8K_RATIO if root.resolve() == REPO_ROOT.resolve() else MIN_MANIFEST_NATIVE_8K_RATIO,
        require_hydrated=bool(require_hydrated),
    ))
    freshness_res = _reuse_or(precomputed_freshness_audit, lambda: check_clip_freshness(
        episode_dir=ep_dir, repo_root=root, strict=True,
        precomputed_logo_palettes=(vis_qc_res.get("logo_palettes") if isinstance(vis_qc_res, dict) else None),
    ))
    try:
        ep_shot_cuts = _extract_episode_shot_cuts(ep_dir.name, repo_root=root) or None
    except Exception:
        ep_shot_cuts = None
    checks = {
        "no_root_dist_dir": {"ok": not root_dist_violations, "violations": root_dist_violations},
        "thumbnails_manifest": thumb_res,
        "metadata_seo": _audit_metadata_seo(ep_dir, deliver_label, variant_a_questions),
        "sources_export": _audit_sources_export(root, strict_lint=True, episode_dir=ep_dir),
        "localization_and_kit": _audit_localization_and_kit(ep_dir, deliver_label, _loc_publish_mod, strict_sync=eff_strict_sync),
        "stems_wav": stems_res,
        "captions_readability": check_captions_readability(ep_dir, shot_cuts=ep_shot_cuts),
        "no_shorts_artifacts": _audit_no_shorts_artifacts(root, ep_dir, ep_dir, deliver_label),
        "shot_previews_hd": _wrap_preview_audit(preview_res, strict=strict_previews, force_fail=bool(legacy_preview_violations)),
        "clips_hd": clips_res,
        "media_manifest_native": manifest_res,
        "shot_photo_diversity": _audit_shot_photo_diversity_gate(ep_dir.name, root),
        "portraits": _reuse_or(precomputed_portraits_audit, lambda: audit_portraits(episode=ep_dir.name, repo_root=root, cache_path=root / "build" / f"qc_portrait_audit_cache_{ep_dir.name}.json")),
        "clip_freshness": freshness_res,
        "youtube_thumb_upload_limit": _audit_youtube_thumb_upload_limit(root, ep_dir, thumb_data),
        "upload_8k60_checklist": check_8k60_upload_checklist_parity(ep_dir),
        "visual_qc_heuristics": _wrap_preview_audit(vis_qc_res, strict=strict_previews),
        "static_ast_scene_rtl": {**static_ast_res, "status": "PASS" if static_ast_res["ok"] else "FAIL"},
        "camera_and_hud_contracts": {**camera_hud_res, "status": "PASS" if camera_hud_res["ok"] else "FAIL"},
        "channel_branding": {**branding_res, "status": branding_res.get("status") or ("PASS" if branding_res["ok"] else "FAIL")},
        "retention_pacing": {**pacing_res, "status": pacing_res.get("status") or ("PASS" if pacing_res["ok"] else "FAIL")},
        "main_title_scale_band": _reuse_or(precomputed_main_title_scale_band, lambda: audit_main_title_scale_band(episode_dir=ep_dir, repo_root=root)),
        "editorial_bidi_hygiene": _reuse_or(precomputed_editorial_bidi_hygiene, lambda: audit_episode_editorial_and_bidi_hygiene(episode_dir=ep_dir, repo_root=root)),
        "episode_facts_caveats": _reuse_or(precomputed_episode_facts_audit, lambda: check_episode_facts_caveats(ep_dir, repo_root=root)),
        "standards_readiness": _reuse_or(
            precomputed_standards_readiness,
            lambda: check_standards_readiness(
                episode_dir=ep_dir,
                repo_root=root,
                require_runtime_encoders=bool(require_runtime_encoders and not static_only),
                require_runtime_components=bool(require_runtime_components and not static_only),
            ),
        ),
        "caption_compiler_dry_run": _audit_caption_compiler_dry_run(root, ep_dir, deliver_label, _loc_publish_mod),
        "script_manifest_parity": _audit_script_manifest_parity(ep_dir, deliver_label, _loc_publish_mod),
        "driver_word_cues": _audit_driver_word_cues(ep_dir, deliver_label),
        "shot_deps_manifest_parity": _audit_episode_shot_deps_parity(ep_dir, deliver_label),
        "title_en_parity": _audit_title_en_parity(ep_dir, deliver_label),
    }
    if static_only:
        std_rec = checks["standards_readiness"]
        std_warns = list(std_rec.get("warnings") or [])
        if std_rec.get("runtime_ui_tracks_skipped"):
            std_warns.append("manim runtime UI track contrast skipped by --static-only opt-in")
        if std_warns:
            std_rec["warnings"] = std_warns
    all_violations = [v for rec in checks.values() for v in (rec.get("violations") or [])]
    ok = not all_violations
    return {
        "name": "live_delivery_readiness", "ok": ok, "static_only": bool(static_only),
        "detail": f"Live delivery readiness passed ({len(checks)} checks, {wav_count} WAV stem(s) audited)" if ok else f"Live delivery readiness failed with {len(all_violations)} violation(s)",
        "checks": checks, "violations": all_violations,
    }


def format_live_delivery_report(audit):
    """Format the offline live delivery readiness audit for console output."""
    status = "PASS" if audit["ok"] else "FAIL"
    lines = ["-" * 72, f"LIVE DELIVER AUDIT: {status} ({len(audit['violations'])} violation(s))", "-" * 72]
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
    ep_dir = _resolve_ep_dir(episode_dir, root)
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


def check_clips_and_covers(*, episode_dir=None, repo_root=REPO_ROOT, check_freshness=True, check_clip_ocr=None):
    """Verify HD clips/ (1280x720) and thumbnails/manifest.json covers for the target episode."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    violations: list[str] = []

    clips_audit = audit_clips_directory(
        episode_dir=ep_dir,
        repo_root=root,
        require_exists=True,
        require_full_coverage=False,
        include_visual_qc=True,
        check_clip_ocr=check_clip_ocr,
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
            tdata = read_json_file(thumb_manifest)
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


def _qc_run_root_pytest_check(root: Path, *, env, extra_pytest_args, run_fn) -> dict:
    """Execute unified root `tests/test_*.py` suites and return the quality-gate check dict."""
    root_suites = discover_root_test_suites(root)
    pytest_cmd = discover_pytest_command()
    if pytest_cmd is None:
        return {"name": "root_pytest", "ok": False, "detail": "pytest interpreter not found in current Python environment or PATH"}
    unified_cmd = [*pytest_cmd, "-v", *[str(root / suite) for suite in root_suites], *extra_pytest_args]
    res_all = run_fn(unified_cmd, cwd=str(root), env=env, timeout=DEFAULT_PYTEST_TIMEOUT)
    root_ok = len(root_suites) > 0 and res_all.returncode == 0
    pytest_out = f"{getattr(res_all, 'stdout', '') or ''}\n{getattr(res_all, 'stderr', '') or ''}"
    n_passed, n_skipped = _parse_pytest_counts(pytest_out)
    max_pytest_pts = int(QUALITY_WEIGHTS.get("root_pytest", 25))
    pts_override = None
    if root_ok and n_skipped > 0:
        pts_override = min(max_pytest_pts - 1, max(0, int(round(max_pytest_pts * n_passed / max(1, n_passed + n_skipped)))))
        root_ok = False
        detail = f"{n_passed} passed, {n_skipped} skipped ({pts_override}/{max_pytest_pts}; 0 skips required for full credit)"
    elif root_ok:
        detail = (
            f"All {len(root_suites)} root pytest suites passed ({n_passed} passed, 0 skipped)"
            if n_passed > 0
            else f"All {len(root_suites)} root pytest suites passed (unified run)"
        )
    else:
        detail = "No root tests/test_*.py suites discovered" if not root_suites else f"Unified pytest exited with code {res_all.returncode}"
    return {
        "name": "root_pytest", "ok": root_ok, "points_override": pts_override,
        "passed_count": n_passed, "skipped_count": n_skipped, "detail": detail,
    }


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
    check_clip_ocr=None,
    episode_dir=None,
    repo_root=REPO_ROOT,
    run_fn=_run_subprocess,
):
    """Run all quality gate dimensions and return the deterministic 0-100 score report."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    clips_and_covers_res = check_clips_and_covers(episode_dir=ep_dir, repo_root=root, check_clip_ocr=check_clip_ocr)
    standards_res = check_standards_readiness(episode_dir=ep_dir, repo_root=root)
    editorial_res = audit_episode_editorial_and_bidi_hygiene(episode_dir=ep_dir, repo_root=root)
    brand_res = check_channel_branding(repo_root=root)
    contract_res = check_episode_contract(episode_dir=ep_dir, repo_root=root)
    static_ast_res = audit_static_scene_and_rtl_ast(episode_dir=ep_dir, repo_root=root)
    portraits_res = audit_portraits(
        episode=ep_dir.name,
        repo_root=root,
        cache_path=root / "build" / f"qc_portrait_audit_cache_{ep_dir.name}.json",
    )
    episode_facts_res = check_episode_facts_caveats(ep_dir, repo_root=root)
    c2pa_audit_summary, ssimulacra2_summary = _audit_c2pa_and_ssimulacra2_gates(
        ep_dir, c2pa_policy=c2pa_policy, reference_clips_dir=reference_clips_dir,
    )

    if not (standards_res["ok"] and editorial_res["ok"] and brand_res["ok"]):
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
        clips_and_covers_res, c2pa_audit_summary, ssimulacra2_summary, c2pa_policy=c2pa_policy,
    )

    camera_hud_res = check_camera_and_hud_contracts(repo_root=root)
    pacing_res = check_retention_pacing(repo_root=root, episode_dir=ep_dir)
    wcag_res = (
        check_wcag_contrast(precomputed_wcag_30=standards_res.get("wcag_3_0"))
        if check_wcag_contrast is _DEFAULT_CHECK_WCAG_CONTRAST
        else check_wcag_contrast()
    )
    checks = [
        wcag_res,
        camera_hud_res,
        pacing_res,
        contract_res,
        check_core_and_smoke(
            shots=shots, modified_only=modified_only, all_smoke=all_smoke,
            base_ref=base_ref, flash_videos=flash_videos, repo_root=root,
        ),
        clips_and_covers_res,
        c2pa_check,
        _qc_run_root_pytest_check(root, env=env, extra_pytest_args=extra_pytest_args, run_fn=run_fn),
    ]

    rep = compute_quality_score(checks)
    rep.update({
        "standards_readiness": standards_res,
        "editorial_bidi_hygiene": editorial_res,
        "brand_assets_qc": brand_res,
        "c2pa_provenance_audit": c2pa_audit_summary,
        "ssimulacra2_audit": ssimulacra2_summary,
        "_clips_audit": clips_and_covers_res.get("clips_audit"),
        "_freshness_audit": clips_and_covers_res.get("freshness_audit"),
        "_camera_hud_contracts": camera_hud_res,
        "_static_ast": static_ast_res,
        "_portraits_audit": portraits_res,
        "_episode_facts_audit": episode_facts_res,
        "_channel_branding": brand_res,
        "_retention_pacing": pacing_res,
    })
    return rep


def _run_qc_subcommands(args, ep_dir):
    """Execute all requested standalone QC CLI modes, write --score-json, and exit with aggregate status."""
    ran_results: dict[str, object] = {}
    overall_ok = True

    if getattr(args, "smoke_providers", False):
        smoke_rep = _media_selector_mod.smoke_test_media_providers()
        print(json.dumps(smoke_rep, ensure_ascii=False, indent=2))
        ran_results["smoke_providers"] = smoke_rep
        overall_ok &= smoke_rep.get("passing_providers", 0) > 0 and bool(smoke_rep.get("all_api_hosts_allowlisted"))

    if args.inspect_export:
        export_results = [
            inspect_export_media(
                vp, profile=args.export_profile, reference_video=args.reference_video,
                vmaf_model=args.vmaf_model, phone_model=bool(getattr(args, "vmaf_phone_model", False)),
                c2pa_policy=args.c2pa_policy,
            )
            for vp in args.inspect_export
        ]
        all_ok = all(r["ok"] for r in export_results)
        export_payload = {"ok": all_ok, "results": export_results}
        print(json.dumps(export_payload, ensure_ascii=False, indent=2))
        ran_results["inspect_export"] = export_payload
        overall_ok &= all_ok

    if args.check_png:
        logo_ref = REPO_ROOT / "assets" / "brand" / "logo_nobg.png"
        png_audit = audit_rendered_pngs(
            args.check_png, check_logo_palette=logo_ref.is_file(),
            logo_reference_path=logo_ref if logo_ref.is_file() else None,
        )
        print(json.dumps(png_audit, ensure_ascii=False, indent=2))
        ran_results["check_png"] = png_audit
        overall_ok &= bool(png_audit["ok"])

    if args.audit_clips:
        print("=" * 72 + "\nAlfarqadi Institutional Arabic Manim Pipeline — Canonical HD clips/ Audit\n" + "=" * 72)
        clips_audit = audit_clips_directory(
            episode_dir=ep_dir, repo_root=REPO_ROOT, require_exists=True,
            require_full_coverage=bool(args.require_full_clips_coverage), include_visual_qc=True,
            check_clip_ocr=getattr(args, "check_clip_ocr", None),
        )
        vis_audit = clips_audit.get("visual_qc") or {"ok": True, "violations": []}
        freshness_audit = check_clip_freshness(
            episode_dir=ep_dir, repo_root=REPO_ROOT, strict=True,
            precomputed_logo_palettes=(vis_audit.get("logo_palettes") if isinstance(vis_audit, dict) else None),
        )
        clips_audit["freshness"] = freshness_audit
        for sub in (vis_audit, freshness_audit):
            if not sub.get("ok"):
                clips_audit["violations"].extend(sub.get("violations") or [])
                clips_audit["ok"], clips_audit["status"] = False, "FAIL"
        print(format_clips_audit_report(clips_audit))
        print(f"\n[CLIPS AUDIT FAILED] {len(clips_audit['violations'])} violation(s) found." if not clips_audit["ok"] else "\n[CLIPS AUDIT PASSED] Canonical HD clips/ verified.")
        ran_results["audit_clips"] = clips_audit
        overall_ok &= bool(clips_audit["ok"])

    if args.audit_deliver:
        print("=" * 72 + "\nAlfarqadi Institutional Arabic Manim Pipeline — Live Delivery Readiness Audit\n" + "=" * 72)
        is_static_only = bool(getattr(args, "static_only", False))
        audit = check_live_delivery_readiness(
            root_dir=REPO_ROOT, episode_dir=ep_dir, require_stems=bool(args.require_stems),
            strict_previews=bool(args.strict_previews), require_clips=bool(args.require_clips),
            require_hydrated=bool(args.require_hydrated),
            check_clip_ocr=getattr(args, "check_clip_ocr", None),
            static_only=is_static_only,
            require_runtime_encoders=not is_static_only,
            require_runtime_components=not is_static_only,
        )
        print(format_live_delivery_report(audit))
        print(
            f"\n[DELIVER AUDIT FAILED] {len(audit['violations'])} live delivery violation(s) found."
            if not audit["ok"]
            else "\n[DELIVER AUDIT PASSED] All live episode delivery & plan/ readiness checks passed."
        )
        ran_results["audit_deliver"] = audit
        overall_ok &= bool(audit["ok"])

    if not ran_results:
        return False
    if args.score_json:
        json_payload = next(iter(ran_results.values())) if len(ran_results) == 1 else {"ok": overall_ok, "subcommands": ran_results}
        atomic_write_json(args.score_json, json_payload)
    if not overall_ok:
        sys.exit(1)
    return True


def main(argv=None):
    args = parse_args(argv)
    ep_dir = resolve_episode_dir(args.episode, repo_root=REPO_ROOT)
    if _run_qc_subcommands(args, ep_dir):
        return

    env = build_qc_env(shots=args.shots, modified_only=args.modified_only, all_smoke=args.all_smoke, base_ref=args.base_ref)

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
        check_clip_ocr=getattr(args, "check_clip_ocr", None),
        episode_dir=ep_dir,
        repo_root=REPO_ROOT,
    )
    cached_clips_audit = report.pop("_clips_audit", None)
    cached_freshness_audit = report.pop("_freshness_audit", None)
    cached_camera_hud = report.pop("_camera_hud_contracts", None)
    cached_static_ast = report.pop("_static_ast", None)
    cached_portraits_audit = report.pop("_portraits_audit", None)
    cached_episode_facts_audit = report.pop("_episode_facts_audit", None)
    cached_channel_branding = report.pop("_channel_branding", None)
    cached_retention_pacing = report.pop("_retention_pacing", None)

    print(format_quality_score_report(report))

    live_audit = check_live_delivery_readiness(
        root_dir=REPO_ROOT,
        episode_dir=ep_dir,
        require_hydrated=bool(args.require_hydrated),
        check_clip_ocr=getattr(args, "check_clip_ocr", None),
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
        precomputed_channel_branding=cached_channel_branding,
        precomputed_retention_pacing=cached_retention_pacing,
    )
    print(format_live_delivery_report(live_audit))
    report["live_audit"] = live_audit

    if args.score_json:
        atomic_write_json(args.score_json, report)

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
