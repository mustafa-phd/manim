"""Unified chapter plate engines, scene choreographers, and shared shot helpers.

Centralizes all reusable helpers previously duplicated or cross-imported across
`shots02_promises.py` .. `shots14_tests.py` so every chapter file depends ONLY on
`common.py`, `components/`, `theme.py`, and `realmedia.py` (strict DAG, zero
cross-chapter `shots*.py` imports).

All asset resolution uses canonical paths strictly contained under `assets/real/`
via `components.plates.open_asset_rgb` / `resolve_canonical_asset_path` (zero `..`),
all sizing uses modern `.scale_to_fit_width()` / `.scale_to_fit_height()`, and all
colors resolve through `theme.C` tokens.
"""
from __future__ import annotations

from contextlib import contextmanager
import math
import re

import numpy as np
from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Circle,
    Create,
    DecimalNumber,
    Dot,
    Group,
    GrowFromCenter,
    Indicate,
    LaggedStart,
    MarkupText,
    Rotate,
    Succession,
    Text,
    Transform,
    UpdateFromAlphaFunc,
    VGroup,
    VMobject,
)
from manim.animation.numbers import ChangeDecimalToValue

from components.arabic import (
    _restore_family_opacity,
    _snapshot_family_opacity,
    ar,
    get_active_word_timestamps,
    pop_in,
    resolve_word_timestamps_for_text,
    write_rtl,
)
from components.badges import (
    GOLD,
    big as _common_big,
    bignum as _common_bignum,
    qmark,
)
from components.cards import layout_portrait_shot as layout_portrait_shot
from components.cues import (
    _OVERLAY_CUE_PREFIXES as _OVERLAY_CUE_PREFIXES,
    _chapter_end_time as _chapter_end_time,
    _is_overlay_cue_key as _is_overlay_cue_key,
    _next_shot_boundary as _next_shot_boundary,
    _scene_now as _scene_now,
    is_overlay_cue_key as is_overlay_cue_key,
    next_shot_boundary as next_shot_boundary,
)
from components.icons import load_icon, paired_icon_height
from components.layout import (
    HEADLINE_MAX_WIDTH,
    REPO_ROOT,
    SAFE_X,
    SAFE_Y,
    SAFE_Y_BOTTOM,
    _collect_reveal_parts,
    centered_stack,
    clamp_safe,
    crossfade_plate,
    divider,
    ensure_logo,
    fit,
    header,
    labeled_visual,
    reveal_text,
    rtl_row,
    rtl_stack,
    split_columns,
    store_shot,
    transition_plate,
)
from components.plates import (
    DEFAULT_H,
    DEFAULT_W,
    PLATE_CACHE_VER as VER,
    ChapterPlateEngine as ChapterPlateEngine,
)
from components.sync import THREE_D_PRIMITIVE_TYPES
from components.tokens import (
    C,
    EASE,
    clear_fg_motion_updaters,
    clear_scene_fg_motion,
    filter_pure_2d_hud_targets,
    fit_box_with_font_tracking,
    is_text_mobject,
    is_world_3d_mob,
    safe_ui_opacity,
)

REAL_ROOT = REPO_ROOT / "assets" / "real"
W, H = DEFAULT_W, DEFAULT_H

# EBU R95 / SMPTE ST 2046-1 10% title-safe margins on 16:9 Manim frame (14.2222 x 8.0 -> 80% safe width 11.38)
SMPTE_TOP_BUFF = round(4.0 - SAFE_Y, 2)        # 0.80 (10% of 8.0 frame height)
SMPTE_SAFE_WIDTH = round(SAFE_X * 2.0, 2)      # 11.38 (80% EBU R95 / SMPTE ST 2046-1 safe width)
CAPTION_SAFE_BOTTOM_BUFF = round(4.0 - float(SAFE_Y), 2)  # 0.80 -> y >= -3.20 (exact 10% bottom margin)


def place_headline(head, *, x: float = 0.55, max_width: float = HEADLINE_MAX_WIDTH,
                   top_buff: float = SMPTE_TOP_BUFF):
    """Fit and position a shot headline strictly inside SMPTE 10% top/side title-safe bounds
    while preserving the >= 38pt mobile Arabic typography floor."""
    if head is None:
        return None
    cap_w = min(float(max_width), float(HEADLINE_MAX_WIDTH), float(SMPTE_SAFE_WIDTH))
    if head.width > 0.1:
        fit(head, cap_w)
    head.to_edge(UP, buff=max(SMPTE_TOP_BUFF, float(top_buff)))
    head.set_x(x)
    clamp_safe(head)
    head._is_headline = True
    head._is_fixed_hud = True
    return head


# ---------------------------------------------------------------------------
# Shared Typography, Diagram & Institutional Visual Helpers
# ---------------------------------------------------------------------------

def shot_big(text: str, size: int = 72, color: str = C.CREAM):
    if text == "؟":
        return VGroup(qmark(size=size, color=color))
    if text.endswith("؟") and len(text) > 1:
        main = ar(text[:-1], size=size, color=color)
        q = ar("؟", size=size, color=color)
        return VGroup(q, main).arrange(RIGHT, buff=0.1, aligned_edge=DOWN)
    return VGroup(_common_big(text, size=size, color=color))


def shot_bignum(text: str, size: int = 180, color: str = GOLD):
    return VGroup(_common_bignum(text, size=size, color=color))


# ---------------------------------------------------------------------------
# Continuous Foreground Motion Primitives (Wave 4B Reusable Contract)
# ---------------------------------------------------------------------------

def _is_fg_text_mobject(mob) -> bool:
    """Return True if `mob` itself is a 2D text mobject (never animate text)."""
    return is_text_mobject(
        mob,
        text_types=(Text, MarkupText),
        check_multiline=True,
        check_font_size=True,
    )


def _contains_arabic_text(mob) -> bool:
    """Return True if `mob` or any descendant is a 2D text mobject (Arabic text must never float/scale)."""
    if mob is None:
        return False
    return any(_is_fg_text_mobject(m) for m in mob.get_family())


def _is_protected_non_motion_mobject(mob, *, excluded_ids: set[int]) -> bool:
    """Return True if `mob` is a brand logo, background plate, full-canvas frame, or degenerate dot."""
    if mob is None or id(mob) in excluded_ids or getattr(mob, "_is_brand_logo", False):
        return True
    w = float(getattr(mob, "width", 0.0) or 0.0)
    h = float(getattr(mob, "height", 0.0) or 0.0)
    if w <= 0.05 and h <= 0.05:
        return True
    if (w >= 11.5 and h >= 6.0) or w >= 10.5 or h >= 5.8:
        return True
    return False


def _resolve_fg_motion_targets(mob, scene=None, *, max_depth: int = 6) -> list:
    """Resolve concrete non-text visual subtrees from `mob` so composite graphics with Arabic
    labels animate smoothly while every text mobject, brand logo, and background plate stays static."""
    if mob is None:
        return []
    excluded_ids: set[int] = set()
    if scene is not None:
        for excl in (getattr(scene, "_logo_mob", None), getattr(scene, "_active_plate", None)):
            if excl is not None:
                for m in excl.get_family():
                    excluded_ids.add(id(m))

    resolved: list = []
    seen: set[int] = set()

    def _collect(node, depth: int = 0) -> None:
        if node is None or id(node) in seen or id(node) in excluded_ids:
            return
        if _is_fg_text_mobject(node) or getattr(node, "_is_brand_logo", False):
            return
        has_protected_descendant = any(
            id(d) in excluded_ids or getattr(d, "_is_brand_logo", False)
            for d in node.get_family()
        )
        if not _contains_arabic_text(node) and not has_protected_descendant:
            if not _is_protected_non_motion_mobject(node, excluded_ids=excluded_ids):
                seen.add(id(node))
                resolved.append(node)
                return
            if depth < max_depth and getattr(node, "submobjects", None):
                for child in node.submobjects:
                    _collect(child, depth + 1)
            return
        if depth < max_depth and getattr(node, "submobjects", None):
            for child in node.submobjects:
                _collect(child, depth + 1)

    _collect(mob, 0)
    return resolved


class _MotionEntry:
    """Single tracked foreground updater owned by a shot scope."""

    __slots__ = ("scope_id", "mob", "updater", "kind", "active")

    def __init__(self, scope_id: int, mob, updater, kind: str = "custom"):
        self.scope_id = int(scope_id)
        self.mob = mob
        self.updater = updater
        self.kind = str(kind)
        self.active = True


def _mob_family_ids(mob) -> set[int]:
    """Return object IDs for `mob` and all of its descendants (headless-safe)."""
    if mob is None:
        return set()
    get_fam = getattr(mob, "get_family", None)
    if callable(get_fam):
        return {id(m) for m in get_fam() if m is not None}
    ids = {id(mob)}
    for child in getattr(mob, "submobjects", ()) or ():
        ids.update(_mob_family_ids(child))
    return ids


def _is_brand_logo_family(mob) -> bool:
    """Return True if `mob` or any descendant is the persistent top-left brand logo."""
    if mob is None:
        return False
    if getattr(mob, "_is_brand_logo", False):
        return True
    get_fam = getattr(mob, "get_family", None)
    if callable(get_fam):
        return any(getattr(m, "_is_brand_logo", False) for m in get_fam())
    return any(_is_brand_logo_family(c) for c in (getattr(mob, "submobjects", ()) or ()))


class ShotMotionController:
    """Shot-scoped foreground motion controller tracking updater ownership by scope token
    and target mobject family, with per-beat suspension and brand-logo preservation."""

    def __init__(self):
        self.current_scope: int = 1
        self._entries: list[_MotionEntry] = []
        self.register_seq: int = 0

    @property
    def entries(self) -> list[_MotionEntry]:
        return list(self._entries)

    def begin_scope(self) -> int:
        self.current_scope += 1
        return self.current_scope

    def register(self, mob, updater, *, kind: str = "custom", scope_id: int | None = None) -> _MotionEntry | None:
        """Attach `updater` to `mob` under `scope_id`, protecting brand logo and Arabic 2D text."""
        if mob is None or updater is None or not hasattr(mob, "add_updater"):
            return None
        if _is_brand_logo_family(mob):
            return None
        if kind in ("float", "spin", "scan", "pulse") and _contains_arabic_text(mob):
            return None

        sid = self.current_scope if scope_id is None else int(scope_id)
        # Deduplicate replaceable continuous kinds on the same target within the active scope
        if kind not in ("flow", "custom"):
            kept: list[_MotionEntry] = []
            for entry in self._entries:
                if entry.scope_id == sid and id(entry.mob) == id(mob) and entry.kind == kind:
                    if entry.active and hasattr(entry.mob, "remove_updater"):
                        entry.mob.remove_updater(entry.updater)
                    entry.active = False
                else:
                    kept.append(entry)
            self._entries = kept

        mob.add_updater(updater)
        entry = _MotionEntry(sid, mob, updater, kind=kind)
        self._entries.append(entry)
        self.register_seq += 1
        return entry

    def suspend_for_targets(self, animated_mobs) -> list[_MotionEntry]:
        """Temporarily detach any active tracked updater whose target family intersects `animated_mobs`."""
        animated_ids: set[int] = set()
        for mob in animated_mobs:
            animated_ids.update(_mob_family_ids(mob))
        if not animated_ids:
            return []

        suspended: list[_MotionEntry] = []
        for entry in self._entries:
            if not entry.active or entry.mob is None:
                continue
            if _mob_family_ids(entry.mob) & animated_ids:
                if hasattr(entry.mob, "remove_updater"):
                    entry.mob.remove_updater(entry.updater)
                entry.active = False
                suspended.append(entry)
        return suspended

    def resume(self, suspended: list[_MotionEntry]) -> None:
        """Re-attach previously suspended updaters that remain owned by this controller."""
        live = set(self._entries)
        for entry in suspended:
            if entry in live and not entry.active and entry.mob is not None and hasattr(entry.mob, "add_updater"):
                entry.mob.add_updater(entry.updater)
                entry.active = True

    def suspended_targets(self, animated_mobs):
        """Return a context manager suspending tracked updaters intersecting `animated_mobs`."""
        ctrl = self

        class _SuspendedCtx:
            def __enter__(self_ctx):
                self_ctx._suspended = ctrl.suspend_for_targets(animated_mobs)
                return self_ctx._suspended

            def __exit__(self_ctx, exc_type, exc, tb):
                ctrl.resume(self_ctx._suspended)
                return False

        return _SuspendedCtx()

    def clear_scope(self, scope_id: int | None = None, *extra_mobs) -> None:
        """Detach tracked updaters for `scope_id` (or all scopes if None), preserving brand logo."""
        remaining: list[_MotionEntry] = []
        for entry in self._entries:
            if scope_id is None or entry.scope_id == int(scope_id):
                if entry.active and entry.mob is not None and hasattr(entry.mob, "remove_updater"):
                    entry.mob.remove_updater(entry.updater)
                entry.active = False
            else:
                remaining.append(entry)
        self._entries = remaining

        if scope_id is None:
            clear_fg_motion_updaters(*extra_mobs)
            self.begin_scope()


def get_shot_motion_controller(scene) -> ShotMotionController:
    """Return (creating lazily if absent) the shot-scoped `ShotMotionController` on `scene`."""
    ctrl = getattr(scene, "_shot_motion_controller", None)
    if not isinstance(ctrl, ShotMotionController):
        ctrl = ShotMotionController()
        scene._shot_motion_controller = ctrl
    return ctrl


def _extract_animation_targets(anims) -> list:
    """Recursively collect all target mobjects referenced by a beat's animation tree."""
    targets: list = []

    def _visit(obj):
        if obj is None:
            return
        sub_anims = getattr(obj, "animations", None)
        if sub_anims:
            for child in sub_anims:
                _visit(child)
        mob = getattr(obj, "mobject", None)
        if mob is not None:
            targets.append(mob)

    for anim in anims:
        _visit(anim)
    return targets


def _register_fg_updater(scene, mob, updater, *, kind: str = "custom") -> None:
    """Attach `updater` to `mob` via `scene`'s `ShotMotionController` for scoped lifecycle management."""
    get_shot_motion_controller(scene).register(mob, updater, kind=kind)


def attach_fg_updater(scene, mob, updater, *, kind: str = "custom"):
    """Public tracked helper for custom continuous foreground updaters (sway, clock hands, waveforms).

    Skips in static `animate_mode=False` and registers with the shot-scoped motion controller.
    """
    if mob is None or updater is None or not getattr(scene, "animate_mode", False):
        return None
    entry = get_shot_motion_controller(scene).register(mob, updater, kind=kind)
    return updater if entry is not None else None


def attach_fg_float(
    scene,
    mob,
    *,
    amp: float = 0.04,
    freq: float = 1.5,
    phase: float = 0.0,
):
    """Attach subtle continuous harmonic vertical float to concrete non-text visual subtrees.

    Skips in static `animate_mode=False`. When `mob` is a composite graphic containing 2D Arabic
    text, resolves and animates only its non-text visual subtrees so typography never jitters.
    """
    if mob is None or not getattr(scene, "animate_mode", False):
        return None
    targets = _resolve_fg_motion_targets(mob, scene=scene)
    if not targets:
        return None
    amp_f = float(amp)
    freq_f = float(freq)
    phase_f = float(phase)
    updaters = []
    for target in targets:
        state = {"t": phase_f, "prev_dy": 0.0}

        def _make_upd(st):
            def _upd(m, dt):
                st["t"] += float(dt) * freq_f
                dy = amp_f * math.sin(st["t"])
                m.shift(UP * (dy - st["prev_dy"]))
                st["prev_dy"] = dy
            return _upd

        upd = _make_upd(state)
        _register_fg_updater(scene, target, upd, kind="float")
        updaters.append(upd)
    return updaters[0] if len(updaters) == 1 else updaters


def _is_world_3d_mob(mob) -> bool:
    """Return True if `mob` or any descendant is true-3D geometry or flagged `_world_3d`."""
    return is_world_3d_mob(mob, three_d_types=THREE_D_PRIMITIVE_TYPES, recursive=True)


