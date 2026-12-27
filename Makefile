PYTHON ?= python3

.PHONY: assets assets-offline captions short-captions sfx smoke preview master finalize short test qc clean

assets:
	$(PYTHON) media_selector.py --resolve --write-manifest

assets-offline:
	$(PYTHON) media_selector.py --resolve --offline --write-manifest

captions:
	$(PYTHON) build_video.py --captions

short-captions:
	$(PYTHON) build_video.py --short-captions

sfx:
	$(PYTHON) build_video.py --sfx-timeline

smoke:
	$(PYTHON) build_video.py --smoke

preview: assets captions
	$(PYTHON) build_video.py --preview

master: assets captions
	$(PYTHON) build_video.py --master

finalize:
	$(PYTHON) build_video.py --finalize --video $(VIDEO) --voice $(VOICE) --out $(OUT) --standard $(or $(STANDARD),youtube) --codec $(or $(CODEC),h264)

short: short-captions
	$(PYTHON) build_video.py --short --video $(VIDEO) --out $(or $(OUT),deliver/ministry_digital_economy_short_1080x1920.mp4)

test:
	pytest -v tests/test_video_pipeline.py

qc:
	$(PYTHON) qc_local.py

clean:
	rm -rf media/ assets/real/graded/ assets/real/*/graded/ .pytest_cache/ __pycache__/ components/__pycache__/
