"""Institutional-grade true-3D Manim CE 0.22 component library.

Provides parameterized 3D visual builders using native Manim 3D primitives
(`Prism`, `Sphere`, `Cylinder`, `Torus`, `Surface`, `Line3D`) aligned with:
- `theme.py` institutional palette & WCAG 2.2 AA contrast (`ensure_contrast`)
- Strict `Noto Kufi Arabic` typography (`>= 38pt` floor via `MIN_FONT_SIZE`)
- BiDi-immune percentage readouts (`pct_num()`)
- Bundled duotone SVG icons (`assets/icons/` via `deep_icon()`)
- 80% SMPTE safe-area framing (`SAFE_X`, `SAFE_Y`)

All builders work natively inside `ThreeDScene` (default `tilt_deg=None`) and
also accept `tilt_deg=(rx_deg, ry_deg)` for perspective rendering in a 2D `Scene`.
"""
import math

import numpy as np
from manim import (DOWN, LEFT, ORIGIN, OUT, RIGHT, UP, X_AXIS, Y_AXIS, Cylinder,
                   Line3D, Prism, Rectangle, Sphere, Surface, Torus, VGroup)

from components.badges import (_dark_ui_opacity, big, bignum,
                               fit_arabic_text, pct_num, safe_deep_icon)
from components.layout import (MIN_FONT_SIZE, SAFE_X, SAFE_Y,
                               _text_descendants, fit as _fit_mob,
                               uniform_fit as _uniform_fit)
from components.tokens import (C, WCAG_AA_LARGE, contrast_ratio,
                               ensure_contrast, ui_color as _ui_color)

_DEFAULT_3D_PALETTE = (C.GOLD, C.ACCENT, C.TEAL, C.CORAL, C.VIOLET)
_DUAL_UI_FALLBACKS = (
    C.GOLD, C.GOLD_DEEP, C.TRACK, C.BRONZE, C.BORDER,
    C.SLATE_LIGHT, C.ACCENT, C.INDIGO, C.INK, C.CREAM,
)


def _ui_color_dual(color, bg1, bg2=C.BG):
    """Ensure a non-text UI color meets WCAG SC 1.4.11 (>= 3.0:1) on BOTH bg1 and bg2."""
    for cand in (color, *_DUAL_UI_FALLBACKS):
        if contrast_ratio(cand, bg1) >= WCAG_AA_LARGE and contrast_ratio(cand, bg2) >= WCAG_AA_LARGE:
            return cand
    return _ui_color(color, bg1)


def _boxes_overlap(a, b, pad=0.06):
    """Return True if two mobjects' projected 2D bounding boxes overlap (with padding)."""
    return (
        a.get_left()[0] - pad < b.get_right()[0]
        and a.get_right()[0] + pad > b.get_left()[0]
        and a.get_bottom()[1] - pad < b.get_top()[1]
        and a.get_top()[1] + pad > b.get_bottom()[1]
    )


