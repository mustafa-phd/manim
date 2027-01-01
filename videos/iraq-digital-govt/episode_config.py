"""Episode-specific configuration and localization metadata for `iraq-digital-govt`.

Canonical titles, language codes, script filenames, and chapter labels are loaded
dynamically from `episode.json` in this directory. Bilingual narration segments and
SDH cues live in `script_segments.json` (single canonical source of truth).
"""
from __future__ import annotations

import json
from pathlib import Path
import re

_EPISODE_DIR = Path(__file__).resolve().parent
_EPISODE_META: dict[str, object] = json.loads(
    (_EPISODE_DIR / "episode.json").read_text(encoding="utf-8")
)

EPISODE_SLUG: str = str(_EPISODE_META["slug"])
EPISODE_ID: str = str(_EPISODE_META["episode_id"])
CHANNEL_NAME: str = str(_EPISODE_META["channel_name"])
CHANNEL_HANDLE: str = str(_EPISODE_META["channel_handle"])
SOURCE_LANGUAGE: str = str(_EPISODE_META["source_language"])
TARGET_LANGUAGE: str = str(_EPISODE_META["target_language"])
CANONICAL_SCRIPT_FILENAME: str = str(_EPISODE_META["script_filename"])
DEFAULT_OUTPUT_STEM: str = str(_EPISODE_META["output_stem"])
SCRIPT_SEGMENTS_FILENAME: str = "script_segments.json"

LOCKED_CANONICAL_PRIMARY_TITLE_AR: str = (
    "وزارة الاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية"
)
CANONICAL_PRIMARY_TITLE_AR: str = str(_EPISODE_META["title_ar"])
if CANONICAL_PRIMARY_TITLE_AR != LOCKED_CANONICAL_PRIMARY_TITLE_AR:
    raise ValueError(
        f"Canonical Arabic title in episode.json was altered: {CANONICAL_PRIMARY_TITLE_AR!r} "
        f"(must remain {LOCKED_CANONICAL_PRIMARY_TITLE_AR!r})"
    )
LOCALIZED_TITLE_EN: str = str(_EPISODE_META["title_en"])
LOCALIZED_SOURCES_EN: str = (
    "Primary Institutional Sources\n"
    "- World Bank — GovTech Maturity Index (GTMI 2025): https://www.worldbank.org/en/programs/govtech/gtmi\n"
    "- Ministry of Digital Economy (Official Site): https://modeg.gov.iq/ar/articles/31982b09-a7d1-493c-960b-6aa1a7731abb\n"
    "- Iraqi News Agency (INA) — Minister Statements & Al-Thabat Forum: https://ina.iq/ar/economie/278346-.html\n"
    "- Baidar Center — Ur Portal for E-Government Services: https://www.baidarcenter.org/en/wp-content/uploads/2025/06/124.pdf\n"
    "- Al-Sabaah Official Newspaper — Currency Outside Banks: https://alsabaah.iq/uploads/public_files/2026-11/6526.pdf\n"
    "- Central Bank of Iraq (CBI) — Official Exchange Rates 2026: https://cbi.iq/static/uploads/up/file-179845377962146.xlsx\n"
    "- Al-Bayan Center — Non-Oil Revenues 2023–2025: https://www.bayancenter.org/wp-content/uploads/2026/08/%D8%AA%D8%AD%D8%AF%D9%8A-%D8%A7%D9%84%D8%AA%D9%86%D9%88%D9%8A%D8%B9-%D8%A7%D9%84%D9%85%D8%A7%D9%84%D9%8A-%D9%81%D9%8A-%D8%A7%D9%84%D8%B9%D8%B1%D8%A7%D9%82-%D9%82%D8%B1%D8%A7%D8%A1%D8%A9-%D9%81%D9%8A-%D9%88%D8%A7%D9%82%D8%B9-%D9%88%D9%85%D8%B3%D8%AA%D9%82%D8%A8%D9%84-%D8%A7%D9%84%D8%A5%D9%8A%D8%B1%D8%A7%D8%AF%D8%A7%D8%AA-%D8%BA%D9%8A%D8%B1-%D8%A7%D9%84%D9%86%D9%81%D8%B7%D9%8A%D8%A9-2023-2025.pdf\n"
    "- Deloitte — Iraq Tax Highlights 2026: https://www.deloitte.com/content/dam/assets-shared/docs/services/tax/2026/dttl-tax-iraqhighlights-2026.pdf\n"
    "- Ministry of Justice — Official Gazette No. 4847 (10 Nov 2025): https://moj.gov.iq/upload/pdf/461362d071946ab0_4847.pdf\n"
    "- Stripe — Supported Countries (Stripe Global): https://stripe.com/global\n"
    "- Pay with Qi & Qi Wallet (SuperQi) — Unified Terms & Fee Schedule: https://www.qi.iq/arabic/terms-conditions\n"
    "- Full Source Index (25 verified sources): All detailed links and institutional documents are published in this description and the pinned comment.\n"
    "- Visual Licensing: All images and icons used in this episode are commercially licensed or open-licensed under their original source terms."
)
LOCALIZED_HASHTAGS_EN: str = "#Iraq #DigitalEconomy #DigitalTransformation #AlfarqadiAliraqi"
LOCALIZED_DESCRIPTION_EN = (
    "Iraq's Digital Economy Ministry: will Iraq Pass end paperwork or add delivery app taxes?\n"
    "We test the $5.6B e-commerce math ($84M–$168M tax), 94% cash reality, jurisdiction clashes, and legal mandate.\n\n"
    "Your paperwork and your wallet are today's practical test. Iraq's Minister of Digital "
    "Economy promised the digital economy could become Iraq's second-largest "
    "revenue source after oil, announcing preparations for an 'Iraq Pass' app, a push toward "
    "'zero cash,' and a national cloud inside Iraq. Yet the ministry still has no published "
    "parliamentary law defining its mandate and no disclosed budget. In this episode, we test "
    "the ministry with official figures and documents across three checks: the math (how much "
    "can e-commerce profit taxes realistically raise versus Iraq's 2025 actual budget and "
    "customs?), the law on the ground (the Scientific Research Authority transfer crisis and "
    "jurisdiction overlap), and a real end-to-end mobile transaction without paper — plus an "
    "evergreen follow-up testing Ur Portal and Iraq Pass step by step.\n\n"
    f"{LOCALIZED_SOURCES_EN}\n\n"
    f"{LOCALIZED_HASHTAGS_EN}"
)

