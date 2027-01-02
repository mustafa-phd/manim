"""Brand logo, safe-bounds clamping, RTL layout helpers, and shot transitions.

Owns the persistent top-left logo rasterizer (`assets/brand/logo_nobg.svg`),
direct image-to-image crossfade transitions (never through black), and
EBU R95 / SMPTE ST 2046-1 title-safe bounds clamping (10% side margins, 80% safe width).
"""
from __future__ import annotations

from dataclasses import dataclass
import math

import numpy as np
from manim import (
    DOWN,
    LEFT,
    ORIGIN,
    RIGHT,
    UP,
    Arc,
    Circle,
    Dot,
    FadeIn,
    Group,
    Line,
    Polygon,
    MarkupText,
    Rectangle,
    RoundedRectangle,
    Text,
    VGroup,
    VMobject,
)

from components.arabic import (
    default_kufi_weight,
    ar,
    ar_body_line,
    ar_decimal_number,
    ar_title,
    get_active_word_timestamps,
    pop_in,
    resolve_word_timestamps_for_text,
    write_rtl,
)
from components.icons import (
    DEFAULT_SUBPROCESS_TIMEOUT,
    LOGO_BUNDLED_PNG,
    LOGO_CACHE_DIR,
    LOGO_SVG,
    ensure_logo,
    header,
    sanitize_svg_markup as sanitize_svg_markup,
)
from components.tokens import (
    C,
    EASE,
    EBU_R95_SIDE_MARGIN_RATIO,
    EBU_R95_TITLE_SAFE_RATIO,
    HEADLINE_MAX_WIDTH,
    SIZE,
    MIN_FONT_SIZE,
    REPO_ROOT,
    SAFE_CONTENT_WIDTH,
    SAFE_X_DEFAULT,
    SAFE_Y_DEFAULT,
    SAFE_ZONES,
    SIDE_MARGIN,
    SMPTE_ST_2046_1_ACTION_SAFE,
    LayoutOverflowError,
    clear_scene_fg_motion,
    fit,
    fit_box_with_font_tracking,
    is_text_mobject,
    rtl_row,
    safe_ui_opacity as _safe_ui_opacity,
    scale_with_font_tracking,
    tag_ui_contrast,
    text_color as _text_color,
    ui_color as _ui_color,
)

# 80% EBU R95 / SMPTE ST 2046-1 title-safe bounds on 16:9 frame (14.2222 x 8.0 -> ±5.69, ±3.20;
# exact 10% margins on all four sides: 1.42 left/right, 0.80 top/bottom -> 80% safe width 11.38)
SAFE_X = SAFE_X_DEFAULT
SAFE_Y = SAFE_Y_DEFAULT
SAFE_Y_BOTTOM = -SAFE_Y

_CARD_COMPACT_HOOK = None


def register_card_compactor(fn) -> None:
    """Register card-padding compaction hook from `components.cards` without circular imports."""
    global _CARD_COMPACT_HOOK
    _CARD_COMPACT_HOOK = fn


def _clear_scene_fg_motion(scene, *extra_mobs) -> None:
    """Clear tracked foreground motion updaters on `scene` without importing `components.shot_helpers`.

    Preserves the persistent brand logo's orbital updater (`_is_brand_logo`).
    """
    clear_scene_fg_motion(scene, *extra_mobs)


def _dissolve_plate(scene, plate, run_time=0.55, sweep_stray=True):
    """Unified direct image-to-image plate dissolve (never through black, never FadeOut on text).

    Clears the outgoing shot's tracked foreground motion updaters right before removing
    outgoing foreground mobjects (preserving `_is_brand_logo`), and automatically registers
    the 2D background plate as fixed-in-frame on 3D scenes so 2D photo plates never tilt
    or skew during 3D camera focus pushes.
    """
    ensure_logo(scene)
    if plate is not None:
        plate._is_2d_plate = True
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is None:
        scene.add(plate)
        if hasattr(scene, "register_fixed_hud"):
            scene.register_fixed_hud(plate)
        elif hasattr(scene, "add_fixed_in_frame_mobjects"):
            scene.add_fixed_in_frame_mobjects(plate)
    else:
        parts = list(prev.submobjects)  # parts[0] is the previous plate
        prev_plate = parts[0] if parts else None
        logo_id = id(getattr(scene, "_logo_mob", None))
        prev_hud = getattr(scene, "_shot_fixed_hud", ())
        if prev_hud:
            stale_hud = [
                m for m in prev_hud
                if m is not None and id(m) != logo_id and m is not prev_plate
            ]
            if stale_hud and hasattr(scene, "remove_fixed_in_frame_mobjects"):
                scene.remove_fixed_in_frame_mobjects(*stale_hud)
            fixed_list = getattr(scene, "_fixed_hud_mobjects", None)
            if isinstance(fixed_list, list) and stale_hud:
                stale_ids = {id(m) for m in stale_hud}
                fixed_list[:] = [m for m in fixed_list if id(m) not in stale_ids]
            scene._shot_fixed_hud = (prev_plate,) if prev_plate is not None else ()
        if sweep_stray:
            keep = {logo_id}
            if prev_plate is not None:
                keep.add(id(prev_plate))
                for m in prev_plate.get_family():
                    keep.add(id(m))
            stray = [mob for mob in list(scene.mobjects) if id(mob) not in keep]
            _clear_scene_fg_motion(scene, *parts[1:], *stray)
            for mob in stray:
                scene.remove(mob)
        else:
            _clear_scene_fg_motion(scene, *parts[1:])
            for m in parts[1:]:
                scene.remove(*m.get_family())
        if hasattr(scene, "register_fixed_hud"):
            scene.register_fixed_hud(plate)
        elif hasattr(scene, "add_fixed_in_frame_mobjects"):
            scene.add_fixed_in_frame_mobjects(plate)
        scene.play(FadeIn(plate), run_time=run_time, rate_func=EASE.standard)
        if prev_plate is not None:
            scene.remove(*prev_plate.get_family())
            if hasattr(scene, "remove_fixed_in_frame_mobjects"):
                scene.remove_fixed_in_frame_mobjects(prev_plate)
            fixed_list = getattr(scene, "_fixed_hud_mobjects", None)
            if isinstance(fixed_list, list):
                fixed_list[:] = [m for m in fixed_list if m is not prev_plate]
        scene._shot_fixed_hud = (plate,) if plate is not None else ()
        scene._prev_shot_group = None
    ensure_logo(scene)
    if plate is not None:
        scene._active_plate = plate


def crossfade_plate(scene, plate, run_time=0.55):
    """Image-to-image dissolve, never through black, no word dimmed."""
    _dissolve_plate(scene, plate, run_time=run_time, sweep_stray=True)


def transition_plate(scene, plate, run_time=0.55):
    """Direct dissolve sweeping all stray motion extras while keeping logo frontmost."""
    _dissolve_plate(scene, plate, run_time=run_time, sweep_stray=True)


def store_shot(scene, group):
    """Keep the settled shot on screen; the next shot crossfades from it."""
    scene._prev_shot_group = group
    ensure_logo(scene)


def _is_leaf_text_mobject(mob) -> bool:
    """Return True if `mob` is an atomic text block that `write_rtl()` animates directly."""
    return is_text_mobject(mob, text_types=(Text, MarkupText), check_multiline=True)


