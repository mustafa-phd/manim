# Institutional Arabic Manim Video Pipeline — Root Makefile
# Run `make help` to list all targets and configurable CLI variables.

PYTHON          ?= python3
STANDARD        ?= youtube
CODEC           ?= hevc
MEZZANINE_CODEC ?= ffv1
EPISODE              ?= iraq-digital-govt
EPISODE_DIR          ?= videos/$(EPISODE)
OUT                  ?= $(EPISODE_DIR)/$(EPISODE)_master.mp4
YOUTUBE_8K60_OUT     ?= $(EPISODE_DIR)/$(EPISODE)_youtube_8k60.mp4
FACEBOOK_1080P60_OUT ?= $(EPISODE_DIR)/$(EPISODE)_facebook_1080p60.mp4
STEMS_DIR            ?= $(EPISODE_DIR)/dubbing_stems
CLIPS_DIR            ?= $(EPISODE_DIR)/clips
PKG_OUT     ?= $(EPISODE_DIR)/release_package
PACKAGE_OUT ?= $(PKG_OUT)
VIDEOS_DIR   ?= videos
EPISODES_DIR ?= videos

.PHONY: help setup new-episode assets assets-offline hydrate-assets captions validate-captions \
        sfx align thumbnails brand-assets qc-brand preflight smoke export-clips audit-clips refresh-stale-clips draft preview master finalize \
        youtube-8k60 facebook-1080p60 \
        dubbing-stems stems package \
        test test-audio lint compile qc clean

