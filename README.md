# Alfarqadi Aliraqi — Institutional Arabic Manim Video Production Pipeline

Studio-grade Arabic RTL explainer video pipeline built on **Manim Community 0.22**, **FFmpeg**, and **Noto Kufi Arabic**, targeting exclusively the **main 16:9 long-form video** (`videos/iraq-digital-govt/`) and engineered for studio-grade production quality (WCAG 2.2 AA contrast, SMPTE title-safe bounds, Arabic glyph/hamza/initial-baa root fixes, BiDi-immune percentages, direct image-to-image crossfades, YouTube 8K60 H.265 Main **ITU-R BT.709 SDR** + Facebook 1080p60 H.264 **BT.709 SDR** mastering, and Iraqi voiceover sync & `-14 LUFS` loudness).

## Repository Architecture

Strict acyclic dependency graph (DAG): `components/tokens.py → components/* → pipeline/* → videos/<episode>/chapters/* → pipeline/build_video.py / pipeline/qc_local.py`.

```text
manim/
├── Makefile                    # One-command workflows (preflight, test, lint, qc, preview, master)
├── pyproject.toml              # Package metadata, pytest & ruff configuration
├── README.md
├── videos/
│   └── iraq-digital-govt/      # Self-contained main 16:9 long-form episode directory
│       ├── chapters/           # 14 chapter drivers & shot libraries (anim_base, anim01..14, shots01..14)
│       ├── clips/              # Canonical 140/140 HD (1280x720) rendered shot preview PNGs
│       ├── captions/           # Netflix/WCAG timed-text captions (captions.{ar,en}.{srt,vtt})
│       ├── episode_facts.py    # Canonical episode facts registry
│       ├── script-round36.txt  # Canonical narration script
│       ├── verification-round36.md
│       ├── metadata_seo.md     # YouTube/Facebook SEO titles, chapters & verified sources
│       ├── engagement_kit.md   # Pinned comments & community engagement kit
│       ├── analytics_cadence.json # Publishing schedule & 8K60/1080p60 checklists
│       ├── localization_manifest.json # Bilingual caption sync & dubbing stem spec
│       └── thumbnails/         # Strict two-cover Variant B output: youtube_4k.png (3840x2160), facebook_1080p.png (1920x1080) & manifest.json only
├── pipeline/                   # Shared production modules & CLIs (build_video.py, qc_local.py,
│                               #   qc_core.py, localization_and_publish.py, captions.py, common.py,
│                               #   episode.py, audio_master.py, media_selector.py, thumbnail_gen.py)
├── components/                 # Reusable Manim/PIL primitives (tokens, arabic, plates, badges,
│                               #   cards, charts, three_d, layout, icons, cues, sync, realmedia)
├── tests/                      # Full root regression & QC test suite
├── assets/
│   ├── brand/                  # Approved channel logo assets (logo_nobg.svg, logo_nobg.png, banners)
│   ├── emblems/                # Official institutional emblems (Ministry of Digital Economy & Governance — MoDEG)
│   ├── icons/                  # Bundled SVG icon packs (bootstrap, fa_pro, material)
│   ├── image-source-domains.json # Strict HTTPS open-license media allowlist
│   ├── people/                 # High-resolution people portraits (shared across episodes; framed + uniform sizing)
│   ├── sfx/                    # Procedural institutional SFX audio assets (WAV)
│   └── media_manifest.json     # Curated 8K-plate Iraqi media manifest (assets/real/ gitignored; strict fail-fast photo contract)
└── plan/                       # Authoritative domain sources registry & upcoming topics
```

