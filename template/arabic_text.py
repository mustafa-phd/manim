"""Arabic RTL typography, BiDi isolation, WCAG 2.2 AA contrast helpers, and RTL-safe animations.

Provides:
  - ``ar()``: bold Noto Kufi Arabic via ``MarkupText`` (never ``Text()``, which silently renders
    zero glyphs on lam+alef ligatures), with NFC normalization, punctuation normalization,
    optional diacritic stripping, detached hamza/madda & anomalous dot nesting, initial/medial
    baa dot centering, and optional WCAG 2.2 AA contrast enforcement.
  - ``prepare_arabic_text()`` / ``isolate_bidi()`` / ``shape_arabic()``: pure-Python Arabic
    preparation, Unicode BiDi isolate wrapping (LRI U+2066 .. PDI U+2069, RLM U+200F), and
    optional shaping via ``arabic_reshaper`` + ``python-bidi`` when installed.
  - WCAG 2.2 AA contrast helpers: ``luminance()``, ``contrast_ratio()``, ``wcag_ok()``,
    ``best_text_color()``, ``ensure_contrast()``.
  - Clean full-opacity RTL-safe animations: ``RevealRTL`` / ``reveal_rtl()`` and ``PopIn`` / ``pop_in()``.
    (The legacy ``WriteRTL`` subclass of ``manim.Write`` has been removed because ``Write``'s
    stroke-then-dim-fill phase causes dimming and broken RTL stroke rendering.)
"""
from __future__ import annotations

import importlib.util
import re
import sys
import unicodedata
from pathlib import Path
from xml.sax.saxutils import escape

try:
    from manim import BOLD, WHITE, Animation, ImageMobject, MarkupText, VMobject

    _HAS_MANIM = True
except ImportError:  # pragma: no cover - allows pure-Python helper tests without Manim installed
    _HAS_MANIM = False
    BOLD = "BOLD"
    WHITE = "#FFFFFF"

    class Animation:  # type: ignore[no-redef]
        def __init__(self, mobject, **kw):
            self.mobject = mobject

    class VMobject:  # type: ignore[no-redef]
        pass

    class ImageMobject:  # type: ignore[no-redef]
        pass

    MarkupText = None  # type: ignore[assignment]


AR_FONT = "Noto Kufi Arabic"
RLM = "\u200F"
LRI = "\u2066"
PDI = "\u2069"

_LATIN = re.compile(r"[A-Za-z0-9]")
_LTR_RUN = re.compile(r"[A-Za-z0-9]+(?:[A-Za-z0-9._:/%+-]*[A-Za-z0-9%])?")
_DIACRITICS = re.compile("[ً-ْٰۖ-ۜ۟-۪ۤۧۨ-ۭ]")
_BIDI_CONTROLS = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_HAMZA_GAP_EM, _DOT_GAP_EM, _DOT_ANOMALY_EM = 0.025, 0.045, 0.09
_KAF_HAMZA_DX_EM, _KAF_HAMZA_DY_EM = 0.030, -0.090


# ---------- WCAG 2.2 AA contrast helpers (single source of truth in brand/theme.py; sRGB 0.04045) ---
def _load_canonical_theme():
    brand_theme = Path(__file__).resolve().parent / "brand" / "theme.py"
    for mod_name in ("theme", "brand.theme", "_template_brand_theme"):
        mod = sys.modules.get(mod_name)
        mod_file = getattr(mod, "__file__", None)
        if mod_file and Path(mod_file).resolve() == brand_theme:
            return mod
    brand_dir = brand_theme.parent.resolve()
    if any(Path(p).resolve() == brand_dir for p in sys.path if p):
        try:
            import theme as mod

            if getattr(mod, "__file__", None) and Path(mod.__file__).resolve() == brand_theme:
                return mod
        except ImportError:
            pass
    spec = importlib.util.spec_from_file_location("_template_brand_theme", brand_theme)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    sys.modules["_template_brand_theme"] = mod
    spec.loader.exec_module(mod)
    return mod


_THEME = _load_canonical_theme()
_lin = _THEME._lin
luminance = _THEME.luminance
contrast_ratio = _THEME.contrast_ratio
wcag_ok = _THEME.wcag_ok
best_text_color = _THEME.best_text_color
ensure_contrast = _THEME.ensure_contrast
DEFAULT_FONT_MATCH_TIMEOUT = _THEME.DEFAULT_FONT_MATCH_TIMEOUT
resolve_kufi_font_path = _THEME.resolve_kufi_font_path


