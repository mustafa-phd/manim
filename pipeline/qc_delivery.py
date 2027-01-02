"""Delivery readiness, standards, APCA/WCAG, captions, and metadata QC audits."""
from __future__ import annotations

import ast
import contextlib
import importlib
import importlib.util
import io
import json
import re
import shutil
import site
import subprocess
import sys
import tempfile
from collections.abc import Mapping
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass
from pathlib import Path
from typing import Any

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components import tokens as _theme_tokens
from components.cues import (
    align_chapters_word_cues as _align_chapters_word_cues,
    align_word_cues_to_words as _align_word_cues_to_words,
    next_shot_boundary as next_shot_boundary,
)
from components.tokens import (
    APCA_LC_BODY as _TOKENS_APCA_LC_BODY,
    APCA_LC_FLUENT_BODY as _TOKENS_APCA_LC_FLUENT_BODY,
    APCA_LC_LARGE as _TOKENS_APCA_LC_LARGE,
    MAIN_TITLE_DEFAULT_PT as MAIN_TITLE_DEFAULT_PT,
    MAIN_TITLE_MAX_PT as MAIN_TITLE_MAX_PT,
    MAIN_TITLE_MIN_PT as MAIN_TITLE_MIN_PT,
)
from pipeline import audio_master as _audio_master_mod
from pipeline import captions as _captions_mod
from pipeline import localization_and_publish as _loc_publish_mod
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
    MAX_CAPTION_DUR_S,
    MAX_CHAPTER_TITLE_CHARS,
    MAX_CHAPTER_TITLE_WORDS,
    MAX_YT_DESCRIPTION_CHARS,
    MAX_YT_TAGS_CHARS as MAX_YT_TAGS_CHARS,
    MAX_YT_THUMBNAIL_BYTES as MAX_YT_THUMBNAIL_BYTES,
    MAX_YT_TITLE_CHARS,
    MIN_CAPTION_DUR_S,
    MIN_CAPTION_GAP_S,
    MIN_MANIFEST_NATIVE_8K_RATIO,
    MIN_MANIFEST_NATIVE_HEIGHT,
    MIN_MANIFEST_NATIVE_WIDTH,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffprobe_json as _common_ffprobe_json,
    parse_ast_cached as _parse_ast_cached,
    project_export_profile,
    read_json_file,
    run_subprocess as _common_run_subprocess,
    safe_int as _safe_int,
    safe_open_image,
)
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    find_sources_qa_leaks as _find_sources_qa_leaks,
    is_bare_homepage_url as _is_bare_homepage_url,
    load_episode_config,
    load_episode_facts,
    load_episode_plugin,
    resolve_contained_episode_file,
    resolve_episode_dir,
    resolve_episode_script_path,
)
from pipeline.localization_and_publish import (
    audit_localized_description_parity as _audit_localized_description_parity,
    audit_youtube_paste_readiness as _audit_youtube_paste_readiness,
    extract_metadata_seo_section as _extract_metadata_seo_section,
    extract_primary_title_and_opening as _extract_primary_title_and_opening,
    extract_tags_from_metadata as _extract_tags_from_metadata,
    validate_youtube_upload_limits,
)
from pipeline.qc_core import (
    FORBIDDEN_GOOGLE_SPELLING_RE as _FORBIDDEN_GOOGLE_SPELLING_RE,
    VALID_C2PA_POLICIES as VALID_C2PA_POLICIES,
    inspect_c2pa_jumbf as _inspect_c2pa_jumbf,
    iter_episode_term_rules,
)
from pipeline.qc_visual import (
    DEFAULT_INDIGO_BG_RGB,
    EXPECTED_PREVIEW_SIZE,
    SAFE_MARGIN_SIDE_FRAC,
    SAFE_MARGIN_STANDARDS,
    SAFE_WIDTH_FRAC,
    THUMBNAIL_PNG_WORKERS,
    _DEFAULT_EPISODE_PLUGIN,
    _audit_result,
    _call_func_name,
    _call_has_truthy_lint_ignore_kw,
    _get_chapter_ast_snapshot,
    _is_portable_repo_posix_path,
    _is_truthy_lint_ignore_expr,
    _resolve_ep_dir,
    _strip_diacritics_tokens,
    audit_clips_directory,
    audit_episode_editorial_and_bidi_hygiene,
    audit_main_title_scale_band,
    audit_portraits,
    audit_static_scene_and_rtl_ast,
    check_clip_freshness,
    check_media_manifest_native_resolution,
)
from pipeline.shot_discovery import (
    extract_episode_shot_cuts as _extract_episode_shot_cuts,
)

_bootstrap_cli_package(__package__, __file__)

