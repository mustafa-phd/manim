#!/usr/bin/env python3
"""Arabic voiceover alignment for the Manim pipeline.

Improvements over template/scripts/align_sentences.py:
  - Explicit Arabic punctuation stripping (`،`, `؛`, `؟`, `«»`, `…`, tatweel, BiDi marks)
  - Full Arabic orthographic folding (`أإآٱ -> ا`, `ة -> ه`, `ىئ -> ي`, `ؤ -> و`, Iraqi/Farsi variants)
  - Arabic-Indic / Extended Arabic-Indic digit normalization (`٠-٩`, `۰-۹` -> `0-9`)
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path

try:
    from pipeline.common import _atomic_write_text
except ImportError:
    from common import _atomic_write_text  # type: ignore[no-redef]

_DIACRITICS_AND_CONTROL = re.compile(
    r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\u2066-\u2069\uFEFF]"
)
_ARABIC_PUNCT = re.compile(r"[،؛؟«»…–—ـ\u060C\u061B\u061F\u066A-\u066D]")
_PUNCT_AND_UNDERSCORE = re.compile(r"[^\w\s]|_", re.UNICODE)
_STRIP_CHARS = (
    "".join(chr(c) for c in range(0x0610, 0x061B))
    + "".join(chr(c) for c in range(0x064B, 0x0660))
    + "\u0670"
    + "".join(chr(c) for c in range(0x06D6, 0x06EE))
    + "\u0640"
    + "".join(chr(c) for c in range(0x200B, 0x2010))
    + "".join(chr(c) for c in range(0x202A, 0x202F))
    + "".join(chr(c) for c in range(0x2066, 0x206A))
    + "\uFEFF"
    + "،؛؟«»…–—ـ\u060C\u061B\u061F"
    + "".join(chr(c) for c in range(0x066A, 0x066E))
)
_ORTHO_MAP = str.maketrans({
    **{ch: None for ch in _STRIP_CHARS},
    "أ": "ا",
    "إ": "ا",
    "آ": "ا",
    "ٱ": "ا",
    "ى": "ي",
    "ئ": "ي",
    "ی": "ي",
    "ؤ": "و",
    "ة": "ه",
    "گ": "ك",
    "ک": "ك",
    "ڤ": "ف",
    "پ": "ب",
    "چ": "ج",
    "٠": "0",
    "١": "1",
    "٢": "2",
    "٣": "3",
    "٤": "4",
    "٥": "5",
    "٦": "6",
    "٧": "7",
    "٨": "8",
    "٩": "9",
    "۰": "0",
    "۱": "1",
    "۲": "2",
    "۳": "3",
    "۴": "4",
    "۵": "5",
    "۶": "6",
    "۷": "7",
    "۸": "8",
    "۹": "9",
})


def normalize_arabic_token(word: str) -> str:
    """Normalize an Arabic/Latin token for robust ASR-to-script alignment.

    Strips Arabic diacritics, tatweel, BiDi control marks, and Arabic punctuation (`،؛؟`),
    folds alef (`أإآٱ -> ا`), ta marbuta (`ة -> ه`), alef maqsura (`ى -> ي`), Iraqi/Farsi
    consonants, and Arabic-Indic numerals to canonical forms.
    """
    if not word:
        return ""
    cleaned = str(word).translate(_ORTHO_MAP).lower()
    if not cleaned or cleaned.isalnum():
        return cleaned
    return _PUNCT_AND_UNDERSCORE.sub("", cleaned).strip()


def normalize(word: str) -> str:
    """Alias for `normalize_arabic_token` matching template/scripts/align_sentences.py API."""
    return normalize_arabic_token(word)


def load_words(path: str | Path) -> list[dict[str, object]]:
    """Load word-level timestamps from WhisperX / faster-whisper / CTC JSON."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    words = [w for w in data if "start" in w and str(w.get("word", "")).strip()]
    return [
        {
            "word": str(w["word"]).strip(),
            "start": float(w["start"]),
            "end": float(w.get("end", w["start"])),
        }
        for w in words
    ]


