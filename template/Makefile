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
STEMS_DIR ?= deliver/dubbing_stems
OUT      = deliver/$(NAME)_$(VER)

help:
	@echo "preflight  verify Python, packages, ffmpeg/ffprobe, Noto Kufi Arabic Bold & WCAG palette"
	@echo "new-voice  placeholder narration + ledger from data/script_ar.txt (needs espeak-ng)"
	@echo "align      ledger from real word timestamps: data/words.json + data/script_ar.txt (AUDIO=seconds)"
	@echo "smoke      fast 480p30 preview            stills  1280x720 stills of the last frame"
	@echo "final      3840x2160 at FPS (default 60)  finalize  mix + loudness + colour + H.264 + checks"
	@echo "master     ProRes 422 HQ archive master   captions  Arabic SRT + WebVTT from data/words.json"
	@echo "validate-captions  validate generated SRT/WebVTT captions against Netflix Arabic rules"
	@echo "thumbnails 4K 16:9 Arabic thumbnail (HEADLINE=... [SUBLINE=...], no channel logo)"
	@echo "qc         automated QC + 1 frame/s extraction     package  checksums + manifest"
	@echo "short-captions  generate & validate Shorts Arabic SRT/VTT captions (decoupled)"
	@echo "short      sample vertical 9:16 Short (1080x1920 @ 30fps) + finalize + strict qc"
	@echo "short-final  vertical 9:16 4K60 Short (2160x3840 @ 60fps) + audio master + strict qc"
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
	$(PY) scripts/thumbnails.py --headline "$(HEADLINE)" $(if $(SUBLINE),--subline "$(SUBLINE)",) --out deliver/thumbnails/$(NAME)_$(VER)_4k.png --manifest deliver/thumbnails/manifest.json

short-captions:
	$(PY) scripts/short_captions.py --words data/words.json --srt $(OUT)_short.ar.srt --vtt $(OUT)_short.ar.vtt --max-cpl 16

qc:
	$(PY) scripts/qc.py $(OUT).mp4 --standard $(STANDARD) --timeline $(SCENE).timeline.json --frames qc/frames --json qc/qc.json --report qc/QC_REPORT.md

package:
	$(PY) scripts/package_delivery.py --out deliver/$(NAME)_$(VER)_package --files $(OUT).mp4 $(wildcard $(OUT).ar.srt $(OUT).ar.vtt) --qc qc/qc.json

short:
	$(MANIM) -r 1080,1920 --fps 30 --disable_caching src/short.py Short
	$(PY) scripts/finalize.py --video media/videos/short/1920p30/Short.mp4 --voice audio/narration.wav \
	    --timeline Short.timeline.json --out deliver/$(NAME)_$(VER)_short.mp4 --preset veryfast --standard short $(FINALIZE_ARGS)
	$(PY) scripts/qc.py deliver/$(NAME)_$(VER)_short.mp4 --standard short --timeline Short.timeline.json \
	    --frames qc/short_frames --json qc/short_qc.json --report qc/SHORT_QC_REPORT.md

short-final:
	$(MANIM) -r 2160,3840 --fps $(FPS) --max-inflight-encoders 4 --save_sections src/short.py Short
	$(PY) scripts/finalize.py --video media/videos/short/3840p$(FPS)/Short.mp4 --voice audio/narration.wav \
	    --timeline Short.timeline.json --out deliver/$(NAME)_$(VER)_short_4k60.mp4 --standard short $(FINALIZE_ARGS)
	$(PY) scripts/qc.py deliver/$(NAME)_$(VER)_short_4k60.mp4 --standard short --timeline Short.timeline.json \
	    --frames qc/short_4k60_frames --json qc/short_4k60_qc.json --report qc/SHORT_4K60_QC_REPORT.md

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

.PHONY: preflight short short-final short-captions validate-captions thumbnails help new-voice align smoke stills final finalize master captions qc package demo
