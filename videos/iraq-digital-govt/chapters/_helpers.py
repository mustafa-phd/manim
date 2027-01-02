"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, عراق باس smartphone defaults, and uniform framed people
portraits so `shots01_*.py`..`shots14_*.py` carry zero duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial

from components.arabic import ar, ar_paragraph, ar_title
from components.badges import GOLD, fit_arabic_text
from components.cards import PhoneSpec, rtl_grid, smartphone_mockup
from components.charts import (
    bar_chart_rtl,
    progress_bar_rtl,
    speedometer_gauge,
)
from components.layout import (
    centered_stack,
    orbital_telemetry_ring,
    rtl_row,
    rtl_stack,
    scaled_ar_label as _scaled_ar_label,
    scaled_bullet_line as _scaled_bullet_line,
)
from components.realmedia import bg as _bg
from components.shot_helpers import (
    ChapterPlateEngine,
    cine as _cine,
    cine_linear_hud,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    play_motion,
    shot_bignum,
    show_shot as _show_shot,
)
from components.three_d import plinth_3d
from components.tokens import C, SIZE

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
    badge_text = kwargs.pop("badge_text", None)
    icon_name = kwargs.pop("icon_name", None)
    spec = PhoneSpec(
        width=width,
        height=height,
        status_color=status_color,
        emblem_text=emblem_text,
        show_scan_arc=show_scan_arc,
        show_qr=show_qr,
        **kwargs,
    )
    return smartphone_mockup(
        spec=spec,
        accent=accent,
        title_text=title_text,
        sub_text=sub_text,
        badge_text=badge_text,
        icon_name=icon_name,
    )


lock_2d_hud = partial(_lock_2d_hud, replace=True)
show_cued = partial(_show_shot, lock_hud=True)
cine_cued_hud = partial(_cine, mode="cued")
cine_graph_hud = partial(_cine, mode="graph")
cue_word_timestamps = partial(_cue_word_timestamps, relative=True)
ar_scaled = partial(_scaled_ar_label, fit_via_scale=True)
ar_bullet = partial(
    _scaled_bullet_line,
    dot_radius=0.056,
    buff=0.16,
    text_pad=0.30,
    use_ui_color=True,
    weight="NORMAL",
    fit_via_scale=False,
)
ch08_10_plate = partial(
    chapter_plate,
    engine=None,
    prefix="ch08_10",
    darken=0.5,
    tint=0.45,
    scrims=(("top", 0.92, 0.42), ("bottom", 0.92, 0.52)),
)

_UNSET = object()


def ar_line(
    text: str,
    max_width: float,
    *,
    size: int = SIZE.body,
    color: str = C.CREAM,
    weight: str | None = None,
    bg: str = C.BG,
    aligned_edge=_UNSET,
    **kwargs,
):
    """Canonical single-line RTL Arabic text helper wrapping `fit_arabic_text`."""
    from manim import RIGHT

    edge = RIGHT if aligned_edge is _UNSET else aligned_edge
    call_kw = {
        "max_width": max_width,
        "size": size,
        "color": color,
        "bg": bg,
        "max_lines": 1,
        "aligned_edge": edge,
        "strict_single_line": True,
        **kwargs,
    }
    if weight is not None:
        call_kw["weight"] = weight
    return fit_arabic_text(text, **call_kw)


def plinth_with_mob(
    mob,
    accent: str,
    *,
    width: float = 2.45,
    height: float = 0.07,
    depth: float = 0.22,
    fill_opacity: float = 0.88,
    buff: float = 0.14,
    tilt_deg=_UNSET,
):
    """Assemble `mob` atop a matching 3D plinth (`Group(mob, plinth)`) and return `(group, plinth)`."""
    from manim import DOWN, Group

    plinth_kw = {"height": height, "depth": depth, "fill_opacity": fill_opacity}
    if tilt_deg is not _UNSET:
        plinth_kw["tilt_deg"] = tilt_deg
    plinth = plinth_3d(width, accent, **plinth_kw)
    return Group(mob, plinth).arrange(DOWN, buff=buff), plinth


def fg_float(
    mob,
    *,
    amp: float = 0.03,
    freq: float = 1.4,
    phase: float | None = None,
) -> list:
    """Return a single-element foreground float motion spec list."""
    opts: dict[str, float] = {"amp": amp, "freq": freq}
    if phase is not None:
        opts["phase"] = phase
    return [("float", mob, opts)]


def fg_pulse(
    mob,
    *,
    base_opacity: float = 0.88,
    amp: float = 0.10,
    freq: float = 2.0,
    phase: float | None = None,
    scale_amp: float | None = None,
) -> list:
    """Return a single-element foreground pulse motion spec list."""
    opts: dict[str, float] = {"base_opacity": base_opacity, "amp": amp, "freq": freq}
    if phase is not None:
        opts["phase"] = phase
    if scale_amp is not None:
        opts["scale_amp"] = scale_amp
    return [("pulse", mob, opts)]


def fg_float_pulse(
    float_mob,
    pulse_mob,
    *,
    amp: float = 0.03,
    freq: float = 1.4,
    phase: float | None = None,
    base_opacity: float = 0.88,
    pulse_amp: float = 0.10,
    pulse_freq: float = 2.0,
    pulse_phase: float | None = None,
) -> list:
    """Return the canonical float + plinth-pulse foreground motion spec list."""
    return [
        *fg_float(float_mob, amp=amp, freq=freq, phase=phase),
        *fg_pulse(pulse_mob, base_opacity=base_opacity, amp=pulse_amp, freq=pulse_freq, phase=pulse_phase),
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


__all__ = [
    "CH02_PLATES",
    "CH05_PLATES",
    "CH11_PLATES",
    "chapter_plate",
    "ch08_10_plate",
    "ar_line",
    "ar_scaled",
    "ar_bullet",
    "plinth_with_mob",
    "fg_float",
    "fg_pulse",
    "fg_float_pulse",
    "iraq_pass_phone",
    "smartphone_mockup",
    "ar",
    "ar_paragraph",
    "ar_title",
    "rtl_row",
    "rtl_stack",
    "centered_stack",
    "orbital_telemetry_ring",
    "rtl_grid",
    "progress_bar_rtl",
    "bar_chart_rtl",
    "speedometer_gauge",
    "lock_2d_hud",
    "show_cued",
    "cine_cued_hud",
    "cine_graph_hud",
    "cine_linear_hud",
    "cue_word_timestamps",
    "play_motion",
    "shot_bignum",
    "framed_portrait_clean",
]
