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
import importlib
import importlib.util
import json
import math
import os
import re
import shutil
import site
import subprocess
import sys
import tempfile
from pathlib import Path

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.cues import (
    next_shot_boundary as next_shot_boundary,
)
from components.tokens import (
    MAIN_TITLE_DEFAULT_PT as MAIN_TITLE_DEFAULT_PT,
    MAIN_TITLE_MAX_PT as MAIN_TITLE_MAX_PT,
    MAIN_TITLE_MIN_PT as MAIN_TITLE_MIN_PT,
)
from pipeline import build_video as _build_video_mod
from pipeline import media_selector as _media_selector_mod
from pipeline.audio_master import escape_ffmpeg_filter_path
from pipeline.captions import (
    validate_ttml_xml as validate_ttml_xml,
)
from pipeline.common import (
    DEFAULT_FFPROBE_TIMEOUT,
    DEFAULT_QC_FFMPEG_TIMEOUT,
    MAX_IMAGE_PIXELS as MAX_IMAGE_PIXELS,
    MAX_YT_TAGS_CHARS as MAX_YT_TAGS_CHARS,
    MAX_YT_THUMBNAIL_BYTES as MAX_YT_THUMBNAIL_BYTES,
    STRICT_8K_NATIVE_HEIGHT,  # noqa: F401
    STRICT_8K_NATIVE_WIDTH,  # noqa: F401
    atomic_write_json,
    bootstrap_cli_package as _bootstrap_cli_package,
    ffmpeg_has_feature as _common_ffmpeg_has_feature,
    ffprobe_json as _common_ffprobe_json,
    parse_ast_cached as _parse_ast_cached,
    parse_frame_rate as _common_parse_frame_rate,
    read_json_file,
    resolve_export_profile,
    run_subprocess as _common_run_subprocess,
    safe_float as _common_safe_float,
    safe_int as _common_safe_int,
)
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    load_episode_plugin,
    resolve_episode_dir,
)
from pipeline.qc_core import (
    DEFAULT_FLASH_SAMPLE_FPS as DEFAULT_FLASH_SAMPLE_FPS,
    FLASH_LOCAL_BLOCK_AREA_THRESHOLD as FLASH_LOCAL_BLOCK_AREA_THRESHOLD,
    VALID_C2PA_POLICIES as VALID_C2PA_POLICIES,
    DEFAULT_FLASH_SCREEN as DEFAULT_FLASH_SCREEN,
    SRGB_LIN_LUT as SRGB_LIN_LUT,
    analyze_rgb_frames_numpy as analyze_rgb_frames_numpy,
    grid_block_slices as grid_block_slices,
    resolve_flash_sample_fps as resolve_flash_sample_fps,
    safe_ffmpeg_io_path,
    stream_rgb24_frames as stream_rgb24_frames,
    worst_1s_opposing_transitions as worst_1s_opposing_transitions,
    analyze_rgb_frames as analyze_rgb_frames,
    evaluate_export_encoding as _core_evaluate_export_encoding,
    flash_screen as flash_screen,
    inspect_mp4 as _inspect_mp4,
    measure_loudness as _core_measure_loudness,
    probe_keyframes as probe_keyframes,
)

_bootstrap_cli_package(__package__, __file__)



def discover_root_test_suites(repo_root=REPO_ROOT):
    """Dynamically discover all root `tests/test_*.py` suites in sorted POSIX order."""
    root = Path(repo_root)
    tests_dir = root / "tests"
    if not tests_dir.is_dir():
        return ()
    return tuple(p.relative_to(root).as_posix() for p in sorted(tests_dir.glob("test_*.py")) if p.is_file())


DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_VMAF_MIN_SCORE = 93.0
SDR_VMAF_4K_MODEL = "vmaf_4k_v0.6.1"
SDR_VMAF_HD_MODEL = "vmaf_v0.6.1neg"
SDR_VMAF_PHONE_MODEL = "vmaf_v0.6.1"
DEFAULT_XPSNR_MIN_DB = 40.0
DEFAULT_SSIMULACRA2_MIN_SCORE = 80.0
WCAG_SPEECH_TO_SFX_MIN_DB = 20.0
_ANSI_ESCAPE_RE = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")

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




