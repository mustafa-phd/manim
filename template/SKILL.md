---
name: manim
description: Studio-grade Manim Community (0.22) video production - Arabic RTL explainers, math, live code typing, 2D/3D, vertical Shorts. A project template with design tokens, reusable components, audio-locked timing, layout lint, Arabic captions, loudness/colour finalize and automated QC. Use for ANY Manim scene or animated-explainer task - create, edit, debug, render, sync to a voiceover, caption, audit - even when the user only says "make a video" or "animate this".
---

# Manim studio

Tested: Manim CE 0.22.1 (venv `<venv>`, installed as `pip install "manim[typst]"` for MathTypst, which needs `typst>=0.14`), ManimPango 0.6.1 and 0.7.1, ffmpeg 6+ (Ubuntu 24.04 ships 6.1.1; pixel conversion uses `scale`/`colorspace`, H.264 VUI tagging uses the FFmpeg 6-compatible `h264_metadata` bitstream filter, ProRes tagging uses `setparams` — not the FFmpeg 8-only `scale` colour options), Ubuntu 24.04. Do not upgrade Manim mid-project.

## Start here

`python template/scripts/new_project.py <project_dir> --title "..."` scaffolds a self-contained episode workspace (brand tokens, 2D/3D components, sample scenes, `references/`, and `scripts/`). `make preflight` verifies your environment (Python, packages, `ffmpeg`/`ffprobe`, `Noto Kufi Arabic` Bold, WCAG palette); `make help` lists the targets; `make demo` (needs espeak-ng) proves the toolchain in about two minutes and ends with a QC report.

| `scripts/` | Job |
|---|---|
| `arabic_text.py` | `ar()` Arabic label · `reveal_rtl()` / `pop_in()` reveal |
| `synced_scene.py` | `SyncedScene`: absolute cues, sections, `timeline.json`, lint, chapters |
| `layout_lint.py` | construct-time lint: empty text, overflow, overlap, contrast, element count, empty screen |
| `align_sentences.py` | script + word timestamps → timing ledger |
| `captions.py` | Arabic SRT/WebVTT (Netflix Arabic editorial/timing rules, exported as SRT/WebVTT, not TTML1) |
| `finalize.py` | mix, loudness, colour, encode (H.264 MP4 or ProRes master), verify |
| `qc.py` | automated QC (including streaming RGB general + saturated-red flash screening), 1 frame/s extraction |
| `package_delivery.py` | checksums + manifest |
| `preflight.py` | one-command environment & font/palette preflight check (`--json` supported) |
| `make_placeholder_voice.py` · `new_project.py` | test voice with exact ledger · one-command episode scaffolder |

References, read when the task needs them: `references/motion.md` (updaters, transforms, easing, camera, 3D) · `references/code-typing.md` · `references/math.md` (formulas without TeX, LaTeX install) · `references/vertical.md` · `references/standards.md` (the published standards behind every number) · `references/alignment.md` · `references/sources.txt`. Inside a scaffolded project these live at `<project>/references/`; inside this skill they live at `<skill_dir>/references/`.

## Precedence

The user's current request > the project's `STANDARDS.md` (look for `./STANDARDS.md` in the project, or a path the user supplies; a channel skill may name it) > the channel skill > this skill.

## Workflow (in order)

