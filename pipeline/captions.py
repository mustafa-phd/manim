#!/usr/bin/env python3
"""Arabic captions (SRT + WebVTT) from word timestamps, enforcing the Netflix Arabic timed-text style guide.

  python pipeline/captions.py --words words.json --srt captions.ar.srt --vtt captions.ar.vtt [--max-cpl 42] [--max-cps 17.0] [--shot-cuts cuts.json]
  python pipeline/captions.py --validate captions.ar.srt [--max-cpl 42] [--max-cps 17.0] [--shot-cuts cuts.json]

words.json: list of {"word","start","end"} (WhisperX / faster-whisper / ctc-forced-aligner) or a WhisperX result.
Rules (defaults):
  - <= 42 visible characters per line (16:9 main video)
  - <= 2 lines per cue, bottom-heavy, no line ending on a short Arabic function word
  - <= 17.0 characters per second (strict Netflix Arabic reading speed cap)
  - duration 0.833 s (5/6 s) .. 7.0 s
  - >= 2-frame gap (0.083 s) between consecutive cues, zero overlaps
  - Unicode RTL directional marks (RLM U+200F + LRI/PDI isolates for embedded LTR/numbers)
Source: Netflix Arabic Timed Text Style Guide (partnerhelp.netflixstudios.com, article 215517947).
"""
from __future__ import annotations

import argparse
from collections.abc import Sequence
from dataclasses import dataclass
import math
import re
import site
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from xml.sax.saxutils import escape as _xml_escape

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

from components.arabic import auto_isolate_bidi
from pipeline.align import load_words as load_words
from pipeline.common import (
    TTML_1_0_NAMESPACE,
    TTML_1_0_PARAMETER_NAMESPACE,
    TTML_1_0_STYLING_NAMESPACE,
    TTML_1_0_VERSION,
    TTML_LTR_FONT_FAMILY,
    TTML_RTL_FONT_FAMILY,
    TTML_RTL_LANGUAGES,
    atomic_write_text,
    bootstrap_cli_package as _bootstrap_cli_package,
    read_json_file,
)

_bootstrap_cli_package(__package__, __file__)

WEBVTT_CUE_SETTINGS = "line:90%,end position:50% size:80% align:center"
WEBVTT_TOP_CUE_SETTINGS = "line:10%,start position:50% size:80% align:center"
WEBVTT_STYLE_BLOCK = (
    "STYLE\n"
    "::cue {\n"
    "  background-color: rgba(10, 14, 24, 0.85);\n"
    "  color: #F4F6FA;\n"
    '  font-family: "Noto Kufi Arabic", sans-serif;\n'
    "  line-height: 1.4;\n"
    "}\n"
)
WEBVTT_STYLE_BLOCK_EN = (
    "STYLE\n"
    "::cue {\n"
    "  background-color: rgba(10, 14, 24, 0.85);\n"
    "  color: #F4F6FA;\n"
    '  font-family: "Inter", "Segoe UI", "Roboto", Arial, sans-serif;\n'
    "  line-height: 1.4;\n"
    "}\n"
)


def webvtt_style_block(language: str = "ar") -> str:
    """Return language-appropriate WebVTT STYLE block (Noto Kufi Arabic for RTL, Latin sans-serif otherwise)."""
    lang = str(language or "ar").strip().lower()
    if lang.startswith(("ar", "he", "fa", "ur")):
        return WEBVTT_STYLE_BLOCK
    return WEBVTT_STYLE_BLOCK_EN

NO_LINE_END = set(
    "في من الى إلى على عن مع ثم او أو ان أن إن لأن لكن هل ما لا لم لن قد كي حتى بين عند هذا هذه ذلك التي الذي و قبل بعد لو كل إلا نحو".split()
)
NO_LINE_END_EN = frozenset(
    "a an the "
    "in on at to of for by with from into onto upon per as via over under about between through without against toward towards within across around among "
    "and or nor but yet so if whether than while until since because although though unless "
    "my your his her its our their".split()
)
_LINE_END_TRAILING_PUNCT = "،,;:.!?؟…»«\"')]}ـ"
_EN_TERMINAL_PUNCT = frozenset(".,!?;:…")
_EN_WRAPPER_PUNCT = "\"'»«)]}—–-"
STRONG = ("،", ",", ".", "؟", "?", "!", "؛", ":")

_AR_NUM_UNITS = frozenset("واحد اثنين اثنان ثلاثة تلاثة تلاتة أربعة اربعة خمسة ستة سبعة ثمانية تمانية تسعة".split())
_AR_NUM_TEENS = frozenset(
    "عشر عشرة إحدى احدى اثنا اثني احدعش أحدعش حدعش اطنعش أطنعش اثنعش ثلاثطعش تلتطعش تلطعش أربعطعش اربعطعش خمسطعش ستطعش سبعطعش تمنطعش تسعطعش".split()
)
_AR_NUM_TENS = frozenset(
    "عشرين عشرون ثلاثين تلاثين ثلاثون أربعين اربعين أربعون خمسين خمسون ستين ستون سبعين سبعون ثمانين تمانين ثمانون تسعين تسعون".split()
)
_AR_NUM_HUNDREDS = frozenset(
    "مية مئة مائة ميتين مئتين مئتان ثلاثمية تلثمية تلاثمية ثلاثمئة أربعمية اربعمية أربعمئة خمسمية خمسمئة ستمية ستمئة سبعمية سبعمئة ثمانمية تمنمية ثمانمئة تسعمية تسعمئة".split()
)
_AR_NUM_MAGS = frozenset(
    "ألف الف ألفاً الفا ألفين الفين آلاف الاف مليون ملايين مليونين مليار مليارات مليارين تريليون تريليونات".split()
)
_AR_NUM_ALL = _AR_NUM_UNITS | _AR_NUM_TEENS | _AR_NUM_TENS | _AR_NUM_HUNDREDS | _AR_NUM_MAGS
_AR_MONTHS_SINGLE = frozenset("أيلول ايلول آب اب تموز حزيران أيار ايار نيسان آذار اذار شباط".split())
_AR_MONTHS_COMPOUND = frozenset("تشرين كانون".split())
_AR_MONTHS_ALL = _AR_MONTHS_SINGLE | _AR_MONTHS_COMPOUND
_AR_NUM_UNIT_TAILS = _AR_NUM_MAGS | frozenset("بالمية بالمئة أعشار اعشار ونص ونصف وربع".split())
_AR_FRAC_HEADS = frozenset("واحد اثنين اثنان سنة مليار مليون ألف الف".split())
_EN_MONTHS_ATOMIC = frozenset(
    "jan feb mar apr may jun jul aug sep sept oct nov dec "
    "january february march april june july august september october november december".split()
)
_EN_MAG_TAILS = frozenset(
    "billion million trillion thousand iqd usd dinars dinar dollars dollar percent days years months".split()
)
_EN_ID_HEADS = frozenset("article decision regulation reg gazette gtmi no".split())
_AR_CLAUSE_END_CHARS = frozenset(".؟!،؛:…")
_AR_FIXED_PHRASE_PAIRS = frozenset({
    ("وزارة", "الاقتصاد"), ("الاقتصاد", "الرقمي"), ("البنك", "المركزي"), ("مجلس", "الوزراء"),
    ("المحكمة", "الاتحادية"), ("عراق", "باس"), ("هيئة", "البحث"), ("البحث", "العلمي"),
    ("السحابة", "الوطنية"), ("البيانات", "الوطني"), ("التعليم", "العالي"), ("بوابة", "أور"),
    ("الدفع", "بواسطة"), ("بواسطة", "كي"), ("الناتج", "المحلي"), ("كانون", "الأول"),
    ("كانون", "الثاني"), ("تشرين", "الأول"), ("تشرين", "الثاني"), ("الذكاء", "الاصطناعي"),
})


def _is_banned_line_end_word(word: str) -> bool:
    """Return True if ``word`` (after stripping BiDi marks and trailing punctuation) is a banned Arabic orphan."""
    cleaned = strip_bidi_controls(word).strip().rstrip(_LINE_END_TRAILING_PUNCT)
    return cleaned in NO_LINE_END


def is_banned_line_end_en_word(word: str) -> bool:
    """Return True if English ``word`` is a dangling article/preposition/conjunction/possessive."""
    cleaned = strip_bidi_controls(word).strip()
    if not cleaned:
        return False
    if cleaned[-1] in _EN_TERMINAL_PUNCT:
        return False
    core = cleaned.strip(_EN_WRAPPER_PUNCT).lower()
    return core in NO_LINE_END_EN


def _strip_ar_num_prefix(word: str) -> str:
    core = strip_bidi_controls(word).strip().strip(_LINE_END_TRAILING_PUNCT + "([")
    for pref in ("وب", "ول", "وك", "فال", "وال", "بال", "لل", "ب", "ل", "ك", "ف", "و", "ال"):
        if core.startswith(pref) and len(core) > len(pref) + 1:
            cand = core[len(pref):]
            if cand in _AR_NUM_ALL or cand in _AR_MONTHS_ALL or cand in _AR_NUM_UNIT_TAILS:
                return cand
    return core


def is_arabic_mid_number_break(prev_word: str, next_word: str, *, allow_month_year: bool = False) -> bool:
    """Return True if splitting between ``prev_word`` and ``next_word`` breaks an atomic Arabic numeral/date/fraction span."""
    p_raw = strip_bidi_controls(prev_word).strip()
    n_raw = strip_bidi_controls(next_word).strip()
    if not p_raw or not n_raw or p_raw[-1] in _AR_CLAUSE_END_CHARS:
        return False
    p = _strip_ar_num_prefix(p_raw)
    n_clean = n_raw.strip(_LINE_END_TRAILING_PUNCT + "([")
    n_pref = _strip_ar_num_prefix(n_raw)
    if p in _AR_NUM_UNITS and n_clean in ("عشر", "عشرة"):
        return True
    if n_clean.startswith("و") and len(n_clean) > 2:
        n_core = n_clean[1:]
        if p in _AR_NUM_UNITS and n_core in _AR_NUM_TENS:
            return True
        if p in _AR_NUM_HUNDREDS and (n_core in _AR_NUM_UNITS or n_core in _AR_NUM_TEENS or n_core in _AR_NUM_TENS):
            return True
        if p in _AR_NUM_MAGS and (
            n_core in _AR_NUM_HUNDREDS or n_core in _AR_NUM_UNITS or n_core in _AR_NUM_TEENS or n_core in _AR_NUM_TENS
        ):
            return True
    # Unit/number -> magnitude, percentage, or decimal/fraction tail (e.g. 'أحدعش مليار', 'مية وخمسين مليون', 'أربعة أعشار')
    if (p in _AR_NUM_ALL or bool(re.match(r"^\d", p))) and n_clean in _AR_NUM_UNIT_TAILS:
        return True
    if p in _AR_FRAC_HEADS and n_clean in ("ونص", "ونصف", "وربع"):
        return True
    # Compound month modifier ('تشرين الثاني', 'كانون الأول')
    if p in _AR_MONTHS_COMPOUND and n_clean in ("الأول", "الثاني", "الاول"):
        return True
    # Day -> month ('بستة تشرين', 'بخمسطعش تشرين', 'بتسعطعش أيار')
    if (p in _AR_NUM_ALL or bool(re.match(r"^\d{1,2}$", p))) and n_pref in _AR_MONTHS_ALL:
        return True
    # Month/month-modifier -> year ('بآب ألفين', 'تشرين الثاني ألفين', 'أيلول ألفين', 'بأيار ألفين')
    if not allow_month_year and (p in _AR_MONTHS_ALL or p in ("الأول", "الثاني", "الاول")) and (
        n_pref in ("ألفين", "الفين") or bool(re.match(r"^20\d\d$", n_clean))
    ):
        return True
    return False


