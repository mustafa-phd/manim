"""Unit tests for template/scripts/captions.py Netflix Arabic subtitle rules."""
from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import captions


def test_rtl_marks_injection_and_mixed_ltr_isolation():
    line = "سرعة الإنترنت تصل إلى 100Mbps في 2026."
    marked = captions.apply_rtl_marks(line)
    assert marked.startswith(captions.RLM)
    assert f"{captions.LRI}100Mbps{captions.PDI}" in marked
    assert f"{captions.LRI}2026{captions.PDI}" in marked
    assert marked.endswith(captions.RLM)
    assert captions.has_valid_rtl_marks(marked) is True
    # Idempotent
    assert captions.apply_rtl_marks(marked) == marked
    # Visible length ignores invisible BiDi controls
    assert captions.visible_len(marked) == len(line)


def test_validate_rejects_missing_rtl_marks():
    cues = [{"start": 0.0, "end": 2.0, "lines": ["سرعة الإنترنت في العراق"]}]
    problems = captions.validate(cues, require_rtl_marks=True)
    assert any("RTL" in reason for _, reason in problems)


def test_strict_20_cps_validation():
    # 21 visible chars in 1.0 s = 21.0 CPS -> must FAIL strictly (> 20.0)
    text_21 = "الكابل الضوئي سريع جدا"  # 22 chars
    cues_fast = [{"start": 0.0, "end": 1.0, "lines": [captions.apply_rtl_marks(text_21)]}]
    problems = captions.validate(cues_fast, max_cps=20.0)
    assert any("cps" in reason.lower() for _, reason in problems)

    # Same text over 1.2 s (~18.3 CPS) -> PASS
    cues_ok = [{"start": 0.0, "end": 1.2, "lines": [captions.apply_rtl_marks(text_21)]}]
    assert captions.validate(cues_ok, max_cps=20.0) == []


def test_build_cues_splits_fast_and_long_arabic_sentences_cleanly():
    # Fast speaker delivering a long Arabic sentence with pauses afterwards
    words_raw = [
        ("الكابل", 0.00, 0.18),
        ("الضوئي", 0.19, 0.36),
        ("ينقل", 0.37, 0.50),
        ("البيانات", 0.51, 0.70),
        ("بسرعة", 0.71, 0.90),
        ("فائقة", 0.91, 1.10),
        ("عبر", 1.11, 1.22),
        ("ألياف", 1.23, 1.40),
        ("زجاجية", 1.41, 1.62),
        ("رقيقة", 1.63, 1.82),
        ("جدا.", 1.83, 2.00),
        # Next sentence after natural pause
        ("تصل", 4.50, 4.75),
        ("السرعة", 4.76, 5.05),
        ("إلى", 5.06, 5.20),
        ("4K60", 5.21, 5.55),
        ("بثبات.", 5.56, 5.95),
    ]
    words = [{"word": w, "start": s, "end": e} for w, s, e in words_raw]
    cues = captions.build_cues(words, max_cpl=42, max_cps=20.0)

    assert len(cues) >= 2
    # Every cue must pass strict Netflix Arabic validation
    problems = captions.validate(cues, max_cpl=42, max_cps=20.0, require_rtl_marks=True)
    assert problems == [], f"Unexpected caption violations: {problems}"

    # Verify no Arabic word was split mid-word
    reconstructed = " ".join(
        captions.strip_bidi_controls(line) for c in cues for line in c["lines"]
    ).split()
    expected = [w for w, _, _ in words_raw]
    assert reconstructed == expected


def test_validate_detects_overlaps_gaps_and_line_limits():
    line = captions.apply_rtl_marks("مرحبا بكم في الحلقة")
    cues = [
        {"start": 0.0, "end": 1.5, "lines": [line, line, line]},  # 3 lines -> FAIL
        {"start": 1.4, "end": 3.0, "lines": [line]},  # overlap with cue 1 -> FAIL
    ]
    problems = captions.validate(cues)
    reasons = [r for _, r in problems]
    assert any("more than 2 lines" in r for r in reasons)
    assert any("overlap" in r for r in reasons)


def test_srt_vtt_roundtrip_and_cli_validate_exit_codes(tmp_path):
    words = [
        {"word": "سرعة", "start": 0.2, "end": 0.6},
        {"word": "الإنترنت", "start": 0.65, "end": 1.1},
        {"word": "في", "start": 1.15, "end": 1.35},
        {"word": "العراق.", "start": 1.4, "end": 1.9},
    ]
    words_file = tmp_path / "words.json"
    srt_file = tmp_path / "out.ar.srt"
    vtt_file = tmp_path / "out.ar.vtt"
    words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    # Generate via CLI -> exit 0
    with pytest.raises(SystemExit) as exc_ok:
        captions.main(["--words", str(words_file), "--srt", str(srt_file), "--vtt", str(vtt_file)])
    assert exc_ok.value.code == 0
    assert srt_file.exists() and vtt_file.exists()

    # Validate generated SRT & VTT via CLI -> exit 0
    for f in (srt_file, vtt_file):
        with pytest.raises(SystemExit) as exc_val:
            captions.main(["--validate", str(f)])
        assert exc_val.value.code == 0

    # Write a non-compliant SRT (too fast + missing RTL marks) -> CLI must exit 1
    bad_srt = tmp_path / "bad.ar.srt"
    bad_srt.write_text(
        "1\n00:00:00,000 --> 00:00:00,500\nهذا السطر سريع جدا ويتجاوز عشرين حرفا في الثانية\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc_bad:
        captions.main(["--validate", str(bad_srt)])
    assert exc_bad.value.code == 1
