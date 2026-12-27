#!/usr/bin/env python3
"""Arabic voiceover alignment and chapter window anchoring for the Manim pipeline.

Improvements over template/scripts/align_sentences.py:
  - Explicit Arabic punctuation stripping (`،`, `؛`, `؟`, `«»`, `…`, tatweel, BiDi marks)
  - Full Arabic orthographic folding (`أإآٱ -> ا`, `ة -> ه`, `ىئ -> ي`, `ؤ -> و`, Iraqi/Farsi variants)
  - Arabic-Indic / Extended Arabic-Indic digit normalization (`٠-٩`, `۰-۹` -> `0-9`)
  - Accurate chapter window anchoring (`anchor_chapter_windows`) using actual aligned
    sentence timestamps rather than crude cue-count scaling.
"""
from __future__ import annotations

import argparse
import difflib
import json
import re
import sys
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path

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


def anchor_chapter_windows(
    ledger_or_sentences: Mapping[str, object] | Sequence[Mapping[str, object]],
    chapters: Sequence[Mapping[str, object]],
    total_duration: float | None = None,
) -> list[dict[str, object]]:
    """Anchor chapter `[start, end]` windows to actual aligned sentence timestamps.

    Instead of crudely scaling chapter durations proportionally by cue count, each chapter
    is anchored to the first aligned sentence belonging to that chapter (specified via
    `sentence_indices`, `sentence_range` / `start_sentence`+`end_sentence`, or matched
    `anchor_phrase` tokens). Only chapters with no aligned sentence anchors fall back to
    character-weighted interpolation between adjacent anchored chapter boundaries.
    """
    if isinstance(ledger_or_sentences, Mapping):
        rows = list(ledger_or_sentences.get("sentences") or [])  # type: ignore[arg-type]
        dur = (
            float(total_duration)
            if total_duration is not None
            else float(ledger_or_sentences.get("audio_duration") or (rows[-1]["end"] if rows else 0.0))
        )
    else:
        rows = list(ledger_or_sentences)
        dur = (
            float(total_duration)
            if total_duration is not None
            else (float(rows[-1]["end"]) if rows else 0.0)
        )

    if not chapters:
        return []

    n_ch = len(chapters)
    n_rows = len(rows)

    # Pre-normalize every sentence row ONCE before the chapter loop so char-weight
    # lookups and phrase-based anchoring avoid repeated per-chapter regex normalization.
    norm_texts: list[str] = []
    row_char_weights: list[int] = []
    for row in rows:
        raw_text = str(row.get("text", ""))
        norm_text = normalize_arabic_token(raw_text)
        norm_texts.append(norm_text)
        row_char_weights.append(len(norm_text or raw_text))

    # Build an inverted token -> row-indices index only when at least one chapter
    # resolves via phrase matching (`anchor_phrase` / `text`).
    needs_phrase_index = any(
        not (
            ("sentence_indices" in ch and ch["sentence_indices"] is not None)
            or ("sentence_range" in ch and ch["sentence_range"] is not None)
            or ("start_sentence" in ch)
        )
        for ch in chapters
    )
    token_to_rows: dict[str, list[int]] = {}
    if needs_phrase_index:
        for ri, norm_text in enumerate(norm_texts):
            if not norm_text:
                continue
            for tok in set(norm_text.split()):
                postings = token_to_rows.get(tok)
                if postings is None:
                    token_to_rows[tok] = [ri]
                else:
                    postings.append(ri)

    def _resolve_indices(ch: Mapping[str, object]) -> list[int]:
        if "sentence_indices" in ch and ch["sentence_indices"] is not None:
            return [int(i) for i in ch["sentence_indices"] if 0 <= int(i) < n_rows]  # type: ignore[union-attr]
        if "sentence_range" in ch and ch["sentence_range"] is not None:
            lo, hi = ch["sentence_range"]  # type: ignore[misc]
            return [i for i in range(max(0, int(lo)), min(n_rows, int(hi)))]
        if "start_sentence" in ch:
            lo = int(ch["start_sentence"])  # type: ignore[arg-type]
            hi = int(ch.get("end_sentence", lo + 1))  # type: ignore[arg-type]
            return [i for i in range(max(0, lo), min(n_rows, hi))]
        phrase = str(ch.get("anchor_phrase") or ch.get("text") or "").strip()
        if phrase:
            target_toks = normalize_arabic_token(phrase).split()
            n_target = len(target_toks)
            if n_target:
                counts: Counter[int] = Counter()
                for tok in target_toks:
                    postings = token_to_rows.get(tok)
                    if postings is not None:
                        counts.update(postings)
                if counts:
                    best_hits = max(counts.values())
                    if best_hits * 2 >= n_target:
                        best_idx = min(ri for ri, hits in counts.items() if hits == best_hits)
                        return [best_idx]
        return []

    raw_starts: list[float | None] = [None] * n_ch
    anchored_flags: list[bool] = [False] * n_ch
    char_weights: list[int] = [1] * n_ch

    for ci, ch in enumerate(chapters):
        indices = _resolve_indices(ch)
        if indices:
            # Prefer the first non-interpolated (matched) sentence in the chapter; if first sentence
            # is matched use it directly, otherwise use earliest matched sentence or first sentence.
            first_idx = indices[0]
            first_row = rows[first_idx]
            has_match = any(int(rows[i].get("matched_words", 0)) > 0 for i in indices)
            if has_match or not bool(first_row.get("interpolated", False)):
                raw_starts[ci] = float(first_row["start"])
                anchored_flags[ci] = True
            char_weights[ci] = max(1, sum(row_char_weights[i] for i in indices))
        else:
            fallback_text = str(ch.get("anchor_phrase") or ch.get("text") or "")
            char_weights[ci] = max(1, len(normalize_arabic_token(fallback_text) or fallback_text))

    # Ensure chapter 0 starts at 0.0 (or its anchored start if explicitly > 0)
    if raw_starts[0] is None:
        raw_starts[0] = 0.0

    # Interpolate any unanchored chapters between nearest anchored boundaries by character weight
    known = [i for i, s in enumerate(raw_starts) if s is not None]
    anchors = [(i, float(raw_starts[i])) for i in known] + [(n_ch, dur)]
    for (i0, t0), (i1, t1) in zip(anchors, anchors[1:]):
        gap = list(range(i0 + 1, i1))
        if not gap:
            continue
        total_w = char_weights[i0] + sum(char_weights[g] for g in gap)
        acc = char_weights[i0]
        for g in gap:
            raw_starts[g] = t0 + (t1 - t0) * (acc / max(1, total_w))
            acc += char_weights[g]

    starts = [max(0.0, min(dur, float(s if s is not None else 0.0))) for s in raw_starts]
    for i in range(1, n_ch):
        if starts[i] <= starts[i - 1]:
            starts[i] = min(dur, starts[i - 1] + 0.001)

    windows: list[dict[str, object]] = []
    for ci, ch in enumerate(chapters):
        ch_id = str(ch.get("chapter_id") or f"ch{ci + 1:02d}")
        s_t = round(starts[ci], 3)
        e_t = round(starts[ci + 1] if ci + 1 < n_ch else dur, 3)
        windows.append({
            "chapter_id": ch_id,
            "start": s_t,
            "end": e_t,
            "duration": round(max(0.0, e_t - s_t), 3),
            "anchored": anchored_flags[ci],
        })
    return windows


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
    Path(a.out).write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")


if __name__ == "__main__":
    main()
