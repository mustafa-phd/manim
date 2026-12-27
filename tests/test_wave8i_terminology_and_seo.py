"""Permanent Wave 8I regression tests: Owner Arabic terminology (كوكل) & LSfY-EIEWXY SEO/Short polish.

Enforces:
1. 100% owner Arabic terminology rule: zero occurrences of the forbidden spelling across
   all Arabic scripts, captions, metadata, sources, thumbnails, Shorts, and Chapters 01–07
   (excluding Wave 8H's exclusive files shots08..14, anim08..14, test_wave8h_chapters_08_14.py).
2. All 14 canonical chapter titles in `plan/sources_tool.py`, `dist/metadata_seo.md`, and
   `dist/localization_manifest.json` are concise (<= 60 chars) and strictly monotonic (00:00..28:03).
3. Zero leaked internal repo paths or internal style-guide notes in `dist/metadata_seo.md`.
4. Customs revenue figure in `dist/metadata_seo.md` matches the canonical script
   (`video/script-round36.txt`) and `episode_facts.py`.
5. Short 3 includes its comparative margin caveat, Short 4 Article 19 chapter link points to
   the exact canonical Chapter 7 (`ep01_iraq_digital_ministry#ch07_boycott`), and Short 5 GTMI
   figure matches canonical precision (`46.42`).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
PLAN_DIR = REPO_ROOT / "plan"
DELIVER_DIR = REPO_ROOT / "dist"

for _p in (REPO_ROOT, PLAN_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

from pipeline import episode_facts
import sources_tool as st
from shorts.scene import (
    SHORT03_BEATS,
    SHORT05_BEATS,
    SHORTS_CATALOG,
)

# Construct forbidden spelling via Unicode escapes so literal forbidden term never appears in source
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
CANONICAL_GOOGLE_AR = "كوكل"

# Wave 8H exclusive files excluded from Wave 8I scope
WAVE8H_EXCLUDED_NAMES: set[str] = {
    *{f"shots{i:02d}_{slug}.py" for i, slug in (
        (8, "structure"), (9, "science"), (10, "obstacles"), (11, "data"),
        (12, "supporters"), (13, "gtmi"), (14, "tests"),
    )},
    *{f"anim{i:02d}_{slug}.py" for i, slug in (
        (8, "structure"), (9, "science"), (10, "obstacles"), (11, "data"),
        (12, "supporters"), (13, "gtmi"), (14, "tests"),
    )},
    "test_wave8h_chapters_08_14.py",
}


def _iter_wave8i_text_files() -> list[Path]:
    """Return all in-scope text files across scripts, captions, metadata, sources, Shorts, and Ch01–07."""
    explicit_files = [
        REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "verification-round36.md",
        DELIVER_DIR / "captions.ar.srt",
        DELIVER_DIR / "captions.ar.vtt",
        DELIVER_DIR / "metadata_seo.md",
        DELIVER_DIR / "engagement_kit.md",
        DELIVER_DIR / "localization_manifest.json",
        DELIVER_DIR / "analytics_cadence.json",
        PLAN_DIR / "مصادر.md",
        PLAN_DIR / "sources.json",
        PLAN_DIR / "sources_tool.py",
        REPO_ROOT / "pipeline" / "thumbnail_gen.py",
        REPO_ROOT / "pipeline" / "episode_facts.py",
        REPO_ROOT / "pipeline" / "localization_and_publish.py",
    ]
    explicit_files.extend(sorted(DELIVER_DIR.glob("captions_short*.ar.*")))
    explicit_files.extend(sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts").glob("*.py")))
    for idx in range(1, 8):
        explicit_files.extend(sorted(REPO_ROOT.glob(f"shots{idx:02d}_*.py")))
        explicit_files.extend(sorted(REPO_ROOT.glob(f"anim{idx:02d}_*.py")))

    seen: set[Path] = set()
    result: list[Path] = []
    for path in explicit_files:
        if path.is_file() and path.name not in WAVE8H_EXCLUDED_NAMES and path not in seen:
            seen.add(path)
            result.append(path)
    return result


# ---------------------------------------------------------------------------
# 1. Owner Arabic Terminology Rule (100% enforcement of كوكل)
# ---------------------------------------------------------------------------


def test_zero_forbidden_google_spelling_across_all_wave8i_artifacts():
    offenders: list[str] = []
    for path in _iter_wave8i_text_files():
        text = path.read_text(encoding="utf-8")
        if FORBIDDEN_GOOGLE_AR in text:
            rel = path.relative_to(REPO_ROOT)
            offenders.append(f"{rel} ({text.count(FORBIDDEN_GOOGLE_AR)} hit(s))")
    assert offenders == [], f"Forbidden Arabic spelling found in: {offenders}"


def test_canonical_kokaal_present_in_script_captions_metadata_and_ch03():
    required_paths = [
        REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt",
        DELIVER_DIR / "captions.ar.srt",
        DELIVER_DIR / "captions.ar.vtt",
        DELIVER_DIR / "metadata_seo.md",
        PLAN_DIR / "مصادر.md",
        PLAN_DIR / "sources.json",
        PLAN_DIR / "sources_tool.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots03_cloud.py",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "anim03_cloud.py",
    ]
    for path in required_paths:
        text = path.read_text(encoding="utf-8")
        assert CANONICAL_GOOGLE_AR in text, f"Expected {CANONICAL_GOOGLE_AR!r} in {path.relative_to(REPO_ROOT)}"


# ---------------------------------------------------------------------------
# 2. Concise Chapters (<= 4 words, <= 30 chars), Exact Match & Zero Leaks
# ---------------------------------------------------------------------------


EXPECTED_CANONICAL_CHAPTERS: tuple[tuple[str, str], ...] = (
    ("00:00", "المقدمة"),
    ("01:58", "الأهداف"),
    ("03:36", "السحابة الوطنية"),
    ("04:28", "الحسابات"),
    ("07:05", "موازنة 2025"),
    ("09:37", "ولادة الوزارة"),
    ("11:50", "التصويت وموازنة 2027"),
    ("16:43", "هيكل الوزارة"),
    ("18:37", "أزمة هيئة البحث العلمي"),
    ("20:03", "اختبار المعاملة"),
    ("22:54", "صراع الصلاحيات"),
    ("24:09", "مؤيدي الوزارة"),
    ("25:28", "مؤشر GTMI 2025"),
    ("28:03", "الخاتمة"),
)


def test_canonical_chapters_concise_and_strictly_monotonic():
    assert st.CANONICAL_CHAPTERS == EXPECTED_CANONICAL_CHAPTERS
    assert len(st.CANONICAL_CHAPTERS) == 14
    assert st.CANONICAL_CHAPTERS[0][0] == "00:00"
    assert st.CANONICAL_CHAPTERS[-1][0] == "28:03"

    prev_sec = -1
    for idx, (ts, title) in enumerate(st.CANONICAL_CHAPTERS, start=1):
        sec = st.parse_timestamp_mmss(ts)
        assert sec > prev_sec, f"Chapter {idx} timestamp {ts} is not strictly monotonic"
        prev_sec = sec
        assert len(title.split()) <= st.MAX_CHAPTER_TITLE_WORDS, (
            f"Chapter {idx} title exceeds {st.MAX_CHAPTER_TITLE_WORDS} words: {title!r}"
        )
        assert len(title) <= st.MAX_CHAPTER_TITLE_CHARS, (
            f"Chapter {idx} title exceeds {st.MAX_CHAPTER_TITLE_CHARS} chars ({len(title)}): {title!r}"
        )

    # Verify metadata_seo.md and localization_manifest.json match 1:1
    meta_chapters = st.extract_chapters_from_metadata(
        (DELIVER_DIR / "metadata_seo.md").read_text(encoding="utf-8")
    )
    assert len(meta_chapters) == 14
    for (exp_ts, exp_title), ch in zip(EXPECTED_CANONICAL_CHAPTERS, meta_chapters):
        assert ch["timestamp"] == exp_ts
        assert ch["title_ar"] == exp_title
        assert len(ch["title_ar"].split()) <= st.MAX_CHAPTER_TITLE_WORDS
        assert len(ch["title_ar"]) <= st.MAX_CHAPTER_TITLE_CHARS

    manifest = json.loads((DELIVER_DIR / "localization_manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["chapters"]) == 14
    for (exp_ts, exp_title), ch in zip(EXPECTED_CANONICAL_CHAPTERS, manifest["chapters"]):
        assert ch["timestamp"] == exp_ts
        assert ch["title_ar"] == exp_title
        assert len(ch["title_ar"].split()) <= st.MAX_CHAPTER_TITLE_WORDS
        assert len(ch["title_ar"]) <= st.MAX_CHAPTER_TITLE_CHARS
        assert len(ch["title_en"].split()) <= st.MAX_CHAPTER_TITLE_WORDS
        assert len(ch["title_en"]) <= st.MAX_CHAPTER_TITLE_CHARS


def test_long_sentence_chapter_titles_rejected_by_qc_and_sources_tool(tmp_path: Path):
    import shutil
    from pipeline import qc_local

    # Copy real dist/ + plan/ into isolated tmp_path and inject a long sentence-style chapter title
    shutil.copytree(DELIVER_DIR, tmp_path / "dist")
    shutil.copytree(REPO_ROOT / "plan", tmp_path / "plan")

    meta_p = tmp_path / "dist" / "metadata_seo.md"
    mutated = meta_p.read_text(encoding="utf-8").replace(
        "- `00:00` المقدمة",
        "- `00:00` الافتتاح: وعد «الثانية بعد النفط» والاختبارات الثلاثة",
        1,
    )
    meta_p.write_text(mutated, encoding="utf-8")

    # 1. sources_tool.validate_chapter_sync must flag conciseness violation
    st_errors = st.validate_chapter_sync(meta_p, srt_path=tmp_path / "dist" / "captions.ar.srt")
    assert any("not concise" in e for e in st_errors), f"Expected conciseness error, got: {st_errors}"

    # 2. qc_local.check_live_delivery_readiness must flag conciseness violation
    qc_report = qc_local.check_live_delivery_readiness(tmp_path)
    assert qc_report["ok"] is False
    assert qc_report["checks"]["metadata_seo"]["ok"] is False
    assert any(
        "not concise" in v for v in qc_report["checks"]["metadata_seo"]["violations"]
    ), f"Expected concise chapter violation in qc_local: {qc_report['checks']['metadata_seo']['violations']}"


def test_metadata_seo_has_no_leaked_repo_paths_or_style_guide_notes():
    meta_text = (DELIVER_DIR / "metadata_seo.md").read_text(encoding="utf-8")
    forbidden_leaks = (
        "components/three_d.py",
        "assets/media_manifest.json",
        "assets/image-source-domains.txt",
        "image-source-domains.txt",
        "وفق دليل الشهرة",
    )
    for leak in forbidden_leaks:
        assert leak not in meta_text, f"Internal repo path or style-guide note leaked into metadata_seo.md: {leak!r}"


def test_customs_revenue_matches_canonical_script_and_episode_facts():
    script_text = (REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt").read_text(encoding="utf-8")
    meta_text = (DELIVER_DIR / "metadata_seo.md").read_text(encoding="utf-8")

    # Canonical script states 2.4-2.6T IQD (> $1.8B)
    assert "تريليونين وأربعمية مليار وتريليونين وستمية مليار" in script_text
    assert episode_facts.CUSTOMS_REVENUE_IQD_LOW_TRILLIONS == 2.4
    assert episode_facts.CUSTOMS_REVENUE_IQD_HIGH_TRILLIONS == 2.6
    assert episode_facts.CUSTOMS_REVENUE_USD_FLOOR_BILLIONS == 1.8

    assert episode_facts.CUSTOMS_REVENUE_IQD_RANGE_AR in meta_text
    assert episode_facts.CUSTOMS_REVENUE_USD_FLOOR_AR in meta_text
    assert "2.5–2.6 تريليون" not in meta_text


# ---------------------------------------------------------------------------
# 3. Shorts 3, 4, 5 Caveat, Chapter Link & GTMI Precision Polish
# ---------------------------------------------------------------------------


def test_short3_margin_caveat_short4_chapter_link_and_short5_gtmi_precision():
    # Short 3: comparative margin caveat present in beats and scene source
    payoff_beat = next(b for b in SHORT03_BEATS if b.beat_id == "PAYOFF_10_20S")
    assert "هامش" in payoff_beat.cue_text and "10%" in payoff_beat.cue_text
    assert "10%" in payoff_beat.purpose and "20%" in payoff_beat.purpose

    scene_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "shorts" / "scene.py").read_text(encoding="utf-8")
    assert "بهامش ربح 10%" in scene_src

    # Short 4: Article 19 links to canonical Chapter 7 (ch07_boycott), not ch05_budget
    short4 = SHORTS_CATALOG["short04_article_19"]
    assert short4.long_form_cta_target == "ep01_iraq_digital_ministry#ch07_boycott"
    assert st.CANONICAL_CHAPTERS[6] == ("11:50", "التصويت وموازنة 2027")  # Chapter 7 (0-indexed 6)

    cadence = json.loads((DELIVER_DIR / "analytics_cadence.json").read_text(encoding="utf-8"))
    sched4 = next(
        s for s in cadence["publishing_cadence"]["vertical_shorts"]["scheduled_shorts"]
        if s["slug"] == "short04_article_19"
    )
    assert sched4["long_form_cta_target"] == "ep01_iraq_digital_ministry#ch07_boycott"

    # Short 5: GTMI score matches canonical precision (46.42) from episode_facts
    canonical_gtmi_str = f"{episode_facts.GTMI_IRAQ_SCORE}"
    assert canonical_gtmi_str == "46.42"
    s5_escalate = next(b for b in SHORT05_BEATS if b.beat_id == "ESCALATE_5_10S")
    assert canonical_gtmi_str in s5_escalate.cue_text
    assert canonical_gtmi_str in s5_escalate.purpose
    assert "46.4 " not in scene_src and '"46.4"' not in scene_src
