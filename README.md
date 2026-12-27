# Alfarqadi Aliraqi — Institutional Arabic Manim Video Production Pipeline

Studio-grade Arabic RTL explainer video pipeline built on **Manim Community 0.22**, **FFmpeg**, and **Noto Kufi Arabic**, engineered to meet `videos/iraq-digital-govt/STANDARDS.md` (WCAG 2.2 AA contrast across main and vertical Shorts palettes, SMPTE title-safe bounds, Arabic glyph/hamza/initial-baa root fixes, BiDi-immune percentages, direct image-to-image crossfades, and Iraqi voiceover sync & `-14 LUFS` mastering).

## Repository Architecture

Crystal-clear multi-episode separation between **shared reusable framework code** (outside `videos/`) and **episode-specific video code & rendered shot images** (inside `videos/<video-name>/`).

Strict acyclic dependency graph (DAG): `components/tokens.py → components/* → pipeline/* → videos/iraq-digital-govt/{episode_facts,chapters,shorts} → build_video.py / qc_local.py`.

```text
manim/
├── build_video.py              # Unified CLI (preflight, assets, captions, shorts, render, master)
├── qc_local.py                 # Authoritative local QC & deliver/ readiness audit gate
├── Makefile                    # One-command workflows (preflight, test, lint, qc, preview, master)
├── pyproject.toml              # Package metadata, pytest & ruff configuration
├── image-source-domains.txt    # Strict HTTPS open-license media allowlist
├── README.md
├── components/                 # Shared reusable Manim/PIL primitives (ZERO upward imports)
├── pipeline/                   # Shared reusable production pipeline (theme, arabic_text, common,
│                               #   realmedia, audio_master, media_selector, thumbnail_gen)
├── videos/                     # Multi-episode container (one folder per episode)
│   └── iraq-digital-govt/      # Episode: Ministry of Digital Economy & Governance
│       ├── episode_facts.py    # Canonical episode facts registry
│       ├── chapters/           # 14 chapter drivers & shot libraries (anim_base, anim01..14, shots01..14)
│       ├── shorts/             # Episode-specific native 9:16 vertical Shorts (5 catalog scenes)
│       ├── images/             # Rendered shot PNGs across Chapters 01–14 for visual inspection
│       ├── script-round36.txt  # Canonical Arabic script
│       ├── verification-round36.md # Claim audit
│       └── STANDARDS.md        # Binding visual & editorial standards
├── scripts/                    # Publishing & localization automation (localization_and_publish.py)
├── template/                   # Self-contained multi-episode studio template + isolated tests
├── tests/                      # Full root regression & QC test suite
├── assets/                     # Media manifest & local real/graded plates (real/ gitignored)
├── brand/                      # Approved channel logo assets (logo_nobg.svg)
├── deliver/                    # Publishing deliverables (SEO, AR/EN captions, thumbnails manifest)
├── icons/                      # Bundled duotone SVG icon packs
├── plan/                       # Authoritative domain sources registry & upcoming topics
└── preview_shots/              # Synced opening preview stills (01_S01Hook..05_S05Gtmi)
```

