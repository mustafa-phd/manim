"""Consolidated Domain Suite 4: Captions, SEO, Retention Hooks, Localization & Episode Delivery.

Consolidates unique, valid behavioral assertions from:
- Wave 8B & 8C (AR/EN captions WCAG/Netflix limits, sources QA leak detectors, metadata SEO, thumbnail spec)
- Wave 8I (كوكل terminology, concise monotonic chapters, customs revenue sync)
- Wave 9D (opening 60s title entity & search phrases, 60-70% rehook, 30-40% subscribe CTA, ChapterDriver)
- Wave 10C (bilingual anchor drift, keyed translation, banned claim scanner, SRT chapter resolver, delivery QC)
- Wave 11C (captions DP wrap, EN chapter titles & SFX cues, terminology helper, dead helper removal)
- Wave 15D (verify_master_export 8K60/1080p60/legacy 4K60, publishing kit, tracking params, WCAG SFX cues)
- Wave 18B (all 4 delivered captions >=0.083s gaps & <=17.0 CPS, YouTube description <=5000 chars, evergreen script, sources.json, upcoming catalog)
- Wave 20 (episode-scoped delivery layout under videos/iraq-digital-govt/, zero root dist/)
"""
from __future__ import annotations

import ast
import importlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from urllib.parse import parse_qs, urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
TEMPLATE_ROOT = REPO_ROOT / "template"
TEMPLATE_SCRIPTS = TEMPLATE_ROOT / "scripts"
if str(TEMPLATE_SCRIPTS) not in sys.path:
    sys.path.append(str(TEMPLATE_SCRIPTS))

from pipeline import audio_master, build_video, episode, qc_local, thumbnail_gen  # noqa: E402
from pipeline import localization_and_publish as lap  # noqa: E402
from plan import sources_tool  # noqa: E402

EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
PLAN_DIR = REPO_ROOT / "plan"
CAPTIONS_DIR = EPISODE_DIR / "captions"
AR_SRT = CAPTIONS_DIR / "captions.ar.srt"
AR_VTT = CAPTIONS_DIR / "captions.ar.vtt"
EN_SRT = CAPTIONS_DIR / "captions.en.srt"
EN_VTT = CAPTIONS_DIR / "captions.en.vtt"
METADATA_SEO = EPISODE_DIR / "metadata_seo.md"
ENGAGEMENT_KIT = EPISODE_DIR / "engagement_kit.md"
LOCALIZATION_MANIFEST = EPISODE_DIR / "localization_manifest.json"
SCRIPT_PATH = EPISODE_DIR / "script-round36.txt"
SCRIPT_V1_MD = EPISODE_DIR / "script_ar_iq_v1.md"
SOURCES_JSON = PLAN_DIR / "sources.json"
UPCOMING_MD = PLAN_DIR / "فيديوهات-لاحقا.md"

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
CANONICAL_GOOGLE_AR = "كوكل"

CHAPTER_SPECS = [
    ("anim01_opening", "Chapter01", "ch01"),
    ("anim02_promises", "Chapter02", "ch02"),
    ("anim03_cloud", "Chapter03", "ch03"),
    ("anim04_money", "Chapter04", "ch04"),
    ("anim05_budget", "Chapter05", "ch05"),
    ("anim06_origin", "Chapter06", "ch06"),
    ("anim07_boycott", "Chapter07", "ch07"),
    ("anim08_structure", "Chapter08", "ch08"),
    ("anim09_science", "Chapter09", "ch09"),
    ("anim10_obstacles", "Chapter10", "ch10"),
    ("anim11_data", "Chapter11", "ch11"),
    ("anim12_supporters", "Chapter12", "ch12"),
    ("anim13_gtmi", "Chapter13", "ch13"),
    ("anim14_tests", "Chapter14", "ch14"),
]

PREMATURE_EXIT_SIGNALS = (
    "خلاصة", "الخلاصة", "بالأخير", "بالنهاية", "في النهاية", "في الختام",
    "ختاماً", "ختاما", "وختاماً", "وختاما", "شكراً للمشاهدة", "شكرا للمشاهدة",
    "إلى اللقاء", "مع السلامة",
)

