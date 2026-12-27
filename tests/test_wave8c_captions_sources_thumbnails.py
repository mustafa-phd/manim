"""Comprehensive Wave 8C regression test suite:
1. Canonical AR & EN captions (script-round36.txt verbatim parity, 0 Netflix/WCAG/NO_LINE_END violations)
2. plan/sources_tool.py QA-log leak filter (0 leaked audit status lines in export-youtube / metadata_seo.md)
3. deliver/metadata_seo.md bilingual opening, 3D thumbnail spec alignment & deliver/analytics_cadence.json 5-Shorts schedule
4. thumbnail_gen.py clean 3D Manim heroes (zero embedded Arabic text, zero title-word repetition, uniform numerals, 4K manifest)
"""
from __future__ import annotations

import importlib.util
import inspect
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(REPO_ROOT / "scripts") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "scripts"))
if str(REPO_ROOT / "plan") not in sys.path:
    sys.path.insert(0, str(REPO_ROOT / "plan"))

import episode_facts
import localization_and_publish as lp
import sources_tool
from pipeline import thumbnail_gen as tg
from shorts.scene import SHORTS_CATALOG

DELIVER_DIR = REPO_ROOT / "deliver"
AR_SRT = DELIVER_DIR / "captions.ar.srt"
AR_VTT = DELIVER_DIR / "captions.ar.vtt"
EN_SRT = DELIVER_DIR / "captions.en.srt"
EN_VTT = DELIVER_DIR / "captions.en.vtt"
METADATA_SEO = DELIVER_DIR / "metadata_seo.md"
CADENCE_JSON = DELIVER_DIR / "analytics_cadence.json"
THUMB_MANIFEST = DELIVER_DIR / "thumbnails" / "manifest.json"
CANONICAL_SCRIPT = REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt"


def _load_template_captions():
    cap_path = REPO_ROOT / "template" / "scripts" / "captions.py"
    spec = importlib.util.spec_from_file_location("_wave8c_template_captions", cap_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Canonical AR & EN Captions (WCAG 2.2 SC 1.2.2 / G87 / G93 + Netflix AR)
# ---------------------------------------------------------------------------


def test_ar_captions_match_canonical_script_round36_with_zero_violations():
    cap = _load_template_captions()
    for path in (AR_SRT, AR_VTT):
        cues, problems = cap.validate_file(
            path,
            max_cpl=42,
            max_cps=20.0,
            require_rtl_marks=True,
            check_line_end=True,
        )
        assert len(cues) == 398, f"{path.name} expected 398 cues, got {len(cues)}"
        assert problems == [], f"{path.name} has validation violations: {problems[:10]}"
        assert cues[0]["start"] == 0.0
        assert abs(cues[-1]["end"] - 1770.0) < 1e-3

        raw_text = path.read_text(encoding="utf-8")
        assert episode_facts.find_stale_figures(raw_text) == []

        # Reconstruct stripped Arabic word stream and verify 100% parity with script-round36.txt
        caption_words = " ".join(
            cap.strip_bidi_controls(line)
            for cue in cues
            for line in cue["lines"]
        ).split()
        script_words = CANONICAL_SCRIPT.read_text(encoding="utf-8").split()
        assert caption_words == script_words, (
            f"{path.name} drifted from canonical videos/iraq-digital-govt/script-round36.txt"
        )

    vtt_lines = AR_VTT.read_text(encoding="utf-8").splitlines()
    assert vtt_lines[:3] == ["WEBVTT", "Kind: captions", "Language: ar"]


def test_en_captions_pass_wcag_and_netflix_limits_with_zero_violations():
    cap = _load_template_captions()
    for path in (EN_SRT, EN_VTT):
        cues, problems = cap.validate_file(
            path,
            max_cpl=42,
            max_cps=20.0,
            require_rtl_marks=False,
            check_line_end=False,
        )
        assert len(cues) == 398, f"{path.name} expected 398 cues, got {len(cues)}"
        assert problems == [], f"{path.name} has WCAG/Netflix violations: {problems[:10]}"
        assert cues[0]["start"] == 0.0
        assert abs(cues[-1]["end"] - 1770.0) < 1e-3

        raw_text = path.read_text(encoding="utf-8")
        assert episode_facts.find_stale_figures(raw_text) == []
        assert "$5.5 billion" not in raw_text
        assert "$82.5 million" not in raw_text

    vtt_lines = EN_VTT.read_text(encoding="utf-8").splitlines()
    assert vtt_lines[:3] == ["WEBVTT", "Kind: captions", "Language: en"]


def test_en_caption_wrapper_and_validator_enforce_42cpl_and_20cps():
    long_line = (
        "This intentionally verbose English caption line exceeds forty-two characters "
        "and should wrap cleanly into two balanced lines within budget."
    )
    wrapped = lp.wrap_english_caption_text(long_line, max_cpl=42, max_lines=2, max_chars=70)
    lines = wrapped.splitlines()
    assert 1 <= len(lines) <= 2
    assert all(len(ln) <= 42 for ln in lines)
    assert len(" ".join(lines)) <= 70

    bad_cue = lp.SubtitleCue(
        index=1,
        start_srt="00:00:00,000",
        end_srt="00:00:01,000",
        text="This single line is definitely way longer than forty-two characters total.",
    )
    errors = lp.validate_en_captions([bad_cue])
    assert any("line length" in e for e in errors)
    assert any("cps" in e for e in errors)


# ---------------------------------------------------------------------------
# 2. plan/sources_tool.py QA-Log Leak Filter
# ---------------------------------------------------------------------------


def test_sources_tool_export_youtube_has_zero_qa_audit_leaks():
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "plan" / "sources_tool.py"), "export-youtube"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    lines = [ln for ln in proc.stdout.splitlines() if ln.strip()]
    assert len(lines) >= 80
    assert sources_tool.find_export_audit_leaks(proc.stdout) == []
    for banned in ("يُعاد التحقق", "محذوف", "لم يُستشهد", "الفئة ب", "ملاحظة"):
        assert banned not in proc.stdout