def load_kufi_pil_font(size: int, weight: str = "Bold", **kw):
    """Load a PIL ImageFont strictly from Noto Kufi Arabic (zero fallback to other fonts)."""
    from PIL import ImageFont

    return ImageFont.truetype(resolve_kufi_font_path(weight=weight, **kw), size)


# ---------- Arabic text normalization, BiDi isolation, optional shaping ---------------------
def isolate_bidi(text: str) -> str:
    """Wrap embedded Latin/digit runs in Unicode LRI..PDI isolates and anchor RTL direction with RLM."""
    clean = _BIDI_CONTROLS.sub("", text)
    if not clean:
        return clean
    isolated = _LTR_RUN.sub(lambda m: f"{LRI}{m.group(0)}{PDI}", clean)
    return f"{RLM}{isolated}" if _LATIN.search(clean) else isolated


def shape_arabic(text: str) -> str:
    """Return visually shaped & bidi-reordered Arabic text if ``arabic_reshaper`` & ``python-bidi`` are installed.

    Note: Pango/MarkupText already performs full HarfBuzz Arabic shaping and BiDi natively, so
    ``ar()`` passes logical Unicode text directly to ``MarkupText``; ``shape_arabic()`` is provided
    for non-Pango renderers (e.g. Pillow/PIL overlays) when those optional packages are present.
    """
    try:
        import arabic_reshaper
        from bidi.algorithm import get_display

        return get_display(arabic_reshaper.reshape(text))
    except ImportError:
        return isolate_bidi(text)


def prepare_arabic_text(text: str, allow_latin: bool = False, keep_diacritics: bool = False) -> str:
    """Normalize Arabic text (NFC, Arabic punctuation, optional diacritic stripping, BiDi isolation)."""
    normalized = unicodedata.normalize("NFC", text)
    normalized = normalized.replace("...", "…").replace("?", "؟").replace("%", "٪")
    if not allow_latin and _LATIN.search(normalized):
        raise ValueError(f"Latin letters/digits in Arabic text {text!r}: use a separate mobject or allow_latin=True")
    shown = normalized if keep_diacritics else _DIACRITICS.sub("", normalized)
    if allow_latin and _LATIN.search(shown):
        shown = isolate_bidi(shown)
    return shown


# ---------- Noto Kufi Arabic subpath root fixes ---------------------------------------------
def _subpath_boxes(glyph):
    return [(s[:, 0].min(), s[:, 0].max(), s[:, 1].min(), s[:, 1].max()) for s in glyph.get_subpaths()]


def _nest_marks(mob, size: float):
    """Nest detached hamza/madda (0.025 em) and anomalous dot clusters (0.045 em) toward the letter body."""
    em, nested = size / 72.0, {}
    for gi, glyph in enumerate(mob.submobjects):
        boxes = _subpath_boxes(glyph)
        if len(boxes) < 2:
            continue
        areas = [(b[1] - b[0]) * (b[3] - b[2]) for b in boxes]
        body = boxes[max(range(len(boxes)), key=lambda i: areas[i])]
        moves, dots = {}, {"above": [], "below": []}
        for si, b in enumerate(boxes):
            if b is body:
                continue
            w, h = (b[1] - b[0]) / em, (b[3] - b[2]) / em
            if b[2] >= body[3]:
                side, gap = "above", (b[2] - body[3]) / em
            elif b[3] <= body[2]:
                side, gap = "below", (body[2] - b[3]) / em
            else:
                continue
            if 0.19 <= w <= 0.36 and 0.12 <= h <= 0.26:
                if gap > _HAMZA_GAP_EM:
                    dy = (gap - _HAMZA_GAP_EM) * em
                    moves[si] = -dy if side == "above" else dy
            elif w <= 0.15 and h <= 0.16:
                dots[side].append((si, gap))
        for side, cluster in dots.items():
            if cluster and min(g for _, g in cluster) > _DOT_ANOMALY_EM:
                dy = (min(g for _, g in cluster) - _DOT_GAP_EM) * em
                for si, _ in cluster:
                    moves[si] = -dy if side == "above" else dy
        if not moves:
            continue
        pts, start = glyph.points.copy(), 0
        for si, sub in enumerate(glyph.get_subpaths()):
            if si in moves:
                pts[start : start + len(sub), 1] += moves[si]
                nested[(gi, si)] = (0.0, moves[si])
            start += len(sub)
        glyph.set_points(pts)
    mob._nested = nested
    return mob