EXPECTED_RETENTION_BINDINGS = [
    ("anim01_opening", "Chapter01", "s01.loop", "منو يدفع", "ch01.rehook_opening_loop", "opening_hook"),
    ("anim02_promises", "Chapter02", "rehook.ch02_zero_cash", "بس السؤال الأهم بعده جاي", "ch02.rehook_zero_cash", "rehook_2m30_3m00"),
    ("anim04_money", "Chapter04", "rehook.ch04_math_twist", "وهنا تنفتح المفاجأة اللي تغيّر كل الحساب", "ch04.rehook_math_twist", "rehook_5m30_6m00"),
    ("anim05_budget", "Chapter05", "cta.midroll_subscribe", "فاشتركوا من هسه حتى توصلكم المقارنة", "ch05.cta_midroll_subscribe", "earned_cta"),
    ("anim06_origin", "Chapter06", "rehook.ch06_budget_stakes", "بس قبل لا نحكم على ولادة الوزارة", "ch06.rehook_budget_stakes", "trough_turn_1"),
    ("anim07_boycott", "Chapter07", "rehook.ch07_pocket_tax", "والسؤال اللي يهم جيبك أكثر من عدد الأقسام", "ch07.rehook_pocket_tax", "trough_turn_2"),
    ("anim08_structure", "Chapter08", "rehook.ch08_turning_point", "وهنا نوصل لأكبر نقطة تحوّل بالقصة كلها", "ch08.rehook_turning_point", "trough_turn_3"),
    ("anim09_science", "Chapter09", "rehook.ch09_practical_wall", "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي", "ch09.rehook_practical_wall", "rehook_60_70"),
    ("anim10_obstacles", "Chapter10", "rehook.ch10_peak_payoff", "النتيجة الفاصلة باختبار الحساب والقانون سوا واضحة هسه", "ch10.rehook_peak_payoff", "peak_payoff_60_70"),
]


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _fake_ffprobe_payload(
    *,
    width: int,
    height: int,
    codec_name: str,
    fps: str = "60/1",
    color_primaries: str = "bt709",
    color_transfer: str = "bt709",
    color_space: str = "bt709",
    sample_rate: str = "48000",
    audio_codec: str = "aac",
) -> dict:
    return {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": codec_name,
                "width": width,
                "height": height,
                "r_frame_rate": fps,
                "color_primaries": color_primaries,
                "color_transfer": color_transfer,
                "color_space": color_space,
            },
            {
                "codec_type": "audio",
                "codec_name": audio_codec,
                "sample_rate": sample_rate,
            },
        ]
    }


def _mock_probe_runner(payload: dict):
    def _runner(cmd, **kwargs):
        return SimpleNamespace(returncode=0, stdout=json.dumps(payload), stderr="")

    return _runner


# ---------------------------------------------------------------------------
# 1. Delivered Bilingual Captions (SRT/VTT, Gaps, CPS, Keyed Translation, SFX)
# ---------------------------------------------------------------------------

def test_all_four_delivered_captions_pass_gap_cps_and_timing_parity():
    cap = _load_module("_suite4_captions", TEMPLATE_SCRIPTS / "captions.py")

    for path in (AR_SRT, AR_VTT):
        assert path.is_file()
        cues, problems = cap.validate_file(
            path, max_cpl=42, max_cps=17.0, gap=0.083, require_rtl_marks=True, check_line_end=True
        )
        assert len(cues) == 403
        assert problems == [], f"{path.name}: {problems[:10]}"
        for idx in range(len(cues) - 1):
            assert cues[idx + 1]["start"] - cues[idx]["end"] >= 0.083 - 1e-6

    for path in (EN_SRT, EN_VTT):
        assert path.is_file()
        cues, problems = cap.validate_file(
            path, max_cpl=42, max_cps=17.0, gap=0.083, require_rtl_marks=False, check_line_end=False
        )
        assert len(cues) == 403
        assert problems == [], f"{path.name}: {problems[:10]}"
        for idx in range(len(cues) - 1):
            assert cues[idx + 1]["start"] - cues[idx]["end"] >= 0.083 - 1e-6

    ar_cues = cap.parse_subtitles(AR_SRT.read_text(encoding="utf-8"))
    en_cues = cap.parse_subtitles(EN_SRT.read_text(encoding="utf-8"))
    assert len(ar_cues) == len(en_cues) == 403
    for ac, ec in zip(ar_cues, en_cues):
        assert abs(ac["start"] - ec["start"]) < 1e-6
        assert abs(ac["end"] - ec["end"]) < 1e-6

    en_flat = re.sub(r"\s+", " ", EN_SRT.read_text(encoding="utf-8"))
    for token in ("$5.6", "$84M–$168M", "94%"):
        assert token in en_flat
    assert "$840M" in en_flat or "$840 million" in en_flat
    assert "November 4, 2026" not in en_flat