def test_sources_tool_audit_leak_detector_catches_qa_status_phrases():
    sample = (
        "- مثال 1 — لم يكن له مصدر مسجل قبل هذا التشغيل — https://example.com/a\n"
        "- مثال 2 — [يُعاد التحقق] — https://example.com/b\n"
        "- مثال 3 — ما زال غير منشور بأي مصدر ظهر — https://example.com/c\n"
    )
    leaks = sources_tool.find_export_audit_leaks(sample)
    assert len(leaks) >= 3


# ---------------------------------------------------------------------------
# 3. deliver/metadata_seo.md & deliver/analytics_cadence.json
# ---------------------------------------------------------------------------


def test_metadata_seo_bilingual_opening_and_3d_thumbnail_alignment():
    text = METADATA_SEO.read_text(encoding="utf-8")
    assert sources_tool.find_export_audit_leaks(text) == []

    # English 2-line search-intent opening (<= 160 chars per line)
    m_en = re.search(
        r"### English Search-Intent Opening \(Bilingual Discovery\)\s*\n(.*?)(?=\n### |\Z)",
        text,
        re.S,
    )
    assert m_en is not None, "Missing English Search-Intent Opening section in metadata_seo.md"
    en_lines = [ln.strip() for ln in m_en.group(1).splitlines() if ln.strip()]
    assert len(en_lines) == 2
    for ln in en_lines:
        assert len(ln) <= 160, f"EN opening line exceeds 160 chars ({len(ln)}): {ln}"

    # Section 2 Thumbnail Spec aligned with 3D Manim hero pipeline (no stale real-photo contradiction)
    m_sec2 = re.search(r"## 2\. مواصفات الصورة المصغّرة(.*?)(?=\n## 3\.|\Z)", text, re.S)
    assert m_sec2 is not None
    sec2 = m_sec2.group(1)
    assert "ThreeDScene" in sec2
    assert "صورة فوتوغرافية" not in sec2
    assert "بلا أي نص عربي إضافي مدمج داخل المجسمات" in sec2

    # 14 canonical chapters and >= 24 deep HTTPS URLs preserved
    chapters = lp.parse_chapters_from_metadata_seo(METADATA_SEO)
    assert len(chapters) == 14
    assert chapters[0]["timestamp"] == "00:00"
    assert chapters[-1]["timestamp"] == "28:03"
    deep_urls = re.findall(r"https://[^\s)>]+", text)
    assert len(set(deep_urls)) >= 24


