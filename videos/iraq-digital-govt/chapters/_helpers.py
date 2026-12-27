"""Shared chapter helpers for Iraq Digital Government (Chapters 01–14).

Centralizes HUD locking, word-cued choreography wrappers, SMPTE/caption-safe
re-hook & CTA beats, BiDi-immune percentage helpers, mobile-safe width fitting,
and uniform framed people portraits so `shots01_*.py`..`shots14_*.py` carry zero
duplicated boilerplate.
"""
from __future__ import annotations

from functools import partial

from components.shot_helpers import (
    CAPTION_SAFE_BOTTOM_BUFF,
    SMPTE_TOP_BUFF as SMPTE_SAFE_EDGE_BUFF,
    cine as _cine,
    cue_word_timestamps as _cue_word_timestamps,
    lock_2d_hud as _lock_2d_hud,
    play_rehook_beat,
    show_shot as _show_shot,
)
from pipeline.common import GOLD, fit, pct_num
from components.tokens import C

lock_2d_hud = partial(_lock_2d_hud, replace=True)
show_cued = partial(_show_shot, lock_hud=True)
cine_cued_hud = partial(_cine, mode="cued")
cine_graph_hud = partial(_cine, mode="graph")
cine_linear_hud = partial(_cine, mode="linear")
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
