# Standards the studio template implements

Large organisations (broadcasters, streamers, design-system teams, governments) publish these rules. The template
turns each one into a number in `brand/theme.py` or a check in `scripts/`. Sources: `references/sources.txt`.
Rule of use: when a project standard (STANDARDS.md) disagrees, the project standard wins.

| Area | Rule | Where it lives |
|---|---|---|
| Safe areas | Title-safe 90 % (text, logos), action-safe 93 % of the 16:9 frame (SMPTE ST 2046-1, EBU R 95; Netflix follows SMPTE) | `theme.safe_bounds()`, lint `outside` |
| Vertical safe zone | Conservative ad zone on 1080×1920: top 15 %, bottom 35 %, left 4.4 %, right 17.8 % (platform UI covers the edges; sources disagree, relax only after a phone check) | `theme.safe_bounds()` when the frame is vertical |
| Loudness | `youtube` -14 LUFS / -1 dBTP (web) · `ebu` -23 LUFS ±0.5 / -1 dBTP (EBU R 128) · `atsc` -24 LKFS ±2 / -2 dBTP (ATSC A/85) · `short` -16 LUFS / -1 dBTP (ITU-R BS.2434 short-form) | `finalize.py --standard`, `qc.py --standard` |
| Colour | Rec.709 (BT.709) tags on every deliverable; Manim output is BT.601-coded and untagged, so convert | `finalize.py` |
| Contrast | WCAG 2.2 AA: 4.5:1 text, 3:1 large text (WCAG: ≥ 18 pt, or ≥ 14 pt bold; the lint approximates large as Manim font size ≥ 36) and 3:1 for graphics | `theme.validate_palette()`, lint `contrast` |
| Colour-blind safety | Okabe-Ito palette for every data series | `theme.C.DATA` |
| Flashing | WCAG 2.2 SC 2.3.1: no more than 3 flashes in any second — general flash (opposing luminance change ≥ 10 % with darker state < 0.8) AND saturated red flash (`R/(R+G+B) ≥ 0.8` with `(R-G-B)*320` delta ≥ 20), over ≥ 25 % of a 10° field ≈ 2.8 % of the screen. Avoid strobing `ShowPassingFlash`/full-screen flashes | `qc.py` streaming RGB flash screening (12 fps, general + saturated red) |
| Captions | Netflix Arabic timed-text style: ≤ 42 characters per line, ≤ 2 lines, ≤ 20 characters/s (adults), duration 0.833-7 s, 2-frame gap, bottom-heavy two-line cues, no line ending on a short function word, no italics, numbers 1-10 spelled out | `captions.py` |
| Motion | IBM Carbon tokens: durations 70 / 110 / 150 / 240 / 400 / 700 ms; productive easing `cubic-bezier(0.2,0,0.38,0.9)`, entrance `(0,0,0.38,0.9)`, exit `(0.2,0,1,0.9)`; expressive `(0.4,0.14,0.3,1)` for the one big moment per scene; strictly linear motion looks unnatural except for continuous motion | `theme.DUR`, `theme.EASE` |
| Delivery | H.264 MP4 (High profile, 4:2:0, 2 B-frames, closed GOP of fps/2, AAC-LC 48 kHz 384 kbps, fast start, no edit list). Archive/institutional master: ProRes 422 HQ 10-bit 4:2:2 `.mov` with PCM 24-bit. Package with SHA-256 checksums and a manifest | `finalize.py`, `package_delivery.py` |
| A/V sync | Picture and sound within one frame. Measured with this toolchain: ≤ 0.6 ms (needs the AAC delay compensation in `finalize.py`) | `finalize.py` |
| Covers & Thumbnails | Institutional indigo (`#12002B`) identity (`modeg_indigo_identity`, matching official institutional cover layouts 1:1 with subtle left-side architectural relief fading into `#12002B`, bottom full-width Iraqi tricolor strip, commanding pure-white official emblem panel `clean_white_square` on the right spanning `≥ 72%` of frame height without shrinking, thin vertical divider line, and right-aligned Arabic headline + subtitle pillars) or documentary photographic scrim (`photographic_scrim`, with clean dark bottom-right YouTube timestamp zone `mean < 45.0`); **≤ 4 words per headline line** (≤ 7 total), `Noto Kufi Arabic Bold`, WCAG 2.2 AA/AAA (≥ 4.5:1), **zero** cartoon/clip-art icons, crooked 3D boxes/plaques, or channel logos. **Platform cover profiles:** `youtube-4k` (`3840×2160`, 16:9), `facebook-1080p` (`1920×1080`, 16:9), and **future-only** `vertical-9x16` (`1080×1920`, 9:16 with top 15% / bottom 35% safe zone — strictly disabled/unemitted for `iraq-digital-govt`) | `pipeline/thumbnail_gen.py`, `pipeline/qc_local.py`, `scripts/thumbnails.py` |

## Explainer design (Mayer's multimedia principles, effect sizes from Mayer's overview)

- Coherence: remove decoration and background clutter that does not teach (d ≈ 0.86).
- Signaling: highlight what matters (`Circumscribe`, colour, opacity tiers) (d ≈ 0.70).
- Redundancy: do not put the full narration on screen as text. On-screen text = key terms and short phrases (≤ 7 words). Captions are a separate accessibility track: closed captions for long videos, burned-in only for Shorts or muted autoplay.
- Spatial contiguity: label objects next to what they name, not in a legend (d ≈ 0.82).
- Temporal contiguity: the visual appears when the narration says it (this is what the ledger and `SyncedScene` guarantee).
- Segmenting: one claim per scene/section; pause between sections (the ledger's span pauses).
- Voice: a friendly human voice beats a machine voice for learning; use a placeholder voice only for tests.

## Reading a QC verdict

`FAIL` blocks delivery: fix and re-run. `WARN` needs a human decision recorded in the delivery report (for example a deliberate 6 s hold on one diagram). A `PASS` from `qc.py` never replaces the frame audit (1 frame/s at full resolution).
