"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, BiDi-immune percentage helpers, mobile-safe width fitting,
and uniform framed people portraits so `shots01_*.py`..`shots14_*.py` carry zero
duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial
import os
from pathlib import Path
import re
import tempfile

from components.arabic import (
    ar,
    ar_bullets,
    ar_lines,
    ar_numbered_list,
    ar_paragraph,
    ar_stat,
    ar_text,
    ar_title,
)
from components.badges import icon_label_block, icon_label_list, kpi_badge
from components.cards import (
    comparison_columns,
    equalize_card_heights,
    glass_card,
    info_card,
    stat_card,
)
from components.charts import (
    bar_chart_rtl,
    gauge_rtl,
    kpi_row_rtl,
    progress_bar_rtl,
    timeline_nodes_rtl,
)
from components.icons import load_sanitized_svg_mobject, sanitize_svg_markup
from components.layout import (
    MOBILE_CAPTION_FLOOR_Y,
    RTLGrid,
    SAFE_X,
    SAFE_Y,
    place_rtl,
    rtl_grid,
    rtl_row,
    rtl_stack,
)
from components.plates import _is_valid_cached_file
from components.realmedia import bg as _bg
from components.shot_helpers import (
    CAPTION_SAFE_BOTTOM_BUFF,
    REAL_ROOT,
    SMPTE_TOP_BUFF as SMPTE_SAFE_EDGE_BUFF,
    ChapterPlateEngine,
    cine as _cine,
    cine_linear_hud,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    play_rehook_beat,
    shot_big,
    shot_bignum,
    show_shot as _show_shot,
)
from pipeline.common import GOLD, TEAL, fit, pct_num
from components.tokens import C, SIZE, SP, TYPOGRAPHY_TIERS

# Episode-specific 4K chapter plate engines for iraq-digital-govt
CH02_PLATES = ChapterPlateEngine("ch02_04", cache_subdir="graded", center_mode=False)
CH05_PLATES = ChapterPlateEngine("ch05_07", cache_subdir="graded", center_mode=False)
CH11_PLATES = ChapterPlateEngine("ch11_14", cache_subdir="plates", center_mode=True)


def chapter_plate(
    name: str,
    *,
    engine: ChapterPlateEngine | None = CH02_PLATES,
    darken: float = 0.40,
    tint: float = 0.28,
    sat: float = 1.10,
    focus: tuple[float, float] = (0.5, 0.5),
    crop=None,
    blur: float = 0.0,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
    anchor_3d: bool = True,
):
    """Unified graded 4K background plate helper shared across Chapters 01–04."""
    if engine is None:
        return _bg(name, darken=darken, tint=tint, scrims=scrims)
    from manim import IN

    kwargs = {
        "darken": darken,
        "tint": tint,
        "focus": focus,
        "sat": sat,
        "crop": crop,
        "scrims": scrims,
    }
    if blur:
        kwargs["blur"] = blur
    plate = engine.ext_plate(name, **kwargs)
    if anchor_3d:
        plate.shade_in_3d = True
        plate.get_z_index_reference_point = lambda: IN * 1000
    return plate


def ch08_plate(name: str, darken: float = 0.5, tint: float = 0.45):
    """Graded 4K background plate helper scoped to iraq-digital-govt ch08_10 assets."""
    canonical = (
        name
        if any(name.startswith(p) for p in ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/"))
        else f"ch08_10/{name}"
    )
    return _bg(
        canonical,
        darken=darken,
        tint=tint,
        scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
    )


def iraq_map_mob(height: float = 3.4, fill: str = TEAL, stroke: str = GOLD):
    """Glowing Iraq outline isolated from the licensed NordNordWest SVG map (sanitized & atomic)."""
    src = REAL_ROOT / "extra-sources" / "s18-iraq-map-nordnordwest.svg"
    out = CH02_PLATES.cache_dir / "iraq_only.svg"
    if not _is_valid_cached_file(out):
        svg = sanitize_svg_markup(src.read_text(encoding="utf-8"), reject_dtd=False)
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        d = m.group(1)
        isolated = sanitize_svg_markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            reject_dtd=True,
        )
        out.parent.mkdir(parents=True, exist_ok=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(out.parent), prefix=".iraq_only.", suffix=".tmp.svg")
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            tmp_path.write_text(isolated, encoding="utf-8")
            os.replace(tmp_path, out)
        except Exception:
            tmp_path.unlink(missing_ok=True)
            raise
    mob = load_sanitized_svg_mobject(out)
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def decree_chip(size: int = 46, num_size: int = 80):
    """Iraq Cabinet Decision 590 badge for iraq-digital-govt."""
    return rtl_row(
        shot_big("قرار", size=size, color=C.CREAM),
        shot_bignum("590", size=num_size, color=GOLD),
        buff=0.26,
    )