def test_analytics_cadence_schedules_all_five_cataloged_shorts():
    data = json.loads(CADENCE_JSON.read_text(encoding="utf-8"))
    vs = data["publishing_cadence"]["vertical_shorts"]
    scheduled = vs.get("scheduled_shorts")
    assert isinstance(scheduled, list) and len(scheduled) == len(SHORTS_CATALOG) == 5

    scheduled_slugs = {entry["slug"] for entry in scheduled}
    catalog_slugs = set(SHORTS_CATALOG.keys())
    assert scheduled_slugs == catalog_slugs

    for entry in scheduled:
        assert entry["timezone"] == "Asia/Baghdad"
        assert "19:30" <= entry["publish_time_local"] <= "21:00"
        assert entry["scene_class"]
        assert entry["long_form_cta_target"].startswith("ep01_iraq_digital_ministry#")


# ---------------------------------------------------------------------------
# 4. 3D Manim Thumbnail Heroes (thumbnail_gen.py & deliver/thumbnails/*)
# ---------------------------------------------------------------------------


def _tokenize_arabic_words(text: str) -> set[str]:
    cleaned = re.sub(r"[^\u0600-\u06FF\s]", " ", text)
    return {w for w in cleaned.split() if len(w) >= 3}


def test_all_thumbnail_variants_zero_title_word_repetition_and_uniform_numerals():
    meta_text = METADATA_SEO.read_text(encoding="utf-8")
    m_sec1 = re.search(r"## 1\. عنوان يوتيوب.*?\n+`([^`]+)`", meta_text, re.S)
    assert m_sec1 is not None
    primary_title = m_sec1.group(1)
    title_words = _tokenize_arabic_words(primary_title)

    manifest = json.loads(THUMB_MANIFEST.read_text(encoding="utf-8"))
    assert manifest["variant_count"] == 3
    assert manifest["bg_color"] == "#12002B"
    assert manifest["has_channel_logo"] is False

    for spec in tg.DEFAULT_AB_VARIANTS:
        vid = spec.variant_id
        spec.validate()
        combined_q = f"{spec.question_primary} {spec.question_secondary}"

        # Uniform numeral styling: never mix Western 0-9 with Eastern Arabic-Indic ٠-٩
        has_western = bool(re.search(r"[0-9]", combined_q))
        has_eastern = bool(re.search(r"[\u0660-\u0669]", combined_q))
        assert not (has_western and has_eastern), f"{vid} mixes Western and Eastern numerals"

        # Zero word repetition against primary YouTube title
        q_words = _tokenize_arabic_words(combined_q)
        overlap = q_words & title_words
        assert not overlap, f"{vid} repeats primary title words: {overlap}"

        # Manifest portability & file existence
        entry = manifest["variants"][vid]
        assert entry["question_count"] == 2
        assert entry["hero_render_mode"] == "manim_3d"
        assert entry["width"] == 3840 and entry["height"] == 2160
        assert entry["font_family"] == "Noto Kufi Arabic"
        assert entry["font_file"] == "NotoKufiArabic-Bold.ttf"
        assert not Path(entry["output_path"]).is_absolute()
        assert (REPO_ROOT / entry["output_path"]).is_file()


def test_thumbnail_spec_rejects_mixed_numeral_systems():
    mixed = tg.ThumbnailSpec(
        question_primary="٩٤% كاش مقابل 5.6 مليار؟",
        question_secondary="منو يدفع الفاتورة بالأخير؟",
    )
    with pytest.raises(ValueError, match="uniform numeral"):
        mixed.validate()


def test_3d_hero_builder_contains_zero_embedded_arabic_text():
    src = inspect.getsource(tg._build_3d_hero_mobject)
    # No Arabic characters embedded inside _build_3d_hero_mobject (all text belongs in the 2 right-column questions)
    assert not re.search(r"[\u0600-\u06FF]", src), (
        "_build_3d_hero_mobject must not embed Arabic text inside 3D hero mobjects"
    )
    assert "subtitle=None" in src
    assert "labels=None" in src


# ---------------------------------------------------------------------------
# 5. Follow-Up Regression Tests (CLI --help, Multi-Platform Copy, Title Sync, URL Hygiene)
# ---------------------------------------------------------------------------


