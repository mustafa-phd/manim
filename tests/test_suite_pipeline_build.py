"""Consolidated Domain Suite: Pipeline Build, Audio/Finalize, Captions, SEO & Delivery."""
from __future__ import annotations

import ast
import json
import re
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from components import cues  # noqa: E402
from pipeline import audio_master, episode, finalize, qc_local, shot_discovery  # noqa: E402
from pipeline import localization_and_publish as lap  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CAPTIONS_DIR = EPISODE_DIR / "captions"
PLAN_DIR = REPO_ROOT / "plan"
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
TRACKING_PARAMS = frozenset({"utm_source", "utm_medium", "utm_campaign", "utm_term", "utm_content", "fbclid", "gclid", "si"})


# ---------------------------------------------------------------------------
# 1. Pipeline Architecture, Lazy Imports & Episode Discovery
# ---------------------------------------------------------------------------

def test_zero_pipeline_to_template_imports_and_lazy_manim():
    for py_file in (REPO_ROOT / "pipeline").glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith("template"):
                pytest.fail(f"Upward/template import in {py_file}: {node.module}")
            if isinstance(node, ast.Import):
                for alias in node.names:
                    assert not alias.name.startswith("template"), f"Template import in {py_file}"

    code = (
        "import sys; import pipeline.build_video, pipeline.audio_master, pipeline.qc_local; "
        "assert 'manim' not in sys.modules"
    )
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, res.stderr


def test_episode_resolver_facts_and_shot_discovery():
    ep_dir = episode.resolve_episode_dir(repo_root=REPO_ROOT)
    assert ep_dir == EPISODE_DIR
    facts = episode.load_episode_facts()
    assert facts.ECOMMERCE_SALES_AR and facts.PROFIT_TAX_RANGE_AR
    assert facts.find_stale_figures("5.6 مليار") == []

    scenes, _dupes = shot_discovery.discover_shot_classes(repo_root=REPO_ROOT)
    assert len(scenes) == 140, f"Expected 140 shot scenes, got {len(scenes)}"

    from pipeline import build_video
    assert build_video._plate_resolution_for_mode("draft") == "480p"
    assert build_video._plate_resolution_for_mode("preview") == "720p"
    assert build_video._plate_resolution_for_mode("master") == "8k"
    assert build_video._plate_resolution_for_mode("8k") == "8k"
    assert len(build_video.discover_episode_chapters(repo_root=REPO_ROOT)) == 14


# ---------------------------------------------------------------------------
# 2. Audio Mastering, Finalize Profiles & Word-Cue Alignment
# ---------------------------------------------------------------------------

def test_audio_master_and_finalize_profiles_bt709_and_float32():
    bt709 = audio_master._bt709_conversion_filter("rgb24", "unknown")
    assert "bt709" in bt709

    for profile in ("youtube-8k60", "facebook-1080p60"):
        assert profile in finalize.EXPORT_PROFILES

    cmd = finalize.build_mix_cmd("audio/voice.wav", [], None, -26.0, 5.0, "mix.wav")
    assert "pcm_f32le" in cmd


def test_arabic_cue_normalization_and_alignment():
    assert cues._normalize_ar_token("إِنَّ") == cues._normalize_ar_token("إن")
    assert cues._tok_match("العراق", "العراق.")
    words = [
        {"word": "مرحبا", "start": 0.0, "end": 0.4},
        {"word": "العراق", "start": 0.5, "end": 1.0},
        {"word": "رقمي", "start": 1.1, "end": 1.6},
    ]
    aligned = cues.align_word_cues_to_words([("c1", "العراق", 0.0), ("c2", "رقمي", 1.0)], words)
    assert aligned["c1"]["matched"] and aligned["c2"]["matched"]
    assert aligned["c1"]["start"] <= aligned["c2"]["start"]


# ---------------------------------------------------------------------------
# 3. Captions, SEO, Sources & Episode Delivery Layout
# ---------------------------------------------------------------------------

def test_delivered_captions_pass_readability_and_parity():
    for fname in ("captions.ar.srt", "captions.ar.vtt", "captions.en.srt", "captions.en.vtt"):
        p = CAPTIONS_DIR / fname
        assert p.is_file(), f"Missing delivered caption: {p}"
        text = p.read_text(encoding="utf-8")
        assert len(text.strip()) > 200
        assert FORBIDDEN_GOOGLE_AR not in text

    res = qc_local.check_captions_readability(CAPTIONS_DIR)
    assert res["ok"] is True, f"Caption readability failed: {res}"


def test_metadata_seo_sources_localization_and_no_shorts():
    seo = (EPISODE_DIR / "metadata_seo.md").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in seo
    assert "00:00" in seo

    loc = json.loads((EPISODE_DIR / "localization_manifest.json").read_text(encoding="utf-8"))
    assert isinstance(loc, dict) and loc

    eng = (EPISODE_DIR / "engagement_kit.md").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in eng

    sources = json.loads((PLAN_DIR / "sources.json").read_text(encoding="utf-8"))
    entries = sources.get("sources") if isinstance(sources, dict) else sources
    assert entries
    for item in entries:
        url = item.get("url", "") if isinstance(item, dict) else ""
        if url:
            qs = parse_qs(urlparse(url).query)
            assert not (TRACKING_PARAMS & set(qs)), f"Tracking param in {url}"

    assert (PLAN_DIR / "فيديوهات-لاحقا.md").is_file()
    assert not (REPO_ROOT / "dist").exists(), "Legacy root dist/ directory must not exist"
    assert not (REPO_ROOT / "shorts").exists(), "Shorts directory must not exist"

    # Keyed EN translation & banned claim scanner work cleanly
    assert callable(lap.build_canonical_en_cue_map)
    assert lap._scan_forbidden_strings("خدمات كوكل", "test") == []
    assert lap._scan_forbidden_strings("IMAGE-SOURCES.md", "test")


def test_makefile_and_pyproject_standards():
    mk = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    for target in ("test:", "lint:", "qc:", "package:"):
        assert target in mk
    assert not re.search(r"(?m)^shorts\b", mk)
    pyproject = (REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert "ruff" in pyproject
