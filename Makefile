# Institutional Arabic Manim Video Pipeline — Root Makefile
# Run `make help` to list all targets and configurable CLI variables.

PYTHON      ?= python3
STANDARD    ?= youtube
CODEC       ?= h264
SHORT_RES   ?= 1080,1920
SHORT_FPS   ?= 30
SHORT_SCENE ?= IraqTrillionShortScene
OUT         ?= deliver/ministry_digital_economy_master.mp4
SHORT_OUT   ?= deliver/ministry_digital_economy_short_1080x1920.mp4
STEMS_DIR   ?= deliver/dubbing_stems
PKG_OUT     ?= deliver/release_package
PACKAGE_OUT ?= $(PKG_OUT)
EPISODES_DIR ?= episodes

.PHONY: help new-episode assets assets-offline captions short-captions validate-captions \
        sfx align thumbnails preflight smoke draft preview master finalize \
        dubbing-stems stems package short short-4k short-all short-package \
        test test-audio lint qc clean

help:
	@echo "Institutional Arabic Manim Pipeline Targets:"
	@echo "  help              Show this help summary and configurable variables"
	@echo "  new-episode       Scaffold a new studio episode from template/ (SLUG=ep02_topic [TITLE=\"...\"] [DEST=episodes/\$$(SLUG)] [FORCE=1])"
	@echo "  preflight         Run environment, Manim, FFmpeg, Noto Kufi Arabic, WCAG & caption checks"
	@echo "  assets            Resolve real media assets and write assets/media_manifest.json"
	@echo "  assets-offline    Resolve real media assets in offline mode"
	@echo "  captions          Generate Arabic SRT + WebVTT captions (<=42 CPL, <=20 CPS)"
	@echo "  short-captions    Generate vertical Shorts Arabic SRT + WebVTT (<=28 CPL, <=20 CPS)"
	@echo "  validate-captions Validate all deliver/captions*.{srt,vtt} against Netflix Arabic rules"
	@echo "  sfx               Generate chapter-transition SFX timeline JSON (build/sfx.timeline.json)"
	@echo "  align             Align voiceover word timestamps (WORDS=words.json [AUDIO_DURATION=s])"
	@echo "  thumbnails        Generate all 3 A/B/C 4K 16:9 Arabic thumbnails + manifest (pipeline/thumbnail_gen.py --ab-variants)"
	@echo "  smoke             Render 720p smoke stills for modified shots (SHOTS=... ALL_SMOKE=1)"
	@echo "  draft             Render fast 480p15 draft preview (CHAPTER=1..14 SHOTS=... WORKERS=4 RESUME=1)"
	@echo "  preview           Render 720p30 preview video (CHAPTER=1..14 SHOTS=... MODIFIED_ONLY=1)"
	@echo "  master            Render 4K60 master video (CHAPTER=1..14 SHOTS=... WORKERS=4 RESUME=1)"
	@echo "  finalize          Master audio+video (VIDEO=... VOICE=... OUT=... [TIMELINE=...] [MUSIC=...] [STANDARD=youtube] [CODEC=h264|prores])"
	@echo "  dubbing-stems     Export 48kHz 24-bit WAV dubbing stems (VOICE=... [STEMS_DIR=...] [TIMELINE=...] [MUSIC=...])"
	@echo "  stems             Alias for dubbing-stems"
	@echo "  package           Bundle complete release deliverables with chapters, metadata & sources ([PACKAGE_OUT=...])"
	@echo "  short             Render native 9:16 vertical Short via Manim (SHORT_SCENE=IraqTrillionShortScene SHORT_RES=1080,1920 SHORT_FPS=30)"
	@echo "  short-4k          Render native 9:16 4K60 vertical Short (2160x3840 @ 60fps)"
	@echo "  short-all         Batch-export all 5 cataloged Shorts + per-Short isolated captions"
	@echo "  short-package     Package rendered vertical Short with -14 LUFS & captions (VIDEO=... [OUT=...])"
	@echo "  test              Run the full root + template pytest suites"
	@echo "  test-audio        Run fast workflow, audio mastering, Makefile, and caption tests"
	@echo "  lint              Run Ruff static lint checks across the repository"
	@echo "  qc                Run local 100/100 QC gate (SHOTS=...)"
	@echo "  clean             Remove generated render caches and temporary artifacts"