def test_long_form_bilingual_anchor_drift_and_wcag_sfx_cues():
    ar_raw = AR_SRT.read_text(encoding="utf-8")
    en_raw = EN_SRT.read_text(encoding="utf-8")
    ar_cues = lap.parse_srt(ar_raw)
    en_cues = lap.parse_srt(en_raw)

    assert len(ar_cues) == len(en_cues) == 403
    assert lap.validate_en_captions(en_cues, max_cpl=42, max_cps=20.0, max_lines=2) == []

    drift_report = lap.check_bilingual_anchor_drift(ar_cues, en_cues, max_drift_s=5.0)
    assert drift_report["ok"] is True
    assert drift_report["matched_count"] == len(lap.BILINGUAL_ENTITY_ANCHORS) == 13
    assert drift_report["max_drift_s"] == 0.0

    assert lap.check_wave9_ar_phrases(ar_raw) == []
    assert lap.scan_banned_caption_claims(ar_raw, "captions.ar.srt") == []
    assert lap.scan_banned_caption_claims(en_raw, "captions.en.srt") == []

    assert len(re.findall(r"\[[^\]]+\]", ar_raw)) >= 5
    assert len(re.findall(r"\[SFX:[^\]]+\]", en_raw)) >= 5


def test_keyed_translation_immune_to_reordering_sfx_cues_and_fails_fast():
    ar_cues = lap.parse_srt(AR_SRT.read_text(encoding="utf-8"))
    reordered = [
        lap.SubtitleCue(index=1, start_srt="00:00:00,000", end_srt="00:00:04,500", text=ar_cues[10].text),
        lap.SubtitleCue(index=2, start_srt="00:00:04,500", end_srt="00:00:09,000", text=ar_cues[0].text),
    ]
    translated = lap.translate_cues_to_english(reordered)
    assert len(translated) == 2
    assert "Nov 4" in translated[0].text
    assert "Your paperwork" in translated[1].text

    sfx_ar_cues = [
        lap.SubtitleCue(index=1, start_srt="00:00:00,000", end_srt="00:00:02,000", text="[موسيقى تمهيدية]"),
        lap.SubtitleCue(index=2, start_srt="00:00:02,100", end_srt="00:00:04,500", text="[صوت تنبيه]"),
        lap.SubtitleCue(index=3, start_srt="00:00:04,600", end_srt="00:00:06,600", text="[SFX: Data whoosh]"),
    ]
    sfx_en = lap.translate_cues_to_english(sfx_ar_cues)
    assert [c.text for c in sfx_en] == ["[SFX: Intro music]", "[SFX: Alert chime]", "[SFX: Data whoosh]"]
    assert lap.validate_en_captions(sfx_en) == []

    bogus = [lap.SubtitleCue(index=1, start_srt="00:00:00,000", end_srt="00:00:03,000", text="نص تجريبي غير موجود إطلاقاً")]
    with pytest.raises(ValueError, match="Unmatched Arabic cue"):
        lap.translate_cues_to_english(bogus)


def test_banned_caption_claim_scanner_and_terminology_helper():
    for sample in (
        "Federal Supreme Court Decision 261/Federal/2026 ruled...",
        "A 133-page feasibility study was cited.",
        "Ur Portal has 603 digital services.",
        "Iraq's new new Digital Economy Ministry",
        f"شركة {FORBIDDEN_GOOGLE_AR} العالمية",
    ):
        assert lap.scan_banned_caption_claims(sample)

    with pytest.raises(ValueError, match=CANONICAL_GOOGLE_AR):
        lap.enforce_approved_arabic_terminology(f"شركة {FORBIDDEN_GOOGLE_AR} كلاود")


def test_captions_dp_wrap_and_dead_helpers_removed():
    from pipeline import captions as cap_mod
    tpl_ar = _load_module("_suite4_tpl_ar", TEMPLATE_ROOT / "arabic_text.py")

    words = [
        "وزارة", "الاقتصاد", "الرقمي", "في", "العراق",
        "تعمل", "على", "توحيد", "الخدمات", "الإلكترونية.",
        "والاختبار", "الحقيقي", "يبدأ", "من", "الموبايل.",
    ]
    ranges, cue_lines = cap_mod._dp_wrap(words, target_cues=3, max_cpl=28)
    assert len(ranges) == 3 and len(cue_lines) == 3
    assert ranges[0][0] == 0 and ranges[-1][1] == len(words)
    for lines in cue_lines:
        assert 1 <= len(lines) <= 2
        for ln in lines:
            assert cap_mod.visible_len(ln) <= 28
            assert ln.split()[-1] not in cap_mod.NO_LINE_END

    assert not hasattr(tpl_ar, "_nest_ba_dot")
    assert hasattr(tpl_ar, "_nest_marks") and hasattr(tpl_ar, "prepare_arabic_text")
    assert not hasattr(cap_mod, "_split_word_group")
    lp_tree = ast.parse((REPO_ROOT / "pipeline" / "localization_and_publish.py").read_text(encoding="utf-8"))
    lp_funcs = {n.name for n in lp_tree.body if isinstance(n, ast.FunctionDef)}
    assert "_split_two_lines_en" not in lp_funcs
    assert "_parse_srt_seconds" not in lp_funcs


