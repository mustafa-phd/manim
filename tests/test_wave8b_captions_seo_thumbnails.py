"""Wave 8B regression tests: canonical AR/EN captions, source sanitization, 3D thumbnails & SEO."""

from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
for extra_dir in (REPO_ROOT / "template" / "scripts", REPO_ROOT / "plan"):
    if str(extra_dir) not in sys.path:
        sys.path.append(str(extra_dir))

import captions as cap_mod  # noqa: E402
import sources_tool as st  # noqa: E402
from pipeline import thumbnail_gen as tg  # noqa: E402
from pipeline import localization_and_publish as lp  # noqa: E402

AR_SRT = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.srt"
AR_VTT = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.ar.vtt"
EN_SRT = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.srt"
EN_VTT = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions.en.vtt"
METADATA_SEO = REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md"
THUMB_MANIFEST = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json"

_BIDI_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")


# ---------------------------------------------------------------------------
# 1. Canonical Script-Compiled Arabic Captions
# ---------------------------------------------------------------------------


def test_ar_captions_zero_violations_srt_and_vtt():
    for path in (AR_SRT, AR_VTT):
        assert path.is_file(), f"Missing {path}"
        cues = cap_mod.parse_subtitles(path.read_text(encoding="utf-8"))
        assert len(cues) == 403, f"{path.name}: expected 403 cues, got {len(cues)}"
        violations = cap_mod.validate(
            cues,
            max_cpl=42,
            max_cps=20.0,
            gap=0.05,
            require_rtl_marks=True,
            check_line_end=True,
        )
        assert violations == [], f"{path.name} has {len(violations)} violations: {violations[:5]}"


