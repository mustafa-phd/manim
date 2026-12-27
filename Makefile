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
STEMS_DIR   ?= deliver/stems
PACKAGE_OUT ?= deliver/release_bundle

.PHONY: help assets assets-offline captions short-captions validate-captions \
        sfx align thumbnails preflight smoke preview master finalize stems \
        package short short-4k short-all short-package test test-audio qc clean

help:
	@echo "Institutional Arabic Manim Pipeline Targets:"
	@echo "  help              Show this help summary and configurable variables"
	@echo "  preflight         Run environment, Manim, FFmpeg, Noto Kufi Arabic, WCAG & caption checks"
	@echo "  assets            Resolve real media assets and write assets/media_manifest.json"
	@echo "  assets-offline    Resolve real media assets in offline mode"
	@echo "  captions          Generate Arabic SRT + WebVTT captions (<=42 CPL, <=20 CPS)"
	@echo "  short-captions    Generate vertical Shorts Arabic SRT + WebVTT (<=28 CPL, <=20 CPS)"
	@echo "  validate-captions Validate all deliver/captions*.{srt,vtt} against Netflix Arabic rules"
	@echo "  sfx               Generate chapter-transition SFX timeline JSON (build/sfx.timeline.json)"
	@echo "  align             Align voiceover word timestamps (WORDS=words.json [AUDIO_DURATION=s])"
	@echo "  thumbnails        Generate 4K 16:9 Arabic thumbnails (thumbnail_gen.py)"
	@echo "  smoke             Render 720p smoke stills for modified shots (SHOTS=... ALL_SMOKE=1)"
	@echo "  preview           Render 720p30 preview video (CHAPTER=1..14 SHOTS=... MODIFIED_ONLY=1)"
	@echo "  master            Render 4K60 master video (CHAPTER=1..14 SHOTS=...)"
	@echo "  finalize          Master audio+video (VIDEO=... VOICE=... OUT=... [TIMELINE=...] [MUSIC=...] [STANDARD=youtube] [CODEC=h264|prores])"
	@echo "  stems             Export 48 kHz 24-bit stereo WAV dubbing stems (VOICE=... [STEMS_DIR=deliver/stems] [TIMELINE=...] [MUSIC=...])"
	@echo "  package           Bundle deliverables with SHA-256 checksums ([PACKAGE_OUT=deliver/release_bundle] [QC_JSON=...])"
	@echo "  short             Render native 9:16 vertical Short via Manim (SHORT_SCENE=IraqTrillionShortScene SHORT_RES=1080,1920 SHORT_FPS=30)"
	@echo "  short-4k          Render native 9:16 4K60 vertical Short (2160x3840 @ 60fps)"
	@echo "  short-all         Render all 5 catalog native 9:16 vertical Shorts scenes"
	@echo "  short-package     Package rendered vertical Short with -14 LUFS & captions (VIDEO=... [OUT=...])"
	@echo "  test              Run ALL root and template pytest suites"
	@echo "  test-audio        Run fast workflow, audio mastering, Makefile, and caption tests"
	@echo "  qc                Run local 100/100 QC gate (SHOTS=...)"
	@echo "  clean             Remove generated render caches and temporary artifacts"

preflight:
	$(PYTHON) build_video.py --preflight

assets:
	$(PYTHON) media_selector.py --resolve --write-manifest

assets-offline:
	$(PYTHON) media_selector.py --resolve --offline --write-manifest

captions:
	$(PYTHON) build_video.py --captions

short-captions:
	$(PYTHON) build_video.py --short-captions

validate-captions:
	$(PYTHON) template/scripts/captions.py --validate deliver/captions.ar.srt --max-cpl 42 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions.ar.vtt --max-cpl 42 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions_short.ar.srt --max-cpl 28 --max-cps 20
	$(PYTHON) template/scripts/captions.py --validate deliver/captions_short.ar.vtt --max-cpl 28 --max-cps 20

sfx:
	$(PYTHON) build_video.py --sfx-timeline

align:
	$(PYTHON) build_video.py --align $(WORDS) $(if $(AUDIO_DURATION),--audio-duration $(AUDIO_DURATION),)

thumbnails:
	$(PYTHON) thumbnail_gen.py

smoke:
	$(PYTHON) build_video.py --smoke $(if $(SHOTS),--shots $(SHOTS),) $(if $(ALL_SMOKE),--all-smoke,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

preview:
	$(PYTHON) build_video.py --preview $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),) $(if $(MODIFIED_ONLY),--modified-only,) $(if $(BASE_REF),--base-ref $(BASE_REF),)

master:
	$(PYTHON) build_video.py --master $(if $(CHAPTER),--chapter $(CHAPTER),) $(if $(SHOTS),--shots $(SHOTS),)

finalize:
	$(PYTHON) build_video.py --finalize \
		--video $(VIDEO) \
		--voice $(VOICE) \
		--out $(OUT) \
		--standard $(STANDARD) \
		--codec $(CODEC) \
		$(if $(TIMELINE),--timeline $(TIMELINE),) \
		$(if $(MUSIC),--music $(MUSIC),)

stems:
	$(PYTHON) -c "import sys; from audio_master import export_dubbing_stems; export_dubbing_stems(sys.argv[1], sys.argv[2], timeline_path=sys.argv[3] or None, music_path=sys.argv[4] or None, standard=sys.argv[5])" \
		"$(VOICE)" "$(STEMS_DIR)" "$(TIMELINE)" "$(MUSIC)" "$(STANDARD)"

package:
	$(PYTHON) build_video.py --package --out $(PACKAGE_OUT) $(if $(QC_JSON),--qc-json $(QC_JSON),)

short:
	$(PYTHON) -m manim render -r $(SHORT_RES) --fps $(SHORT_FPS) shorts/scene.py IraqTrillionShortScene

short-4k:
	$(PYTHON) -m manim render -r 2160,3840 --fps 60 shorts/scene.py $(SHORT_SCENE)

short-all:
	$(PYTHON) -m manim render -r $(SHORT_RES) --fps $(SHORT_FPS) shorts/scene.py \
		IraqTrillionShortScene Short02CloudIraqScene Short03OilVsTechScene Short04Article19Scene Short05FutureDecisionScene

short-package:
	$(PYTHON) build_video.py --short --video $(VIDEO) --out $(SHORT_OUT)

test:
	$(PYTHON) -m pytest -v tests
	$(PYTHON) -m pytest -v -o "pythonpath=template template/scripts template/brand" template/tests

test-audio:
	$(PYTHON) -m pytest -v tests/test_audio_and_workflow.py

qc:
	$(PYTHON) qc_local.py $(if $(SHOTS),--shots $(SHOTS),)

clean:
	rm -rf media/ assets/real/graded/ assets/real/*/graded/ .pytest_cache/ __pycache__/ components/__pycache__/
