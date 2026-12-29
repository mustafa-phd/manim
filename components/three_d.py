"""Institutional-grade true-3D Manim CE 0.22 component primitives.

Provides active 3D visual primitives (`_apply_tilt`, `_apply_level_tilt`,
`frame_3d_safe`, `_extruded_arc_3d`, `radial_gauge_3d`) aligned with:
- `components.tokens` institutional palette & WCAG 2.2 AA + APCA contrast (`ensure_contrast`)
- Strict `Noto Kufi Arabic` typography (`>= 38pt` floor via `MIN_FONT_SIZE`)
- BiDi-immune percentage readouts (`pct_num()`)
- Flat, un-tilted 2D Arabic titles/subtitles & clean 0% empty tracks
- 80% EBU R95 / SMPTE ST 2046-1 title-safe framing (`SAFE_X`, `SAFE_Y`)

All builders work natively inside `ThreeDScene` (default `tilt_deg=None`) and
also accept `tilt_deg=(rx_deg, ry_deg)` for perspective rendering in a 2D `Scene`.
"""
import math

import numpy as np
from manim import DOWN, OUT, X_AXIS, Y_AXIS, Cylinder, Prism, Surface, VGroup

from components.badges import _dark_ui_opacity, big, pct_num
from components.layout import (
    MIN_FONT_SIZE,
    SAFE_X,
    SAFE_Y,
    _text_descendants,
    fit as _fit_mob,
    mark_lint_ignore,
)
from components.tokens import (
    C,
    WCAG_AA_LARGE,
    apca_contrast_ok,
    contrast_ratio,
    enforce_typography_hierarchy,
    ensure_contrast,
    hex_to_rgb,
    rgb_to_hex,
    ui_color as _ui_color,
)


def _apply_tilt(mob, tilt_deg):
    """Optionally apply (rx_deg, ry_deg) 3D perspective tilt in degrees.

    Rotates around Y_AXIS before X_AXIS so vertical 3D edges remain strictly
    upright (zero sideways lean in 2D orthographic projection).
    """
    if not tilt_deg:
        return mob
    if isinstance(tilt_deg, (int, float)):
        rx, ry = float(tilt_deg), 0.0
    else:
        rx, ry = float(tilt_deg[0]), float(tilt_deg[1])
    if ry:
        mob.rotate(math.radians(ry), axis=Y_AXIS)
    if rx:
        mob.rotate(math.radians(rx), axis=X_AXIS)
    return mob


def _apply_level_tilt(mob, tilt_deg):
    """Apply 3D pitch while keeping horizontal base plinths/podiums/rails strictly level.

    Drops any Y-axis yaw component so combined (rx, ry) rotations never introduce a
    diagonal slant (sin(rx)*sin(ry)) on horizontal bases or rails.
    """
    if not tilt_deg:
        return mob
    rx = float(tilt_deg) if isinstance(tilt_deg, (int, float)) else float(tilt_deg[0])
    if rx:
        mob.rotate(math.radians(rx), axis=X_AXIS)
    return mob


def frame_3d_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y):
    """Scale mob down proportionally only if its projected XY extent exceeds 80% SMPTE safe bounds,
    and tag it with `_is_3d = True` so 2D HUD/plate auto-protection leaves true-3D geometry free."""
    max_w = 2.0 * safe_x
    max_h = 2.0 * safe_y
    scale_f = 1.0
    if mob.width > max_w and mob.width > 0:
        scale_f = min(scale_f, max_w / mob.width)
    if mob.height > max_h and mob.height > 0:
        scale_f = min(scale_f, max_h / mob.height)
    if scale_f < 1.0:
        text_items = _text_descendants(mob)
        mob.scale(scale_f)
        for m, fs in text_items:
            m._effective_font_size = fs * scale_f
    mob._is_3d = True
    return mob


_DARK_GAUGE_TRACK = "#3A2468"


