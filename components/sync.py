"""Unified chapter synchronisation, forced-alignment handoff, construct-time
layout lint, 3D camera focus pushes, SFX timeline hooks, and shared shot runner
for the 14-chapter institutional Arabic Manim pipeline.

`SyncedChapterScene` unifies:
- `WordCuedScene` word-cue protocol (`at()`, `dur()`, `init_cues()`, `load_cues()`)
  with frame-accurate `dt = 1 / config.frame_rate` alignment (30fps preview & 4K60 master)
- `SyncedScene` absolute timeline protocol (`frame`, `now`, `sync_to()`, `play_until()`)
- Shot-cue dictionary protocol (`self.cue_times` for `show()` / `cine()` chapters)
- Deterministic forced-alignment / ASR audio timing handoff (`load_cue_times()`,
  `align_word_cues_to_words()`, `MANIM_ALIGNMENT_JSON` env var)
- Construct-time layout lint (`lint_frame()`, `lint_frame_bounds()`, `LayoutLintError`):
  80% SMPTE safe bounds, scaled >=38pt font floor, strict Noto Kufi Arabic,
  WCAG 2.2 AA contrast & opacity, persistent top-left logo presence, and text
  overlap/collision detection
- Smooth 3D camera focus pushes (`camera_focus_push()`, `register_fixed_hud()`,
  `clamp_camera_focus()`, `CAMERA_FOCUS_PUSHES`) preserving fixed-in-frame 2D HUD
  overlays and the persistent top-left logo
- Institutional SFX timeline hooks (`cue_sound()`, `export_sfx_timeline()`) compatible
  with `audio_master.py`
- Shared chapter runner (`run_chapter_shots()`) with transition SFX and zero mobject leaks
"""
from __future__ import annotations

from contextlib import nullcontext
import json
import logging
import math
import os
import re
import site
from pathlib import Path

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

import numpy as np
from manim import (Cube, Cylinder, DashedLine, DecimalNumber, ImageMobject,
                   Line, Line3D, MarkupText, MathTex, Paragraph, Prism, Sphere,
                   Surface, SVGMobject, Tex, Text, ThreeDScene, Torus, config)

from components.arabic import (
    active_word_timestamps,
    set_active_word_timestamps,
)

from components.cues import (
    ALIGNMENT_ENV_VAR as ALIGNMENT_ENV_VAR,
    DEFAULT_CHAPTER_XFADE_SEC as DEFAULT_CHAPTER_XFADE_SEC,
    _load_cue_times,
    compensate_crossfade_duration as compensate_crossfade_duration,
    load_chapter_timing_metadata as load_chapter_timing_metadata,
)
from components.layout import REPO_ROOT, SAFE_X, SAFE_Y, SAFE_Y_BOTTOM
from components.tokens import (
    APCA_LC_BODY,
    APCA_LC_LARGE,
    C,
    EASE,
    FONT,
    MAIN_TITLE_DEFAULT_PT,
    SCALE_HIERARCHY,
    SFX_MAX_GAIN_DB,
    SFX_PRESETS,
    _atomic_write_text,
    MIN_FONT_SIZE,
    alpha_composite_hex,
    apca_contrast,
    clear_scene_fg_motion,
    contrast_ratio,
    filter_pure_2d_hud_targets,
    is_text_mobject,
    is_world_3d_mob,
    luminance,
    rgb_to_hex,
    wcag_ok,
)

# Canonical SFX directory (SFX_PRESETS imported & re-exported from components.tokens)
BUILD_DIR = REPO_ROOT / "build"
SFX_DIR = REPO_ROOT / "assets" / "sfx"

RETENTION_BEAT_SFX_MAP = {
    "opening_hook": "stinger",
    "rehook_2m30_3m00": "tension_riser",
    "rehook_5m30_6m00": "tension_riser",
    "rehook_60_70": "tension_swell",
    "trough_turn_1": "riser",
    "trough_turn_2": "tension_riser",
    "trough_turn_3": "sub_drop",
    "peak_payoff_60_70": "payoff_stinger",
    "earned_cta": "hero_pop",
    "loop_return": "loop_seamless_return",
    "tension": "tension_riser",
    "riser": "riser",
    "sub_drop": "sub_drop",
}


def load_cue_times(
    asr_filename: str = "",
    word_cues=(),
    build_dir=None,
    chapter_id=None,
    alignment_path=None,
    strict: bool = False,
):
    """Canonical unified cue-time loader for all 14 chapter drivers and build handoff."""
    return _load_cue_times(
        asr_filename=asr_filename,
        word_cues=word_cues,
        build_dir=build_dir,
        chapter_id=chapter_id,
        alignment_path=alignment_path,
        strict=strict,
    )

logger = logging.getLogger(__name__)

# 80% EBU R95 / SMPTE ST 2046-1 title-safe bounds on 16:9 Manim frame (14.2222 x 8.0 -> 10% side margins)
SMPTE_SAFE_BOUNDS = (-SAFE_X, SAFE_X, -SAFE_Y, SAFE_Y)

# Construct-time layout lint thresholds
CANONICAL_FONT = FONT  # "Noto Kufi Arabic"
MIN_FONT_SIZE_LANDSCAPE = MIN_FONT_SIZE  # 38pt
MIN_TEXT_VISUAL_HEIGHT = 0.28  # Post-scale visual height floor (Manim units) for 38pt mobile readability
MIN_TEXT_OPACITY = 0.85
LARGE_TEXT_FONT_SIZE = 52
APCA_LARGE_MIN_LC = APCA_LC_LARGE         # 45.0 (WCAG 3.0 APCA floor for large text >= 52pt)
APCA_BODY_MIN_LC = APCA_LC_BODY           # 60.0 (WCAG 3.0 APCA floor for body text < 52pt)
APCA_NON_TEXT_MIN_LC = APCA_LC_LARGE      # 45.0 (WCAG 3.0 APCA non-text floor matching WCAG 2.2 3:1)
WCAG_AA_NORMAL = 4.5                      # WCAG 2.2 AA normal text contrast floor
WCAG_AA_LARGE = 3.0                       # WCAG 2.2 AA large text contrast floor
WCAG_AAA_NORMAL = 7.0                     # WCAG 2.2 AAA normal text contrast floor
WCAG_AAA_LARGE = 4.5                      # WCAG 2.2 AAA large text contrast floor
WCAG_NON_TEXT_MIN_RATIO = WCAG_AA_LARGE   # 3.0:1 (WCAG 2.2 SC 1.4.11 non-text UI contrast floor)
MIN_TEXT_CLEARANCE = 0.04
CAPTION_ZONE_Y_16_9 = SAFE_Y_BOTTOM  # -3.20 (exact 10% bottom safe margin derived from SAFE_Y_DEFAULT)
# Top-left channel logo 24px HD clearance box (matches pipeline/qc_local.py VISUAL_QC_LOGO_* constants)
LOGO_BOX_X_FRAC_16_9 = 0.112
LOGO_BOX_Y_FRAC_16_9 = 0.178
LOGO_CLEARANCE_PX_HD = 24.0
LOGO_CLEARANCE_DX_16_9 = (LOGO_CLEARANCE_PX_HD / 1280.0) * (16.0 / 9.0 * 8.0)
LOGO_CLEARANCE_DY_16_9 = (LOGO_CLEARANCE_PX_HD / 720.0) * 8.0
LOGO_CLEARANCE_MAX_X_16_9 = -(16.0 / 9.0 * 4.0) + LOGO_BOX_X_FRAC_16_9 * (16.0 / 9.0 * 8.0) + LOGO_CLEARANCE_DX_16_9
LOGO_CLEARANCE_MIN_Y_16_9 = 4.0 - LOGO_BOX_Y_FRAC_16_9 * 8.0 - LOGO_CLEARANCE_DY_16_9
STRUCTURAL_VIOLATION_KINDS = frozenset({
    "outside_smpte_safe",
    "text_overlap",
    "text_sticking",
    "text_element_collision",
    "caption_zone_collision",
    "logo_clearance_collision",
    "lint_error",
})

# Safe cinematic bounds for 3D camera focus pushes (prevents clipping & inverted poles)
CAMERA_FOCUS_BOUNDS = {
    "phi_min": 0.0,
    "phi_max": 78.0,
    "theta_min": -180.0,
    "theta_max": 180.0,
    "zoom_min": 0.85,
    "zoom_max": 1.35,
    "max_shift": 0.45,
}

MAX_STATIC_HOLD_SEC = 4.0
_SUBTLE_MOTION_BEAT_SEC = 0.25
THREE_D_PRIMITIVE_TYPES = (Prism, Cube, Sphere, Cylinder, Torus, Surface, Line3D)

TEXT_MOBJECT_TYPES = (Text, MarkupText, Paragraph, MathTex, Tex, DecimalNumber)
ATOMIC_SHAPE_TYPES = (*THREE_D_PRIMITIVE_TYPES, SVGMobject)


class LayoutLintError(AssertionError):
    """Raised when `SyncedChapterScene.lint_frame(..., strict=True)` detects layout violations."""

    def __init__(self, violations):
        self.violations = list(violations)
        summary = "; ".join(
            f"[{v.get('kind', 'unknown')}] {v.get('detail') or v.get('label', '')}"
            for v in self.violations[:8]
        )
        super().__init__(
            f"Construct-time layout lint failed with {len(self.violations)} violation(s): {summary}"
        )


# ---------------------------------------------------------------------------
# Headless-safe construct-time layout lint helpers
# ---------------------------------------------------------------------------

def _to_hex(color) -> str | None:
    if color is None:
        return None
    if hasattr(color, "to_hex"):
        return str(color.to_hex())
    s = str(color).strip()
    if re.fullmatch(r"#?(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})", s):
        return s if s.startswith("#") else f"#{s}"
    return None


def _blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    return alpha_composite_hex(fg_hex, bg_hex, alpha)


def _is_text_mobject(mob) -> bool:
    return is_text_mobject(mob, text_types=TEXT_MOBJECT_TYPES)


def _walk_mobjects(mobjects):
    """Yield `(mob, is_text)` without descending into leaf text glyph submobjects."""
    for m in mobjects:
        if _is_text_mobject(m):
            yield m, True
        else:
            yield m, False
            yield from _walk_mobjects(getattr(m, "submobjects", ()))


def _walk_mobjects_with_context(mobjects, top_root_id=None, ancestors=()):
    """Yield `(mob, is_text, top_root_id, ancestors)` without descending into text
    glyphs or atomic 3D/SVG shapes (`Prism`, `Cube`, `SVGMobject`)."""
    for m in mobjects:
        if getattr(m, "lint_ignore", False):
            continue
        root_id = id(m) if top_root_id is None else top_root_id
        if _is_text_mobject(m):
            yield m, True, root_id, ancestors
        elif isinstance(m, ATOMIC_SHAPE_TYPES) or (
            isinstance(m, Surface) and getattr(m, "_ui_contrast_spec", None) is not None
        ):
            yield m, False, root_id, ancestors
        else:
            yield m, False, root_id, ancestors
            subs = getattr(m, "submobjects", ())
            if subs:
                yield from _walk_mobjects_with_context(
                    subs,
                    top_root_id=root_id,
                    ancestors=ancestors + (id(m),),
                )


def _describe_mobject(mob) -> str:
    """Return a concise human-readable label for a mobject or its first text child."""
    direct = getattr(mob, "source_text", None) or getattr(mob, "text", None)
    if direct:
        return str(direct)
    for child, is_text in _walk_mobjects(getattr(mob, "submobjects", ())):
        if is_text:
            lbl = getattr(child, "source_text", None) or getattr(child, "text", None)
            if lbl:
                return str(lbl)
    return type(mob).__name__


def _bbox_gap_and_overlap(
    al: float, ar_: float, ab: float, at: float,
    bl: float, br: float, bb: float, bt: float,
) -> tuple[float, float, float, float, float]:
    """Return `(ix, iy, inter_area, gap_x, gap_y)` for two axis-aligned bounding boxes."""
    ix = max(0.0, min(ar_, br) - max(al, bl))
    iy = max(0.0, min(at, bt) - max(ab, bb))
    gx = max(0.0, bl - ar_, al - br)
    gy = max(0.0, bb - at, ab - bt)
    return ix, iy, ix * iy, gx, gy


def _is_obstacle_shape(mob) -> bool:
    """Return True if `mob` is a visible card/badge/shape/icon that text should not
    accidentally collide with (excludes containers, full-bleed plates, glows, and hairlines)."""
    if isinstance(mob, ImageMobject):
        return False
    if isinstance(mob, ATOMIC_SHAPE_TYPES):
        try:
            w, h = float(mob.width), float(mob.height)
            return (w * h) >= 0.04
        except Exception:
            return False
    # Skip pure container groups; inspect their concrete leaf shapes instead
    if getattr(mob, "submobjects", None):
        return False
    try:
        if hasattr(mob, "has_points") and not mob.has_points():
            return False
        w, h = float(mob.width), float(mob.height)
    except Exception:
        return False
    if w <= 1e-4 or h <= 1e-4:
        return False
    # Exclude full-frame backdrops
    if w >= 12.5 or h >= 7.0:
        return False
    # Exclude thin lines / dividers (very low area or extreme aspect ratio with zero fill)
    fill_op = float(getattr(mob, "get_fill_opacity", lambda: getattr(mob, "fill_opacity", 0.0))() or 0.0)
    stroke_op = float(getattr(mob, "get_stroke_opacity", lambda: getattr(mob, "stroke_opacity", 0.0))() or 0.0)
    if fill_op < 0.15 and stroke_op < 0.25:
        return False
    if fill_op < 0.15 and (min(w, h) < 0.08 or (w * h) < 0.08):
        return False
    return (w * h) >= 0.04


def _is_foreground_line(mob) -> bool:
    """Return True if `mob` is a visible foreground Line/DashedLine primitive
    (e.g. scan line, redaction bar, or conduit stem) subject to text-overlap linting."""
    if not isinstance(mob, (Line, DashedLine)):
        return False
    if getattr(mob, "lint_ignore", False) or getattr(mob, "z_index", 0) < 0:
        return False
    try:
        if hasattr(mob, "has_points") and not mob.has_points() and not getattr(mob, "submobjects", None):
            return False
        w, h = float(mob.width), float(mob.height)
    except Exception:
        return False
    if w >= 12.5 or h >= 7.0:
        return False
    if math.hypot(w, h) < 0.15:
        return False
    try:
        stroke_op = float(getattr(mob, "get_stroke_opacity", lambda: getattr(mob, "stroke_opacity", 0.0))() or 0.0)
        if stroke_op < 0.25 and isinstance(mob, DashedLine) and getattr(mob, "submobjects", None):
            stroke_op = max(
                float(getattr(sub, "get_stroke_opacity", lambda: getattr(sub, "stroke_opacity", 0.0))() or 0.0)
                for sub in mob.submobjects
            )
    except Exception:
        stroke_op = 0.0
    return stroke_op >= 0.25


def _has_arabic_text(label: str) -> bool:
    return any("\u0600" <= ch <= "\u06ff" for ch in str(label))


def _bbox(mob) -> tuple[float, float, float, float]:
    return (
        float(mob.get_left()[0]),
        float(mob.get_right()[0]),
        float(mob.get_bottom()[1]),
        float(mob.get_top()[1]),
    )


def effective_font_size_for_mobject(mob) -> float | None:
    """Return the true post-scaling (effective) font size in points for a text mobject.

    Evaluates `_effective_font_size`, live `font_size`, explicit `scale_factor`, and
    recorded `_orig_height` / `_orig_width` scaling ratios and returns the minimum
    valid positive estimate so raw `.scale()` / `.scale_to_fit_width()` bypasses
    (even after `fit()`) cannot hide below the >=38pt typography floor.
    """
    estimates: list[float] = []

    eff = getattr(mob, "_effective_font_size", None)
    if isinstance(eff, (int, float)) and not isinstance(eff, bool) and eff > 0:
        estimates.append(float(eff))

    live_fs = getattr(mob, "font_size", None)
    has_live_fs = isinstance(live_fs, (int, float)) and not isinstance(live_fs, bool) and live_fs > 0

    base_fs = getattr(mob, "_base_font_size", None)
    if not (isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0):
        base_fs = getattr(mob, "_font_size", None)
    if not (isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0):
        base_fs = live_fs if has_live_fs else None

    used_geometric_ratio = False
    if isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0:
        bfs = float(base_fs)
        scale = getattr(mob, "scale_factor", None)
        if isinstance(scale, (int, float)) and not isinstance(scale, bool) and scale > 0:
            estimates.append(bfs * float(scale))

        orig_h = getattr(mob, "_orig_height", None) or getattr(mob, "original_height", None)
        cur_h = getattr(mob, "height", None)
        if (
            isinstance(orig_h, (int, float))
            and isinstance(cur_h, (int, float))
            and orig_h > 0
            and cur_h > 0
        ):
            estimates.append(bfs * (float(cur_h) / float(orig_h)))
            used_geometric_ratio = True

        orig_w = getattr(mob, "_orig_width", None) or getattr(mob, "original_width", None)
        cur_w = getattr(mob, "width", None)
        if (
            isinstance(orig_w, (int, float))
            and isinstance(cur_w, (int, float))
            and orig_w > 0
            and cur_w > 0
        ):
            estimates.append(bfs * (float(cur_w) / float(orig_w)))
            used_geometric_ratio = True

        if not estimates:
            estimates.append(bfs)

    if has_live_fs and not used_geometric_ratio:
        estimates.append(float(live_fs))

    return min(estimates) if estimates else None


