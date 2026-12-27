#!/usr/bin/env python3
"""Standalone local sandbox QC gate for the institutional Arabic Manim pipeline.

Acts as the single authoritative local quality gate:
1. Exhaustive WCAG 2.2 AA contrast validation (`theme.validate_all_wcag_pairs`)
   using exact 0.04045 sRGB linearization across all semantic, surface, indigo,
   data-series (>= 4.5:1), and non-text UI (>= 3.0:1) pairs for the main 16:9 video.
2. Streaming O(1)-memory RGB24 WCAG 2.2 SC 2.3.1 flash screener (both general
   luminance flashes AND saturated red flashes: R/(R+G+B) >= 0.80,
   |Delta((R-G-B)*320)| >= 20.0, > 3 flashes / 1s rolling window fails hard).
3. Dynamically discovers and runs ALL root `tests/test_*.py` suites via
   `sys.executable -m pytest` plus `template/tests/` (in an isolated
   subprocess so template/brand/theme.py never collides with root theme.py).
4. Enforces explicit `timeout=` on 100% of subprocess calls and reuses the
   canonical strict `audio_master.escape_ffmpeg_filter_path` implementation.
"""
import argparse
import ast
import importlib
import importlib.util
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
from fractions import Fraction
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_EPISODE_SLUG = "iraq-digital-govt"
EPISODE_DIR = REPO_ROOT / "videos" / DEFAULT_EPISODE_SLUG
for _p in (str(EPISODE_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)


def resolve_episode_dir(episode=None, repo_root=REPO_ROOT):
    """Resolve an episode slug or directory path to its absolute episode root."""
    root = Path(repo_root)
    if episode is None or not str(episode).strip():
        return root / "videos" / DEFAULT_EPISODE_SLUG
    raw = str(episode).strip()
    cand = Path(raw)
    if cand.is_absolute():
        return cand
    if "/" in raw or "\\" in raw or (root / cand).is_dir():
        return (root / cand).resolve()
    return root / "videos" / raw

from pipeline.audio_master import escape_ffmpeg_filter_path  # noqa: E402

# Ensure repository root stays ahead of template/scripts inserted by audio_master
if str(REPO_ROOT) in sys.path:
    sys.path.remove(str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT))

# Core 12 workspace test suites (kept exact for backwards-compatible test_media_and_plates.py contract)
ROOT_TEST_SUITES = (
    "tests/test_all_shots_4k_backgrounds.py",
    "tests/test_thumbnails.py",
    "tests/test_theme_and_components.py",
    "tests/test_domains_and_scripts.py",
    "tests/test_brand_and_sources.py",
    "tests/test_audio_and_workflow.py",
    "tests/test_media_and_plates.py",
    "tests/test_video_pipeline.py",
    "tests/test_chapter_sync.py",
    "tests/test_font_and_disclaimer_enforcement.py",
    "tests/test_logo_rendering.py",
    "tests/test_typography_and_visual_rebuilds.py",
)

# Extended Wave 3 / Wave 4B / Wave 6C / Wave 6D / Wave 9B root test suites
EXTENDED_ROOT_TEST_SUITES = (
    "tests/test_growth_and_localization.py",
    "tests/test_retention_hook_endscreen.py",
    "tests/test_cli_security_qc_gate.py",
    "tests/test_me_stems_and_live_qc.py",
    "tests/test_media_selector_semantic_4k.py",
    "tests/test_wave9b_real_media_qc_ocr.py",
)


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


ALL_ROOT_TEST_SUITES = discover_root_test_suites(REPO_ROOT)

TEMPLATE_TEST_SUITE = "template/tests"

DEFAULT_PYTEST_TIMEOUT = 600
DEFAULT_TEMPLATE_TIMEOUT = 300
DEFAULT_FFMPEG_TIMEOUT = 120
DEFAULT_FFPROBE_TIMEOUT = 30
DEFAULT_SOURCES_TIMEOUT = 60

MAX_YT_TITLE_CHARS = 70
MAX_YT_DESCRIPTION_CHARS = 5000
MAX_YT_TAGS_CHARS = 500
MAX_YT_THUMBNAIL_BYTES = 2 * 1024 * 1024  # YouTube Studio 2 MB thumbnail upload limit
MAX_CHAPTER_TITLE_WORDS = 4
MAX_CHAPTER_TITLE_CHARS = 30
EXPECTED_PREVIEW_SIZE = (1280, 720)
MIN_MANIFEST_NATIVE_WIDTH = 1920
MIN_MANIFEST_NATIVE_HEIGHT = 1080
REQUIRED_THUMB_BG = "#12002B"
DEFAULT_INDIGO_BG_RGB = (18, 0, 43)
_ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_WORD_TOKEN_RE = re.compile(r"[\u0621-\u064A\u0660-\u0669A-Za-z0-9]+")
_CHAPTER_LINE_RE = re.compile(r"^\s*-\s*`(\d{1,2}:\d{2}(?::\d{2})?)`\s+(.+)$")
_SRT_TIME_RE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
)
_BIDI_CTRL_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")
_URL_RE = re.compile(r"https?://[^\s\)\]>»\"'`]+")

MAX_CAPTION_LINES = 2
MAX_CAPTION_CHARS_PER_LINE = 42
MAX_CAPTION_CPS = 17.0
MAX_EN_CAPTION_CHARS_PER_LINE = 64
MAX_EN_CAPTION_CPS = 25.0
MIN_CAPTION_DUR_S = 0.833
MAX_CAPTION_DUR_S = 7.0

# Deterministic 100/100 Quality Gate weights (sum == 100)
QUALITY_WEIGHTS = {
    "wcag_contrast": 25,
    "retention_pacing": 20,
    "root_pytest": 25,
    "template_pytest": 15,
    "core_and_smoke": 15,
}
MAX_STATIC_HOLD_SECONDS = 4.0
STRICT_HOLD_SHOT_FILES = ("shots11_data.py", "shots14_tests.py")
STRICT_STATIC_HOLD_SECONDS = 1.0
CORE_MODULES = (
    "pipeline.theme",
    "pipeline.arabic_text",
    "pipeline.audio_master",
    "pipeline.build_video",
    "components",
    "pipeline.realmedia",
)

# Exact WCAG 2.2 sRGB linearization LUT (0.04045 threshold)
_SRGB_LIN_LUT = tuple(
    (c / 255.0) / 12.92 if (c / 255.0) <= 0.04045 else (((c / 255.0) + 0.055) / 1.055) ** 2.4
    for c in range(256)
)

DEFAULT_FLASH_SAMPLE_FPS = 60
FLASH_LOCAL_BLOCK_AREA_THRESHOLD = 0.25  # WCAG 2.2 SC 2.3.1: >=25% of any 10-degree visual-field window


def _resolve_flash_sample_fps(native_fps=None, sample_fps=None):
    """Resolve flash screening sample rate: never downsample below native_fps (minimum 60fps default)."""
    if sample_fps is not None:
        return int(max(1, round(float(sample_fps))))
    if native_fps is not None and float(native_fps) > 0:
        return int(max(DEFAULT_FLASH_SAMPLE_FPS, math.ceil(float(native_fps))))
    return DEFAULT_FLASH_SAMPLE_FPS


def _grid_block_slices(n_pix, width=None, height=None):
    """Return index slices for 10-degree 3x3 grid blocks + 2x2 quadrants (or 4 spatial bands for 1D)."""
    if width and height and int(width) * int(height) == n_pix:
        w, h = int(width), int(height)
        regions = []
        for rows, cols in ((3, 3), (2, 2)):
            for r in range(rows):
                y0 = (r * h) // rows
                y1 = ((r + 1) * h) // rows
                for c in range(cols):
                    x0 = (c * w) // cols
                    x1 = ((c + 1) * w) // cols
                    if y1 > y0 and x1 > x0:
                        regions.append((y0, y1, x0, x1))
        return ("2d", w, h, regions)
    if n_pix >= 4:
        bands = []
        for i in range(4):
            s0 = (i * n_pix) // 4
            s1 = ((i + 1) * n_pix) // 4
            if s1 > s0:
                bands.append((s0, s1))
        return ("1d", n_pix, 1, bands)
    return ("none", n_pix, 1, [])


def _worst_1s_opposing_transitions(opposing_events, sample_fps):
    """Find peak count of opposing transitions within any 1-second rolling window."""
    worst, worst_t = 0, 0.0
    if not opposing_events:
        return worst, worst_t
    win_len = max(1, int(sample_fps))
    n = len(opposing_events)
    cur_sum = sum(opposing_events[:win_len])
    if cur_sum > 0:
        worst = cur_sum + 1
        worst_t = 0.0
    for i in range(1, n):
        cur_sum -= opposing_events[i - 1]
        if i + win_len - 1 < n:
            cur_sum += opposing_events[i + win_len - 1]
        transitions = cur_sum + 1 if cur_sum > 0 else 0
        if transitions > worst:
            worst, worst_t = transitions, i / float(win_len)
    return worst, worst_t


def _worst_1s_alternations(signs, sample_fps):
    """Find peak count of opposing transitions within any 1-second rolling window (legacy sign helper)."""
    worst, worst_t = 0, 0.0
    if not signs:
        return worst, worst_t
    win_len = max(1, int(sample_fps))
    for i in range(len(signs)):
        win = signs[i:i + win_len]
        seq = [s for s in win if s]
        alternations = sum(1 for a, b in zip(seq, seq[1:]) if a != b) + (1 if seq else 0)
        if alternations > worst:
            worst, worst_t = alternations, i / float(win_len)
    return worst, worst_t