| Path | Role |
|---|---|
| `pipeline/theme.py` | Single source of truth for brand palette (`#12002B` dark indigo, `#4B0082` indigo, gold/teal/coral/sky tokens), WCAG 2.2 AA contrast validators (`validate_all_wcag_pairs`, `ensure_contrast`, `best_text_color`), easing curves, and SMPTE safe bounds. |
| `pipeline/arabic_text.py` | Root-fix Arabic typography (`ar()`, `WriteRTL`, `PopIn`): strips optional diacritics, nests detached hamza/madda (`0.025em`) and anomalous dot clusters (`0.045em`), and centres initial/medial baa dots (`STANDARDS.md` §1–§2). |
| `components/` | Reusable parameterized visual component package with zero upward imports: `tokens.py`, `plates.py` (PIL cover-crop, indigo grading, vignette, scrims, framed photo cards), `badges.py` (duotone icons, BiDi-immune `pct_num`, `label_plate`, `pill`, `status_chip`, `hero_plaque`, `bottom_note`, `qmark`), `cards.py` (`info_card`, `stat_card`, `compare_card`, `paper_sheet`, `decree_card`), `charts.py` (`rtl_counter`, `rtl_bar`, `rtl_bar_row`, `rtl_column`, `rtl_ring`, `rtl_waffle`), `three_d.py` (native 3D institutional charts/gauges/plaques), `realmedia.py`, and `layout.py` (persistent top-left brand logo, zero-dimming crossfade transitions, SMPTE clamping, RTL rows). |
| `pipeline/common.py` | Backwards-compatible facade re-exporting all `components/` symbols so chapter imports stay clean and unified. |
| `brand/logo_nobg.svg` | Approved transparent ziggurat-and-orbit channel logo, rasterized at 4K-crisp resolution and pinned top-left (`width=1.32`, `z_index=1000`, never placed on thumbnails). |
| `pipeline/media_selector.py` | Smart shot-to-image sourcing pipeline: maps every image reference across `videos/iraq-digital-govt/chapters/shots01..14` and `components/realmedia.py`, enforces the strict HTTPS allowlist in `image-source-domains.txt`, filters watermarks/logos, ranks high-res 16:9 open-license candidates, provides a deterministic `#12002B` cinematic plate fallback, and writes `assets/media_manifest.json`. |
| `pipeline/realmedia.py` | Facade over `components/realmedia.py` for PIL cinematic grading, scrims, rounded photo cards, unified soft drop shadow (`_shadow_layer`), and RTL GTMI gauge factory. |
| `videos/iraq-digital-govt/episode_facts.py` | Canonical episode facts registry (`$5.6B`, `$84M–$168M`, `94%`, GTMI `0.4642`, etc.) shared across chapters, captions, thumbnails, and SEO. |
| `pipeline/thumbnail_gen.py` | 4K 16:9 Arabic A/B thumbnail generator using unified `#12002B` brand tokens and `Noto Kufi Arabic` (zero channel logo on thumbnails). |
| `videos/iraq-digital-govt/chapters/shots01_*.py` .. `shots14_*.py` | Episode-specific modular shot definitions across all 14 chapters. |
| `videos/iraq-digital-govt/chapters/anim_base.py` & `anim01_*.py` .. `anim14_*.py` | Episode-specific word-cue synchronized chapter scenes (`Chapter01` .. `Chapter14`). |
| `videos/iraq-digital-govt/shorts/` | Episode-specific native 9:16 vertical Shorts package (`theme.py`, `captions.py`, `cards.py`, `scene.py`) with 5 catalog scenes (`IraqTrillionShortScene`, `Short02CloudIraqScene`, `Short03OilVsTechScene`, `Short04Article19Scene`, `Short05FutureDecisionScene`) and full TikTok/YouTube Shorts/Reels UI safe zones. |
| `videos/iraq-digital-govt/images/` | Canonical rendered shot PNGs across Chapters 01–14 (all 5 opening shots `01_S01Hook.png`..`05_S05Gtmi.png` + representative key shots across Chapters 02–14) for direct visual QA. |
| `pipeline/audio_master.py` | Iraqi voiceover word-cue alignment (`align_voiceover_cues`), procedural institutional SFX timeline builder (`build_sfx_timeline`), vertical Shorts `<=28 CPL` captions, 2-pass loudness normalization (`-14 LUFS` YouTube/Shorts / `-23 LUFS` EBU) + BT.709 color tagging + AAC priming trim (`finalize_master`), 48 kHz 24-bit WAV dubbing stems (`export_dubbing_stems`), and SHA-256 release bundling (`package_release`). |
| `build_video.py` & `Makefile` | Unified CLI for preflight checks, asset resolution, Netflix-Arabic SRT/WebVTT caption generation, voiceover sync, SFX timelines, smoke renders, 720p preview / 4K60 master assembly, loudness-normalized mastering, dubbing stems, release packaging, and native 9:16 vertical Shorts. |
| `deliver/` | Publishing deliverables: `metadata_seo.md`, `captions.ar.srt`, `captions.ar.vtt`, `captions.en.srt`, `captions.en.vtt`, `captions_short.ar.srt`, `captions_short.ar.vtt`, `captions_short.en.srt`, `captions_short.en.vtt`, `localization_manifest.json`, and `thumbnails/manifest.json`. |
| `tests/` & `qc_local.py` | Authoritative local sandbox test & 100/100 QC gate (dynamic discovery of all root `tests/test_*.py` + isolated `template/tests/`, main + Shorts WCAG 2.2 AA contrast, retention/pacing & closing-promise audit, streaming SC 2.3.1 flash screening, and live `deliver/` readiness audit). |
| `videos/iraq-digital-govt/` | Episode-specific directory containing `chapters/`, `shorts/`, `episode_facts.py`, `images/`, canonical script (`script-round36.txt`), claim audit (`verification-round36.md`), and binding standards (`STANDARDS.md`). |
| `plan/` | Authoritative domain registry (`مصادر.md`), YouTube source exporter (`sources_tool.py`), and upcoming topics register (`فيديوهات-لاحقا.md`). |
| `template/` | Self-contained multi-episode studio template (`template/scripts/new_project.py`, unified WCAG 2.2 AA `brand/theme.py` & `theme_vertical.py`, `arabic_text.py`, `brand/components.py`, `brand/three_d.py`, 4K `scripts/thumbnails.py`, captions, `-14 LUFS` finalize, layout lint, and QC). |

