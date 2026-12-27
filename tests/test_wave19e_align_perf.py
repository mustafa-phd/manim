"""Wave 19E: Unit parity and performance tests for `pipeline.align.anchor_chapter_windows`."""
from __future__ import annotations

import re
import subprocess
import sys
import time
from collections.abc import Mapping, Sequence
from pathlib import Path

from pipeline import align

REPO_ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Verbatim baseline reference implementation (pre-optimization) for parity
# and speedup comparisons.
# ---------------------------------------------------------------------------

_REF_DIACRITICS = re.compile(
    r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640\u200B-\u200F\u202A-\u202E\u2066-\u2069\uFEFF]"
)
_REF_ARABIC_PUNCT = re.compile(r"[،؛؟«»…–—ـ\u060C\u061B\u061F\u066A-\u066D]")
_REF_PUNCT = re.compile(r"[^\w\s]|_", re.UNICODE)
_REF_ORTHO = str.maketrans({
    "أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا",
    "ى": "ي", "ئ": "ي", "ی": "ي", "ؤ": "و", "ة": "ه",
    "گ": "ك", "ک": "ك", "ڤ": "ف", "پ": "ب", "چ": "ج",
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
})


def _baseline_normalize_arabic_token(word: str) -> str:
    if not word:
        return ""
    cleaned = _REF_DIACRITICS.sub("", str(word))
    cleaned = _REF_ARABIC_PUNCT.sub("", cleaned)
    cleaned = cleaned.translate(_REF_ORTHO).lower()
    cleaned = _REF_PUNCT.sub("", cleaned)
    return cleaned.strip()


def _baseline_anchor_chapter_windows(
    ledger_or_sentences: Mapping[str, object] | Sequence[Mapping[str, object]],
    chapters: Sequence[Mapping[str, object]],
    total_duration: float | None = None,
) -> list[dict[str, object]]:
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
            target_toks = [_baseline_normalize_arabic_token(t) for t in phrase.split()]
            target_toks = [t for t in target_toks if t]
            if target_toks:
                best_idx: int | None = None
                best_score = 0.0
                for ri, row in enumerate(rows):
                    row_toks = [_baseline_normalize_arabic_token(t) for t in str(row.get("text", "")).split()]
                    row_toks = [t for t in row_toks if t]
                    if not row_toks:
                        continue
                    overlap = sum(1 for t in target_toks if t in row_toks) / len(target_toks)
                    if overlap > best_score:
                        best_score = overlap
                        best_idx = ri
                if best_idx is not None and best_score >= 0.5:
                    return [best_idx]
        return []

    raw_starts: list[float | None] = [None] * n_ch
    anchored_flags: list[bool] = [False] * n_ch
    char_weights: list[int] = [1] * n_ch

    for ci, ch in enumerate(chapters):
        indices = _resolve_indices(ch)
        if indices:
            first_idx = indices[0]
            first_row = rows[first_idx]
            has_match = any(int(rows[i].get("matched_words", 0)) > 0 for i in indices)
            if has_match or not bool(first_row.get("interpolated", False)):
                raw_starts[ci] = float(first_row["start"])
                anchored_flags[ci] = True
            char_weights[ci] = max(
                1,
                sum(
                    len(_baseline_normalize_arabic_token(str(rows[i].get("text", ""))) or str(rows[i].get("text", "")))
                    for i in indices
                ),
            )
        else:
            fallback_text = str(ch.get("anchor_phrase") or ch.get("text") or "")
            char_weights[ci] = max(1, len(_baseline_normalize_arabic_token(fallback_text) or fallback_text))

    if raw_starts[0] is None:
        raw_starts[0] = 0.0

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


def _build_14x200_workload() -> tuple[dict[str, object], list[dict[str, object]]]:
    base_words = [
        "أَهلًا", "بِكُم،", "فِي", "وِزَارَة", "الاقتِصَاد", "الرَّقَمِي", "وَشَرِكَة",
        "كُوكِل", "الَّتِي", "أَطلَقَت", "آلِيَّةً", "جَدِيدَةً؛", "عَلَى", "المِنَصَّة", "٢٠٢٦؟",
    ]
    rows: list[dict[str, object]] = []
    for i in range(200):
        unique_tok = f"فصل{i // 15}سطر{i}"
        text = " ".join(base_words[:12]) + f" {unique_tok} حكومة رقمية"
        rows.append({
            "text": text,
            "start": round(i * 3.0, 3),
            "end": round((i + 1) * 3.0, 3),
            "matched_words": 10 if i % 19 != 0 else 0,
            "interpolated": i % 19 == 0,
        })

    chapters: list[dict[str, object]] = []
    for c in range(14):
        target_row = c * 14
        chapters.append({
            "chapter_id": f"ch{c + 1:02d}",
            "anchor_phrase": f"وِزَارَة الاقتِصَاد فصل{target_row // 15}سطر{target_row} حُكُومَة",
        })
    return {"audio_duration": 600.0, "sentences": rows}, chapters


