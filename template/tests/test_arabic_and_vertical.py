"""Unit tests for template/arabic_text.py, template/theme_vertical.py, and decoupled Shorts captions."""
from __future__ import annotations

import importlib.util
import json
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


canonical_ar = _load_module("template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
scripts_ar = _load_module("template_scripts_arabic_text", SCRIPTS_DIR / "arabic_text.py")
import short_captions
import theme_vertical


def test_no_write_rtl_in_template_code():
    """Buggy WriteRTL / write_rtl must be completely removed from template Python code."""
    for mod in (canonical_ar, scripts_ar):
        assert not hasattr(mod, "WriteRTL")
        assert not hasattr(mod, "write_rtl")
        assert hasattr(mod, "RevealRTL")
        assert hasattr(mod, "reveal_rtl")
        assert hasattr(mod, "PopIn")
        assert hasattr(mod, "pop_in")

    for py_file in TEMPLATE_ROOT.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        src = py_file.read_text(encoding="utf-8")
        # Ignore docstring comments explaining removal; forbid any definition/import/call
        code_lines = [
            ln for ln in src.splitlines()
            if not ln.lstrip().startswith("#") and "removed" not in ln.lower() and "replaces" not in ln.lower()
        ]
        joined = "\n".join(code_lines)
        assert "class WriteRTL" not in joined, f"WriteRTL class found in {py_file}"
        assert "def write_rtl" not in joined, f"write_rtl def found in {py_file}"
        assert "write_rtl(" not in joined, f"write_rtl() call found in {py_file}"


def test_arabic_text_preparation_bidi_and_wcag():
    # Diacritics stripped while preserving hamzas, punctuation normalized
    prepared = canonical_ar.prepare_arabic_text("إِنَّ الأَليافَ... هل؟ 50%", allow_latin=True)
    assert "إن" in prepared
    assert "…" in prepared
    assert "؟" in prepared
    assert "٪" in prepared
    assert f"{canonical_ar.LRI}50{canonical_ar.PDI}" in prepared
    assert prepared.startswith(canonical_ar.RLM)

    # Latin rejected by default
    with pytest.raises(ValueError):
        canonical_ar.prepare_arabic_text("سرعة 4K")

    # WCAG 2.2 AA contrast helpers
    assert canonical_ar.wcag_ok("#FFFFFF", "#12002B") is True
    assert canonical_ar.wcag_ok("#241047", "#12002B") is False
    fixed = canonical_ar.ensure_contrast("#241047", "#12002B")
    assert canonical_ar.wcag_ok(fixed, "#12002B") is True
    assert canonical_ar.best_text_color("#FFFFFF") == "#0B0120"


def test_theme_vertical_42pt_minimum_and_4k60_bounds():
    assert theme_vertical.MIN_FONT_SIZE >= 42
    assert theme_vertical.PIXEL_WIDTH_4K == 2160
    assert theme_vertical.PIXEL_HEIGHT_4K == 3840
    assert theme_vertical.FPS_MASTER == 60
    assert theme_vertical.FRAME_WIDTH == 4.5
    assert theme_vertical.FRAME_HEIGHT == 8.0

    for name, val in vars(theme_vertical.SIZE_VERTICAL).items():
        assert val >= 42, f"SIZE_VERTICAL.{name} ({val}) must be >= 42pt"

    assert theme_vertical.enforce_vertical_font_size(28) == 42.0
    assert theme_vertical.enforce_vertical_font_size(54) == 54.0

    # Safe margins strictly inside 4.5 x 8.0 frame
    x0, x1, y0, y1 = theme_vertical.vertical_safe_bounds()
    assert -2.25 < x0 < 0 < x1 < 2.25
    assert -4.0 < y0 < 0 < y1 < 4.0

    # Validates WCAG AA + >= 42pt cleanly
    theme_vertical.validate_vertical_theme()

    # configure_vertical_scene respects explicit CLI vertical resolution (2160x3840)
    cli_cfg = SimpleNamespace(pixel_width=2160, pixel_height=3840, frame_width=14.22, frame_height=8.0, background_color=None)
    theme_vertical.configure_vertical_scene(cli_cfg, master_4k=False)
    assert (cli_cfg.pixel_width, cli_cfg.pixel_height) == (2160, 3840)
    assert cli_cfg.frame_width == 4.5

    # Defaults to 4K when master_4k=True and input config was landscape
    land_cfg = SimpleNamespace(pixel_width=1920, pixel_height=1080, frame_width=14.22, frame_height=8.0, frame_rate=30, background_color=None)
    theme_vertical.configure_vertical_scene(land_cfg, master_4k=True)
    assert (land_cfg.pixel_width, land_cfg.pixel_height, land_cfg.frame_rate) == (2160, 3840, 60)


def test_decoupled_shorts_captions_independent_of_synced_scene(tmp_path):
    words = [
        {"word": "سرعة", "start": 0.2, "end": 0.6},
        {"word": "الضوء", "start": 0.65, "end": 1.1},
        {"word": "مذهلة.", "start": 1.15, "end": 1.8},
    ]
    wf = tmp_path / "words.json"
    srt = tmp_path / "short.ar.srt"
    vtt = tmp_path / "short.ar.vtt"
    wf.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    cues, problems = short_captions.generate_short_captions(wf, srt_out=srt, vtt_out=vtt, max_cpl=16)
    assert len(cues) >= 1
    assert problems == []
    assert srt.exists() and vtt.exists()

    # Non-blocking track lookup
    track = short_captions.ShortCaptionTrack(cues)
    assert track.active_cue(0.5) is not None
    assert track.active_cue(10.0) is None

    # FFmpeg burn-in command enforces >= 42pt even if smaller size is passed
    cmd = short_captions.build_burn_captions_cmd("in.mp4", srt, "out.mp4", font_size=28)
    vf = cmd[cmd.index("-vf") + 1]
    assert "FontSize=42" in vf
    assert "Noto Kufi Arabic" in vf

    # Verify template/src/short.py does not interleave caption cues into sync_to()
    short_src = (TEMPLATE_ROOT / "src" / "short.py").read_text(encoding="utf-8")
    assert "ShortCaptionTrack" in short_src
    assert "attach_non_blocking_overlay" in short_src
    assert 'kind == "key"' not in short_src
