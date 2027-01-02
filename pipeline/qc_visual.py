"""Visual, clip, portrait, AST-scene, and freshness QC audits for the Arabic Manim pipeline."""
from __future__ import annotations

import ast
import copy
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
import struct
import subprocess
import weakref
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.cues import (
    next_shot_boundary as next_shot_boundary,
)
from components.tokens import (
    HEADLINE_MAX_WIDTH as _TOKENS_HEADLINE_MAX_WIDTH,
    MAIN_TITLE_DEFAULT_PT as MAIN_TITLE_DEFAULT_PT,
    MAIN_TITLE_MAX_PT as MAIN_TITLE_MAX_PT,
    MAIN_TITLE_MIN_PT as MAIN_TITLE_MIN_PT,
    MIN_FONT_SIZE as _TOKENS_MIN_FONT_SIZE,
    SIZE as _TOKENS_SIZE,
)
from pipeline import media_selector as _media_selector_mod
from pipeline.common import (
    ARABIC_DIACRITICS_RE,
    MAX_IMAGE_PIXELS as MAX_IMAGE_PIXELS,
    PNG_CICP_SRGB_PAYLOAD,
    URL_STRIP_RE as _URL_STRIP_RE,
    atomic_write_json,
    bootstrap_cli_package as _bootstrap_cli_package,
    parse_ast_and_source_cached as _parse_ast_and_source_cached,
    parse_ast_cached as _parse_ast_cached,
    read_json_file,
    read_png_dimensions,
    run_subprocess as _common_run_subprocess,
    safe_int as _common_safe_int,
    safe_open_image,
    sha256_file,
    stable_json_digest,
)
from pipeline.episode import (
    DEFAULT_EPISODE_SLUG,
    REPO_ROOT,
    load_episode_plugin,
    load_episode_portrait_registry,
    resolve_episode_dir,
)
from pipeline.qc_core import (
    get_compiled_episode_term_rules as _core_get_compiled_episode_term_rules,
    scan_editorial_policy_text,
)
from pipeline.shot_discovery import (
    discover_shot_classes as _discover_shot_classes,
)

_bootstrap_cli_package(__package__, __file__)

EXPECTED_PREVIEW_SIZE = (1280, 720)
_SELF_REFERENTIAL_REPO_PATTERNS = ("github.com/mustafa-phd/manim", "raw.githubusercontent.com/mustafa-phd/manim")
_ICON_STEMS_CACHE: dict[tuple[str, int], frozenset[str]] = {}
DEFAULT_INDIGO_BG_RGB = (18, 0, 43)
_WORD_TOKEN_RE = re.compile(r"[\u0621-\u064A\u0660-\u0669A-Za-z0-9]+")
THUMBNAIL_PNG_WORKERS = 4
VISUAL_QC_SMPTE_MARGIN_FRAC = 0.10
SAFE_MARGIN_STANDARDS = ("EBU R95", "SMPTE ST 2046-1")
SAFE_MARGIN_SIDE_FRAC = VISUAL_QC_SMPTE_MARGIN_FRAC
SAFE_WIDTH_FRAC = round(1.0 - 2.0 * VISUAL_QC_SMPTE_MARGIN_FRAC, 4)
VISUAL_QC_BOTTOM_CLIP_FRAC = 0.02
VISUAL_QC_BOTTOM_CAPTION_FRAC = 0.10
VISUAL_QC_LOGO_EXCLUDE_X_FRAC = 0.14
VISUAL_QC_LOGO_EXCLUDE_Y_FRAC = 0.19
VISUAL_QC_LOGO_BOX_X_FRAC = 0.112
VISUAL_QC_LOGO_BOX_Y_FRAC = 0.178
VISUAL_QC_LOGO_CLEARANCE_PX_HD = 24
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
CLIP_FLAT_BG_MARGIN_PX = 36
CLIP_FLAT_BG_MIN_GRADIENT = 0.065
CLIP_MIN_MEAN_LUMINANCE = 15.0
CLIP_MIN_OUTER_MARGIN_LUMINANCE = 10.0
CLIP_MIN_ENTROPY_BITS = 3.25
CLIP_MIN_BORDER_STD = 0.85
_DEFAULT_EPISODE_PLUGIN = load_episode_plugin(repo_root=REPO_ROOT, required=False)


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
_PHONE_MOCKUP_CALLS = frozenset({"smartphone_mockup", "PhoneSpec"})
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


def _discover_portrait_shot_boxes(ep_dir: Path | None = None, *, repo_root: Path = REPO_ROOT) -> dict[str, tuple[tuple[float, float, float, float], ...]]:
    """Resolve portrait OCR mask boxes from EpisodePlugin, falling back to AST discovery for ``ep_dir``."""
    target_ep = _resolve_ep_dir(ep_dir, repo_root)
    plugin = load_episode_plugin(target_ep.name, repo_root=repo_root, required=False)
    if plugin is not None and plugin.portrait_shot_boxes:
        return dict(plugin.portrait_shot_boxes)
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


def _evaluate_clips_ocr_status(
    pngs: list[Path],
    ep_dir: Path,
    root: Path,
    *,
    check_clip_ocr,
    violations: list[str],
    warnings: list[str],
) -> str:
    if check_clip_ocr is False:
        return "SKIPPED_OPT_OUT"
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
        return (
            "OCR_UNAVAILABLE"
            if any("ocr_unavailable" in v.lower() or "tesseract" in v.lower() for v in ocr_new_v)
            else "FAIL"
        )
    if any("tesseract" in w.lower() for w in warnings[ocr_before_w:]):
        return "OCR_UNAVAILABLE"
    return "PASS"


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
        clip_ocr_status = _evaluate_clips_ocr_status(
            pngs, ep_dir, root, check_clip_ocr=check_clip_ocr, violations=violations, warnings=warnings,
        )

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


def _freshness_scan_subtree(
    root_node: ast.AST,
    *,
    in_proj_body: bool,
    mod_globals: set[str],
    local_assigned: set[str],
    mutated_roots: set[str],
    proj_body_names: set[str],
    has_anim_kw: bool,
) -> tuple[bool, bool]:
    """Scan a single AST subtree for freshness projection, returning ``(has_anim_kw, fail_closed)``."""
    stack: list[ast.AST] = [root_node]
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Name):
            if isinstance(n.ctx, ast.Store):
                local_assigned.add(n.id)
            if in_proj_body:
                proj_body_names.add(n.id)
        elif isinstance(n, ast.Global) or (isinstance(n, ast.ImportFrom) and any(a.name == "*" for a in n.names)):
            return has_anim_kw, True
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
                    return has_anim_kw, True
        stack.extend(ast.iter_child_nodes(n))
    return has_anim_kw, False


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

    scan_items: list[tuple[ast.AST, bool]] = [(stmt, True) for stmt in proj_body]
    if body_changed:
        scan_items.extend((stmt, False) for stmt in fn_node.body if id(stmt) not in proj_ids)
    scan_items.extend((dec, True) for dec in fn_node.decorator_list)
    scan_items.extend((extra, False) for extra in (fn_node.args, fn_node.returns) if extra is not None)

    for root_node, in_proj in scan_items:
        has_anim_kw, fail_closed = _freshness_scan_subtree(
            root_node,
            in_proj_body=in_proj,
            mod_globals=mod_globals,
            local_assigned=local_assigned,
            mutated_roots=mutated_roots,
            proj_body_names=proj_body_names,
            has_anim_kw=has_anim_kw,
        )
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