def test_ar_captions_timeline_headers_bidi_and_canonical_facts():
    ar_srt_raw = AR_SRT.read_text(encoding="utf-8")
    ar_vtt_raw = AR_VTT.read_text(encoding="utf-8")

    # WebVTT header metadata
    assert ar_vtt_raw.startswith("WEBVTT\n")
    assert "Kind: captions" in ar_vtt_raw
    assert "Language: ar" in ar_vtt_raw

    # BiDi RTL mark (RLM)
    assert "\u200f" in ar_srt_raw
    assert "\u200f" in ar_vtt_raw

    # Canonical timeline 00:00:00,000 -> 00:29:31,600 (398 spoken + 5 WCAG 2.2 SC 1.2.2 [SFX] cues)
    ar_cues = lp.parse_srt(ar_srt_raw)
    assert len(ar_cues) == 403
    assert ar_cues[0].start_srt == "00:00:00,000"
    assert ar_cues[-1].end_srt == "00:29:31,600"

    # Verbatim canonical script parity (excluding bracketed [SFX] cues) & zero stale pre-round-36 figures
    script_words = (REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt").read_text(encoding="utf-8").split()
    for label, path in (("ar.srt", AR_SRT), ("ar.vtt", AR_VTT)):
        raw = path.read_text(encoding="utf-8")
        cues = cap_mod.parse_subtitles(raw)
        spoken_lines = [
            _BIDI_RE.sub("", line).strip()
            for cue in cues
            for line in cue["lines"]
            if not re.match(r"^\[.+\]$", _BIDI_RE.sub("", line).strip())
        ]
        caption_words = " ".join(spoken_lines).split()
        assert caption_words == script_words, f"{label} drifted from videos/iraq-digital-govt/script-round36.txt"
        flat = re.sub(r"\s+", " ", _BIDI_RE.sub("", raw))
        for stale in ("5.5 مليار", "82.5 مليون"):
            assert stale not in flat, f"{label} still contains stale figure {stale!r}"


# ---------------------------------------------------------------------------
# 2. English Captions, Timing Parity & Localization Description
# ---------------------------------------------------------------------------


def test_en_captions_zero_violations_and_exact_timing_parity():
    for path in (EN_SRT, EN_VTT):
        assert path.is_file(), f"Missing {path}"
        cues = cap_mod.parse_subtitles(path.read_text(encoding="utf-8"))
        assert len(cues) == 403, f"{path.name}: expected 403 cues, got {len(cues)}"
        violations = cap_mod.validate(
            cues,
            max_cpl=42,
            max_cps=20.0,
            gap=0.05,
            require_rtl_marks=False,
            check_line_end=True,
        )
        assert violations == [], f"{path.name} has {len(violations)} violations: {violations[:5]}"

    en_vtt_raw = EN_VTT.read_text(encoding="utf-8")
    assert en_vtt_raw.startswith("WEBVTT\n")
    assert "Kind: captions" in en_vtt_raw
    assert "Language: en" in en_vtt_raw

    ar_cues = lp.parse_srt(AR_SRT.read_text(encoding="utf-8"))
    en_cues = lp.parse_srt(EN_SRT.read_text(encoding="utf-8"))
    sync = lp.verify_caption_sync(ar_cues, en_cues)
    assert sync["ok"] is True
    assert sync["exact_timing_match"] is True
    assert sync["ar_cue_count"] == 403
    assert sync["en_cue_count"] == 403

    en_flat = re.sub(r"\s+", " ", EN_SRT.read_text(encoding="utf-8"))
    for required in ("$5.6", "$84M–$168M", "94%"):
        assert required in en_flat, f"en.srt missing canonical figure {required!r}"
    assert ("$840 million" in en_flat) or ("$840M" in en_flat), "en.srt missing canonical $840M figure"
    for stale in ("$5.5", "$82.5", "5.5 billion", "82.5 million"):
        assert stale not in en_flat, f"en.srt still contains stale figure {stale!r}"


def test_en_caption_wrapping_and_splitting_helpers():
    wrapped = lp.wrap_en_caption_lines(
        "The minister promised digital revenue will become Iraq's second-largest source after oil.",
        max_cpl=42,
        max_lines=2,
    )
    assert 1 <= len(wrapped) <= 2
    assert all(len(line) <= 42 for line in wrapped)

    fitted = lp.fit_en_text_to_timing(
        "This is a deliberately long English subtitle sentence that must stay within forty-two characters per line and twenty characters per second.",
        duration_s=2.0,
        max_cpl=42,
        max_cps=20.0,
    )
    lines = fitted.splitlines()
    assert 1 <= len(lines) <= 2
    assert all(len(line) <= 42 for line in lines)
    assert len(fitted.replace("\n", " ")) / 2.0 <= 20.0 + 0.5

    long_cue = lp.SubtitleCue(
        index=1,
        start_srt="00:00:10,000",
        end_srt="00:00:22,000",
        text=(
            "Iraq's digital economy faces a ninety-four percent cash barrier while "
            "e-commerce tax projections remain bounded below one hundred sixty-eight million dollars."
        ),
    )
    split_cues = lp.split_en_cue_by_duration(long_cue, max_cpl=42, max_cps=20.0)
    assert len(split_cues) >= 2
    assert split_cues[0].start_srt == "00:00:10,000"
    assert split_cues[-1].end_srt == "00:00:22,000"
    for c in split_cues:
        dur = lp.parse_srt_timestamp_seconds(c.end_srt) - lp.parse_srt_timestamp_seconds(c.start_srt)
        assert 0.833 <= dur <= 7.0
        for ln in c.text.splitlines():
            assert len(ln) <= 42


def test_localized_description_en_two_line_above_the_fold_opening():
    lines = lp.LOCALIZED_DESCRIPTION_EN.splitlines()
    assert len(lines) >= 3
    opening = f"{lines[0]} {lines[1]}"
    assert len(opening) <= 200, f"EN above-the-fold opening too long ({len(opening)} chars)"
    assert lines[2] == "", "Expected blank line separating 2-line above-the-fold opening"
    for kw in ("Iraq", "Digital Economy", "$5.6B", "94%"):
        assert kw in opening, f"EN opening missing search keyword {kw!r}"


# ---------------------------------------------------------------------------
# 3. Source Sanitization (plan/sources_tool.py)
# ---------------------------------------------------------------------------


def test_sources_tool_youtube_export_and_lint_have_zero_qa_leaks():
    catalog = json.loads((REPO_ROOT / "plan" / "sources.json").read_text(encoding="utf-8"))

    yt_items = list(st.iter_publishable_youtube_citations(catalog))
    assert len(yt_items) >= 80
    for src, cit in yt_items:
        line = f"{src.get('institution_name', '')} — {cit.get('claim_ar', '')} — {cit.get('url', '')}"
        leaks = st.find_youtube_qa_leaks(line)
        assert leaks == [], f"QA leak in YouTube citation: {line!r} -> {leaks}"
        assert not st.has_forbidden_cat_b_assertion(line), f"Forbidden Cat-B text: {line!r}"

    meta_block = st.render_metadata_sources_block(catalog)
    assert st.find_youtube_qa_leaks(meta_block) == []
    assert not st.has_forbidden_cat_b_assertion(meta_block)

    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "plan" / "sources_tool.py"), "lint"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"sources_tool.py lint failed:\n{proc.stdout}\n{proc.stderr}"