## Setup & Preflight (Local Sandbox)

### 1. Install System & Python Dependencies
```bash
# Ubuntu / Debian system dependencies (FFmpeg, Noto Kufi Arabic, Cairo/Pango headers)
sudo apt-get update && sudo apt-get install -y \
  ffmpeg fonts-noto-core libcairo2-dev libpango1.0-dev pkg-config

# Editable Python install with Arabic RTL shaping & pytest dev tools (Python >= 3.11)
python3 -m pip install -e ".[arabic,dev]"
```

### 2. Run Environment Preflight & Full QC Gate
```bash
# Verify Python, Manim, FFmpeg/ffprobe, Noto Kufi Arabic, WCAG, script, assets & captions
make preflight
python3 build_video.py --preflight --preflight-json

# Run all root + template pytest suites
make test

# Run the deterministic 100/100 local QC gate
make qc
python3 qc_local.py --audit-deliver
```

## Quick Start Workflows

### 1. Resolve & Verify All Media Assets
```bash
# Fetch open-license 16:9 photos from allowlisted HTTPS domains + procedural #12002B fallback
make assets

# Offline deterministic mode (procedural deep-indigo cinematic plates only)
make assets-offline
```
This populates `assets/real/` (excluded from Git via `.gitignore`) and updates `assets/media_manifest.json`.

### 2. Generate & Validate Arabic Captions (Netflix Timed-Text Rules)
```bash
make captions           # 16:9 main video (<=42 CPL, <=2 lines, <=20 CPS)
make short-captions     # 9:16 vertical Shorts/Reels (<=28 CPL, <=2 lines, <=20 CPS)
make validate-captions  # Validate all deliver/captions*.{srt,vtt}
```

### 3. Native 9:16 Vertical Shorts & Thumbnails
```bash
# Render primary native 9:16 Short (1080x1920 @ 30fps preview)
make short

# Render native 9:16 4K60 Short (2160x3840 @ 60fps; override SHORT_SCENE as needed)
make short-4k
make short-4k SHORT_SCENE=Short02CloudIraqScene

# Render all 5 catalog vertical Shorts scenes
make short-all

# Unified CLI equivalents (native 9:16 without requiring --video)
python3 build_video.py --short
python3 build_video.py --short-4k --short-scene Short03OilVsTechScene

# Generate 4K 16:9 Arabic A/B thumbnails (no channel logo, #12002B base)
make thumbnails
```

### 4. Audio Mastering, Dubbing Stems & Release Packaging
```bash
# Align Iraqi voiceover word timestamps -> build/ledger.json
make align WORDS=audio/words.json

# Generate institutional SFX timeline -> build/sfx.timeline.json
make sfx

# Loudness-normalize (-14 LUFS YouTube/Shorts) + BT.709 + AAC priming trim
make finalize VIDEO=deliver/ministry_digital_economy_master.mp4 VOICE=audio/narration_iq.wav OUT=deliver/ministry_v1_4k60.mp4

# Export verified 48 kHz 24-bit stereo WAV dubbing stems (dialogue, SFX bus, M&E)
make stems VOICE=audio/narration_iq.wav STEMS_DIR=deliver/stems

# Bundle final deliverables with SHA-256 checksums
make package PACKAGE_OUT=deliver/release_bundle
```

### 5. Render Main 16:9 Video Targets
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

### 6. Multi-Episode Studio Scaffolding (`template/`)
Spin up a self-contained, ready-to-render episode workspace with unified WCAG 2.2 AA design tokens, channel logos (`brand/logo_nobg.png` and `brand/*.svg`), strict `Noto Kufi Arabic` typography, forced-alignment Arabic reveals, 2D/3D components, 9:16 Shorts, 4K thumbnails, captions, `-14 LUFS` / `-1.0 dBTP` mastering, layout lint, and QC:
```bash
# Scaffold a new episode via root Makefile (default destination: episodes/<SLUG>)
make new-episode SLUG=ep02_cloud_iraq TITLE="الحوسبة السحابية في العراق"

# Or invoke the scaffolder directly with a custom destination
python3 template/scripts/new_project.py episodes/ep02_cloud_iraq \
  --name ep02_cloud_iraq \
  --title "الحوسبة السحابية في العراق"

# Enter the scaffolded episode and run preflight, captions, 4K thumbnails, Shorts, mastering & QC
cd episodes/ep02_cloud_iraq
make preflight
make demo
make captions && make validate-captions
make thumbnails HEADLINE="الحوسبة السحابية في العراق" SUBLINE="فرصة رقمية حقيقية"
make short-final
make package
```