lock_2d_hud = partial(_lock_2d_hud, replace=True)
show_cued = partial(_show_shot, lock_hud=True)
cine_cued_hud = partial(_cine, mode="cued")
cine_graph_hud = partial(_cine, mode="graph")
cue_word_timestamps = partial(_cue_word_timestamps, relative=True)
play_pill_rehook = partial(play_rehook_beat, style="pill")


def fit_width(mob, max_w: float):
    """Scale mob down to `max_w` while enforcing the >= 38pt mobile typography floor."""
    return fit(mob, max_w)


def pct_value(value: str | int | float, size: int = 72, color: str = GOLD, bg: str = C.BG):
    """BiDi-immune percentage mobject (`%` always visually left of digits)."""
    return pct_num(str(value), size=size, color=color, bg=bg)


def framed_portrait_clean(
    person_key: str,
    width: float = 2.6,
    height: float = 3.9,
    *,
    border: str = GOLD,
    border_width: int = 10,
    focus: tuple[float, float] = (0.5, 0.22),
):
    """Render an owner-supplied 2:3 person portrait from `assets/people/` with a mandatory clean border."""
    from components.realmedia import framed_portrait

    bw = max(8, int(border_width))
    return framed_portrait(
        person_key,
        width=width,
        height=height,
        border=border,
        border_width=bw,
        focus=focus,
    )


def portrait_pair_uniform(
    person_keys: list[str] | tuple[str, ...],
    width: float = 2.6,
    height: float = 3.9,
    *,
    border: str = GOLD,
    border_width: int = 10,
):
    """Render multiple 2:3 people portraits in the same shot with identical dimensions and clean borders."""
    from components.realmedia import enforce_uniform_portrait_dimensions, framed_portrait_pair

    bw = max(8, int(border_width))
    pair = framed_portrait_pair(
        list(person_keys),
        width=width,
        height=height,
        border=border,
        border_width=bw,
    )
    enforce_uniform_portrait_dimensions(list(pair), width=width, height=height)
    return pair


def portrait_card_rtl(
    person_key: str,
    name: str,
    role: str | None = None,
    *,
    width: float = 2.6,
    height: float = 3.9,
    border: str = GOLD,
    border_width: int = 10,
    focus: tuple[float, float] = (0.5, 0.22),
):
    """Uniform bordered person portrait paired with a crisp right-aligned Arabic name/role caption block."""
    from manim import DOWN, RIGHT, Group
    from components.badges import fit_arabic_text

    portrait = framed_portrait_clean(
        person_key,
        width=width,
        height=height,
        border=border,
        border_width=border_width,
        focus=focus,
    )
    cap_parts = [
        fit_arabic_text(
            str(name),
            max_width=max(2.4, width + 0.4),
            size=40,
            color=C.CREAM,
            bg=C.BG,
            max_lines=2,
            aligned_edge=RIGHT,
        )
    ]
    if role:
        cap_parts.append(
            fit_arabic_text(
                str(role),
                max_width=max(2.4, width + 0.4),
                size=38,
                color=C.TEXT_SOFT,
                bg=C.BG,
                max_lines=2,
                aligned_edge=RIGHT,
            )
        )
    caption = rtl_stack(*cap_parts, buff=0.10, aligned_edge=RIGHT)
    caption.next_to(portrait, DOWN, buff=0.22)
    caption.align_to(portrait, RIGHT)
    card = Group(portrait, caption)
    card.portrait = portrait
    card.caption = caption
    return card


