"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, BiDi-immune percentage helpers, mobile-safe width fitting,
and uniform framed people portraits so `shots01_*.py`..`shots14_*.py` carry zero
duplicated boilerplate.
"""
from __future__ import annotations

from manim import DOWN, UP

from components.shot_helpers import (
    cine_cued as _cine_cued,
    cine_graph as _cine_graph,
    cine_linear as _cine_linear,
    shot_big as big,
    show_shot as _show_shot,
)
from pipeline.arabic_text import pop_in, write_rtl
from pipeline.common import (
    GOLD,
    clamp_safe,
    deep_icon,
    fit,
    icon,
    label_plate,
    pct_num,
    pill,
    rtl_row,
)
from pipeline.theme import C, EASE

CREAM = C.CREAM
CAPTION_SAFE_BOTTOM_BUFF = 1.25  # Clears YouTube's bottom 15% caption zone (y >= -2.8)
SMPTE_SAFE_EDGE_BUFF = 0.80      # Clears 80% SMPTE vertical safe bounds (|y| <= 3.20)


def lock_2d_hud(scene, *mobs) -> None:
    """Keep 2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves."""
    if not getattr(scene, "animate_mode", False):
        return
    prev = getattr(scene, "_shot_fixed_hud", ())
    if prev and hasattr(scene, "remove_fixed_in_frame_mobjects"):
        scene.remove_fixed_in_frame_mobjects(*prev)
    valid = [m for m in mobs if m is not None]
    scene._shot_fixed_hud = tuple(valid)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def show_cued(scene, shot_id: str, plate_mob, head, steps: list) -> None:
    """Word-cued choreography for Chapters 2–4 with 2D HUD lock."""
    _show_shot(scene, shot_id, plate_mob, head, steps)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*[m for m in (plate_mob, head) if m is not None])


def cine_cued_hud(scene, plate_mob, items: list) -> None:
    """Word-cued choreography for Chapters 5–7 with 2D plate HUD lock."""
    _cine_cued(scene, plate_mob, items)
    if getattr(scene, "animate_mode", False) and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(plate_mob)


def cine_graph_hud(scene, plate_mob, head, chunks: list, motion=None, cues=None, shot_prefix=None) -> None:
    """Graph/diagram choreography for Chapters 8–10 with 2D plate + headline HUD lock."""
    _cine_graph(scene, plate_mob, head, chunks, motion=motion, cues=cues, shot_prefix=shot_prefix)
    lock_2d_hud(scene, plate_mob, head)


def cine_linear_hud(scene, plate_mob, head, steps: list, **kw) -> None:
    """Linear kinetic choreography for Chapters 11–14 with 2D plate + headline HUD lock."""
    _cine_linear(scene, plate_mob, head, steps, **kw)
    lock_2d_hud(scene, plate_mob, head)


def fit_width(mob, max_w: float):
    """Scale mob down to `max_w` while enforcing the >= 38pt mobile typography floor."""
    return fit(mob, max_w)


def cue_word_timestamps(scene, text: str, cue_key: str | None, run_time: float):
    """Build character-weighted per-word (start, end) windows for `WriteRTL`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    words = [w for w in str(text or "").split() if w]
    if not words:
        return None
    if cue_key is not None and cue_key not in cue_times:
        return None
    span = max(0.35, float(run_time))
    weights = [max(1, len(w)) for w in words]
    total_w = float(sum(weights))
    windows, acc = [], 0.0
    for wt in weights:
        s0 = span * (acc / total_w)
        acc += wt
        s1 = span * (acc / total_w)
        windows.append((round(s0, 4), round(s1, 4)))
    return windows


def play_pill_rehook(
    scene,
    cue_key: str,
    text: str,
    accent: str = GOLD,
    icon_name: str = "arrow-left-circle-fill",
    *,
    bottom_buff: float = CAPTION_SAFE_BOTTOM_BUFF,
    word_timestamps=None,
):
    """Caption-safe, SMPTE-clamped mid-video re-hook/CTA pill beat for Chapters 2–7."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not getattr(scene, "animate_mode", False) or cue_key not in cue_times:
        return None
    scene.at(cue_key)
    rt = min(0.75, scene.dur(cue_key, cap=0.75)) if hasattr(scene, "dur") else 0.65
    label = fit(big(text, size=38, color=CREAM), 8.2)
    ic = deep_icon(icon_name, accent, height=0.44)
    badge = pill(
        rtl_row(ic, label, buff=0.22),
        accent,
        pad_x=0.52,
        pad_y=0.22,
        fill=C.BG,
        opacity=0.94,
        stroke_width=3.0,
    )
    badge.to_edge(DOWN, buff=max(CAPTION_SAFE_BOTTOM_BUFF, float(bottom_buff)))
    clamp_safe(badge)
    if word_timestamps is not None:
        ts = word_timestamps
    else:
        words = [w for w in text.split() if w]
        t0 = float(cue_times[cue_key])
        step = rt / max(len(words), 1)
        ts = [(t0 + i * step, t0 + (i + 1) * step) for i in range(len(words))] if len(words) >= 2 else None
    scene.play(
        pop_in(badge, shift=UP * 0.14),
        write_rtl(label[0], word_timestamps=ts, total_duration=rt),
        run_time=rt,
    )
    if hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(badge)
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is not None:
        prev.add(badge)
    return badge


def play_rehook_beat(
    scene,
    cue_key: str,
    text: str,
    accent: str = GOLD,
    icon_name: str = "lightning-charge-fill",
    *,
    bottom_buff: float = CAPTION_SAFE_BOTTOM_BUFF,
):
    """Caption-safe, SMPTE-clamped mid-video re-hook beat using word-aligned `WriteRTL`."""
    if not getattr(scene, "animate_mode", False):
        return None
    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_key not in cue_times:
        return None
    if hasattr(scene, "at"):
        scene.at(cue_key)
    rt = min(scene.dur(cue_key, cap=1.1), 1.1) if hasattr(scene, "dur") else 0.85
    rt = max(0.35, min(float(rt), 1.2))
    ic = icon(icon_name, accent, 0.50)
    lbl = fit(big(text, size=42, color=CREAM), 6.2)
    row = rtl_row(ic, lbl, buff=0.22)
    badge = label_plate(
        row,
        accent,
        pad_x=0.34,
        pad_y=0.16,
        fill=C.BG,
        opacity=0.94,
        radius=0.22,
        stroke_width=3,
    )
    badge.to_edge(DOWN, buff=max(CAPTION_SAFE_BOTTOM_BUFF, float(bottom_buff)))
    clamp_safe(badge)
    badge.set_z_index(40)
    word_ts = cue_word_timestamps(scene, text, cue_key, rt)
    scene.play(
        pop_in(badge[0], shift=UP * 0.14),
        pop_in(ic, shift=UP * 0.14),
        write_rtl(lbl, word_timestamps=word_ts, total_duration=rt),
        run_time=rt,
        rate_func=EASE.enter,
    )
    if hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(badge)
    return badge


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


__all__ = [
    "CAPTION_SAFE_BOTTOM_BUFF",
    "SMPTE_SAFE_EDGE_BUFF",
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
]