DEFAULT_SOURCES_TIMEOUT = 60
MAX_CAPTION_LINES = 2
MAX_CAPTION_CHARS_PER_LINE = 42
MAX_CAPTION_CPS = 17.0
MAX_EN_CAPTION_CHARS_PER_LINE = 42
MAX_EN_CAPTION_CPS = 17.0
MAX_SDH_GAP_S = 900.0
MAX_STATIC_HOLD_SECONDS = 4.0
STRICT_HOLD_SHOT_FILES = (
    tuple(_DEFAULT_EPISODE_PLUGIN.strict_hold_shot_files)
    if _DEFAULT_EPISODE_PLUGIN is not None
    else ()
)
STRICT_STATIC_HOLD_SECONDS = 1.0
MAX_MOBILE_TITLE_EN_CHARS = 60
REQUIRED_THUMB_BG = "#12002B"
SAFE_MARGIN_MAX_X = 5.69
SAFE_MARGIN_MAX_Y = 3.20
SAFE_MARGIN_MIN_Y = -3.20
LOSSLESS_IMAGE_FORMAT = "PNG"
EXPERIMENTAL_IMAGE_FORMATS = ("JXL", "AVIF")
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
_URL_RE = re.compile(r"https?://[^\s\)\]>»\"'`]+")
_ARABIC_CUE_PUNCT = "،.؛:؟!«»()[]—-\"'"
_CHAPTER_CLASS_RE = re.compile(r"^Chapter(\d+)$")
_CH_WORD_CUES_NAME_RE = re.compile(r"^CH(\d+)_WORD_CUES$")
_BEAT_CUE_KEY_RE = re.compile(r"^(.+?)([.:])beat(\d+)$")
_HEX_COLOR_RE = re.compile(r"#[0-9A-Fa-f]{6}")
_STEP_CUE_KEY_RE = re.compile(r"^(?:[Ss]\d+[A-Za-z]?\d*[:.]|ch\d+\.)")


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