def is_english_mid_span_break(prev_word: str, next_word: str) -> bool:
    """Return True if splitting between ``prev_word`` and ``next_word`` breaks an atomic English date/number/currency span."""
    p_raw = strip_bidi_controls(prev_word).strip()
    n_raw = strip_bidi_controls(next_word).strip()
    if not p_raw or not n_raw:
        return False
    if p_raw[-1] in ".!?;:…":
        return False
    p = p_raw.strip("\"'»«()[]{}.,;:!?—–-").lower()
    n = n_raw.strip("\"'»«()[]{}.,;:!?—–-").lower()
    if not p or not n:
        return False
    # Month + day/year ('August 2023', 'Nov 4', 'Dec 29')
    if p in _EN_MONTHS_ATOMIC and n[0].isdigit():
        return True
    # Day + 4-digit year ('15, 2026', '7 2026', '10, 2026')
    if p.isdigit() and 1 <= int(p) <= 31 and re.match(r"^20\d\d$", n):
        return True
    # Currency/number + magnitude/unit ('$11.43 billion', '$150 million', '$84 million/year', '5,000 IQD')
    if any(ch.isdigit() for ch in p) and (n in _EN_MAG_TAILS or n.split("/")[0] in _EN_MAG_TAILS):
        return True
    # Identifier + number ('Article 19', 'Decision 590', 'Regulation 4', 'GTMI 46.42')
    if p in _EN_ID_HEADS and n[0].isdigit():
        return True
    # Locked multi-word brand/product names ('Pay with Qi')
    if (p, n) in {("pay", "with"), ("with", "qi")}:
        return True
    return False


def is_arabic_fixed_phrase_break(prev_word: str, next_word: str) -> bool:
    """Return True if splitting between ``prev_word`` and ``next_word`` breaks a locked Arabic fixed phrase."""
    p_raw = strip_bidi_controls(prev_word).strip()
    n_raw = strip_bidi_controls(next_word).strip()
    if not p_raw or not n_raw or p_raw[-1] in _AR_CLAUSE_END_CHARS:
        return False
    p = p_raw.strip(_LINE_END_TRAILING_PUNCT + "([")
    n = n_raw.strip(_LINE_END_TRAILING_PUNCT + "([")
    for p_cand in (p, p[1:] if p.startswith(("و", "ب", "ل", "ف")) else p):
        if (p_cand, n) in _AR_FIXED_PHRASE_PAIRS:
            return True
    return False

RLM = "\u200F"  # Right-to-Left Mark
LRI = "\u2066"  # Left-to-Right Isolate
RLI = "\u2067"  # Right-to-Left Isolate
PDI = "\u2069"  # Pop Directional Isolate

_BIDI_CONTROLS_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_UNISOLATED_LTR_TOKEN_RE = re.compile(r"(?:[+-]?[$%])?[A-Za-z0-9]+")
_ADJACENT_LRI_SPANS_RE = re.compile(rf"{PDI}[ \t\u00a0]+{LRI}")
_UNISOLATED_UNARY_BEFORE_LRI_RE = re.compile(rf"(?:^|[\s(\[«\"'{RLM}{RLI}])[+-]{LRI}")
_STRAY_SPACE_BEFORE_AR_PUNCT_RE = re.compile(rf"{PDI}[ \t\u00a0]+([،؛؟:.])")
_TRAILING_NEUTRAL_RE = re.compile(r"[.,!?؟،؛:…\"'»«)\]\u2069]$")
_TS_RE = re.compile(r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})")


def _isolate_embedded_ltr(text: str) -> str:
    """Delegate embedded LTR phrase/numeric isolation to headless-safe ``components.arabic.auto_isolate_bidi``."""
    return auto_isolate_bidi(text, allow_latin=True, normalize_digits=False, normalize_percent=False, bind_spaces=False)


def strip_bidi_controls(text: str) -> str:
    """Remove invisible Unicode BiDi control characters for accurate visible character counting."""
    return _BIDI_CONTROLS_RE.sub("", text)


def visible_len(text: str) -> int:
    """Count visible characters in a subtitle line (excluding invisible BiDi formatting marks)."""
    return len(strip_bidi_controls(text))


def contains_arabic(text: str) -> bool:
    return bool(_ARABIC_RE.search(text))


def apply_rtl_marks(line: str) -> str:
    """Inject Unicode RTL directional isolates (RLI/PDI + RLM + nested LRI/PDI) into Arabic subtitle lines.

    Idempotent: strips existing BiDi controls first, delegates embedded LTR phrase/number/unary-sign
    isolation to ``components.arabic.auto_isolate_bidi`` (with plain ASCII spaces preserved),
    removes stray spaces before Arabic punctuation after an isolate, and wraps the Arabic line in
    RLI (U+2067) ... PDI (U+2069) with an internal RLM (U+200F) anchor.
    """
    clean = strip_bidi_controls(line)
    if not clean or not contains_arabic(clean):
        return clean
    isolated = _isolate_embedded_ltr(clean)
    isolated = _STRAY_SPACE_BEFORE_AR_PUNCT_RE.sub(rf"{PDI}\1", isolated)
    inner = f"{RLM}{isolated}"
    if _TRAILING_NEUTRAL_RE.search(inner):
        inner = f"{inner}{RLM}"
    return f"{RLI}{inner}{PDI}"


def has_valid_rtl_marks(line: str) -> bool:
    """Return True if an Arabic line carries proper RTL base isolate/mark, balances all LTR isolates,
    and has zero adjacent space-separated LRI..PDI spans, unisolated unary signs, or stray spaces
    before Arabic punctuation after an isolate."""
    if not contains_arabic(line):
        return True
    if not line.startswith((RLM, RLI)):
        return False
    if _ADJACENT_LRI_SPANS_RE.search(line):
        return False
    if _UNISOLATED_UNARY_BEFORE_LRI_RE.search(line):
        return False
    if _STRAY_SPACE_BEFORE_AR_PUNCT_RE.search(line):
        return False
    stack: list[str] = []
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == LRI:
            stack.append("L")
            i += 1
        elif ch == RLI:
            stack.append("R")
            i += 1
        elif ch == PDI:
            if not stack:
                return False
            stack.pop()
            i += 1
        elif "L" not in stack:
            m = _UNISOLATED_LTR_TOKEN_RE.match(line, i)
            if m:
                return False
            i += 1
        else:
            i += 1
    return not stack


def split_lines(words, max_cpl, strict=False):
    """Return 1-2 lines (strings) for a cue's words: bottom-heavy, no line ending on a function word.
    strict=True returns None when no split keeps every line within max_cpl (instead of cutting inside a word)."""
    n = len(words)
    if n == 0:
        return [""]
    wlens = [visible_len(w) for w in words]
    total_len = sum(wlens) + (n - 1)
    if total_len <= max_cpl:
        return [" ".join(words)]

    best_k, best_score = None, None
    v1 = 0
    for k in range(1, n):
        v1 = wlens[0] if k == 1 else (v1 + 1 + wlens[k - 1])
        if v1 > max_cpl:
            break
        v2 = total_len - v1 - 1
        if v2 > max_cpl:
            continue
        score = 0.0
        if v1 > v2:
            score += 100
        if _is_banned_line_end_word(words[k - 1]):
            score += 1000
        if n - k == 1 and n > 3:
            score += 20
        score += abs(v2 - v1) * 0.1
        if best_score is None or score < best_score:
            best_k, best_score = k, score
    if strict and (best_k is None or (best_score is not None and best_score >= 1000)):
        return None
    if best_k is not None:
        return [" ".join(words[:best_k]), " ".join(words[best_k:])]
    if n > 1:
        prefix = 0
        best_bal_k, best_diff = 1, total_len
        for k in range(1, n):
            prefix = wlens[0] if k == 1 else (prefix + 1 + wlens[k - 1])
            diff = abs((total_len - prefix - 1) - prefix)
            if diff < best_diff:
                best_bal_k, best_diff = k, diff
        return [" ".join(words[:best_bal_k]), " ".join(words[best_bal_k:])]
    return [" ".join(words)]


def fits(words, max_cpl):
    """True when the words can be laid out in at most two lines of max_cpl characters without cutting a word."""
    return split_lines(words, max_cpl, strict=True) is not None


def cue_visible_chars(lines) -> int:
    return sum(visible_len(line) for line in lines) + max(0, len(lines) - 1)


def _cap_dp_compute_max_j(
    n_words: int,
    prefix: list[int],
    no_end_flags: list[bool],
    *,
    max_cpl: int,
    max_two_line: int,
    max_words_per_cue: int,
) -> list[int]:
    """Precompute the farthest valid cue end index for each word start index."""
    max_j_for_i = [0] * n_words
    for i in range(n_words):
        pi = prefix[i]
        best_k = 0
        limit_j = n_words if i + max_words_per_cue > n_words else i + max_words_per_cue
        max_j = i
        for j in range(i + 1, limit_j + 1):
            total_len = (prefix[j] - pi) + (j - i - 1)
            if total_len <= max_cpl:
                max_j = j
                if not no_end_flags[j - 1]:
                    best_k = j
            else:
                if total_len > max_two_line or best_k <= i:
                    break
                if (prefix[j] - prefix[best_k]) + (j - best_k - 1) > max_cpl:
                    break
                max_j = j
        max_j_for_i[i] = max_j
    return max_j_for_i


def _cap_dp_split_slice_strict(
    words,
    prefix: list[int],
    no_end_flags: list[bool],
    i: int,
    j: int,
    *,
    max_cpl: int,
    max_two_line: int,
) -> list[str] | None:
    """Split word slice [i:j] into 1 or 2 compliant lines respecting max_cpl and banned line ends."""
    if i >= j or no_end_flags[j - 1]:
        return None
    total_len = (prefix[j] - prefix[i]) + (j - i - 1)
    if total_len <= max_cpl:
        return [" ".join(words[i:j])]
    if total_len > max_two_line:
        return None
    pi, n = prefix[i], j - i
    best_k, best_score = None, None
    for k in range(i + 1, j):
        v1 = (prefix[k] - pi) + (k - i - 1)
        if v1 > max_cpl:
            break
        if no_end_flags[k - 1]:
            continue
        v2 = total_len - v1 - 1
        if v2 > max_cpl:
            continue
        score = abs(v2 - v1) * 0.2 + (40.0 if v1 > v2 else 0.0) + (15.0 if j - k == 1 and n > 3 else 0.0)
        if best_score is None or score < best_score:
            best_k, best_score = k, score
    return None if best_k is None else [" ".join(words[i:best_k]), " ".join(words[best_k:j])]


