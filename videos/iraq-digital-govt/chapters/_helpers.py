"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, BiDi-immune percentage helpers, mobile-safe width fitting,
IraqPass smartphone defaults, and uniform framed people portraits so
`shots01_*.py`..`shots14_*.py` carry zero duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial
import re

from components.arabic import ar, ar_paragraph, ar_title
from components.cards import rtl_grid, smartphone_mockup
from components.charts import (
    bar_chart_rtl,
    gauge_rtl,
    progress_bar_rtl,
    timeline_nodes_rtl,
)
from components.icons import (
    load_sanitized_svg_mobject,
    sanitize_svg_markup,
    validate_and_sanitize_svg_strict,
)
from components.layout import (
    centered_stack,
    rtl_row,
    rtl_stack,
)
from components.plates import _is_valid_cached_file
from components.realmedia import bg as _bg
from components.shot_helpers import (
    REAL_ROOT,
    ChapterPlateEngine,
    cine as _cine,
    cine_linear_hud,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    play_rehook_beat as _play_rehook_beat,
    shot_bignum,
    show_shot as _show_shot,
)
from components.tokens import C
from pipeline.common import GOLD, TEAL, _atomic_write_text, fit, pct_num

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
        raw_svg = src.read_text(encoding="utf-8")
        # Strip only the exact standard W3C SVG 1.1 public DOCTYPE (no internal subset)
        # emitted by Illustrator on the licensed NordNordWest map; any custom DTD/ENTITY
        # remains rejected by validate_and_sanitize_svg_strict.
        raw_svg = re.sub(
            r'<!DOCTYPE\s+svg\s+PUBLIC\s+"-//W3C//DTD SVG 1\.1//EN"\s+"http://www\.w3\.org/Graphics/SVG/1\.1/DTD/svg11\.dtd"\s*>',
            "",
            raw_svg,
            count=1,
        )
        validated = validate_and_sanitize_svg_strict(raw_svg)
        svg = sanitize_svg_markup(validated, reject_dtd=True)
        m = re.search(r'<path[^>]*fill="#FEFEE9"[^>]*d="([^"]+)"', svg, re.S)
        if m is None:
            m = re.search(r'<path[^>]*d="([^"]+)"[^>]*fill="#FEFEE9"', svg, re.S)
        if m is None:
            raise ValueError(f"Could not isolate Iraq path from SVG: {src}")
        d = m.group(1)
        isolated = sanitize_svg_markup(
            '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1240.172 1263.234">'
            f'<path d="{d}" fill="{TEAL}" fill-opacity="0.85" '
            f'stroke="{GOLD}" stroke-width="7" stroke-linejoin="round"/></svg>',
            reject_dtd=True,
        )
        _atomic_write_text(out, isolated, encoding="utf-8")
    mob = load_sanitized_svg_mobject(out)
    mob.scale_to_fit_height(height)
    mob.set_fill(fill, opacity=0.82)
    mob.set_stroke(stroke, width=5, opacity=0.95)
    return mob


def iraq_pass_phone(
    *,
    width: float = 2.08,
    height: float = 4.18,
    accent: str = C.TEAL,
    status_color: str = C.TEAL,
    title_text: str | None = "عراق باس",
    sub_text: str | None = "هوية رقمية",
    emblem_text: str | None = "؟",
    show_scan_arc: bool = False,
    show_qr: bool = True,
    **kwargs,
):
    """Thin episode-specific wrapper supplying عراق باس defaults to `components.layout.smartphone_mockup()`."""
    if kwargs.get("show_app_grid") and "app_icons" not in kwargs:
        kwargs["app_icons"] = (
            ("grid-fill", C.TEAL),
            ("passport-fill", C.SKY_LIGHT),
            ("wallet2", C.GOLD),
            ("heart-pulse-fill", C.CORAL),
            ("person-vcard-fill", C.TEAL_LIGHT),
            ("file-earmark-text-fill", C.GOLD_LIGHT),
            ("building-fill", C.SKY_LIGHT),
            ("qr-code-scan", C.TEAL),
            ("gear-fill", C.CREAM),
        )
    return smartphone_mockup(
        width=width,
        height=height,
        accent=accent,
        status_color=status_color,
        title_text=title_text,
        sub_text=sub_text,
        emblem_text=emblem_text,
        show_scan_arc=show_scan_arc,
        show_qr=show_qr,
        **kwargs,
    )


lock_2d_hud = partial(_lock_2d_hud, replace=True)
show_cued = partial(_show_shot, lock_hud=True)
cine_cued_hud = partial(_cine, mode="cued")
cine_graph_hud = partial(_cine, mode="graph")
cue_word_timestamps = partial(_cue_word_timestamps, relative=True)
play_pill_rehook = partial(_play_rehook_beat, style="pill")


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


__all__ = [
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "ChapterPlateEngine",
    "chapter_plate",
    "ch08_plate",
    "iraq_map_mob",
    "iraq_pass_phone",
    "smartphone_mockup",
    "ar",
    "ar_paragraph",
    "ar_title",
    "rtl_row",
    "rtl_stack",
    "centered_stack",
    "rtl_grid",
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
    "shot_bignum",
    "pct_value",
    "framed_portrait_clean",
    "portrait_pair_uniform",
]
