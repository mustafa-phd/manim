"""Institutional-grade true-3D Manim CE 0.22 component library for template projects.

Provides parameterized 3D visual builders using native Manim 3D primitives
(``Prism``, ``Sphere``, ``Cylinder``, ``Torus``, ``Surface``, ``Line3D``) aligned with:
  - ``template/brand/theme.py`` WCAG 2.2 AA palette tokens (``C``, ``ensure_contrast``)
  - WCAG 2.2 SC 1.4.11 non-text graphical contrast (>= 3.0:1 via ``C.TRACK`` & ``C.BORDER``)
  - Strict ``Noto Kufi Arabic`` typography (>= 38pt floor via ``SIZE.minimum``)
  - BiDi-immune percentage readouts (``pct_num()`` from ``components.py``)
  - 80% SMPTE safe-area framing (``SAFE_X``, ``SAFE_Y``)

Headless-safe: this module can be imported for static inspection/testing without Manim
installed; 3D builder functions resolve Manim classes at call time.
"""
from __future__ import annotations

import math

try:
    from .theme import AR_FONT, C, SAFE_X, SAFE_Y, SIZE, ensure_contrast, require_canonical_font
except ImportError:
    from theme import AR_FONT, C, SAFE_X, SAFE_Y, SIZE, ensure_contrast, require_canonical_font

MIN_FONT_SIZE = SIZE.minimum
_DEFAULT_3D_PALETTE = tuple(C.DATA[:5])


def _manim():
    """Import Manim 3D primitives lazily so module import stays headless-safe."""
    import manim as m

    return m


def _ar_label(text: str, font_size: int, color: str):
    """Build an Arabic label using template arabic_text.ar() in strict Noto Kufi Arabic."""
    from arabic_text import ar

    require_canonical_font(AR_FONT)
    return ar(str(text), size=max(MIN_FONT_SIZE, int(font_size)), color=color)


def _numeric_label(value: str, font_size: int, color: str, is_percent: bool = False):
    """Build a BiDi-immune percentage or numeric readout in strict Noto Kufi Arabic."""
    require_canonical_font(AR_FONT)
    safe_pt = max(MIN_FONT_SIZE, int(font_size))
    if is_percent:
        try:
            from .components import pct_num
        except ImportError:
            from components import pct_num
        return pct_num(str(value), font_size=safe_pt, color=color, mark_color=color)
    from arabic_text import ar

    return ar(str(value), size=safe_pt, color=color, allow_latin=True)


def _vec3(x: float, y: float, z: float):
    """Return a 3D coordinate vector (numpy ndarray when available, else list)."""
    try:
        import numpy as np

        return np.array([x, y, z], dtype=float)
    except ImportError:
        return [float(x), float(y), float(z)]


def _apply_tilt(mob, tilt_deg):
    """Optionally apply (rx_deg, ry_deg) 3D perspective tilt in degrees."""
    if not tilt_deg:
        return mob
    m = _manim()
    if isinstance(tilt_deg, (int, float)):
        rx, ry = float(tilt_deg), 0.0
    else:
        rx, ry = float(tilt_deg[0]), float(tilt_deg[1])
    if rx:
        mob.rotate(math.radians(rx), axis=m.X_AXIS)
    if ry:
        mob.rotate(math.radians(ry), axis=m.Y_AXIS)
    return mob


def frame_3d_safe(mob, safe_x: float = SAFE_X, safe_y: float = SAFE_Y):
    """Scale mob down proportionally only if its projected XY extent exceeds 80% SMPTE safe bounds."""
    max_w = 2.0 * safe_x
    max_h = 2.0 * safe_y
    if mob.width > max_w and mob.width > 0:
        mob.scale(max_w / mob.width)
    if mob.height > max_h and mob.height > 0:
        mob.scale(max_h / mob.height)
    return mob