_REVEAL_BODY_FUNCS = ("_reveal_show_body", "_reveal_cued_body", "reveal_graph_body", "_reveal_linear_body",)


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
                isinstance(n, ast.Call) and (_call_func_name(n) or "") in ("complete_revealed_cue", "_maybe_fire_extra_focus_cue")
                for n in ast.walk(fn_node)
            )
            if not has_hook:
                violations.append(
                    f"components/shot_helpers.py {fn_name} missing complete_revealed_cue hook for extra_cues focus pushes"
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
    """Verify no `RETENTION_BEATS` cue causes `next_shot_boundary` to skip the next shot's first cue."""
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
                bound = next_shot_boundary(sc, consumed, shot_id=prev_s["raw_id"])
            else:
                bound = next_shot_boundary(sc, consumed, shot_prefixes=(f"{prev_s['owner']}.",))
            checks += 1
            if bound is None or float(bound) > next_t + 1e-4:
                b_txt = "None" if bound is None else f"{float(bound):.3f}s"
                violations.append(
                    f"{drivers_name} {ch_id}:{next_ck} retention beat causes next_shot_boundary overrun "
                    f"({b_txt} > {next_t:.3f}s) from {prev_s['raw_id']} to {next_s['raw_id']}"
                )
            elif float(bound) < next_t - 1e-4:
                violations.append(
                    f"{drivers_name} {ch_id}:{next_ck} premature next_shot_boundary truncation "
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
        if "is_overlay_cue_key" in budget_calls or "is_overlay_cue_key" in budget_calls:
            violations.append(
                "components/shot_helpers.py _derive_live_beats_budget excludes overlay cues via is_overlay_cue_key"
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
            has_adaptive = "_play_linear_concurrent_segment" in calls and ("next_shot_boundary" in calls or "next_shot_boundary" in calls)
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


def _norm_caption_cue_text(lines: list[str]) -> str:
    return "\n".join(_BIDI_CTRL_RE.sub("", ln).strip() for ln in lines)


def _audit_srt_vtt_caption_track(
    fpath: Path,
    fname: str,
    lang: str,
    is_vtt: bool,
    *,
    d_name: str,
    shot_cuts,
    timeline_duration_s: float | None,
    parity_tracks: dict[str, list[tuple[str, list[tuple[float, float, str]]]]],
    violations: list[str],
) -> None:
    cap_mod = _captions_mod
    orphan_punct = "،.,؟?!؛:…\"'»«)]}"
    raw_text, prefix = fpath.read_text(encoding="utf-8"), f"{d_name}/{fname}"
    if is_vtt and (vtt_errs := _validate_vtt_headers(raw_text, expected_language=lang)):
        violations.extend(f"{prefix}: {err}" for err in vtt_errs[:5])

    cues = [(float(c["start"]), float(c["end"]), list(c["lines"])) for c in _parse_subtitles_canonical(raw_text)]
    if not cues:
        violations.append(f"{prefix}: contains zero timed cues")
        return

    parity_tracks[lang].append((fname, [(s, e, _norm_caption_cue_text(lines)) for s, e, lines in cues]))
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
            if lang == "ar" and vln and (toks := vln.split()) and toks[-1].rstrip(orphan_punct) in cap_mod.NO_LINE_END:
                violations.append(f"{cpref} line {li}: line ends on banned orphan word {toks[-1]!r}")
        if dur > 0:
            if dur < MIN_CAPTION_DUR_S - 1e-3:
                violations.append(f"{cpref}: duration {dur:.3f}s < min {MIN_CAPTION_DUR_S:.3f}s")
            if dur > MAX_CAPTION_DUR_S + 1e-3:
                violations.append(f"{cpref}: duration {dur:.3f}s > max {MAX_CAPTION_DUR_S:.3f}s")
            if (cps := sum(len(vln) for vln in visible_lines) / dur) > max_cps + 0.05:
                violations.append(f"{cpref}: reading speed {cps:.1f} CPS > max {max_cps:.1f}")
        if timeline_duration_s is not None and end_s > timeline_duration_s + 1e-3:
            violations.append(f"{cpref}: end {end_s:.3f}s exceeds episode timeline {timeline_duration_s:.3f}s")

    _val_cues, val_problems = cap_mod.validate_file(
        fpath, max_cpl=max_chars, max_cps=max_cps, min_dur=MIN_CAPTION_DUR_S,
        max_dur=MAX_CAPTION_DUR_S, gap=MIN_CAPTION_GAP_S,
        require_rtl_marks=(lang == "ar"), check_line_end=(lang == "ar"), shot_cuts=shot_cuts,
        max_total_s=timeline_duration_s,
    )
    for cue_idx, msg in val_problems:
        if not any(f"{prefix} cue {cue_idx}:" in existing and msg in existing for existing in violations):
            violations.append(f"{prefix} cue {cue_idx}: validate_file: {msg}")


def _audit_caption_cross_format_parity(
    d_name: str,
    parity_tracks: dict[str, list[tuple[str, list[tuple[float, float, str]]]]],
    violations: list[str],
) -> None:
    for _lang, tracks in parity_tracks.items():
        if len(tracks) < 2:
            continue
        ref_name, ref_cues = tracks[0]
        for cmp_name, cmp_cues in tracks[1:]:
            if len(cmp_cues) != len(ref_cues):
                violations.append(
                    f"{d_name}/{cmp_name}: cross-format parity cue count mismatch vs {ref_name} "
                    f"({len(cmp_cues)} != {len(ref_cues)})"
                )
                continue
            for idx, ((rs, re_, rt), (cs, ce, ct)) in enumerate(zip(ref_cues, cmp_cues), start=1):
                if abs(rs - cs) > 0.005 or abs(re_ - ce) > 0.005:
                    violations.append(
                        f"{d_name}/{cmp_name} cue {idx}: cross-format timestamp drift vs {ref_name} "
                        f"({cs:.3f}..{ce:.3f}s != {rs:.3f}..{re_:.3f}s)"
                    )
                    break
                if rt != ct:
                    violations.append(
                        f"{d_name}/{cmp_name} cue {idx}: cross-format normalized text mismatch vs {ref_name}"
                    )
                    break


def check_captions_readability(deliver_dir, *, shot_cuts=None):
    """Validate main 16:9 caption readability via `pipeline.captions.validate_file` + strict gap/CPS/VTT/parity checks."""
    cap_mod = _captions_mod
    d_dir = Path(deliver_dir)
    captions_dir = d_dir / "captions" if (d_dir / "captions").is_dir() else d_dir
    violations, files_checked = [], []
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

    for fname, lang, is_vtt in (
        ("captions.ar.vtt", "ar", True), ("captions.en.vtt", "en", True),
        ("captions.ar.srt", "ar", False), ("captions.en.srt", "en", False),
    ):
        if (fpath := captions_dir / fname).is_file():
            files_checked.append(fname)
            _audit_srt_vtt_caption_track(
                fpath, fname, lang, is_vtt, d_name=d_dir.name, shot_cuts=shot_cuts,
                timeline_duration_s=timeline_duration_s, parity_tracks=parity_tracks, violations=violations,
            )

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
                    (ttml_name, [(float(c["start"]), float(c["end"]), _norm_caption_cue_text(list(c["lines"]))) for c in ttml_cues])
                )
            ttml_prefix = f"{d_dir.name}/{ttml_name}"
            for cue_idx, msg in ttml_val_problems:
                if not any(ttml_prefix in existing and msg in existing for existing in violations):
                    violations.append(f"{ttml_prefix} cue {cue_idx}: validate_file: {msg}")

    _audit_caption_cross_format_parity(d_dir.name, parity_tracks, violations)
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


_DEFAULT_VERIFIED_PCT_ALLOWLIST: frozenset[str] = frozenset(
    {
        "0%", "0.5%", "1%", "2%", "2.75%", "6%", "10%", "15%", "20%", "21%",
        "43.6%", "56.4%", "79%", "80%", "88%", "94%", "100%",
    }
)
_FORBIDDEN_GTMI_PCT_RE = re.compile(r"\b(?:46\.42?|99\.64|91\.40?)\s*[%٪]")
_SHOT_PCT_LITERAL_RE = re.compile(r"\b(\d+(?:\.\d+)?)\s*[%٪]")
_ASSET_EXT_RE = re.compile(r"\.(?:jpg|jpeg|png|svg|webp|mp4|wav|json)$", re.IGNORECASE)


def audit_shot_file_facts(sf_name: str, str_constants) -> list[str]:
    """Episode-scoped file-level fact checks (misleading beat tags, GTMI % units, and uncaveated Category B literals)."""
    violations: list[str] = []
    for node in str_constants:
        val = node.value
        lineno = getattr(node, "lineno", 0)
        if val == "s52.published":
            violations.append(
                f"{sf_name}:{lineno}: misleading 's52.published' beat tag on unpublished Decision 590"
            )
        for m in _FORBIDDEN_GTMI_PCT_RE.finditer(str(val or "")):
            violations.append(
                f"{sf_name}:{lineno}: GTMI index score must not carry '%' unit ({m.group(0)!r} in {val!r})"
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
                violations.append(f"{sf_name}:{lineno}: uncaveated Category B '4,000' literal {val!r}")
    return violations


def _audit_audited_nine_shot_parity(
    sf_name: str, cls_name: str, cls_lineno: int,
    str_constants: list[tuple[int, str]], names: set[str], joined_text: str,
) -> list[str]:
    """Declarative AST parity checks for the nine audited Round 36 shots and S29 plate ban."""
    hits: list[str] = []
    loc = f"{sf_name}:{cls_lineno} ({cls_name})"
    if "غير مُصوَّتة" in joined_text or "غير مصوتة" in joined_text:
        hits.append(f"{loc}: ungrammatical Arabic 'غير مصوتة'; bind BUDGET_2027_UNVOTED_SHORT_AR ('لم تُصوَّت بعد')")
    if cls_name == "S29TheMath":
        if "kirkuk_bazaar.jpg" in joined_text:
            hits.append(f"{loc}: banned off-subject plate 'kirkuk_bazaar.jpg' on S29TheMath; use a verified financial/e-commerce plate")
        has_margin = bool(names & {"PROFIT_TAX_MARGIN_SCENARIO_LABEL_AR", "PROFIT_TAX_MARGIN_SCENARIO_FULL_AR"}) or "ضريبة سيناريو الهامش" in joined_text
        if "ضريبة الأرباح الواقعية" in joined_text or not has_margin:
            hits.append(f"{loc}: S29TheMath must frame $84M-$168M as a hypothetical margin scenario ('ضريبة سيناريو الهامش')")
    elif cls_name == "S37Timeline":
        has_approx = bool(names & {"STUDY_START_APPROX_DATE_AR", "STUDY_START_APPROX_LABEL_AR"}) or any(
            k in joined_text for k in ("تقديراً", "تقديرا", "غير موثق", "تقريباً")
        )
        if not has_approx:
            hits.append(f"{loc}: S37Timeline must mark study start as unverified/approximate (STUDY_START_APPROX_DATE_AR)")
        if "تشرين 2026" in joined_text or not ("PARLIAMENT_VOTE_DATE_AR" in names or "15 تشرين الأول 2026" in joined_text):
            hits.append(f"{loc}: S37Timeline has ambiguous parliament vote date; bind PARLIAMENT_VOTE_DATE_AR ('15 تشرين الأول 2026')")
    elif cls_name == "S53EBudgetSessionDates":
        if not (bool(names & {"BUDGET_2027_UNVOTED_SHORT_AR", "BUDGET_2027_CABINET_SESSION_STATUS_AR"}) or "لم تُصوَّت بعد" in joined_text):
            hits.append(f"{loc}: S53EBudgetSessionDates missing grammatical 'لم تُصوَّت بعد' status")
    elif cls_name == "S55SevenDirectorates":
        if "المالية" in joined_text or not ("MINISTRY_GROUP_MONEY_SERVICES_AR" in names or "فلوس وخدمات" in joined_text):
            hits.append(f"{loc}: S55SevenDirectorates must name group one 'فلوس وخدمات' instead of 'المالية'")
    elif cls_name == "S60StandaloneOrMerged":
        has_split = any(k in joined_text for k in ("الذكاء والأمن السيبراني", "البيانات والابتكار", "جهات قائمة"))
        has_q = bool(names & {"DIRECTORATE_STANDALONE_OPTION_AR", "DIRECTORATE_MERGED_OPTION_AR"}) or ("دائرة وحدها" in joined_text and "مدموج" in joined_text)
        if has_split or not has_q:
            hits.append(f"{loc}: S60StandaloneOrMerged must not invent an unverified directorate split")
    elif cls_name == "S83NoDisputeMechanism":
        has_hedged = bool(names & {"DISPUTE_MECHANISM_CAVEAT_AR", "DISPUTE_PROTECTION_HEDGED_AR"}) or "مو منشورة بوضوح" in joined_text
        if "بلا مسار تحكيم" in joined_text or not has_hedged:
            hits.append(f"{loc}: S83NoDisputeMechanism must hedge dispute mechanisms as 'مو منشورة بوضوح'")
    elif cls_name == "S98Instructions2025":
        if not ("ESIGN_INSTRUCTIONS_ISSUER_AR" in names or "الاتصالات" in joined_text):
            hits.append(f"{loc}: S98Instructions2025 omits Ministry of Communications issuer (ESIGN_INSTRUCTIONS_ISSUER_AR)")
    elif cls_name == "S122Verdict":
        if "بلا ميزانية" in joined_text or not ("VERDICT_NO_ANNOUNCED_COST_AR" in names or "بلا كلفة معلنة" in joined_text):
            hits.append(f"{loc}: S122Verdict uses unhedged cost wording ('بلا ميزانية'); bind VERDICT_NO_ANNOUNCED_COST_AR")
        has_bare_auth = any(sval.strip() == "بلا صلاحيات" for _, sval in str_constants)
        if has_bare_auth or not ("VERDICT_NO_SETTLED_AUTHORITY_AR" in names or "بلا صلاحيات محسومة" in joined_text):
            hits.append(f"{loc}: S122Verdict uses unhedged authority wording ('بلا صلاحيات'); bind VERDICT_NO_SETTLED_AUTHORITY_AR")
    return hits


def _audit_scene_fact_parity(
    sf_name: str, cls_name: str, cls_lineno: int,
    str_constants: list[tuple[int, str]], names: set[str], joined_text: str,
) -> list[str]:
    """Declarative scene-fact parity gate catching script-to-shot factual contradictions."""
    hits = _audit_audited_nine_shot_parity(sf_name, cls_name, cls_lineno, str_constants, names, joined_text)
    loc = f"{sf_name}:{cls_lineno} ({cls_name})"
    if (cls_name == "S114HundredDayPlan" or "خطة المئة يوم" in joined_text) and (
        "15 تشرين الأول 2026" in joined_text or "قرار البرلمان" in joined_text
    ):
        hits.append(
            f"{loc}: mismatched 100-day plan date ('15 تشرين الأول 2026' / 'قرار البرلمان'); "
            "bind HUNDRED_DAY_PLAN_ANNOUNCED_DATE_AR ('18 تشرين الثاني 2026') from episode_facts.py"
        )
    if "يختلف كلياً" in joined_text or "يختلف كليا" in joined_text:
        hits.append(
            f"{loc}: unhedged tax basis phrasing ('يختلف كلياً'); "
            "bind TAX_BASIS_HEDGED_STRIP_AR ('أساس الحساب ممكن يختلف بين النسبتين') from episode_facts.py"
        )
    if "مظهر محمد صالح" in joined_text and "المستشار الاقتصادي" in joined_text:
        hits.append(
            f"{loc}: wrong title 'المستشار الاقتصادي' for Mudher Mohammed Salih; "
            "bind MUDHER_SALIH_TITLE_AR ('المستشار المالي لرئيس الوزراء') from episode_facts.py"
        )
    if "النائب مصطفى سند" in joined_text:
        hits.append(
            f"{loc}: outdated title 'النائب مصطفى سند' for Minister of Communications Mustafa Sanad; "
            "bind MUSTAFA_SANAD_TITLE_AR ('وزير الاتصالات مصطفى سند') from episode_facts.py"
        )
    if "الفئة B" in joined_text and ("العراق" in joined_text or "GTMI_IRAQ_SCORE" in names):
        hits.append(
            f"{loc}: wrong GTMI 2025 group 'الفئة B' paired with Iraq/GTMI_IRAQ_SCORE; "
            "bind GTMI_IRAQ_GROUP_LABEL_AR ('العراق · الفئة C') from episode_facts.py"
        )
    if cls_name == "S109JordanOneEntity":
        if "تحويل الاتصالات" in joined_text or not ("JORDAN_FORMER_MINISTRY_NAME_AR" in names or "وزارة الاتصالات وتكنولوجيا المعلومات" in joined_text):
            hits.append(f"{loc}: incomplete Jordan former ministry name; bind JORDAN_FORMER_MINISTRY_NAME_AR from episode_facts.py")
        if not ("JORDAN_CURRENT_MINISTRY_NAME_AR" in names or "وزارة الاقتصاد الرقمي والريادة" in joined_text):
            hits.append(f"{loc}: incomplete Jordan current ministry name; bind JORDAN_CURRENT_MINISTRY_NAME_AR from episode_facts.py")
        if not ("JORDAN_TRC_CAVEAT_AR" in names or "هيئة تنظيم اتصالات مستقلة" in joined_text):
            hits.append(f"{loc}: S109JordanOneEntity omits Jordan independent TRC caveat; bind JORDAN_TRC_CAVEAT_AR from episode_facts.py")
    for lineno, sval in str_constants:
        if re.search(r"197\s+اقتصادا(?!ً)", sval):
            hits.append(
                f"{sf_name}:{lineno} ({cls_name}): missing tanween in '197 اقتصادا' ({sval!r}); "
                "bind GTMI_ECONOMIES_COUNT_AR / GTMI_SCALE_LABEL_AR ('197 اقتصاداً') from episode_facts.py"
            )
    return hits


def _audit_shot_class_numeric_bindings(
    sf_name: str, cls_name: str, names: set[str],
    str_constants: list[tuple[int, str]], num_constants: list[tuple[int, int | float]],
    joined_text: str, pct_allowlist: frozenset[str],
) -> list[str]:
    """Audit GTMI scores, CBI 2025 rate, Science merger year, percentage allowlist, and non-oil revenue."""
    violations: list[str] = []
    cls_upper = cls_name.upper()
    if "GTMI" in cls_upper or "SAUDIJORDAN" in cls_upper or "مؤشر النضج" in joined_text or "GTMI_IRAQ_SCORE" in names:
        has_saudi = "GTMI_SAUDI_SCORE" in names or "GTMI_SAUDI_SCORE_AR" in names
        has_jordan = "GTMI_JORDAN_SCORE" in names or "GTMI_JORDAN_SCORE_AR" in names
        for lineno, num in num_constants:
            if num in (99.64, 99.5) and not has_saudi:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Saudi score {num!r}; bind GTMI_SAUDI_SCORE / GTMI_SAUDI_SCORE_AR from episode_facts.py")
            if num in (91.4, 91.40) and not has_jordan:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Jordan score {num!r}; bind GTMI_JORDAN_SCORE / GTMI_JORDAN_SCORE_AR from episode_facts.py")
        for lineno, sval in str_constants:
            if re.search(r"\b(?:99\.64|99\.5)\b", sval) and not has_saudi:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Saudi score string {sval!r}; bind GTMI_SAUDI_SCORE_AR from episode_facts.py")
            if re.search(r"\b91\.40?\b", sval) and not has_jordan:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded GTMI Jordan score string {sval!r}; bind GTMI_JORDAN_SCORE_AR from episode_facts.py")
            if "الفئة B" in sval and ("العراق" in sval or "GTMI_IRAQ_SCORE" in names):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): wrong GTMI 2025 Iraq group {sval!r}; bind GTMI_IRAQ_GROUP_LABEL_AR ('العراق · الفئة C') from episode_facts.py")
    if "CBI_OFFICIAL_RATE_2025_AR" not in names and "CBI_OFFICIAL_RATE_2025_IQD" not in names:
        for lineno, sval in str_constants:
            if not _ASSET_EXT_RE.search(sval) and re.search(r"\b1,?310\b", sval):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded 2025 CBI rate literal {sval!r}; bind CBI_OFFICIAL_RATE_2025_AR from episode_facts.py")
    if "MERGED2015" in cls_upper or "دمج" in joined_text or "التعليم العالي" in joined_text or "إلغاء الوزارة" in joined_text:
        has_merger = "SCIENCE_MERGER_YEAR_AR" in names or "SCIENCE_MERGER_YEAR" in names
        for lineno, sval in str_constants:
            if _ASSET_EXT_RE.search(sval):
                continue
            if "إلغاء الوزارة" in sval and "2016" in sval:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): wrong Science Ministry merger year '2016' in {sval!r}; bind SCIENCE_MERGER_YEAR_AR ('2015') from episode_facts.py")
            elif re.search(r"\b2015\b", sval) and not has_merger:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded Science Ministry merger year '2015' in {sval!r}; bind SCIENCE_MERGER_YEAR_AR from episode_facts.py")
    for lineno, sval in str_constants:
        if _ASSET_EXT_RE.search(sval):
            continue
        for m in _SHOT_PCT_LITERAL_RE.finditer(sval):
            if f"{m.group(1)}%" not in pct_allowlist:
                violations.append(f"{sf_name}:{lineno} ({cls_name}): unsourced percentage literal {m.group(0)!r} in {sval!r} (must be backed by episode_facts.py or verified episode allowlist)")
    if any(k in joined_text for k in ("غير النفطية", "تريليون دينار")) or bool(names & {"NON_OIL_REVENUE_IQD_TRILLIONS", "NON_OIL_REVENUE_USD_BILLIONS"}):
        for lineno, num in num_constants:
            if num in (11.5, 11500.0, 11500):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded non-oil revenue drift literal {num!r}; bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py")
        for lineno, sval in str_constants:
            if re.search(r"\b11\.5\b", sval) or re.search(r"\b11,?500(?:\.0)?\b", sval):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded non-oil revenue drift string {sval!r}; bind NON_OIL_REVENUE_USD_BILLIONS (11.43) from episode_facts.py")
            if re.search(r"\b15\s+تريليون", sval) or (sval.strip() == "15" and "تريليون دينار" in joined_text):
                violations.append(f"{sf_name}:{lineno} ({cls_name}): hardcoded '15' trillion IQD non-oil revenue; bind NON_OIL_REVENUE_IQD_TRILLIONS (14.977) from episode_facts.py")
    return violations


def audit_shot_class_facts(
    sf_name: str, cls_name: str, cls_lineno: int, names: set[str],
    str_constants: list[tuple[int, str]], num_constants: list[tuple[int, int | float]],
    joined_text: str, *, pct_allowlist: frozenset[str] = _DEFAULT_VERIFIED_PCT_ALLOWLIST,
) -> list[str]:
    """Episode-scoped shot-class AST audit for iraq-digital-govt facts, caveats, and parity rules."""
    violations: list[str] = [
        f"{sf_name}:{lineno} ({cls_name}): conflated committee name {sval!r}; "
        "bind DATA_GOVERNANCE_COMMITTEE_AR and DATA_GOVERNANCE_FRAMEWORK_AR from episode_facts.py"
        for lineno, sval in str_constants
        if "اللجنة العليا لحوكمة البيانات" in sval
    ]
    violations.extend(
        _audit_shot_class_numeric_bindings(
            sf_name, cls_name, names, str_constants, num_constants, joined_text, pct_allowlist
        )
    )
    caveat_rules = (
        (
            bool(names & {"RESEARCH_AUTHORITY_STAFF_AR", "RESEARCH_AUTHORITY_STAFF_APPROX", "RESEARCH_AUTHORITY_STAFF_EN"})
            or bool(re.search(r"\b4,?000\b", joined_text)),
            bool(names & {"RESEARCH_AUTHORITY_STAFF_CAVEAT_AR", "RESEARCH_AUTHORITY_STAFF_FULL_AR"}) or "بلا جدول ملاك منشور" in joined_text,
            "renders Category B ~4,000 staff claim without RESEARCH_AUTHORITY_STAFF_CAVEAT_AR / 'بلا جدول ملاك منشور'",
        ),
        (
            (("CITED_DECISION_AR" in names or "950" in joined_text) and ("CABINET_DECISION_AR" in names or "590" in joined_text))
            or bool(names & {"MERGED_ENTITIES_COUNT_AR", "MERGED_ENTITIES_COUNT", "MERGED_ENTITIES_FULL_AR"})
            or "5 جهات" in joined_text
            or ("5" in joined_text and ("جهات قائمة" in joined_text or "جهات منقولة" in joined_text)),
            bool(names & {"MERGED_ENTITIES_CAVEAT_AR", "MERGED_ENTITIES_FULL_AR"}) or "قرار غير منشور" in joined_text,
            "renders Category B Decision 590 / merged entities claim without MERGED_ENTITIES_CAVEAT_AR / 'قرار غير منشور'",
        ),
        (
            ("مهلة" in joined_text and ("أشهر" in joined_text or "3" in joined_text)) or ("مسودة" in joined_text and "أشهر" in joined_text),
            bool(names & {"DRAFT_LAW_DEADLINE_CAVEAT_AR", "DRAFT_LAW_DEADLINE_FULL_AR"}) or "بلا مصدر منشور" in joined_text,
            "renders Category B 3-month draft deadline claim without DRAFT_LAW_DEADLINE_CAVEAT_AR / 'بلا مصدر منشور'",
        ),
        (
            "المادة 19" in joined_text or "مادة 19" in joined_text,
            any(k in joined_text for k in ("مسودة", "مشروع", "غير نافذ")) or "BUDGET_2027_ARTICLE19_TITLE_AR" in names,
            "references Article 19 without 'مسودة' / draft qualification",
        ),
        (
            "موازنة 2027" in joined_text and "لحد التسجيل" in joined_text,
            False,
            "stale 'لحد التسجيل' phrasing on 2027 budget (require date-qualified Dec 29 wording)",
        ),
    )
    for triggered, satisfied, msg in caveat_rules:
        if triggered and not satisfied:
            violations.append(f"{sf_name}:{cls_lineno} ({cls_name}): {msg}")
    violations.extend(_audit_scene_fact_parity(sf_name, cls_name, cls_lineno, str_constants, names, joined_text))
    return violations


def check_episode_facts_caveats(episode_dir=None, repo_root=REPO_ROOT):
    """Reusable offline audit helper verifying episode_facts.py adoption, generic RTL math safety,
    and episode-scoped fact/caveat/parity audits."""
    root = Path(repo_root)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    chapters_dir = ep_dir / "chapters"
    violations = []
    if not chapters_dir.is_dir():
        return {"ok": True, "checked_files": 0, "violations": []}

    facts_mod = load_episode_facts(ep_dir.name, repo_root=root, required=False)
    if facts_mod is None:
        facts_mod = load_episode_facts(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT, required=False)
    pct_allowlist = getattr(facts_mod, "VERIFIED_EPISODE_PCT_ALLOWLIST", _DEFAULT_VERIFIED_PCT_ALLOWLIST)
    file_auditor = getattr(facts_mod, "audit_shot_file_facts", None) or audit_shot_file_facts
    custom_class_auditor = getattr(facts_mod, "audit_shot_class_facts", None)
    class_auditor = (
        custom_class_auditor
        if callable(custom_class_auditor)
        else lambda *args: audit_shot_class_facts(*args, pct_allowlist=pct_allowlist)
    )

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


@dataclass(frozen=True)
class DeliveryReadinessOptions:
    """Typed execution options for ``check_live_delivery_readiness``."""

    require_stems: bool = False
    strict_previews: bool = False
    require_clips: bool = False
    strict_sync: bool = False
    require_hydrated: bool = False
    check_clip_ocr: bool | None = None
    static_only: bool = False
    require_runtime_encoders: bool = False
    require_runtime_components: bool = False


@dataclass(frozen=True)
class DeliveryReadinessCache:
    """Typed precomputed sub-audit cache for ``check_live_delivery_readiness``."""

    clips_audit: Mapping[str, Any] | None = None
    freshness_audit: Mapping[str, Any] | None = None
    standards_readiness: Mapping[str, Any] | None = None
    editorial_bidi_hygiene: Mapping[str, Any] | None = None
    static_ast: Mapping[str, Any] | None = None
    portraits_audit: Mapping[str, Any] | None = None
    episode_facts_audit: Mapping[str, Any] | None = None
    camera_hud_contracts: Mapping[str, Any] | None = None
    main_title_scale_band: Mapping[str, Any] | None = None
    media_manifest: Mapping[str, Any] | None = None
    channel_branding: Mapping[str, Any] | None = None
    retention_pacing: Mapping[str, Any] | None = None


def _reuse_or(pre: Mapping[str, Any] | None, fn) -> dict[str, Any]:
    return dict(pre) if pre is not None else fn()


def check_live_delivery_readiness(
    root_dir=REPO_ROOT,
    episode_dir=None,
    *,
    options: DeliveryReadinessOptions | None = None,
    cache: DeliveryReadinessCache | None = None,
):
    """Offline audit of live episode delivery (`videos/<episode>/`) and `plan/` artifacts on disk."""
    opts = options or DeliveryReadinessOptions()
    cached = cache or DeliveryReadinessCache()
    root = Path(root_dir)
    ep_dir = _resolve_ep_dir(episode_dir, root)
    try:
        deliver_label = ep_dir.relative_to(root).as_posix()
    except ValueError:
        deliver_label = ep_dir.name
    plugin = load_episode_plugin(ep_dir.name, repo_root=root, required=False)

    root_dist_violations = ["Forbidden root dist/ directory exists; episode deliverables must live under videos/<episode>/"] if (root / "dist").exists() else []
    thumb_res, thumb_data, variant_a_questions = _audit_thumbnails_manifest(root, ep_dir, deliver_label, plugin)
    stems_res, wav_count = _audit_stems_wav(ep_dir, deliver_label, require_stems=opts.require_stems)
    clips_res, vis_qc_res, preview_res, legacy_preview_violations = _qcl_prepare_delivery_clips_and_previews(
        ep_dir, root, require_clips=opts.require_clips, check_clip_ocr=opts.check_clip_ocr, precomputed_clips_audit=cached.clips_audit,
    )

    eff_strict_sync = bool(opts.strict_sync or opts.strict_previews)
    static_ast_res = _reuse_or(cached.static_ast, lambda: audit_static_scene_and_rtl_ast(episode_dir=ep_dir, repo_root=root))
    camera_hud_res = _reuse_or(cached.camera_hud_contracts, lambda: check_camera_and_hud_contracts(repo_root=root))
    branding_res, pacing_res = _audit_delivery_branding_and_pacing(
        root, ep_dir, precomputed_channel_branding=cached.channel_branding, precomputed_retention_pacing=cached.retention_pacing,
    )
    manifest_res = _reuse_or(cached.media_manifest, lambda: check_media_manifest_native_resolution(
        repo_root=root, episode=ep_dir.name, require_provenance=True, min_source_width=MIN_MANIFEST_NATIVE_WIDTH,
        min_source_height=MIN_MANIFEST_NATIVE_HEIGHT, min_aspect_ratio=1.25 if opts.strict_previews else None,
        warn_min_aspect_ratio=None if opts.strict_previews else 1.25, require_screening_passed=True,
        min_native_8k_ratio=CANONICAL_MANIFEST_NATIVE_8K_RATIO if root.resolve() == REPO_ROOT.resolve() else MIN_MANIFEST_NATIVE_8K_RATIO,
        require_hydrated=bool(opts.require_hydrated),
    ))
    freshness_res = _reuse_or(cached.freshness_audit, lambda: check_clip_freshness(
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
        "shot_previews_hd": _wrap_preview_audit(preview_res, strict=opts.strict_previews, force_fail=bool(legacy_preview_violations)),
        "clips_hd": clips_res,
        "media_manifest_native": manifest_res,
        "shot_photo_diversity": _audit_shot_photo_diversity_gate(ep_dir.name, root),
        "portraits": _reuse_or(cached.portraits_audit, lambda: audit_portraits(episode=ep_dir.name, repo_root=root, cache_path=root / "build" / f"qc_portrait_audit_cache_{ep_dir.name}.json")),
        "clip_freshness": freshness_res,
        "youtube_thumb_upload_limit": _audit_youtube_thumb_upload_limit(root, ep_dir, thumb_data),
        "upload_8k60_checklist": check_8k60_upload_checklist_parity(ep_dir),
        "visual_qc_heuristics": _wrap_preview_audit(vis_qc_res, strict=opts.strict_previews),
        "static_ast_scene_rtl": {**static_ast_res, "status": "PASS" if static_ast_res["ok"] else "FAIL"},
        "camera_and_hud_contracts": {**camera_hud_res, "status": "PASS" if camera_hud_res["ok"] else "FAIL"},
        "channel_branding": {**branding_res, "status": branding_res.get("status") or ("PASS" if branding_res["ok"] else "FAIL")},
        "retention_pacing": {**pacing_res, "status": pacing_res.get("status") or ("PASS" if pacing_res["ok"] else "FAIL")},
        "main_title_scale_band": _reuse_or(cached.main_title_scale_band, lambda: audit_main_title_scale_band(episode_dir=ep_dir, repo_root=root)),
        "editorial_bidi_hygiene": _reuse_or(cached.editorial_bidi_hygiene, lambda: audit_episode_editorial_and_bidi_hygiene(episode_dir=ep_dir, repo_root=root)),
        "episode_facts_caveats": _reuse_or(cached.episode_facts_audit, lambda: check_episode_facts_caveats(ep_dir, repo_root=root)),
        "standards_readiness": _reuse_or(
            cached.standards_readiness,
            lambda: check_standards_readiness(
                episode_dir=ep_dir, repo_root=root,
                require_runtime_encoders=bool(opts.require_runtime_encoders and not opts.static_only),
                require_runtime_components=bool(opts.require_runtime_components and not opts.static_only),
            ),
        ),
        "caption_compiler_dry_run": _audit_caption_compiler_dry_run(root, ep_dir, deliver_label, _loc_publish_mod),
        "script_manifest_parity": _audit_script_manifest_parity(ep_dir, deliver_label, _loc_publish_mod),
        "driver_word_cues": _audit_driver_word_cues(ep_dir, deliver_label),
        "shot_deps_manifest_parity": _audit_episode_shot_deps_parity(ep_dir, deliver_label),
        "title_en_parity": _audit_title_en_parity(ep_dir, deliver_label),
    }
    if opts.static_only and (std_rec := checks["standards_readiness"]).get("runtime_ui_tracks_skipped"):
        std_rec["warnings"] = [*list(std_rec.get("warnings") or ()), "manim runtime UI track contrast skipped by --static-only opt-in"]
    all_violations = [v for rec in checks.values() for v in (rec.get("violations") or [])]
    ok = not all_violations
    return {
        "name": "live_delivery_readiness", "ok": ok, "static_only": bool(opts.static_only),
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


