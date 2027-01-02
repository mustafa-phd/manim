"""Headless-safe forced-alignment & cue-time loading leaf module.

Extracted from `components/sync.py` so `components/layout.py` (`WordCuedScene`)
and `components/sync.py` (`SyncedChapterScene`) share the canonical cue loader
with ZERO circular imports and zero Manim/NumPy dependency.
"""
from __future__ import annotations

import json
import math
import os
import re
from pathlib import Path

from components.tokens import REPO_ROOT
from pipeline.common import read_json_file

# Environment variable set by pipeline/build_video.py for deterministic audio-alignment handoff
ALIGNMENT_ENV_VAR = "MANIM_ALIGNMENT_JSON"

# Default inter-chapter video crossfade duration (seconds)
DEFAULT_CHAPTER_XFADE_SEC = 0.45

AR_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
BIDI_CONTROL_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_NON_WORD_RE = re.compile(r"[^\w\u0621-\u064A\u0660-\u0669\u0671-\u06D3\u06F0-\u06F9]+")
_COLLAPSE_WS_RE = re.compile(r"\s+")


def normalize_ar_match(
    text: str,
    *,
    strip_diacritics: bool = True,
    strip_bidi: bool = True,
    fold_alef: bool = True,
    fold_alef_maksura: bool = True,
    fold_taa_marbuta: bool = True,
    fold_gaf: bool = True,
    fold_che: bool = True,
    punctuation: str = "space",
    lowercase: bool = True,
) -> str:
    """Canonical headless Arabic/numeric matching normalizer.

    Explicitly controls stripping of diacritics and BiDi control marks, folding of
    `أإآ` -> `ا`, `ى` -> `ي`, `ة` -> `ه`, `گ` -> `ك`, `چ` -> `ج`, and punctuation
    handling (`"space"`, `"remove"`, or `"keep"`).
    """
    cleaned = str(text or "")
    if strip_bidi:
        cleaned = BIDI_CONTROL_RE.sub("", cleaned)
    if strip_diacritics:
        cleaned = AR_DIACRITICS_RE.sub("", cleaned)
    if fold_alef:
        cleaned = cleaned.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا")
    if fold_alef_maksura:
        cleaned = cleaned.replace("ى", "ي")
    if fold_taa_marbuta:
        cleaned = cleaned.replace("ة", "ه")
    if fold_gaf:
        cleaned = cleaned.replace("گ", "ك")
    if fold_che:
        cleaned = cleaned.replace("چ", "ج")
    if punctuation == "space":
        cleaned = _COLLAPSE_WS_RE.sub(" ", _NON_WORD_RE.sub(" ", cleaned)).strip()
    elif punctuation == "remove":
        cleaned = _NON_WORD_RE.sub("", cleaned).strip()
    elif punctuation == "keep":
        cleaned = cleaned.strip()
    else:
        raise ValueError(
            f"Unsupported punctuation mode: {punctuation!r} (expected 'space', 'remove', or 'keep')"
        )
    return cleaned.lower() if lowercase else cleaned


def _normalize_ar_token(text: str) -> str:
    """Normalize an Arabic/numeric token for deterministic forced-alignment matching."""
    return normalize_ar_match(text)