def _resolve_3d_arc_color(color, bg=C.BG):
    """Resolve a crisp dark-mode 3D arc color that resists specular washout and meets WCAG AA + APCA."""
    base_hex = _ui_color(color or C.GOLD, bg)
    try:
        r, g, b = hex_to_rgb(base_hex)
    except ValueError:
        return base_hex
    # Deepen overly pale lavender/lilac into rich high-contrast institutional violet
    if b >= 160 and b > g * 1.25 and r > g * 1.05:
        cand = rgb_to_hex((r * 0.78, g * 0.62, min(255.0, b * 0.98)))
        if (
            contrast_ratio(cand, bg) >= WCAG_AA_LARGE
            and contrast_ratio(cand, _DARK_GAUGE_TRACK) >= WCAG_AA_LARGE
            and apca_contrast_ok(cand, bg, large=True)
        ):
            return cand
    return base_hex


def _is_zero_gauge_fraction(frac: float, center_label=None) -> bool:
    """Return True when a gauge represents 0% and must render an empty track with zero sliver."""
    if frac <= 1e-4:
        return True
    if frac <= 0.025 and center_label is not None:
        cleaned = str(center_label).replace("%", "").replace("٪", "").strip()
        if cleaned in ("0", "0.0", "0.00"):
            return True
    return False


def _extruded_arc_3d(
    inner_r,
    outer_r,
    depth,
    start_angle,
    angle,
    color,
    resolution=(10, 32),
    opacity=0.96,
):
    """Parametric true-3D extruded annular arc shell with smooth matte shading (zero specular washout)."""
    r_mid = (inner_r + outer_r) / 2.0
    r_rad = max(0.02, (outer_r - inner_r) / 2.0)
    z_rad = max(0.02, depth / 2.0)

    def _surf(u, v):
        r = r_mid + r_rad * math.cos(v)
        z = z_rad * math.sin(v)
        return np.array([r * math.cos(u), r * math.sin(u), z])

    u0, u1 = (start_angle, start_angle + angle)
    if u0 > u1:
        u0, u1 = u1, u0

    surf = Surface(
        _surf,
        u_range=[u0, u1],
        v_range=[0.0, 2.0 * math.pi],
        resolution=resolution,
        fill_color=color,
        fill_opacity=opacity,
        checkerboard_colors=[color, color],
        stroke_width=0,
    )
    if hasattr(surf, "set_sheen"):
        surf.set_sheen(0.0)
    surf.set_shade_in_3d(False)
    return surf


