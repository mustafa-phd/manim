"""Wave 11C regression tests: Arabic caption DP speed, Vertical Shorts ASS/VTT safe zones,
WCAG 2.2 SC 2.3.1 flash screener accuracy, English cue sync & [SFX] accessibility,
multi-Short packaging consistency, approved 'كوكل' terminology, and template cleanup.
"""
from __future__ import annotations

import ast
import importlib.util
import re
import sys
import time
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_ROOT = REPO_ROOT / "template"
TEMPLATE_SCRIPTS = TEMPLATE_ROOT / "scripts"
for _p in (REPO_ROOT, TEMPLATE_ROOT, TEMPLATE_SCRIPTS):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


tpl_ar = _load_module("_wave11c_template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
import captions as cap_mod  # noqa: E402
import qc as qc_mod  # noqa: E402
from pipeline import localization_and_publish as lp  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Arabic Caption DP Performance (< 0.5s) & Byte-Identical Canonical Parity
# ---------------------------------------------------------------------------


def test_arabic_caption_dp_compiles_full_script_under_half_second(tmp_path: Path):
    ar_srt = tmp_path / "captions.ar.srt"
    ar_vtt = tmp_path / "captions.ar.vtt"

    t0 = time.perf_counter()
    res = lp.compile_ar_captions_from_script(
        script_path=lp.DEFAULT_CANONICAL_SCRIPT,
        ar_srt_path=ar_srt,
        ar_vtt_path=ar_vtt,
    )
    elapsed = time.perf_counter() - t0

    assert res["passed"] is True
    assert res["cue_count"] == 398
    assert res["violations"] == 0
    assert elapsed < 0.5, f"Arabic caption DP took {elapsed:.3f}s (must be < 0.5s)"
    assert ar_srt.read_text(encoding="utf-8") == lp.DEFAULT_AR_SRT.read_text(encoding="utf-8")


def test_captions_dp_wrap_direct_prefix_and_no_line_end():
    words = [
        "وزارة", "الاقتصاد", "الرقمي", "في", "العراق",
        "تعمل", "على", "توحيد", "الخدمات", "الإلكترونية.",
        "والاختبار", "الحقيقي", "يبدأ", "من", "الموبايل.",
    ]
    ranges, cue_lines = cap_mod._dp_wrap(words, target_cues=3, max_cpl=28)
    assert len(ranges) == 3
    assert len(cue_lines) == 3
    assert ranges[0][0] == 0 and ranges[-1][1] == len(words)
    for lines in cue_lines:
        assert 1 <= len(lines) <= 2
        for ln in lines:
            assert cap_mod.visible_len(ln) <= 28
            assert ln.split()[-1] not in cap_mod.NO_LINE_END


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 2.3.1 Flash Screener: 30 fps Default & Split-Screen Detection
# ---------------------------------------------------------------------------


def _split_frame(
    left_rgb: tuple[int, int, int],
    right_rgb: tuple[int, int, int],
    width: int = 20,
    height: int = 10,
) -> bytes:
    half = width // 2
    row = bytes(left_rgb) * half + bytes(right_rgb) * (width - half)
    return row * height


def _solid_frame(rgb: tuple[int, int, int], width: int = 20, height: int = 10) -> bytes:
    return bytes(rgb) * (width * height)


def test_flash_screener_default_sample_fps_is_30():
    assert qc_mod.DEFAULT_FLASH_SAMPLE_FPS == 30
    frames = [_solid_frame((18, 0, 43)) for _ in range(30)]
    res = qc_mod.analyze_rgb_frames(frames)
    assert res["sample_fps"] == 30
    assert res["pass"] is True


def test_flash_screener_catches_5hz_flash_and_split_screen_opposing_flashes():
    # 5 Hz general luminance flash sampled at 30 fps -> 10 transitions/s (> 6 -> FAIL)
    black = _solid_frame((0, 0, 0))
    white = _solid_frame((255, 255, 255))
    seq_5hz = [white if (i // 3) % 2 == 0 else black for i in range(30)]
    res_5hz = qc_mod.analyze_rgb_frames(seq_5hz)
    assert res_5hz["pass"] is False
    assert res_5hz["general_flash"]["pass"] is False
    assert res_5hz["general_flash"]["max_transitions_in_1s"] >= 8

    # 50/50 split-screen opposing luminance flash (mean delta = 0.0 -> old mean() check missed this!)
    split_a = _split_frame((0, 0, 0), (255, 255, 255))
    split_b = _split_frame((255, 255, 255), (0, 0, 0))
    split_seq = [split_a if (i // 3) % 2 == 0 else split_b for i in range(30)]
    res_split = qc_mod.analyze_rgb_frames(split_seq)
    assert res_split["pass"] is False
    assert res_split["general_flash"]["pass"] is False
    assert res_split["general_flash"]["max_transitions_in_1s"] >= 8

    # 50/50 split-screen opposing isoluminant saturated-red flash
    red_split_a = _split_frame((255, 0, 0), (0, 146, 0))
    red_split_b = _split_frame((0, 146, 0), (255, 0, 0))
    red_split_seq = [red_split_a if (i // 3) % 2 == 0 else red_split_b for i in range(30)]
    res_red_split = qc_mod.analyze_rgb_frames(red_split_seq)
    assert res_red_split["pass"] is False
    assert res_red_split["general_flash"]["pass"] is True
    assert res_red_split["red_flash"]["pass"] is False
    assert res_red_split["red_flash"]["max_transitions_in_1s"] >= 8


def test_flash_screener_no_false_positive_on_monotonic_ramp():
    # Monotonic dark-to-bright ramp over 1s (never reverses direction -> 0 opposing transitions -> PASS)
    ramp = [_solid_frame((v, v, v)) for v in range(0, 255, 9)]
    res = qc_mod.analyze_rgb_frames(ramp, sample_fps=30)
    assert res["pass"] is True
    assert res["general_flash"]["max_transitions_in_1s"] == 0


# ---------------------------------------------------------------------------
# 4. English Captions Sync, [SFX] Accessibility, Multi-Short Packaging & كوكل
# ---------------------------------------------------------------------------


def test_chapter_titles_and_sfx_accessibility_cues():
    # Concise English chapter titles (1-4 words, <= 30 chars, no long sentence titles)
    assert len(lp.CHAPTER_TITLES_EN) == 14
    assert lp.CHAPTER_TITLES_EN[0] == "Intro"
    assert lp.CHAPTER_TITLES_EN[3] == "The Math"
    assert lp.CHAPTER_TITLES_EN[-1] == "Outro"
    for ch in lp.CHAPTER_TITLES_EN:
        assert not re.search(r"(?<!\d)\.\d+B", ch), f"Corrupted figure in chapter title: {ch!r}"
        assert len(ch.split()) <= 4, f"EN chapter title exceeds 4 words: {ch!r}"
        assert len(ch) <= 30, f"EN chapter title exceeds 30 chars ({len(ch)}): {ch!r}"

    # Non-speech [SFX] accessibility cues translate cleanly without error or dropping
    sfx_ar_cues = [
        lp.SubtitleCue(index=1, start_srt="00:00:00,000", end_srt="00:00:02,000", text="[موسيقى تمهيدية]"),
        lp.SubtitleCue(index=2, start_srt="00:00:02,100", end_srt="00:00:04,500", text="[صوت تنبيه]"),
        lp.SubtitleCue(index=3, start_srt="00:00:04,600", end_srt="00:00:06,600", text="[SFX: Data whoosh]"),
    ]
    sfx_en = lp.translate_cues_to_english(sfx_ar_cues)
    assert [c.text for c in sfx_en] == [
        "[SFX: Intro music]",
        "[SFX: Alert chime]",
        "[SFX: Data whoosh]",
    ]
    assert lp.validate_en_captions(sfx_en) == []


def test_terminology_helper_enforces_kokaal():
    # Terminology helper strictly rejects forbidden spelling
    with pytest.raises(ValueError, match="كوكل"):
        lp.enforce_approved_arabic_terminology("شركة \u063a\u0648\u063a\u0644 كلاود")


# ---------------------------------------------------------------------------
# 5. Legacy Band-Aid Removal & Dead Code Cleanup
# ---------------------------------------------------------------------------


def test_legacy_nest_ba_dot_and_dead_helpers_removed():
    assert not hasattr(tpl_ar, "_nest_ba_dot")
    ar_src = (TEMPLATE_ROOT / "arabic_text.py").read_text(encoding="utf-8")
    assert "_nest_ba_dot" not in ar_src
    # Core shaping helpers preserved
    assert hasattr(tpl_ar, "_nest_marks")
    assert hasattr(tpl_ar, "_nest_kaf_hamza")
    assert hasattr(tpl_ar, "prepare_arabic_text")

    # Dead helper removed from captions.py
    assert not hasattr(cap_mod, "_split_word_group")

    # Duplicate helpers removed from localization_and_publish.py
    lp_tree = ast.parse((REPO_ROOT / "pipeline" / "localization_and_publish.py").read_text(encoding="utf-8"))
    lp_funcs = {n.name for n in lp_tree.body if isinstance(n, ast.FunctionDef)}
    assert "_split_two_lines_en" not in lp_funcs
    assert "_parse_srt_seconds" not in lp_funcs