1. **Plan.** Read the governing standard. Check once per machine: `manim --version` · `python -c "from manim import MathTypst; import typst; assert tuple(map(int, typst.__version__.split('.')[:2])) >= (0, 14)"` (MathTypst needs `typst>=0.14`; install with `pip install "manim[typst]"`) · `ffmpeg -encoders | grep -E "libx264|aac|prores_ks"` · `ffmpeg -bsfs | grep h264_metadata` · `ffmpeg -filters | grep -E "loudnorm|colorspace|subtitles"` · `command -v ffprobe` · `command -v espeak-ng` (only for `make demo` placeholder voice) · the alignment/ASR tool from Step 3 (e.g. `whisper --help` or the forced-alignment binary) · `fc-list : family style | grep -i "Noto Kufi Arabic" | grep -E "style=.*\bBold\b"` (the Bold weight must be installed — a plain `grep -i bold` also matches SemiBold/ExtraBold and passes when Bold is missing — or Bold falls back to Regular). Write the visual thesis (one sentence); split into scenes that each prove one claim (usually 3-6 for ≤5 min; longer: one per claim); prototype each new component as a ≤5 s micro scene and check its frame before it enters a production scene.
2. **Branding.** Use `brand/theme.py` tokens by default. Ask the user only when the video needs custom branding (logo, title, background, description) and no project or channel skill fixes it. Never save a one-off answer as a default in this skill or in memory. Tokens live in `brand/theme.py` only.
3. **Narration first, then the ledger.** `references/alignment.md`: per-sentence clips, forced alignment of the known script, or ASR + `align_sentences.py`. Never estimate timings from silence detection plus character counts (measured drift: up to 6.5 s). Narration spec: 48 kHz PCM WAV, mono or stereo, with at least 25 ms of silence at the head (the AAC delay compensation trims the first 21.3 ms; speech starting earlier is clipped). `finalize.py` upmixes a mono voice to dual-mono stereo (`aformat=channel_layouts=stereo`) before loudnorm/AAC, so a mono narration still delivers stereo 384 kbps AAC. `data/words.json` is a list of `{"word": str, "start": float, "end": float}` (seconds, from forced alignment or Whisper word timestamps). When the script mixes Modern Standard Arabic, Iraqi dialect, unvoweled text and English technical loanwords, prefer forced alignment against the known script; Whisper word timestamps need manual checking at code-switches.
4. **Build** from the template (`src/video.py`): `SyncedScene`, `ar()`, `reveal_rtl()`, components, tokens. Fix every layout-lint issue (they are printed and written to `<Scene>.timeline.json`).
5. **Render**: `make smoke` (480p30) → `make stills` → `make final` (3840×2160, 60 fps). Always render the full video with `--save_sections` so a single section can be re-rendered and swapped later.
6. **Finalize and check**: for a landscape video: `make finalize` → `make captions` → `make qc` → frame audit (below) → `make package`. For a vertical Short, the captions are rendered by Manim itself (`caption_box` in `src/short.py`), so the order is `make captions` → `make short` → `make finalize` (the caption text must exist before the Short renders it). If a project instead burns SRT/VTT with FFmpeg `subtitles` (libass), SRT carries no RTL direction metadata: force the font and alignment (`fontsdir`, `force_style='FontName=Noto Kufi Arabic,Alignment=2'`) and wrap mixed runs in BiDi isolates, or the punctuation reorders.
7. **Deliver.** A render on disk is not a delivery. File names are unique per version (`finalize.py` refuses to overwrite); when the user asks to update a video, render and verify the new version first, then delete the old file. A 4K60 H.264 MP4 or ProRes master routinely exceeds chat attachment limits: send a compressed preview in chat and deliver the master by the project's upload path.

## Visual rules

