"""Wave 11C regression tests: Arabic caption DP speed, Vertical Shorts ASS/VTT safe zones,
WCAG 2.2 SC 2.3.1 flash screener accuracy, English cue sync & [SFX] accessibility,
multi-Short packaging consistency, approved 'كوكل' terminology, and template cleanup.
"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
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
import short_captions as sc_mod  # noqa: E402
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
# 2. Vertical Shorts ASS Burn-In (PlayResX/Y, MarginR >= 18%, MarginV >= 35%)
#    & WebVTT Safe Zones (line:62% position:44%, <= 28 CPL)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(("width", "height"), [(2160, 3840), (1080, 1920)])
def test_short_captions_ass_style_and_subtitle_filter_safe_zones(width: int, height: int):
    style = sc_mod.to_ffmpeg_ass_style(width, height)
    assert style["PlayResX"] == width
    assert style["PlayResY"] == height
    assert int(style["MarginR"]) >= math.ceil(width * 0.18)
    assert int(style["MarginV"]) >= math.ceil(height * 0.35)
    assert int(style["FontSize"]) >= 42
    assert style["FontName"] == "Noto Kufi Arabic"

    # Clamping undersized margins up to safe zone
    clamped = sc_mod.to_ffmpeg_ass_style(width, height, margin_r=10, margin_v=50)
    assert int(clamped["MarginR"]) >= math.ceil(width * 0.18)
    assert int(clamped["MarginV"]) >= math.ceil(height * 0.35)

    vf = sc_mod.build_subtitle_filter("subs.ar.srt", video_width=width, video_height=height)
    assert f"PlayResX={width}" in vf
    assert f"PlayResY={height}" in vf
    assert f"MarginR={style['MarginR']}" in vf
    assert f"MarginV={style['MarginV']}" in vf

    cmd = sc_mod.build_burn_captions_cmd(
        "in.mp4",
        "subs.ar.srt",
        "out.mp4",
        video_width=width,
        video_height=height,
    )
    cmd_vf = cmd[cmd.index("-vf") + 1]
    assert f"PlayResX={width}" in cmd_vf
    assert f"PlayResY={height}" in cmd_vf
    assert f"MarginR={style['MarginR']}" in cmd_vf
    assert f"MarginV={style['MarginV']}" in cmd_vf


def test_short_captions_webvtt_ar_and_en_safe_zones_and_28_cpl(tmp_path: Path):
    ar_words = [
        {"word": "تطبيقات", "start": 0.0, "end": 0.5},
        {"word": "التوصيل", "start": 0.55, "end": 1.1},
        {"word": "تصير", "start": 1.15, "end": 1.6},
        {"word": "أغلى؟", "start": 1.65, "end": 2.4},
    ]
    en_words = [
        {"word": "Will", "start": 0.0, "end": 0.4},
        {"word": "delivery", "start": 0.45, "end": 0.9},
        {"word": "apps", "start": 0.95, "end": 1.4},
        {"word": "get", "start": 1.45, "end": 1.8},
        {"word": "pricier?", "start": 1.85, "end": 2.5},
    ]
    ar_wf = tmp_path / "ar_words.json"
    en_wf = tmp_path / "en_words.json"
    ar_vtt = tmp_path / "short.ar.vtt"
    en_vtt = tmp_path / "short.en.vtt"
    ar_wf.write_text(json.dumps(ar_words, ensure_ascii=False), encoding="utf-8")
    en_wf.write_text(json.dumps(en_words, ensure_ascii=False), encoding="utf-8")

    _, ar_probs = sc_mod.generate_short_captions(ar_wf, vtt_out=ar_vtt, max_cpl=28, apply_rtl=True, language="ar")
    _, en_probs = sc_mod.generate_short_captions(en_wf, vtt_out=en_vtt, max_cpl=28, apply_rtl=False, language="en")
    assert ar_probs == []
    assert en_probs == []

    ar_vtt_txt = ar_vtt.read_text(encoding="utf-8")
    en_vtt_txt = en_vtt.read_text(encoding="utf-8")
    assert "line:62% position:44%" in ar_vtt_txt
    assert "line:62% position:44%" in en_vtt_txt
    assert sc_mod.validate_short_vtt(ar_vtt_txt, expected_language="ar", max_cpl=28) == []
    assert sc_mod.validate_short_vtt(en_vtt_txt, expected_language="en", max_cpl=28) == []

    # Rejects > 28 CPL for Shorts
    with pytest.raises(ValueError, match="<= 28"):
        sc_mod.generate_short_captions(ar_wf, max_cpl=34)

    bad_vtt = "WEBVTT\nKind: captions\nLanguage: en\n\n00:00:00.000 --> 00:00:02.000\nThis single line clearly exceeds twenty-eight characters.\n"
    vtt_errs = sc_mod.validate_short_vtt(bad_vtt, expected_language="en", max_cpl=28)
    assert any("line:62% position:44%" in e for e in vtt_errs)
    assert any("exceeds 28 CPL" in e for e in vtt_errs)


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


def test_all_five_shorts_packaging_28_cpl_safe_zone_vtt_and_terminology(tmp_path: Path):
    # Catalog-level validation (all 5 Shorts, consistent durations, <= 28 CPL AR & EN, كوكل only)
    pkg = lp.validate_shorts_packaging_consistency()
    assert pkg["passed"] is True, pkg["errors"]
    assert pkg["shorts_count"] == 5

    # Conflicting 45-55s Facebook Reel spec is caught explicitly
    conflicting_cadence = json.loads(lp.DEFAULT_CADENCE_JSON.read_text(encoding="utf-8"))
    conflict_report = lp.validate_shorts_packaging_consistency(conflicting_cadence)
    assert conflict_report["passed"] is False
    assert any("45-55s" in e for e in conflict_report["errors"])

    # Aligned cadence passes cleanly
    aligned_cadence = json.loads(lp.DEFAULT_CADENCE_JSON.read_text(encoding="utf-8"))
    aligned_cadence["publishing_cadence"]["long_form"]["facebook_companion"]["format"] = (
        "Facebook Reel (9:16 1080x1920, 25-36s)"
    )
    assert lp.validate_shorts_packaging_consistency(aligned_cadence)["passed"] is True

    # Export all 5 Shorts to tmp_path and verify <= 28 CPL and line:62% position:44% on BOTH AR & EN VTT
    out = lp.export_all_shorts_captions(deliver_dir=tmp_path, cadence_path=lp.DEFAULT_CADENCE_JSON)
    assert out["passed"] is True
    assert out["shorts_count"] == 5
    for sid in ("short01", "short02", "short03", "short04", "short05"):
        ar_vtt = (tmp_path / f"captions_{sid}.ar.vtt").read_text(encoding="utf-8")
        en_vtt = (tmp_path / f"captions_{sid}.en.vtt").read_text(encoding="utf-8")
        assert sc_mod.validate_short_vtt(ar_vtt, expected_language="ar", max_cpl=28) == []
        assert sc_mod.validate_short_vtt(en_vtt, expected_language="en", max_cpl=28) == []

    # Rendered metadata section enforces كوكل and contains no 45-55s conflict
    sec6 = lp.render_shorts_metadata_section()
    assert "كوكل" in sec6
    assert "\u063a\u0648\u063a\u0644" not in sec6
    assert "45-55s" not in sec6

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