def dp_wrap(words, target_cues: int, max_cpl: int = 42, band: int = 60, max_words_per_cue: int = 24):
    """Fast prefix-sum DP segmentation of ``words`` into ``target_cues`` compliant 1-2 line Arabic cues."""
    n_words = len(words)
    if n_words < target_cues:
        raise ValueError(f"Only {n_words} words provided, fewer than target_cues={target_cues}.")

    prefix = [0] * (n_words + 1)
    for idx, w in enumerate(words):
        prefix[idx + 1] = prefix[idx] + visible_len(w)
    no_end_flags = [_is_banned_line_end_word(w) for w in words]
    strong_bonus = [0.4 if w.endswith(STRONG) else 0.0 for w in words]
    max_two_line = 2 * max_cpl + 1
    target_chars = (prefix[n_words] + max(0, n_words - 1)) / target_cues
    inv_225 = 1.0 / 225.0
    max_j_for_i = _cap_dp_compute_max_j(
        n_words, prefix, no_end_flags, max_cpl=max_cpl, max_two_line=max_two_line, max_words_per_cue=max_words_per_cue
    )

    inf = float("inf")
    cur_states: list[tuple[int, float]] = [(0, 0.0)]
    back_prev: list[list[int]] = []
    back_lo: list[int] = []
    words_per_cue = n_words / target_cues

    for c_idx in range(target_cues):
        rem_cues = target_cues - c_idx - 1
        if c_idx == target_cues - 1:
            min_pos = max_pos = n_words
        else:
            center = (c_idx + 1) * words_per_cue
            min_pos = max(0, int(center - band))
            max_pos = min(n_words, int(center + band))
        max_j_cap = min(n_words - rem_cues, max_pos)
        span = max_j_cap - min_pos + 1
        nxt_cost = [inf] * span if span > 0 else []
        nxt_prev = [-1] * span if span > 0 else []

        for i, cost_i in cur_states:
            j_start = i + 1 if i + 1 > min_pos else min_pos
            j_end = min(max_j_for_i[i], max_j_cap)
            if j_start > j_end:
                continue
            pi = prefix[i]
            offset_base = -min_pos
            for j in range(j_start, j_end + 1):
                if no_end_flags[j - 1]:
                    continue
                diff = (prefix[j] - pi) + (j - i - 1) - target_chars
                total_cost = cost_i + diff * diff * inv_225 - strong_bonus[j - 1]
                idx = j + offset_base
                if total_cost < nxt_cost[idx]:
                    nxt_cost[idx] = total_cost
                    nxt_prev[idx] = i

        back_prev.append(nxt_prev)
        back_lo.append(min_pos)
        cur_states = [(min_pos + idx, cost) for idx, cost in enumerate(nxt_cost) if cost < inf]

    if not cur_states or cur_states[-1][0] != n_words:
        raise ValueError(f"Could not partition {n_words} words into {target_cues} compliant Arabic cues.")

    ranges: list[tuple[int, int]] = []
    cur = n_words
    for c_idx in range(target_cues - 1, -1, -1):
        prev_idx = back_prev[c_idx][cur - back_lo[c_idx]]
        ranges.append((prev_idx, cur))
        cur = prev_idx
    ranges.reverse()

    cue_lines_list: list[list[str]] = []
    for a, b in ranges:
        lines = _cap_dp_split_slice_strict(words, prefix, no_end_flags, a, b, max_cpl=max_cpl, max_two_line=max_two_line)
        if lines is None:
            raise ValueError(f"Unexpected invalid cue slice [{a}:{b}]")
        cue_lines_list.append(lines)
    return ranges, cue_lines_list


def _needed_dur(lines, max_cps: float, min_dur: float) -> float:
    return max(min_dur, math.ceil((cue_visible_chars(lines) / max_cps) * 1000.0) / 1000.0)


def _push_start(cues, idx: int, new_start: float, gap: float, max_cps: float, min_dur: float, max_dur: float) -> bool:
    """Try to push cues[idx]['start'] forward to new_start, cascading into downstream pause slack if needed."""
    c = cues[idx]
    if new_start <= c["start"] + 1e-9:
        return True
    needed = _needed_dur(c["lines"], max_cps, min_dur)
    new_end = max(c["end"], new_start + needed)
    if new_end - new_start > max_dur + 1e-6:
        new_end = new_start + max_dur
    if new_end - new_start < needed - 1e-6:
        return False
    if idx + 1 < len(cues) and new_end > cues[idx + 1]["start"] - gap + 1e-9:
        if not _push_start(cues, idx + 1, new_end + gap, gap, max_cps, min_dur, max_dur):
            return False
    c["start"] = new_start
    c["end"] = new_end
    return True


def parse_shot_cuts_arg(raw: str | Path | Sequence[float] | None) -> list[float]:
    """Parse shot-cut timestamps from a JSON file path, comma-separated string, or float sequence."""
    if raw is None:
        return []
    values: list[object]
    if isinstance(raw, (str, Path)):
        text = str(raw).strip()
        if not text:
            return []
        cand_path = Path(text)
        if cand_path.is_file():
            payload = read_json_file(cand_path)
            if isinstance(payload, dict):
                raw_list = payload.get("shot_cuts") or payload.get("cuts") or []
            elif isinstance(payload, list):
                raw_list = payload
            else:
                raise ValueError(f"Unsupported shot-cuts JSON structure in {cand_path}")
            values = list(raw_list)
        else:
            values = [tok.strip() for tok in text.split(",") if tok.strip()]
    else:
        values = list(raw)
    cuts: set[float] = set()
    for item in values:
        t = float(item)  # type: ignore[arg-type]
        if math.isfinite(t) and t > 0.0:
            cuts.add(round(t, 6))
    return sorted(cuts)


def _cue_timing_valid(
    start: float,
    end: float,
    lines,
    *,
    max_cps: float,
    min_dur: float,
    max_dur: float,
) -> bool:
    """Return True iff [start, end] satisfies min_dur, max_dur, and max_cps for `lines`."""
    dur = end - start
    if dur <= 0.0 or dur < min_dur - 1e-3 or dur > max_dur + 1e-3:
        return False
    return (cue_visible_chars(lines) / dur) <= max_cps + 1e-6


def _try_split_cue_at_cut(
    cue: dict,
    cut: float,
    *,
    max_cpl: int,
    max_cps: float,
    min_dur: float,
    max_dur: float,
    gap: float,
    next_start: float | None,
) -> tuple[dict, dict] | None:
    """Attempt a clean word-boundary split of `cue` at `cut` preserving all readability invariants."""
    words = cue.get("words") or []
    if len(words) < 4:
        return None
    best_split: int | None = None
    best_dist = float("inf")
    for k in range(2, len(words) - 1):
        if _is_banned_line_end_word(words[k - 1]["word"]):
            continue
        mid = 0.5 * (words[k - 1]["end"] + words[k]["start"])
        dist = abs(mid - cut)
        if dist < best_dist:
            best_dist = dist
            best_split = k
    if best_split is None:
        return None
    left_w, right_w = words[:best_split], words[best_split:]
    left_lines = split_lines([w["word"] for w in left_w], max_cpl)
    right_lines = split_lines([w["word"] for w in right_w], max_cpl)
    if len(left_lines) > 2 or len(right_lines) > 2:
        return None
    left_start, left_end = cue["start"], cut
    right_start = cut + gap
    right_needed = _needed_dur(right_lines, max_cps, min_dur)
    right_end = min(right_start + max_dur, max(cue["end"], right_w[-1]["end"], right_start + right_needed))
    if next_start is not None and right_end > next_start - gap + 1e-9:
        return None
    if not _cue_timing_valid(left_start, left_end, left_lines, max_cps=max_cps, min_dur=min_dur, max_dur=max_dur):
        return None
    if not _cue_timing_valid(right_start, right_end, right_lines, max_cps=max_cps, min_dur=min_dur, max_dur=max_dur):
        return None
    return (
        {"start": left_start, "end": left_end, "words": left_w, "lines": left_lines},
        {"start": right_start, "end": right_end, "words": right_w, "lines": right_lines},
    )


def _snap_cues_to_shot_cuts(
    cues: list[dict],
    cuts: list[float],
    *,
    max_cpl: int,
    max_cps: float,
    min_dur: float,
    max_dur: float,
    gap: float,
) -> list[dict]:
    """Align cue boundaries to shot cuts while strictly enforcing min_dur, max_dur, max_cps, and gap."""
    if not cuts or not cues:
        return cues
    idx = 0
    while idx < len(cues):
        c = cues[idx]
        prev_end = cues[idx - 1]["end"] if idx > 0 else None
        next_start = cues[idx + 1]["start"] if idx + 1 < len(cues) else None
        grp = c.get("words") or []
        needed = _needed_dur(c["lines"], max_cps, min_dur)
        for cut in cuts:
            if c["start"] < cut <= (grp[0]["start"] + 1e-3 if grp else c["start"]):
                cand_end = max(c["end"], cut + needed)
                if cand_end - cut <= max_dur + 1e-3 and (next_start is None or cand_end <= next_start - gap + 1e-9):
                    if _cue_timing_valid(cut, cand_end, c["lines"], max_cps=max_cps, min_dur=min_dur, max_dur=max_dur):
                        c["start"], c["end"] = cut, cand_end
            if not (c["start"] + 1e-3 < cut < c["end"] - 1e-3):
                continue
            can_end_cut = (
                _cue_timing_valid(c["start"], cut, c["lines"], max_cps=max_cps, min_dur=min_dur, max_dur=max_dur)
                and (prev_end is None or c["start"] >= prev_end + gap - 1e-9)
            )
            cand_right_end = max(c["end"], cut + needed)
            can_start_cut = (
                _cue_timing_valid(cut, cand_right_end, c["lines"], max_cps=max_cps, min_dur=min_dur, max_dur=max_dur)
                and (prev_end is None or cut >= prev_end + gap - 1e-9)
                and (next_start is None or cand_right_end <= next_start - gap + 1e-9)
            )
            prefer_end = (bool(grp) and grp[-1]["end"] <= cut + 1e-3) or (cut - c["start"]) >= (c["end"] - cut)
            if prefer_end and can_end_cut:
                c["end"] = cut
            elif (not prefer_end) and can_start_cut:
                c["start"], c["end"] = cut, cand_right_end
            elif can_end_cut:
                c["end"] = cut
            elif can_start_cut:
                c["start"], c["end"] = cut, cand_right_end
            elif (
                idx + 1 < len(cues)
                and _cue_timing_valid(cut, cand_right_end, c["lines"], max_cps=max_cps, min_dur=min_dur, max_dur=max_dur)
                and (prev_end is None or cut >= prev_end + gap - 1e-9)
                and _push_start(cues, idx + 1, cand_right_end + gap, gap, max_cps, min_dur, max_dur)
            ):
                c["start"], c["end"] = cut, cand_right_end
                next_start = cues[idx + 1]["start"]
            else:
                split_pair = _try_split_cue_at_cut(
                    c, cut, max_cpl=max_cpl, max_cps=max_cps, min_dur=min_dur,
                    max_dur=max_dur, gap=gap, next_start=next_start,
                )
                if split_pair is not None:
                    cues[idx : idx + 1] = [split_pair[0], split_pair[1]]
                    c = cues[idx]
                    next_start = cues[idx + 1]["start"]
                    break
        idx += 1
    return cues


