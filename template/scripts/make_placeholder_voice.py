#!/usr/bin/env python3
"""Placeholder Arabic narration + exact timing ledger from a script (espeak-ng robotic voice).

  python make_placeholder_voice.py data/script_ar.txt audio/narration.wav data/ledger.json [--lead 0.4 --gap 0.5 --tail 1.0]

script lines: sentence<TAB>on-screen key phrase (the TAB part is optional).
Because every sentence is synthesised on its own, its start time is exact (clip durations are measured with
ffprobe): no recogniser needed. Real productions replace the WAV and run align_sentences.py on word timestamps.
Needs espeak-ng and ffmpeg.
"""
import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


def run(cmd):
    p = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if p.returncode:
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{p.stderr[-800:]}")
    return p.stdout


def dur(path):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path]))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("script")
    ap.add_argument("wav")
    ap.add_argument("ledger")
    ap.add_argument("--lead", type=float, default=0.4)
    ap.add_argument("--gap", type=float, default=0.5)
    ap.add_argument("--tail", type=float, default=1.0)
    ap.add_argument("--speed", type=int, default=150, help="espeak words per minute")
    ap.add_argument("--words", help="also write ESTIMATED word timings (even by character count) for the caption demo; default: words.json next to the ledger")
    a = ap.parse_args()
    lines = [ln for ln in Path(a.script).read_text(encoding="utf-8").splitlines() if ln.strip()]
    rows, parts, t = [], [], a.lead
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)

        def silence(seconds, name):
            f = tmp / name
            run(["ffmpeg", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=mono", "-t", f"{seconds}", "-c:a", "pcm_s16le", f])
            return f

        parts.append(silence(a.lead, "lead.wav"))
        for i, ln in enumerate(lines):
            text, _, key = ln.partition("\t")
            raw, clip = tmp / f"raw{i}.wav", tmp / f"clip{i}.wav"
            run(["espeak-ng", "-v", "ar", "-s", a.speed, "-w", raw, text.strip()])
            run(["ffmpeg", "-y", "-i", raw, "-ar", 48000, "-ac", 1, "-c:a", "pcm_s16le", clip])
            d = dur(clip)
            rows.append({"text": text.strip(), "key": key.strip() or None, "start": round(t, 3), "end": round(t + d, 3), "_speech_end": round(t + d, 3)})
            parts.append(clip)
            t += d
            parts.append(silence(a.gap if i < len(lines) - 1 else a.tail, f"gap{i}.wav"))
            t += a.gap if i < len(lines) - 1 else a.tail
        listing = tmp / "list.txt"
        listing.write_text("".join(f"file '{p}'\n" for p in parts))
        run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", listing, "-ar", 48000, "-ac", 2, "-c:a", "pcm_s16le", a.wav])
    total = round(dur(a.wav), 3)
    words = []
    for r in rows:                                         # estimated word times: evenly by character count inside the speech window
        toks = r["text"].split()
        weights = [len(w) + 1 for w in toks]
        acc, span = 0.0, r["_speech_end"] - r["start"]
        for w, wt in zip(toks, weights):
            s0 = r["start"] + span * acc / sum(weights)
            acc += wt
            words.append({"word": w, "start": round(s0, 3), "end": round(r["start"] + span * acc / sum(weights), 3)})
        r.pop("_speech_end")
    Path(a.words or Path(a.ledger).with_name("words.json")).write_text(json.dumps(words, ensure_ascii=False, indent=1), encoding="utf-8")
    for r, nxt in zip(rows, rows[1:] + [{"start": total}]):
        r["end"] = round(nxt["start"], 3)                 # span = start -> next start (pauses inside the span)
    Path(a.ledger).write_text(json.dumps({"audio_duration": total, "starts": [r["start"] for r in rows], "sentences": rows},
                                         ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"{len(rows)} sentences, audio {total}s -> {a.wav}, {a.ledger}")


if __name__ == "__main__":
    main()
