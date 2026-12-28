"""Institutional-grade true-3D Manim CE 0.22 component primitives.

Provides active 3D visual primitives (`_apply_tilt`, `_apply_level_tilt`,
`frame_3d_safe`, `_extruded_arc_3d`, `radial_gauge_3d`) aligned with:
- `components.tokens` institutional palette & WCAG 2.2 AA contrast (`ensure_contrast`)
- Strict `Noto Kufi Arabic` typography (`>= 38pt` floor via `MIN_FONT_SIZE`)
- BiDi-immune percentage readouts (`pct_num()`)
- 80% SMPTE safe-area framing (`SAFE_X`, `SAFE_Y`)

All builders work natively inside `ThreeDScene` (default `tilt_deg=None`) and
also accept `tilt_deg=(rx_deg, ry_deg)` for perspective rendering in a 2D `Scene`.
"""
import math

import numpy as np
from manim import OUT, X_AXIS, Y_AXIS, Cylinder, Surface, VGroup

from components.badges import _dark_ui_opacity, big, pct_num
from components.layout import (
    MIN_FONT_SIZE,
    SAFE_X,
    SAFE_Y,
    _text_descendants,
    fit as _fit_mob,
)
from components.tokens import C, ensure_contrast, ui_color as _ui_color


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
    """Parametric true-3D extruded annular arc shell with smooth shading normals."""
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

    return Surface(
        _surf,
        u_range=[u0, u1],
        v_range=[0.0, 2.0 * math.pi],
        resolution=resolution,
        fill_color=color,
        fill_opacity=opacity,
        checkerboard_colors=[color, color],
        stroke_width=0,
    )


def radial_gauge_3d(
    fraction,
    outer_radius=1.65,
    inner_radius=1.18,
    depth=0.38,
    color=None,
    track_color=None,
    center_label=None,
    subtitle=None,
    label_size=52,
    subtitle_size=38,
    resolution=(10, 32),
    clockwise=True,
    tilt_deg=None,
):
    """True-3D extruded radial / arc gauge with metallic institutional palette
    and BiDi-immune percentage readout."""
    frac = max(0.01, min(1.0, float(fraction)))
    arc_color = _ui_color(color or C.GOLD, C.BG)
    ring_track_color = _ui_color(track_color or C.TRACK, C.BG)

    sweep = -2.0 * math.pi * frac if clockwise else 2.0 * math.pi * frac
    rem_sweep = (-2.0 * math.pi * (1.0 - frac)) if clockwise else (2.0 * math.pi * (1.0 - frac))
    track_op = _dark_ui_opacity(ring_track_color, 0.90)
    arc_op = _dark_ui_opacity(arc_color, 0.98)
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

    readout_text = str(center_label) if center_label is not None else str(round(frac * 100))
    readout_color = ensure_contrast(arc_color, core_bg, large=False)
    readout = pct_num(readout_text, size=max(MIN_FONT_SIZE, int(label_size)), color=readout_color, bg=core_bg)
    max_inner = inner_radius * 1.55
    _fit_mob(readout, max_width=max_inner, min_font_size=MIN_FONT_SIZE)
    readout.move_to([0.0, 0.0, depth * 0.45])
    readout.set_shade_in_3d(False)

    parts = [track, active_arc, core, readout]
    sub_mob = None
    if subtitle:
        sub_mob = big(
            str(subtitle),
            size=max(MIN_FONT_SIZE, int(subtitle_size)),
            color=ensure_contrast(C.CREAM, C.BG),
        )
        sub_mob.move_to([0.0, -outer_radius - 0.48, depth * 0.35])
        parts.append(sub_mob)

    gauge = VGroup(*parts)
    _apply_tilt(gauge, tilt_deg)
    frame_3d_safe(gauge)

    gauge.track = track
    gauge.arc = active_arc
    gauge.core = core
    gauge.readout = readout
    gauge.subtitle = sub_mob
    return gauge


arc_gauge_3d = radial_gauge_3d


__all__ = [
    "frame_3d_safe",
    "radial_gauge_3d",
    "arc_gauge_3d",
]