from pipeline.qc_visual import (  # noqa: E402, F401
    CLIP_FLAT_BG_MARGIN_PX,
    CLIP_FLAT_BG_MIN_GRADIENT,
    CLIP_MIN_BORDER_STD,
    CLIP_MIN_ENTROPY_BITS,
    CLIP_MIN_MEAN_LUMINANCE,
    CLIP_MIN_OUTER_MARGIN_LUMINANCE,
    EXPECTED_PREVIEW_SIZE,
    THUMBNAIL_PNG_WORKERS,
    _audit_result,
    _call_func_name,
    _evaluate_png_indigo_dominance,
    _evaluate_png_visual_qc,
    _evaluate_top_left_logo_palette,
    _freshness_index_helper_module,
    _freshness_project_func_single_pass,
    _get_chapter_ast_snapshot,
    _inspect_clip_png_single_pass,
    _load_reference_logo_palette,
    _qc_git_run,
    _qc_rel_dirs,
    _read_png_color_chunks,
    _resolve_ep_dir,
    audit_clips_directory,
    audit_episode_editorial_and_bidi_hygiene,
    audit_main_title_scale_band,
    audit_portraits,
    audit_rendered_pngs,
    audit_static_scene_and_rtl_ast,
    check_clip_freshness,
    check_media_manifest_native_resolution,
    format_clips_audit_report,
)
from pipeline.qc_delivery import (  # noqa: E402, F401
    APCA_BODY_MIN_LC,
    APCA_FLUENT_BODY_MIN_LC,
    APCA_FLUENT_BODY_TOKENS,
    APCA_HEADING_MIN_LC,
    APCA_LARGE_TITLE_MIN_LC,
    AUDIO_LOUDNESS_STANDARDS,
    CANONICAL_EXPORT_PROFILES,
    CANONICAL_MANIFEST_NATIVE_8K_RATIO,
    DEFAULT_INDIGO_BG_RGB,
    DEFAULT_SOURCES_TIMEOUT,
    DeliveryReadinessCache,
    DeliveryReadinessOptions,
    EXPERIMENTAL_IMAGE_FORMATS,
    LOSSLESS_IMAGE_FORMAT,
    MAX_CAPTION_CHARS_PER_LINE,
    MAX_CAPTION_CPS,
    MAX_CAPTION_LINES,
    MAX_EN_CAPTION_CHARS_PER_LINE,
    MAX_EN_CAPTION_CPS,
    MAX_MOBILE_TITLE_EN_CHARS,
    MAX_SDH_GAP_S,
    MAX_STATIC_HOLD_SECONDS,
    MIN_MANIFEST_NATIVE_8K_RATIO,
    MIN_MANIFEST_NATIVE_HEIGHT,
    MIN_MANIFEST_NATIVE_WIDTH,
    REQUIRED_THUMB_BG,
    SAFE_MARGIN_MAX_X,
    SAFE_MARGIN_MAX_Y,
    SAFE_MARGIN_MIN_Y,
    SAFE_MARGIN_SIDE_FRAC,
    SAFE_MARGIN_STANDARDS,
    SAFE_WIDTH_FRAC,
    WCAG_30_STANDARDS,
    _DEFAULT_CHECK_WCAG_CONTRAST,
    apca_contrast_lc,
    apca_ok,
    check_8k60_upload_checklist_parity,
    check_camera_and_hud_contracts,
    check_captions_readability,
    check_channel_branding,
    check_episode_facts_caveats,
    check_iso_9241_ergonomics,
    check_live_delivery_readiness,
    check_media_mastering_readiness,
    check_retention_pacing,
    check_standards_readiness,
    check_wcag_30_compliance,
    check_wcag_contrast,
    detect_experimental_video_codecs,
    discover_pytest_command,
    format_live_delivery_report,
    inspect_audio_codec_readiness,
    inspect_c2pa_provenance_readiness,
    inspect_color_management_readiness,
    inspect_experimental_image_format,
    validate_apca_contrast_pairs,
)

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
            root_dir=REPO_ROOT,
            episode_dir=ep_dir,
            options=DeliveryReadinessOptions(
                require_stems=bool(args.require_stems),
                strict_previews=bool(args.strict_previews),
                require_clips=bool(args.require_clips),
                require_hydrated=bool(args.require_hydrated),
                check_clip_ocr=getattr(args, "check_clip_ocr", None),
                static_only=is_static_only,
                require_runtime_encoders=not is_static_only,
                require_runtime_components=not is_static_only,
            ),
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
        options=DeliveryReadinessOptions(
            require_hydrated=bool(args.require_hydrated),
            check_clip_ocr=getattr(args, "check_clip_ocr", None),
        ),
        cache=DeliveryReadinessCache(
            clips_audit=cached_clips_audit,
            freshness_audit=cached_freshness_audit,
            standards_readiness=report.get("standards_readiness"),
            editorial_bidi_hygiene=report.get("editorial_bidi_hygiene"),
            static_ast=cached_static_ast if cached_static_ast is not None else report.get("static_ast"),
            portraits_audit=cached_portraits_audit if cached_portraits_audit is not None else report.get("portraits_audit"),
            episode_facts_audit=(
                cached_episode_facts_audit
                if cached_episode_facts_audit is not None
                else report.get("episode_facts_audit")
            ),
            camera_hud_contracts=cached_camera_hud,
            channel_branding=cached_channel_branding,
            retention_pacing=cached_retention_pacing,
        ),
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