def test_normalize_arabic_token_exact_parity() -> None:
    samples = [
        "",
        "   ",
        "أَهلًا،",
        "إِنَّ؛",
        "آلِيَّة؟",
        "عَلَى",
        "حكومة",
        "كوكل",
        "٢٠٢٦",
        "۰۱۲۳۴۵۶۷۸۹",
        "گپچڤکٱئىیؤة",
        "foo_bar-baz! «»…–—ـ",
        "\u200b\u200fمرحباً\u202a بالجميع\ufeff",
        "أَهلًا، بِكُم في وِزَارَة الاقتِصَاد الرَّقَمِي؟",
        "--- ___ ،؛؟",
    ]
    for sample in samples:
        assert align.normalize_arabic_token(sample) == _baseline_normalize_arabic_token(sample)


def test_anchor_chapter_windows_parity_14x200() -> None:
    ledger, chapters = _build_14x200_workload()
    expected = _baseline_anchor_chapter_windows(ledger, chapters)
    actual = align.anchor_chapter_windows(ledger, chapters)
    assert actual == expected


def test_anchor_chapter_windows_edge_cases_and_tie_breaking() -> None:
    rows = [
        {"text": "،؛؟ ---", "start": 0.0, "end": 4.0, "matched_words": 0, "interpolated": True},
        {"text": "في العراق تحول رقمي سريع", "start": 4.0, "end": 12.0, "matched_words": 5, "interpolated": False},
        {"text": "في العراق تحول رقمي سريع مكرر", "start": 12.0, "end": 20.0, "matched_words": 6, "interpolated": False},
        {"text": "شركة كوكل تطلق خدمات سحابية ٢٠٢٦", "start": 20.0, "end": 35.0, "matched_words": 5, "interpolated": False},
        {"text": "منصة إلكترونية جديدة للمواطنين", "start": 35.0, "end": 48.0, "matched_words": 0, "interpolated": True},
        {"text": "خاتمة المشروع الوطني", "start": 48.0, "end": 60.0, "matched_words": 3, "interpolated": False},
    ]
    chapters = [
        # Tie between rows 1 and 2 -> earliest row (row 1, start=4.0) must win
        {"chapter_id": "ch01", "anchor_phrase": "فِي العِرَاق تَحَوُّل"},
        # Duplicate target tokens: "في" appears twice in phrase (2/3 >= 0.5) -> matches row 1
        {"chapter_id": "ch02", "anchor_phrase": "في في غيرموجود"},
        # Exact 0.5 boundary (2 of 4 tokens match row 3) -> anchored to row 3
        {"chapter_id": "ch03", "anchor_phrase": "كُوكِل ٢٠٢٦ كلمةغيرموجودة اخرى"},
        # Below 0.5 boundary (1 of 3 tokens match) -> unanchored, interpolated
        {"chapter_id": "ch04", "anchor_phrase": "كوكل غيرموجود1 غيرموجود2"},
        # Explicit sentence_range pointing to interpolated-only row 4 -> unanchored, interpolated
        {"chapter_id": "ch05", "sentence_range": (4, 5)},
        # Explicit start_sentence / end_sentence -> anchored to row 5
        {"chapter_id": "ch06", "start_sentence": 5, "end_sentence": 6},
        # Pure punctuation phrase -> unanchored fallback
        {"chapter_id": "ch07", "anchor_phrase": "،؛؟"},
        # Empty sentence_indices must NOT fall through to phrase matching
        {"chapter_id": "ch08", "sentence_indices": [], "anchor_phrase": "خاتمة المشروع"},
    ]
    expected = _baseline_anchor_chapter_windows(rows, chapters, total_duration=60.0)
    actual = align.anchor_chapter_windows(rows, chapters, total_duration=60.0)
    assert actual == expected

    # Empty chapters / empty rows edge cases
    assert align.anchor_chapter_windows(rows, []) == []
    assert align.anchor_chapter_windows([], chapters, total_duration=60.0) == _baseline_anchor_chapter_windows(
        [], chapters, total_duration=60.0
    )


def test_pipeline_align_is_headless_import_safe() -> None:
    proc = subprocess.run(
        [
            sys.executable,
            "-c",
            "import sys; import pipeline.align as a; assert 'manim' not in sys.modules; assert hasattr(a, 'anchor_chapter_windows')",
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"Headless import failed: {proc.stderr}"


def test_anchor_chapter_windows_speedup_14x200() -> None:
    ledger, chapters = _build_14x200_workload()

    # Warm-up
    expected = _baseline_anchor_chapter_windows(ledger, chapters)
    actual = align.anchor_chapter_windows(ledger, chapters)
    assert actual == expected

    t0 = time.perf_counter()
    _baseline_anchor_chapter_windows(ledger, chapters)
    baseline_ms = (time.perf_counter() - t0) * 1000.0

    runs = 5
    t1 = time.perf_counter()
    for _ in range(runs):
        align.anchor_chapter_windows(ledger, chapters)
    optimized_ms = ((time.perf_counter() - t1) * 1000.0) / runs

    speedup = baseline_ms / max(optimized_ms, 1e-6)
    assert speedup >= 5.0, (
        f"Expected >=5x speedup on 14x200 workload, got {speedup:.1f}x "
        f"(baseline={baseline_ms:.2f}ms, optimized={optimized_ms:.2f}ms)"
    )
    assert optimized_ms < 25.0, f"Expected optimized runtime < 25ms, got {optimized_ms:.2f}ms"