# ---------------------------------------------------------------------------
# 2. SEO Metadata, Chapters, Sources, Publishing Kit & Upcoming Catalog
# ---------------------------------------------------------------------------

def test_metadata_seo_youtube_description_chapters_and_no_leaked_tokens():
    text = METADATA_SEO.read_text(encoding="utf-8")
    m_sec3 = re.search(r"(## 3\. .*?)\n---\n\n## 4\.", text, flags=re.S)
    assert m_sec3 is not None
    sec3 = m_sec3.group(1).strip()

    assert len(sec3) <= 4900
    assert "2.4–2.6 تريليون" in sec3
    assert "1.8 مليار دولار" in sec3
    assert "2.5–2.6 تريليون" not in text
    for kw in ("عراق باس", "بوابة أور", "صفر نقد", "السحابة الوطنية", "ضرائب التطبيقات", "التجارة الإلكترونية"):
        assert kw in sec3

    chapters = re.findall(r"(?m)^-\s+`(\d{2}:\d{2})`\s+(.+)$", sec3)
    assert len(chapters) == 14
    assert chapters[0] == ("00:00", "المقدمة")
    for _ts, title in chapters:
        assert 1 <= len(title.split()) <= 4

    assert sources_tool.CANONICAL_CHAPTERS[8][0] == "18:02"
    assert sources_tool.CANONICAL_CHAPTERS[13][0] == "27:07"
    assert len(lap.CHAPTER_TITLES_EN) == 14
    assert lap.CHAPTER_TITLES_EN[0] == "Intro" and lap.CHAPTER_TITLES_EN[-1] == "Outro"
    for ch in lap.CHAPTER_TITLES_EN:
        assert len(ch.split()) <= 4 and len(ch) <= 30

    urls = re.findall(r"https://[^\s`>)]+", sec3)
    assert len(set(urls)) >= 24
    for u in urls:
        assert "'" not in u

    for leaked in (
        "thumbnail_gen.py", "manim_3d", "dist/thumbnails/manifest.json",
        "has_channel_logo", "ThreeDScene", "institutional_plaque_3d",
        "variant_a", "variant_b", "variant_c",
    ):
        assert leaked not in text


def test_srt_chapter_resolver_evergreen_sync_and_publishing_kit(tmp_path: Path):
    resolved = sources_tool.resolve_chapters_from_srt(AR_SRT)
    assert len(resolved) == 14 and resolved[0][0] == "00:00"
    secs = [sources_tool.parse_timestamp_mmss(ts) for ts, _ in resolved]
    assert secs == sorted(secs) and len(set(secs)) == 14

    broken_srt = tmp_path / "broken.srt"
    broken_srt.write_text("1\n00:00:00,000 --> 00:00:03,000\nسطر عشوائي واحد\n", encoding="utf-8")
    with pytest.raises(ValueError, match="anchor pattern"):
        sources_tool.resolve_chapters_from_srt(broken_srt)

    for phrase in ("متابعة كانون الثاني 2027", "our Jan 2027 follow-up", "January 2027 release"):
        assert sources_tool.find_unproduced_date_promises(phrase)

    meta_text = METADATA_SEO.read_text(encoding="utf-8")
    kit_text = ENGAGEMENT_KIT.read_text(encoding="utf-8")
    cadence = json.loads((EPISODE_DIR / "analytics_cadence.json").read_text(encoding="utf-8"))
    manifest = json.loads(LOCALIZATION_MANIFEST.read_text(encoding="utf-8"))

    for fname in ("metadata_seo.md", "engagement_kit.md", "localization_manifest.json"):
        txt = (EPISODE_DIR / fname).read_text(encoding="utf-8")
        assert sources_tool.find_unproduced_date_promises(txt) == []
        assert FORBIDDEN_GOOGLE_AR not in txt

    assert sources_tool.CANONICAL_EPISODE_METADATA["title_ar"] in kit_text
    assert "أكثر من 600 خدمة" not in kit_text
    assert "1,048" in kit_text and "591" in kit_text and "457" in kit_text
    assert "8K60 H.264" in meta_text and "1080p60" in meta_text and "1080p60" in kit_text
    assert cadence["facebook_1080p60_publish_checklist"]["export_profile"] == "facebook-1080p60"

    forbidden_shorts_re = re.compile(r"\b(?:shorts|reels|9:16|1080x1920|1080×1920|vertical\s+video)\b", re.IGNORECASE)
    for content in (meta_text, kit_text, json.dumps(cadence, ensure_ascii=False)):
        assert not forbidden_shorts_re.search(content)

    assert [(c["timestamp"], c["title_ar"]) for c in manifest["chapters"]] == list(sources_tool.CANONICAL_CHAPTERS)
    stems = {s["stem_id"]: s for s in manifest["dubbing_me_stem_spec"]["stems"]}
    assert stems["me_stem_48khz"]["ducking_headroom_db"] <= -20.0
    sfx_lo, sfx_hi = stems["sfx_bus_48khz"]["gain_bounds_db"]
    assert sfx_lo <= sfx_hi <= -20.0