help:
	@echo "Institutional Arabic Manim Pipeline Targets (Main 16:9 Long-Form Video Only):"
	@echo "  help              Show this help summary and configurable variables"
	@echo "  setup             Install Python dev/arabic dependencies (pip install -e \".[dev,arabic]\") and run preflight"
	@echo "  new-episode       Scaffold a new studio episode via pipeline/episode.py (SLUG=ep02_topic [TITLE=\"...\"] [DEST=videos/\$$(SLUG)] [FORCE=1])"
	@echo "  preflight         Run environment, Manim, FFmpeg, Noto Kufi Arabic, WCAG & caption checks"
	@echo "  assets            Resolve real media assets and write assets/media_manifest.json"
	@echo "  assets-offline    Resolve real media assets in offline mode"
	@echo "  hydrate-assets    Hydrate and SHA-256 verify all manifest plates into assets/real/"
	@echo "  captions          Compile canonical bilingual AR+EN SRT/WebVTT/TTML 1.0 captions (SDH + <=42 CPL, <=17 CPS) into videos/<episode>/captions/"
	@echo "  validate-captions Validate Arabic & English \$$(EPISODE_DIR)/captions/captions.{ar,en}.{srt,vtt,ttml} (<=42 CPL, <=17 CPS + episode shot cuts)"
	@echo "  sfx               Generate chapter-transition SFX timeline JSON (build/sfx.timeline.json)"
	@echo "  align             Align voiceover word timestamps (WORDS=words.json [AUDIO_DURATION=s])"
	@echo "  thumbnails        Render strict two-cover thumbnails (youtube_4k.png + facebook_1080p.png only) into videos/<episode>/thumbnails/"
	@echo "  brand-assets      Export sRGB ICC-profile-embedded channel branding PNG masters into assets/brand/"
	@echo "  qc-brand          Run 7-dimension automated channel branding QC gate (safe zones, WCAG+APCA, ICC, SVG hygiene, downscale)"
	@echo "  smoke             Render 720p smoke stills for modified shots (SHOTS=... ALL_SMOKE=1)"
	@echo "  export-clips      Render every Manim shot Scene (shots01..shots14) at exact HD (1280x720) PNG into videos/<episode>/clips/ ([CHAPTER=1..14] [SHOTS=...] [WORKERS=4] [RESUME=1] [DRY_RUN=1])"
	@echo "  audit-clips       Verify videos/<episode>/clips/ exists, every PNG is exact HD 1280x720, and report coverage across all declared shot Scenes"
	@echo "  refresh-stale-clips Audit HD clips and re-export only stale shots reported by pipeline.qc_local --audit-clips"
	@echo "  draft             Render fast 480p15 draft preview (CHAPTER=1..14 SHOTS=... WORKERS=4 RESUME=1)"
	@echo "  preview           Render 720p30 preview video (CHAPTER=1..14 SHOTS=... MODIFIED_ONLY=1)"
	@echo "  master            Render 4K60 master video (CHAPTER=1..14 SHOTS=... WORKERS=4 RESUME=1 [LOSSLESS=1] [MEZZANINE_CODEC=ffv1|prores])"
	@echo "  youtube-8k60      Export YouTube main 16:9 8K60 (7680x4320@60, H.265 Main, ITU-R BT.709 SDR) from lossless mezzanine or --8k ([VIDEO=...] [MASTER=1] [VOICE=...] [VOICE_PCM=1] [TTS_MASTERING=1] [TWO_PASS=1])"
	@echo "  facebook-1080p60  Export Facebook main 16:9 1080p60 (1920x1080@60, 10-12M VBR, H.264 High@L4.2, BT.709 SDR) from lossless mezzanine or --master ([VIDEO=...] [MASTER=1] [VOICE=...] [VOICE_PCM=1] [TTS_MASTERING=1] [TWO_PASS=1])"
	@echo "  finalize          Master audio+video (VIDEO=... VOICE=... OUT=... [TIMELINE=...] [MUSIC=...] [VOICE_PCM=1] [TTS_MASTERING=1] [STANDARD=youtube] [CODEC=hevc|h264|prores])"
	@echo "  dubbing-stems     Export 48kHz 24-bit WAV dubbing stems (VOICE=... [STEMS_DIR=...] [TIMELINE=...] [MUSIC=...])"
	@echo "  stems             Alias for dubbing-stems"
	@echo "  package           Bundle complete release deliverables with chapters, metadata & sources ([PACKAGE_OUT=...] [VIDEO=...] [VIDEOS=\"...\"] [ALLOW_MISSING_MASTERS=1])"
	@echo "  test              Run the full pytest test suites"
	@echo "  test-audio        Run fast workflow, audio mastering, Makefile, and caption tests"
	@echo "  lint              Run Ruff static lint checks across the repository"
	@echo "  compile           Run Python bytecode compilation check across the repository"
	@echo "  qc                Run local 100/100 QC gate (SHOTS=...)"
	@echo "  clean             Remove generated render caches and temporary artifacts"

setup:
	$(PYTHON) -m pip install --upgrade pip
	$(PYTHON) -m pip install -e ".[dev,arabic]"
	$(MAKE) preflight

new-episode:
	@if [ -z "$(SLUG)" ] && [ -z "$(DEST)" ]; then \
		echo "Usage: make new-episode SLUG=ep02_topic [TITLE=\"عنوان الحلقة\"] [DEST=videos/\$$(SLUG)] [FORCE=1]"; \
		exit 1; \
	fi
	@DEST_DIR="$(if $(DEST),$(DEST),$(EPISODES_DIR)/$(SLUG))"; \
	$(PYTHON) pipeline/episode.py \
		"$$DEST_DIR" \
		$(if $(SLUG),--name "$(SLUG)",) \
		$(if $(TITLE),--title "$(TITLE)",) \
		$(if $(FORCE),--force,); \
	mkdir -p "$$DEST_DIR/chapters" "$$DEST_DIR/clips" "$$DEST_DIR/captions"; \
	[ -f "$$DEST_DIR/clips/.gitkeep" ] || touch "$$DEST_DIR/clips/.gitkeep"; \
	[ -f "$$DEST_DIR/captions/.gitkeep" ] || touch "$$DEST_DIR/captions/.gitkeep"; \
	if [ ! -f "$$DEST_DIR/script.txt" ] && [ -f "$$DEST_DIR/data/script_ar.txt" ]; then \
		cp "$$DEST_DIR/data/script_ar.txt" "$$DEST_DIR/script.txt"; \
	fi