def _apply_tilt(mob, tilt_deg):
    """Optionally apply (rx_deg, ry_deg) 3D perspective tilt in degrees.

    Rotates around Y_AXIS before X_AXIS so vertical 3D columns and plaque edges
    remain strictly upright (zero sideways lean in 2D orthographic projection).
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
    """Apply backward-compatible 3D pitch while keeping horizontal base plinths/podiums/rails strictly level.

    Drops any Y-axis yaw component so combined (rx, ry) rotations never introduce a
    diagonal slant (sin(rx)*sin(ry)) on horizontal bases, podiums, or plaque trims.
    """
    if not tilt_deg:
        return mob
    rx = float(tilt_deg) if isinstance(tilt_deg, (int, float)) else float(tilt_deg[0])
    if rx:
        mob.rotate(math.radians(rx), axis=X_AXIS)
    return mob


def _fit_height_guarded(mob, max_height, min_font_size=MIN_FONT_SIZE):
    """Scale mob down to fit max_height without dropping text below min_font_size."""
    if max_height is None or max_height <= 0 or mob.height <= 0 or mob.height <= max_height:
        return mob
    desired = max_height / mob.height
    text_items = _text_descendants(mob)
    scale_factor = desired
    if text_items and min_font_size is not None and min_font_size > 0:
        min_pt = min(fs for _, fs in text_items)
        if min_pt * desired < min_font_size:
            floor_scale = min(1.0, float(min_font_size) / min_pt)
            scale_factor = max(desired, floor_scale)
    if scale_factor < 1.0:
        mob.scale(scale_factor)
        for m, fs in text_items:
            m._effective_font_size = fs * scale_factor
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


def _extruded_arc_3d(inner_r, outer_r, depth, start_angle, angle, color,
                     resolution=(10, 32), opacity=0.96):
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


def bar_chart_3d(
    values,
    labels=None,
    colors=None,
    max_value=None,
    bar_width=0.72,
    bar_depth=0.65,
    max_height=3.1,
    spacing=0.56,
    is_percent=False,
    rtl=True,
    base_color=None,
    label_size=38,
    value_size=38,
    tilt_deg=None,
):
    """Institutional 3D extruded column / bar chart with architectural plinth,
    shading, Arabic Noto Kufi Arabic labels, and BiDi-safe numeric/percentage callouts."""
    if not values:
        raise ValueError("bar_chart_3d requires at least one numeric value")

    n = len(values)
    numeric_vals = []
    raw_texts = []
    for v in values:
        s = str(v)
        raw_texts.append(s)
        clean = s.replace("%", "").replace("٪", "").replace(",", "").strip()
        numeric_vals.append(float(clean))

    ceiling = float(max_value) if max_value is not None else max(max(numeric_vals), 1e-6)
    palette = colors if colors else _DEFAULT_3D_PALETTE
    plinth_color = base_color or C.SURFACE
    trim_color = _ui_color_dual(C.GOLD, plinth_color, C.BG)

    safe_label_pt = max(MIN_FONT_SIZE, int(label_size))
    safe_val_pt = max(MIN_FONT_SIZE, int(value_size))
    label_fg = ensure_contrast(C.CREAM, C.BG)

    # Pre-measure Arabic x-axis labels so sibling labels share a uniform mobile-readable size
    raw_label_mobs = {}
    if labels:
        for idx in range(min(n, len(labels))):
            if labels[idx]:
                raw_label_mobs[idx] = big(str(labels[idx]), size=safe_label_pt, color=label_fg)

    step = bar_width + spacing
    if raw_label_mobs and n > 1:
        max_raw_w = max(m.width for m in raw_label_mobs.values())
        max_span = max(2.0, 2.0 * SAFE_X - 1.40)
        max_step = max(step, (max_span - bar_width) / (n - 1))
        desired_step = max_raw_w / 0.88
        step = max(step, min(max_step, desired_step))

    if raw_label_mobs:
        max_lbl_w = max(0.85, step * 0.88)
        _uniform_fit(list(raw_label_mobs.values()), max_width=max_lbl_w, min_font_size=MIN_FONT_SIZE)

    total_span = bar_width + (n - 1) * step
    plinth_w = total_span + 0.90
    plinth_h = 0.24
    plinth_d = bar_depth + 0.50

    plinth = Prism(
        dimensions=[plinth_w, plinth_h, plinth_d],
        fill_color=plinth_color,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    )
    plinth_trim = Prism(
        dimensions=[plinth_w, 0.05, plinth_d],
        fill_color=trim_color,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    )
    plinth_trim.move_to([0.0, plinth_h / 2.0 + 0.026, 0.0])
    base_grp = VGroup(plinth, plinth_trim)

    bars_grp = VGroup()
    callouts_grp = VGroup()
    labels_grp = VGroup()

    base_top_y = plinth_h / 2.0 + 0.052
    start_x = total_span / 2.0 - bar_width / 2.0 if rtl else -total_span / 2.0 + bar_width / 2.0
    direction = -1.0 if rtl else 1.0

    callout_specs = []
    for idx, (val, raw_s) in enumerate(zip(numeric_vals, raw_texts)):
        frac = max(0.06, min(1.0, val / ceiling))
        h = max(0.28, max_height * frac)
        col_color = _ui_color(palette[idx % len(palette)], C.BG)
        x = start_x + direction * idx * step

        column = Prism(
            dimensions=[bar_width, h, bar_depth],
            fill_color=col_color,
            fill_opacity=1.0,
            stroke_color=col_color,
            stroke_width=0,
        )
        column.move_to([x, base_top_y + h / 2.0, 0.0])

        cap = Prism(
            dimensions=[bar_width, 0.05, bar_depth],
            fill_color=C.CREAM,
            fill_opacity=1.0,
            stroke_width=0,
        )
        cap.move_to([x, base_top_y + h + 0.027, 0.0])
        bar_item = VGroup(column, cap)
        bars_grp.add(bar_item)

        use_pct = is_percent or ("%" in raw_s) or ("٪" in raw_s)
        callout_color = ensure_contrast(col_color, C.BG, large=False)
        if use_pct:
            val_mob = pct_num(raw_s, size=safe_val_pt, color=callout_color)
        else:
            val_mob = bignum(raw_s, size=safe_val_pt, color=callout_color)
        callout_specs.append((bar_item, val_mob))

    # Apply level-preserving 3D pitch FIRST so base plinth stays horizontal and callouts use post-tilt bounds
    geom_grp = VGroup(base_grp, bars_grp)
    geom_grp.move_to([0.0, 0.0, 0.0])
    _apply_level_tilt(geom_grp, tilt_deg)

    front_z = geom_grp.get_z() + geom_grp.depth / 2.0 + 0.08
    min_callout_clearance = 0.34
    for bar_item, val_mob in callout_specs:
        bar_top = bar_item.get_top()
        val_mob.move_to([bar_top[0], bar_top[1] + min_callout_clearance + val_mob.height / 2.0, front_z])
        callouts_grp.add(val_mob)

    if raw_label_mobs:
        # Check post-tilt projected horizontal spacing so tilted bars never crowd sibling labels
        bar_xs = sorted(float(b.get_center()[0]) for b in bars_grp.submobjects)
        if len(bar_xs) > 1:
            post_step = min(bar_xs[i + 1] - bar_xs[i] for i in range(len(bar_xs) - 1))
            max_post_lbl_w = max(0.75, post_step * 0.88)
            _uniform_fit(list(raw_label_mobs.values()), max_width=max_post_lbl_w, min_font_size=MIN_FONT_SIZE)
        base_bot_y = base_grp.get_bottom()[1]
        max_lbl_h = max(m.height for m in raw_label_mobs.values())
        lbl_cy = base_bot_y - 0.34 - max_lbl_h / 2.0
        for idx, lbl_mob in raw_label_mobs.items():
            bar_cx = bars_grp.submobjects[idx].get_center()[0]
            lbl_mob.move_to([bar_cx, lbl_cy, front_z])
            labels_grp.add(lbl_mob)

    chart = VGroup(base_grp, bars_grp, callouts_grp, labels_grp)
    chart.move_to([0.0, 0.0, 0.0])
    frame_3d_safe(chart)

    # Guarantee >= 0.28 scene-unit post-tilt clearance above bars and below plinth even after scaling
    for bar_item, val_mob in zip(bars_grp.submobjects, callouts_grp.submobjects):
        gap = val_mob.get_bottom()[1] - bar_item.get_top()[1]
        if gap < 0.28:
            val_mob.shift(UP * (0.28 - gap + 0.01))

    if labels_grp.submobjects:
        base_bot_after = base_grp.get_bottom()[1]
        lbl_top_after = max(m.get_top()[1] for m in labels_grp.submobjects)
        bot_gap = base_bot_after - lbl_top_after
        if bot_gap < 0.28:
            labels_grp.shift(DOWN * (0.28 - bot_gap + 0.01))

    chart.base = base_grp
    chart.bars = bars_grp
    chart.callouts = callouts_grp
    chart.labels = labels_grp
    return chart


column_chart_3d = bar_chart_3d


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

    core = Cylinder(
        radius=inner_radius * 0.92,
        height=depth * 0.40,
        direction=OUT,
        resolution=(1, 24),
        fill_color=C.BG,
        fill_opacity=1.0,
        checkerboard_colors=[C.BG, C.BG],
        stroke_width=0,
    )

    readout_text = str(center_label) if center_label is not None else str(round(frac * 100))
    readout_color = ensure_contrast(arc_color, C.BG, large=True)
    readout = pct_num(readout_text, size=max(MIN_FONT_SIZE, int(label_size)), color=readout_color)
    max_inner = inner_radius * 1.55
    _fit_mob(readout, max_width=max_inner, min_font_size=MIN_FONT_SIZE)
    readout.move_to([0.0, 0.0, depth * 0.45])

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


def orbital_network_3d(
    center_label,
    node_labels,
    orbit_radius=2.30,
    center_radius=0.56,
    node_radius=0.28,
    center_color=None,
    node_colors=None,
    center_icon=None,
    node_icons=None,
    ring_tilt_deg=26.0,
    label_size=38,
):
    """True-3D orbital network with central Sphere hub, tilted Torus orbit,
    3D satellite Spheres, Line3D connectors, optional bundled SVG icons, and Arabic labels."""
    if not node_labels:
        raise ValueError("orbital_network_3d requires at least one satellite node label")

    hub_color = _ui_color(center_color or C.ACCENT, C.BG)
    orbit_color = _ui_color(C.GOLD, C.BG)
    palette = node_colors if node_colors else _DEFAULT_3D_PALETTE
    safe_pt = max(MIN_FONT_SIZE, int(label_size))
    label_fg = ensure_contrast(C.CREAM, C.BG)

    hub = Sphere(
        radius=center_radius,
        resolution=(14, 24),
        fill_color=hub_color,
        fill_opacity=_dark_ui_opacity(hub_color, 0.96),
        checkerboard_colors=[hub_color, hub_color],
        stroke_width=0,
    )

    orbit_ring = Torus(
        major_radius=orbit_radius,
        minor_radius=0.045,
        resolution=(12, 36),
        fill_color=orbit_color,
        fill_opacity=_dark_ui_opacity(orbit_color, 0.82),
        checkerboard_colors=[orbit_color, orbit_color],
        stroke_width=0,
    )
    tilt_rad = math.radians(ring_tilt_deg)
    orbit_ring.rotate(tilt_rad, axis=X_AXIS)

    nodes_grp = VGroup()
    connectors_grp = VGroup()
    icons_grp = VGroup()
    labels_grp = VGroup()

    if center_icon:
        c_ic = safe_deep_icon(center_icon, orbit_color, hub_color, height=center_radius * 1.15)
        c_ic.move_to([0.0, 0.0, center_radius + 0.08])
        icons_grp.add(c_ic)

    n = len(node_labels)
    sat_label_mobs = []
    sat_entries = []
    for i, n_lbl in enumerate(node_labels):
        angle = math.pi / 2.0 - (2.0 * math.pi * i / n)
        x = orbit_radius * math.cos(angle)
        y_flat = orbit_radius * math.sin(angle)
        y = y_flat * math.cos(tilt_rad)
        z = y_flat * math.sin(tilt_rad)
        pos = np.array([x, y, z])

        n_col = _ui_color(palette[i % len(palette)], C.BG)
        sat = Sphere(
            radius=node_radius,
            resolution=(12, 20),
            fill_color=n_col,
            fill_opacity=_dark_ui_opacity(n_col, 0.96),
            checkerboard_colors=[n_col, n_col],
            stroke_width=0,
        ).move_to(pos)
        nodes_grp.add(sat)

        conn = Line3D(
            start=np.array([0.0, 0.0, 0.0]),
            end=pos,
            thickness=0.028,
            color=n_col,
        )
        connectors_grp.add(conn)

        if node_icons and i < len(node_icons) and node_icons[i]:
            n_ic = safe_deep_icon(node_icons[i], C.CREAM, n_col, height=node_radius * 1.15)
            n_ic.move_to(pos + np.array([0.0, 0.0, node_radius + 0.06]))
            icons_grp.add(n_ic)

        if n_lbl:
            lbl = big(str(n_lbl), size=safe_pt, color=label_fg)
            sat_label_mobs.append(lbl)
            sat_entries.append((sat, pos, lbl))

    # Normalize satellite label scaling uniformly so peer labels keep mobile-readable parity
    if sat_label_mobs:
        _uniform_fit(sat_label_mobs, max_width=2.4, min_font_size=MIN_FONT_SIZE)

    compact_ring = orbit_radius <= 1.85
    for sat, pos, lbl in sat_entries:
        x, y, z = float(pos[0]), float(pos[1]), float(pos[2])
        if compact_ring:
            if abs(x) > orbit_radius * 0.35:
                lbl.next_to(sat, DOWN if y <= 0 else UP, buff=0.08)
                lbl.shift((RIGHT if x > 0 else LEFT) * 0.62)
            else:
                lbl.next_to(sat, UP if y >= 0 else DOWN, buff=0.08)
        elif abs(x) > orbit_radius * 0.35:
            lbl.next_to(sat, RIGHT if x > 0 else LEFT, buff=0.24)
            if abs(y) > orbit_radius * 0.25:
                lbl.shift((UP if y > 0 else DOWN) * 0.14)
        else:
            lbl.next_to(sat, UP if y >= 0 else DOWN, buff=0.26)
        lbl.set_z(z + node_radius + 0.08)
        labels_grp.add(lbl)

    # Resolve any residual pairwise label collisions on dense mobile rings
    for i in range(len(sat_label_mobs)):
        for j in range(i + 1, len(sat_label_mobs)):
            a, b = sat_label_mobs[i], sat_label_mobs[j]
            if _boxes_overlap(a, b, pad=0.08):
                dy = (a.get_top()[1] - b.get_bottom()[1] + 0.12) if a.get_center()[1] >= b.get_center()[1] else (b.get_top()[1] - a.get_bottom()[1] + 0.12)
                if a.get_center()[1] >= b.get_center()[1]:
                    a.shift(UP * (dy * 0.5))
                    b.shift(DOWN * (dy * 0.5))
                else:
                    b.shift(UP * (dy * 0.5))
                    a.shift(DOWN * (dy * 0.5))

    if center_label:
        c_lbl = big(str(center_label), size=safe_pt, color=label_fg)
        if compact_ring:
            ring_bot_y = min(
                [orbit_ring.get_bottom()[1], hub.get_bottom()[1]]
                + [m.get_bottom()[1] for m in nodes_grp.submobjects]
            )
            c_lbl.move_to([0.0, ring_bot_y - 0.14 - c_lbl.height / 2.0, center_radius + 0.08])
            # If center_label collides with any satellite label or node, drop below all of them
            if any(_boxes_overlap(c_lbl, m, pad=0.04) for m in labels_grp.submobjects) or any(
                _boxes_overlap(c_lbl, n, pad=0.04) for n in nodes_grp.submobjects
            ):
                lowest_y = min(
                    [ring_bot_y] + [m.get_bottom()[1] for m in labels_grp.submobjects]
                )
                c_lbl.move_to([0.0, lowest_y - 0.16 - c_lbl.height / 2.0, center_radius + 0.08])
        else:
            lowest_y = min(
                [orbit_ring.get_bottom()[1]]
                + [m.get_bottom()[1] for m in nodes_grp.submobjects]
                + [m.get_bottom()[1] for m in labels_grp.submobjects]
            )
            c_lbl.move_to([0.0, lowest_y - 0.34 - c_lbl.height / 2.0, center_radius + 0.08])
        labels_grp.add(c_lbl)

    network = VGroup(orbit_ring, connectors_grp, hub, nodes_grp, icons_grp, labels_grp)
    frame_3d_safe(network)

    network.hub = hub
    network.orbit_ring = orbit_ring
    network.nodes = nodes_grp
    network.connectors = connectors_grp
    network.icons = icons_grp
    network.labels = labels_grp
    return network


def institutional_plaque_3d(
    title,
    subtitle=None,
    value_text=None,
    is_percent=False,
    icon_name=None,
    width=5.8,
    height=2.8,
    depth=0.38,
    accent=None,
    body_color=None,
    title_size=46,
    subtitle_size=38,
    value_size=64,
    tilt_deg=None,
    aligned_edge=None,
):
    """Multi-layered 3D institutional plaque with beveled Prism slab, metallic
    accent trims, optional bundled duotone icon, KPI readout, and Arabic typography."""
    slab_color = body_color or C.SURFACE
    trim_color = _ui_color_dual(accent or C.GOLD, slab_color, C.BG)
    # Clamp extrusion depth so over-extruded 3D plaques never project over or clip Arabic labels
    safe_depth = min(max(0.12, float(depth)), 0.42)
    eff_aligned_edge = aligned_edge if aligned_edge is not None else (ORIGIN if value_text is not None else RIGHT)
    is_right = bool(
        eff_aligned_edge is RIGHT
        or (hasattr(eff_aligned_edge, "__len__") and eff_aligned_edge[0] > 0.5)
    )

    content_parts = []
    max_inner = width - 0.90
    if icon_name:
        content_parts.append(safe_deep_icon(icon_name, trim_color, slab_color, height=0.62))

    if value_text is not None:
        vs = str(value_text)
        use_pct = is_percent or ("%" in vs) or ("٪" in vs)
        v_col = ensure_contrast(trim_color, slab_color, large=True)
        v_mob = pct_num(vs, size=max(MIN_FONT_SIZE, int(value_size)), color=v_col) if use_pct else bignum(vs, size=max(MIN_FONT_SIZE, int(value_size)), color=v_col)
        _fit_mob(v_mob, max_width=max_inner, min_font_size=MIN_FONT_SIZE)
        content_parts.append(v_mob)

    t_fg = ensure_contrast(C.CREAM, slab_color)
    t_mob = fit_arabic_text(
        str(title), max_width=max_inner, size=max(MIN_FONT_SIZE, int(title_size)),
        color=t_fg, max_lines=2, aligned_edge=eff_aligned_edge,
    )
    content_parts.append(t_mob)

    if subtitle:
        s_fg = ensure_contrast(C.TEXT_MUTED, slab_color)
        s_mob = fit_arabic_text(
            str(subtitle), max_width=max_inner, size=max(MIN_FONT_SIZE, int(subtitle_size)),
            color=s_fg, max_lines=2, aligned_edge=eff_aligned_edge,
        )
        content_parts.append(s_mob)

    content_grp = VGroup(*content_parts).arrange(DOWN, buff=0.18, aligned_edge=eff_aligned_edge)
    max_inner_h = max(0.6, height - 0.60)
    _fit_height_guarded(content_grp, max_inner_h, min_font_size=MIN_FONT_SIZE)
    eff_width = max(float(width), float(content_grp.width) + 0.80)
    eff_height = max(float(height), float(content_grp.height) + 0.68)
    content_x = (eff_width / 2.0 - 0.44 - content_grp.width / 2.0) if is_right else 0.0
    content_grp.move_to([content_x, 0.0, safe_depth / 2.0 + 0.05])

    # Non-overlapping Z-planes eliminate Cairo z-fighting and notched corners when tilted
    back_d = safe_depth * 0.36
    back_plinth = Prism(
        dimensions=[eff_width + 0.08, eff_height + 0.08, back_d],
        fill_color=C.SHADOW,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    ).move_to([0.0, 0.0, -safe_depth / 2.0 - back_d / 2.0 - 0.004])

    # Unstroked opaque 3D extrusion body prevents 2D Cairo back-face wireframe bleed when tilted
    main_slab = Prism(
        dimensions=[eff_width, eff_height, safe_depth],
        fill_color=slab_color,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    )

    front_border = Rectangle(
        width=max(0.2, eff_width - 0.08),
        height=max(0.2, eff_height - 0.08),
        fill_opacity=0.0,
        stroke_color=trim_color,
        stroke_width=1.8,
        stroke_opacity=1.0,
    ).move_to([0.0, 0.0, safe_depth / 2.0 + 0.008])

    top_trim = Prism(
        dimensions=[eff_width, 0.08, safe_depth],
        fill_color=trim_color,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    ).move_to([0.0, eff_height / 2.0 + 0.042, 0.0])

    bot_trim = Prism(
        dimensions=[eff_width, 0.06, safe_depth],
        fill_color=trim_color,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    ).move_to([0.0, -eff_height / 2.0 - 0.032, 0.0])

    slab_grp = VGroup(back_plinth, main_slab)
    trim_grp = VGroup(top_trim, bot_trim, front_border)

    plaque = VGroup(slab_grp, trim_grp, content_grp)
    _apply_level_tilt(plaque, tilt_deg)
    # After 3D tilt, verify Arabic content clears top_trim and bot_trim in projected 2D Y
    clear_top = top_trim.get_bottom()[1] - 0.06
    clear_bot = bot_trim.get_top()[1] + 0.06
    avail_h = clear_top - clear_bot
    if avail_h > 0.2 and (content_grp.get_top()[1] > clear_top or content_grp.get_bottom()[1] < clear_bot):
        _fit_height_guarded(content_grp, avail_h, min_font_size=MIN_FONT_SIZE)
        content_grp.set_y((clear_top + clear_bot) / 2.0)
    frame_3d_safe(plaque)

    plaque.slab = slab_grp
    plaque.trim = trim_grp
    plaque.content = content_grp
    return plaque


def building_tower_3d(
    label=None,
    floors=5,
    width=1.75,
    depth=1.35,
    floor_height=0.40,
    accent=None,
    body_color=None,
    icon_name=None,
    label_size=38,
    tilt_deg=None,
):
    """Multi-tiered 3D architectural institutional tower with podium, floor
    cornice bands, roof crown, optional bundled SVG emblem, and Arabic label."""
    floors = max(1, int(floors))
    tower_color = body_color or C.SURFACE
    trim_color = _ui_color(accent or C.GOLD, C.BG)

    podium_h = 0.14
    podium = Prism(
        dimensions=[width * 1.04, podium_h, depth * 1.04],
        fill_color=C.INDIGO,
        fill_opacity=1.0,
        stroke_color=trim_color,
        stroke_width=0,
    )

    tiers_grp = VGroup()
    cur_y = podium_h / 2.0
    for _ in range(floors):
        block = Prism(
            dimensions=[width, floor_height * 0.90, depth],
            fill_color=tower_color,
            fill_opacity=1.0,
            stroke_color=trim_color,
            stroke_width=0,
        )
        block.move_to([0.0, cur_y + floor_height * 0.45, 0.0])

        band = Prism(
            dimensions=[width * 1.01, floor_height * 0.06, depth * 1.01],
            fill_color=trim_color,
            fill_opacity=1.0,
            stroke_width=0,
        )
        band.move_to([0.0, cur_y + floor_height * 0.94, 0.0])

        tiers_grp.add(VGroup(block, band))
        cur_y += floor_height

    crown = Prism(
        dimensions=[width, 0.08, depth],
        fill_color=trim_color,
        fill_opacity=1.0,
        stroke_width=0,
    )
    crown.move_to([0.0, cur_y + 0.04, 0.0])

    parts = [podium, tiers_grp, crown]

    emblem_mob = None
    if icon_name:
        emblem_mob = safe_deep_icon(icon_name, trim_color, C.BG, height=0.78)
        emblem_mob.move_to([0.0, cur_y + 0.56, depth * 0.38])
        parts.append(emblem_mob)

    label_mob = None
    if label:
        label_mob = big(
            str(label),
            size=max(MIN_FONT_SIZE, int(label_size)),
            color=ensure_contrast(C.CREAM, C.BG),
        )
        label_mob.move_to([0.0, -podium_h / 2.0 - 0.42, depth * 0.68])
        parts.append(label_mob)

    tower = VGroup(*parts)
    tower.move_to([0.0, 0.0, 0.0])
    _apply_level_tilt(tower, tilt_deg)
    frame_3d_safe(tower)

    tower.podium = podium
    tower.tiers = tiers_grp
    tower.crown = crown
    tower.emblem = emblem_mob
    tower.label_mob = label_mob
    return tower


plaque_3d = institutional_plaque_3d


__all__ = [
    "frame_3d_safe",
    "bar_chart_3d",
    "column_chart_3d",
    "radial_gauge_3d",
    "arc_gauge_3d",
    "orbital_network_3d",
    "institutional_plaque_3d",
    "plaque_3d",
    "building_tower_3d",
]