def collect_reveal_parts(mob) -> tuple[list, list]:
    """Classify children of `mob` into `(text_children, accent_children)` for semantic reveal."""
    if mob is None:
        return [], []
    if _is_leaf_text_mobject(mob):
        return [mob], []
    if getattr(mob, "_is_header_text", False):
        return [mob], []
    if not isinstance(mob, (VGroup, Group)) or not getattr(mob, "submobjects", None):
        if getattr(mob, "source_text", None) or getattr(mob, "text", None):
            return [mob], []
        return [], [mob]

    text_parts: list = []
    accent_parts: list = []
    for child in mob.submobjects:
        if _is_leaf_text_mobject(child) or getattr(child, "_is_header_text", False):
            text_parts.append(child)
        elif isinstance(child, (VGroup, Group)) and getattr(child, "submobjects", None):
            sub_texts, sub_accents = collect_reveal_parts(child)
            if sub_texts:
                text_parts.extend(sub_texts)
                accent_parts.extend(sub_accents)
            else:
                accent_parts.append(child)
        elif getattr(child, "source_text", None) or getattr(child, "text", None):
            text_parts.append(child)
        else:
            accent_parts.append(child)
    return text_parts, accent_parts


def _ts_entry_bounds(entry):
    if isinstance(entry, dict):
        s = float(entry["start"])
        return s, max(s, float(entry.get("end", s)))
    if isinstance(entry, (tuple, list)) and len(entry) >= 2:
        s, e = (float(entry[1]), float(entry[2])) if (len(entry) >= 3 and isinstance(entry[0], str)) else (float(entry[0]), float(entry[1]))
        return s, max(s, e)
    s = float(entry)
    return s, s


def _ts_span(ts_list) -> float:
    if not ts_list:
        return 0.0
    bounds = [_ts_entry_bounds(e) for e in ts_list]
    return max(0.0, max(e for _, e in bounds) - min(s for s, _ in bounds))


def _partition_reveal_timestamps(part_sources, word_timestamps, active_asr):
    n_parts = len(part_sources)
    per_part_ts: list = [None] * n_parts
    word_counts = [max(1, len(src.split())) for src in part_sources]
    if word_timestamps:
        ts_seq = list(word_timestamps)
        n_ts = len(ts_seq)
        if n_ts >= n_parts:
            cursor = 0
            if n_ts == sum(word_counts):
                for idx, wc in enumerate(word_counts):
                    per_part_ts[idx], cursor = ts_seq[cursor:cursor + wc], cursor + wc
            else:
                total_wc, acc = float(sum(word_counts)), 0.0
                for idx, wc in enumerate(word_counts):
                    acc += wc
                    end_idx = n_ts if idx == n_parts - 1 else max(cursor + 1, min(n_ts - (n_parts - 1 - idx), round(n_ts * acc / total_wc)))
                    per_part_ts[idx], cursor = ts_seq[cursor:end_idx], end_idx
            return per_part_ts
        cursor_t = _ts_entry_bounds(ts_seq[0])[0]
        for idx, src in enumerate(part_sources):
            matched = resolve_word_timestamps_for_text(src, words=active_asr, start_time=cursor_t) if active_asr and src else None
            if matched:
                per_part_ts[idx], cursor_t = matched, max(_ts_entry_bounds(e)[1] for e in matched)
            elif idx == 0:
                per_part_ts[idx] = ts_seq
    elif active_asr:
        cursor_t = None
        for idx, src in enumerate(part_sources):
            if src and (matched := resolve_word_timestamps_for_text(src, words=active_asr, start_time=cursor_t)):
                per_part_ts[idx], cursor_t = matched, max(_ts_entry_bounds(e)[1] for e in matched)
    return per_part_ts


def reveal_text(scene, mob, run_time=0.9, plate_mob=None, word_timestamps=None):
    """Kinetic RTL text reveal at full brightness while keeping background plates subtly drifting."""
    active_plate = plate_mob if plate_mob is not None else getattr(scene, "_active_plate", None)
    if active_plate is not None and getattr(scene, "_active_plate", None) is None:
        scene._active_plate = active_plate

    def _play_with_drift(*anims, rt: float):
        if active_plate is not None and not getattr(active_plate, "updaters", None):
            scene.play(*anims, active_plate.animate.scale(1.0 + 0.006 * max(0.2, float(rt))), run_time=rt, rate_func=EASE.enter)
        else:
            scene.play(*anims, run_time=rt, rate_func=EASE.enter)

    text_parts, accent_parts = collect_reveal_parts(mob)
    if not text_parts:
        _play_with_drift(pop_in(mob, shift=UP * 0.18), rt=0.6)
        return

    if len(text_parts) >= 2:
        xs, ys = [float(m.get_x()) for m in text_parts], [float(m.get_y()) for m in text_parts]
        key_fn = (lambda m: -float(m.get_x())) if ((max(xs) - min(xs)) > 0.3 and (max(ys) - min(ys)) < 0.8) else (lambda m: -float(m.get_y()))
        text_parts.sort(key=key_fn)

    active_asr = get_active_word_timestamps()
    total_rt = max(0.2, float(run_time))
    if len(text_parts) == 1:
        child = text_parts[0]
        child_ts = word_timestamps
        if not child_ts and active_asr:
            child_ts = resolve_word_timestamps_for_text(getattr(child, "source_text", None) or getattr(child, "text", None)) or None
        _play_with_drift(write_rtl(child, word_timestamps=child_ts, total_duration=total_rt), *(pop_in(a) for a in accent_parts), rt=total_rt)
        return

    part_sources = [str(getattr(m, "source_text", None) or getattr(m, "text", None) or "").strip() for m in text_parts]
    per_part_ts = _partition_reveal_timestamps(part_sources, word_timestamps, active_asr)
    char_weights = [max(1, len(src)) for src in part_sources]
    asr_spans = [_ts_span(ts) for ts in per_part_ts]
    if any(sp > 1e-4 for sp in asr_spans):
        sec_per_char = sum(sp for sp in asr_spans if sp > 1e-4) / max(1.0, float(sum(cw for cw, sp in zip(char_weights, asr_spans) if sp > 1e-4)))
        weights = [sp if sp > 1e-4 else (cw * sec_per_char) for cw, sp in zip(char_weights, asr_spans)]
    else:
        weights = [float(cw) for cw in char_weights]

    total_w = float(sum(weights))
    for idx, (child, child_ts, w) in enumerate(zip(text_parts, per_part_ts, weights)):
        child_rt = total_rt * (w / total_w)
        anims = [write_rtl(child, word_timestamps=child_ts, total_duration=child_rt)]
        if idx == 0 and accent_parts:
            anims.extend(pop_in(acc) for acc in accent_parts)
        _play_with_drift(*anims, rt=child_rt)


def rtl_stack(*items, buff=0.24, aligned_edge=RIGHT):
    """Vertical Arabic stack right-aligned (`aligned_edge=RIGHT`) by default."""
    cls = VGroup if all(isinstance(it, VMobject) for it in items) else Group
    return cls(*items).arrange(DOWN, buff=buff, aligned_edge=aligned_edge)


def centered_stack(*items, buff=0.22):
    """Vertical stack horizontally centered (`aligned_edge=ORIGIN`) by default.

    Ideal for stacking a visual (e.g., `smartphone_mockup`, badge, or emblem) directly
    above a wider caption so the visual is always centered over the caption.
    """
    cls = VGroup if all(isinstance(it, VMobject) for it in items) else Group
    return cls(*items).arrange(DOWN, buff=buff, aligned_edge=ORIGIN)


def labeled_visual(visual, label, *, buff: float = 0.22, position: str = "below"):
    """Pair a visual mobject with a label/caption automatically centered on the X-axis.

    Guarantees `abs(visual.get_x() - label.get_x()) < 1e-3` regardless of whether the
    caption is wider or narrower than the visual object.
    """
    pos = str(position or "below").strip().lower()
    if pos == "above":
        grp = centered_stack(label, visual, buff=float(buff))
    else:
        grp = centered_stack(visual, label, buff=float(buff))
    grp.visual = visual
    grp.label = label
    return grp