def build_cues(
    words,
    max_cpl=42,
    max_cps=17.0,
    min_dur=5 / 6,
    max_dur=7.0,
    gap=0.083,
    lead=0.0,
    apply_rtl=True,
    shot_cuts=None,
):
    """Build Netflix-Arabic-compliant cues from word timestamps, optionally aligned to shot cuts."""
    cuts = parse_shot_cuts_arg(shot_cuts)
    raw_groups = []
    cur = []

    def flush():
        if not cur:
            return
        raw_groups.append(list(cur))
        cur.clear()

    def _crosses_cut(t0: float, t1: float) -> bool:
        return any(t0 + 1e-3 < cut < t1 - 1e-3 for cut in cuts)

    max_cue_chars = max_cps * max_dur
    n_words = len(words)
    for w_idx, w in enumerate(words):
        trial = cur + [w]
        trial_words = [x["word"] for x in trial]
        chars = visible_len(" ".join(trial_words))
        dur = trial[-1]["end"] - trial[0]["start"]
        cut_crossed = bool(len(cur) >= 2 and (n_words - w_idx) >= 2 and cuts and _crosses_cut(cur[0]["start"], w["end"]))
        if cur and (
            cut_crossed
            or not fits(trial_words, max_cpl)
            or dur > max_dur
            or chars > max_cue_chars
        ):
            carry = []
            if not cut_crossed:
                while len(cur) > 1 and _is_banned_line_end_word(cur[-1]["word"]):
                    carry.insert(0, cur.pop())
            flush()
            cur.extend(carry)
        cur.append(w)
        cur_text = " ".join(x["word"] for x in cur)
        if w["word"].endswith(STRONG) and visible_len(cur_text) >= max_cpl * 0.5:
            flush()
    flush()

    cues = []
    for grp in raw_groups:
        start = max(0.0, grp[0]["start"] - lead)
        text_words = [w["word"] for w in grp]
        lines = split_lines(text_words, max_cpl)
        needed = _needed_dur(lines, max_cps, min_dur)
        end = min(start + max_dur, max(grp[-1]["end"], start + needed))
        cues.append({"start": start, "end": end, "words": grp, "lines": lines})

    for idx in range(len(cues) - 1):
        a, b = cues[idx], cues[idx + 1]
        if a["end"] > b["start"] - gap + 1e-9:
            a_needed = _needed_dur(a["lines"], max_cps, min_dur)
            a_min_end = a["start"] + a_needed
            if a_min_end <= b["start"] - gap + 1e-9:
                a["end"] = b["start"] - gap
            elif _push_start(cues, idx + 1, a_min_end + gap, gap, max_cps, min_dur, max_dur):
                a["end"] = a_min_end
            else:
                a["end"] = max(a_min_end, b["start"] - gap)

    if cuts:
        cues = _snap_cues_to_shot_cuts(
            cues, cuts, max_cpl=max_cpl, max_cps=max_cps, min_dur=min_dur, max_dur=max_dur, gap=gap,
        )

    final_cues = []
    for c in cues:
        lines = [apply_rtl_marks(line) if apply_rtl else line for line in c["lines"]]
        final_cues.append({"start": round(c["start"], 3), "end": round(c["end"], 3), "lines": lines})
    return final_cues


_HYGIENE_QI_ONLINE_RE = re.compile(r"\bqi\s+online\b", re.IGNORECASE)
_HYGIENE_DOUBLE_WAW_RE = re.compile(r"\bووشنو\b")
_HYGIENE_WORD_RE = re.compile(r"[A-Za-z0-9\u0600-\u06FF]+")


def _is_sfx_cue_text(text: str) -> bool:
    cleaned = text.strip()
    return cleaned.startswith("[") and cleaned.endswith("]")


def _check_cross_cue_stutter(i: int, prev_tokens: list[str], tokens: list[str], issues: list[tuple[int, str]]) -> None:
    max_n = min(4, len(prev_tokens), len(tokens))
    for n in range(max_n, 1, -1):
        if prev_tokens[-n:] == tokens[:n]:
            issues.append((i, f"cross-cue duplicate phrase {' '.join(tokens[:n])!r}"))
            return
    if not (prev_tokens and tokens):
        return
    if "per" in prev_tokens[-3:] and "order" in prev_tokens[-2:] and tokens[:3] == ["on", "each", "order"]:
        issues.append((i, "cross-cue stutter 'per-order ... on each order'"))
    elif len(prev_tokens) >= 2 and len(tokens) >= 2 and prev_tokens[-2] == tokens[0] and (
        (prev_tokens[-1].startswith("compan") and tokens[1] in ("co", "company")) or (prev_tokens[-1] == tokens[1])
    ):
        issues.append((i, f"cross-cue duplicate entity phrase {prev_tokens[-2]!r}"))
    elif "dispute" in prev_tokens[-3:] and any(tok in ("dispute", "disputes") for tok in tokens[:3]):
        issues.append((i, "cross-cue duplicate 'dispute ... disputes' stutter"))


def check_caption_hygiene(cues) -> list[tuple[int, str]]:
    """Check cues for single-word orphans, mid-number breaks, duplicates, brand drift, and BiDi/syntax hygiene."""
    issues: list[tuple[int, str]] = []
    prev_text = ""
    prev_words: list[str] = []
    prev_tokens: list[str] = []
    for i, c in enumerate(cues, 1):
        lines = c.get("lines", []) if isinstance(c, dict) else []
        text = " ".join(strip_bidi_controls(str(ln)).strip() for ln in lines if str(ln).strip()).strip()
        if not text:
            prev_text, prev_words, prev_tokens = "", [], []
            continue
        words = text.split()
        if len(words) == 1 and not _is_sfx_cue_text(text):
            issues.append((i, f"single-word non-SFX orphan cue {text!r}"))
        if _HYGIENE_QI_ONLINE_RE.search(text):
            issues.append((i, "non-canonical brand 'Qi Online' (use 'Pay with Qi')"))
        if _HYGIENE_DOUBLE_WAW_RE.search(text):
            issues.append((i, "Arabic double-waw typo 'ووشنو' (use 'وشنو')"))
        for raw_ln in lines:
            ln_str = str(raw_ln)
            if contains_arabic(ln_str):
                if _ADJACENT_LRI_SPANS_RE.search(ln_str):
                    issues.append((i, "adjacent space-separated LRI..PDI spans (merge multi-word LTR phrase into one isolate)"))
                if _UNISOLATED_UNARY_BEFORE_LRI_RE.search(ln_str):
                    issues.append((i, "unisolated unary +/- sign before LRI isolate"))
                if _STRAY_SPACE_BEFORE_AR_PUNCT_RE.search(ln_str):
                    issues.append((i, "stray space before Arabic punctuation after LTR isolate"))
        if len(lines) == 2:
            l1_words = strip_bidi_controls(str(lines[0])).strip().split()
            l2_words = strip_bidi_controls(str(lines[1])).strip().split()
            if l1_words and l2_words:
                if contains_arabic(l1_words[-1]) and contains_arabic(l2_words[0]):
                    if is_arabic_mid_number_break(l1_words[-1], l2_words[0], allow_month_year=True):
                        issues.append((i, f"intra-cue Arabic mid-number/date wrap {l1_words[-1]!r} | {l2_words[0]!r}"))
                elif not contains_arabic(text):
                    if is_english_mid_span_break(l1_words[-1], l2_words[0]):
                        issues.append((i, f"intra-cue English mid-number/date/currency wrap {l1_words[-1]!r} | {l2_words[0]!r}"))

        tokens = [t.lower() for t in _HYGIENE_WORD_RE.findall(text)]
        if prev_text:
            if prev_text.endswith(",") and re.match(r"^It\b", text):
                issues.append((i, "cross-cue syntax error: previous cue ends with ',' followed by capitalized 'It'"))
            if prev_text.endswith(".") and re.match(r"^and\b", text):
                issues.append((i, "cross-cue syntax error: previous cue ends with '.' followed by lowercase 'and'"))
            if prev_words and words and contains_arabic(prev_words[-1]) and contains_arabic(words[0]):
                if is_arabic_mid_number_break(prev_words[-1], words[0]):
                    issues.append((i, f"Arabic mid-number cue break {prev_words[-1]!r} | {words[0]!r}"))
            elif prev_words and words and not contains_arabic(prev_text) and not contains_arabic(text):
                if is_english_mid_span_break(prev_words[-1], words[0]):
                    issues.append((i, f"English mid-number/date/currency cue break {prev_words[-1]!r} | {words[0]!r}"))
            _check_cross_cue_stutter(i, prev_tokens, tokens, issues)

        prev_text, prev_words, prev_tokens = text, words, tokens
    return issues


def validate(
    cues, max_cpl=42, max_cps=17.0, min_dur=5 / 6, max_dur=7.0, gap=0.083,
    require_rtl_marks=True, check_line_end=True, check_hygiene=True, shot_cuts=None,
    max_total_s: float | None = None,
):
    """Validate cues against Netflix Arabic/English timed-text compliance rules."""
    problems, cuts = [], parse_shot_cuts_arg(shot_cuts)
    for i, c in enumerate(cues, 1):
        lines, dur = c.get("lines", []), c["end"] - c["start"]
        if not lines:
            problems.append((i, "empty cue"))
            continue
        if len(lines) > 2:
            problems.append((i, f"more than 2 lines ({len(lines)})"))
        for line in lines:
            if (vlen := visible_len(line)) > max_cpl:
                problems.append((i, f"line longer than {max_cpl} chars ({vlen})"))
            if require_rtl_marks and not has_valid_rtl_marks(line):
                problems.append((i, "missing or unbalanced RTL directional marks"))
            if check_line_end and (tokens := strip_bidi_controls(line).strip().split()):
                if contains_arabic(line) and _is_banned_line_end_word(tokens[-1]):
                    problems.append((i, f"line ends on banned function word {tokens[-1]!r}"))
                elif not contains_arabic(line) and is_banned_line_end_en_word(tokens[-1]):
                    problems.append((i, f"English line ends on banned function word {tokens[-1]!r}"))
        if dur <= 0:
            problems.append((i, f"non-positive duration {dur:.3f}s"))
            continue
        if dur > max_dur + 1e-3:
            problems.append((i, f"duration {dur:.2f}s > {max_dur}s"))
        if dur < min_dur - 1e-3:
            problems.append((i, f"duration {dur:.2f}s < {min_dur:.3f}s"))
        if max_total_s is not None and c["end"] > float(max_total_s) + 1e-3:
            problems.append((i, f"end {c['end']:.3f}s exceeds episode timeline {float(max_total_s):.3f}s"))
        if (cps := cue_visible_chars(lines) / dur) > max_cps + 1e-6:
            problems.append((i, f"{cps:.1f} cps > {max_cps:g} cps limit"))
        for cut in cuts:
            if c["start"] + 1e-3 < cut < c["end"] - 1e-3:
                problems.append((i, f"crosses shot cut at {cut:.3f}s"))
        if i < len(cues):
            delta = cues[i]["start"] - c["end"]
            if delta < -1e-6:
                problems.append((i, f"overlap with cue {i + 1} ({delta:.3f}s)"))
            elif delta < gap - 1e-3:
                problems.append((i, f"gap to next cue {delta:.3f}s < {gap:.3f}s (2 frames)"))
    if check_hygiene:
        problems.extend(check_caption_hygiene(cues))
    return problems


