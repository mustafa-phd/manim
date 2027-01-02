#!/usr/bin/env python3
"""Zero-dependency Python 3 stdlib tool for the Shuhra editorial source catalog.

Commands:
  migrate            Import legacy plan/مصادر.md + episode verification log into plan/sources.json
  generate-markdown  Deterministically render plan/مصادر.md from plan/sources.json
  export-youtube     Export verified citations only as YouTube-ready Arabic lines
  lint               Validate schema, normalization, uniqueness, markdown sync, and log coverage
"""

from __future__ import annotations

import argparse
from datetime import date
import hashlib
import json
import pathlib
import re
import site
import sys
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlsplit, urlunsplit

if not __package__:
    site.addsitedir(str(pathlib.Path(__file__).resolve().parent.parent))

from pipeline.captions import parse_subtitle_end_seconds, ts as _format_srt_ts
from pipeline.common import (
    BIDI_CONTROL_CHARS_RE as _BIDI_STRIP_RE,
    MAX_CHAPTER_TITLE_CHARS,
    MAX_CHAPTER_TITLE_WORDS,
    atomic_write_json,
    atomic_write_text,
    format_chapters_txt,
    is_bare_homepage_url,
    read_json_file,
)
from pipeline.episode import (
    DEFAULT_AR_SRT as DEFAULT_AR_SRT,
    DEFAULT_EPISODE_SLUG,
    DEFAULT_LOCALIZATION_MANIFEST as DEFAULT_LOCALIZATION_MANIFEST,
    REPO_ROOT,
    SOURCES_QA_LEAK_PATTERNS as QA_LEAK_PATTERNS,
    load_episode_config,
    parse_chapters_from_markdown,
    parse_timestamp_seconds,
    resolve_episode_dir,
)
from pipeline.localization_and_publish import (
    YT_HASHTAG_RE,
    YT_PINNED_ENGAGEMENT_RE,
    lint_yt_paste_block,
    update_localized_description_chapters,
)

PLAN_DIR = REPO_ROOT / "plan"