def attach_fg_flow_packets(
    scene,
    path_mob,
    *,
    color: str = GOLD,
    count: int = 3,
    radius: float = 0.06,
    speed: float = 0.48,
    reverse: bool = False,
) -> VGroup:
    """Create glowing data packets that flow continuously along `path_mob` in `animate_mode=True`.

    In static `animate_mode=False`, places clean resting packets along `path_mob` with zero updaters.
    Flags `packets._world_3d = True` when `path_mob` is 3D/world-3D; otherwise locks `packets` to
    the 2D HUD when the scene already has fixed HUD targets so packets stay synced with 2D paths.
    """
    packets = VGroup()
    n = max(1, int(count))
    r = max(0.02, float(radius))
    spd = float(speed)
    for i in range(n):
        alpha0 = (i + 0.35) / float(n)
        pos = path_mob.point_from_proportion(1.0 - alpha0 if reverse else alpha0)
        core = Dot(point=pos, radius=r, color=color)
        halo = Circle(
            radius=r * 1.9,
            stroke_color=color,
            stroke_width=1.6,
            stroke_opacity=0.45,
            fill_color=color,
            fill_opacity=0.16,
        ).move_to(pos)
        pkt = VGroup(halo, core)
        pkt.lint_ignore = True
        packets.add(pkt)
        if getattr(scene, "animate_mode", False):
            st = {"a": alpha0}

            def _make_upd(state_dict, ln, rev):
                def _upd(m, dt):
                    state_dict["a"] = (state_dict["a"] + float(dt) * spd) % 1.0
                    p = 1.0 - state_dict["a"] if rev else state_dict["a"]
                    m.move_to(ln.point_from_proportion(p))
                return _upd

            _register_fg_updater(scene, pkt, _make_upd(st, path_mob, reverse), kind="flow")

    if _is_world_3d_mob(path_mob):
        packets._world_3d = True
    elif getattr(scene, "_fixed_hud_mobjects", None) or getattr(scene, "_shot_fixed_hud", None):
        lock_2d_hud(scene, packets)
    return packets


def attach_fg_spin(
    scene,
    mob,
    *,
    rate: float = 0.38,
    about_point=None,
):
    """Attach continuous tracked orbital rotation to non-text visual subtrees. Skips in `animate_mode=False`."""
    if mob is None or not getattr(scene, "animate_mode", False):
        return None
    targets = _resolve_fg_motion_targets(mob, scene=scene)
    if not targets:
        return None
    rate_f = float(rate)
    pivot = about_point if about_point is not None else (mob.get_center() if len(targets) > 1 else None)
    updaters = []
    for target in targets:
        def _make_spin(pt):
            def _upd(m, dt):
                if pt is not None:
                    m.rotate(rate_f * float(dt), about_point=pt)
                else:
                    m.rotate(rate_f * float(dt))
            return _upd

        upd = _make_spin(pivot)
        _register_fg_updater(scene, target, upd, kind="spin")
        updaters.append(upd)
    return updaters[0] if len(updaters) == 1 else updaters


def attach_fg_scan_line(
    scene,
    beam_mob,
    *,
    axis: str = "y",
    span: float = 1.4,
    speed: float = 1.5,
    phase: float = 0.0,
):
    """Attach continuous tracked harmonic audit/radar scanner sweep along X or Y axis.

    Skips in static `animate_mode=False` and registers with the shot-scoped `ShotMotionController` for cleanup.
    """
    if beam_mob is None or not getattr(scene, "animate_mode", False):
        return None
    targets = _resolve_fg_motion_targets(beam_mob, scene=scene)
    if not targets:
        return None
    vec = UP if str(axis).strip().lower() == "y" else RIGHT
    half_span = float(span) * 0.5
    spd = float(speed)
    phase_f = float(phase)
    updaters = []
    for target in targets:
        state = {"t": phase_f, "prev": 0.0}

        def _make_scan(st):
            def _upd(m, dt):
                st["t"] += float(dt) * spd
                offset = half_span * math.sin(st["t"])
                m.shift(vec * (offset - st["prev"]))
                st["prev"] = offset
            return _upd

        upd = _make_scan(state)
        _register_fg_updater(scene, target, upd, kind="scan")
        updaters.append(upd)
    return updaters[0] if len(updaters) == 1 else updaters


def _resolve_pulse_hex(color_val) -> str | None:
    """Normalize a Manim color object or hex string to `#RRGGBB`, or return None."""
    if color_val is None:
        return None
    if hasattr(color_val, "to_hex"):
        try:
            color_val = color_val.to_hex()
        except Exception:
            color_val = str(color_val)
    s = str(color_val).strip()
    if s.startswith("#") and len(s) in (4, 7):
        if len(s) == 4:
            s = "#" + "".join(ch * 2 for ch in s[1:])
        return s.upper()
    return None


def attach_fg_pulse(
    scene,
    mob,
    *,
    base_opacity: float = 0.88,
    amp: float = 0.10,
    freq: float = 2.2,
    phase: float = 0.0,
    scale_amp: float = 0.0,
):
    """Attach rhythmic accent opacity (and optional non-text scale) pulse in `animate_mode=True`.

    Skips in static `animate_mode=False`. When `mob` is a composite graphic containing 2D Arabic
    text, resolves and animates only its non-text visual subtrees so typography never jitters.
    Every leaf stroke and fill opacity is clamped dynamically against `safe_ui_opacity()` so
    pulse troughs never drop below WCAG 2.2 SC 1.4.11 (>= 3.0:1) or APCA (|Lc| >= 45).
    """
    if mob is None or not getattr(scene, "animate_mode", False):
        return None
    targets = _resolve_fg_motion_targets(mob, scene=scene)
    if not targets:
        return None
    base_f = float(base_opacity)
    amp_f = float(amp)
    freq_f = float(freq)
    phase_f = float(phase)
    sc_amp = max(0.0, float(scale_amp))
    bg_hex = _resolve_pulse_hex(getattr(getattr(scene, "camera", None), "background_color", None)) or C.BG
    updaters = []
    for target in targets:
        target_is_3d = is_world_3d_mob(target, three_d_types=THREE_D_PRIMITIVE_TYPES, recursive=True) or hasattr(
            target, "_faceted_face_colors"
        )
        leaf_specs = []
        family = target.get_family() if hasattr(target, "get_family") else (target,)
        for leaf in family:
            if _is_fg_text_mobject(leaf):
                continue
            subs = getattr(leaf, "submobjects", ())
            if subs and not isinstance(leaf, THREE_D_PRIMITIVE_TYPES):
                continue
            sw = float(getattr(leaf, "stroke_width", 0.0) or 0.0)
            s_op = float(leaf.get_stroke_opacity()) if hasattr(leaf, "get_stroke_opacity") else 0.0
            f_op = float(leaf.get_fill_opacity()) if hasattr(leaf, "get_fill_opacity") else 0.0
            has_stroke = sw > 1e-4 and s_op > 0.01
            is_3d_leaf = (
                target_is_3d
                or is_world_3d_mob(leaf, three_d_types=THREE_D_PRIMITIVE_TYPES, recursive=False)
                or hasattr(leaf, "_faceted_face_colors")
            )
            stroke_hex = (
                _resolve_pulse_hex(
                    getattr(leaf, "get_stroke_color", lambda: getattr(leaf, "stroke_color", None))()
                )
                if has_stroke
                else None
            )
            fill_hex = (
                _resolve_pulse_hex(
                    getattr(leaf, "get_fill_color", lambda: getattr(leaf, "fill_color", None))()
                )
                if (not is_3d_leaf and f_op > 0.01)
                else None
            )
            min_stroke_op = safe_ui_opacity(stroke_hex, bg_hex, 0.0) if stroke_hex else 0.80
            min_fill_op = safe_ui_opacity(fill_hex, bg_hex, 0.0) if fill_hex else 0.80
            leaf_specs.append((leaf, has_stroke, f_op, is_3d_leaf, min_stroke_op, min_fill_op))

        has_any_stroke = any(hs for _lf, hs, _fo, _is3d, _ms, _mf in leaf_specs)
        eff_sc_amp = sc_amp if sc_amp > 0.0 else (0.025 if (target_is_3d and not has_any_stroke) else 0.0)
        state = {"t": phase_f, "prev_scale": 1.0, "specs": leaf_specs}

        def _make_upd(st, target_sc_amp):
            def _upd(m, dt):
                st["t"] += float(dt) * freq_f
                s = math.sin(st["t"])
                raw_op = base_f + amp_f * s
                for leaf, has_stroke, init_fill_op, is_3d_leaf, min_s_op, min_f_op in st["specs"]:
                    if has_stroke and hasattr(leaf, "set_stroke"):
                        leaf.set_stroke(opacity=max(min_s_op, min(0.98, raw_op)))
                    if not is_3d_leaf and init_fill_op > 0.01 and hasattr(leaf, "set_fill"):
                        fill_raw = raw_op * init_fill_op if (has_stroke and init_fill_op < 0.50) else raw_op
                        leaf.set_fill(opacity=max(min_f_op, min(0.98, fill_raw)))
                if target_sc_amp > 0.0:
                    target_scale = 1.0 + target_sc_amp * s
                    ratio = target_scale / st["prev_scale"]
                    m.scale(ratio)
                    st["prev_scale"] = target_scale
            return _upd

        upd = _make_upd(state, eff_sc_amp)
        _register_fg_updater(scene, target, upd, kind="pulse")
        updaters.append(upd)
    return updaters[0] if len(updaters) == 1 else updaters


def clear_fg_motion(scene, *mobs, scope_id: int | None = None) -> None:
    """Cleanly remove tracked foreground motion updaters for `scope_id` (or active shot) before `store_shot`."""
    clear_scene_fg_motion(scene, *mobs, scope_id=scope_id)


def _apply_fg_motion_specs(scene, fg_motion) -> list:
    """Attach optional `fg_motion` callable or declarative spec list in `animate_mode=True`.

    Raises `ValueError` if an explicit `fg_motion` specification attaches zero updaters so
    broken motion bindings never fail silently. Returns any newly spawned packet mobjects.
    """
    if fg_motion is None or not getattr(scene, "animate_mode", False):
        return []
    ctrl = get_shot_motion_controller(scene)
    before_seq = ctrl.register_seq
    spawned: list = []
    if callable(fg_motion):
        res = fg_motion(scene)
        if res is not None:
            if isinstance(res, (list, tuple)):
                spawned.extend(m for m in res if m is not None)
            else:
                spawned.append(res)
    else:
        for spec in fg_motion:
            if not isinstance(spec, (list, tuple)) or len(spec) < 2:
                raise ValueError(f"Invalid fg_motion spec {spec!r}; expected (kind, target[, opts])")
            kind = str(spec[0]).strip().lower()
            target = spec[1]
            opts = dict(spec[2]) if len(spec) > 2 and isinstance(spec[2], dict) else {}
            if kind == "float":
                attach_fg_float(scene, target, **opts)
            elif kind == "flow":
                pkts = attach_fg_flow_packets(scene, target, **opts)
                scene.add(pkts)
                spawned.append(pkts)
            elif kind == "spin":
                attach_fg_spin(scene, target, **opts)
            elif kind == "scan":
                attach_fg_scan_line(scene, target, **opts)
            elif kind == "pulse":
                attach_fg_pulse(scene, target, **opts)
            else:
                raise ValueError(f"Unknown fg_motion kind {kind!r}; expected float, flow, spin, scan, or pulse")
    if ctrl.register_seq <= before_seq:
        shot_name = getattr(scene, "_current_shot_name", None) or type(scene).__name__
        raise ValueError(
            f"Explicit fg_motion in {shot_name} attached zero foreground updaters "
            "(all targets were text-only, protected, or empty)"
        )
    return spawned


def _is_excluded_default_motion_target(mob, *, excluded_ids: set[int]) -> bool:
    """Return True if `mob` must never receive automatic default foreground motion."""
    if mob is None or id(mob) in excluded_ids:
        return True
    for m in mob.get_family():
        if id(m) in excluded_ids or getattr(m, "_is_brand_logo", False):
            return True
    w = float(getattr(mob, "width", 0.0) or 0.0)
    h = float(getattr(mob, "height", 0.0) or 0.0)
    if w <= 0.05 and h <= 0.05:
        return True
    # Exclude full-screen background plates and full-canvas structural frames
    if (w >= 11.5 and h >= 6.0) or w >= 10.5 or h >= 5.8:
        return True
    # Exclude thin structural dividers, hairlines, and accent rules
    min_dim = min(w, h)
    max_dim = max(w, h)
    if min_dim <= 0.12 and (max_dim / max(min_dim, 1e-4)) >= 5.0:
        return True
    return False


def _discover_default_fg_motion_targets(
    scene,
    candidates,
    *,
    plate_mob=None,
    head=None,
    max_targets: int = 3,
) -> list:
    """Discover safe concrete non-text foreground graphic objects for automatic subtle motion.

    Strictly excludes:
    - Any mobject containing 2D Arabic text (`_contains_arabic_text`)
    - Full-screen background plates (`plate_mob` and its family)
    - Persistent top-left brand logos (`_is_brand_logo` / `scene._logo_mob`)
    - Thin structural dividers/rules and full-canvas frames
    """
    excluded_ids: set[int] = set()
    for excl in (plate_mob, head, getattr(scene, "_logo_mob", None), getattr(scene, "_active_plate", None)):
        if excl is not None:
            for m in excl.get_family():
                excluded_ids.add(id(m))

    found: list = []
    seen: set[int] = set()

    def _visit(mob, depth: int = 0) -> None:
        if len(found) >= max_targets or mob is None or id(mob) in seen or id(mob) in excluded_ids:
            return
        if getattr(mob, "updaters", None):
            return
        if (
            isinstance(mob, (Text, MarkupText))
            or getattr(mob, "_is_ar_multiline", False)
            or getattr(mob, "_is_brand_logo", False)
        ):
            return
        if _contains_arabic_text(mob):
            if depth < 3 and getattr(mob, "submobjects", None):
                for child in mob.submobjects:
                    _visit(child, depth + 1)
                    if len(found) >= max_targets:
                        return
            return
        if _is_excluded_default_motion_target(mob, excluded_ids=excluded_ids):
            if depth < 2 and getattr(mob, "submobjects", None):
                for child in mob.submobjects:
                    _visit(child, depth + 1)
                    if len(found) >= max_targets:
                        return
            return
        seen.add(id(mob))
        found.append(mob)

    for cand in candidates or ():
        _visit(cand, 0)
        if len(found) >= max_targets:
            break
    return found


def _attach_progressive_fg_motion(
    scene,
    mobs,
    *,
    fg_motion,
    plate_mob=None,
    head=None,
    attached_ids: set[int] | None = None,
) -> int:
    """Attach default subtle float motion progressively to safe non-text targets as soon
    as a step reveals (no-op when explicit `fg_motion` is provided or outside `animate_mode`)."""
    if fg_motion is not None or not getattr(scene, "animate_mode", False):
        return 0
    seen = attached_ids if attached_ids is not None else set()
    targets = _discover_default_fg_motion_targets(scene, mobs, plate_mob=plate_mob, head=head)
    added = 0
    for target in targets:
        tid = id(target)
        if tid in seen:
            continue
        seen.add(tid)
        attach_fg_float(scene, target, amp=0.03, freq=1.35, phase=(len(seen) - 1) * 0.9)
        added += 1
    return added


def _attach_fg_motion_or_default(
    scene,
    fg_motion,
    candidates,
    *,
    plate_mob=None,
    head=None,
    attached_ids: set[int] | None = None,
) -> list:
    """Attach explicit `fg_motion` if given, else attach subtle motion to any remaining safe non-text targets."""
    if not getattr(scene, "animate_mode", False):
        return []
    if fg_motion is not None:
        return _apply_fg_motion_specs(scene, fg_motion)
    _attach_progressive_fg_motion(
        scene, candidates, fg_motion=None, plate_mob=plate_mob, head=head, attached_ids=attached_ids,
    )
    return []


# ---------------------------------------------------------------------------
# Unified Scene Choreographers (Continuous Kinetic Motion, Explicit EASE,
# WORD_CUES Lock, Zero Static Hold > 4.0s, Zero FadeOut on Arabic Text)
# ---------------------------------------------------------------------------

MAX_KINETIC_SEGMENT_SEC = 2.0


def kinetic_hold(scene, plate_mob, duration: float = 0.85, max_segment: float = MAX_KINETIC_SEGMENT_SEC):
    """Replace static waits with gentle continuous Ken Burns drift in <= 2.0s segments
    (strictly enforcing <= 4.0s max static hold with explicit theme.EASE motion)."""
    rem = max(0.0, float(duration))
    if rem <= 1e-4:
        return
    seg_cap = max(0.25, min(float(max_segment), 3.5))
    step_idx = 0
    while rem > 1e-4:
        seg = min(rem, seg_cap)
        if step_idx % 2 == 0:
            scene.play(plate_mob.animate.scale(1.0 + 0.012 * min(seg, 1.5)), run_time=seg, rate_func=EASE.standard)
        else:
            direction = LEFT if (step_idx % 4 == 1) else RIGHT
            scene.play(plate_mob.animate.shift(direction * 0.025), run_time=seg, rate_func=EASE.standard)
        rem -= seg
        step_idx += 1