_CAPTION_FLOOR_Y = MOBILE_CAPTION_FLOOR_Y


def _place_caption_safe(
    mob,
    *,
    max_width=10.6,
    max_height=4.35,
    edge=None,
    bottom_buff=CAPTION_SAFE_BOTTOM_BUFF + 0.25,
):
    """Fit and position foreground content inside SMPTE 10% margins and above the
    bottom-15% closed-caption zone (y >= -2.52 > -2.55)."""
    from manim import DOWN, LEFT, RIGHT, UP

    if mob.width > max_width:
        mob.scale_to_fit_width(max_width)
    if mob.height > max_height:
        mob.scale_to_fit_height(max_height)
    if edge is not None:
        mob.to_corner(DOWN + edge, buff=bottom_buff)
    else:
        mob.set_x(0.0).to_edge(DOWN, buff=bottom_buff)
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_bottom()[1] < _CAPTION_FLOOR_Y:
        mob.shift(UP * (_CAPTION_FLOOR_Y - mob.get_bottom()[1]))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    return mob


def direct_icon(
    name: str,
    color: str,
    *,
    height: float = 0.68,
    paired_text=None,
    bg: str = C.BG,
):
    """Render a clean, palette-recolored SVG icon directly with zero circle/box wrapper.

    When `paired_text` is provided, sizes the icon to ~1.33x (4/3) of the paired text height.
    """
    from components.badges import safe_deep_icon
    from components.icons import paired_icon_height

    h = (
        paired_icon_height(paired_text, min_height=0.42)
        if paired_text is not None
        else max(0.32, float(height))
    )
    return safe_deep_icon(name, color, bg, height=h, max_width=h)


def icon_text_inline(
    icon_name: str,
    text_mob,
    color: str,
    *,
    buff: float = 0.20,
    bg: str = C.BG,
):
    """Atomically pair a direct unboxed icon (1.33x text height) on the exact same horizontal line."""
    ic = direct_icon(icon_name, color, paired_text=text_mob, bg=bg)
    row = rtl_row(ic, text_mob, buff=buff)
    row.icon_mob = ic
    row.text_mob = text_mob
    return row


def mini_meter(
    fraction: float,
    accent: str,
    *,
    width: float = 2.6,
    height: float = 0.14,
):
    """Compact horizontal RTL fill meter with track, glowing fill, and terminal dot."""
    from manim import RIGHT, Dot, RoundedRectangle, VGroup
    from components.layout import mark_lint_ignore

    frac = max(0.04, min(1.0, float(fraction)))
    track = RoundedRectangle(
        corner_radius=height / 2.0,
        width=width,
        height=height,
        fill_color=C.SURFACE_ELEVATED,
        fill_opacity=0.92,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    fill_w = max(height, width * frac)
    fill = RoundedRectangle(
        corner_radius=height / 2.0,
        width=fill_w,
        height=height,
        fill_color=accent,
        fill_opacity=0.96,
        stroke_width=0,
    )
    fill.align_to(track, RIGHT)
    dot = Dot(fill.get_left(), radius=height * 0.62, color=C.CREAM)
    dot.set_stroke(accent, width=2.5)
    meter = mark_lint_ignore(VGroup(track, fill, dot))
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def counter_num(
    value: float,
    *,
    num_decimal_places: int = 0,
    size: int = 62,
    color: str = GOLD,
):
    """LaTeX-free DecimalNumber backed by Pango `Text` for live animated counters."""
    from manim import DecimalNumber, Text

    dn = DecimalNumber(
        value,
        num_decimal_places=num_decimal_places,
        font_size=size,
        color=color,
        mob_class=Text,
    )
    dn._final_value = value
    return dn


def play_live_beats(scene, plate_mob, beats):
    """Play multi-layered continuous Manim animations when `scene.animate_mode` is True.

    `beats` may be a zero-arg callable returning `list[tuple[list, float, object]]`
    (so animation factories like `animate_speedometer_gauge` never mutate static-frame
    mobjects when `animate_mode=False`) or a prebuilt list.
    """
    if not getattr(scene, "animate_mode", False):
        return
    resolved = beats() if callable(beats) else beats
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if not valid:
            continue
        if plate_mob is not None:
            valid.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
        scene.play(*valid, run_time=float(rt), rate_func=rf)


def animate_bar_chart_growth(chart, *, run_time: float = 1.15):
    """Return a LaggedStart animation growing every 3D RTL bar fill from right to left."""
    from manim import RIGHT, LaggedStart, UpdateFromAlphaFunc
    from components.tokens import EASE

    anims = []
    for row in getattr(chart, "rows", ()):
        fill = getattr(row, "fill", None)
        if fill is None:
            continue
        target_w = max(float(fill.width), 0.04)
        right_edge = fill.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge):
            w = max(0.04, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(fill, _grow_bar, run_time=run_time, rate_func=EASE.expressive))
    return LaggedStart(*anims, lag_ratio=0.16)