def align(
    sentences: Sequence[str],
    words: Sequence[Mapping[str, object]],
    audio_duration: float,
) -> list[dict[str, object]]:
    """Align script sentences onto ASR word timestamps using normalized Arabic tokens."""
    if not sentences:
        return []

    script_tokens: list[str] = []
    owner: list[int] = []
    for si, s in enumerate(sentences):
        for tok in str(s).split():
            n = normalize_arabic_token(tok)
            if n:
                script_tokens.append(n)
                owner.append(si)

    asr_tokens = [normalize_arabic_token(str(w["word"])) for w in words]
    sm = difflib.SequenceMatcher(a=script_tokens, b=asr_tokens, autojunk=False)
    mapped: dict[int, int] = {}
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            mapped[blk.a + k] = blk.b + k

    # Near-matches inside non-matching blocks (equal-length replace runs)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and (i2 - i1) == (j2 - j1):
            for k in range(i2 - i1):
                if difflib.SequenceMatcher(a=script_tokens[i1 + k], b=asr_tokens[j1 + k]).ratio() >= 0.6:
                    mapped[i1 + k] = j1 + k

    n_sent = len(sentences)
    starts: list[float | None] = [None] * n_sent
    matched: list[int] = [0] * n_sent
    interp: list[bool] = [False] * n_sent
    first_tok: dict[int, int] = {}

    for ti, si in enumerate(owner):
        first_tok.setdefault(si, ti)
        if ti in mapped:
            matched[si] += 1

    for si in range(n_sent):
        if si not in first_tok:
            continue
        for ti in range(first_tok[si], len(owner)):
            if owner[ti] != si:
                break
            if ti in mapped:
                starts[si] = float(words[mapped[ti]]["start"])
                break

    # Character-weighted interpolation between nearest anchored sentences
    known = [i for i, s in enumerate(starts) if s is not None]
    lead = float(words[0]["start"]) if words else 0.0
    anchors = [(-1, 0.0)] + [(i, float(starts[i])) for i in known] + [(n_sent, float(audio_duration))]
    for (i0, t0), (i1, t1) in zip(anchors, anchors[1:]):
        gap = list(range(i0 + 1, i1))
        if not gap:
            continue
        weights = [max(1, len(normalize_arabic_token(str(sentences[g])) or str(sentences[g]))) for g in gap]
        prev_w = (
            max(1, len(normalize_arabic_token(str(sentences[i0])) or str(sentences[i0])))
            if i0 >= 0
            else 0
        )
        total = sum(weights) + prev_w
        acc = prev_w
        for g, wt in zip(gap, weights):
            starts[g] = t0 + (t1 - t0) * acc / total if i0 >= 0 else lead
            interp[g] = True
            acc += wt

    final_starts: list[float] = [float(s if s is not None else 0.0) for s in starts]
    for i in range(1, len(final_starts)):
        if final_starts[i] <= final_starts[i - 1]:
            final_starts[i] = final_starts[i - 1] + 0.001
            interp[i] = True

    ends = final_starts[1:] + [float(audio_duration)]
    return [
        {
            "text": str(s),
            "start": round(a, 3),
            "end": round(b, 3),
            "matched_words": m,
            "interpolated": it,
        }
        for s, a, b, m, it in zip(sentences, final_starts, ends, matched, interp)
    ]


def main(argv: Sequence[str] | None = None) -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--audio-duration", type=float, required=True)
    ap.add_argument("--out", default="ledger.json")
    a = ap.parse_args(argv)
    lines = [ln for ln in Path(a.script).read_text(encoding="utf-8").splitlines() if ln.strip()]
    sentences = [ln.split("\t")[0].strip() for ln in lines]
    keys = [ln.split("\t")[1].strip() if "\t" in ln else None for ln in lines]
    words = load_words(a.words)
    if not words:
        sys.exit("no timestamped words found")
    rows = align(sentences, words, a.audio_duration)
    for r, k in zip(rows, keys):
        if k:
            r["key"] = k
    ledger = {"audio_duration": a.audio_duration, "starts": [r["start"] for r in rows], "sentences": rows}
    _atomic_write_text(a.out, json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
