"""Layout lint for Manim scenes: finds, at construct time, the defects a frame audit finds later.

Checks (each issue is a dict with kind, time, detail):
  empty       text object with no glyphs (e.g. Text() on a lam+alef Arabic string)
  too_small   scaled (effective) font_size below the minimum (>= 38pt landscape)
  low_opacity text fill opacity below minimum (catches dimmed/faded Arabic text)
  outside     text bounding box leaves the 80 % SMPTE safe area
  overlap     two text objects overlap by more than 5 % of the smaller one
  contrast    text colour fails WCAG 2.2 AA against the alpha-composited plate/background behind it
  count       more than `max_active` visible top-level objects
  empty_screen  (SyncedScene) nothing but `lint_ignore` marks on screen for longer than `empty_max` seconds

Opt out for one object (brand marks, deliberate overlays): `mob.lint_ignore = True`.
SyncedScene calls this after every play/wait when `lint = True` (the default).
"""
import importlib.util
from pathlib import Path
from types import SimpleNamespace


def _default_bg_color():
    brand_theme = Path(__file__).resolve().parent.parent / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location("_layout_lint_brand_theme", brand_theme)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load template brand theme from {brand_theme}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod.C.BG


try:
    from manim import DecimalNumber, MarkupText, MathTex, Tex, Text, config

    try:  # Typst mobjects exist from Manim 0.21 (optional dependency)
        from manim import MathTypst, Typst
        TEXT_TYPES = (Text, MarkupText, MathTex, Tex, DecimalNumber, Typst, MathTypst)
    except ImportError:  # pragma: no cover
        TEXT_TYPES = (Text, MarkupText, MathTex, Tex, DecimalNumber)
except ImportError:  # pragma: no cover - allows pure-Python tests without Manim installed
    config = SimpleNamespace(
        frame_width=16.0 / 9.0 * 8.0,
        frame_height=8.0,
        background_color=_default_bg_color(),
    )
    TEXT_TYPES = ()

MIN_FONT_SIZE_LANDSCAPE = 38
MIN_TEXT_OPACITY = 0.85
LARGE_TEXT_FONT_SIZE = 52
TITLE_SAFE_RATIO = 0.80


def _hex(color):
    try:
        return color.to_hex()
    except AttributeError:
        return str(color)