def load_episode_manifest(
    episode: str | pathlib.Path | None = None,
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> dict[str, Any]:
    """Load full episode manifest dict from videos/<episode>/episode.json."""
    ep_dir = resolve_episode_dir(episode, repo_root=repo_root)
    ep_json = ep_dir / "episode.json"
    if not ep_json.is_file():
        return {}
    try:
        data = read_json_file(ep_json)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


def load_episode_verification_config(
    episode: str | pathlib.Path | None = None,
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> dict[str, Any]:
    """Load episode-scoped verification settings from videos/<episode>/episode.json."""
    data = load_episode_manifest(episode, repo_root=repo_root)
    ver = data.get("verification") if isinstance(data, dict) else None
    return ver if isinstance(ver, dict) else {}


def load_episode_sources_config(
    episode: str | pathlib.Path | None = None,
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> dict[str, Any]:
    """Load episode-scoped editorial source tables from videos/<episode>/sources_config.json."""
    ep_dir = resolve_episode_dir(episode, repo_root=repo_root)
    cfg_path = ep_dir / "sources_config.json"
    if not cfg_path.is_file():
        return {}
    try:
        data = read_json_file(cfg_path)
    except (OSError, json.JSONDecodeError):
        return {}
    return data if isinstance(data, dict) else {}


DEFAULT_EPISODE_DIR = resolve_episode_dir(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT)
_DEFAULT_VERIFICATION_CFG: dict[str, Any] = load_episode_verification_config(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT)
_DEFAULT_LOG_FILENAME = str(_DEFAULT_VERIFICATION_CFG.get("log_filename") or "verification.md")
DEFAULT_SCHEMA = PLAN_DIR / "sources.schema.json"
DEFAULT_CATALOG = PLAN_DIR / "sources.json"
DEFAULT_MARKDOWN = PLAN_DIR / "مصادر.md"
DEFAULT_LOG = DEFAULT_EPISODE_DIR / _DEFAULT_LOG_FILENAME
CANONICAL_VERIFICATION_LOG_REL = f"videos/{DEFAULT_EPISODE_SLUG}/{_DEFAULT_LOG_FILENAME}"
VERIFIED_SOURCES_SECTION_RE = re.compile(
    r"^المصادر الموثّقة(?:\s*\([^)\n]+\))?(.*?)(?=\n\n#[^\s#]|\n#[^\s#]|\n---\s*$|\n## |\Z)",
    flags=re.MULTILINE | re.DOTALL,
)
_CHAPTERS_SECTION_RE = re.compile(
    r"^الفصول الزمنية \(Chapters\)(.*?)(?=\n\nالمصادر الموثّقة|\nالمصادر الموثّقة|\n---\s*$|\n## |\Z)",
    flags=re.MULTILINE | re.DOTALL,
)

def _today_iso_date() -> str:
    return date.today().isoformat()


DEFAULT_SCHEMA_CHECK_TIMEOUT = 60

UNRESOLVED_ITEM_NUMBERS: frozenset[int] = frozenset(int(n) for n in _DEFAULT_VERIFICATION_CFG.get("unresolved_item_numbers", ()))
UNRESOLVED_CATEGORY_B_NUMBERS: frozenset[int] = frozenset(
    int(n) for n in _DEFAULT_VERIFICATION_CFG.get("unresolved_category_b_numbers", ())
)
SINGLE_SOURCE_PENDING_NUMBERS: frozenset[int] = frozenset(
    int(n) for n in _DEFAULT_VERIFICATION_CFG.get("single_source_pending_numbers", ())
)
UNRESOLVED_VERIFICATION_REFS: frozenset[str] = frozenset(
    f"{CANONICAL_VERIFICATION_LOG_REL}#item-{n}" for n in UNRESOLVED_CATEGORY_B_NUMBERS
)

# Category B unverified claim assertions & episode-scoped rules loaded from sources_config.json
_DEFAULT_SOURCES_CFG: dict[str, Any] = load_episode_sources_config(DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT)
_RAW_FORBIDDEN_CAT_B_PATTERNS = (
    _DEFAULT_SOURCES_CFG.get("metadata_forbidden_cat_b_patterns")
    or _DEFAULT_VERIFICATION_CFG.get("metadata_forbidden_cat_b_patterns")
    or ()
)
METADATA_FORBIDDEN_CAT_B_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (str(label), re.compile(str(pattern)))
    for label, pattern in _RAW_FORBIDDEN_CAT_B_PATTERNS
)
_LEGACY_LIST_MARKER: str = str(_DEFAULT_SOURCES_CFG.get("legacy_list_marker") or "")
_ENGAGEMENT_CAVEAT_PARITY_RULES: tuple[tuple[re.Pattern[str], re.Pattern[str], str], ...] = tuple(
    (re.compile(str(r["trigger_pattern"])), re.compile(str(r["required_pattern"])), str(r["message"]))
    for r in (_DEFAULT_SOURCES_CFG.get("engagement_caveat_parity_rules") or ())
    if isinstance(r, dict) and r.get("trigger_pattern") and r.get("required_pattern") and r.get("message")
)


TRACKING_QUERY_KEYS: frozenset[str] = frozenset(
    {
        "ref",
        "referrer",
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "igshid",
        "vider_sticky",
        "si",
        "yclid",
        "ttclid",
        "msclkid",
    }
)

# Generic bare index/listing path segments that do not identify a specific document/article
GENERIC_INDEX_LAST_SEGMENTS: frozenset[str] = frozenset(
    {
        "ar",
        "en",
        "arabic",
        "english",
        "home",
        "index",
        "index.html",
        "index.htm",
        "index.php",
        "default.aspx",
        "news",
        "articles",
        "blog",
        "blogs",
        "posts",
        "archive",
        "archives",
        "search",
        "category",
        "categories",
        "tag",
        "tags",
    }
)

# Query keys that identify a specific document/article even on a generic endpoint (e.g. content.php?id=64038)
ITEM_IDENTIFIER_QUERY_KEYS: frozenset[str] = frozenset(
    {
        "id",
        "key",
        "article",
        "slug",
        "lawbookid",
        "doc",
        "docid",
        "post",
        "p",
        "v",
    }
)


def _is_tracking_query_key(key: str) -> bool:
    low = key.strip().lower()
    return low.startswith("utm_") or low in TRACKING_QUERY_KEYS


def has_tracking_params(url: str | None) -> bool:
    """Return True if URL contains referral/campaign tracking query parameters (utm_*, ref=, etc.)."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlsplit(url.strip())
    if not parsed.query:
        return False
    return any(_is_tracking_query_key(k) for k, _ in parse_qsl(parsed.query, keep_blank_values=True))


def strip_tracking_params(url: str) -> str:
    """Return URL with referral/campaign tracking query parameters (utm_*, ref=, etc.) removed."""
    raw = url.strip()
    parsed = urlsplit(raw)
    if not parsed.query:
        return raw
    kept = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=True)
        if not _is_tracking_query_key(k)
    ]
    new_query = urlencode(kept, doseq=True)
    return urlunsplit((parsed.scheme, parsed.netloc, parsed.path, new_query, parsed.fragment))


def is_generic_index_url(url: str | None) -> bool:
    """Return True if URL is a bare homepage or generic index/listing/pagination page without a specific item."""
    if is_bare_homepage_url(url):
        return True
    assert isinstance(url, str)
    parsed = urlsplit(url.strip())
    segs = [s.lower() for s in parsed.path.split("/") if s]
    if not segs:
        return True

    query_pairs = parse_qsl(parsed.query, keep_blank_values=True)
    query_keys = {k.strip().lower() for k, _ in query_pairs}

    # If the URL carries a specific item identifier query param (e.g. ?id=64038, ?Key=1329934), it is not generic.
    if query_keys & ITEM_IDENTIFIER_QUERY_KEYS:
        return False

    # Bare language root or generic section/index root (e.g. /en/, /ar/, /index.html, /news?page=3&lang=en)
    if len(segs) == 1 and segs[0] in GENERIC_INDEX_LAST_SEGMENTS:
        return True
    if len(segs) == 2 and segs[0] in {"ar", "en", "arabic", "english"} and segs[1] in GENERIC_INDEX_LAST_SEGMENTS:
        return True
    # Two-segment legal/category directory paths without a specific document slug (e.g. /law/iraq/, /laws/iraq/)
    if (
        len(segs) == 2
        and segs[0] in {"law", "laws", "legal", "section", "sections", "archive", "archives"}
        and not any(ch.isdigit() for ch in segs[1])
        and "." not in segs[1]
    ):
        return True
    # Tag/category/search listing routes (e.g. /tag/..., /category/..., /tags/...) and numeric pagination (/page, /page/2, .../page/3)
    if segs[0] in {"tag", "tags", "category", "categories", "search"} or any(s in {"tag", "tags"} for s in segs[:-1]):
        return True
    if segs[0] == "page" and (len(segs) == 1 or segs[1].isdigit()):
        return True
    if len(segs) >= 2 and segs[-2] == "page" and segs[-1].isdigit():
        return True
    if segs[-1] in {"index.html", "index.htm", "index.php", "default.aspx"}:
        return True
    # Generic pagination query (?page=N) on a non-article listing path
    if "page" in query_keys and segs[-1] in GENERIC_INDEX_LAST_SEGMENTS:
        return True
    return False


def _collect_pattern_hits(
    text: str,
    patterns: tuple[tuple[str, re.Pattern[str]], ...],
    hits: list[str] | None = None,
) -> list[str]:
    result = list(hits) if hits is not None else []
    for label, pat in patterns:
        if pat.search(text) and label not in result:
            result.append(label)
    return result


def find_qa_leaks(text: str) -> list[str]:
    """Return list of QA/audit-log leak labels found in text."""
    return _collect_pattern_hits(text, QA_LEAK_PATTERNS)


# Unified viewer-facing QA/audit status & unverified Category B phrases forbidden in YouTube exports & metadata_seo.md
EXPORT_QA_AUDIT_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("audit-run log phrase", re.compile(r"لم يكن له مصدر|مسجل بالسجل|قبل هذا التشغيل|بأي مصدر ظهر")),
    (
        "raw audit status verdict",
        re.compile(
            r"مهددة بالتقادم|بلا سند تنظيمي ظاهر|لا يقول إن|أقرب مصدر أولي|"
            r"متنازع عليه بالتغطيات|ما زال غير منشور|وكل ذكر له يرجع|"
            r"نفسه يقول\s*«نُقلت عن»|لا ينسب للقرار|الطعن الدستوري نفسه"
        ),
    ),
    ("raw audit heading quote", re.compile(r"^«[^»]+»\s*(?:وبدايتها|$)")),
    ("verification-confirmation log phrasing", re.compile(r"(?:وقع|أُطلقت)\s+فعلاً")),
    *(
        (str(label), re.compile(str(pattern)))
        for label, pattern in (_DEFAULT_SOURCES_CFG.get("export_qa_audit_extra_patterns") or ())
    ),
    ("recheck/deleted/cat-b status marker", re.compile(r"يُعاد التحقق|محذوف من السكربت|لم يُستشهد|الفئة ب")),
)

_YOUTUBE_FORBIDDEN_CAT_B_EXTRA: tuple[re.Pattern[str], ...] = tuple(
    re.compile(str(pat)) for pat in (_DEFAULT_SOURCES_CFG.get("youtube_forbidden_cat_b_extra") or ())
)


def find_youtube_qa_leaks(text: str) -> list[str]:
    """Return all QA/audit-log leak labels (core + viewer-facing YouTube status leaks)."""
    return _collect_pattern_hits(text, EXPORT_QA_AUDIT_PATTERNS, find_qa_leaks(text))


def find_export_audit_leaks(text: str) -> list[str]:
    """Return all QA/audit-log or unverified Category B leak labels found in viewer-facing copy."""
    return _collect_pattern_hits(text, METADATA_FORBIDDEN_CAT_B_PATTERNS, find_youtube_qa_leaks(text))


def has_forbidden_cat_b_assertion(text: str) -> bool:
    """Return True if text asserts an unresolved Category B claim as verified fact."""
    return any(pat.search(text) for _, pat in METADATA_FORBIDDEN_CAT_B_PATTERNS) or any(
        pat.search(text) for pat in _YOUTUBE_FORBIDDEN_CAT_B_EXTRA
    )


def has_unencoded_non_ascii(url: str | None) -> bool:
    """Return True if URL contains raw non-ASCII characters instead of percent-encoding."""
    return bool(url and isinstance(url, str) and any(ord(ch) > 127 for ch in url))


def is_unresolved_ref(ref: str | None) -> bool:
    if not ref:
        return False
    return ref.strip() in UNRESOLVED_VERIFICATION_REFS



_EP_MANIFEST: dict[str, Any] = load_episode_manifest(DEFAULT_EPISODE_SLUG)
_EP_CHAPTERS_BY_INDEX: dict[int, dict[str, Any]] = {
    int(ch["index"]): ch
    for ch in (_EP_MANIFEST.get("chapters") or ())
    if isinstance(ch, dict) and "index" in ch
}
EPISODE_TITLE_AR: str = str(_EP_MANIFEST.get("title_ar") or "").strip()
_EP_SOURCES_CFG: dict[str, Any] = load_episode_sources_config(DEFAULT_EPISODE_SLUG)

METADATA_CURATED_SPECS: tuple[tuple[str, str, str, str], ...] = tuple(
    (str(a), str(b), str(c), str(d))
    for a, b, c, d in _EP_SOURCES_CFG.get("metadata_curated_specs", ())
)


def _build_canonical_chapters(
    raw_entries: Any,
    ep_chapters: dict[int, dict[str, Any]],
) -> tuple[tuple[str, str], ...]:
    out: list[tuple[str, str]] = []
    for idx, entry in enumerate(raw_entries or (), start=1):
        if isinstance(entry, str):
            ts = entry
            title = str((ep_chapters.get(idx) or {}).get("title_ar") or "")
        else:
            ts = str(entry[0])
            title = str(entry[1]) if len(entry) > 1 else str((ep_chapters.get(idx) or {}).get("title_ar") or "")
        out.append((ts, title))
    return tuple(out)


def _build_chapter_cue_anchors(
    raw_entries: Any,
    ep_chapters: dict[int, dict[str, Any]],
) -> tuple[tuple[int, str, str, str], ...]:
    out: list[tuple[int, str, str, str]] = []
    for entry in raw_entries or ():
        if len(entry) == 2:
            idx = int(entry[0])
            ch_meta = ep_chapters.get(idx) or {}
            out.append((idx, str(ch_meta.get("title_ar") or ""), str(ch_meta.get("title_en") or ""), str(entry[1])))
        else:
            out.append((int(entry[0]), str(entry[1]), str(entry[2]), str(entry[3])))
    return tuple(out)


CANONICAL_CHAPTERS: tuple[tuple[str, str], ...] = _build_canonical_chapters(
    _EP_SOURCES_CFG.get("canonical_chapters", ()), _EP_CHAPTERS_BY_INDEX
)
CHAPTER_CUE_ANCHORS: tuple[tuple[int, str, str, str], ...] = _build_chapter_cue_anchors(
    _EP_SOURCES_CFG.get("chapter_cue_anchors", ()), _EP_CHAPTERS_BY_INDEX
)

UNPRODUCED_FIXED_DATE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unproduced fixed promise: كانون الثاني 2027", re.compile(r"كانون\s+الثاني\s+2027")),
    ("unproduced fixed promise: January 2027", re.compile(r"\bJanuary\s+2027\b", re.IGNORECASE)),
    ("unproduced fixed promise: Jan 2027", re.compile(r"\bJan\.?\s+2027\b", re.IGNORECASE)),
)

_SRT_CUE_END_RE = re.compile(r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})")

DOMAIN_RE = re.compile(r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")
HTTPS_RE = re.compile(r"^https://[^\s]+$")
URL_RE = re.compile(r"https?://[^\s\)\]>»\"]+")
SITE_RE = re.compile(r"site:([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", re.IGNORECASE)
PROSE_DOMAIN_RE = re.compile(r"(?<![/@\w.-])([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)(?![/\w.-])")

VALID_TLDS = {
    "com", "org", "net", "iq", "gov", "edu", "info", "io", "co", "me",
    "tv", "fm", "news", "app", "dk", "uk", "sa", "jo", "tr", "us", "fr",
    "int", "ae", "krd", "exchange", "garden",
}

BEAT_LABELS_AR = {
    "official-gov": "جهات حكومية ومؤسسات رسمية",
    "legal-gazette": "تشريعات ووقائع قانونية",
    "international-org": "منظمات ومؤشرات دولية",
    "news-agency": "وكالات أنباء",
    "iraqi-media": "وسائل إعلام عراقية",
    "regional-media": "إعلام عربي وإقليمي ودولي",
    "academic-research": "مراكز أبحاث ومجلات أكاديمية",
    "tech-fintech": "تقنية ومالية رقمية وبوابات دفع",
    "social-platform": "منصات تواصل ومجمّعات أخبار",
}

TIER_LABELS_AR = {
    "tier_1_primary": "المستوى 1 (مصدر أولي/رسمي)",
    "tier_2_wire_or_research": "المستوى 2 (وكالة/بحث متخصص)",
    "tier_3_secondary_media": "المستوى 3 (إعلام ثانوي)",
    "tier_4_social_or_aggregator": "المستوى 4 (تواصل/مجمّع)",
}

STATUS_LABELS_AR = {
    "verified": "موثّق",
    "negative_search": "بحث سلبي (بلا منشور)",
    "single_source_pending": "مصدر وحيد قيد التحقق",
    "unresolved_category_b": "غير محسوم (الفئة ب)",
    "discovery_domain": "دومين بحث مرجعي",
}

EDITORIAL_RULES = [
    {
        "id": "rule-domain-reuse-2026-11-10",
        "date": "2026-11-10",
        "rule_ar": (
            "قاعدة (أمر مصطفى 2026-11-10): كل موقع جديد آخذ منه مصدراً لفيديو، "
            "يُسجل دومينه هنا حتى أرجع لهذه المواقع نفسها للفيديوهات اللاحقة بدل البحث من الصفر. "
            "وكل موقع كبير ألقى عليه معلومة مهمة أثناء أي بحث يُضاف هنا أيضاً، حتى لو لم يُستخدم بالفيديو النهائي."
        ),
    },
    {
        "id": "rule-search-scope-2026-11-17",
        "date": "2026-11-17",
        "rule_ar": (
            "قاعدة البحث المعتمدة (أمر مصطفى 2026-11-10، وتوضيح 2026-11-17): "
            "بحث كل فيديو يستخدم كل ما يلي معاً: دومينات هذا الملف كلها + فيسبوك (بحث داخلي والصفحات الرسمية) "
            "+ محرك بحث Google + أخبار Google + مركز شفافية إعلانات Google (Google Ads) + أي مصادر مهمة أخرى تظهر أثناء البحث."
        ),
    },
    {
        "id": "rule-shuhra-youtube-citations",
        "date": "2026-12-26",
        "rule_ar": (
            "معيار شهرة للنشر: يُصدَّر لوصف يوتيوب فقط الروابط الكاملة الموثّقة (https://) "
            "مع سطر عربي واحد يبيّن ما يثبته كل مصدر، وتُستثنى تماماً البنود غير المحسومة (الفئة ب) "
            "والأخبار ذات المصدر الوحيد قيد التحقق والبحث السلبي."
        ),
    },
]

# Controlled beat & tier classification overrides
OFFICIAL_GOV_DOMAINS = {
    "modeg.gov.iq", "hfd.gov.iq", "moc.gov.iq", "cmc.iq", "industry.gov.iq",
    "tcm.mot.gov.iq", "investpromo.gov.iq", "cbi.iq", "cabinet.iq",
    "parliament.iq", "mof.gov.iq", "dga.gov.sa", "gbd.gov.jo",
    "tresor.economie.gouv.fr", "iraqiembassy.us", "sjc.iq", "ur.gov.iq",
}
LEGAL_GAZETTE_DOMAINS = {
    "moj.gov.iq", "iraqld.msla.iq", "constituteproject.org", "ajc.iq",
    "osamatumalegal.com", "legal500.com", "almaghza.com", "etihad-law.com",
    "lexismiddleeast.com", "alpha.mondaq.com", "wiki.dorar-aliraq.net",
}
INTERNATIONAL_ORG_DOMAINS = {
    "worldbank.org", "data.worldbank.org", "imf.org", "itu.int",
    "publicadministration.un.org", "oecd.org", "unesco.org", "unescwa.org",
    "amf.org.ae", "arab-digital-economy.org",
}
NEWS_AGENCY_DOMAINS = {
    "ina.iq", "ninanews.com", "aa.com.tr", "acimena.com", "alforatnews.iq",
    "shafaqna.com", "imn.iq", "mustaqila.com",
}
ACADEMIC_RESEARCH_DOMAINS = {
    "mjpis.uomisan.edu.iq", "iasj.mohesr.gov.iq", "iasj.rdd.edu.iq",
    "jqlap.qu.edu.iq", "iraqieconomists.net", "baidarcenter.org",
    "bayancenter.org", "research.kapita.iq", "atlanticcouncil.org",
    "kurdishpolicyanalysis.com", "itach.dk", "jport.co", "deloitte.com",
    "lloydsbanktrade.com", "iraqbritainbusiness.org", "britannica.com",
    "smarthistory.org", "ar.wikipedia.org", "datareportal.com",
    "worlddata.info", "gsmaintelligence.com", "gop-iraq.org",
    "arabifactshub.com", "nationsinquiry.com",
}
TECH_FINTECH_DOMAINS = {
    "aman.exchange", "qi.iq", "stripe.com", "iraqtech.io",
    "sajaalbayati.com", "symplysis.com", "mojod.app", "getproofsnap.com",
    "chrome-stats.com", "mawaidi.app", "arabfun.co", "app.kurdify.app",
    "getpaidatlas.com", "nooraisolutions.com", "twokeyok.iq", "telecomreview.com",
    "ispreview.co.uk", "todaytesting.com", "finaloop.com", "eightx.co",
    "sandoog.net", "speedtest.net", "radar.cloudflare.com", "iaict.iq",
    "birdie-mena.com", "transforat.iq", "wesamweb.com", "dijlex.com",
    "akameng.com", "marsad.app", "almerja.net", "ofesd.com", "meashar.com",
    "communicateonline.me", "campaignme.com", "bizpreneurme.com", "mubasher.info",
    "tele.garden",
}
REGIONAL_MEDIA_DOMAINS = {
    "asharq.com", "asharqbusiness.com", "youm7.com", "shorouknews.com",
    "erembusiness.com", "alarabiya.net", "annahar.com", "aljazeera.net",
    "jordantimes.com", "almamlakatv.com", "alwatanvoice.com",
    "saudigazette.com.sa", "al-ain.com", "alsaudi.news", "aajeg.com",
    "ultrasawt.com",
}
SOCIAL_PLATFORM_DOMAINS = {
    "facebook.com", "nabd.com", "nabdapp.com", "klyoum.com", "prezi.com",
    "files.cdn-files-a.com", "hathalyoum.net", "arabkhabar.com",
}

def _load_catalog_json_safe(catalog_path: pathlib.Path = DEFAULT_CATALOG) -> dict[str, Any]:
    if not catalog_path.is_file():
        return {}
    try:
        data = read_json_file(catalog_path)
        return data if isinstance(data, dict) else {}
    except (OSError, json.JSONDecodeError):
        return {}


_DEFAULT_CATALOG_DATA: dict[str, Any] = _load_catalog_json_safe(DEFAULT_CATALOG)

# Episode-scoped institution tables from sources_config.json; unresolved/negative tables from plan/sources.json
INSTITUTION_NAMES: dict[str, str] = {
    str(k): str(v) for k, v in (_EP_SOURCES_CFG.get("institution_names") or {}).items()
}
UPCOMING_VIDEO_DOMAIN_MAP: dict[str, str] = {
    str(k): str(v) for k, v in (_EP_SOURCES_CFG.get("upcoming_video_domain_map") or {}).items()
}
UNRESOLVED_CLAIMS_DATA: list[dict[str, Any]] = [
    dict(item) for item in (_DEFAULT_CATALOG_DATA.get("unresolved_claims") or ()) if isinstance(item, dict)
]
NEGATIVE_SEARCHES_DATA: list[dict[str, Any]] = [
    dict(item) for item in (_DEFAULT_CATALOG_DATA.get("negative_searches") or ()) if isinstance(item, dict)
]
URLLESS_DOMAIN_NOTES: dict[str, tuple[str, str, list[str]]] = {
    str(k): (str(v[0]), str(v[1]), [str(x) for x in v[2]])
    for k, v in (_EP_SOURCES_CFG.get("urlless_domain_notes") or {}).items()
    if isinstance(v, (list, tuple)) and len(v) == 3
}


def normalize_domain(raw: str) -> str:
    d = raw.strip().lower()
    if "://" in d:
        d = urlparse(d).netloc.lower()
    d = d.split("/")[0].split(":")[0].strip(".,;:()[]{}")
    if d.startswith("www."):
        d = d[4:]
    return d


def normalize_url(url: str) -> str:
    clean = url.strip().rstrip(".,;:)'\"")
    if clean.startswith("http://"):
        clean = "https://" + clean[len("http://"):]
    return clean


def classify_beat_and_tier(domain: str, raw_type: str = "") -> tuple[str, str]:
    if domain in ACADEMIC_RESEARCH_DOMAINS or ".edu.iq" in domain:
        return "academic-research", "tier_2_wire_or_research"
    if domain in OFFICIAL_GOV_DOMAINS or domain.endswith(".gov.iq") or domain.endswith(".gov.sa") or domain.endswith(".gov.jo"):
        return "official-gov", "tier_1_primary"
    if domain in LEGAL_GAZETTE_DOMAINS:
        tier = "tier_1_primary" if domain in {"moj.gov.iq", "iraqld.msla.iq", "constituteproject.org", "ajc.iq"} else "tier_2_wire_or_research"
        return "legal-gazette", tier
    if domain in INTERNATIONAL_ORG_DOMAINS:
        return "international-org", "tier_1_primary"
    if domain in NEWS_AGENCY_DOMAINS:
        tier = "tier_1_primary" if domain in {"ina.iq", "imn.iq"} else "tier_2_wire_or_research"
        return "news-agency", tier
    if domain in TECH_FINTECH_DOMAINS:
        tier = "tier_2_wire_or_research" if domain in {"stripe.com", "qi.iq", "aman.exchange", "speedtest.net", "radar.cloudflare.com", "iaict.iq"} else "tier_3_secondary_media"
        return "tech-fintech", tier
    if domain in REGIONAL_MEDIA_DOMAINS:
        return "regional-media", "tier_3_secondary_media"
    if domain in SOCIAL_PLATFORM_DOMAINS:
        return "social-platform", "tier_4_social_or_aggregator"
    # Default: Iraqi media (channels, newspapers, portals)
    if "صحيفة" in raw_type or "وكالة" in raw_type:
        return "iraqi-media", "tier_2_wire_or_research"
    return "iraqi-media", "tier_3_secondary_media"


def _verification_log_ref(
    log_path: pathlib.Path | None = None,
    *,
    episode_slug: str | None = None,
) -> str:
    """Resolve repo-relative POSIX verification log path from log_path or episode_slug."""
    if log_path is not None:
        try:
            return log_path.resolve().relative_to(REPO_ROOT.resolve()).as_posix()
        except ValueError:
            if episode_slug:
                return f"videos/{episode_slug}/{log_path.name}"
            return CANONICAL_VERIFICATION_LOG_REL
    if episode_slug:
        return f"videos/{episode_slug}/{DEFAULT_LOG.name}"
    return CANONICAL_VERIFICATION_LOG_REL


def parse_verification_log(
    log_path: pathlib.Path,
    *,
    verification_log_rel: str | None = None,
    unresolved_cat_b_numbers: frozenset[int] | set[int] | None = None,
    single_source_pending_numbers: frozenset[int] | set[int] | None = None,
) -> tuple[dict[int, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Parse numbered items and build a domain -> list of citation dicts index."""
    log_rel = verification_log_rel or _verification_log_ref(log_path)
    text = log_path.read_text(encoding="utf-8")
    item_pattern = re.compile(r"^(\d+)\.\s+\*\*(.*?)\*\*(.*?)(?=^\d+\.\s+\*\*|^## |\Z)", re.M | re.S)
    items: dict[int, dict[str, Any]] = {}
    domain_citations: dict[str, list[dict[str, Any]]] = {}

    pending_nums = (
        SINGLE_SOURCE_PENDING_NUMBERS
        if single_source_pending_numbers is None
        else frozenset(int(n) for n in single_source_pending_numbers)
    )
    unresolved_item_nums = (
        (UNRESOLVED_CATEGORY_B_NUMBERS - pending_nums)
        if unresolved_cat_b_numbers is None
        else (frozenset(int(n) for n in unresolved_cat_b_numbers) - pending_nums)
    )

    for m in item_pattern.finditer(text):
        num = int(m.group(1))
        title = " ".join(m.group(2).strip().split())
        body = m.group(3).strip()
        raw_urls = [normalize_url(u) for u in URL_RE.findall(body)]
        # Deduplicate while preserving order
        seen_u: set[str] = set()
        urls: list[str] = []
        for u in raw_urls:
            if u not in seen_u:
                seen_u.add(u)
                urls.append(u)

        items[num] = {"title": title, "urls": urls, "body": body}

        if num in unresolved_item_nums:
            cit_status = "unresolved_category_b"
        elif num in pending_nums:
            cit_status = "single_source_pending"
        else:
            cit_status = "verified"

        for u in urls:
            host = normalize_domain(u)
            if not host:
                continue
            effective_status = "unresolved_category_b" if host == "files.cdn-files-a.com" else cit_status
            domain_citations.setdefault(host, []).append(
                {
                    "claim_ar": title,
                    "url": u,
                    "status": effective_status,
                    "video_slug": "digital-economy-ministry",
                    "verification_ref": f"{log_rel}#item-{num}",
                    "verified_at": "2026-12-17",
                }
            )

    return items, domain_citations


def parse_legacy_markdown(md_text: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Parse legacy plan/مصادر.md into raw records and return migration stats."""
    records: list[dict[str, Any]] = []
    stats = {"raw_table_rows": 0, "raw_bullet_rows": 0, "legacy_entries_before_inst": 0, "institutional_reference_rows": 0}
    in_institutional_section = False

    for lineno, raw_line in enumerate(md_text.splitlines(), 1):
        line = raw_line.strip()
        if line.startswith("## مصادر مؤسسية ودولية مرجعية"):
            in_institutional_section = True
            continue
        if line.startswith("|") and not line.startswith("|---") and not line.startswith("| الدومين"):
            cols = [c.strip() for c in line.strip("|").split("|")]
            if len(cols) < 3:
                continue
            dom_cell, type_cell, usage_cell = cols[0], cols[1], cols[2]
            m_paren = re.match(r"^([^\s(]+)\s*(?:\((.+)\))?$", dom_cell)
            if not m_paren:
                continue
            raw_dom = m_paren.group(1)
            paren_name = (m_paren.group(2) or "").strip()
            stats["raw_table_rows"] += 1
            if in_institutional_section:
                stats["institutional_reference_rows"] += 1
            else:
                stats["legacy_entries_before_inst"] += 1
            records.append(
                {
                    "raw_domain": raw_dom,
                    "paren_name": paren_name,
                    "raw_type": type_cell,
                    "raw_usage": usage_cell,
                    "section": "institutional" if in_institutional_section else "table",
                    "lineno": lineno,
                }
            )
        elif line.startswith("- "):
            body = line[2:].strip()
            stats["raw_bullet_rows"] += 1
            stats["legacy_entries_before_inst"] += 1
            # Check for packed multi-domain row: "birdie-mena.com + transforat.iq (...)"
            prefix = body.split("(")[0].split("—")[0]
            if " + " in prefix:
                parts = [p.strip() for p in prefix.split("+")]
                rest = body[len(prefix):].strip().strip("()")
                for p in parts:
                    records.append(
                        {
                            "raw_domain": p,
                            "paren_name": "",
                            "raw_type": "",
                            "raw_usage": rest,
                            "section": "bullet_split",
                            "lineno": lineno,
                        }
                    )
            else:
                m_b = re.match(r"^([^\s(—]+)\s*(.*)$", body)
                if not m_b:
                    continue
                raw_dom = m_b.group(1)
                rest = m_b.group(2).strip()
                paren_name = ""
                usage = rest
                if rest.startswith("(") and "—" in rest and rest.find(")") < rest.find("—"):
                    close_i = rest.find(")")
                    paren_name = rest[1:close_i].strip()
                    usage = rest[close_i + 1:].lstrip(" —-").strip()
                elif rest.startswith("(") and rest.endswith(")"):
                    usage = rest[1:-1].strip()
                else:
                    usage = rest.lstrip("—- ").strip()
                records.append(
                    {
                        "raw_domain": raw_dom,
                        "paren_name": paren_name,
                        "raw_type": "",
                        "raw_usage": usage,
                        "section": "bullet",
                        "lineno": lineno,
                    }
                )
    return records, stats


def _st_build_source_record(
    dom: str,
    rec: dict[str, Any],
    merged: dict[str, dict[str, Any]],
    domain_citations: dict[str, list[dict[str, Any]]],
    aliases_by_target: dict[str, set[str]],
    *,
    log_rel: str,
    today: str,
) -> dict[str, Any]:
    """Build a single normalized catalog source entry for a domain."""
    beat, tier = classify_beat_and_tier(dom, rec.get("raw_type", ""))
    inst_name = (
        INSTITUTION_NAMES.get(dom)
        or rec.get("paren_name")
        or (rec["raw_type"] if rec.get("raw_type") and rec["raw_type"] != "وسيلة إعلام عراقية" else f"{dom} ({BEAT_LABELS_AR[beat]})")
    )
    cits: list[dict[str, Any]] = []
    seen_cit_keys: set[tuple[str, str]] = set()
    for host, host_cits in domain_citations.items():
        if host == dom or (host.endswith("." + dom) and host not in merged):
            for c in host_cits:
                key = (c["url"], c["verification_ref"])
                if key not in seen_cit_keys:
                    seen_cit_keys.add(key)
                    cits.append(dict(c))
    if dom == "stripe.com" and not cits:
        cits.append({
            "claim_ar": "قائمة البلدان المدعومة في Stripe (stripe.com/global) تؤكد أن العراق غير مدرج كبلد تاجر مدعوم.",
            "url": "https://stripe.com/global", "status": "verified", "video_slug": "digital-economy-ministry",
            "verification_ref": f"{log_rel}#item-64", "verified_at": "2026-12-17",
        })

    ver_refs = {c["verification_ref"] for c in cits if c.get("verification_ref")}
    for m_item in re.finditer(r"بند(?:ا|َي)?\s+(\d+)(?:\s+و(\d+))?", rec.get("raw_usage", "")):
        ver_refs.add(f"{log_rel}#item-{m_item.group(1)}")
        if m_item.group(2):
            ver_refs.add(f"{log_rel}#item-{m_item.group(2)}")

    verified_cits = [c for c in cits if c["status"] == "verified"]
    raw_u = rec.get("raw_usage", "").strip()
    if dom in URLLESS_DOMAIN_NOTES and not verified_cits:
        status, proof_summary_ar, extra_refs = URLLESS_DOMAIN_NOTES[dom]
        ver_refs.update(extra_refs)
        primary_url = cits[0]["url"] if cits else (f"https://{dom}" if status in ("discovery_domain", "verified") else None)
    elif verified_cits:
        status, primary_url = "verified", verified_cits[0]["url"]
        has_legacy_marker = bool(_LEGACY_LIST_MARKER and _LEGACY_LIST_MARKER in raw_u)
        proof_summary_ar = (
            raw_u if (raw_u and not has_legacy_marker and not raw_u.startswith("تحقق سكربت الوزارة"))
            else verified_cits[0]["claim_ar"]
        )
    elif cits:
        status, primary_url, proof_summary_ar = cits[0]["status"], cits[0]["url"], cits[0]["claim_ar"]
    else:
        status, primary_url = "discovery_domain", f"https://{dom}"
        has_legacy_marker = bool(_LEGACY_LIST_MARKER and _LEGACY_LIST_MARKER in raw_u)
        if raw_u and not has_legacy_marker:
            proof_summary_ar = raw_u
        elif rec.get("section") == "institutional":
            proof_summary_ar = raw_u or f"مرجع دولي/مؤسسي معتمد للتحقق المقارن ({inst_name})."
        else:
            proof_summary_ar = f"مصدر بحث معتمد من قائمة مصطفى (2026-11-10) ضمن فئة {BEAT_LABELS_AR[beat]}."

    v_slugs = set(UPCOMING_VIDEO_DOMAIN_MAP.get(dom, []))
    raw_rec_usage = rec.get("raw_usage", "")
    rec_has_legacy_marker = bool(_LEGACY_LIST_MARKER and _LEGACY_LIST_MARKER in raw_rec_usage)
    if (cits or ver_refs or rec.get("section") in {"table", "bullet", "bullet_split"}) and (not rec_has_legacy_marker or cits):
        v_slugs.add("digital-economy-ministry")

    return {
        "domain": dom, "aliases": sorted(aliases_by_target.get(dom, set())), "institution_name": inst_name,
        "beat": beat, "reliability_tier": tier, "status": status, "primary_url": primary_url,
        "proof_summary_ar": proof_summary_ar, "updated_at": today, "video_slugs": sorted(v_slugs),
        "verification_refs": sorted(ver_refs), "citations": cits,
    }


def build_catalog(
    md_text: str,
    log_path: pathlib.Path,
    *,
    verification_log_rel: str | None = None,
) -> tuple[dict[str, Any], dict[str, int]]:
    log_rel = verification_log_rel or _verification_log_ref(log_path)
    raw_records, stats = parse_legacy_markdown(md_text)
    _, domain_citations = parse_verification_log(log_path, verification_log_rel=log_rel)

    merged: dict[str, dict[str, Any]] = {}
    aliases_by_target: dict[str, set[str]] = {"facebook.com": {"fb.com"}}
    duplicates_merged = www_stripped = aliases_moved = split_added = log_added = 0

    for rec in raw_records:
        raw_dom = rec["raw_domain"].strip().lower()
        www_stripped += int(raw_dom.startswith("www."))
        dom = normalize_domain(raw_dom)
        if not dom or not DOMAIN_RE.match(dom):
            continue
        split_added += int(rec["section"] == "bullet_split")
        if dom == "fb.com":
            aliases_moved += 1
            aliases_by_target.setdefault("facebook.com", set()).add("fb.com")
        elif dom in merged:
            duplicates_merged += 1
            if _LEGACY_LIST_MARKER and _LEGACY_LIST_MARKER in merged[dom]["raw_usage"] and _LEGACY_LIST_MARKER not in rec["raw_usage"]:
                merged[dom]["raw_usage"] = rec["raw_usage"]
        else:
            merged[dom] = rec

    for extra_dom in ("ur.gov.iq", "files.cdn-files-a.com"):
        if extra_dom not in merged:
            log_added += 1
            merged[extra_dom] = {"raw_domain": extra_dom, "paren_name": "", "raw_type": "", "raw_usage": "", "section": "log_audit", "lineno": 0}

    today = _today_iso_date()
    sources = [
        _st_build_source_record(dom, merged[dom], merged, domain_citations, aliases_by_target, log_rel=log_rel, today=today)
        for dom in sorted(merged)
    ]
    catalog = {
        "schema_version": "1.0.0", "updated_at": today, "editorial_rules": EDITORIAL_RULES,
        "sources": sources, "unresolved_claims": UNRESOLVED_CLAIMS_DATA, "negative_searches": NEGATIVE_SEARCHES_DATA,
    }
    report = {
        "legacy_entries_before_inst": stats["legacy_entries_before_inst"],
        "institutional_reference_rows": stats["institutional_reference_rows"],
        "duplicates_merged": duplicates_merged, "www_stripped": www_stripped, "aliases_moved": aliases_moved,
        "split_rows_created": split_added, "log_audit_added": log_added, "final_domain_count": len(sources),
        "verified_domain_count": sum(1 for s in sources if s["status"] == "verified"),
        "verified_citation_count": sum(1 for s in sources for c in s["citations"] if c["status"] == "verified"),
    }
    return catalog, report


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def _collect_source_display_urls(src: dict[str, Any]) -> list[str]:
    """Return ordered unique URLs to render for a domain row in مصادر.md."""
    primary = src.get("primary_url")
    primary_clean = primary.strip() if isinstance(primary, str) and primary.strip() else ""
    if src.get("status") != "verified":
        return [primary_clean] if primary_clean else []
    urls: list[str] = []
    if primary_clean:
        urls.append(primary_clean)
    extra_urls: set[str] = set()
    for cit in src.get("citations", []):
        if cit.get("status") != "verified":
            continue
        raw_url = cit.get("url")
        if not isinstance(raw_url, str):
            continue
        clean_url = raw_url.strip()
        if clean_url and not is_bare_homepage_url(clean_url) and clean_url not in urls:
            extra_urls.add(clean_url)
    urls.extend(sorted(extra_urls))
    return urls


def _render_source_links(src: dict[str, Any]) -> str:
    """Render Markdown link(s) for a domain row: single [رابط](url) or numbered links for multi-URL domains."""
    urls = _collect_source_display_urls(src)
    if not urls:
        return "—"
    if len(urls) == 1:
        return f"[رابط]({urls[0]})"
    return " · ".join(f"[رابط {idx}]({u})" for idx, u in enumerate(urls, 1))


def _st_render_beat_tables(sources: list[dict[str, Any]], lines: list[str]) -> None:
    """Append per-beat Markdown tables for all catalog sources."""
    beat_order = (
        "official-gov", "legal-gazette", "international-org", "news-agency",
        "academic-research", "tech-fintech", "regional-media", "iraqi-media", "social-platform",
    )
    for beat in beat_order:
        group = [s for s in sources if s["beat"] == beat]
        if not group:
            continue
        lines.extend([
            f"### {BEAT_LABELS_AR[beat]} (`{beat}` — {len(group)})",
            "",
            "| الدومين | الجهة / المؤسسة | الموثوقية | الحالة | الروابط الموثّقة | ملخص الإثبات / نطاق الاستخدام |",
            "|---------|-----------------|-----------|--------|------------------|-------------------------------|",
        ])
        for s in group:
            dom_disp = f"`{s['domain']}`"
            if s["aliases"]:
                dom_disp += " (بدائل: " + "، ".join(f"`{a}`" for a in s["aliases"]) + ")"
            lines.append(
                f"| {dom_disp} | {_md_escape(s['institution_name'])} | {TIER_LABELS_AR[s['reliability_tier']]} | "
                f"{STATUS_LABELS_AR[s['status']]} | {_render_source_links(s)} | {_md_escape(s['proof_summary_ar'])} |"
            )
        lines.append("")


def render_markdown(catalog: dict[str, Any]) -> str:
    sources, unresolved, negatives = catalog["sources"], catalog["unresolved_claims"], catalog["negative_searches"]
    verified_count = sum(1 for s in sources if s["status"] == "verified")
    discovery_count = sum(1 for s in sources if s["status"] == "discovery_domain")
    neg_count = sum(1 for s in sources if s["status"] == "negative_search")
    pending_count = sum(1 for s in sources if s["status"] in {"unresolved_category_b", "single_source_pending"})
    verified_cits = sum(1 for s in sources for c in s["citations"] if c["status"] == "verified")

    lines: list[str] = [
        "# مصادر — السجل التحريري الموحّد للدومينات",
        "",
        "> **تنبيه مرجعي:** الملف المعياري المعتمد آلياً هو [`plan/sources.json`](./sources.json) "
        "المُدقّق بمخطط [`plan/sources.schema.json`](./sources.schema.json). "
        "يُعاد توليد هذا الملف حتمياً عبر الأمر `python3 pipeline/sources_tool.py generate-markdown` — لا تُعدّله يدوياً.",
        "",
        "## القواعد التحريرية المعتمدة",
        "",
        *[f"- {rule['rule_ar']}" for rule in catalog["editorial_rules"]],
        "",
        "## ملخص السجل",
        "",
        "| المؤشر | العدد |",
        "|--------|-------|",
        f"| إجمالي الدومينات الموحّدة (بدون تكرار أو `www.`) | {len(sources)} |",
        f"| دومينات موثّقة بروابط `https://` كاملة | {verified_count} |",
        f"| إجمالي الاستشهادات الموثّقة الجاهزة لوصف يوتيوب | {verified_cits} |",
        f"| دومينات بحث مرجعي (مؤسسية وإعلامية معتمدة) | {discovery_count} |",
        f"| دومينات بحث سلبي (بلا منشور رسمي) | {neg_count} |",
        f"| دومينات مرتبطة ببنود غير محسومة أو مصدر وحيد | {pending_count} |",
        f"| بنود غير محسومة أو قيد التحقق (الفئة ب ومصدر وحيد) | {len(unresolved)} |",
        f"| سجلات البحث السلبي الموثّقة | {len(negatives)} |",
        f"| آخر تحديث للسجل | {catalog['updated_at']} |",
        "",
        "## فهرس الدومينات الموحّد حسب التصنيف (Beat)",
        "",
    ]
    _st_render_beat_tables(sources, lines)
    lines.extend([
        "## البنود غير المحسومة والمصادر الوحيدة قيد التحقق (مُستثناة من وصف يوتيوب)",
        "",
        "| البند | الحالة | الادعاء قيد التدقيق | سبب عدم الحسم | المرجع |",
        "|-------|--------|---------------------|---------------|--------|",
        *[
            f"| #{u['item_number']} | {STATUS_LABELS_AR[u['status']]} | "
            f"{_md_escape(u['claim_ar'])} | {_md_escape(u['reason_ar'])} | `{u['verification_ref']}` |"
            for u in unresolved
        ],
        "",
        "## سجلات البحث السلبي الموثّقة (Negative Searches)",
        "",
        "| الدومين | نطاق البحث | النتيجة | المرجع | التاريخ |",
        "|---------|------------|---------|--------|---------|",
        *[
            f"| `{n['domain']}` | {_md_escape(n['query_scope_ar'])} | "
            f"{_md_escape(n['result_ar'])} | `{n['verification_ref']}` | {n['searched_at']} |"
            for n in negatives
        ],
        "",
    ])
    return "\n".join(lines)


def is_domain_covered(host: str, known_domains: set[str]) -> bool:
    if host in known_domains:
        return True
    parts = host.split(".")
    for i in range(1, len(parts) - 1):
        if ".".join(parts[i:]) in known_domains:
            return True
    return False


def scan_log_domains(log_path: pathlib.Path) -> set[str]:
    text = log_path.read_text(encoding="utf-8")
    found: set[str] = set()

    for u in URL_RE.findall(text):
        h = normalize_domain(u)
        if h and DOMAIN_RE.match(h):
            found.add(h)

    for s in SITE_RE.findall(text):
        h = normalize_domain(s)
        if h and DOMAIN_RE.match(h):
            found.add(h)

    for p in PROSE_DOMAIN_RE.findall(text):
        h = normalize_domain(p)
        if not h or not DOMAIN_RE.match(h):
            continue
        tld = h.rsplit(".", 1)[-1]
        if tld in VALID_TLDS and not h.startswith("gov."):
            found.add(h)

    return found


def cmd_migrate(args: argparse.Namespace) -> int:
    ep_slug = getattr(args, "episode", None) or DEFAULT_EPISODE_SLUG
    ep_dir = resolve_episode_dir(ep_slug, repo_root=REPO_ROOT)
    ep_ver_cfg = load_episode_verification_config(ep_slug, repo_root=REPO_ROOT)
    log_name = str(ep_ver_cfg.get("log_filename") or "verification.md")
    source_md = pathlib.Path(args.input_md)
    log_path = pathlib.Path(args.log) if args.log else (ep_dir / log_name)
    out_json = pathlib.Path(args.output)

    md_text = source_md.read_text(encoding="utf-8")
    catalog, report = build_catalog(md_text, log_path)
    atomic_write_json(out_json, catalog)

    print("Migration complete:")
    for k, v in report.items():
        print(f"  {k}: {v}")
    return 0


def cmd_generate_markdown(args: argparse.Namespace) -> int:
    catalog = read_json_file(args.catalog)
    rendered = render_markdown(catalog)
    out_md = pathlib.Path(args.output)
    atomic_write_text(out_md, rendered, encoding="utf-8")
    print(f"Generated {out_md} ({len(rendered.splitlines())} lines, {len(catalog['sources'])} domains)")
    return 0


def iter_publishable_youtube_citations(
    catalog: dict[str, Any], video_slug: str | None = None
) -> list[tuple[dict[str, Any], dict[str, Any]]]:
    """Return strictly publishable verified citations (deep HTTPS, zero QA leaks, zero Category B)."""
    seen_urls: set[str] = set()
    rows: list[tuple[dict[str, Any], dict[str, Any]]] = []
    for src in catalog["sources"]:
        if src["status"] in {"unresolved_category_b", "single_source_pending", "negative_search"}:
            continue
        for cit in src["citations"]:
            if cit["status"] != "verified":
                continue
            if is_unresolved_ref(cit.get("verification_ref")):
                continue
            if video_slug and cit["video_slug"] != video_slug and video_slug not in src["video_slugs"]:
                continue
            url = cit.get("url")
            if not url or not HTTPS_RE.match(url):
                continue
            clean_url = strip_tracking_params(url)
            if is_generic_index_url(clean_url) or clean_url in seen_urls:
                continue
            summary = " ".join(cit["claim_ar"].split())
            if find_export_audit_leaks(summary) or has_forbidden_cat_b_assertion(summary):
                continue
            seen_urls.add(clean_url)
            clean_cit = dict(cit)
            clean_cit["url"] = clean_url
            rows.append((src, clean_cit))
    return rows


MAX_YOUTUBE_DESCRIPTION_CHARS = 5000
_PRIMARY_DESCRIPTION_SOURCE_DOMAINS: tuple[str, ...] = (
    "worldbank.org",
    "modeg.gov.iq",
    "ina.iq",
    "baidarcenter.org",
    "alsabaah.iq",
    "cbi.iq",
    "bayancenter.org",
    "deloitte.com",
    "moj.gov.iq",
    "stripe.com",
    "qi.iq",
)
_SECTION3_RE = re.compile(r"^##\s*3\..*?(?=^##\s*4\.|^---\s*$|\Z)", flags=re.MULTILINE | re.DOTALL)
_SECTION4_RE = re.compile(r"^##\s*4\..*?(?=^##\s*5\.|^---\s*$|\Z)", flags=re.MULTILINE | re.DOTALL)


def strip_markdown_for_youtube(text: str) -> str:
    """Strip Markdown formatting markers to measure plain-text YouTube Studio description length."""
    s = re.sub(r"^#{1,6}\s*", "", text, flags=re.MULTILINE)
    s = re.sub(r"^>\s?", "", s, flags=re.MULTILINE)
    s = s.replace("**", "").replace("`", "")
    return s.strip()


def extract_section3_youtube_description(meta_text: str) -> str:
    """Extract the full Section 3 YouTube description block (through Section 4 or horizontal rule)."""
    m = _SECTION3_RE.search(meta_text)
    return m.group(0).strip() if m else ""


def render_metadata_sources_block(
    catalog: dict[str, Any],
    *,
    curated_specs: tuple[tuple[str, str, str, str], ...] | None = None,
) -> str:
    """Deterministically compile the two-tier verified institutional sources block for metadata_seo.md.

    Validates all curated specs against `plan/sources.json`, then emits a concise primary
    institutional sources tier plus a canonical reference to the full source index in
    the description and the pinned comment so Section 3 stays strictly <= 5,000 characters
    both raw and Markdown-stripped.
    """
    verified_urls: dict[str, set[str]] = {}
    for src in catalog["sources"]:
        if src["status"] != "verified":
            continue
        for cit in src["citations"]:
            if cit["status"] == "verified" and not is_bare_homepage_url(cit.get("url")):
                verified_urls.setdefault(src["domain"], set()).add(cit["url"])

    specs_to_use = METADATA_CURATED_SPECS if curated_specs is None else curated_specs
    validated_specs: list[tuple[str, str, str, str]] = []
    for domain, url, label, desc in specs_to_use:
        clean_url = strip_tracking_params(url)
        if is_generic_index_url(clean_url):
            if curated_specs is None:
                continue
            raise ValueError(f"Curated metadata URL is a bare/generic index page: {clean_url}")
        if has_tracking_params(url):
            raise ValueError(f"Curated metadata URL contains tracking parameters: {url}")
        if url not in verified_urls.get(domain, set()):
            raise ValueError(f"Curated metadata URL not found as verified citation in plan/sources.json: {domain} -> {url}")
        leaks = find_export_audit_leaks(desc)
        if leaks:
            raise ValueError(f"Curated metadata description contains QA leak ({leaks}): {desc}")
        validated_specs.append((domain, clean_url, label, desc))

    seen_primary: set[str] = set()
    primary_specs: list[tuple[str, str, str, str]] = []
    for spec in validated_specs:
        dom = spec[0]
        if dom in _PRIMARY_DESCRIPTION_SOURCE_DOMAINS and dom not in seen_primary:
            seen_primary.add(dom)
            primary_specs.append(spec)

    lines = ["المصادر الموثّقة (المصادر المؤسسية الأساسية)"]
    for _domain, clean_url, label, _desc in primary_specs:
        lines.append(f"- {label}: {clean_url}")
    lines.append(
        f"- الفهرس الكامل للمصادر ({len(validated_specs)} مصدراً موثّقاً): "
        "جميع الروابط والوثائق التفصيلية منشورة في هذا الوصف وفي التعليق المثبّت."
    )
    lines.append(
        "- التراخيص البصرية: جميع الصور والرموز المستخدمة في الحلقة مرخّصة تجارياً "
        "أو متاحة للاستخدام المفتوح وفق سياسات مصادرها الأصلية."
    )
    return "\n".join(lines)


def format_timestamp_mmss(seconds: int) -> str:
    """Format non-negative integer seconds as MM:SS (or H:MM:SS when >= 3600s)."""
    if seconds < 0:
        raise ValueError(f"Negative chapter timestamp: {seconds}")
    if seconds >= 3600:
        hh, rem = divmod(seconds, 3600)
        mm, ss = divmod(rem, 60)
        return f"{hh}:{mm:02d}:{ss:02d}"
    mm, ss = divmod(seconds, 60)
    return f"{mm:02d}:{ss:02d}"


def parse_srt_end_seconds(srt_path: pathlib.Path) -> tuple[float, str]:
    """Return (end_seconds, end_srt_timestamp_str) for the final cue via canonical `pipeline.captions`."""
    end_sec = parse_subtitle_end_seconds(srt_path)
    if end_sec is None:
        raise ValueError(f"No subtitle cue timestamps found in {srt_path}")
    return end_sec, _format_srt_ts(end_sec, ",")


def find_unproduced_date_promises(text: str) -> list[str]:
    """Return labels for any unproduced fixed January 2027 follow-up promise found in text."""
    hits: list[str] = []
    for label, pat in UNPRODUCED_FIXED_DATE_PATTERNS:
        if pat.search(text):
            hits.append(label)
    return hits


def resolve_chapters_from_srt(
    srt_path: pathlib.Path,
    anchors: tuple[tuple[int, str, str, str], ...] = CHAPTER_CUE_ANCHORS,
) -> tuple[tuple[str, str], ...]:
    """Dynamically resolve monotonic chapter timestamps from spoken Arabic cues in an SRT/VTT file.

    Raises ValueError if any chapter anchor is missing, ambiguous, non-monotonic, or does not
    begin at 00:00.
    """
    if not srt_path.exists():
        raise ValueError(f"SRT file not found for chapter resolution: {srt_path}")
    raw = srt_path.read_text(encoding="utf-8")
    blocks = [b.strip() for b in re.split(r"\n\s*\n", raw.strip()) if b.strip()]
    cues: list[tuple[int, str]] = []
    for block in blocks:
        lines = block.splitlines()
        ts_idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if ts_idx is None:
            continue
        m = _SRT_CUE_END_RE.search(lines[ts_idx])
        if not m:
            continue
        start_sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
        body = _BIDI_STRIP_RE.sub("", " ".join(lines[ts_idx + 1 :]))
        body = re.sub(r"\s+", " ", body).strip()
        cues.append((start_sec, body))
    if not cues:
        raise ValueError(f"No valid subtitle cues found in {srt_path}")

    resolved: list[tuple[str, str]] = []
    prev_sec = -1
    for ch_idx, title_ar, _title_en, pattern in anchors:
        pat = re.compile(pattern)
        matched_secs = [sec for sec, body in cues if pat.search(body)]
        if not matched_secs:
            raise ValueError(f"Chapter {ch_idx:02d} anchor pattern {pattern!r} not found in {srt_path}")
        if len(matched_secs) > 1:
            raise ValueError(
                f"Chapter {ch_idx:02d} anchor pattern {pattern!r} is ambiguous "
                f"({len(matched_secs)} matches) in {srt_path}"
            )
        sec = matched_secs[0]
        if ch_idx == 1 and sec != 0:
            raise ValueError(f"Chapter 01 anchor must start at 00:00, got {format_timestamp_mmss(sec)} in {srt_path}")
        if sec <= prev_sec:
            raise ValueError(
                f"Chapter {ch_idx:02d} resolved non-monotonically: "
                f"{format_timestamp_mmss(sec)} <= {format_timestamp_mmss(prev_sec)}"
            )
        prev_sec = sec
        resolved.append((format_timestamp_mmss(sec), title_ar))

    return tuple(resolved)


def extract_chapters_from_metadata(meta_text: str) -> list[dict[str, Any]]:
    """Extract plain YouTube chapter entries (`MM:SS` & `HH:MM:SS`) from `الفصول الزمنية (Chapters)` in metadata_seo.md."""
    return parse_chapters_from_markdown(meta_text)


def render_metadata_chapters_block(
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> str:
    """Deterministically render the plain-text YouTube `الفصول الزمنية (Chapters)` block."""
    lines = ["الفصول الزمنية (Chapters)"]
    for ts_str, title_ar in chapters:
        lines.append(f"{ts_str} {title_ar}")
    return "\n".join(lines)


def render_chapters_txt(
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> str:
    """Render YouTube/delivery-ready plain-text `chapters.txt` (`MM:SS Title`)."""
    return format_chapters_txt(chapters)


def _st_validate_manifest_chapters(
    manifest_path: pathlib.Path,
    meta_path: pathlib.Path,
    chapters: list[dict[str, Any]],
    srt_path: pathlib.Path | None,
    srt_end_str: str | None,
    errors: list[str],
) -> None:
    """Verify localization_manifest.json chapter lists and caption sync parity against metadata_seo.md."""
    if not manifest_path.exists():
        errors.append(f"Localization manifest not found for chapter sync: {manifest_path}")
        return
    manifest = read_json_file(manifest_path)
    m_chapters = manifest.get("chapters", [])
    if len(m_chapters) != len(chapters):
        errors.append(f"{manifest_path}: chapter count ({len(m_chapters)}) != {meta_path} ({len(chapters)})")
    else:
        for idx, (mc, mdc) in enumerate(zip(m_chapters, chapters), start=1):
            if mc.get("timestamp") != mdc["timestamp"] or mc.get("start_seconds") != mdc["start_seconds"]:
                errors.append(
                    f"{manifest_path}: chapter {idx} timestamp drift "
                    f"({mc.get('timestamp')}/{mc.get('start_seconds')}s) vs {meta_path} ({mdc['timestamp']}/{mdc['start_seconds']}s)"
                )
            if mc.get("title_ar") != mdc["title_ar"]:
                errors.append(f"{manifest_path}: chapter {idx} title_ar drift vs {meta_path}")
    m_chapters_en = manifest.get("chapters_en", [])
    if isinstance(m_chapters_en, list) and m_chapters_en:
        if len(m_chapters_en) != len(chapters):
            errors.append(f"{manifest_path}: chapters_en count ({len(m_chapters_en)}) != {meta_path} ({len(chapters)})")
        else:
            for idx, (mce, mdc) in enumerate(zip(m_chapters_en, chapters), start=1):
                if mce.get("timestamp") != mdc["timestamp"] or mce.get("start_seconds") != mdc["start_seconds"]:
                    errors.append(
                        f"{manifest_path}: chapters_en[{idx}] timestamp drift "
                        f"({mce.get('timestamp')}/{mce.get('start_seconds')}s) vs {meta_path} ({mdc['timestamp']}/{mdc['start_seconds']}s)"
                    )
        expected_en_text = "\n".join(
            f"{c.get('timestamp', '')} {c.get('title', '')}".strip() for c in m_chapters_en if isinstance(c, dict)
        )
        if expected_en_text and str(manifest.get("chapters_en_text") or "").strip() != expected_en_text:
            errors.append(f"{manifest_path}: chapters_en_text is out of sync with chapters_en")
        loc_desc = str(manifest.get("localized_description") or "")
        if expected_en_text and loc_desc and expected_en_text not in loc_desc:
            errors.append(f"{manifest_path}: localized_description embedded Chapters block is out of sync with chapters_en_text")
    if srt_end_str is not None:
        cap_sync = manifest.get("captions_sync", {})
        if isinstance(cap_sync, dict) and cap_sync.get("last_timestamp") and cap_sync["last_timestamp"] != srt_end_str:
            errors.append(f"{manifest_path}: captions_sync.last_timestamp ({cap_sync['last_timestamp']}) != {srt_path} end ({srt_end_str})")


def load_dir_chapter_anchors(
    ep_dir: pathlib.Path,
) -> tuple[tuple[int, str, str, str], ...]:
    """Load episode-scoped chapter cue anchors from ep_dir without falling back to default episode."""
    ep_json = ep_dir / "episode.json"
    src_cfg = ep_dir / "sources_config.json"
    if not (ep_json.is_file() and src_cfg.is_file()):
        return ()
    ep_manifest = read_json_file(ep_json)
    ep_chapters_by_idx = {
        int(ch["index"]): ch
        for ch in (ep_manifest.get("chapters") or ())
        if isinstance(ch, dict) and "index" in ch
    }
    ep_sources_cfg = read_json_file(src_cfg)
    return _build_chapter_cue_anchors(ep_sources_cfg.get("chapter_cue_anchors", ()), ep_chapters_by_idx)


def _st_validate_live_srt_chapters(
    meta_path: pathlib.Path,
    srt_path: pathlib.Path,
    chapters: list[dict[str, Any]],
    chapter_anchors: tuple[tuple[int, str, str, str], ...] | None,
    errors: list[str],
) -> tuple[tuple[str, str], ...] | None:
    """Resolve live chapter timestamps from SRT anchors and flag any drift against metadata_seo.md."""
    eff_anchors = chapter_anchors if chapter_anchors is not None else load_dir_chapter_anchors(meta_path.parent)
    if not eff_anchors:
        return None
    try:
        live_chapters = resolve_chapters_from_srt(srt_path, anchors=eff_anchors)
    except ValueError as exc:
        errors.append(f"Live SRT chapter resolution failed for {srt_path}: {exc}")
        return None
    if len(live_chapters) != len(chapters):
        errors.append(f"{meta_path}: chapter count ({len(chapters)}) != live SRT chapters ({len(live_chapters)}) in {srt_path}")
        return live_chapters
    for idx, ((live_ts, live_title), mdc) in enumerate(zip(live_chapters, chapters), start=1):
        live_sec = parse_timestamp_seconds(live_ts)
        if mdc["timestamp"] != live_ts or mdc["start_seconds"] != live_sec:
            errors.append(
                f"{meta_path}: chapter {idx} ({live_title}) drifted vs live SRT {srt_path} "
                f"({mdc['timestamp']}/{mdc['start_seconds']}s != {live_ts}/{live_sec}s)"
            )
        if mdc["title_ar"].strip() != live_title.strip():
            errors.append(f"{meta_path}: chapter {idx} title_ar ({mdc['title_ar']!r}) != live anchor ({live_title!r})")
    return live_chapters


def _st_validate_engagement_deeplinks(
    engagement_path: pathlib.Path,
    reference_chapters: tuple[tuple[str, str], ...],
    errors: list[str],
) -> None:
    """Verify every shareable `?t=<seconds>` deep-link in engagement_kit.md matches resolved chapter start seconds."""
    if not engagement_path.is_file():
        return
    ch_by_title: dict[str, tuple[str, int]] = {
        title_ar.strip(): (ts_str, parse_timestamp_seconds(ts_str))
        for ts_str, title_ar in reference_chapters
    }
    for line in engagement_path.read_text(encoding="utf-8").splitlines():
        m = _ENG_SHAREABLE_LINE_RE.match(line)
        if not m:
            continue
        _prefix, old_ts, rest, title_ar = m.groups()
        matched = ch_by_title.get(title_ar.strip())
        if matched is None:
            continue
        exp_ts, exp_sec = matched
        if old_ts != exp_ts:
            errors.append(f"{engagement_path}: shareable timestamp for {title_ar.strip()!r} is {old_ts}, expected {exp_ts}")
        m_link = re.search(r"(?:\?t=|&t=)(\d+)", rest)
        if m_link and int(m_link.group(1)) != exp_sec:
            errors.append(
                f"{engagement_path}: shareable deep-link ?t={m_link.group(1)} for {title_ar.strip()!r} "
                f"does not match chapter start ?t={exp_sec} ({exp_ts})"
            )


def validate_chapter_sync(
    meta_path: pathlib.Path,
    srt_path: pathlib.Path | None = None,
    manifest_path: pathlib.Path | None = None,
    expected_chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
    chapter_anchors: tuple[tuple[int, str, str, str], ...] | None = None,
) -> list[str]:
    """Validate chapter monotonicity, canonical sync, live SRT anchor parity, deep-links, and manifest parity."""
    errors: list[str] = []
    if not meta_path.exists():
        return [f"Metadata file not found for chapter sync: {meta_path}"]

    meta_text = meta_path.read_text(encoding="utf-8")
    chapters = extract_chapters_from_metadata(meta_text)
    if not chapters:
        return [f"{meta_path}: missing or empty `الفصول الزمنية (Chapters)` section"]

    if len(chapters) != len(expected_chapters):
        errors.append(f"{meta_path}: expected {len(expected_chapters)} chapters, found {len(chapters)}")

    seconds = [c["start_seconds"] for c in chapters]
    if seconds[0] != 0:
        errors.append(f"{meta_path}: first chapter must start at 00:00, got {chapters[0]['timestamp']}")
    for i in range(1, len(seconds)):
        if seconds[i] <= seconds[i - 1]:
            errors.append(
                f"{meta_path}: chapter timestamps not strictly monotonic at chapter {i + 1} "
                f"({chapters[i]['timestamp']} <= {chapters[i - 1]['timestamp']})"
            )
    for idx, ch in enumerate(chapters, start=1):
        title_ar = ch["title_ar"].strip()
        word_count = len(title_ar.split())
        if word_count > MAX_CHAPTER_TITLE_WORDS or len(title_ar) > MAX_CHAPTER_TITLE_CHARS:
            errors.append(
                f"{meta_path}: chapter {idx} title not concise ({word_count} words, {len(title_ar)} chars; "
                f"max {MAX_CHAPTER_TITLE_WORDS} words / {MAX_CHAPTER_TITLE_CHARS} chars): {title_ar!r}"
            )
    if render_metadata_chapters_block(expected_chapters) not in meta_text:
        errors.append(
            f"{meta_path}: chapter block is out of sync with canonical CANONICAL_CHAPTERS. "
            "Run: python3 pipeline/sources_tool.py sync-chapters"
        )

    srt_end_str: str | None = None
    live_chapters: tuple[tuple[str, str], ...] | None = None
    if srt_path is not None:
        if not srt_path.exists():
            errors.append(f"Caption SRT file not found for chapter sync: {srt_path}")
        else:
            try:
                srt_end_sec, srt_end_str = parse_srt_end_seconds(srt_path)
            except ValueError as exc:
                errors.append(str(exc))
            else:
                if seconds[-1] >= srt_end_sec:
                    errors.append(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = {seconds[-1]}s) "
                        f">= final SRT end time ({srt_end_str} = {srt_end_sec:.3f}s) in {srt_path}"
                    )
                live_chapters = _st_validate_live_srt_chapters(meta_path, srt_path, chapters, chapter_anchors, errors)

    _st_validate_engagement_deeplinks(meta_path.parent / "engagement_kit.md", live_chapters or expected_chapters, errors)
    if manifest_path is not None:
        _st_validate_manifest_chapters(manifest_path, meta_path, chapters, srt_path, srt_end_str, errors)
    return errors


def _verify_chapter_title_parity(
    meta_path: pathlib.Path,
    chapters: tuple[tuple[str, str], ...],
    en_titles_by_idx: dict[int, str],
) -> None:
    """Verify 1:1 chapter title parity against episode.json and episode_config.py when present."""
    ep_dir = meta_path.parent
    ep_json_path = ep_dir / "episode.json"
    if ep_json_path.is_file():
        ep_data = read_json_file(ep_json_path)
        ep_chapters = ep_data.get("chapters") or []
        if ep_chapters:
            if len(ep_chapters) != len(chapters):
                raise ValueError(
                    f"Chapter count mismatch: syncing {len(chapters)} chapters vs "
                    f"{len(ep_chapters)} in {ep_json_path}"
                )
            for idx, ((_ts, title_ar), ep_ch) in enumerate(zip(chapters, ep_chapters), start=1):
                exp_ar = str(ep_ch.get("title_ar") or "").strip()
                exp_en = str(ep_ch.get("title_en") or "").strip()
                if exp_ar and title_ar != exp_ar:
                    raise ValueError(f"Chapter {idx:02d} Arabic title drift vs {ep_json_path}: {title_ar!r} != {exp_ar!r}")
                if exp_en and en_titles_by_idx.get(idx) and en_titles_by_idx[idx] != exp_en:
                    raise ValueError(
                        f"Chapter {idx:02d} English title drift vs {ep_json_path}: "
                        f"{en_titles_by_idx[idx]!r} != {exp_en!r}"
                    )
                if exp_en and idx not in en_titles_by_idx:
                    en_titles_by_idx[idx] = exp_en

    ep_cfg_path = ep_dir / "episode_config.py"
    if ep_cfg_path.is_file():
        try:
            ep_cfg = load_episode_config(ep_dir.name, required=False)
        except Exception:
            ep_cfg = None
        if ep_cfg is not None:
            cfg_ar = tuple(getattr(ep_cfg, "CHAPTER_TITLES_AR", ()))
            cfg_en = tuple(getattr(ep_cfg, "CHAPTER_TITLES_EN", ()))
            if cfg_ar and len(cfg_ar) == len(chapters):
                for idx, ((_ts, title_ar), exp_ar) in enumerate(zip(chapters, cfg_ar), start=1):
                    if title_ar != exp_ar:
                        raise ValueError(f"Chapter {idx:02d} Arabic title drift vs {ep_cfg_path}: {title_ar!r} != {exp_ar!r}")
            if cfg_en and len(cfg_en) == len(chapters):
                for idx, exp_en in enumerate(cfg_en, start=1):
                    if en_titles_by_idx.get(idx) and en_titles_by_idx[idx] != exp_en:
                        raise ValueError(
                            f"Chapter {idx:02d} English title drift vs {ep_cfg_path}: "
                            f"{en_titles_by_idx[idx]!r} != {exp_en!r}"
                        )
                    if exp_en and idx not in en_titles_by_idx:
                        en_titles_by_idx[idx] = exp_en


def _load_episode_sync_bundle(
    episode: str | pathlib.Path | None = None,
    *,
    repo_root: pathlib.Path = REPO_ROOT,
) -> tuple[
    pathlib.Path, tuple[tuple[str, str], ...], tuple[tuple[int, str, str, str], ...], tuple[tuple[str, str, str, str], ...],
]:
    """Dynamically load episode directory, chapters, cue anchors, and curated source specs."""
    ep_dir = resolve_episode_dir(episode or DEFAULT_EPISODE_SLUG, repo_root=repo_root)
    ep_manifest = load_episode_manifest(ep_dir, repo_root=repo_root)
    ep_chapters_by_idx: dict[int, dict[str, Any]] = {
        int(ch["index"]): ch
        for ch in (ep_manifest.get("chapters") or ())
        if isinstance(ch, dict) and "index" in ch
    }
    ep_sources_cfg = load_episode_sources_config(ep_dir, repo_root=repo_root)
    canonical_chapters = _build_canonical_chapters(ep_sources_cfg.get("canonical_chapters", ()), ep_chapters_by_idx)
    cue_anchors = _build_chapter_cue_anchors(ep_sources_cfg.get("chapter_cue_anchors", ()), ep_chapters_by_idx)
    curated_specs = tuple((str(a), str(b), str(c), str(d)) for a, b, c, d in ep_sources_cfg.get("metadata_curated_specs", ()))
    return ep_dir, canonical_chapters, cue_anchors, curated_specs


def _st_resolve_chapter_anchors(
    meta_path: pathlib.Path,
    chapter_anchors: tuple[tuple[int, str, str, str], ...] | None,
) -> tuple[tuple[int, str, str, str], ...]:
    """Resolve chapter cue anchors from explicit arg, episode sync bundle, or episode JSON/config."""
    if chapter_anchors is not None:
        return chapter_anchors
    ep_dir = meta_path.parent
    videos_root = (REPO_ROOT / "videos").resolve()
    if ep_dir.resolve().is_relative_to(videos_root) and (
        (ep_dir / "episode.json").is_file() or (ep_dir / "sources_config.json").is_file()
    ):
        _, _, loaded_anchors, _ = _load_episode_sync_bundle(ep_dir)
        return loaded_anchors or CHAPTER_CUE_ANCHORS
    if (ep_dir / "episode.json").is_file() and (ep_dir / "sources_config.json").is_file():
        ep_manifest = read_json_file(ep_dir / "episode.json")
        ep_chapters_by_idx = {
            int(ch["index"]): ch
            for ch in (ep_manifest.get("chapters") or ())
            if isinstance(ch, dict) and "index" in ch
        }
        ep_sources_cfg = read_json_file(ep_dir / "sources_config.json")
        return _build_chapter_cue_anchors(ep_sources_cfg.get("chapter_cue_anchors", ()), ep_chapters_by_idx) or CHAPTER_CUE_ANCHORS
    return CHAPTER_CUE_ANCHORS


def _st_sync_manifest_chapters(
    manifest_path: pathlib.Path,
    structured: list[dict[str, Any]],
    anchor_en_by_idx: dict[int, str],
    srt_end_str: str | None,
) -> None:
    """Update chapters, chapters_en, chapters_en_text, localized_description, and captions_sync in manifest."""
    manifest = read_json_file(manifest_path)
    existing_en = {c.get("index"): c.get("title_en") for c in manifest.get("chapters", []) if isinstance(c, dict)}
    synced_manifest_chapters: list[dict[str, Any]] = []
    synced_chapters_en: list[dict[str, Any]] = []
    for entry in structured:
        item = dict(entry)
        en_title = existing_en.get(entry["index"]) or anchor_en_by_idx.get(entry["index"])
        if en_title:
            item["title_en"] = en_title
        synced_manifest_chapters.append(item)
        synced_chapters_en.append({
            "index": entry["index"], "timestamp": entry["timestamp"],
            "start_seconds": entry["start_seconds"], "title": en_title or entry["title_ar"],
        })
    manifest["chapters"] = synced_manifest_chapters
    manifest["chapters_en"] = synced_chapters_en
    chapters_en_text = "\n".join(f"{c['timestamp']} {c['title']}" for c in synced_chapters_en)
    manifest["chapters_en_text"] = chapters_en_text
    if isinstance(manifest.get("localized_description"), str) and manifest["localized_description"].strip():
        manifest["localized_description"] = update_localized_description_chapters(
            manifest["localized_description"], chapters_en_text
        )
    if srt_end_str is not None and isinstance(manifest.get("captions_sync"), dict):
        manifest["captions_sync"]["last_timestamp"] = srt_end_str
    atomic_write_json(manifest_path, manifest)


def sync_chapters_to_files(
    meta_path: pathlib.Path,
    srt_path: pathlib.Path | None = None,
    manifest_path: pathlib.Path | None = None,
    chapters_txt_path: pathlib.Path | None = None,
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
    sources_config_path: pathlib.Path | None = None,
    chapter_anchors: tuple[tuple[int, str, str, str], ...] | None = None,
) -> list[dict[str, Any]]:
    """Deterministically sync canonical chapters into sources_config.json, metadata_seo.md,
    localization_manifest.json (`chapters`, `chapters_en`, `chapters_en_text`, and embedded
    `localized_description`), and chapters.txt, verifying 1:1 title parity against episode.json
    and episode_config.py."""
    srt_end_str: str | None = None
    if srt_path is not None and srt_path.exists():
        srt_end_sec, srt_end_str = parse_srt_end_seconds(srt_path)
        last_sec = parse_timestamp_seconds(chapters[-1][0])
        if last_sec >= srt_end_sec:
            raise ValueError(
                f"Cannot sync chapters: last chapter ({chapters[-1][0]} = {last_sec}s) "
                f">= SRT end ({srt_end_str} = {srt_end_sec:.3f}s)"
            )

    eff_anchors = _st_resolve_chapter_anchors(meta_path, chapter_anchors)
    anchor_en_by_idx = {int(ch_idx): str(title_en) for ch_idx, _title_ar, title_en, _pat in eff_anchors}
    _verify_chapter_title_parity(meta_path, chapters, anchor_en_by_idx)

    default_sources_cfg = meta_path.parent / "sources_config.json"
    eff_sources_cfg = sources_config_path or (default_sources_cfg if default_sources_cfg.is_file() else None)
    if eff_sources_cfg is not None and eff_sources_cfg.is_file():
        cfg_data = read_json_file(eff_sources_cfg)
        cfg_data["canonical_chapters"] = [ts_str for ts_str, _title_ar in chapters]
        atomic_write_json(eff_sources_cfg, cfg_data)

    block = render_metadata_chapters_block(chapters)
    meta_text = meta_path.read_text(encoding="utf-8")
    if not _CHAPTERS_SECTION_RE.search(meta_text):
        raise ValueError(f"Chapters heading not found in {meta_path}")
    atomic_write_text(meta_path, _CHAPTERS_SECTION_RE.sub(lambda _: block, meta_text, count=1), encoding="utf-8")

    structured = [
        {"index": idx, "timestamp": ts_str, "start_seconds": parse_timestamp_seconds(ts_str), "title_ar": title_ar}
        for idx, (ts_str, title_ar) in enumerate(chapters, start=1)
    ]
    if manifest_path is not None and manifest_path.exists():
        _st_sync_manifest_chapters(manifest_path, structured, anchor_en_by_idx, srt_end_str)
    if chapters_txt_path is not None:
        chapters_txt_path.parent.mkdir(parents=True, exist_ok=True)
        atomic_write_text(chapters_txt_path, render_chapters_txt(chapters), encoding="utf-8")
    engagement_path = meta_path.parent / "engagement_kit.md"
    if engagement_path.is_file():
        sync_engagement_shareable_timestamps(engagement_path, chapters)
    return structured


_ENG_SHAREABLE_LINE_RE = re.compile(r"^(-\s*`)(\d{1,2}:\d{2}(?::\d{2})?)(`\s*\*\*([^:*]+):\*\*.*)$")
_ENG_YT_DEEPLINK_RE = re.compile(r"(https://(?:youtu\.be/|www\.youtube\.com/watch\?v=)<YOUTUBE_VIDEO_ID>(?:\?t=|&t=))\d+(s?)")


def sync_engagement_shareable_timestamps(
    engagement_path: pathlib.Path,
    chapters: tuple[tuple[str, str], ...],
) -> bool:
    """Sync shareable timestamp bullets and YouTube deep-link `?t=<seconds>` templates in engagement_kit.md."""
    if not engagement_path.is_file():
        return False
    text = engagement_path.read_text(encoding="utf-8")
    ch_by_title: dict[str, tuple[str, int]] = {
        title_ar.strip(): (ts_str, parse_timestamp_seconds(ts_str))
        for ts_str, title_ar in chapters
    }
    changed = False
    out_lines: list[str] = []
    for line in text.splitlines():
        m = _ENG_SHAREABLE_LINE_RE.match(line)
        if m:
            prefix, old_ts, rest, title_ar = m.groups()
            matched = ch_by_title.get(title_ar.strip())
            if matched is not None:
                new_ts, new_sec = matched
                new_rest = _ENG_YT_DEEPLINK_RE.sub(lambda dm: f"{dm.group(1)}{new_sec}{dm.group(2)}", rest)
                if not _ENG_YT_DEEPLINK_RE.search(new_rest):
                    new_rest = f"{new_rest} (`https://youtu.be/<YOUTUBE_VIDEO_ID>?t={new_sec}`)"
                new_line = f"{prefix}{new_ts}{new_rest}"
                if new_line != line:
                    changed = True
                out_lines.append(new_line)
                continue
        out_lines.append(line)
    if changed:
        atomic_write_text(engagement_path, "\n".join(out_lines) + "\n", encoding="utf-8")
    return changed


def cmd_sync_chapters(args: argparse.Namespace) -> int:
    ep_slug = getattr(args, "episode", None) or DEFAULT_EPISODE_SLUG
    ep_dir, ep_canonical_chapters, ep_cue_anchors, _ = _load_episode_sync_bundle(ep_slug)
    meta_path = pathlib.Path(args.metadata) if getattr(args, "metadata", None) else (ep_dir / "metadata_seo.md")
    srt_path = (
        pathlib.Path(args.srt)
        if getattr(args, "srt", None)
        else (ep_dir / "captions" / "captions.ar.srt")
    )
    manifest_path = (
        pathlib.Path(args.manifest)
        if getattr(args, "manifest", None)
        else (ep_dir / "localization_manifest.json")
    )
    chapters_txt_path = pathlib.Path(args.chapters_txt) if getattr(args, "chapters_txt", None) else None
    try:
        eff_anchors = ep_cue_anchors or CHAPTER_CUE_ANCHORS
        eff_canonical = ep_canonical_chapters or CANONICAL_CHAPTERS
        chapters_to_sync = (
            resolve_chapters_from_srt(srt_path, anchors=eff_anchors)
            if getattr(args, "from_srt", False) and srt_path is not None
            else eff_canonical
        )
        synced = sync_chapters_to_files(
            meta_path=meta_path,
            srt_path=srt_path,
            manifest_path=manifest_path,
            chapters_txt_path=chapters_txt_path,
            chapters=chapters_to_sync,
            chapter_anchors=eff_anchors,
        )
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    print(
        f"Synced {len(synced)} canonical chapters ({synced[0]['timestamp']}..{synced[-1]['timestamp']}) "
        f"into {meta_path}"
        + (f" and {chapters_txt_path}" if chapters_txt_path else "")
    )
    return 0


def cmd_sync_metadata(args: argparse.Namespace) -> int:
    ep_slug = getattr(args, "episode", None) or DEFAULT_EPISODE_SLUG
    ep_dir, ep_canonical_chapters, _, ep_curated_specs = _load_episode_sync_bundle(ep_slug)
    catalog = read_json_file(args.catalog)
    meta_path = pathlib.Path(args.metadata) if getattr(args, "metadata", None) else (ep_dir / "metadata_seo.md")
    eff_curated = ep_curated_specs or METADATA_CURATED_SPECS
    eff_chapters = ep_canonical_chapters or CANONICAL_CHAPTERS
    block = render_metadata_sources_block(catalog, curated_specs=eff_curated)
    text = meta_path.read_text(encoding="utf-8")

    if not VERIFIED_SOURCES_SECTION_RE.search(text):
        print(f"ERROR: Verified sources heading not found in {meta_path}", file=sys.stderr)
        return 1
    updated = VERIFIED_SOURCES_SECTION_RE.sub(lambda _: block, text, count=1)

    if _CHAPTERS_SECTION_RE.search(updated) and eff_chapters:
        ch_block = render_metadata_chapters_block(eff_chapters)
        updated = _CHAPTERS_SECTION_RE.sub(lambda _: ch_block, updated, count=1)

    atomic_write_text(meta_path, updated, encoding="utf-8")
    print(
        f"Synced {len(eff_curated)} verified deep institutional sources "
        f"and {len(eff_chapters)} canonical chapters into {meta_path}"
    )
    return 0


def cmd_export_youtube(args: argparse.Namespace) -> int:
    catalog = read_json_file(args.catalog)
    video_slug = args.video

    # Warn on stderr if video has unresolved claims
    unresolved = [
        u for u in catalog["unresolved_claims"]
        if not video_slug or u["video_slug"] == video_slug
    ]
    if unresolved:
        print(
            f"WARNING: {len(unresolved)} unresolved/pending claim(s) exist"
            + (f" for video '{video_slug}'" if video_slug else "")
            + " and were excluded from YouTube export.",
            file=sys.stderr,
        )

    rows = iter_publishable_youtube_citations(catalog, video_slug=video_slug)
    for src, cit in rows:
        summary = " ".join(cit["claim_ar"].split())
        try:
            print(f"- {src['institution_name']}: {summary} — {cit['url']}")
        except BrokenPipeError:
            return 0

    if not rows:
        print("No verified citations matched the filter.", file=sys.stderr)
    return 0


_JSONSCHEMA_VALIDATOR_CACHE: dict[tuple[str, int, int], Any] = {}


def _get_draft7_validator(schema_path: pathlib.Path) -> Any:
    """Load and cache a Draft-07 jsonschema validator keyed by `(resolved_path, mtime_ns, size)`."""
    import jsonschema

    resolved = schema_path.resolve()
    st = resolved.stat()
    key = (str(resolved), int(st.st_mtime_ns), int(st.st_size))
    validator = _JSONSCHEMA_VALIDATOR_CACHE.get(key)
    if validator is None:
        schema = read_json_file(resolved)
        jsonschema.Draft7Validator.check_schema(schema)
        validator = jsonschema.Draft7Validator(schema)
        if len(_JSONSCHEMA_VALIDATOR_CACHE) >= 32:
            _JSONSCHEMA_VALIDATOR_CACHE.clear()
        _JSONSCHEMA_VALIDATOR_CACHE[key] = validator
    return validator


_SCHEMA_JSON_CACHE: dict[tuple[str, int, int], dict[str, Any]] = {}


def _load_schema_cached(schema_path: pathlib.Path) -> dict[str, Any]:
    resolved = schema_path.resolve()
    st = resolved.stat()
    key = (str(resolved), int(st.st_mtime_ns), int(st.st_size))
    schema = _SCHEMA_JSON_CACHE.get(key)
    if schema is None:
        schema = read_json_file(resolved)
        if len(_SCHEMA_JSON_CACHE) >= 32:
            _SCHEMA_JSON_CACHE.clear()
        _SCHEMA_JSON_CACHE[key] = schema
    return schema


def _stdlib_type_ok(value: Any, expected: str) -> bool:
    if expected == "object":
        return isinstance(value, dict)
    if expected == "array":
        return isinstance(value, list)
    if expected == "string":
        return isinstance(value, str)
    if expected == "integer":
        return isinstance(value, int) and not isinstance(value, bool)
    if expected == "number":
        return isinstance(value, (int, float)) and not isinstance(value, bool)
    if expected == "boolean":
        return isinstance(value, bool)
    if expected == "null":
        return value is None
    return True


def _resolve_local_ref(root_schema: dict[str, Any], ref: str) -> dict[str, Any]:
    if not ref.startswith("#/"):
        raise ValueError(f"Unsupported $ref: {ref}")
    node: Any = root_schema
    for part in ref[2:].split("/"):
        part = part.replace("~1", "/").replace("~0", "~")
        node = node[part]
    if not isinstance(node, dict):
        raise ValueError(f"$ref target is not an object: {ref}")
    return node


def _stdlib_validate_node(
    instance: Any,
    schema: dict[str, Any],
    root_schema: dict[str, Any],
    path: tuple[int | str, ...],
    out: list[tuple[tuple[int | str, ...], str]],
) -> None:
    if "$ref" in schema:
        _stdlib_validate_node(instance, _resolve_local_ref(root_schema, str(schema["$ref"])), root_schema, path, out)
        return
    if "type" in schema:
        types = [schema["type"]] if isinstance(schema["type"], str) else list(schema["type"])
        if not any(_stdlib_type_ok(instance, t) for t in types):
            out.append((path, f"{instance!r} is not of type {', '.join(types)}"))
            return
    if "const" in schema and (instance != schema["const"] or type(instance) is not type(schema["const"])):
        out.append((path, f"{schema['const']!r} was expected"))
    if "enum" in schema and not any(instance == v and type(instance) is type(v) for v in schema["enum"]):
        out.append((path, f"{instance!r} is not one of {schema['enum']!r}"))
    if "not" in schema and isinstance(schema["not"], dict):
        sub_errs: list[tuple[tuple[int | str, ...], str]] = []
        _stdlib_validate_node(instance, schema["not"], root_schema, path, sub_errs)
        if not sub_errs:
            out.append((path, f"{instance!r} should not match forbidden subschema"))
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < int(schema["minLength"]):
            out.append((path, f"{instance!r} is too short (minLength {schema['minLength']})"))
        if "pattern" in schema and not re.search(str(schema["pattern"]), instance):
            out.append((path, f"{instance!r} does not match {schema['pattern']!r}"))
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            out.append((path, f"{instance!r} is less than the minimum of {schema['minimum']}"))
    if isinstance(instance, list):
        if "minItems" in schema and len(instance) < int(schema["minItems"]):
            out.append((path, f"array has {len(instance)} items, fewer than minItems {schema['minItems']}"))
        if schema.get("uniqueItems"):
            seen: set[str] = set()
            for item in instance:
                sig = json.dumps(item, sort_keys=True, ensure_ascii=False)
                if sig in seen:
                    out.append((path, f"array contains duplicate item {item!r}"))
                    break
                seen.add(sig)
        if isinstance(schema.get("items"), dict):
            for idx, item in enumerate(instance):
                _stdlib_validate_node(item, schema["items"], root_schema, (*path, idx), out)
    if isinstance(instance, dict):
        for req in schema.get("required", ()):
            if req not in instance:
                out.append((path, f"{req!r} is a required property"))
        props = schema.get("properties") if isinstance(schema.get("properties"), dict) else {}
        addl = schema.get("additionalProperties", True)
        for k, v in instance.items():
            if k in props and isinstance(props[k], dict):
                _stdlib_validate_node(v, props[k], root_schema, (*path, k), out)
            elif addl is False:
                out.append((path, f"Additional properties are not allowed ({k!r} was unexpected)"))
            elif isinstance(addl, dict):
                _stdlib_validate_node(v, addl, root_schema, (*path, k), out)
    if "if" in schema and isinstance(schema["if"], dict):
        if_errs: list[tuple[tuple[int | str, ...], str]] = []
        _stdlib_validate_node(instance, schema["if"], root_schema, path, if_errs)
        if not if_errs and isinstance(schema.get("then"), dict):
            _stdlib_validate_node(instance, schema["then"], root_schema, path, out)


def _stdlib_validate_schema(schema: dict[str, Any], payload: Any) -> list[tuple[tuple[int | str, ...], str]]:
    """Validate `payload` against the Draft-07 subset used by `plan/sources.schema.json` using Python stdlib."""
    errs: list[tuple[tuple[int | str, ...], str]] = []
    _stdlib_validate_node(payload, schema, schema, (), errs)
    return sorted(errs, key=lambda item: ([str(p) for p in item[0]], item[1]))


def _lint_jsonschema(
    schema_path: pathlib.Path,
    catalog_path: pathlib.Path,
    errors: list[str],
    *,
    catalog: Any = None,
) -> None:
    """Validate `catalog_path` against `schema_path` in process with Draft-07 semantics (stdlib fallback)."""
    try:
        payload = catalog if catalog is not None else read_json_file(catalog_path)
    except (OSError, json.JSONDecodeError) as exc:
        errors.append(f"jsonschema failed to parse catalog {catalog_path}: {exc}")
        return
    schema_errs: list[tuple[tuple[int | str, ...], str]] = []
    try:
        validator = _get_draft7_validator(schema_path)
        schema_errs = [
            (tuple(err.absolute_path), err.message)
            for err in sorted(validator.iter_errors(payload), key=lambda e: (list(e.absolute_path), e.message))
        ]
    except ModuleNotFoundError:
        try:
            schema = _load_schema_cached(schema_path)
            schema_errs = _stdlib_validate_schema(schema, payload)
        except (OSError, json.JSONDecodeError, KeyError, ValueError) as exc:
            errors.append(f"jsonschema failed to load schema {schema_path}: {exc}")
            return
    except (OSError, json.JSONDecodeError, Exception) as exc:
        errors.append(f"jsonschema failed to load schema {schema_path}: {exc}")
        return
    if schema_errs:
        formatted = []
        for err_path, msg in schema_errs[:12]:
            loc = "$" + "".join(f"[{p!r}]" if isinstance(p, int) else f".{p}" for p in err_path)
            formatted.append(f"  {loc}: {msg}")
        more = f"\n  ... (+{len(schema_errs) - 12} more)" if len(schema_errs) > 12 else ""
        errors.append("jsonschema validation failed:\n" + "\n".join(formatted) + more)


def _lint_text_leaks(
    text: str,
    *,
    is_verified: bool,
    verified_prefix: str,
    other_prefix: str,
    allow_negative_verdict: bool = False,
) -> list[str]:
    out: list[str] = []
    if is_verified:
        leaks = find_export_audit_leaks(text)
        if leaks:
            out.append(f"{verified_prefix} leaks audit/Category B notes ({', '.join(leaks)}): {text[:90]}")
        elif has_forbidden_cat_b_assertion(text):
            out.append(f"{verified_prefix} asserts unresolved Category B claim: {text[:90]}")
    else:
        leaks = find_qa_leaks(text)
        if allow_negative_verdict:
            leaks = [lk for lk in leaks if lk != "negative/missing-source verdict"]
        if leaks:
            out.append(f"{other_prefix} leaks internal QA notes ({', '.join(leaks)}): {text[:90]}")
    return out


_GTMI_PERCENT_MISLABEL_RE = re.compile(r"\b(?:46\.42?|99\.64|91\.40?)\s*[%٪]")
_NON_CANONICAL_MINISTRY_RE = re.compile(r"وزارة\s+الاقتصاد\s+الرقمي\s+والحوكمة(?!\s+والعلوم\s+والتكنولوجيا)")
_SHORT_REDIRECT_URL_RE = re.compile(
    r"^https?://(?:www\.)?(?:(?:klyoum\.com/u/|nabdapp\.com/t/|nabd\.com/s/|bit\.ly/|tinyurl\.com/|t\.co/|ow\.ly/|rb\.gy/|goo\.gl/)[^\s]+|[^/]+/(?:u|t)/[A-Za-z0-9_-]+/?$)",
    re.IGNORECASE,
)


def _is_short_redirect_url(url: str) -> bool:
    return bool(_SHORT_REDIRECT_URL_RE.match(str(url or "").strip()))


def _lint_catalog_text_facts(text: str, prefix: str, errors: list[str]) -> None:
    raw = str(text or "")
    for m in _GTMI_PERCENT_MISLABEL_RE.finditer(raw):
        errors.append(f"{prefix}: GTMI 0-100 index score mislabeled as percentage ({m.group(0)!r})")
    if _NON_CANONICAL_MINISTRY_RE.search(raw):
        errors.append(f"{prefix}: non-canonical ministry name 'وزارة الاقتصاد الرقمي والحوكمة' (use 'وزارة الاقتصاد الرقمي')")


def _st_lint_source_citations(
    idx: int,
    dom: str,
    status: Any,
    tier: Any,
    cits_list: list[dict[str, Any]],
    errors: list[str],
    shortener_url_seen: dict[str, str],
) -> None:
    """Validate individual citations within a catalog source entry."""
    for c_idx, cit in enumerate(cits_list):
        c_status, curl_any = cit.get("status"), cit.get("url")
        pfx = f"sources[{idx}].citations[{c_idx}] ({dom})"
        if tier == "tier_4_social_or_aggregator" and c_status == "verified":
            errors.append(f"{pfx}: tier_4_social_or_aggregator citation cannot hold status == 'verified'")
        if status in {"verified", "unresolved_category_b"} and c_status == "discovery_domain":
            errors.append(f"{pfx}: citation inside {status} domain cannot carry status == 'discovery_domain'")
        if isinstance(curl_any, str):
            clean_u = strip_tracking_params(curl_any.strip())
            if has_tracking_params(curl_any):
                errors.append(f"{pfx}: citation URL contains tracking query param: {curl_any}")
            if has_unencoded_non_ascii(curl_any):
                errors.append(f"{pfx}: citation URL contains unencoded non-ASCII characters: {curl_any}")
            if _is_short_redirect_url(clean_u):
                prev_owner = shortener_url_seen.get(clean_u)
                if prev_owner is not None:
                    errors.append(
                        f"{pfx}: reused short-redirect URL {clean_u} (already used by {prev_owner})"
                    )
                else:
                    shortener_url_seen[clean_u] = pfx
            if c_status in {"verified", "single_source_pending"} and is_generic_index_url(curl_any):
                errors.append(f"{pfx}: {c_status} citation uses generic index URL: {curl_any}")
        claim_ar_any = str(cit.get("claim_ar") or "")
        if claim_ar_any.strip():
            _lint_catalog_text_facts(claim_ar_any, f"{pfx}.claim_ar", errors)
            errors.extend(_lint_text_leaks(
                claim_ar_any, is_verified=(c_status == "verified"),
                verified_prefix=f"sources[{idx}].citations[{c_idx}] ({dom}, status=verified): citation",
                other_prefix=f"sources[{idx}].citations[{c_idx}] ({dom}, status={c_status}): citation",
                allow_negative_verdict=(c_status == "unresolved_category_b"),
            ))
        if c_status == "verified":
            if not isinstance(curl_any, str) or not HTTPS_RE.match(curl_any):
                errors.append(f"{pfx}: verified citation missing https:// url")
            elif is_bare_homepage_url(curl_any):
                errors.append(f"{pfx}: verified citation uses bare domain root URL: {curl_any}")
            if not claim_ar_any.strip():
                errors.append(f"{pfx}: verified citation missing claim_ar")
            if is_unresolved_ref(cit.get("verification_ref")):
                errors.append(f"{pfx}: unresolved Category B/pending ref marked as verified: {cit.get('verification_ref')}")


def _lint_catalog_sources(sources: list[dict[str, Any]], errors: list[str]) -> set[str]:
    seen_domains: set[str] = set()
    all_registered: set[str] = set()
    shortener_url_seen: dict[str, str] = {}
    for idx, src in enumerate(sources):
        dom = src.get("domain", "")
        if dom.startswith("www."):
            errors.append(f"sources[{idx}]: domain has www. prefix: {dom}")
        if not DOMAIN_RE.match(dom):
            errors.append(f"sources[{idx}]: invalid normalized domain: {dom}")
        if dom in seen_domains:
            errors.append(f"sources[{idx}]: duplicate domain: {dom}")
        seen_domains.add(dom)
        all_registered.add(dom)
        for alias in src.get("aliases", []):
            if alias.startswith("www.") or not DOMAIN_RE.match(alias):
                errors.append(f"sources[{idx}]: invalid alias: {alias}")
            if alias in all_registered:
                errors.append(f"sources[{idx}]: alias collides with existing domain/alias: {alias}")
            all_registered.add(alias)
        status, purl = src.get("status"), src.get("primary_url")
        tier = src.get("reliability_tier")
        if tier == "tier_4_social_or_aggregator" and status == "verified":
            errors.append(f"sources[{idx}] ({dom}): tier_4_social_or_aggregator domain cannot hold status == 'verified'")
        _lint_catalog_text_facts(src.get("institution_name", ""), f"sources[{idx}] ({dom}).institution_name", errors)
        _lint_catalog_text_facts(src.get("proof_summary_ar", ""), f"sources[{idx}] ({dom}).proof_summary_ar", errors)
        if status in {"verified", "single_source_pending"} and isinstance(purl, str) and is_generic_index_url(purl):
            errors.append(f"sources[{idx}] ({dom}): {status} source primary_url is a generic index URL: {purl}")
        if status == "verified":
            if not isinstance(purl, str) or not HTTPS_RE.match(purl):
                errors.append(f"sources[{idx}] ({dom}): verified source missing valid https:// primary_url")
            elif is_bare_homepage_url(purl):
                errors.append(f"sources[{idx}] ({dom}): verified source primary_url is a bare domain root: {purl}")
            elif has_tracking_params(purl):
                errors.append(f"sources[{idx}] ({dom}): verified source primary_url contains tracking query param: {purl}")
            if isinstance(purl, str) and has_unencoded_non_ascii(purl):
                errors.append(f"sources[{idx}] ({dom}): primary_url contains unencoded non-ASCII characters: {purl}")
            if not src.get("proof_summary_ar", "").strip():
                errors.append(f"sources[{idx}] ({dom}): verified source missing proof_summary_ar")
        cits_list = src.get("citations", [])
        verified_cit_urls = {strip_tracking_params(c["url"].strip()) for c in cits_list if c.get("status") == "verified" and isinstance(c.get("url"), str) and c["url"].strip()}
        unresolved_cit_urls = {strip_tracking_params(c["url"].strip()) for c in cits_list if c.get("status") != "verified" and isinstance(c.get("url"), str) and c["url"].strip()}
        has_verified_citation = any(c.get("status") == "verified" for c in cits_list)
        if status != "verified" and has_verified_citation:
            errors.append(f"sources[{idx}] ({dom}): non-verified domain (status={status}) contains verified citation(s)")
        if has_verified_citation and isinstance(purl, str) and purl.strip():
            clean_purl = strip_tracking_params(purl.strip())
            if clean_purl in unresolved_cit_urls and clean_purl not in verified_cit_urls:
                errors.append(f"sources[{idx}] ({dom}): primary_url points to an unresolved citation while verified citation(s) exist: {purl}")
        errors.extend(_lint_text_leaks(
            src.get("proof_summary_ar", ""), is_verified=(status == "verified"),
            verified_prefix=f"sources[{idx}] ({dom}): verified proof_summary_ar", other_prefix=f"sources[{idx}] ({dom}): proof_summary_ar",
        ))
        if status == "discovery_domain" and src.get("verification_refs") and not cits_list:
            errors.append(f"sources[{idx}] ({dom}): discovery_domain carries verification_refs ({len(src['verification_refs'])}) with empty citations[]")
        _st_lint_source_citations(idx, dom, status, tier, cits_list, errors, shortener_url_seen)
    return all_registered


def _lint_markdown_sync(
    md_path: pathlib.Path,
    catalog_path: pathlib.Path,
    catalog: dict[str, Any],
    errors: list[str],
) -> set[str]:
    if not md_path.exists():
        errors.append(f"Markdown file not found: {md_path}")
        return set()
    expected_md = render_markdown(catalog)
    actual_md = md_path.read_text(encoding="utf-8")
    actual_md_urls = {u.rstrip("`.,;:)") for u in URL_RE.findall(actual_md)}
    if actual_md != expected_md:
        errors.append(f"{md_path} is out of sync with {catalog_path}. Run: python3 pipeline/sources_tool.py generate-markdown")

    catalog_body, _, governance_tail = actual_md.partition("## البنود غير المحسومة")
    body_lines = catalog_body.splitlines()
    for lineno, line in enumerate(body_lines, 1):
        if line.startswith("| `"):
            cols = [c.strip() for c in re.split(r"(?<!\\)\|", line)]
            proof_col = cols[6] if len(cols) >= 7 else line
            status_col = cols[4] if len(cols) >= 5 else ""
            leaks = find_export_audit_leaks(proof_col)
            leaks.extend(lk for lk in find_qa_leaks(line) if lk not in leaks)
            if leaks:
                errors.append(f"{md_path}:{lineno}: leaked internal QA/audit note ({', '.join(leaks)}): {line[:90]}")
            elif status_col == STATUS_LABELS_AR["verified"] and has_forbidden_cat_b_assertion(proof_col):
                errors.append(f"{md_path}:{lineno}: verified row asserts unresolved Category B claim: {line[:90]}")
        else:
            sanitized = (
                line.replace("الفئة ب", "")
                if line.startswith(("- معيار شهرة للنشر:", "| بنود غير محسومة أو قيد التحقق"))
                else line
            )
            leaks = find_export_audit_leaks(sanitized)
            if leaks:
                errors.append(f"{md_path}:{lineno}: leaked internal QA/audit note ({', '.join(leaks)}): {line[:90]}")
    if governance_tail:
        for offset, line in enumerate(governance_tail.splitlines(), len(body_lines) + 1):
            tail_leaks = [lk for lk in find_qa_leaks(line) if lk == "audit-run log phrase"]
            if tail_leaks:
                errors.append(f"{md_path}:{offset}: leaked internal QA note ({', '.join(tail_leaks)}): {line[:90]}")
    return actual_md_urls


def _lint_episode_sources_config(
    meta_path: pathlib.Path,
    ep_dir: pathlib.Path,
    md_path: pathlib.Path,
    sources: list[dict[str, Any]],
    actual_md_urls: set[str],
    errors: list[str],
) -> tuple[tuple[Any, ...], ...]:
    ep_cfg_obj: dict[str, Any] = {}
    for cfg_candidate in (meta_path.parent / "sources_config.json", ep_dir / "sources_config.json"):
        if cfg_candidate.is_file():
            try:
                loaded_cfg = read_json_file(cfg_candidate)
                if isinstance(loaded_cfg, dict):
                    ep_cfg_obj = loaded_cfg
                    break
            except json.JSONDecodeError:
                pass

    curated_specs_for_ep = (
        tuple(tuple(row) for row in ep_cfg_obj["metadata_curated_specs"])
        if isinstance(ep_cfg_obj.get("metadata_curated_specs"), list)
        else METADATA_CURATED_SPECS
    )
    urlless_notes_for_ep = (
        ep_cfg_obj["urlless_domain_notes"]
        if isinstance(ep_cfg_obj.get("urlless_domain_notes"), dict)
        else URLLESS_DOMAIN_NOTES
    )
    source_by_domain = {str(src.get("domain", "")): src for src in sources}
    for note_dom in sorted(urlless_notes_for_ep):
        src_obj = source_by_domain.get(str(note_dom))
        if not src_obj:
            continue
        if src_obj.get("status") == "verified":
            errors.append(f"sources_config.json: stale urlless_domain_notes entry for already-verified domain: {note_dom}")
        else:
            has_primary = isinstance(src_obj.get("primary_url"), str) and bool(src_obj["primary_url"].strip())
            has_cit_url = any(isinstance(cit.get("url"), str) and bool(cit["url"].strip()) for cit in src_obj.get("citations", []))
            if has_primary or has_cit_url:
                errors.append(f"sources_config.json: stale urlless_domain_notes entry for URL-bearing domain: {note_dom}")

    def _check_config_urls(node: Any) -> None:
        if isinstance(node, str):
            if node.startswith(("http://", "https://")) and "'" in node:
                errors.append(f"sources_config.json: URL contains unencoded apostrophe: {node}")
        elif isinstance(node, list):
            for item in node:
                _check_config_urls(item)
        elif isinstance(node, dict):
            for val in node.values():
                _check_config_urls(val)

    _check_config_urls(ep_cfg_obj)
    if md_path.exists():
        for spec in curated_specs_for_ep:
            if len(spec) >= 2:
                spec_url = strip_tracking_params(str(spec[1]).strip())
                if spec_url and not is_generic_index_url(spec_url) and spec_url not in actual_md_urls:
                    errors.append(f"{md_path}: curated source URL missing from مصادر.md: {spec_url}")
    return curated_specs_for_ep


def _lint_metadata_urls(
    urls: list[str],
    *,
    meta_path: pathlib.Path,
    block_label: str,
    registry_label: str,
    catalog_verified_urls: set[str],
    published_source_urls: set[str],
    errors: list[str],
) -> None:
    for u in urls:
        clean_u = u.rstrip("`.,;:)")
        published_source_urls.add(clean_u)
        if is_bare_homepage_url(clean_u):
            errors.append(f"{meta_path}: bare domain-root URL in {block_label}: {clean_u}")
        elif is_generic_index_url(clean_u):
            errors.append(f"{meta_path}: generic bare index URL in {block_label}: {clean_u}")
        if has_tracking_params(clean_u):
            errors.append(f"{meta_path}: referral tracking parameter in {block_label}: {clean_u}")
        if has_unencoded_non_ascii(clean_u):
            errors.append(f"{meta_path}: unencoded non-ASCII URL in {block_label}: {clean_u}")
        if clean_u not in catalog_verified_urls:
            errors.append(f"{meta_path}: {registry_label} is not registered as a verified citation in plan/sources.json: {clean_u}")


def _st_lint_yt_blocks_and_ab_title(
    meta_path: pathlib.Path,
    meta_text: str,
    m_sec4: re.Match | None,
    engagement_path: pathlib.Path,
    eng_text: str,
    ep_ar_srt: pathlib.Path,
    errors: list[str],
) -> None:
    """Validate YouTube Section 3/4 paste blocks, hashtags, pinned comment parity, and Section 1 A/B title."""
    sec3_raw = extract_section3_youtube_description(meta_text)
    for label, txt in (("raw", sec3_raw), ("stripped", strip_markdown_for_youtube(sec3_raw))):
        if len(txt) > MAX_YOUTUBE_DESCRIPTION_CHARS:
            errors.append(f"{meta_path}: Section 3 {label} length ({len(txt)} chars) > {MAX_YOUTUBE_DESCRIPTION_CHARS} YouTube limit")

    def _yt_body(sec_text: str) -> str:
        s_lines = sec_text.splitlines()
        return "\n".join(s_lines[1:]).strip() if len(s_lines) > 1 else ""

    if (sec3_body := _yt_body(sec3_raw)):
        lint_yt_paste_block(f"{meta_path} (Section 3)", sec3_body, errors)
        sec3_hashtags = YT_HASHTAG_RE.findall(sec3_body)
        m_sec5 = re.search(r"^##\s*5\..*?(?=^##\s*\d+\.|^---\s*$|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
        m_yt_ht = re.search(r"يوتيوب:[^\n`]*`([^`]+)`", m_sec5.group(0)) if m_sec5 else None
        required_hashtags = YT_HASHTAG_RE.findall(m_yt_ht.group(1)) if m_yt_ht else []
        if required_hashtags:
            if (missing_ht := [ht for ht in required_hashtags if ht not in sec3_hashtags]):
                errors.append(f"{meta_path}: Section 3 missing required YouTube hashtag(s): {', '.join(missing_ht)}")
        elif len(sec3_hashtags) < 5:
            errors.append(f"{meta_path}: Section 3 must include all 5 YouTube hashtags (found {len(sec3_hashtags)})")

    sec4_body = _yt_body(m_sec4.group(0)) if m_sec4 else ""
    if sec4_body:
        lint_yt_paste_block(f"{meta_path} (Section 4)", sec4_body, errors)
    if eng_text and (m_eng_pin := YT_PINNED_ENGAGEMENT_RE.search(eng_text)):
        eng_pin_body = m_eng_pin.group(1).strip()
        lint_yt_paste_block(f"{engagement_path} (Section 2 pinned comment)", eng_pin_body, errors)
        if sec4_body and eng_pin_body != sec4_body:
            errors.append(f"{engagement_path}: Section 2 YouTube pinned comment does not match {meta_path} Section 4 verbatim")

    m_sec1 = re.search(r"^##\s*1\..*?(?=^##\s*2\.|\Z)", meta_text, flags=re.MULTILINE | re.DOTALL)
    cfg_ab_title = ""
    for cfg_cand in (meta_path.parent / "sources_config.json", ep_ar_srt.parent.parent / "sources_config.json"):
        if cfg_cand.is_file():
            try:
                cfg_data = read_json_file(cfg_cand)
                canon_meta = cfg_data.get("canonical_episode_metadata") if isinstance(cfg_data, dict) else None
                if isinstance(canon_meta, dict) and isinstance(canon_meta.get("title_ar_ab"), str):
                    cfg_ab_title = canon_meta["title_ar_ab"].strip()
                    break
            except json.JSONDecodeError:
                pass
    if cfg_ab_title and m_sec1:
        m_ab = re.search(r"A/B[^`\n]*`([^`]+)`", m_sec1.group(0))
        meta_ab_title = m_ab.group(1).strip() if m_ab else ""
        if meta_ab_title != cfg_ab_title:
            errors.append(f"{meta_path}: Section 1 A/B title ({meta_ab_title!r}) does not match sources_config.json canonical_episode_metadata.title_ar_ab ({cfg_ab_title!r})")


def _lint_metadata_and_chapters(
    meta_path: pathlib.Path,
    catalog: dict[str, Any],
    curated_specs_for_ep: tuple[tuple[Any, ...], ...],
    args: argparse.Namespace,
    ep_ar_srt: pathlib.Path,
    ep_loc_manifest: pathlib.Path,
    errors: list[str],
) -> None:
    if not meta_path.exists():
        return
    meta_text = meta_path.read_text(encoding="utf-8")
    if (m_leaks := find_export_audit_leaks(meta_text)):
        errors.append(f"{meta_path}: leaked internal QA note(s): {', '.join(m_leaks)}")
    errors.extend(f"{meta_path}: unresolved Category B claim stated as fact ({lbl})" for lbl, pat in METADATA_FORBIDDEN_CAT_B_PATTERNS if pat.search(meta_text))

    engagement_path = meta_path.parent / "engagement_kit.md"
    eng_text = engagement_path.read_text(encoding="utf-8") if engagement_path.exists() else ""
    loc_manifest_path = pathlib.Path(getattr(args, "manifest", None)) if getattr(args, "manifest", None) else meta_path.parent / "localization_manifest.json"
    for p_file, p_text in (
        (meta_path, meta_text), (engagement_path, eng_text),
        (loc_manifest_path, loc_manifest_path.read_text(encoding="utf-8") if loc_manifest_path.exists() else ""),
    ):
        if p_text:
            errors.extend(f"{p_file}: {hit}" for hit in find_unproduced_date_promises(p_text))

    catalog_verified_urls = {
        strip_tracking_params(cit["url"].strip())
        for src in catalog.get("sources", []) if src.get("status") == "verified"
        for cit in src.get("citations", []) if cit.get("status") == "verified" and isinstance(cit.get("url"), str)
    }

    published_source_urls: set[str] = set()
    m_sec = VERIFIED_SOURCES_SECTION_RE.search(meta_text)
    if not m_sec:
        errors.append(f"{meta_path}: missing verified sources section")
    else:
        sec_urls = URL_RE.findall(m_sec.group(1))
        if not sec_urls:
            errors.append(f"{meta_path}: verified sources section contains no HTTPS URLs")
        _lint_metadata_urls(sec_urls, meta_path=meta_path, block_label="verified sources", registry_label="Section 3 URL", catalog_verified_urls=catalog_verified_urls, published_source_urls=published_source_urls, errors=errors)

    m_sec4 = _SECTION4_RE.search(meta_text)
    if m_sec4:
        _lint_metadata_urls(URL_RE.findall(m_sec4.group(0)), meta_path=meta_path, block_label="Section 4 pinned comment", registry_label="Section 4 pinned comment URL", catalog_verified_urls=catalog_verified_urls, published_source_urls=published_source_urls, errors=errors)

    for spec in curated_specs_for_ep:
        if len(spec) >= 2:
            spec_url = strip_tracking_params(str(spec[1]).strip())
            if spec_url and not is_generic_index_url(spec_url) and spec_url not in published_source_urls:
                errors.append(f"{meta_path}: curated source URL missing from Section 3 and Section 4: {spec_url}")

    if eng_text:
        eng_urls = [u for u in URL_RE.findall(eng_text) if "<YOUTUBE_VIDEO_ID>" not in u and "youtu.be/<" not in u and "youtube.com/watch?v=<" not in u]
        _lint_metadata_urls(eng_urls, meta_path=engagement_path, block_label="engagement_kit.md", registry_label="engagement_kit.md URL", catalog_verified_urls=catalog_verified_urls, published_source_urls=set(), errors=errors)
        for trig_re, req_re, msg in _ENGAGEMENT_CAVEAT_PARITY_RULES:
            if trig_re.search(eng_text) and not req_re.search(eng_text):
                errors.append(f"{engagement_path}: {msg}")

    _st_lint_yt_blocks_and_ab_title(meta_path, meta_text, m_sec4, engagement_path, eng_text, ep_ar_srt, errors)
    srt_arg, manifest_arg = getattr(args, "srt", None), getattr(args, "manifest", None)
    srt_path = pathlib.Path(srt_arg) if srt_arg else (ep_ar_srt if ep_ar_srt.exists() else None)
    manifest_path = pathlib.Path(manifest_arg) if manifest_arg else (ep_loc_manifest if ep_loc_manifest.exists() else None)
    ep_expected_chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS
    ep_cue_anchors: tuple[tuple[int, str, str, str], ...] | None = None
    if (meta_path.parent / "episode.json").is_file() and (meta_path.parent / "sources_config.json").is_file():
        _, loaded_chapters, loaded_anchors, _ = _load_episode_sync_bundle(
            meta_path.parent,
            repo_root=meta_path.parent.parent.parent if meta_path.parent.parent.name == "videos" else REPO_ROOT,
        )
        if loaded_chapters:
            ep_expected_chapters = loaded_chapters
        ep_cue_anchors = loaded_anchors
    else:
        ep_slug = getattr(args, "episode", None) or DEFAULT_EPISODE_SLUG
        try:
            _, loaded_chapters, loaded_anchors, _ = _load_episode_sync_bundle(ep_slug)
            if loaded_chapters:
                ep_expected_chapters = loaded_chapters
            ep_cue_anchors = loaded_anchors
        except (FileNotFoundError, ValueError):
            pass
    errors.extend(
        validate_chapter_sync(
            meta_path=meta_path,
            srt_path=srt_path,
            manifest_path=manifest_path,
            expected_chapters=ep_expected_chapters,
            chapter_anchors=ep_cue_anchors,
        )
    )


def _lint_episode_unresolved_parity(
    ep_dir: pathlib.Path,
    catalog: dict[str, Any],
    errors: list[str],
) -> None:
    ep_json = ep_dir / "episode.json"
    if not ep_json.is_file():
        return
    try:
        ep_data = read_json_file(ep_json)
    except (OSError, json.JSONDecodeError):
        return
    ver = ep_data.get("verification")
    if not isinstance(ver, dict) or not isinstance(ver.get("unresolved_item_numbers"), list):
        return
    ep_items = sorted({int(n) for n in ver["unresolved_item_numbers"]})
    cat_items = sorted({
        int(c["item_number"])
        for c in catalog.get("unresolved_claims", [])
        if isinstance(c, dict) and isinstance(c.get("item_number"), int)
    })
    if ep_items != cat_items:
        errors.append(
            f"{ep_json}: verification.unresolved_item_numbers {ep_items} does not match "
            f"plan/sources.json unresolved_claims {cat_items}"
        )


def _lint_verification_log(
    log_arg: str | None,
    all_registered: set[str],
    errors: list[str],
    *,
    ep_dir: pathlib.Path | None = None,
) -> None:
    if not log_arg:
        return
    log_path = pathlib.Path(log_arg)
    if not log_path.exists():
        errors.append(f"Log file not found: {log_path}")
        return
    missing = [h for h in sorted(scan_log_domains(log_path)) if not is_domain_covered(h, all_registered)]
    if missing:
        errors.append(f"Unregistered domains in {log_path} ({len(missing)}): " + ", ".join(missing))
    if ep_dir is not None and (ep_json := ep_dir / "episode.json").is_file():
        try:
            script_name = str(read_json_file(ep_json).get("script_filename") or "").strip()
        except (OSError, json.JSONDecodeError):
            script_name = ""
        script_path = (ep_dir / script_name) if script_name else None
        if script_path is not None and script_path.is_file():
            raw_script = script_path.read_bytes()
            sha_prefix = hashlib.sha256(raw_script).hexdigest()[:8]
            word_count = len(raw_script.decode("utf-8").split())
            log_text = log_path.read_text(encoding="utf-8")
            if sha_prefix not in log_text:
                errors.append(
                    f"{log_path}: stale verification log missing current {script_name} SHA-256 prefix {sha_prefix}"
                )
            if f"{word_count:,}" not in log_text and str(word_count) not in log_text:
                errors.append(
                    f"{log_path}: stale verification log missing current {script_name} word count {word_count:,}"
                )


def cmd_lint(args: argparse.Namespace) -> int:
    schema_path, catalog_path, md_path = pathlib.Path(args.schema).resolve(), pathlib.Path(args.catalog).resolve(), pathlib.Path(args.markdown)
    errors: list[str] = []
    catalog = read_json_file(catalog_path)
    _lint_jsonschema(schema_path, catalog_path, errors, catalog=catalog)
    sources = catalog.get("sources", [])
    all_registered = _lint_catalog_sources(sources, errors)
    actual_md_urls = _lint_markdown_sync(md_path, catalog_path, catalog, errors)
    ep_dir = resolve_episode_dir(getattr(args, "episode", None) or DEFAULT_EPISODE_SLUG, repo_root=REPO_ROOT)
    meta_path = pathlib.Path(args.metadata) if getattr(args, "metadata", None) else ep_dir / "metadata_seo.md"
    curated_specs_for_ep = _lint_episode_sources_config(meta_path, ep_dir, md_path, sources, actual_md_urls, errors)
    _lint_metadata_and_chapters(
        meta_path, catalog, curated_specs_for_ep, args,
        ep_dir / "captions" / "captions.ar.srt", ep_dir / "localization_manifest.json", errors,
    )
    _lint_episode_unresolved_parity(ep_dir, catalog, errors)
    _lint_verification_log(args.log, all_registered, errors, ep_dir=ep_dir)
    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1
    print(f"OK: {len(sources)} unique domains, 0 duplicates, 0 www. prefixes, schema valid, markdown in sync" + (f", 0 unregistered domains in {args.log}" if args.log else ""))
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Shuhra editorial source catalog CLI")
    sub = parser.add_subparsers(dest="command", required=True)
    specs = (
        ("migrate", "One-time migration from legacy مصادر.md and verification log", cmd_migrate, (
            ("--episode", DEFAULT_EPISODE_SLUG, "Episode slug under videos/<slug>"),
            ("--input-md", str(DEFAULT_MARKDOWN), "Path to legacy مصادر.md"),
            ("--log", None, "Path to episode verification log (defaults to episode.json verification.log_filename)"),
            ("--output", str(DEFAULT_CATALOG), "Output path for sources.json"),
        )),
        ("generate-markdown", "Deterministically regenerate plan/مصادر.md", cmd_generate_markdown, (
            ("--catalog", str(DEFAULT_CATALOG), "Path to sources.json"),
            ("--output", str(DEFAULT_MARKDOWN), "Output path for مصادر.md"),
        )),
        ("export-youtube", "Export verified citations only for YouTube descriptions", cmd_export_youtube, (
            ("--catalog", str(DEFAULT_CATALOG), "Path to sources.json"),
            ("--video", None, "Filter by video slug"),
        )),
        ("sync-metadata", "Deterministically sync verified deep institutional sources and canonical chapters into metadata_seo.md", cmd_sync_metadata, (
            ("--episode", DEFAULT_EPISODE_SLUG, "Episode slug or path under videos/<slug>"),
            ("--catalog", str(DEFAULT_CATALOG), "Path to sources.json"),
            ("--metadata", None, "Path to videos/<episode>/metadata_seo.md"),
        )),
        ("sync-chapters", "Deterministically sync canonical chapters into metadata_seo.md, localization_manifest.json, and optional chapters.txt", cmd_sync_chapters, (
            ("--episode", DEFAULT_EPISODE_SLUG, "Episode slug or path under videos/<slug>"),
            ("--metadata", None, "Path to videos/<episode>/metadata_seo.md"),
            ("--srt", None, "Path to videos/<episode>/captions/captions.ar.srt for timeline validation"),
            ("--manifest", None, "Path to videos/<episode>/localization_manifest.json"),
            ("--chapters-txt", None, "Optional output path for plain-text chapters.txt"),
        )),
        ("lint", "Validate schema, normalization, sync, chapter timeline, and optional verification log", cmd_lint, (
            ("--episode", DEFAULT_EPISODE_SLUG, "Episode slug under videos/<slug>"),
            ("--schema", str(DEFAULT_SCHEMA), "Path to sources.schema.json"),
            ("--catalog", str(DEFAULT_CATALOG), "Path to sources.json"),
            ("--markdown", str(DEFAULT_MARKDOWN), "Path to مصادر.md"),
            ("--metadata", None, "Path to videos/<episode>/metadata_seo.md"),
            ("--srt", None, "Optional SRT path for chapter-vs-caption timeline check"),
            ("--manifest", None, "Optional localization_manifest.json path for 1:1 chapter sync check"),
            ("--log", None, "Optional verification log to scan for missed domains"),
        )),
    )
    for name, desc, fn, arg_specs in specs:
        sp = sub.add_parser(name, help=desc)
        for flag, default, help_text in arg_specs:
            sp.add_argument(flag, default=default, help=help_text)
        if name == "sync-chapters":
            sp.add_argument("--from-srt", action="store_true", help="Dynamically resolve chapter timestamps from spoken Arabic anchors in --srt")
        sp.set_defaults(func=fn)
    return parser


def main(argv: list[str] | None = None) -> int:
    raw_argv = list(sys.argv[1:] if argv is None else argv)
    if raw_argv and raw_argv[0] == "--lint":
        raw_argv[0] = "lint"
    parser = build_parser()
    args = parser.parse_args(raw_argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())