def _kinetic_wait_until(scene, plate_mob, target_time: float, cue_key: str | None = None):
    """Advance to `target_time` using continuous subtle plate drift instead of a dead static wait."""
    dt = float(getattr(scene, "frame", 1.0 / 30.0))
    now = _scene_now(scene)
    gap = float(target_time) - now
    if gap >= dt:
        frames = round(gap / dt)
        kinetic_hold(scene, plate_mob, frames * dt)
    elif gap < -dt and hasattr(scene, "_late_cues"):
        scene._late_cues.append({
            "cue": cue_key if cue_key is not None else round(float(target_time), 4),
            "target": round(float(target_time), 4),
            "now": round(now, 4),
            "late_by": round(-gap, 4),
        })


def _preroll_wait_on_prev_plate(
    scene,
    plate_mob,
    first_cue_time: float | None,
    dissolve_rt: float,
    *,
    cue_key: str | None = None,
) -> None:
    """Hold the outgoing shot (plate + live foreground motion) until `first_cue_time - dissolve_rt`."""
    prev_group = getattr(scene, "_prev_shot_group", None)
    if prev_group is None or first_cue_time is None:
        return
    target_pre = float(first_cue_time) - float(dissolve_rt)
    if target_pre > _scene_now(scene):
        prev_plate = prev_group.submobjects[0] if getattr(prev_group, "submobjects", None) else plate_mob
        _kinetic_wait_until(scene, prev_plate, target_pre, cue_key=cue_key)


def _cue_run_time(scene, cue_key, default: float, cap: float | None = None, minimum: float = 0.32) -> float:
    """Return cue-bounded animation duration when `cue_key` is active, else `default`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_key and cue_key in cue_times and hasattr(scene, "dur"):
        upper = default if cap is None else cap
        return max(minimum, min(float(scene.dur(cue_key, cap=upper)), upper))
    return default


def _resolve_shot_cues(scene, explicit_cues=None, shot_prefix: str | None = None) -> list[tuple[str, float]]:
    """Resolve ordered `(cue_key, timestamp)` pairs for the active shot from `scene.cue_times`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not cue_times:
        return []
    consumed = getattr(scene, "_consumed_cues", None)
    if consumed is None:
        consumed = set()
        scene._consumed_cues = consumed

    if explicit_cues:
        resolved = []
        for ck in explicit_cues:
            if ck in cue_times:
                resolved.append((ck, float(cue_times[ck])))
        return sorted(resolved, key=lambda kv: kv[1])

    prefix = shot_prefix
    if not prefix:
        shot_name = str(getattr(scene, "_current_shot_name", "") or "")
        m = re.match(r"^([sS]\d+(?:[a-z]\d?)?)", shot_name)
        if m:
            prefix = f"{m.group(1).lower()}."

    if prefix:
        matched = [
            (k, float(t))
            for k, t in cue_times.items()
            if isinstance(k, str) and k.lower().startswith(prefix.lower()) and k not in consumed
        ]
        if matched:
            return sorted(matched, key=lambda kv: kv[1])

    return []


def _build_step_reveal_anim(mob, kind: str, *, mode: str = "show", extra_target=None):
    """Shared step-reveal animation factory used across `show`, `cued`, and `linear` modes."""
    if kind == "create":
        return Create(mob), EASE.enter
    if kind == "grow":
        if mode == "cued":
            return GrowFromCenter(mob), EASE.enter
        return pop_in(mob, scale=0.82), EASE.expressive_enter
    if kind == "pop":
        sc = 1.18 if mode == "linear" else 0.55
        return pop_in(mob, scale=sc), (EASE.expressive if mode == "linear" else EASE.expressive_enter)
    if kind == "zoom":
        if mode == "cued":
            return pop_in(mob, scale=0.55), EASE.enter
        return pop_in(mob, shift=UP * 0.18, scale=0.9), EASE.expressive_enter
    if kind == "rise":
        return pop_in(mob, shift=UP * (1.25 if mode == "cued" else 0.28)), EASE.enter
    if kind == "slide":
        return pop_in(mob, shift=RIGHT * 1.5), EASE.enter
    if kind == "slide_l":
        return pop_in(mob, shift=LEFT * 1.5), EASE.enter
    if kind == "left":
        return pop_in(mob, shift=RIGHT * 0.4), EASE.enter
    if kind == "right":
        return pop_in(mob, shift=LEFT * 0.4), EASE.enter
    if kind == "fade":
        return pop_in(mob), EASE.enter
    if kind == "sweep" and extra_target is not None:
        return Transform(mob, extra_target), EASE.standard
    if kind == "count":
        return ChangeDecimalToValue(mob, mob._final_value), EASE.standard
    if mode == "linear":
        return pop_in(mob), EASE.enter
    return pop_in(mob, shift=UP * (0.26 if mode == "cued" else 0.3)), EASE.enter


def _play_cine_step(scene, mob, kind: str, *, cue_key: str | None = None, plate_mob=None) -> None:
    """Play a single word-cued reveal animation kind for `_cine_show` using native Manim APIs."""
    def _play_step(*anims, run_time: float, rate_func=None) -> None:
        play_anims = list(anims)
        if plate_mob is not None and not getattr(plate_mob, "updaters", None):
            play_anims.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.2, float(run_time))))
        play_kw: dict = {"run_time": run_time}
        if rate_func is not None:
            play_kw["rate_func"] = rate_func
        scene.play(*play_anims, **play_kw)

    if kind == "draw":
        leaves = [m for m in mob.get_family() if not getattr(m, "submobjects", ())]
        anims = [Create(m) if (isinstance(m, VMobject) and m.get_fill_opacity() == 0) else pop_in(m) for m in leaves]
        _play_step(*anims, run_time=1.1, rate_func=EASE.enter)
        for m in leaves:
            scene.remove(m)
        scene.add(mob)
    elif kind in ("growx", "growy"):
        axis = 0 if kind == "growx" else 1
        anchor_x = float(mob.get_right()[0]) if axis == 0 else float(mob.get_center()[0])
        anchor_y = float(mob.get_center()[1]) if axis == 0 else float(mob.get_bottom()[1])
        target_snapshot = mob.copy()
        _restore_family_opacity(_snapshot_family_opacity(mob), shown=False)

        def _stretch(m, alpha):
            m.become(target_snapshot.copy())
            if alpha <= 0.0:
                _restore_family_opacity(_snapshot_family_opacity(m), shown=False)
                return
            f = 0.02 + 0.98 * float(alpha)
            m.stretch(f, axis)
            dx = anchor_x - (float(m.get_right()[0]) if axis == 0 else float(m.get_center()[0]))
            dy = anchor_y - (float(m.get_center()[1]) if axis == 0 else float(m.get_bottom()[1]))
            m.shift([dx, dy, 0])

        scene.add(mob)
        _play_step(UpdateFromAlphaFunc(mob, _stretch), run_time=0.9 if axis == 0 else 1.0, rate_func=EASE.enter)
        mob.become(target_snapshot)
    elif kind == "count":
        cnt = next((m for m in mob.get_family() if hasattr(m, "_final_value")), None)
        if cnt is None:
            _play_step(pop_in(mob), run_time=0.6, rate_func=EASE.enter)
        else:
            right_x, cy, final = cnt.get_right()[0], cnt.get_center()[1], cnt._final_value
            cnt.set_value(0)
            cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])
            scene.add(mob)

            def _count_rtl(m, alpha):
                m.set_value(final * alpha)
                m.shift([right_x - m.get_right()[0], cy - m.get_center()[1], 0])

            _play_step(UpdateFromAlphaFunc(cnt, _count_rtl), run_time=1.1, rate_func=EASE.standard)
            cnt.set_value(final)
            cnt.shift([right_x - cnt.get_right()[0], cy - cnt.get_center()[1], 0])
    elif kind == "stamp":
        seq = Succession(
            pop_in(mob, scale=2.6, run_time=0.34, rate_func=EASE.expressive),
            mob.animate(run_time=0.12, rate_func=EASE.expressive).scale(1.04),
            mob.animate(run_time=0.12, rate_func=EASE.standard).scale(1 / 1.04),
        )
        _play_step(seq, run_time=0.58)
    elif kind == "tug":
        x = mob.get_x()
        seq = Succession(
            pop_in(mob, scale=0.8, run_time=0.45, rate_func=EASE.enter),
            mob.animate(run_time=0.3, rate_func=EASE.expressive).shift(LEFT * 0.34),
            mob.animate(run_time=0.36, rate_func=EASE.expressive).shift(RIGHT * 0.62),
            mob.animate(run_time=0.3, rate_func=EASE.standard).set_x(x),
        )
        _play_step(seq, run_time=1.41)
    elif kind == "orbit":
        angle, point = mob._orbit
        start = mob.copy().rotate(-angle, about_point=point)
        scene.add(start)
        _play_step(Rotate(start, angle=angle, about_point=point), run_time=1.2, rate_func=EASE.expressive)
        scene.remove(start)
        scene.add(mob)
    elif kind == "from":
        fc = np.array(mob.get_center(), dtype=float).copy()
        shift0 = np.array(getattr(mob, "_from_shift", [0, 0, 0]), dtype=float)
        scale0 = getattr(mob, "_from_scale", 1.0) or 1.0
        rot0 = getattr(mob, "_from_rot", 0.0) or 0.0
        target_snapshot = mob.copy()
        _restore_family_opacity(_snapshot_family_opacity(mob), shown=False)

        def _from_anim(m, alpha):
            m.become(target_snapshot.copy())
            if alpha <= 0.0:
                _restore_family_opacity(_snapshot_family_opacity(m), shown=False)
                return
            rem = 1.0 - float(alpha)
            s_now = max(1e-6, 1.0 + (scale0 - 1.0) * rem)
            r_now = rot0 * rem
            if abs(r_now) > 1e-12:
                m.rotate(r_now, about_point=fc)
            if abs(s_now - 1.0) > 1e-12:
                m.scale(s_now, about_point=fc)
            m.move_to(fc + shift0 * rem)

        scene.add(mob)
        _play_step(UpdateFromAlphaFunc(mob, _from_anim), run_time=1.0, rate_func=EASE.expressive_enter)
        mob.become(target_snapshot)
    elif kind == "pulse":
        seq = Succession(
            pop_in(mob, scale=0.8, run_time=0.45, rate_func=EASE.enter),
            mob.animate(run_time=0.28, rate_func=EASE.expressive).scale(1.12),
            mob.animate(run_time=0.28, rate_func=EASE.standard).scale(1 / 1.12),
        )
        _play_step(seq, run_time=1.01)
    elif kind == "write":
        step_rt = _cue_run_time(scene, cue_key, 0.8)
        step_ts = cue_word_timestamps(scene, mob, cue_key, step_rt)
        reveal_text(scene, mob, run_time=step_rt, plate_mob=plate_mob, word_timestamps=step_ts)
    else:
        anim, rf = _build_step_reveal_anim(mob, kind, mode="show")
        rt = 0.5 if kind == "pop" else (1.0 if kind == "zoom" else (0.55 if kind == "fade" else 0.6))
        _play_step(anim, run_time=rt, rate_func=rf)


_SHOT_OWNER_KEY_RE = re.compile(r"^([sS]\d+[a-z]?)[.:].+")
_SHOT_OWNER_NAME_RE = re.compile(r"^([sS]\d+[a-z]?)(?:[^a-z]|$)")


def _scene_consumed_cues(scene) -> set:
    """Return (and initialize if missing) the scene's shared `_consumed_cues` set."""
    consumed = getattr(scene, "_consumed_cues", None)
    if consumed is None:
        consumed = set()
        scene._consumed_cues = consumed
    return consumed


def _extract_cue_shot_owner(key) -> str | None:
    """Return canonical lowercase shot owner ID (e.g. `'s90'`, `'s24'`, `'s21b'`) if `key` is shot-owned."""
    if isinstance(key, tuple) and len(key) >= 1:
        raw = str(key[0]).strip()
        return raw.lower() if raw else None
    if isinstance(key, str):
        m = _SHOT_OWNER_KEY_RE.match(key)
        if m:
            return m.group(1).lower()
    return None


def _active_shot_owner(scene) -> str | None:
    """Return canonical lowercase shot owner ID for the scene's currently executing shot, if known."""
    for attr in ("_active_shot_owner_id", "_current_shot_name"):
        raw = str(getattr(scene, attr, "") or "").strip()
        if not raw:
            continue
        m = _SHOT_OWNER_NAME_RE.match(raw)
        if m:
            return m.group(1).lower()
    return None


def _flush_pending_transition_sfx(scene) -> None:
    """Emit any deferred inter-shot `'transition'` sound cue immediately before plate crossfade."""
    label = getattr(scene, "_pending_transition_sfx_label", None)
    if not label:
        return
    scene._pending_transition_sfx_label = None
    cue_sound = getattr(scene, "cue_sound", None)
    if callable(cue_sound):
        cue_sound("transition", label=label)


def _play_fg_micro_beat(
    scene,
    candidates,
    plate_mob,
    beat_idx: int = 0,
    *,
    run_time: float = 0.42,
    max_budget: float | None = None,
    min_budget: float = 0.18,
) -> bool:
    """Trigger a genuine foreground visual micro-pattern interrupt on an aligned pacing cue
    (never an empty wait, never animating 2D Arabic text or brand logos, and strictly capped
    to `max_budget` when provided)."""
    floor = max(0.05, float(min_budget))
    if max_budget is not None:
        avail = float(max_budget)
        if avail < floor - 1e-6:
            return False
        rt = min(max(floor, min(float(run_time), 0.65)), avail)
    else:
        rt = max(0.28, min(float(run_time), 0.65))

    resolved: list = []
    seen: set[int] = set()
    for cand in candidates or ():
        for tgt in _resolve_fg_motion_targets(cand, scene=scene):
            if id(tgt) not in seen:
                seen.add(id(tgt))
                resolved.append(tgt)
    anims = []
    if resolved:
        target = resolved[beat_idx % len(resolved)]
        anims.append(Indicate(target, scale_factor=1.06, color=C.GOLD_LIGHT))
    if plate_mob is not None and not getattr(plate_mob, "updaters", None):
        anims.append(plate_mob.animate.scale(1.0 + 0.005 * rt))
    if anims:
        ctrl = get_shot_motion_controller(scene)
        with ctrl.suspended_targets(_extract_animation_targets(anims)):
            scene.play(*anims, run_time=rt, rate_func=EASE.expressive)
        return True
    return False


def _normalize_cue_candidates(cue_key) -> tuple[str, ...]:
    """Return canonical string forms for `cue_key` (`(shot_id, cue)`, `shot_id:cue`, bare `cue`)."""
    if cue_key is None:
        return ()
    if isinstance(cue_key, tuple) and len(cue_key) >= 2:
        sid, sub = str(cue_key[0]), str(cue_key[1])
        return (f"{sid}:{sub}", sub, str(cue_key))
    s = str(cue_key)
    if not s:
        return ()
    if ":" in s:
        return (s, s.split(":", 1)[1])
    return (s,)