CHAPTER_TITLES_AR: tuple[str, ...] = tuple(
    str(ch["title_ar"]).strip()
    for ch in (_EPISODE_META.get("chapters") or ())  # type: ignore[union-attr]
    if isinstance(ch, dict)
)
CHAPTER_TITLES_EN: tuple[str, ...] = tuple(
    str(ch["title_en"]).strip()
    for ch in (_EPISODE_META.get("chapters") or ())  # type: ignore[union-attr]
    if isinstance(ch, dict)
)

BILINGUAL_ENTITY_ANCHORS: tuple[tuple[str, str, str], ...] = (
    ("Iraq Pass", "عراق باس", "Iraq Pass"),
    ("Ur Portal", "بوابة أور", "Ur Portal"),
    ("94% cash", "أربعة وتسعين بالمية", "94%"),
    ("Google", "كوكل", "Google"),
    ("5.6B", "خمسة مليارات وستمية مليون", "5.6"),
    ("84M", "أربعة وثمانين مليون", "$84"),
    ("88% oil", "ثمانية وثمانين بالمية", "88%"),
    ("Decision 590", "خمسمية وتسعين", "590"),
    ("Article 19", "المادة تسعطعش", "Article 19"),
    ("Jadriya", "بالجادرية", "Jadriya"),
    ("Reg 4/2025", "نظام التجارة الإلكترونية رقم أربعة", "Regulation 4"),
    ("GTMI 46.42", "ستة وأربعين وأربعة أعشار", "46.42"),
    ("Jordan", "الأردن", "Jordan"),
)

BANNED_CAPTION_CLAIM_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("261/Federal/2026", re.compile(r"261\s*/\s*(?:Federal|اتحادية)\s*/\s*2026", re.IGNORECASE)),
    ("133-page feasibility", re.compile(r"133[\s-]*page", re.IGNORECASE)),
    ("603 digital services", re.compile(r"\b603\b")),
    ("duplicate 'new new' typo", re.compile(r"\bnew\s+new\b", re.IGNORECASE)),
    ("forbidden Google Arabic spelling", re.compile("\u063a\u0648\u063a\u0644")),
)

WAVE9_REQUIRED_AR_PHRASES: tuple[str, ...] = (
    "الحوسبة السحابية",
    "كوكل كلاود",
    "وبالفيديو الجاي نفتح ملف بوابة أور وعراق باس",
    "شنو اللي يخلص وشنو اللي يرجّعك للورق",
)

FIXED_FUTURE_PROMISE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("كانون الثاني 2027", re.compile(r"كانون\s+الثاني\s+2027")),
    ("نص/منتصف كانون الثاني", re.compile(r"(?:نص|منتصف)\s+كانون\s+الثاني")),
    ("Jan 2027", re.compile(r"\bJan(?:uary)?\.?\s+2027\b", re.IGNORECASE)),
    ("mid-January", re.compile(r"\bmid[-\s]?Jan(?:uary)?\b", re.IGNORECASE)),
)