preflight: validate-captions
	$(PYTHON) pipeline/build_video.py --preflight $(if $(EPISODE),--episode $(EPISODE),)

assets:
	$(PYTHON) pipeline/media_selector.py --resolve --write-manifest

assets-offline:
	$(PYTHON) pipeline/media_selector.py --resolve --offline --write-manifest

hydrate-assets:
	$(PYTHON) pipeline/media_selector.py --hydrate-local

captions:
	$(PYTHON) pipeline/build_video.py --captions $(if $(EPISODE),--episode $(EPISODE),)

validate-captions:
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.ar.srt --max-cpl 42 --max-cps 17 $(if $(EPISODE),--episode $(EPISODE),)
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.ar.vtt --max-cpl 42 --max-cps 17 $(if $(EPISODE),--episode $(EPISODE),)
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.ar.ttml --max-cpl 42 --max-cps 17 $(if $(EPISODE),--episode $(EPISODE),)
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.en.srt --max-cpl 42 --max-cps 17 --no-rtl-marks $(if $(EPISODE),--episode $(EPISODE),)
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.en.vtt --max-cpl 42 --max-cps 17 --no-rtl-marks $(if $(EPISODE),--episode $(EPISODE),)
	$(PYTHON) pipeline/captions.py --validate $(EPISODE_DIR)/captions/captions.en.ttml --max-cpl 42 --max-cps 17 --no-rtl-marks $(if $(EPISODE),--episode $(EPISODE),)

sfx:
	$(PYTHON) pipeline/build_video.py --sfx-timeline $(if $(EPISODE),--episode $(EPISODE),)

align:
	$(PYTHON) pipeline/build_video.py --align $(WORDS) $(if $(AUDIO_DURATION),--audio-duration $(AUDIO_DURATION),) $(if $(EPISODE),--episode $(EPISODE),)

thumbnails:
	$(PYTHON) pipeline/thumbnail_gen.py $(if $(EPISODE),--episode $(EPISODE),)

brand-assets:
	$(PYTHON) pipeline/brand_assets.py --compile-svgs --export

qc-brand:
	$(PYTHON) pipeline/brand_assets.py --qc

