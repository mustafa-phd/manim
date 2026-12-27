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

REPO_ROOT = Path(__file__).resolve().parent.parent

# Environment variable set by pipeline/build_video.py for deterministic audio-alignment handoff
ALIGNMENT_ENV_VAR = "MANIM_ALIGNMENT_JSON"

# Default inter-chapter video crossfade duration (seconds)
DEFAULT_CHAPTER_XFADE_SEC = 0.45

_AR_DIACRITICS_RE = re.compile(r"[\u064B-\u065F\u0670\u0640]")
_NON_WORD_RE = re.compile(r"[^\w\u0600-\u06FF]+")


def _normalize_ar_token(text: str) -> str:
    """Normalize an Arabic/numeric token for deterministic forced-alignment matching."""
    cleaned = _AR_DIACRITICS_RE.sub("", str(text or ""))
    cleaned = (
        cleaned.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
        .replace("گ", "ك")
        .replace("چ", "ج")
    )
    return _NON_WORD_RE.sub(" ", cleaned).strip().lower()


def _validate_cue_time(value, cue_key: str) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"Malformed timestamp for cue {cue_key!r}: {value!r}")
    t = float(value)
    if not math.isfinite(t) or t < 0.0:
        raise ValueError(f"Invalid timestamp for cue {cue_key!r}: {t!r} (must be finite and >= 0)")
    return t


def align_word_cues_to_words(
    word_cues,
    words,
    start_cursor: int = 0,
    min_time: float = 0.0,
    t0_offset: float = 0.0,
    return_cursor: bool = False,
):
    """Deterministically align chapter `WORD_CUES` tuples `(cue_key, literal_word, provisional_t)`
    to ASR forced-alignment word timestamps `[{'word': ..., 'start': s, 'end': e}, ...]`.

    Enforces a strictly monotonic cursor (`i >= start_cursor`, `start >= min_time`) so
    repeated spoken words bind in narration order without ever drifting backward into
    earlier chapters. Prefers consecutive multi-token phrase matches when available.
    """
    norm_words = []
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

    def _tok_match(w_norm: str, target_tok: str) -> bool:
        return bool(w_norm) and (w_norm == target_tok or target_tok in w_norm or w_norm in target_tok)

    aligned: dict[str, dict] = {}
    cursor = max(0, int(start_cursor))
    min_t = max(0.0, float(min_time))
    offset = max(0.0, float(t0_offset))
    last_time = max(0.0, min_t - offset)

    for cue_key, literal_phrase, prov_t in word_cues:
        tokens = [tok for tok in _normalize_ar_token(literal_phrase).split() if tok]
        matched_idx = None
        matched_len = 1

        if tokens and norm_words and cursor < len(norm_words):
            if len(tokens) > 1:
                max_start = len(norm_words) - len(tokens) + 1
                for i in range(cursor, max(cursor, max_start)):
                    if norm_words[i]["start"] < min_t - 1e-6:
                        continue
                    if all(_tok_match(norm_words[i + k]["norm"], tokens[k]) for k in range(len(tokens))):
                        matched_idx = i
                        matched_len = len(tokens)
                        break

            if matched_idx is None:
                first_tok = tokens[0]
                for i in range(cursor, len(norm_words)):
                    if norm_words[i]["start"] < min_t - 1e-6:
                        continue
                    if _tok_match(norm_words[i]["norm"], first_tok):
                        matched_idx = i
                        matched_len = 1
                        break

        if matched_idx is not None:
            w_hit = norm_words[matched_idx]
            w_end = norm_words[min(len(norm_words) - 1, matched_idx + matched_len - 1)]
            start_t = max(0.0, w_hit["start"] - offset)
            end_t = max(start_t, w_end["end"] - offset)
            cursor = matched_idx + matched_len
            min_t = max(min_t, w_hit["start"])
            last_time = max(last_time, start_t)
            aligned[cue_key] = {
                "word": literal_phrase,
                "start": round(start_t, 4),
                "end": round(end_t, 4),
                "matched": True,
            }
        else:
            fallback_t = max(last_time, _validate_cue_time(prov_t, cue_key))
            last_time = fallback_t
            aligned[cue_key] = {
                "word": literal_phrase,
                "start": round(fallback_t, 4),
                "end": round(fallback_t, 4),
                "matched": False,
            }

    if return_cursor:
        return aligned, cursor, min_t
    return aligned


def align_chapters_word_cues(chapter_word_cues: dict[str, list], words) -> dict[str, dict[str, dict]]:
    """Align multiple ordered chapters against a single global ASR `words` array using
    a continuous monotonic cursor so later chapters never drift backward onto earlier words."""
    out: dict[str, dict[str, dict]] = {}
    cursor = 0
    min_t = 0.0
    for ch_id, word_cues in chapter_word_cues.items():
        aligned, cursor, min_t = align_word_cues_to_words(
            word_cues,
            words,
            start_cursor=cursor,
            min_time=min_t,
            return_cursor=True,
        )
        out[ch_id] = aligned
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


def load_chapter_timing_metadata(
    chapter_id: str | None,
    build_dir=None,
    alignment_path=None,
) -> dict[str, float | bool] | None:
    """Load optional `chapter_timings[chapter_id]` metadata from an alignment manifest."""
    if not chapter_id:
        return None
    env_alignment = os.environ.get(ALIGNMENT_ENV_VAR, "").strip()
    explicit_path = alignment_path if alignment_path is not None else (env_alignment or None)
    candidates: list[Path] = []
    if explicit_path is not None:
        candidates.append(Path(explicit_path))
    if build_dir is not None:
        bdir = Path(build_dir)
        candidates.append(bdir / "build" / "alignment-manifest.json")
        candidates.append(bdir / "alignment-manifest.json")
    candidates.append(REPO_ROOT / "build" / "alignment-manifest.json")

    for path in candidates:
        if not path.is_file():
            continue
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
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

    if "words" in raw_data and isinstance(raw_data["words"], list):
        if not word_cues:
            raise ValueError("Alignment payload with 'words' requires non-empty word_cues")
        mapped = align_word_cues_to_words(word_cues, raw_data["words"])
        return {k: float(v["start"]) for k, v in mapped.items()}

    parsed: dict[str, float] = {}
    for key, val in raw_data.items():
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
    env_alignment = os.environ.get(ALIGNMENT_ENV_VAR, "").strip()
    explicit_path = alignment_path if alignment_path is not None else (env_alignment or None)

    if explicit_path is not None:
        exp = Path(explicit_path)
        if not exp.exists() or not exp.is_file():
            raise FileNotFoundError(f"Explicit alignment manifest not found: {exp}")
        try:
            raw = json.loads(exp.read_text(encoding="utf-8"))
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
                raw = json.loads(asr_path.read_text(encoding="utf-8"))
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


__all__ = [
    "ALIGNMENT_ENV_VAR",
    "DEFAULT_CHAPTER_XFADE_SEC",
    "REPO_ROOT",
    "_normalize_ar_token",
    "_parse_asr_payload",
    "_validate_cue_time",
    "align_chapters_word_cues",
    "align_word_cues_to_words",
    "compensate_crossfade_duration",
    "compute_chapter_crossfade_schedule",
    "load_chapter_timing_metadata",
    "_load_cue_times",
]