CANONICAL_AR_SCRIPT_REPLACEMENTS: tuple[tuple[str, str], ...] = (
    ("أربعة وتسعين بالمية", "94%"),
    ("خمسة مليارات وستمية مليون", "5.6 مليار"),
    (
        "الناتج أربعة وثمانين مليون دولار. وبهامش عشرين بالمية، مية وثمانية وستين مليون.",
        "الناتج 84–168 مليون دولار (84 بهامش 10% و168 بهامش 20%).",
    ),
    ("ثمانمية وأربعين مليون", "840 مليون"),
    ("أربعة وثمانين مليون", "84 مليون"),
    ("مية وخمسين مليون", "150 مليون"),
    ("ثمانية وثمانين بالمية", "88%"),
    ("ستة وأربعين وأربعة أعشار", "46.42%"),
)

PORTRAIT_REGISTRY: dict[str, str] = {
    # Mohammed Sahib al-Darraji (Minister of Digital Economy)
    "darraji": "محمد صاحب الدراجي.png",
    "darraji.png": "محمد صاحب الدراجي.png",
    "mohammed_al_darraji": "محمد صاحب الدراجي.png",
    "mohammed_sahib_al_darraji": "محمد صاحب الدراجي.png",
    "محمد الدراجي": "محمد صاحب الدراجي.png",
    "محمد صاحب الدراجي": "محمد صاحب الدراجي.png",
    "محمد صاحب الدراجي.png": "محمد صاحب الدراجي.png",
    # Ali al-Zaidi (Prime Minister)
    "zaidi": "علي الزيدي.png",
    "zaidi.png": "علي الزيدي.png",
    "ali_al_zaidi": "علي الزيدي.png",
    "علي الزيدي": "علي الزيدي.png",
    "علي الزيدي.png": "علي الزيدي.png",
    # Mohammed Shia' al-Sudani (Former Prime Minister)
    "sudani": "محمد شياع السوداني.png",
    "sudani.png": "محمد شياع السوداني.png",
    "mohammed_shia_al_sudani": "محمد شياع السوداني.png",
    "السوداني": "محمد شياع السوداني.png",
    "محمد شياع السوداني": "محمد شياع السوداني.png",
    "محمد شياع السوداني.png": "محمد شياع السوداني.png",
    # Hayam al-Yasiri (MP / Former Minister of Communications)
    "yasiri": "هيام الياسري.png",
    "yasiri.png": "هيام الياسري.png",
    "hayam_al_yasiri": "هيام الياسري.png",
    "هيام الياسري": "هيام الياسري.png",
    "هيام الياسري.png": "هيام الياسري.png",
    # Haider al-Abadi (Former Prime Minister)
    "abadi": "حيدر العبادي.png",
    "abadi.png": "حيدر العبادي.png",
    "haider_al_abadi": "حيدر العبادي.png",
    "العبادي": "حيدر العبادي.png",
    "حيدر العبادي": "حيدر العبادي.png",
    "حيدر العبادي.png": "حيدر العبادي.png",
    # Mustafa Sanad (Minister of Communications)
    "sanad": "مصطفى سند.png",
    "sanad.png": "مصطفى سند.png",
    "mustafa_sanad": "مصطفى سند.png",
    "مصطفى سند": "مصطفى سند.png",
    "مصطفى سند.png": "مصطفى سند.png",
    # Mudher Mohammed Salih (Financial Advisor to the Prime Minister)
    "salih": "مظهر محمد صالح.png",
    "salih.png": "مظهر محمد صالح.png",
    "mudher_salih": "مظهر محمد صالح.png",
    "mudher_mohammed_salih": "مظهر محمد صالح.png",
    "مظهر صالح": "مظهر محمد صالح.png",
    "مظهر محمد صالح": "مظهر محمد صالح.png",
    "مظهر محمد صالح.png": "مظهر محمد صالح.png",
    # Yousef al-Kilabi (MP / Deputy Chair of Transport & Communications Committee)
    "kilabi": "يوسف الكلابي.png",
    "kilabi.png": "يوسف الكلابي.png",
    "yousef_al_kilabi": "يوسف الكلابي.png",
    "يوسف الكلابي": "يوسف الكلابي.png",
    "يوسف الكلابي.png": "يوسف الكلابي.png",
    # Mustafa al-Moussawi (Official Spokesperson, Ministry of Digital Economy)
    "moussawi": "مصطفى الموسوي.png",
    "moussawi.png": "مصطفى الموسوي.png",
    "mustafa_al_moussawi": "مصطفى الموسوي.png",
    "مصطفى الموسوي": "مصطفى الموسوي.png",
    "مصطفى الموسوي.png": "مصطفى الموسوي.png",
    # Riyadh al-Tamimi (Member of Parliament)
    "tamimi": "رياض التميمي.png",
    "tamimi.png": "رياض التميمي.png",
    "riyadh_al_tamimi": "رياض التميمي.png",
    "رياض التميمي": "رياض التميمي.png",
    "رياض التميمي.png": "رياض التميمي.png",
    # Nabil al-Marsoumi (Iraqi Economist)
    "marsoumi": "نبيل المرسومي.png",
    "marsoumi.png": "نبيل المرسومي.png",
    "nabil_al_marsoumi": "نبيل المرسومي.png",
    "نبيل المرسومي": "نبيل المرسومي.png",
    "نبيل المرسومي.png": "نبيل المرسومي.png",
    # Ahmed Kazem / Ahmad Kadhim (Digital Transformation Expert)
    "kazem": "أحمد كاظم.png",
    "kazem.png": "أحمد كاظم.png",
    "kadhim": "أحمد كاظم.png",
    "kadhim.png": "أحمد كاظم.png",
    "ahmed_kazem": "أحمد كاظم.png",
    "ahmad_kazem": "أحمد كاظم.png",
    "ahmed_kadhim": "أحمد كاظم.png",
    "ahmad_kadhim": "أحمد كاظم.png",
    "أحمد كاظم": "أحمد كاظم.png",
    "أحمد كاظم.png": "أحمد كاظم.png",
    "احمد كاظم": "أحمد كاظم.png",
    "احمد كاظم.png": "أحمد كاظم.png",
}

