"""Wave 18B regression tests:
1. All 4 delivered caption tracks (dist/captions.{ar,en}.{srt,vtt}):
   - >= 0.083s (2+ frames) inter-cue gaps, 0 overlaps, 0 validate_file() violations.
   - English captions <= 17.0 CPS and <= 42 CPL with exact 1:1 timing parity to Arabic.
2. dist/metadata_seo.md & dist/engagement_kit.md:
   - YouTube description block <= 4,900 chars (strictly <= 5,000 YouTube hard limit).
   - Preserves >= 24 verified full deep HTTPS URLs (no raw apostrophes), canonical customs range
     (2.4–2.6T IQD / 1.8B USD), high-intent Iraqi Arabic keywords, and 14 concise 1–4 word chapters.
   - engagement_kit.md aligned with actual MoDEG Indigo Identity cover & primary title.
   - Owner terminology rule: كوكل everywhere, zero forbidden spelling.
3. dist/localization_manifest.json:
   - WCAG 2.2 SC 1.4.7 audio headroom <= -20.0 dB for M&E ducking and SFX gain ceiling.
4. videos/iraq-digital-govt/script_ar_iq_v1.md:
   - Zero future-dated 2027 closing promises; evergreen institutional closing & كوكل terminology.
5. plan/sources.json & plan/فيديوهات-لاحقا.md:
   - Zero stale video/ root paths, unindexed 2027 URLs, raw apostrophes, pagination params, or
     generic boilerplate summaries in plan/sources.json.
   - Zero vertical Shorts (9:16) plans in plan/فيديوهات-لاحقا.md while preserving all 6 future episode ideas.
"""
from __future__ import annotations

import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
DIST_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
PLAN_DIR = REPO_ROOT / "plan"
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"

AR_SRT = DIST_DIR / "captions.ar.srt"
AR_VTT = DIST_DIR / "captions.ar.vtt"
EN_SRT = DIST_DIR / "captions.en.srt"
EN_VTT = DIST_DIR / "captions.en.vtt"
METADATA_SEO = DIST_DIR / "metadata_seo.md"
ENGAGEMENT_KIT = DIST_DIR / "engagement_kit.md"
LOCALIZATION_MANIFEST = DIST_DIR / "localization_manifest.json"
SCRIPT_V1_MD = EPISODE_DIR / "script_ar_iq_v1.md"
SOURCES_JSON = PLAN_DIR / "sources.json"
UPCOMING_MD = PLAN_DIR / "فيديوهات-لاحقا.md"

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
CANONICAL_GOOGLE_AR = "كوكل"