| Path | Role |
|---|---|
| `components/tokens.py` | Single source of truth for brand palette (`#12002B` dark indigo, `#4B0082` indigo, gold/teal/coral/sky tokens), WCAG 2.2 AA contrast validators (`validate_all_wcag_pairs`, `ensure_contrast`, `best_text_color`), easing curves, and SMPTE safe bounds. |
| `components/arabic.py` | Root-fix Arabic typography (`ar()`, `WriteRTL`, `PopIn`): strips optional diacritics, nests detached hamza/madda (`0.025em`) and anomalous dot clusters (`0.045em`), and centres initial/medial baa dots. |
| `components/` | Reusable parameterized visual component package with zero upward imports: `tokens.py`, `plates.py` (PIL cover-crop, indigo grading, vignette, scrims, framed photo cards), `badges.py` (duotone icons, BiDi-immune `pct_num`, `label_plate`, `pill`, `status_chip`, `hero_plaque`, `bottom_note`, `qmark`), `cards.py` (`info_card`, `stat_card`, `compare_card`, `paper_sheet`, `decree_card`), `charts.py` (`rtl_counter`, `rtl_bar`, `rtl_bar_row`, `rtl_column`, `rtl_ring`, `rtl_waffle`), `three_d.py` (native 3D institutional charts/gauges/plaques), `realmedia.py`, and `layout.py` (persistent top-left brand logo, zero-dimming crossfade transitions, SMPTE clamping, RTL rows). |
| `pipeline/common.py` | Backwards-compatible facade re-exporting all `components/` symbols so chapter imports stay clean and unified. |
| `assets/brand/logo_nobg.svg` | Approved transparent ziggurat-and-orbit channel logo, rasterized at 4K-crisp resolution and pinned top-left (`width=1.32`, `z_index=1000`, never placed on thumbnails). |
| `pipeline/media_selector.py` | Smart shot-to-image sourcing pipeline: maps every image reference across `videos/iraq-digital-govt/chapters/shots01..14` and `components/realmedia.py`, enforces the strict HTTPS allowlist in `assets/image-source-domains.json`, filters watermarks/logos/foreign currencies/off-subject scenes, ranks high-res 16:9 open-license Iraqi candidates, enforces a strict fail-fast photo contract (no silent indigo fallback plates), and writes `assets/media_manifest.json`. |
| `components/realmedia.py` | PIL cinematic grading, scrims, rounded photo cards, unified soft drop shadow (`_shadow_layer`), and RTL GTMI gauge factory. |
| `videos/iraq-digital-govt/episode_facts.py` | Canonical episode facts registry (`$5.6B`, `$84M–$168M`, `$11.43B`, `94%`, GTMI `0.4642`, and Category B caveats) shared across chapters, captions, thumbnails, and SEO. |
| `pipeline/thumbnail_gen.py` | Strict two-cover Arabic thumbnail generator (`youtube_4k.png` 3840×2160 + `facebook_1080p.png` 1920×1080 only inside `thumbnails/`, zero channel logo, `#12002B` + `modeg-bg.png` relief + Iraqi tricolor bar, `Noto Kufi Arabic`; optional `<2 MB` JPEG export allowed only to an explicit external path outside `thumbnails/`). |
| `videos/iraq-digital-govt/chapters/shots01_*.py` .. `shots14_*.py` | Modular shot definitions across all 14 chapters. |
| `videos/iraq-digital-govt/chapters/anim_base.py` & `anim01_*.py` .. `anim14_*.py` | Word-cue synchronized chapter scenes (`Chapter01` .. `Chapter14`). |
| `pipeline/audio_master.py` | Iraqi voiceover word-cue alignment (`align_voiceover_cues`), procedural institutional SFX timeline builder (`build_sfx_timeline`), 2-pass loudness normalization (`-14 LUFS` YouTube / `-23 LUFS` EBU) + YouTube 8K60 H.265 Main **ITU-R BT.709 SDR** (`libx265`, `yuv420p`, `hvc1`) & Facebook 1080p60 H.264 **BT.709 SDR** color tagging + AAC priming trim (`finalize_master`), 48 kHz 24-bit WAV dubbing stems (`export_dubbing_stems`), and SHA-256 release bundling (`package_release`). |
| `pipeline/build_video.py` & `Makefile` | Unified CLI for preflight checks, asset resolution, Netflix-Arabic SRT/WebVTT caption generation, voiceover sync, SFX timelines, smoke renders, 720p preview / YouTube 8K60 (`7680x4320` @ 60fps, H.265 Main BT.709 SDR) & Facebook 1080p60 (`1920x1080` @ 60fps, H.264 BT.709 SDR) master assembly, loudness-normalized mastering, dubbing stems, and release packaging for the main 16:9 video under `videos/<video-name>/`. |
| `videos/iraq-digital-govt/` | Self-contained episode directory: canonical script (`script-round36.txt`), claim audit (`verification-round36.md`), chapters, canonical HD shot previews (`clips/`), bilingual captions (`captions/captions.{ar,en}.{srt,vtt}`), strict two-cover Variant B outputs (`thumbnails/youtube_4k.png`, `thumbnails/facebook_1080p.png`, `thumbnails/manifest.json`), and all publishing deliverables (`metadata_seo.md`, `localization_manifest.json`, `analytics_cadence.json`, `engagement_kit.md`). |
| `tests/` & `pipeline/qc_local.py` | Authoritative local sandbox test & 100/100 QC gate (dynamic discovery of all root `tests/test_*.py`, WCAG 2.2 AA contrast, retention/pacing & closing-promise audit, streaming SC 2.3.1 flash screening, and live episode delivery readiness audit). |
| `plan/` | Authoritative domain registry (`مصادر.md`), YouTube source exporter (`sources_tool.py`), and upcoming topics register (`فيديوهات-لاحقا.md`). |
| `pipeline/episode.py` | Multi-episode studio scaffolder (`make new-episode`) spinning up new 16:9 episode directories under `videos/<slug>/` wired directly to shared `components/` and `pipeline/`. |

## Setup & Preflight (Local Sandbox)