def _extruded_arc_3d(
    inner_r: float,
    outer_r: float,
    depth: float,
    start_angle: float,
    angle: float,
    color: str,
    resolution: tuple[int, int] = (10, 32),
    opacity: float = 0.96,
):
    """Parametric true-3D extruded annular arc shell with smooth shading normals."""
    m = _manim()
    r_mid = (inner_r + outer_r) / 2.0
    r_rad = max(0.02, (outer_r - inner_r) / 2.0)
    z_rad = max(0.02, depth / 2.0)

    def _surf(u, v):
        r = r_mid + r_rad * math.cos(v)
        z = z_rad * math.sin(v)
        return _vec3(r * math.cos(u), r * math.sin(u), z)

    u0, u1 = (start_angle, start_angle + angle)
    if u0 > u1:
        u0, u1 = u1, u0

    return m.Surface(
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
    bar_width: float = 0.72,
    bar_depth: float = 0.65,
    max_height: float = 3.1,
    spacing: float = 0.56,
    is_percent: bool = False,
    rtl: bool = True,
    base_color: str | None = None,
    label_size: int = 38,
    value_size: int = 38,
    tilt_deg=None,
):
    """Institutional 3D extruded column / bar chart with architectural plinth,
    WCAG 2.2 AA contrast tokens, Arabic Noto Kufi Arabic labels, and BiDi-safe callouts."""
    if not values:
        raise ValueError("bar_chart_3d requires at least one numeric value")

    m = _manim()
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
    border_color = ensure_contrast(C.BORDER, C.BG, large=True, fallbacks=(C.BORDER, C.ACCENT, C.TEXT))

    total_span = n * bar_width + (n - 1) * spacing
    plinth_w = total_span + 0.90
    plinth_h = 0.24
    plinth_d = bar_depth + 0.50

    plinth = m.Prism(
        dimensions=[plinth_w, plinth_h, plinth_d],
        fill_color=plinth_color,
        fill_opacity=0.96,
        stroke_color=border_color,
        stroke_width=1.4,
    )
    plinth_trim = m.Prism(
        dimensions=[plinth_w * 0.98, 0.05, plinth_d * 1.02],
        fill_color=C.WARN,
        fill_opacity=0.92,
        stroke_width=0,
    )
    plinth_trim.move_to([0.0, plinth_h / 2.0 + 0.025, 0.0])
    base_grp = m.VGroup(plinth, plinth_trim)

    bars_grp = m.VGroup()
    callouts_grp = m.VGroup()
    labels_grp = m.VGroup()

    base_top_y = plinth_h / 2.0 + 0.05
    step = bar_width + spacing
    start_x = total_span / 2.0 - bar_width / 2.0 if rtl else -total_span / 2.0 + bar_width / 2.0
    direction = -1.0 if rtl else 1.0

    safe_label_pt = max(MIN_FONT_SIZE, int(label_size))
    safe_val_pt = max(MIN_FONT_SIZE, int(value_size))
    label_fg = ensure_contrast(C.TEXT, C.BG)

    for idx, (val, raw_s) in enumerate(zip(numeric_vals, raw_texts)):
        frac = max(0.06, min(1.0, val / ceiling))
        h = max(0.28, max_height * frac)
        col_color = ensure_contrast(palette[idx % len(palette)], C.BG, large=True)
        x = start_x + direction * idx * step

        column = m.Prism(
            dimensions=[bar_width, h, bar_depth],
            fill_color=col_color,
            fill_opacity=0.96,
            stroke_color=border_color,
            stroke_width=1.0,
        )
        column.move_to([x, base_top_y + h / 2.0, 0.0])

        cap = m.Prism(
            dimensions=[bar_width * 0.92, 0.06, bar_depth * 0.92],
            fill_color=C.TEXT,
            fill_opacity=0.88,
            stroke_width=0,
        )
        cap.move_to([x, base_top_y + h + 0.03, 0.0])
        bars_grp.add(m.VGroup(column, cap))

        use_pct = is_percent or ("%" in raw_s) or ("٪" in raw_s)
        callout_color = ensure_contrast(col_color, C.BG, large=False)
        val_mob = _numeric_label(raw_s, font_size=safe_val_pt, color=callout_color, is_percent=use_pct)
        val_mob.move_to([x, base_top_y + h + 0.36, bar_depth / 2.0 + 0.05])
        callouts_grp.add(val_mob)

        if labels and idx < len(labels) and labels[idx]:
            lbl_mob = _ar_label(str(labels[idx]), font_size=safe_label_pt, color=label_fg)
            max_lbl_w = step * 0.82
            if lbl_mob.width > max_lbl_w and lbl_mob.width > 0:
                lbl_mob.scale(max_lbl_w / lbl_mob.width)
            lbl_mob.move_to([x, -plinth_h / 2.0 - 0.42, bar_depth / 2.0 + 0.08])
            labels_grp.add(lbl_mob)

    chart = m.VGroup(base_grp, bars_grp, callouts_grp, labels_grp)
    chart.move_to([0.0, 0.0, 0.0])
    _apply_tilt(chart, tilt_deg)
    frame_3d_safe(chart)

    chart.base = base_grp
    chart.bars = bars_grp
    chart.callouts = callouts_grp
    chart.labels = labels_grp
    return chart


column_chart_3d = bar_chart_3d