def test_sources_json_zero_tracking_params_evergreen_script_and_upcoming_catalog():
    tracking_keys = set(sources_tool.TRACKING_QUERY_KEYS)
    url_re = re.compile(r"https?://[^\s\)\]>\"']+")
    for path in (METADATA_SEO, ENGAGEMENT_KIT, SOURCES_JSON, PLAN_DIR / "مصادر.md"):
        text = path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in text
        for raw_url in url_re.findall(text):
            parsed = urlparse(raw_url.rstrip(".,;:"))
            qkeys = {k.lower() for k in parse_qs(parsed.query, keep_blank_values=True)}
            assert not [k for k in qkeys if k in tracking_keys or k.startswith("utm_")]

    raw = SOURCES_JSON.read_text(encoding="utf-8")
    data = json.loads(raw)
    assert '"video/' not in raw
    assert "videos/iraq-digital-govt/verification-round36.md" in raw
    assert "digital-2027-iraq" not in raw
    for src in data["sources"]:
        for u in [src.get("primary_url")] + [c.get("url") for c in src.get("citations", [])]:
            if isinstance(u, str):
                assert "'" not in u
                assert not re.search(r"[?&]page=\d+", u)

    proc = subprocess.run(
        [sys.executable, str(PLAN_DIR / "sources_tool.py"), "export-youtube"],
        cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30, check=False,
    )
    assert proc.returncode == 0, proc.stderr
    assert len([ln for ln in proc.stdout.splitlines() if ln.strip()]) >= 80

    v1_text = SCRIPT_V1_MD.read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in v1_text and CANONICAL_GOOGLE_AR in v1_text
    closing = v1_text.split("فشلون نحكم؟", 1)[1]
    assert "2027" not in closing
    assert "الاختبارات الثلاثة" in closing and "بحلقة المتابعة" in closing

    up_text = UPCOMING_MD.read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in up_text
    for forbidden in ("9:16", "1080×1920", "شورت:", "شورت ", "شورتس", "-short/"):
        assert forbidden not in up_text
    for h in ("### 1.", "### 2.", "### 3.", "### 4.", "### 5.", "### 6."):
        assert h in up_text


# ---------------------------------------------------------------------------
# 3. Export Pre-Upload Gate (YouTube 8K60 / Facebook 1080p60 / Legacy 4K60)
# ---------------------------------------------------------------------------