def _extract_text_font(mob) -> str | None:
    font = getattr(mob, "font", None)
    if isinstance(font, str) and font.strip():
        return font.strip()
    return None


def _extract_fill(mob) -> tuple[str | None, float]:
    try:
        members = mob.family_members_with_points()
    except Exception:
        members = []
    target = members[0] if members else mob
    try:
        col = _to_hex(target.get_fill_color())
    except Exception:
        col = None
    try:
        op = float(target.get_fill_opacity())
    except Exception:
        op = 1.0
    return col, op


def _sample_photo_bg_hex(
    photo_mob,
    l: float,
    r: float,
    b: float,
    tp: float,
    fg_hex: str,
    fallback_bg: str,
    *,
    photo_bbox: tuple[float, float, float, float] | None = None,
) -> str | None:
    """Sample the worst-case readable background hex of an ImageMobject under bbox (l, r, b, tp).

    Uses O(1) stride downsampling (<= ~48x48 grid), float32 luminance, and O(N) np.argpartition
    instead of casting full 4K patches to float64 and running a full O(N log N) argsort.
    """
    arr = getattr(photo_mob, "pixel_array", None)
    if arr is None or getattr(arr, "ndim", 0) < 3 or arr.shape[0] == 0 or arr.shape[1] == 0:
        return None
    if photo_bbox is not None:
        pl, pr, pb, pt = photo_bbox
    else:
        try:
            pl, pr, pb, pt = _bbox(photo_mob)
        except Exception:
            return None
    pw, ph = pr - pl, pt - pb
    if pw <= 1e-6 or ph <= 1e-6:
        return None
    if r < pl or l > pr or tp < pb or b > pt:
        return None
    h_px, w_px = int(arr.shape[0]), int(arr.shape[1])
    x0 = max(0, min(w_px - 1, int(math.floor(((l - pl) / pw) * w_px))))
    x1 = max(x0 + 1, min(w_px, int(math.ceil(((r - pl) / pw) * w_px))))
    # Image y=0 is top (pt), y=h_px is bottom (pb)
    y0 = max(0, min(h_px - 1, int(math.floor(((pt - tp) / ph) * h_px))))
    y1 = max(y0 + 1, min(h_px, int(math.ceil(((pt - b) / ph) * h_px))))
    sy = max(1, (y1 - y0) // 48)
    sx = max(1, (x1 - x0) // 48)
    patch = arr[y0:y1:sy, x0:x1:sx]
    if patch.size == 0:
        return None
    rgb = patch[..., :3].reshape(-1, 3)
    lum = (
        rgb[:, 0].astype(np.float32) * np.float32(0.2126)
        + rgb[:, 1].astype(np.float32) * np.float32(0.7152)
        + rgb[:, 2].astype(np.float32) * np.float32(0.0722)
    )
    fg_is_light = luminance(fg_hex) >= 0.35
    q = 85 if fg_is_light else 15
    idx = int(min(len(lum) - 1, max(0, round((q / 100.0) * (len(lum) - 1)))))
    if len(lum) > 1:
        chosen_i = int(np.argpartition(lum, idx)[idx])
    else:
        chosen_i = 0
    chosen = rgb[chosen_i]
    sampled = rgb_to_hex((float(chosen[0]), float(chosen[1]), float(chosen[2])))
    if patch.shape[-1] >= 4:
        alpha = float(patch[..., 3].mean()) / 255.0
        if alpha < 0.99:
            sampled = _blend_hex(sampled, fallback_bg, alpha)
    return sampled


def _precompute_shape_cache(
    shapes: list,
    draw_order: dict[int, int] | None = None,
) -> list[tuple]:
    """Precompute `(z_index, draw_order, mob, left, right, bottom, top, fill_hex, fill_opacity)`
    sorted ascending by `(z_index, draw_order)` so background compositing respects exact draw order."""
    cache = []
    for idx, s in enumerate(shapes):
        try:
            if type(s).__name__ in ("AnnularSector", "Arc", "ArcBetweenPoints"):
                continue
            alpha = float(getattr(s, "fill_opacity", 0.0) or 0.0)
            if alpha <= 0.0:
                continue
            plate_hex = _to_hex(getattr(s, "fill_color", None))
            if not plate_hex:
                continue
            sl, sr, sb, st = _bbox(s)
            z_idx = float(getattr(s, "z_index", 0.0) or 0.0)
            d_ord = draw_order.get(id(s), idx) if draw_order is not None else idx
            cache.append((z_idx, d_ord, s, sl, sr, sb, st, plate_hex, alpha))
        except Exception:
            continue
    cache.sort(key=lambda entry: (entry[0], entry[1]))
    return cache


def _effective_bg_from_cache(
    cx: float,
    cy: float,
    base_bg: str,
    shape_cache: list[tuple],
    exclude,
    *,
    target_z: float | None = None,
    target_draw_order: int | None = None,
) -> tuple[str, bool]:
    """Return `(effective_bg_hex, covered_by_opaque_shape)` compositing only shapes rendered
    strictly behind the target mobject in `(z_index, draw_order)` order."""
    if target_z is None and exclude is not None:
        target_z = float(getattr(exclude, "z_index", 0.0) or 0.0)
    back = base_bg
    opaque_cover = False
    for sz, sd, s, sl, sr, sb, st, plate_hex, alpha in shape_cache:
        if s is exclude:
            continue
        if target_z is not None:
            if sz > target_z:
                continue
            if sz == target_z and target_draw_order is not None and sd >= target_draw_order:
                continue
        if sl <= cx <= sr and sb <= cy <= st:
            back = _blend_hex(plate_hex, back, alpha) if alpha < 1.0 else plate_hex
            if alpha >= 0.85:
                opaque_cover = True
    return back, opaque_cover


def clamp_camera_focus(
    phi_deg: float | None = None,
    theta_deg: float | None = None,
    zoom: float = 1.0,
    frame_center=None,
    bounds: dict | None = None,
) -> dict:
    """Clamp 3D camera focus push parameters into safe cinematic & SMPTE-safe bounds."""
    b = CAMERA_FOCUS_BOUNDS if bounds is None else bounds
    clamped_phi = None
    if phi_deg is not None:
        clamped_phi = max(float(b["phi_min"]), min(float(b["phi_max"]), float(phi_deg)))
    clamped_theta = None
    if theta_deg is not None:
        clamped_theta = max(float(b["theta_min"]), min(float(b["theta_max"]), float(theta_deg)))
    clamped_zoom = max(float(b["zoom_min"]), min(float(b["zoom_max"]), float(zoom)))

    clamped_center = None
    if frame_center is not None:
        max_shift = float(b["max_shift"])
        coords = list(frame_center)
        while len(coords) < 3:
            coords.append(0.0)
        clamped_center = [
            max(-max_shift, min(max_shift, float(coords[0]))),
            max(-max_shift, min(max_shift, float(coords[1]))),
            max(-max_shift, min(max_shift, float(coords[2]))),
        ]

    return {
        "phi_deg": clamped_phi,
        "theta_deg": clamped_theta,
        "zoom": clamped_zoom,
        "frame_center": clamped_center,
    }


class WordCuedScene(ThreeDScene):
    """Shared true-3D base class for word-cued chapter scenes.

    Inherits `manim.ThreeDScene` (which subclasses `manim.Scene`) so 3D camera
    focus pushes execute real `move_camera` / `set_camera_orientation` calls
    while keeping 2D HUD overlays & the persistent top-left logo fixed in frame.
    """

    animate_mode = True
    asr_file = ""
    word_cues = []

    def init_cues(self, asr_filename=None, word_cues=None, build_dir=None):
        fname = asr_filename or self.asr_file
        cues = self.word_cues if word_cues is None else word_cues
        self.cue_times, self.cue_source = _load_cue_times(fname, cues, build_dir=build_dir)
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] source={self.cue_source} cues={len(self.cue_times)}")

    def at(self, cue_key):
        target = self.cue_times[cue_key]
        now = self.time
        if target > now:
            self.wait(target - now)
        elif now - target > 1 / 30:
            print(f"[cues] LATE {cue_key} by {now - target:.3f}s")

    def dur(self, cue_key, cap=None):
        start = self.cue_times[cue_key]
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        return min(span, cap) if cap else span


class FrameLinter:
    """Construct-time frame layout linter mixin shared by `SyncedChapterScene` and `ShotScene`.

    Enforces 80% SMPTE safe bounds, scaled >=38pt mobile Arabic typography floor,
    strict Noto Kufi Arabic font family, WCAG 2.2 AA contrast & opacity, persistent
    top-left logo presence, and text overlap/collision detection.
    """

    lint_bounds = SMPTE_SAFE_BOUNDS
    lint_enabled = True
    strict_lint = True
    strict_structural_lint = True
    require_logo_lint = True

    # ------------------------------------------------------------------
    # Construct-time layout lint (SMPTE 80%, >=38pt, Noto Kufi Arabic,
    # WCAG 2.2 AA contrast & opacity, persistent logo, text overlap)
    # ------------------------------------------------------------------

    def _is_lint_excluded(self, mob):
        """Return True for mobjects excluded from SMPTE safe-bounds linting:
        explicit `lint_ignore`, persistent top-left logo, full-bleed background plates,
        and zero-size/invisible placeholders."""
        if getattr(mob, "lint_ignore", False):
            return True
        logo = getattr(self, "_logo_mob", None)
        if logo is not None and mob is logo:
            return True
        z_idx = getattr(mob, "z_index", 0)
        # Persistent header logo uses z_index=1000; full-bleed plates use z_index=-10
        if z_idx >= 1000 or z_idx < 0:
            return True
        try:
            width = float(mob.width)
            height = float(mob.height)
        except Exception:
            return True
        if width <= 1e-6 and height <= 1e-6:
            return True
        # Exclude full-bleed background plates (ImageMobject spanning near full frame)
        if isinstance(mob, ImageMobject) and (width >= 12.5 or height >= 7.0):
            return True
        # Exclude invisible placeholder dots/shapes (e.g. Dot(radius=0.01).set_opacity(0))
        if not getattr(mob, "submobjects", None):
            fill_op = getattr(mob, "get_fill_opacity", lambda: 1.0)()
            stroke_op = getattr(mob, "get_stroke_opacity", lambda: 1.0)()
            if fill_op == 0 and stroke_op == 0:
                return True
        return False

    def _has_persistent_top_left_logo(self) -> bool:
        logo = getattr(self, "_logo_mob", None)
        candidates = []
        if logo is not None and logo in self.mobjects:
            candidates.append(logo)
        for m in self.mobjects:
            if getattr(m, "z_index", 0) >= 1000 and m not in candidates:
                candidates.append(m)
        for cand in candidates:
            try:
                left, _right, _bottom, top = _bbox(cand)
                if left < -4.0 and top > 2.0 and float(cand.width) > 0.1:
                    return True
            except Exception:
                continue
        return False

    def lint_frame_bounds(self, bounds=None):
        """Check top-level visible mobjects (and active foreground text mobjects) against
        80% SMPTE safe bounds `[-5.69, 5.69]` x `[-3.20, 3.20]` (excluding full-bleed
        plates and top-left logo).

        Non-intrusive: logs and records violations in `self._layout_violations`
        without raising or breaking rendering.
        """
        self._ensure_sync_state()
        x0, x1, y0, y1 = bounds if bounds is not None else self.lint_bounds
        violations = []
        now = round(self.now, 3)
        flagged_ids: set[int] = set()

        def _check_mob(mob):
            if id(mob) in flagged_ids:
                return
            try:
                left, right, bottom, top = _bbox(mob)
            except Exception as exc:
                flagged_ids.add(id(mob))
                label = _describe_mobject(mob)
                violation = {
                    "kind": "lint_error",
                    "severity": "error",
                    "time": now,
                    "mobject": type(mob).__name__,
                    "label": str(label),
                    "detail": f"Unexpected bounds inspection error on {label!r}: {type(exc).__name__}: {exc}",
                }
                violations.append(violation)
                self._layout_violations.append(violation)
                logger.warning("[layout-lint] lint_error: %s at t=%.3fs", violation["detail"], now)
                return
            if left < x0 - 1e-3 or right > x1 + 1e-3 or bottom < y0 - 1e-3 or top > y1 + 1e-3:
                flagged_ids.add(id(mob))
                label = _describe_mobject(mob)
                violation = {
                    "kind": "outside_smpte_safe",
                    "severity": "error",
                    "time": now,
                    "mobject": type(mob).__name__,
                    "label": str(label),
                    "bbox": [round(left, 3), round(right, 3), round(bottom, 3), round(top, 3)],
                    "bounds": [x0, x1, y0, y1],
                    "detail": (
                        f"{type(mob).__name__} ({label}) bbox={[round(left, 2), round(right, 2), round(bottom, 2), round(top, 2)]} "
                        f"exceeds SMPTE safe bounds {[x0, x1, y0, y1]}"
                    ),
                }
                violations.append(violation)
                self._layout_violations.append(violation)
                logger.warning(
                    "[layout-lint] %s (%s) bbox=%s exceeds SMPTE safe bounds %s at t=%.3fs",
                    violation["mobject"], violation["label"],
                    violation["bbox"], violation["bounds"], now,
                )

        for mob in list(self.mobjects):
            if self._is_lint_excluded(mob):
                # Still inspect any foreground text nested inside an excluded container group
                if not isinstance(mob, ImageMobject) and getattr(mob, "z_index", 0) < 1000 and not getattr(mob, "lint_ignore", False):
                    for child, is_text in _walk_mobjects(getattr(mob, "submobjects", ())):
                        if is_text and not getattr(child, "lint_ignore", False):
                            _check_mob(child)
                continue
            _check_mob(mob)

        return violations

    def _collect_lint_targets(self) -> dict:
        """Collect active foreground texts, shapes, UI elements, photo plates, icons, obstacles, and draw order."""
        texts, text_records, shapes, ui_elements = [], [], [], []
        photo_plates, foreground_images, foreground_icons, obstacle_records = [], [], [], []
        foreground_lines = []
        foreground_line_ids: set[int] = set()
        caption_root_ids: set[int] = set()
        draw_order: dict[int, int] = {}
        order_seq = 0
        logo = getattr(self, "_logo_mob", None)

        def _is_full_bleed_plate(img_mob) -> bool:
            try:
                return float(img_mob.width) >= 12.5 or float(img_mob.height) >= 7.0
            except Exception:
                return True

        for top_mob in list(self.mobjects):
            if getattr(top_mob, "lint_ignore", False) or (logo is not None and top_mob is logo):
                continue
            top_z = getattr(top_mob, "z_index", 0)
            if top_z >= 1000:
                continue
            if getattr(top_mob, "is_caption", False):
                caption_root_ids.add(id(top_mob))
            if isinstance(top_mob, ImageMobject):
                photo_plates.append(top_mob)
                if top_z >= 0 and not _is_full_bleed_plate(top_mob):
                    foreground_images.append((top_mob, id(top_mob), frozenset()))
                    obstacle_records.append((top_mob, id(top_mob), frozenset(), False))
                continue
            if top_z < 0:
                for child, _is_t in _walk_mobjects(getattr(top_mob, "submobjects", ())):
                    if isinstance(child, ImageMobject) and not getattr(child, "lint_ignore", False):
                        photo_plates.append(child)
                continue
            top_is_group = (
                bool(getattr(top_mob, "submobjects", None))
                and not _is_text_mobject(top_mob)
                and not isinstance(top_mob, ATOMIC_SHAPE_TYPES)
            )
            for m, is_text, root_id, ancestors in _walk_mobjects_with_context([top_mob]):
                if getattr(m, "lint_ignore", False):
                    continue
                if id(m) not in draw_order:
                    draw_order[id(m)] = order_seq
                    order_seq += 1
                if isinstance(m, ImageMobject):
                    photo_plates.append(m)
                    if not _is_full_bleed_plate(m):
                        foreground_images.append((m, root_id, ancestors))
                        obstacle_records.append((m, root_id, ancestors, top_is_group))
                elif is_text:
                    texts.append(m)
                    text_records.append((m, root_id, ancestors))
                else:
                    if isinstance(m, SVGMobject):
                        foreground_icons.append(m)
                    if _is_foreground_line(m) and not (set(ancestors) & foreground_line_ids):
                        foreground_lines.append((m, root_id, ancestors))
                        foreground_line_ids.add(id(m))
                    ui_spec = getattr(m, "_ui_contrast_spec", None)
                    try:
                        if m.has_points():
                            if float(getattr(m, "fill_opacity", 0.0) or 0.0) > 0.0:
                                shapes.append(m)
                            if ui_spec is not None or (
                                not isinstance(m, (SVGMobject, *ATOMIC_SHAPE_TYPES))
                                and not getattr(m, "submobjects", None)
                            ):
                                ui_elements.append(m)
                        elif ui_spec is not None:
                            ui_elements.append(m)
                    except Exception:
                        pass
                    if _is_obstacle_shape(m):
                        obstacle_records.append((m, root_id, ancestors, top_is_group))
        return {
            "texts": texts,
            "text_records": text_records,
            "shapes": shapes,
            "ui_elements": ui_elements,
            "draw_order": draw_order,
            "photo_plates": photo_plates,
            "foreground_images": foreground_images,
            "foreground_icons": foreground_icons,
            "foreground_lines": foreground_lines,
            "obstacle_records": obstacle_records,
            "caption_root_ids": caption_root_ids,
        }

    def _lint_text_contrast(
        self,
        m,
        label: str,
        fg_hex: str,
        alpha: float,
        eff_fs: float | None,
        *,
        base_bg: str,
        photo_cache: list,
        shape_cache: list,
        draw_order: dict[int, int] | None = None,
        require_aaa: bool = False,
        cached_bbox,
        record,
    ) -> None:
        """Verify WCAG 2.2 AA/AAA and WCAG 3.0 APCA contrast for a single text mobject."""
        try:
            l, r, b, tp = cached_bbox(m)
            cx, cy = (l + r) / 2.0, (b + tp) / 2.0
            bg_under = base_bg
            photo_backed = False
            for plate, p_bbox in photo_cache:
                sampled = _sample_photo_bg_hex(
                    plate, l, r, b, tp, fg_hex, bg_under, photo_bbox=p_bbox
                )
                if sampled is not None:
                    bg_under = sampled
                    photo_backed = True
            m_z = float(getattr(m, "z_index", 0.0) or 0.0)
            m_ord = draw_order.get(id(m)) if draw_order is not None else None
            back_hex, opaque_cover = _effective_bg_from_cache(
                cx,
                cy,
                bg_under,
                shape_cache,
                exclude=m,
                target_z=m_z,
                target_draw_order=m_ord,
            )
            if opaque_cover:
                photo_backed = False
            eff_fg = _blend_hex(fg_hex, back_hex, alpha) if alpha < 1.0 else fg_hex
            is_large = eff_fs is not None and eff_fs >= LARGE_TEXT_FONT_SIZE
            ratio = contrast_ratio(eff_fg, back_hex)
            aa_need = WCAG_AA_LARGE if is_large else WCAG_AA_NORMAL
            aaa_need = WCAG_AAA_LARGE if is_large else WCAG_AAA_NORMAL
            need = aaa_need if require_aaa else aa_need
            wcag_pass = (ratio >= aaa_need) if require_aaa else wcag_ok(eff_fg, back_hex, large=is_large)
            wcag_aaa_pass = ratio >= aaa_need
            lc = apca_contrast(eff_fg, back_hex)
            abs_lc = abs(lc)
            need_lc = APCA_LARGE_MIN_LC if is_large else APCA_BODY_MIN_LC
            apca_pass = abs_lc >= need_lc
            if not wcag_pass or not apca_pass:
                tier = "AAA" if require_aaa else "AA"
                reasons = []
                if not wcag_pass:
                    reasons.append(f"WCAG 2.2 {tier} {ratio:.2f}:1 < {need:.1f}:1")
                if not apca_pass:
                    reasons.append(f"APCA |Lc|={abs_lc:.1f} < {need_lc:.0f}")
                record(
                    "low_contrast",
                    m,
                    label,
                    (
                        f"{label!r} {'photo-backed ' if photo_backed else ''}contrast "
                        f"{eff_fg} on {back_hex}: {'; '.join(reasons)}"
                    ),
                    fg=eff_fg,
                    bg=back_hex,
                    ratio=round(ratio, 2),
                    required_ratio=need,
                    wcag_aaa_pass=wcag_aaa_pass,
                    apca_lc=round(lc, 1),
                    required_apca_lc=need_lc,
                    photo_backed=photo_backed,
                )
        except Exception as exc:
            logger.error(
                "[layout-lint] unexpected contrast check error for %r: %s: %s",
                label,
                type(exc).__name__,
                exc,
            )
            record(
                "lint_error",
                m,
                label,
                f"Unexpected contrast lint error for {label!r}: {type(exc).__name__}: {exc}",
                check="contrast",
                error_type=type(exc).__name__,
            )

    def _lint_text_mobjects(
        self,
        texts,
        text_root_by_id: dict[int, int],
        caption_root_ids: set[int],
        *,
        eff_min_pt: float,
        min_opacity: float,
        check_contrast: bool,
        check_caption_zone: bool,
        caption_zone_y: float | None,
        base_bg: str,
        photo_cache: list,
        shape_cache: list,
        draw_order: dict[int, int] | None = None,
        require_aaa: bool = False,
        cached_bbox,
        record,
    ) -> set[int]:
        """Check font size floor, canonical font, opacity, WCAG contrast, and caption zone on texts."""
        caption_flagged_roots: set[int] = set()
        min_visual_h = float(MIN_TEXT_VISUAL_HEIGHT) * (eff_min_pt / float(MIN_FONT_SIZE_LANDSCAPE))

        for m in texts:
            label = getattr(m, "source_text", None) or getattr(m, "text", None) or type(m).__name__
            m_root_id = text_root_by_id.get(id(m))

            eff_fs = effective_font_size_for_mobject(m)
            flagged_small = False
            if eff_fs is not None and eff_fs < eff_min_pt - 1e-3:
                flagged_small = True
                record(
                    "font_too_small",
                    m,
                    label,
                    f"{label!r} scaled font_size {eff_fs:.1f}pt < {eff_min_pt:.0f}pt floor",
                    font_size=round(eff_fs, 2),
                    min_font_size=eff_min_pt,
                )
            if not flagged_small:
                try:
                    cur_h = float(m.height)
                except Exception:
                    cur_h = 0.0
                stripped_lbl = str(label).strip()
                is_tiny_punct = len(stripped_lbl) <= 1 and not any(ch.isalnum() for ch in stripped_lbl)
                if cur_h > 1e-6 and not is_tiny_punct and cur_h < min_visual_h - 1e-4:
                    record(
                        "font_too_small",
                        m,
                        label,
                        f"{label!r} post-scale visual height {cur_h:.3f} < {min_visual_h:.3f} mobile readability floor",
                        visual_height=round(cur_h, 4),
                        min_visual_height=round(min_visual_h, 4),
                        min_font_size=eff_min_pt,
                    )

            font_name = _extract_text_font(m)
            if font_name is not None and font_name != CANONICAL_FONT:
                record(
                    "forbidden_font",
                    m,
                    label,
                    f"{label!r} uses forbidden font {font_name!r} (required: {CANONICAL_FONT!r})",
                    font=font_name,
                    required_font=CANONICAL_FONT,
                )

            self._lint_typography_hierarchy(m, label, eff_fs, record)

            fg_hex, alpha = _extract_fill(m)
            if fg_hex is not None and alpha < float(min_opacity) - 1e-6:
                record(
                    "low_opacity",
                    m,
                    label,
                    f"{label!r} fill_opacity {alpha:.2f} < {min_opacity:.2f}",
                    opacity=round(alpha, 3),
                    min_opacity=min_opacity,
                )

            if check_contrast and fg_hex is not None:
                self._lint_text_contrast(
                    m,
                    label,
                    fg_hex,
                    alpha,
                    eff_fs,
                    base_bg=base_bg,
                    photo_cache=photo_cache,
                    shape_cache=shape_cache,
                    draw_order=draw_order,
                    require_aaa=require_aaa,
                    cached_bbox=cached_bbox,
                    record=record,
                )

            if (check_caption_zone or caption_zone_y is not None) and (
                not getattr(m, "is_caption", False) and m_root_id not in caption_root_ids
            ):
                cap_y = float(CAPTION_ZONE_Y_16_9 if caption_zone_y is None else caption_zone_y)
                try:
                    _l, _r, b, _tp = cached_bbox(m)
                    if b < cap_y - 1e-3:
                        if m_root_id is not None:
                            caption_flagged_roots.add(m_root_id)
                        record(
                            "caption_zone_collision",
                            m,
                            label,
                            f"{label!r} bottom y={b:.2f} intrudes into bottom-10% caption zone (y < {cap_y:.2f}, WCAG 2.2 SC 1.2.2)",
                            bottom_y=round(b, 3),
                            caption_zone_y=round(cap_y, 3),
                            wcag="WCAG 2.2 SC 1.2.2",
                        )
                except Exception as exc:
                    logger.error(
                        "[layout-lint] unexpected caption-zone check error for %r: %s: %s",
                        label,
                        type(exc).__name__,
                        exc,
                    )
                    record(
                        "lint_error",
                        m,
                        label,
                        f"Unexpected caption-zone lint error for {label!r}: {type(exc).__name__}: {exc}",
                        check="caption_zone",
                        error_type=type(exc).__name__,
                    )
        return caption_flagged_roots

    def _lint_typography_hierarchy(self, m, label: str, eff_fs: float | None, record) -> None:
        """Enforce 52pt bold main-title lock and <=2/3 Regular/Light body hierarchy."""
        if eff_fs is None:
            return
        kufi_w = str(getattr(m, "_kufi_weight", "") or "").strip()
        if getattr(m, "_is_main_title", False):
            req_main = float(MAIN_TITLE_DEFAULT_PT)
            if eff_fs < req_main - 2.0 or eff_fs > req_main + 2.0:
                record(
                    "main_title_scale_drift",
                    m,
                    label,
                    f"Main title {label!r} rendered at {eff_fs:.1f}pt (locked to {req_main:.0f}pt)",
                    font_size=round(eff_fs, 2),
                    required_font_size=req_main,
                )
            if kufi_w and kufi_w not in ("Bold", "ExtraBold", "Black", "SemiBold"):
                record(
                    "main_title_weight_drift",
                    m,
                    label,
                    f"Main title {label!r} uses light weight {kufi_w!r} (must be Bold)",
                    weight=kufi_w,
                )
        if getattr(m, "_is_body_text", False):
            max_sec = float(MAIN_TITLE_DEFAULT_PT) * float(SCALE_HIERARCHY.max_secondary_ratio) + 1.0
            if eff_fs > max_sec:
                record(
                    "secondary_ratio_exceeded",
                    m,
                    label,
                    f"Body text {label!r} ({eff_fs:.1f}pt) exceeds <= 2/3 of {MAIN_TITLE_DEFAULT_PT}pt main title",
                    font_size=round(eff_fs, 2),
                    max_secondary_size=round(max_sec, 2),
                )
            if kufi_w and kufi_w in ("Bold", "ExtraBold", "Black", "SemiBold", "Medium"):
                record(
                    "body_weight_too_heavy",
                    m,
                    label,
                    f"Body text {label!r} uses heavy weight {kufi_w!r} (must be Regular/Light)",
                    weight=kufi_w,
                )

    def _lint_caption_obstacles(
        self,
        obstacle_records: list,
        caption_root_ids: set[int],
        caption_flagged_roots: set[int],
        *,
        caption_zone_y: float | None,
        record,
    ) -> None:
        """Check bottom-10% caption-zone exclusion on foreground cards/panels."""
        cap_y = float(CAPTION_ZONE_Y_16_9 if caption_zone_y is None else caption_zone_y)
        for s, s_root, _s_anc, _s_in_group in obstacle_records:
            if (
                getattr(s, "is_caption", False)
                or s_root in caption_root_ids
                or s_root in caption_flagged_roots
            ):
                continue
            try:
                _sl, _sr, sb, _st = _bbox(s)
            except Exception as exc:
                s_label = _describe_mobject(s)
                logger.error(
                    "[layout-lint] unexpected caption-obstacle bbox error for %r: %s: %s",
                    s_label,
                    type(exc).__name__,
                    exc,
                )
                record(
                    "lint_error",
                    s,
                    s_label,
                    f"Unexpected caption-obstacle lint error for {s_label!r}: {type(exc).__name__}: {exc}",
                    check="caption_obstacle",
                    error_type=type(exc).__name__,
                )
                continue
            if sb < cap_y - 1e-3:
                caption_flagged_roots.add(s_root)
                s_label = _describe_mobject(s)
                record(
                    "caption_zone_collision",
                    s,
                    s_label,
                    (
                        f"Card/element {s_label!r} bottom y={sb:.2f} intrudes into bottom-10% "
                        f"caption zone (y < {cap_y:.2f}, WCAG 2.2 SC 1.2.2)"
                    ),
                    bottom_y=round(sb, 3),
                    caption_zone_y=round(cap_y, 3),
                    wcag="WCAG 2.2 SC 1.2.2",
                )

    def _lint_logo_clearance(
        self,
        text_boxes: list,
        obstacle_records: list,
        *,
        record,
    ) -> None:
        """Enforce top-left channel logo 24px HD clearance strips matching ``pipeline/qc_local.py``."""
        half_w = 16.0 / 9.0 * 4.0
        half_h = 4.0
        logo_l = -half_w
        logo_t = half_h
        logo_r = -half_w + LOGO_BOX_X_FRAC_16_9 * (half_w * 2.0)
        logo_b = half_h - LOGO_BOX_Y_FRAC_16_9 * (half_h * 2.0)

        logo = getattr(self, "_logo_mob", None)
        logo_candidates = []
        if logo is not None and logo in self.mobjects:
            logo_candidates.append(logo)
        for m in self.mobjects:
            if getattr(m, "z_index", 0) >= 1000 and m not in logo_candidates:
                logo_candidates.append(m)
        for cand in logo_candidates:
            try:
                cl, cr, cb, ct = _bbox(cand)
                if cl < -4.0 and ct > 2.0 and float(cand.width) > 0.1:
                    logo_r = cr
                    logo_b = cb
                    break
            except Exception as exc:
                logger.error(
                    "[layout-lint] unexpected logo bbox error: %s: %s",
                    type(exc).__name__,
                    exc,
                )
                record(
                    "lint_error",
                    cand,
                    "assets/brand/logo_nobg.png",
                    f"Unexpected logo clearance bbox error: {type(exc).__name__}: {exc}",
                    check="logo_clearance",
                    error_type=type(exc).__name__,
                )

        # Two L-shaped protected zones (logo body + right 24px strip, logo body + bottom 24px strip)
        # matching pipeline/qc_local.py lines 1648-1654.
        right_zone = (logo_l, logo_r + LOGO_CLEARANCE_DX_16_9, logo_b, logo_t)
        bottom_zone = (logo_l, logo_r, logo_b - LOGO_CLEARANCE_DY_16_9, logo_t)

        def _intrudes(l: float, r: float, b: float, t: float) -> bool:
            for zl, zr, zb, zt in (right_zone, bottom_zone):
                ix, iy, inter, _gx, _gy = _bbox_gap_and_overlap(l, r, b, t, zl, zr, zb, zt)
                if ix > 1e-3 and iy > 1e-3 and inter > 1e-5:
                    return True
            return False

        flagged_roots: set[int] = set()
        for tm, t_root, _t_anc, tl, tr, tb, tt, _t_area in text_boxes:
            if t_root in flagged_roots:
                continue
            if _intrudes(tl, tr, tb, tt):
                flagged_roots.add(t_root)
                t_label = _describe_mobject(tm)
                record(
                    "logo_clearance_collision",
                    tm,
                    t_label,
                    (
                        f"{t_label!r} bbox={[round(tl, 2), round(tr, 2), round(tb, 2), round(tt, 2)]} "
                        f"intrudes into top-left channel logo 24px clearance box "
                        f"(logo_r={logo_r:.2f}+dx, logo_b={logo_b:.2f}-dy)"
                    ),
                    bbox=[round(tl, 3), round(tr, 3), round(tb, 3), round(tt, 3)],
                    logo_clearance_box=[
                        round(logo_l, 3),
                        round(logo_r + LOGO_CLEARANCE_DX_16_9, 3),
                        round(logo_b - LOGO_CLEARANCE_DY_16_9, 3),
                        round(logo_t, 3),
                    ],
                )

        for s, s_root, _s_anc, _s_in_group in obstacle_records:
            if s_root in flagged_roots:
                continue
            try:
                sl, sr, sb, st = _bbox(s)
            except Exception as exc:
                s_label = _describe_mobject(s)
                logger.error(
                    "[layout-lint] unexpected logo-clearance obstacle bbox error for %r: %s: %s",
                    s_label,
                    type(exc).__name__,
                    exc,
                )
                record(
                    "lint_error",
                    s,
                    s_label,
                    f"Unexpected logo-clearance obstacle lint error for {s_label!r}: {type(exc).__name__}: {exc}",
                    check="logo_clearance",
                    error_type=type(exc).__name__,
                )
                continue
            if _intrudes(sl, sr, sb, st):
                flagged_roots.add(s_root)
                s_label = _describe_mobject(s)
                record(
                    "logo_clearance_collision",
                    s,
                    s_label,
                    (
                        f"Card/element {s_label!r} bbox={[round(sl, 2), round(sr, 2), round(sb, 2), round(st, 2)]} "
                        f"intrudes into top-left channel logo 24px clearance box "
                        f"(logo_r={logo_r:.2f}+dx, logo_b={logo_b:.2f}-dy)"
                    ),
                    bbox=[round(sl, 3), round(sr, 3), round(sb, 3), round(st, 3)],
                    logo_clearance_box=[
                        round(logo_l, 3),
                        round(logo_r + LOGO_CLEARANCE_DX_16_9, 3),
                        round(logo_b - LOGO_CLEARANCE_DY_16_9, 3),
                        round(logo_t, 3),
                    ],
                )

    def _lint_text_overlaps(self, text_boxes: list, *, min_text_clearance: float, record) -> None:
        """Detect foreground text overlaps and minimum-clearance sticking violations."""
        clearance = max(0.0, float(min_text_clearance))
        for i in range(len(text_boxes)):
            ma, _ra, _anca, al, ar_, ab, at, area_a = text_boxes[i]
            for j in range(i + 1, len(text_boxes)):
                mb, _rb, _ancb, bl, br, bb, bt, area_b = text_boxes[j]
                ix, iy, inter, gx, gy = _bbox_gap_and_overlap(al, ar_, ab, at, bl, br, bb, bt)
                smaller = min(area_a, area_b)
                la = _describe_mobject(ma)
                lb = _describe_mobject(mb)
                if ix > 1e-4 and iy > 1e-4 and inter > 1e-6:
                    ratio = (inter / smaller) if smaller > 0.0 else 1.0
                    record(
                        "text_overlap",
                        ma,
                        f"{la} <-> {lb}",
                        (
                            f"Text collision ({ratio:.0%}): {la!r} bbox={[round(al, 2), round(ar_, 2), round(ab, 2), round(at, 2)]} "
                            f"overlaps {lb!r} bbox={[round(bl, 2), round(br, 2), round(bb, 2), round(bt, 2)]}"
                        ),
                        overlap_ratio=round(ratio, 3),
                        bbox_a=[round(al, 3), round(ar_, 3), round(ab, 3), round(at, 3)],
                        bbox_b=[round(bl, 3), round(br, 3), round(bb, 3), round(bt, 3)],
                    )
                elif clearance > 0.0 and max(gx, gy) < clearance - 1e-6:
                    gap = max(gx, gy)
                    record(
                        "text_sticking",
                        ma,
                        f"{la} <-> {lb}",
                        (
                            f"Text sticking (gap={gap:.3f} < {clearance:.3f}): {la!r} "
                            f"bbox={[round(al, 2), round(ar_, 2), round(ab, 2), round(at, 2)]} "
                            f"too close to {lb!r} bbox={[round(bl, 2), round(br, 2), round(bb, 2), round(bt, 2)]}"
                        ),
                        gap=round(gap, 4),
                        min_clearance=clearance,
                        bbox_a=[round(al, 3), round(ar_, 3), round(ab, 3), round(at, 3)],
                        bbox_b=[round(bl, 3), round(br, 3), round(bb, 3), round(bt, 3)],
                    )

    def _lint_element_collisions(
        self,
        text_boxes: list,
        obstacle_records: list,
        foreground_images: list,
        *,
        record,
    ) -> None:
        """Detect text-vs-element and foreground image-vs-image collisions."""
        if text_boxes and obstacle_records:
            obs_boxes = []
            for s, s_root, s_anc, s_in_group in obstacle_records:
                try:
                    sl, sr, sb, st = _bbox(s)
                    s_area = max(0.0, (sr - sl) * (st - sb))
                    if s_area >= 0.04:
                        obs_boxes.append((s, s_root, s_anc, s_in_group, sl, sr, sb, st, s_area))
                except Exception as exc:
                    record(
                        "lint_error",
                        s,
                        _describe_mobject(s),
                        f"Unexpected obstacle bounds error: {type(exc).__name__}: {exc}",
                    )
                    continue

            contain_tol = 0.02
            for tm, t_root, t_anc, tl, tr, tb, tt, t_area in text_boxes:
                t_label = _describe_mobject(tm)
                for sm, s_root, s_anc, s_in_group, sl, sr, sb, st, s_area in obs_boxes:
                    if sm is tm or id(sm) in t_anc or id(tm) in s_anc:
                        continue
                    gauge_ring_id = getattr(tm, "_gauge_readout_of", None)
                    if gauge_ring_id is not None and gauge_ring_id in s_anc:
                        continue
                    ix, iy, inter, _gx, _gy = _bbox_gap_and_overlap(tl, tr, tb, tt, sl, sr, sb, st)
                    if ix <= 1e-3 or iy <= 1e-3 or inter <= 1e-5:
                        continue

                    strictly_contained = (
                        sl - contain_tol <= tl
                        and tr <= sr + contain_tol
                        and sb - contain_tol <= tb
                        and tt <= st + contain_tol
                    )

                    if t_root == s_root:
                        if strictly_contained:
                            continue
                        if (inter / max(t_area, 1e-6)) > 0.01:
                            s_name = type(sm).__name__
                            record(
                                "text_element_collision",
                                tm,
                                f"{t_label} <-> {s_name}",
                                (
                                    f"Text {t_label!r} bbox={[round(tl, 2), round(tr, 2), round(tb, 2), round(tt, 2)]} "
                                    f"overflows/collides with {s_name} bbox={[round(sl, 2), round(sr, 2), round(sb, 2), round(st, 2)]}"
                                ),
                                text_bbox=[round(tl, 3), round(tr, 3), round(tb, 3), round(tt, 3)],
                                element_bbox=[round(sl, 3), round(sr, 3), round(sb, 3), round(st, 3)],
                                element_type=s_name,
                            )
                    else:
                        if not s_in_group and strictly_contained and s_area > t_area * 1.25:
                            continue
                        s_name = type(sm).__name__
                        record(
                            "text_element_collision",
                            tm,
                            f"{t_label} <-> {s_name}",
                            (
                                f"Text {t_label!r} bbox={[round(tl, 2), round(tr, 2), round(tb, 2), round(tt, 2)]} "
                                f"collides with sibling {s_name} bbox={[round(sl, 2), round(sr, 2), round(sb, 2), round(st, 2)]}"
                            ),
                            text_bbox=[round(tl, 3), round(tr, 3), round(tb, 3), round(tt, 3)],
                            element_bbox=[round(sl, 3), round(sr, 3), round(sb, 3), round(st, 3)],
                            element_type=s_name,
                        )

        if len(foreground_images) > 1:
            img_boxes = []
            for img_m, img_root, img_anc in foreground_images:
                try:
                    il, ir, ib, it = _bbox(img_m)
                    i_area = max(0.0, (ir - il) * (it - ib))
                    if i_area >= 0.04:
                        img_boxes.append((img_m, img_root, img_anc, il, ir, ib, it, i_area))
                except Exception as exc:
                    record(
                        "lint_error",
                        img_m,
                        _describe_mobject(img_m),
                        f"Unexpected foreground image bounds error: {type(exc).__name__}: {exc}",
                    )
                    continue
            for idx_a in range(len(img_boxes)):
                ma, ra, anca, al, ar_, ab, at, area_a = img_boxes[idx_a]
                for idx_b in range(idx_a + 1, len(img_boxes)):
                    mb, rb, ancb, bl, br, bb, bt, area_b = img_boxes[idx_b]
                    if ra == rb or id(ma) in ancb or id(mb) in anca:
                        continue
                    ix, iy, inter, _gx, _gy = _bbox_gap_and_overlap(al, ar_, ab, at, bl, br, bb, bt)
                    smaller = min(area_a, area_b)
                    if ix > 1e-3 and iy > 1e-3 and inter > 1e-5 and (inter / max(smaller, 1e-6)) > 0.02:
                        la = _describe_mobject(ma)
                        lb = _describe_mobject(mb)
                        record(
                            "text_element_collision",
                            ma,
                            f"{la} <-> {lb}",
                            (
                                f"ImageMobject collision ({inter / max(smaller, 1e-6):.0%}): "
                                f"{la!r} bbox={[round(al, 2), round(ar_, 2), round(ab, 2), round(at, 2)]} "
                                f"overlaps {lb!r} bbox={[round(bl, 2), round(br, 2), round(bb, 2), round(bt, 2)]}"
                            ),
                            bbox_a=[round(al, 3), round(ar_, 3), round(ab, 3), round(at, 3)],
                            bbox_b=[round(bl, 3), round(br, 3), round(bb, 3), round(bt, 3)],
                            element_type="ImageMobject",
                        )

    def _lint_line_text_collisions(
        self,
        text_boxes: list,
        foreground_lines: list,
        *,
        record,
    ) -> None:
        """Detect foreground scan/redaction lines intersecting active Arabic text bounding boxes.

        Explicitly tagged horizontal strike-through lines (`intentional_strikethrough = True`)
        are permitted only when centered on the target Arabic text's vertical midpoint.
        """
        if not text_boxes or not foreground_lines:
            return
        line_pad = 0.015
        for lm, _l_root, l_anc in foreground_lines:
            try:
                ll, lr, lb, lt = _bbox(lm)
            except Exception as exc:
                record(
                    "lint_error",
                    lm,
                    _describe_mobject(lm),
                    f"Unexpected foreground line bounds error: {type(exc).__name__}: {exc}",
                )
                continue
            l_name = type(lm).__name__
            l_z = getattr(lm, "z_index", 0)
            is_strike = bool(getattr(lm, "intentional_strikethrough", False))
            line_w = max(0.0, lr - ll)
            line_h = max(0.0, lt - lb)
            line_cy = (lb + lt) / 2.0
            for tm, _t_root, t_anc, tl, tr, tb, tt, _t_area in text_boxes:
                if lm is tm or id(lm) in t_anc or id(tm) in l_anc:
                    continue
                if l_z < getattr(tm, "z_index", 0):
                    continue
                t_label = _describe_mobject(tm)
                if not _has_arabic_text(t_label):
                    continue
                ix, iy, _inter, _gx, _gy = _bbox_gap_and_overlap(
                    tl, tr, tb, tt,
                    ll - line_pad, lr + line_pad, lb - line_pad, lt + line_pad,
                )
                if ix <= 1e-3 or iy <= 1e-3:
                    continue
                text_cy = (tb + tt) / 2.0
                text_h = max(tt - tb, 1e-4)
                center_tol = max(0.08, 0.25 * text_h)
                if is_strike:
                    if line_w >= line_h and abs(line_cy - text_cy) <= center_tol:
                        continue
                    record(
                        "text_element_collision",
                        tm,
                        f"{t_label} <-> {l_name}",
                        (
                            f"Intentional strike-through {l_name} (y={line_cy:.2f}) is off-center from "
                            f"Arabic text {t_label!r} vertical midpoint (y={text_cy:.2f}, tol={center_tol:.2f})"
                        ),
                        text_bbox=[round(tl, 3), round(tr, 3), round(tb, 3), round(tt, 3)],
                        element_bbox=[round(ll, 3), round(lr, 3), round(lb, 3), round(lt, 3)],
                        element_type=l_name,
                    )
                else:
                    record(
                        "text_element_collision",
                        tm,
                        f"{t_label} <-> {l_name}",
                        (
                            f"Foreground {l_name} bbox={[round(ll, 2), round(lr, 2), round(lb, 2), round(lt, 2)]} "
                            f"intersects active Arabic text {t_label!r} "
                            f"bbox={[round(tl, 2), round(tr, 2), round(tb, 2), round(tt, 2)]} "
                            "(render behind text, use a dedicated track, or tag intentional_strikethrough=True)"
                        ),
                        text_bbox=[round(tl, 3), round(tr, 3), round(tb, 3), round(tt, 3)],
                        element_bbox=[round(ll, 3), round(lr, 3), round(lb, 3), round(lt, 3)],
                        element_type=l_name,
                    )

    def _lint_raw_icons(
        self,
        foreground_icons: list,
        *,
        base_bg: str,
        photo_cache: list = (),
        shape_cache: list,
        draw_order: dict[int, int] | None = None,
        record,
    ) -> None:
        """Detect low-contrast SVG icons failing WCAG 2.2 SC 1.4.11 (>= 3.0:1) or WCAG 3.0 APCA."""
        for ic_mob in foreground_icons:
            try:
                members = ic_mob.family_members_with_points()
            except Exception as exc:
                record(
                    "lint_error",
                    ic_mob,
                    _describe_mobject(ic_mob),
                    f"Unexpected icon family inspection error: {type(exc).__name__}: {exc}",
                )
                continue
            if not members:
                continue
            visible_hexes = []
            for leaf in members:
                try:
                    op = float(leaf.get_fill_opacity() or 0.0)
                    if op <= 0.1:
                        continue
                    col_hex = _to_hex(leaf.get_fill_color())
                    if col_hex:
                        visible_hexes.append((col_hex, op))
                except Exception as exc:
                    record(
                        "lint_error",
                        leaf,
                        _describe_mobject(ic_mob),
                        f"Unexpected icon leaf color inspection error: {type(exc).__name__}: {exc}",
                    )
                    continue
            if not visible_hexes:
                continue
            try:
                il, ir, ib, it = _bbox(ic_mob)
                icx, icy = (il + ir) / 2.0, (ib + it) / 2.0
                probe_hex = visible_hexes[0][0]
                bg_under = base_bg
                for plate, p_bbox in photo_cache:
                    sampled = _sample_photo_bg_hex(
                        plate, il, ir, ib, it, probe_hex, bg_under, photo_bbox=p_bbox
                    )
                    if sampled is not None:
                        bg_under = sampled
                ic_bg, _ = _effective_bg_from_cache(
                    icx,
                    icy,
                    bg_under,
                    shape_cache,
                    exclude=ic_mob,
                    target_z=float(getattr(ic_mob, "z_index", 0.0) or 0.0),
                    target_draw_order=draw_order.get(id(ic_mob)) if draw_order is not None else None,
                )
            except Exception as exc:
                record(
                    "lint_error",
                    ic_mob,
                    _describe_mobject(ic_mob),
                    f"Unexpected icon background lookup error: {type(exc).__name__}: {exc}",
                )
                ic_bg = base_bg
            eff_hexes = [
                _blend_hex(ch, ic_bg, op) if op < 1.0 else ch
                for ch, op in visible_hexes
            ]
            max_ratio = max(contrast_ratio(eh, ic_bg) for eh in eff_hexes)
            best_lc = max((apca_contrast(eh, ic_bg) for eh in eff_hexes), key=abs)
            max_abs_lc = abs(best_lc)
            if max_ratio < WCAG_NON_TEXT_MIN_RATIO or max_abs_lc < APCA_NON_TEXT_MIN_LC:
                reasons = []
                if max_ratio < WCAG_NON_TEXT_MIN_RATIO:
                    reasons.append(f"WCAG 2.2 SC 1.4.11 {max_ratio:.2f}:1 < {WCAG_NON_TEXT_MIN_RATIO:.1f}:1")
                if max_abs_lc < APCA_NON_TEXT_MIN_LC:
                    reasons.append(f"APCA |Lc|={max_abs_lc:.1f} < {APCA_NON_TEXT_MIN_LC:.0f}")
                ic_label = _describe_mobject(ic_mob)
                record(
                    "raw_icon_unadapted",
                    ic_mob,
                    ic_label,
                    (
                        f"Low-contrast SVG icon {ic_label!r} on {ic_bg}: "
                        f"{'; '.join(reasons)}; use icon_badge()/safe_deep_icon()"
                    ),
                    bg=ic_bg,
                    ratio=round(max_ratio, 2),
                    required_ratio=WCAG_NON_TEXT_MIN_RATIO,
                    apca_lc=round(best_lc, 1),
                    required_apca_lc=APCA_NON_TEXT_MIN_LC,
                )

    @staticmethod
    def _extract_ui_element_colors(m) -> tuple[float, float, str | None, float, str | None]:
        """Extract `(stroke_w, stroke_op, stroke_hex, fill_op, fill_hex)` from a 2D or 3D UI primitive."""
        def _probe(node):
            sw = float(getattr(node, "stroke_width", 0.0) or 0.0)
            sop = float(
                getattr(node, "get_stroke_opacity", lambda: getattr(node, "stroke_opacity", 0.0))() or 0.0
            )
            shex = _to_hex(
                getattr(node, "get_stroke_color", lambda: getattr(node, "stroke_color", None))()
            ) if sw > 0.0 and sop > 0.1 else None
            fop = float(
                getattr(node, "get_fill_opacity", lambda: getattr(node, "fill_opacity", 0.0))() or 0.0
            )
            fhex = _to_hex(
                getattr(node, "get_fill_color", lambda: getattr(node, "fill_color", None))()
            ) if fop > 0.1 else None
            return sw, sop, shex, fop, fhex

        sw, sop, shex, fop, fhex = _probe(m)
        subs = getattr(m, "submobjects", None) or ()
        if subs and (shex is None or fhex is None):
            # Prefer frontmost (+Z) face for 3D prisms/surfaces so directional face shading is sampled accurately
            rep = max(
                subs,
                key=lambda s: float(s.get_center()[2]) if hasattr(s, "get_center") else 0.0,
            )
            r_sw, r_sop, r_shex, r_fop, r_fhex = _probe(rep)
            if shex is None and r_shex is not None:
                sw, sop, shex = r_sw, r_sop, r_shex
            if fhex is None and r_fhex is not None:
                fop, fhex = r_fop, r_fhex
        return sw, sop, shex, fop, fhex

    def _lint_non_text_ui_contrast(
        self,
        ui_elements: list,
        *,
        base_bg: str,
        photo_cache: list,
        shape_cache: list,
        draw_order: dict[int, int] | None = None,
        record,
    ) -> None:
        """Check WCAG 2.2 SC 1.4.11 (>= 3.0:1) & WCAG 3.0 APCA (|Lc| >= 20) on non-text UI tracks and borders."""
        for m in ui_elements:
            try:
                ml, mr, mb, mt = _bbox(m)
                w, h = max(0.0, mr - ml), max(0.0, mt - mb)
            except Exception:
                continue
            if w <= 1e-4 or h <= 1e-4 or w >= 12.5 or h >= 7.0:
                continue
            stroke_w, stroke_op, stroke_hex, fill_op, fill_hex = self._extract_ui_element_colors(m)
            spec = getattr(m, "_ui_contrast_spec", None)
            if isinstance(spec, dict):
                check_stroke = bool(spec.get("check_stroke")) and stroke_hex is not None
                check_fill = bool(spec.get("check_fill")) and fill_hex is not None
            else:
                is_slender_track = (
                    min(w, h) <= 0.65
                    and max(w, h) >= 0.4
                    and (max(w, h) / max(min(w, h), 1e-4)) >= 2.5
                )
                check_stroke = stroke_hex is not None and stroke_w >= 0.5
                check_fill = fill_hex is not None and is_slender_track
            if not check_stroke and not check_fill:
                continue

            cx, cy = (ml + mr) / 2.0, (mb + mt) / 2.0
            m_z = float(getattr(m, "z_index", 0.0) or 0.0)
            m_ord = draw_order.get(id(m)) if draw_order is not None else None
            probe_hex = stroke_hex if check_stroke else fill_hex
            bg_under = base_bg
            for plate, p_bbox in photo_cache:
                sampled = _sample_photo_bg_hex(
                    plate, ml, mr, mb, mt, probe_hex, bg_under, photo_bbox=p_bbox
                )
                if sampled is not None:
                    bg_under = sampled
            back_hex, _ = _effective_bg_from_cache(
                cx, cy, bg_under, shape_cache, exclude=m, target_z=m_z, target_draw_order=m_ord,
            )

            checks: list[tuple[str, str, float]] = []
            if check_stroke and stroke_hex is not None:
                checks.append(("stroke", stroke_hex, stroke_op))
            if check_fill and fill_hex is not None:
                checks.append(("fill", fill_hex, fill_op))
            for comp, raw_hex, op in checks:
                eff_hex = _blend_hex(raw_hex, back_hex, op) if op < 1.0 else raw_hex
                ratio = contrast_ratio(eff_hex, back_hex)
                lc = apca_contrast(eff_hex, back_hex)
                abs_lc = abs(lc)
                if ratio < WCAG_NON_TEXT_MIN_RATIO or abs_lc < APCA_NON_TEXT_MIN_LC:
                    reasons = []
                    if ratio < WCAG_NON_TEXT_MIN_RATIO:
                        reasons.append(f"WCAG 2.2 SC 1.4.11 {ratio:.2f}:1 < {WCAG_NON_TEXT_MIN_RATIO:.1f}:1")
                    if abs_lc < APCA_NON_TEXT_MIN_LC:
                        reasons.append(f"APCA |Lc|={abs_lc:.1f} < {APCA_NON_TEXT_MIN_LC:.0f}")
                    lbl = _describe_mobject(m)
                    record(
                        "low_ui_contrast",
                        m,
                        lbl,
                        f"Non-text UI {comp} {lbl!r} contrast {eff_hex} on {back_hex}: {'; '.join(reasons)}",
                        fg=eff_hex,
                        bg=back_hex,
                        ratio=round(ratio, 2),
                        required_ratio=WCAG_NON_TEXT_MIN_RATIO,
                        apca_lc=round(lc, 1),
                        required_apca_lc=APCA_NON_TEXT_MIN_LC,
                        component=comp,
                        wcag="WCAG 2.2 SC 1.4.11",
                    )

    def _lint_flat_3d_shading(self, record) -> None:
        """Verify multi-face 3D primitives have genuine 3D shading (either shade_in_3d=True
        or >= 2 distinct directional facet fill colors, never flat uniform single-color 3D)."""
        logo = getattr(self, "_logo_mob", None)
        seen: set[int] = set()
        for top_mob in list(self.mobjects):
            if getattr(top_mob, "lint_ignore", False) or (logo is not None and top_mob is logo):
                continue
            z_val = getattr(top_mob, "z_index", 0)
            if z_val >= 1000 or z_val < 0:
                continue
            for mob, _is_text in _walk_mobjects([top_mob]):
                if id(mob) in seen or getattr(mob, "lint_ignore", False):
                    continue
                if not isinstance(mob, THREE_D_PRIMITIVE_TYPES) or type(mob).__name__ == "Line3D":
                    continue
                seen.add(id(mob))
                filled_subs = []
                for sub in getattr(mob, "submobjects", ()):
                    if getattr(sub, "lint_ignore", False):
                        continue
                    try:
                        op = (
                            float(sub.get_fill_opacity() or 0.0)
                            if hasattr(sub, "get_fill_opacity")
                            else float(getattr(sub, "fill_opacity", 0.0) or 0.0)
                        )
                    except Exception:
                        op = 0.0
                    if op > 0.05:
                        filled_subs.append(sub)
                if len(filled_subs) < 2:
                    continue
                if any(bool(getattr(sub, "shade_in_3d", False)) for sub in filled_subs):
                    continue
                colors: set[str] = set()
                for sub in filled_subs:
                    raw_c = sub.get_fill_color() if hasattr(sub, "get_fill_color") else getattr(sub, "color", None)
                    hx = _to_hex(raw_c)
                    if hx:
                        colors.add(hx)
                if len(colors) <= 1:
                    label = _describe_mobject(mob)
                    record(
                        "flat_3d_shading",
                        mob,
                        label,
                        f"3D primitive {type(mob).__name__} ({label}) has {len(filled_subs)} filled faces "
                        f"with shade_in_3d=False and uniform flat fill {sorted(colors)} (lacks 3D depth shading)",
                        face_count=len(filled_subs),
                        distinct_colors=len(colors),
                    )

    def _prepare_lint_caches(self, targets: dict, check_contrast: bool, record):
        """Build cached photo plate bounds, z-ordered shape backing cache, and text bbox lookup."""
        photo_cache: list[tuple] = []
        if check_contrast and targets["photo_plates"]:
            for plate in targets["photo_plates"]:
                try:
                    photo_cache.append((plate, _bbox(plate)))
                except Exception as exc:
                    record(
                        "lint_error",
                        plate,
                        _describe_mobject(plate),
                        f"Unexpected photo plate bounds error: {type(exc).__name__}: {exc}",
                    )
        shape_cache = (
            _precompute_shape_cache(targets["shapes"], draw_order=targets.get("draw_order"))
            if (check_contrast and targets["shapes"])
            else []
        )
        text_bbox_cache: dict[int, tuple[float, float, float, float]] = {}

        def _cached_text_bbox(mob):
            key = id(mob)
            hit = text_bbox_cache.get(key)
            if hit is None:
                hit = _bbox(mob)
                text_bbox_cache[key] = hit
            return hit

        return photo_cache, shape_cache, _cached_text_bbox

    def _collect_lint_text_boxes(self, text_records: list, cached_bbox, record) -> list:
        """Compute non-empty bounding boxes for all foreground text mobjects."""
        text_boxes = []
        for m, root_id, ancestors in text_records:
            try:
                l, r, b, tp = cached_bbox(m)
                area = max(0.0, (r - l) * (tp - b))
                if area > 1e-6:
                    text_boxes.append((m, root_id, ancestors, l, r, b, tp, area))
            except Exception as exc:
                record(
                    "lint_error",
                    m,
                    _describe_mobject(m),
                    f"Unexpected text bounds error: {type(exc).__name__}: {exc}",
                )
        return text_boxes

    def lint_frame(
        self,
        bounds=None,
        min_font_size: float | None = None,
        min_opacity: float = MIN_TEXT_OPACITY,
        check_contrast: bool = True,
        check_ui_contrast: bool = True,
        require_aaa: bool = False,
        require_logo: bool | None = None,
        check_overlap: bool = True,
        min_text_clearance: float = MIN_TEXT_CLEARANCE,
        check_element_collisions: bool = True,
        check_caption_zone: bool = True,
        caption_zone_y: float | None = None,
        check_logo_clearance: bool = True,
        strict: bool | None = None,
    ) -> list[dict]:
        """Run full construct-time layout lint on the active scene frame."""
        self._ensure_sync_state()
        now = round(self.now, 3)
        violations: list[dict] = list(self.lint_frame_bounds(bounds=bounds))

        eff_min_pt = max(
            float(MIN_FONT_SIZE),
            float(min_font_size) if min_font_size is not None else float(MIN_FONT_SIZE_LANDSCAPE),
        )
        targets = self._collect_lint_targets()
        raw_bg = getattr(getattr(self, "camera", None), "background_color", C.BG)
        base_bg = _to_hex(raw_bg) or C.BG

        def _record(kind, mob, label, detail, **extra):
            v = {
                "kind": kind,
                "severity": "error",
                "time": now,
                "mobject": type(mob).__name__ if mob is not None else "Scene",
                "label": str(label),
                "detail": detail,
                **extra,
            }
            violations.append(v)
            self._layout_violations.append(v)
            logger.warning("[layout-lint] %s: %s at t=%.3fs", kind, detail, now)

        photo_cache, shape_cache, _cached_text_bbox = self._prepare_lint_caches(targets, check_contrast, _record)
        text_root_by_id = {id(m): root_id for m, root_id, _anc in targets["text_records"]}
        caption_flagged_roots = self._lint_text_mobjects(
            targets["texts"], text_root_by_id, targets["caption_root_ids"],
            eff_min_pt=eff_min_pt, min_opacity=min_opacity, check_contrast=check_contrast,
            check_caption_zone=check_caption_zone, caption_zone_y=caption_zone_y,
            base_bg=base_bg, photo_cache=photo_cache, shape_cache=shape_cache,
            draw_order=targets["draw_order"], require_aaa=require_aaa,
            cached_bbox=_cached_text_bbox, record=_record,
        )
        if (check_caption_zone or caption_zone_y is not None) and targets["obstacle_records"]:
            self._lint_caption_obstacles(
                targets["obstacle_records"], targets["caption_root_ids"],
                caption_flagged_roots, caption_zone_y=caption_zone_y, record=_record,
            )

        need_logo = self.require_logo_lint if require_logo is None else bool(require_logo)
        if need_logo and not self._has_persistent_top_left_logo():
            _record(
                "missing_logo", None, "assets/brand/logo_nobg.png",
                "Persistent full-color top-left logo (assets/brand/logo_nobg.png) is missing from frame",
            )

        text_boxes = self._collect_lint_text_boxes(targets["text_records"], _cached_text_bbox, _record)
        if check_overlap and len(text_boxes) > 1:
            self._lint_text_overlaps(text_boxes, min_text_clearance=min_text_clearance, record=_record)
        if check_element_collisions:
            self._lint_element_collisions(
                text_boxes, targets["obstacle_records"], targets["foreground_images"], record=_record,
            )
            self._lint_line_text_collisions(text_boxes, targets["foreground_lines"], record=_record)
        if check_logo_clearance and (text_boxes or targets["obstacle_records"]):
            self._lint_logo_clearance(text_boxes, targets["obstacle_records"], record=_record)
        if check_contrast and targets["foreground_icons"]:
            self._lint_raw_icons(
                targets["foreground_icons"],
                base_bg=base_bg,
                photo_cache=photo_cache,
                shape_cache=shape_cache,
                draw_order=targets["draw_order"],
                record=_record,
            )
        if check_contrast and check_ui_contrast and targets["ui_elements"]:
            self._lint_non_text_ui_contrast(
                targets["ui_elements"],
                base_bg=base_bg,
                photo_cache=photo_cache,
                shape_cache=shape_cache,
                draw_order=targets["draw_order"],
                record=_record,
            )
        self._lint_flat_3d_shading(_record)

        is_strict = self.strict_lint if strict is None else bool(strict)
        if is_strict and violations:
            raise LayoutLintError(violations)
        if strict is None and self.strict_structural_lint:
            structural = [v for v in violations if v.get("kind") in STRUCTURAL_VIOLATION_KINDS]
            if structural:
                raise LayoutLintError(structural)
        return violations


class SyncedChapterScene(FrameLinter, WordCuedScene):
    """Canonical base class for all 14 chapter animation drivers (`Chapter01`..`Chapter14`).

    Subclasses both `WordCuedScene` and `manim.ThreeDScene` so real 3D camera
    focus pushes (`move_camera`, `set_camera_orientation`, `add_fixed_in_frame_mobjects`)
    execute natively while preserving `WordCuedScene`, `MovingCameraScene`, and
    `SyncedScene` protocol compatibility.
    """

    animate_mode = True
    opening_mode = False
    chapter_id = ""
    asr_file = ""
    word_cues = []
    SHOTS = ()
    CAMERA_FOCUS_PUSHES = {}
    RETENTION_BEATS: tuple[tuple[str, str, str], ...] = ()
    build_dir = None
    alignment_path = None
    strict_cues = False

    # SyncedScene protocol attributes
    t0 = 0.0
    audio_duration = None
    xfade_dur = DEFAULT_CHAPTER_XFADE_SEC
    is_last_chapter = False
    tolerance_frames = 2

    # Construct-time layout lint & SFX timeline defaults
    lint_bounds = SMPTE_SAFE_BOUNDS
    lint_enabled = True
    strict_lint = True
    strict_structural_lint = True
    require_logo_lint = True
    export_sfx_on_teardown = True
    sfx_timeline_path = None
    max_static_hold_sec = MAX_STATIC_HOLD_SEC

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._init_sync_state()

    def _init_sync_state(self):
        self.cue_times = {}
        self.cue_source = "silent_preview"
        self._ordered = []
        self._sfx_events = []
        self._layout_violations = []
        self._late_cues = []
        self._fixed_hud_mobjects = []
        self._camera_focus_history = []
        self._active_shot_focus_push = None
        self._fired_extra_focus_cues = set()
        self._static_hold_breaks = []
        self._active_word_timestamps = []
        self._consumed_cues = set()
        self._current_shot_name = ""
        self._dispatched_retention_beats = []
        self._pending_visual_rehooks = []
        self._fired_visual_rehooks = set()

    def _ensure_sync_state(self):
        if not hasattr(self, "_sfx_events"):
            self._init_sync_state()

    def setup(self):
        super().setup()
        self._init_sync_state()

    # ------------------------------------------------------------------
    # Frame-accurate timing properties & SyncedScene protocol
    # ------------------------------------------------------------------

    @property
    def frame(self):
        """Duration of a single frame in seconds (`1 / config.frame_rate`)."""
        return 1.0 / float(config.frame_rate)

    @property
    def dt(self):
        """Alias for `self.frame` (`1 / config.frame_rate`)."""
        return self.frame

    @property
    def now(self):
        """Current time on the global narration timeline."""
        return float(self.t0) + float(self.time)

    def _find_subtle_motion_target(self):
        """Return a safe non-logo visual mobject for a subtle micro-motion beat during long gaps."""
        logo = getattr(self, "_logo_mob", None)
        for mob in reversed(list(getattr(self, "mobjects", ()))):
            if mob is logo or getattr(mob, "z_index", 0) >= 1000:
                continue
            if hasattr(mob, "animate") and hasattr(mob, "scale"):
                return mob
        return None

    def _wait_with_static_hold_guard(self, total_wait: float, max_hold: float | None = None) -> float:
        """Wait for `total_wait` seconds (frame-exact) while guaranteeing no single
        static hold exceeds `max_hold` (default `<= 4.0s`) by inserting subtle
        zero-drift pacing micro-motions inside long inter-cue gaps."""
        self._ensure_sync_state()
        dt = self.frame
        limit = float(self.max_static_hold_sec if max_hold is None else max_hold)
        total_frames = round(float(total_wait) / dt)
        if total_frames <= 0:
            return 0.0
        exact_total = total_frames * dt
        if limit <= 0.0 or exact_total <= limit + 1e-6:
            self.wait(exact_total)
            return exact_total

        # Break into static chunks strictly <= limit with subtle zero-drift motion beats
        # whose durations are deducted from the exact frame budget (0s drift).
        max_chunk_frames = max(1, int(math.floor((limit - dt) / dt)))
        beat_frames = max(2, min(round(_SUBTLE_MOTION_BEAT_SEC / dt), max(2, max_chunk_frames // 2)))
        half_beat_frames = max(1, beat_frames // 2)
        beat_frames = half_beat_frames * 2

        remaining = total_frames
        breaks = 0
        start_t = round(self.now, 4)
        while remaining > 0:
            if remaining <= max_chunk_frames:
                self.wait(remaining * dt)
                remaining = 0
                break
            # Hold up to max_chunk_frames (strictly <= limit), leaving room for beat
            hold_frames = min(max_chunk_frames, max(1, remaining - beat_frames))
            self.wait(hold_frames * dt)
            remaining -= hold_frames

            if remaining >= beat_frames:
                half_dur = half_beat_frames * dt
                target = self._find_subtle_motion_target()
                if target is not None:
                    self.play(target.animate.scale(1.008), run_time=half_dur, rate_func=EASE.standard)
                    self.play(target.animate.scale(1.0 / 1.008), run_time=half_dur, rate_func=EASE.standard)
                else:
                    # Fallback micro-wait split when scene has no animated target
                    self.wait(half_dur)
                    self.wait(half_dur)
                remaining -= beat_frames
                breaks += 1
            elif remaining > 0:
                self.wait(remaining * dt)
                remaining = 0

        self._static_hold_breaks.append({
            "start_t": start_t,
            "total_wait_s": round(exact_total, 4),
            "max_hold_s": round(limit, 4),
            "breaks": breaks,
        })
        return exact_total

    # ------------------------------------------------------------------
    # Word-cue & shot-cue dictionary protocol
    # ------------------------------------------------------------------

    @staticmethod
    def _normalize_word_records(records) -> list[dict]:
        """Normalize raw ASR word timestamp objects into `[{"word", "start", "end"}, ...]`."""
        out: list[dict] = []
        if not isinstance(records, list):
            return out
        for entry in records:
            if not isinstance(entry, dict) or "start" not in entry:
                continue
            try:
                s = float(entry["start"])
                e = max(s, float(entry.get("end", s + 0.25)))
            except (TypeError, ValueError):
                continue
            out.append({
                "word": str(entry.get("word") or entry.get("text") or ""),
                "start": round(s, 4),
                "end": round(e, 4),
            })
        return out

    def _load_active_word_timestamps(self, asr_filename=None, build_dir=None, alignment_path=None):
        """Load word-level ASR/forced-alignment timestamps for `WriteRTL` auto-sync."""
        bdir = Path(build_dir) if build_dir is not None else (
            Path(self.build_dir) if getattr(self, "build_dir", None) is not None else BUILD_DIR
        )
        candidates: list[Path] = []
        if alignment_path:
            candidates.append(Path(alignment_path))
        env_align = os.environ.get(ALIGNMENT_ENV_VAR, "").strip()
        if env_align:
            candidates.append(Path(env_align))
        if asr_filename:
            p = Path(asr_filename)
            candidates.append(p if p.is_absolute() else (bdir / p))
        if self.chapter_id:
            candidates.append(bdir / f"cues-{self.chapter_id}-asr.json")
            candidates.append(bdir / f"words-{self.chapter_id}.json")
        candidates.append(bdir / "alignment-manifest.json")
        candidates.append(bdir / "words.json")

        seen: set[str] = set()
        for cand in candidates:
            key = str(cand)
            if key in seen or not cand.is_file():
                continue
            seen.add(key)
            try:
                raw = json.loads(cand.read_text(encoding="utf-8"))
            except Exception:
                continue
            if isinstance(raw, list):
                norm = self._normalize_word_records(raw)
                if norm:
                    return norm
                continue
            if not isinstance(raw, dict):
                continue
            if self.chapter_id and isinstance(raw.get("chapters"), dict):
                ch_entry = raw["chapters"].get(self.chapter_id)
                if isinstance(ch_entry, dict) and isinstance(ch_entry.get("words"), list):
                    norm = self._normalize_word_records(ch_entry["words"])
                    if norm:
                        return norm
            if isinstance(raw.get("words"), list):
                norm = self._normalize_word_records(raw["words"])
                if norm:
                    return norm
            src_words_raw = raw.get("source_words")
            if isinstance(src_words_raw, str) and src_words_raw.strip():
                src_path = Path(src_words_raw)
                if not src_path.is_absolute():
                    src_path = cand.parent / src_path
                if src_path.is_file():
                    try:
                        src_payload = json.loads(src_path.read_text(encoding="utf-8"))
                    except Exception:
                        src_payload = None
                    if isinstance(src_payload, dict) and isinstance(src_payload.get("words"), list):
                        src_list = src_payload["words"]
                    elif isinstance(src_payload, list):
                        src_list = src_payload
                    else:
                        src_list = []
                    norm = self._normalize_word_records(src_list)
                    if norm:
                        timings = raw.get("chapter_timings")
                        if self.chapter_id and isinstance(timings, dict) and isinstance(timings.get(self.chapter_id), dict):
                            ch_meta = timings[self.chapter_id]
                            t0 = float(ch_meta.get("t0", 0.0) or 0.0)
                            dur = float(ch_meta.get("audio_duration", 0.0) or 0.0)
                            if dur > 0.0:
                                sliced = [
                                    w for w in norm
                                    if (t0 - 1e-6) <= w["start"] <= (t0 + dur + 1e-6)
                                ]
                                if sliced:
                                    return sliced
                        return norm
        return []

    def init_cues(self, asr_filename=None, word_cues=None, build_dir=None, alignment_path=None, strict=None):
        """Populate `self.cue_times` from verified ASR/alignment JSON if present,
        else provisional `word_cues` or empty silent-preview dict."""
        self._ensure_sync_state()
        fname = asr_filename if asr_filename is not None else self.asr_file
        cues = self.word_cues if word_cues is None else word_cues
        bdir = self.build_dir if build_dir is None else build_dir
        apath = self.alignment_path if alignment_path is None else alignment_path
        is_strict = self.strict_cues if strict is None else bool(strict)
        self.cue_times, self.cue_source = load_cue_times(
            fname,
            cues,
            build_dir=bdir,
            chapter_id=self.chapter_id or None,
            alignment_path=apath,
            strict=is_strict,
        )
        # Hydrate chapter crossfade & duration metadata from alignment manifest when not explicitly set
        timing_meta = load_chapter_timing_metadata(
            self.chapter_id or None,
            build_dir=bdir,
            alignment_path=apath,
        )
        if timing_meta:
            if self.audio_duration is None and timing_meta.get("audio_duration") is not None:
                self.audio_duration = float(timing_meta["audio_duration"])
            if "is_last_chapter" in timing_meta and not getattr(self, "_explicit_is_last_chapter", False):
                self.is_last_chapter = bool(timing_meta["is_last_chapter"])
            if timing_meta.get("xfade_dur") is not None:
                self.xfade_dur = float(timing_meta["xfade_dur"])
            if float(self.t0) == 0.0 and timing_meta.get("t0") is not None:
                self.t0 = float(timing_meta["t0"])
        self._active_word_timestamps = self._load_active_word_timestamps(
            asr_filename=fname,
            build_dir=bdir,
            alignment_path=apath,
        )
        if self._active_word_timestamps:
            set_active_word_timestamps(self._active_word_timestamps, clock_fn=lambda: self.now)
        self._ordered = sorted(self.cue_times.items(), key=lambda kv: kv[1])
        print(f"[cues] chapter={self.chapter_id or type(self).__name__} "
              f"source={self.cue_source} cues={len(self.cue_times)}")
        return self.cue_times, self.cue_source

    def at(self, cue_key):
        """Wait until `cue_key`'s absolute timestamp using frame-accurate `dt` alignment
        and enforcing the `<= 4.0s` max static-frame hold guard (0s drift).

        Uses `1 / config.frame_rate` so 30fps and 60fps renders stay exact and never drift.
        """
        self._ensure_sync_state()
        target = float(self.cue_times[cue_key])
        now = self.now
        dt = self.frame
        gap = target - now
        if gap >= dt:
            self._wait_with_static_hold_guard(gap)
        elif gap < -dt:
            self._late_cues.append({
                "cue": cue_key,
                "target": round(target, 4),
                "now": round(now, 4),
                "late_by": round(-gap, 4),
            })
            print(f"[cues] LATE {cue_key} by {-gap:.3f}s (fps={config.frame_rate})")

    def dur(self, cue_key, cap=None):
        """Frame-aligned span in seconds from `cue_key` to the next cue (or 1.2s fallback)."""
        self._ensure_sync_state()
        start = float(self.cue_times[cue_key])
        nxt = [t for _k, t in self._ordered if t > start]
        span = (nxt[0] - start) if nxt else 1.2
        if cap is not None:
            span = min(span, float(cap))
        dt = self.frame
        frames = max(1, round(span / dt))
        return frames * dt

    # ------------------------------------------------------------------
    # Institutional SFX timeline hooks
    # ------------------------------------------------------------------

    def cue_sound(
        self,
        preset_or_file,
        gain_db=None,
        label=None,
        at=None,
        is_global=None,
        beat_kind=None,
        cue_key=None,
    ):
        """Record a semantic SFX event (`transition`, `hero_pop`, `counter_tick`, `alert`,
        `tension_riser`, `sub_drop`, etc.) or explicit audio file with deterministic
        global/local timestamp metadata into `self._sfx_events`."""
        self._ensure_sync_state()
        t0 = float(getattr(self, "t0", 0.0) or 0.0)
        if at is None:
            local_t = round(float(self.time), 4)
            global_t = round(t0 + float(self.time), 4)
            ev_is_global = bool(t0 > 0.0) if is_global is None else bool(is_global)
            t = global_t if ev_is_global else local_t
        else:
            raw_at = float(at)
            if is_global is not None:
                ev_is_global = bool(is_global)
            else:
                ev_is_global = bool(t0 > 0.0 and raw_at >= t0 - 1e-6)
            if ev_is_global:
                global_t = round(raw_at, 4)
                local_t = round(max(0.0, raw_at - t0), 4)
                t = global_t
            else:
                local_t = round(raw_at, 4)
                global_t = round(t0 + raw_at, 4)
                t = local_t

        key = str(preset_or_file)
        if key in SFX_PRESETS:
            preset = SFX_PRESETS[key]
            preset_name = key
            sfx_path = SFX_DIR / preset["file"]
            resolved_gain = float(preset["gain_db"] if gain_db is None else gain_db)
        else:
            preset_name = label or "custom"
            p = Path(key)
            sfx_path = p if p.is_absolute() else (SFX_DIR / p)
            resolved_gain = float(0.0 if gain_db is None else gain_db)

        event = {
            "t": t,
            "local_t": local_t,
            "global_t": global_t,
            "is_global": ev_is_global,
            "timestamp_mode": "global" if ev_is_global else "local",
            "file": str(sfx_path),
            "gain_db": resolved_gain,
            "preset": preset_name,
        }
        if label is not None:
            event["label"] = str(label)
        if beat_kind is not None:
            event["beat_kind"] = str(beat_kind)
        if cue_key is not None:
            event["cue_key"] = str(cue_key)
        self._sfx_events.append(event)
        return event

    @staticmethod
    def resolve_retention_beat_preset(beat_kind: str, explicit_preset: str | None = None) -> str:
        """Resolve a retention beat kind to a WCAG-compliant `SFX_PRESETS` key."""
        if explicit_preset and str(explicit_preset) in SFX_PRESETS:
            return str(explicit_preset)
        kind = str(beat_kind or "").strip().lower()
        if kind in RETENTION_BEAT_SFX_MAP:
            return RETENTION_BEAT_SFX_MAP[kind]
        if kind in SFX_PRESETS:
            return kind
        if "drop" in kind:
            return "sub_drop"
        if "riser" in kind or "rise" in kind:
            return "tension_riser"
        if "tension" in kind or "swell" in kind:
            return "tension_swell"
        if "payoff" in kind:
            return "payoff_stinger"
        if "loop" in kind:
            return "loop_seamless_return"
        return "stinger"

    def dispatch_retention_beats(self, beats=None) -> list[dict]:
        """Honor declared `RETENTION_BEATS` metadata at runtime, emitting tension/riser/sub_drop
        SFX cues cleanly into `self._sfx_events` without duplicating events already scheduled
        by `cue_chapter_sfx()`."""
        self._ensure_sync_state()
        raw_beats = self.RETENTION_BEATS if beats is None else beats
        if not raw_beats:
            return []

        dispatched: list[dict] = []
        already_dispatched = {
            (rec.get("cue_key"), rec.get("label"))
            for rec in self._dispatched_retention_beats
        }
        pending_visual_keys = {
            spec.get("cue_key")
            for spec in getattr(self, "_pending_visual_rehooks", ())
            if isinstance(spec, dict)
        }
        for beat in raw_beats:
            explicit_preset = None
            explicit_at = None
            visual_cfg = None
            if isinstance(beat, dict):
                cue_key = str(beat.get("cue_key") or beat.get("cue") or "")
                sfx_label = str(beat.get("label") or beat.get("sfx_label") or cue_key or "retention_beat")
                beat_kind = str(beat.get("beat_kind") or beat.get("kind") or "stinger")
                explicit_preset = beat.get("preset")
                explicit_at = beat.get("at")
                visual_cfg = beat.get("visual")
            elif isinstance(beat, (tuple, list)) and len(beat) >= 3:
                cue_key = str(beat[0])
                sfx_label = str(beat[1])
                beat_kind = str(beat[2])
                if len(beat) >= 4 and beat[3] is not None:
                    if isinstance(beat[3], dict):
                        visual_cfg = dict(beat[3])
                    elif str(beat[3]) == "custom":
                        visual_cfg = "custom"
                    else:
                        explicit_preset = str(beat[3])
                if len(beat) >= 5 and beat[4] is not None:
                    visual_cfg = dict(beat[4]) if isinstance(beat[4], dict) else str(beat[4])
            else:
                continue

            if (cue_key, sfx_label) in already_dispatched:
                continue

            preset = self.resolve_retention_beat_preset(beat_kind, explicit_preset=explicit_preset)
            if explicit_at is not None:
                beat_t = float(explicit_at)
            elif cue_key and cue_key in self.cue_times:
                beat_t = float(self.cue_times[cue_key])
            else:
                beat_t = float(self.now)

            existing = next(
                (ev for ev in self._sfx_events if ev.get("label") == sfx_label),
                None,
            )
            if existing is not None:
                existing.setdefault("beat_kind", beat_kind)
                if cue_key:
                    existing.setdefault("cue_key", cue_key)
                event = existing
            else:
                event = self.cue_sound(
                    preset,
                    label=sfx_label,
                    at=beat_t,
                    beat_kind=beat_kind,
                    cue_key=cue_key or None,
                )

            if isinstance(visual_cfg, dict) and visual_cfg.get("text") and cue_key and cue_key not in pending_visual_keys:
                self._pending_visual_rehooks.append({
                    "cue_key": cue_key,
                    "t": float(event["t"]),
                    "text": str(visual_cfg["text"]),
                    "accent": visual_cfg.get("accent", "GOLD"),
                    "icon_name": visual_cfg.get("icon_name"),
                    "style": str(visual_cfg.get("style", "plate")),
                    "bottom_buff": visual_cfg.get("bottom_buff"),
                })
                pending_visual_keys.add(cue_key)

            rec = {
                "cue_key": cue_key,
                "label": sfx_label,
                "beat_kind": beat_kind,
                "preset": event.get("preset", preset),
                "t": event["t"],
                "global_t": event.get("global_t", event["t"]),
                "timestamp_mode": event.get("timestamp_mode", "local"),
                "visual": visual_cfg,
            }
            self._dispatched_retention_beats.append(rec)
            already_dispatched.add((cue_key, sfx_label))
            dispatched.append(rec)
        return dispatched

    def compensated_target_duration(self) -> float | None:
        """Target rendered chapter duration compensated for inter-chapter xfade overlap."""
        if self.audio_duration is None:
            return None
        return compensate_crossfade_duration(
            self.audio_duration,
            is_last_chapter=bool(self.is_last_chapter),
            xfade_dur=self.xfade_dur,
        )

    def pad_to_audio_duration(self) -> float:
        """Pad the chapter tail (frame-aligned) to match `compensated_target_duration()`
        while respecting the <= 4.0s static-frame hold guard."""
        target_dur = self.compensated_target_duration()
        if target_dur is None:
            return 0.0
        dt = self.frame
        rem = target_dur - float(self.time)
        if rem >= dt:
            padded = round(rem / dt) * dt
            return self._wait_with_static_hold_guard(padded)
        return 0.0

    def export_sfx_timeline(self, out_path=None):
        """Export recorded `self._sfx_events`, `layout_issues`, and `late_cues`
        to a `finalize.py` / `audio_master.py` compatible JSON file."""
        self._ensure_sync_state()
        if out_path is None:
            if self.sfx_timeline_path is not None:
                out_path = Path(self.sfx_timeline_path)
            else:
                tag = self.chapter_id or type(self).__name__.lower()
                target_dir = Path(self.build_dir) if getattr(self, "build_dir", None) is not None else BUILD_DIR
                out_path = target_dir / f"sfx-{tag}.timeline.json"
        else:
            out_path = Path(out_path)

        t0 = round(float(getattr(self, "t0", 0.0) or 0.0), 4)
        chapter_global = bool(t0 > 0.0) or (
            bool(self._sfx_events) and all(bool(ev.get("is_global")) for ev in self._sfx_events)
        )
        timestamp_mode = "global" if chapter_global else "local"
        sounds: list[dict] = []
        for raw_ev in self._sfx_events:
            ev = dict(raw_ev)
            ev_local = ev.get("local_t")
            ev_global = ev.get("global_t")
            if ev_local is None and ev_global is not None:
                ev_local = round(max(0.0, float(ev_global) - t0), 4)
            elif ev_local is None:
                raw_t = float(ev.get("t", 0.0))
                if bool(ev.get("is_global")) and t0 > 0.0:
                    ev_local = round(max(0.0, raw_t - t0), 4)
                else:
                    ev_local = round(max(0.0, raw_t), 4)
            else:
                ev_local = round(max(0.0, float(ev_local)), 4)

            if ev_global is None:
                ev_global = round(t0 + ev_local, 4)
            else:
                ev_global = round(float(ev_global), 4)

            ev["local_t"] = ev_local
            ev["global_t"] = ev_global
            ev["is_global"] = chapter_global
            ev["timestamp_mode"] = timestamp_mode
            ev["t"] = ev_global if chapter_global else ev_local
            sounds.append(ev)

        sounds.sort(key=lambda ev: (ev["t"], ev["local_t"]))
        payload = {
            "t0": t0,
            "timestamp_mode": timestamp_mode,
            "global_timestamps": chapter_global,
            "sounds": sounds,
            "retention_beats": list(getattr(self, "_dispatched_retention_beats", ())),
            "layout_issues": list(self._layout_violations),
            "late_cues": list(self._late_cues),
        }
        _atomic_write_text(out_path, json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return payload, out_path

    # ------------------------------------------------------------------
    # 3D camera focus pushes & fixed-in-frame HUD protection
    # ------------------------------------------------------------------

    def _is_atomic_3d(self, mob) -> bool:
        """Return True if `mob` is an indivisible 3D boundary (`_is_3d` or a 3D primitive)."""
        return bool(getattr(mob, "_is_3d", False) or isinstance(mob, THREE_D_PRIMITIVE_TYPES))

    def _is_world_3d_boundary(self, mob) -> bool:
        """Return True if `mob` is an indivisible 3D or world-space 3D boundary."""
        return is_world_3d_mob(mob, three_d_types=THREE_D_PRIMITIVE_TYPES, recursive=False)

    def _contains_world_3d(self, mob) -> bool:
        """Return True if `mob` or any descendant is true-3D geometry or flagged `_world_3d`."""
        return is_world_3d_mob(mob, three_d_types=THREE_D_PRIMITIVE_TYPES, recursive=True)

    def _filter_pure_2d_hud_targets(self, *mobs, exclude=None) -> list:
        """Partition `mobs` into highest pure-2D roots, strictly excluding 3D and `_world_3d` geometry."""
        return filter_pure_2d_hud_targets(*mobs, three_d_types=THREE_D_PRIMITIVE_TYPES, exclude=exclude)

    def register_fixed_hud(self, *mobs):
        """Register pure-2D HUD overlays and the persistent top-left logo so they stay
        locked in frame during 3D camera focus pushes / orbital framing.

        Enforces the 3D-exclusion invariant: if a caller passes a mixed 3D/2D or true-3D
        mobject, only its pure-2D descendants are locked and 3D geometry is never passed
        to `add_fixed_in_frame_mobjects()`.
        """
        self._ensure_sync_state()
        candidates = []
        logo = getattr(self, "_logo_mob", None)
        if logo is not None:
            candidates.append(logo)
        candidates.extend(m for m in mobs if m is not None)
        to_lock = self._filter_pure_2d_hud_targets(*candidates)

        existing_ids = {id(m) for m in self._fixed_hud_mobjects}
        for m in to_lock:
            if id(m) not in existing_ids:
                self._fixed_hud_mobjects.append(m)
                existing_ids.add(id(m))

        if to_lock and hasattr(self, "add_fixed_in_frame_mobjects"):
            self.add_fixed_in_frame_mobjects(*to_lock)
        return list(self._fixed_hud_mobjects)

    def _contains_3d_geometry(self, mob) -> bool:
        """Return True if `mob` or any descendant is true-3D geometry (`_is_3d` or 3D primitives)."""
        if self._is_atomic_3d(mob):
            return True
        for child in getattr(mob, "submobjects", ()):
            if self._contains_3d_geometry(child):
                return True
        return False

    def _is_2d_plate_or_hud(self, mob, exclude=None) -> bool:
        """Return True for every non-excluded mobject containing no 3D geometry and no `_world_3d` flag."""
        if mob is None or (exclude is not None and mob is exclude):
            return False
        if self._contains_world_3d(mob):
            return False
        return True

    def _collect_mixed_2d_hud(self, mob, exclude=None, out: list | None = None) -> list:
        """Recursively partition mixed 3D/2D containers into highest pure-2D HUD roots,
        stopping at indivisible 3D or `_world_3d` boundaries."""
        result = [] if out is None else out
        if mob is None or (exclude is not None and mob is exclude):
            return result
        if self._is_world_3d_boundary(mob):
            return result
        if self._is_2d_plate_or_hud(mob, exclude=exclude):
            result.append(mob)
            return result
        for child in getattr(mob, "submobjects", ()):
            self._collect_mixed_2d_hud(child, exclude=exclude, out=result)
        return result

    def auto_protect_2d_hud_and_plates(self, exclude=None) -> list:
        """Automatically partition active scene mobjects and register all pure-2D
        overlays, background plates, persistent logo, and 2D vector art (including
        pure-2D subtrees inside mixed 3D/2D groups) via `register_fixed_hud` so they
        stay flat during 3D camera moves while every 3D / `_world_3d` object remains free."""
        self._ensure_sync_state()
        protected = []
        for mob in list(getattr(self, "mobjects", ())):
            if self._is_2d_plate_or_hud(mob, exclude=exclude):
                protected.append(mob)
            elif self._contains_world_3d(mob):
                self._collect_mixed_2d_hud(mob, exclude=exclude, out=protected)
        return self.register_fixed_hud(*protected)

    def _remaining_cue_budget(self, *, next_shot_end: float | None = None) -> float | None:
        """Return remaining seconds before the active shot's `next_shot_end` boundary
        (or next narration cue / chapter end) so `camera_focus_push` never steals time
        from the next shot or adds unbudgeted runtime."""
        now = float(self.now)
        dt = self.frame
        candidates: list[float] = []
        if next_shot_end is not None:
            candidates.append(max(0.0, float(next_shot_end) - now))
        else:
            for _k, t in getattr(self, "_ordered", ()):
                if float(t) > now + 1e-6:
                    candidates.append(float(t) - now)
                    break
        target_dur = self.compensated_target_duration()
        if target_dur is not None:
            rem_chapter = (float(self.t0) + float(target_dur)) - now
            candidates.append(max(0.0, rem_chapter))
        if not candidates:
            # If cues exist and we've already reached or passed the final cue, 0.0 budget left
            if getattr(self, "_ordered", None):
                last_t = float(self._ordered[-1][1])
                if now >= last_t - dt:
                    return 0.0
            return None
        return max(0.0, min(candidates))

    def _resolve_camera_budget(
        self,
        requested_rt: float,
        requested_restore_rt: float,
        restore: bool,
        available_budget: float | None,
    ) -> tuple[float, float, bool, bool]:
        """Clamp camera push/restore durations to whole frames within `available_budget`."""
        dt = self.frame
        rt = max(dt, float(requested_rt))
        do_restore = bool(restore)
        restore_rt = max(dt, float(requested_restore_rt)) if do_restore else 0.0
        budget_clamped = False
        if available_budget is None:
            return rt, restore_rt, do_restore, budget_clamped

        budget_frames = int(math.floor((max(0.0, float(available_budget)) + 1e-9) / dt))
        max_allowed = budget_frames * dt
        requested_total = rt + restore_rt
        if max_allowed < dt:
            return 0.0, 0.0, False, True
        if do_restore and budget_frames < 2:
            return 0.0, 0.0, False, True
        if requested_total > max_allowed + 1e-9:
            budget_clamped = True
            if do_restore:
                ratio = rt / max(requested_total, 1e-9)
                push_frames = max(1, min(budget_frames - 1, int(math.floor(budget_frames * ratio))))
                rest_frames = max(1, budget_frames - push_frames)
                if push_frames + rest_frames > budget_frames:
                    push_frames = max(1, budget_frames - rest_frames)
                return push_frames * dt, rest_frames * dt, True, True
            return max_allowed, 0.0, False, True
        return rt, restore_rt, do_restore, budget_clamped

    def _collect_logo_ids(self) -> set[int]:
        """Return object IDs for `_logo_mob` and any `_is_brand_logo` mobjects (and descendants)."""
        logo_ids: set[int] = set()
        logo = getattr(self, "_logo_mob", None)
        if logo is not None:
            logo_ids.add(id(logo))
            if hasattr(logo, "get_family"):
                for m in logo.get_family():
                    logo_ids.add(id(m))
        for mob in list(getattr(self, "mobjects", ())):
            if getattr(mob, "_is_brand_logo", False) or getattr(mob, "z_index", 0) >= 1000:
                logo_ids.add(id(mob))
                if hasattr(mob, "get_family"):
                    for m in mob.get_family():
                        logo_ids.add(id(m))
        return logo_ids

    def _is_bg_plate_mobject(self, mob, *, plate_mob=None) -> bool:
        """Return True if `mob` is a 2D full-bleed background plate layer."""
        if mob is None:
            return False
        if plate_mob is not None and mob is plate_mob:
            return True
        if mob is getattr(self, "_active_plate", None):
            return True
        if getattr(mob, "_is_2d_plate", False) or getattr(mob, "z_index", 0) < 0:
            return True
        if not _is_text_mobject(mob) and getattr(mob, "z_index", 0) <= 0:
            try:
                if float(mob.width) >= 12.5 and float(mob.height) >= 7.0:
                    return True
            except Exception:
                pass
        return False

    def _classify_camera_push_layers(
        self,
        *,
        plate_mob=None,
        fg_mobs=None,
        target=None,
    ) -> tuple[bool, list, list]:
        """Classify active non-logo scene mobjects into `(is_3d_scene, bg_mobs, fg_list)`.

        Uses `_contains_3d_geometry` across active non-logo, non-plate mobjects to dispatch
        3D shots to `move_camera` and 2D-only shots to synchronized 2D parallax motion.
        """
        logo_ids = self._collect_logo_ids()
        bg_mobs: list = []
        bg_ids: set[int] = set()

        def _add_bg(m) -> None:
            if m is None or id(m) in logo_ids or id(m) in bg_ids:
                return
            bg_mobs.append(m)
            bg_ids.add(id(m))
            if hasattr(m, "get_family"):
                for child in m.get_family():
                    bg_ids.add(id(child))

        if plate_mob is not None:
            _add_bg(plate_mob)

        scene_mobs = list(getattr(self, "mobjects", ()))
        for mob in scene_mobs:
            if id(mob) in logo_ids or id(mob) in bg_ids:
                continue
            if self._is_bg_plate_mobject(mob, plate_mob=plate_mob):
                _add_bg(mob)

        fg_candidates: list = []
        seen_fg: set[int] = set()
        fixed_hud_ids: set[int] = set()
        for hud_mob in getattr(self, "_fixed_hud_mobjects", ()):
            if hud_mob is None:
                continue
            fixed_hud_ids.add(id(hud_mob))
            if hasattr(hud_mob, "get_family"):
                for child in hud_mob.get_family():
                    fixed_hud_ids.add(id(child))

        def _is_fixed_hud_or_headline(m) -> bool:
            if id(m) in fixed_hud_ids:
                return True
            if getattr(m, "_is_headline", False) or getattr(m, "_is_fixed_hud", False):
                return True
            return False

        def _add_fg(m) -> None:
            if m is None or id(m) in logo_ids or id(m) in bg_ids or id(m) in seen_fg:
                return
            seen_fg.add(id(m))
            fg_candidates.append(m)

        for mob in scene_mobs:
            _add_fg(mob)
        if fg_mobs is not None:
            for mob in fg_mobs:
                _add_fg(mob)
        if target is not None:
            _add_fg(target)

        # Deduplicate descendants so no child mobject is scaled twice during 2D parallax
        descendant_ids: set[int] = set()
        for mob in fg_candidates:
            if hasattr(mob, "get_family"):
                for child in mob.get_family():
                    if child is not mob:
                        descendant_ids.add(id(child))
        all_fg_roots = [m for m in fg_candidates if id(m) not in descendant_ids]

        is_3d_scene = any(self._contains_3d_geometry(m) for m in all_fg_roots)
        if not is_3d_scene and target is not None and id(target) not in logo_ids:
            is_3d_scene = self._contains_3d_geometry(target)
        # Exclude fixed HUD / top headlines from 2D parallax scaling so headlines stay anchored at SAFE_Y
        fg_list = all_fg_roots if is_3d_scene else [m for m in all_fg_roots if not _is_fixed_hud_or_headline(m)]
        return is_3d_scene, bg_mobs, fg_list

    def _compute_2d_parallax_transform(
        self,
        clamped: dict,
        bg_mobs: list,
        fg_mobs: list,
    ) -> dict:
        """Compute distinct-depth 2D parallax scale/shift parameters clamped dynamically
        against `SMPTE_SAFE_BOUNDS` (10% safe margins) and top-left logo clearance."""
        zoom_req = float(clamped.get("zoom", 1.06))
        dz = zoom_req - 1.0
        if abs(dz) < 1e-4 and (clamped.get("phi_deg") or clamped.get("theta_deg") or clamped.get("frame_center")):
            dz = 0.05

        # Distinct depth ratios: background plate pushes stronger than foreground content
        bg_scale = max(1.0, 1.0 + (dz if dz >= 0.0 else abs(dz) * 0.5))
        fg_scale_req = 1.0 + dz * 0.55

        frame_center = clamped.get("frame_center")
        if frame_center is not None:
            base_dx = -float(frame_center[0]) * 0.35
            base_dy = -float(frame_center[1]) * 0.35
        else:
            theta_deg = float(clamped.get("theta_deg") or 0.0)
            phi_deg = float(clamped.get("phi_deg") or 0.0)
            base_dx = max(-0.18, min(0.18, (theta_deg / 25.0) * 0.14))
            base_dy = max(-0.10, min(0.10, (phi_deg / 30.0) * 0.06))

        # Keep full-bleed background plate edges covered after shift
        max_bg_dx = max(0.0, (bg_scale - 1.0) * 5.0)
        max_bg_dy = max(0.0, (bg_scale - 1.0) * 3.0)
        bg_dx = max(-max_bg_dx, min(max_bg_dx, base_dx))
        bg_dy = max(-max_bg_dy, min(max_bg_dy, base_dy))

        fg_dx_req = base_dx * 0.45
        fg_dy_req = base_dy * 0.45

        bounds = getattr(self, "lint_bounds", SMPTE_SAFE_BOUNDS) or SMPTE_SAFE_BOUNDS
        min_x, max_x, min_y, max_y = (float(bounds[0]), float(bounds[1]), float(bounds[2]), float(bounds[3]))
        eps = 0.02

        boxes: list[tuple[float, float, float, float]] = []
        for mob in fg_mobs:
            try:
                w = float(mob.width)
                h = float(mob.height)
                if w <= 1e-4 and h <= 1e-4:
                    continue
                op = getattr(mob, "get_fill_opacity", None)
                st_op = getattr(mob, "get_stroke_opacity", None)
                if callable(op) and callable(st_op):
                    if float(op()) <= 0.01 and float(st_op()) <= 0.01 and not getattr(mob, "submobjects", None):
                        continue
                boxes.append((
                    float(mob.get_left()[0]),
                    float(mob.get_right()[0]),
                    float(mob.get_bottom()[1]),
                    float(mob.get_top()[1]),
                ))
            except Exception:
                continue

        if not boxes:
            return {
                "bg_scale": bg_scale,
                "bg_shift": np.array([bg_dx, bg_dy, 0.0]),
                "fg_scale": 1.0,
                "fg_shift": np.array([0.0, 0.0, 0.0]),
                "fg_pivot": np.array([0.0, 0.0, 0.0]),
                "smpte_clamped": False,
            }

        fg_l = min(b[0] for b in boxes)
        fg_r = max(b[1] for b in boxes)
        fg_b = min(b[2] for b in boxes)
        fg_t = max(b[3] for b in boxes)
        cx = 0.5 * (fg_l + fg_r)
        cy = 0.5 * (fg_b + fg_t)
        hx_l = max(0.0, cx - fg_l)
        hx_r = max(0.0, fg_r - cx)
        hy_b = max(0.0, cy - fg_b)
        hy_t = max(0.0, fg_t - cy)

        smpte_clamped = False
        if fg_scale_req > 1.0:
            s_max = fg_scale_req
            room_l = max(0.0, cx - (min_x + eps))
            room_r = max(0.0, (max_x - eps) - cx)
            room_b = max(0.0, cy - (min_y + eps))
            room_t = max(0.0, (max_y - eps) - cy)
            for h_ext, room in ((hx_l, room_l), (hx_r, room_r), (hy_b, room_b), (hy_t, room_t)):
                if h_ext > 1e-6:
                    s_max = min(s_max, room / h_ext)
            fg_scale = max(1.0, min(fg_scale_req, s_max))
            if fg_scale < fg_scale_req - 1e-4:
                smpte_clamped = True
        else:
            fg_scale = fg_scale_req

        sl = cx - fg_scale * hx_l
        sr = cx + fg_scale * hx_r
        sb = cy - fg_scale * hy_b
        st = cy + fg_scale * hy_t

        lo_x = min(0.0, (min_x + eps) - sl)
        hi_x = max(0.0, (max_x - eps) - sr)
        lo_y = min(0.0, (min_y + eps) - sb)
        hi_y = max(0.0, (max_y - eps) - st)
        fg_dx = max(lo_x, min(hi_x, fg_dx_req))
        fg_dy = max(lo_y, min(hi_y, fg_dy_req))
        if abs(fg_dx - fg_dx_req) > 1e-4 or abs(fg_dy - fg_dy_req) > 1e-4:
            smpte_clamped = True

        # Ensure scaled/shifted foreground mobjects do not intrude into top-left logo clearance box
        logo_max_x = LOGO_CLEARANCE_MAX_X_16_9 + eps
        logo_min_y = LOGO_CLEARANCE_MIN_Y_16_9 - eps
        for bl, _br, _bb, bt in boxes:
            already_in_logo = (bl < logo_max_x) and (bt > logo_min_y)
            if already_in_logo:
                continue
            nl = cx + fg_scale * (bl - cx) + fg_dx
            nt = cy + fg_scale * (bt - cy) + fg_dy
            if nl < logo_max_x and nt > logo_min_y:
                fg_dx = max(0.0, fg_dx)
                fg_dy = min(0.0, fg_dy)
                nl2 = cx + fg_scale * (bl - cx) + fg_dx
                nt2 = cy + fg_scale * (bt - cy) + fg_dy
                if nl2 < logo_max_x and nt2 > logo_min_y:
                    fg_scale = 1.0
                smpte_clamped = True

        return {
            "bg_scale": bg_scale,
            "bg_shift": np.array([bg_dx, bg_dy, 0.0]),
            "fg_scale": fg_scale,
            "fg_shift": np.array([fg_dx, fg_dy, 0.0]),
            "fg_pivot": np.array([cx, cy, 0.0]),
            "smpte_clamped": smpte_clamped,
        }

    def _execute_camera_push(
        self,
        clamped: dict,
        *,
        target,
        rt: float,
        restore_rt: float,
        restore: bool,
        do_restore: bool,
        plate_mob=None,
        fg_mobs=None,
    ) -> tuple[str, float, dict]:
        """Dispatch the camera push cleanly to 3D `move_camera` or synchronized 2D parallax."""
        dt = self.frame
        if rt < dt:
            return "budget_skipped", 0.0, {}

        is_3d_scene, bg_mobs, fg_list = self._classify_camera_push_layers(
            plate_mob=plate_mob,
            fg_mobs=fg_mobs,
            target=target,
        )

        elapsed_s = 0.0
        if is_3d_scene and hasattr(self, "move_camera"):
            self.auto_protect_2d_hud_and_plates(
                exclude=target if (target is not None and self._contains_3d_geometry(target)) else None
            )
            cam = getattr(self, "camera", None)
            prev_phi = getattr(cam, "get_phi", lambda: 0.0)() if cam is not None else 0.0
            prev_theta = getattr(cam, "get_theta", lambda: -math.pi / 2.0)() if cam is not None else -math.pi / 2.0
            prev_zoom = getattr(cam, "get_zoom", lambda: 1.0)() if cam is not None else 1.0
            prev_center = (
                list(cam.get_frame_center())
                if (cam is not None and hasattr(cam, "get_frame_center"))
                else [0.0, 0.0, 0.0]
            )
            cam_kw = {"zoom": clamped["zoom"], "run_time": rt, "rate_func": EASE.standard}
            if clamped["phi_deg"] is not None:
                cam_kw["phi"] = math.radians(clamped["phi_deg"])
            if clamped["theta_deg"] is not None:
                cam_kw["theta"] = prev_theta + math.radians(clamped["theta_deg"])
            if clamped["frame_center"] is not None:
                cam_kw["frame_center"] = clamped["frame_center"]
            self.move_camera(**cam_kw)
            elapsed_s += rt
            if do_restore and restore_rt >= dt:
                restore_kw = {
                    "zoom": prev_zoom,
                    "frame_center": prev_center,
                    "run_time": restore_rt,
                    "rate_func": EASE.exit,
                }
                if clamped["phi_deg"] is not None:
                    restore_kw["phi"] = prev_phi
                if clamped["theta_deg"] is not None:
                    restore_kw["theta"] = prev_theta
                self.move_camera(**restore_kw)
                elapsed_s += restore_rt
            return "three_d_camera", elapsed_s, {
                "bg_scale": 1.0,
                "fg_scale": 1.0,
                "bg_count": len(bg_mobs),
                "fg_count": len(fg_list),
                "smpte_clamped": False,
            }

        # 2D-only shot: synchronized 2D parallax push (background plate + non-logo foreground)
        if not bg_mobs and not fg_list:
            return "noop", 0.0, {"bg_count": 0, "fg_count": 0, "smpte_clamped": False}

        px = self._compute_2d_parallax_transform(clamped, bg_mobs, fg_list)
        bg_scale = float(px["bg_scale"])
        bg_shift = px["bg_shift"]
        fg_scale = float(px["fg_scale"])
        fg_shift = px["fg_shift"]
        fg_pivot = px["fg_pivot"]
        origin = np.array([0.0, 0.0, 0.0])

        push_anims = []
        restore_anims = []
        bg_active = (abs(bg_scale - 1.0) > 1e-4) or (float(np.linalg.norm(bg_shift)) > 1e-4)
        fg_active = (abs(fg_scale - 1.0) > 1e-4) or (float(np.linalg.norm(fg_shift)) > 1e-4)

        if bg_active:
            for bg in bg_mobs:
                push_anims.append(bg.animate.scale(bg_scale, about_point=origin).shift(bg_shift))
                restore_anims.append(bg.animate.shift(-bg_shift).scale(1.0 / bg_scale, about_point=origin))
        if fg_active:
            for fg in fg_list:
                push_anims.append(fg.animate.scale(fg_scale, about_point=fg_pivot).shift(fg_shift))
                restore_anims.append(fg.animate.shift(-fg_shift).scale(1.0 / fg_scale, about_point=fg_pivot))

        if not push_anims:
            return "noop", 0.0, {
                "bg_scale": round(bg_scale, 4),
                "fg_scale": round(fg_scale, 4),
                "bg_count": len(bg_mobs),
                "fg_count": len(fg_list),
                "smpte_clamped": bool(px["smpte_clamped"]),
            }

        ctrl = getattr(self, "_shot_motion_controller", None)
        suspender = getattr(ctrl, "suspended_targets", None)
        ctx = suspender(list(fg_list) + list(bg_mobs)) if callable(suspender) else nullcontext()
        with ctx:
            self.play(*push_anims, run_time=rt, rate_func=EASE.standard)
            elapsed_s += rt
            if do_restore and restore_rt >= dt and restore_anims:
                self.play(*restore_anims, run_time=restore_rt, rate_func=EASE.exit)
                elapsed_s += restore_rt

        return "2d_parallax_push", elapsed_s, {
            "bg_scale": round(bg_scale, 4),
            "fg_scale": round(fg_scale, 4),
            "bg_count": len(bg_mobs),
            "fg_count": len(fg_list),
            "smpte_clamped": bool(px["smpte_clamped"]),
        }

    def camera_focus_push(
        self,
        target=None,
        zoom: float = 1.08,
        phi_deg: float | None = None,
        theta_deg: float | None = None,
        frame_center=None,
        run_time: float = 0.75,
        restore: bool = False,
        label: str | None = None,
        respect_cue_budget: bool = True,
        max_budget: float | None = None,
        next_shot_end: float | None = None,
        plate_mob=None,
        fg_mobs=None,
    ) -> dict:
        """Apply a smooth, clamped, strictly time-budgeted 2D or 3D camera focus push.

        - Classifies active non-logo scene mobjects via `_contains_3d_geometry`:
          - 3D shots: protects 2D plates, images, Arabic HUD text, and `_logo_mob` via
            `auto_protect_2d_hud_and_plates` before running clamped `move_camera` push/restore.
          - 2D-only shots: skips `move_camera` and runs a synchronized 2D parallax push on
            background plate(s) and non-logo foreground content at distinct depth ratios,
            dynamically clamped against `SMPTE_SAFE_BOUNDS` (10% safe margins), keeping
            `_logo_mob` stationary, and smoothly restoring both layers to `1.0x`.
        - Strictly respects the shot's `next_shot_end` boundary (`_remaining_cue_budget`
          or `max_budget`) so pushes never steal cue time from the next shot.
        """
        self._ensure_sync_state()

        if frame_center is None and target is not None and hasattr(target, "get_center"):
            c = target.get_center()
            frame_center = [float(c[0]) * 0.25, float(c[1]) * 0.25, 0.0]

        clamped = clamp_camera_focus(
            phi_deg=phi_deg,
            theta_deg=theta_deg,
            zoom=zoom,
            frame_center=frame_center,
        )
        dt = self.frame
        requested_rt = max(dt, float(run_time))
        requested_restore_rt = max(dt, requested_rt * 0.75) if restore else 0.0

        available_budget = (
            max(0.0, float(max_budget))
            if max_budget is not None
            else (self._remaining_cue_budget(next_shot_end=next_shot_end) if respect_cue_budget else None)
        )
        rt, restore_rt, do_restore, budget_clamped = self._resolve_camera_budget(
            requested_rt, requested_restore_rt, restore, available_budget
        )
        mode, elapsed_s, meta = self._execute_camera_push(
            clamped,
            target=target,
            rt=rt,
            restore_rt=restore_rt,
            restore=restore,
            do_restore=do_restore,
            plate_mob=plate_mob,
            fg_mobs=fg_mobs,
        )

        record = {
            "time": round(self.now, 3),
            "mode": mode,
            "label": label or "",
            "phi_deg": clamped["phi_deg"],
            "theta_deg": clamped["theta_deg"],
            "zoom": clamped["zoom"],
            "frame_center": clamped["frame_center"],
            "fixed_hud_count": len(self._fixed_hud_mobjects),
            "budget_s": None if available_budget is None else round(available_budget, 4),
            "elapsed_s": round(elapsed_s, 4),
            "budget_clamped": budget_clamped,
            **meta,
        }
        self._camera_focus_history.append(record)
        return record

    def _is_fixed_hud(self, mob) -> bool:
        logo = getattr(self, "_logo_mob", None)
        if logo is not None and mob is logo:
            return True
        return any(mob is h for h in getattr(self, "_fixed_hud_mobjects", ()))

    # ------------------------------------------------------------------
    # Shared chapter runner
    # ------------------------------------------------------------------

    def _sweep_leaked_mobjects(self, preserve_prev_group=True):
        """Remove stray mobjects from `self.mobjects` while keeping `_logo_mob`
        and (optionally) `_prev_shot_group` required for direct crossfades."""
        keep_ids = set()
        logo = getattr(self, "_logo_mob", None)
        if logo is not None:
            keep_ids.add(id(logo))
            for m in logo.get_family():
                keep_ids.add(id(m))

        prev = getattr(self, "_prev_shot_group", None)
        if preserve_prev_group and prev is not None:
            keep_ids.add(id(prev))
            for m in prev.get_family():
                keep_ids.add(id(m))

        removed = []
        for mob in list(self.mobjects):
            if id(mob) not in keep_ids:
                self.remove(mob)
                removed.append(mob)

        # Prune stale fixed-in-frame HUD entries so removed 2D frames are never leaked or locked
        if getattr(self, "_fixed_hud_mobjects", None):
            active_ids = {id(m) for m in self.mobjects}
            stale = [m for m in self._fixed_hud_mobjects if id(m) not in keep_ids and id(m) not in active_ids]
            if stale:
                stale_ids = {id(m) for m in stale}
                self._fixed_hud_mobjects = [m for m in self._fixed_hud_mobjects if id(m) not in stale_ids]
                if hasattr(self, "remove_fixed_in_frame_mobjects"):
                    try:
                        self.remove_fixed_in_frame_mobjects(*stale)
                    except Exception:
                        pass

    def run_chapter_shots(self, shot_classes):
        """Execute `shot_classes` cleanly in sequence, trigger `cue_sound("transition")`
        between shots, apply time-budgeted 3D camera focus pushes, run construct-time
        layout lint, activate word timestamps for `WriteRTL`, and prevent mobject leaks."""
        self._ensure_sync_state()
        self.dispatch_retention_beats()
        shots = tuple(shot_classes)
        focus_map = getattr(self, "CAMERA_FOCUS_PUSHES", None) or {}
        with active_word_timestamps(
            getattr(self, "_active_word_timestamps", None) or None,
            clock_fn=lambda: self.now,
        ):
            for idx, cls in enumerate(shots):
                prev_before = getattr(self, "_prev_shot_group", None)
                if idx > 0:
                    self.cue_sound(
                        "transition",
                        label=f"{shots[idx - 1].__name__}->{cls.__name__}",
                    )
                    self._sweep_leaked_mobjects(preserve_prev_group=True)

                had_build = hasattr(self, "build")
                old_build = getattr(self, "build", None) if had_build else None
                prev_shot_name = getattr(self, "_current_shot_name", None)
                prev_focus_push = getattr(self, "_active_shot_focus_push", None)
                prev_fired_extra = getattr(self, "_fired_extra_focus_cues", None)
                self._current_shot_name = cls.__name__
                push_spec = focus_map.get(cls.__name__)
                self._active_shot_focus_push = (
                    {**push_spec, "label": push_spec.get("label") or cls.__name__}
                    if push_spec
                    else None
                )
                self._fired_extra_focus_cues = set()
                if hasattr(cls, "build") and callable(getattr(cls, "build")):
                    self.build = lambda _cls=cls: _cls.build(self)
                try:
                    cls.construct(self)
                finally:
                    self._current_shot_name = prev_shot_name
                    self._active_shot_focus_push = prev_focus_push
                    self._fired_extra_focus_cues = (
                        prev_fired_extra if prev_fired_extra is not None else set()
                    )
                    if had_build:
                        self.build = old_build
                    elif hasattr(self, "build"):
                        delattr(self, "build")

                # If the new shot did not consume the prior shot's crossfade group, clean it up
                if prev_before is not None and getattr(self, "_prev_shot_group", None) is prev_before:
                    logo = getattr(self, "_logo_mob", None)
                    self._clear_fg_motion(prev_before)
                    for m in prev_before.get_family():
                        if m is not logo and not getattr(m, "_is_brand_logo", False):
                            self.remove(m)
                    self._prev_shot_group = None

                if self.lint_enabled:
                    self.lint_frame()

    def _clear_fg_motion(self, *extra_mobs) -> None:
        """Clear tracked foreground motion updaters on this scene, preserving `_is_brand_logo`."""
        clear_scene_fg_motion(self, *extra_mobs)

    def construct(self):
        """Default chapter driver: load cues and run `self.SHOTS` in sequence."""
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.run_chapter_shots(self.SHOTS)

        if self.audio_duration is not None:
            self.pad_to_audio_duration()
        self._clear_fg_motion(getattr(self, "_prev_shot_group", None))

    def tear_down(self):
        self._clear_fg_motion(getattr(self, "_prev_shot_group", None))
        super().tear_down()
        has_telemetry = bool(
            getattr(self, "_sfx_events", None)
            or getattr(self, "_layout_violations", None)
            or getattr(self, "_late_cues", None)
            or self.sfx_timeline_path
        )
        if (self.export_sfx_on_teardown or self.sfx_timeline_path) and has_telemetry:
            self.export_sfx_timeline()


class ShotScene(FrameLinter, ThreeDScene):
    """Lean 3D base class for standalone shot scenes with construct-time layout lint.

    Inherits `FrameLinter` directly and runs `lint_frame()` on teardown after
    `construct()` finishes so standalone shot renders enforce the same SMPTE,
    typography, contrast, logo, and overlap gates as `SyncedChapterScene`.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._layout_violations: list[dict] = []

    @property
    def now(self) -> float:
        return float(getattr(self, "time", 0.0))

    def _ensure_sync_state(self):
        if not hasattr(self, "_layout_violations"):
            self._layout_violations = []
        if not hasattr(self, "_current_shot_name"):
            self._current_shot_name = type(self).__name__

    def tear_down(self):
        super().tear_down()
        if self.lint_enabled and self.mobjects:
            self.lint_frame(check_ui_contrast=True)


__all__ = [
    "ALIGNMENT_ENV_VAR",
    "APCA_BODY_MIN_LC",
    "APCA_LARGE_MIN_LC",
    "CAMERA_FOCUS_BOUNDS",
    "CANONICAL_FONT",
    "CAPTION_ZONE_Y_16_9",
    "DEFAULT_CHAPTER_XFADE_SEC",
    "LARGE_TEXT_FONT_SIZE",
    "MAX_STATIC_HOLD_SEC",
    "MIN_FONT_SIZE_LANDSCAPE",
    "MIN_TEXT_VISUAL_HEIGHT",
    "MIN_TEXT_CLEARANCE",
    "MIN_TEXT_OPACITY",
    "RETENTION_BEAT_SFX_MAP",
    "SMPTE_SAFE_BOUNDS",
    "STRUCTURAL_VIOLATION_KINDS",
    "SFX_MAX_GAIN_DB",
    "SFX_PRESETS",
    "SFX_DIR",
    "LayoutLintError",
    "clamp_camera_focus",
    "compensate_crossfade_duration",
    "effective_font_size_for_mobject",
    "load_chapter_timing_metadata",
    "load_cue_times",
    "FrameLinter",
    "ShotScene",
    "SyncedChapterScene",
    "WordCuedScene",
]
