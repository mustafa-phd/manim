# Manim studio project

Self-contained template: design tokens, components, audio-locked timing, layout lint, captions, loudness/colour finalize and automated QC.
Create a project with `python scripts/new_project.py DEST` (from the skill) and run everything inside the Manim venv (`pip install "manim[typst]"` for MathTypst).

```
brand/theme.py        colour (WCAG-checked), type scale, spacing, Carbon motion tokens, safe areas: edit only this to re-brand
brand/components.py   title_card, lower_third, callout, big_number, chip, caption_box, logo_corner (all lint-clean)
src/video.py          landscape sample: one section per narration sentence
src/short.py          vertical 9:16 sample with burned-in captions inside the safe box
data/script_ar.txt    sentence<TAB>on-screen key phrase, one line per sentence
data/ledger.json      timing ledger (make new-voice, or make align from real word timestamps)
audio/narration.wav   the narration (placeholder voice until replaced)
scripts/              the toolchain (copied from the skill)
references/           the skill's reference guides (motion, code-typing, math, vertical, standards, alignment, sources)
deliver/ qc/          outputs: finished files, QC reports and frames
```

## Commands

| Command | What it does |
|---|---|
| `make demo` | placeholder voice + 1080p30 render + finalize + QC: proves the toolchain end to end |
| `make new-voice` | placeholder narration and exact ledger from `data/script_ar.txt` (espeak-ng) |
| `make align AUDIO=187.5` | ledger from `data/words.json` (ASR / forced-alignment words) and the script; `AUDIO` is the narration length in seconds (required) |
| `make smoke` · `make stills` | 480p30 preview · 1280×720 last-frame stills |
| `make final` | 3840×2160 at 60 fps (`FPS=30` to change; default `FPS=60`) |
| `make finalize` | mix, loudness (`STANDARD=youtube|ebu|atsc|short`, default `youtube`), BT.709 colour, H.264 MP4, verification (`SCENE=Video` selects the scene class to finalize; `TOLERANCE_FRAMES=2` is the allowed video/audio length mismatch in frames — use the chapter count for chaptered videos) |
| `make master` | ProRes 422 HQ archive master (`.mov`) |
| `make captions` | Arabic SRT + WebVTT from `data/words.json` (run before `make short` — the Short renders the captions with `caption_box` inside Manim) |
| `make qc` | QC report + 1 frame/s extraction for the visual audit (`SCENE=Video` selects the scene class to check) |
| `make short` | the vertical sample (renders the burned-in captions from `caption_box`; run `make captions` first) |
| `make package` | checksums + manifest |

Each version gets a new file name: change `VER=v2` (default `VER=v1`); `finalize.py` refuses to overwrite.

## Chapters (long videos)

There is no `make chapters` target: render each chapter class separately with its own `--media_dir` (one `SyncedScene` class per chapter, `t0` = chapter start, `audio_duration` = chapter end, cues in global times), join the chapter videos with `ffmpeg -f concat`, merge the per-chapter `<Chapter>.timeline.json` files into one timeline, and pass `--tolerance-frames N` (N = chapter count) to `finalize.py`. See the skill's Timing section for the full recipe.

## Rules that the tools enforce

Arabic only through `ar()` (never `Text()`); text revealed with `write_rtl` for headings and primary statements (directional `FadeIn` allowed for secondary labels and sub-0.5 s beats); every cue on an absolute time from the ledger; no empty screen beyond 0.4 s (except a marked intentional fade/chapter pause; a persistent corner logo does not count as content);
text inside the title-safe area, font size ≥28 landscape (≥42 vertical 9:16), WCAG AA contrast; ≤6 active elements; picture and sound within one frame; loudness to the chosen standard;
no strobing; BT.709 tags; checksums on delivery. A `PASS` from QC never replaces viewing the extracted frames.