def test_verify_master_export_profiles_and_rejections(tmp_path, monkeypatch):
    yt = tmp_path / "iraq_digital_economy_youtube_8k60.mp4"
    yt.write_bytes(b"fake")
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(_fake_ffprobe_payload(width=7680, height=4320, codec_name="h264")))
    res_yt = lap.verify_master_export(yt, profile="auto")
    assert res_yt["passed"] is True and res_yt["profile"] == "youtube-8k60"
    assert lap.verify_vp9_4k60(yt)["passed"] is True

    fb = tmp_path / "iraq_digital_economy_facebook_1080p60.mp4"
    fb.write_bytes(b"fake")
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(_fake_ffprobe_payload(width=1920, height=1080, codec_name="h264")))
    res_fb = lap.verify_master_export(fb, profile="auto")
    assert res_fb["passed"] is True and res_fb["profile"] == "facebook-1080p60"

    vp9 = tmp_path / "legacy_4k60.webm"
    vp9.write_bytes(b"fake")
    monkeypatch.setattr(lap.subprocess, "run", _mock_probe_runner(_fake_ffprobe_payload(width=3840, height=2160, codec_name="vp9", audio_codec="opus")))
    assert lap.verify_vp9_4k60(vp9)["passed"] is True

    bad = tmp_path / "bad.mp4"
    bad.write_bytes(b"fake")
    monkeypatch.setattr(
        lap.subprocess, "run",
        _mock_probe_runner(_fake_ffprobe_payload(
            width=1280, height=720, codec_name="mpeg4", fps="30/1",
            color_primaries="bt601", color_transfer="bt601", color_space="bt601", sample_rate="44100",
        )),
    )
    res_bad = lap.verify_master_export(bad, profile="youtube-8k60")
    assert res_bad["passed"] is False
    joined = " | ".join(res_bad["errors"])
    for tok in ("7680x4320", "h264", "60", "bt709", "48000 Hz"):
        assert tok in joined


# ---------------------------------------------------------------------------
# 4. Retention Hooks, Script Windows, Cues & ChapterDriver Inheritance
# ---------------------------------------------------------------------------

def test_opening_60s_and_60_to_70_rehook_and_midroll_subscribe_windows():
    text = SCRIPT_PATH.read_text(encoding="utf-8")
    words = text.split()
    total = len(words)
    opening_120w = " ".join(words[:120])

    for phrase in ("عراق باس", "الحوسبة السحابية", "كوكل كلاود"):
        assert phrase in opening_120w
    assert FORBIDDEN_GOOGLE_AR not in text

    rehook_phrase = "أكو مفاجأة أكبر تنتظركم بالتطبيق العملي:"
    pos = text.find(rehook_phrase)
    assert pos != -1
    rehook_pct = (len(text[:pos].split()) / total) * 100.0
    assert 60.0 <= rehook_pct <= 70.0

    first_90 = " ".join(words[: int(total * 0.90)])
    assert [sig for sig in PREMATURE_EXIT_SIGNALS if sig in first_90] == []

    sub_matches = [(i, (i / total) * 100.0) for i, w in enumerate(words) if "اشترك" in w]
    assert len(sub_matches) == 1 and 30.0 <= sub_matches[0][1] <= 40.0