def _analyze_rgb_frames_numpy(frames, np_mod, area_threshold, width=None, height=None):
    """Streaming vectorized RGB24 frame analyzer (O(1) RAM: current + previous frame only).

    Tracks per-pixel opposing transitions across the whole frame AND localized 3x3 (10-degree field)
    + 2x2 quadrant blocks so opposite split-screen or localized quadrant flashes never cancel out.
    """
    lut = np_mod.array(_SRGB_LIN_LUT, dtype=np_mod.float64)
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    prev_gen_dir = None
    prev_red_dir = None
    gen_events = []
    red_events = []
    gen_block_events = None
    red_block_events = None
    grid_spec = None
    frame_count = 0

    for raw in frames:
        arr = np_mod.frombuffer(raw, dtype=np_mod.uint8)
        if arr.size == 0 or arr.size % 3 != 0:
            continue
        n_pix = arr.size // 3
        if grid_spec is None:
            grid_spec = _grid_block_slices(n_pix, width=width, height=height)
            n_blocks = len(grid_spec[3])
            gen_block_events = [[] for _ in range(n_blocks)]
            red_block_events = [[] for _ in range(n_blocks)]
        rgb = lut[arr.reshape(-1, 3)]
        r, g, b = rgb[:, 0], rgb[:, 1], rgb[:, 2]
        lum = 0.2126 * r + 0.7152 * g + 0.0722 * b
        rgb_sum = r + g + b
        sat_red = np_mod.zeros(r.shape, dtype=bool)
        nonzero = rgb_sum > 0.0
        sat_red[nonzero] = (r[nonzero] / rgb_sum[nonzero]) >= 0.80
        red_val = np_mod.maximum(0.0, r - g - b) * 320.0

        if prev_lum is not None:
            d_lum = lum - prev_lum
            darker = np_mod.minimum(lum, prev_lum)
            pos_gen = (d_lum >= 0.10) & (darker < 0.80)
            neg_gen = (d_lum <= -0.10) & (darker < 0.80)
            opp_gen = (pos_gen & (prev_gen_dir == -1)) | (neg_gen & (prev_gen_dir == 1))
            gen_events.append(1 if float(opp_gen.mean()) >= area_threshold else 0)
            prev_gen_dir[pos_gen] = 1
            prev_gen_dir[neg_gen] = -1

            d_red = red_val - prev_red_val
            red_active = sat_red | prev_sat_red
            pos_red = (d_red >= 20.0) & red_active
            neg_red = (d_red <= -20.0) & red_active
            opp_red = (pos_red & (prev_red_dir == -1)) | (neg_red & (prev_red_dir == 1))
            red_events.append(1 if float(opp_red.mean()) >= area_threshold else 0)
            prev_red_dir[pos_red] = 1
            prev_red_dir[neg_red] = -1

            mode, gw, gh, regions = grid_spec
            if mode == "2d":
                opp_gen_2d = opp_gen.reshape(gh, gw)
                opp_red_2d = opp_red.reshape(gh, gw)
                for bi, (y0, y1, x0, x1) in enumerate(regions):
                    gen_block_events[bi].append(
                        1 if float(opp_gen_2d[y0:y1, x0:x1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
                    red_block_events[bi].append(
                        1 if float(opp_red_2d[y0:y1, x0:x1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
            elif mode == "1d":
                for bi, (s0, s1) in enumerate(regions):
                    gen_block_events[bi].append(
                        1 if float(opp_gen[s0:s1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
                    red_block_events[bi].append(
                        1 if float(opp_red[s0:s1].mean()) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
        else:
            prev_gen_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            prev_red_dir = np_mod.zeros(lum.shape, dtype=np_mod.int8)
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)

        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_events, red_events, (gen_block_events or []), (red_block_events or []), frame_count


def _analyze_rgb_frames_pure(frames, area_threshold, width=None, height=None):
    """Streaming pure-Python RGB24 frame analyzer (O(1) RAM fallback when numpy unavailable).

    Tracks per-pixel opposing transitions across the whole frame AND localized 3x3 (10-degree field)
    + 2x2 quadrant blocks so opposite split-screen or localized quadrant flashes never cancel out.
    """
    lut = _SRGB_LIN_LUT
    prev_lum = None
    prev_red_val = None
    prev_sat_red = None
    prev_gen_dir = None
    prev_red_dir = None
    gen_events = []
    red_events = []
    gen_block_events = None
    red_block_events = None
    grid_spec = None
    frame_count = 0

    for raw in frames:
        n_bytes = len(raw)
        if n_bytes == 0 or n_bytes % 3 != 0:
            continue
        n_pix = n_bytes // 3
        if grid_spec is None:
            grid_spec = _grid_block_slices(n_pix, width=width, height=height)
            n_blocks = len(grid_spec[3])
            gen_block_events = [[] for _ in range(n_blocks)]
            red_block_events = [[] for _ in range(n_blocks)]
        lum = [0.0] * n_pix
        red_val = [0.0] * n_pix
        sat_red = [False] * n_pix
        mv = memoryview(raw)
        for p in range(n_pix):
            off = p * 3
            r = lut[mv[off]]
            g = lut[mv[off + 1]]
            b = lut[mv[off + 2]]
            lum[p] = 0.2126 * r + 0.7152 * g + 0.0722 * b
            s = r + g + b
            if s > 0.0 and (r / s) >= 0.80:
                sat_red[p] = True
            diff = r - g - b
            red_val[p] = diff * 320.0 if diff > 0.0 else 0.0

        if prev_lum is not None:
            gen_opp_flags = [0] * n_pix
            red_opp_flags = [0] * n_pix
            gen_opp = 0
            red_opp = 0
            for p in range(n_pix):
                dl = lum[p] - prev_lum[p]
                darker = lum[p] if lum[p] < prev_lum[p] else prev_lum[p]
                if darker < 0.80:
                    if dl >= 0.10:
                        if prev_gen_dir[p] == -1:
                            gen_opp += 1
                            gen_opp_flags[p] = 1
                        prev_gen_dir[p] = 1
                    elif dl <= -0.10:
                        if prev_gen_dir[p] == 1:
                            gen_opp += 1
                            gen_opp_flags[p] = 1
                        prev_gen_dir[p] = -1
                if sat_red[p] or prev_sat_red[p]:
                    dr = red_val[p] - prev_red_val[p]
                    if dr >= 20.0:
                        if prev_red_dir[p] == -1:
                            red_opp += 1
                            red_opp_flags[p] = 1
                        prev_red_dir[p] = 1
                    elif dr <= -20.0:
                        if prev_red_dir[p] == 1:
                            red_opp += 1
                            red_opp_flags[p] = 1
                        prev_red_dir[p] = -1
            gen_events.append(1 if (gen_opp / n_pix) >= area_threshold else 0)
            red_events.append(1 if (red_opp / n_pix) >= area_threshold else 0)

            mode, gw, _gh, regions = grid_spec
            if mode == "2d":
                for bi, (y0, y1, x0, x1) in enumerate(regions):
                    b_size = (y1 - y0) * (x1 - x0)
                    b_gen = 0
                    b_red = 0
                    for row in range(y0, y1):
                        base = row * gw
                        b_gen += sum(gen_opp_flags[base + x0 : base + x1])
                        b_red += sum(red_opp_flags[base + x0 : base + x1])
                    gen_block_events[bi].append(1 if (b_gen / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0)
                    red_block_events[bi].append(1 if (b_red / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0)
            elif mode == "1d":
                for bi, (s0, s1) in enumerate(regions):
                    b_size = s1 - s0
                    gen_block_events[bi].append(
                        1 if (sum(gen_opp_flags[s0:s1]) / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
                    red_block_events[bi].append(
                        1 if (sum(red_opp_flags[s0:s1]) / b_size) >= FLASH_LOCAL_BLOCK_AREA_THRESHOLD else 0
                    )
        else:
            prev_gen_dir = [0] * n_pix
            prev_red_dir = [0] * n_pix
            gen_events.append(0)
            red_events.append(0)
            for bi in range(len(gen_block_events)):
                gen_block_events[bi].append(0)
                red_block_events[bi].append(0)

        prev_lum = lum
        prev_red_val = red_val
        prev_sat_red = sat_red
        frame_count += 1

    return gen_events, red_events, (gen_block_events or []), (red_block_events or []), frame_count


def analyze_rgb_frames(
    frames,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    max_transitions_per_s=6,
    area_threshold=0.028,
    width=None,
    height=None,
):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash analysis on RGB24 frames.

    - Default sampling rate: 60 fps (30 Hz Nyquist, preventing 10-30 Hz strobe aliasing on 60fps exports).
    - General flash: pixel-wise opposing relative-luminance transitions >= 0.10 with darker state < 0.80
      over >= 2.8% of the picture OR >= 25% of any 10-degree (3x3) / quadrant block.
    - Saturated red flash: R/(R+G+B) >= 0.80 (linearized sRGB) in either frame with
      |Delta(max(0, R-G-B) * 320)| >= 20.0 over >= 2.8% of the picture OR >= 25% of any block.
    - Threshold: > 3 flashes (> 6 opposing transitions) in any 1-second rolling window fails.
    """
    try:
        import numpy as np_mod
    except ImportError:
        np_mod = None

    if np_mod is not None:
        gen_events, red_events, gen_blocks, red_blocks, frame_count = _analyze_rgb_frames_numpy(
            frames, np_mod, area_threshold, width=width, height=height
        )
    else:
        gen_events, red_events, gen_blocks, red_blocks, frame_count = _analyze_rgb_frames_pure(
            frames, area_threshold, width=width, height=height
        )

    worst_gen, worst_gen_t = _worst_1s_opposing_transitions(gen_events, sample_fps)
    worst_red, worst_red_t = _worst_1s_opposing_transitions(red_events, sample_fps)
    localized_triggered = False
    for b_events in gen_blocks:
        bw, bt = _worst_1s_opposing_transitions(b_events, sample_fps)
        if bw > max_transitions_per_s:
            localized_triggered = True
        if bw > worst_gen:
            worst_gen, worst_gen_t = bw, bt
    for b_events in red_blocks:
        bw, bt = _worst_1s_opposing_transitions(b_events, sample_fps)
        if bw > max_transitions_per_s:
            localized_triggered = True
        if bw > worst_red:
            worst_red, worst_red_t = bw, bt

    limit_flashes = max_transitions_per_s / 2.0
    gen_pass = worst_gen <= max_transitions_per_s
    red_pass = worst_red <= max_transitions_per_s
    overall_pass = gen_pass and red_pass
    worst = max(worst_gen, worst_red)
    worst_t = worst_red_t if worst_red > worst_gen else worst_gen_t

    return {
        "max_transitions_in_1s": worst,
        "at": round(worst_t, 2),
        "limit": max_transitions_per_s,
        "pass": overall_pass,
        "frames_analyzed": frame_count,
        "sample_fps": sample_fps,
        "localized_block_triggered": localized_triggered,
        "general_flash": {
            "max_transitions_in_1s": worst_gen,
            "max_flashes_in_1s": round(worst_gen / 2.0, 2),
            "at": round(worst_gen_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": gen_pass,
        },
        "red_flash": {
            "max_transitions_in_1s": worst_red,
            "max_flashes_in_1s": round(worst_red / 2.0, 2),
            "at": round(worst_red_t, 2),
            "limit_transitions": max_transitions_per_s,
            "limit_flashes": limit_flashes,
            "pass": red_pass,
        },
    }


def _stream_rgb24_frames(path, sample_fps=DEFAULT_FLASH_SAMPLE_FPS, width=160, height=90, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Yield raw RGB24 frames from ffmpeg in O(1) memory with explicit timeout enforcement."""
    frame_bytes = int(width) * int(height) * 3
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-i",
            str(path),
            "-vf",
            f"fps={sample_fps},scale={int(width)}:{int(height)},format=rgb24",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        stdout=subprocess.PIPE,
    )
    try:
        assert p.stdout is not None
        while True:
            buf = p.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            yield buf
    finally:
        if p.stdout is not None:
            p.stdout.close()
        try:
            p.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            p.kill()
            p.wait(timeout=5)
            raise


def flash_screen(
    path,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    max_transitions_per_s=6,
    width=160,
    height=90,
    timeout=DEFAULT_FFMPEG_TIMEOUT,
):
    """Streaming WCAG 2.2 SC 2.3.1 general-luminance + saturated-red flash screener."""
    eff_fps = _resolve_flash_sample_fps(sample_fps=sample_fps)
    return analyze_rgb_frames(
        _stream_rgb24_frames(path, sample_fps=eff_fps, width=width, height=height, timeout=timeout),
        sample_fps=eff_fps,
        max_transitions_per_s=max_transitions_per_s,
        width=width,
        height=height,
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
        help="Run offline live dist/ & plan/ readiness audit as a hard failing gate.",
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
        help="Optional export profile for --inspect-export (youtube-8k60, facebook-1080p60, vertical-9x16-30fps).",
    )
    parser.add_argument(
        "--require-stems",
        action="store_true",
        help="Fail --audit-dist when dubbing WAV stems are missing on disk.",
    )
    parser.add_argument(
        "--strict-previews",
        action="store_true",
        help="Fail --audit-dist when any videos/<episode>/images/*.png preview is not 1280x720.",
    )
    return parser.parse_known_args(argv)


# ---------------------------------------------------------------------------
# Empirical ffprobe + ebur128 + MP4 Atom Export Encoding & Bitrate QC Gate
# ---------------------------------------------------------------------------

MAX_AV_DURATION_DRIFT_S = 0.05
MAX_GOP_SECONDS = 2.0

EXPORT_QC_PROFILES = {
    "youtube-8k60": {
        "name": "youtube-8k60",
        "width": 7680,
        "height": 4320,
        "fps": 60,
        "level": 62,
        "min_bitrate_mbps": 60.0,
        "max_bitrate_mbps": 132.0,
        "audio_sample_rate": 48000,
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_max_dbtp": -1.0,
    },
    "facebook-1080p60": {
        "name": "facebook-1080p60",
        "width": 1920,
        "height": 1080,
        "fps": 60,
        "level": 42,
        "min_bitrate_mbps": 6.0,
        "max_bitrate_mbps": 13.2,
        "audio_sample_rate": 48000,
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_max_dbtp": -1.0,
    },
    "vertical-9x16-30fps": {
        "name": "vertical-9x16-30fps",
        "width": 1080,
        "height": 1920,
        "fps": 30,
        "level": 41,
        "min_bitrate_mbps": 4.0,
        "max_bitrate_mbps": 8.8,
        "audio_sample_rate": 48000,
        "loudness_lufs": -14.0,
        "loudness_tolerance_lu": 1.0,
        "true_peak_max_dbtp": -1.0,
    },
}

EXPORT_QC_PROFILE_ALIASES = {
    "youtube-8k60": "youtube-8k60",
    "facebook-1080p60": "facebook-1080p60",
    "vertical-9x16-30fps": "vertical-9x16-30fps",
    "vertical-9x16": "vertical-9x16-30fps",
    "1080x1920-30fps": "vertical-9x16-30fps",
    "shorts-1080p30": "vertical-9x16-30fps",
}


def _resolve_export_qc_profile(profile):
    """Resolve an export QC profile name or alias to its canonical spec dict."""
    if profile is None:
        return None
    key = str(profile).strip().lower()
    canonical = EXPORT_QC_PROFILE_ALIASES.get(key)
    if canonical is None:
        valid = ", ".join(sorted(EXPORT_QC_PROFILES.keys()))
        raise ValueError(f"Unsupported export QC profile {profile!r}; expected one of: {valid}")
    return dict(EXPORT_QC_PROFILES[canonical])


def _infer_export_qc_profile(width, height, fps):
    """Infer a canonical export QC profile when (width, height, fps) exactly matches one."""
    if width is None or height is None or not fps:
        return None
    fps_i = int(round(float(fps)))
    for spec in EXPORT_QC_PROFILES.values():
        if int(width) == spec["width"] and int(height) == spec["height"] and fps_i == spec["fps"]:
            return dict(spec)
    return None


def _parse_frame_rate(raw):
    """Parse an ffprobe frame-rate fraction string (e.g. '60/1', '30000/1001') to float."""
    if raw is None:
        return 0.0
    text = str(raw).strip()
    if not text or text in ("0/0", "N/A"):
        return 0.0
    try:
        return float(Fraction(text))
    except (ValueError, ZeroDivisionError):
        try:
            return float(text)
        except ValueError:
            return 0.0


def _safe_float(raw):
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or text == "N/A":
        return None
    try:
        return float(text)
    except ValueError:
        return None


def _safe_int(raw):
    if raw is None:
        return None
    text = str(raw).strip()
    if not text or text == "N/A":
        return None
    try:
        return int(text)
    except ValueError:
        try:
            return int(float(text))
        except ValueError:
            return None


def _probe_export_streams(video_path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Run ffprobe to retrieve format + video/audio stream metadata as JSON."""
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-show_streams",
            "-show_format",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe stream probe failed for {video_path}: {(res.stderr or '').strip()}")
    return json.loads(res.stdout or "{}")


def _compute_gop_stats_from_packets(packets):
    """Compute total frame count, keyframe indices, and max GOP length from ffprobe packets."""
    total_frames = len(packets)
    keyframe_indices = [
        idx
        for idx, pkt in enumerate(packets)
        if "K" in str(pkt.get("flags") or "")
    ]
    if total_frames == 0 or not keyframe_indices:
        return {
            "total_frames": total_frames,
            "keyframe_indices": keyframe_indices,
            "max_gop_frames": total_frames,
        }
    intervals = [
        keyframe_indices[i] - keyframe_indices[i - 1]
        for i in range(1, len(keyframe_indices))
    ]
    tail_interval = total_frames - keyframe_indices[-1]
    if tail_interval > 0:
        intervals.append(tail_interval)
    max_gop = max(intervals) if intervals else total_frames
    return {
        "total_frames": total_frames,
        "keyframe_indices": keyframe_indices,
        "max_gop_frames": int(max_gop),
    }


def _probe_export_keyframes(video_path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Run packet-level ffprobe (no full pixel decode) to measure keyframe cadence / max GOP length."""
    res = subprocess.run(
        [
            "ffprobe",
            "-v",
            "error",
            "-select_streams",
            "v:0",
            "-show_entries",
            "packet=pts_time,dts_time,flags",
            "-of",
            "json",
            str(video_path),
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe keyframe probe failed for {video_path}: {(res.stderr or '').strip()}")
    payload = json.loads(res.stdout or "{}")
    return _compute_gop_stats_from_packets(payload.get("packets") or [])


def build_single_pass_audio_qc_cmd(video_path, *, silence_d=2.0):
    """Build a single-pass audio-only (-vn) FFmpeg command combining silencedetect + ebur128=peak=true."""
    return [
        "ffmpeg",
        "-hide_banner",
        "-nostats",
        "-vn",
        "-i",
        str(video_path),
        "-map",
        "0:a:0",
        "-af",
        f"silencedetect=n=-50dB:d={silence_d},ebur128=peak=true",
        "-f",
        "null",
        "-",
    ]


def measure_audio_loudness_and_silence(video_path, *, silence_d=2.0, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Run ebur128=peak=true and silencedetect in ONE audio-only (-vn) FFmpeg pass."""
    res = subprocess.run(
        build_single_pass_audio_qc_cmd(video_path, silence_d=silence_d),
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffmpeg audio QC failed for {video_path}: {(res.stderr or '').strip()[-500:]}")
    err = res.stderr or ""
    idx = err.rfind("Summary:")
    tail = err[idx:] if idx >= 0 else err
    num = r"(-?[\d.]+|-?inf|nan)"
    m_i = re.search(r"I:\s+" + num + r"\s+LUFS", tail, re.IGNORECASE)
    m_lra = re.search(r"LRA:\s+" + num + r"\s+LU", tail, re.IGNORECASE)
    m_tp = re.search(r"Peak:\s+" + num + r"\s+dBFS", tail, re.IGNORECASE)
    if not m_i or not m_tp:
        raise RuntimeError(f"Unable to parse ebur128 Summary from ffmpeg output for {video_path}")
    s_start = [float(x) for x in re.findall(r"silence_start: (-?[\d.]+)", err)]
    s_dur = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", err)]
    silence = [{"start": s, "duration": d} for s, d in zip(s_start, s_dur)]
    return {
        "lufs": float(m_i.group(1)),
        "lra": float(m_lra.group(1)) if m_lra else 0.0,
        "true_peak": float(m_tp.group(1)),
        "silence": silence,
    }


def _measure_export_loudness(video_path, timeout=DEFAULT_FFMPEG_TIMEOUT):
    """Measure integrated LUFS, LRA, and True Peak (dBTP) via single-pass FFmpeg audio QC."""
    res = measure_audio_loudness_and_silence(video_path, timeout=timeout)
    return {
        "lufs": res["lufs"],
        "lra": res["lra"],
        "true_peak": res["true_peak"],
    }


def _inspect_export_container(video_path):
    """Inspect MP4 container atoms (moov before mdat, absence of elst edit lists) in O(1) RAM."""
    tpl_scripts = str(REPO_ROOT / "template" / "scripts")
    if tpl_scripts not in sys.path:
        sys.path.append(tpl_scripts)
    import mp4_atoms  # noqa: E402

    return mp4_atoms.inspect_mp4(video_path)


def evaluate_export_media(
    probe_payload,
    *,
    keyframe_info=None,
    container_info=None,
    loudness_info=None,
    flash_info=None,
    profile=None,
    check_bitrate=True,
    loudness_target_lufs=-14.0,
    loudness_tolerance_lu=1.0,
    true_peak_max_dbtp=-1.0,
    max_av_drift_s=MAX_AV_DURATION_DRIFT_S,
):
    """Evaluate empirical ffprobe, keyframe GOP, MP4 atom, and ebur128 measurements.

    Returns a structured dict with ``ok``, ``profile``, ``checks``, ``violations``, and ``metrics``.
    Every violated invariant produces a clear diagnostic string in ``violations``.
    """
    explicit_spec = _resolve_export_qc_profile(profile)
    streams = (probe_payload or {}).get("streams") or []
    fmt = (probe_payload or {}).get("format") or {}
    v = next((s for s in streams if s.get("codec_type") == "video"), {})
    au = next((s for s in streams if s.get("codec_type") == "audio"), {})

    width = _safe_int(v.get("width"))
    height = _safe_int(v.get("height"))
    fps = _parse_frame_rate(v.get("r_frame_rate") or v.get("avg_frame_rate"))
    inferred_spec = explicit_spec or _infer_export_qc_profile(width, height, fps)
    active_spec = explicit_spec or inferred_spec

    checks = {}
    violations = []

    def record(name, ok, detail, *, actual=None, expected=None):
        checks[name] = {
            "ok": bool(ok),
            "detail": detail,
            "actual": actual,
            "expected": expected,
        }
        if not ok:
            violations.append(detail)

    # 1. Video stream presence & codec_name == "h264"
    codec_name = str(v.get("codec_name") or "").strip().lower()
    if not v:
        record("video_codec", False, "video_codec: missing video stream (expected codec_name='h264')", actual=None, expected="h264")
    else:
        ok_codec = codec_name == "h264"
        record(
            "video_codec",
            ok_codec,
            f"video_codec: codec_name={codec_name!r} (expected 'h264')" if not ok_codec else "codec_name='h264'",
            actual=codec_name,
            expected="h264",
        )

    # 2. H.264 High Profile (CABAC)
    v_profile = str(v.get("profile") or "").strip()
    ok_prof = v_profile == "High"
    record(
        "video_profile",
        ok_prof,
        f"video_profile: profile={v_profile!r} (expected 'High' for CABAC / High Profile)" if not ok_prof else "profile='High'",
        actual=v_profile,
        expected="High",
    )

    # 3. H.264 Level (62 for youtube-8k60, 42 for facebook-1080p60, 41 for vertical 1080x1920@30fps)
    v_level = _safe_int(v.get("level"))
    if active_spec is not None:
        exp_level = int(active_spec["level"])
        ok_level = v_level == exp_level
        record(
            "video_level",
            ok_level,
            (
                f"video_level: level={v_level!r} != expected {exp_level} for profile {active_spec['name']!r}"
                if not ok_level
                else f"level={v_level} ({active_spec['name']})"
            ),
            actual=v_level,
            expected=exp_level,
        )
    else:
        ok_level = v_level is not None and v_level > 0
        record(
            "video_level",
            ok_level,
            f"video_level: missing/invalid H.264 level={v_level!r}" if not ok_level else f"level={v_level}",
            actual=v_level,
            expected=">0",
        )

    # 4. Progressive scan (field_order == "progressive")
    field_order = str(v.get("field_order") or "").strip().lower()
    ok_field = field_order == "progressive"
    record(
        "field_order",
        ok_field,
        f"field_order: field_order={field_order!r} (expected 'progressive', non-interlaced)" if not ok_field else "field_order='progressive'",
        actual=field_order,
        expected="progressive",
    )

    # 5. Pixel format (pix_fmt == "yuv420p")
    pix_fmt = str(v.get("pix_fmt") or "").strip().lower()
    ok_pix = pix_fmt == "yuv420p"
    record(
        "pix_fmt",
        ok_pix,
        f"pix_fmt: pix_fmt={pix_fmt!r} (expected 'yuv420p')" if not ok_pix else "pix_fmt='yuv420p'",
        actual=pix_fmt,
        expected="yuv420p",
    )

    # 6. BT.709 color signaling (color_space, color_primaries, color_transfer == "bt709")
    c_space = str(v.get("color_space") or "").strip().lower()
    c_prim = str(v.get("color_primaries") or "").strip().lower()
    c_trc = str(v.get("color_transfer") or "").strip().lower()
    bad_color = []
    if c_space != "bt709":
        bad_color.append(f"color_space={c_space!r}")
    if c_prim != "bt709":
        bad_color.append(f"color_primaries={c_prim!r}")
    if c_trc != "bt709":
        bad_color.append(f"color_transfer={c_trc!r}")
    ok_color = not bad_color
    record(
        "color_bt709",
        ok_color,
        (
            f"color_bt709: non-BT.709 signaling ({', '.join(bad_color)}; expected all 'bt709')"
            if not ok_color
            else "color_space/color_primaries/color_transfer='bt709'"
        ),
        actual={"color_space": c_space, "color_primaries": c_prim, "color_transfer": c_trc},
        expected={"color_space": "bt709", "color_primaries": "bt709", "color_transfer": "bt709"},
    )

    # 7. Max keyframe interval / GOP length <= 2.0 * fps
    max_gop_frames = None
    max_gop_limit = int(round(MAX_GOP_SECONDS * fps)) if fps > 0 else None
    if keyframe_info is not None:
        max_gop_frames = _safe_int(keyframe_info.get("max_gop_frames"))
        kf_indices = list(keyframe_info.get("keyframe_indices") or [])
        total_frames = _safe_int(keyframe_info.get("total_frames")) or 0
        if total_frames == 0 or not kf_indices:
            record(
                "gop_interval",
                False,
                f"gop_interval: no keyframes detected in video stream (total_frames={total_frames})",
                actual=max_gop_frames,
                expected=f"<= {max_gop_limit} frames",
            )
        elif kf_indices[0] != 0:
            record(
                "gop_interval",
                False,
                f"gop_interval: stream does not start with a keyframe (first keyframe at frame {kf_indices[0]})",
                actual=kf_indices[0],
                expected=0,
            )
        elif max_gop_limit is None or max_gop_limit <= 0:
            record(
                "gop_interval",
                False,
                f"gop_interval: invalid fps ({fps}) prevents GOP verification",
                actual=max_gop_frames,
                expected="<= 2.0 * fps",
            )
        else:
            ok_gop = max_gop_frames is not None and max_gop_frames <= max_gop_limit
            record(
                "gop_interval",
                ok_gop,
                (
                    f"gop_interval: max keyframe interval {max_gop_frames} frames > {max_gop_limit} frames "
                    f"(2.0s @ {fps:g} fps)"
                    if not ok_gop
                    else f"max_gop_frames={max_gop_frames} <= {max_gop_limit} (2.0s @ {fps:g} fps)"
                ),
                actual=max_gop_frames,
                expected=max_gop_limit,
            )

    # 8. Container hygiene: moov before mdat (fast_start == True) & no elst edit lists (edit_list == False)
    fast_start = None
    edit_list = None
    if container_info is not None:
        fast_start = bool(container_info.get("fast_start"))
        edit_list = bool(container_info.get("edit_list"))
        record(
            "container_fast_start",
            fast_start,
            "container_fast_start: moov atom is not before mdat (fast_start=False; run -movflags +faststart)"
            if not fast_start
            else "moov before mdat (fast_start=True)",
            actual=fast_start,
            expected=True,
        )
        record(
            "container_no_edit_list",
            not edit_list,
            "container_no_edit_list: MP4 elst edit list present (edit_list=True; breaks sync/processing)"
            if edit_list
            else "no MP4 elst edit list (edit_list=False)",
            actual=edit_list,
            expected=False,
        )

    # 9. Audio stream: aac (LC), 48000 Hz
    a_codec = str(au.get("codec_name") or "").strip().lower()
    a_profile = str(au.get("profile") or "").strip()
    a_sr = _safe_int(au.get("sample_rate"))
    if not au:
        record(
            "audio_stream",
            False,
            "audio_stream: missing audio stream (expected aac LC @ 48000 Hz)",
            actual=None,
            expected={"codec_name": "aac", "profile": "LC", "sample_rate": 48000},
        )
    else:
        bad_audio = []
        if a_codec != "aac":
            bad_audio.append(f"codec_name={a_codec!r} != 'aac'")
        if a_profile and a_profile.upper() != "LC":
            bad_audio.append(f"profile={a_profile!r} != 'LC' (AAC-LC required)")
        if a_sr != 48000:
            bad_audio.append(f"sample_rate={a_sr!r} != 48000")
        ok_audio = not bad_audio
        record(
            "audio_stream",
            ok_audio,
            f"audio_stream: {', '.join(bad_audio)}" if not ok_audio else "aac LC @ 48000 Hz",
            actual={"codec_name": a_codec, "profile": a_profile or "LC", "sample_rate": a_sr},
            expected={"codec_name": "aac", "profile": "LC", "sample_rate": 48000},
        )

    # 10. Loudness (-14.0 +/- 1.0 LUFS) and True Peak (<= -1.0 dBTP)
    lufs = None
    true_peak = None
    if loudness_info is not None:
        lufs = _safe_float(loudness_info.get("lufs"))
        true_peak = _safe_float(loudness_info.get("true_peak"))
        tgt_lufs = float(active_spec["loudness_lufs"]) if active_spec else float(loudness_target_lufs)
        tol_lu = float(active_spec["loudness_tolerance_lu"]) if active_spec else float(loudness_tolerance_lu)
        max_tp = float(active_spec["true_peak_max_dbtp"]) if active_spec else float(true_peak_max_dbtp)

        bad_loud = []
        if lufs is None or not math.isfinite(lufs) or abs(lufs - tgt_lufs) > tol_lu:
            bad_loud.append(f"integrated loudness {lufs} LUFS outside {tgt_lufs} +/- {tol_lu} LUFS")
        if true_peak is None or not math.isfinite(true_peak) or true_peak > max_tp:
            bad_loud.append(f"true peak {true_peak} dBTP > ceiling {max_tp} dBTP")
        ok_loud = not bad_loud
        record(
            "audio_loudness",
            ok_loud,
            f"audio_loudness: {'; '.join(bad_loud)}" if not ok_loud else f"{lufs:.2f} LUFS / {true_peak:.2f} dBTP",
            actual={"lufs": lufs, "true_peak": true_peak},
            expected={"lufs": f"{tgt_lufs} +/- {tol_lu}", "true_peak": f"<= {max_tp}"},
        )

    # 11. A/V duration parity: abs(video_duration - audio_duration) <= 0.05s
    vdur = _safe_float(v.get("duration"))
    if vdur is None:
        vdur = _safe_float(fmt.get("duration"))
    adur = _safe_float(au.get("duration")) if au else None
    av_diff = None
    if vdur is not None and adur is not None:
        av_diff = round(abs(vdur - adur), 6)
        ok_av = av_diff <= float(max_av_drift_s) + 1e-9
        record(
            "av_duration_parity",
            ok_av,
            (
                f"av_duration_parity: |video({vdur:.3f}s) - audio({adur:.3f}s)| = {av_diff:.3f}s > {max_av_drift_s:.2f}s"
                if not ok_av
                else f"|video({vdur:.3f}s) - audio({adur:.3f}s)| = {av_diff:.3f}s <= {max_av_drift_s:.2f}s"
            ),
            actual=av_diff,
            expected=f"<= {max_av_drift_s}s",
        )
    elif au:
        record(
            "av_duration_parity",
            False,
            f"av_duration_parity: missing stream duration (video={vdur!r}, audio={adur!r})",
            actual=None,
            expected=f"<= {max_av_drift_s}s",
        )

    # 12. VBR bitrate bounds (enforced when profile is selected or inferred with check_bitrate=True)
    raw_v_br = _safe_float(v.get("bit_rate"))
    if raw_v_br is None:
        raw_v_br = _safe_float(fmt.get("bit_rate"))
    v_br_mbps = round(raw_v_br / 1_000_000.0, 3) if raw_v_br is not None else None
    if check_bitrate and active_spec is not None:
        min_mbps = float(active_spec["min_bitrate_mbps"])
        max_mbps = float(active_spec["max_bitrate_mbps"])
        if v_br_mbps is None:
            record(
                "video_bitrate_bounds",
                False,
                f"video_bitrate_bounds: missing video bit_rate for profile {active_spec['name']!r} "
                f"(expected {min_mbps:g}-{max_mbps:g} Mbps)",
                actual=None,
                expected=f"{min_mbps:g}-{max_mbps:g} Mbps",
            )
        else:
            ok_br = min_mbps <= v_br_mbps <= max_mbps
            record(
                "video_bitrate_bounds",
                ok_br,
                (
                    f"video_bitrate_bounds: video bitrate {v_br_mbps:.2f} Mbps outside VBR bounds "
                    f"[{min_mbps:g}, {max_mbps:g}] Mbps for profile {active_spec['name']!r}"
                    if not ok_br
                    else f"{v_br_mbps:.2f} Mbps within [{min_mbps:g}, {max_mbps:g}] Mbps ({active_spec['name']})"
                ),
                actual=v_br_mbps,
                expected=f"{min_mbps:g}-{max_mbps:g} Mbps",
            )

    # 13. WCAG 2.2 SC 2.3.1 Photosensitive Flash Screening (wired automatically on video audits)
    if flash_info is not None:
        ok_flash = bool(flash_info.get("pass"))
        max_tr = flash_info.get("max_transitions_in_1s", 0)
        lim_tr = flash_info.get("limit", 6)
        at_s = flash_info.get("at", 0.0)
        record(
            "flash_screen",
            ok_flash,
            (
                f"flash_screen: WCAG 2.2 SC 2.3.1 violation ({max_tr} opposing transitions in 1s near {at_s}s; limit {lim_tr})"
                if not ok_flash
                else f"WCAG 2.2 SC 2.3.1 passed ({max_tr}/{lim_tr} transitions @ {flash_info.get('sample_fps', DEFAULT_FLASH_SAMPLE_FPS)} fps)"
            ),
            actual=max_tr,
            expected=f"<= {lim_tr}",
        )

    return {
        "ok": len(violations) == 0,
        "profile": active_spec["name"] if active_spec else None,
        "checks": checks,
        "violations": violations,
        "metrics": {
            "codec_name": codec_name,
            "profile": v_profile,
            "level": v_level,
            "field_order": field_order,
            "pix_fmt": pix_fmt,
            "width": width,
            "height": height,
            "fps": round(fps, 3),
            "color_space": c_space,
            "color_primaries": c_prim,
            "color_transfer": c_trc,
            "max_gop_frames": max_gop_frames,
            "max_gop_limit_frames": max_gop_limit,
            "fast_start": fast_start,
            "edit_list": edit_list,
            "audio_codec": a_codec,
            "audio_sample_rate": a_sr,
            "lufs": lufs,
            "true_peak": true_peak,
            "video_duration": vdur,
            "audio_duration": adur,
            "av_duration_diff_s": av_diff,
            "video_bitrate_mbps": v_br_mbps,
        },
    }


_DEFAULT_PROBE_EXPORT_STREAMS = _probe_export_streams
_DEFAULT_FLASH_SCREEN = flash_screen


def inspect_export_media(
    video_path,
    *,
    profile=None,
    check_loudness=True,
    check_keyframes=True,
    check_bitrate=True,
    check_flash=None,
    timeout=DEFAULT_FFPROBE_TIMEOUT,
    loudness_timeout=DEFAULT_FFMPEG_TIMEOUT,
):
    """Empirically verify a rendered MP4 export via ffprobe, MP4 atom scan, ebur128, and WCAG 2.2 SC 2.3.1 flash screening.

    Checks codec_name ('h264'), profile ('High' / CABAC), H.264 level (62 / 42 / 41),
    progressive field_order, pix_fmt ('yuv420p'), BT.709 color signaling, max GOP <= 2.0*fps,
    moov before mdat (fast_start), absence of elst edit lists, AAC-LC 48 kHz audio,
    loudness (-14.0 +/- 1.0 LUFS, true peak <= -1.0 dBTP), A/V duration parity (<= 0.05s),
    profile VBR bitrate bounds, and 60fps+ anti-aliased photosensitive flash screening.
    """
    p = Path(video_path)
    if not p.is_file():
        raise FileNotFoundError(f"Export media file not found: {p}")

    # Validate profile early before running external probes
    _resolve_export_qc_profile(profile)

    probe_payload = _probe_export_streams(p, timeout=timeout)
    streams = probe_payload.get("streams") or []
    v_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    has_video = v_stream is not None
    has_audio = any(s.get("codec_type") == "audio" for s in streams)

    keyframe_info = _probe_export_keyframes(p, timeout=timeout) if (check_keyframes and has_video) else None
    container_info = _inspect_export_container(p) if p.suffix.lower() in (".mp4", ".mov", ".m4v") else None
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
        v_fps = _parse_frame_rate(v_stream.get("r_frame_rate") or v_stream.get("avg_frame_rate"))
        eff_fps = _resolve_flash_sample_fps(native_fps=v_fps if v_fps > 0 else None)
        flash_info = flash_screen(p, sample_fps=eff_fps, timeout=loudness_timeout)

    result = evaluate_export_media(
        probe_payload,
        keyframe_info=keyframe_info,
        container_info=container_info,
        loudness_info=loudness_info,
        flash_info=flash_info,
        profile=profile,
        check_bitrate=check_bitrate,
    )
    result["path"] = str(p)
    if flash_info is not None:
        result["flash_screen"] = flash_info
    return result


def inspect_video_single_pass(
    video_path,
    *,
    black_d=0.5,
    freeze_d=6.0,
    silence_d=2.0,
    total=0.0,
    has_audio=True,
    sample_fps=DEFAULT_FLASH_SAMPLE_FPS,
    max_transitions_per_s=6,
    timeout=DEFAULT_FFMPEG_TIMEOUT,
    include_loudness=False,
    frames_dir=None,
):
    """Run black/freeze/silence detection, optional ebur128/frames, frame-0 uniformity, and WCAG flash screening in ONE FFmpeg decode pass."""
    tpl_scripts = str(REPO_ROOT / "template" / "scripts")
    if tpl_scripts not in sys.path:
        sys.path.append(tpl_scripts)
    import qc as template_qc  # noqa: E402

    return template_qc.run_video_inspection_single_pass(
        video_path,
        black_d=black_d,
        freeze_d=freeze_d,
        silence_d=silence_d,
        total=total,
        has_audio=has_audio,
        sample_fps=_resolve_flash_sample_fps(sample_fps=sample_fps),
        max_transitions_per_s=max_transitions_per_s,
        timeout=timeout,
        include_loudness=include_loudness,
        frames_dir=frames_dir,
    )


def check_rendered_png_indigo_dominance(
    png_path,
    *,
    target_rgb=DEFAULT_INDIGO_BG_RGB,
    max_channel_delta=45,
    min_indigo_ratio=0.35,
):
    """Manim-free pure-Pillow check verifying a rendered 16:9 PNG uses deep indigo (#12002B) background dominance."""
    from PIL import Image, ImageChops, ImageStat

    p = Path(png_path)
    if not p.is_file():
        raise FileNotFoundError(f"Rendered PNG not found: {p}")
    with Image.open(p) as im:
        rgb = im.convert("RGB")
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


def audit_rendered_pngs(png_paths, *, min_indigo_ratio=0.35):
    """Run Manim-free indigo dominance checks across one or more rendered PNG paths."""
    results = []
    violations = []
    for p in png_paths:
        rec = check_rendered_png_indigo_dominance(p, min_indigo_ratio=min_indigo_ratio)
        results.append(rec)
        if not rec["ok"]:
            violations.append(
                f"{rec['path']}: indigo dominance {rec['indigo_ratio']:.2%} < {rec['min_indigo_ratio']:.2%} "
                f"(mean_rgb={rec['mean_rgb']})"
            )
    return {
        "ok": len(violations) == 0,
        "results": results,
        "violations": violations,
    }


# ---------------------------------------------------------------------------
# Deterministic 100/100 Architectural & Quality Score Gate
# ---------------------------------------------------------------------------

def check_wcag_contrast():
    """Verify exhaustive WCAG 2.2 AA contrast across the main 16:9 theme palette."""
    from pipeline import theme

    try:
        pairs = theme.validate_all_wcag_pairs()
        return {
            "name": "wcag_contrast",
            "ok": True,
            "detail": (
                f"WCAG 2.2 AA gate passed "
                f"({len(pairs)} main 16:9 pairs verified)"
            ),
            "main_pairs": len(pairs),
        }
    except Exception as exc:
        return {
            "name": "wcag_contrast",
            "ok": False,
            "detail": f"WCAG 2.2 AA gate failed: {exc}",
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
    "cine_cued",
    "cine_cued_hud",
    "cine_graph",
    "cine_graph_hud",
    "cine_linear",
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
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    module_env = _collect_numeric_assignments(tree.body)
    violations = []
    waits_checked = 0

    # Inspect WORD_CUES = [(key, word, timestamp_s), ...] in anim*.py modules
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            for tgt in stmt.targets:
                if isinstance(tgt, ast.Name) and tgt.id == "WORD_CUES" and isinstance(stmt.value, (ast.List, ast.Tuple)):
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
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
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
    script_path = ep_dir / "script-round36.txt"
    if not script_path.is_file():
        script_path = root / "video" / "script-round36.txt"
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

    shots14_path = ep_dir / "chapters" / "shots14_tests.py"
    if not shots14_path.is_file():
        shots14_path = root / "chapters" / "shots14_tests.py"
    if not shots14_path.is_file():
        shots14_path = root / "shots14_tests.py"
    if shots14_path.is_file():
        literals = list(_non_docstring_string_literals(shots14_path))
        seen_hits = set()
        for lineno, literal in literals:
            for pat in _PREMATURE_PROMISE_PATTERNS:
                for match in pat.finditer(literal):
                    snippet = match.group(0).strip()
                    key = (lineno, snippet)
                    if key not in seen_hits:
                        seen_hits.add(key)
                        findings.append(
                            f"shots14_tests.py:{lineno}: premature future-dated closing promise {snippet!r}"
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
                                f"shots14_tests.py:{ln1}-{ln2}: premature split future-dated closing promise {snippet!r}"
                            )
    return findings


def check_retention_pacing(
    repo_root=REPO_ROOT,
    max_static_hold=MAX_STATIC_HOLD_SECONDS,
    strict_files=STRICT_HOLD_SHOT_FILES,
    strict_limit=STRICT_STATIC_HOLD_SECONDS,
    episode_dir=None,
):
    """Audit literal, computed, and production-helper static holds across shots*.py/anim*.py and flag premature closing promises."""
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
    violations = []
    waits_checked = 0

    for sf in shot_files + anim_files:
        limit = strict_limit if sf.name in strict_files else max_static_hold
        checked, mod_violations = _audit_module_pacing(sf, limit)
        waits_checked += checked
        violations.extend(mod_violations)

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
        "detail": detail,
        "violations": violations,
    }


def check_media_mastering_readiness(timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Verify local sandbox FFmpeg/ffprobe binaries and canonical -14 LUFS mastering readiness."""
    from pipeline import audio_master

    errors = []
    versions = {}
    for binary in ("ffmpeg", "ffprobe"):
        try:
            res = subprocess.run(
                [binary, "-version"],
                capture_output=True,
                text=True,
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
    from pipeline import build_video

    # pipeline/build_video.py prepends template/scripts to sys.path; keep REPO_ROOT first so
    # root CORE_MODULES (arabic_text, components, realmedia, theme) are never shadowed.
    repo_str = str(REPO_ROOT)
    if repo_str in sys.path:
        sys.path.remove(repo_str)
    sys.path.insert(0, repo_str)

    errors = []
    for mod_name in CORE_MODULES:
        try:
            importlib.import_module(mod_name)
        except Exception as exc:
            errors.append(f"import {mod_name}: {exc}")

    mastering = check_media_mastering_readiness()
    if not mastering["ok"]:
        errors.append(f"media mastering readiness: {mastering['detail']}")

    smoke_targets = []
    try:
        smoke_targets = build_video.resolve_smoke_targets(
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
        detail = (
            f"{len(CORE_MODULES)} core modules + FFmpeg -14 LUFS mastering ready; "
            f"smoke policy ok ({smoke_note})"
        )
    else:
        detail = "; ".join(errors)
    return {
        "name": "core_and_smoke",
        "ok": ok,
        "detail": detail,
        "smoke_targets": [t[1] for t in smoke_targets],
        "mastering_ready": mastering["ok"],
    }


def compute_quality_score(check_results, weights=QUALITY_WEIGHTS):
    """Compute deterministic 0..100 quality score and structured breakdown from check results."""
    by_name = {c["name"]: c for c in check_results}
    breakdown = []
    total_score = 0
    max_score = sum(weights.values())

    for name, max_pts in weights.items():
        rec = by_name.get(name, {"ok": False, "detail": "check did not run"})
        ok = bool(rec.get("ok"))
        pts = max_pts if ok else 0
        total_score += pts
        breakdown.append({
            "name": name,
            "points": pts,
            "max_points": max_pts,
            "ok": ok,
            "detail": rec.get("detail", ""),
        })

    return {
        "score": total_score,
        "max_score": max_score,
        "passed": total_score == max_score,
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
        tag = "PASS" if item["ok"] else "FAIL"
        lines.append(
            f"  [{tag}] {item['name']:18s} {item['points']:2d}/{item['max_points']:2d}  {item['detail']}"
        )
    lines.append("-" * 72)
    return "\n".join(lines)


def _run_subprocess(cmd, *, cwd=None, env=None, timeout=DEFAULT_PYTEST_TIMEOUT):
    return subprocess.run(cmd, cwd=cwd, env=env, timeout=timeout)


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


def _parse_srt_end_seconds(srt_path):
    """Return `(cue_count, last_cue_end_seconds)` parsed from an SRT file."""
    text = Path(srt_path).read_text(encoding="utf-8")
    matches = list(_SRT_TIME_RE.finditer(text))
    if not matches:
        return 0, 0.0
    m = matches[-1]
    eh, em, es, ems = int(m.group(5)), int(m.group(6)), int(m.group(7)), int(m.group(8))
    end_s = eh * 3600 + em * 60 + es + ems / 1000.0
    return len(matches), round(end_s, 3)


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
    and chapter `(ts_str, seconds, label)` entries from `dist/metadata_seo.md`."""
    title = ""
    m_sec1 = re.search(r"^##\s*1\..*?(?=^##\s*2\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    if m_sec1:
        m_bt = re.search(r"`([^`]+)`", m_sec1.group(0))
        if m_bt:
            title = m_bt.group(1).strip()

    opening_lines = []
    m_sec3 = re.search(r"^##\s*3\..*?(?=^###\s*|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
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
    for raw_ln in meta_text.splitlines():
        m_ch = _CHAPTER_LINE_RE.match(raw_ln)
        if m_ch:
            ts_str = m_ch.group(1)
            chapters.append((ts_str, _parse_chapter_timestamp_seconds(ts_str), m_ch.group(2).strip()))

    return title, opening_lines, chapters


def _extract_tags_from_metadata(meta_text):
    """Extract YouTube tags text from section 5 of `dist/metadata_seo.md`."""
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
    if tags and len(tags) > MAX_YT_TAGS_CHARS:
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
    """Read (width, height) from a PNG file using pure-stdlib IHDR parsing (Pillow fallback if needed)."""
    p = Path(png_path)
    with p.open("rb") as fh:
        hdr = fh.read(24)
    if len(hdr) >= 24 and hdr[:8] == b"\x89PNG\r\n\x1a\n" and hdr[12:16] == b"IHDR":
        w, h = struct.unpack(">II", hdr[16:24])
        return int(w), int(h)
    from PIL import Image as _PILImage

    with _PILImage.open(p) as im:
        return int(im.width), int(im.height)


def audit_shot_preview_dimensions(
    episode_dir=None,
    *,
    repo_root=REPO_ROOT,
    expected_size=EXPECTED_PREVIEW_SIZE,
):
    """Empirical HD 1280x720 dimension glob audit over `videos/<episode>/images/*.png`."""
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=repo_root)
    images_dir = ep_dir / "images"
    exp_w, exp_h = int(expected_size[0]), int(expected_size[1])
    pngs = sorted(images_dir.glob("*.png")) if images_dir.is_dir() else []
    non_hd = []
    violations = []
    for p in pngs:
        try:
            w, h = _read_png_dimensions(p)
            if (w, h) != (exp_w, exp_h):
                non_hd.append({"file": p.name, "width": w, "height": h})
                violations.append(
                    f"{p.name}: preview dimensions {w}x{h} != expected {exp_w}x{exp_h}"
                )
        except Exception as exc:
            violations.append(f"{p.name}: failed to read PNG dimensions ({exc})")
    return {
        "ok": not violations,
        "images_dir": str(images_dir),
        "checked_count": len(pngs),
        "expected_size": [exp_w, exp_h],
        "non_hd_files": non_hd,
        "violations": violations,
    }


def check_media_manifest_native_resolution(
    manifest_path=None,
    *,
    repo_root=REPO_ROOT,
    min_source_width=MIN_MANIFEST_NATIVE_WIDTH,
    min_source_height=MIN_MANIFEST_NATIVE_HEIGHT,
    require_source_dims=False,
):
    """Verify native `source_width`/`source_height` floors in `assets/media_manifest.json` (not only upscaled plate widths)."""
    mpath = Path(manifest_path) if manifest_path is not None else (Path(repo_root) / "assets" / "media_manifest.json")
    if not mpath.is_file():
        return {
            "ok": True,
            "status": "SKIPPED_MISSING",
            "checked_count": 0,
            "native_dims_count": 0,
            "violations": [],
        }
    try:
        entries = json.loads(mpath.read_text(encoding="utf-8"))
    except json.JSONDecodeError as exc:
        return {
            "ok": False,
            "status": "FAIL",
            "checked_count": 0,
            "native_dims_count": 0,
            "violations": [f"Invalid JSON in {mpath.name}: {exc}"],
        }
    if not isinstance(entries, list):
        return {
            "ok": False,
            "status": "FAIL",
            "checked_count": 0,
            "native_dims_count": 0,
            "violations": [f"{mpath.name}: expected JSON list of asset entries"],
        }

    violations = []
    native_dims_count = 0
    for idx, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue
        label = str(entry.get("path") or f"entry[{idx}]")
        sw = _safe_int(entry.get("source_width"))
        sh = _safe_int(entry.get("source_height"))
        if sw is None or sh is None:
            if require_source_dims:
                violations.append(f"{label}: missing native source_width/source_height metadata")
            continue
        native_dims_count += 1
        if sw < int(min_source_width) or sh < int(min_source_height):
            violations.append(
                f"{label}: native source resolution {sw}x{sh} below floor {min_source_width}x{min_source_height} "
                f"(upscaled plate={entry.get('width')}x{entry.get('height')})"
            )

    return {
        "ok": not violations,
        "status": "PASS" if not violations else "FAIL",
        "checked_count": len(entries),
        "native_dims_count": native_dims_count,
        "violations": violations,
    }


def discover_pytest_command():
    """Robustly locate a working pytest invocation (current interpreter `-m pytest` or `pytest` on PATH)."""
    if importlib.util.find_spec("pytest") is not None:
        return [sys.executable, "-m", "pytest"]
    pytest_bin = shutil.which("pytest")
    if pytest_bin:
        return [pytest_bin]
    return None


def _probe_wav_stem_spec(wav_path, timeout=DEFAULT_FFPROBE_TIMEOUT):
    """Probe a WAV stem with ffprobe (explicit timeout=) and return stream metadata."""
    res = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-select_streams", "a:0",
            "-show_entries", "stream=codec_name,sample_rate,channels,bits_per_raw_sample,bits_per_sample",
            "-of", "json",
            str(wav_path),
        ],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if res.returncode != 0:
        raise RuntimeError(f"ffprobe failed on {wav_path.name}: {(res.stderr or '').strip()}")
    payload = json.loads(res.stdout or "{}")
    streams = payload.get("streams") or []
    if not streams:
        raise RuntimeError(f"No audio stream found in {wav_path.name}")
    st = streams[0]
    return {
        "codec_name": str(st.get("codec_name") or ""),
        "sample_rate": int(st.get("sample_rate") or 0),
        "channels": int(st.get("channels") or 0),
    }


def _parse_caption_cues(path):
    """Parse `(start_s, end_s, lines)` tuples from an SRT or WebVTT file."""
    text = Path(path).read_text(encoding="utf-8")
    raw_lines = [ln.rstrip("\r") for ln in text.splitlines()]
    cues = []
    idx = 0
    while idx < len(raw_lines):
        m = _SRT_TIME_RE.search(raw_lines[idx])
        if m:
            sh, sm, ss, sms = int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4))
            eh, em, es, ems = int(m.group(5)), int(m.group(6)), int(m.group(7)), int(m.group(8))
            start_s = sh * 3600 + sm * 60 + ss + sms / 1000.0
            end_s = eh * 3600 + em * 60 + es + ems / 1000.0
            idx += 1
            payload = []
            while idx < len(raw_lines) and raw_lines[idx].strip() != "":
                payload.append(raw_lines[idx])
                idx += 1
            cues.append((start_s, end_s, payload))
        else:
            idx += 1
    return cues


def _validate_ar_webvtt(vtt_text):
    """Validate Arabic WebVTT headers and basic timed-cue structure."""
    errors = []
    head_lines = [ln.strip() for ln in vtt_text.splitlines()[:5]]
    if not head_lines or head_lines[0] != "WEBVTT":
        errors.append("missing WEBVTT header")
    if "Kind: captions" not in head_lines:
        errors.append("missing 'Kind: captions' header")
    if "Language: ar" not in head_lines:
        errors.append("missing 'Language: ar' header")
    return {"ok": not errors, "errors": errors}


def check_captions_readability(deliver_dir):
    """Validate main 16:9 caption readability (WebVTT headers, line count, line length, overlaps, CPS/duration)."""
    d_dir = Path(deliver_dir)
    violations = []
    files_checked = []

    caption_specs = [
        ("captions.ar.vtt", "ar", True, True),
        ("captions.en.vtt", "en", True, True),
        ("captions.ar.srt", "ar", False, False),
        ("captions.en.srt", "en", False, False),
    ]

    for fname, lang, is_vtt, strict_timing in caption_specs:
        fpath = d_dir / fname
        if not fpath.is_file():
            continue
        files_checked.append(fname)
        raw_text = fpath.read_text(encoding="utf-8")

        if is_vtt:
            if lang == "ar":
                vtt_rep = _validate_ar_webvtt(raw_text)
                if not vtt_rep.get("ok"):
                    for err in (vtt_rep.get("errors") or [])[:5]:
                        violations.append(f"dist/{fname}: {err}")
            else:
                head_lines = [ln.strip() for ln in raw_text.splitlines()[:5]]
                if not head_lines or head_lines[0] != "WEBVTT":
                    violations.append(f"dist/{fname}: missing WEBVTT header")
                if "Kind: captions" not in head_lines:
                    violations.append(f"dist/{fname}: missing 'Kind: captions' header")
                if f"Language: {lang}" not in head_lines:
                    violations.append(f"dist/{fname}: missing 'Language: {lang}' header")

        cues = _parse_caption_cues(fpath)
        if not cues:
            violations.append(f"dist/{fname}: contains zero timed cues")
            continue

        enforce_dur_cps = strict_timing or len(cues) > 2
        max_chars = MAX_EN_CAPTION_CHARS_PER_LINE if lang == "en" else MAX_CAPTION_CHARS_PER_LINE
        max_cps = MAX_EN_CAPTION_CPS if lang == "en" else MAX_CAPTION_CPS
        prev_end = -1.0
        for ci, (start_s, end_s, lines) in enumerate(cues, start=1):
            dur = end_s - start_s
            if dur <= 0:
                violations.append(f"dist/{fname} cue {ci}: non-positive duration ({dur:.3f}s)")
            if prev_end >= 0.0 and start_s < prev_end - 1e-6:
                violations.append(
                    f"dist/{fname} cue {ci}: overlaps previous cue ({start_s:.3f}s < {prev_end:.3f}s)"
                )
            prev_end = end_s

            if not lines:
                violations.append(f"dist/{fname} cue {ci}: empty cue text")
                continue
            if len(lines) > MAX_CAPTION_LINES:
                violations.append(
                    f"dist/{fname} cue {ci}: {len(lines)} lines > max {MAX_CAPTION_LINES}"
                )
            visible_lines = [_BIDI_CTRL_RE.sub("", ln).strip() for ln in lines]
            for li, vln in enumerate(visible_lines, start=1):
                if len(vln) > max_chars:
                    violations.append(
                        f"dist/{fname} cue {ci} line {li}: {len(vln)} chars > max {max_chars}"
                    )
            if enforce_dur_cps and dur > 0:
                if dur < MIN_CAPTION_DUR_S - 1e-3:
                    violations.append(
                        f"dist/{fname} cue {ci}: duration {dur:.3f}s < min {MIN_CAPTION_DUR_S:.3f}s"
                    )
                if dur > MAX_CAPTION_DUR_S + 1e-3:
                    violations.append(
                        f"dist/{fname} cue {ci}: duration {dur:.3f}s > max {MAX_CAPTION_DUR_S:.3f}s"
                    )
                total_chars = sum(len(vln) for vln in visible_lines)
                cps = total_chars / dur
                if cps > max_cps + 0.05:
                    violations.append(
                        f"dist/{fname} cue {ci}: reading speed {cps:.1f} CPS > max {max_cps:.1f}"
                    )

    return {
        "ok": not violations,
        "files_checked": files_checked,
        "violations": violations,
    }


def check_live_delivery_readiness(
    root_dir=REPO_ROOT,
    episode_dir=None,
    *,
    require_stems=False,
    strict_previews=False,
):
    """Offline audit of live `dist/` and `plan/` artifacts on disk.

    Validates:
      1. `dist/metadata_seo.md` (title <= 70 chars, search-intent opening lines,
         zero literal diacritic-stripped token overlap with Variant A thumbnail questions,
         and strictly monotonic chapters within the final cue end of `dist/captions.ar.srt`).
      2. `dist/thumbnails/manifest.json` (portable repo-relative POSIX paths with zero `/app/`,
         `#12002B` background, `has_channel_logo: false`, >= 2 A/B variants, and strictly two
         emotional questions with no forbidden third badge text).
      3. `plan/sources_tool.py export-youtube` (explicit timeout=, zero QA_LEAK_PATTERNS hits,
         100% deep HTTPS URLs).
      4. `pipeline/localization_and_publish.py::validate_kit` + `dist/localization_manifest.json`
         (`dubbing_me_stem_spec` + `captions_sync`).
      5. Any existing WAV stems in `dist/dubbing_stems/` or `dist/stems/` (`pcm_s24le`, `48000` Hz, `2` channels).
    """
    from plan import sources_tool as src_mod
    from pipeline import localization_and_publish as loc_mod

    root = Path(root_dir)
    deliver_dir = root / "dist"
    checks = {}
    all_violations = []

    # --- 1. Thumbnails manifest (parsed first so Variant A questions are available for overlap check) ---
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
            thumb_violations.append(f"Invalid JSON in dist/thumbnails/manifest.json: {exc}")

    if isinstance(thumb_data, dict):
        # Validate top-level & per-variant fields
        entries_to_check = [("top-level", thumb_data)]
        variants = thumb_data.get("variants")
        if not isinstance(variants, dict) or len(variants) < 2:
            thumb_violations.append(
                f"dist/thumbnails/manifest.json must define >= 2 A/B variants (found {len(variants) if isinstance(variants, dict) else 0})"
            )
        else:
            for vid, vobj in variants.items():
                if isinstance(vobj, dict):
                    entries_to_check.append((f"variant:{vid}", vobj))

        platform_covers = thumb_data.get("platform_covers")
        if isinstance(platform_covers, dict):
            for pkey in ("vertical-9x16", "vertical_shorts", "facebook_companion", "shorts_to_long_funnel"):
                if pkey in platform_covers:
                    thumb_violations.append(
                        f"thumbnails/manifest.json platform_covers contains forbidden key {pkey!r} for iraq-digital-govt"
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

        for scope, obj in entries_to_check:
            out_p = obj.get("output_path")
            if not _is_portable_repo_posix_path(out_p):
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] non-portable output_path: {out_p!r}"
                )
            bg = str(obj.get("bg_color") or "").strip().upper()
            if bg != REQUIRED_THUMB_BG:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] bg_color={obj.get('bg_color')!r} != {REQUIRED_THUMB_BG!r}"
                )
            if obj.get("has_channel_logo") is not False:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] has_channel_logo must be false (got {obj.get('has_channel_logo')!r})"
                )
            if "hero_embedded_text" in obj or obj.get("hero_render_mode") == "manim_3d":
                if obj.get("hero_embedded_text") is not False:
                    thumb_violations.append(
                        f"thumbnails/manifest.json [{scope}] hero_embedded_text must be false "
                        f"(got {obj.get('hero_embedded_text')!r})"
                    )
            q1 = str(obj.get("question_primary") or "").strip()
            q2 = str(obj.get("question_secondary") or "").strip()
            if not q1 or not q2:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] must define both question_primary and question_secondary"
                )
            else:
                q1_words = len(q1.split())
                q2_words = len(q2.split())
                if q1_words > 4:
                    thumb_violations.append(
                        f"thumbnails/manifest.json [{scope}] question_primary exceeds 4 words ({q1_words}): {q1!r}"
                    )
                if q2_words > 4:
                    thumb_violations.append(
                        f"thumbnails/manifest.json [{scope}] question_secondary exceeds 4 words ({q2_words}): {q2!r}"
                    )
                if (q1_words + q2_words) > 7:
                    thumb_violations.append(
                        f"thumbnails/manifest.json [{scope}] total cover words exceed 7 ({q1_words + q2_words})"
                    )
            # Enforce approved backdrop_mode & forbid cheap/boxy cover regressions
            allowed_backdrop_modes = {"modeg_indigo_relief", "photographic_scrim"}
            if "backdrop_mode" in obj and obj.get("backdrop_mode") not in allowed_backdrop_modes:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] forbids unapproved backdrop_mode={obj.get('backdrop_mode')!r}"
                )
            if "backdrop_source" in obj:
                bsrc = obj.get("backdrop_source")
                if not bsrc or not _is_portable_repo_posix_path(bsrc) or not (root / str(bsrc)).is_file():
                    thumb_violations.append(
                        f"thumbnails/manifest.json [{scope}] missing or non-portable backdrop_source: {bsrc!r}"
                    )
            if obj.get("emblem_style") == "white_sticker":
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] forbids harsh white_sticker emblem_style"
                )
            if (
                obj.get("hero_render_mode") == "modeg_indigo_identity"
                and obj.get("emblem_style") != "clean_white_square"
            ):
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] modeg_indigo_identity requires emblem_style='clean_white_square' "
                    f"(got {obj.get('emblem_style')!r})"
                )
            if isinstance(obj.get("divider_lines"), int) and obj["divider_lines"] > 1:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] forbids arbitrary divider_lines={obj['divider_lines']}"
                )
            # Pixel-level relief/texture variance & bottom-right timestamp clearance when PNG exists on disk
            if isinstance(out_p, str) and _is_portable_repo_posix_path(out_p):
                png_file = root / out_p
                if png_file.is_file():
                    try:
                        from PIL import Image as _PILImage, ImageStat as _PILImageStat

                        with _PILImage.open(png_file) as _im:
                            _rgb = _im.convert("RGB")
                            _w, _h = _rgb.size
                            if _h > _w or (_w, _h) == (1080, 1920):
                                thumb_violations.append(
                                    f"thumbnails/manifest.json [{scope}] forbids vertical 9:16 cover {_w}x{_h} in dist/"
                                )
                            # Left relief/focal zone must have real visual dynamic range (scaled to resolution)
                            _fy0, _fy1 = int(_h * 350 / 2160), int(_h * 1800 / 2160)
                            _fx0, _fx1 = int(_w * 120 / 3840), int(_w * 1450 / 3840)
                            _focal_stat = _PILImageStat.Stat(_rgb.crop((_fx0, _fy0, _fx1, _fy1)))
                            _ch_means = _focal_stat.mean
                            _ch_vars = _focal_stat.var
                            _overall_mean = sum(_ch_means) / len(_ch_means)
                            _focal_std = (
                                (sum(_ch_vars) + sum((_m - _overall_mean) ** 2 for _m in _ch_means))
                                / len(_ch_means)
                            ) ** 0.5
                            if _focal_std < 12.0:
                                thumb_violations.append(
                                    f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} lacks relief/focal dynamic range (std={_focal_std:.2f} < 12.0)"
                                )
                            # Pixel-level contract check (100% pure Pillow, zero numpy)
                            if obj.get("hero_render_mode") == "modeg_indigo_identity":
                                # 1. Deep #12002B indigo canvas on top-left corner
                                _tl_means = _PILImageStat.Stat(
                                    _rgb.crop((int(_w * 0.005), int(_h * 0.01), int(_w * 0.03), int(_h * 0.05)))
                                ).mean
                                _tl_dist = (
                                    (_tl_means[0] - DEFAULT_INDIGO_BG_RGB[0]) ** 2
                                    + (_tl_means[1] - DEFAULT_INDIGO_BG_RGB[1]) ** 2
                                    + (_tl_means[2] - DEFAULT_INDIGO_BG_RGB[2]) ** 2
                                ) ** 0.5
                                if _tl_dist >= 32.0 or not (_tl_means[2] > _tl_means[0] > _tl_means[1]):
                                    thumb_violations.append(
                                        f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} top-left canvas is not deep #12002B indigo (rgb={tuple(round(c, 1) for c in _tl_means)})"
                                    )
                                # 2. Large pure-white MoDEG emblem panel on right (>= 72% of frame height)
                                _rx0 = int(_w * 0.50)
                                _ry1 = int(_h * 0.96)
                                _white_mask = (
                                    _rgb.crop((_rx0, 0, _w, _ry1))
                                    .convert("L")
                                    .point(lambda p: 255 if p >= 245 else 0)
                                )
                                _wbbox = _white_mask.getbbox()
                                _emblem_h_ratio = ((_wbbox[3] - _wbbox[1]) / float(_h)) if _wbbox else 0.0
                                if _emblem_h_ratio < 0.72:
                                    thumb_violations.append(
                                        f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} MoDEG pure-white emblem panel too small "
                                        f"(height_ratio={_emblem_h_ratio:.3f} < 0.720 — do not shrink the emblem)"
                                    )
                                _meta_h_ratio = obj.get("emblem_height_ratio")
                                if isinstance(_meta_h_ratio, (int, float)) and float(_meta_h_ratio) < 0.72:
                                    thumb_violations.append(
                                        f"thumbnails/manifest.json [{scope}] emblem_height_ratio={_meta_h_ratio:.3f} < 0.720"
                                    )
                                # 3. Exact official MoDEG Arabic copy matching assets/emblems/modeg-bg.png
                                if (
                                    obj.get("question_primary") != "نحو اقتصاد رقمي"
                                    or obj.get("question_secondary") != "وحوكمة ذكية"
                                    or obj.get("subtitle") != "التحول الرقمي  •  الحوكمة  •  الاقتصاد الرقمي"
                                ):
                                    thumb_violations.append(
                                        f"thumbnails/manifest.json [{scope}] modeg_indigo_identity copy does not match official modeg-bg.png text"
                                    )
                            else:
                                # Non-MoDEG covers: bottom-right timestamp exclusion zone must remain clean & dark
                                _ty0, _tx0 = int(_h * 1760 / 2160), int(_w * 3120 / 3840)
                                _ts_means = _PILImageStat.Stat(_rgb.crop((_tx0, _ty0, _w, _h))).mean
                                _ts_mean = sum(_ts_means) / len(_ts_means)
                                if _ts_mean >= 45.0:
                                    thumb_violations.append(
                                        f"thumbnails/manifest.json [{scope}] rendered PNG {out_p!r} timestamp zone too bright (mean={_ts_mean:.1f} >= 45.0)"
                                    )
                    except Exception as exc:
                        thumb_violations.append(
                            f"thumbnails/manifest.json [{scope}] failed to inspect rendered PNG {out_p!r}: {exc}"
                        )
            # Forbidden third badge text (highlight_badge / badge / rendered_boxes.badge)
            badge_val = obj.get("highlight_badge")
            if isinstance(badge_val, str) and badge_val.strip():
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] contains forbidden third badge text: highlight_badge={badge_val!r}"
                )
            rendered_boxes = obj.get("rendered_boxes")
            if isinstance(rendered_boxes, dict) and "badge" in rendered_boxes:
                thumb_violations.append(
                    f"thumbnails/manifest.json [{scope}] contains forbidden rendered_boxes['badge']"
                )

        # Extract Variant A questions for title overlap check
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

    checks["thumbnails_manifest"] = {
        "ok": not thumb_violations,
        "violations": thumb_violations,
    }
    all_violations.extend(thumb_violations)

    # --- 2. metadata_seo.md + captions.ar.srt chapter sync & title/thumbnail overlap ---
    meta_violations = []
    meta_path = deliver_dir / "metadata_seo.md"
    ar_srt_path = deliver_dir / "captions.ar.srt"

    if not meta_path.is_file():
        meta_violations.append("Missing dist/metadata_seo.md")
    else:
        meta_text = meta_path.read_text(encoding="utf-8")
        title, opening_lines, chapters = _extract_primary_title_and_opening(meta_text)
        if not title:
            meta_violations.append("dist/metadata_seo.md missing primary title in section 1")
        elif len(title) > MAX_YT_TITLE_CHARS:
            meta_violations.append(
                f"dist/metadata_seo.md primary title length {len(title)} > {MAX_YT_TITLE_CHARS} chars"
            )

        opening_blob = " ".join(opening_lines).strip()
        if len(opening_blob) < 40:
            meta_violations.append(
                "dist/metadata_seo.md missing substantive search-intent opening lines in section 3"
            )
        tags_text = _extract_tags_from_metadata(meta_text)
        m_yt_desc = re.search(r"^##\s*3\..*?(?=^###\s*المصادر|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
        yt_description = m_yt_desc.group(0).strip() if m_yt_desc else opening_blob
        upload_limit_errs = validate_youtube_upload_limits(
            title=title,
            description=yt_description,
            tags=tags_text,
            chapters=chapters,
        )
        for err in upload_limit_errs:
            if not any(err in existing for existing in meta_violations):
                meta_violations.append(f"dist/metadata_seo.md {err}")

        if title and variant_a_questions:
            title_tokens = _strip_diacritics_tokens(title)
            thumb_tokens = set()
            for q in variant_a_questions:
                thumb_tokens.update(_strip_diacritics_tokens(q))
            overlap = sorted(title_tokens & thumb_tokens)
            if overlap:
                meta_violations.append(
                    f"dist/metadata_seo.md primary title overlaps Variant A thumbnail tokens: {overlap}"
                )

        if not chapters:
            meta_violations.append("dist/metadata_seo.md has no chapter timestamps")
        else:
            if chapters[0][1] != 0:
                meta_violations.append(
                    f"dist/metadata_seo.md first chapter must start at 00:00 (got {chapters[0][0]})"
                )
            for idx in range(1, len(chapters)):
                if chapters[idx][1] <= chapters[idx - 1][1]:
                    meta_violations.append(
                        f"dist/metadata_seo.md chapter timestamps not strictly monotonic: "
                        f"{chapters[idx - 1][0]} -> {chapters[idx][0]}"
                    )

            for idx, (ts_str, _, ch_label) in enumerate(chapters, start=1):
                clean_label = ch_label.strip()
                word_count = len(clean_label.split())
                if word_count > MAX_CHAPTER_TITLE_WORDS or len(clean_label) > MAX_CHAPTER_TITLE_CHARS:
                    meta_violations.append(
                        f"dist/metadata_seo.md chapter {idx} ({ts_str}) title not concise "
                        f"({word_count} words, {len(clean_label)} chars; max "
                        f"{MAX_CHAPTER_TITLE_WORDS} words / {MAX_CHAPTER_TITLE_CHARS} chars): {clean_label!r}"
                    )

            if not ar_srt_path.is_file():
                meta_violations.append("Missing dist/captions.ar.srt for chapter-sync verification")
            else:
                ar_cue_count, srt_end_s = _parse_srt_end_seconds(ar_srt_path)
                if ar_cue_count == 0 or srt_end_s <= 0.0:
                    meta_violations.append("dist/captions.ar.srt has no valid timestamped cues")
                else:
                    over_chapters = [
                        f"{ts} ({sec}s > {srt_end_s:.3f}s)"
                        for ts, sec, _ in chapters
                        if sec > srt_end_s
                    ]
                    if over_chapters:
                        meta_violations.append(
                            f"dist/metadata_seo.md chapter(s) exceed captions.ar.srt end ({srt_end_s:.3f}s): "
                            f"{', '.join(over_chapters[:5])}"
                        )

    checks["metadata_seo"] = {
        "ok": not meta_violations,
        "violations": meta_violations,
    }
    all_violations.extend(meta_violations)

    # --- 3. plan/sources_tool.py export-youtube (QA leaks & 100% deep HTTPS URLs) ---
    src_violations = []
    sources_tool_path = root / "plan" / "sources_tool.py"
    if not sources_tool_path.is_file():
        src_violations.append("Missing plan/sources_tool.py")
    else:
        try:
            proc = subprocess.run(
                [sys.executable, str(sources_tool_path), "export-youtube"],
                cwd=str(root),
                capture_output=True,
                text=True,
                timeout=DEFAULT_SOURCES_TIMEOUT,
            )
            if proc.returncode != 0:
                src_violations.append(
                    f"plan/sources_tool.py export-youtube exited {proc.returncode}: {(proc.stderr or '').strip()[:200]}"
                )
            else:
                exported = proc.stdout or ""
                if not exported.strip():
                    src_violations.append("plan/sources_tool.py export-youtube produced empty output")
                else:
                    leaks = src_mod.find_qa_leaks(exported)
                    if leaks:
                        src_violations.append(
                            f"plan/sources_tool.py export-youtube leaked internal QA note(s): {leaks}"
                        )
                    urls = _URL_RE.findall(exported)
                    if not urls:
                        src_violations.append("plan/sources_tool.py export-youtube emitted zero URLs")
                    else:
                        bad_urls = [u for u in urls if src_mod.is_bare_homepage_url(u)]
                        if bad_urls:
                            src_violations.append(
                                f"plan/sources_tool.py export-youtube emitted non-deep or non-HTTPS URL(s): {bad_urls[:5]}"
                            )
        except subprocess.TimeoutExpired:
            src_violations.append(
                f"plan/sources_tool.py export-youtube timed out after {DEFAULT_SOURCES_TIMEOUT}s"
            )

    checks["sources_export"] = {
        "ok": not src_violations,
        "violations": src_violations,
    }
    all_violations.extend(src_violations)

    # --- 4. validate_kit + dist/localization_manifest.json ---
    kit_violations = []
    kit_report = loc_mod.validate_kit(
        cadence_path=deliver_dir / "analytics_cadence.json",
        engagement_path=deliver_dir / "engagement_kit.md",
    )
    if not kit_report.get("passed"):
        kit_violations.extend(kit_report.get("errors") or ["validate_kit failed"])

    loc_manifest_path = deliver_dir / "localization_manifest.json"
    if not loc_manifest_path.is_file():
        kit_violations.append("Missing dist/localization_manifest.json")
    else:
        try:
            loc_data = json.loads(loc_manifest_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError as exc:
            kit_violations.append(f"Invalid JSON in dist/localization_manifest.json: {exc}")
            loc_data = None

        if isinstance(loc_data, dict):
            cap_sync = loc_data.get("captions_sync") or {}
            if cap_sync.get("ok") is not True or cap_sync.get("exact_timing_match") is not True:
                kit_violations.append(
                    "dist/localization_manifest.json captions_sync must have ok=true and exact_timing_match=true"
                )
            if cap_sync.get("errors"):
                kit_violations.append(
                    f"dist/localization_manifest.json captions_sync has errors: {cap_sync['errors']}"
                )
            if ar_srt_path.is_file() and (deliver_dir / "captions.en.srt").is_file():
                ar_n, _ = _parse_srt_end_seconds(ar_srt_path)
                en_n, _ = _parse_srt_end_seconds(deliver_dir / "captions.en.srt")
                if ar_n != en_n or ar_n == 0:
                    kit_violations.append(
                        f"Caption cue count mismatch between captions.ar.srt ({ar_n}) and captions.en.srt ({en_n})"
                    )
                elif cap_sync.get("ar_cue_count") != ar_n or cap_sync.get("en_cue_count") != en_n:
                    kit_violations.append(
                        f"localization_manifest.json cue counts ({cap_sync.get('ar_cue_count')}/{cap_sync.get('en_cue_count')}) "
                        f"do not match SRT files ({ar_n}/{en_n})"
                    )

            stem_spec = loc_data.get("dubbing_me_stem_spec")
            if not isinstance(stem_spec, dict):
                kit_violations.append("dist/localization_manifest.json missing dubbing_me_stem_spec")
            else:
                if stem_spec.get("sample_rate_hz") != 48000:
                    kit_violations.append(
                        f"dubbing_me_stem_spec sample_rate_hz={stem_spec.get('sample_rate_hz')!r} != 48000"
                    )
                if stem_spec.get("bit_depth") != 24:
                    kit_violations.append(
                        f"dubbing_me_stem_spec bit_depth={stem_spec.get('bit_depth')!r} != 24"
                    )
                if stem_spec.get("channels") != 2:
                    kit_violations.append(
                        f"dubbing_me_stem_spec channels={stem_spec.get('channels')!r} != 2"
                    )
                if stem_spec.get("loudness_target_lufs") != -14.0:
                    kit_violations.append(
                        f"dubbing_me_stem_spec loudness_target_lufs={stem_spec.get('loudness_target_lufs')!r} != -14.0"
                    )
                if stem_spec.get("true_peak_max_dbtp") != -1.0:
                    kit_violations.append(
                        f"dubbing_me_stem_spec true_peak_max_dbtp={stem_spec.get('true_peak_max_dbtp')!r} != -1.0"
                    )
                stems_by_id = {
                    s.get("stem_id"): s
                    for s in (stem_spec.get("stems") or [])
                    if isinstance(s, dict)
                }
                for req_id in ("dialogue_ar_iq", "me_stem_48khz", "sfx_bus_48khz"):
                    if req_id not in stems_by_id:
                        kit_violations.append(f"dubbing_me_stem_spec missing stem {req_id!r}")
                me_entry = stems_by_id.get("me_stem_48khz")
                if me_entry and me_entry.get("ducking_headroom_db") != -16.0:
                    kit_violations.append(
                        f"me_stem_48khz ducking_headroom_db={me_entry.get('ducking_headroom_db')!r} != -16.0"
                    )
                sfx_entry = stems_by_id.get("sfx_bus_48khz")
                if sfx_entry and list(sfx_entry.get("gain_bounds_db") or []) != [-22.0, -15.0]:
                    kit_violations.append(
                        f"sfx_bus_48khz gain_bounds_db={sfx_entry.get('gain_bounds_db')!r} != [-22.0, -15.0]"
                    )

    checks["localization_and_kit"] = {
        "ok": not kit_violations,
        "violations": kit_violations,
    }
    all_violations.extend(kit_violations)

    # --- 5. Existing WAV stems in canonical dist/dubbing_stems/ (plus legacy dist/stems/) ---
    stem_violations = []
    candidate_stem_dirs = [deliver_dir / "dubbing_stems", deliver_dir / "stems"]
    wav_files = []
    for sdir in candidate_stem_dirs:
        if sdir.is_dir():
            wav_files.extend(sorted(sdir.glob("*.wav")))
    for wav_p in wav_files:
        rel_stem_label = f"dist/{wav_p.parent.name}/{wav_p.name}"
        try:
            info = _probe_wav_stem_spec(wav_p, timeout=DEFAULT_FFPROBE_TIMEOUT)
            if info["codec_name"] != "pcm_s24le":
                stem_violations.append(
                    f"{rel_stem_label} codec={info['codec_name']!r} != 'pcm_s24le'"
                )
            if info["sample_rate"] != 48000:
                stem_violations.append(
                    f"{rel_stem_label} sample_rate={info['sample_rate']} != 48000"
                )
            if info["channels"] != 2:
                stem_violations.append(
                    f"{rel_stem_label} channels={info['channels']} != 2"
                )
        except Exception as exc:
            stem_violations.append(f"{rel_stem_label} probe error: {exc}")

    if not wav_files:
        if require_stems:
            stem_violations.append(
                "Missing required dubbing WAV stems in dist/dubbing_stems/ "
                "(expected dialogue_ar_iq, me_stem_48khz, sfx_bus_48khz)"
            )
            stem_status = "MISSING"
        else:
            stem_status = "SKIPPED_MISSING"
    else:
        stem_status = "PASS" if not stem_violations else "FAIL"

    checks["stems_wav"] = {
        "ok": not stem_violations,
        "status": stem_status,
        "checked_count": len(wav_files),
        "audited_dirs": [str(d) for d in candidate_stem_dirs if d.is_dir()],
        "violations": stem_violations,
    }
    all_violations.extend(stem_violations)

    # --- 6. Caption readability & WebVTT RTL BiDi compliance (main 16:9 video only) ---
    captions_res = check_captions_readability(deliver_dir)
    checks["captions_readability"] = captions_res
    all_violations.extend(captions_res["violations"])

    # --- 7. Main 16:9 video only policy (zero vertical Shorts artifacts) ---
    shorts_violations = []
    for short_cap in sorted(deliver_dir.glob("captions_short*")):
        shorts_violations.append(f"Forbidden vertical Shorts artifact found: {short_cap.name}")
    if (deliver_dir / "shorts").exists():
        shorts_violations.append("Forbidden vertical Shorts directory found: dist/shorts/")
    ep_dir = Path(episode_dir) if episode_dir is not None else resolve_episode_dir(None, repo_root=root)
    if (ep_dir / "shorts").exists():
        shorts_violations.append(f"Forbidden vertical Shorts directory found: {ep_dir / 'shorts'}")
    for scan_dir in (deliver_dir / "thumbnails", ep_dir):
        if scan_dir.is_dir():
            for candidate in sorted(scan_dir.glob("*.png")):
                lname = candidate.name.lower()
                if any(tok in lname for tok in ("short", "9x16", "vertical")):
                    shorts_violations.append(
                        f"Forbidden vertical/Shorts cover artifact found: {candidate.relative_to(root).as_posix()}"
                    )
    checks["no_shorts_artifacts"] = {
        "ok": not shorts_violations,
        "violations": shorts_violations,
    }
    all_violations.extend(shorts_violations)

    # --- 8. Empirical HD 1280x720 shot-preview dimension audit ---
    preview_res = audit_shot_preview_dimensions(episode_dir=ep_dir, repo_root=root)
    if strict_previews:
        checks["shot_previews_hd"] = {
            **preview_res,
            "status": "PASS" if preview_res["ok"] else "FAIL",
        }
        all_violations.extend(preview_res["violations"])
    else:
        checks["shot_previews_hd"] = {
            **preview_res,
            "ok": True,
            "status": "PASS" if preview_res["ok"] else "WARN",
            "warnings": list(preview_res["violations"]),
            "violations": [],
        }

    # --- 9. Native-resolution floor check for assets/media_manifest.json ---
    manifest_res = check_media_manifest_native_resolution(repo_root=root)
    checks["media_manifest_native"] = manifest_res
    all_violations.extend(manifest_res["violations"])

    # --- 10. YouTube 2 MB thumbnail upload size check ---
    thumb_upload_warnings = []
    thumb_upload_violations = []
    fb_thumb = deliver_dir / "thumbnails" / "iraq_trillion_facebook_1080p.png"
    if fb_thumb.is_file():
        thumb_upload_violations.extend(
            validate_youtube_upload_limits(thumbnail_size_bytes=fb_thumb.stat().st_size)
        )
    primary_4k_thumb = deliver_dir / "thumbnails" / "iraq_trillion_4k.png"
    if primary_4k_thumb.is_file():
        errs_4k = validate_youtube_upload_limits(thumbnail_size_bytes=primary_4k_thumb.stat().st_size)
        if errs_4k:
            thumb_upload_warnings.extend(
                f"4K archival PNG requires JPEG/WebP export <= 2 MB before YouTube Studio upload ({e})"
                for e in errs_4k
            )
    checks["youtube_thumb_upload_limit"] = {
        "ok": not thumb_upload_violations,
        "status": "FAIL" if thumb_upload_violations else ("WARN" if thumb_upload_warnings else "PASS"),
        "warnings": thumb_upload_warnings,
        "violations": thumb_upload_violations,
    }
    all_violations.extend(thumb_upload_violations)

    ok = len(all_violations) == 0
    detail = (
        f"Live delivery readiness passed ({len(checks)} checks, {len(wav_files)} WAV stem(s) audited)"
        if ok
        else f"Live delivery readiness failed with {len(all_violations)} violation(s)"
    )
    return {
        "name": "live_delivery_readiness",
        "ok": ok,
        "detail": detail,
        "checks": checks,
        "violations": all_violations,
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


def check_template_qc(repo_root=REPO_ROOT):
    """Verify template/ QC script (`template/scripts/qc.py`) and `template/tests/` suite presence & syntax."""
    root = Path(repo_root)
    tpl_tests = root / TEMPLATE_TEST_SUITE
    tpl_qc = root / "template" / "scripts" / "qc.py"
    issues = []
    if not tpl_tests.is_dir() or not list(tpl_tests.glob("test_*.py")):
        issues.append(f"missing template tests in {tpl_tests}")
    if not tpl_qc.is_file():
        issues.append(f"missing template QC script {tpl_qc}")
    else:
        try:
            ast.parse(tpl_qc.read_text(encoding="utf-8"), filename=str(tpl_qc))
        except SyntaxError as exc:
            issues.append(f"syntax error in template/scripts/qc.py: {exc}")
    return {
        "name": "template_qc",
        "ok": len(issues) == 0,
        "detail": (
            f"template/scripts/qc.py & {len(list(tpl_tests.glob('test_*.py')))} template test suites verified"
            if not issues
            else "; ".join(issues)
        ),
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
    repo_root=REPO_ROOT,
    run_fn=_run_subprocess,
):
    """Run all quality gate dimensions and return the deterministic 0-100 score report."""
    root = Path(repo_root)
    checks = [
        check_wcag_contrast(),
        check_retention_pacing(repo_root=root),
        check_core_and_smoke(
            shots=shots,
            modified_only=modified_only,
            all_smoke=all_smoke,
            base_ref=base_ref,
            flash_videos=flash_videos,
            repo_root=root,
        ),
    ]

    # Dynamically discover and run ALL root `tests/test_*.py` suites via robust pytest discovery
    root_suites = discover_root_test_suites(root)
    pytest_cmd = discover_pytest_command()
    if pytest_cmd is None:
        checks.append({
            "name": "root_pytest",
            "ok": False,
            "detail": "pytest interpreter not found in current Python environment or PATH",
        })
        checks.append({
            "name": "template_pytest",
            "ok": False,
            "detail": "pytest interpreter not found in current Python environment or PATH",
        })
        return compute_quality_score(checks)

    root_cmd = [
        *pytest_cmd, "-v",
        *[str(root / suite) for suite in root_suites],
        *extra_pytest_args,
    ]
    res_root = run_fn(
        root_cmd,
        cwd=str(root),
        env=env,
        timeout=DEFAULT_PYTEST_TIMEOUT,
    )
    checks.append({
        "name": "root_pytest",
        "ok": len(root_suites) > 0 and res_root.returncode == 0,
        "detail": (
            f"All {len(root_suites)} root pytest suites passed"
            if len(root_suites) > 0 and res_root.returncode == 0
            else (
                "No root tests/test_*.py suites discovered"
                if not root_suites
                else f"Root pytest exited with code {res_root.returncode}"
            )
        ),
    })

    # Isolated template pytest suite + template/scripts/qc.py verification
    # (avoids template/brand/theme.py collision with root theme.py and ensures
    # template/ precedes template/scripts/ for template/arabic_text.py resolution)
    tpl_qc_res = check_template_qc(repo_root=root)
    tpl_cmd = [
        *pytest_cmd, "-v",
        "-o", "pythonpath=template template/scripts template/brand .",
        str(root / TEMPLATE_TEST_SUITE),
        *extra_pytest_args,
    ]
    res_tpl = run_fn(
        tpl_cmd,
        cwd=str(root),
        env=env,
        timeout=DEFAULT_TEMPLATE_TIMEOUT,
    )
    tpl_ok = bool(tpl_qc_res["ok"] and res_tpl.returncode == 0)
    checks.append({
        "name": "template_pytest",
        "ok": tpl_ok,
        "detail": (
            f"Template pytest + QC verified ({tpl_qc_res['detail']})"
            if tpl_ok
            else (
                tpl_qc_res["detail"]
                if not tpl_qc_res["ok"]
                else f"Template pytest exited with code {res_tpl.returncode}"
            )
        ),
    })

    return compute_quality_score(checks)


def main(argv=None):
    args, extra_pytest_args = parse_args(argv)
    ep_dir = resolve_episode_dir(args.episode, repo_root=REPO_ROOT)

    if args.inspect_export:
        export_results = [
            inspect_export_media(vp, profile=args.export_profile)
            for vp in args.inspect_export
        ]
        all_ok = all(r["ok"] for r in export_results)
        print(json.dumps({"ok": all_ok, "results": export_results}, ensure_ascii=False, indent=2))
        if not all_ok:
            sys.exit(1)
        if not args.audit_deliver and not args.check_png:
            return

    if args.check_png:
        png_audit = audit_rendered_pngs(args.check_png)
        print(json.dumps(png_audit, ensure_ascii=False, indent=2))
        if not png_audit["ok"]:
            sys.exit(1)
        if not args.audit_deliver:
            return

    if args.audit_deliver:
        print("=" * 72)
        print("Alfarqadi Institutional Arabic Manim Pipeline — Live Delivery Readiness Audit")
        print("=" * 72)
        audit = check_live_delivery_readiness(
            root_dir=REPO_ROOT,
            episode_dir=ep_dir,
            require_stems=bool(args.require_stems),
            strict_previews=bool(args.strict_previews),
        )
        print(format_live_delivery_report(audit))
        if args.score_json:
            out_p = Path(args.score_json)
            out_p.parent.mkdir(parents=True, exist_ok=True)
            out_p.write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding="utf-8")
        if not audit["ok"]:
            print(f"\n[DELIVER AUDIT FAILED] {len(audit['violations'])} live delivery violation(s) found.")
            sys.exit(1)
        print("\n[DELIVER AUDIT PASSED] All live dist/ & plan/ readiness checks passed.")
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
        extra_pytest_args=extra_pytest_args,
        shots=args.shots,
        modified_only=args.modified_only,
        all_smoke=args.all_smoke,
        base_ref=args.base_ref,
        flash_videos=args.flash_screen,
        repo_root=REPO_ROOT,
    )

    print(format_quality_score_report(report))

    # Run offline live dist/ diagnostic summary (hard-gated via --audit-deliver / --audit-dist)
    live_audit = check_live_delivery_readiness(root_dir=REPO_ROOT)
    print(format_live_delivery_report(live_audit))

    if args.score_json:
        out_p = Path(args.score_json)
        out_p.parent.mkdir(parents=True, exist_ok=True)
        out_p.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    if report["score"] < 100 or not report["passed"]:
        print(f"\n[QC FAILED] Quality gate score {report['score']}/100 < 100.")
        sys.exit(1)

    n_root = len(discover_root_test_suites(REPO_ROOT))
    print(f"\n[QC PASSED] 100/100 Quality Gate verified ({n_root} root + template suites).")


if __name__ == "__main__":
    main()
