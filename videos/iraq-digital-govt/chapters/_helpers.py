"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, IraqPass smartphone defaults, and uniform framed people
portraits so `shots01_*.py`..`shots14_*.py` carry zero duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial

from components.arabic import ar, ar_paragraph, ar_title
from components.badges import GOLD
from components.cards import rtl_grid, smartphone_mockup
from components.charts import (
    bar_chart_rtl,
    gauge_rtl,
    progress_bar_rtl,
    timeline_nodes_rtl,
)
from components.layout import (
    centered_stack,
    rtl_row,
    rtl_stack,
    scaled_ar_label as _scaled_ar_label,
)
from components.realmedia import bg as _bg
from components.shot_helpers import (
    ChapterPlateEngine,
    cine as _cine,
    cine_linear_hud,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    shot_bignum,
    show_shot as _show_shot,
)
from components.three_d import plinth_3d
from components.tokens import C

# Episode-specific 4K chapter plate engines for iraq-digital-govt
CH02_PLATES = ChapterPlateEngine("ch02_04", cache_subdir="graded", center_mode=False)
CH05_PLATES = ChapterPlateEngine("ch05_07", cache_subdir="graded", center_mode=False)
CH11_PLATES = ChapterPlateEngine("ch11_14", cache_subdir="plates", center_mode=True)

_CHAPTER_PLATE_PREFIXES = ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/")


def chapter_plate(
    name: str,
    *,
    engine: ChapterPlateEngine | None = CH02_PLATES,
    prefix: str | None = None,
    darken: float = 0.40,
    tint: float = 0.28,
    sat: float = 1.10,
    focus: tuple[float, float] = (0.5, 0.5),
    crop=None,
    blur: float = 0.0,
    scrims=(("top", 0.88, 0.46), ("bottom", 0.90, 0.52)),
    anchor_3d: bool = True,
):
    """Unified graded 4K background plate helper shared across Chapters 01–14."""
    if engine is None:
        canonical = (
            name
            if not prefix or any(name.startswith(p) for p in _CHAPTER_PLATE_PREFIXES)
            else f"{prefix.rstrip('/')}/{name}"
        )
        return _bg(canonical, darken=darken, tint=tint, scrims=scrims)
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
        plate.get_z_index_reference_point = lambda: IN * 1000
    return plate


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
    """Thin episode-specific wrapper supplying عراق باس defaults to `components.cards.smartphone_mockup()`."""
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
ar_scaled = partial(_scaled_ar_label, fit_via_scale=True)
ch08_10_plate = partial(
    chapter_plate,
    engine=None,
    prefix="ch08_10",
    darken=0.5,
    tint=0.45,
    scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
)


def plinth_with_mob(
    mob,
    accent: str,
    *,
    width: float = 2.45,
    height: float = 0.07,
    depth: float = 0.22,
    fill_opacity: float = 0.88,
    buff: float = 0.14,
):
    """Assemble `mob` atop a matching 3D plinth (`Group(mob, plinth)`) and return `(group, plinth)`."""
    from manim import DOWN, Group

    plinth = plinth_3d(width, accent, height=height, depth=depth, fill_opacity=fill_opacity)
    return Group(mob, plinth).arrange(DOWN, buff=buff), plinth


def fg_float_pulse(
    float_mob,
    pulse_mob,
    *,
    amp: float = 0.03,
    freq: float = 1.4,
    base_opacity: float = 0.65,
    pulse_amp: float = 0.25,
    pulse_freq: float = 2.0,
) -> list:
    """Return the canonical float + plinth-pulse foreground motion spec list."""
    return [
        ("float", float_mob, {"amp": amp, "freq": freq}),
        ("pulse", pulse_mob, {"base_opacity": base_opacity, "amp": pulse_amp, "freq": pulse_freq}),
    ]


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


def speedometer_gauge(*args, **kwargs):
    """Wrap components.charts.speedometer_gauge so dial ticks clear APCA |Lc|>=45 on dark plates."""
    from components.charts import speedometer_gauge as _base_speedometer_gauge

    gauge = _base_speedometer_gauge(*args, **kwargs)
    ticks = getattr(gauge, "ticks", None)
    if ticks is not None:
        for tick in ticks:
            tick.set_stroke(color=C.CREAM, opacity=0.90)
    return gauge


__all__ = [
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "ChapterPlateEngine",
    "chapter_plate",
    "ch08_10_plate",
    "ar_scaled",
    "plinth_with_mob",
    "fg_float_pulse",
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
    "speedometer_gauge",
    "timeline_nodes_rtl",
    "lock_2d_hud",
    "show_cued",
    "cine_cued_hud",
    "cine_graph_hud",
    "cine_linear_hud",
    "cue_word_timestamps",
    "shot_bignum",
    "framed_portrait_clean",
]
