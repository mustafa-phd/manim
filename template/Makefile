# Studio Makefile. `make help` lists the targets. Run inside the manim venv.
PY       ?= python3
MANIM    ?= $(PY) -m manim
SCENE    ?= Video
NAME ?= studio
VER      ?= v1
STANDARD ?= youtube
FPS      ?= 60
HEADLINE ?= حلقة جديدة بالقالب المؤسسي
SILENT   ?= $(firstword $(wildcard media/videos/video/2160p$(FPS)/$(SCENE).mp4 media/videos/video/1080p30/$(SCENE).mp4))
OUT      = dist/$(NAME)_$(VER)
YOUTUBE_8K60_OUT     ?= $(OUT)_youtube_8k60.mp4
FACEBOOK_1080P60_OUT ?= $(OUT)_facebook_1080p60.mp4

help:
	@echo "preflight  verify Python, packages, ffmpeg/ffprobe, Noto Kufi Arabic Bold & WCAG palette"
	@echo "new-voice  placeholder narration + ledger from data/script_ar.txt (needs espeak-ng)"
	@echo "align      ledger from real word timestamps: data/words.json + data/script_ar.txt (AUDIO=seconds)"
	@echo "smoke      fast 480p30 preview            stills  1280x720 stills of the last frame"
	@echo "final      3840x2160 at FPS (default 60)  finalize  mix + loudness + colour + H.264 + checks"
	@echo "youtube-8k60     16:9 7680x4320 @ 60fps YouTube export (closed 2s GOP, BT.709, -14 LUFS)"
	@echo "facebook-1080p60 16:9 1920x1080 @ 60fps Facebook export (closed 2s GOP, BT.709, -14 LUFS)"
	@echo "master     ProRes 422 HQ archive master   captions  Arabic SRT + WebVTT from data/words.json"
	@echo "validate-captions  validate generated SRT/WebVTT captions against Netflix Arabic rules"
	@echo "thumbnails 4K 16:9 Arabic thumbnail (HEADLINE=... [SUBLINE=...], no channel logo)"
	@echo "qc         automated QC + 1 frame/s extraction     package  checksums + manifest"
	@echo "demo       new-voice + 1080p30 render + finalize + strict qc (proves the template end to end)"

preflight:
	$(PY) scripts/preflight.py

new-voice:
	$(PY) scripts/make_placeholder_voice.py data/script_ar.txt audio/narration.wav data/ledger.json

align:
	@if [ -z "$(AUDIO)" ]; then \
		echo "Usage: make align AUDIO=<duration_seconds>"; \
		exit 1; \
	fi
	$(PY) scripts/align_sentences.py --words data/words.json --script data/script_ar.txt --audio-duration $(AUDIO) --out data/ledger.json

smoke:
	$(MANIM) -ql --fps 30 --disable_caching src/video.py $(SCENE)

stills:
	$(MANIM) -s -r 1280,720 src/video.py $(SCENE)

final:
	$(MANIM) -r 3840,2160 --fps $(FPS) --max-inflight-encoders 4 src/video.py $(SCENE)

finalize:
	@if [ -z "$(SILENT)" ] || [ ! -f "$(SILENT)" ]; then \
		echo "Error: silent video not found (SILENT='$(SILENT)'). Run 'make final' or 'make smoke' first, or pass SILENT=path/to/video.mp4."; \
		exit 1; \
	fi
	$(PY) scripts/finalize.py --video "$(SILENT)" --voice audio/narration.wav --timeline $(SCENE).timeline.json \
	    --out $(OUT).mp4 --standard $(STANDARD) $(FINALIZE_ARGS)

youtube-8k60:
	@if [ -z "$(SILENT)" ] || [ ! -f "$(SILENT)" ]; then \
		echo "Error: silent video not found (SILENT='$(SILENT)'). Run 'make final' first, or pass SILENT=path/to/video.mp4."; \
		exit 1; \
	fi
	$(PY) scripts/finalize.py --video "$(SILENT)" --voice audio/narration.wav --timeline $(SCENE).timeline.json \
	    --out $(YOUTUBE_8K60_OUT) --profile youtube-8k60 --standard $(STANDARD) $(FINALIZE_ARGS)

facebook-1080p60:
	@if [ -z "$(SILENT)" ] || [ ! -f "$(SILENT)" ]; then \
		echo "Error: silent video not found (SILENT='$(SILENT)'). Run 'make final' first, or pass SILENT=path/to/video.mp4."; \
		exit 1; \
	fi
	$(PY) scripts/finalize.py --video "$(SILENT)" --voice audio/narration.wav --timeline $(SCENE).timeline.json \
	    --out $(FACEBOOK_1080P60_OUT) --profile facebook-1080p60 --standard $(STANDARD) $(FINALIZE_ARGS)

master:
	@if [ -z "$(SILENT)" ] || [ ! -f "$(SILENT)" ]; then \
		echo "Error: silent video not found (SILENT='$(SILENT)'). Run 'make final' first, or pass SILENT=path/to/video.mp4."; \
		exit 1; \
	fi
	$(PY) scripts/finalize.py --video "$(SILENT)" --voice audio/narration.wav --timeline $(SCENE).timeline.json \
	    --out $(OUT)_master.mov --codec prores --standard $(STANDARD)

captions:
	$(PY) scripts/captions.py --words data/words.json --srt $(OUT).ar.srt --vtt $(OUT).ar.vtt

validate-captions:
	$(PY) scripts/captions.py --validate $(OUT).ar.srt --max-cpl 42 --max-cps 20
	$(PY) scripts/captions.py --validate $(OUT).ar.vtt --max-cpl 42 --max-cps 20

thumbnails:
	$(PY) scripts/thumbnails.py --headline "$(HEADLINE)" $(if $(SUBLINE),--subline "$(SUBLINE)",) --out dist/thumbnails/$(NAME)_$(VER)_4k.png --manifest dist/thumbnails/manifest.json

qc:
	$(PY) scripts/qc.py $(OUT).mp4 --standard $(STANDARD) --timeline $(SCENE).timeline.json --frames qc/frames --json qc/qc.json --report qc/QC_REPORT.md

package:
	$(PY) scripts/package_delivery.py --out dist/$(NAME)_$(VER)_package --files $(OUT).mp4 $(wildcard $(OUT).ar.srt $(OUT).ar.vtt) --qc qc/qc.json

demo:
	@if ! command -v espeak-ng >/dev/null 2>&1; then \
		echo "Error: espeak-ng is required for 'make demo' placeholder voice. Install with: sudo apt-get install -y espeak-ng"; \
		exit 1; \
	fi
	$(MAKE) new-voice
	$(MANIM) -r 1920,1080 --fps 30 --disable_caching src/video.py $(SCENE)
	$(PY) scripts/finalize.py --video media/videos/video/1080p30/$(SCENE).mp4 --voice audio/narration.wav \
	    --timeline $(SCENE).timeline.json --out $(OUT).mp4 --preset veryfast --standard $(STANDARD)
	$(PY) scripts/qc.py $(OUT).mp4 --standard $(STANDARD) --timeline $(SCENE).timeline.json --frames qc/frames --json qc/qc.json --report qc/QC_REPORT.md

.PHONY: preflight validate-captions thumbnails help new-voice align smoke stills final finalize youtube-8k60 facebook-1080p60 master captions qc package demo