def radial_gauge_3d(
    fraction: float,
    outer_radius: float = 1.65,
    inner_radius: float = 1.18,
    depth: float = 0.38,
    color: str | None = None,
    track_color: str | None = None,
    center_label=None,
    subtitle=None,
    label_size: int = 52,
    subtitle_size: int = 38,
    resolution: tuple[int, int] = (10, 32),
    clockwise: bool = True,
    tilt_deg=None,
):
    """True-3D extruded radial / arc gauge with WCAG 2.2 SC 1.4.11 compliant track
    (defaults to ``C.TRACK`` >= 3.0:1) and BiDi-immune percentage readout."""
    m = _manim()
    frac = max(0.01, min(1.0, float(fraction)))
    arc_color = ensure_contrast(color or C.WARN, C.BG, large=True)
    ring_track_color = ensure_contrast(
        track_color or C.TRACK,
        C.BG,
        large=True,
        fallbacks=(C.TRACK, C.BORDER, C.TEXT_MUTED),
    )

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
            opacity=0.92,
        )
    else:
        track = m.VGroup()

    active_arc = _extruded_arc_3d(
        inner_r=inner_radius - 0.02,
        outer_r=outer_radius + 0.02,
        depth=depth * 1.15,
        start_angle=math.pi / 2.0,
        angle=sweep,
        color=arc_color,
        resolution=resolution,
        opacity=0.98,
    )

    core = m.Cylinder(
        radius=inner_radius * 0.92,
        height=depth * 0.40,
        direction=m.OUT,
        resolution=(1, 24),
        fill_color=C.BG,
        fill_opacity=0.96,
        checkerboard_colors=[C.BG, C.BG],
        stroke_width=0,
    )

    readout_text = str(center_label) if center_label is not None else str(round(frac * 100))
    readout_color = ensure_contrast(arc_color, C.BG, large=False)
    readout = _numeric_label(
        readout_text,
        font_size=max(MIN_FONT_SIZE, int(label_size)),
        color=readout_color,
        is_percent=True,
    )
    max_inner = inner_radius * 1.55
    if readout.width > max_inner and readout.width > 0:
        readout.scale(max_inner / readout.width)
    readout.move_to([0.0, 0.0, depth * 0.45])

    parts = [track, active_arc, core, readout]
    sub_mob = None
    if subtitle:
        sub_mob = _ar_label(
            str(subtitle),
            font_size=max(MIN_FONT_SIZE, int(subtitle_size)),
            color=ensure_contrast(C.TEXT, C.BG),
        )
        sub_mob.move_to([0.0, -outer_radius - 0.48, depth * 0.35])
        parts.append(sub_mob)

    gauge = m.VGroup(*parts)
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
    orbit_radius: float = 2.30,
    center_radius: float = 0.56,
    node_radius: float = 0.28,
    center_color: str | None = None,
    node_colors=None,
    ring_tilt_deg: float = 26.0,
    label_size: int = 38,
):
    """True-3D orbital network with central Sphere hub, tilted Torus orbit,
    3D satellite Spheres, Line3D connectors, and Arabic Noto Kufi Arabic labels."""
    if not node_labels:
        raise ValueError("orbital_network_3d requires at least one satellite node label")

    m = _manim()
    hub_color = ensure_contrast(center_color or C.ACCENT, C.BG, large=True)
    palette = node_colors if node_colors else _DEFAULT_3D_PALETTE
    safe_pt = max(MIN_FONT_SIZE, int(label_size))
    label_fg = ensure_contrast(C.TEXT, C.BG)

    hub = m.Sphere(
        radius=center_radius,
        resolution=(14, 24),
        fill_color=hub_color,
        fill_opacity=0.96,
        checkerboard_colors=[hub_color, hub_color],
        stroke_width=0,
    )

    orbit_ring = m.Torus(
        major_radius=orbit_radius,
        minor_radius=0.045,
        resolution=(12, 36),
        fill_color=C.WARN,
        fill_opacity=0.86,
        checkerboard_colors=[C.WARN, C.WARN],
        stroke_width=0,
    )
    tilt_rad = math.radians(ring_tilt_deg)
    orbit_ring.rotate(tilt_rad, axis=m.X_AXIS)

    nodes_grp = m.VGroup()
    connectors_grp = m.VGroup()
    labels_grp = m.VGroup()

    if center_label:
        c_lbl = _ar_label(str(center_label), font_size=safe_pt, color=label_fg)
        c_lbl.move_to([0.0, -center_radius - 0.36, center_radius + 0.08])
        labels_grp.add(c_lbl)

    n = len(node_labels)
    for i, n_lbl in enumerate(node_labels):
        angle = math.pi / 2.0 - (2.0 * math.pi * i / n)
        x = orbit_radius * math.cos(angle)
        y_flat = orbit_radius * math.sin(angle)
        y = y_flat * math.cos(tilt_rad)
        z = y_flat * math.sin(tilt_rad)
        pos = _vec3(x, y, z)

        n_col = ensure_contrast(palette[i % len(palette)], C.BG, large=True)
        sat = m.Sphere(
            radius=node_radius,
            resolution=(12, 20),
            fill_color=n_col,
            fill_opacity=0.96,
            checkerboard_colors=[n_col, n_col],
            stroke_width=0,
        ).move_to(pos)
        nodes_grp.add(sat)

        conn = m.Line3D(
            start=_vec3(0.0, 0.0, 0.0),
            end=pos,
            thickness=0.028,
            color=n_col,
        )
        connectors_grp.add(conn)

        if n_lbl:
            lbl = _ar_label(str(n_lbl), font_size=safe_pt, color=label_fg)
            if lbl.width > 2.4 and lbl.width > 0:
                lbl.scale(2.4 / lbl.width)
            y_off = (node_radius + 0.34) * (1.0 if y >= 0 else -1.0)
            lbl.move_to([x, y + y_off, z + node_radius + 0.08])
            labels_grp.add(lbl)

    network = m.VGroup(orbit_ring, connectors_grp, hub, nodes_grp, labels_grp)
    frame_3d_safe(network)

    network.hub = hub
    network.orbit_ring = orbit_ring
    network.nodes = nodes_grp
    network.connectors = connectors_grp
    network.labels = labels_grp
    return network


