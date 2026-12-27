# Alfarqadi Aliraqi — Institutional Arabic Manim Video Production Pipeline

Studio-grade Arabic RTL explainer video pipeline built on **Manim Community 0.22.1**, **FFmpeg**, and **Noto Kufi Arabic**, engineered to meet `video/STANDARDS.md` (WCAG 2.2 AA contrast, SMPTE title-safe bounds, Arabic glyph/hamza/initial-baa root fixes, BiDi-immune percentages, direct image-to-image crossfades, and 7th Loop Iraqi voiceover sync & mastering).

## Repository Architecture

| Path | Role |
|---|---|
| `theme.py` | Single source of truth for brand palette (`#12002B` dark indigo, `#4B0082` indigo, gold/teal/coral/sky tokens), WCAG 2.2 AA contrast validators (`validate_palette`, `ensure_contrast`, `best_text_color`), easing curves, and SMPTE safe bounds. |
| `arabic_text.py` | Root-fix Arabic typography (`ar()`, `WriteRTL`, `PopIn`): strips optional diacritics, nests detached hamza/madda (`0.025em`) and anomalous dot clusters (`0.045em`), and centres initial/medial baa dots (`STANDARDS.md` §1–§2). |
| `components/` | Reusable parameterized visual component package: `plates.py` (PIL cover-crop, indigo grading, vignette, scrims, framed photo cards), `badges.py` (duotone icons, BiDi-immune `pct_num`, `label_plate`, `pill`, `status_chip`, `hero_plaque`, `bottom_note`, `qmark`), `cards.py` (`info_card`, `stat_card`, `compare_card`, `paper_sheet`), `charts.py` (`rtl_counter`, `rtl_bar`, `rtl_bar_row`, `rtl_column`, `rtl_ring`, `rtl_waffle`), and `layout.py` (persistent top-left brand logo, zero-dimming crossfade transitions, SMPTE clamping, RTL rows). |
| `common.py` | Backwards-compatible facade re-exporting all `components/` symbols so existing chapter imports stay clean and unbroken. |
| `brand/logo_nobg.svg` | Approved transparent ziggurat-and-orbit channel logo, rasterized at 4K-crisp resolution and pinned top-left (`width=1.32`, `z_index=1000`, never placed on thumbnails). |
| `media_selector.py` | Smart shot-to-image sourcing pipeline: maps every image reference across `shots01`–`shots14` and `anim01`–`anim14`, enforces the strict HTTPS allowlist in `image-source-domains.txt`, filters watermarks/logos, ranks high-res 16:9 open-license candidates, provides a deterministic `#12002B` cinematic plate fallback, and writes `assets/media_manifest.json`. |
| `realmedia.py` | PIL cinematic grading, scrims, rounded photo cards, unified soft drop shadow (`_shadow_layer`), and RTL GTMI gauge factory. |
| `shots01_*.py` .. `shots14_*.py` | Modular shot definitions across all 14 chapters. |
| `anim01_*.py` .. `anim14_*.py` | Word-cue synchronized chapter scenes (`Chapter01` .. `Chapter14`). |
| `audio_master.py` | 7th Loop hooks: Iraqi voiceover word-cue alignment (`align_voiceover_cues`), institutional SFX timeline builder (`build_sfx_timeline`), vertical Shorts `<=28 CPL` captions, 2-pass loudness normalization (`-14 LUFS` YouTube / `-16 LUFS` Shorts / `-23 LUFS` EBU) + BT.709 color tagging + AAC priming trim (`finalize_master`), `1080x1920` vertical Shorts packaging, and SHA-256 release bundling. |
| `build_video.py` & `Makefile` | Unified CLI for asset resolution, Netflix-Arabic SRT/WebVTT caption generation, voiceover sync, SFX timelines, smoke renders, 720p preview / 4K60 master assembly, loudness-normalized mastering, and vertical Shorts packaging. |
| `deliver/` | Publishing deliverables: `metadata_seo.md` (YouTube title, timestamped chapters, verified sources, `#12002B` no-logo thumbnail spec, Facebook/TikTok notes), `captions.ar.srt`, `captions.ar.vtt`, and `captions_short.ar.srt`. |
| `tests/test_video_pipeline.py` & `qc_local.py` | Local sandbox test & QC suite (WCAG, RTL/BiDi, `components/` package, logo, 28-module import checks, media allowlist & integrity, 7th Loop audio/mastering hooks, and actual Manim smoke renders). |
| `video/` | Verified script (`script-round36.txt`), claim audit (`verification-round36.md`), and binding standards (`STANDARDS.md`). |
| `plan/` | Authoritative domain registry (`مصادر.md`) and upcoming topics register (`فيديوهات-لاحقا.md`). |

## Quick Start (Local Sandbox)

### 1. Resolve & Verify All Media Assets
```bash
# Fetch open-license 16:9 photos from allowlisted HTTPS domains + procedural #12002B fallback
make assets

# Offline deterministic mode (procedural deep-indigo cinematic plates only)
make assets-offline
```
This populates `assets/real/` (excluded from Git via `.gitignore`) and updates `assets/media_manifest.json`.

### 2. Generate Arabic Captions (Netflix Arabic Timed-Text Rules)
```bash
make captions        # 16:9 main video (<=42 CPL, <=2 lines, <=20 CPS)
make short-captions  # 9:16 vertical Shorts/Reels (<=28 CPL, <=2 lines, <=20 CPS)
```

### 3. Audio, Iraqi Voiceover Sync, SFX & Final Mastering (7th Loop)
```bash
# Align Iraqi voiceover word timestamps (WhisperX / faster-whisper / CTC) -> build/ledger.json
python3 build_video.py --align audio/words.json

# Generate institutional SFX timeline -> build/sfx.timeline.json
make sfx

# Loudness-normalize (-14 LUFS YouTube / -16 LUFS Short) + BT.709 + AAC priming trim
make finalize VIDEO=deliver/ministry_digital_economy_master.mp4 VOICE=audio/narration_iq.wav OUT=deliver/ministry_v1_4k60.mp4

# Package 1080x1920 vertical Short / Facebook Reel with safe-zone captions
make short VIDEO=deliver/ministry_v1_4k60.mp4
```

### 4. Run Local Sandbox Tests & QC
```bash
make test
make qc
```

### 5. Render Video Targets
```bash
# Fast 720p smoke stills for modified shots ONLY (skips untouched shots) -> /tmp/smoke_*.png
make smoke

# Smoke stills for explicit shot(s) only
make smoke SHOTS=S02NoLaw
python3 build_video.py --smoke --shots S01Hook,S02NoLaw

# Local QC rendering smoke frames only for modified shots (or explicit shots)
make qc
make qc SHOTS=S02NoLaw

# Preview only modified shots (720p30) or single chapter preview
python3 build_video.py --preview --modified-only
python3 build_video.py --chapter 1 --preview

# Full 14-chapter preview (720p30) or 4K60 master
make preview
make master
```