def _parse_ts(h, m, s, ms):
    return (int(h) if h else 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_srt_timestamp_seconds(ts: str) -> float:
    """Parse an SRT/VTT timestamp (`HH:MM:SS,mmm` or `HH:MM:SS.mmm`) to float seconds."""
    m = re.match(r"^(\d{2}):(\d{2}):(\d{2})[,.](\d{3})$", str(ts).strip())
    if not m:
        raise ValueError(f"Invalid SRT/VTT timestamp: {ts!r}")
    return _parse_ts(m.group(1), m.group(2), m.group(3), m.group(4))


_VTT_PCT_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)%$")
_VTT_LINE_PCT_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)%(?:,(start|center|end))?$")
_VTT_POS_PCT_RE = re.compile(r"^([0-9]+(?:\.[0-9]+)?)%(?:,(line-left|center|line-right))?$")


def _validate_vtt_cue_settings(timing_lines: Sequence[str]) -> list[tuple[int, str]]:
    """Verify each WebVTT cue timing line satisfies 10% bottom and side safe margins."""
    problems: list[tuple[int, str]] = []
    for cue_idx, raw_line in enumerate(timing_lines, start=1):
        m = _TS_RE.search(raw_line)
        settings = {
            k.strip().lower(): v.strip().lower()
            for tok in (raw_line[m.end():].strip() if m else "").split()
            if ":" in tok for k, v in (tok.split(":", 1),)
        }
        line_raw = settings.get("line")
        if not line_raw:
            problems.append((cue_idx, "WebVTT cue missing 'line' setting (expected <= 90%,end or >= 10%,start for 10% safe margins)"))
        elif not (m_line := _VTT_LINE_PCT_RE.match(line_raw)) or m_line.group(2) not in ("end", "start"):
            problems.append((cue_idx, f"WebVTT line={line_raw!r} must use percentage with ',end' or ',start' alignment to protect 10% safe margins"))
        else:
            line_val, line_align = float(m_line.group(1)), m_line.group(2)
            if line_align == "end" and line_val > 90.0 + 1e-6:
                problems.append((cue_idx, f"WebVTT line={line_val:g}% > 90% bottom safe margin"))
            elif line_align == "start" and (line_val < 10.0 - 1e-6 or line_val > 50.0 + 1e-6):
                problems.append((cue_idx, f"WebVTT line={line_val:g}%,start outside 10%..50% top safe margin"))

        size_raw, size_val = settings.get("size"), None
        if not size_raw:
            problems.append((cue_idx, "WebVTT cue missing explicit 'size' setting (omitted size defaults to 100% width, violating 10% side safe margins)"))
        elif not (m_size := _VTT_PCT_RE.match(size_raw)):
            problems.append((cue_idx, f"WebVTT size={size_raw!r} must be a percentage <= 80% for 10% side safe margins"))
        else:
            size_val = float(m_size.group(1))
            if size_val <= 0.0 or size_val > 80.0 + 1e-6:
                problems.append((cue_idx, f"WebVTT size={size_val:g}% > 80% max width for 10% side safe margins"))

        if size_val is not None and 0.0 < size_val <= 100.0:
            align = settings.get("align") or "center"
            default_pos_align = "center" if align == "center" else ("line-left" if align in ("left", "start") else "line-right")
            pos_val: float | None = None
            pos_align: str | None = None
            if (pos_raw := settings.get("position")):
                if (m_pos := _VTT_POS_PCT_RE.match(pos_raw)):
                    pos_val, pos_align = float(m_pos.group(1)), m_pos.group(2) or default_pos_align
                else:
                    problems.append((cue_idx, f"WebVTT position={pos_raw!r} is not a valid percentage"))
            else:
                pos_val = 50.0 if align == "center" else (0.0 if align in ("left", "start") else 100.0)
                pos_align = default_pos_align
            if pos_val is not None:
                left_edge, right_edge = (
                    (pos_val - size_val / 2.0, pos_val + size_val / 2.0) if pos_align == "center"
                    else ((pos_val, pos_val + size_val) if pos_align == "line-left" else (pos_val - size_val, pos_val))
                )
                if left_edge < 10.0 - 1e-6:
                    problems.append((cue_idx, f"WebVTT horizontal left edge={left_edge:g}% < 10% left safe margin"))
                if right_edge > 90.0 + 1e-6:
                    problems.append((cue_idx, f"WebVTT horizontal right edge={right_edge:g}% > 90% right safe margin"))
    return problems


_VTT_ENTITY_MAP: dict[str, str] = {
    "amp": "&",
    "lt": "<",
    "gt": ">",
    "lrm": "\u200e",
    "rlm": "\u200f",
    "nbsp": "\u00a0",
}
_VTT_ENTITY_RE = re.compile(r"&(amp|lt|gt|lrm|rlm|nbsp);")