def resolve_primary_visual_target(mob):
    """Return a primary visual sub-target (e.g. `gauge.ring`, `labeled_visual.visual`, or `portrait`) if distinct."""
    if mob is None:
        return None
    for attr in ("ring", "visual", "portrait", "icon_mob", "prop"):
        cand = getattr(mob, attr, None)
        if cand is not None and cand is not mob and hasattr(cand, "get_y"):
            return cand
    return None


def align_opposite_y(right_mob, left_mob, align_y_target) -> None:
    """Vertically center the opposite column to `align_y_target.get_y()`."""
    if align_y_target is None:
        return
    left_ids = {id(m) for m in left_mob.get_family()}
    mover = right_mob if id(align_y_target) in left_ids else left_mob
    dy = float(align_y_target.get_y()) - float(mover.get_y())
    if abs(dy) > 1e-6:
        mover.shift(UP * dy)


def symmetric_column_pair(visual, text_block, *, buff: float = 0.22, visual_position: str = "above"):
    """Center a visual prop horizontally over its paired text block (never pinned to a divider)."""
    pos = str(visual_position or "above").strip().lower()
    if pos == "below":
        col = centered_stack(text_block, visual, buff=float(buff))
    else:
        col = centered_stack(visual, text_block, buff=float(buff))
    col.visual = visual
    col.text_block = text_block
    return col


def _extract_column_slot(col, names: tuple[str, ...]):
    """Resolve a named child slot from a column mobject or dict."""
    if isinstance(col, dict):
        for name in names:
            if col.get(name) is not None:
                return col[name]
        return None
    for name in names:
        val = getattr(col, name, None)
        if val is not None:
            return val
    return None


def align_rtl_columns(
    columns,
    *,
    buff: float | None = None,
    rtl: bool = True,
    visual_top_y: float | None = None,
    title_top_y: float | None = None,
    plinth_bottom_y: float | None = None,
):
    """Descender-safe multi-column baseline helper across 2 or 3 RTL columns.

    Aligns:
    - Visual tops (`get_top()[1]`) uniformly across columns.
    - Title baselines via descender-invariant cap/ascender top (`get_top()[1]`),
      so Arabic descenders (`ي`, `ق`, `ج`, `ر`, `ن`, `و`) never shift heading baselines.
    - Bottom plinths (`get_bottom()[1]`) uniformly across columns.
    """
    cols = list(columns)
    if not cols:
        return cols
    row = None
    if buff is not None:
        if rtl:
            row = rtl_row(*cols, buff=float(buff), aligned_edge=UP)
        else:
            cls = VGroup if all(isinstance(c, VMobject) for c in cols) else Group
            row = cls(*cols).arrange(RIGHT, buff=float(buff), aligned_edge=UP)

    visuals = [v for c in cols if (v := _extract_column_slot(c, ("visual", "icon_mob", "prop"))) is not None]
    if len(visuals) >= 2 or (visuals and visual_top_y is not None):
        target_v_top = float(visual_top_y) if visual_top_y is not None else max(float(v.get_top()[1]) for v in visuals)
        for v in visuals:
            dy = target_v_top - float(v.get_top()[1])
            if abs(dy) > 1e-6:
                v.shift(UP * dy)

    titles = [t for c in cols if (t := _extract_column_slot(c, ("title_mob", "title", "heading"))) is not None]
    if len(titles) >= 2 or (titles and title_top_y is not None):
        target_t_top = float(title_top_y) if title_top_y is not None else min(float(t.get_top()[1]) for t in titles)
        for t in titles:
            dy = target_t_top - float(t.get_top()[1])
            if abs(dy) > 1e-6:
                t.shift(UP * dy)

    rules = [r for c in cols if (r := _extract_column_slot(c, ("rule", "divider_rule", "header_rule"))) is not None]
    if len(rules) >= 2:
        target_r_bot = min(float(r.get_bottom()[1]) for r in rules)
        for r in rules:
            dy = target_r_bot - float(r.get_bottom()[1])
            if abs(dy) > 1e-6:
                r.shift(UP * dy)

    plinths = [p for c in cols if (p := _extract_column_slot(c, ("plinth", "base_plinth", "footer"))) is not None]
    if len(plinths) >= 2 or (plinths and plinth_bottom_y is not None):
        target_p_bot = (
            float(plinth_bottom_y) if plinth_bottom_y is not None else min(float(p.get_bottom()[1]) for p in plinths)
        )
        for p in plinths:
            dy = target_p_bot - float(p.get_bottom()[1])
            if abs(dy) > 1e-6:
                p.shift(UP * dy)

    if row is not None:
        row.columns = cols
        return row
    return cols


def rtl_rail_column(
    body,
    accent: str,
    *,
    rail_width: float = 0.055,
    buff: float = 0.22,
    aligned_edge=ORIGIN,
    opacity: float = 0.95,
    height: float | None = None,
):
    """Build an RTL column with its vertical accent rail strictly on the RIGHT edge."""
    rail_h = float(height) if height is not None else max(0.40, float(body.height))
    rail = divider(color=accent, width=float(rail_width), height=rail_h, orientation="v", style="bar", opacity=float(opacity))
    col = rtl_row(rail, body, buff=float(buff), aligned_edge=aligned_edge)
    col.rail = rail
    col.body = body
    for attr in ("title_mob", "visual", "plinth", "base_plinth", "rule", "divider_rule"):
        if hasattr(body, attr):
            setattr(col, attr, getattr(body, attr))
    return col


def _parent_inner_bounds(
    parent,
    *,
    pad_x: float = 0.18,
    pad_y: float = 0.16,
    target_submobject=None,
    clamp_to_narrowest: bool = True,
) -> tuple[float, float, float, float]:
    """Return strictly inset inner bounds `(x0, x1, y0, y1)` for a parent card or 3D stack.

    When `target_submobject` is given, clamps strictly inside that sub-mobject.
    Otherwise, when `clamp_to_narrowest=True`, intersects horizontal bounds with any
    structural child whose width is at least 45% of the parent width (e.g. narrowest
    stacked 3D slab), and accounts for inner rim padding so scan beams never overhang.
    """
    eff_parent = target_submobject if target_submobject is not None else parent
    vis_fn = getattr(eff_parent, "get_visible_bounds", None)
    bounds = None
    if callable(vis_fn):
        try:
            cand = vis_fn()
            if isinstance(cand, (tuple, list)) and len(cand) == 4:
                bounds = tuple(float(v) for v in cand)
        except Exception:
            bounds = None
    if bounds is not None:
        x0, x1, y0, y1 = bounds
    else:
        x0 = float(eff_parent.get_left()[0])
        x1 = float(eff_parent.get_right()[0])
        y0 = float(eff_parent.get_bottom()[1])
        y1 = float(eff_parent.get_top()[1])
    w = max(0.0, x1 - x0)
    h = max(0.0, y1 - y0)
    if target_submobject is None and clamp_to_narrowest and w > 0.25:
        subs = getattr(eff_parent, "submobjects", None) or ()
        for sub in subs:
            try:
                sw = float(sub.width)
            except Exception:
                continue
            if 0.45 * w <= sw < w - 1e-3:
                sx0 = float(sub.get_left()[0])
                sx1 = float(sub.get_right()[0])
                x0 = max(x0, sx0)
                x1 = min(x1, sx1)
        w = max(0.0, x1 - x0)
    # Account for outer card rim / border stroke if present on parent
    rim_inset = float(getattr(eff_parent, "rim_inset", 0.0) or 0.0)
    if rim_inset <= 0.0 and hasattr(eff_parent, "border_rect"):
        rim_inset = 0.06
    eff_px = min(max(0.0, float(pad_x)) + rim_inset, max(0.0, w * 0.45))
    eff_py = min(max(0.0, float(pad_y)) + rim_inset, max(0.0, h * 0.45))
    return (x0 + eff_px, x1 - eff_px, y0 + eff_py, y1 - eff_py)