def _fire_pending_visual_rehooks(
    scene,
    plate_mob,
    *,
    up_to: float | None = None,
    cue_key=None,
    fg_mobs=None,
) -> list:
    """Fire any declarative visual `RETENTION_BEATS` scheduled inside the active shot window."""
    if plate_mob is None or not getattr(scene, "animate_mode", False):
        return []
    pending = getattr(scene, "_pending_visual_rehooks", None)
    if not pending:
        return []
    cue_times = getattr(scene, "cue_times", None) or {}
    fired = getattr(scene, "_fired_visual_rehooks", None)
    if fired is None:
        fired = set()
        scene._fired_visual_rehooks = fired
    consumed = _scene_consumed_cues(scene)
    match_keys = set(_normalize_cue_candidates(cue_key)) if cue_key is not None else set()
    active_owner = _active_shot_owner(scene)

    due: list[tuple[float, dict]] = []
    for spec in pending:
        if not isinstance(spec, dict):
            continue
        ck = str(spec.get("cue_key") or "")
        if not ck or ck in fired or ck not in cue_times:
            continue
        t_val = float(cue_times[ck])
        if match_keys and ck in match_keys:
            due.append((t_val, spec))
        elif up_to is not None and t_val <= float(up_to) - 1e-6:
            ck_owner = _extract_cue_shot_owner(ck)
            if ck_owner is not None and (active_owner is None or ck_owner != active_owner):
                continue
            due.append((t_val, spec))

    if not due:
        return []
    due.sort(key=lambda item: item[0])
    spawned: list = []
    badges_store = getattr(scene, "_shot_rehook_badges", None)
    for _t_val, spec in due:
        ck = str(spec["cue_key"])
        if ck in fired:
            continue
        fired.add(ck)
        consumed.add(ck)
        kwargs: dict = {
            "style": str(spec.get("style") or "plate"),
            "plate_mob": plate_mob,
            "fg_mobs": fg_mobs,
        }
        if spec.get("bottom_buff") is not None:
            kwargs["bottom_buff"] = float(spec["bottom_buff"])
        badge = play_rehook_beat(
            scene,
            ck,
            str(spec["text"]),
            accent=spec.get("accent", GOLD),
            icon_name=spec.get("icon_name"),
            **kwargs,
        )
        if badge is not None:
            spawned.append(badge)
            if isinstance(badges_store, list):
                badges_store.append(badge)
    return spawned


def _complete_revealed_cue(
    scene,
    cue_key,
    mobs,
    plate_mob,
    *,
    consumed: set | None = None,
    fg_motion=None,
    head=None,
    attached_ids: set[int] | None = None,
    next_shot_end: float | None = None,
) -> float:
    """Unified post-reveal cue hook across all reveal modes (`show`, `cued`, `graph`, `linear`).

    Records cue consumption, attaches progressive foreground motion, fires any matching
    or due declarative visual re-hook inside the active shot window, and executes any
    declared `extra_cues` camera focus push bounded by `next_shot_end`.
    """
    if consumed is not None and cue_key is not None:
        consumed.add(cue_key)
    mob_list = [m for m in (mobs or ()) if m is not None]
    if mob_list and fg_motion is None:
        _attach_progressive_fg_motion(
            scene,
            mob_list,
            fg_motion=fg_motion,
            plate_mob=plate_mob,
            head=head,
            attached_ids=attached_ids,
        )
    if cue_key is None:
        return 0.0
    _fire_pending_visual_rehooks(
        scene,
        plate_mob,
        cue_key=cue_key,
        up_to=_scene_now(scene) + 1e-4,
        fg_mobs=mob_list,
    )
    elapsed = _maybe_run_extra_focus_push(
        scene,
        cue_key,
        plate_mob,
        fg_mobs=mob_list,
        next_shot_end=next_shot_end,
    )
    _gap_fn = globals().get("_maybe_dispatch_gap_beats")
    if callable(_gap_fn):
        elapsed += _gap_fn(scene, cue_key, plate_mob, mob_list, next_shot_end)
    return elapsed


def _run_budgeted_micro_beats(
    scene,
    remaining_cues: list[tuple[object, float]],
    candidates,
    plate_mob,
    consumed_set: set,
    *,
    next_shot_end: float | None = None,
    min_budget: float = 0.18,
) -> int:
    """Play foreground micro-beats for remaining shot cues without ever advancing past the
    next cue, next shot boundary, or chapter end. Cues at/behind `_scene_now(scene)` are skipped."""
    played = 0
    for idx, (ck, ct) in enumerate(remaining_cues):
        consumed_set.add(ck)
        now = _scene_now(scene)
        if ct <= now + 1e-6:
            _fire_pending_visual_rehooks(scene, plate_mob, cue_key=ck, fg_mobs=candidates)
            continue
        if next_shot_end is not None and ct >= next_shot_end - 1e-6:
            continue
        _fire_pending_visual_rehooks(scene, plate_mob, up_to=ct, fg_mobs=candidates)
        _kinetic_wait_until(scene, plate_mob, ct, cue_key=str(ck))
        after_wait = _scene_now(scene)
        upper_bounds: list[float] = []
        if idx + 1 < len(remaining_cues):
            next_ct = float(remaining_cues[idx + 1][1])
            if next_ct > after_wait:
                upper_bounds.append(next_ct)
        if next_shot_end is not None:
            upper_bounds.append(float(next_shot_end))
        avail = (min(upper_bounds) - after_wait) if upper_bounds else None
        if _fire_pending_visual_rehooks(scene, plate_mob, cue_key=ck, fg_mobs=candidates):
            played += 1
            continue
        if _maybe_run_extra_focus_push(
            scene,
            ck,
            plate_mob,
            fg_mobs=candidates,
            next_shot_end=min(upper_bounds) if upper_bounds else next_shot_end,
        ) > 1e-4:
            played += 1
            continue
        if _play_fg_micro_beat(
            scene,
            candidates,
            plate_mob,
            played,
            max_budget=avail,
            min_budget=min_budget,
        ):
            played += 1
    if next_shot_end is not None:
        _fire_pending_visual_rehooks(scene, plate_mob, up_to=next_shot_end, fg_mobs=candidates)
    return played


def _planned_focus_push_budget(scene) -> float:
    """Return exact reserved seconds needed for an active shot's planned camera focus push."""
    push_spec = getattr(scene, "_active_shot_focus_push", None)
    if not push_spec or not hasattr(scene, "camera_focus_push"):
        return 0.0
    dt = float(getattr(scene, "frame", 1.0 / 60.0))
    rt = max(0.15, float(push_spec.get("run_time", 0.65)))
    restore_rt = max(dt, rt * 0.75) if bool(push_spec.get("restore", True)) else 0.0
    return rt + restore_rt


def _allocate_tail_budgets(
    raw_budget: float | None,
    *,
    beats_req: float,
    focus_req: float,
    hold_req: float,
    min_beat_rt: float = 0.20,
    min_focus_rt: float = 0.20,
) -> tuple[float | None, float | None, float]:
    """Proportionally allocate post-reveal tail time across `live_beats`, `focus_push`, and `hold`."""
    if raw_budget is None:
        return (beats_req if beats_req > 0.0 else None), (focus_req if focus_req > 0.0 else None), max(0.0, hold_req)
    avail = max(0.0, float(raw_budget))
    if beats_req <= 1e-6 and focus_req <= 1e-6:
        return 0.0, 0.0, min(max(0.0, hold_req), avail)
    if beats_req <= 1e-6:
        f_alloc = min(focus_req, avail)
        return 0.0, f_alloc, min(max(0.0, hold_req), max(0.0, avail - f_alloc))
    if focus_req <= 1e-6:
        b_alloc = min(beats_req, avail)
        return b_alloc, 0.0, min(max(0.0, hold_req), max(0.0, avail - b_alloc))
    total_active = beats_req + focus_req
    if avail >= total_active - 1e-6:
        return beats_req, focus_req, min(max(0.0, hold_req), max(0.0, avail - total_active))
    b_share = avail * (beats_req / total_active)
    f_share = avail - b_share
    if avail >= min_beat_rt + min_focus_rt:
        if f_share < min_focus_rt:
            f_share = min_focus_rt
            b_share = avail - f_share
        elif b_share < min_beat_rt:
            b_share = min_beat_rt
            f_share = avail - b_share
    return max(0.0, b_share), max(0.0, f_share), 0.0


def _plan_mid_shot_gap_dispatch(
    scene,
    *,
    shot_id: str = "",
    shot_prefix: str | None = None,
    cues=None,
    items=None,
    live_beats=None,
    live_beats_min_rt: float = 0.25,
) -> dict | None:
    """When a shot's post-reveal tail is near-zero, select its largest inter-cue gap for `live_beats`/focus."""
    has_focus = bool(getattr(scene, "_active_shot_focus_push", None) and hasattr(scene, "camera_focus_push"))
    if live_beats is None and not has_focus:
        return None
    cue_times = getattr(scene, "cue_times", None) or {}
    if not cue_times:
        return None
    shot_cues: list[tuple[object, float]] = []
    prefixes: set[str] = set()
    if shot_id:
        p = f"{shot_id}:"
        shot_cues = sorted(
            ((k, float(v)) for k, v in cue_times.items() if (isinstance(k, tuple) and k and k[0] == shot_id) or (isinstance(k, str) and k.startswith(p))),
            key=lambda kv: kv[1],
        )
    else:
        if shot_prefix:
            prefixes.add(shot_prefix)
        elif cues:
            for c in cues:
                if isinstance(c, str) and "." in c:
                    prefixes.add(c.split(".", 1)[0] + ".")
        elif items:
            for it in items:
                if isinstance(it, (tuple, list)) and len(it) >= 3 and isinstance(it[2], str) and "." in it[2]:
                    prefixes.add(it[2].split(".", 1)[0] + ".")
        if prefixes:
            shot_cues = sorted(
                ((k, float(v)) for k, v in cue_times.items() if isinstance(k, str) and any(k.startswith(p) for p in prefixes)),
                key=lambda kv: kv[1],
            )
    if len(shot_cues) < 2:
        return None
    last_t = shot_cues[-1][1]
    consumed_all = {k for k, _ in shot_cues}
    next_end = _next_shot_boundary(
        scene, consumed_all, shot_id=shot_id or None, shot_prefixes=prefixes if not shot_id else (),
    )
    tail_s = (float(next_end) - last_t) if next_end is not None else 999.0
    if tail_s >= 0.75:
        return None
    best_cue, best_gap = None, 0.0
    for (ck1, t1), (_ck2, t2) in zip(shot_cues, shot_cues[1:]):
        gap = t2 - t1
        if gap > best_gap:
            best_cue, best_gap = ck1, gap
    if best_cue is None or best_gap < 0.75:
        return None
    return {
        "after_cue": best_cue,
        "live_beats": live_beats,
        "min_beat_rt": live_beats_min_rt,
        "dispatched_beats": False,
        "dispatched_focus": False,
    }


def _maybe_dispatch_gap_beats(scene, cue_key, plate_mob, mob_list, next_shot_end: float | None) -> float:
    """Execute planned mid-shot `live_beats` and/or camera focus push inside the largest inter-cue gap."""
    plan = getattr(scene, "_mid_shot_gap_dispatch", None)
    if not isinstance(plan, dict) or next_shot_end is None:
        return 0.0
    target = plan.get("after_cue")
    if cue_key != target and str(cue_key) != str(target):
        return 0.0
    avail = max(0.0, float(next_shot_end) - _scene_now(scene))
    if avail < 0.35:
        return 0.0
    elapsed = 0.0
    beats = plan.get("live_beats") if not plan.get("dispatched_beats") else None
    focus_req = _planned_focus_push_budget(scene) if not plan.get("dispatched_focus") else 0.0
    beats_req = 1.2 if beats is not None else 0.0
    b_alloc, f_alloc, _ = _allocate_tail_budgets(
        avail, beats_req=beats_req, focus_req=focus_req, hold_req=0.0,
        min_beat_rt=min(0.20, float(plan.get("min_beat_rt", 0.25))), min_focus_rt=0.20,
    )
    if beats is not None and b_alloc and b_alloc >= 0.15:
        t0 = _scene_now(scene)
        _run_live_beats(
            scene, plate_mob, beats, max_budget=b_alloc,
            min_beat_rt=min(0.15, float(plan.get("min_beat_rt", 0.25))), reserve_focus=False,
        )
        elapsed += max(0.0, _scene_now(scene) - t0)
        plan["dispatched_beats"] = True
    if focus_req > 0.0 and f_alloc and f_alloc >= 0.15:
        f_elapsed = _run_in_shot_camera_focus_push(
            scene, plate_mob, fg_mobs=mob_list, next_shot_end=next_shot_end, allow_defer=True,
        )
        if f_elapsed > 1e-4:
            elapsed += f_elapsed
            plan["dispatched_focus"] = True
    return elapsed


def _maybe_run_extra_focus_push(
    scene,
    cue_key,
    plate_mob,
    fg_mobs=None,
    *,
    next_shot_end: float | None = None,
) -> float:
    """Execute a mid-shot camera focus push when `cue_key` is listed in `extra_cues`."""
    push_spec = getattr(scene, "_active_shot_focus_push", None)
    if not push_spec or not hasattr(scene, "camera_focus_push"):
        return 0.0
    extra_cues = tuple(str(c) for c in (push_spec.get("extra_cues") or ()))
    if not extra_cues:
        return 0.0
    matched_key = next((cand for cand in _normalize_cue_candidates(cue_key) if cand in extra_cues), None)
    if matched_key is None:
        return 0.0
    fired = getattr(scene, "_fired_extra_focus_cues", None)
    if fired is None:
        fired = set()
        scene._fired_extra_focus_cues = fired
    if matched_key in fired:
        return 0.0
    fired.add(matched_key)
    record = scene.camera_focus_push(
        zoom=push_spec.get("zoom", 1.06),
        phi_deg=push_spec.get("phi_deg"),
        theta_deg=push_spec.get("theta_deg"),
        frame_center=push_spec.get("frame_center"),
        run_time=push_spec.get("run_time", 0.65),
        restore=bool(push_spec.get("restore", True)),
        label=f"{push_spec.get('label') or getattr(scene, '_current_shot_name', '')}:{matched_key}",
        respect_cue_budget=True,
        next_shot_end=next_shot_end,
        plate_mob=plate_mob,
        fg_mobs=fg_mobs,
    )
    return float(record.get("elapsed_s", 0.0)) if isinstance(record, dict) else 0.0


def _run_in_shot_camera_focus_push(
    scene,
    plate_mob,
    fg_mobs=None,
    *,
    next_shot_end: float | None = None,
    allow_defer: bool = False,
) -> float:
    """Execute the active shot's configured `CAMERA_FOCUS_PUSHES` beat inside the shot's
    own hold window (before `clear_fg_motion` and `store_shot`), strictly bounded by `next_shot_end`."""
    push_spec = getattr(scene, "_active_shot_focus_push", None)
    if not push_spec or not hasattr(scene, "camera_focus_push"):
        return 0.0

    dt = float(getattr(scene, "frame", 1.0 / 30.0))
    do_restore = bool(push_spec.get("restore", True))
    min_needed = (2.0 * dt) if do_restore else dt
    if allow_defer and next_shot_end is not None:
        rem = float(next_shot_end) - _scene_now(scene)
        if rem < min_needed - 1e-6:
            return 0.0

    scene._active_shot_focus_push = None
    record = scene.camera_focus_push(
        zoom=push_spec.get("zoom", 1.06),
        phi_deg=push_spec.get("phi_deg"),
        theta_deg=push_spec.get("theta_deg"),
        frame_center=push_spec.get("frame_center"),
        run_time=push_spec.get("run_time", 0.65),
        restore=do_restore,
        label=push_spec.get("label") or getattr(scene, "_current_shot_name", ""),
        respect_cue_budget=True,
        next_shot_end=next_shot_end,
        plate_mob=plate_mob,
        fg_mobs=fg_mobs,
    )
    return float(record.get("elapsed_s", 0.0)) if isinstance(record, dict) else 0.0


def _bounded_kinetic_hold(
    scene,
    plate_mob,
    hold: float,
    *,
    next_shot_end: float | None = None,
    fg_mobs=None,
) -> None:
    """Execute any pending in-window visual re-hooks, active in-shot camera focus push,
    and remaining `kinetic_hold` strictly capped to remaining time before `next_shot_end`."""
    fire_rehooks = globals().get("_fire_pending_visual_rehooks")
    if callable(fire_rehooks):
        fire_rehooks(
            scene,
            plate_mob,
            up_to=next_shot_end if next_shot_end is not None else float("inf"),
            fg_mobs=fg_mobs,
        )
    elapsed = _run_in_shot_camera_focus_push(
        scene,
        plate_mob,
        fg_mobs=fg_mobs,
        next_shot_end=next_shot_end,
        allow_defer=False,
    )
    req = max(0.0, float(hold) - elapsed)
    if req <= 1e-4:
        return
    if next_shot_end is not None:
        rem = max(0.0, float(next_shot_end) - _scene_now(scene))
        req = min(req, rem)
    if req > 1e-4:
        kinetic_hold(scene, plate_mob, req)