EPISODE_CONFIG: dict[str, object] = {
    "episode_slug": EPISODE_SLUG,
    "episode_id": EPISODE_ID,
    "channel": CHANNEL_NAME,
    "handle": CHANNEL_HANDLE,
    "source_language": SOURCE_LANGUAGE,
    "target_language": TARGET_LANGUAGE,
    "canonical_script_filename": CANONICAL_SCRIPT_FILENAME,
    "script_segments_filename": SCRIPT_SEGMENTS_FILENAME,
    "default_output_stem": DEFAULT_OUTPUT_STEM,
    "primary_title_ar": CANONICAL_PRIMARY_TITLE_AR,
    "localized_title_en": LOCALIZED_TITLE_EN,
    "localized_description_en": LOCALIZED_DESCRIPTION_EN,
    "localized_sources_en": LOCALIZED_SOURCES_EN,
    "localized_hashtags_en": LOCALIZED_HASHTAGS_EN,
    "chapter_titles_ar": CHAPTER_TITLES_AR,
    "chapter_titles_en": CHAPTER_TITLES_EN,
    "bilingual_entity_anchors": BILINGUAL_ENTITY_ANCHORS,
    "banned_caption_claim_patterns": BANNED_CAPTION_CLAIM_PATTERNS,
    "wave9_required_ar_phrases": WAVE9_REQUIRED_AR_PHRASES,
    "fixed_future_promise_patterns": FIXED_FUTURE_PROMISE_PATTERNS,
    "canonical_ar_script_replacements": CANONICAL_AR_SCRIPT_REPLACEMENTS,
    "portrait_registry": PORTRAIT_REGISTRY,
}

__all__ = [
    "BANNED_CAPTION_CLAIM_PATTERNS",
    "BILINGUAL_ENTITY_ANCHORS",
    "CANONICAL_AR_SCRIPT_REPLACEMENTS",
    "CANONICAL_PRIMARY_TITLE_AR",
    "CANONICAL_SCRIPT_FILENAME",
    "CHANNEL_HANDLE",
    "CHANNEL_NAME",
    "CHAPTER_TITLES_AR",
    "CHAPTER_TITLES_EN",
    "DEFAULT_OUTPUT_STEM",
    "EPISODE_CONFIG",
    "EPISODE_ID",
    "EPISODE_SLUG",
    "FIXED_FUTURE_PROMISE_PATTERNS",
    "LOCALIZED_DESCRIPTION_EN",
    "LOCALIZED_HASHTAGS_EN",
    "LOCALIZED_SOURCES_EN",
    "LOCALIZED_TITLE_EN",
    "LOCKED_CANONICAL_PRIMARY_TITLE_AR",
    "PORTRAIT_REGISTRY",
    "SCRIPT_SEGMENTS_FILENAME",
    "SOURCE_LANGUAGE",
    "TARGET_LANGUAGE",
    "WAVE9_REQUIRED_AR_PHRASES",
]