def institutional_plaque_3d(
    title,
    subtitle=None,
    value_text=None,
    is_percent: bool = False,
    width: float = 5.8,
    height: float = 2.8,
    depth: float = 0.38,
    accent: str | None = None,
    body_color: str | None = None,
    title_size: int = 46,
    subtitle_size: int = 38,
    value_size: int = 64,
    tilt_deg=None,
):
    """Multi-layered 3D institutional plaque with beveled Prism slab, WCAG-checked
    accent trims, KPI readout, and Arabic Noto Kufi Arabic typography."""
    m = _manim()
    slab_color = body_color or C.SURFACE
    trim_color = ensure_contrast(accent or C.WARN, C.BG, large=True)

    back_plinth = m.Prism(
        dimensions=[width + 0.16, height + 0.16, depth * 0.45],
        fill_color=C.BG,
        fill_opacity=0.92,
        stroke_width=0,
    ).move_to([0.0, 0.0, -depth * 0.35])

    main_slab = m.Prism(
        dimensions=[width, height, depth],
        fill_color=slab_color,
        fill_opacity=0.97,
        stroke_color=trim_color,
        stroke_width=1.4,
    )

    top_trim = m.Prism(
        dimensions=[width * 0.96, 0.09, depth * 1.12],
        fill_color=trim_color,
        fill_opacity=0.98,
        stroke_width=0,
    ).move_to([0.0, height / 2.0 + 0.045, 0.0])

    bot_trim = m.Prism(
        dimensions=[width * 0.96, 0.06, depth * 1.08],
        fill_color=trim_color,
        fill_opacity=0.85,
        stroke_width=0,
    ).move_to([0.0, -height / 2.0 - 0.03, 0.0])

    slab_grp = m.VGroup(back_plinth, main_slab)
    trim_grp = m.VGroup(top_trim, bot_trim)

    content_parts = []
    max_inner = width - 0.85

    if value_text is not None:
        vs = str(value_text)
        use_pct = is_percent or ("%" in vs) or ("٪" in vs)
        v_col = ensure_contrast(trim_color, slab_color, large=False)
        v_mob = _numeric_label(
            vs,
            font_size=max(MIN_FONT_SIZE, int(value_size)),
            color=v_col,
            is_percent=use_pct,
        )
        if v_mob.width > max_inner and v_mob.width > 0:
            v_mob.scale(max_inner / v_mob.width)
        content_parts.append(v_mob)

    t_fg = ensure_contrast(C.TEXT, slab_color)
    t_mob = _ar_label(str(title), font_size=max(MIN_FONT_SIZE, int(title_size)), color=t_fg)
    if t_mob.width > max_inner and t_mob.width > 0:
        t_mob.scale(max_inner / t_mob.width)
    content_parts.append(t_mob)

    if subtitle:
        s_fg = ensure_contrast(C.TEXT_MUTED, slab_color)
        s_mob = _ar_label(str(subtitle), font_size=max(MIN_FONT_SIZE, int(subtitle_size)), color=s_fg)
        if s_mob.width > max_inner and s_mob.width > 0:
            s_mob.scale(max_inner / s_mob.width)
        content_parts.append(s_mob)

    content_grp = m.VGroup(*content_parts).arrange(m.DOWN, buff=0.18)
    max_inner_h = height - 0.55
    if content_grp.height > max_inner_h and content_grp.height > 0:
        content_grp.scale(max_inner_h / content_grp.height)
    content_grp.move_to([0.0, 0.0, depth / 2.0 + 0.06])

    plaque = m.VGroup(slab_grp, trim_grp, content_grp)
    _apply_tilt(plaque, tilt_deg)
    frame_3d_safe(plaque)

    plaque.slab = slab_grp
    plaque.trim = trim_grp
    plaque.content = content_grp
    return plaque