@pytest.mark.parametrize("mod_name,cls_name,cue_key,anchor_phrase,sfx_label,beat_kind", EXPECTED_RETENTION_BINDINGS)
def test_retention_rehooks_and_subscribe_cta_wired_in_word_cues_and_sfx(
    mod_name: str, cls_name: str, cue_key: str, anchor_phrase: str, sfx_label: str, beat_kind: str,
):
    pytest.importorskip("manim")
    assert anchor_phrase in SCRIPT_PATH.read_text(encoding="utf-8")
    mod = importlib.import_module(f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    cue_map = {k: (w, float(t)) for k, w, t in mod.WORD_CUES}
    assert cue_key in cue_map and cue_map[cue_key][0] == anchor_phrase
    assert (cue_key, sfx_label, beat_kind) in cls.RETENTION_BEATS

    scene = cls()
    scene.init_cues(build_dir=REPO_ROOT)
    scene.cue_chapter_sfx()
    matching = [ev for ev in scene._sfx_events if ev.get("label") == sfx_label]
    assert len(matching) == 1
    assert matching[0]["t"] == pytest.approx(scene.cue_times[cue_key], abs=1e-4)


@pytest.mark.parametrize("mod_name,cls_name,ch_id", CHAPTER_SPECS)
def test_all_14_drivers_inherit_chapter_driver_with_zero_boilerplate(mod_name: str, cls_name: str, ch_id: str):
    pytest.importorskip("manim")
    from chapters import anim_base
    from components.sync import SyncedChapterScene

    mod = importlib.import_module(f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    assert issubclass(cls, anim_base.ChapterDriver) and issubclass(cls, SyncedChapterScene)
    assert cls.chapter_id == ch_id and cls.build_dir == anim_base.REPO_ROOT

    path = EPISODE_DIR / "chapters" / f"{mod_name}.py"
    src = path.read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in src
    for bp in ("Path(__file__)", "BUILD =", "animate_mode =", "build_dir ="):
        assert bp not in src


# ---------------------------------------------------------------------------
# 5. Wave 20 Episode-Scoped Delivery Layout (No Root dist/)
# ---------------------------------------------------------------------------

def test_episode_delivery_layout_no_root_dist_and_zero_stale_refs(tmp_path: Path):
    assert not (REPO_ROOT / "dist").exists()
    assert not (REPO_ROOT / "template" / "dist").exists()

    for rel in (
        "captions/captions.ar.srt", "captions/captions.ar.vtt",
        "captions/captions.en.srt", "captions/captions.en.vtt",
        "metadata_seo.md", "engagement_kit.md", "analytics_cadence.json",
        "localization_manifest.json", "thumbnails/manifest.json",
        "thumbnails/youtube_4k.png", "thumbnails/youtube_upload.jpg",
        "thumbnails/facebook_1080p.png",
    ):
        p = EPISODE_DIR / rel
        assert p.is_file() and p.stat().st_size > 0

    # Wave 23 layout guards: no root cover* files, no root captions.*, no duplicate images/ dir
    assert list(EPISODE_DIR.glob("cover*")) == []
    assert list(EPISODE_DIR.glob("captions.*.srt")) == []
    assert list(EPISODE_DIR.glob("captions.*.vtt")) == []
    assert not (EPISODE_DIR / "images").exists()

    assert episode.resolve_episode_dist_dir(repo_root=REPO_ROOT) == EPISODE_DIR
    assert audio_master.resolve_episode_dist_dir(repo_root=REPO_ROOT) == EPISODE_DIR
    assert build_video.DIST_DIR == EPISODE_DIR
    assert audio_master.DIST_DIR == EPISODE_DIR
    assert lap.DIST_DIR == EPISODE_DIR
    assert thumbnail_gen.DEFAULT_OUTPUT_DIR == EPISODE_DIR / "thumbnails"

    custom = episode.resolve_episode_dist_dir("my-new-episode", repo_root=tmp_path)
    assert custom == tmp_path / "videos" / "my-new-episode"

    stale_pattern = re.compile(r'(^|["\'\s`(])dist/')
    for rel in ("thumbnails/manifest.json", "localization_manifest.json", "analytics_cadence.json", "metadata_seo.md", "engagement_kit.md"):
        assert not stale_pattern.search((EPISODE_DIR / rel).read_text(encoding="utf-8"))

    for shared_dir in ("pipeline", "components", "plan", "assets", "template"):
        assert (REPO_ROOT / shared_dir).is_dir()
        assert not (EPISODE_DIR / shared_dir).exists()


def test_live_delivery_qc_passes_and_rejects_root_dist_embedded_text_or_stray_short(tmp_path: Path):
    live = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert live["ok"] is True, live["violations"]
    assert live["checks"]["no_root_dist_dir"]["ok"] is True
    assert live["checks"]["no_shorts_artifacts"]["ok"] is True

    tmp_ep = tmp_path / "videos" / "iraq-digital-govt"
    tmp_ep.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(EPISODE_DIR, tmp_ep, ignore=shutil.ignore_patterns("chapters", "clips", "__pycache__"))
    shutil.copytree(REPO_ROOT / "plan", tmp_path / "plan")

    (tmp_path / "dist").mkdir()
    tm_path = tmp_ep / "thumbnails" / "manifest.json"
    tm_data = json.loads(tm_path.read_text(encoding="utf-8"))
    tm_data["platform_covers"]["youtube-4k"]["hero_embedded_text"] = True
    tm_path.write_text(json.dumps(tm_data, ensure_ascii=False, indent=2), encoding="utf-8")
    (tmp_ep / "captions_short04.en.vtt").write_text("WEBVTT\n\n", encoding="utf-8")
    (tmp_ep / "cover.png").write_bytes(b"stray")
    (tmp_ep / "captions.ar.srt").write_text("1\n", encoding="utf-8")
    (tmp_ep / "images").mkdir()

    bad = qc_local.check_live_delivery_readiness(tmp_path)
    assert bad["ok"] is False
    assert bad["checks"]["no_root_dist_dir"]["ok"] is False
    assert bad["checks"]["thumbnails_manifest"]["ok"] is False
    assert bad["checks"]["no_shorts_artifacts"]["ok"] is False
    assert bad["checks"]["metadata_seo"]["ok"] is False
    assert bad["checks"]["shot_previews_hd"]["ok"] is False


# ---------------------------------------------------------------------------
# 6. Permanent No-Shorts Regression Guards (Main 16:9 Long-Form Video Only)
# ---------------------------------------------------------------------------

def test_no_shorts_paths_makefile_targets_cli_flags_or_helpers():
    for path in (
        EPISODE_DIR / "shorts",
        REPO_ROOT / "shorts",
        REPO_ROOT / "dist" / "shorts",
        REPO_ROOT / "template" / "src" / "short.py",
        REPO_ROOT / "template" / "scripts" / "short_captions.py",
        REPO_ROOT / "template" / "theme_vertical.py",
        REPO_ROOT / "template" / "references" / "vertical.md",
    ):
        assert not path.exists(), f"Forbidden Shorts path exists: {path}"
    assert list(EPISODE_DIR.glob("captions_short*")) == []

    for rel in ("Makefile", "template/Makefile"):
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for target in ("short:", "short-4k:", "short-all:", "short-captions:", "short-package:", "short-final:"):
            assert target not in text, f"Forbidden Shorts target {target!r} in {rel}"

    for flag in ("--short", "--short-4k", "--short-all", "--short-captions", "--short-scene"):
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "pipeline" / "build_video.py"), flag],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        assert proc.returncode != 0 and "unrecognized arguments" in proc.stderr

    assert "short" not in audio_master.LOUDNESS_TARGETS
    for removed in ("build_vertical_short_cmd", "render_vertical_short", "generate_short_captions"):
        assert not hasattr(audio_master, removed)
    for removed in ("render_native_short", "render_all_shorts", "export_all_shorts", "build_native_short_cmd"):
        assert not hasattr(build_video, removed)

    cadence = json.loads((EPISODE_DIR / "analytics_cadence.json").read_text(encoding="utf-8"))
    pub = cadence.get("publishing_cadence", {})
    assert "long_form" in pub and "vertical_shorts" not in pub and "shorts_to_long_funnel" not in cadence

    for fname in ("metadata_seo.md", "engagement_kit.md"):
        text = (EPISODE_DIR / fname).read_text(encoding="utf-8")
        assert "1080×1920" not in text and "1080x1920" not in text
        assert "TikTok" not in text and "Reels" not in text
        assert "captions_short" not in text and "short01_" not in text
        assert "\u063a\u0648\u063a\u0644" not in text

    for forbidden_root in ("image-source-domains.txt", "build_video.py", "qc_local.py", "scripts", "deliver", "icons", "brand"):
        assert not (REPO_ROOT / forbidden_root).exists(), f"Root cleanliness violated: {forbidden_root}"