### 1. Install System & Python Dependencies
```bash
# Ubuntu / Debian system dependencies (FFmpeg, Noto Kufi Arabic, Cairo/Pango headers)
sudo apt-get update && sudo apt-get install -y \
  ffmpeg fonts-noto-core libcairo2-dev libpango1.0-dev pkg-config

# One-command Python dev/arabic install + preflight verification
make setup
```

### 2. Run Environment Preflight & Full QC Gate
```bash
# Verify Python, Manim, FFmpeg/ffprobe, Noto Kufi Arabic, WCAG, script, assets & captions
make preflight
python3 pipeline/build_video.py --preflight --preflight-json

# Run all root + template pytest suites
make test

# Run the deterministic 100/100 local QC gate
make qc
python3 pipeline/qc_local.py --audit-deliver
```

## Quick Start Workflows

### 1. Resolve & Verify All Media Assets (Fail-Fast Photo Contract)
```bash
# Fetch open-license 16:9 Iraqi photos from allowlisted HTTPS domains (fail-fast if a local photo is missing)
make assets
```
This populates `assets/real/` (excluded from Git via `.gitignore`) and validates `assets/media_manifest.json` (8K `7680x4320` plate specs; missing local photos fail fast with a descriptive `FileNotFoundError` instead of falling back silently to flat indigo plates).

### 2. Generate & Validate Arabic Captions (Netflix Timed-Text Rules)
```bash
make captions           # 16:9 main video (<=42 CPL, <=2 lines, <=20 CPS) -> videos/iraq-digital-govt/captions/
make validate-captions  # Validate videos/iraq-digital-govt/captions/captions.{ar,en}.{srt,vtt}
```

### 3. Strict Two-Cover 4K / 1080p Thumbnails
```bash
# Generate canonical youtube_4k.png (3840x2160) and facebook_1080p.png (1920x1080) only inside thumbnails/
make thumbnails
```

### 4. Audio Mastering, Dubbing Stems & Release Packaging
```bash
# Align Iraqi voiceover word timestamps -> build/ledger.json
make align WORDS=audio/words.json

# Generate institutional SFX timeline -> build/sfx.timeline.json
make sfx

# Loudness-normalize (-14 LUFS) + YouTube 8K60 H.265 Main BT.709 SDR / Facebook 1080p60 H.264 BT.709 SDR + AAC priming trim
make finalize VIDEO=videos/iraq-digital-govt/ministry_digital_economy_master.mp4 VOICE=audio/narration_iq.wav OUT=videos/iraq-digital-govt/ministry_v1_youtube_8k60.mp4

# Export verified 48 kHz 24-bit stereo WAV dubbing stems (dialogue, SFX bus, M&E)
make stems VOICE=audio/narration_iq.wav STEMS_DIR=videos/iraq-digital-govt/dubbing_stems

# Bundle final deliverables with SHA-256 checksums
make package PACKAGE_OUT=videos/iraq-digital-govt/release_bundle
```

### 5. Render Main 16:9 Video Targets
```bash
# Fast 720p smoke stills for modified shots ONLY (skips untouched shots) -> /tmp/smoke_*.png
make smoke

# Smoke stills for explicit shot(s) only
make smoke SHOTS=S02NoLaw
python3 pipeline/build_video.py --smoke --shots S01Hook,S02NoLaw

# Local QC rendering smoke frames only for modified shots (or explicit shots)
make qc
make qc SHOTS=S02NoLaw

# Preview only modified shots (720p30) or single chapter preview
python3 pipeline/build_video.py --preview --modified-only
python3 pipeline/build_video.py --chapter 1 --preview

# Full 14-chapter preview (720p30) or YouTube 8K60 (7680x4320 @ 60fps) / Facebook 1080p60 (1920x1080 @ 60fps) master
make preview
make master
```

### 6. Multi-Episode Studio Scaffolding (`pipeline/episode.py`)
Spin up a self-contained, ready-to-render 16:9 episode workspace with unified WCAG 2.2 AA design tokens, channel logos (`assets/brand/logo_nobg.png` and `assets/brand/*.svg`), strict `Noto Kufi Arabic` typography, forced-alignment Arabic reveals, 2D/3D components, 4K thumbnails, captions, `-14 LUFS` / `-1.0 dBTP` mastering, layout lint, and QC:
```bash
# Scaffold a new episode via root Makefile (default destination: videos/<SLUG>)
make new-episode SLUG=ep02_cloud_iraq TITLE="الحوسبة السحابية في العراق"

# Or invoke the scaffolder directly with a custom destination
python3 pipeline/episode.py videos/ep02_cloud_iraq \
  --name ep02_cloud_iraq \
  --title "الحوسبة السحابية في العراق"

# Enter the scaffolded episode and run preflight, captions, 4K thumbnails, mastering & QC
cd videos/ep02_cloud_iraq
make preflight
make demo
make captions && make validate-captions
make thumbnails HEADLINE="الحوسبة السحابية في العراق" SUBLINE="فرصة رقمية حقيقية"
make package
```
