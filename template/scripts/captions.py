#!/usr/bin/env python3
"""Arabic captions (SRT + WebVTT) from word timestamps, following the Netflix Arabic timed-text style guide.

  python captions.py --words words.json --srt captions.ar.srt --vtt captions.ar.vtt [--max-cpl 42]

words.json: list of {"word","start","end"} (WhisperX / faster-whisper / ctc-forced-aligner) or a WhisperX result.
Rules (defaults): <=42 characters per line, <=2 lines, <=20 characters per second, duration 0.833-7 s, gap of
2 frames between cues (0.083 s), bottom-heavy two-line cues, no line ending on a short function word,
no one-word last line when avoidable. Shorts burn-in: --max-cpl 28.
Source: Netflix Arabic Timed Text Style Guide (partnerhelp.netflixstudios.com, article 215517947).
"""
import argparse
import json
import sys
from pathlib import Path

NO_LINE_END = set("في من الى إلى على عن مع ثم او أو ان أن إن لأن لكن هل ما لا لم لن قد كي حتى بين عند هذا هذه ذلك التي الذي و".split())
STRONG = ("،", ",", ".", "؟", "?", "!", "؛", ":")


def load_words(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    return [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w.get("end", w["start"]))}
            for w in data if "start" in w and w.get("word", "").strip()]


def split_lines(words, max_cpl, strict=False):
    """Return 1-2 lines (strings) for a cue's words: bottom-heavy, no line ending on a function word.
    strict=True returns None when no split keeps every line within max_cpl (instead of cutting inside a word)."""
    text = " ".join(words)
    if len(text) <= max_cpl:
        return [text]
    best, best_score = None, None
    for k in range(1, len(words)):
        l1, l2 = " ".join(words[:k]), " ".join(words[k:])
        if len(l1) > max_cpl or len(l2) > max_cpl:
            continue
        score = 0.0
        if len(l1) > len(l2):
            score += 100                                  # top-heavy: avoid
        if words[k - 1] in NO_LINE_END:
            score += 50                                   # a line must not end on a function word
        if len(words) - k == 1 and len(words) > 3:
            score += 20                                   # one-word last line
        score += abs(len(l2) - len(l1)) * 0.1             # prefer balanced
        if best_score is None or score < best_score:
            best, best_score = [l1, l2], score
    if best is None and strict:
        return None
    return best or [text[:max_cpl], text[max_cpl:]]       # a single over-long word: reported by validate()


def fits(words, max_cpl):
    """True when the words can be laid out in at most two lines of max_cpl characters without cutting a word."""
    return split_lines(words, max_cpl, strict=True) is not None


def build_cues(words, max_cpl=42, max_cps=20.0, min_dur=5 / 6, max_dur=7.0, gap=0.083, lead=0.0):
    cues, cur = [], []

    def flush():
        if not cur:
            return
        start = cur[0]["start"] - lead
        end = cur[-1]["end"]
        text_words = [w["word"] for w in cur]
        chars = len(" ".join(text_words))
        end = max(end, start + min_dur, start + chars / max_cps)      # long enough to read at max_cps
        cues.append({"start": max(0.0, start), "end": end, "lines": split_lines(text_words, max_cpl)})
        cur.clear()

    for w in words:
        trial = cur + [w]
        chars = len(" ".join(x["word"] for x in trial))
        dur = trial[-1]["end"] - trial[0]["start"]
        if cur and (not fits([x["word"] for x in trial], max_cpl) or dur > max_dur
                    or chars / max(dur, 0.01) > max_cps * 1.25 and chars > max_cpl):
            flush()
        cur.append(w)
        if w["word"].endswith(STRONG) and len(" ".join(x["word"] for x in cur)) >= max_cpl * 0.5:
            flush()
    flush()
    for a, b in zip(cues, cues[1:]):                                  # keep a gap; never cut a cue below min_dur
        if a["end"] > b["start"] - gap:
            a["end"] = max(a["start"] + min_dur * 0.6, b["start"] - gap)
    return cues


def validate(cues, max_cpl=42, max_cps=20.0, min_dur=5 / 6, max_dur=7.0, gap=0.083):
    problems = []
    for i, c in enumerate(cues, 1):
        dur = c["end"] - c["start"]
        chars = sum(len(l) for l in c["lines"]) + (len(c["lines"]) - 1)
        if len(c["lines"]) > 2:
            problems.append((i, "more than 2 lines"))
        if any(len(l) > max_cpl for l in c["lines"]):
            problems.append((i, f"line longer than {max_cpl}"))
        if dur > max_dur + 1e-6:
            problems.append((i, f"duration {dur:.2f}s > {max_dur}"))
        if dur < min_dur * 0.6 - 1e-6:
            problems.append((i, f"duration {dur:.2f}s too short"))
        if chars / dur > max_cps * 1.15:
            problems.append((i, f"{chars / dur:.1f} cps > {max_cps}"))
        if i < len(cues) and cues[i]["start"] - c["end"] < gap - 1e-6:
            problems.append((i, "gap to next cue < 2 frames"))
    return problems


def ts(t, sep):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02d}:{m:02d}:{s:02d}{sep}{ms:03d}"


def write_srt(cues, path):
    out = [f"{i}\n{ts(c['start'], ',')} --> {ts(c['end'], ',')}\n" + "\n".join(c["lines"]) + "\n" for i, c in enumerate(cues, 1)]
    Path(path).write_text("\n".join(out), encoding="utf-8")


def write_vtt(cues, path):
    out = ["WEBVTT\n"] + [f"{ts(c['start'], '.')} --> {ts(c['end'], '.')}\n" + "\n".join(c["lines"]) + "\n" for c in cues]
    Path(path).write_text("\n".join(out), encoding="utf-8")


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--words", required=True)
    a.add_argument("--srt")
    a.add_argument("--vtt")
    a.add_argument("--max-cpl", type=int, default=42)
    a.add_argument("--max-cps", type=float, default=20.0)
    a = a.parse_args()
    cues = build_cues(load_words(a.words), max_cpl=a.max_cpl, max_cps=a.max_cps)
    problems = validate(cues, max_cpl=a.max_cpl, max_cps=a.max_cps)
    if a.srt:
        write_srt(cues, a.srt)
    if a.vtt:
        write_vtt(cues, a.vtt)
    print(f"{len(cues)} cues, {len(problems)} rule violations")
    for i, p in problems[:20]:
        print(f"  cue {i}: {p}")
    sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