def bounded_scan_line(
    parent,
    *,
    color: str = C.TEAL_LIGHT,
    pad_x: float = 0.18,
    pad_y: float = 0.16,
    stroke_width: float = 2.2,
    opacity: float = 0.88,
    y_frac: float = 0.5,
    z_offset: float = 0.04,
    target_submobject=None,
    clamp_to_narrowest: bool = True,
):
    """Build a horizontal scan line strictly bounded inside `parent`'s inner rim."""
    ix0, ix1, iy0, iy1 = _parent_inner_bounds(
        parent,
        pad_x=pad_x,
        pad_y=pad_y,
        target_submobject=target_submobject,
        clamp_to_narrowest=clamp_to_narrowest,
    )
    frac = max(0.0, min(1.0, float(y_frac)))
    y = iy0 + frac * (iy1 - iy0)
    eff_parent = target_submobject if target_submobject is not None else parent
    parent_z = float(eff_parent.get_z()) if hasattr(eff_parent, "get_z") else 0.0
    parent_d = float(getattr(eff_parent, "depth", 0.0) or 0.0)
    z = parent_z + (parent_d / 2.0 + float(z_offset) if parent_d > 1e-4 else 0.0)
    beam = Line(
        np.array([ix0, y, z]),
        np.array([ix1, y, z]),
        color=color,
        stroke_width=float(stroke_width),
        stroke_opacity=float(opacity),
    )
    mark_lint_ignore(beam)
    beam.scan_bounds = (ix0, ix1, iy0, iy1)
    beam.scan_span = max(0.0, iy1 - iy0)
    beam.scan_center_y = (iy0 + iy1) / 2.0
    return beam


def clamp_scan_line_to_parent(
    beam,
    parent,
    *,
    pad_x: float = 0.18,
    pad_y: float = 0.16,
    target_submobject=None,
    clamp_to_narrowest: bool = True,
):
    """Constrain an existing scan line/beam strictly inside `parent`'s inner padded rim."""
    ix0, ix1, iy0, iy1 = _parent_inner_bounds(
        parent,
        pad_x=pad_x,
        pad_y=pad_y,
        target_submobject=target_submobject,
        clamp_to_narrowest=clamp_to_narrowest,
    )
    max_w = max(0.02, ix1 - ix0)
    if float(beam.width) > max_w + 1e-6 and float(beam.width) > 1e-6:
        beam.stretch_to_fit_width(max_w)
    cx = (ix0 + ix1) / 2.0
    cy = max(iy0, min(iy1, float(beam.get_center()[1])))
    cz = float(beam.get_center()[2])
    beam.move_to([cx, cy, cz])
    beam.scan_bounds = (ix0, ix1, iy0, iy1)
    beam.scan_span = max(0.0, iy1 - iy0)
    beam.scan_center_y = (iy0 + iy1) / 2.0
    return beam


def _strip_redundant_center_rail(left_col, divider) -> None:
    """Remove a vertical accent rail on the RIGHT edge of the left column when a center divider is present."""
    if left_col is None or divider is None:
        return
    rail = getattr(left_col, "rail", None)
    if rail is None:
        return
    subs = getattr(left_col, "submobjects", None) or ()
    if rail not in subs:
        return
    try:
        # In RTL layout, a left-column rail sits on its RIGHT edge directly facing the center divider.
        rail_cx = float(rail.get_center()[0])
        col_cx = float(left_col.get_center()[0])
        if rail_cx >= col_cx - 1e-3:
            left_col.remove(rail)
            left_col.rail = None
    except Exception:
        return


def _extract_column_portraits(col) -> list:
    """Return all framed portrait mobjects nested inside a split column."""
    family = col.get_family() if hasattr(col, "get_family") else (col,)
    return [
        node for node in family
        if hasattr(node, "portrait_width") or hasattr(node, "portrait_source")
    ]


def _enforce_two_col_width_budget(
    cols, divider, eff_buff: float, eff_max_w: float | None, symmetric: bool, has_pairs: bool
) -> float | None:
    """Enforce max_width column budgets for 2-column splits with a central divider."""
    if divider is None or len(cols) != 2 or eff_max_w is None:
        return None
    div_w = float(getattr(divider, "width", 0.0) or 0.0)
    slot_budget = max(1.0, (eff_max_w - div_w - 2.0 * eff_buff) / 2.0)
    p0 = _extract_column_portraits(cols[0])
    p1 = _extract_column_portraits(cols[1])
    if p0 and p1:
        max_col_w = max(float(cols[0].width), float(cols[1].width))
        if max_col_w > slot_budget + 1e-4:
            shared_scale = slot_budget / max_col_w
            for c in cols:
                fit(c, max_width=float(c.width) * shared_scale, min_font_size=MIN_FONT_SIZE)
        # Guarantee identical paired portrait dimensions after column fitting
        if len(p0) == 1 and len(p1) == 1:
            w0, w1 = float(p0[0].width), float(p1[0].width)
            if abs(w0 - w1) > 1e-3 and min(w0, w1) > 1e-4:
                target_w = min(w0, w1)
                for pm in (p0[0], p1[0]):
                    if hasattr(pm, "scale_to_fit_width"):
                        pm.scale_to_fit_width(target_w)
                    elif hasattr(pm, "scale") and float(pm.width) > 1e-4:
                        pm.scale(target_w / float(pm.width))
        return slot_budget
    if symmetric or has_pairs:
        for c in cols:
            if float(c.width) > slot_budget + 1e-4:
                fit(c, max_width=slot_budget, min_font_size=MIN_FONT_SIZE)
    else:
        total_w = float(cols[0].width) + float(cols[1].width) + div_w + 2.0 * eff_buff
        if total_w > eff_max_w + 1e-4:
            usable_cols_w = max(2.0, eff_max_w - div_w - 2.0 * eff_buff)
            for c in cols:
                if float(c.width) > slot_budget + 1e-4:
                    other_w = float(cols[1].width if c is cols[0] else cols[0].width)
                    cap_w = max(slot_budget, usable_cols_w - min(other_w, slot_budget))
                    if float(c.width) > cap_w + 1e-4:
                        fit(c, max_width=cap_w, min_font_size=MIN_FONT_SIZE)
    return slot_budget


def _build_symmetric_split_row(cols, divider, eff_buff: float, aligned_edge, has_pairs: bool, pair_buff: float, slot_budget):
    """Position 2 columns symmetrically around a central divider and align paired visuals."""
    div_w = float(getattr(divider, "width", 0.0) or 0.0)
    slot_w = max(float(cols[0].width), float(cols[1].width))
    if slot_budget is not None:
        slot_w = min(slot_w, slot_budget)
    offset_x = div_w / 2.0 + eff_buff + slot_w / 2.0
    divider.move_to([0.0, 0.0, float(divider.get_z()) if hasattr(divider, "get_z") else 0.0])
    cols[0].move_to([offset_x, 0.0, float(cols[0].get_z()) if hasattr(cols[0], "get_z") else 0.0])
    cols[1].move_to([-offset_x, 0.0, float(cols[1].get_z()) if hasattr(cols[1], "get_z") else 0.0])
    if aligned_edge is UP or (isinstance(aligned_edge, np.ndarray) and np.allclose(aligned_edge, UP)):
        top_y = max(float(cols[0].get_top()[1]), float(cols[1].get_top()[1]))
        for c in cols:
            c.shift(UP * (top_y - float(c.get_top()[1])))
    elif aligned_edge is DOWN or (isinstance(aligned_edge, np.ndarray) and np.allclose(aligned_edge, DOWN)):
        bot_y = min(float(cols[0].get_bottom()[1]), float(cols[1].get_bottom()[1]))
        for c in cols:
            c.shift(UP * (bot_y - float(c.get_bottom()[1])))
    if has_pairs:
        v0, v1 = getattr(cols[0], "visual", None), getattr(cols[1], "visual", None)
        t0, t1 = getattr(cols[0], "text_block", None), getattr(cols[1], "text_block", None)
        if v0 is not None and v1 is not None:
            mid_y = 0.5 * (float(v0.get_y()) + float(v1.get_y()))
            v0.shift(UP * (mid_y - float(v0.get_y())))
            v1.shift(UP * (mid_y - float(v1.get_y())))
            if t0 is not None and t1 is not None:
                bot_vis = min(float(v0.get_bottom()[1]), float(v1.get_bottom()[1]))
                t0.shift(UP * ((bot_vis - float(pair_buff)) - float(t0.get_top()[1])))
                t1.shift(UP * ((bot_vis - float(pair_buff)) - float(t1.get_top()[1])))
    cls = VGroup if all(isinstance(m, VMobject) for m in (cols[1], divider, cols[0])) else Group
    return cls(cols[1], divider, cols[0])


