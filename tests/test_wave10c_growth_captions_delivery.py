"""Wave 10C regression tests: Growth, Captions, Main-Video Delivery & Thumbnail/Metadata Sync."""

from __future__ import annotations

import json
import shutil
from pathlib import Path

import pytest

from pipeline import qc_local
from plan import sources_tool
from pipeline import localization_and_publish as loc

REPO_ROOT = Path(__file__).resolve().parent.parent
DELIVER_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"


# ---------------------------------------------------------------------------
# 1. Captions Readability & Bilingual Sync
# ---------------------------------------------------------------------------
def test_long_form_bilingual_captions_zero_drift_and_wcag_limits() -> None:
    ar_cues = loc.parse_srt((DELIVER_DIR / "captions.ar.srt").read_text(encoding="utf-8"))
    en_cues = loc.parse_srt((DELIVER_DIR / "captions.en.srt").read_text(encoding="utf-8"))

    assert len(ar_cues) == len(en_cues) == 403
    for ar, en in zip(ar_cues, en_cues):
        assert ar.start_srt == en.start_srt
        assert ar.end_srt == en.end_srt
        assert "[EN Cue" not in en.text

    en_errors = loc.validate_en_captions(en_cues, max_cpl=42, max_cps=20.0, max_lines=2)
    assert en_errors == [], f"EN caption readability errors: {en_errors[:5]}"

    drift_report = loc.check_bilingual_anchor_drift(ar_cues, en_cues, max_drift_s=5.0)
    assert drift_report["ok"] is True, f"Anchor drift failed: {drift_report}"
    assert drift_report["matched_count"] == len(loc.BILINGUAL_ENTITY_ANCHORS) == 13
    assert drift_report["max_drift_s"] == 0.0

    ar_raw = (DELIVER_DIR / "captions.ar.srt").read_text(encoding="utf-8")
    en_raw = (DELIVER_DIR / "captions.en.srt").read_text(encoding="utf-8")
    assert loc.check_wave9_ar_phrases(ar_raw) == []
    assert loc.scan_banned_caption_claims(ar_raw, "captions.ar.srt") == []
    assert loc.scan_banned_caption_claims(en_raw, "captions.en.srt") == []


def test_keyed_translation_immune_to_reordering_and_fails_fast_on_unmatched() -> None:
    ar_cues = loc.parse_srt((DELIVER_DIR / "captions.ar.srt").read_text(encoding="utf-8"))
    # Reverse a slice of cues: explicit Arabic-keyed lookup must still map each cue accurately
    reordered = [
        loc.SubtitleCue(index=1, start_srt="00:00:00,000", end_srt="00:00:04,500", text=ar_cues[10].text),
        loc.SubtitleCue(index=2, start_srt="00:00:04,500", end_srt="00:00:09,000", text=ar_cues[0].text),
    ]
    translated = loc.translate_cues_to_english(reordered)
    assert len(translated) == 2
    assert "Nov 4" in translated[0].text
    assert "Your paperwork" in translated[1].text

    # Negative test: unmatched Arabic cue must fail fast instead of emitting '[EN Cue ...]'
    bogus = [
        loc.SubtitleCue(
            index=1,
            start_srt="00:00:00,000",
            end_srt="00:00:03,000",
            text="نص تجريبي غير موجود إطلاقاً في الخريطة المعتمدة",
        )
    ]
    with pytest.raises(ValueError, match="Unmatched Arabic cue"):
        loc.translate_cues_to_english(bogus)


def test_banned_caption_claim_scanner_catches_retracted_claims_and_typos() -> None:
    for sample in (
        "Federal Supreme Court Decision 261/Federal/2026 ruled...",
        "A 133-page feasibility study was cited.",
        "Ur Portal has 603 digital services.",
        "Iraq's new new Digital Economy Ministry",
        "شركة غوغل العالمية",
    ):
        hits = loc.scan_banned_caption_claims(sample)
        assert hits, f"Expected banned claim hit for {sample!r}"