def _nest_ba_dot(mob, size: float):
    """Center the single dot below an initial/medial baa tooth when offset > 0.03 em to the right."""
    em = size / 72.0
    for glyph in mob.submobjects:
        subs = glyph.get_subpaths()
        if len(subs) < 2:
            continue
        boxes = _subpath_boxes(glyph)
        main = max(range(len(boxes)), key=lambda i: (boxes[i][1] - boxes[i][0]) * (boxes[i][3] - boxes[i][2]))
        mx0, mx1, my0, _my1 = boxes[main]
        if mx1 - mx0 > 0.35 * em:
            continue
        below = [
            i
            for i, b in enumerate(boxes)
            if i != main and b[3] < my0 and (b[1] - b[0]) < 0.25 * em and (b[3] - b[2]) < 0.25 * em
        ]
        if len(below) != 1:
            continue
        i = below[0]
        dx = (mx0 + mx1) / 2 - (boxes[i][0] + boxes[i][1]) / 2
        if dx > -0.03 * em:
            continue
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:i])
        pts[start : start + len(subs[i]), 0] += dx
        glyph.set_points(pts)
    return mob


def _nest_kaf_hamza(mob, size: float):
    """Nest final/isolated kaf (ك) inner hamza cleanly into the bowl without touching counters."""
    em = size / 72.0
    nested = getattr(mob, "_nested", {})
    for gi, glyph in enumerate(mob.submobjects):
        subs = glyph.get_subpaths()
        if len(subs) != 2:
            continue
        boxes = _subpath_boxes(glyph)
        areas = [(b[1] - b[0]) * (b[3] - b[2]) for b in boxes]
        bi = 0 if areas[0] >= areas[1] else 1
        si = 1 - bi
        body, sub = boxes[bi], boxes[si]
        bw, bh = (body[1] - body[0]) / em, (body[3] - body[2]) / em
        sw, sh = (sub[1] - sub[0]) / em, (sub[3] - sub[2]) / em
        if not (0.68 <= bw <= 0.90 and 0.72 <= bh <= 0.80):
            continue
        if not (0.18 <= sw <= 0.25 and 0.18 <= sh <= 0.25):
            continue
        if not (sub[2] >= body[2] and sub[3] <= body[3]):
            continue
        top_c = (body[3] - sub[3]) / em
        bot_c = (sub[2] - body[2]) / em
        if not (0.18 <= top_c <= 0.28 and 0.26 <= bot_c <= 0.36):
            continue
        rel_x = ((sub[0] + sub[1]) / 2 - (body[0] + body[1]) / 2) / em
        dx = (_KAF_HAMZA_DX_EM * em) if rel_x < -0.02 else 0.0
        dy = _KAF_HAMZA_DY_EM * em
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:si])
        pts[start : start + len(subs[si]), 0] += dx
        pts[start : start + len(subs[si]), 1] += dy
        glyph.set_points(pts)
        prev_dx, prev_dy = nested.get((gi, si), (0.0, 0.0))
        nested[(gi, si)] = (prev_dx + dx, prev_dy + dy)
    mob._nested = nested
    return mob


def ar(
    text: str,
    size: float = 36,
    color=WHITE,
    allow_latin: bool = False,
    keep_diacritics: bool = False,
    bg: str | None = None,
    **kw,
):
    """Build a bold Noto Kufi Arabic ``MarkupText`` mobject with root glyph/BiDi/contrast fixes."""
    if not _HAS_MANIM or MarkupText is None:
        raise RuntimeError("Manim is required to construct MarkupText mobjects via ar()")
    requested_font = kw.pop("font", None)
    if requested_font is not None and requested_font != AR_FONT:
        raise ValueError(
            f"Only {AR_FONT!r} is permitted across the pipeline; got font={requested_font!r}"
        )
    shown = prepare_arabic_text(text, allow_latin=allow_latin, keep_diacritics=keep_diacritics)
    if bg is not None:
        color = ensure_contrast(str(color), bg, large=(size >= 36))
    mob = MarkupText(escape(shown), font=AR_FONT, weight=BOLD, font_size=size, color=color, **kw)
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")
    _nest_marks(mob, size)
    _nest_ba_dot(mob, size)
    _nest_kaf_hamza(mob, size)
    mob.source_text = text
    mob._orig_height = mob.height
    mob._orig_width = mob.width
    return mob