def test_thumbnail_gen_help_exits_zero_without_import_crash():
    """python3 thumbnail_gen.py --help must exit 0 even in a minimal Python without numpy/PIL."""
    for exe in (sys.executable, "/opt/pyenv/shims/python3"):
        if not Path(exe).exists():
            continue
        proc = subprocess.run(
            [exe, str(REPO_ROOT / "pipeline" / "thumbnail_gen.py"), "--help"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            check=False,
            timeout=20,
        )
        assert proc.returncode == 0, f"{exe} thumbnail_gen.py --help failed: {proc.stderr}"
        assert "--ab-variants" in proc.stdout


def test_metadata_seo_has_fb_tiktok_copy_hashtags_tags_related_video_and_25s_short():
    text = METADATA_SEO.read_text(encoding="utf-8")
    # YouTube tags & hashtags
    assert "YouTube Tags" in text
    assert "Hashtags" in text
    assert "#العراق" in text and "#عراق_باس" in text
    # Related Video slot
    assert "Related Video" in text
    assert "ep01_iraq_digital_ministry#ch01_opening" in text
    # Ready-to-publish Facebook & TikTok copy blocks
    assert "Facebook Reel / Post Copy" in text
    assert "TikTok & Shorts Copy" in text
    # Short duration aligned to 25.0s (no conflicting 45–55s Short spec)
    assert "25.0s" in text
    assert "45–55" not in text


def test_canonical_primary_title_synced_across_metadata_and_localization_manifest():
    meta_text = METADATA_SEO.read_text(encoding="utf-8")
    m_sec1 = re.search(r"## 1\. عنوان يوتيوب.*?\n+`([^`]+)`", meta_text, re.S)
    assert m_sec1 is not None
    primary_title_ar = m_sec1.group(1).strip()

    manifest = json.loads((DELIVER_DIR / "localization_manifest.json").read_text(encoding="utf-8"))
    assert manifest.get("primary_title_ar") == primary_title_ar
    assert manifest["localized_title"] == lp.LOCALIZED_TITLE_EN
    assert len(manifest["localized_title"]) <= 70
    # Zero stale title or internal CLI jargon
    assert "End Paperwork or Tax Delivery Apps?" not in manifest["localized_title"]
    assert "--max-cpl" not in meta_text


def test_sources_tool_strips_tracking_params_and_blocks_generic_index_pages():
    # Unit checks for strip_tracking_params / has_tracking_params / is_generic_index_url
    dirty = "https://ina.iq/ar/local/278440-.html?utm_source=hathalyoum.net&utm_medium=referral&ref=home"
    assert sources_tool.has_tracking_params(dirty) is True
    cleaned = sources_tool.strip_tracking_params(dirty)
    assert cleaned == "https://ina.iq/ar/local/278440-.html"
    assert sources_tool.has_tracking_params(cleaned) is False

    # Preserves non-tracking query parameters
    with_id = "https://www.economy-news.net/content.php?id=64038&utm_campaign=x&ref=fb"
    assert sources_tool.strip_tracking_params(with_id) == "https://www.economy-news.net/content.php?id=64038"

    # Generic bare index / pagination pages blocked
    for generic in (
        "https://moc.gov.iq/news?page=3&lang=en",
        "https://example.com/",
        "https://example.com/en/",
        "https://example.com/ar/news",
        "https://example.com/index.html",
        "https://example.com/tag/iraq",
    ):
        assert sources_tool.is_generic_index_url(generic) is True, f"Expected generic index: {generic}"

    # Deep article / reference URLs allowed
    for deep in (
        "https://ina.iq/ar/local/278440-.html",
        "https://www.economy-news.net/content.php?id=64038",
        "https://stripe.com/global",
        "https://swiftpayiq.com/en/gateways/",
    ):
        assert sources_tool.is_generic_index_url(deep) is False, f"Unexpected generic index: {deep}"

    # Live export-youtube check: 0 tracking params, 0 generic bare index pages
    proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "plan" / "sources_tool.py"), "export-youtube"],
        capture_output=True,
        text=True,
        check=False,
        timeout=30,
    )
    assert proc.returncode == 0, proc.stderr
    for line in proc.stdout.splitlines():
        if not line.strip():
            continue
        urls = sources_tool.URL_RE.findall(line)
        assert len(urls) == 1
        u = urls[0]
        assert not sources_tool.has_tracking_params(u), f"Tracking param leaked: {u}"
        assert not sources_tool.is_generic_index_url(u), f"Generic index page leaked: {u}"