# ---------------------------------------------------------------------------
# 2. Metadata/Sources Synchronization
# ---------------------------------------------------------------------------
def test_srt_chapter_resolver_and_evergreen_metadata_sync(tmp_path: Path) -> None:
    resolved = sources_tool.resolve_chapters_from_srt(DELIVER_DIR / "captions.ar.srt")
    assert len(resolved) == 14
    assert resolved[0][0] == "00:00"
    secs = [sources_tool.parse_timestamp_mmss(ts) for ts, _ in resolved]
    assert secs == sorted(secs) and len(set(secs)) == 14

    # Negative test: missing anchor raises ValueError
    broken_srt = tmp_path / "broken.srt"
    broken_srt.write_text("1\n00:00:00,000 --> 00:00:03,000\nسطر عشوائي واحد\n", encoding="utf-8")
    with pytest.raises(ValueError, match="anchor pattern"):
        sources_tool.resolve_chapters_from_srt(broken_srt)

    # Zero unproduced fixed January 2027 promises across delivery files
    for fname in ("metadata_seo.md", "engagement_kit.md", "localization_manifest.json"):
        text = (DELIVER_DIR / fname).read_text(encoding="utf-8")
        assert sources_tool.find_unproduced_date_promises(text) == [], f"{fname} contains fixed Jan 2027 promise"
        assert "\u063a\u0648\u063a\u0644" not in text, f"{fname} contains forbidden Google spelling"

    # Negative test: unproduced date promise detector catches all 3 forms
    assert sources_tool.find_unproduced_date_promises("متابعة كانون الثاني 2027")
    assert sources_tool.find_unproduced_date_promises("our Jan 2027 follow-up")
    assert sources_tool.find_unproduced_date_promises("January 2027 release")

    # Canonical title, customs range, and Shuhra retention targets synced
    eng_text = (DELIVER_DIR / "engagement_kit.md").read_text(encoding="utf-8")
    assert sources_tool.CANONICAL_EPISODE_METADATA["title_ar"] in eng_text
    assert "2.4–2.6" in eng_text

    cadence = json.loads((DELIVER_DIR / "analytics_cadence.json").read_text(encoding="utf-8"))
    for window in ("48h", "7d"):
        metrics = cadence["analytics_iteration_schema"]["review_windows"][window]["metrics"]
        assert metrics["retention_0_30"]["floor_threshold"] == 60.0
        assert metrics["retention_0_30"]["target_threshold"] == 75.0
        assert metrics["retention_0_30"]["strong_threshold"] == 85.0
        assert metrics["apv"]["floor_threshold"] == 26.0
        assert metrics["apv"]["target_threshold"] == 45.0
        assert metrics["apv"]["strong_threshold"] == 55.0

    # All localized chapter titles are concise (<= 4 words, <= 30 chars) and match canonical chapters
    manifest = json.loads((DELIVER_DIR / "localization_manifest.json").read_text(encoding="utf-8"))
    assert [(c["timestamp"], c["title_ar"]) for c in manifest["chapters"]] == list(
        sources_tool.CANONICAL_CHAPTERS
    )
    for ch in manifest["chapters"]:
        assert len(ch["title_ar"].split()) <= sources_tool.MAX_CHAPTER_TITLE_WORDS
        assert len(ch["title_ar"]) <= sources_tool.MAX_CHAPTER_TITLE_CHARS
        assert len(ch["title_en"].split()) <= sources_tool.MAX_CHAPTER_TITLE_WORDS
        assert len(ch["title_en"]) <= sources_tool.MAX_CHAPTER_TITLE_CHARS


# ---------------------------------------------------------------------------
# 3. Thumbnail Variant B Polish, Ministry Emblem & Delivery QC Hardening
# ---------------------------------------------------------------------------
def test_thumbnails_manifest_emblem_and_zero_embedded_text() -> None:
    manifest = json.loads((DELIVER_DIR / "thumbnails" / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["hero_embedded_text"] is False
    assert manifest["ministry_emblem"] == "assets/emblems/modeg-icon.jpg"
    assert manifest["ministry_emblem_banner"] == "assets/emblems/modeg-bg.png"
    assert manifest["has_channel_logo"] is False
    assert (REPO_ROOT / "videos" / "iraq-digital-govt" / "cover.png").is_file()
    assert not (REPO_ROOT / "assets" / "emblems" / "iraq_ministry_of_communications.svg").exists()

    for vid in ("variant_a", "variant_b", "variant_c"):
        v = manifest["variants"][vid]
        assert v["hero_embedded_text"] is False
        assert v["ministry_emblem"] == "assets/emblems/modeg-icon.jpg"
        assert v["ministry_emblem_banner"] == "assets/emblems/modeg-bg.png"
        assert v["wcag_contrast"]["question_primary"] >= 4.5
        assert v["wcag_contrast"]["question_secondary"] >= 4.5


def test_runtime_mobject_embedded_text_inspector_catches_injected_text() -> None:
    from pipeline import thumbnail_gen as tg

    assert tg.HERO_RENDER_MODE == "modeg_indigo_identity"
    assert tg.EMBLEM_STYLE == "clean_white_square"
    for spec in tg.DEFAULT_AB_VARIANTS:
        spec.validate()
        assert tg.count_cover_words(spec.question_primary) <= tg.MAX_HEADLINE_WORDS_PER_LINE
        assert tg.count_cover_words(spec.question_secondary) <= tg.MAX_HEADLINE_WORDS_PER_LINE


def test_live_delivery_qc_passes_and_rejects_embedded_text_or_stray_short(tmp_path: Path) -> None:
    live = qc_local.check_live_delivery_readiness(REPO_ROOT)
    assert live["ok"] is True, f"Live QC failed: {live['violations']}"
    assert live["checks"]["no_shorts_artifacts"]["ok"] is True

    # Build isolated copy of videos/iraq-digital-govt/ + plan/ to test negative QC failure paths
    tmp_ep = tmp_path / "videos" / "iraq-digital-govt"
    tmp_ep.parent.mkdir(parents=True, exist_ok=True)
    shutil.copytree(DELIVER_DIR, tmp_ep, ignore=shutil.ignore_patterns("chapters", "images", "__pycache__"))
    shutil.copytree(REPO_ROOT / "plan", tmp_path / "plan")

    # 1. Mutate hero_embedded_text to True on variant_b -> must fail thumbnails_manifest
    tm_path = tmp_ep / "thumbnails" / "manifest.json"
    tm_data = json.loads(tm_path.read_text(encoding="utf-8"))
    tm_data["variants"]["variant_b"]["hero_embedded_text"] = True
    tm_path.write_text(json.dumps(tm_data, ensure_ascii=False, indent=2), encoding="utf-8")

    # 2. Drop a stray Short caption file -> must fail no_shorts_artifacts
    (tmp_ep / "captions_short04.en.vtt").write_text("WEBVTT\n\n", encoding="utf-8")

    bad = qc_local.check_live_delivery_readiness(tmp_path)
    assert bad["ok"] is False
    assert bad["checks"]["thumbnails_manifest"]["ok"] is False
    assert any("hero_embedded_text" in v for v in bad["checks"]["thumbnails_manifest"]["violations"])
    assert bad["checks"]["no_shorts_artifacts"]["ok"] is False
    assert any("captions_short04.en.vtt" in v for v in bad["checks"]["no_shorts_artifacts"]["violations"])
