#!/usr/bin/env python3
"""Arabic captions (SRT + WebVTT) from word timestamps, enforcing the Netflix Arabic timed-text style guide.

  python captions.py --words words.json --srt captions.ar.srt --vtt captions.ar.vtt [--max-cpl 42] [--max-cps 20]
  python captions.py --validate captions.ar.srt [--max-cpl 42] [--max-cps 20]

words.json: list of {"word","start","end"} (WhisperX / faster-whisper / ctc-forced-aligner) or a WhisperX result.
Rules (defaults):
  - <= 42 visible characters per line (Shorts burn-in: --max-cpl 16 or 28)
  - <= 2 lines per cue, bottom-heavy, no line ending on a short Arabic function word
  - <= 20 characters per second (strict Netflix Arabic reading speed cap)
  - duration 0.833 s (5/6 s) .. 7.0 s
  - >= 2-frame gap (0.083 s) between consecutive cues, zero overlaps
  - Unicode RTL directional marks (RLM U+200F + LRI/PDI isolates for embedded LTR/numbers)
Source: Netflix Arabic Timed Text Style Guide (partnerhelp.netflixstudios.com, article 215517947).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

NO_LINE_END = set(
    "في من الى إلى على عن مع ثم او أو ان أن إن لأن لكن هل ما لا لم لن قد كي حتى بين عند هذا هذه ذلك التي الذي و".split()
)
STRONG = ("،", ",", ".", "؟", "?", "!", "؛", ":")

RLM = "\u200F"  # Right-to-Left Mark
LRI = "\u2066"  # Left-to-Right Isolate
RLI = "\u2067"  # Right-to-Left Isolate
PDI = "\u2069"  # Pop Directional Isolate

_BIDI_CONTROLS_RE = re.compile(r"[\u200E\u200F\u202A-\u202E\u2066-\u2069]")
_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_LTR_RUN_RE = re.compile(r"(?:[$%])?[A-Za-z0-9]+(?:[A-Za-z0-9._:/%$+-]*[A-Za-z0-9%$])?")
_TRAILING_NEUTRAL_RE = re.compile(r"[.,!?؟،؛:…\"'»«)\]\u2069]$")
_TS_RE = re.compile(
    r"(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(?:(\d{1,2}):)?(\d{2}):(\d{2})[,.](\d{3})"
)


def strip_bidi_controls(text: str) -> str:
    """Remove invisible Unicode BiDi control characters for accurate visible character counting."""
    return _BIDI_CONTROLS_RE.sub("", text)


def visible_len(text: str) -> int:
    """Count visible characters in a subtitle line (excluding invisible BiDi formatting marks)."""
    return len(strip_bidi_controls(text))


def contains_arabic(text: str) -> bool:
    return bool(_ARABIC_RE.search(text))


def apply_rtl_marks(line: str) -> str:
    """Inject Unicode RTL directional marks (RLM + LRI/PDI isolates) into Arabic subtitle lines.

    Idempotent: strips existing BiDi controls first, isolates embedded LTR/number runs in
    U+2066..U+2069 so mixed punctuation/numbers do not reorder, prepends U+200F RLM to anchor
    base RTL direction, and appends U+200F after trailing neutral punctuation or isolates.
    """
    clean = strip_bidi_controls(line)
    if not clean or not contains_arabic(clean):
        return clean
    isolated = _LTR_RUN_RE.sub(lambda m: f"{LRI}{m.group(0)}{PDI}", clean)
    result = f"{RLM}{isolated}"
    if _TRAILING_NEUTRAL_RE.search(result):
        result = f"{result}{RLM}"
    return result


def has_valid_rtl_marks(line: str) -> bool:
    """Return True if an Arabic line carries proper RTL base mark and isolates any embedded LTR runs."""
    if not contains_arabic(line):
        return True
    if not (line.startswith(RLM) or line.startswith(RLI)):
        return False
    if line.count(LRI) != line.count(PDI):
        return False
    # Verify every embedded LTR/digit run is enclosed within LRI ... PDI
    depth = 0
    i = 0
    while i < len(line):
        ch = line[i]
        if ch == LRI:
            depth += 1
            i += 1
        elif ch == PDI:
            depth = max(0, depth - 1)
            i += 1
        elif depth == 0:
            m = _LTR_RUN_RE.match(line, i)
            if m:
                return False
            i += 1
        else:
            i += 1
    return True


def load_words(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    return [
        {"word": w["word"].strip(), "start": float(w["start"]), "end": float(w.get("end", w["start"]))}
        for w in data
        if "start" in w and w.get("word", "").strip()
    ]


def split_lines(words, max_cpl, strict=False):
    """Return 1-2 lines (strings) for a cue's words: bottom-heavy, no line ending on a function word.
    strict=True returns None when no split keeps every line within max_cpl (instead of cutting inside a word)."""
    text = " ".join(words)
    if visible_len(text) <= max_cpl:
        return [text]
    best, best_score = None, None
    for k in range(1, len(words)):
        l1, l2 = " ".join(words[:k]), " ".join(words[k:])
        v1, v2 = visible_len(l1), visible_len(l2)
        if v1 > max_cpl or v2 > max_cpl:
            continue
        score = 0.0
        if v1 > v2:
            score += 100  # top-heavy: avoid
        if strip_bidi_controls(words[k - 1]).rstrip("،؛:.") in NO_LINE_END:
            score += 1000  # hard rule: a line must NEVER end on a banned function word
        if len(words) - k == 1 and len(words) > 3:
            score += 20  # one-word last line
        score += abs(v2 - v1) * 0.1  # prefer balanced
        if best_score is None or score < best_score:
            best, best_score = [l1, l2], score
    if strict and (best is None or (best_score is not None and best_score >= 1000)):
        return None
    if best is not None:
        return best
    # Never break inside an Arabic word when multiple words exist: split at best word boundary
    if len(words) > 1:
        k = min(range(1, len(words)), key=lambda i: abs(visible_len(" ".join(words[:i])) - visible_len(" ".join(words[i:]))))
        return [" ".join(words[:k]), " ".join(words[k:])]
    return [text]


def fits(words, max_cpl):
    """True when the words can be laid out in at most two lines of max_cpl characters without cutting a word."""
    return split_lines(words, max_cpl, strict=True) is not None


def _cue_visible_chars(lines) -> int:
    return sum(visible_len(line) for line in lines) + max(0, len(lines) - 1)


def _split_word_group(word_objs, max_cpl):
    """Split a list of word dicts into two clean halves without breaking words or ending on function words."""
    n = len(word_objs)
    if n < 2:
        return [word_objs]
    words = [w["word"] for w in word_objs]
    best_k, best_score = None, None
    for k in range(1, n):
        left_chars = visible_len(" ".join(words[:k]))
        right_chars = visible_len(" ".join(words[k:]))
        score = abs(right_chars - left_chars)
        if strip_bidi_controls(words[k - 1]) in NO_LINE_END:
            score += 50
        if not fits(words[:k], max_cpl):
            score += 200
        if not fits(words[k:], max_cpl):
            score += 200
        if best_score is None or score < best_score:
            best_k, best_score = k, score
    return [word_objs[:best_k], word_objs[best_k:]]


def _needed_dur(lines, max_cps: float, min_dur: float) -> float:
    return max(min_dur, _cue_visible_chars(lines) / max_cps)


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


def build_cues(words, max_cpl=42, max_cps=20.0, min_dur=5 / 6, max_dur=7.0, gap=0.083, lead=0.0, apply_rtl=True):
    """Build Netflix-Arabic-compliant cues from word timestamps.

    Strictly targets <= max_cps (20 CPS), <= max_cpl visible characters per line, <= 2 lines,
    duration in [min_dur, max_dur], and >= gap between cues. Automatically splits fast or
    over-long cues at Arabic word boundaries, rebalances reading time into natural pauses,
    and injects RTL directional marks.
    """
    raw_groups = []
    cur = []

    def flush():
        if not cur:
            return
        raw_groups.append(list(cur))
        cur.clear()

    max_cue_chars = max_cps * max_dur
    for w in words:
        trial = cur + [w]
        trial_words = [x["word"] for x in trial]
        chars = visible_len(" ".join(trial_words))
        dur = trial[-1]["end"] - trial[0]["start"]
        # Split before exceeding 2-line CPL fit, max_dur, or max readable chars per cue
        if cur and (
            not fits(trial_words, max_cpl)
            or dur > max_dur
            or chars > max_cue_chars
        ):
            carry = []
            while len(cur) > 1 and strip_bidi_controls(cur[-1]["word"]).rstrip("،؛:.") in NO_LINE_END:
                carry.insert(0, cur.pop())
            flush()
            cur.extend(carry)
        cur.append(w)
        cur_text = " ".join(x["word"] for x in cur)
        if w["word"].endswith(STRONG) and visible_len(cur_text) >= max_cpl * 0.5:
            flush()
    flush()

    # Convert groups into timed cues with reading-time extension
    cues = []
    for grp in raw_groups:
        start = max(0.0, grp[0]["start"] - lead)
        text_words = [w["word"] for w in grp]
        lines = split_lines(text_words, max_cpl)
        needed = _needed_dur(lines, max_cps, min_dur)
        end = min(start + max_dur, max(grp[-1]["end"], start + needed))
        cues.append({
            "start": start,
            "end": end,
            "words": grp,
            "lines": lines,
        })

    # Rebalance gaps and cascade reading-time slack into downstream pauses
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
                a["end"] = max(a["start"] + 0.05, b["start"] - gap)

    # Finalize cue dicts with optional RTL directional marks
    final_cues = []
    for c in cues:
        lines = [apply_rtl_marks(line) if apply_rtl else line for line in c["lines"]]
        final_cues.append({
            "start": round(c["start"], 3),
            "end": round(c["end"], 3),
            "lines": lines,
        })
    return final_cues


def validate(
    cues,
    max_cpl=42,
    max_cps=20.0,
    min_dur=5 / 6,
    max_dur=7.0,
    gap=0.083,
    require_rtl_marks=True,
    check_line_end=True,
):
    """Validate cues against Netflix Arabic timed-text compliance rules.

    Returns a list of ``(cue_index_1based, reason)`` tuples; empty list means compliant.
    """
    problems = []
    for i, c in enumerate(cues, 1):
        lines = c.get("lines", [])
        dur = c["end"] - c["start"]
        if not lines:
            problems.append((i, "empty cue"))
            continue
        if len(lines) > 2:
            problems.append((i, f"more than 2 lines ({len(lines)})"))
        for line in lines:
            vlen = visible_len(line)
            if vlen > max_cpl:
                problems.append((i, f"line longer than {max_cpl} chars ({vlen})"))
            if require_rtl_marks and not has_valid_rtl_marks(line):
                problems.append((i, "missing or unbalanced RTL directional marks"))
            if check_line_end and contains_arabic(line):
                tokens = strip_bidi_controls(line).strip().split()
                if tokens and tokens[-1] in NO_LINE_END:
                    problems.append((i, f"line ends on banned function word {tokens[-1]!r}"))
        if dur <= 0:
            problems.append((i, f"non-positive duration {dur:.3f}s"))
            continue
        if dur > max_dur + 1e-3:
            problems.append((i, f"duration {dur:.2f}s > {max_dur}s"))
        if dur < min_dur - 1e-3:
            problems.append((i, f"duration {dur:.2f}s < {min_dur:.3f}s"))
        chars = _cue_visible_chars(lines)
        cps = chars / dur
        if cps > max_cps + 1e-6:
            problems.append((i, f"{cps:.1f} cps > {max_cps:g} cps limit"))
        if i < len(cues):
            nxt = cues[i]
            delta = nxt["start"] - c["end"]
            if delta < -1e-6:
                problems.append((i, f"overlap with cue {i + 1} ({delta:.3f}s)"))
            elif delta < gap - 1e-3:
                problems.append((i, f"gap to next cue {delta:.3f}s < {gap:.3f}s (2 frames)"))
    return problems


def _parse_ts(h, m, s, ms):
    return (int(h) if h else 0) * 3600 + int(m) * 60 + int(s) + int(ms) / 1000.0


def parse_subtitles(text: str):
    """Parse SRT or WebVTT text into a list of cue dicts ``{"start", "end", "lines"}``."""
    cues = []
    blocks = re.split(r"\r?\n\s*\r?\n", text.strip())
    for block in blocks:
        raw_lines = [ln.rstrip("\r") for ln in block.splitlines() if ln.strip() != ""]
        if not raw_lines:
            continue
        if raw_lines[0].upper().startswith("WEBVTT") or raw_lines[0].upper().startswith("NOTE"):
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
        cues.append({"start": start, "end": end, "lines": cue_lines})
    return cues


def validate_file(
    path,
    max_cpl=42,
    max_cps=20.0,
    min_dur=5 / 6,
    max_dur=7.0,
    gap=0.083,
    require_rtl_marks=True,
    check_line_end=False,
):
    """Parse and validate an existing SRT or WebVTT file against Netflix Arabic rules."""
    cues = parse_subtitles(Path(path).read_text(encoding="utf-8"))
    return cues, validate(
        cues,
        max_cpl=max_cpl,
        max_cps=max_cps,
        min_dur=min_dur,
        max_dur=max_dur,
        gap=gap,
        require_rtl_marks=require_rtl_marks,
        check_line_end=check_line_end,
    )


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
    Path(path).write_text("\n".join(out), encoding="utf-8")


def write_vtt(cues, path, language: str = "ar"):
    header = f"WEBVTT\nKind: captions\nLanguage: {language}\n"
    out = [header] + [
        f"{ts(c['start'], '.')} --> {ts(c['end'], '.')}\n" + "\n".join(c["lines"]) + "\n"
        for c in cues
    ]
    Path(path).write_text("\n".join(out), encoding="utf-8")


def main(argv=None):
    a = argparse.ArgumentParser()
    src = a.add_mutually_exclusive_group(required=True)
    src.add_argument("--words", help="Word timestamps JSON (WhisperX / forced alignment)")
    src.add_argument("--validate", help="Existing SRT or WebVTT file to validate for Netflix Arabic compliance")
    a.add_argument("--srt", help="Output SRT file path")
    a.add_argument("--vtt", help="Output WebVTT file path")
    a.add_argument("--language", default="ar", help="WebVTT Language header (default: ar)")
    a.add_argument("--max-cpl", type=int, default=42)
    a.add_argument("--max-cps", type=float, default=20.0)
    a.add_argument("--no-rtl-marks", action="store_true", help="Disable automatic RTL directional mark injection/checking")
    args = a.parse_args(argv)

    require_rtl = not args.no_rtl_marks
    if args.validate:
        cues, problems = validate_file(
            args.validate,
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            require_rtl_marks=require_rtl,
            check_line_end=True,
        )
    else:
        cues = build_cues(
            load_words(args.words),
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            apply_rtl=require_rtl,
        )
        problems = validate(
            cues,
            max_cpl=args.max_cpl,
            max_cps=args.max_cps,
            require_rtl_marks=require_rtl,
        )
        if args.srt:
            write_srt(cues, args.srt)
        if args.vtt:
            write_vtt(cues, args.vtt, language=args.language)

    print(f"{len(cues)} cues, {len(problems)} rule violations")
    for i, p in problems[:20]:
        print(f"  cue {i}: {p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