smoke:
	$(PYTHON) pipeline/build_video.py --smoke $(if $(EPISODE),--episode $(EPISODE),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(ALL_SMOKE),--all-smoke,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

export-clips:
	$(PYTHON) pipeline/build_video.py --export-clips \
		$(if $(EPISODE),--episode $(EPISODE),) \
		$(if $(CHAPTER),--chapter $(CHAPTER),) \
		$(if $(SHOTS),--shots $(SHOTS),) \
		$(if $(WORKERS),--workers $(WORKERS),) \
		$(if $(RESUME),--resume,) \
		$(if $(CLIPS_OUT),--out $(CLIPS_OUT),) \
		$(if $(DRY_RUN),--dry-run,)

audit-clips:
	$(PYTHON) pipeline/qc_local.py --audit-clips \
		$(if $(EPISODE),--episode $(EPISODE),) \
		$(if $(REQUIRE_FULL_COVERAGE),--require-full-clips-coverage,)

refresh-stale-clips:
	@AUDIT_OUT="$$($(PYTHON) -m pipeline.qc_local --audit-clips $(if $(EPISODE),--episode $(EPISODE),) 2>&1 || true)"; \
	printf '%s\n' "$$AUDIT_OUT"; \
	STALE_SHOTS="$$(printf '%s\n' "$$AUDIT_OUT" | $(PYTHON) -c 'import re, sys; seen=[]; [seen.append(m) for m in re.findall(r"re-render with --shots\s+([A-Za-z0-9_]+)", sys.stdin.read()) if m not in seen]; print(",".join(seen))')"; \
	if [ -n "$$STALE_SHOTS" ]; then \
		echo "Refreshing stale clips: $$STALE_SHOTS"; \
		$(PYTHON) pipeline/build_video.py --export-clips \
			$(if $(EPISODE),--episode $(EPISODE),) \
			--shots "$$STALE_SHOTS" \
			$(if $(WORKERS),--workers $(WORKERS),) \
			$(if $(DRY_RUN),--dry-run,); \
	else \
		echo "No stale clips reported."; \
	fi

draft:
	$(PYTHON) pipeline/build_video.py --draft $(if $(EPISODE),--episode $(EPISODE),) $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(MODIFIED_ONLY),--modified-only,) $(if $(WORKERS),--workers $(WORKERS),) $(if $(RESUME),--resume,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

preview:
	$(PYTHON) pipeline/build_video.py --preview $(if $(EPISODE),--episode $(EPISODE),) $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(MODIFIED_ONLY),--modified-only,) $(if $(WORKERS),--workers $(WORKERS),) $(if $(RESUME),--resume,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

master:
	$(PYTHON) pipeline/build_video.py --master \
		--mezzanine-codec $(MEZZANINE_CODEC) \
		$(if $(LOSSLESS),--lossless-intermediates,) \
		$(if $(EPISODE),--episode $(EPISODE),) \
		$(if $(CHAPTER),--chapter $(CHAPTER),) \
		$(if $(SHOTS),--shots $(SHOTS),) \
		$(if $(WORKERS),--workers $(WORKERS),) \
		$(if $(RESUME),--resume,) \
		$(if $(VOICE),--voice $(VOICE),) \
		$(if $(PROFILE),--profile $(PROFILE),) \
		$(if $(TWO_PASS),--two-pass,) \
		$(if $(DRY_RUN),--dry-run,)

youtube-8k60:
	@SRC_ARGS=""; \
	if [ -n "$(VIDEO)" ]; then \
		SRC_ARGS="--video $(VIDEO)"; \
	elif [ -z "$(MASTER)" ]; then \
		if [ "$(EPISODE)" = "iraq-digital-govt" ] || [ -z "$(EPISODE)" ]; then \
			MEZZ_BASE="build/ministry_digital_economy_master_mezzanine_8k"; \
		else \
			MEZZ_BASE="build/$(EPISODE)/$(EPISODE)_master_mezzanine_8k"; \
		fi; \
		if [ -f "$$MEZZ_BASE.mkv" ]; then \
			SRC_ARGS="--video $$MEZZ_BASE.mkv"; \
		elif [ -f "$$MEZZ_BASE.mov" ]; then \
			SRC_ARGS="--video $$MEZZ_BASE.mov"; \
		else \
			SRC_ARGS="--8k --mezzanine-codec $(MEZZANINE_CODEC)"; \
		fi; \
	else \
		SRC_ARGS="--8k --mezzanine-codec $(MEZZANINE_CODEC)"; \
	fi; \
	$(PYTHON) pipeline/build_video.py --profile youtube-8k60 \
		$$SRC_ARGS \
		$(if $(LOSSLESS),--lossless-intermediates,) \
		$(if $(KEEP_INTERMEDIATES),--keep-intermediates,) \
		$(if $(WORKERS),--workers $(WORKERS),) \
		$(if $(RESUME),--resume,) \
		$(if $(VOICE),--voice $(VOICE),) \
		$(if $(VOICE_PCM),--voice-pcm,) \
		$(if $(TTS_MASTERING),--tts-mastering,) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),) \
		--out $(YOUTUBE_8K60_OUT) \
		$(if $(EPISODE),--episode $(EPISODE),) \
		$(if $(TWO_PASS),--two-pass,) \
		$(if $(DRY_RUN),--dry-run,)