def _reveal_shot_prelude(
    scene,
    plate_mob,
    first_t: float | None,
    lead_rt: float,
    *,
    cue_key=None,
    use_crossfade: bool = False,
    transition_rt: float | None = None,
) -> None:
    """Shared reveal scaffold: preroll wait on previous plate followed by direct plate transition."""
    _preroll_wait_on_prev_plate(scene, plate_mob, first_t, lead_rt, cue_key=cue_key)
    _flush_pending_transition_sfx(scene)
    rt = float(lead_rt if transition_rt is None else transition_rt)
    if use_crossfade:
        crossfade_plate(scene, plate_mob, run_time=rt)
    else:
        transition_plate(scene, plate_mob, run_time=rt)


def _reveal_headline_cued(
    scene,
    plate_mob,
    head,
    head_ck,
    *,
    default_rt: float = 0.9,
    cap_rt: float = 1.1,
    minimum: float = 0.35,
) -> None:
    """Shared reveal scaffold: resolve cue duration + word timestamps and reveal `head` via `reveal_text`."""
    head_rt = _cue_run_time(scene, head_ck, default=default_rt, cap=cap_rt, minimum=minimum)
    head_ts = cue_word_timestamps(scene, head, head_ck, head_rt)
    reveal_text(scene, head, run_time=head_rt, plate_mob=plate_mob, word_timestamps=head_ts)


