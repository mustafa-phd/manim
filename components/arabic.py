"""Canonical Arabic text rendering & Noto Kufi Arabic font resolution.

Hosts both:
  1. Headless-safe PIL/fontconfig Noto Kufi Arabic font resolvers
     (`resolve_kufi_font_path`, `load_kufi_pil_font`) — importing this module
     does NOT eagerly import `manim` or `numpy`.
  2. Manim Arabic helpers (`ar`, `WriteRTL`, `write_rtl`, `PopIn`, `pop_in`,
     `shift_glyph_subpath`, `_lines`) loaded on demand when first accessed.

Re-exported at root by `arabic_text.py` for 100% backward compatibility.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import unicodedata
from contextlib import contextmanager
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from components.tokens import AR_FONT, C, FONT, MIN_FONT_SIZE

DEFAULT_FONT_MATCH_TIMEOUT = 15
_KUFI_WEIGHT_FILES = {
    "Thin": "NotoKufiArabic-Thin.ttf",
    "ExtraLight": "NotoKufiArabic-ExtraLight.ttf",
    "Light": "NotoKufiArabic-Light.ttf",
    "Regular": "NotoKufiArabic-Regular.ttf",
    "Medium": "NotoKufiArabic-Medium.ttf",
    "SemiBold": "NotoKufiArabic-SemiBold.ttf",
    "Bold": "NotoKufiArabic-Bold.ttf",
    "ExtraBold": "NotoKufiArabic-ExtraBold.ttf",
    "Black": "NotoKufiArabic-Black.ttf",
}


@lru_cache(maxsize=32)
def resolve_kufi_font_path(weight: str = "Bold") -> str:
    """Resolve an installed Noto Kufi Arabic .ttf file path (never falls back to other fonts)."""
    fname = _KUFI_WEIGHT_FILES.get(weight, f"NotoKufiArabic-{weight}.ttf")
    candidates = [
        Path("/usr/share/fonts/truetype/noto") / fname,
        Path("/usr/share/fonts/opentype/noto") / fname,
        Path("/usr/local/share/fonts") / fname,
        Path.home() / ".local" / "share" / "fonts" / fname,
    ]
    for p in candidates:
        if p.is_file():
            return str(p)
    if shutil.which("fc-match"):
        query = f"{AR_FONT}:style={weight}" if weight else AR_FONT
        res = subprocess.run(
            ["fc-match", "-f", "%{file}\n%{family}", query],
            capture_output=True,
            text=True,
            check=False,
            timeout=DEFAULT_FONT_MATCH_TIMEOUT,
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if len(lines) >= 2 and AR_FONT.lower() in lines[1].lower() and Path(lines[0]).is_file():
            return lines[0]
    raise FileNotFoundError(
        f"Noto Kufi Arabic font file ({fname}) not found in system font directories or fontconfig."
    )


@lru_cache(maxsize=128)
def load_kufi_pil_font(size: int, weight: str = "Bold"):
    """Load a PIL ImageFont strictly from Noto Kufi Arabic (no fallback to DejaVu/default)."""
    from PIL import ImageFont

    return ImageFont.truetype(resolve_kufi_font_path(weight=weight), size)


_LATIN = re.compile(r"[A-Za-z0-9]")
_DIACRITICS = re.compile("[ً-ْٰۖ-ۜ۟-۪ۤۧۨ-ۭ]")
_HAMZA_GAP_EM, _DOT_GAP_EM, _DOT_ANOMALY_EM = 0.025, 0.045, 0.09
_KAF_HAMZA_DX_EM, _KAF_HAMZA_DY_EM = 0.030, -0.090


def _subpath_boxes(glyph):
    return [(s[:, 0].min(), s[:, 0].max(), s[:, 1].min(), s[:, 1].max())
            for s in glyph.get_subpaths()]


def _nest_marks(mob, size):
    """Nest hamza/madda + anomalous dots toward the letter body."""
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
                    moves[si] = (gap - _HAMZA_GAP_EM) * em
                    if side == "above":
                        moves[si] = -moves[si]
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
                pts[start:start + len(sub), 1] += moves[si]
                nested[(gi, si)] = (0.0, moves[si])
            start += len(sub)
        glyph.set_points(pts)
    mob._nested = nested
    return mob


def _legacy_glyph_map(original, stripped, size, color, kw):
    """Glyph indices of the diacritic-bearing render -> stripped render."""
    from manim import BOLD, MarkupText

    ref = MarkupText(escape(original), font=AR_FONT, weight=BOLD,
                     font_size=size, color=color, **kw)

    def key(glyph):
        boxes = _subpath_boxes(glyph)
        return (len(boxes), max(b[1] for b in boxes) - min(b[0] for b in boxes),
                max(b[3] for b in boxes) - min(b[2] for b in boxes))

    ref_keys, mapping, cursor = [key(g) for g in ref.submobjects], {}, 0
    for gi, glyph in enumerate(stripped.submobjects):
        want = key(glyph)
        while cursor < len(ref_keys):
            ref_key = ref_keys[cursor]
            cursor += 1
            if ref_key[0] == want[0] and all(
                    abs(a - b) < 1e-3 for a, b in zip(ref_key[1:], want[1:])):
                mapping[cursor - 1] = gi
                break
    return mapping


def _nest_ba_dot(mob, size):
    """Geometrically centre any single small dot below a narrow baa tooth."""
    em = size / 72.0
    for glyph in mob.submobjects:
        subs = glyph.get_subpaths()
        if len(subs) < 2:
            continue
        boxes = _subpath_boxes(glyph)
        main = max(range(len(boxes)),
                   key=lambda i: (boxes[i][1] - boxes[i][0]) * (boxes[i][3] - boxes[i][2]))
        mx0, mx1, my0, _my1 = boxes[main]
        if mx1 - mx0 > 0.35 * em:
            continue
        below = [i for i, b in enumerate(boxes)
                 if i != main and b[3] < my0
                 and (b[1] - b[0]) < 0.25 * em and (b[3] - b[2]) < 0.25 * em]
        if len(below) != 1:
            continue
        i = below[0]
        dx = (mx0 + mx1) / 2 - (boxes[i][0] + boxes[i][1]) / 2
        if dx > -0.03 * em:
            continue
        pts = glyph.points.copy()
        start = sum(len(s) for s in subs[:i])
        pts[start:start + len(subs[i]), 0] += dx
        glyph.set_points(pts)
    return mob


def _nest_kaf_hamza(mob, size):
    """Nest final/isolated kaf (ك) inner hamza cleanly into the bowl."""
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
        pts[start:start + len(subs[si]), 0] += dx
        pts[start:start + len(subs[si]), 1] += dy
        glyph.set_points(pts)
        prev_dx, prev_dy = nested.get((gi, si), (0.0, 0.0))
        nested[(gi, si)] = (prev_dx + dx, prev_dy + dy)
    mob._nested = nested
    return mob


def ar(text, size=MIN_FONT_SIZE, color=C.TEXT, allow_latin=False, keep_diacritics=False, **kw):
    """Arabic label, bold Noto Kufi Arabic, via MarkupText (enforces >= 38pt mobile floor)."""
    from manim import BOLD, MarkupText

    effective_size = max(float(size), float(MIN_FONT_SIZE))
    text = unicodedata.normalize("NFC", text)
    text = text.replace("...", "…").replace("?", "؟").replace("%", "٪")
    if not allow_latin and _LATIN.search(text):
        raise ValueError(f"Latin letters/digits in Arabic text {text!r}: use a separate mobject")
    requested_font = kw.pop("font", None)
    if requested_font is not None and requested_font != AR_FONT:
        raise ValueError(
            f"Only {AR_FONT!r} is permitted across the pipeline; got font={requested_font!r}"
        )
    shown = text if keep_diacritics else _DIACRITICS.sub("", text)
    mob = MarkupText(escape(shown), font=AR_FONT, weight=BOLD, font_size=effective_size, color=color, **kw)
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")
    if shown != text:
        mob._legacy_glyph_map = _legacy_glyph_map(text, mob, effective_size, color, kw)
    _nest_marks(mob, effective_size)
    _nest_ba_dot(mob, effective_size)
    _nest_kaf_hamza(mob, effective_size)
    mob.source_text = text
    mob._base_font_size = effective_size
    mob._effective_font_size = effective_size
    mob._orig_height = float(mob.height)
    mob._orig_width = float(mob.width)
    return mob


def _lines(mob):
    """Glyphs grouped by line, top to bottom, each line left-to-right."""
    subs = list(mob.submobjects)
    if not subs:
        return []
    tol = max(max((s.height for s in subs if s.height > 0), default=0.1) * 0.5, 0.05)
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


_ACTIVE_WORD_TIMESTAMPS: list[dict] | None = None
_ACTIVE_WORD_CLOCK_FN = None
_AR_NORM_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_AR_NORM_PUNCT_RE = re.compile(r"[^\u0621-\u064AA-Za-z0-9]+")


def _norm_ar_match_token(token: str) -> str:
    t = _AR_NORM_DIACRITICS_RE.sub("", str(token or ""))
    t = (
        t.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
        .replace("ى", "ي").replace("ة", "ه").replace("گ", "ك")
    )
    return _AR_NORM_PUNCT_RE.sub("", t).strip().lower()


def set_active_word_timestamps(words, clock_fn=None):
    """Set the active ASR/forced-alignment word timestamps consumed by `WriteRTL` / `write_rtl`."""
    global _ACTIVE_WORD_TIMESTAMPS, _ACTIVE_WORD_CLOCK_FN
    if words is None:
        _ACTIVE_WORD_TIMESTAMPS = None
        _ACTIVE_WORD_CLOCK_FN = None
        return None
    normalized = []
    for entry in words:
        if isinstance(entry, dict) and "start" in entry:
            w_text = str(entry.get("word") or entry.get("text") or "").strip()
            s = float(entry["start"])
            e = float(entry.get("end", s + 0.25))
            normalized.append({
                "word": w_text,
                "norm": _norm_ar_match_token(w_text),
                "start": s,
                "end": max(s, e),
            })
    _ACTIVE_WORD_TIMESTAMPS = normalized if normalized else None
    _ACTIVE_WORD_CLOCK_FN = clock_fn
    return _ACTIVE_WORD_TIMESTAMPS


def get_active_word_timestamps():
    """Return the currently active word-timestamp list (or None if inactive)."""
    return list(_ACTIVE_WORD_TIMESTAMPS) if _ACTIVE_WORD_TIMESTAMPS else None


@contextmanager
def active_word_timestamps(words, clock_fn=None):
    """Context manager scoping active word timestamps for `WriteRTL` / `write_rtl`."""
    prev_words = _ACTIVE_WORD_TIMESTAMPS
    prev_clock = _ACTIVE_WORD_CLOCK_FN
    set_active_word_timestamps(words, clock_fn=clock_fn)
    try:
        yield get_active_word_timestamps()
    finally:
        set_active_word_timestamps(prev_words, clock_fn=prev_clock)


def resolve_word_timestamps_for_text(
    text: str | None,
    words=None,
    *,
    start_time: float | None = None,
    window_sec: float = 12.0,
) -> list[dict] | None:
    """Match an Arabic phrase's tokens against active word timestamps to return
    ordered `[{"word", "start", "end"}, ...]` for `WriteRTL` synchronization."""
    if not text:
        return None
    pool = words if words is not None else _ACTIVE_WORD_TIMESTAMPS
    if not pool:
        return None
    tokens = [_norm_ar_match_token(tok) for tok in str(text).split()]
    tokens = [t for t in tokens if t]
    if not tokens:
        return None

    # Filter to candidate window around current scene time if available
    if start_time is None and callable(_ACTIVE_WORD_CLOCK_FN):
        try:
            start_time = float(_ACTIVE_WORD_CLOCK_FN())
        except Exception:
            start_time = None

    candidates = []
    for entry in pool:
        if not isinstance(entry, dict) or "start" not in entry:
            continue
        s = float(entry["start"])
        if start_time is not None and (s < start_time - 1.5 or s > start_time + float(window_sec)):
            continue
        candidates.append({
            "word": str(entry.get("word") or entry.get("text") or ""),
            "norm": entry.get("norm") or _norm_ar_match_token(entry.get("word") or entry.get("text") or ""),
            "start": s,
            "end": max(s, float(entry.get("end", s + 0.25))),
        })
    if not candidates:
        # Fallback to full pool if narrow time window missed
        candidates = [
            {
                "word": str(e.get("word") or e.get("text") or ""),
                "norm": e.get("norm") or _norm_ar_match_token(e.get("word") or e.get("text") or ""),
                "start": float(e["start"]),
                "end": max(float(e["start"]), float(e.get("end", float(e["start"]) + 0.25))),
            }
            for e in pool
            if isinstance(e, dict) and "start" in e
        ]
    if not candidates:
        return None

    # Contiguous/subsequence greedy match in chronological order
    matched: list[dict] = []
    cursor = 0
    for tok in tokens:
        found_idx = None
        for idx in range(cursor, len(candidates)):
            cn = candidates[idx]["norm"]
            if cn == tok or (len(tok) >= 3 and (tok in cn or cn in tok)):
                found_idx = idx
                break
        if found_idx is not None:
            matched.append(candidates[found_idx])
            cursor = found_idx + 1
    if len(matched) >= max(1, (len(tokens) + 1) // 2):
        return matched
    return None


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
    cuts = sorted(idx for _score, idx in gaps[:num_words - 1])
    groups = []
    prev = 0
    for c in cuts:
        groups.append(ordered[prev:c])
        prev = c
    groups.append(ordered[prev:])
    return groups


_ANIMATION_CLASSES_CACHE: dict[str, type] = {}


def _get_animation_classes():
    """Lazily define `WriteRTL` and `PopIn` subclasses of `manim.Animation`."""
    if _ANIMATION_CLASSES_CACHE:
        return _ANIMATION_CLASSES_CACHE["WriteRTL"], _ANIMATION_CLASSES_CACHE["PopIn"]

    from manim import Animation, ImageMobject, VMobject

    class WriteRTL(Animation):
        """Gradual RTL reveal at FULL brightness (no black/dim phase)."""

        def __init__(self, mob, word_timestamps=None, total_duration=None, **kw):
            self._src = mob
            lines = _lines(mob)
            self._ordered = ([g for line in lines for g in reversed(line)]
                             if lines else list(reversed(mob.submobjects)))
            self._orig = [(g.get_fill_opacity(), g.get_stroke_opacity()) for g in self._ordered]
            dur = total_duration if total_duration is not None else kw.get("run_time")
            effective_ts = word_timestamps
            if effective_ts is None and _ACTIVE_WORD_TIMESTAMPS:
                effective_ts = resolve_word_timestamps_for_text(
                    getattr(mob, "source_text", None) or getattr(mob, "text", None),
                )
            self._word_windows = _normalize_word_timestamps(effective_ts, total_duration=dur)
            if self._word_windows:
                self._word_groups = _partition_glyphs_into_words(
                    self._ordered,
                    len(self._word_windows),
                    source_text=getattr(mob, "source_text", None),
                )
            else:
                self._word_groups = None
            self._last_visible = None
            super().__init__(mob, **kw)

        def _set_visible(self, count):
            n = len(self._ordered)
            target = max(0, min(n, int(count)))
            prev = self._last_visible
            if prev is None:
                for i, glyph in enumerate(self._ordered):
                    fill, stroke = self._orig[i] if i < target else (0, 0)
                    glyph.set_fill(opacity=fill).set_stroke(opacity=stroke)
                self._last_visible = target
                return
            if target == prev:
                return
            if target > prev:
                for i in range(prev, target):
                    fill, stroke = self._orig[i]
                    self._ordered[i].set_fill(opacity=fill).set_stroke(opacity=stroke)
            else:
                for i in range(target, prev):
                    self._ordered[i].set_fill(opacity=0).set_stroke(opacity=0)
            self._last_visible = target

        def begin(self):
            self._last_visible = None
            super().begin()
            self._set_visible(0)

        def interpolate_mobject(self, alpha):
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
            self._set_visible(min(n, int(alpha * n) + 1))

        def finish(self):
            self._set_visible(len(self._ordered))
            super().finish()

        def clean_up_from_scene(self, scene):
            self._set_visible(len(self._ordered))
            super().clean_up_from_scene(scene)
            if self._src not in scene.mobjects:
                scene.add(self._src)

    class PopIn(Animation):
        """Appear at full opacity (never FadeIn for words)."""

        def __init__(self, mob, shift=None, scale=None, **kw):
            self._shift, self._scale, self._prev, self._shown = shift, scale, 0.0, False
            self._leaves = [m for m in mob.get_family() if not m.submobjects]
            self._orig = [("img", leaf.stroke_opacity) if isinstance(leaf, ImageMobject)
                          else ("vm", leaf.get_fill_opacity(), leaf.get_stroke_opacity())
                          if isinstance(leaf, VMobject) else ("other",)
                          for leaf in self._leaves]
            super().__init__(mob, **kw)

        def _set_shown(self, shown):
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

        def interpolate_mobject(self, alpha):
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

    _ANIMATION_CLASSES_CACHE["WriteRTL"] = WriteRTL
    _ANIMATION_CLASSES_CACHE["PopIn"] = PopIn
    return WriteRTL, PopIn


def write_rtl(mob, word_timestamps=None, total_duration=None, **kw):
    WriteRTL, _ = _get_animation_classes()
    effective_ts = word_timestamps
    if effective_ts is None and _ACTIVE_WORD_TIMESTAMPS:
        effective_ts = resolve_word_timestamps_for_text(
            getattr(mob, "source_text", None) or getattr(mob, "text", None),
        )
    return WriteRTL(mob, word_timestamps=effective_ts, total_duration=total_duration, **kw)


def pop_in(mob, shift=None, scale=None, **kw):
    _, PopIn = _get_animation_classes()
    return PopIn(mob, shift=shift, scale=scale, **kw)


def shift_glyph_subpath(mob, glyph_index, sub_index, dx, dy):
    """Legacy per-shot patch, compatibility only."""
    layers = [mob] if hasattr(mob, "source_text") else [
        s for s in mob.submobjects if hasattr(s, "source_text")]
    if not layers:
        raise ValueError("shift_glyph_subpath: no text layer found")
    for layer in layers:
        index = getattr(layer, "_legacy_glyph_map", {}).get(glyph_index, glyph_index)
        done_dx, done_dy = getattr(layer, "_nested", {}).get((index, sub_index), (0.0, 0.0))
        glyph, subs = layer.submobjects[index], layer.submobjects[index].get_subpaths()
        pts, start = glyph.points.copy(), sum(len(s) for s in subs[:sub_index])
        pts[start:start + len(subs[sub_index]), 0] += dx - done_dx
        pts[start:start + len(subs[sub_index]), 1] += dy - done_dy
        glyph.set_points(pts)
    return mob


def __getattr__(name: str):
    if name in ("WriteRTL", "PopIn"):
        WriteRTL, PopIn = _get_animation_classes()
        return WriteRTL if name == "WriteRTL" else PopIn
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    "AR_FONT",
    "DEFAULT_FONT_MATCH_TIMEOUT",
    "FONT",
    "MIN_FONT_SIZE",
    "PopIn",
    "WriteRTL",
    "_lines",
    "active_word_timestamps",
    "ar",
    "get_active_word_timestamps",
    "load_kufi_pil_font",
    "pop_in",
    "resolve_kufi_font_path",
    "resolve_word_timestamps_for_text",
    "set_active_word_timestamps",
    "shift_glyph_subpath",
    "write_rtl",
]