def build_iraq_pass_phone(
    *,
    width: float = 2.98,
    height: float = 4.10,
    accent: str = TEAL,
    status_color: str = TEAL,
    title_text: str = "عراق باس",
    sub_text: str = "هوية رقمية",
    show_qr: bool = True,
):
    """High-detail Iraq Pass smartphone digital-ID UI mockup with biometric scan ring,
    gold smart chip, QR matrix, live status bars, and speaker notch."""
    from manim import (
        DOWN,
        LEFT,
        RIGHT,
        UP,
        Arc,
        Circle,
        Group,
        Line,
        Rectangle,
        RoundedRectangle,
        VGroup,
    )
    from components.badges import fit_arabic_text
    from components.layout import mark_lint_ignore
    from pipeline.common import SKY

    bezel = RoundedRectangle(
        corner_radius=0.34,
        width=width,
        height=height,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=0.98,
        stroke_color=accent,
        stroke_width=3.6,
    )
    screen = RoundedRectangle(
        corner_radius=0.24,
        width=width - 0.24,
        height=height - 0.28,
        fill_color=C.BG_DEEP,
        fill_opacity=0.98,
        stroke_color=C.BORDER,
        stroke_width=1.4,
    )
    notch = RoundedRectangle(
        corner_radius=0.06,
        width=width * 0.34,
        height=0.11,
        fill_color=C.SURFACE_DEEP,
        fill_opacity=1.0,
        stroke_color=C.BORDER,
        stroke_width=1.0,
    )
    notch.align_to(screen, UP)

    chip = RoundedRectangle(
        corner_radius=0.06,
        width=0.46,
        height=0.32,
        fill_color=GOLD,
        fill_opacity=0.92,
        stroke_color=C.CREAM,
        stroke_width=1.4,
    )
    chip_h = Line(LEFT * 0.18, RIGHT * 0.18, color=C.BG_DEEP, stroke_width=1.6)
    chip_v = Line(UP * 0.12, DOWN * 0.12, color=C.BG_DEEP, stroke_width=1.6)
    chip_grp = VGroup(chip, chip_h, chip_v)

    verified = direct_icon("patch-check-fill", status_color, height=0.34, bg=C.BG_DEEP)
    compact = (not show_qr) or (height < 3.80)
    top_bar = rtl_row(chip_grp, verified, buff=0.58)
    top_bar.next_to(notch, DOWN, buff=0.12 if compact else 0.16)

    ring_r = 0.40 if compact else 0.52
    outer_ring = Circle(radius=ring_r, color=accent, stroke_width=2.6, stroke_opacity=0.55)
    scan_arc = Arc(radius=ring_r, start_angle=0.3, angle=2.2, color=GOLD, stroke_width=4.2)
    bio_ic = direct_icon(
        "fingerprint",
        accent,
        height=0.46 if compact else 0.60,
        bg=C.BG_DEEP,
    )
    bio_ring = Group(outer_ring, scan_arc, bio_ic)
    bio_ring.next_to(top_bar, DOWN, buff=0.10 if compact else 0.16)

    ttl = fit_arabic_text(
        title_text,
        max_width=max(2.58, width - 0.34),
        size=38,
        color=accent,
        bg=C.BG_DEEP,
        max_lines=1,
        aligned_edge=RIGHT,
        strict_single_line=True,
    )
    ttl.next_to(bio_ring, DOWN, buff=0.10 if compact else 0.14)

    qr_cells = VGroup()
    pattern = (
        (1, 1, 0, 1),
        (1, 0, 1, 0),
        (0, 1, 1, 1),
        (1, 0, 1, 1),
    )
    for row_vals in pattern:
        for val in row_vals:
            qr_cells.add(
                Rectangle(
                    width=0.12,
                    height=0.12,
                    fill_color=C.CREAM if val else C.SURFACE_ELEVATED,
                    fill_opacity=0.95 if val else 0.40,
                    stroke_width=0,
                )
            )
    qr_cells.arrange_in_grid(rows=4, cols=4, buff=0.03)
    qr_frame = RoundedRectangle(
        corner_radius=0.06,
        width=qr_cells.width + 0.14,
        height=qr_cells.height + 0.14,
        fill_color=C.SURFACE,
        fill_opacity=0.90,
        stroke_color=accent,
        stroke_width=1.6,
    )
    qr_grp = VGroup(qr_frame, qr_cells) if show_qr else VGroup()

    bar1 = mini_meter(0.86, accent, width=1.18, height=0.10)
    bar2 = mini_meter(0.62, GOLD, width=1.18, height=0.10)
    bar3 = mini_meter(0.45, SKY, width=1.18, height=0.10)
    bars = VGroup(bar1, bar2, bar3).arrange(DOWN, buff=0.08 if compact else 0.12, aligned_edge=RIGHT)

    bottom_ui = rtl_row(qr_grp, bars, buff=0.18) if show_qr else bars
    bottom_ui.next_to(ttl, DOWN, buff=0.12 if compact else 0.18)

    home_bar = RoundedRectangle(
        corner_radius=0.03,
        width=width * 0.36,
        height=0.06,
        fill_color=C.BORDER,
        fill_opacity=0.85,
        stroke_width=0,
    )
    home_bar.next_to(bottom_ui, DOWN, buff=0.12 if compact else 0.18)

    for m in (bezel, screen, notch, chip_grp, outer_ring, scan_arc, qr_grp, home_bar):
        mark_lint_ignore(m)

    phone = Group(bezel, screen, notch, top_bar, bio_ring, ttl, bottom_ui, home_bar)
    phone.bezel = bezel
    phone.screen = screen
    phone.scan_arc = scan_arc
    phone.bio_ring = bio_ring
    phone.qr = qr_grp
    phone.bars = bars
    phone.verified = verified
    return phone