def test_wave24b_webvtt_style_positioning_evergreen_and_token_index():
    from pipeline import captions as cap_mod

    # 1. Delivered WebVTT files include STYLE block with dark backdrop and line:85% positioning
    for vtt_path in (AR_VTT, EN_VTT):
        raw = vtt_path.read_text(encoding="utf-8")
        assert "STYLE\n::cue {" in raw, f"{vtt_path.name} missing WebVTT STYLE block"
        assert "rgba(10, 14, 24, 0.85)" in raw
        assert "line:85%" in raw
        assert cap_mod.is_non_speech_cue("[موسيقى تمهيدية]") is True
        assert cap_mod.is_non_speech_cue("[SFX: Intro music]") is True
        assert cap_mod.is_non_speech_cue("نص عادي") is False

    # 2. Evergreen closing in script-round36.txt and delivered captions has zero stale 2027/Feb/Jan follow-up dates
    script_closing = (EPISODE_DIR / "script-round36.txt").read_text(encoding="utf-8").split("فشلون نحكم؟", 1)[1]
    assert "ألفين وسبعة وعشرين" not in script_closing
    assert "2027" not in script_closing
    assert "أواخر شباط" not in script_closing

    ar_closing = AR_SRT.read_text(encoding="utf-8").split("00:27:07,071", 1)[1]
    en_closing = EN_SRT.read_text(encoding="utf-8").split("00:27:07,071", 1)[1]
    assert "ألفين وسبعة وعشرين" not in ar_closing
    assert "نص كانون الثاني" not in ar_closing
    assert "أواخر شباط" not in ar_closing
    assert "2027" not in en_closing
    assert "late Feb" not in en_closing

    # 3. Cached inverted token index in _lookup_en_by_cue_key resolves exact/fuzzy matches and misses cleanly
    cue_map = lap.get_canonical_en_cue_map()
    assert lap._lookup_en_by_cue_key("نص عشوائي غير موجود نهائياً في القاموس", cue_map) is None
    matched = lap._lookup_en_by_cue_key("معاملتك وفلوسك، الاثنين على المحك. وزارة الاقتصاد الرقمي والحوكمة الجديدة،", cue_map)
    assert matched is not None and "wallet" in matched.lower()