def split_columns(
    *items,
    buff: float = 0.50,
    aligned_edge=ORIGIN,
    divider=None,
    align_y_target=None,
    symmetric: bool = False,
    pair_buff: float = 0.22,
    min_divider_buff: float = 0.45,
    max_width: float | None = SAFE_CONTENT_WIDTH,
    strip_inner_rail: bool = True,
    align_headings: bool = False,
):
    """Side-by-side RTL columns (index 0 rightmost) with symmetric 80% safe-width column budgets.

    - Passing `(visual, text_block)` 2-tuples builds each column via `symmetric_column_pair()`.
    - Enforces `max_width` (default `SAFE_CONTENT_WIDTH`), `min_divider_buff` (>= 0.45 default),
      strips redundant inner vertical accent rails on the left column adjacent to a central `divider`,
      and optionally aligns paired column headings flush-top across unequal-height columns.
    """
    eff_buff = max(float(buff), float(min_divider_buff)) if divider is not None else float(buff)
    has_pairs = any(isinstance(it, tuple) and len(it) == 2 for it in items)
    cols = [
        symmetric_column_pair(it[0], it[1], buff=pair_buff)
        if (isinstance(it, tuple) and len(it) == 2)
        else it
        for it in items
    ]
    if divider is not None and len(cols) == 2 and strip_inner_rail:
        _strip_redundant_center_rail(cols[1], divider)

    eff_max_w = float(max_width) if (max_width is not None and float(max_width) > 0) else None
    slot_budget = _enforce_two_col_width_budget(cols, divider, eff_buff, eff_max_w, symmetric, has_pairs)

    if divider is not None and len(cols) == 2 and (symmetric or has_pairs):
        row = _build_symmetric_split_row(cols, divider, eff_buff, aligned_edge, has_pairs, pair_buff, slot_budget)
    else:
        seq = [cols[0], divider, cols[1]] if (divider is not None and len(cols) == 2) else cols
        row = rtl_row(*seq, buff=eff_buff, aligned_edge=aligned_edge)
    if eff_max_w is not None and float(row.width) > eff_max_w + 1e-4:
        fit(row, max_width=eff_max_w, min_font_size=MIN_FONT_SIZE)
    if len(cols) == 2:
        eff_target = align_y_target
        if eff_target is None and not has_pairs and not align_headings and (aligned_edge is None or aligned_edge is ORIGIN):
            eff_target = resolve_primary_visual_target(cols[0]) or resolve_primary_visual_target(cols[1])
        if eff_target is not None:
            align_opposite_y(cols[0], cols[1], eff_target)
    if align_headings and len(cols) >= 2:
        heads = [h for c in cols if (h := _extract_column_slot(c, ("title_mob", "title", "heading"))) is not None]
        if len(heads) == len(cols):
            target_top = max(float(h.get_top()[1]) for h in heads)
            for col, h in zip(cols, heads):
                dy = target_top - float(h.get_top()[1])
                if abs(dy) > 1e-6:
                    col.shift(UP * dy)
    row.columns = cols
    row.divider = divider
    if slot_budget is not None:
        row.column_budget = slot_budget
    return row


def place_rtl(
    mob,
    *,
    x_right=SAFE_X,
    top_y=None,
    bottom_floor=SAFE_Y_BOTTOM,
    max_width=None,
    max_height=None,
):
    """Position an Arabic RTL block flush to `x_right` inside exact 10% SMPTE title-safe bounds
    (`x in [-5.69, +5.69]`, `y in [-3.20, +3.20]`)."""
    eff_max_w = min(float(max_width), 2.0 * SAFE_X) if max_width is not None else 2.0 * SAFE_X
    avail_h = max(0.5, float(SAFE_Y if top_y is None else min(float(top_y), SAFE_Y)) - float(bottom_floor))
    eff_max_h = min(float(max_height), avail_h) if max_height is not None else avail_h
    if mob.width > eff_max_w and mob.width > 0:
        fit(mob, max_width=eff_max_w, min_font_size=MIN_FONT_SIZE)
    if mob.height > eff_max_h and mob.height > 0 and mob.width > 0:
        fit(mob, max_width=mob.width * (eff_max_h / mob.height), min_font_size=MIN_FONT_SIZE)
    dx = float(x_right) - float(mob.get_right()[0])
    mob.shift(RIGHT * dx)
    if top_y is not None:
        mob.shift(UP * (float(top_y) - float(mob.get_top()[1])))
    if mob.get_left()[0] < -SAFE_X:
        mob.shift(RIGHT * (-SAFE_X - mob.get_left()[0]))
    if mob.get_right()[0] > SAFE_X:
        mob.shift(LEFT * (mob.get_right()[0] - SAFE_X))
    if mob.get_top()[1] > SAFE_Y:
        mob.shift(DOWN * (mob.get_top()[1] - SAFE_Y))
    if mob.get_bottom()[1] < float(bottom_floor):
        mob.shift(UP * (float(bottom_floor) - mob.get_bottom()[1]))
    return mob