def test_sources_tool_qa_leak_detectors_reject_raw_audit_phrases():
    bad_samples = [
        "البنك المركزي العراقي — قبل هذا التشغيل لم يكن له مصدر — https://cbi.iq/news/view/123",
        "تقرير إعلامي — مهددة بالتقادم وبلا سند تنظيمي ظاهر — https://ina.iq/eng/12345",
        "مصدر خبري — متنازع عليه بالتغطيات وما زال غير منشور — https://shafaq.com/ar/12345",
        "بوابة إلكترونية — أقرب مصدر أولي مسجل بالسجل — https://ur.gov.iq/index/show-eservice",
    ]
    for sample in bad_samples:
        assert st.find_youtube_qa_leaks(sample), f"Expected QA leak detection for: {sample!r}"

    assert st.has_forbidden_cat_b_assertion("قرار 950 ينشئ 25 قسماً وأكثر من 75 شعبة جديدة")
    assert st.has_forbidden_cat_b_assertion("دعوى 261/اتحادية/2026 أوقفت نقل الهيئة بالكامل")


# ---------------------------------------------------------------------------
# 4. 3D Thumbnail Hero Cleanliness, 2-Question Rule & SEO Alignment
# ---------------------------------------------------------------------------


def test_thumbnail_manifest_and_3d_hero_cleanliness():
    assert THUMB_MANIFEST.is_file()
    manifest = json.loads(THUMB_MANIFEST.read_text(encoding="utf-8"))
    assert manifest.get("hero_render_mode") == "modeg_indigo_identity"
    assert manifest.get("emblem_style") == "clean_white_square"
    assert manifest.get("hero_embedded_text") is False
    assert manifest.get("divider_lines") == 1
    assert str(manifest.get("output_path", "")).startswith("videos/iraq-digital-govt/thumbnails/")

    variants = manifest.get("variants", {})
    assert set(variants.keys()) == {"variant_a", "variant_b", "variant_c"}
    for vid, entry in variants.items():
        assert entry.get("hero_render_mode") == "modeg_indigo_identity", f"{vid} must use modeg_indigo_identity renderer"
        assert entry.get("emblem_style") == "clean_white_square", f"{vid} must use clean_white_square emblem"
        assert entry.get("hero_embedded_text") is False, f"{vid} must declare hero_embedded_text=False"
        assert entry.get("divider_lines") == 1, f"{vid} must draw the official MoDEG vertical divider line"
        assert str(entry.get("output_path", "")).startswith("videos/iraq-digital-govt/thumbnails/"), (
            f"{vid} output_path must be repo-relative: {entry.get('output_path')!r}"
        )

    specs_by_id = {spec.variant_id: spec for spec in tg.DEFAULT_AB_VARIANTS}
    for vid, spec in specs_by_id.items():
        assert spec.question_primary == tg.DEFAULT_HEADLINE_LINE1, vid
        assert spec.question_secondary == tg.DEFAULT_HEADLINE_LINE2, vid
        assert spec.subtitle == tg.DEFAULT_SUBTITLE, vid
        assert not re.search(r"[\u0660-\u0669]", spec.question_primary)


def test_thumbnail_spec_validate_rejects_mixed_numeral_styles():
    bad_spec = tg.ThumbnailSpec(
        variant_id="variant_b",
        hero_style="editorial_orbital",
        question_primary="٩٤% كاش 94%؟",
        question_secondary="لو ضريبة تطبيقات؟",
        accent_color=tg.GOLD,
        hero_metric_text="94%",
    )
    with pytest.raises(ValueError, match=r"(?i)western|numeral"):
        bad_spec.validate()


def test_metadata_seo_aligned_with_3d_manim_hero_and_preserves_canonical_blocks():
    text = METADATA_SEO.read_text(encoding="utf-8")

    # Section 2 must reference the MoDEG Indigo Identity cover spec
    sec2_match = re.search(r"## 2\..*?(?=\n## 3\.)", text, flags=re.DOTALL)
    assert sec2_match is not None, "Section 2 missing from dist/metadata_seo.md"
    sec2 = sec2_match.group(0)
    assert "MoDEG Indigo Identity" in sec2
    assert "#12002B" in sec2
    assert "مربع أبيض نقي" in sec2
    assert "لقطة أرشيفية حقيقية للوزير" not in sec2
    assert "وجه بشري حقيقي" not in sec2

    # Preserve canonical 70-char title
    assert "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية" in text

    # Preserve 14 canonical chapters (00:00 -> 27:07)
    chapter_times = re.findall(r"(?m)^-\s+`(\d{2}:\d{2})`\s+", text)
    assert len(chapter_times) == 14
    assert chapter_times[0] == "00:00"
    assert chapter_times[-1] == "27:07"

    # Preserve 24 deep HTTPS URLs
    urls = re.findall(r"https://\S+", text)
    assert len(urls) >= 24