def building_tower_3d(
    label=None,
    floors: int = 5,
    width: float = 1.75,
    depth: float = 1.35,
    floor_height: float = 0.40,
    accent: str | None = None,
    body_color: str | None = None,
    label_size: int = 38,
    tilt_deg=None,
):
    """Multi-tiered 3D architectural institutional tower with podium, floor
    cornice bands, roof crown, and Arabic Noto Kufi Arabic label."""
    m = _manim()
    floors = max(1, int(floors))
    trim_color = ensure_contrast(accent or C.WARN, C.BG, large=True)
    tower_color = body_color or C.SURFACE
    border_color = ensure_contrast(C.BORDER, C.BG, large=True)

    podium_h = 0.28
    podium = m.Prism(
        dimensions=[width * 1.32, podium_h, depth * 1.28],
        fill_color=C.INDIGO,
        fill_opacity=0.96,
        stroke_color=trim_color,
        stroke_width=1.4,
    )

    tiers_grp = m.VGroup()
    cur_y = podium_h / 2.0
    for f in range(floors):
        taper = 1.0 - 0.04 * f
        w_f = width * taper
        d_f = depth * taper
        block = m.Prism(
            dimensions=[w_f, floor_height * 0.84, d_f],
            fill_color=tower_color,
            fill_opacity=0.96,
            stroke_color=border_color,
            stroke_width=1.0,
        )
        block.move_to([0.0, cur_y + floor_height * 0.42, 0.0])

        band = m.Prism(
            dimensions=[w_f * 1.03, floor_height * 0.14, d_f * 1.03],
            fill_color=trim_color,
            fill_opacity=0.92,
            stroke_width=0,
        )
        band.move_to([0.0, cur_y + floor_height * 0.91, 0.0])

        tiers_grp.add(m.VGroup(block, band))
        cur_y += floor_height

    top_taper = 1.0 - 0.04 * (floors - 1)
    crown = m.Prism(
        dimensions=[width * top_taper * 0.72, 0.22, depth * top_taper * 0.72],
        fill_color=trim_color,
        fill_opacity=0.96,
        stroke_width=0,
    )
    crown.move_to([0.0, cur_y + 0.11, 0.0])

    parts = [podium, tiers_grp, crown]

    label_mob = None
    if label:
        label_mob = _ar_label(
            str(label),
            font_size=max(MIN_FONT_SIZE, int(label_size)),
            color=ensure_contrast(C.TEXT, C.BG),
        )
        label_mob.move_to([0.0, -podium_h / 2.0 - 0.42, depth * 0.68])
        parts.append(label_mob)

    tower = m.VGroup(*parts)
    tower.move_to([0.0, 0.0, 0.0])
    _apply_tilt(tower, tilt_deg)
    frame_3d_safe(tower)

    tower.podium = podium
    tower.tiers = tiers_grp
    tower.crown = crown
    tower.label_mob = label_mob
    return tower


def configure_3d_camera(scene, phi_deg: float = 65.0, theta_deg: float = -45.0, zoom: float = 1.0):
    """Configure a Manim ``ThreeDScene`` camera orientation using clean institutional framing."""
    if hasattr(scene, "set_camera_orientation"):
        scene.set_camera_orientation(
            phi=math.radians(float(phi_deg)),
            theta=math.radians(float(theta_deg)),
            zoom=float(zoom),
        )
    return scene


__all__ = [
    "configure_3d_camera",
    "frame_3d_safe",
    "bar_chart_3d",
    "column_chart_3d",
    "radial_gauge_3d",
    "arc_gauge_3d",
    "orbital_network_3d",
    "institutional_plaque_3d",
    "building_tower_3d",
]