def _lum(hex_color):
    h = hex_color.lstrip("#")[:6]
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _blend(fg_hex, bg_hex, alpha):
    a = max(0.0, min(1.0, float(alpha)))
    f = [int(fg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(a * x + (1 - a) * y):02X}" for x, y in zip(f, b))


def _is_text_mobject(m):
    if TEXT_TYPES and isinstance(m, TEXT_TYPES):
        return True
    return bool(getattr(m, "_is_text", False))


def _walk(mobjects):
    """Yield (mob, is_text) for top-most objects: text objects are not descended into."""
    for m in mobjects:
        if _is_text_mobject(m):
            yield m, True
        else:
            yield m, False
            yield from _walk(getattr(m, "submobjects", ()))


def _box(m):
    return m.get_left()[0], m.get_right()[0], m.get_bottom()[1], m.get_top()[1]


def _first_glyph(m):
    for g in m.family_members_with_points():
        return g
    return None


def _fill(m):
    g = _first_glyph(m)
    if g is None:
        return None, 0.0
    return _hex(g.get_fill_color()), float(g.get_fill_opacity())


def effective_font_size(m, *, box=None):
    """Return the scaled (effective) font size in points for a text mobject.

    Manim mutates point coordinates on `.scale()` / `.scale_to_fit_width()` without updating
    `m.font_size`. This accounts for `_effective_font_size`, explicit `scale_factor`, and
    recorded `_orig_height` / `original_height` / `initial_height` or `_orig_width` /
    `original_width` / `initial_width` scaling ratios so shrunk text cannot bypass the
    minimum font-size gate.
    """
    estimates = []

    eff = getattr(m, "_effective_font_size", None)
    if isinstance(eff, (int, float)) and not isinstance(eff, bool) and eff > 0:
        estimates.append(float(eff))

    live_fs = getattr(m, "font_size", None)
    has_live_fs = isinstance(live_fs, (int, float)) and not isinstance(live_fs, bool) and live_fs > 0

    base_fs = getattr(m, "_base_font_size", None)
    if not (isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0):
        base_fs = getattr(m, "_font_size", None)
    if not (isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0):
        base_fs = live_fs if has_live_fs else None

    used_scale_or_ratio = False
    if isinstance(base_fs, (int, float)) and not isinstance(base_fs, bool) and base_fs > 0:
        bfs = float(base_fs)
        scale = getattr(m, "scale_factor", None)
        if isinstance(scale, (int, float)) and not isinstance(scale, bool) and scale > 0:
            estimates.append(bfs * float(scale))
            used_scale_or_ratio = True

        orig_h = (
            getattr(m, "_orig_height", None)
            or getattr(m, "original_height", None)
            or getattr(m, "initial_height", None)
            or getattr(m, "_initial_height", None)
        )
        cur_h = (box[3] - box[2]) if box is not None else getattr(m, "height", None)
        if (
            isinstance(orig_h, (int, float))
            and not isinstance(orig_h, bool)
            and isinstance(cur_h, (int, float))
            and not isinstance(cur_h, bool)
            and orig_h > 0
            and cur_h > 0
        ):
            estimates.append(bfs * (float(cur_h) / float(orig_h)))
            used_scale_or_ratio = True

        orig_w = (
            getattr(m, "_orig_width", None)
            or getattr(m, "original_width", None)
            or getattr(m, "initial_width", None)
            or getattr(m, "_initial_width", None)
        )
        cur_w = (box[1] - box[0]) if box is not None else getattr(m, "width", None)
        if (
            isinstance(orig_w, (int, float))
            and not isinstance(orig_w, bool)
            and isinstance(cur_w, (int, float))
            and not isinstance(cur_w, bool)
            and orig_w > 0
            and cur_w > 0
        ):
            estimates.append(bfs * (float(cur_w) / float(orig_w)))
            used_scale_or_ratio = True

        if not estimates:
            estimates.append(bfs)

    if has_live_fs and not used_scale_or_ratio:
        estimates.append(float(live_fs))

    return min(estimates) if estimates else None


def _effective_background(cx, cy, bg_hex, shapes, exclude, box_cache=None):
    """Alpha-composite all filled plates/shapes covering (cx, cy) over bg_hex in painter's order."""
    back = bg_hex
    for s in shapes:
        if s is exclude:
            continue
        if box_cache is not None:
            box = box_cache.get(id(s))
            if box is None:
                box = _box(s)
                box_cache[id(s)] = box
        else:
            box = _box(s)
        sl, sr, sb, st = box
        if sl <= cx <= sr and sb <= cy <= st:
            plate_alpha = float(s.get_fill_opacity())
            if plate_alpha > 0.0:
                plate_hex = _hex(s.get_fill_color())
                back = _blend(plate_hex, back, plate_alpha) if plate_alpha < 1.0 else plate_hex
    return back


def lint_scene(scene, bounds=None, max_active=6, min_size=None, check_contrast=True, min_opacity=MIN_TEXT_OPACITY):
    """Return a list of issues for the scene's current state. bounds = (x0, x1, y0, y1) safe area."""
    w, h = config.frame_width, config.frame_height
    if min_size is None:
        min_size = MIN_FONT_SIZE_LANDSCAPE
    if bounds is None:
        r = TITLE_SAFE_RATIO / 2.0
        bounds = (-w * r, w * r, -h * r, h * r)  # 80 % SMPTE title-safe
    x0, x1, y0, y1 = bounds
    t = round(scene.time, 3)
    issues, texts, shapes = [], [], []

    for m, is_text in _walk(scene.mobjects):
        if getattr(m, "lint_ignore", False):
            continue
        if is_text:
            texts.append(m)
        elif m.has_points() and float(m.get_fill_opacity()) > 0.0:
            shapes.append(m)

    # Pre-cache bounding boxes once per lint pass to eliminate O(T*S + T^2) _box() recomputations.
    box_cache = {}
    if check_contrast and texts:
        for s in shapes:
            box_cache[id(s)] = _box(s)

    bg = _hex(getattr(getattr(scene, "camera", None), "background_color", config.background_color))
    boxed_texts = []
    for m in texts:
        label = getattr(m, "source_text", None) or getattr(m, "text", None) or type(m).__name__
        if len(m.family_members_with_points()) == 0 or m.width == 0:
            issues.append({"kind": "empty", "time": t, "detail": f"{label!r} has no glyphs", "_id": id(m)})
            continue
        box = _box(m)
        box_cache[id(m)] = box
        boxed_texts.append((m, box, label))
        l, r, b, tp = box
        eff_fs = effective_font_size(m, box=box)
        if eff_fs is not None and eff_fs < min_size:
            raw_fs = getattr(m, "font_size", eff_fs)
            issues.append({
                "kind": "too_small",
                "time": t,
                "detail": f"{label!r} scaled font_size {eff_fs:.1f}pt (raw {raw_fs:.0f}pt) < {min_size}pt",
                "_id": id(m),
            })
        if l < x0 - 1e-3 or r > x1 + 1e-3 or b < y0 - 1e-3 or tp > y1 + 1e-3:
            issues.append({"kind": "outside", "time": t, "_id": id(m),
                           "detail": f"{label!r} box x[{l:.2f},{r:.2f}] y[{b:.2f},{tp:.2f}] leaves safe x[{x0:.2f},{x1:.2f}] y[{y0:.2f},{y1:.2f}]"})
        fg, alpha = _fill(m)
        if fg is not None and alpha < min_opacity:
            issues.append({
                "kind": "low_opacity",
                "time": t,
                "_id": ("opacity", id(m)),
                "detail": f"{label!r} fill_opacity {alpha:.2f} < {min_opacity:.2f}",
            })
        if check_contrast and fg:
            cx, cy = (l + r) / 2, (b + tp) / 2
            back = _effective_background(cx, cy, bg, shapes, exclude=m, box_cache=box_cache)
            eff = _blend(fg, back, alpha) if alpha < 1.0 else fg
            large = (eff_fs is not None and eff_fs >= LARGE_TEXT_FONT_SIZE)
            need = 3.0 if large else 4.5
            ratio = _ratio(eff, back)
            if ratio < need:
                issues.append({"kind": "contrast", "time": t, "_id": id(m),
                               "detail": f"{label!r} {eff} on {back} = {ratio:.2f}:1 < {need}:1"})

    for i in range(len(boxed_texts)):
        a, (al, ar_, ab, at), la = boxed_texts[i]
        area_a = (ar_ - al) * (at - ab)
        for j in range(i + 1, len(boxed_texts)):
            b, (bl, br, bb, bt), lb = boxed_texts[j]
            ix = max(0.0, min(ar_, br) - max(al, bl))
            iy = max(0.0, min(at, bt) - max(ab, bb))
            smaller = min(area_a, (br - bl) * (bt - bb))
            if smaller > 0 and ix * iy > 0.05 * smaller:
                issues.append({"kind": "overlap", "time": t, "_id": (id(a), id(b)), "detail": f"{la!r} overlaps {lb!r}"})

    n_active = active_count(scene)
    if n_active > max_active:
        issues.append({"kind": "count", "time": t, "_id": ("count", n_active), "detail": f"{n_active} visible top-level objects > {max_active}"})
    return issues


def active_count(scene):
    """Visible top-level objects, not counting `lint_ignore` marks (persistent logo, background grid)."""
    return sum(1 for m in scene.mobjects if not getattr(m, "lint_ignore", False)
               and (m.has_points() or any(True for _ in m.family_members_with_points())))


def summarize(issues):
    """Collapse repeated reports of the same problem into one line each."""
    seen, out = set(), []
    for i in issues:
        key = (i["kind"], str(i.get("_id")))
        if key in seen:
            continue
        seen.add(key)
        out.append({k: v for k, v in i.items() if k != "_id"})
    return out