new-episode:
	@if [ -z "$(SLUG)" ] && [ -z "$(DEST)" ]; then \
		echo "Usage: make new-episode SLUG=ep02_topic [TITLE=\"عنوان الحلقة\"] [DEST=episodes/\$$(SLUG)] [FORCE=1]"; \
		exit 1; \
	fi
	$(PYTHON) template/scripts/new_project.py \
		"$(if $(DEST),$(DEST),$(EPISODES_DIR)/$(SLUG))" \
		$(if $(SLUG),--name "$(SLUG)",) \
		$(if $(TITLE),--title "$(TITLE)",) \
		$(if $(FORCE),--force,)

preflight: validate-captions
	$(PYTHON) pipeline/build_video.py --preflight

assets:
	$(PYTHON) pipeline/media_selector.py --resolve --write-manifest

assets-offline:
	$(PYTHON) pipeline/media_selector.py --resolve --offline --write-manifest

captions:
	$(PYTHON) pipeline/build_video.py --captions

short-captions:
	$(PYTHON) pipeline/build_video.py --short-captions

validate-captions:
	$(PYTHON) template/scripts/captions.py --validate deliver/captions.ar.srt --max-cpl 42 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions.ar.vtt --max-cpl 42 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions_short.ar.srt --max-cpl 28 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions_short.ar.vtt --max-cpl 28 --max-cps 20

sfx:
	$(PYTHON) pipeline/build_video.py --sfx-timeline

align:
	$(PYTHON) pipeline/build_video.py --align $(WORDS) $(if $(AUDIO_DURATION),--audio-duration $(AUDIO_DURATION),)

thumbnails:
	$(PYTHON) pipeline/thumbnail_gen.py --ab-variants

smoke:
	$(PYTHON) pipeline/build_video.py --smoke $(if $(SHOTS),--shots $(SHOTS),) $(if $(ALL_SMOKE),--all-smoke,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

draft:
	$(PYTHON) pipeline/build_video.py --draft $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(MODIFIED_ONLY),--modified-only,) $(if $(WORKERS),--workers $(WORKERS),) $(if $(RESUME),--resume,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

preview:
	$(PYTHON) pipeline/build_video.py --preview $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(MODIFIED_ONLY),--modified-only,) $(if $(WORKERS),--workers $(WORKERS),) $(if $(RESUME),--resume,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

master:
	$(PYTHON) pipeline/build_video.py --master $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(WORKERS),--workers $(WORKERS),) $(if $(RESUME),--resume,)

finalize:
	$(PYTHON) pipeline/build_video.py --finalize \
		--video $(VIDEO) \
		--voice $(VOICE) \
		--out $(OUT) \
		--standard $(STANDARD) \
		--codec $(CODEC) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),)

dubbing-stems:
	$(PYTHON) pipeline/build_video.py --dubbing-stems \
		--voice $(VOICE) \
		--out $(STEMS_DIR) \
		--standard $(STANDARD) \
		$(if $(VIDEO),--video $(VIDEO),) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),)

stems: dubbing-stems

package:
	$(PYTHON) pipeline/build_video.py --package \
		--out $(PACKAGE_OUT) \
		$(if $(VIDEO),--video $(VIDEO),) \
		$(if $(QC_JSON),--qc-json $(QC_JSON),)

short:
	$(PYTHON) -m manim render -r $(SHORT_RES) --fps $(SHORT_FPS) videos/iraq-digital-govt/shorts/scene.py $(SHORT_SCENE)

short-4k:
	$(PYTHON) -m manim render -r 2160,3840 --fps 60 videos/iraq-digital-govt/shorts/scene.py $(SHORT_SCENE)

short-all:
	$(PYTHON) pipeline/build_video.py --short-all $(if $(SHORT_4K),--short-4k,) $(if $(BURN_CAPTIONS),--burn-captions,)

short-package:
	$(PYTHON) pipeline/build_video.py --short --video $(VIDEO) --out $(SHORT_OUT)

test:
	$(PYTHON) -m pytest -v tests/
	$(PYTHON) -m pytest -v -o "pythonpath=template template/scripts template/brand ." template/tests/

test-audio:
	$(PYTHON) -m pytest -v tests/test_audio_and_workflow.py

lint:
	ruff check --select F401,UP035 .

qc:
	$(PYTHON) pipeline/qc_local.py $(if $(SHOTS),--shots $(SHOTS),)

clean:
	rm -rf media/ assets/real/graded/ assets/real/*/graded/ .pytest_cache/ __pycache__/ components/__pycache__/ pipeline/__pycache__/ videos/iraq-digital-govt/chapters/__pycache__/ videos/iraq-digital-govt/shorts/__pycache__/