def _load_captions_module():
    cap_path = REPO_ROOT / "template" / "scripts" / "captions.py"
    spec = importlib.util.spec_from_file_location("_wave18b_captions", cap_path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ---------------------------------------------------------------------------
# 1. Delivered Captions: >= 0.083s Gaps & EN <= 17.0 CPS
# ---------------------------------------------------------------------------


def test_all_four_delivered_captions_pass_gap_and_cps_limits():
    cap = _load_captions_module()

    for path in (AR_SRT, AR_VTT):
        assert path.is_file(), f"Missing {path}"
        cues, problems = cap.validate_file(
            path,
            max_cpl=42,
            max_cps=17.0,
            gap=0.083,
            require_rtl_marks=True,
            check_line_end=True,
        )
        assert len(cues) == 403
        assert problems == [], f"{path.name} failed validation: {problems[:10]}"
        for idx in range(len(cues) - 1):
            gap = cues[idx + 1]["start"] - cues[idx]["end"]
            assert gap >= 0.083 - 1e-6, f"{path.name} cue {idx + 1}->{idx + 2} gap {gap:.3f}s < 0.083s"

    for path in (EN_SRT, EN_VTT):
        assert path.is_file(), f"Missing {path}"
        cues, problems = cap.validate_file(
            path,
            max_cpl=42,
            max_cps=17.0,
            gap=0.083,
            require_rtl_marks=False,
            check_line_end=False,
        )
        assert len(cues) == 403
        assert problems == [], f"{path.name} failed validation: {problems[:10]}"
        for idx in range(len(cues) - 1):
            gap = cues[idx + 1]["start"] - cues[idx]["end"]
            assert gap >= 0.083 - 1e-6, f"{path.name} cue {idx + 1}->{idx + 2} gap {gap:.3f}s < 0.083s"

    # Exact 1:1 timing parity between AR and EN SRT tracks
    ar_cues = cap.parse_subtitles(AR_SRT.read_text(encoding="utf-8"))
    en_cues = cap.parse_subtitles(EN_SRT.read_text(encoding="utf-8"))
    assert len(ar_cues) == len(en_cues) == 403
    for i, (ac, ec) in enumerate(zip(ar_cues, en_cues), 1):
        assert abs(ac["start"] - ec["start"]) < 1e-6, f"Cue {i} start mismatch"
        assert abs(ac["end"] - ec["end"]) < 1e-6, f"Cue {i} end mismatch"

    # Canonical figures preserved in EN captions
    en_flat = re.sub(r"\s+", " ", EN_SRT.read_text(encoding="utf-8"))
    for token in ("$5.6", "$84M–$168M", "94%"):
        assert token in en_flat, f"Missing canonical figure {token!r} in EN captions"
    assert "$840M" in en_flat or "$840 million" in en_flat


# ---------------------------------------------------------------------------
# 2. YouTube Description <= 5,000 Chars, Canonical Customs Range & Kit Alignment
# ---------------------------------------------------------------------------


def test_metadata_seo_youtube_description_under_limit_with_canonical_customs_and_keywords():
    text = METADATA_SEO.read_text(encoding="utf-8")
    m_sec3 = re.search(r"(## 3\. .*?)\n---\n\n## 4\.", text, flags=re.S)
    assert m_sec3 is not None, "Section 3 YouTube description block not found in dist/metadata_seo.md"
    sec3 = m_sec3.group(1).strip()

    assert len(sec3) <= 4900, f"YouTube description is {len(sec3)} chars (> 4,900 target / 5,000 hard limit)"
    assert len(sec3) <= 5000

    # Canonical customs revenue range & high-intent Iraqi Arabic keywords
    assert "2.4–2.6 تريليون" in sec3
    assert "1.8 مليار دولار" in sec3
    assert "2.5–2.6 تريليون" not in text
    for kw in ("عراق باس", "بوابة أور", "صفر نقد", "السحابة الوطنية", "ضرائب التطبيقات", "التجارة الإلكترونية"):
        assert kw in sec3, f"Missing high-intent Iraqi Arabic keyword {kw!r} in Section 3"

    # 14 concise 1-4 word chapters starting at 00:00
    chapters = re.findall(r"(?m)^-\s+`(\d{2}:\d{2})`\s+(.+)$", sec3)
    assert len(chapters) == 14
    assert chapters[0] == ("00:00", "المقدمة")
    for ts, title in chapters:
        assert 1 <= len(title.split()) <= 4, f"Chapter {ts} title not 1-4 words: {title!r}"

    # >= 24 verified full deep HTTPS URLs with zero raw apostrophes
    urls = re.findall(r"https://[^\s`>)]+", sec3)
    assert len(set(urls)) >= 24, f"Expected >= 24 unique deep URLs, got {len(set(urls))}"
    for u in urls:
        assert "'" not in u, f"Raw apostrophe in URL: {u}"


def test_engagement_kit_aligned_with_cover_and_title_and_zero_forbidden_google():
    kit = ENGAGEMENT_KIT.read_text(encoding="utf-8")
    assert "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية" in kit
    assert "نحو اقتصاد رقمي وحوكمة ذكية" in kit
    assert "سؤال الصورة المصغّرة" not in kit

    for path in (METADATA_SEO, ENGAGEMENT_KIT, AR_SRT, AR_VTT, SCRIPT_V1_MD, SOURCES_JSON, UPCOMING_MD):
        content = path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in content, f"Forbidden spelling found in {path.relative_to(REPO_ROOT)}"
    assert CANONICAL_GOOGLE_AR in METADATA_SEO.read_text(encoding="utf-8")
    assert CANONICAL_GOOGLE_AR in SCRIPT_V1_MD.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 1.4.7 Headroom (<= -20.0 dB) in dist/localization_manifest.json
# ---------------------------------------------------------------------------


def test_localization_manifest_wcag_sc_1_4_7_headroom():
    manifest = json.loads(LOCALIZATION_MANIFEST.read_text(encoding="utf-8"))
    stems = {s["stem_id"]: s for s in manifest["dubbing_me_stem_spec"]["stems"]}

    me_duck = stems["me_stem_48khz"]["ducking_headroom_db"]
    assert me_duck <= -20.0, f"M&E ducking headroom {me_duck} dB violates WCAG 2.2 SC 1.4.7 (<= -20.0 dB)"

    sfx_lo, sfx_hi = stems["sfx_bus_48khz"]["gain_bounds_db"]
    assert sfx_lo <= sfx_hi <= -20.0, (
        f"SFX gain bounds [{sfx_lo}, {sfx_hi}] dB violate WCAG 2.2 SC 1.4.7 (<= -20.0 dB)"
    )


# ---------------------------------------------------------------------------
# 4. Evergreen Script Closing in videos/iraq-digital-govt/script_ar_iq_v1.md
# ---------------------------------------------------------------------------


def test_script_ar_iq_v1_has_evergreen_closing_without_2027_promises():
    assert SCRIPT_V1_MD.is_file(), "Missing videos/iraq-digital-govt/script_ar_iq_v1.md"
    text = SCRIPT_V1_MD.read_text(encoding="utf-8")
    assert len(text) > 5000

    # Isolate closing section starting from "فشلون نحكم؟"
    marker = "فشلون نحكم؟"
    assert marker in text
    closing = text.split(marker, 1)[1]

    forbidden_2027_closing = (
        "كانون الثاني 2027",
        "نص كانون الثاني الجاي",
        "بنص كانون الثاني",
        "أواخر شباط ألفين وسبعة وعشرين",
        "تسعة وعشرين كانون الأول",
        "2027",
    )
    for phrase in forbidden_2027_closing:
        assert phrase not in closing, f"Future-dated 2027 closing promise found: {phrase!r}"

    assert "الاختبارات الثلاثة" in closing
    assert "بحلقة المتابعة" in closing


# ---------------------------------------------------------------------------
# 5. Editorial Catalogs: plan/sources.json & plan/فيديوهات-لاحقا.md
# ---------------------------------------------------------------------------


def test_sources_json_cleaned_of_stale_paths_broken_urls_apostrophes_pagination_and_boilerplate():
    raw = SOURCES_JSON.read_text(encoding="utf-8")
    data = json.loads(raw)

    assert '"video/' not in raw, "Stale deleted root path 'video/' still present in plan/sources.json"
    assert "videos/iraq-digital-govt/verification-round36.md" in raw
    assert "digital-2027-iraq" not in raw, "Unindexed digital-2027-iraq URL still present"
    assert "مصدر بحث معتمد من قائمة مصطفى (2026-11-10)" not in raw, "Generic boilerplate summary still present"

    for src in data["sources"]:
        urls = [src.get("primary_url")] + [c.get("url") for c in src.get("citations", [])]
        for u in urls:
            if not isinstance(u, str):
                continue
            assert "'" not in u, f"Raw apostrophe in plan/sources.json URL ({src['domain']}): {u}"
            assert not re.search(r"[?&]page=\d+", u), f"Ephemeral pagination param in URL ({src['domain']}): {u}"

    # Verify export-youtube runs cleanly
    proc = subprocess.run(
        [sys.executable, str(PLAN_DIR / "sources_tool.py"), "export-youtube"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert len([ln for ln in proc.stdout.splitlines() if ln.strip()]) >= 80


def test_upcoming_videos_catalog_preserved_with_zero_vertical_shorts_plans():
    assert UPCOMING_MD.is_file(), "plan/فيديوهات-لاحقا.md must never be deleted"
    text = UPCOMING_MD.read_text(encoding="utf-8")

    # Zero vertical Shorts (9:16) plans
    for forbidden in ("9:16", "1080×1920", "شورت:", "شورت ", "شورتس", "-short/"):
        assert forbidden not in text, f"Vertical Shorts plan artifact {forbidden!r} still in plan/فيديوهات-لاحقا.md"

    # All 6 future episode ideas preserved as 16:9 long-form episodes
    assert "16:9" in text
    for topic_heading in ("### 1.", "### 2.", "### 3.", "### 4.", "### 5.", "### 6."):
        assert topic_heading in text, f"Missing future episode section {topic_heading}"
    for preserved_idea in ("وزارة العلوم والتكنولوجيا", "عراق باس", "الدينار الرقمي", "ضرائب التطبيقات", "ثاني أكبر وزارة إيرادات"):
        assert preserved_idea in text, f"Future episode idea {preserved_idea!r} lost from plan/فيديوهات-لاحقا.md"
