PYTHON ?= python3

.PHONY: assets assets-offline captions smoke preview master test qc clean

assets:
	$(PYTHON) media_selector.py --resolve --write-manifest

assets-offline:
	$(PYTHON) media_selector.py --resolve --offline --write-manifest

captions:
	$(PYTHON) build_video.py --captions

smoke:
	$(PYTHON) build_video.py --smoke

preview: assets captions
	$(PYTHON) build_video.py --preview

master: assets captions
	$(PYTHON) build_video.py --master

test:
	pytest -v tests/test_video_pipeline.py

qc:
	$(PYTHON) qc_local.py

clean:
	rm -rf media/ assets/real/graded/ assets/real/*/graded/ .pytest_cache/ __pycache__/