def clamp_safe(mob, safe_x=SAFE_X, safe_y=SAFE_Y, safe_y_bottom=None, *, strict=True):
    """Clamp mob strictly inside horizontal |x|<=safe_x and vertical [safe_y_bottom, safe_y]
    (defaulting bottom to -abs(safe_y) = -3.20 for exact 10% margins on all four sides).

    Attempts proportional `fit()` while respecting the 38pt mobile floor and compacts
    excess card vertical padding before failing. When `strict=True` (default) and content
    still exceeds `2*safe_x` or `[y_bottom, y_top]` at `MIN_FONT_SIZE`, raises
    `LayoutOverflowError` instead of silently overflowing outside the safe frame.
    """
    sx = abs(float(safe_x))
    y_top = float(safe_y)
    y_bottom = float(safe_y_bottom) if safe_y_bottom is not None else -abs(y_top)
    max_safe_w = 2.0 * sx
    max_safe_h = y_top - y_bottom

    if max_safe_w > 0 and float(mob.width) > max_safe_w:
        fit(mob, max_width=max_safe_w, min_font_size=MIN_FONT_SIZE)
    if max_safe_h > 0 and float(mob.height) > max_safe_h and float(mob.width) > 0:
        desired_h_ratio = max_safe_h / float(mob.height)
        fit(mob, max_width=float(mob.width) * desired_h_ratio, min_font_size=MIN_FONT_SIZE)
    if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-4:
        if _CARD_COMPACT_HOOK is not None and _CARD_COMPACT_HOOK(mob, min_pad_y=0.22):
            if float(mob.height) > max_safe_h and float(mob.width) > 0:
                desired_h_ratio = max_safe_h / float(mob.height)
                fit(mob, max_width=float(mob.width) * desired_h_ratio, min_font_size=MIN_FONT_SIZE)

    if strict:
        if max_safe_w > 0 and float(mob.width) > max_safe_w + 1e-4:
            raise LayoutOverflowError(
                f"Content width ({mob.width:.2f}) exceeds safe span ({max_safe_w:.2f}, "
                f"|x|<={sx:.2f}) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )
        if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-4:
            raise LayoutOverflowError(
                f"Content height ({mob.height:.2f}) exceeds safe vertical span ({max_safe_h:.2f}, "
                f"y=[{y_bottom:.2f}, {y_top:.2f}]) at MIN_FONT_SIZE={MIN_FONT_SIZE}pt."
            )

    dx = dy = 0.0
    if max_safe_w > 0 and float(mob.width) > max_safe_w + 1e-6:
        dx = -float(mob.get_center()[0])
    else:
        if float(mob.get_right()[0]) > sx:
            dx = sx - float(mob.get_right()[0])
        elif float(mob.get_left()[0]) < -sx:
            dx = -sx - float(mob.get_left()[0])

    if max_safe_h > 0 and float(mob.height) > max_safe_h + 1e-6:
        dy = y_bottom - float(mob.get_bottom()[1])
    else:
        if float(mob.get_top()[1]) > y_top:
            dy = y_top - float(mob.get_top()[1])
        if float(mob.get_bottom()[1]) + dy < y_bottom:
            dy = y_bottom - float(mob.get_bottom()[1])

    if dx or dy:
        mob.shift([dx, dy, 0])

    if strict and (
        float(mob.get_left()[0]) < -sx - 1e-3
        or float(mob.get_right()[0]) > sx + 1e-3
        or float(mob.get_bottom()[1]) < y_bottom - 1e-3
        or float(mob.get_top()[1]) > y_top + 1e-3
    ):
        raise LayoutOverflowError(
            f"Clamped bbox ([{mob.get_left()[0]:.2f}, {mob.get_right()[0]:.2f}] x "
            f"[{mob.get_bottom()[1]:.2f}, {mob.get_top()[1]:.2f}]) breaches safe bounds "
            f"([{-sx:.2f}, {sx:.2f}] x [{y_bottom:.2f}, {y_top:.2f}])."
        )
    return mob


def mark_lint_ignore(mob):
    """Mark decorative geometric rules/hairlines so FrameLinter skips intentional visual dividers."""
    for child in mob.get_family():
        child.lint_ignore = True
    return mob


def divider(
    color: str = C.GOLD,
    width: float = 1.35,
    *,
    height: float | None = None,
    orientation: str = "h",
    style: str = "line",
    stroke_width: float = 1.5,
    opacity: float = 0.90,
    bg: str | None = None,
):
    """Canonical boxless divider / accent rule / accent rail primitive.

    - `orientation="h"` (default): horizontal `Line` of length `width` (or filled `Rectangle`
      when `style="rule"` with height `height or 0.04`).
    - `orientation="v"`: vertical `Line` of length `height or width` (or filled `Rectangle`
      when `style="rule"` with width `width` and height `height or 0.48`).
    - Always enforces WCAG 2.2 AA (>= 3.0:1) & APCA (|Lc| >= 45) contrast on `bg` (defaults to `C.BG`).
    """
    eff_bg = C.BG if bg is None else bg
    eff_color = _ui_color(color, eff_bg)
    eff_op = _safe_ui_opacity(eff_color, eff_bg, opacity)
    orient = str(orientation or "h").strip().lower()
    if str(style or "line").strip().lower() in ("rule", "bar"):
        if orient.startswith("v"):
            rw = float(width) if float(width) < 0.5 else 0.045
            rh = float(height) if height is not None else float(width)
        else:
            rw = float(width)
            rh = float(height) if height is not None else 0.04
        return tag_ui_contrast(
            Rectangle(width=rw, height=rh, fill_color=eff_color, fill_opacity=eff_op, stroke_width=0),
            role="divider",
            check_stroke=True,
            check_fill=True,
        )
    if orient.startswith("v"):
        span = float(height) if height is not None else float(width)
        return tag_ui_contrast(
            Line(
                UP * (span / 2.0), DOWN * (span / 2.0),
                color=eff_color, stroke_width=stroke_width, stroke_opacity=eff_op,
            ),
            role="divider",
            check_stroke=True,
            check_fill=True,
        )
    span = float(width)
    return tag_ui_contrast(
        Line(
            LEFT * (span / 2.0), RIGHT * (span / 2.0),
            color=eff_color, stroke_width=stroke_width, stroke_opacity=eff_op,
        ),
        role="divider",
        check_stroke=True,
        check_fill=True,
    )


def mini_meter(
    fraction: float,
    accent: str,
    *,
    width: float = 2.6,
    height: float = 0.09,
):
    """Compact horizontal RTL fill meter with track, glowing fill, and terminal dot."""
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
    tag_ui_contrast(track, role="meter_track", check_stroke=True)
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
    tag_ui_contrast(fill, role="meter_fill", check_fill=True)
    dot = Dot(fill.get_left(), radius=height * 0.56, color=C.CREAM)
    dot.set_stroke(accent, width=1.6)
    mark_lint_ignore(dot)
    meter = VGroup(track, fill, dot)
    meter.track = track
    meter.fill = fill
    meter.dot = dot
    meter.target_fraction = frac
    return meter


def counter_num(
    value: float,
    *,
    num_decimal_places: int = 0,
    group_with_commas: bool = False,
    size: int = 62,
    color: str = C.GOLD,
    weight: str | None = "NORMAL",
):
    """LaTeX-free DecimalNumber backed by Noto Kufi Arabic `Text` for live animated counters."""
    return ar_decimal_number(
        value,
        num_decimal_places=num_decimal_places,
        group_with_commas=group_with_commas,
        size=size,
        color=color,
        weight=weight,
    )


def scaled_ar_label(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 26,
    alignment: str = "RIGHT",
    bg: str = C.BG,
    fit_via_scale: bool = False,
    weight: str | None = None,
    role: str | None = None,
    allow_latin: bool = False,
    enforce_min_floor: bool = False,
) -> VGroup:
    """Canonical single-line RTL Arabic label scaled cleanly for primary/secondary hierarchy."""
    eff_size = max(MIN_FONT_SIZE, int(size)) if enforce_min_floor else int(size)
    eff_weight = weight if weight is not None else default_kufi_weight(eff_size, role=role)
    safe_col = _text_color(color, bg)
    if fit_via_scale:
        base_pt = max(MIN_FONT_SIZE, eff_size)
        mob = ar(
            text, size=base_pt, color=safe_col,
            allow_latin=allow_latin, weight=eff_weight,
        )
        if float(eff_size) < float(base_pt):
            scale_with_font_tracking(mob, float(eff_size) / float(base_pt))
        if mob.width > max_width and mob.width > 0:
            fit_box_with_font_tracking(mob, max_width=max_width)
        return VGroup(mob)

    target = max(18, eff_size)
    base = max(MIN_FONT_SIZE, target)
    scale_ratio = target / float(base)
    lbl = ar_title(
        text, size=base, color=safe_col, max_width=max_width / scale_ratio,
        alignment=alignment, max_lines=1, strict_single_line=True,
        allow_latin=allow_latin, weight=eff_weight,
    )
    if scale_ratio < 1.0:
        scale_with_font_tracking(lbl, scale_ratio)
    return lbl


def ar_single_label(
    text: str,
    *,
    max_width: float,
    color: str = C.CREAM,
    size: int = 38,
    alignment: str = "RIGHT",
    bg: str = C.BG,
    weight: str | None = None,
    role: str | None = None,
    allow_latin: bool = False,
) -> VGroup:
    """Strict >=38pt single-line RTL Arabic label guaranteed to pass mobile layout-lint."""
    return scaled_ar_label(
        text, max_width=max_width, color=color, size=max(MIN_FONT_SIZE, int(size)),
        alignment=alignment, bg=bg, fit_via_scale=False, weight=weight, role=role,
        allow_latin=allow_latin, enforce_min_floor=True,
    )


def scaled_bullet_line(
    text: str,
    accent: str,
    max_width: float,
    size: int = 24,
    *,
    dot_radius: float = 0.052,
    buff: float = 0.14,
    text_pad: float = 0.26,
    use_ui_color: bool = False,
    fit_via_scale: bool = True,
    bg: str = C.BG,
    color: str = C.CREAM,
    weight: str | None = None,
    role: str | None = "body",
) -> VGroup:
    """Canonical single-line RTL editorial bullet with proportional dot marker."""
    dot = Dot(radius=dot_radius, color=_ui_color(accent, bg) if use_ui_color else accent, fill_opacity=0.95)
    eff_weight = weight if weight is not None else default_kufi_weight(size, role=role)
    lbl = scaled_ar_label(
        text, size=size, color=color, max_width=max_width - text_pad,
        alignment="RIGHT", bg=bg, fit_via_scale=fit_via_scale, weight=eff_weight, role=role,
    )
    return rtl_row(dot, lbl, buff=buff)


def bullet_line(
    text: str,
    accent: str,
    max_width: float,
    size: int = MIN_FONT_SIZE,
    *,
    dot_radius: float = 0.075,
    text_pad: float = 0.34,
    use_ui_color: bool = False,
    bg: str = C.BG,
    weight: str | None = None,
) -> VGroup:
    """Strictly single-line RTL editorial bullet with crisp color dot (Regular weight by default)."""
    return scaled_bullet_line(
        text, accent, max_width, size=max(MIN_FONT_SIZE, int(size)) if use_ui_color else size,
        dot_radius=dot_radius, buff=0.18, text_pad=text_pad,
        use_ui_color=use_ui_color, fit_via_scale=False, bg=bg, color=C.CREAM,
        weight=weight if weight is not None else "NORMAL", role="body",
    )


def orbital_telemetry_ring(radius: float, color: str = C.GOLD, accent: str = C.TEAL) -> VGroup:
    """Crisp segmented orbital dial ring with glowing ticks for 3D gauges and emblems."""
    outer = Circle(radius=radius, stroke_color=color, stroke_width=2.0, stroke_opacity=0.90, fill_opacity=0.0)
    arc1 = Arc(radius=radius + 0.10, start_angle=0.25, angle=1.15, stroke_color=color, stroke_width=3.6, stroke_opacity=0.92)
    arc2 = Arc(radius=radius + 0.10, start_angle=math.pi + 0.25, angle=1.15, stroke_color=accent, stroke_width=3.6, stroke_opacity=0.92)
    ticks = VGroup()
    for k in range(12):
        ang = k * (2.0 * math.pi / 12.0)
        p0 = np.array([(radius - 0.06) * math.cos(ang), (radius - 0.06) * math.sin(ang), 0.0])
        p1 = np.array([(radius + 0.05) * math.cos(ang), (radius + 0.05) * math.sin(ang), 0.0])
        ticks.add(Line(p0, p1, color=color if k % 3 == 0 else accent, stroke_width=2.4 if k % 3 == 0 else 1.4, stroke_opacity=0.94))
    return VGroup(outer, arc1, arc2, ticks)


def flow_conduit(start, end, *, lint_ignore: bool = True) -> Line:
    """Invisible ``MoveAlongPath`` flow conduit track connecting two scene points."""
    track = Line(start, end, stroke_opacity=0.0)
    return mark_lint_ignore(track) if lint_ignore else track


def fitted_rule(
    siblings,
    *,
    color: str = C.GOLD,
    min_width: float = 0.80,
    max_width: float | None = None,
    pad: float = 0.0,
    stroke_width: float = 1.6,
    opacity: float = 0.85,
    style: str = "line",
    height: float = 0.04,
):
    """Build a horizontal divider sized to the actual rendered width of `siblings`."""
    items = [siblings] if isinstance(siblings, (Group, VMobject)) else list(siblings or ())
    widths = [float(getattr(m, "width", 0.0) or 0.0) for m in items if m is not None]
    target_w = max(float(min_width), (max(widths) if widths else float(min_width)) + float(pad))
    if max_width is not None:
        target_w = min(target_w, float(max_width))
    return divider(
        color=color,
        width=target_w,
        height=height,
        orientation="h",
        style=style,
        opacity=opacity,
        stroke_width=stroke_width,
    )


def _balance_scale_beam_rig(
    left_anchor,
    right_anchor,
    beam_y,
    beam_color,
    pivot_fill,
    pivot_radius,
    left_color,
    right_color,
    *,
    show_pedestal: bool = False,
    pedestal_bottom_y: float | None = None,
):
    y_pos = float(beam_y) if beam_y is not None else max(float(left_anchor.get_top()[1]), float(right_anchor.get_top()[1])) + 0.34
    beam = Line([float(left_anchor.get_center()[0]), y_pos, 0.0], [float(right_anchor.get_center()[0]), y_pos, 0.0], color=beam_color, stroke_width=2.6)
    pivot = Circle(arc_center=beam.get_center(), radius=pivot_radius, color=beam_color, fill_color=pivot_fill, fill_opacity=1.0, stroke_width=3.5)
    chain_r = Line(beam.get_right(), right_anchor.get_top(), color=right_color, stroke_width=3.0, stroke_opacity=0.88)
    chain_l = Line(beam.get_left(), left_anchor.get_top(), color=left_color, stroke_width=3.0, stroke_opacity=0.88)
    pillar, base = None, None
    parts = []
    if show_pedestal:
        cx = float(pivot.get_center()[0])
        bot_y = (
            float(pedestal_bottom_y)
            if pedestal_bottom_y is not None
            else min(float(left_anchor.get_bottom()[1]), float(right_anchor.get_bottom()[1])) - 0.56
        )
        pillar_h = max(0.42, y_pos - bot_y)
        pillar = tag_ui_contrast(
            Rectangle(width=0.16, height=pillar_h, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.96, stroke_color=beam_color, stroke_width=1.8),
            check_stroke=True,
        )
        pillar.move_to([cx, y_pos - pillar_h / 2.0, 0.0])
        p_bot = float(pillar.get_bottom()[1])
        base = Polygon(
            [cx - 0.72, p_bot - 0.22, 0.0],
            [cx + 0.72, p_bot - 0.22, 0.0],
            [cx + 0.46, p_bot, 0.0],
            [cx - 0.46, p_bot, 0.0],
            fill_color=beam_color,
            fill_opacity=0.92,
            stroke_width=0,
        )
        parts.extend([base, pillar])
    parts.extend([beam, chain_r, chain_l, pivot])
    rig = VGroup(*parts)
    rig.beam, rig.pivot, rig.chain_r, rig.chain_l = beam, pivot, chain_r, chain_l
    rig.pillar, rig.base = pillar, base
    return rig


@dataclass(frozen=True)
class ScaleSpec:
    """Typed configuration spec for ``balance_scale``."""

    beam_half_width: float = 0.56
    pillar_height: float = 2.25
    base_style: str = "trapezoid"
    tilt_rad: float = 0.0
    tilt_dy: float = 0.16
    pan_radius: float = 0.22
    pan_drop: float = 0.48
    left_color: str = C.CORAL
    right_color: str = C.TEAL
    beam_color: str = C.GOLD
    pivot_fill: str = C.PANEL_DARK
    pivot_radius: float = 0.15
    cord_style: str = "single"
    show_dots: bool = True
    show_pedestal: bool = False
    pedestal_bottom_y: float | None = None


def balance_scale(
    *,
    spec: ScaleSpec | None = None,
    left_anchor=None,
    right_anchor=None,
    beam_y: float | None = None,
    lint_ignore: bool = False,
) -> VGroup:
    """Shared geometric balance scale builder (beam-rig mode or pedestal mode)."""
    cfg = spec or ScaleSpec()
    if left_anchor is not None and right_anchor is not None:
        rig = _balance_scale_beam_rig(
            left_anchor, right_anchor, beam_y, cfg.beam_color, cfg.pivot_fill,
            cfg.pivot_radius, cfg.left_color, cfg.right_color,
            show_pedestal=cfg.show_pedestal, pedestal_bottom_y=cfg.pedestal_bottom_y,
        )
        return mark_lint_ignore(rig) if lint_ignore else rig

    if cfg.base_style == "bar":
        base = RoundedRectangle(corner_radius=0.05, width=1.60, height=0.16, fill_color=cfg.beam_color, fill_opacity=0.95, stroke_width=0)
        pillar = Rectangle(width=0.18, height=cfg.pillar_height, fill_color=cfg.beam_color, fill_opacity=0.95, stroke_width=0).next_to(base, UP, buff=0)
        pivot = Circle(radius=max(0.13, cfg.pivot_radius), fill_color=cfg.pivot_fill, fill_opacity=1.0, stroke_color=cfg.beam_color, stroke_width=3.6).align_to(pillar, UP)
    else:
        pillar = tag_ui_contrast(
            Rectangle(width=0.16, height=cfg.pillar_height, fill_color=C.SURFACE_ELEVATED, fill_opacity=0.96, stroke_color=cfg.beam_color, stroke_width=1.8),
            check_stroke=True,
        )
        p_bot = float(pillar.get_bottom()[1])
        base = Polygon(
            [-0.72, p_bot - 0.24, 0.0],
            [0.72, p_bot - 0.24, 0.0],
            [0.46, p_bot, 0.0],
            [-0.46, p_bot, 0.0],
            fill_color=cfg.beam_color,
            fill_opacity=0.90,
            stroke_width=0,
        )
        pivot = Circle(radius=cfg.pivot_radius, fill_color=cfg.pivot_fill, fill_opacity=1.0, stroke_color=cfg.beam_color, stroke_width=3.6).next_to(pillar.get_top(), ORIGIN, buff=0)

    if cfg.cord_style == "dual":
        beam = Line(LEFT * cfg.beam_half_width, RIGHT * cfg.beam_half_width, color=cfg.beam_color, stroke_width=5.0).align_to(pivot, UP)
        pan_r = Arc(radius=cfg.pan_radius, start_angle=math.pi, angle=math.pi, color=cfg.right_color, stroke_width=4.6, fill_color=cfg.right_color, fill_opacity=0.28).next_to(beam.get_right(), DOWN, buff=cfg.pan_drop)
        pan_l = Arc(radius=cfg.pan_radius, start_angle=math.pi, angle=math.pi, color=cfg.left_color, stroke_width=4.6, fill_color=cfg.left_color, fill_opacity=0.28).next_to(beam.get_left(), DOWN, buff=cfg.pan_drop)
        cords = [
            Line(end, pt, color=cfg.beam_color, stroke_width=3.2, stroke_opacity=0.92)
            for end, pan in ((beam.get_right(), pan_r), (beam.get_left(), pan_l))
            for pt in (pan.get_left(), pan.get_right())
        ]
        arm_grp = VGroup(beam, *cords, pan_r, pan_l)
        if cfg.tilt_rad:
            arm_grp.rotate(cfg.tilt_rad, about_point=pivot.get_center())
    else:
        beam_l = pivot.get_center() + LEFT * cfg.beam_half_width + DOWN * cfg.tilt_dy
        beam_r = pivot.get_center() + RIGHT * cfg.beam_half_width + UP * cfg.tilt_dy
        beam = Line(beam_l, beam_r, color=cfg.beam_color, stroke_width=2.6)
        def _pan(pt, col, dot_r):
            items = [
                Line(pt, pt + DOWN * cfg.pan_drop, color=col, stroke_width=2.0),
                Arc(radius=cfg.pan_radius, start_angle=math.pi, angle=math.pi, stroke_color=col, stroke_width=2.4).next_to(pt + DOWN * (cfg.pan_drop + 0.06), ORIGIN, buff=0),
            ]
            if cfg.show_dots:
                items.append(Dot(pt + DOWN * cfg.pan_drop, radius=dot_r, color=col))
            return VGroup(*items)
        pan_l, pan_r = _pan(beam_l, cfg.left_color, 0.085), _pan(beam_r, cfg.right_color, 0.072)
        arm_grp = VGroup(beam, pan_l, pan_r)

    scale_mob = VGroup(base, pillar, arm_grp, pivot)
    scale_mob.beam, scale_mob.pivot, scale_mob.pan_l, scale_mob.pan_r = arm_grp, pivot, pan_l, pan_r
    scale_mob.pillar, scale_mob.base = pillar, base
    return mark_lint_ignore(scale_mob) if lint_ignore else scale_mob


def takeaway_strip(
    text: str,
    accent: str,
    width: float = 11.10,
    *,
    size: int = SIZE.body,
) -> VGroup:
    """Full-width bottom editorial takeaway strip anchored by a crisp right accent bar."""
    lbl = ar_body_line(
        text,
        size=int(size),
        color=C.CREAM,
        max_width=width - 0.55,
        alignment="RIGHT",
        strict_single_line=True,
    )
    bar = divider(
        accent,
        width=0.08,
        height=max(0.54, float(lbl.height) + 0.12),
        orientation="v",
        style="bar",
        opacity=0.95,
    )
    row = rtl_row(bar, lbl, buff=0.22)
    rule = divider(accent, width=width, opacity=0.85, stroke_width=1.6)
    return VGroup(rule, row).arrange(DOWN, buff=0.18, aligned_edge=RIGHT)


__all__ = [
    "REPO_ROOT", "LOGO_SVG", "LOGO_BUNDLED_PNG", "LOGO_CACHE_DIR",
    "SAFE_X", "SAFE_Y", "SAFE_Y_BOTTOM",
    "SAFE_CONTENT_WIDTH", "SIDE_MARGIN", "SAFE_ZONES",
    "EBU_R95_TITLE_SAFE_RATIO", "EBU_R95_SIDE_MARGIN_RATIO", "SMPTE_ST_2046_1_ACTION_SAFE",
    "HEADLINE_MAX_WIDTH", "MIN_FONT_SIZE",
    "DEFAULT_SUBPROCESS_TIMEOUT", "sanitize_svg_markup",
    "header", "ensure_logo", "crossfade_plate",
    "transition_plate", "store_shot", "reveal_text", "rtl_row", "rtl_stack", "centered_stack",
    "labeled_visual", "symmetric_column_pair", "align_rtl_columns", "rtl_rail_column",
    "bounded_scan_line", "clamp_scan_line_to_parent", "split_columns", "place_rtl",
    "LayoutOverflowError", "register_card_compactor",
    "fit", "clamp_safe",
    "mark_lint_ignore", "divider", "fitted_rule", "mini_meter", "counter_num",
    "ar_single_label", "scaled_ar_label", "bullet_line", "scaled_bullet_line",
    "orbital_telemetry_ring", "flow_conduit", "ScaleSpec", "balance_scale", "takeaway_strip",
]