# ---------- Clean full-opacity RTL-safe animations (replaces buggy WriteRTL) ----------------
def _lines(mob):
    """Group a text mobject's glyph submobjects by line, top to bottom (each line visual L-to-R)."""
    subs = list(mob.submobjects)
    if not subs:
        return []
    h = max((s.height for s in subs if s.height > 0), default=0.1)
    tol = max(h * 0.5, 0.05)
    lines = []
    for s in subs:
        y = s.get_center()[1]
        for line in lines:
            if abs(line[0] - y) <= tol:
                line[1].append(s)
                break
        else:
            lines.append([y, [s]])
    lines.sort(key=lambda ly: -ly[0])
    return [line[1] for line in lines]


def _normalize_word_timestamps(word_timestamps, total_duration=None):
    """Normalize optional per-word cue timestamps into [(a_start, a_end), ...] in [0.0, 1.0]."""
    if not word_timestamps:
        return None
    raw = []
    for entry in word_timestamps:
        if isinstance(entry, dict):
            s = float(entry["start"])
            e = float(entry.get("end", s))
        elif isinstance(entry, (tuple, list)) and len(entry) >= 2:
            s, e = float(entry[0]), float(entry[1])
        else:
            s = float(entry)
            e = s
        raw.append((s, max(s, e)))
    if not raw:
        return None
    filled = []
    for idx, (s, e) in enumerate(raw):
        if e <= s:
            if idx + 1 < len(raw) and raw[idx + 1][0] > s:
                e = raw[idx + 1][0]
            else:
                e = s + 0.25
        filled.append((s, e))
    t_min = min(s for s, _ in filled)
    t_max = max(e for _, e in filled)
    span = float(total_duration) if (total_duration is not None and total_duration > 0) else (t_max - t_min)
    if span <= 1e-6:
        step = 1.0 / len(filled)
        return [(i * step, (i + 1) * step) for i in range(len(filled))]
    origin = 0.0 if (total_duration is not None and t_min >= 0.0 and t_max <= total_duration + 1e-6) else t_min
    windows = []
    for s, e in filled:
        a0 = max(0.0, min(1.0, (s - origin) / span))
        a1 = max(a0, min(1.0, (e - origin) / span))
        windows.append((a0, a1))
    return windows


def _partition_glyphs_into_words(ordered, num_words, source_text=None):
    """Partition RTL-ordered glyphs into `num_words` contiguous slices."""
    n = len(ordered)
    if n == 0 or num_words <= 1:
        return [ordered] if n else []
    num_words = min(num_words, n)

    if source_text:
        words = [w for w in str(source_text).split() if w]
        if len(words) == num_words:
            weights = [max(1, len(w)) for w in words]
            total_w = float(sum(weights))
            groups = []
            start = 0
            acc = 0.0
            for idx, wt in enumerate(weights):
                acc += wt
                if idx == num_words - 1:
                    end = n
                else:
                    end = max(start + 1, min(n - (num_words - 1 - idx), round(n * acc / total_w)))
                groups.append(ordered[start:end])
                start = end
            return groups

    gaps = []
    for i in range(n - 1):
        g_cur, g_nxt = ordered[i], ordered[i + 1]
        dy = abs(g_cur.get_center()[1] - g_nxt.get_center()[1])
        dx = g_cur.get_left()[0] - g_nxt.get_right()[0]
        score = (10.0 + dy) if dy > 0.25 else dx
        gaps.append((score, i + 1))
    gaps.sort(key=lambda pair: -pair[0])
    cuts = sorted(idx for _score, idx in gaps[: num_words - 1])
    groups = []
    prev = 0
    for c in cuts:
        groups.append(ordered[prev:c])
        prev = c
    groups.append(ordered[prev:])
    return groups