- Build up gradually; never dump a dense table, paragraph or full derivation at once. Evolve existing objects (`ReplacementTransform`; for MathTypst use `.select()` + `ReplacementTransform`, because `TransformMatchingTex` only works with LaTeX `MathTex`) instead of wiping and redrawing.
- Opacity tiers: focus 1.0 · context 0.4-0.6 · structure (grid, axes, containers) 0.15-0.25. The screen is never empty for more than 0.4 s except for an intentional fade to black or chapter pause (mark it in the ledger so the lint `empty_screen` skips it). Persistent brand chrome (a corner logo/chip) does NOT count as screen content for `empty_screen`: the lint requires at least one non-chrome content mobject on the main stage, or a multi-second blank gap would never trigger it.
- ≤6 active elements (a VGroup that moves as one counts as one). Text inside the title-safe area (90 %); vertical: `references/vertical.md`. For YouTube landscape, reserve the bottom 13 % (140 px at 1080p, 280 px at 4K) for the player progress bar on hover — a lower-third inside the 90 % box can still be occluded, so keep lower-thirds above that 13 % line.
- Corners are reserved for fixed brand marks the project defines. Channel-specific corner layouts (which corner holds the logo, whether a section chip appears, no top bars) belong in the project's `STANDARDS.md` or the channel skill, not in this base skill.
- Highlight a filled card with `Circumscribe`/`SurroundingRectangle`. `Indicate` scales the target and interpolates ALL its submobjects toward one colour (default YELLOW) and back, so on a `VGroup(card_bg, label)` it tints both the background and the text the same colour and collapses contrast mid-pulse; use it only on an unboxed symbol or a lone label, or as `Indicate(group, color=None)` to pulse scale without recolouring.
- Vary the entrances of non-text objects; text uses `reveal_rtl` or `pop_in`. Motion durations and easing come from `theme.DUR`/`theme.EASE`.
- On-screen text = key terms and short phrases, never the whole narration (redundancy principle); captions are a separate track (`references/standards.md`).
- Size with `scale_to_fit_width` (or set `.width = ...`); never `stretch_to_fit_*` on text or logos. (`set_width()` is a deprecated `Mobject.__getattr__` wrapper: it emits a `DeprecationWarning` and forwards to `scale_to_fit_width()` — it works today but is not guaranteed to stay, and it fails with `TypeError` on ManimGL's `stretch=True`. Always use `scale_to_fit_width()` or `.width = ...`.) Never `FadeOut` and write at the same position in one `play`.
- No strobing: at most 3 flashes per second (`qc.py` screens for it). Keep `Blink` rates well below that.
- Live models, pointers, gauges, readouts: `ValueTracker` + `always_redraw`/updaters (`references/motion.md`). Never construct `ar()` (or any `MarkupText`) inside `always_redraw`: `MarkupText` already defaults to `use_svg_cache=True`, but it still runs Pango (`_text2svg`) on every instantiation before the cache is consulted, so rebuilding it at 60 fps is expensive. Prebuild the text once and toggle/transform it instead.

## Arabic text

```python
from arabic_text import ar, reveal_rtl
label = ar("سرعة الإنترنت", size=36)          # bold Noto Kufi Arabic, built as MarkupText
self.play(reveal_rtl(label, run_time=1.2))     # full-opacity reveal, right to left
```

- Build every Arabic string with `ar()`. `Text()` silently renders ZERO glyphs (no error) for many Arabic strings: 91 of 180 tested word × size cases, e.g. «لا» at every size and «مرحبا» at sizes ≤40; `MarkupText` failed 0 of 180 (ManimPango 0.6.1 and 0.7.1). `ar()` raises if the result is empty.
- One script per object: Arabic only. Digits, English terms, code and formulas go in separate objects (mixed strings reorder). `ar()` rejects Latin letters and digits unless `allow_latin=True`; use it only for short inline terms, and wrap the Latin run in Unicode isolates (U+2066 LRI … U+2069 PDI, or U+2067 RLI … U+2069 PDI for an RTL run) or the BiDi algorithm may reorder it. Note: `reveal_rtl` reverses glyphs per line, so an inline `allow_latin=True` English/digit run is revealed backwards during the animation (it lands correctly at the end, but the reveal order looks wrong); prefer a separate object for Latin runs. `ar()` XML-escapes the text before `MarkupText`, so `&`, `<`, `>` are safe. Do not put symbols, arrows or emojis (✓, →, ⭐) in `ar()`: Noto Kufi Arabic does not contain them and they render blank or fall back to another font.
- Study and lecture videos: show the English term next to each key Arabic term, as a separate object (the exam is in English, the explanation in Arabic). English terms and code use a clean Latin sans-serif / monospace font, not Noto Kufi Arabic (its Latin glyphs are display-style).
- Font `Noto Kufi Arabic` on every Arabic text object; weight by Pango name only (`BOLD`; `"bold"` and 700 raise errors); size ≥28 landscape (≥42 vertical 9:16). `font_size` is in points; the intro/outro heights below are Manim world units — do not mix the two. `font_size=18` at 16:9 is about 16 px tall at 1080p, too small for legible Kufi Arabic and diacritics on mobile.
- Never `disable_ligatures=True`: it breaks Arabic letter joining and shaping (rendering corruption, and character-vs-path count mismatches in `Text`); it does not reliably raise `ValueError` in `MarkupText`, so do not rely on an error to catch it.
- Manim stores Arabic glyphs in visual left-to-right order (first glyph = last letter): any writing or staggering order runs over the reversed glyph list (`reveal_rtl` does, reversing within each line so multi-line text stays top-to-bottom, right-to-left within each line). Never index Arabic text by character (`text[i:j]`, `t2c`, `t2f`).
- Reveal headings and primary Arabic statements with `reveal_rtl` or `pop_in`; no `FadeIn` or dimming `Write` reveal for them (only exception: the standard intro/outro below). `FadeOut` to remove is fine.

## RTL layout and numerals

- Timelines, process flows and arrows progress right-to-left (start at the right, advance left); math, axes, graphs and code stay left-to-right. Tables order right-to-left too (first column at the right); multi-card grids fill top-right to bottom-left.
- Digits policy (decide once per project and keep it): Western digits (0–9) for data, counters, code and on-screen numbers; Eastern Arabic-Indic digits (٠–٩) only if the project's `STANDARDS.md` requires them. Never mix both in one video. `DecimalNumber` always uses Western digits; captions follow the project policy.

## Math, counters, code

- Formulas: `MathTypst` (no TeX) or `MathTex` (LaTeX), typeset, left-to-right; study videos derive step by step with numbers substituted. Setup and syntax: `references/math.md`. Evolve a MathTypst derivation with `.select()` + `ReplacementTransform` (not `TransformMatchingTex`, which is LaTeX-only).
- Counters: `DecimalNumber(v, mob_class=partial(Text, font="Noto Kufi Arabic", weight=BOLD))` + `ChangeDecimalToValue` (`components.big_number`). This is safe only because the counter text is ASCII digits. Keep `unit=None` or an ASCII-only unit (`"%"`); an Arabic `unit=` is rendered through `Text()` and hits the same silent blank-glyph bug forbidden in Arabic text — put an Arabic unit in a separate `ar()` label instead. Set `edge_to_fix` explicitly: `edge_to_fix=RIGHT` when the counter sits to the left of an Arabic label (so it grows leftward, away from the label), `edge_to_fix=LEFT` when it sits to the right. Never morph decimals with `Transform`.
- Code on screen: one `Text` per line, indentation as a numeric offset, line-number gutter, no indent guides, `TypeWithCursor` + `Blink`, `t2c` slice keys from regex spans. Recipe and tested helpers: `references/code-typing.md`. Note: `t2c` slice keys index the original string INCLUDING spaces, while `Text[i:j]` indexes non-whitespace characters only — do not mix the two indexings.

## Timing: picture follows measured speech

- Sentence start = time of its first spoken word. Span = that start → the next sentence's start (last span → audio end), so natural pauses sit inside spans; `spans_from_starts()` asserts the spans add up to the audio duration. Run it before any render.
- Cue with absolute times: `sync_to(t)`, `play_until(t_end, anim…)`. Never add up durations: Manim rounds every `play`/`wait` to whole frames (a `wait` with no updaters rounds down, everything else up, minimum 1 frame; 10 × `wait(0.01)` at 60 fps lasts 0.167 s because each 0.01 s is clamped to the 1-frame minimum, not because of rounding down), so errors accumulate. `SyncedScene` reads `Scene.time` (counts rendered frames) and fails the render when the end differs from `audio_duration` by more than 2 frames or a cue was late. In Manim 0.22.0+ the `Scene.time`/`Wait` frame-rounding divergence is fixed (it existed prior to v0.22.0), so `Scene.time` advances in whole frames; `SyncedScene` still counts frames independently as a cross-check.

```python
from synced_scene import SyncedScene, spans_from_starts
SPANS = spans_from_starts(STARTS, AUDIO)       # STARTS: first-word time of each sentence
class Video(SyncedScene):
    audio_duration = AUDIO                     # ffprobe of the narration
    def construct(self):
        # If the video has the standard intro, the intro plays here INSTEAD of
        # sync_to(STARTS[0]): the intro IS the pre-speech lead-in, so the first
        # sentence starts after it (STARTS[0] >= intro end).
        for i, (start, end) in enumerate(SPANS):
            self.next_section(f"s{i:02d}")     # one section per narration phrase
            self.sync_to(start)
            self.cue_sound("sfx/pop.wav")      # sound at the visual onset, BEFORE the reveal
            self.play_until(max(start + 2 / 60, min(end, start + 1.2)), reveal_rtl(labels[i]))
        self.sync_to(AUDIO)
```

- A full render writes `<Scene>.timeline.json`: section start times, first animation index per section, sound cues, layout issues, late cues.
- **Re-render one section:** `manim ... -n FIRST,LAST --media_dir fix/` (FIRST = that section's `first_play`, LAST = the next section's `first_play` − 1, inclusive; for the FINAL section omit LAST: `-n FIRST,`), WITHOUT `--save_sections` (the combination crashed in 0.21.0). This only works if the full render was made WITH `--save_sections` (so the untouched section clips exist in `partial_movie_files/`); otherwise re-render the whole video. Swap the clip into a list and join: `ffmpeg -f concat -safe 0 -i list.txt -c copy silent.mp4`. A swapped section can shift the total by ≤1 frame, and shifting a non-final section shifts every later section and audio cue out of sync — re-verify downstream cue sync after any swap.
- **Chapters (long videos, parallel render):** one `SyncedScene` class per chapter with `t0` (chapter start) and `audio_duration` (chapter end), cues in global times; render the classes in parallel with one `--media_dir` each, join with `ffmpeg -f concat`, and give `finalize.py --tolerance-frames N` (N = chapters). Merge each chapter's `<Chapter>.timeline.json` (sound cues + lint) into one timeline before `finalize.py`/`qc.py`. Set `--max-inflight-encoders 1` when rendering chapters in parallel (the default 4 oversubscribes CPU cores). Tested: 3 chapters rendered in parallel joined within 1 frame of the audio.

## Render and deliver

- `make final` = `manim -r 3840,2160 --fps 60 --max-inflight-encoders 4 --save_sections`. Parallel workers: each its own `--media_dir` (cache collisions).
- `finalize.py` mixes voice + timeline sounds (never Manim's own mixer: it can drop header/outro sounds; optional music bed ducked under the voice), normalises loudness in two passes (`--standard youtube|ebu|atsc|short`: youtube −14 LUFS / −1 dBTP, ebu −23 / −1, atsc −24 / −2, short −16 / −1 — the −16 LUFS "short" target is a mobile/podcast convention, not an official YouTube Shorts spec), converts colour to BT.709 and tags it, compensates the AAC encoder delay, encodes, and verifies codec, pixel format, colour tags, no edit list, loudness, duration. Exit code 1 = fix before delivering. `loudnorm` resamples to 192 kHz internally (forced back to 48 kHz) and misbehaves on clips shorter than ~3 s.
- Default output: H.264 MP4 (`--crf 14` is a start; for 4K60 flat graphics CRF 16–18 is usually enough; the audit decides). `--codec prores` writes a ProRes 422 HQ `.mov` archive master for institutional delivery. YouTube H.264 upload parameters: High Profile, progressive, 2 consecutive B-frames, closed GOP = half the frame rate, `-movflags +faststart`, stereo 48 kHz AAC-LC at 384 kbps (mono plays about 3 LU louder than stereo at identical LUFS).
- Why the colour and AAC steps: Manim output is coded with the BT.601 matrix and untagged, and players read it as BT.709 (measured shift up to 17 levels per channel; 3 after conversion). Two separate steps happen here and must not be conflated: (a) PIXEL conversion — `scale`/`colorspace` rewrites the YUV values from the BT.601 matrix to BT.709; (b) TAGGING — `h264_metadata` (H.264) or `setparams` (ProRes) writes the BT.709 VUI/frame headers so players interpret the pixels correctly. Tagging alone without conversion leaves the 17-level shift in place while `ffprobe` reports `bt709/bt709/bt709`, so never trust the tags alone: `qc.py` should also sample a decoded frame's RGB background against `theme.py` (within ±4 levels). The AAC encoder adds 1024 samples of delay that an MP4 without edit list does not skip (measured +21 ms = 1.3 frames at 60 fps; ≤0.6 ms after compensation). The 1024-sample trim assumes the native `aac` encoder and at least 25 ms of leading silence in the mix.
- `make package` writes the files, SHA-256 checksums and a manifest with the QC verdict.

## YouTube delivery metadata and safe zones

- Export chapter timestamps from `<Scene>.timeline.json` via `package_delivery.py` (`0:00 Title` format) for the video description.
- Thumbnail: generate from a rendered frame (do not reuse a cover built from a different video); keep critical text inside the central 80 % so the player chrome (bottom progress bar, bottom-right duration badge) never covers it.
- Landscape safe area: the bottom 13 % at 1080p (~140 px, 280 px at 4K) is under the player progress bar on hover; keep lower-thirds above that line (the 90 % title-safe box alone is not enough — its 5 % bottom margin is only 54 px at 1080p).

## Performance budgets (4K 60 fps)

- `use_svg_cache=True` for repeated Arabic text; avoid expensive `always_redraw` vector rebuilds at 60 fps (prefer updaters that only change the changed submobject). Never construct `ar()` inside `always_redraw` (see Visual rules).
- CPU/RAM: one Manim worker per 4 cores and ~8 GB RAM when combining multiprocessing with `--max-inflight-encoders`; monitor with `htop` before adding workers.
- Disk and buffers: a 4K60 render with `--save_sections` keeps the full partial movie files plus one clip per section plus the master — budget several GB per minute of video. `--max-inflight-encoders 4` with the default `--encoder-queue-size 8` holds roughly 1 GB of raw 4K RGBA buffers in the encoder queue before Python/Cairo sees them; lower `--encoder-queue-size` if RAM is tight.

## Audit (on the final muxed file, never only on scene files)

1. Before rendering: stills of every dense scene (`make stills`) and a clean lint.
2. `make qc` (or `python scripts/qc.py FILE --frames frames/`): stream facts, colour tags, loudness, black/frozen/silent spans, opening frame, flash screening, lint issues. `FAIL` blocks delivery.
3. View every extracted frame (1 frame per second at full resolution). Add full-resolution crops of small text. Per frame: clipped or overflowing text (Arabic especially), empty text, overlaps, wrong right-to-left order, more than 6 active elements, safe area, brand marks in place. 1 frame/s misses sub-second flaws (1-frame flash cuts, a 0.5 s contrast collapse): add section-boundary checks and pair lower-resolution contact sheets with full-resolution crops for Arabic glyphs.
4. Sync: for ≥10 sentences extract TWO frames. At the first-word time T, confirm the PRE-CUE frame: the previous visual, with no premature reveal (a `reveal_rtl` label is at alpha 0 at T, so it is NOT on screen yet — do not expect it there). At `min(T + reveal_time, end)` (or `T + 0.6` when the reveal `run_time` is ≤ 0.6 s), confirm full legibility and layout of the new visual.
5. A timestamp the user flags: extract that exact frame and read it before touching any code; report per timestamp.
6. Loop: one comprehensive audit → fix every defect in one batch → re-render only the affected sections → audit again, until the audit finds 0 defects. Never patch one defect at a time.
7. Delivery report: state exactly what was sampled ("1 frame/s of the final file: N frames at 3840×2160, plus K crops"). Say "frame by frame" only if every frame was viewed at full resolution.

## Standard intro/outro (16:9 landscape only; a channel skill or STANDARDS.md overrides it)

Square logo height 1.5 at y = 2.0 · title white bold, height 0.8, centred, with `max_width` = 90 % of the frame width so long Arabic titles never overflow horizontally · description height 0.4 at y = −1.0. Set the height FIRST (`scale_to_fit_height(0.8)`), then clamp the width (`scale_to_fit_width(max_width)` if wider) — clamping width first and then setting height undoes the width clamp. Intro: logo fades in with `shift=DOWN` (from above into place) together with the title (0.6 s each) → wait 1.5 s → description fades in with `shift=UP` (from below) over `run_time=0.6` → hold 1 s (total ≈ 3.7 s). Intro and outro both use this template. It is the only place where text may fade in. Do NOT use this intro on 9:16 Shorts: y = 2.0 with height 1.5 reaches y = 2.75, inside the Shorts top UI zone (~380 px), and a ~4 s silent logo opener at the start of a YouTube video hurts retention — for Shorts keep the opener ≤0.8 s or start the speech/hook visual within ≤1.0 s. Reserve the intro/outro duration in the narration ledger: the intro REPLACES `self.sync_to(STARTS[0])` in Timing (the intro is the lead-in), `STARTS[0]` must be at or after the intro end, and `audio_duration` must include the outro, or `spans_from_starts()` and the `empty_screen` lint will fail.

## Known failures (all reproduced)

| Symptom | Cause → fix |
|---|---|
| Arabic text missing, no error | `Text()` blank bug → `ar()`; lint `empty` |
| `ValueError: Ambiguous style` | raw-token `t2c` → slice keys (`references/code-typing.md`) |
| Arabic letter joining broken / shaping corruption | `disable_ligatures=True` → remove it (it breaks joining; it does not reliably raise `ValueError` in `MarkupText`) |
| `FileNotFoundError: 'dvisvgm'` | no LaTeX → use `MathTypst` or install (`references/math.md`) |
| `NameError: ease_out_cubic` | `from manim.utils.rate_functions import ease_out_cubic` (or `theme.EASE`) |
| Second `.animate` on one mobject ignored | chain: `m.animate.shift(RIGHT).scale(2)` |
| `set_width()` deprecated | `set_width()` is a deprecated `__getattr__` wrapper (works today, not guaranteed) → use `scale_to_fit_width()` or `.width = ...` |
| Vertical render is a small 16:9 band | `config.frame_width = 4.5` (`references/vertical.md`) |
| Crash with `-n` + `--save_sections` | use `-n` alone |
| Picture drifts from the voice | `SyncedScene` absolute cues; never sum durations |
| Audio 21 ms late in the MP4 | `finalize.py` AAC compensation (native `aac` + ≥25 ms leading silence) |
| Colours differ from the Manim preview | pixel conversion missing or tagging only: `finalize.py` converts BT.601→BT.709 pixels (`scale`/`colorspace`) AND tags them (`h264_metadata` for H.264, `setparams` for ProRes); tags alone do not convert pixels |
| Cursor stays mid-screen | `cursor.set_y(line_y)` before each line |
| LaTeX errors in parallel renders | one `--media_dir` per worker |
| `MathTypst` derivation will not morph | `TransformMatchingTex` is LaTeX-only → `.select()` + `ReplacementTransform` |
| Section re-render has no clips to swap | full render was made without `--save_sections` → re-render with it, or re-render the whole video |
| Re-rendering the final section | omit LAST: `-n FIRST,` (no end index) |
