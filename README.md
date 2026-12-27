# Alfarqadi Aliraqi — Institutional Arabic Manim Video Production Pipeline

Studio-grade Arabic RTL explainer video pipeline built on **Manim Community 0.22.1**, **FFmpeg**, and **Noto Kufi Arabic**, engineered to meet `video/STANDARDS.md` (WCAG 2.2 AA contrast, SMPTE title-safe bounds, Arabic glyph/hamza/initial-baa root fixes, BiDi-immune percentages, and direct image-to-image crossfades).

## Repository Architecture

| Path | Role |
|---|---|
| `theme.py` | Single source of truth for brand palette (`#12002B` dark indigo, `#4B0082` indigo, gold/teal/coral/sky tokens), WCAG 2.2 AA contrast validators (`validate_palette`, `ensure_contrast`, `best_text_color`), easing curves, and SMPTE safe bounds. |
| `arabic_text.py` | Root-fix Arabic typography (`ar()`, `WriteRTL`, `PopIn`): strips optional diacritics, nests detached hamza/madda (`0.025em`) and anomalous dot clusters (`0.045em`), and centres initial/medial baa dots (`STANDARDS.md` §1–§2). |
| `common.py` | Unified shared components (`header`, `ensure_logo`, `crossfade_plate`, `rtl_row`, `big`, `bignum`, `pct_num`, `label_plate`, `badge_clear`, `divider`, `safe_clamp`, `clamp_safe`, `uniform_fit`, `pill`, `clear_of`, `hero_plaque`, `bottom_note`, `secondary_lines`, `converge_arrow`, `arabic_question`, `deep_icon`). All icon and logo paths are strictly repo-relative. |
| `brand/logo_nobg.svg` | Approved transparent ziggurat-and-orbit channel logo, rasterized at 4K-crisp resolution and pinned top-left (`width=1.32`, `z_index=1000`, never placed on thumbnails). |
| `media_selector.py` | Smart shot-to-image sourcing pipeline: maps every image reference across `shots01`–`shots14` and `anim01`–`anim14`, enforces the strict HTTPS allowlist in `image-source-domains.txt`, filters watermarks/logos, ranks high-res 16:9 open-license candidates, provides a deterministic `#12002B` cinematic plate fallback, and generates `IMAGE-SOURCES.md`. |
| `realmedia.py` | PIL cinematic grading, scrims, rounded photo cards, unified soft drop shadow (`_shadow_layer`), and RTL GTMI gauge factory. |
| `shots01_*.py` .. `shots14_*.py` | Modular shot definitions across all 14 chapters. |
| `anim01_*.py` .. `anim14_*.py` | Word-cue synchronized chapter scenes (`Chapter01` .. `Chapter14`). |
| `build_video.py` & `Makefile` | Unified CLI for asset resolution, Netflix-Arabic SRT/WebVTT caption generation, smoke renders, and 720p preview / 4K60 master assembly with FFmpeg crossfades. |
| `deliver/` | Publishing deliverables: `metadata_seo.md` (YouTube title, timestamped chapters, verified sources, `#12002B` no-logo thumbnail spec, Facebook/TikTok notes), `captions.ar.srt`, and `captions.ar.vtt`. |
| `tests/test_video_pipeline.py` & `qc_local.py` | Local sandbox test & QC suite (WCAG, RTL/BiDi, logo, 28-module import checks, media allowlist & integrity, and actual Manim smoke renders). |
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
This populates `assets/real/` (excluded from Git via `.gitignore`) and updates `IMAGE-SOURCES.md` and `assets/media_manifest.json`.

### 2. Generate Arabic Captions (Netflix Arabic Timed-Text Rules)
```bash
make captions
```
Produces `deliver/captions.ar.srt` and `deliver/captions.ar.vtt` (≤42 CPL, ≤2 lines, ≤20 CPS, ≥2-frame gap, no line ending on a function word).

### 3. Run Local Sandbox Tests & QC
```bash
make test
make qc
```
Runs WCAG 2.2 AA checks, Arabic RTL & BiDi `pct_num()` verification, `brand/logo_nobg.svg` rasterization checks, clean imports of all 28 `shots*.py`/`anim*.py` modules, security/portability audits (zero hardcoded home paths, strict HTTPS domain allowlist), and real Manim smoke renders with frame-pixel verification.

### 4. Render Video Targets
```bash
# Fast 720p smoke stills -> /tmp/smoke_*.png
make smoke

# Single chapter preview (720p30)
python3 build_video.py --chapter 1 --preview

# Full 14-chapter preview (720p30) or 4K60 master
make preview
make master
```