def escape_vtt_cue_text(text: str) -> str:
    """Escape raw WebVTT cue text characters (``&``, ``<``, ``>``) per W3C WebVTT."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def unescape_vtt_cue_text(text: str) -> str:
    """Unescape W3C WebVTT character references (``&amp;``, ``&lt;``, ``&gt;``, ``&lrm;``, ``&rlm;``, ``&nbsp;``)."""
    if "&" not in text:
        return text
    return _VTT_ENTITY_RE.sub(lambda m: _VTT_ENTITY_MAP[m.group(1)], text)


def _is_webvtt_document(text: str) -> bool:
    """Return True when subtitle text starts with a W3C WebVTT ``WEBVTT`` file magic header."""
    stripped = text.lstrip("\ufeff").lstrip()
    if not stripped.startswith("WEBVTT"):
        return False
    return len(stripped) == 6 or stripped[6] in (" ", "\t", "\r", "\n")


def _validate_vtt_cue_payloads(vtt_text: str) -> list[tuple[int, str]]:
    """Reject raw unescaped ``&``, ``<``, ``>``, or ``-->`` tokens inside WebVTT cue payload lines."""
    problems: list[tuple[int, str]] = []
    blocks = re.split(r"\r?\n\s*\r?\n", vtt_text.lstrip("\ufeff").strip())
    cue_idx = 0
    for block in blocks:
        raw_lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip() != ""]
        if not raw_lines:
            continue
        if raw_lines[0].upper().startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        ts_idx = next((i for i, ln in enumerate(raw_lines) if _TS_RE.search(ln)), None)
        if ts_idx is None:
            continue
        cue_idx += 1
        for line_idx, payload_line in enumerate(raw_lines[ts_idx + 1 :], start=1):
            if "-->" in payload_line:
                problems.append((cue_idx, f"line {line_idx}: WebVTT cue text contains forbidden '-->' token"))
            if "<" in payload_line or ">" in payload_line:
                problems.append((cue_idx, f"line {line_idx}: WebVTT cue text contains unescaped '<' or '>'"))
            if "&" in _VTT_ENTITY_RE.sub("", payload_line):
                problems.append((cue_idx, f"line {line_idx}: WebVTT cue text contains unescaped '&'"))
    return problems


def validate_vtt_headers(
    vtt_text: str,
    expected_language: str = "en",
    *,
    check_regions: bool = True,
) -> list[str]:
    """Verify WebVTT header block (`WEBVTT`, `Kind: captions`, `Language: <lang>`), timed cues, safe margins, and payload escaping."""
    errors: list[str] = []
    lines = [ln.rstrip("\r") for ln in vtt_text.splitlines()]
    if not lines or lines[0].strip() != "WEBVTT":
        errors.append("WebVTT must begin with 'WEBVTT'.")
    headers: list[str] = []
    idx = 1
    while idx < len(lines) and lines[idx].strip() != "":
        headers.append(lines[idx].strip())
        idx += 1
    if "Kind: captions" not in headers:
        errors.append("WebVTT missing required 'Kind: captions' header.")
    if f"Language: {expected_language}" not in headers:
        errors.append(f"WebVTT missing required 'Language: {expected_language}' header.")
    timing_lines = [ln.strip() for ln in lines[idx:] if _TS_RE.search(ln.strip())]
    if not timing_lines:
        errors.append("WebVTT contains zero timed cues.")
    else:
        if check_regions:
            for cue_idx, msg in _validate_vtt_cue_settings(timing_lines):
                errors.append(f"cue {cue_idx}: {msg}")
        for cue_idx, msg in _validate_vtt_cue_payloads(vtt_text):
            errors.append(f"cue {cue_idx}: {msg}")
    return errors


def parse_subtitles(text: str):
    """Parse SRT or WebVTT text into a list of cue dicts ``{"start", "end", "lines"}``.

    Unescapes W3C WebVTT character references for WebVTT inputs while preserving plain text in SRT inputs.
    """
    is_vtt = _is_webvtt_document(text)
    cues = []
    blocks = re.split(r"\r?\n\s*\r?\n", text.strip())
    for block in blocks:
        raw_lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip() != ""]
        if not raw_lines:
            continue
        head_upper = raw_lines[0].upper()
        if head_upper.startswith(("WEBVTT", "NOTE", "STYLE", "REGION")):
            continue
        ts_idx = None
        m = None
        for idx, ln in enumerate(raw_lines):
            m = _TS_RE.search(ln)
            if m:
                ts_idx = idx
                break
        if ts_idx is None or m is None:
            continue
        start = _parse_ts(m.group(1), m.group(2), m.group(3), m.group(4))
        end = _parse_ts(m.group(5), m.group(6), m.group(7), m.group(8))
        cue_lines = raw_lines[ts_idx + 1 :]
        if is_vtt:
            cue_lines = [unescape_vtt_cue_text(ln) for ln in cue_lines]
        cues.append({"start": start, "end": end, "lines": cue_lines})
    return cues


_SRT_STRICT_TIMING_RE = re.compile(r"^(\d{2}:\d{2}:\d{2},\d{3})\s+-->\s+(\d{2}:\d{2}:\d{2},\d{3})$")


@dataclass(frozen=True)
class SubtitleCue:
    """Single timed subtitle cue."""

    index: int
    start_srt: str
    end_srt: str
    text: str

    @property
    def start_vtt(self) -> str:
        return self.start_srt.replace(",", ".")

    @property
    def end_vtt(self) -> str:
        return self.end_srt.replace(",", ".")


def parse_srt(srt_text: str) -> list[SubtitleCue]:
    """Parse SubRip (.srt) text into ordered SubtitleCue records."""
    normalized = srt_text.lstrip("\ufeff").replace("\r\n", "\n").replace("\r", "\n")
    blocks = re.split(r"\n{2,}", normalized.strip())
    cues: list[SubtitleCue] = []
    for block in blocks:
        lines = [ln for ln in block.split("\n") if ln.strip() != ""]
        if not lines:
            continue
        if len(lines) < 3:
            raise ValueError(f"Malformed SRT cue block: {block!r}")
        try:
            idx = int(lines[0].strip())
        except ValueError as exc:
            raise ValueError(f"Invalid SRT cue index: {lines[0]!r}") from exc
        m = _SRT_STRICT_TIMING_RE.match(lines[1].strip())
        if not m:
            raise ValueError(f"Invalid SRT timing line at cue {idx}: {lines[1]!r}")
        payload = "\n".join(lines[2:])
        cues.append(SubtitleCue(index=idx, start_srt=m.group(1), end_srt=m.group(2), text=payload))
    if not cues:
        raise ValueError("SRT input contains zero cues.")
    return cues


def format_srt(cues: Sequence[SubtitleCue]) -> str:
    """Serialize SubtitleCue sequence to canonical SubRip (.srt)."""
    if not cues:
        raise ValueError("Cannot format empty cue list to SRT.")
    out: list[str] = []
    for cue in cues:
        out.append(str(cue.index))
        out.append(f"{cue.start_srt} --> {cue.end_srt}")
        out.append(cue.text.strip())
        out.append("")
    return "\n".join(out)


def format_vtt(
    cues: Sequence[SubtitleCue],
    language: str = "en",
    kind: str = "captions",
    *,
    include_style: bool = True,
    cue_settings: str = WEBVTT_CUE_SETTINGS,
    end_screen_start_s: float | None = None,
    top_cue_settings: str = WEBVTT_TOP_CUE_SETTINGS,
) -> str:
    """Serialize SubtitleCue sequence to standards-compliant WebVTT (.vtt)."""
    if not cues:
        raise ValueError("Cannot format empty cue list to WebVTT.")
    out: list[str] = ["WEBVTT", f"Kind: {kind}", f"Language: {language}", ""]
    if include_style:
        out.append(webvtt_style_block(language).rstrip("\n"))
        out.append("")
    settings_suffix = f" {cue_settings.strip()}" if cue_settings and cue_settings.strip() else ""
    top_suffix = f" {top_cue_settings.strip()}" if top_cue_settings and top_cue_settings.strip() else ""
    for cue in cues:
        use_top = end_screen_start_s is not None and parse_ttml_clock_seconds(cue.end_vtt) > end_screen_start_s
        suffix = top_suffix if use_top else settings_suffix
        out.append(f"{cue.start_vtt} --> {cue.end_vtt}{suffix}")
        out.append(escape_vtt_cue_text(cue.text.strip()))
        out.append("")
    return "\n".join(out)


def parse_subtitle_end_seconds(path: str | Path) -> float | None:
    """Return the final cue end time in seconds for an SRT, WebVTT, or TTML file, or None if empty."""
    p = Path(path)
    if p.suffix.lower() == ".ttml":
        rep = validate_ttml_xml(p, require_rtl_marks=False, check_regions=False, parse_cues=True)
        cues = rep["cues"]
        if not cues:
            fatal_violations = [
                v for v in rep["violations"]
                if v != "TTML 1.0 document contains zero <p> cue elements"
            ]
            if fatal_violations:
                raise ValueError(f"Invalid TTML file {p.name}: {'; '.join(fatal_violations)}")
            return None
        return max(float(c["end"]) for c in cues)
    cues = parse_subtitles(p.read_text(encoding="utf-8"))
    if not cues:
        return None
    return max(float(c["end"]) for c in cues)


_TTML_1_0_NS = TTML_1_0_NAMESPACE
_TTML_1_0_TTP_NS = TTML_1_0_PARAMETER_NAMESPACE
_TTML_1_0_TTS_NS = TTML_1_0_STYLING_NAMESPACE
_XML_NS = "http://www.w3.org/XML/1998/namespace"
_TTML_BOM_ENCODINGS: tuple[tuple[tuple[bytes, ...], str], ...] = (
    ((b"\xff\xfe\x00\x00", b"\x00\x00\xfe\xff"), "utf-32"),
    ((b"\xff\xfe", b"\xfe\xff"), "utf-16"),
    ((b"\xef\xbb\xbf",), "utf-8-sig"),
    ((b"\x00\x00\x00<",), "utf-32-be"),
    ((b"<\x00\x00\x00",), "utf-32-le"),
    ((b"\x00<",), "utf-16-be"),
    ((b"<\x00",), "utf-16-le"),
)


def _decode_ttml_bytes_safe(raw: bytes) -> str:
    """Decode TTML bytes with BOM-aware UTF-8/UTF-16/UTF-32 handling, rejecting invalid encodings or NULs."""
    encoding = next((enc for prefixes, enc in _TTML_BOM_ENCODINGS if raw.startswith(prefixes)), "utf-8")
    text = raw.decode(encoding)
    if "\x00" in text:
        raise ValueError("TTML payload contains embedded NUL bytes")
    return text


_TTML_CLOCK_TIME_RE = re.compile(r"^(\d{2,}):(\d{2}):(\d{2})(?:\.(\d+))?$")


def parse_ttml_clock_seconds(raw: str) -> float:
    """Parse strict W3C TTML 1.0 Section 10.3.1 clock-time (``HH:MM:SS(.fraction)?``) to seconds."""
    norm = raw.strip()
    m = _TTML_CLOCK_TIME_RE.fullmatch(norm)
    if not m:
        raise ValueError(f"Invalid TTML 1.0 clock-time {raw!r} (expected HH:MM:SS[.fraction])")
    hours, minutes, seconds = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if minutes >= 60 or seconds >= 60:
        raise ValueError(f"Out-of-range TTML 1.0 clock-time {raw!r} (minutes and seconds must be < 60)")
    frac = float(f"0.{m.group(4)}") if m.group(4) is not None else 0.0
    return hours * 3600.0 + minutes * 60.0 + seconds + frac


def _extract_ttml_p_lines(p_el) -> list[str]:
    """Extract logical subtitle lines from a TTML <p> element split on <br/> tags."""
    parts: list[str] = []
    if p_el.text:
        parts.append(p_el.text)
    for child in p_el:
        local_tag = child.tag.rsplit("}", 1)[-1] if "}" in child.tag else child.tag
        if local_tag == "br":
            parts.append("\n")
        else:
            parts.append("".join(child.itertext()))
        if child.tail:
            parts.append(child.tail)
    joined = "".join(parts)
    return [ln.strip() for ln in joined.splitlines() if ln.strip()]


_TTML_1_0_NAMED_COLORS = frozenset({
    "transparent", "black", "silver", "gray", "white", "maroon", "red",
    "purple", "fuchsia", "magenta", "green", "lime", "olive", "yellow",
    "navy", "blue", "teal", "aqua", "cyan",
})
_TTML_HEX_COLOR_RE = re.compile(r"^#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{8})$")
_TTML_RGB_COLOR_RE = re.compile(r"^rgb\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$")
_TTML_RGBA_COLOR_RE = re.compile(r"^rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*\)$")
_TTML_1_0_UNICODE_BIDI_VALUES = frozenset({"normal", "embed", "bidiOverride"})


def is_valid_ttml_color(value: str) -> bool:
    """Validate a W3C TTML 1.0 Section 8.3.2 ``<color>`` value.

    Accepts ``#RRGGBB``, ``#RRGGBBAA``, TTML 1.0 named colors, ``rgb(0..255, ...)``,
    and ``rgba(0..255, ...)`` with 8-bit integer channels only (rejecting CSS float alpha).
    """
    text = str(value or "").strip()
    if not text:
        return False
    if text.lower() in _TTML_1_0_NAMED_COLORS or _TTML_HEX_COLOR_RE.match(text):
        return True
    for pat in (_TTML_RGB_COLOR_RE, _TTML_RGBA_COLOR_RE):
        m = pat.match(text)
        if m:
            return all(0 <= int(ch) <= 255 for ch in m.groups())
    return False


def _resolve_ttml_style_attrs(elem, styles_by_id: dict[str, dict[str, str]]) -> dict[str, str]:
    """Resolve whitespace-separated TTML ``style`` IDs and chained ``<style style="...">`` refs cycle-safely."""
    resolved: dict[str, str] = {}
    visiting: set[str] = set()

    def _apply_style_id(sid: str) -> None:
        if sid in visiting or sid not in styles_by_id:
            return
        visiting.add(sid)
        st_attrs = styles_by_id[sid]
        for parent_ref in str(st_attrs.get("style") or "").split():
            _apply_style_id(parent_ref)
        for k, v in st_attrs.items():
            if k != "style" and not k.endswith("}id") and k != "id":
                resolved[k] = v
        visiting.discard(sid)

    for ref in str(elem.attrib.get("style") or "").split():
        _apply_style_id(ref)
    for k, v in elem.attrib.items():
        if k != "style":
            resolved[k] = v
    return resolved


def _cap_validate_ttml_p_styles(root, styles_by_id: dict[str, dict[str, str]], *, bg_attr: str, bidi_attr: str, is_rtl: bool, errors: list[str]) -> None:
    """Validate non-inheritable tts:backgroundColor and tts:unicodeBidi on container and <p> elements."""
    for container_tag in ("body", "div"):
        for c_el in root.findall(f".//{{{_TTML_1_0_NS}}}{container_tag}"):
            c_attrs = _resolve_ttml_style_attrs(c_el, styles_by_id)
            if str(c_attrs.get(bg_attr) or "").strip():
                errors.append(
                    f"TTML_BODY_STYLE: <{container_tag}> must not set non-inheritable "
                    "tts:backgroundColor (attach to <p> cues instead)"
                )
            if str(c_attrs.get(bidi_attr) or "").strip():
                errors.append(
                    f"TTML_BODY_STYLE: <{container_tag}> must not set non-inheritable "
                    "tts:unicodeBidi (W3C TTML 1.0 restricts tts:unicodeBidi to <p>/<span>)"
                )

    missing_p_bg: list[int] = []
    missing_p_bidi: list[int] = []
    bad_rtl_p_bidi: list[int] = []
    for idx, p_el in enumerate(root.findall(f".//{{{_TTML_1_0_NS}}}p"), start=1):
        p_attrs = _resolve_ttml_style_attrs(p_el, styles_by_id)
        if not str(p_attrs.get(bg_attr) or "").strip():
            missing_p_bg.append(idx)
        bidi_val = str(p_attrs.get(bidi_attr) or "").strip()
        if not bidi_val:
            missing_p_bidi.append(idx)
        elif is_rtl and bidi_val not in ("embed", "bidiOverride"):
            bad_rtl_p_bidi.append(idx)

    for bucket, msg_tpl in (
        (missing_p_bg, "TTML_P_STYLE: {n} <p> cue(s) (e.g. #{s}) missing resolved tts:backgroundColor"),
        (missing_p_bidi, "TTML_P_STYLE: {n} <p> cue(s) (e.g. #{s}) missing resolved tts:unicodeBidi"),
        (bad_rtl_p_bidi, "TTML_UNICODE_BIDI: {n} RTL <p> cue(s) (e.g. #{s}) require tts:unicodeBidi='embed' or 'bidiOverride'"),
    ):
        if bucket:
            errors.append(msg_tpl.format(n=len(bucket), s=", ".join(str(i) for i in bucket[:5])))


def validate_ttml_styles(root, *, lang: str = "", expected_direction: str | None = None) -> list[str]:
    """Canonical W3C TTML 1.0 element-scoped style validator for ``tts:direction``, ``tts:color``, ``tts:backgroundColor``, and ``tts:unicodeBidi``."""
    errors: list[str] = []
    dir_attr, bg_attr, bidi_attr = f"{{{_TTML_1_0_TTS_NS}}}direction", f"{{{_TTML_1_0_TTS_NS}}}backgroundColor", f"{{{_TTML_1_0_TTS_NS}}}unicodeBidi"
    xml_id_attr = f"{{{_XML_NS}}}id"
    color_attrs = (("tts:color", f"{{{_TTML_1_0_TTS_NS}}}color"), ("tts:backgroundColor", bg_attr))
    styles = root.findall(f".//{{{_TTML_1_0_NS}}}style")
    styles_by_id = {sid: dict(st.attrib) for st in styles if (sid := str(st.attrib.get(xml_id_attr) or st.attrib.get("id") or "").strip())}
    directions = [str(st.attrib.get(dir_attr) or "").strip().lower() for st in styles if dir_attr in st.attrib]
    exp_dir = str(expected_direction or "").strip().lower()
    is_rtl = exp_dir == "rtl" or (not exp_dir and str(lang or "").strip().lower().startswith(TTML_RTL_LANGUAGES))
    if exp_dir:
        if exp_dir not in directions:
            errors.append(f"TTML_DIRECTION: missing <style tts:direction={exp_dir!r}> (found {directions!r})")
    elif is_rtl and "rtl" not in directions:
        errors.append(f"TTML_DIRECTION: RTL language {lang!r} requires tts:direction='rtl'")
    for elem in root.iter():
        for attr_label, attr_key in color_attrs:
            if attr_key in elem.attrib and not is_valid_ttml_color(raw_col := str(elem.attrib.get(attr_key) or "")):
                errors.append(f"TTML_COLOR: invalid W3C TTML 1.0 {attr_label}={raw_col!r} (expected #RRGGBB, #RRGGBBAA, named color, or 0..255 integer rgb/rgba)")
        if bidi_attr in elem.attrib:
            raw_bidi = str(elem.attrib.get(bidi_attr) or "").strip()
            if raw_bidi.lower() == "isolate":
                errors.append("TTML_UNICODE_BIDI: tts:unicodeBidi='isolate' is forbidden in W3C TTML 1.0 (use 'embed' or 'bidiOverride')")
            elif raw_bidi not in _TTML_1_0_UNICODE_BIDI_VALUES:
                errors.append(f"TTML_UNICODE_BIDI: invalid tts:unicodeBidi={raw_bidi!r} (expected 'normal', 'embed', or 'bidiOverride')")
    _cap_validate_ttml_p_styles(root, styles_by_id, bg_attr=bg_attr, bidi_attr=bidi_attr, is_rtl=is_rtl, errors=errors)
    return errors


_TTML_REGION_PCT_PAIR_RE = re.compile(r"^\s*([0-9]+(?:\.[0-9]+)?)%\s+([0-9]+(?:\.[0-9]+)?)%\s*$")


def _decode_ttml_input_safe(xml_input: str | bytes | bytearray | Path) -> str:
    """Decode a TTML XML payload from ``Path``, ``bytes``, ``bytearray``, or ``str`` safely."""
    if isinstance(xml_input, Path):
        return _decode_ttml_bytes_safe(xml_input.read_bytes())
    if isinstance(xml_input, (bytes, bytearray)):
        return _decode_ttml_bytes_safe(bytes(xml_input))
    if isinstance(xml_input, str):
        if "\x00" in xml_input:
            raise ValueError("TTML payload contains embedded NUL bytes")
        return xml_input
    raise ValueError(f"Unsupported TTML payload type: {type(xml_input).__name__}")


def _cap_validate_ttml_regions(root, violations: list[str]) -> None:
    """Validate TTML 1.0 <region> origin/extent safe margins (10% left/right/bottom)."""
    for r_idx, r_el in enumerate(root.findall(f".//{{{_TTML_1_0_NS}}}region"), 1):
        origin_raw = r_el.attrib.get(f"{{{_TTML_1_0_TTS_NS}}}origin", "")
        extent_raw = r_el.attrib.get(f"{{{_TTML_1_0_TTS_NS}}}extent", "")
        if not (origin_raw and extent_raw):
            continue
        m_o = _TTML_REGION_PCT_PAIR_RE.match(origin_raw)
        m_e = _TTML_REGION_PCT_PAIR_RE.match(extent_raw)
        if not (m_o and m_e):
            continue
        ox, oy = float(m_o.group(1)), float(m_o.group(2))
        ew, eh = float(m_e.group(1)), float(m_e.group(2))
        if ox < 10.0 - 1e-6:
            violations.append(f"region {r_idx}: tts:origin x={ox:g}% < 10% left safe margin")
        if ox + ew > 90.0 + 1e-6:
            violations.append(f"region {r_idx}: tts:origin_x + extent_w = {ox + ew:g}% > 90% right safe margin")
        if oy + eh > 90.0 + 1e-6:
            violations.append(f"region {r_idx}: tts:origin_y + extent_h = {oy + eh:g}% > 90% bottom safe margin")


def _cap_validate_ttml_cues(root, *, parse_cues: bool, require_rtl_marks: bool, violations: list[str]) -> tuple[list, list[dict]]:
    """Validate TTML 1.0 <p> cue elements for timing and Arabic RTL BiDi marks."""
    p_elements = root.findall(f".//{{{_TTML_1_0_NS}}}p")
    parsed_cues: list[dict] = []
    if not p_elements:
        violations.append("TTML 1.0 document contains zero <p> cue elements")
    for idx, p_el in enumerate(p_elements, 1):
        begin_raw, end_raw = p_el.attrib.get("begin"), p_el.attrib.get("end")
        if not begin_raw or not end_raw:
            violations.append(f"cue {idx}: missing begin/end attributes")
            continue
        try:
            start_s = parse_ttml_clock_seconds(begin_raw)
            end_s = parse_ttml_clock_seconds(end_raw)
        except ValueError as exc:
            violations.append(f"cue {idx}: TTML_CUE_TIMING: {exc}")
            continue
        if start_s >= end_s:
            violations.append(
                f"cue {idx}: TTML_CUE_TIMING: begin ({begin_raw!r}) must be strictly less than end ({end_raw!r})"
            )
        if parse_cues:
            parsed_cues.append({"start": start_s, "end": end_s, "lines": _extract_ttml_p_lines(p_el)})
        if require_rtl_marks:
            text = "".join(p_el.itertext())
            if contains_arabic(text) and not has_valid_rtl_marks(text):
                violations.append(f"cue {idx}: Arabic cue missing valid RTL BiDi marks/isolates")
    return p_elements, parsed_cues


def parse_ttml_root_safe(xml_input: str | bytes | bytearray | Path) -> ET.Element:
    """Safely decode, reject XML DOCTYPE/ENTITY declarations, and parse a TTML XML root element."""
    xml_str = _decode_ttml_input_safe(xml_input)
    if re.search(r"<!\s*(?:DOCTYPE|ENTITY)\b", xml_str, re.IGNORECASE):
        raise ValueError("security violation: XML DOCTYPE/ENTITY declarations are forbidden in TTML")
    return ET.fromstring(xml_str)


def validate_ttml_xml(
    xml_input: str | bytes | bytearray | Path, *, require_rtl_marks: bool = True, require_time_base: bool = False,
    expected_language: str | None = None, expected_direction: str | None = None, check_regions: bool = True, parse_cues: bool = False,
) -> dict:
    """Canonical W3C TTML 1.0 XML validator shared across captions, publishing, and QC."""
    def _fail(msg: str) -> dict:
        return {"ok": False, "ttml_version": None, "namespace": None, "language": "", "cue_count": 0, "cues": [], "p_elements": [], "violations": [msg]}

    try:
        root = parse_ttml_root_safe(xml_input)
    except ET.ParseError as exc:
        return _fail(f"invalid XML: {exc}")
    except (OSError, UnicodeDecodeError, ValueError) as exc:
        msg = str(exc)
        return _fail(msg if msg.startswith("security violation:") else f"invalid XML encoding: {exc}")

    violations: list[str] = []
    expected_root = f"{{{_TTML_1_0_NS}}}tt"
    if root.tag != expected_root:
        violations.append(f"root element must be TTML 1.0 <tt>, got {root.tag!r}")
    lang = str(root.attrib.get(f"{{{_XML_NS}}}lang") or "").strip()
    if not lang:
        violations.append("missing xml:lang attribute on <tt>")
    elif expected_language:
        exp_lang, actual_lang = expected_language.strip().lower(), lang.lower()
        if actual_lang != exp_lang and not actual_lang.startswith(f"{exp_lang}-"):
            violations.append(f"xml:lang must match {expected_language!r}, got {actual_lang!r}")
    if require_time_base and (time_base := str(root.attrib.get(f"{{{_TTML_1_0_TTP_NS}}}timeBase") or "").strip().lower()) != "media":
        violations.append(f"TTML_TIMEBASE: expected ttp:timeBase='media' (namespace {_TTML_1_0_TTP_NS}), got {time_base!r}")

    violations.extend(validate_ttml_styles(root, lang=lang, expected_direction=expected_direction))
    if check_regions:
        _cap_validate_ttml_regions(root, violations)
    p_elements, parsed_cues = _cap_validate_ttml_cues(root, parse_cues=parse_cues, require_rtl_marks=require_rtl_marks, violations=violations)
    return {
        "ok": not violations, "ttml_version": TTML_1_0_VERSION if root.tag == expected_root else None,
        "namespace": _TTML_1_0_NS if root.tag == expected_root else None, "language": lang,
        "cue_count": len(p_elements), "cues": parsed_cues, "p_elements": p_elements, "violations": violations,
    }


def _validate_ttml_file(path: Path, *, check_regions: bool = True, **validate_kwargs):
    """Safely parse and validate a W3C TTML 1.0 XML caption file via canonical ``validate_ttml_xml``."""
    rep = validate_ttml_xml(path, require_rtl_marks=False, require_time_base=True, check_regions=check_regions, parse_cues=True)
    problems: list[tuple[int, str]] = [(0, v) for v in rep["violations"]]
    cues: list[dict] = rep["cues"]
    if cues:
        problems.extend(validate(cues, **validate_kwargs))
    return cues, problems


def validate_file(
    path,
    max_cpl=42,
    max_cps=17.0,
    min_dur=5 / 6,
    max_dur=7.0,
    gap=0.083,
    require_rtl_marks=True,
    check_line_end=True,
    check_regions: bool = True,
    shot_cuts=None,
    max_total_s: float | None = None,
):
    """Parse and validate an existing SRT, WebVTT, or TTML 1.0 file against caption rules."""
    p = Path(path)
    kw = dict(
        max_cpl=max_cpl, max_cps=max_cps, min_dur=min_dur, max_dur=max_dur,
        gap=gap, require_rtl_marks=require_rtl_marks, check_line_end=check_line_end,
        shot_cuts=shot_cuts, max_total_s=max_total_s,
    )
    if p.suffix.lower() == ".ttml":
        return _validate_ttml_file(p, check_regions=check_regions, **kw)
    raw_text = p.read_text(encoding="utf-8")
    cues = parse_subtitles(raw_text)
    problems = validate(cues, **kw)
    if p.suffix.lower() == ".vtt":
        problems.extend(_validate_vtt_cue_payloads(raw_text))
        if check_regions:
            lines = [ln.rstrip("\r") for ln in raw_text.splitlines()]
            idx = 1
            while idx < len(lines) and lines[idx].strip() != "":
                idx += 1
            timing_lines = [ln.strip() for ln in lines[idx:] if _TS_RE.search(ln.strip())]
            problems.extend(_validate_vtt_cue_settings(timing_lines))
    return cues, problems


def ts(t, sep):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def write_srt(cues, path):
    out = [
        f"{i}\n{ts(c['start'], ',')} --> {ts(c['end'], ',')}\n" + "\n".join(c["lines"]) + "\n"
        for i, c in enumerate(cues, 1)
    ]
    atomic_write_text(path, "\n".join(out), encoding="utf-8")


def write_vtt(
    cues,
    path,
    language: str = "ar",
    *,
    include_style: bool = True,
    cue_settings: str = WEBVTT_CUE_SETTINGS,
    end_screen_start_s: float | None = None,
    top_cue_settings: str = WEBVTT_TOP_CUE_SETTINGS,
):
    header = f"WEBVTT\nKind: captions\nLanguage: {language}\n"
    blocks = [header]
    if include_style:
        blocks.append(webvtt_style_block(language))
    settings_suffix = f" {cue_settings.strip()}" if cue_settings and cue_settings.strip() else ""
    top_suffix = f" {top_cue_settings.strip()}" if top_cue_settings and top_cue_settings.strip() else ""
    for c in cues:
        use_top = end_screen_start_s is not None and float(c["end"]) > end_screen_start_s
        suffix = top_suffix if use_top else settings_suffix
        escaped_lines = [escape_vtt_cue_text(str(ln)) for ln in c["lines"]]
        blocks.append(f"{ts(c['start'], '.')} --> {ts(c['end'], '.')}{suffix}\n" + "\n".join(escaped_lines) + "\n")
    atomic_write_text(path, "\n".join(blocks), encoding="utf-8")


def ttml_font_family_for_language(language: str = "ar") -> str:
    """Return language-aware TTML font family (Noto Kufi Arabic for RTL, Latin sans-serif for LTR)."""
    lang = str(language or "ar").strip().lower()
    return TTML_RTL_FONT_FAMILY if lang.startswith(TTML_RTL_LANGUAGES) else TTML_LTR_FONT_FAMILY


def render_ttml_xml(
    cues,
    *,
    language: str = "ar",
    direction: str | None = None,
    apply_rtl: bool = True,
    end_screen_start_s: float | None = None,
) -> str:
    """Render cues to YouTube-compatible TTML 1.0 XML with language-aware fonts and RTL BiDi isolates."""
    lang = str(language or "ar").strip()
    is_rtl = (direction or ("rtl" if lang.lower().startswith(TTML_RTL_LANGUAGES) else "ltr")).strip().lower()
    text_dir = "rtl" if is_rtl == "rtl" else "ltr"
    unicode_bidi = "embed" if text_dir == "rtl" else "normal"
    font_family = _xml_escape(ttml_font_family_for_language(lang), {'"': "&quot;"})
    layout_lines = [
        '      <region xml:id="bottomRegion"',
        '              tts:origin="10% 75%"',
        '              tts:extent="80% 15%"',
        '              tts:displayAlign="after"/>',
    ]
    if end_screen_start_s is not None:
        layout_lines.extend([
            '      <region xml:id="topRegion"',
            '              tts:origin="10% 10%"',
            '              tts:extent="80% 15%"',
            '              tts:displayAlign="before"/>',
        ])
    lines_out = [
        '<?xml version="1.0" encoding="UTF-8"?>',
        f'<tt xmlns="{TTML_1_0_NAMESPACE}"',
        f'    xmlns:ttp="{TTML_1_0_PARAMETER_NAMESPACE}"',
        f'    xmlns:tts="{TTML_1_0_STYLING_NAMESPACE}"',
        f'    xml:lang="{_xml_escape(lang)}"',
        '    ttp:timeBase="media">',
        "  <head>",
        "    <styling>",
        '      <style xml:id="bodyStyle"',
        f'             tts:fontFamily="{font_family}"',
        '             tts:color="#F4F6FA"',
        '             tts:textAlign="center"',
        f'             tts:direction="{text_dir}"/>',
        '      <style xml:id="defaultStyle"',
        '             tts:backgroundColor="rgba(10, 14, 24, 217)"',
        f'             tts:unicodeBidi="{unicode_bidi}"/>',
        "    </styling>",
        "    <layout>",
        *layout_lines,
        "    </layout>",
        "  </head>",
        '  <body region="bottomRegion" style="bodyStyle">',
        "    <div>",
    ]
    for c in cues:
        begin = ts(c["start"], ".")
        end = ts(c["end"], ".")
        raw_lines = [apply_rtl_marks(ln) if (apply_rtl and text_dir == "rtl") else ln for ln in c["lines"]]
        escaped = "<br/>".join(_xml_escape(ln) for ln in raw_lines)
        region_attr = ' region="topRegion"' if (end_screen_start_s is not None and float(c["end"]) > end_screen_start_s) else ""
        lines_out.append(f'      <p begin="{begin}" end="{end}"{region_attr} style="defaultStyle">{escaped}</p>')
    lines_out.extend(["    </div>", "  </body>", "</tt>", ""])
    return "\n".join(lines_out)


def _infer_end_screen_start_from_vtt(vtt_path: Path) -> float | None:
    """Infer end-screen threshold from a sibling WebVTT file that already marks top safe-margin cues."""
    if not vtt_path.is_file():
        return None
    vtt_line_re = re.compile(r"^\d{2}:\d{2}:\d{2}\.\d{3}\s+-->\s+(\d{2}:\d{2}:\d{2}\.\d{3})(.*)$")
    last_bottom_end: float | None = None
    first_top_end: float | None = None
    for ln in vtt_path.read_text(encoding="utf-8").splitlines():
        m = vtt_line_re.match(ln.strip())
        if not m:
            continue
        end_s = parse_ttml_clock_seconds(m.group(1))
        if "line:10%,start" in m.group(2):
            if first_top_end is None:
                first_top_end = end_s
        elif first_top_end is None:
            last_bottom_end = end_s
    if first_top_end is None:
        return None
    return last_bottom_end if last_bottom_end is not None else max(0.0, first_top_end - 1e-3)


def write_ttml(
    cues,
    path,
    *,
    language: str = "ar",
    direction: str | None = None,
    apply_rtl: bool = True,
    end_screen_start_s: float | None = None,
) -> Path:
    """Write YouTube-compatible TTML 1.0 XML timed-text file with language-aware fonts and RTL BiDi isolates."""
    out_p = Path(path)
    eff_start = end_screen_start_s if end_screen_start_s is not None else _infer_end_screen_start_from_vtt(out_p.with_suffix(".vtt"))
    xml = render_ttml_xml(
        cues, language=language, direction=direction, apply_rtl=apply_rtl, end_screen_start_s=eff_start,
    )
    atomic_write_text(out_p, xml, encoding="utf-8")
    return out_p


def main(argv=None):
    a = argparse.ArgumentParser()
    src = a.add_mutually_exclusive_group(required=True)
    src.add_argument("--words", help="Word timestamps JSON (WhisperX / forced alignment)")
    src.add_argument("--validate", help="Existing SRT or WebVTT file to validate for Netflix Arabic compliance")
    a.add_argument("--srt", help="Output SRT file path")
    a.add_argument("--vtt", help="Output WebVTT file path")
    a.add_argument("--ttml", help="Optional output YouTube-compatible TTML 1.0 XML file path")
    a.add_argument("--language", default="ar", help="WebVTT/TTML Language header (default: ar)")
    a.add_argument("--max-cpl", type=int, default=42)
    a.add_argument("--max-cps", type=float, default=17.0, help="Maximum characters per second (default: 17.0)")
    a.add_argument("--shot-cuts", default=None, help="Optional shot-cut timestamps (JSON file path or comma-separated seconds)")
    a.add_argument(
        "--episode",
        default=None,
        help="Optional episode slug or directory to auto-load shot cuts when --shot-cuts is omitted",
    )
    a.add_argument("--no-rtl-marks", action="store_true", help="Disable automatic RTL directional mark injection/checking")
    args = a.parse_args(argv)

    require_rtl = not args.no_rtl_marks
    cuts = parse_shot_cuts_arg(args.shot_cuts) if args.shot_cuts else None
    if cuts is None and args.episode:
        from pipeline.shot_discovery import extract_episode_shot_cuts

        ep_cuts = extract_episode_shot_cuts(args.episode)
        cuts = ep_cuts if ep_cuts else None
    if args.validate:
        cues, problems = validate_file(
            args.validate,
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            require_rtl_marks=require_rtl,
            check_line_end=True,
            shot_cuts=cuts,
        )
    else:
        cues = build_cues(
            load_words(args.words),
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            apply_rtl=require_rtl,
            shot_cuts=cuts,
        )
        problems = validate(
            cues,
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            require_rtl_marks=require_rtl,
            shot_cuts=cuts,
        )
        if args.srt:
            write_srt(cues, args.srt)
        if args.vtt:
            write_vtt(cues, args.vtt, language=args.language)
        if args.ttml:
            write_ttml(cues, args.ttml, language=args.language, apply_rtl=require_rtl)

    print(f"{len(cues)} cues, {len(problems)} rule violations")
    for i, p in problems[:20]:
        print(f"  cue {i}: {p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