facebook-1080p60:
	@SRC_ARGS=""; \
	if [ -n "$(VIDEO)" ]; then \
		SRC_ARGS="--video $(VIDEO)"; \
	elif [ -z "$(MASTER)" ]; then \
		if [ "$(EPISODE)" = "iraq-digital-govt" ] || [ -z "$(EPISODE)" ]; then \
			MEZZ_BASE="build/ministry_digital_economy_master_mezzanine_4k"; \
		else \
			MEZZ_BASE="build/$(EPISODE)/$(EPISODE)_master_mezzanine_4k"; \
		fi; \
		if [ -f "$$MEZZ_BASE.mkv" ]; then \
			SRC_ARGS="--video $$MEZZ_BASE.mkv"; \
		elif [ -f "$$MEZZ_BASE.mov" ]; then \
			SRC_ARGS="--video $$MEZZ_BASE.mov"; \
		else \
			SRC_ARGS="--master --mezzanine-codec $(MEZZANINE_CODEC)"; \
		fi; \
	else \
		SRC_ARGS="--master --mezzanine-codec $(MEZZANINE_CODEC)"; \
	fi; \
	$(PYTHON) pipeline/build_video.py --profile facebook-1080p60 \
		$$SRC_ARGS \
		$(if $(LOSSLESS),--lossless-intermediates,) \
		$(if $(KEEP_INTERMEDIATES),--keep-intermediates,) \
		$(if $(WORKERS),--workers $(WORKERS),) \
		$(if $(RESUME),--resume,) \
		$(if $(VOICE),--voice $(VOICE),) \
		$(if $(VOICE_PCM),--voice-pcm,) \
		$(if $(TTS_MASTERING),--tts-mastering,) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),) \
		--out $(FACEBOOK_1080P60_OUT) \
		$(if $(EPISODE),--episode $(EPISODE),) \
		$(if $(TWO_PASS),--two-pass,) \
		$(if $(DRY_RUN),--dry-run,)

finalize:
	$(PYTHON) pipeline/build_video.py --finalize \
		$(if $(EPISODE),--episode $(EPISODE),) \
		--video $(VIDEO) \
		--voice $(VOICE) \
		$(if $(VOICE_PCM),--voice-pcm,) \
		$(if $(TTS_MASTERING),--tts-mastering,) \
		--out $(OUT) \
		--standard $(STANDARD) \
		--codec $(CODEC) \
		$(if $(PROFILE),--profile $(PROFILE),) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),)

dubbing-stems:
	$(PYTHON) pipeline/build_video.py --dubbing-stems \
		$(if $(EPISODE),--episode $(EPISODE),) \
		--voice $(VOICE) \
		--out $(STEMS_DIR) \
		--standard $(STANDARD) \
		$(if $(VIDEO),--video $(VIDEO),) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),)

stems: dubbing-stems

package:
	$(PYTHON) pipeline/build_video.py --package \
		$(if $(EPISODE),--episode $(EPISODE),) \
		--out $(PACKAGE_OUT) \
		$(if $(VIDEO),--video $(VIDEO),) \
		$(foreach v,$(VIDEOS),--video $(v)) \
		$(if $(ALLOW_MISSING_MASTERS),--allow-missing-masters,) \
		$(if $(QC_JSON),--qc-json $(QC_JSON),)

test:
	$(PYTHON) -m pytest -v tests/

test-audio:
	$(PYTHON) -m pytest -v tests/test_suite_pipeline_build.py

lint:
	ruff check pipeline/ components/ tests/ videos/

compile:
	$(PYTHON) -m compileall -q pipeline/ components/ tests/ videos/

qc:
	$(PYTHON) pipeline/qc_local.py $(if $(EPISODE),--episode $(EPISODE),) $(if $(SHOTS),--shots $(SHOTS),)

clean:
	rm -rf media/ assets/real/graded/ assets/real/*/graded/ .pytest_cache/ __pycache__/ components/__pycache__/ pipeline/__pycache__/ videos/*/chapters/__pycache__/