__all__ = [
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "chapter_plate",
    "ch08_plate",
    "iraq_map_mob",
    "decree_chip",
    "direct_icon",
    "icon_text_inline",
    "mini_meter",
    "counter_num",
    "play_live_beats",
    "animate_bar_chart_growth",
    "build_iraq_pass_phone",
    "CAPTION_SAFE_BOTTOM_BUFF",
    "MOBILE_CAPTION_FLOOR_Y",
    "SMPTE_SAFE_EDGE_BUFF",
    "SIZE",
    "SP",
    "TYPOGRAPHY_TIERS",
    "_CAPTION_FLOOR_Y",
    "_place_caption_safe",
    "ar",
    "ar_text",
    "ar_lines",
    "ar_paragraph",
    "ar_title",
    "ar_bullets",
    "ar_numbered_list",
    "ar_stat",
    "rtl_row",
    "rtl_stack",
    "place_rtl",
    "RTLGrid",
    "rtl_grid",
    "glass_card",
    "info_card",
    "stat_card",
    "comparison_columns",
    "equalize_card_heights",
    "kpi_badge",
    "kpi_row_rtl",
    "icon_label_block",
    "icon_label_list",
    "progress_bar_rtl",
    "bar_chart_rtl",
    "gauge_rtl",
    "timeline_nodes_rtl",
    "lock_2d_hud",
    "show_cued",
    "cine_cued_hud",
    "cine_graph_hud",
    "cine_linear_hud",
    "fit_width",
    "cue_word_timestamps",
    "play_pill_rehook",
    "play_rehook_beat",
    "pct_value",
    "framed_portrait_clean",
    "portrait_pair_uniform",
    "portrait_card_rtl",
]