def radial_gauge_3d(
    fraction,
    outer_radius=None,
    inner_radius=None,
    depth=0.38,
    color=None,
    track_color=None,
    center_label=None,
    subtitle=None,
    label_size=None,
    subtitle_size=38,
    resolution=(10, 32),
    clockwise=True,
    tilt_deg=None,
    *,
    size=None,
):
    """True-3D extruded radial gauge with crisp dark-mode WCAG AA contrast, zero pale-lilac
    washout, clean 0% empty tracks, strict primary readout > secondary subtitle typography,
    and optional `size='hero' | 'compact'` presets."""
    preset = str(size).strip().lower() if size is not None else None
    if preset == "compact":
        default_outer, default_inner, default_lbl = 1.15, 0.82, 46
    elif preset == "hero":
        default_outer, default_inner, default_lbl = 1.85, 1.32, 64
    else:
        default_outer, default_inner, default_lbl = 1.65, 1.18, 52

    outer_radius = float(default_outer if outer_radius is None else outer_radius)
    inner_radius = float(default_inner if inner_radius is None else inner_radius)
    raw_label_size = default_lbl if label_size is None else label_size
    val_pt, sub_pt = enforce_typography_hierarchy(raw_label_size, subtitle_size, min_step=8)

    raw_frac = max(0.0, min(1.0, float(fraction)))
    is_zero = _is_zero_gauge_fraction(raw_frac, center_label=center_label)
    frac = 0.0 if is_zero else raw_frac

    arc_color = _resolve_3d_arc_color(color or C.GOLD, C.BG)
    # Use crisp dark-mode recess track instead of washed-out pale lilac C.TRACK
    if track_color is None or str(track_color).upper() == C.TRACK.upper():
        ring_track_color = _DARK_GAUGE_TRACK
    else:
        ring_track_color = str(track_color)
    track_op = 0.94
    arc_op = _dark_ui_opacity(arc_color, 0.98)

    if is_zero:
        full_sweep = -2.0 * math.pi if clockwise else 2.0 * math.pi
        track = _extruded_arc_3d(
            inner_r=inner_radius,
            outer_r=outer_radius,
            depth=depth * 0.82,
            start_angle=math.pi / 2.0,
            angle=full_sweep,
            color=ring_track_color,
            resolution=resolution,
            opacity=track_op,
        )
        active_arc = VGroup()
    else:
        sweep = -2.0 * math.pi * frac if clockwise else 2.0 * math.pi * frac
        rem_sweep = (-2.0 * math.pi * (1.0 - frac)) if clockwise else (2.0 * math.pi * (1.0 - frac))
        if frac < 0.995:
            track = _extruded_arc_3d(
                inner_r=inner_radius,
                outer_r=outer_radius,
                depth=depth * 0.82,
                start_angle=math.pi / 2.0 + sweep,
                angle=rem_sweep,
                color=ring_track_color,
                resolution=resolution,
                opacity=track_op,
            )
        else:
            track = VGroup()
        active_arc = _extruded_arc_3d(
            inner_r=inner_radius - 0.02,
            outer_r=outer_radius + 0.02,
            depth=depth * 1.15,
            start_angle=math.pi / 2.0,
            angle=sweep,
            color=arc_color,
            resolution=resolution,
            opacity=arc_op,
        )

    core_bg = C.BG_DEEP
    core = Cylinder(
        radius=inner_radius * 0.92,
        height=depth * 0.40,
        direction=OUT,
        resolution=(1, 24),
        fill_color=core_bg,
        fill_opacity=1.0,
        checkerboard_colors=[core_bg, core_bg],
        stroke_width=0,
    )
    core.set_shade_in_3d(False)

    # Tilt ONLY the 3D ring geometry so 2D Arabic titles/subtitles and readout stay completely flat
    ring_grp = VGroup(track, active_arc, core)
    _apply_tilt(ring_grp, tilt_deg)
    front_z = float(ring_grp.get_z()) + float(ring_grp.depth) / 2.0 + 0.08
    rcx, rcy = float(ring_grp.get_center()[0]), float(ring_grp.get_center()[1])

    readout_text = str(center_label) if center_label is not None else str(round(frac * 100))
    readout_color = ensure_contrast(arc_color, core_bg, large=False)
    readout = pct_num(readout_text, size=val_pt, color=readout_color, bg=core_bg)
    max_inner = inner_radius * 1.55
    _fit_mob(readout, max_width=max_inner, min_font_size=max(MIN_FONT_SIZE, sub_pt + 4))
    readout.move_to([rcx, rcy, front_z])
    readout.set_shade_in_3d(False)

    parts = [ring_grp, readout]
    sub_mob = None
    if subtitle:
        sub_mob = big(
            str(subtitle),
            size=sub_pt,
            color=ensure_contrast(C.CREAM, C.BG),
        )
        sub_mob.next_to(ring_grp, DOWN, buff=0.32)
        sub_mob.set_x(rcx)
        sub_mob.set_z(front_z)
        sub_mob.set_shade_in_3d(False)
        parts.append(sub_mob)

    gauge = VGroup(*parts)
    frame_3d_safe(gauge)

    gauge.ring = ring_grp
    gauge.track = track
    gauge.arc = active_arc
    gauge.core = core
    gauge.readout = readout
    gauge.subtitle = sub_mob
    gauge.arc_color = arc_color
    gauge.track_color = ring_track_color
    return gauge


def plinth_3d(
    width: float = 2.65,
    color: str = C.GOLD,
    *,
    height: float = 0.14,
    depth: float = 0.40,
    fill_opacity: float = 0.90,
    tilt_deg=(18, 0),
):
    """Extruded flat-shaded true-3D pedestal plinth (zero wireframe stroke, lint-ignored)."""
    plinth = Prism(
        dimensions=[float(width), float(height), float(depth)],
        fill_color=color,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    plinth.set_shade_in_3d(False)
    _apply_tilt(plinth, tilt_deg)
    mark_lint_ignore(plinth)
    return plinth


__all__ = [
    "frame_3d_safe",
    "plinth_3d",
    "radial_gauge_3d",
]