class RevealRTL(Animation):
    """Full-opacity right-to-left glyph reveal (lines top-to-bottom, glyphs right-to-left).

    Replaces the buggy ``WriteRTL(Write)`` animation: never renders a dim grey fill or broken
    stroke outline on Arabic ligatures. Every glyph appears immediately at its final opacity.
    Optional ``word_timestamps`` locks per-word reveals to forced-alignment cues.
    """

    def __init__(self, mob, word_timestamps=None, total_duration=None, **kw):
        self._src = mob
        lines = _lines(mob)
        self._ordered = [g for line in lines for g in reversed(line)] if lines else list(reversed(mob.submobjects))
        self._orig = [(g.get_fill_opacity(), g.get_stroke_opacity()) for g in self._ordered]
        dur = total_duration if total_duration is not None else kw.get("run_time")
        self._word_windows = _normalize_word_timestamps(word_timestamps, total_duration=dur)
        if self._word_windows:
            self._word_groups = _partition_glyphs_into_words(
                self._ordered,
                len(self._word_windows),
                source_text=getattr(mob, "source_text", None),
            )
        else:
            self._word_groups = None
        super().__init__(mob, **kw)

    def _set_visible(self, count: int):
        for i, glyph in enumerate(self._ordered):
            fill, stroke = self._orig[i] if i < count else (0, 0)
            glyph.set_fill(opacity=fill).set_stroke(opacity=stroke)

    def begin(self):
        super().begin()
        self._set_visible(0)

    def interpolate_mobject(self, alpha: float):
        n = len(self._ordered)
        if alpha >= 1:
            self._set_visible(n)
            return
        if self._word_windows and self._word_groups:
            visible = 0
            for grp, (a0, a1) in zip(self._word_groups, self._word_windows):
                gn = len(grp)
                if alpha >= a1:
                    visible += gn
                elif alpha >= a0:
                    span = max(a1 - a0, 1e-6)
                    frac = (alpha - a0) / span
                    visible += min(gn, int(frac * gn) + 1)
                else:
                    break
            self._set_visible(min(n, visible))
            return
        self._set_visible(min(n, int(alpha * n) + 1) if alpha > 0 else 0)

    def finish(self):
        self._set_visible(len(self._ordered))
        super().finish()

    def clean_up_from_scene(self, scene):
        self._set_visible(len(self._ordered))
        super().clean_up_from_scene(scene)
        if self._src not in scene.mobjects:
            scene.add(self._src)


def reveal_rtl(mob, word_timestamps=None, total_duration=None, **kw) -> RevealRTL:
    """Clean RTL-safe full-opacity reveal: ``self.play(reveal_rtl(label, run_time=0.8))``."""
    return RevealRTL(mob, word_timestamps=word_timestamps, total_duration=total_duration, **kw)


class PopIn(Animation):
    """Appear at full final opacity (no dimming/fading phase), optionally rising or scaling into place."""

    def __init__(self, mob, shift=None, scale=None, **kw):
        self._shift, self._scale, self._prev, self._shown = shift, scale, 0.0, False
        self._leaves = [m for m in mob.get_family() if not m.submobjects]
        self._orig = [
            ("img", leaf.stroke_opacity)
            if isinstance(leaf, ImageMobject)
            else ("vm", leaf.get_fill_opacity(), leaf.get_stroke_opacity())
            if isinstance(leaf, VMobject)
            else ("other",)
            for leaf in self._leaves
        ]
        super().__init__(mob, **kw)

    def _set_shown(self, shown: bool):
        self._shown = shown
        for leaf, orig in zip(self._leaves, self._orig):
            if orig[0] == "img":
                leaf.set_opacity(orig[1] if shown else 0)
            elif orig[0] == "vm":
                leaf.set_fill(opacity=orig[1] if shown else 0)
                leaf.set_stroke(opacity=orig[2] if shown else 0)

    def begin(self):
        super().begin()
        self._set_shown(False)
        if self._shift is not None:
            self.mobject.shift(-self._shift)
        if self._scale is not None:
            self.mobject.scale(self._scale)

    def interpolate_mobject(self, alpha: float):
        if alpha > 0 and not self._shown:
            self._set_shown(True)
        delta = alpha - self._prev
        if self._shift is not None and delta:
            self.mobject.shift(self._shift * delta)
        if self._scale is not None and delta:
            before = self._scale + (1 - self._scale) * self._prev
            after = self._scale + (1 - self._scale) * alpha
            self.mobject.scale(after / before)
        self._prev = alpha

    def finish(self):
        self.interpolate_mobject(1.0)
        if not self._shown:
            self._set_shown(True)
        super().finish()

    def clean_up_from_scene(self, scene):
        if not self._shown:
            self._set_shown(True)
        super().clean_up_from_scene(scene)
        if self.mobject not in scene.mobjects:
            scene.add(self.mobject)


def pop_in(mob, shift=None, scale=None, **kw) -> PopIn:
    """Full-opacity entrance animation: ``self.play(pop_in(card, shift=UP * 0.2, run_time=0.4))``."""
    return PopIn(mob, shift=shift, scale=scale, **kw)
