"""Layout lint for Manim scenes: finds, at construct time, the defects a frame audit finds later.

Checks (each issue is a dict with kind, time, detail):
  empty      text object with no glyphs (e.g. Text() on a lam+alef Arabic string)
  too_small  font_size below the minimum
  outside    text bounding box leaves the safe area
  overlap    two text objects overlap by more than 5 % of the smaller one
  contrast   text colour fails WCAG 2.2 AA against the background behind it
  count      more than `max_active` visible top-level objects
  empty_screen  (SyncedScene) nothing but `lint_ignore` marks on screen for longer than `empty_max` seconds

Opt out for one object (brand marks, deliberate overlays): `mob.lint_ignore = True`.
SyncedScene calls this after every play/wait when `lint = True` (the default).
"""
import colorsys  # noqa: F401  (kept for callers that extend the colour checks)

import numpy as np
from manim import MarkupText, MathTex, Tex, Text, config, DecimalNumber

try:  # Typst mobjects exist from Manim 0.21 (optional dependency)
    from manim import MathTypst, Typst
    TEXT_TYPES = (Text, MarkupText, MathTex, Tex, DecimalNumber, Typst, MathTypst)
except ImportError:  # pragma: no cover
    TEXT_TYPES = (Text, MarkupText, MathTex, Tex, DecimalNumber)


def _hex(color):
    try:
        return color.to_hex()
    except AttributeError:
        return str(color)


def _lum(hex_color):
    h = hex_color.lstrip("#")[:6]
    r, g, b = (int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))
    f = lambda c: c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4  # noqa: E731
    return 0.2126 * f(r) + 0.7152 * f(g) + 0.0722 * f(b)


def _ratio(a, b):
    hi, lo = sorted((_lum(a), _lum(b)), reverse=True)
    return (hi + 0.05) / (lo + 0.05)


def _blend(fg_hex, bg_hex, alpha):
    f = [int(fg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg_hex.lstrip("#")[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(alpha * x + (1 - alpha) * y):02X}" for x, y in zip(f, b))


def _walk(mobjects):
    """Yield (mob, is_text) for top-most objects: text objects are not descended into."""
    for m in mobjects:
        if isinstance(m, TEXT_TYPES):
            yield m, True
        else:
            yield m, False
            yield from _walk(m.submobjects)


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


def lint_scene(scene, bounds=None, max_active=6, min_size=None, check_contrast=True):
    """Return a list of issues for the scene's current state. bounds = (x0, x1, y0, y1) safe area."""
    w, h = config.frame_width, config.frame_height
    if min_size is None:
        min_size = 42 if w < h else 18
    if bounds is None:
        bounds = (-w * 0.45, w * 0.45, -h * 0.45, h * 0.45)  # SMPTE/EBU title-safe 90 %
    x0, x1, y0, y1 = bounds
    t = round(scene.time, 3)
    issues, texts, shapes = [], [], []

    for m, is_text in _walk(scene.mobjects):
        if getattr(m, "lint_ignore", False):
            continue
        if is_text:
            texts.append(m)
        elif m.has_points() and m.get_fill_opacity() > 0.5:
            shapes.append(m)

    bg = _hex(getattr(scene.camera, "background_color", config.background_color))
    for m in texts:
        label = getattr(m, "source_text", None) or getattr(m, "text", None) or type(m).__name__
        if len(m.family_members_with_points()) == 0 or m.width == 0:
            issues.append({"kind": "empty", "time": t, "detail": f"{label!r} has no glyphs", "_id": id(m)})
            continue
        fs = getattr(m, "font_size", None)
        if isinstance(fs, (int, float)) and fs < min_size:
            issues.append({"kind": "too_small", "time": t, "detail": f"{label!r} font_size {fs:.0f} < {min_size}", "_id": id(m)})
        l, r, b, tp = _box(m)
        if l < x0 - 1e-3 or r > x1 + 1e-3 or b < y0 - 1e-3 or tp > y1 + 1e-3:
            issues.append({"kind": "outside", "time": t, "_id": id(m),
                           "detail": f"{label!r} box x[{l:.2f},{r:.2f}] y[{b:.2f},{tp:.2f}] leaves safe x[{x0:.2f},{x1:.2f}] y[{y0:.2f},{y1:.2f}]"})
        if check_contrast:
            fg, alpha = _fill(m)
            if fg:
                cx, cy = (l + r) / 2, (b + tp) / 2
                back = bg
                for s in shapes:  # last filled shape behind the text centre wins
                    sl, sr, sb, st = _box(s)
                    if sl <= cx <= sr and sb <= cy <= st and s is not m:
                        back = _hex(s.get_fill_color())
                eff = _blend(fg, back, alpha) if alpha < 1 else fg
                large = (isinstance(fs, (int, float)) and fs >= 36)
                need = 3.0 if large else 4.5
                ratio = _ratio(eff, back)
                if ratio < need:
                    issues.append({"kind": "contrast", "time": t, "_id": id(m),
                                   "detail": f"{label!r} {eff} on {back} = {ratio:.2f}:1 < {need}:1"})

    for i in range(len(texts)):
        for j in range(i + 1, len(texts)):
            a, b = texts[i], texts[j]
            al, ar_, ab, at = _box(a)
            bl, br, bb, bt = _box(b)
            ix = max(0.0, min(ar_, br) - max(al, bl))
            iy = max(0.0, min(at, bt) - max(ab, bb))
            smaller = min((ar_ - al) * (at - ab), (br - bl) * (bt - bb))
            if smaller > 0 and ix * iy > 0.05 * smaller:
                la = getattr(a, "source_text", None) or getattr(a, "text", None) or type(a).__name__
                lb = getattr(b, "source_text", None) or getattr(b, "text", None) or type(b).__name__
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
