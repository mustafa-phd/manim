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
def cine_linear_hud(scene, *args, **kwargs):
    """Linear HUD runner delegating to `components.shot_helpers.cine_linear_hud` with logo lint registration."""
    from components.shot_helpers import cine_linear_hud as _shot_cine_linear_hud

    res = _shot_cine_linear_hud(scene, *args, **kwargs)
    if not getattr(scene, "animate_mode", False) and getattr(scene, "mobjects", None):
        logo = scene.mobjects[-1]
        if getattr(logo, "z_index", 0) == 60:
            logo.set_z_index(1000)
            scene._logo_mob = logo
    return res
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
    width: float = 3.2,
    height: float = 3.8,
    *,
    border: str = GOLD,
    border_width: int = 10,
    focus: tuple[float, float] = (0.5, 0.25),
):
    """Render an owner-supplied person portrait from `assets/people/` with a mandatory clean border."""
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
    width: float = 3.2,
    height: float = 3.8,
    *,
    border: str = GOLD,
    border_width: int = 10,
):
    """Render multiple people portraits in the same shot with identical dimensions and clean borders."""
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
    width: float = 3.2,
    height: float = 3.8,
    border: str = GOLD,
    border_width: int = 10,
    focus: tuple[float, float] = (0.5, 0.25),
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


__all__ = [
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "chapter_plate",
    "ch08_plate",
    "iraq_map_mob",
    "decree_chip",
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