def _validate_cue_time(value, cue_key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Malformed timestamp for cue {cue_key!r}: {value!r}")
    t = float(value)
    if not math.isfinite(t) or t < 0.0:
        raise ValueError(f"Invalid timestamp for cue {cue_key!r}: {t!r} (must be finite and >= 0)")
    return t


def _normalize_words(words) -> list[dict]:
    """Validate and normalize ASR word entries `[{'word', 'start', 'end'}, ...]`."""
    norm_words: list[dict] = []
    for idx, entry in enumerate(words or ()):
        if not isinstance(entry, dict) or "start" not in entry:
            continue
        start = _validate_cue_time(entry["start"], f"words[{idx}]")
        end = _validate_cue_time(entry.get("end", start), f"words[{idx}].end")
        norm_words.append({
            "raw": str(entry.get("word", "")),
            "norm": _normalize_ar_token(entry.get("word", "")),
            "start": start,
            "end": max(start, end),
        })
    return norm_words


def _tok_match(w_norm: str, target_tok: str) -> bool:
    return bool(w_norm) and (w_norm == target_tok or target_tok in w_norm or w_norm in target_tok)


def _build_cue_candidates(
    cues_list: list,
    norm_words: list[dict],
    exp_times: list[float],
    *,
    cursor: int,
    win_hi: int,
    min_t: float,
    max_time: float | None,
    span_dur: float,
) -> list[list[tuple[int, int, float]]]:
    """Build bounded monotonic candidate word matches for each cue."""
    candidates: list[list[tuple[int, int, float]]] = []
    for c_idx, (_cue_key, literal_phrase, _prov_t) in enumerate(cues_list):
        tokens = [tok for tok in _normalize_ar_token(literal_phrase).split() if tok]
        exp_t = exp_times[c_idx]
        c_cands: list[tuple[int, int, float]] = []
        if tokens and norm_words and cursor < win_hi:
            if len(tokens) > 1:
                max_start = win_hi - len(tokens) + 1
                for i in range(cursor, max(cursor, max_start)):
                    w_start = norm_words[i]["start"]
                    if w_start < min_t - 1e-6:
                        continue
                    if max_time is not None and w_start > max_time + 1e-6:
                        break
                    if all(_tok_match(norm_words[i + k]["norm"], tokens[k]) for k in range(len(tokens))):
                        dist_pen = 0.25 * min(1.0, abs(w_start - exp_t) / span_dur)
                        c_cands.append((i, len(tokens), 2.0 + 0.25 * len(tokens) - dist_pen))

            if not c_cands:
                first_tok = tokens[0]
                for i in range(cursor, win_hi):
                    w_start = norm_words[i]["start"]
                    if w_start < min_t - 1e-6:
                        continue
                    if max_time is not None and w_start > max_time + 1e-6:
                        break
                    if _tok_match(norm_words[i]["norm"], first_tok):
                        dist_pen = 0.25 * min(1.0, abs(w_start - exp_t) / span_dur)
                        c_cands.append((i, 1, 1.0 - dist_pen))

            # Keep top candidates sorted by word index (limits worst-case DP width on common words)
            if len(c_cands) > 12:
                c_cands = sorted(c_cands, key=lambda x: (-x[2], x[0]))[:12]
                c_cands.sort(key=lambda x: x[0])
        candidates.append(c_cands)
    return candidates


def _solve_monotonic_dp(
    candidates: list[list[tuple[int, int, float]]],
    norm_words: list[dict],
    *,
    cursor: int,
    min_t: float,
) -> list[tuple[int, int] | None]:
    """Run Pareto-pruned monotonic DP over cue candidates and backtrack optimal assignment."""
    m = len(candidates)
    layers: list[list[tuple[int, float, float, int, tuple[int, int] | None]]] = [
        [(cursor, min_t, 0.0, -1, None)]
    ]

    for c_idx in range(m):
        prev_layer = layers[-1]
        best_by_end: dict[int, tuple[int, float, float, int, tuple[int, int] | None]] = {}

        def _consider(state: tuple[int, float, float, int, tuple[int, int] | None]) -> None:
            end_i = state[0]
            cur = best_by_end.get(end_i)
            if cur is None or state[2] > cur[2] + 1e-9 or (
                abs(state[2] - cur[2]) <= 1e-9 and state[1] < cur[1]
            ):
                best_by_end[end_i] = state

        for p_idx, (p_end, p_t, p_score, _p_back, _p_choice) in enumerate(prev_layer):
            _consider((p_end, p_t, p_score, p_idx, None))
            for w_idx, m_len, c_score in candidates[c_idx]:
                if w_idx < p_end:
                    continue
                w_start = norm_words[w_idx]["start"]
                if w_start < p_t - 1e-6:
                    continue
                _consider((w_idx + m_len, max(p_t, w_start), p_score + c_score, p_idx, (w_idx, m_len)))

        sorted_states = sorted(best_by_end.values(), key=lambda st: (st[0], -st[2]))
        pruned: list[tuple[int, float, float, int, tuple[int, int] | None]] = []
        best_so_far = -1.0
        for st in sorted_states:
            if st[2] > best_so_far + 1e-9:
                pruned.append(st)
                best_so_far = st[2]
        layers.append(pruned)

    final_layer = layers[-1]
    best_final_idx = max(range(len(final_layer)), key=lambda i: (final_layer[i][2], -final_layer[i][0]))
    chosen: list[tuple[int, int] | None] = [None] * m
    state_idx = best_final_idx
    for c_idx in range(m - 1, -1, -1):
        st = layers[c_idx + 1][state_idx]
        chosen[c_idx] = st[4]
        state_idx = st[3]
    return chosen


def _interpolate_aligned_cues(
    cues_list: list,
    chosen: list[tuple[int, int] | None],
    norm_words: list[dict],
    prov_times: list[float],
    exp_times: list[float],
    *,
    cursor: int,
    min_t: float,
    max_time: float | None,
    offset: float,
    chapter_span: tuple[float, float] | None,
    span_lo: float,
    span_hi: float,
) -> tuple[dict[str, dict], int, float]:
    """Collect matched global timestamps and interpolate unmatched cues monotonically."""
    m = len(cues_list)
    matched_global: list[tuple[float, float] | None] = [None] * m
    new_cursor = cursor
    new_min_t = min_t
    for c_idx, pick in enumerate(chosen):
        if pick is not None:
            w_idx, m_len = pick
            w_hit = norm_words[w_idx]
            w_end = norm_words[min(len(norm_words) - 1, w_idx + m_len - 1)]
            matched_global[c_idx] = (w_hit["start"], max(w_hit["start"], w_end["end"]))
            new_cursor = max(new_cursor, w_idx + m_len)
            new_min_t = max(new_min_t, w_hit["start"])

    aligned: dict[str, dict] = {}
    last_local_t = max(0.0, min_t - offset)
    for c_idx, (cue_key, literal_phrase, _prov_t) in enumerate(cues_list):
        hit = matched_global[c_idx]
        if hit is not None:
            start_t = max(last_local_t, max(0.0, hit[0] - offset))
            end_t = max(start_t, hit[1] - offset)
            last_local_t = start_t
            aligned[cue_key] = {
                "word": literal_phrase,
                "start": round(start_t, 4),
                "end": round(end_t, 4),
                "matched": True,
            }
            continue

        prev_m = next((j for j in range(c_idx - 1, -1, -1) if matched_global[j] is not None), None)
        next_m = next((j for j in range(c_idx + 1, m) if matched_global[j] is not None), None)

        if prev_m is not None and next_m is not None:
            p_g = matched_global[prev_m][0]
            n_g = matched_global[next_m][0]
            denom = prov_times[next_m] - prov_times[prev_m]
            frac = (prov_times[c_idx] - prov_times[prev_m]) / denom if denom > 1e-6 else (
                (c_idx - prev_m) / max(1, next_m - prev_m)
            )
            frac = max(0.0, min(1.0, frac))
            est_g = p_g + frac * (n_g - p_g)
        elif prev_m is not None:
            p_g = matched_global[prev_m][0]
            delta = max(0.0, prov_times[c_idx] - prov_times[prev_m])
            est_g = p_g + delta
            if chapter_span is not None:
                est_g = min(est_g, max(p_g, span_hi))
        elif next_m is not None:
            n_g = matched_global[next_m][0]
            delta = max(0.0, prov_times[next_m] - prov_times[c_idx])
            est_g = max(span_lo, n_g - delta)
        else:
            est_g = exp_times[c_idx] if chapter_span is not None else max(last_local_t + offset, prov_times[c_idx])

        if max_time is not None:
            est_g = min(est_g, max_time)
        fallback_t = max(last_local_t, max(0.0, est_g - offset))
        if next_m is not None:
            next_local = max(0.0, matched_global[next_m][0] - offset)
            fallback_t = min(fallback_t, max(last_local_t, next_local))
        last_local_t = fallback_t
        aligned[cue_key] = {
            "word": literal_phrase,
            "start": round(fallback_t, 4),
            "end": round(fallback_t, 4),
            "matched": False,
        }

    return aligned, new_cursor, new_min_t


def _align_cues_dp(
    word_cues,
    norm_words: list[dict],
    *,
    start_cursor: int = 0,
    max_cursor: int | None = None,
    min_time: float = 0.0,
    max_time: float | None = None,
    t0_offset: float = 0.0,
    chapter_span: tuple[float, float] | None = None,
) -> tuple[dict[str, dict], int, float]:
    """Monotonic dynamic-programming alignment of `word_cues` against `norm_words`
    within `[start_cursor, max_cursor)` and `[min_time, max_time]`.

    An out-of-order anchor inside the window is skipped rather than pushing the
    cursor to the end of the chapter/video. Unmatched cues are interpolated
    monotonically between nearest matched neighbors within the chapter span.
    """
    cues_list = list(word_cues or ())
    cursor = max(0, int(start_cursor))
    win_hi = len(norm_words) if max_cursor is None else max(cursor, min(len(norm_words), int(max_cursor)))
    min_t = max(0.0, float(min_time))
    offset = max(0.0, float(t0_offset))
    if not cues_list:
        return {}, cursor, min_t

    prov_times = [_validate_cue_time(prov_t, cue_key) for cue_key, _phrase, prov_t in cues_list]
    prov_lo, prov_hi = min(prov_times), max(prov_times)
    prov_span = max(1e-6, prov_hi - prov_lo)

    if chapter_span is not None:
        span_lo = max(min_t, float(chapter_span[0]))
        span_hi = max(span_lo, float(chapter_span[1]))
    else:
        span_lo = max(min_t, prov_lo + offset)
        span_hi = max(span_lo, prov_hi + offset)
    span_dur = max(1.0, span_hi - span_lo)

    exp_times = [
        span_lo + ((pt - prov_lo) / prov_span if prov_hi > prov_lo else 0.0) * (span_hi - span_lo)
        for pt in prov_times
    ]
    candidates = _build_cue_candidates(
        cues_list, norm_words, exp_times,
        cursor=cursor, win_hi=win_hi, min_t=min_t, max_time=max_time, span_dur=span_dur,
    )
    chosen = _solve_monotonic_dp(candidates, norm_words, cursor=cursor, min_t=min_t)
    return _interpolate_aligned_cues(
        cues_list, chosen, norm_words, prov_times, exp_times,
        cursor=cursor, min_t=min_t, max_time=max_time, offset=offset,
        chapter_span=chapter_span, span_lo=span_lo, span_hi=span_hi,
    )


def align_word_cues_to_words(
    word_cues,
    words,
    start_cursor: int = 0,
    min_time: float = 0.0,
    t0_offset: float = 0.0,
    return_cursor: bool = False,
    max_cursor: int | None = None,
    max_time: float | None = None,
    chapter_span: tuple[float, float] | None = None,
):
    """Deterministically align chapter `WORD_CUES` tuples `(cue_key, literal_word, provisional_t)`
    to ASR forced-alignment word timestamps `[{'word': ..., 'start': s, 'end': e}, ...]`.

    Enforces a strictly monotonic cursor (`i >= start_cursor`, `start >= min_time`) using
    monotonic DP so repeated or out-of-order spoken words never drift backward or strand
    subsequent cues. Prefers consecutive multi-token phrase matches when available.
    """
    norm_words = _normalize_words(words)
    aligned, cursor, min_t = _align_cues_dp(
        word_cues,
        norm_words,
        start_cursor=start_cursor,
        max_cursor=max_cursor,
        min_time=min_time,
        max_time=max_time,
        t0_offset=t0_offset,
        chapter_span=chapter_span,
    )
    if return_cursor:
        return aligned, cursor, min_t
    return aligned


def _estimate_chapter_spans(
    chapter_word_cues: dict[str, list],
    norm_words: list[dict],
) -> dict[str, tuple[float, float]]:
    """Estimate expected global `(t_start, t_end)` time spans for each ordered chapter
    from provisional cue timestamps, handling both chapter-local and global `prov_t`."""
    ch_ids = list(chapter_word_cues.keys())
    if not ch_ids:
        return {}

    raw_spans: list[tuple[str, float, float]] = []
    cum_t = 0.0
    prev_raw_hi = 0.0
    for idx, ch_id in enumerate(ch_ids):
        cues = list(chapter_word_cues[ch_id] or ())
        if not cues:
            raw_spans.append((ch_id, cum_t, cum_t))
            continue
        provs = [_validate_cue_time(t, k) for k, _w, t in cues]
        lo, hi = min(provs), max(provs)
        is_local = idx > 0 and lo < (prev_raw_hi - 1.0)
        if is_local:
            dur = max(1.0, (hi - lo) + 1.5)
            p_start = cum_t
            p_end = cum_t + dur
            cum_t = p_end
        else:
            p_start = max(cum_t, lo) if idx > 0 else lo
            p_end = max(p_start + 1.0, hi + 1.0)
            cum_t = p_end
            prev_raw_hi = max(prev_raw_hi, hi)
        raw_spans.append((ch_id, p_start, p_end))

    total_prov_lo = raw_spans[0][1]
    total_prov_hi = max(r[2] for r in raw_spans)
    total_prov_dur = max(1e-6, total_prov_hi - total_prov_lo)

    if norm_words:
        words_lo = norm_words[0]["start"]
        words_hi = max(w["end"] for w in norm_words)
        words_span = max(1.0, words_hi - words_lo)
    else:
        words_lo = total_prov_lo
        words_span = total_prov_dur

    spans: dict[str, tuple[float, float]] = {}
    for ch_id, p_start, p_end in raw_spans:
        s_t = words_lo + ((p_start - total_prov_lo) / total_prov_dur) * words_span
        e_t = words_lo + ((p_end - total_prov_lo) / total_prov_dur) * words_span
        spans[ch_id] = (round(s_t, 4), round(max(s_t, e_t), 4))
    return spans


def summarize_alignment_matches(
    chapters_payload: dict[str, dict[str, dict]],
) -> dict[str, object]:
    """Summarize matched vs unmatched fallback cues across all chapters for manifest surfacing."""
    total_cues = 0
    matched_cues = 0
    unmatched_by_chapter: dict[str, list[str]] = {}
    for ch_id, aligned in (chapters_payload or {}).items():
        if not isinstance(aligned, dict):
            continue
        ch_unmatched: list[str] = []
        for cue_key, entry in aligned.items():
            if not isinstance(entry, dict):
                continue
            total_cues += 1
            if entry.get("matched"):
                matched_cues += 1
            else:
                ch_unmatched.append(str(cue_key))
        if ch_unmatched:
            unmatched_by_chapter[str(ch_id)] = ch_unmatched
    unmatched_cues = total_cues - matched_cues
    match_rate = (matched_cues / total_cues) if total_cues > 0 else 1.0
    return {
        "total_cues": total_cues,
        "matched_cues": matched_cues,
        "unmatched_cues": unmatched_cues,
        "match_rate": round(match_rate, 6),
        "unmatched_by_chapter": unmatched_by_chapter,
    }


def align_chapters_word_cues(
    chapter_word_cues: dict[str, list],
    words,
    *,
    chapter_spans: dict[str, tuple[float, float]] | None = None,
    window_margin_s: float | None = None,
    strict_match_rate: float | None = None,
) -> dict[str, dict[str, dict]]:
    """Align multiple ordered chapters against a single global ASR `words` array using
    chapter-bounded monotonic DP alignment with bounded search windows and fallback
    interpolation so an out-of-order anchor in one chapter can NEVER push the forward
    cursor past subsequent chapters.

    When `strict_match_rate` is provided (e.g. `1.0`), raises `ValueError` if the
    overall matched cue ratio falls below that threshold.
    """
    norm_words = _normalize_words(words)
    spans = (
        dict(chapter_spans)
        if chapter_spans is not None
        else _estimate_chapter_spans(chapter_word_cues, norm_words)
    )
    words_hi = max((w["end"] for w in norm_words), default=0.0)
    ordered_ids = list(chapter_word_cues.keys())

    out: dict[str, dict[str, dict]] = {}
    cursor = 0
    min_t = 0.0
    n_words = len(norm_words)

    for idx, ch_id in enumerate(ordered_ids):
        word_cues = chapter_word_cues[ch_id]
        span_lo, span_hi = spans.get(ch_id, (min_t, words_hi))
        ch_dur = max(2.0, span_hi - span_lo)
        is_last = idx == (len(ordered_ids) - 1)

        if is_last:
            max_t = words_hi if norm_words else None
            win_hi = n_words
        else:
            margin = float(window_margin_s) if window_margin_s is not None else max(3.0, min(12.0, 0.25 * ch_dur))
            max_t = min(words_hi, span_hi + margin) if norm_words else None
            win_hi = cursor
            while win_hi < n_words and (max_t is None or norm_words[win_hi]["start"] <= max_t + 1e-6):
                win_hi += 1

        aligned, new_cursor, new_min_t = _align_cues_dp(
            word_cues,
            norm_words,
            start_cursor=cursor,
            max_cursor=win_hi,
            min_time=min_t,
            max_time=max_t,
            chapter_span=(max(min_t, span_lo), max(min_t, span_hi)),
        )
        out[ch_id] = aligned
        cursor = min(win_hi, max(cursor, new_cursor))
        min_t = max(min_t, new_min_t)

    if strict_match_rate is not None:
        summary = summarize_alignment_matches(out)
        if float(summary["match_rate"]) < float(strict_match_rate):
            raise ValueError(
                f"Word cue alignment match rate {summary['match_rate']:.3f} < {float(strict_match_rate):.3f} "
                f"({summary['unmatched_cues']}/{summary['total_cues']} unmatched: {summary['unmatched_by_chapter']})"
            )

    return out


def compensate_crossfade_duration(
    audio_duration: float,
    is_last_chapter: bool = False,
    xfade_dur: float = DEFAULT_CHAPTER_XFADE_SEC,
) -> float:
    """Return the exact rendered video duration for a chapter so that `xfade` concatenation
    preserves exact master audio sync with zero cumulative drift across all 14 chapters."""
    dur = max(0.0, float(audio_duration))
    xf = max(0.0, float(xfade_dur))
    return dur if is_last_chapter else (dur + xf)


def compute_chapter_crossfade_schedule(
    chapter_durations: dict[str, float],
    xfade_dur: float = DEFAULT_CHAPTER_XFADE_SEC,
) -> dict[str, dict[str, float | bool]]:
    """Compute monotonic per-chapter `t0`, `audio_duration`, `compensated_duration`,
    `is_last_chapter`, and `xfade_dur` for ordered chapters.

    Guarantees that concatenating rendered chapters with FFmpeg `xfade` of length
    `xfade_dur` yields exact global audio duration with zero cumulative drift.
    """
    items = list(chapter_durations.items())
    total = len(items)
    xf = max(0.0, float(xfade_dur))
    schedule: dict[str, dict[str, float | bool]] = {}
    cursor_t = 0.0
    for idx, (ch_id, raw_dur) in enumerate(items):
        dur = max(0.0, float(raw_dur))
        is_last = idx == (total - 1)
        comp = compensate_crossfade_duration(dur, is_last_chapter=is_last, xfade_dur=xf)
        schedule[str(ch_id)] = {
            "t0": round(cursor_t, 4),
            "audio_duration": round(dur, 4),
            "compensated_duration": round(comp, 4),
            "is_last_chapter": is_last,
            "xfade_dur": round(xf, 4),
        }
        cursor_t += dur
    return schedule


def _resolve_explicit_alignment_path(alignment_path=None) -> Path | None:
    env_alignment = os.environ.get(ALIGNMENT_ENV_VAR, "").strip()
    explicit = alignment_path if alignment_path is not None else (env_alignment or None)
    return Path(explicit) if explicit is not None else None


def load_chapter_timing_metadata(
    chapter_id: str | None,
    build_dir=None,
    alignment_path=None,
) -> dict[str, float | bool] | None:
    """Load optional `chapter_timings[chapter_id]` metadata from an alignment manifest."""
    if not chapter_id:
        return None
    explicit_path = _resolve_explicit_alignment_path(alignment_path)
    candidates: list[Path] = []
    if explicit_path is not None:
        candidates.append(explicit_path)
    if build_dir is not None:
        bdir = Path(build_dir)
        candidates.append(bdir / "build" / "alignment-manifest.json")
        candidates.append(bdir / "alignment-manifest.json")
    candidates.append(REPO_ROOT / "build" / "alignment-manifest.json")

    for path in candidates:
        if not path.is_file():
            continue
        try:
            raw = read_json_file(path)
        except (OSError, json.JSONDecodeError):
            continue
        if isinstance(raw, dict):
            timings = raw.get("chapter_timings")
            if isinstance(timings, dict) and chapter_id in timings and isinstance(timings[chapter_id], dict):
                return dict(timings[chapter_id])
    return None


def _parse_asr_payload(raw_data, chapter_id=None, word_cues=()) -> dict[str, float]:
    """Parse ASR JSON / chapter alignment manifest into `{cue_key: float_start_seconds}`."""
    if isinstance(raw_data, list):
        if not word_cues:
            raise ValueError("Word-list ASR payload requires non-empty word_cues to map cue keys")
        mapped = align_word_cues_to_words(word_cues, raw_data)
        return {k: float(v["start"]) for k, v in mapped.items()}

    if not isinstance(raw_data, dict):
        raise ValueError(f"Malformed ASR cue payload: expected JSON object or word list, got {type(raw_data).__name__}")

    if "chapters" in raw_data and isinstance(raw_data["chapters"], dict):
        if chapter_id and chapter_id in raw_data["chapters"]:
            return _parse_asr_payload(raw_data["chapters"][chapter_id], chapter_id=None, word_cues=word_cues)
        if chapter_id:
            return {}
        merged: dict[str, float] = {}
        for ch_payload in raw_data["chapters"].values():
            merged.update(_parse_asr_payload(ch_payload, chapter_id=None, word_cues=word_cues))
        return merged

    if "cues" in raw_data and isinstance(raw_data["cues"], dict):
        return _parse_asr_payload(raw_data["cues"], chapter_id=chapter_id, word_cues=word_cues)

    non_words_keys = [k for k in raw_data if k != "words"]
    if "words" in raw_data and isinstance(raw_data["words"], list) and not non_words_keys:
        if not word_cues:
            raise ValueError("Alignment payload with 'words' requires non-empty word_cues")
        mapped = align_word_cues_to_words(word_cues, raw_data["words"])
        return {k: float(v["start"]) for k, v in mapped.items()}

    parsed: dict[str, float] = {}
    for key, val in raw_data.items():
        if key == "words" and isinstance(val, list):
            continue
        if isinstance(val, dict):
            if "start" not in val:
                raise ValueError(f"Malformed cue entry for {key!r}: missing 'start' field")
            parsed[key] = _validate_cue_time(val["start"], key)
        else:
            parsed[key] = _validate_cue_time(val, key)
    return parsed


def _load_cue_times(
    asr_filename: str = "",
    word_cues=(),
    build_dir=None,
    chapter_id=None,
    alignment_path=None,
    strict: bool = False,
):
    """Canonical unified cue-time loader for all 14 chapter drivers and build handoff."""
    explicit_path = _resolve_explicit_alignment_path(alignment_path)

    if explicit_path is not None:
        exp = explicit_path
        if not exp.exists() or not exp.is_file():
            raise FileNotFoundError(f"Explicit alignment manifest not found: {exp}")
        try:
            raw = read_json_file(exp)
        except json.JSONDecodeError as exc:
            raise ValueError(f"Malformed JSON in alignment manifest {exp}: {exc}") from exc
        parsed = _parse_asr_payload(raw, chapter_id=chapter_id, word_cues=word_cues)
        if parsed:
            return parsed, "asr"
        if strict:
            raise ValueError(
                f"Alignment manifest {exp} contains no cues for chapter {chapter_id or '(default)'}"
            )

    filenames = []
    if chapter_id:
        ch_fname = f"cues-{chapter_id}-asr.json"
        filenames.append(ch_fname)
    if asr_filename and asr_filename not in filenames:
        filenames.append(asr_filename)
    if "alignment-manifest.json" not in filenames:
        filenames.append("alignment-manifest.json")

    candidates = []
    for fname in filenames:
        if build_dir is not None:
            bdir = Path(build_dir)
            candidates.append(bdir / "build" / fname)
            candidates.append(bdir / fname)
        candidates.append(REPO_ROOT / "build" / fname)
        if fname != "alignment-manifest.json":
            candidates.append(REPO_ROOT / fname)

    seen = set()
    for asr_path in candidates:
        resolved = str(asr_path)
        if resolved in seen:
            continue
        seen.add(resolved)
        if asr_path.exists() and asr_path.is_file():
            try:
                raw = read_json_file(asr_path)
            except json.JSONDecodeError as exc:
                raise ValueError(f"Malformed JSON in ASR cue file {asr_path}: {exc}") from exc
            parsed = _parse_asr_payload(raw, chapter_id=chapter_id, word_cues=word_cues)
            if parsed:
                return parsed, "asr"

    if strict:
        raise FileNotFoundError(
            f"Strict ASR sync requested for chapter {chapter_id or '(unknown)'}, "
            f"but no verified alignment file was found ({', '.join(filenames)})"
        )

    if word_cues:
        return {k: _validate_cue_time(t, k) for k, _w, t in word_cues}, "provisional"
    return {}, "silent_preview"


_OVERLAY_CUE_PREFIXES = ("rehook.", "cta.")


def _scene_now(scene) -> float:
    now = getattr(scene, "now", None)
    if isinstance(now, (int, float)):
        return float(now)
    return float(getattr(scene, "time", 0.0))


def _chapter_end_time(scene) -> float | None:
    """Return chapter end timestamp on the scene's clock if audio duration is configured."""
    t0 = float(getattr(scene, "t0", 0.0) or 0.0)
    target_dur = None
    if hasattr(scene, "compensated_target_duration"):
        try:
            target_dur = scene.compensated_target_duration()
        except Exception:
            target_dur = None
    if target_dur is None:
        raw_dur = getattr(scene, "audio_duration", None)
        if isinstance(raw_dur, (int, float)) and raw_dur > 0:
            target_dur = float(raw_dur)
    if target_dur is None:
        raw_end = getattr(scene, "ch_end", None)
        if not isinstance(raw_end, (int, float)):
            return None
        end_t = float(raw_end)
    else:
        end_t = t0 + float(target_dur)
    outro_reserve = float(getattr(scene, "_final_shot_outro_reserve_s", 0.0) or 0.0)
    if outro_reserve > 0.0:
        end_t = max(t0, end_t - outro_reserve)
    return end_t


def is_overlay_cue_key(scene, key) -> bool:
    r"""Return True for pure non-shot overlay cue keys (`rehook.*`, `cta.*`, or non-shot-scoped
    pending visual re-hooks) that must never be treated as next-shot boundaries.

    Shot-owned keys (`s<N>[a-z]?\..+`, `S<N>[a-z]?:.+`, and `(shot_id, cue)` tuples) are
    always classified as non-overlay even when bound to a declarative visual re-hook.
    """
    if isinstance(key, tuple) and len(key) >= 1:
        return False
    if isinstance(key, str):
        if key.lower().startswith(_OVERLAY_CUE_PREFIXES):
            return True
        if len(key) >= 4 and ((key[0] == "s" and "." in key) or (key[0] == "S" and ":" in key)):
            sep = "." if key[0] == "s" else ":"
            head, tail = key.split(sep, 1)
            body = head[1:]
            if tail and body and (
                body.isdigit()
                or (len(body) >= 2 and body[:-1].isdigit() and "a" <= body[-1] <= "z")
            ):
                return False
    pending = getattr(scene, "_pending_visual_rehooks", None)
    if pending:
        for spec in pending:
            if isinstance(spec, dict) and spec.get("cue_key") == key:
                return True
    return False


_is_overlay_cue_key = is_overlay_cue_key


def next_shot_boundary(
    scene,
    consumed_keys,
    *,
    shot_prefixes: tuple[str, ...] | set[str] = (),
    shot_id: str | None = None,
    hard_end: float | None = None,
) -> float | None:
    """Return the earliest upper timestamp boundary before the next shot cue or chapter end."""
    bounds: list[float] = []
    if hard_end is not None:
        bounds.append(float(hard_end))
    ch_end = _chapter_end_time(scene)
    if ch_end is not None:
        bounds.append(ch_end)

    cue_times = getattr(scene, "cue_times", None) or {}
    if cue_times:
        now = _scene_now(scene)
        lower_prefixes = tuple(str(p).lower() for p in shot_prefixes if p)
        id_prefix = f"{shot_id}:".lower() if shot_id else None
        for k, v in cue_times.items():
            if k in consumed_keys or is_overlay_cue_key(scene, k):
                continue
            if shot_id:
                if (isinstance(k, tuple) and len(k) >= 1 and k[0] == shot_id) or (
                    isinstance(k, str) and id_prefix and k.lower().startswith(id_prefix)
                ):
                    continue
            if lower_prefixes and isinstance(k, str):
                kl = k.lower()
                if any(kl.startswith(p) for p in lower_prefixes):
                    continue
            t = float(v)
            if t >= now - 1e-4:
                bounds.append(t)

    if not bounds:
        return None
    return min(bounds)


_next_shot_boundary = next_shot_boundary


__all__ = [
    "ALIGNMENT_ENV_VAR",
    "AR_DIACRITICS_RE",
    "BIDI_CONTROL_RE",
    "DEFAULT_CHAPTER_XFADE_SEC",
    "REPO_ROOT",
    "_OVERLAY_CUE_PREFIXES",
    "_chapter_end_time",
    "_is_overlay_cue_key",
    "_next_shot_boundary",
    "_normalize_ar_token",
    "_scene_now",
    "normalize_ar_match",
    "_parse_asr_payload",
    "_validate_cue_time",
    "align_chapters_word_cues",
    "align_word_cues_to_words",
    "compensate_crossfade_duration",
    "compute_chapter_crossfade_schedule",
    "is_overlay_cue_key",
    "load_chapter_timing_metadata",
    "next_shot_boundary",
    "_load_cue_times",
]
