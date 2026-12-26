# Timing ledger: getting exact sentence starts

The ledger is `{"audio_duration", "starts": [...], "sentences": [{"text","key","start","end"}]}`. Every cue in the scene comes from it.
Pick the first method that applies.

## 1. Per-sentence audio clips (exact, no recogniser)
If the narration is generated one sentence per file (TTS), the start of sentence i is the sum of the earlier clip durations (`ffprobe`) plus the pauses you insert.
`scripts/make_placeholder_voice.py` does this with espeak-ng (test voice only). Always re-measure the final concatenated file.

## 2. Forced alignment (the script is known: best for recorded or TTS narration)
Forced alignment finds when each word of YOUR text is spoken; it does not guess the text, so recogniser errors cannot shift a sentence.
Commands are from each tool's README (not run in this sandbox: no model downloads). Check the result with the frame test in SKILL.md (Audit, step 4).

- **ctc-forced-aligner** (`MahmoudAshraf97/ctc-forced-aligner`): audio + text in, word timestamps out. For Arabic pass an Apache-2.0 model explicitly:
  `ctc-forced-aligner --audio_path narration.wav --text_path script.txt --language "ara" --alignment_model "jonatasgrosman/wav2vec2-large-xlsr-53-arabic"`
  Its DEFAULT model (MMS-300M, 1130 languages) is licensed CC-BY-NC 4.0 (non-commercial): do not use the default for a monetised channel.
- **WhisperX** alignment step: language model for Arabic is `jonatasgrosman/wav2vec2-large-xlsr-53-arabic` (Apache-2.0, 16 kHz audio). Pass your script as the segment text, or use WhisperX's own transcript. Words made only of digits or symbols get no timestamp: write numbers as words in the script.
- **Montreal Forced Aligner**: heaviest option (needs a pronunciation dictionary and acoustic model); use only if CTC aligners fail.

Preparation for either tool: 16 kHz mono WAV; remove markup; write numbers and symbols as Arabic words; align long audio in chunks of a few minutes.

## 3. Recogniser timestamps (the script is not known or differs from the spoken text)
Run an ASR that gives word timestamps (faster-whisper with `word_timestamps=True`, or WhisperX). Then:

```bash
python scripts/align_sentences.py --words words.json --script data/script_ar.txt --audio-duration 187.52 --out data/ledger.json
```

`script_ar.txt`: one sentence per line, optional TAB + on-screen key phrase. The aligner normalises Arabic (diacritics, tatweel, alef/ya/ta-marbuta variants, punctuation), matches script tokens to recogniser tokens, and takes each sentence start from its first matched word. Tested on simulated recogniser output: with 16 % of words dropped or altered all 6 starts were exact; with a whole sentence missing and 25 % of the other words dropped, 5 starts were exact and the missing sentence was interpolated within 0.12 s and flagged `interpolated`.
Always review sentences flagged weak (`matched_words < 2` or `interpolated`): extract the frame and listen at that time before rendering.

## 4. Captions from the same words
`python scripts/captions.py --words words.json --srt out.ar.srt --vtt out.ar.vtt` (Netflix Arabic rules; `--max-cpl 16` for vertical burn-in).
Word timestamps from a free recogniser are for captions only if they are corrected; never publish raw auto-captions (dialect and technical terms fail).
