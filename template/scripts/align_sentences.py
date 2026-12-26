#!/usr/bin/env python3
"""Map script sentences onto word timestamps -> sentence starts (the timing ledger).

  python align_sentences.py --words words.json --script script.txt --audio-duration 187.52 --out ledger.json

words.json : list of {"word", "start", "end"} (faster-whisper / WhisperX / ctc-forced-aligner output), or a
             WhisperX result {"segments": [{"words": [...]}]}. Words without a timestamp are skipped.
script.txt : one sentence per line (the narration text that was spoken); optional TAB + short on-screen key phrase.
ledger.json: {"audio_duration", "starts": [...], "sentences": [{"text","start","end","matched_words","interpolated"}]}

Method: normalise Arabic (diacritics, tatweel, alef/ya/ta-marbuta variants, punctuation), align the script tokens
to the recogniser tokens with difflib, and take each sentence start from the first script token that has an
aligned word. Sentences with no aligned token are interpolated between their neighbours by character count and
flagged. Works when the recogniser makes mistakes; for a known script prefer forced alignment (references/alignment.md).
"""
import argparse
import difflib
import json
import re
import sys
from pathlib import Path

_DIACRITICS = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_PUNCT = re.compile(r"[^\w\s]", re.UNICODE)
_MAP = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ٱ": "ا", "ى": "ي", "ئ": "ي", "ؤ": "و", "ة": "ه", "گ": "ك", "ڤ": "ف", "پ": "ب", "چ": "ج"})


def normalize(word):
    w = _DIACRITICS.sub("", word).translate(_MAP).lower()
    return _PUNCT.sub("", w).strip()


def load_words(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    words = [w for w in data if "start" in w and w.get("word", "").strip()]
    return [{"word": w["word"].strip(), "start": float(w["start"]), "end": float(w.get("end", w["start"]))} for w in words]


def align(sentences, words, audio_duration):
    script_tokens, owner = [], []
    for si, s in enumerate(sentences):
        for tok in s.split():
            n = normalize(tok)
            if n:
                script_tokens.append(n)
                owner.append(si)
    asr_tokens = [normalize(w["word"]) for w in words]
    sm = difflib.SequenceMatcher(a=script_tokens, b=asr_tokens, autojunk=False)
    mapped = {}                                   # script token index -> ASR word index
    for blk in sm.get_matching_blocks():
        for k in range(blk.size):
            mapped[blk.a + k] = blk.b + k
    # near-matches inside non-matching blocks: pair equal-length replace runs one-to-one (spelling variants)
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace" and i2 - i1 == j2 - j1:
            for k in range(i2 - i1):
                if difflib.SequenceMatcher(a=script_tokens[i1 + k], b=asr_tokens[j1 + k]).ratio() >= 0.6:
                    mapped[i1 + k] = j1 + k

    starts, matched, interp = [None] * len(sentences), [0] * len(sentences), [False] * len(sentences)
    first_tok = {}
    for ti, si in enumerate(owner):
        first_tok.setdefault(si, ti)
        if ti in mapped:
            matched[si] += 1
    for si in range(len(sentences)):
        for ti in range(first_tok.get(si, 0), len(owner)):
            if owner[ti] != si:
                break
            if ti in mapped:
                starts[si] = words[mapped[ti]]["start"]
                break
    # interpolate sentences with no aligned token between the nearest known starts, by character count
    known = [i for i, s in enumerate(starts) if s is not None]
    lead = words[0]["start"] if words else 0.0
    anchors = [(-1, 0.0)] + [(i, starts[i]) for i in known] + [(len(sentences), audio_duration)]
    for (i0, t0), (i1, t1) in zip(anchors, anchors[1:]):
        gap = list(range(i0 + 1, i1))
        if not gap:
            continue
        weights = [max(1, len(sentences[g])) for g in gap]
        total = sum(weights) + (max(1, len(sentences[i0])) if i0 >= 0 else 0)
        acc = weights[0] * 0 + (max(1, len(sentences[i0])) if i0 >= 0 else 0)
        for g, wt in zip(gap, weights):
            starts[g] = t0 + (t1 - t0) * acc / total if i0 >= 0 else lead
            interp[g] = True
            acc += wt
    # enforce strictly ascending starts (frame-safe 1 ms minimum step)
    for i in range(1, len(starts)):
        if starts[i] <= starts[i - 1]:
            starts[i] = starts[i - 1] + 0.001
            interp[i] = True
    ends = starts[1:] + [audio_duration]
    return [{"text": s, "start": round(a, 3), "end": round(b, 3), "matched_words": m, "interpolated": it}
            for s, a, b, m, it in zip(sentences, starts, ends, matched, interp)]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--words", required=True)
    ap.add_argument("--script", required=True)
    ap.add_argument("--audio-duration", type=float, required=True)
    ap.add_argument("--out", default="ledger.json")
    a = ap.parse_args()
    lines = [ln for ln in Path(a.script).read_text(encoding="utf-8").splitlines() if ln.strip()]
    sentences = [ln.split("\t")[0].strip() for ln in lines]
    keys = [ln.split("\t")[1].strip() if "\t" in ln else None for ln in lines]   # optional on-screen key phrase
    words = load_words(a.words)
    if not words:
        sys.exit("no timestamped words found")
    rows = align(sentences, words, a.audio_duration)
    for r, k in zip(rows, keys):
        if k:
            r["key"] = k
    ledger = {"audio_duration": a.audio_duration, "starts": [r["start"] for r in rows], "sentences": rows}
    Path(a.out).write_text(json.dumps(ledger, ensure_ascii=False, indent=1), encoding="utf-8")
    weak = [i for i, r in enumerate(rows) if r["interpolated"] or r["matched_words"] < 2]
    print(f"{len(rows)} sentences, {len(weak)} weak (interpolated or <2 matched words): {weak}")
    if weak:
        print("verify the weak sentences by extracting the frame/audio at their start before rendering")


if __name__ == "__main__":
    main()
