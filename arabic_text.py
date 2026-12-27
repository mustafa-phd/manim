"""Arabic helpers for Manim Community >= 0.21:  from arabic_text import ar, write_rtl

Root fix helium14-R (2026-12-27), measured at font_size 72 (1 em = 1 unit):
MarkupText/Pango is faithful; the gaps are Noto Kufi Arabic's own design —
hamza of إ 0.076 em below the alif foot, أ 0.064 above, ؤ 0.058, final ئ
0.080, madda of آ 0.062; optional vocalisation sits another 0.04-0.09 em
clear (GPOS), reading as a stray floating mark at hero sizes; dots of
ب/ي/ج/ش sit 0.106-0.107 em out vs 0.001-0.086 for every other dotted
letter. So ar() fixes all three classes for every string it builds:
  1. optional diacritics stripped (hamza letters أ إ ؤ ئ آ never stripped;
     keep_diacritics=True only for quoted vocalised text, own audit);
  2. detached hamza/madda subpaths nest to 0.025 em clearance;
  3. dot clusters with anomalous gap (> 0.09 em) nest to 0.045 em —
     natural dots and counters/inner kaf hamza are never touched.
"""
import re
import shutil
import subprocess
import unicodedata
from functools import lru_cache
from pathlib import Path
from xml.sax.saxutils import escape

from manim import BOLD, WHITE, Animation, ImageMobject, MarkupText, VMobject

AR_FONT = "Noto Kufi Arabic"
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
def resolve_kufi_font_path(weight="Bold"):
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
            capture_output=True, text=True, check=False,
            timeout=DEFAULT_FONT_MATCH_TIMEOUT,
        )
        lines = [ln.strip() for ln in res.stdout.splitlines() if ln.strip()]
        if len(lines) >= 2 and AR_FONT.lower() in lines[1].lower() and Path(lines[0]).is_file():
            return lines[0]
    raise FileNotFoundError(
        f"Noto Kufi Arabic font file ({fname}) not found in system font directories or fontconfig."
    )


@lru_cache(maxsize=128)
def load_kufi_pil_font(size, weight="Bold"):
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
    """Nest hamza/madda + anomalous dots toward the letter body. Records
    moves on mob._nested {(glyph, sub): (dx, dy)} so legacy
    shift_glyph_subpath patches apply only the remainder."""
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
                continue  # counter or inner kaf hamza: inside the body
            if 0.19 <= w <= 0.36 and 0.12 <= h <= 0.26:  # hamza / madda
                if gap > _HAMZA_GAP_EM:
                    moves[si] = (gap - _HAMZA_GAP_EM) * em
                    if side == "above":
                        moves[si] = -moves[si]
            elif w <= 0.15 and h <= 0.16:
                dots[side].append((si, gap))
        for side, cluster in dots.items():
            if cluster and min(g for _, g in cluster) > _DOT_ANOMALY_EM:
                # one dy for the whole cluster: 3-dot letters keep spacing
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
    """Glyph indices of the diacritic-bearing render -> stripped render,
    so legacy patches that counted glyphs with shadda/tanween present
    still hit the same letter (marks are zero-advance: match by size)."""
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
    """STANDARDS.md §2 (helium14-F1): Noto Kufi Arabic places the single
    dot of an initial/medial baa tooth (width < 0.35 em) 0.056 em right
    of the tooth centre, so words like بلا/بيان/بالدولار read with a
    stray trailing dot. Geometrically centre any single small dot below
    a narrow tooth when its centre sits > 0.03 em right of the tooth."""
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
    """Root fix for Noto Kufi Arabic final/isolated kaf (ك): the inner
    hamza sits high in the bowl (top clearance 0.231 em, bottom 0.310 em
    at font_size=72; on connected final ـك its centre also sits -0.063 em
    left of the body centre). Detect exclusively final/isolated kaf
    (2 subpaths, tall wide bowl + inner hamza-sized subpath) so counters
    of ص/ض/ط/ظ/ف/ق/م/ه/و are never touched, and nest it cleanly into the
    bowl. Records moves on mob._nested for backwards compatibility."""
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


def ar(text, size=36, color=WHITE, allow_latin=False, keep_diacritics=False, **kw):
    """Arabic label, bold Noto Kufi Arabic, via MarkupText: Text() renders
    EMPTY on lam+alef (لا، الله). Latin/digits need a separate mobject
    (allow_latin=True only for short inline terms; BiDi can reorder).
    Diacritics stripped + hamza/dots nested + initial-baa dot centred +
    kaf inner hamza nested automatically."""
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
    mob = MarkupText(escape(shown), font=AR_FONT, weight=BOLD, font_size=size, color=color, **kw)
    if len(mob) == 0 or mob.width == 0:
        raise ValueError(f"Arabic text rendered empty: {text!r}")
    if shown != text:
        mob._legacy_glyph_map = _legacy_glyph_map(text, mob, size, color, kw)
    _nest_marks(mob, size)
    _nest_ba_dot(mob, size)
    _nest_kaf_hamza(mob, size)
    mob.source_text = text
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

def _normalize_word_timestamps(word_timestamps, total_duration=None):
    """Normalize optional per-word cue timestamps into [(a_start, a_end), ...] in [0.0, 1.0].

    Accepts:
      - list of floats (word start times in seconds)
      - list of (start, end) 2-tuples
      - list of dicts with 'start' and optional 'end' keys
    """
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
    # Fill zero-length end times from next word's start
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

    # Prefer proportional partitioning by word non-space character counts when source_text matches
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

    # Otherwise split at the largest (num_words - 1) inter-glyph horizontal gaps in RTL order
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


class WriteRTL(Animation):
    """Gradual RTL reveal at FULL brightness (Mustafa 2026-12-19: no
    black/dim phase — Manim Write's border-then-grey-fill is banned).
    Each glyph pops in at final opacity; right-to-left, lines top-down.

    Optional `word_timestamps` locks per-word Arabic reveals to forced-alignment
    narration cue timestamps while preserving 100% backward compatibility with
    linear calls (`word_timestamps=None`).
    """

    def __init__(self, mob, word_timestamps=None, total_duration=None, **kw):
        self._src = mob
        lines = _lines(mob)
        self._ordered = ([g for line in lines for g in reversed(line)]
                         if lines else list(reversed(mob.submobjects)))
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

    def _set_visible(self, count):
        for i, glyph in enumerate(self._ordered):
            fill, stroke = self._orig[i] if i < count else (0, 0)
            glyph.set_fill(opacity=fill).set_stroke(opacity=stroke)

    def begin(self):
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


def write_rtl(mob, word_timestamps=None, total_duration=None, **kw):
    return WriteRTL(mob, word_timestamps=word_timestamps, total_duration=total_duration, **kw)

class PopIn(Animation):
    """Appear at full opacity (never FadeIn for words): absent before its
    cue — also inside LaggedStart — then present at final brightness,
    optionally rising/scaling into place. Mustafa 2026-12-19/26."""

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

def pop_in(mob, shift=None, scale=None, **kw):
    return PopIn(mob, shift=shift, scale=scale, **kw)

def shift_glyph_subpath(mob, glyph_index, sub_index, dx, dy):
    """Legacy per-shot patch, compatibility only (ar() nests hamzas and
    strips diacritics itself; new shots must not call this for them —
    it remains for the kaf inner hamza). dx/dy are absolute offsets from
    the font position: what ar() already nested is subtracted and the
    index translated through the stripping map, so old patches land
    exactly where they always did. glyph_index counts visual L-to-R."""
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
