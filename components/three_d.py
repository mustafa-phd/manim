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
from manim import DOWN, OUT, X_AXIS, Y_AXIS, Arc, Cylinder, Prism, Surface, VGroup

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
    SIZE,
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


def plinth_3d(
    width: float = 2.65,
    color: str = C.GOLD,
    *,
    height: float = 0.07,
    depth: float = 0.22,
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

    Clause lines and header bar are mounted directly on the front cover plane and grouped with
    the cover, spine, and page block **before** `_apply_tilt` so lines stay strictly contained
    within the cover boundaries at every 3D tilt angle (never protruding past the left cover edge).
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

    page_d = doc_d * 0.72
    cover_d = doc_d * 0.28
    pages = Prism(
        dimensions=[doc_w * 0.95, doc_h * 0.97, page_d],
        fill_color=page_color,
        fill_opacity=0.96,
        stroke_width=0,
    )
    pages.set_shade_in_3d(False)
    pages.move_to([-doc_w * 0.015, 0.0, -cover_d * 0.50])

    cover = Prism(
        dimensions=[doc_w, doc_h, cover_d],
        fill_color=cover_color,
        fill_opacity=0.98,
        stroke_width=0,
    )
    cover.set_shade_in_3d(False)
    cover.move_to([0.0, 0.0, page_d * 0.50])

    spine_w = max(0.08, doc_w * 0.075)
    spine = Prism(
        dimensions=[spine_w, doc_h, doc_d * 1.04],
        fill_color=safe_accent,
        fill_opacity=0.98,
        stroke_width=0,
    )
    spine.set_shade_in_3d(False)
    spine.move_to([doc_w / 2.0 - spine_w / 2.0, 0.0, 0.0])

    # Mount header accent bar & clause lines strictly inside the cover plane BEFORE _apply_tilt
    front_z = float(cover.get_center()[2]) + cover_d / 2.0 + 0.012
    pad_left = doc_w * 0.14
    pad_right = spine_w + doc_w * 0.12
    inner_left = -doc_w / 2.0 + pad_left
    inner_right = doc_w / 2.0 - pad_right
    usable_w = max(0.20, inner_right - inner_left)

    header_bar = Prism(
        dimensions=[usable_w * 0.72, max(0.045, doc_h * 0.042), 0.018],
        fill_color=safe_accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    header_bar.set_shade_in_3d(False)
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
            ln = Prism(
                dimensions=[lw, line_h, 0.014],
                fill_color=safe_line,
                fill_opacity=0.88,
                stroke_width=0,
            )
            ln.set_shade_in_3d(False)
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
    """True-3D payment / bank card enforcing natural ISO/IEC 7810 ID-1 (`1.586:1`) proportions.

    All front-face details (accent stripe, EMV chip, raised digit-group bars) are grouped into
    the card plane **before** `_apply_tilt` so nothing protrudes outside the card edges.
    """
    if height is not None and width is None:
        card_h = max(0.60, float(height))
        card_w = card_h * ID1_CARD_ASPECT
    else:
        card_w = max(1.00, float(width if width is not None else 3.172))
        card_h = card_w / ID1_CARD_ASPECT
    card_d = max(0.04, float(depth))

    safe_accent = _ui_color(accent, bg)
    safe_chip = _ui_color(chip_color, card_color)
    safe_stripe = _ui_color(stripe_color, card_color)
    safe_digits = _ui_color(C.TEXT_SOFT, card_color)

    body = Prism(
        dimensions=[card_w, card_h, card_d],
        fill_color=card_color,
        fill_opacity=0.98,
        stroke_width=0,
    )
    body.set_shade_in_3d(False)

    front_z = card_d / 2.0 + 0.010
    stripe = Prism(
        dimensions=[card_w * 0.90, card_h * 0.09, 0.012],
        fill_color=safe_stripe,
        fill_opacity=0.92,
        stroke_width=0,
    )
    stripe.set_shade_in_3d(False)
    stripe.move_to([0.0, card_h * 0.32, front_z])

    parts = [body, stripe]

    chip = None
    if show_chip:
        chip_w = card_w * 0.155
        chip_h = card_h * 0.215
        chip = Prism(
            dimensions=[chip_w, chip_h, 0.018],
            fill_color=safe_chip,
            fill_opacity=0.98,
            stroke_width=0,
        )
        chip.set_shade_in_3d(False)
        chip.move_to([card_w * 0.28, card_h * 0.04, front_z + 0.004])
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
            bar = Prism(
                dimensions=[grp_w, bar_h, 0.014],
                fill_color=safe_digits if idx < n_groups - 1 else safe_accent,
                fill_opacity=0.90,
                stroke_width=0,
            )
            bar.set_shade_in_3d(False)
            bar.move_to([start_x + idx * (grp_w + gap_w), -card_h * 0.22, front_z])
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
    """Parameterized unstroked matte 3D block with optional top accent cap."""
    w, h, d = max(0.10, float(width)), max(0.10, float(height)), max(0.06, float(depth))
    body = Prism(
        dimensions=[w, h, d],
        fill_color=color,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    body.set_shade_in_3d(False)
    parts = [body]
    cap = None
    if accent is not None:
        cap_h = max(0.03, min(0.09, h * 0.10))
        cap = Prism(
            dimensions=[w * 1.01, cap_h, d * 1.01],
            fill_color=_ui_color(accent, bg),
            fill_opacity=0.98,
            stroke_width=0,
        )
        cap.set_shade_in_3d(False)
        cap.move_to([0.0, h / 2.0 + cap_h / 2.0 - 0.005, 0.0])
        parts.append(cap)
    mob = VGroup(*parts)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mark_lint_ignore(mob)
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
    """Parameterized unstroked matte 3D pedestal with stepped top deck."""
    w, h, d = max(0.40, float(width)), max(0.08, float(height)), max(0.12, float(depth))
    th = max(0.025, float(top_height))
    base = Prism(
        dimensions=[w, h, d],
        fill_color=color,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    base.set_shade_in_3d(False)
    deck = Prism(
        dimensions=[w * 0.94, th, d * 0.94],
        fill_color=_ui_color(top_color, bg),
        fill_opacity=0.98,
        stroke_width=0,
    )
    deck.set_shade_in_3d(False)
    deck.move_to([0.0, h / 2.0 + th / 2.0 - 0.004, 0.0])
    mob = VGroup(base, deck)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mark_lint_ignore(mob)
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
    """Parameterized unstroked matte 3D architectural tower with front-face floor bands."""
    w, h, d = max(0.30, float(width)), max(0.60, float(height)), max(0.20, float(depth))
    safe_accent = _ui_color(accent, bg)
    body = Prism(
        dimensions=[w, h, d],
        fill_color=color,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    body.set_shade_in_3d(False)
    crown_h = max(0.04, min(0.10, h * 0.05))
    crown = Prism(
        dimensions=[w * 1.03, crown_h, d * 1.03],
        fill_color=safe_accent,
        fill_opacity=0.98,
        stroke_width=0,
    )
    crown.set_shade_in_3d(False)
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
            band = Prism(
                dimensions=[w * 0.74, band_h, 0.016],
                fill_color=safe_accent,
                fill_opacity=0.88,
                stroke_width=0,
            )
            band.set_shade_in_3d(False)
            band.move_to([0.0, cy, front_z])
            bands.add(band)

    mob = VGroup(body, crown, bands)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mark_lint_ignore(mob)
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
    """Parameterized unstroked matte 3D server/storage cabinet with recessed bay slots."""
    w, h, d = max(0.45, float(width)), max(0.70, float(height)), max(0.25, float(depth))
    safe_accent = _ui_color(accent, bg)
    chassis = Prism(
        dimensions=[w, h, d],
        fill_color=color,
        fill_opacity=float(fill_opacity),
        stroke_width=0,
    )
    chassis.set_shade_in_3d(False)
    front_z = d / 2.0 + 0.010

    bays_grp = VGroup()
    n_bays = max(1, int(bays))
    usable_h = h * 0.78
    bay_gap = max(0.03, usable_h * 0.06)
    bay_h = max(0.06, (usable_h - bay_gap * (n_bays - 1)) / n_bays)
    top_y = usable_h / 2.0 - bay_h / 2.0
    for idx in range(n_bays):
        cy = top_y - idx * (bay_h + bay_gap)
        slot = Prism(
            dimensions=[w * 0.82, bay_h, 0.018],
            fill_color=C.SURFACE_DEEP,
            fill_opacity=0.98,
            stroke_width=0,
        )
        slot.set_shade_in_3d(False)
        slot.move_to([0.0, cy, front_z])
        led = Prism(
            dimensions=[max(0.04, w * 0.07), max(0.024, bay_h * 0.24), 0.022],
            fill_color=safe_accent,
            fill_opacity=0.98,
            stroke_width=0,
        )
        led.set_shade_in_3d(False)
        led.move_to([w * 0.31, cy, front_z + 0.008])
        bays_grp.add(VGroup(slot, led))

    mob = VGroup(chassis, bays_grp)
    _apply_tilt(mob, tilt_deg)
    frame_3d_safe(mob)
    mark_lint_ignore(mob)
    mob.chassis = chassis
    mob.bays = bays_grp
    return mob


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
    "tower_3d",
]
