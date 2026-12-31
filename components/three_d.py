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
from manim import DOWN, LEFT, ORIGIN, OUT, RIGHT, X_AXIS, Y_AXIS, Arc, Cylinder, Dot, Prism, Rectangle, RoundedRectangle, Surface, VGroup

from components.badges import _dark_ui_opacity, big, pct_num
from components.layout import (
    MIN_FONT_SIZE,
    SAFE_X,
    SAFE_Y,
    divider,
    fit as _fit_mob,
)
from components.tokens import (
    C,
    SIZE,
    WCAG_AA_LARGE,
    _text_descendants,
    apca_contrast_ok,
    contrast_ratio,
    enforce_typography_hierarchy,
    ensure_contrast,
    hex_to_rgb,
    luminance,
    rgb_to_hex,
    tag_ui_contrast,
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
            and contrast_ratio(cand, C.SURFACE_DEEP) >= WCAG_AA_LARGE
            and apca_contrast_ok(cand, bg, large=True)
            and apca_contrast_ok(cand, C.SURFACE_DEEP, large=True)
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


def _rimmed_track_3d(
    inner_r: float,
    outer_r: float,
    depth: float,
    start_angle: float,
    angle: float,
    *,
    channel_color: str,
    rim_color: str,
    resolution=(10, 32),
):
    """Dual-layer 3D gauge track: recessed dark channel framed by an opaque high-contrast perimeter rim."""
    channel = _extruded_arc_3d(
        inner_r=inner_r,
        outer_r=outer_r,
        depth=depth,
        start_angle=start_angle,
        angle=angle,
        color=channel_color,
        resolution=resolution,
        opacity=0.96,
    )
    rim_z = depth * 0.50 + 0.004
    outer_rim = Arc(
        radius=outer_r,
        start_angle=start_angle,
        angle=angle,
        color=rim_color,
        stroke_width=2.6,
        stroke_opacity=0.98,
    ).shift(OUT * rim_z)
    inner_rim = Arc(
        radius=inner_r,
        start_angle=start_angle,
        angle=angle,
        color=rim_color,
        stroke_width=2.2,
        stroke_opacity=0.96,
    ).shift(OUT * rim_z)
    outer_rim.set_shade_in_3d(False)
    inner_rim.set_shade_in_3d(False)
    tag_ui_contrast(outer_rim, role="gauge_track_rim", check_stroke=True)
    tag_ui_contrast(inner_rim, role="gauge_track_rim", check_stroke=True)
    track_grp = VGroup(channel, outer_rim, inner_rim)
    track_grp.channel = channel
    track_grp.outer_rim = outer_rim
    track_grp.inner_rim = inner_rim
    return track_grp


def _radial_gauge_3d_build_ring(
    frac: float,
    is_zero: bool,
    *,
    inner_radius: float,
    outer_radius: float,
    depth: float,
    ring_rim_color: str,
    ring_channel_color: str,
    arc_color: str,
    resolution,
    clockwise: bool,
    tilt_deg,
):
    """Build the tilted 3D dual-layer rimmed track, active arc, and dark core cylinder for `radial_gauge_3d`."""
    arc_op = _dark_ui_opacity(arc_color, 0.98)
    if is_zero:
        full_sweep = -2.0 * math.pi if clockwise else 2.0 * math.pi
        track = _rimmed_track_3d(
            inner_r=inner_radius, outer_r=outer_radius, depth=depth * 0.82,
            start_angle=math.pi / 2.0, angle=full_sweep,
            channel_color=ring_channel_color, rim_color=ring_rim_color, resolution=resolution,
        )
        active_arc = VGroup()
    else:
        sweep = -2.0 * math.pi * frac if clockwise else 2.0 * math.pi * frac
        rem_sweep = (-2.0 * math.pi * (1.0 - frac)) if clockwise else (2.0 * math.pi * (1.0 - frac))
        track = (
            _rimmed_track_3d(
                inner_r=inner_radius, outer_r=outer_radius, depth=depth * 0.82,
                start_angle=math.pi / 2.0 + sweep, angle=rem_sweep,
                channel_color=ring_channel_color, rim_color=ring_rim_color, resolution=resolution,
            )
            if frac < 0.995
            else VGroup()
        )
        active_arc = _extruded_arc_3d(
            inner_r=inner_radius - 0.003, outer_r=outer_radius + 0.003, depth=depth * 1.05,
            start_angle=math.pi / 2.0, angle=sweep,
            color=arc_color, resolution=resolution, opacity=arc_op,
        )
        tag_ui_contrast(active_arc, role="gauge_arc", check_fill=True)
    core_bg = C.BG_DEEP
    core = Cylinder(
        radius=inner_radius * 0.92, height=depth * 0.40, direction=OUT, resolution=(1, 24),
        fill_color=core_bg, fill_opacity=1.0, checkerboard_colors=[core_bg, core_bg], stroke_width=0,
    )
    core.set_shade_in_3d(False)
    ring_grp = VGroup(track, active_arc, core)
    _apply_tilt(ring_grp, tilt_deg)
    return ring_grp, track, active_arc, core, core_bg


def radial_gauge_3d(
    fraction,
    outer_radius=None,
    inner_radius=None,
    depth=0.14,
    color=None,
    track_color=None,
    center_label=None,
    subtitle=None,
    label_size=None,
    subtitle_size=SIZE.body,
    subtitle_weight="Regular",
    value_weight="BOLD",
    resolution=(10, 32),
    clockwise=True,
    tilt_deg=None,
    *,
    size=None,
):
    """True-3D extruded radial gauge with crisp dark-mode WCAG AA contrast, zero pale-lilac
    washout, clean 0% empty tracks, sleek ring proportions, lighter indicator readout weight,
    strict primary readout > secondary subtitle typography, and optional `size='hero' | 'compact'` presets."""
    preset = str(size).strip().lower() if size is not None else None
    if preset == "compact":
        default_outer, default_inner, default_lbl = 1.15, 1.01, 46
    elif preset == "hero":
        default_outer, default_inner, default_lbl = 1.85, 1.67, 64
    else:
        default_outer, default_inner, default_lbl = 1.65, 1.49, 52

    outer_radius = float(default_outer if outer_radius is None else outer_radius)
    inner_radius = float(default_inner if inner_radius is None else inner_radius)
    raw_label_size = default_lbl if label_size is None else label_size
    val_pt, sub_pt = enforce_typography_hierarchy(raw_label_size, subtitle_size, min_step=8)

    raw_frac = max(0.0, min(1.0, float(fraction)))
    is_zero = _is_zero_gauge_fraction(raw_frac, center_label=center_label)
    frac = 0.0 if is_zero else raw_frac

    arc_color = _resolve_3d_arc_color(color or C.GOLD, C.BG)
    ring_rim_color = _ui_color(C.BORDER if track_color is None else str(track_color), C.BG)
    ring_channel_color = C.SURFACE_DEEP
    ring_grp, track, active_arc, core, core_bg = _radial_gauge_3d_build_ring(
        frac, is_zero,
        inner_radius=inner_radius, outer_radius=outer_radius, depth=depth,
        ring_rim_color=ring_rim_color, ring_channel_color=ring_channel_color, arc_color=arc_color,
        resolution=resolution, clockwise=clockwise, tilt_deg=tilt_deg,
    )
    front_z = float(ring_grp.get_z()) + float(ring_grp.depth) / 2.0 + 0.08
    rcx, rcy = float(ring_grp.get_center()[0]), float(ring_grp.get_center()[1])

    readout_text = str(center_label) if center_label is not None else str(round(frac * 100))
    readout_color = ensure_contrast(arc_color, core_bg, large=False)
    readout = pct_num(readout_text, size=val_pt, color=readout_color, bg=core_bg, weight="BOLD" if value_weight is None else value_weight)
    max_inner_w, max_inner_h = inner_radius * 1.38, inner_radius * 0.85
    _fit_mob(readout, max_width=max_inner_w, min_font_size=MIN_FONT_SIZE)
    if float(readout.width) > max_inner_w and float(readout.width) > 1e-6:
        sc_w = max_inner_w / float(readout.width)
        readout.scale(sc_w)
        readout._effective_font_size = float(getattr(readout, "_effective_font_size", val_pt)) * sc_w
    if float(readout.height) > max_inner_h and float(readout.height) > 1e-6:
        sc_h = max_inner_h / float(readout.height)
        readout.scale(sc_h)
        readout._effective_font_size = float(getattr(readout, "_effective_font_size", val_pt)) * sc_h
    readout.move_to([rcx, rcy, front_z])
    readout.set_shade_in_3d(False)

    frame_3d_safe(ring_grp)
    parts = [ring_grp, readout]
    sub_mob = None
    if subtitle:
        sub_mob = big(
            str(subtitle), size=sub_pt, color=ensure_contrast(C.CREAM, C.BG),
            weight="Regular" if subtitle_weight is None else subtitle_weight,
        )
        sub_mob.next_to(ring_grp, DOWN, buff=0.32)
        sub_mob.set_x(rcx)
        sub_mob.set_z(front_z)
        sub_mob.set_shade_in_3d(False)
        parts.append(sub_mob)

    gauge = VGroup(*parts)
    gauge.ring, gauge.track, gauge.arc, gauge.core = ring_grp, track, active_arc, core
    gauge.readout, gauge.subtitle, gauge.arc_color, gauge.track_color = readout, sub_mob, arc_color, ring_rim_color
    gauge.track_rim_color, gauge.track_channel_color = ring_rim_color, ring_channel_color
    return gauge


def _shade_hex_tone(base_hex: str, delta: float) -> str:
    """Deterministically shift `base_hex` toward highlight (`delta > 0`) or deep shadow (`delta < 0`)."""
    try:
        r, g, b = hex_to_rgb(base_hex)
    except ValueError:
        return str(base_hex)
    if delta >= 0.0:
        t = min(1.0, float(delta))
        hr, hg, hb = hex_to_rgb(C.CREAM)
        return rgb_to_hex((r + (hr - r) * t, g + (hg - g) * t, b + (hb - b) * t))
    t = min(1.0, abs(float(delta)))
    sr, sg, sb = hex_to_rgb(C.BG_DEEP)
    return rgb_to_hex((r + (sr - r) * t, g + (sg - g) * t, b + (sb - b) * t))


def _resolve_high_contrast_rim(preferred: str, *backgrounds: str) -> str:
    """Resolve a structural rim/bevel hex meeting BOTH WCAG 2.2 AA (>= 3.0:1) and APCA (|Lc| >= 45)."""
    bgs = backgrounds or (C.BG,)
    for cand in (_ui_color(preferred, bgs[0]), C.BORDER, C.ACCENT, C.GOLD, C.CREAM):
        if all(
            contrast_ratio(cand, bg) >= WCAG_AA_LARGE and apca_contrast_ok(cand, bg, large=True)
            for bg in bgs
        ):
            return cand
    return C.CREAM


def _faceted_prism(
    dimensions,
    fill_color: str,
    *,
    fill_opacity: float = 0.96,
    edge_color: str | None = None,
    edge_stroke_width: float = 0.9,
    edge_stroke_opacity: float = 0.78,
    top_lift: float = 0.24,
    front_shift: float = 0.0,
    left_shade: float = -0.14,
    right_shade: float = -0.32,
    bottom_shade: float = -0.46,
    back_shade: float = -0.40,
):
    """Build a deterministic multi-tone faceted 3D `Prism` with distinct directional face shading
    and crisp hairline edge highlights (zero camera-driven specular washout)."""
    dims = [float(dimensions[0]), float(dimensions[1]), float(dimensions[2])]
    base_hex = str(fill_color)
    is_dark_surface = luminance(base_hex) < 0.08 if base_hex.startswith("#") else False
    eff_top_lift = min(0.55, top_lift + (0.14 if is_dark_surface else 0.0))
    eff_front = front_shift + (0.04 if is_dark_surface else 0.0)
    eff_edge = edge_color if edge_color is not None else _shade_hex_tone(base_hex, 0.42 if is_dark_surface else 0.30)

    prism = Prism(
        dimensions=dims,
        fill_color=base_hex,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    prism.set_shade_in_3d(False)
    center = prism.get_center()
    face_tones: dict[str, str] = {}
    for face in prism.submobjects:
        delta = face.get_center() - center
        ax = int(np.argmax(np.abs(delta)))
        sign = 1 if delta[ax] >= 0 else -1
        if ax == 1 and sign > 0:
            key, shift = "top", eff_top_lift
        elif ax == 1 and sign < 0:
            key, shift = "bottom", bottom_shade
        elif ax == 2 and sign > 0:
            key, shift = "front", eff_front
        elif ax == 2 and sign < 0:
            key, shift = "back", back_shade
        elif ax == 0 and sign < 0:
            key, shift = "left", left_shade
        else:
            key, shift = "right", right_shade
        tone = _shade_hex_tone(base_hex, shift)
        face_tones[key] = tone
        face.set_fill(tone, opacity=float(fill_opacity))
        face.set_stroke(eff_edge, width=float(edge_stroke_width), opacity=float(edge_stroke_opacity))
        face.set_shade_in_3d(False)
    prism._faceted_face_colors = face_tones
    prism._edge_color = eff_edge
    return prism


def plinth_3d(
    width: float = 2.65,
    color: str = C.GOLD,
    *,
    height: float = 0.07,
    depth: float = 0.22,
    fill_opacity: float = 0.94,
    tilt_deg=(18, 0),
):
    """Extruded faceted true-3D pedestal plinth with directional face shading and hairline rim."""
    plinth = _faceted_prism(
        [float(width), float(height), float(depth)],
        color,
        fill_opacity=float(fill_opacity),
        edge_stroke_width=0.95,
        edge_stroke_opacity=0.82,
    )
    _apply_level_tilt(plinth, tilt_deg)
    frame_3d_safe(plinth)
    return plinth


A4_PORTRAIT_ASPECT = math.sqrt(2.0)        # 1 : 1.4142 (ISO 216 A4 portrait height / width)
ID1_CARD_ASPECT = 85.60 / 53.98            # 1.5858 : 1 (ISO/IEC 7810 ID-1 bank card width / height)


def dossier_3d(
    width: float = 1.90,
    *,
    height: float | None = None,
    depth: float = 0.22,
    cover_color: str = C.SURFACE_ELEVATED,
    page_color: str = C.CREAM,
    accent: str = C.GOLD,
    clause_lines: int = 4,
    clause_widths: tuple[float, ...] | None = None,
    tilt_deg=(16, -22),
    bg: str = C.BG,
):
    """True-3D portrait document / dossier enforcing natural ISO 216 A4 (`1:1.414`) proportions.

    The cream page block extends visibly along the exposed fore-edge opposite the spine under
    default `tilt_deg=(16, -22)` as well as positive/negative yaw angles. Clause lines and
    header bar stay strictly contained within the front cover plane before `_apply_tilt`.
    """
    if height is not None:
        doc_h = max(0.80, float(height))
        doc_w = doc_h / A4_PORTRAIT_ASPECT
    else:
        doc_w = max(0.60, float(width))
        doc_h = doc_w * A4_PORTRAIT_ASPECT
    doc_d = max(0.08, float(depth))

    safe_accent = _ui_color(accent, bg)
    safe_line = _ui_color(C.TEXT_SOFT, cover_color)
    cover_edge = _resolve_high_contrast_rim(C.BORDER, cover_color, bg)

    page_d = doc_d * 0.72
    cover_d = doc_d * 0.28
    # Project cream page fore-edge cleanly past the cover left edge even under -22 deg yaw
    fore_edge_ext = max(0.08, doc_w * 0.055, doc_d * 0.52)
    pages_w = doc_w * 0.94 + fore_edge_ext
    pages = _faceted_prism(
        [pages_w, doc_h * 0.96, page_d],
        page_color,
        fill_opacity=0.98,
        edge_color=_shade_hex_tone(page_color, -0.22),
        edge_stroke_width=0.85,
        edge_stroke_opacity=0.82,
        top_lift=0.14,
        left_shade=-0.08,
        right_shade=-0.20,
    )
    pages.move_to([-(doc_w * 0.06 + fore_edge_ext) / 2.0 - fore_edge_ext * 0.45, 0.0, -cover_d * 0.45])

    cover = _faceted_prism(
        [doc_w, doc_h, cover_d],
        cover_color,
        fill_opacity=0.98,
        edge_color=cover_edge,
        edge_stroke_width=1.05,
        edge_stroke_opacity=0.84,
    )
    cover.move_to([0.0, 0.0, page_d * 0.50])

    spine_w = max(0.08, doc_w * 0.075)
    spine = _faceted_prism(
        [spine_w, doc_h, doc_d * 1.04],
        safe_accent,
        fill_opacity=0.98,
        edge_stroke_width=0.9,
        edge_stroke_opacity=0.85,
    )
    spine.move_to([doc_w / 2.0 - spine_w / 2.0, 0.0, 0.0])

    # Mount header accent bar & clause lines strictly inside the cover plane BEFORE _apply_tilt
    front_z = float(cover.get_center()[2]) + cover_d / 2.0 + 0.012
    pad_left = doc_w * 0.14
    pad_right = spine_w + doc_w * 0.12
    inner_left = -doc_w / 2.0 + pad_left
    inner_right = doc_w / 2.0 - pad_right
    usable_w = max(0.20, inner_right - inner_left)

    header_bar = _faceted_prism(
        [usable_w * 0.72, max(0.045, doc_h * 0.042), 0.018],
        safe_accent,
        fill_opacity=0.96,
        edge_stroke_width=0.65,
        edge_stroke_opacity=0.72,
    )
    header_bar.move_to([inner_right - (usable_w * 0.72) / 2.0, doc_h * 0.27, front_z])

    if clause_widths is not None:
        rel_widths = [max(0.25, min(0.95, float(r))) for r in clause_widths]
    else:
        n_lines = max(0, int(clause_lines))
        defaults = (0.92, 0.78, 0.86, 0.62, 0.80, 0.56)
        rel_widths = [defaults[i % len(defaults)] for i in range(n_lines)]

    clauses_grp = VGroup()
    if rel_widths:
        top_y = doc_h * 0.10
        bot_y = -doc_h * 0.30
        n_cl = len(rel_widths)
        line_h = max(0.028, min(0.055, doc_h * 0.026))
        step_y = (top_y - bot_y) / max(1, n_cl - 1) if n_cl > 1 else 0.0
        for idx, rel in enumerate(rel_widths):
            lw = usable_w * rel
            cy = top_y - idx * step_y if n_cl > 1 else (top_y + bot_y) / 2.0
            ln = _faceted_prism(
                [lw, line_h, 0.014],
                safe_line,
                fill_opacity=0.90,
                edge_stroke_width=0.45,
                edge_stroke_opacity=0.55,
            )
            # Right-aligned (Arabic RTL) and strictly clamped within [inner_left, inner_right]
            ln.move_to([inner_right - lw / 2.0, cy, front_z])
            clauses_grp.add(ln)

    doc = VGroup(pages, cover, spine, header_bar, clauses_grp)
    _apply_tilt(doc, tilt_deg)
    frame_3d_safe(doc)

    doc.pages = pages
    doc.cover = cover
    doc.spine = spine
    doc.header_bar = header_bar
    doc.clauses = clauses_grp
    doc.doc_width = doc_w
    doc.doc_height = doc_h
    doc.aspect_ratio = doc_h / doc_w
    return doc


def bank_card_3d(
    width: float | None = 3.172,
    *,
    height: float | None = None,
    depth: float = 0.08,
    card_color: str = C.SURFACE_ELEVATED,
    accent: str = C.GOLD,
    chip_color: str = C.GOLD_LIGHT,
    stripe_color: str = C.ACCENT,
    show_chip: bool = True,
    show_digits: bool = True,
    tilt_deg=(14, -20),
    bg: str = C.BG,
):
    """True-3D payment / bank card enforcing natural ISO/IEC 7810 ID-1 (`1.586:1`) proportions
    with faceted edge thickness, recessed stripe channel, and raised metallic chip bevel."""
    if height is not None and width is None:
        card_h = max(0.60, float(height))
        card_w = card_h * ID1_CARD_ASPECT
    else:
        card_w = max(1.00, float(width if width is not None else 3.172))
        card_h = card_w / ID1_CARD_ASPECT
    card_d = max(0.055, float(depth))

    safe_accent = _ui_color(accent, bg)
    safe_chip = _ui_color(chip_color, card_color)
    safe_stripe = _ui_color(stripe_color, card_color)
    safe_digits = _ui_color(C.TEXT_SOFT, card_color)
    card_edge = _resolve_high_contrast_rim(C.BORDER, card_color, bg)

    body = _faceted_prism(
        [card_w, card_h, card_d],
        card_color,
        fill_opacity=0.98,
        edge_color=card_edge,
        edge_stroke_width=1.15,
        edge_stroke_opacity=0.86,
        top_lift=0.28,
        left_shade=-0.12,
        right_shade=-0.34,
    )

    front_z = card_d / 2.0 + 0.008
    stripe_channel = _faceted_prism(
        [card_w * 0.92, card_h * 0.115, 0.010],
        C.SURFACE_DEEP,
        fill_opacity=0.98,
        edge_color=card_edge,
        edge_stroke_width=0.75,
        edge_stroke_opacity=0.78,
    )
    stripe_channel.move_to([0.0, card_h * 0.32, front_z])
    stripe_band = _faceted_prism(
        [card_w * 0.89, card_h * 0.075, 0.012],
        safe_stripe,
        fill_opacity=0.96,
        edge_stroke_width=0.65,
        edge_stroke_opacity=0.78,
    )
    stripe_band.move_to([0.0, card_h * 0.32, front_z + 0.005])
    stripe = VGroup(stripe_channel, stripe_band)

    parts = [body, stripe]

    chip = None
    if show_chip:
        chip_w = card_w * 0.155
        chip_h = card_h * 0.215
        chip_bevel = _faceted_prism(
            [chip_w * 1.09, chip_h * 1.09, 0.016],
            _shade_hex_tone(safe_chip, -0.32),
            fill_opacity=0.98,
            edge_color=C.CREAM,
            edge_stroke_width=0.85,
            edge_stroke_opacity=0.85,
        )
        chip_bevel.move_to([card_w * 0.28, card_h * 0.04, front_z + 0.004])
        chip_top = _faceted_prism(
            [chip_w, chip_h, 0.018],
            safe_chip,
            fill_opacity=0.99,
            edge_color=C.CREAM,
            edge_stroke_width=0.95,
            edge_stroke_opacity=0.92,
            top_lift=0.30,
        )
        chip_top.move_to([card_w * 0.28, card_h * 0.04, front_z + 0.012])
        chip = VGroup(chip_bevel, chip_top)
        parts.append(chip)

    digits_bars = VGroup()
    if show_digits:
        n_groups = 4
        span_w = card_w * 0.80
        gap_w = card_w * 0.04
        grp_w = (span_w - gap_w * (n_groups - 1)) / n_groups
        bar_h = max(0.032, card_h * 0.055)
        start_x = -span_w / 2.0 + grp_w / 2.0
        for idx in range(n_groups):
            bar = _faceted_prism(
                [grp_w, bar_h, 0.014],
                safe_digits if idx < n_groups - 1 else safe_accent,
                fill_opacity=0.92,
                edge_stroke_width=0.55,
                edge_stroke_opacity=0.68,
            )
            bar.move_to([start_x + idx * (grp_w + gap_w), -card_h * 0.22, front_z + 0.002])
            digits_bars.add(bar)
        parts.append(digits_bars)

    card = VGroup(*parts)
    _apply_tilt(card, tilt_deg)
    frame_3d_safe(card)

    card.body = body
    card.stripe = stripe
    card.chip = chip
    card.digits_bars = digits_bars
    card.card_width = card_w
    card.card_height = card_h
    card.aspect_ratio = card_w / card_h
    return card


def block_3d(
    width: float = 1.60,
    height: float = 1.00,
    depth: float = 0.60,
    color: str = C.SURFACE_ELEVATED,
    *,
    accent: str | None = None,
    fill_opacity: float = 0.96,
    tilt_deg=(16, -20),
    bg: str = C.BG,
):
    """Parameterized faceted 3D block with directional face shading and optional top accent cap."""
    w, h, d = max(0.10, float(width)), max(0.10, float(height)), max(0.06, float(depth))
    eff_color = C.SURFACE_ELEVATED if str(color).strip().upper() == str(C.SURFACE_DEEP).strip().upper() else color
    edge_col = _resolve_high_contrast_rim(C.BORDER, eff_color, bg)
    body = _faceted_prism(
        [w, h, d],
        eff_color,
        fill_opacity=float(fill_opacity),
        edge_color=edge_col,
        edge_stroke_width=1.35,
        edge_stroke_opacity=0.92,
        top_lift=0.28,
        left_shade=-0.08,
        right_shade=-0.26,
    )
    parts = [body]
    cap = None
    if accent is not None:
        cap_h = max(0.03, min(0.09, h * 0.10))
        cap = _faceted_prism(
            [w * 1.01, cap_h, d * 1.01],
            _ui_color(accent, bg),
            fill_opacity=0.98,
            edge_stroke_width=0.9,
            edge_stroke_opacity=0.84,
        )
        cap.move_to([0.0, h / 2.0 + cap_h / 2.0 - 0.005, 0.0])
        parts.append(cap)
    mob = VGroup(*parts)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.body = body
    mob.cap = cap
    return mob


def pedestal_3d(
    width: float = 2.60,
    height: float = 0.28,
    depth: float = 0.85,
    color: str = C.SURFACE_ELEVATED,
    *,
    top_color: str = C.GOLD,
    top_height: float = 0.055,
    fill_opacity: float = 0.96,
    tilt_deg=(16, -20),
    bg: str = C.BG,
):
    """Parameterized faceted 3D pedestal with directional shading and stepped top deck."""
    w, h, d = max(0.40, float(width)), max(0.08, float(height)), max(0.12, float(depth))
    th = max(0.025, float(top_height))
    edge_col = _resolve_high_contrast_rim(C.BORDER, color, bg)
    base = _faceted_prism(
        [w, h, d],
        color,
        fill_opacity=float(fill_opacity),
        edge_color=edge_col,
        edge_stroke_width=1.0,
        edge_stroke_opacity=0.80,
    )
    deck = _faceted_prism(
        [w * 0.94, th, d * 0.94],
        _ui_color(top_color, bg),
        fill_opacity=0.98,
        edge_stroke_width=0.9,
        edge_stroke_opacity=0.86,
    )
    deck.move_to([0.0, h / 2.0 + th / 2.0 - 0.004, 0.0])
    mob = VGroup(base, deck)
    _apply_level_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.base = base
    mob.deck = deck
    return mob


def tower_3d(
    width: float = 0.95,
    height: float = 2.40,
    depth: float = 0.75,
    color: str = C.SURFACE_ELEVATED,
    *,
    accent: str = C.GOLD,
    floors: int = 4,
    fill_opacity: float = 0.96,
    tilt_deg=(16, -20),
    bg: str = C.BG,
):
    """Parameterized faceted 3D architectural tower with directional shading and front-face floor bands."""
    w, h, d = max(0.30, float(width)), max(0.60, float(height)), max(0.20, float(depth))
    safe_accent = _ui_color(accent, bg)
    edge_col = _resolve_high_contrast_rim(C.BORDER, color, bg)
    body = _faceted_prism(
        [w, h, d],
        color,
        fill_opacity=float(fill_opacity),
        edge_color=edge_col,
        edge_stroke_width=1.0,
        edge_stroke_opacity=0.82,
    )
    crown_h = max(0.04, min(0.10, h * 0.05))
    crown = _faceted_prism(
        [w * 1.03, crown_h, d * 1.03],
        safe_accent,
        fill_opacity=0.98,
        edge_stroke_width=0.9,
        edge_stroke_opacity=0.86,
    )
    crown.move_to([0.0, h / 2.0 + crown_h / 2.0 - 0.004, 0.0])

    bands = VGroup()
    n_floors = max(0, int(floors))
    if n_floors > 0:
        front_z = d / 2.0 + 0.010
        band_h = max(0.03, min(0.10, (h * 0.62) / (n_floors * 2.0)))
        top_y = h * 0.34
        bot_y = -h * 0.34
        step_y = (top_y - bot_y) / max(1, n_floors - 1) if n_floors > 1 else 0.0
        for idx in range(n_floors):
            cy = top_y - idx * step_y if n_floors > 1 else 0.0
            band = _faceted_prism(
                [w * 0.74, band_h, 0.016],
                safe_accent,
                fill_opacity=0.92,
                edge_stroke_width=0.65,
                edge_stroke_opacity=0.75,
            )
            band.move_to([0.0, cy, front_z])
            bands.add(band)

    mob = VGroup(body, crown, bands)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.body = body
    mob.crown = crown
    mob.bands = bands
    return mob


def cabinet_3d(
    width: float = 1.45,
    height: float = 2.20,
    depth: float = 0.80,
    color: str = C.SURFACE_ELEVATED,
    *,
    accent: str = C.TEAL,
    bays: int = 4,
    fill_opacity: float = 0.96,
    tilt_deg=(16, -20),
    bg: str = C.BG,
):
    """Parameterized faceted 3D server/storage cabinet with high-contrast illuminated bay channels."""
    w, h, d = max(0.45, float(width)), max(0.70, float(height)), max(0.25, float(depth))
    eff_color = C.SURFACE_ELEVATED if str(color).strip().upper() == str(C.SURFACE_DEEP).strip().upper() else color
    safe_accent = _ui_color(accent, bg)
    chassis_edge = _resolve_high_contrast_rim(C.BORDER, eff_color, C.SURFACE_ELEVATED, bg, C.BG)
    bay_rim_color = _resolve_high_contrast_rim(safe_accent, C.BORDER, eff_color, C.SURFACE_ELEVATED, bg, C.BG)

    chassis = _faceted_prism(
        [w, h, d],
        eff_color,
        fill_opacity=float(fill_opacity),
        edge_color=chassis_edge,
        edge_stroke_width=1.45,
        edge_stroke_opacity=0.95,
        top_lift=0.34,
        left_shade=-0.08,
        right_shade=-0.24,
    )
    front_z = d / 2.0 + 0.014

    bays_grp = VGroup()
    n_bays = max(0, int(bays))
    if n_bays > 0:
        usable_h = h * 0.78
        bay_gap = max(0.03, usable_h * 0.06)
        bay_h = max(0.06, (usable_h - bay_gap * (n_bays - 1)) / n_bays)
        top_y = usable_h / 2.0 - bay_h / 2.0
        for idx in range(n_bays):
            cy = top_y - idx * (bay_h + bay_gap)
            bay_frame = _faceted_prism(
                [w * 0.86, bay_h * 1.05, 0.016],
                bay_rim_color,
                fill_opacity=0.96,
                edge_color=bay_rim_color,
                edge_stroke_width=1.35,
                edge_stroke_opacity=0.96,
                top_lift=0.22,
            )
            bay_frame.move_to([0.0, cy, front_z])
            slot = _faceted_prism(
                [w * 0.80, bay_h * 0.82, 0.020],
                C.SURFACE_ALT,
                fill_opacity=0.98,
                edge_color=bay_rim_color,
                edge_stroke_width=1.20,
                edge_stroke_opacity=0.95,
                top_lift=0.18,
                left_shade=-0.06,
                right_shade=-0.18,
            )
            slot.move_to([0.0, cy, front_z + 0.020])
            led = _faceted_prism(
                [max(0.045, w * 0.08), max(0.028, bay_h * 0.28), 0.020],
                safe_accent,
                fill_opacity=0.99,
                edge_color=C.CREAM,
                edge_stroke_width=0.75,
                edge_stroke_opacity=0.88,
            )
            led.move_to([w * 0.30, cy, front_z + 0.042])
            bay_entry = VGroup(bay_frame, slot, led)
            bay_entry.frame = bay_frame
            bay_entry.slot = slot
            bay_entry.led = led
            bays_grp.add(bay_entry)

    mob = VGroup(chassis, bays_grp)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.chassis = chassis
    mob.bays = bays_grp
    mob.chassis_edge_color = chassis_edge
    mob.bay_rim_color = bay_rim_color
    return mob


def parliament_hemicycle_3d(
    *,
    present_ratio: float = 261.0 / 329.0,
    radius: float = 1.60,
    present_color: str = C.TEAL,
    absent_color: str = C.CORAL,
    podium_color: str = C.GOLD,
    tilt_deg=(18, 0),
    bg: str = C.BG,
):
    """Reusable 3D tiered semi-circular parliament hemicycle chamber with central podium dais."""
    safe_pres = _ui_color(present_color, bg)
    safe_abs = _ui_color(absent_color, bg)
    safe_pod = _ui_color(podium_color, bg)
    r_base = max(0.75, float(radius))

    # Tiered 3D base plinth & central speaker podium
    dais = pedestal_3d(
        width=r_base * 2.15,
        height=0.14,
        depth=0.52,
        color=C.SURFACE_ELEVATED,
        top_color=safe_pod,
        top_height=0.04,
        tilt_deg=(0, 0),
        bg=bg,
    )
    dais.move_to([0.0, -0.14, 0.0])

    podium = _faceted_prism(
        [r_base * 0.42, 0.22, 0.26],
        safe_pod,
        fill_opacity=0.96,
        edge_color=_resolve_high_contrast_rim(C.CREAM, safe_pod, bg),
        edge_stroke_width=1.1,
        edge_stroke_opacity=0.90,
        top_lift=0.22,
    )
    podium.move_to([0.0, 0.06, 0.10])

    # 3 concentric semi-circular tiers of 3D seat blocks filled right-to-left (0 -> pi)
    tiers = (
        (r_base * 0.56, 9, 0.16),
        (r_base * 0.80, 13, 0.22),
        (r_base * 1.04, 17, 0.28),
    )
    total_seats = sum(n for _, n, _ in tiers)
    present_n = max(0, min(total_seats, int(round(total_seats * float(present_ratio)))))
    seat_blocks = VGroup()
    seat_idx = 0
    for tr, count, tier_h in tiers:
        for i in range(count):
            ang = math.pi * (i / max(1, count - 1))
            sx = tr * math.cos(ang)
            sy = tr * math.sin(ang) * 0.62 + 0.10
            is_pres = seat_idx < present_n
            scol = safe_pres if is_pres else safe_abs
            seat = _faceted_prism(
                [0.14, tier_h, 0.14],
                scol,
                fill_opacity=0.95 if is_pres else 0.72,
                edge_color=_resolve_high_contrast_rim(C.CREAM, scol, bg),
                edge_stroke_width=0.75,
                edge_stroke_opacity=0.85,
                top_lift=0.24,
            )
            seat.move_to([sx, sy, 0.04 + tier_h * 0.25])
            seat_blocks.add(seat)
            seat_idx += 1

    mob = VGroup(dais, seat_blocks, podium)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mob.dais = dais
    mob.podium = podium
    mob.seats = seat_blocks
    return mob



def server_rack(
    width: float = 4.8,
    accent: str = C.TEAL,
    *,
    blade_count: int = 3,
    mode: str = "2d",
    height: float = 1.60,
    slot_count: int = 4,
    fill_color: str = C.NAVY_SURFACE,
    show_rails: bool = True,
    gold_accent: str = C.GOLD,
) -> VGroup:
    """Shared server rack / blade unit builder supporting ``2d``, ``blade``, ``mini``, and ``3d`` modes."""
    col = _ui_color(accent, C.BG)
    gold_c = _ui_color(gold_accent, C.BG)

    if mode == "mini":
        box = RoundedRectangle(
            corner_radius=0.08, width=width, height=height,
            fill_color=fill_color, fill_opacity=0.94, stroke_color=col, stroke_width=2.6,
        )
        slots = VGroup(
            *[
                Rectangle(width=width * 0.71, height=0.14, fill_color=col, fill_opacity=0.72, stroke_width=0)
                for _ in range(slot_count)
            ]
        ).arrange(DOWN, buff=0.14).match_x(box).match_y(box)
        mini = VGroup(box, slots)
        mini.blades = slots
        return mini

    if mode == "3d":
        blade_depth = 0.22
        front_z = blade_depth / 2.0 + 0.012
        blades = VGroup()
        for idx in range(blade_count):
            blade_body = block_3d(width=width, height=0.50, depth=blade_depth, color=fill_color, fill_opacity=0.96, tilt_deg=None)
            blade_rim = RoundedRectangle(
                corner_radius=0.08, width=width, height=0.50, fill_opacity=0.0, stroke_color=col, stroke_width=1.6,
            ).align_to(blade_body, ORIGIN)
            blade_rim.set_z(front_z)
            leds = VGroup(
                Dot(radius=0.055, color=col),
                Dot(radius=0.055, color=gold_c if idx == 0 else col),
                Dot(radius=0.055, color=_ui_color(C.TEAL, C.BG)),
            ).arrange(RIGHT, buff=0.14).align_to(blade_rim, RIGHT).next_to(blade_rim.get_right(), LEFT, buff=0.22)
            leds.set_z(front_z + 0.004)
            vent = RoundedRectangle(
                corner_radius=0.03, width=min(1.65, width * 0.43), height=0.10,
                fill_color=col, fill_opacity=0.75, stroke_width=0,
            ).align_to(blade_rim, LEFT).next_to(blade_rim.get_left(), RIGHT, buff=0.24)
            vent.set_z(front_z + 0.004)
            blades.add(VGroup(blade_body, blade_rim, leds, vent))
        blades.arrange(DOWN, buff=0.15)
        rack_plinth = plinth_3d(width=width + 0.20, color=col, height=0.09, depth=0.18, fill_opacity=0.78, tilt_deg=None)
        rack_plinth.next_to(blades, DOWN, buff=0.06)
        rack3d = VGroup(blades, rack_plinth)
        frame_3d_safe(rack3d)
        rack3d.blades = blades
        rack3d.plinth = rack_plinth
        return rack3d

    def _build_blade(bw: float) -> VGroup:
        blade_h = 0.48
        chassis = tag_ui_contrast(
            RoundedRectangle(
                corner_radius=0.05, width=bw, height=blade_h,
                fill_color=fill_color, fill_opacity=0.92, stroke_color=col, stroke_width=1.8,
            ),
            check_stroke=True,
            check_fill=False,
        )
        ear_l = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.75, stroke_width=0)
        ear_r = Rectangle(width=0.08, height=blade_h * 0.66, fill_color=col, fill_opacity=0.75, stroke_width=0)
        bays = VGroup(
            *[
                RoundedRectangle(
                    corner_radius=0.02, width=0.38, height=0.14,
                    fill_color=C.CREAM, fill_opacity=0.38, stroke_color=col, stroke_width=0.9, stroke_opacity=0.85,
                )
                for _ in range(4)
            ]
        ).arrange(RIGHT, buff=0.10)
        leds = VGroup(
            Dot(radius=0.052, color=col, fill_opacity=0.98),
            Dot(radius=0.052, color=gold_c, fill_opacity=0.95),
            Dot(radius=0.038, color=C.CREAM, fill_opacity=0.65),
        ).arrange(RIGHT, buff=0.10)
        mid_gap = max(0.18, bw - ear_l.width - ear_r.width - bays.width - leds.width - 0.56)
        center_strip = VGroup(bays, leds).arrange(RIGHT, buff=mid_gap)
        inner = VGroup(ear_l, center_strip, ear_r).arrange(RIGHT, buff=min(0.20, bw * 0.06))
        max_inner_w = max(0.40, bw - 0.16)
        if inner.width > max_inner_w:
            inner.scale_to_fit_width(max_inner_w)
        inner.next_to(chassis, ORIGIN, buff=0)
        blade = VGroup(chassis, inner)
        blade.leds = leds
        return blade

    if mode == "blade":
        return _build_blade(width)

    blade_w = width - 0.24 if show_rails else width
    blades = VGroup(*[_build_blade(blade_w) for _ in range(blade_count)]).arrange(DOWN, buff=0.16)
    if show_rails:
        rail_h = blades.height + 0.14
        rail_l = divider(color=col, height=rail_h, orientation="v", stroke_width=2.4, opacity=0.50).next_to(blades, LEFT, buff=0.06)
        rail_r = divider(color=col, height=rail_h, orientation="v", stroke_width=2.4, opacity=0.50).next_to(blades, RIGHT, buff=0.06)
        unit = VGroup(rail_l, blades, rail_r)
    else:
        unit = VGroup(blades)
    unit.blades = blades
    unit.leds = VGroup(*[b.leds for b in blades])
    return unit



__all__ = [
    "A4_PORTRAIT_ASPECT",
    "ID1_CARD_ASPECT",
    "bank_card_3d",
    "block_3d",
    "cabinet_3d",
    "dossier_3d",
    "frame_3d_safe",
    "pedestal_3d",
    "plinth_3d",
    "radial_gauge_3d",
    "server_rack",
    "tower_3d",
]