def _finalize_reveal_boundary(
    scene,
    consumed,
    *,
    shot_id: str | None = None,
    shot_prefix: str | None = None,
    shot_cues: list | None = None,
    cue_idx: int = 0,
    shot_prefixes: set[str] | tuple[str, ...] | None = None,
):
    """Shared reveal scaffold: derive shot prefixes, next boundary, and unconsumed remaining cues."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if shot_id is not None:
        next_end = _next_shot_boundary(scene, consumed, shot_id=shot_id)
        remaining: list[tuple[object, float]] = []
        if shot_id and cue_times:
            prefix = f"{shot_id}:"
            for k, v in cue_times.items():
                if k in consumed:
                    continue
                if (isinstance(k, tuple) and len(k) >= 1 and k[0] == shot_id) or (
                    isinstance(k, str) and k.startswith(prefix)
                ):
                    remaining.append((k, float(v)))
            remaining.sort(key=lambda kv: kv[1])
        return remaining, next_end

    if shot_prefixes is not None:
        prefixes = set(shot_prefixes)
    elif shot_prefix:
        prefixes = {shot_prefix}
    else:
        prefixes = {
            k.split(".", 1)[0] + "."
            for k, _ in (shot_cues or ())
            if isinstance(k, str) and "." in k
        }
    next_end = _next_shot_boundary(scene, consumed, shot_prefixes=prefixes)
    if shot_cues is not None:
        remaining = [(ck, ct) for ck, ct in shot_cues[cue_idx:] if ck not in consumed]
    else:
        remaining = sorted(
            (
                (k, float(v))
                for k, v in cue_times.items()
                if isinstance(k, str) and k not in consumed and any(k.startswith(p) for p in prefixes)
            ),
            key=lambda kv: kv[1],
        ) if (cue_times and prefixes) else []
    return remaining, next_end


def _reveal_show_body(
    scene,
    plate_mob,
    head,
    steps,
    *,
    shot_id: str,
    head_cue: str | None = None,
    fg_motion=None,
    attached_ids: set[int] | None = None,
):
    """Execute word-cued headline + step reveals for `mode='show'`."""
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed_local = _scene_consumed_cues(scene)

    def _lookup_cue_time(cue):
        if (shot_id, cue) in cue_times:
            return (shot_id, cue), float(cue_times[(shot_id, cue)])
        key_str = f"{shot_id}:{cue}"
        if key_str in cue_times:
            return key_str, float(cue_times[key_str])
        if cue in cue_times:
            return cue, float(cue_times[cue])
        return None, None

    def wait_cue(cue, fg_mobs=None):
        ck, t = _lookup_cue_time(cue)
        if ck is not None:
            consumed_local.add(ck)
        if t is not None and t > _scene_now(scene):
            _fire_pending_visual_rehooks(scene, plate_mob, up_to=t, fg_mobs=fg_mobs)
            _kinetic_wait_until(scene, plate_mob, t, cue_key=f"{shot_id}:{cue}")
        return ck

    if head is not None:
        first_cue_arg = head_cue if head_cue is not None else (steps[0][0] if steps else shot_id)
    else:
        first_cue_arg = next((c for c, m, k in steps if m is not None and k != "none"), None)
    first_t = _lookup_cue_time(first_cue_arg)[1] if first_cue_arg is not None else None
    _reveal_shot_prelude(
        scene, plate_mob, first_t, 0.7,
        cue_key=f"{shot_id}:{first_cue_arg}" if first_cue_arg is not None else None,
        use_crossfade=True,
    )
    active_steps = [(c, m, k) for c, m, k in steps if m is not None and k != "none"]

    def _next_step_bound(step_idx: int) -> float | None:
        for nxt_c, _nxt_m, _nxt_k in active_steps[step_idx + 1 :]:
            _nck, nt = _lookup_cue_time(nxt_c)
            if nt is not None and nt > _scene_now(scene):
                return nt
        return _next_shot_boundary(scene, consumed_local, shot_id=shot_id)

    with _keep_plate_drifting(plate_mob):
        if head is not None:
            head_cue_arg = head_cue if head_cue is not None else (steps[0][0] if steps else shot_id)
            head_ck = wait_cue(head_cue_arg, fg_mobs=[head])
            _reveal_headline_cued(scene, plate_mob, head, head_ck, default_rt=0.8, cap_rt=1.1)
            head_next_bound = _next_step_bound(-1)
            _complete_revealed_cue(
                scene, head_ck, [head], plate_mob,
                consumed=consumed_local, head=head, next_shot_end=head_next_bound,
            )
        for s_idx, (cue, mob, kind) in enumerate(active_steps):
            step_ck = wait_cue(cue, fg_mobs=[mob])
            _play_cine_step(scene, mob, kind, cue_key=step_ck, plate_mob=plate_mob)
            _complete_revealed_cue(
                scene, step_ck, [mob], plate_mob,
                consumed=consumed_local, fg_motion=fg_motion, head=head,
                attached_ids=attached_ids, next_shot_end=_next_step_bound(s_idx),
            )

    mobs = [m for _, m, _ in steps if m is not None]
    remaining, next_end = _finalize_reveal_boundary(scene, consumed_local, shot_id=shot_id)
    return mobs, consumed_local, remaining, next_end


def _reveal_cued_group(scene, plate_mob, group, cue, idx: int, run: float) -> None:
    """Play a single grouped cue batch for `mode='cued'`."""
    def _is_cued_rtl_item(mob_obj, item_kind) -> bool:
        if item_kind == "write":
            return True
        if callable(item_kind) or item_kind in ("create", "grow", "drop", "bar", "zoom"):
            return False
        if idx != 0:
            return False
        text_parts, _ = _collect_reveal_parts(mob_obj)
        return bool(text_parts)

    if len(group) == 1 and _is_cued_rtl_item(group[0][0], group[0][1]):
        solo_mob = group[0][0]
        solo_ts = cue_word_timestamps(scene, solo_mob, cue, run)
        reveal_text(scene, solo_mob, run_time=run, plate_mob=plate_mob, word_timestamps=solo_ts)
        scene.remove(solo_mob)
        scene.add(solo_mob)
        return

    anims, starts = [], []
    for mob, kind in group:
        if _is_cued_rtl_item(mob, kind):
            text_parts, accent_parts = _collect_reveal_parts(mob)
            if text_parts:
                item_ts = cue_word_timestamps(scene, mob, cue, run)
                for child in text_parts:
                    child_ts = item_ts if len(text_parts) == 1 else None
                    anims.append(write_rtl(child, word_timestamps=child_ts, total_duration=run))
                for acc in accent_parts:
                    anims.append(pop_in(acc))
            else:
                anims.append(pop_in(mob, shift=UP * 0.26))
        elif callable(kind):
            anims.append(kind(scene))
        elif kind in ("drop", "bar"):
            start = mob.copy()
            if kind == "drop":
                start.shift(UP * 1.5)
            else:
                start.stretch_to_fit_width(0.02)
                start.align_to(mob, RIGHT).set_y(mob.get_y())
            scene.add(start)
            starts.append((start, mob))
            anims.append(Transform(start, mob))
        else:
            step_anim, _rf = _build_step_reveal_anim(mob, kind, mode="cued")
            anims.append(step_anim)
    scene.play(*anims, plate_mob.animate.shift(LEFT * 0.04), run_time=run, rate_func=EASE.enter)
    for start, _mob in starts:
        scene.remove(start)
    for mob, _kind in group:
        scene.remove(mob)
        scene.add(mob)


def _validate_monotonic_cued_items(scene, items: list, motion_cue: str | None = None) -> None:
    """Fail fast with ValueError if resolved cue timestamps in `items` / `motion_cue` decrease by >1 frame."""
    cue_times = getattr(scene, "cue_times", None) or {}
    if not cue_times:
        return
    shot_name = str(getattr(scene, "_current_shot_name", None) or "<cued_shot>")
    dt = max(float(getattr(scene, "frame", 1.0 / 60.0)), 1.0 / 60.0)
    tol = dt + 1e-6
    resolved: list[tuple[str, float]] = []
    for entry in items:
        if len(entry) >= 3 and entry[2] and entry[2] in cue_times:
            resolved.append((str(entry[2]), float(cue_times[entry[2]])))
    if motion_cue and motion_cue in cue_times:
        resolved.append((str(motion_cue), float(cue_times[motion_cue])))
    if len(resolved) < 2:
        return
    min_ck, min_t = min(resolved, key=lambda pair: pair[1])
    first_ck, first_t = resolved[0]
    if first_t > min_t + tol:
        raise ValueError(
            f"{shot_name}: first cued item {first_ck!r} ({first_t:.3f}s) is later than "
            f"earliest cue {min_ck!r} ({min_t:.3f}s)"
        )
    for (prev_ck, prev_t), (cur_ck, cur_t) in zip(resolved, resolved[1:]):
        if cur_t < prev_t - tol:
            raise ValueError(
                f"{shot_name}: non-monotonic cued item order {prev_ck!r} ({prev_t:.3f}s) -> "
                f"{cur_ck!r} ({cur_t:.3f}s)"
            )


def _reveal_cued_body(
    scene,
    plate_mob,
    items: list,
    *,
    motion=None,
    motion_cue: str | None = None,
    fg_motion=None,
    attached_ids: set[int] | None = None,
):
    """Execute grouped word-cued reveals for `mode='cued'`."""
    _validate_monotonic_cued_items(scene, items, motion_cue=motion_cue)
    plate_mob.scale(1.06)
    first_cue = items[0][2] if items else None
    cue_times = getattr(scene, "cue_times", None)
    first_t = float(cue_times[first_cue]) if (first_cue and cue_times and first_cue in cue_times) else None
    _reveal_shot_prelude(scene, plate_mob, first_t, 0.6, cue_key=first_cue, use_crossfade=True)
    groups: list = []
    for mob, kind, cue in items:
        if groups and cue is not None and groups[-1][0] == cue:
            groups[-1][1].append((mob, kind))
        else:
            groups.append((cue, [(mob, kind)]))
    consumed = _scene_consumed_cues(scene)

    def _next_cued_bound(g_idx: int) -> float | None:
        if cue_times:
            for nxt_cue, _nxt_grp in groups[g_idx + 1 :]:
                if nxt_cue and nxt_cue in cue_times and float(cue_times[nxt_cue]) > _scene_now(scene):
                    return float(cue_times[nxt_cue])
            if motion is not None and motion_cue and motion_cue in cue_times and float(cue_times[motion_cue]) > _scene_now(scene):
                return float(cue_times[motion_cue])
        return None

    for idx, (cue, group) in enumerate(groups):
        if cue and cue_times and cue in cue_times:
            if idx > 0 or float(cue_times[cue]) > _scene_now(scene):
                _fire_pending_visual_rehooks(scene, plate_mob, up_to=float(cue_times[cue]), fg_mobs=[m for m, _k in group])
                _kinetic_wait_until(scene, plate_mob, float(cue_times[cue]), cue_key=cue)
        cap = 1.9 if any(callable(k) for _m, k in group) else 1.1
        run = _cue_run_time(scene, cue, default=0.62, cap=cap, minimum=0.35)
        _reveal_cued_group(scene, plate_mob, group, cue, idx, run)
        _complete_revealed_cue(
            scene, cue, [m for m, _k in group], plate_mob,
            consumed=consumed, fg_motion=fg_motion, attached_ids=attached_ids,
            next_shot_end=_next_cued_bound(idx),
        )
    if motion is not None:
        if motion_cue and cue_times and motion_cue in cue_times:
            _fire_pending_visual_rehooks(scene, plate_mob, up_to=float(cue_times[motion_cue]), fg_mobs=[it[0] for it in items])
            _kinetic_wait_until(scene, plate_mob, float(cue_times[motion_cue]), cue_key=motion_cue)
        with _keep_plate_drifting(plate_mob):
            motion(scene)
        _complete_revealed_cue(
            scene, motion_cue, [it[0] for it in items], plate_mob,
            consumed=consumed, next_shot_end=None,
        )
    shot_prefixes: set[str] = set()
    if cue_times:
        for _m, _k, c in items:
            if c:
                consumed.add(c)
        if motion_cue:
            consumed.add(motion_cue)
        for _m, _k, c in items:
            if isinstance(c, str) and "." in c:
                shot_prefixes.add(c.split(".", 1)[0] + ".")
        if not shot_prefixes:
            shot_name = str(getattr(scene, "_current_shot_name", "") or "")
            m_pref = re.match(r"^([sS]\d+(?:[a-z]\d?)?)", shot_name)
            if m_pref:
                shot_prefixes.add(f"{m_pref.group(1).lower()}.")
    remaining, next_end = _finalize_reveal_boundary(scene, consumed, shot_prefixes=shot_prefixes)
    return [it[0] for it in items], consumed, remaining, next_end


def _prime_counters(mobs) -> None:
    """Reset any counter `DecimalNumber` bearing `_final_value` to 0 before reveal."""
    for mob in mobs:
        for child in mob.get_family():
            if isinstance(child, DecimalNumber) and hasattr(child, "_final_value"):
                child.set_value(0)


@contextmanager
def _keep_plate_drifting(plate_mob, rate: float = 0.006):
    """Attach a subtle ambient Ken Burns scale drift updater so background plates never freeze."""
    if plate_mob is None:
        yield
        return
    updater = lambda m, dt: m.scale(1.0 + rate * dt)  # noqa: E731
    plate_mob.add_updater(updater)
    try:
        yield
    finally:
        plate_mob.remove_updater(updater)


def _advance_cue_slot(scene, plate_mob, shot_cues, cue_idx, consumed, fg_mobs):
    ck, ct = shot_cues[cue_idx]
    _fire_pending_visual_rehooks(scene, plate_mob, up_to=ct, fg_mobs=fg_mobs)
    _kinetic_wait_until(scene, plate_mob, ct, cue_key=ck)
    consumed.add(ck)
    return ck, cue_idx + 1


def _reveal_graph_body(
    scene, plate_mob, head, chunks: list, *, motion=None, cues=None,
    shot_prefix: str | None = None, pre_motion=None, head_cue: str | None = None,
    fg_motion=None, attached_ids: set[int] | None = None,
):
    """Execute diagram/network reveals for `mode='graph'`."""
    _prime_counters(chunks)
    shot_cues = _resolve_shot_cues(scene, explicit_cues=cues, shot_prefix=shot_prefix)
    cue_times, consumed, cue_idx = getattr(scene, "cue_times", None) or {}, _scene_consumed_cues(scene), 0

    first_ck, first_t = None, None
    if pre_motion is None:
        if head is not None and head_cue and head_cue in cue_times:
            first_ck, first_t = head_cue, float(cue_times[head_cue])
        elif (head is not None or chunks or motion is not None) and shot_cues:
            first_ck, first_t = shot_cues[0]
    _reveal_shot_prelude(scene, plate_mob, first_t, 0.55, cue_key=first_ck, use_crossfade=False)
    if pre_motion is not None:
        with _keep_plate_drifting(plate_mob):
            pre_motion(scene)

    def _graph_next_bound() -> float | None:
        if cue_idx < len(shot_cues) and float(shot_cues[cue_idx][1]) > _scene_now(scene):
            return float(shot_cues[cue_idx][1])
        return _next_shot_boundary(scene, consumed, shot_prefixes=(shot_prefix,) if shot_prefix else None)

    if head is not None:
        head_ck = None
        if head_cue and head_cue in cue_times:
            _fire_pending_visual_rehooks(scene, plate_mob, up_to=float(cue_times[head_cue]), fg_mobs=[head])
            _kinetic_wait_until(scene, plate_mob, float(cue_times[head_cue]), cue_key=head_cue)
            consumed.add(head_cue)
            head_ck = head_cue
            if cue_idx < len(shot_cues) and shot_cues[cue_idx][0] == head_cue:
                cue_idx += 1
        elif cue_idx < len(shot_cues):
            head_ck, cue_idx = _advance_cue_slot(scene, plate_mob, shot_cues, cue_idx, consumed, [head])
        _reveal_headline_cued(scene, plate_mob, head, head_ck, default_rt=0.9, cap_rt=1.1)
        _complete_revealed_cue(scene, head_ck, [head], plate_mob, consumed=consumed, head=head, next_shot_end=_graph_next_bound())

    for chunk in chunks:
        chunk_ck, chunk_rt = None, 0.55
        if cue_idx < len(shot_cues):
            chunk_ck, cue_idx = _advance_cue_slot(scene, plate_mob, shot_cues, cue_idx, consumed, [chunk])
            chunk_rt = min(scene.dur(chunk_ck, cap=0.95), 0.95) if hasattr(scene, "dur") else 0.55
        scene.play(pop_in(chunk, shift=UP * 0.22), plate_mob.animate.scale(1.006), run_time=max(0.35, chunk_rt), rate_func=EASE.enter)
        for m in chunk.get_family():
            if isinstance(m, DecimalNumber) and hasattr(m, "_final_value") and m.get_value() != m._final_value:
                scene.play(ChangeDecimalToValue(m, m._final_value), plate_mob.animate.scale(1.007), run_time=1.15, rate_func=EASE.standard)
        _complete_revealed_cue(
            scene, chunk_ck, [chunk], plate_mob, consumed=consumed, fg_motion=fg_motion,
            head=head, attached_ids=attached_ids, next_shot_end=_graph_next_bound(),
        )
    if motion is not None:
        motion_ck = None
        if cue_idx < len(shot_cues):
            motion_ck, cue_idx = _advance_cue_slot(scene, plate_mob, shot_cues, cue_idx, consumed, chunks)
        with _keep_plate_drifting(plate_mob):
            motion(scene)
        _complete_revealed_cue(scene, motion_ck, chunks, plate_mob, consumed=consumed, head=head, next_shot_end=_graph_next_bound())

    remaining, next_end = _finalize_reveal_boundary(scene, consumed, shot_prefix=shot_prefix, shot_cues=shot_cues, cue_idx=cue_idx)
    return list(chunks), consumed, remaining, next_end


def _linear_step_default_rt(kind: str) -> float:
    if kind == "write":
        return 0.8
    if kind in ("sweep", "count"):
        return 1.15
    if kind == "create":
        return 0.9
    if kind == "pop":
        return 0.45
    return 0.6


def _partition_linear_segments(steps: list, shot_cues: list, cue_idx: int, cue_times: dict) -> tuple[list[tuple[str | None, list]], int]:
    """Partition active linear steps into cue-anchored segments, grouping uncued overflow steps."""
    segments: list[tuple[str | None, list]] = []
    idx = cue_idx
    for step in steps:
        kind = step[1]
        if kind == "dim":
            continue
        explicit = step[2] if (len(step) > 2 and kind != "sweep" and isinstance(step[2], str)) else None
        if explicit and explicit in cue_times:
            segments.append((explicit, [step]))
        elif idx < len(shot_cues):
            segments.append((shot_cues[idx][0], [step]))
            idx += 1
        elif segments:
            segments[-1][1].append(step)
        else:
            segments.append((None, [step]))
    return segments, idx


def _play_linear_concurrent_segment(scene, plate_mob, seg_steps: list, seg_budget: float, seg_cue: str | None) -> None:
    """Schedule uncued overflow linear steps as a staggered concurrent `LaggedStart` inside `seg_budget`."""
    dt = float(getattr(scene, "frame", 1.0 / 60.0))
    total_rt = max(dt, float(seg_budget))
    anims, snaps = [], []
    per_rt = max(0.20, total_rt * 0.65)
    for step in seg_steps:
        mob, kind = step[0], step[1]
        mob.set_z_index(10)
        if kind == "write":
            ts = cue_word_timestamps(scene, mob, seg_cue, per_rt)
            anims.append(write_rtl(mob, word_timestamps=ts, total_duration=per_rt))
        else:
            if kind in ("sweep", "count"):
                scene.add(mob)
            else:
                snaps.append(_snapshot_family_opacity(mob))
            step_anim, _rf = _build_step_reveal_anim(mob, kind, mode="linear", extra_target=step[2] if (kind == "sweep" and len(step) > 2) else None)
            anims.append(step_anim)
    lag = min(0.35, max(0.10, 0.55 / max(1, len(anims))))
    scene.play(
        LaggedStart(*anims, lag_ratio=lag, run_time=total_rt),
        plate_mob.animate.scale(1.0 + 0.006 * max(0.3, total_rt)),
        run_time=total_rt,
        rate_func=EASE.enter,
    )
    for snap in snaps:
        _restore_family_opacity(snap, True)


def _reveal_linear_body(
    scene, plate_mob, head, steps: list, *, cues=None,
    shot_prefix: str | None = None, fg_motion=None, attached_ids: set[int] | None = None,
    has_live_beats: bool = False,
):
    """Execute window-bounded linear kinetic step reveals for `mode='linear'`."""
    shot_cues = _resolve_shot_cues(scene, explicit_cues=cues, shot_prefix=shot_prefix)
    cue_times, consumed, cue_idx = getattr(scene, "cue_times", None) or {}, _scene_consumed_cues(scene), 0
    prefixes = {shot_prefix} if shot_prefix else {k.split(".", 1)[0] + "." for k, _ in shot_cues if isinstance(k, str) and "." in k}
    if not prefixes:
        m_pref = re.match(r"^([sS]\d+(?:[a-z]\d?)?)", str(getattr(scene, "_current_shot_name", "") or ""))
        if m_pref:
            prefixes.add(f"{m_pref.group(1).lower()}.")

    first_ck, first_t = (shot_cues[0] if shot_cues else (None, None))
    if head.width <= 0.1:
        for step in steps:
            if step[1] != "dim":
                sc = step[2] if (len(step) > 2 and step[1] != "sweep" and isinstance(step[2], str)) else None
                if sc and sc in cue_times:
                    first_ck, first_t = sc, float(cue_times[sc])
                break
    plate_mob.scale(1.07)
    _reveal_shot_prelude(scene, plate_mob, first_t, 0.55, cue_key=first_ck, use_crossfade=False, transition_rt=0.55)
    shot_end = _next_shot_boundary(scene, consumed, shot_prefixes=prefixes)
    tail_req = _planned_focus_push_budget(scene) + (0.60 if has_live_beats else 0.0)
    win_dur = (float(shot_end) - _scene_now(scene)) if shot_end is not None else None
    tail_reserve = min(tail_req, max(0.0, win_dur * 0.34)) if (win_dur is not None and tail_req > 0.0) else 0.0
    reveal_deadline = (float(shot_end) - tail_reserve) if shot_end is not None else None

    if head.width > 0.1:
        head_ck = None
        if cue_idx < len(shot_cues):
            head_ck, cue_idx = _advance_cue_slot(scene, plate_mob, shot_cues, cue_idx, consumed, [head])
        head_cap = 1.1
        if reveal_deadline is not None:
            rem_h = max(0.25, reveal_deadline - _scene_now(scene))
            head_cap = min(head_cap, rem_h * 0.32 if steps else rem_h * 0.85)
        scene.play(plate_mob.animate.scale(1 / 1.07), run_time=min(0.35, max(0.12, head_cap * 0.4)), rate_func=EASE.standard)
        _reveal_headline_cued(scene, plate_mob, head, head_ck, default_rt=min(0.85, head_cap), cap_rt=head_cap, minimum=min(0.25, head_cap))
        next_h = float(shot_cues[cue_idx][1]) if cue_idx < len(shot_cues) else shot_end
        _complete_revealed_cue(scene, head_ck, [head], plate_mob, consumed=consumed, head=head, next_shot_end=next_h)

    segments, cue_idx = _partition_linear_segments(steps, shot_cues, cue_idx, cue_times)
    mobs: list = []
    dt = float(getattr(scene, "frame", 1.0 / 60.0))
    for s_idx, (seg_cue, seg_steps) in enumerate(segments):
        if seg_cue and seg_cue in cue_times:
            _fire_pending_visual_rehooks(scene, plate_mob, up_to=float(cue_times[seg_cue]), fg_mobs=[s[0] for s in seg_steps])
            _kinetic_wait_until(scene, plate_mob, float(cue_times[seg_cue]), cue_key=seg_cue)
            consumed.add(seg_cue)
        nxt_cue = segments[s_idx + 1][0] if s_idx + 1 < len(segments) else None
        seg_end = float(cue_times[nxt_cue]) if (nxt_cue and nxt_cue in cue_times) else reveal_deadline
        seg_budget = max(0.20, seg_end - _scene_now(scene)) if seg_end is not None else None
        seq_need = sum(_linear_step_default_rt(s[1]) for s in seg_steps)
        if len(seg_steps) > 1 and seg_budget is not None and seq_need > seg_budget + 1e-4:
            _play_linear_concurrent_segment(scene, plate_mob, seg_steps, seg_budget, seg_cue)
        else:
            per_budget = (seg_budget / max(1, len(seg_steps))) if seg_budget is not None else None
            for step in seg_steps:
                mob, kind = step[0], step[1]
                mob.set_z_index(10)
                step_rt = _cue_run_time(scene, seg_cue, _linear_step_default_rt(kind))
                if per_budget is not None:
                    step_rt = min(step_rt, max(dt, float(per_budget)))
                if kind == "write":
                    reveal_text(scene, mob, run_time=step_rt, plate_mob=plate_mob, word_timestamps=cue_word_timestamps(scene, mob, seg_cue, step_rt))
                else:
                    opacity_snap = None if kind in ("sweep", "count") else _snapshot_family_opacity(mob)
                    if kind in ("sweep", "count"):
                        scene.add(mob)
                    step_anim, step_rf = _build_step_reveal_anim(mob, kind, mode="linear", extra_target=step[2] if (kind == "sweep" and len(step) > 2) else None)
                    scene.play(step_anim, plate_mob.animate.scale(1.0 + 0.006 * max(0.3, step_rt)), run_time=step_rt, rate_func=step_rf)
                    if opacity_snap:
                        _restore_family_opacity(opacity_snap, True)
        seg_mobs = [s[0] for s in seg_steps]
        mobs.extend(seg_mobs)
        _complete_revealed_cue(
            scene, seg_cue, seg_mobs, plate_mob, consumed=consumed, fg_motion=fg_motion,
            head=head, attached_ids=attached_ids, next_shot_end=seg_end if seg_end is not None else shot_end,
        )

    remaining, next_end = _finalize_reveal_boundary(scene, consumed, shot_prefix=shot_prefix, shot_cues=shot_cues, cue_idx=cue_idx)
    return mobs, consumed, remaining, next_end


def _place_opening_headline(head):
    """Position a Chapter 01 opening headline strictly inside the 10% top safe margin (`SMPTE_TOP_BUFF`)."""
    if head is None:
        head = Dot(radius=0.01).set_opacity(0)
    if head.width > HEADLINE_MAX_WIDTH:
        fit_box_with_font_tracking(head, max_width=HEADLINE_MAX_WIDTH)
    head.to_edge(UP, buff=max(SMPTE_TOP_BUFF, float(getattr(head, "head_buff", SMPTE_TOP_BUFF))))
    head.align_to(Dot([5.69, 0, 0]), RIGHT)
    return head


def _active_plate_for_wait(scene, fallback_plate):
    prev = getattr(scene, "_prev_shot_group", None)
    if prev is not None and getattr(prev, "submobjects", None):
        return prev.submobjects[0]
    return fallback_plate


def _finalize_custom_end_cue(scene, plate_mob, placed_head, all_chunks: list, end_cue: str, hud_mobs) -> None:
    """Run mid-shot micro-beats, visual rehooks, focus push, and end-cue wait for `mode='custom'`."""
    lock_2d_hud(scene, plate_mob, placed_head, *(hud_mobs or ()))
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed_custom = _scene_consumed_cues(scene)
    prefix = end_cue.split(".", 1)[0] + "." if "." in str(end_cue) else ""
    hard_end = float(cue_times[end_cue]) if end_cue in cue_times else None
    if prefix and end_cue in cue_times:
        end_t = float(cue_times[end_cue])
        hard_end = _next_shot_boundary(scene, consumed_custom, shot_prefixes=(prefix,), hard_end=end_t)
        mid_cues = sorted(
            (
                (k, float(v))
                for k, v in cue_times.items()
                if isinstance(k, str)
                and k != end_cue
                and k not in consumed_custom
                and k.startswith(prefix)
                and _scene_now(scene) < float(v) < (hard_end if hard_end is not None else end_t)
            ),
            key=lambda kv: kv[1],
        )
        _run_budgeted_micro_beats(scene, mid_cues, all_chunks, plate_mob, consumed_custom, next_shot_end=hard_end)
    custom_fg = [placed_head, *all_chunks]
    _fire_pending_visual_rehooks(scene, plate_mob, up_to=hard_end, fg_mobs=custom_fg)
    _run_in_shot_camera_focus_push(scene, plate_mob, fg_mobs=custom_fg, next_shot_end=hard_end, allow_defer=True)
    kb_wait(scene, plate_mob, end_cue)
    if getattr(scene, "_active_shot_focus_push", None):
        post_end = _next_shot_boundary(scene, consumed_custom, shot_prefixes=(prefix,) if prefix else ())
        _run_in_shot_camera_focus_push(scene, plate_mob, fg_mobs=custom_fg, next_shot_end=post_end, allow_defer=False)


def _reveal_custom_body(
    scene,
    plate_mob,
    head,
    chunks: list,
    *,
    begin_cue: str | None = None,
    end_cue: str | None = None,
    animate_fn=None,
    hud_mobs=None,
    fg_motion=None,
):
    """Execute custom-choreography shot lifecycle for `mode='custom'`."""
    placed_head = head
    if begin_cue is not None:
        kb_wait(scene, _active_plate_for_wait(scene, plate_mob), begin_cue)
        pending_lbl = getattr(scene, "_pending_transition_sfx_label", None)
        if pending_lbl:
            scene._pending_transition_sfx_label = None
            if callable(getattr(scene, "cue_sound", None)):
                scene.cue_sound("transition", label=pending_lbl)
        crossfade_plate(scene, plate_mob, run_time=min(0.6, scene.dur(begin_cue)))
        placed_head = _place_opening_headline(head)
        if placed_head.width > 0.1:
            rt = min(0.7, scene.dur(begin_cue, cap=0.7))
            ts = cue_word_timestamps(scene, placed_head, begin_cue, rt)
            scene.play(
                write_rtl(placed_head, word_timestamps=ts, total_duration=rt),
                plate_mob.animate.scale(1.0 + 0.006 * max(0.3, rt)),
                run_time=rt,
            )
        lock_2d_hud(scene, plate_mob, placed_head)
    else:
        placed_head = _place_opening_headline(head)

    all_chunks = list(chunks)
    attached_ids: set[int] = set()

    if animate_fn is not None:
        prev_candidates = getattr(scene, "_custom_wait_candidates", None)
        scene._custom_wait_candidates = [placed_head, *all_chunks]
        try:
            with _keep_plate_drifting(plate_mob):
                animate_fn(scene, placed_head)
        finally:
            scene._custom_wait_candidates = prev_candidates

    post_spawned = _attach_fg_motion_or_default(
        scene, fg_motion, all_chunks, plate_mob=plate_mob, head=placed_head, attached_ids=attached_ids,
    )
    if post_spawned:
        all_chunks.extend(post_spawned)

    if end_cue is not None:
        _finalize_custom_end_cue(scene, plate_mob, placed_head, all_chunks, end_cue, hud_mobs)
    else:
        custom_consumed = getattr(scene, "_consumed_cues", set())
        custom_prefixes = (begin_cue.split(".", 1)[0] + ".",) if (begin_cue and "." in str(begin_cue)) else ()
        next_end = _next_shot_boundary(scene, custom_consumed, shot_prefixes=custom_prefixes)
        _bounded_kinetic_hold(
            scene, plate_mob, 0.85, next_shot_end=next_end, fg_mobs=[placed_head, *all_chunks],
        )
    extra_badges = list(getattr(scene, "_shot_rehook_badges", ()))
    store_shot(scene, Group(plate_mob, placed_head, *all_chunks, *extra_badges))


def _cine_static_mount(scene, plate_mob, mode: str, head, items: list, logo):
    if mode == "show":
        mobs = [m for _, m, _ in items if m is not None]
        scene.add(plate_mob, *mobs, *([head] if head is not None else []), logo)
    elif mode == "cued":
        scene.add(plate_mob, *[it[0] for it in items], logo)
    elif mode == "graph":
        scene.add(plate_mob, *items, *([head] if head is not None else []), logo)
    elif mode == "linear":
        mobs = []
        for step in items:
            mob, kind = step[0], step[1]
            if kind == "count":
                mob.set_value(mob._final_value)
                mobs.append(mob)
            elif kind == "sweep" and len(step) > 2:
                mobs.append(step[2])
            elif kind != "dim":
                mobs.append(mob)
        for m in mobs:
            m.set_z_index(10)
        scene.add(plate_mob, *mobs, head, logo)
    else:
        scene.add(plate_mob, *items, _place_opening_headline(head), logo)


def _cine_engine(
    scene,
    plate_mob,
    *,
    mode: str,
    head=None,
    payload=None,
    shot_id: str = "",
    lock_hud: bool = False,
    fg_motion=None,
    live_beats=None,
    live_beats_max_budget: float | None = None,
    live_beats_min_rt: float = 0.25,
    hold: float | None = None,
    head_x: float | None = None,
    head_max_width: float = HEADLINE_MAX_WIDTH,
    place_head: bool = True,
    head_cue: str | None = None,
    motion=None,
    motion_cue: str | None = None,
    pre_motion=None,
    cues=None,
    shot_prefix: str | None = None,
    begin_cue: str | None = None,
    end_cue: str | None = None,
    animate_fn=None,
    hud_mobs=None,
):
    """Single parameterized shot lifecycle driver unifying show, cued, graph, linear, and custom modes."""
    _anchor_plate_behind_3d(plate_mob)
    scene.camera.background_color = C.BG
    items = list(payload) if payload is not None else []
    if mode == "linear":
        if head is None:
            head = Dot(radius=0.01).set_opacity(0)
        else:
            place_headline(head, x=0.45 if head_x is None else head_x, max_width=head_max_width)
        head.set_z_index(30)
    elif mode in ("show", "graph") and head is not None and place_head:
        place_headline(head, x=0.55 if head_x is None else head_x, max_width=head_max_width)

    if not getattr(scene, "animate_mode", False):
        _cine_static_mount(scene, plate_mob, mode, head, items, header())
        return
    if mode != "graph":
        ensure_logo(scene)

    prev_rehook_badges = getattr(scene, "_shot_rehook_badges", None)
    prev_owner_id = getattr(scene, "_active_shot_owner_id", None)
    prev_gap_plan = getattr(scene, "_mid_shot_gap_dispatch", None)
    scene._shot_rehook_badges = []
    scene._active_shot_owner_id = shot_id or (shot_prefix.rstrip(".") if shot_prefix else "") or getattr(scene, "_current_shot_name", None)
    _plan_fn = globals().get("_plan_mid_shot_gap_dispatch")
    gap_plan = (
        None
        if (mode == "custom" or not callable(_plan_fn))
        else _plan_fn(
            scene, shot_id=shot_id, shot_prefix=shot_prefix, cues=cues, items=items,
            live_beats=live_beats, live_beats_min_rt=live_beats_min_rt,
        )
    )
    scene._mid_shot_gap_dispatch = gap_plan
    try:
        if mode == "custom":
            _reveal_custom_body(scene, plate_mob, head, items, begin_cue=begin_cue, end_cue=end_cue, animate_fn=animate_fn, hud_mobs=hud_mobs, fg_motion=fg_motion)
            return

        attached_ids: set[int] = set()
        if mode == "show":
            mobs, consumed, remaining, next_end = _reveal_show_body(scene, plate_mob, head, items, shot_id=shot_id, head_cue=head_cue, fg_motion=fg_motion, attached_ids=attached_ids)
            eff_hold = (0.0 if (live_beats is not None and not remaining) else 0.85) if hold is None else hold
        elif mode == "cued":
            mobs, consumed, remaining, next_end = _reveal_cued_body(scene, plate_mob, items, motion=motion, motion_cue=motion_cue, fg_motion=fg_motion, attached_ids=attached_ids)
            eff_hold = 0.9 if hold is None else hold
        elif mode == "linear":
            mobs, consumed, remaining, next_end = _reveal_linear_body(scene, plate_mob, head, items, cues=cues, shot_prefix=shot_prefix, fg_motion=fg_motion, attached_ids=attached_ids, has_live_beats=live_beats is not None)
            eff_hold = (0.0 if (live_beats is not None and not remaining) else 0.85) if hold is None else hold
        else:
            mobs, consumed, remaining, next_end = _reveal_graph_body(scene, plate_mob, head, items, motion=motion, cues=cues, shot_prefix=shot_prefix, pre_motion=pre_motion, head_cue=head_cue, fg_motion=fg_motion, attached_ids=attached_ids)
            eff_hold = 1.4 if hold is None else hold

        spawned = _attach_fg_motion_or_default(scene, fg_motion, mobs, plate_mob=plate_mob, head=head, attached_ids=attached_ids)
        all_mobs = [*mobs, *spawned] if spawned else list(mobs)
        if live_beats is not None and not (isinstance(gap_plan, dict) and gap_plan.get("dispatched_beats")):
            _run_live_beats(scene, plate_mob, live_beats, max_budget=live_beats_max_budget, min_beat_rt=live_beats_min_rt)
        _run_budgeted_micro_beats(scene, remaining, mobs if mode == "linear" else all_mobs, plate_mob, consumed, next_shot_end=next_end)
        fg_items = [*([head] if head is not None else []), *all_mobs]
        _bounded_kinetic_hold(scene, plate_mob, eff_hold, next_shot_end=next_end, fg_mobs=fg_items)
        store_shot(scene, Group(plate_mob, *fg_items, *list(scene._shot_rehook_badges)))
        if mode == "show" and lock_hud:
            lock_2d_hud(scene, plate_mob, head)
    finally:
        scene._shot_rehook_badges = prev_rehook_badges
        scene._active_shot_owner_id = prev_owner_id
        scene._mid_shot_gap_dispatch = prev_gap_plan


def show_shot(
    scene,
    shot_id: str,
    plate_mob,
    head,
    steps: list,
    *,
    lock_hud: bool = False,
    fg_motion=None,
    live_beats=None,
    live_beats_max_budget: float | None = None,
    live_beats_min_rt: float = 0.25,
    hold: float | None = None,
    head_x: float = 0.55,
    head_max_width: float = HEADLINE_MAX_WIDTH,
    place_head: bool = True,
    head_cue: str | None = None,
):
    """Word-cued shot runner (Chapters 2-4); thin wrapper over `_cine_engine(mode='show')`."""
    return _cine_engine(
        scene, plate_mob, mode="show", head=head, payload=steps, shot_id=shot_id,
        lock_hud=lock_hud, fg_motion=fg_motion, live_beats=live_beats,
        live_beats_max_budget=live_beats_max_budget, live_beats_min_rt=live_beats_min_rt,
        hold=hold, head_x=head_x, head_max_width=head_max_width, place_head=place_head, head_cue=head_cue,
    )


def _derive_live_beats_budget(scene) -> float | None:
    """Derive remaining time budget for `_run_live_beats` from `scene.cue_times`,
    pending in-shot overlay re-hooks, and chapter duration."""
    now = _scene_now(scene)
    bounds: list[float] = []
    ch_end = _chapter_end_time(scene)
    if ch_end is not None:
        bounds.append(ch_end - now)
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed = getattr(scene, "_consumed_cues", None) or set()
    fired = getattr(scene, "_fired_visual_rehooks", None) or set()
    if cue_times:
        future_cues = [
            float(t)
            for k, t in cue_times.items()
            if k not in consumed and k not in fired and float(t) > now + 1e-4
        ]
        if future_cues:
            bounds.append(min(future_cues) - now)
    pending = getattr(scene, "_pending_visual_rehooks", None) or ()
    for spec in pending:
        if not isinstance(spec, dict):
            continue
        ck = str(spec.get("cue_key") or "")
        if not ck or ck in consumed or ck in fired:
            continue
        t_val = cue_times.get(ck, spec.get("t"))
        if t_val is not None and float(t_val) > now + 1e-4:
            bounds.append(float(t_val) - now)
    if not bounds:
        return None
    return max(0.0, min(bounds))


def _run_live_beats(
    scene,
    plate_mob,
    beats,
    *,
    max_budget: float | None = None,
    min_beat_rt: float = 0.25,
    reserve_focus: bool = True,
) -> None:
    """Execute proportionally budgeted live beats inside `_cine_engine` under `ShotMotionController.suspended_targets`."""
    resolved = beats() if callable(beats) else beats
    valid_beats = []
    for anims, rt, rf in resolved:
        valid = [a for a in anims if a is not None]
        if valid:
            valid_beats.append((valid, max(0.05, float(rt)), rf))
    if not valid_beats:
        return

    raw_budget = float(max_budget) if max_budget is not None else _derive_live_beats_budget(scene)
    if raw_budget is not None:
        total_req = sum(rt for _, rt, _ in valid_beats)
        focus_req = _planned_focus_push_budget(scene) if reserve_focus else 0.0
        floor_rt = max(0.05, min(float(min_beat_rt), 0.20))
        _alloc_fn = globals().get("_allocate_tail_budgets")
        if callable(_alloc_fn):
            budget, _focus_share, _hold_share = _alloc_fn(
                raw_budget, beats_req=total_req, focus_req=focus_req, hold_req=0.0,
                min_beat_rt=floor_rt, min_focus_rt=0.20 if focus_req > 0.0 else 0.0,
            )
        else:
            budget = raw_budget
        if budget is None or budget < 0.05:
            return
        if total_req > budget + 1e-6:
            scale = budget / total_req
            if all(rt * scale >= floor_rt for _, rt, _ in valid_beats):
                valid_beats = [(anims, rt * scale, rf) for anims, rt, rf in valid_beats]
            else:
                kept = list(valid_beats)
                while len(kept) > 1:
                    kept.pop()
                    kept_req = sum(rt for _, rt, _ in kept)
                    if kept_req <= budget + 1e-6:
                        break
                    k_scale = budget / kept_req
                    if all(rt * k_scale >= floor_rt for _, rt, _ in kept):
                        kept = [(anims, rt * k_scale, rf) for anims, rt, rf in kept]
                        break
                if len(kept) == 1 and kept[0][1] > budget:
                    kept = [(kept[0][0], budget, kept[0][2])]
                valid_beats = kept

    ctrl = get_shot_motion_controller(scene)
    for valid, rt, rf in valid_beats:
        anims_to_play = list(valid)
        if plate_mob is not None and hasattr(plate_mob, "animate") and not getattr(plate_mob, "updaters", None):
            anims_to_play.append(plate_mob.animate.scale(1.0 + 0.006 * max(0.3, float(rt))))
        beat_targets = _extract_animation_targets(anims_to_play)
        with ctrl.suspended_targets(beat_targets):
            scene.play(*anims_to_play, run_time=float(rt), rate_func=rf)


# ---------------------------------------------------------------------------
# Canonical Chapter Helpers (HUD Lock, Word Timestamps, Ambient Cue Wait,
# Unified Cine Dispatcher, Mid-Video Re-Hook Beat)
# ---------------------------------------------------------------------------

def teardown_shot_hud(scene, *, keep_mobs=()):
    """Remove all tracked shot-scoped fixed HUD mobjects (preserving persistent top-left logo)."""
    logo = getattr(scene, "_logo_mob", None)
    keep_ids = {id(m) for m in keep_mobs if m is not None}
    if logo is not None:
        keep_ids.add(id(logo))
    prev = getattr(scene, "_shot_fixed_hud", ())
    to_remove = [m for m in prev if m is not None and id(m) not in keep_ids]
    if to_remove:
        if hasattr(scene, "remove_fixed_in_frame_mobjects"):
            scene.remove_fixed_in_frame_mobjects(*to_remove)
        fixed_list = getattr(scene, "_fixed_hud_mobjects", None)
        if isinstance(fixed_list, list):
            rem_ids = {id(m) for m in to_remove}
            fixed_list[:] = [m for m in fixed_list if id(m) not in rem_ids]
    scene._shot_fixed_hud = tuple(m for m in prev if m is not None and id(m) in keep_ids)


def _filter_2d_hud_mobs(scene, *mobs) -> list:
    """Enforce the 3D-exclusion invariant for `lock_2d_hud`: extract only pure-2D roots
    and never pass `_is_3d`, `_world_3d`, or 3D primitive geometry to fixed-in-frame HUD registration."""
    scene_filter = getattr(scene, "_filter_pure_2d_hud_targets", None)
    if callable(scene_filter):
        return scene_filter(*mobs)
    return filter_pure_2d_hud_targets(*mobs, three_d_types=THREE_D_PRIMITIVE_TYPES)


def lock_2d_hud(scene, *mobs, replace: bool = False):
    """Keep pure-2D background plates and Arabic HUD text flat/fixed-in-frame during 3D camera moves.

    Enforces the 3D-exclusion invariant: any mixed 3D/2D or true-3D mobject is partitioned so
    only pure-2D descendants are locked and 3D geometry is never registered as fixed-in-frame.
    """
    if not getattr(scene, "animate_mode", False):
        return
    if replace:
        teardown_shot_hud(scene)
    valid = _filter_2d_hud_mobs(scene, *(m for m in mobs if m is not None))
    if replace:
        scene._shot_fixed_hud = tuple(valid)
    else:
        existing = list(getattr(scene, "_shot_fixed_hud", ()))
        existing_ids = {id(m) for m in existing}
        for m in valid:
            if id(m) not in existing_ids:
                existing.append(m)
                existing_ids.add(id(m))
        scene._shot_fixed_hud = tuple(existing)
    if valid and hasattr(scene, "register_fixed_hud"):
        scene.register_fixed_hud(*valid)


def cue_word_timestamps(
    scene,
    text_or_mob,
    cue_key: str | None,
    run_time: float,
    *,
    relative: bool = False,
):
    """Build per-word `(start, end)` windows for `write_rtl()`, prioritizing real active ASR
    forced-alignment word timings before falling back to character-weighted synthetic windows.

    Accepts either a plain Arabic `str` or a mobject carrying `.source_text` (or child `.source_text`).
    - `relative=False` (default): returns absolute `(start, end)` windows; falls back to
      character-weighted windows offset by `scene.cue_times[cue_key]` when no ASR words match.
    - `relative=True`: returns 0.0-based `(start, end)` windows spanning `max(0.35, run_time)`
      when no ASR words match (or 0.0-based relative ASR windows when matched).
    """
    cue_times = getattr(scene, "cue_times", None) or {}
    if isinstance(text_or_mob, str):
        src = text_or_mob
    else:
        src = getattr(text_or_mob, "source_text", None) or getattr(text_or_mob, "text", None) or ""
        if not src and hasattr(text_or_mob, "get_family"):
            parts = []
            for m in text_or_mob.get_family():
                st = getattr(m, "source_text", None)
                if st and st not in parts:
                    parts.append(str(st))
            src = " ".join(parts)

    # 1. Prioritize real active ASR word timestamps around the cue start time
    active_words = getattr(scene, "_active_word_timestamps", None) or get_active_word_timestamps()
    if active_words and str(src).strip():
        start_hint = None
        if cue_key and cue_key in cue_times:
            start_hint = float(cue_times[cue_key])
        else:
            now_val = getattr(scene, "now", None)
            if isinstance(now_val, (int, float)):
                start_hint = float(now_val)
        matched = resolve_word_timestamps_for_text(
            str(src),
            words=active_words,
            start_time=start_hint,
        )
        if matched:
            if relative:
                base_t = float(matched[0]["start"])
                return [
                    (round(max(0.0, float(w["start"]) - base_t), 4), round(max(0.0, float(w["end"]) - base_t), 4))
                    for w in matched
                ]
            return [(round(float(w["start"]), 4), round(float(w["end"]), 4)) for w in matched]

    # 2. Deterministic character-weighted fallback when no ASR words match
    words = [w for w in str(src).split() if w]
    if relative:
        if not words:
            return None
        if cue_key is not None and cue_key not in cue_times:
            return None
        t0 = 0.0
        dur = max(0.35, float(run_time or 0.7))
    else:
        if not cue_key or cue_key not in cue_times or len(words) < 2:
            return None
        t0 = float(cue_times[cue_key])
        dur = max(0.15, float(run_time or 0.7))
    weights = [max(1, len(w)) for w in words]
    tot = float(sum(weights))
    out, acc = [], 0.0
    for wt in weights:
        s = t0 + dur * (acc / tot)
        acc += wt
        e = t0 + dur * (acc / tot)
        out.append((round(s, 4), round(e, 4)))
    return out


def kb_wait(scene, plate_mob, cue_key: str):
    """Advance to `cue_key` with continuous ambient Ken Burns plate drift (zero static freeze).

    Routes cleanly through `scene.at(cue_key)` when no plate mobject is supplied, executes
    any intermediate custom-shot micro-beats or `extra_cues` camera focus pushes along the
    way, and records every consumed cue in `scene._consumed_cues`.
    """
    cue_times = getattr(scene, "cue_times", None) or {}
    consumed = getattr(scene, "_consumed_cues", None)
    if consumed is None:
        consumed = set()
        scene._consumed_cues = consumed
    if cue_key not in cue_times:
        return
    target_t = float(cue_times[cue_key])
    custom_cands = getattr(scene, "_custom_wait_candidates", None)
    if custom_cands and plate_mob is not None and "." in str(cue_key):
        prefix = str(cue_key).split(".", 1)[0] + "."
        now_t = _scene_now(scene)
        mid_cues = sorted(
            (
                (k, float(v))
                for k, v in cue_times.items()
                if isinstance(k, str)
                and k != cue_key
                and k not in consumed
                and k.startswith(prefix)
                and now_t + 1e-4 < float(v) < target_t - 1e-4
            ),
            key=lambda kv: kv[1],
        )
        if mid_cues:
            _run_budgeted_micro_beats(
                scene, mid_cues, custom_cands, plate_mob, consumed, next_shot_end=target_t,
            )
    if plate_mob is not None:
        _kinetic_wait_until(scene, plate_mob, target_t, cue_key=cue_key)
    elif hasattr(scene, "at"):
        scene.at(cue_key)
    consumed.add(cue_key)
    _maybe_run_extra_focus_push(
        scene,
        str(cue_key),
        plate_mob,
        fg_mobs=custom_cands,
    )


_PLATE_BACK_Z_REF = np.array([0.0, 0.0, -1000.0])


def _anchor_plate_behind_3d(plate_mob) -> None:
    """Ensure full-bleed background plate sorts behind 3D primitives in ThreeDCamera
    without altering its z=0 screen geometry."""
    if plate_mob is None:
        return
    for mob in plate_mob.get_family():
        mob.get_z_index_reference_point = lambda: _PLATE_BACK_Z_REF


def cine(scene, plate_mob, head_or_items, chunks_or_steps=None, *, mode: str = "auto", grid=None, **kw):
    """Canonical chapter choreography dispatcher locking 2D plate + headline HUD flat in frame.

    Dispatches cleanly to the unified `_cine_engine()` lifecycle driver based on `mode`
    (`"show"`, `"cued"`, `"graph"`, `"linear"`, `"custom"`, or `"auto"`). When `grid` is
    supplied, automatically derives `head_x` and `head_max_width` from `grid` and the headline.
    """
    _anchor_plate_behind_3d(plate_mob)
    if grid is not None:
        if "head_x" not in kw and head_or_items is not None and hasattr(head_or_items, "get_center"):
            kw["head_x"] = float(head_or_items.get_center()[0])
        if "head_max_width" not in kw:
            kw["head_max_width"] = float(grid.safe_x - grid.LOGO_CLEAR_LEFT_X)
    resolved = mode
    if resolved == "auto":
        if "animate_fn" in kw or "begin_cue" in kw or "end_cue" in kw:
            resolved = "custom"
        elif "shot_id" in kw:
            resolved = "show"
        elif chunks_or_steps is None and isinstance(head_or_items, list):
            resolved = "cued"
        elif isinstance(chunks_or_steps, list) and chunks_or_steps and isinstance(chunks_or_steps[0], tuple):
            resolved = "linear"
        else:
            resolved = "graph"

    if resolved == "show":
        shot_id = kw.pop("shot_id", "")
        lock_hud = kw.pop("lock_hud", True)
        fg_motion = kw.pop("fg_motion", None)
        hold = kw.pop("hold", None)
        _cine_engine(
            scene, plate_mob, mode="show", head=head_or_items, payload=chunks_or_steps or [],
            shot_id=shot_id, lock_hud=lock_hud, fg_motion=fg_motion, hold=hold, **kw,
        )
    elif resolved == "cued":
        _cine_engine(scene, plate_mob, mode="cued", payload=head_or_items, **kw)
        lock_2d_hud(scene, plate_mob)
    elif resolved == "linear":
        _cine_engine(scene, plate_mob, mode="linear", head=head_or_items, payload=chunks_or_steps or [], **kw)
        lock_2d_hud(scene, plate_mob, head_or_items, replace=True)
    elif resolved == "custom":
        _cine_engine(scene, plate_mob, mode="custom", head=head_or_items, payload=chunks_or_steps or [], **kw)
    else:
        _cine_engine(scene, plate_mob, mode="graph", head=head_or_items, payload=chunks_or_steps or [], **kw)
        lock_2d_hud(scene, plate_mob, head_or_items, replace=True)


def _lift_rehook_badge_above_obstacles(scene, badge, plate_mob, fg_mobs):
    logo = getattr(scene, "_logo_mob", None)
    obstacles = [m for m in (fg_mobs or ()) if m is not None and m is not plate_mob and m is not logo]
    for sm in getattr(scene, "mobjects", ()):
        if sm is None or sm is plate_mob or sm is logo or sm in obstacles:
            continue
        z_v = getattr(sm, "z_index", 0)
        if z_v < 0 or z_v >= 1000:
            continue
        try:
            if float(sm.width) >= 12.5 or float(sm.height) >= 7.0:
                continue
        except Exception:
            continue
        obstacles.append(sm)
    for _ in range(4):
        b_l, b_r, b_b, b_t = float(badge.get_left()[0]), float(badge.get_right()[0]), float(badge.get_bottom()[1]), float(badge.get_top()[1])
        lift_top = None
        for obs in obstacles:
            try:
                o_l, o_r, o_b, o_t = float(obs.get_left()[0]), float(obs.get_right()[0]), float(obs.get_bottom()[1]), float(obs.get_top()[1])
            except Exception:
                continue
            if o_b <= -1.0 and (o_r - o_l) > 1e-4 and (o_t - o_b) > 1e-4 and min(b_r, o_r) > max(b_l, o_l) - 0.12 and min(b_t, o_t) > max(b_b, o_b) - 0.16:
                lift_top = o_t if lift_top is None else max(lift_top, o_t)
        if lift_top is None:
            break
        badge.shift(UP * (lift_top + 0.22 - b_b))


def play_rehook_beat(
    scene, cue_key: str, text: str, accent: str = GOLD, icon_name: str | None = None, *,
    style: str = "plate", plate_mob, bottom_buff: float = CAPTION_SAFE_BOTTOM_BUFF,
    word_timestamps=None, fg_mobs=None,
):
    """Canonical caption-safe, SMPTE-clamped mid-video re-hook / CTA beat."""
    if plate_mob is None:
        raise ValueError("play_rehook_beat requires a non-None plate_mob")
    _anchor_plate_behind_3d(plate_mob)
    cue_times = getattr(scene, "cue_times", None) or {}
    if not getattr(scene, "animate_mode", False) or cue_key not in cue_times:
        return None
    kb_wait(scene, plate_mob, cue_key)

    resolved_accent = getattr(C, accent, accent) if isinstance(accent, str) and not accent.startswith("#") else accent
    is_pill = style == "pill"
    if is_pill:
        resolved_icon = icon_name or "arrow-left-circle-fill"
        rt = max(0.35, min(0.75, float(scene.dur(cue_key, cap=0.75))) if hasattr(scene, "dur") else 0.65)
        label = fit(shot_big(text, size=38, color=C.CREAM), 7.6)
        glyph_h = paired_icon_height(label, min_height=0.44, max_height=0.84)
    else:
        resolved_icon = icon_name or "lightning-charge-fill"
        rt = max(0.35, min(1.1, float(scene.dur(cue_key, cap=1.1))) if hasattr(scene, "dur") else 0.85)
        label = fit(shot_big(text, size=42, color=C.CREAM), 5.8)
        glyph_h = paired_icon_height(label, min_height=0.46, max_height=0.88)

    ic = load_icon(resolved_icon, color=resolved_accent, bg=C.BG, height=glyph_h)
    row = rtl_row(ic, label, buff=0.22)
    accent_rule = divider(color=resolved_accent, width=min(6.4, max(2.2, float(row.width) + 0.36)), height=0.045, style="rule", opacity=0.95, bg=C.BG)
    badge = rtl_stack(accent_rule, row, buff=0.14).to_edge(DOWN, buff=max(CAPTION_SAFE_BOTTOM_BUFF, float(bottom_buff)))
    _lift_rehook_badge_above_obstacles(scene, badge, plate_mob, fg_mobs)
    clamp_safe(badge)
    badge.set_z_index(40)

    ts = word_timestamps if word_timestamps is not None else cue_word_timestamps(scene, text, cue_key, rt, relative=not is_pill)
    rehook_anims = [
        pop_in(badge[0], shift=UP * 0.14), pop_in(ic, shift=UP * 0.14),
        write_rtl(label, word_timestamps=ts, total_duration=rt),
        plate_mob.animate.scale(1.0 + 0.006 * max(0.3, rt)),
    ]
    ctrl = get_shot_motion_controller(scene)
    suspend_targets = list(_extract_animation_targets(rehook_anims)) + [m for m in (fg_mobs or ()) if m is not None]
    with ctrl.suspended_targets(suspend_targets):
        scene.play(*rehook_anims, run_time=rt, rate_func=EASE.enter)
    lock_2d_hud(scene, badge)
    if (prev := getattr(scene, "_prev_shot_group", None)) is not None:
        prev.add(badge)
    return badge


def cine_linear_hud(scene, plate_mob, head, steps: list, *, grid=None, **kwargs):
    """Linear kinetic shot runner with guaranteed persistent top-left logo z-index registration."""
    if getattr(scene, "animate_mode", False):
        ensure_logo(scene)
    res = cine(scene, plate_mob, head, steps, mode="linear", grid=grid, **kwargs)
    if not getattr(scene, "animate_mode", False) and getattr(scene, "mobjects", None):
        logo = scene.mobjects[-1]
        if getattr(logo, "_is_brand_logo", False):
            scene._logo_mob = logo
    return res


def _pulse_seq(mobs, scale: float = 1.04, run_time: float = 1.2):
    """Return a staggered scale-pulse animation sequence across `mobs`."""
    return LaggedStart(
        *[
            Succession(m.animate.scale(scale), m.animate.scale(1.0 / scale))
            for m in mobs
        ],
        lag_ratio=0.25,
        run_time=run_time,
    )


def grow_rtl_bars(
    bars_or_chart,
    *,
    min_w: float = 0.06,
    bar_rt: float = 1.0,
    lag_ratio: float = 0.18,
    run_time: float | None = None,
    rate_func=None,
):
    """Return a staggered RTL bar-growth animation anchored to each bar's right edge.

    Accepts either a `bar_chart_rtl` object (with `.rows` containing `.fill`) or an iterable of bar mobjects.
    """
    rows = getattr(bars_or_chart, "rows", None)
    bars = [getattr(r, "fill", None) for r in rows] if rows is not None else list(bars_or_chart)
    rf = EASE.enter if rate_func is None else rate_func
    anims = []
    for bar in bars:
        if bar is None or (hasattr(bar, "__len__") and len(bar) == 0):
            continue
        full_w = float(getattr(bar, "width", 0.0))
        if full_w <= 1e-4:
            continue
        target_w = max(full_w, float(min_w))
        right_edge = bar.get_right().copy()

        def _grow_bar(mob, alpha, _tw=target_w, _re=right_edge, _mw=float(min_w)):
            w = max(_mw, _tw * max(0.02, float(alpha)))
            mob.stretch_to_fit_width(w)
            mob.align_to(_re, RIGHT)

        anims.append(UpdateFromAlphaFunc(bar, _grow_bar, run_time=bar_rt, rate_func=rf))
    kwargs = {"lag_ratio": lag_ratio}
    if run_time is not None:
        kwargs["run_time"] = run_time
    return LaggedStart(*anims, **kwargs)


def grow_vertical_bars(
    bars,
    *,
    min_h: float = 0.08,
    run_time: float = 1.05,
    rate_func=None,
) -> list:
    """Return vertical bar-growth animations growing each bar upward from its bottom edge."""
    rf = EASE.enter if rate_func is None else rate_func
    anims = []
    for bar in bars:
        if bar is None:
            continue
        base_pt = bar.get_bottom().copy()
        target_h = max(float(getattr(bar, "height", 0.0)), float(min_h))

        def _grow_col(mob, alpha, _bp=base_pt, _th=target_h, _mh=float(min_h)):
            h = max(_mh, _th * max(0.02, float(alpha)))
            mob.stretch_to_fit_height(h)
            mob.align_to(_bp, DOWN)

        anims.append(UpdateFromAlphaFunc(bar, _grow_col, run_time=run_time, rate_func=rf))
    return anims


def sweep_scan_line(
    scan_line,
    *,
    bounds: tuple[float, float, float, float] | None = None,
    run_time: float = 1.25,
    rate_func=None,
):
    """Return a vertical harmonic scanline-sweep animation bounded to `(x_l, x_r, y_bot, y_top)`."""
    x_l, x_r, y_bot, y_top = bounds if bounds is not None else scan_line.scan_bounds
    span_y = float(y_top) - float(y_bot)

    def _sweep(mob, alpha):
        y = float(y_top) - span_y * abs(math.sin(float(alpha) * math.pi))
        mob.put_start_and_end_on([float(x_l), y, 0.0], [float(x_r), y, 0.0])

    kwargs = {"run_time": run_time}
    if rate_func is not None:
        kwargs["rate_func"] = rate_func
    return UpdateFromAlphaFunc(scan_line, _sweep, **kwargs)


def play_motion(*steps):
    """Build a reusable `motion(scene)` callback from lazy animation factories.

    Each step may be:
    - a zero-arg callable returning an Animation or list/tuple of Animations (played via `scene.play`),
    - a `(factory, play_kwargs)` tuple forwarding `play_kwargs` to `scene.play`, or
    - a numeric duration forwarded to `scene.wait`.
    """
    def _run(scene):
        for step in steps:
            if isinstance(step, (int, float)):
                scene.wait(float(step))
                continue
            factory, kw = step if (isinstance(step, tuple) and len(step) == 2 and isinstance(step[1], dict)) else (step, {})
            anims = factory()
            if anims is None:
                continue
            if isinstance(anims, (list, tuple)):
                if anims:
                    scene.play(*anims, **kw)
            else:
                scene.play(anims, **kw)
    return _run


__all__ = [
    "REAL_ROOT", "W", "H", "VER",
    "SAFE_X", "SAFE_Y", "SAFE_Y_BOTTOM",
    "SMPTE_TOP_BUFF", "SMPTE_SAFE_WIDTH",
    "CAPTION_SAFE_BOTTOM_BUFF",
    "place_headline",
    "centered_stack", "labeled_visual", "split_columns",
    "ChapterPlateEngine",
    "shot_big", "shot_bignum",
    "_pulse_seq", "grow_rtl_bars", "grow_vertical_bars", "sweep_scan_line", "play_motion",
    "ShotMotionController", "get_shot_motion_controller", "attach_fg_updater",
    "attach_fg_float", "attach_fg_flow_packets", "attach_fg_spin", "attach_fg_scan_line", "attach_fg_pulse", "clear_fg_motion",
    "layout_portrait_shot",
    "MAX_KINETIC_SEGMENT_SEC", "kinetic_hold", "kb_wait",
    "teardown_shot_hud", "lock_2d_hud", "cue_word_timestamps", "cine", "cine_linear_hud", "play_rehook_beat",
    "show_shot",
]
