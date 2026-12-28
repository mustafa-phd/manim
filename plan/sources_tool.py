#!/usr/bin/env python3
"""Zero-dependency Python 3 stdlib tool for the Shuhra editorial source catalog.

Commands:
  migrate            Import legacy plan/مصادر.md + video/verification-round36.md into plan/sources.json
  generate-markdown  Deterministically render plan/مصادر.md from plan/sources.json
  export-youtube     Export verified citations only as YouTube-ready Arabic lines
  lint               Validate schema, normalization, uniqueness, markdown sync, and log coverage
"""

from __future__ import annotations

import argparse
import json
import pathlib
import re
import shutil
import subprocess
import sys
from typing import Any
from urllib.parse import parse_qsl, urlencode, urlparse, urlsplit, urlunsplit

PLAN_DIR = pathlib.Path(__file__).resolve().parent
REPO_ROOT = PLAN_DIR.parent
DEFAULT_SCHEMA = PLAN_DIR / "sources.schema.json"
DEFAULT_CATALOG = PLAN_DIR / "sources.json"
DEFAULT_MARKDOWN = PLAN_DIR / "مصادر.md"
DEFAULT_LOG = REPO_ROOT / "videos" / "iraq-digital-govt" / "verification-round36.md"
DEFAULT_METADATA = REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md"
DEFAULT_AR_SRT = REPO_ROOT / "videos" / "iraq-digital-govt" / "captions" / "captions.ar.srt"
DEFAULT_LOCALIZATION_MANIFEST = REPO_ROOT / "videos" / "iraq-digital-govt" / "localization_manifest.json"
CANONICAL_VERIFICATION_LOG_REL = "videos/iraq-digital-govt/verification-round36.md"
VERIFIED_SOURCES_SECTION_RE = re.compile(
    r"### المصادر الموثّقة(?:\s*\([^)\n]+\))?(.*?)(?=\n---\n|\n## |\Z)",
    re.S,
)

CATALOG_UPDATED_AT = "2026-12-26"
DEFAULT_SCHEMA_CHECK_TIMEOUT = 60

UNRESOLVED_ITEM_NUMBERS: frozenset[int] = frozenset({141, 142, 143, 144, 145, 146, 147, 148, 149, 150, 278})
UNRESOLVED_CATEGORY_B_NUMBERS: frozenset[int] = frozenset({141, 142, 143, 144, 146, 147, 148, 149, 150, 278})
UNRESOLVED_VERIFICATION_REFS: frozenset[str] = frozenset(
    ref
    for n in UNRESOLVED_CATEGORY_B_NUMBERS
    for ref in (
        f"{CANONICAL_VERIFICATION_LOG_REL}#item-{n}",
        f"video/verification-round36.md#item-{n}",
    )
)

# Strict QA/audit-log leak patterns forbidden in viewer-facing copy (export-youtube, مصادر.md, metadata_seo.md)
QA_LEAK_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("SHA-256 hash", re.compile(r"SHA-?256", re.IGNORECASE)),
    ("script-round filename", re.compile(r"script-round\d*", re.IGNORECASE)),
    ("raw news-scan log", re.compile(r"مسح أخبار")),
    ("internal item marker", re.compile(r"(?:^|[\s(،؛])(?:بند[اَي]?\s*#?\d+|أصل بند|شطر من بند|نقطة\s+\d+\s+محسومة|محسوم الدليل)")),
    ("internal audit process note", re.compile(r"(?:فحص آلي|بهذا التشغيل|تحقق سكربت|تحقق الجولة\s+\d+|تدقيق تقييم السكربت|سجل تحقق الجولة|أضافها مصطفى بقائمة|بصيغة السكربت|في تدقيق أمثلة السكربت|تدقيق صياغات)")),
    ("negative/missing-source verdict", re.compile(r"(?:غير قابلة للتحقق|ما زال(?:ت|ا)?\s+(?:غير ظاهر|بلا\s+(?:أي\s+)?مصدر|بلا نص مقروء)|لم يُظهر أي|غير مدعومة|لا يغيّر أي ادعاء|بلا قراءة النص الكامل|غير مسندة|لا يُعتمد سنداً|قابل للدفاع|مع تنبيه تقدم|ولا يناقضه أي مصدر|مؤكد من ريلين)")),
)

# Category B unverified claim assertions forbidden as verified facts in dist/metadata_seo.md
METADATA_FORBIDDEN_CAT_B_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("item-142 (603 services on 24 May 2025)", re.compile(r"603\s+خدمة|24\s+أيار\s+2025|552/455")),
    ("item-143 (3-month law promise as fact)", re.compile(r"وعد\s+(?:الوزير\s+)?ب(?:إعداد\s+)?مسودة\s+قانون\s+(?:الوزارة\s+)?خلال\s+(?:ثلاثة|3)\s+أشهر")),
    ("item-146 (published text of Decision 590)", re.compile(r"نص\s+قرار\s+مجلس\s+الوزراء\s+590|نقل\s+الشركة\s+العامة\s+لنظم\s+المعلومات\s+بملاكاتها\s+دون\s+أصولها")),
    ("item-147 (133-page feasibility study)", re.compile(r"133\s+صفحة")),
    ("item-148 (4,000 staff / case 261 as fact)", re.compile(r"4[،,]?000\s+موظف\s+وباحث|قضية\s+261/اتحادية/2026")),
    ("item-149 (verified full text of Gazette 4818)", re.compile(r"تثبت\s+.*العدد\s+4818")),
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


def is_bare_homepage_url(url: str | None) -> bool:
    """Return True if URL is empty or points to a bare domain root (path empty or '/')."""
    if not url or not isinstance(url, str):
        return True
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return True
    return parsed.path in ("", "/")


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
    # Tag/category/search listing routes (e.g. /tag/..., /category/..., /page/2)
    if segs[0] in {"tag", "tags", "category", "categories", "search", "page"}:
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
    ("category-b 25/75 phrasing", re.compile(r"25\s+قسماً\s+وأكثر\s+من\s+75\s+شعبة")),
    ("category-b 4000 staff phrasing", re.compile(r"(?:حوالي\s+)?(?:أربعة آلاف|4[،,]?000)\s+موظف\s+وباحث")),
    ("category-b case 261 phrasing", re.compile(r"261/اتحادية/2026")),
    ("recheck/deleted/cat-b status marker", re.compile(r"يُعاد التحقق|محذوف من السكربت|لم يُستشهد|الفئة ب")),
)

# Backwards-compatible alias for callers referencing YOUTUBE_QA_AUDIT_PATTERNS
YOUTUBE_QA_AUDIT_PATTERNS = EXPORT_QA_AUDIT_PATTERNS

_YOUTUBE_FORBIDDEN_CAT_B_EXTRA: tuple[re.Pattern[str], ...] = (
    re.compile(r"25\s+قسماً\s+وأكثر\s+من\s+75\s+شعبة"),
    re.compile(r"261/اتحادية/2026"),
    re.compile(r"أربعة\s+آلاف\s+موظف\s+وباحث"),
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


# Curated institutional sources compiled deterministically into dist/metadata_seo.md
METADATA_CURATED_SPECS: tuple[tuple[str, str, str, str], ...] = (
    (
        "worldbank.org",
        "https://www.worldbank.org/en/programs/govtech/gtmi",
        "البنك الدولي — مؤشر نضج الحكومات الرقمية GTMI 2025",
        "يوثّق إطار مؤشر نضج الحكومة الرقمية ومحاوره الأربعة (الأنظمة، الخدمات، المشاركة، الممكنات) وفئة النضج المتوسط C للعراق (46.42%) مقارنة بالسعودية والأردن.",
    ),
    (
        "modeg.gov.iq",
        "https://modeg.gov.iq/ar/articles/31982b09-a7d1-493c-960b-6aa1a7731abb",
        "وزارة الاقتصاد الرقمي والحوكمة (الموقع الرسمي)",
        "يوثّق البيانات الرسمية للوزارة وهويتها المعلنة وتواصلها المؤسسي حول مبادرات التحول الرقمي.",
    ),
    (
        "ina.iq",
        "https://ina.iq/ar/economie/278346-.html",
        "وكالة الأنباء العراقية (واع) — تصريحات الوزير وملتقى الثبات",
        "توثّق تصريحات وزير الاقتصاد الرقمي حول خطة الإيرادات غير النفطية وطموح «الثانية بعد النفط» وحفظ مخصصات كوادر هيئة البحث العلمي.",
    ),
    (
        "ina.iq",
        "https://ina.iq/en/53583-iraqs-digital-economy-minister-announces-the-upcoming-launch-of-iraq-pass-to-unify-government-institutions-through-one-platform.html",
        "وكالة الأنباء العراقية (واع) — إعلان الاستعداد لإطلاق «عراق باس»",
        "توثّق إعلان الوزير في 6 تشرين الثاني 2026 الاستعداد لإطلاق تطبيق «عراق باس» لتوحيد الخدمات الحكومية.",
    ),
    (
        "baidarcenter.org",
        "https://www.baidarcenter.org/en/wp-content/uploads/2025/06/124.pdf",
        "مركز بيدر للدراسات والتخطيط — بوابة أور للخدمات الإلكترونية",
        "يوثّق انطلاق بوابة أور في أيلول 2021 بإشراف مركز البيانات الوطني ومسار الخدمات الإلكترونية الحكومية.",
    ),
    (
        "alsabaah.iq",
        "https://alsabaah.iq/uploads/public_files/2026-11/6526.pdf",
        "صحيفة الصباح الرسمية — بيانات العملة خارج المصارف",
        "توثّق نسبة العملة المصدرة خارج المصارف (~94% بأرقام أيلول 2026 المنقولة عن البنك المركزي العراقي).",
    ),
    (
        "aljazeera.net",
        "https://www.aljazeera.net/ebusiness/2026/11/18/%d8%a7%d9%84%d8%af%d9%8a%d9%86%d8%a7%d8%b1-%d8%a7%d9%84%d8%a5%d9%84%d9%83%d8%aa%d8%b1%d9%88%d9%86%d9%8a-%d9%81%d9%8a-%d8%a7%d9%84%d8%b9%d8%b1%d8%a7%d9%82-%d8%aa%d8%ad%d8%af%d9%8a%d8%ab",
        "الجزيرة نت — مشروع الدينار الإلكتروني في العراق",
        "توثّق تصريح 18 تشرين الثاني 2026 أمام لجنة النقل والاتصالات حول أن إصدار العملة حصري للبنك المركزي ودور الوزارة تقني.",
    ),
    (
        "alarabiya.net",
        "https://www.alarabiya.net/aswaq/iraq-economy/2026/12/14/%D8%A7%D9%84%D8%B9%D8%B1%D8%A7%D9%82-%D9%8A%D8%B3%D8%B9%D9%89-%D9%84%D8%A7%D9%86%D8%B4%D8%A7%D8%A1-%D9%85%D8%B1%D8%A7%D9%83%D8%B2-%D8%A8%D9%8A%D8%A7%D9%86%D8%A7%D8%AA-%D8%A8%D8%A7%D9%84%D8%AA%D8%B9%D8%A7%D9%88%D9%86-%D9%85%D8%B9-%D8%BA%D9%88%D8%BA%D9%84",
        "العربية — السحابة الوطنية ومباحثات كوكل",
        "توثّق اجتماعات 13–14 كانون الأول 2026 حول السحابة الوطنية ومراكز البيانات والتعاون مع شركاء كوكل.",
    ),
    (
        "almasalah.com",
        "https://almasalah.com/archives/145291",
        "المسلة — تقدير حجم التجارة الإلكترونية (5.6 مليار دولار)",
        "توثّق رقم 5.6 مليار دولار المنقول عن الوزير في مؤتمر الفارابي (23 تشرين الثاني 2026).",
    ),
    (
        "bayancenter.org",
        "https://www.bayancenter.org/wp-content/uploads/2026/08/%D8%AA%D8%AD%D8%AF%D9%8A-%D8%A7%D9%84%D8%AA%D9%86%D9%88%D9%8A%D8%B9-%D8%A7%D9%84%D9%85%D8%A7%D9%84%D9%8A-%D9%81%D9%8A-%D8%A7%D9%84%D8%B9%D8%B1%D8%A7%D9%82-%D9%82%D8%B1%D8%A7%D8%A1%D8%A9-%D9%81%D9%8A-%D9%88%D8%A7%D9%82%D8%B9-%D9%88%D9%85%D8%B3%D8%AA%D9%82%D8%A8%D9%84-%D8%A7%D9%84%D8%A5%D9%8A%D8%B1%D8%A7%D8%AF%D8%A7%D8%AA-%D8%BA%D9%8A%D8%B1-%D8%A7%D9%84%D9%86%D9%81%D8%B7%D9%8A%D8%A9-2023-2025.pdf",
        "مركز البيان للدراسات والتخطيط — الإيرادات غير النفطية 2023–2025",
        "يوثّق جدول حسابات وزارة المالية الفعلية لسنة 2025 وتطور الإيرادات غير النفطية (14.977 تريليون دينار).",
    ),
    (
        "shafaq.com",
        "https://shafaq.com/en/Economy/Oil-revenues-anchor-88-of-Iraq-s-2025-budget",
        "شفق نيوز — حصة النفط في موازنة 2025",
        "توثّق تغطية النفط لنحو 88% من إيرادات الدولة الفعلية في 2025 مقابل 14.977 تريليون دينار إيرادات غير نفطية.",
    ),
    (
        "economy-news.net",
        "https://www.economy-news.net/content.php?id=64038",
        "الاقتصاد نيوز — إيرادات الكمارك لسنة 2025",
        "توثّق تجاوز إيرادات الكمارك 2.53 تريليون دينار في 2025 كعتبة مقارنة مرجعية مع الإيرادات الرقمية.",
    ),
    (
        "alsabaah.iq",
        "https://alsabaah.iq/140528-.html",
        "صحيفة الصباح — ضرائب التطبيقات والاسم الرسمي المتداول",
        "توثّق دعم الوزير لفرض ضرائب ورسوم على التطبيقات التكنولوجية واعتماد الاسم المختصر «وزارة الاقتصاد الرقمي والحوكمة».",
    ),
    (
        "deloitte.com",
        "https://www.deloitte.com/content/dam/assets-shared/docs/services/tax/2026/dttl-tax-iraqhighlights-2026.pdf",
        "ديلويت — دليل الضرائب في العراق 2026 (Deloitte Iraq Tax Highlights)",
        "يوثّق نسبة ضريبة الشركات العامة في العراق (15%) وإطار التقدير الضريبي.",
    ),
    (
        "lloydsbanktrade.com",
        "https://www.lloydsbanktrade.com/en/market-potential/iraq/taxes",
        "لويدز بنك تريد — الإطار الضريبي في العراق",
        "يوثّق غياب ضريبة القيمة المضافة العامة في العراق واعتماد ضرائب مبيعات قطاعية محددة.",
    ),
    (
        "moj.gov.iq",
        "https://moj.gov.iq/upload/pdf/461362d071946ab0_4847.pdf",
        "وزارة العدل — الوقائع العراقية العدد 4847 (10 تشرين الثاني 2025)",
        "توثّق تعليمات تشكيلات مكتب رئيس الوزراء رقم 1 لسنة 2025 وتولي المركز الوطني للتحول الرقمي مهام مركز البيانات الوطني.",
    ),
    (
        "ninanews.com",
        "https://ninanews.com/website/News/Details?Key=1329934",
        "وكالة نينا للأنباء — التشكيلات ومناقشة مسودة قانون الوزارة",
        "توثّق التغطية الإخبارية لملف نقل التشكيلات ومناقشة إعداد مسودة قانون تنظيم عمل الوزارة وخطة التأسيس.",
    ),
    (
        "tareeqashaab.com",
        "https://www.tareeqashaab.com/index.php/newspaper-articles/37254-al-dd-36-alsnt-92-alkhmys-29-tshryn-alawl-2026",
        "صحيفة طريق الشعب — احتجاجات كوادر هيئة البحث العلمي",
        "توثّق رفض كوادر هيئة البحث العلمي لنقلهم دون ضمان المخصصات والامتيازات (29 تشرين الأول 2026).",
    ),
    (
        "almadapaper.net",
        "https://www.almadapaper.net/file/archiveto2615/3695/Issue%201091.pdf",
        "صحيفة المدى — دمج وزارة العلوم والتكنولوجيا 2015",
        "توثّق تأسيس وزارة العلوم والتكنولوجيا 2003 ودمجها بالتعليم العالي 2015 بترشيق حكومة العبادي.",
    ),
    (
        "stripe.com",
        "https://stripe.com/global",
        "سترايب — قائمة البلدان المدعومة (Stripe Global)",
        "توثّق عدم إدراج العراق ضمن البلدان المدعومة رسمياً لفتح حسابات تجار على بوابة Stripe.",
    ),
    (
        "qi.iq",
        "https://www.qi.iq/arabic/terms-conditions",
        "بوابة كي (Pay By Qi) — الشروط وقائمة الأسعار الموحدة",
        "توثّق قائمة العمولات الموحدة لبوابة Pay By Qi (محلي 1% بحد أعلى 50,000 دينار ومجاناً دون 5,000 دينار، دولي 2%–2.75%، والتنصيب والربط مجاناً).",
    ),
    (
        "fib.iq",
        "https://fib.iq/fees-and-charges/",
        "مصرف العراق الأول (FIB) — جدول الرسوم والعمولات وبوابة الدفع",
        "توثّق عمولة بوابة الدفع الإلكتروني وروابط البطاقات في FIB بنسبة 1% وروابط QR بنسبة 0.5%، مع إضافات WooCommerce وSDK رسمية.",
    ),
    (
        "asiapay.iq",
        "https://asiapay.iq/integration",
        "آسيا باي (AsiaPay) — وثائق ربط بوابة الدفع الإلكتروني",
        "توثّق بوابة الدفع الإلكتروني العراقية بالدينار (IQD) عبر API وWebhook، مع تحديد العمولات التجارية بعقد التاجر المباشر.",
    ),
    (
        "zaincash.iq",
        "https://zaincash.iq/en/merchants",
        "زين كاش (ZainCash) — المحفظة وبوابة الدفع الإلكتروني المرخّصة",
        "توثّق خدمة المحفظة وبوابة الدفع الإلكتروني العراقية المرخّصة من البنك المركزي العراقي، مع تحديد عمولات التجار بعقد التاجر.",
    ),
    (
        "legal500.com",
        "https://www.legal500.com/intelligence/iraq/corporate-commercial-law/iraq%27s-new-e-commerce-regulation",
        "Legal 500 — قراءة قانونية لنظام تنظيم التجارة الإلكترونية رقم 4 لسنة 2025",
        "توثّق قراءة قانونية متخصصة لإطار التراخيص وحقوق المستهلك وبيانات الزبائن في نظام التجارة الإلكترونية (دون نشر النص الكامل في العدد 4818 إلكترونياً).",
    ),
    (
        "almaghza.com",
        "https://almaghza.com/law/iraq/",
        "المغزى القانوني — الإطار التشريعي للتجارة الإلكترونية وحماية البيانات",
        "يوثّق قراءات قانونية حول نظام التجارة الإلكترونية 4/2025 وغياب قانون عام نافذ لحماية البيانات الشخصية في العراق.",
    ),
    (
        "almamlakatv.com",
        "https://almamlakatv.com/ar/news/19030-%D9%88%D8%B2%D8%A7%D8%B1%D8%A9-%D8%A7%D9%84%D8%A7%D9%82%D8%AA%D8%B5%D8%A7%D8%AF-%D8%A7%D9%84%D8%B1%D9%82%D9%85%D9%8A-%D8%AA%D9%87%D8%AF%D9%81-%D9%84%D9%80-%D9%85%D8%A3%D8%B3%D8%B3%D8%A9-%D8%AF%D8%B9%D9%85-%D8%A7%D9%84%D8%B1%D9%8A%D8%A7%D8%AF%D8%A9",
        "قناة المملكة الأردنية — تجربة وزارة الاقتصاد الرقمي والريادة (2019)",
        "توثّق تحويل الأردن لوزارة الاتصالات وتكنولوجيا المعلومات نفسها سنة 2019 إلى «وزارة الاقتصاد الرقمي والريادة» دون إنشاء وزارة منافسة.",
    ),
)

# Concise YouTube chapter-title permanent standard (1-4 words, <= 30 chars, no long sentences).
MAX_CHAPTER_TITLE_WORDS = 4
MAX_CHAPTER_TITLE_CHARS = 30

# Canonical single-source-of-truth 14-chapter timestamps aligned with anim01..anim14
# and the ~4,423-word canonical script (videos/iraq-digital-govt/script-round36.txt, ~29:30 documentary timeline).
CANONICAL_CHAPTERS: tuple[tuple[str, str], ...] = (
    ("00:00", "المقدمة"),
    ("01:58", "الأهداف"),
    ("03:36", "السحابة الوطنية"),
    ("04:28", "الحسابات"),
    ("07:05", "موازنة 2025"),
    ("09:37", "ولادة الوزارة"),
    ("11:50", "التصويت وموازنة 2027"),
    ("16:43", "هيكل الوزارة"),
    ("18:02", "أزمة هيئة البحث العلمي"),
    ("20:03", "اختبار المعاملة"),
    ("22:54", "صراع الصلاحيات"),
    ("24:09", "مؤيدو الوزارة"),
    ("25:28", "مؤشر GTMI 2025"),
    ("27:07", "الخاتمة"),
)

# Canonical spoken-SRT anchor map for dynamic chapter resolution via `resolve_chapters_from_srt`.
# Each tuple is (index, title_ar, title_en, anchor_regex_on_stripped_ar_cue).
CHAPTER_CUE_ANCHORS: tuple[tuple[int, str, str, str], ...] = (
    (1, "المقدمة", "Intro", r"معاملتك وفلوسك، الاثنين على المحك"),
    (2, "الأهداف", "The Goals", r"هاي خريطة الأهداف"),
    (3, "السحابة الوطنية", "National Cloud", r"توطين البيانات\.\s*مركز البيانات الوطني"),
    (4, "الحسابات", "The Math", r"هسه الهدف الرابع، وهو الحساب"),
    (5, "موازنة 2025", "2025 Budget", r"النفط غطى حوالي ثمانية وثمانين بالمية"),
    (6, "ولادة الوزارة", "Birth of the Ministry", r"شلون انولدت الوزارة ومنو يقودها"),
    (7, "التصويت وموازنة 2027", "Vote & 2027 Budget", r"هالتوسّع الإداري شگد يكلّف"),
    (8, "هيكل الوزارة", "Ministry Structure", r"قرار ضم خمس جهات إلها"),
    (9, "أزمة هيئة البحث العلمي", "Research Council Crisis", r"واختفاء «العلوم والتكنولوجيا» من واجهة الموقع"),
    (10, "اختبار المعاملة", "Transaction Test", r"من الموبايل لو لا؟ وينفحص هسه"),
    (11, "صراع الصلاحيات", "Power Struggle", r"مرتبطين بمراكز البيانات والسحابة"),
    (12, "مؤيدو الوزارة", "Ministry Supporters", r"هي قوية بثلاث طبقات"),
    (13, "مؤشر GTMI 2025", "GTMI 2025 Index", r"العراق بمؤشر البنك الدولي لنضج"),
    (14, "الخاتمة", "Outro", r"بالاختبارات الثلاثة نفسها، وببنود محددة"),
)

# Single-source-of-truth canonical episode metadata synced across metadata_seo.md,
# engagement_kit.md, localization_manifest.json, and analytics_cadence.json.
CANONICAL_EPISODE_METADATA: dict[str, Any] = {
    "title_ar": "وزارة الحوكمة والاقتصاد الرقمي - حيث بدأت الكتابة، تبدأ الدولة الرقمية",
    "title_ar_ab": "وزارة الاقتصاد الرقمي بالعراق: بين وعود صفر نقد وكلفة التطبيقات",
    "customs_revenue_iqd_trillion": "2.4–2.6",
    "retention_0_30_target_range_pct": (75.0, 85.0),
    "apv_target_range_pct": (45.0, 55.0),
    "evergreen_followup_ar": "حلقة المتابعة القادمة (بعد إعلان مسودة قانون الوزارة واختبار معاملة حقيقية من الموبايل)",
    "evergreen_followup_en": "our upcoming follow-up episode testing a real mobile government service",
}

UNPRODUCED_FIXED_DATE_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("unproduced fixed promise: كانون الثاني 2027", re.compile(r"كانون\s+الثاني\s+2027")),
    ("unproduced fixed promise: January 2027", re.compile(r"\bJanuary\s+2027\b", re.IGNORECASE)),
    ("unproduced fixed promise: Jan 2027", re.compile(r"\bJan\.?\s+2027\b", re.IGNORECASE)),
)

_BIDI_STRIP_RE = re.compile(r"[\u200e\u200f\u202a-\u202e\u2066-\u2069]")

_SRT_CUE_END_RE = re.compile(
    r"(\d{2}):(\d{2}):(\d{2})[,.](\d{3})\s*-->\s*(\d{2}):(\d{2}):(\d{2})[,.](\d{3})"
)
_CHAPTER_LINE_RE = re.compile(r"-\s+`(\d{2}:\d{2}(?::\d{2})?)`\s+(.+)")

DOMAIN_RE = re.compile(
    r"^[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$"
)
HTTPS_RE = re.compile(r"^https://[^\s]+$")
URL_RE = re.compile(r"https?://[^\s\)\]>»\"]+")
SITE_RE = re.compile(r"site:([a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", re.IGNORECASE)
PROSE_DOMAIN_RE = re.compile(
    r"(?<![/@\w.-])([a-zA-Z0-9-]+(?:\.[a-zA-Z0-9-]+)+)(?![/\w.-])"
)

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
    "aman.exchange", "qi.iq", "fib.iq", "asiapay.iq", "zaincash.iq", "stripe.com", "iraqtech.io",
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
    "ultrasawt.com", "arabkhabar.com",
}
SOCIAL_PLATFORM_DOMAINS = {
    "facebook.com", "nabd.com", "nabdapp.com", "klyoum.com", "prezi.com",
    "files.cdn-files-a.com",
}

# Clean institution display names (Arabic / bilingual) for domains that lacked clear names
INSTITUTION_NAMES: dict[str, str] = {
    "ultrasawt.com": "الترا صوت / الترا عراق",
    "al-aalem.com": "العالم الجديد",
    "tareeqashaab.com": "صحيفة طريق الشعب",
    "shafaq.com": "شفق نيوز",
    "asharq.com": "الشرق للأخبار",
    "youm7.com": "اليوم السابع",
    "shorouknews.com": "بوابة الشروق",
    "ninanews.com": "الوكالة الوطنية العراقية للأنباء (نينا)",
    "964media.com": "شبكة 964",
    "hathalyoum.net": "هذا اليوم (ناقل واع)",
    "1news-iq.net": "وان نيوز (1News Iraq)",
    "kalimaiq.com": "موقع كلمة الإخباري",
    "iaict.iq": "الجمعية العراقية لتكنولوجيا المعلومات والاتصالات",
    "amedia.fm": "مؤسسة أمديا الإعلامية",
    "almasalah.com": "المسلة",
    "kitabat.com": "كتابات",
    "ar.wikipedia.org": "ويكيبيديا العربية",
    "alssaa.com": "شبكة الساعة الإعلامية",
    "almadapaper.net": "صحيفة المدى",
    "mjpis.uomisan.edu.iq": "مجلة ميسان للدراسات الأكاديمية (جامعة ميسان)",
    "iraqieconomists.net": "شبكة الاقتصاديين العراقيين",
    "sajaalbayati.com": "مدونة سجى البياتي المتخصصة",
    "modeg.gov.iq": "وزارة الاقتصاد الرقمي والحوكمة (الموقع الرسمي)",
    "erembusiness.com": "إرم بزنس",
    "alarabiya.net": "العربية",
    "aa.com.tr": "وكالة الأناضول",
    "worldbank.org": "البنك الدولي (World Bank)",
    "data.worldbank.org": "البنك الدولي — البيانات المفتوحة (World Bank Open Data)",
    "imf.org": "صندوق النقد الدولي (IMF)",
    "itu.int": "الاتحاد الدولي للاتصالات (ITU)",
    "publicadministration.un.org": "الأمم المتحدة — إدارة الشؤون الاقتصادية والاجتماعية (UNDESA)",
    "oecd.org": "منظمة التعاون الاقتصادي والتنمية (OECD)",
    "unesco.org": "اليونسكو — تقرير العلوم (UNESCO)",
    "unescwa.org": "الإسكوا — اللجنة الاقتصادية والاجتماعية لغربي آسيا (UN ESCWA)",
    "amf.org.ae": "صندوق النقد العربي (AMF)",
    "gsmaintelligence.com": "GSMA Intelligence",
    "speedtest.net": "Ookla Speedtest Global Index",
    "radar.cloudflare.com": "Cloudflare Radar",
    "cbi.iq": "البنك المركزي العراقي (CBI)",
    "cabinet.iq": "الأمانة العامة لمجلس الوزراء العراقي",
    "parliament.iq": "مجلس النواب العراقي",
    "mof.gov.iq": "وزارة المالية العراقية",
    "moj.gov.iq": "وزارة العدل العراقية (الوقائع العراقية)",
    "moc.gov.iq": "وزارة الاتصالات العراقية",
    "cmc.iq": "هيئة الإعلام والاتصالات العراقية",
    "industry.gov.iq": "وزارة الصناعة والمعادن العراقية",
    "tcm.mot.gov.iq": "الشركة العامة لتجارة المواد الإنشائية (وزارة التجارة)",
    "investpromo.gov.iq": "الهيئة الوطنية للاستثمار العراقية",
    "ur.gov.iq": "بوابة أور للخدمات الإلكترونية (الموقع الرسمي)",
    "sjc.iq": "مجلس القضاء الأعلى العراقي",
    "ajc.iq": "المركز القضائي العراقي / بوابة القوانين",
    "iraqld.msla.iq": "قاعدة التشريعات العراقية",
    "constituteproject.org": "مشروع الدساتير المقارنة (Constitute Project)",
    "stripe.com": "سترايب (Stripe)",
    "qi.iq": "كي كارد (QiCard — Pay By Qi)",
    "fib.iq": "مصرف العراق الأول (First Iraqi Bank — FIB)",
    "asiapay.iq": "آسيا باي (AsiaPay Iraq)",
    "zaincash.iq": "زين كاش (ZainCash Iraq)",
    "aman.exchange": "أمان إكستشينج (Aman Exchange)",
    "alsabaah.iq": "صحيفة الصباح الرسمية",
    "baidarcenter.org": "مركز بيدر للدراسات والتخطيط",
    "bayancenter.org": "مركز البيان للدراسات والتخطيط",
    "research.kapita.iq": "كابيتا للأبحاث (Kapita Research)",
    "tresor.economie.gouv.fr": "القسم الاقتصادي بالسفارة الفرنسية ببغداد (DG Trésor)",
    "economy-news.net": "الاقتصاد نيوز",
    "deloitte.com": "ديلويت (Deloitte Iraq Tax Highlights)",
    "lloydsbanktrade.com": "لويدز بنك تريد (Lloyds Bank Trade)",
    "birdie-mena.com": "بيردي مينا (Birdie MENA)",
    "transforat.iq": "ترانس فرات (Transforat Iraq)",
    "facebook.com": "فيسبوك (الصفحات الرسمية والمنشورات)",
    "karbala-tv.iq": "قناة كربلاء الفضائية",
    "aletejahtv.iq": "قناة الاتجاه الفضائية",
    "files.cdn-files-a.com": "مضيف ملفات PDF خارجي (دليل منصات غير رسمي)",
    "dga.gov.sa": "هيئة الحكومة الرقمية السعودية (DGA)",
    "gbd.gov.jo": "دائرة الموازنة العامة الأردنية",
    "jordantimes.com": "جوردان تايمز (Jordan Times)",
    "almamlakatv.com": "قناة المملكة الأردنية",
    "atlanticcouncil.org": "المجلس الأطلسي (Atlantic Council)",
    "itach.dk": "معهد iTach Denmark للتحليل",
    "altaakhi.net": "صحيفة التآخي",
    "legal500.com": "Legal 500",
    "almaghza.com": "المغزى القانوني",
    "alpha.mondaq.com": "Mondaq للتحليل القانوني",
    "datareportal.com": "DataReportal",
    "ispreview.co.uk": "ISPreview UK",
    "todaytesting.com": "TodayTesting",
    "kurdistantv.net": "قناة كوردستان TV",
    "pukmedia.com": "PUKmedia",
    "marsad.app": "تطبيق مرصد",
    "finaloop.com": "Finaloop",
    "eightx.co": "Eightx",
    "sandoog.net": "صندوق للتقارير الرقمية",
    "britannica.com": "الموسوعة البريطانية (Britannica)",
    "smarthistory.org": "Smarthistory",
    "ashourland.net": "آشور لاند",
    "al-ain.com": "العين الإخبارية",
    "arab-digital-economy.org": "الاتحاد العربي للاقتصاد الرقمي",
    "tele.garden": "Tele.garden",
    "nabd.com": "مجمّع أخبار نبض (Nabd)",
    "nabdapp.com": "تطبيق نبض الإخباري (NabdApp)",
    "klyoum.com": "مجمّع أخبار كل يوم",
    "aljazeera.net": "الجزيرة نت",
    "khalfelhadth.com": "خلف الحدث",
    "jadidan.news": "جديدان نيوز",
    "wesamweb.com": "وسام ويب",
    "alwassatiq.com": "الوسط الإخباري العراقي",
    "aajeg.com": "أخبار عاجل مصر/العرب",
    "alsaudi.news": "السعودي نيوز",
    "wiki.dorar-aliraq.net": "درر العراق (أرشيف القوانين)",
    "iraqiembassy.us": "السفارة العراقية في واشنطن",
    "dijlex.com": "دجلكس (Dijlex)",
    "kurdishpolicyanalysis.com": "مركز تحليل السياسات الكردية",
    "app.kurdify.app": "تطبيق كرديفاي (Kurdify)",
    "getpaidatlas.com": "GetPaidAtlas",
    "nooraisolutions.com": "نور لحلول الذكاء الاصطناعي",
    "etihad-law.com": "مكتب الاتحاد للمحاماة والاستشارات القانونية",
    "worlddata.info": "WorldData.info",
    "lexismiddleeast.com": "Lexis Middle East",
    "twokeyok.iq": "TwoKeyOK Iraq",
    "akameng.com": "أكام للهندسة والتقنية",
    "gop-iraq.org": "المرصد الحكومي/السياسي العراقي (GOP Iraq)",
    "nationsinquiry.com": "Nations Inquiry",
    "akhbariraq.com": "أخبار العراق",
    "telecomreview.com": "Telecom Review Middle East",
    "asharqbusiness.com": "اقتصاد الشرق مع بلومبرغ",
    "alwatanvoice.com": "دنيا الوطن",
    "prezi.com": "Prezi (عروض تقديمية)",
    "iasj.rdd.edu.iq": "المجلات الأكاديمية العلمية العراقية (IASJ)",
    "iasj.mohesr.gov.iq": "المجلات الأكاديمية العلمية العراقية — التعليم العالي",
    "jqlap.qu.edu.iq": "مجلة القادسية للقانون والعلوم السياسية",
    "mubasher.info": "مباشر الإخبارية",
    "saudigazette.com.sa": "سعودي جازيت (Saudi Gazette)",
    "arabifactshub.com": "ArabiFactsHub",
    "waey.org": "وعي الإخباري",
    "almutalee.com": "المطلع",
    "palms-news.com": "نخيل نيوز",
    "jport.co": "بوابة الدراسات القانونية (JPort)",
    "annahar.com": "صحيفة النهار",
    "arabkhabar.com": "عرب خبر",
    "communicateonline.me": "Communicate Middle East",
    "campaignme.com": "Campaign Middle East",
    "bizpreneurme.com": "Bizpreneur Middle East",
    "symplysis.com": "Symplysis",
    "mojod.app": "تطبيق موجود (Mojod)",
    "osamatumalegal.com": "مكتب أسامة طعمة للاستشارات القانونية",
    "getproofsnap.com": "ProofSnap",
    "mustaqila.com": "وكالة الصحافة المستقلة",
    "meashar.com": "معشار الاقتصادي",
    "ofesd.com": "OFESD لأسعار الصرف",
    "rudawarabia.net": "رووداو عربية",
}

# Upcoming long-form video slug mappings by domain (mirrors plan/فيديوهات-لاحقا.md)
UPCOMING_VIDEO_DOMAIN_MAP: dict[str, list[str]] = {
    "kitabat.com": ["science-technology-ministry"],
    "almadapaper.net": ["science-technology-ministry"],
    "iraqieconomists.net": ["science-technology-ministry"],
    "unesco.org": ["science-technology-ministry"],
    "ar.wikipedia.org": ["science-technology-ministry"],
    "al-aalem.com": ["science-technology-ministry"],
}

# Explicit unresolved claims from videos/iraq-digital-govt/verification-round36.md (9 Category B + item 278)
UNRESOLVED_CLAIMS_DATA = [
    {
        "id": "round36-item-141",
        "item_number": 141,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "ادعاء «360 مقترحاً صُفّيت لأربعين» والجلسة الحوارية للشباب على قناة الوزارة لاختيار الهوية البصرية.",
        "reason_ar": "8 صيغ بحث ويب لم تُظهر الرقمين ولا الجلسة؛ ما ظهر جلستان مختلفتان (سداسية الشباب ومؤتمر الفارابي). أُغلق البحث المتكرر ورُفع لمصطفى.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-141",
        "related_domains": ["khalfelhadth.com", "almasalah.com", "modeg.gov.iq"],
        "related_urls": [
            "https://khalfelhadth.com/159381",
            "https://almasalah.com/archives/145291",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-142",
        "item_number": 142,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "رقما خدمات بوابة أور (552/455 بتاريخ 6 آذار 2025 و603 بتاريخ 24 أيار 2025).",
        "reason_ar": "7 صيغ بحث ويب لم تُظهر نصاً بالرقمين أو التاريخين المحددين؛ ما ظهر أرقام محيطة (591 إلكترونية و457 ورقية، ثم 637 بتموز 2025).",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-142",
        "related_domains": ["arabkhabar.com", "files.cdn-files-a.com", "ur.gov.iq"],
        "related_urls": [
            "https://www.arabkhabar.com/tag/%D8%A8%D9%88%D8%A7%D8%A8%D8%A9-%D8%A3%D9%88%D8%B1-%D8%A7%D9%84%D8%A5%D9%84%DA%A9%D8%AA%D8%B1%D9%88%D9%86%DB%8C%D8%A9",
            "https://files.cdn-files-a.com/uploads/4873141/normal_6866b34571145.pdf",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-143",
        "item_number": 143,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "وعد إعداد مسودة قانون الوزارة خلال ثلاثة أشهر (وموعد متابعة نصف كانون الثاني 2027).",
        "reason_ar": "3 جولات بحث لم تُظهر أي نص يذكر أجل الثلاثة أشهر؛ الموثق خطة المائة يوم وتوجيه الإسراع بإرسال المسودة بلا أجل محدد.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-143",
        "related_domains": ["ninanews.com", "klyoum.com", "ina.iq"],
        "related_urls": [
            "https://ninanews.com/website/News/Details?Key=1329934",
            "https://www.klyoum.com/u/GK12HL",
            "https://ina.iq/en/politics/53038-al-halbousi-and-the-minister-of-digital-economy-and-governance-discuss-the-ministrys-role-in-supporting-reform-path.html",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-144",
        "item_number": 144,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "صيغة «25 قسماً وأكثر من 75 شعبة» ونسبتها إلى شفق نيوز والساعة في تغطية مؤتمر هيام الياسري.",
        "reason_ar": "الأصل مؤكد (مؤتمر 27 تشرين الأول وريل رسمي ورقم 950)، لكن وحدة عدّ الأقسام/الشعب ونقل شفق والساعة بلا نص مقروء.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-144",
        "related_domains": ["facebook.com", "shafaq.com", "alssaa.com"],
        "related_urls": [
            "https://www.facebook.com/reel/1757653035318235/",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-146",
        "item_number": 146,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "نص قرار مجلس الوزراء 590 لسنة 2026 وتفاصيل نقل الشركة العامة للأنظمة الإلكترونية بملاكاتها وعدد التشكيلات.",
        "reason_ar": "نص القرار غير منشور، وموقع حكومي (tcm.mot.gov.iq) بتاريخ 15 كانون الأول 2026 ما زال يصف الشركة تابعة لوزارة الصناعة والمعادن.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-146",
        "related_domains": ["tcm.mot.gov.iq", "nabdapp.com", "ninanews.com", "cabinet.iq", "modeg.gov.iq"],
        "related_urls": [
            "https://tcm.mot.gov.iq/?article=1165",
            "https://nabdapp.com/t/180132592-a2b608",
            "https://ninanews.com/website/News/Details?Key=1329934",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-147",
        "item_number": 147,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "رقم «133 صفحة» لدراسة الجدوى ونسبة فكرة إنشاء الوزارة إلى علي الزيدي على لسان الدراجي.",
        "reason_ar": "لا يوجد نص مقروء بالرقم 133 أو بنسبة الفكرة للزيدي؛ تصريحات الدراجي الموثقة تشير لبدء العمل منذ سنة ونصف قبل تشكيل الحكومة.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-147",
        "related_domains": ["kalimaiq.com", "ina.iq", "klyoum.com"],
        "related_urls": [
            "https://kalimaiq.com/news/details/74017",
            "https://ina.iq/ar/economie/278346-.html",
            "https://www.klyoum.com/u/GK12HL",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-148",
        "item_number": 148,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "رقم «حوالي أربعة آلاف موظف وباحث» وخوف تهميش البحث غير سريع الربح وقضية 261/اتحادية/2026.",
        "reason_ar": "لم يظهر نص مقروء للرقم أو لرقم القضية أو لصيغة خوف التهميش؛ الموثق هو رفض النقل دون الامتيازات وردّ الدراجي بحفظ المخصصات.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-148",
        "related_domains": ["tareeqashaab.com", "ina.iq"],
        "related_urls": [
            "https://www.tareeqashaab.com/index.php/newspaper-articles/37254-al-dd-36-alsnt-92-alkhmys-29-tshryn-alawl-2026",
            "https://ina.iq/ar/economie/278346-.html",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-149",
        "item_number": 149,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "إثبات غياب إجراء نزاع الدفع في النص الكامل للـ28 مادة من نظام تنظيم التجارة الإلكترونية رقم 4 لسنة 2025.",
        "reason_ar": "النص الكامل في عدد الوقائع 4818 غير مقروء إلكترونياً رغم ثلاث قرائن مستقلة (المغزى وMondaq وLegal 500 والتآخي) تؤيد غياب الإجراء.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-149",
        "related_domains": ["altaakhi.net", "legal500.com", "almaghza.com", "moj.gov.iq"],
        "related_urls": [
            "https://altaakhi.net/2026/11/304364/",
            "https://www.legal500.com/intelligence/iraq/corporate-commercial-law/iraq's-new-e-commerce-regulation",
            "https://almaghza.com/law/iraq/",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-150",
        "item_number": 150,
        "video_slug": "digital-economy-ministry",
        "status": "unresolved_category_b",
        "claim_ar": "الشطر السببي الحرفي لحجة المؤيدين: «بقاء الملفات متوزعة بلا وزير وبلا ميزانية مستقلة هو اللي شلّ الربط بين الدوائر».",
        "reason_ar": "المصادر الموثقة (الصباح وiTach Denmark) تتحدث عن تشتت المسؤوليات والصلاحيات، لا عن الصيغة السببية الحرفية المنسوبة للمؤيدين.",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-150",
        "related_domains": ["alsabaah.iq", "itach.dk"],
        "related_urls": [
            "https://alsabaah.iq/139941-.html",
            "https://itach.dk/analysis-2026-012/",
        ],
        "updated_at": "2026-12-17",
    },
    {
        "id": "round36-item-278",
        "item_number": 278,
        "video_slug": "digital-economy-ministry",
        "status": "single_source_pending",
        "claim_ar": "خبر تشكيل لجنة برئاسة وزارة الاقتصاد الرقمي لتدقيق أعداد المنتسبين ومطابقة بياناتهم مع البطاقة الوطنية الموحدة.",
        "reason_ar": "مصدر وحيد عبر مجمّع nabd.com ناقلاً عن شبكة الساعة دون رقم قرار أو بيان رسمي أو وكالة ثانية مستقلة (أُعيد التحقق ببنود 279–284).",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-278",
        "related_domains": ["nabd.com", "alssaa.com"],
        "related_urls": [
            "https://nabd.com/s/182341453-85b470/%D9%83%D8%B4%D9%81-%D9%88%D8%B2%D9%8A%D8%B1-%D8%A7%D9%84%D8%AF%D9%88%D9%84%D8%A9-%D9%85%D8%AD%D9%85%D8%AF-%D8%B3%D9%85%D8%B9%D8%A7%D9%86%D8%8C-%D9%81%D9%8A-%D9%85%D9%82%D8%A7%D8%A8%D9%84%D8%A9-%D8%AA%D9%84%D9%81%D8%B2%D9%8A%D9%88%D9%86%D9%8A%D8%A9%D8%8C-%D8%B9%D9%86-%D9%82%D8%B1%D8%A7%D8%B1-%D9%84%D9%85%D8%AC%D9%84%D8%B3-%D8%A7%D9%84%D9%88%D8%B2%D8%B1%D8%A7%D8%A1-%D8%A8%D8%AA%D8%B4%D9%83%D9%8A%D9%84-%D9%84%D8%AC%D9%86%D8%A9-%D8%A8%D8%B1%D8%A6%D8%A7%D8%B3%D8%A9-%D9%88%D8%B2%D8%A7%D8%B1%D8%A9-%D8%A7%D9%84%D8%A7%D9%82%D8%AA%D8%B5%D8%A7%D8%AF-%D8%A7%D9%84%D8%B1%D9%82%D9%85%D9%8A-%D9%84%D8%AA%D8%AF%D9%82%D9%8A%D9%82-%D8%A3%D8%B9%D8%AF%D8%A7%D8%AF-%D8%A7%D9%84%D9%85%D9%86%D8%AA%D8%B3%D8%A8%D9%8A%D9%86-%D9%81%D9%8A-%D8%A7%D9%84%D9%88%D8%B2%D8%A7%D8%B1%D8%A7%D8%AA-%D9%88%D8%A7%D9%84%D8%A3%D8%AC%D9%87%D8%B2%D8%A9-%D8%A7%D9%84%D8%A3%D9%85%D9%86%D9%8A%D8%A9%D8%8C-%D8%A8%D9%85%D8%A7-%D9%81%D9%8A%D9%87%D8%A7-%D8%A7%D9%84%D8%AD%D8%B4%D8%AF-%D8%A7%D9%84%D8%B4%D8%B9%D8%A8%D9%8A-%D9%88%D9%88%D8%B2%D8%A7%D8%B1%D8%AA%D8%A7",
        ],
        "updated_at": "2026-12-17",
    },
]

NEGATIVE_SEARCHES_DATA = [
    {
        "domain": "cabinet.iq",
        "query_scope_ar": "بحث site:cabinet.iq عن نص قرار مجلس الوزراء 590 لسنة 2026 والسحابة الوطنية وأرقام خدمات بوابة أور.",
        "result_ar": "لم يرجع أي نص منشور لقرار 590 أو أرقام الخدمات على موقع الأمانة العامة لمجلس الوزراء.",
        "video_slug": "digital-economy-ministry",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-280",
        "searched_at": "2026-12-17",
    },
    {
        "domain": "parliament.iq",
        "query_scope_ar": "بحث site:parliament.iq عن نص القرار النيابي رقم 76 الخاص باستحداث الوزارة.",
        "result_ar": "لم يرجع أي نص منشور للقرار النيابي 76 على موقع مجلس النواب العراقي.",
        "video_slug": "digital-economy-ministry",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-280",
        "searched_at": "2026-12-17",
    },
    {
        "domain": "modeg.gov.iq",
        "query_scope_ar": "بحث site:modeg.gov.iq عن الهيكل التنظيمي والدوائر والتشكيلات والهوية البصرية/الشعار.",
        "result_ar": "الموقع ينشر الأخبار الرسمية للوزارة، لكن البحث عن الهيكل التنظيمي والشعار لم يرجع نتائج منشورة بعد.",
        "video_slug": "digital-economy-ministry",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-146",
        "searched_at": "2026-12-17",
    },
    {
        "domain": "moj.gov.iq",
        "query_scope_ar": "بحث site:moj.gov.iq عن النص الكامل لنظام تنظيم التجارة الإلكترونية في الوقائع العراقية العدد 4818.",
        "result_ar": "توفّر العدد 4847 (تعليمات مكتب رئيس الوزراء 1/2025)، بينما لم يُظهر البحث النص الكامل للعدد 4818 بصيغة مقروءة.",
        "video_slug": "digital-economy-ministry",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-149",
        "searched_at": "2026-12-17",
    },
    {
        "domain": "ur.gov.iq",
        "query_scope_ar": "بحث عن أرشيف عداد الخدمات على ur.gov.iq بتاريخ 6 آذار 2025 (552/455 خدمة).",
        "result_ar": "لم يرجع أي نص مؤرشف يثبت الرقمين 552/455 بالتاريخ المحدد.",
        "video_slug": "digital-economy-ministry",
        "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-142",
        "searched_at": "2026-12-17",
    },
]

# URL-less domain proof summaries from verification-round36.md (for non-negative items without explicit URLs)
URLLESS_DOMAIN_NOTES: dict[str, tuple[str, str, list[str]]] = {
    "stripe.com": (
        "verified",
        "قائمة البلدان المدعومة في سترايب تؤكد أن العراق غير مدرج كبلد تاجر مدعوم.",
        ["videos/iraq-digital-govt/verification-round36.md#item-64", "videos/iraq-digital-govt/verification-round36.md#item-280"],
    ),
    "cbi.iq": (
        "discovery_domain",
        "الاستراتيجية الوطنية للشمول المالي 2025–2029 (ملحق التشخيص الوطني 2024): 95% من العراقيين يستخدمون النقد.",
        ["videos/iraq-digital-govt/verification-round36.md#item-213"],
    ),
    "constituteproject.org": (
        "discovery_domain",
        "نص الدستور العراقي المؤيِّد لمادة عدم فرض الضرائب إلا بقانون.",
        ["videos/iraq-digital-govt/verification-round36.md#item-179", "videos/iraq-digital-govt/verification-round36.md#item-280"],
    ),
    "mof.gov.iq": (
        "discovery_domain",
        "تقارير وزارة المالية العراقية (In-Year 2025) وحسابات الدولة والإيرادات غير النفطية.",
        ["videos/iraq-digital-govt/verification-round36.md#item-280"],
    ),
    "cabinet.iq": (
        "negative_search",
        "بحث site: عن قرار مجلس الوزراء 590 والسحابة الوطنية وأرقام خدمات بوابة أور — بلا نتيجة منشورة.",
        ["videos/iraq-digital-govt/verification-round36.md#item-280"],
    ),
    "parliament.iq": (
        "negative_search",
        "بحث site: عن نص القرار النيابي 76 لاستحداث الوزارة — بلا نتيجة منشورة.",
        ["videos/iraq-digital-govt/verification-round36.md#item-280"],
    ),
    "ur.gov.iq": (
        "negative_search",
        "بوابة أور للخدمات الإلكترونية — بحث أرشيف آذار 2025 عن رقمي 552/455 بلا نتيجة مقروءة.",
        ["videos/iraq-digital-govt/verification-round36.md#item-142"],
    ),
    "marsad.app": (
        "discovery_domain",
        "مرجع رصد التغطيات الإخبارية لجلسات موازنة 2027.",
        ["videos/iraq-digital-govt/verification-round36.md#item-159"],
    ),
    "finaloop.com": (
        "discovery_domain",
        "مرجع مقارن لهوامش ربح التجارة الإلكترونية للمقارنة القطاعية.",
        ["videos/iraq-digital-govt/verification-round36.md#item-169"],
    ),
    "eightx.co": (
        "discovery_domain",
        "مرجع مقارن لهوامش التجارة الإلكترونية للمقارنة القطاعية.",
        ["videos/iraq-digital-govt/verification-round36.md#item-169"],
    ),
    "sandoog.net": (
        "discovery_domain",
        "مرجع اقتصادي للتحليل المالي والتجارة الإلكترونية.",
        ["videos/iraq-digital-govt/verification-round36.md#item-170"],
    ),
    "investpromo.gov.iq": (
        "discovery_domain",
        "الهيئة الوطنية للاستثمار — مرجع قانوني واستثماري لتدرّج القوانين والقرارات.",
        ["videos/iraq-digital-govt/verification-round36.md#item-179"],
    ),
    "files.cdn-files-a.com": (
        "unresolved_category_b",
        "مضيف ملفات PDF خارجي غير رسمي ورد في سياق البحث عن خدمات بوابة أور.",
        ["videos/iraq-digital-govt/verification-round36.md#item-142"],
    ),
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
        tier = "tier_2_wire_or_research" if domain in {"stripe.com", "qi.iq", "fib.iq", "asiapay.iq", "zaincash.iq", "aman.exchange", "speedtest.net", "radar.cloudflare.com", "iaict.iq"} else "tier_3_secondary_media"
        return "tech-fintech", tier
    if domain in REGIONAL_MEDIA_DOMAINS:
        return "regional-media", "tier_3_secondary_media"
    if domain in SOCIAL_PLATFORM_DOMAINS:
        return "social-platform", "tier_4_social_or_aggregator"
    # Default: Iraqi media (channels, newspapers, portals)
    if "صحيفة" in raw_type or "وكالة" in raw_type:
        return "iraqi-media", "tier_2_wire_or_research"
    return "iraqi-media", "tier_3_secondary_media"


def parse_verification_log(log_path: pathlib.Path) -> tuple[dict[int, dict[str, Any]], dict[str, list[dict[str, Any]]]]:
    """Parse numbered items and build a domain -> list of citation dicts index."""
    text = log_path.read_text(encoding="utf-8")
    item_pattern = re.compile(r"^(\d+)\.\s+\*\*(.*?)\*\*(.*?)(?=^\d+\.\s+\*\*|^## |\Z)", re.M | re.S)
    items: dict[int, dict[str, Any]] = {}
    domain_citations: dict[str, list[dict[str, Any]]] = {}

    unresolved_item_nums = {141, 142, 143, 144, 146, 147, 148, 149, 150}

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
        elif num == 278:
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
                    "verification_ref": f"videos/iraq-digital-govt/verification-round36.md#item-{num}",
                    "verified_at": "2026-12-17",
                }
            )

    return items, domain_citations


def parse_legacy_markdown(md_text: str) -> tuple[list[dict[str, Any]], dict[str, int]]:
    """Parse legacy plan/مصادر.md into raw records and return migration stats."""
    records: list[dict[str, Any]] = []
    stats = {
        "raw_table_rows": 0,
        "raw_bullet_rows": 0,
        "legacy_entries_before_inst": 0,
        "institutional_reference_rows": 0,
    }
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


def build_catalog(md_text: str, log_path: pathlib.Path) -> tuple[dict[str, Any], dict[str, int]]:
    raw_records, stats = parse_legacy_markdown(md_text)
    log_items, domain_citations = parse_verification_log(log_path)

    merged: dict[str, dict[str, Any]] = {}
    aliases_by_target: dict[str, set[str]] = {"facebook.com": {"fb.com"}}
    duplicates_merged = 0
    www_stripped = 0
    aliases_moved = 0
    split_added = 0

    for rec in raw_records:
        raw_dom = rec["raw_domain"].strip().lower()
        if raw_dom.startswith("www."):
            www_stripped += 1
        dom = normalize_domain(raw_dom)
        if not dom or not DOMAIN_RE.match(dom):
            continue
        if rec["section"] == "bullet_split":
            split_added += 1
        if dom == "fb.com":
            aliases_moved += 1
            aliases_by_target.setdefault("facebook.com", set()).add("fb.com")
            continue
        if dom in merged:
            duplicates_merged += 1
            # Keep richer usage note if existing is generic bulk note
            if "أضافها مصطفى بقائمة" in merged[dom]["raw_usage"] and "أضافها مصطفى بقائمة" not in rec["raw_usage"]:
                merged[dom]["raw_usage"] = rec["raw_usage"]
            continue
        merged[dom] = rec

    # Ensure log-discovered domains (ur.gov.iq, files.cdn-files-a.com) are registered
    log_added = 0
    for extra_dom in ("ur.gov.iq", "files.cdn-files-a.com"):
        if extra_dom not in merged:
            log_added += 1
            merged[extra_dom] = {
                "raw_domain": extra_dom,
                "paren_name": "",
                "raw_type": "",
                "raw_usage": "",
                "section": "log_audit",
                "lineno": 0,
            }

    sources: list[dict[str, Any]] = []
    for dom in sorted(merged.keys()):
        rec = merged[dom]
        beat, tier = classify_beat_and_tier(dom, rec.get("raw_type", ""))

        # Determine clean institution name
        if dom in INSTITUTION_NAMES:
            inst_name = INSTITUTION_NAMES[dom]
        elif rec.get("paren_name"):
            inst_name = rec["paren_name"]
        elif rec.get("raw_type") and rec["raw_type"] != "وسيلة إعلام عراقية":
            inst_name = rec["raw_type"]
        else:
            inst_name = f"{dom} ({BEAT_LABELS_AR[beat]})"

        # Collect matching citations from verification-round36.md (exact host or subdomain when not a separate record)
        cits: list[dict[str, Any]] = []
        seen_cit_keys: set[tuple[str, str]] = set()
        for host, host_cits in domain_citations.items():
            if host == dom or (host.endswith("." + dom) and host not in merged):
                for c in host_cits:
                    key = (c["url"], c["verification_ref"])
                    if key not in seen_cit_keys:
                        seen_cit_keys.add(key)
                        cits.append(dict(c))

        # Special case: stripe.com verified via stripe.com/global in item 64
        if dom == "stripe.com" and not cits:
            cits.append(
                {
                    "claim_ar": "قائمة البلدان المدعومة في سترايب (stripe.com/global) تؤكد أن العراق غير مدرج كبلد تاجر مدعوم.",
                    "url": "https://stripe.com/global",
                    "status": "verified",
                    "video_slug": "digital-economy-ministry",
                    "verification_ref": "videos/iraq-digital-govt/verification-round36.md#item-64",
                    "verified_at": "2026-12-17",
                }
            )

        # Collect verification_refs from raw_usage + citations
        ver_refs: set[str] = set()
        for c in cits:
            if c.get("verification_ref"):
                ver_refs.add(c["verification_ref"])
        for m_item in re.finditer(r"بند(?:ا|َي)?\s+(\d+)(?:\s+و(\d+))?", rec.get("raw_usage", "")):
            ver_refs.add(f"videos/iraq-digital-govt/verification-round36.md#item-{m_item.group(1)}")
            if m_item.group(2):
                ver_refs.add(f"videos/iraq-digital-govt/verification-round36.md#item-{m_item.group(2)}")

        # Determine status, primary_url, proof_summary_ar
        verified_cits = [c for c in cits if c["status"] == "verified"]
        if dom in URLLESS_DOMAIN_NOTES and not verified_cits:
            st, note, extra_refs = URLLESS_DOMAIN_NOTES[dom]
            status = st
            proof_summary_ar = note
            ver_refs.update(extra_refs)
            primary_url = cits[0]["url"] if cits else (f"https://{dom}" if status == "discovery_domain" else None)
            if status == "verified" and not primary_url:
                primary_url = f"https://{dom}"
        elif verified_cits:
            status = "verified"
            primary_url = verified_cits[0]["url"]
            # Prefer specific legacy usage if not generic/bare pointer, else citation claim
            raw_u = rec.get("raw_usage", "").strip()
            if (
                raw_u
                and "أضافها مصطفى بقائمة" not in raw_u
                and not raw_u.startswith("تحقق سكربت الوزارة")
            ):
                proof_summary_ar = raw_u
            else:
                proof_summary_ar = verified_cits[0]["claim_ar"]
        elif cits:
            # Has citations, all unresolved or single_source_pending
            status = cits[0]["status"]
            primary_url = cits[0]["url"]
            proof_summary_ar = cits[0]["claim_ar"]
        else:
            status = "discovery_domain"
            primary_url = f"https://{dom}"
            raw_u = rec.get("raw_usage", "").strip()
            if raw_u and "أضافها مصطفى بقائمة" not in raw_u:
                proof_summary_ar = raw_u
            elif rec.get("section") == "institutional":
                proof_summary_ar = raw_u or f"مرجع دولي/مؤسسي معتمد للتحقق المقارن ({inst_name})."
            else:
                proof_summary_ar = f"مصدر بحث معتمد من قائمة مصطفى (2026-11-10) ضمن فئة {BEAT_LABELS_AR[beat]}."

        # Video slugs
        v_slugs: set[str] = set(UPCOMING_VIDEO_DOMAIN_MAP.get(dom, []))
        if cits or ver_refs or rec.get("section") in {"table", "bullet", "bullet_split"}:
            if "أضافها مصطفى بقائمة" not in rec.get("raw_usage", "") or cits:
                v_slugs.add("digital-economy-ministry")

        sources.append(
            {
                "domain": dom,
                "aliases": sorted(aliases_by_target.get(dom, set())),
                "institution_name": inst_name,
                "beat": beat,
                "reliability_tier": tier,
                "status": status,
                "primary_url": primary_url,
                "proof_summary_ar": proof_summary_ar,
                "updated_at": CATALOG_UPDATED_AT,
                "video_slugs": sorted(v_slugs),
                "verification_refs": sorted(ver_refs),
                "citations": cits,
            }
        )

    catalog = {
        "schema_version": "1.0.0",
        "updated_at": CATALOG_UPDATED_AT,
        "editorial_rules": EDITORIAL_RULES,
        "sources": sources,
        "unresolved_claims": UNRESOLVED_CLAIMS_DATA,
        "negative_searches": NEGATIVE_SEARCHES_DATA,
    }

    report = {
        "legacy_entries_before_inst": stats["legacy_entries_before_inst"],
        "institutional_reference_rows": stats["institutional_reference_rows"],
        "duplicates_merged": duplicates_merged,
        "www_stripped": www_stripped,
        "aliases_moved": aliases_moved,
        "split_rows_created": split_added,
        "log_audit_added": log_added,
        "final_domain_count": len(sources),
        "verified_domain_count": sum(1 for s in sources if s["status"] == "verified"),
        "verified_citation_count": sum(
            1 for s in sources for c in s["citations"] if c["status"] == "verified"
        ),
    }
    return catalog, report


def _md_escape(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ").strip()


def render_markdown(catalog: dict[str, Any]) -> str:
    sources = catalog["sources"]
    unresolved = catalog["unresolved_claims"]
    negatives = catalog["negative_searches"]

    total = len(sources)
    verified_count = sum(1 for s in sources if s["status"] == "verified")
    discovery_count = sum(1 for s in sources if s["status"] == "discovery_domain")
    neg_count = sum(1 for s in sources if s["status"] == "negative_search")
    pending_count = sum(
        1 for s in sources if s["status"] in {"unresolved_category_b", "single_source_pending"}
    )
    verified_cits = sum(
        1 for s in sources for c in s["citations"] if c["status"] == "verified"
    )

    lines: list[str] = [
        "# مصادر — السجل التحريري الموحّد للدومينات",
        "",
        "> **تنبيه مرجعي:** الملف المعياري المعتمد آلياً هو [`plan/sources.json`](./sources.json) "
        "المُدقّق بمخطط [`plan/sources.schema.json`](./sources.schema.json). "
        "يُعاد توليد هذا الملف حتمياً عبر الأمر `python3 plan/sources_tool.py generate-markdown` — لا تُعدّله يدوياً.",
        "",
        "## القواعد التحريرية المعتمدة",
        "",
    ]

    for rule in catalog["editorial_rules"]:
        lines.append(f"- {rule['rule_ar']}")

    lines.extend(
        [
            "",
            "## ملخص السجل",
            "",
            "| المؤشر | العدد |",
            "|--------|-------|",
            f"| إجمالي الدومينات الموحّدة (بدون تكرار أو `www.`) | {total} |",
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
    )

    beat_order = [
        "official-gov",
        "legal-gazette",
        "international-org",
        "news-agency",
        "academic-research",
        "tech-fintech",
        "regional-media",
        "iraqi-media",
        "social-platform",
    ]

    for beat in beat_order:
        group = [s for s in sources if s["beat"] == beat]
        if not group:
            continue
        lines.extend(
            [
                f"### {BEAT_LABELS_AR[beat]} (`{beat}` — {len(group)})",
                "",
                "| الدومين | الجهة / المؤسسة | الموثوقية | الحالة | الرابط الرئيسي | ملخص الإثبات / نطاق الاستخدام |",
                "|---------|-----------------|-----------|--------|----------------|-------------------------------|",
            ]
        )
        for s in group:
            dom_disp = f"`{s['domain']}`"
            if s["aliases"]:
                dom_disp += " (بدائل: " + "، ".join(f"`{a}`" for a in s["aliases"]) + ")"
            tier_disp = TIER_LABELS_AR[s["reliability_tier"]]
            status_disp = STATUS_LABELS_AR[s["status"]]
            url_disp = f"[رابط]({s['primary_url']})" if s.get("primary_url") else "—"
            lines.append(
                f"| {dom_disp} | {_md_escape(s['institution_name'])} | {tier_disp} | "
                f"{status_disp} | {url_disp} | {_md_escape(s['proof_summary_ar'])} |"
            )
        lines.append("")

    lines.extend(
        [
            "## البنود غير المحسومة والمصادر الوحيدة قيد التحقق (مُستثناة من وصف يوتيوب)",
            "",
            "| البند | الحالة | الادعاء قيد التدقيق | سبب عدم الحسم | المرجع |",
            "|-------|--------|---------------------|---------------|--------|",
        ]
    )
    for u in unresolved:
        lines.append(
            f"| #{u['item_number']} | {STATUS_LABELS_AR[u['status']]} | "
            f"{_md_escape(u['claim_ar'])} | {_md_escape(u['reason_ar'])} | `{u['verification_ref']}` |"
        )

    lines.extend(
        [
            "",
            "## سجلات البحث السلبي الموثّقة (Negative Searches)",
            "",
            "| الدومين | نطاق البحث | النتيجة | المرجع | التاريخ |",
            "|---------|------------|---------|--------|---------|",
        ]
    )
    for n in negatives:
        lines.append(
            f"| `{n['domain']}` | {_md_escape(n['query_scope_ar'])} | "
            f"{_md_escape(n['result_ar'])} | `{n['verification_ref']}` | {n['searched_at']} |"
        )

    lines.append("")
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
    source_md = pathlib.Path(args.input_md)
    log_path = pathlib.Path(args.log)
    out_json = pathlib.Path(args.output)

    md_text = source_md.read_text(encoding="utf-8")
    catalog, report = build_catalog(md_text, log_path)
    out_json.write_text(
        json.dumps(catalog, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )

    print("Migration complete:")
    for k, v in report.items():
        print(f"  {k}: {v}")
    return 0


def cmd_generate_markdown(args: argparse.Namespace) -> int:
    catalog = json.loads(pathlib.Path(args.catalog).read_text(encoding="utf-8"))
    rendered = render_markdown(catalog)
    out_md = pathlib.Path(args.output)
    out_md.write_text(rendered, encoding="utf-8")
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


def render_metadata_sources_block(catalog: dict[str, Any]) -> str:
    """Deterministically compile the verified institutional sources block for dist/metadata_seo.md."""
    verified_urls: dict[str, set[str]] = {}
    for src in catalog["sources"]:
        if src["status"] != "verified":
            continue
        for cit in src["citations"]:
            if cit["status"] == "verified" and not is_bare_homepage_url(cit.get("url")):
                verified_urls.setdefault(src["domain"], set()).add(cit["url"])

    lines = ["### المصادر الموثّقة (كل رابط وما يثبته تحديداً)"]
    for domain, url, label, desc in METADATA_CURATED_SPECS:
        clean_url = strip_tracking_params(url)
        if is_generic_index_url(clean_url):
            raise ValueError(f"Curated metadata URL is a bare/generic index page: {clean_url}")
        if has_tracking_params(url):
            raise ValueError(f"Curated metadata URL contains tracking parameters: {url}")
        if url not in verified_urls.get(domain, set()):
            raise ValueError(
                f"Curated metadata URL not found as verified citation in plan/sources.json: {domain} -> {url}"
            )
        leaks = find_export_audit_leaks(desc)
        if leaks:
            raise ValueError(f"Curated metadata description contains QA leak ({leaks}): {desc}")
        lines.append(f"- **{label}:** `{clean_url}` — {desc}")
    lines.append(
        "- **التراخيص البصرية:** جميع الصور والرموز المستخدمة في الحلقة مرخّصة تجارياً "
        "أو متاحة للاستخدام المفتوح وفق سياسات مصادرها الأصلية."
    )
    return "\n".join(lines)


def parse_timestamp_mmss(ts: str) -> int:
    """Parse MM:SS or HH:MM:SS chapter timestamp into integer seconds."""
    parts = ts.strip().split(":")
    if len(parts) == 2:
        mm, ss = int(parts[0]), int(parts[1])
        if mm < 0 or not (0 <= ss < 60):
            raise ValueError(f"Invalid MM:SS timestamp: {ts!r}")
        return mm * 60 + ss
    if len(parts) == 3:
        hh, mm, ss = int(parts[0]), int(parts[1]), int(parts[2])
        if hh < 0 or not (0 <= mm < 60) or not (0 <= ss < 60):
            raise ValueError(f"Invalid HH:MM:SS timestamp: {ts!r}")
        return hh * 3600 + mm * 60 + ss
    raise ValueError(f"Unsupported timestamp format: {ts!r}")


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
    """Return (end_seconds, end_srt_timestamp_str) for the final cue in an SRT/VTT file."""
    text = srt_path.read_text(encoding="utf-8")
    matches = list(_SRT_CUE_END_RE.finditer(text))
    if not matches:
        raise ValueError(f"No subtitle cue timestamps found in {srt_path}")
    last = matches[-1]
    eh, em, es, ems = int(last.group(5)), int(last.group(6)), int(last.group(7)), int(last.group(8))
    end_sec = eh * 3600 + em * 60 + es + ems / 1000.0
    end_srt = f"{eh:02d}:{em:02d}:{es:02d},{ems:03d}"
    return end_sec, end_srt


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
            raise ValueError(
                f"Chapter {ch_idx:02d} anchor pattern {pattern!r} not found in {srt_path}"
            )
        if len(matched_secs) > 1:
            raise ValueError(
                f"Chapter {ch_idx:02d} anchor pattern {pattern!r} is ambiguous "
                f"({len(matched_secs)} matches) in {srt_path}"
            )
        sec = matched_secs[0]
        if ch_idx == 1 and sec != 0:
            raise ValueError(
                f"Chapter 01 anchor must start at 00:00, got {format_timestamp_mmss(sec)} in {srt_path}"
            )
        if sec <= prev_sec:
            raise ValueError(
                f"Chapter {ch_idx:02d} resolved non-monotonically: "
                f"{format_timestamp_mmss(sec)} <= {format_timestamp_mmss(prev_sec)}"
            )
        prev_sec = sec
        resolved.append((format_timestamp_mmss(sec), title_ar))

    return tuple(resolved)


def extract_chapters_from_metadata(meta_text: str) -> list[dict[str, Any]]:
    """Extract chapter entries (`MM:SS` & `HH:MM:SS`) from the `### الفصول الزمنية (Chapters)` section of metadata_seo.md."""
    try:
        from pipeline.episode import parse_chapters_from_markdown

        return parse_chapters_from_markdown(meta_text)
    except ImportError:
        pass
    m_sec = re.search(r"### الفصول الزمنية \(Chapters\)(.*?)(?=\n### |\n---\n|\n## |\Z)", meta_text, re.S)
    if not m_sec:
        return []
    chapters: list[dict[str, Any]] = []
    for idx, m in enumerate(_CHAPTER_LINE_RE.finditer(m_sec.group(1)), start=1):
        ts_str = m.group(1).strip()
        title_ar = m.group(2).strip()
        chapters.append(
            {
                "index": idx,
                "timestamp": ts_str,
                "start_seconds": parse_timestamp_mmss(ts_str),
                "title": title_ar,
                "title_ar": title_ar,
            }
        )
    return chapters


def render_metadata_chapters_block(
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> str:
    """Deterministically render the `### الفصول الزمنية (Chapters)` Markdown block."""
    lines = ["### الفصول الزمنية (Chapters)"]
    for ts_str, title_ar in chapters:
        lines.append(f"- `{ts_str}` {title_ar}")
    return "\n".join(lines)


def render_chapters_txt(
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> str:
    """Render YouTube/delivery-ready plain-text `chapters.txt` (`MM:SS Title`)."""
    return "\n".join(f"{ts_str} {title_ar}" for ts_str, title_ar in chapters) + "\n"


def validate_chapter_sync(
    meta_path: pathlib.Path,
    srt_path: pathlib.Path | None = None,
    manifest_path: pathlib.Path | None = None,
    expected_chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> list[str]:
    """Validate chapter monotonicity, canonical sync, SRT timeline bounds, and manifest parity."""
    errors: list[str] = []
    if not meta_path.exists():
        return [f"Metadata file not found for chapter sync: {meta_path}"]

    meta_text = meta_path.read_text(encoding="utf-8")
    chapters = extract_chapters_from_metadata(meta_text)
    if not chapters:
        return [f"{meta_path}: missing or empty `### الفصول الزمنية (Chapters)` section"]

    if len(chapters) != len(expected_chapters):
        errors.append(
            f"{meta_path}: expected {len(expected_chapters)} chapters, found {len(chapters)}"
        )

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
                f"{meta_path}: chapter {idx} title not concise "
                f"({word_count} words, {len(title_ar)} chars; max {MAX_CHAPTER_TITLE_WORDS} words / "
                f"{MAX_CHAPTER_TITLE_CHARS} chars): {title_ar!r}"
            )

    expected_block = render_metadata_chapters_block(expected_chapters)
    if expected_block not in meta_text:
        errors.append(
            f"{meta_path}: chapter block is out of sync with canonical CANONICAL_CHAPTERS. "
            "Run: python3 plan/sources_tool.py sync-chapters"
        )

    srt_end_sec: float | None = None
    srt_end_str: str | None = None
    if srt_path is not None:
        if not srt_path.exists():
            errors.append(f"Caption SRT file not found for chapter sync: {srt_path}")
        else:
            try:
                srt_end_sec, srt_end_str = parse_srt_end_seconds(srt_path)
            except ValueError as exc:
                errors.append(str(exc))
            else:
                last_ch_sec = seconds[-1]
                if last_ch_sec >= srt_end_sec:
                    errors.append(
                        f"Chapter timeline drift: last chapter ({chapters[-1]['timestamp']} = {last_ch_sec}s) "
                        f">= final SRT end time ({srt_end_str} = {srt_end_sec:.3f}s) in {srt_path}"
                    )

    if manifest_path is not None:
        if not manifest_path.exists():
            errors.append(f"Localization manifest not found for chapter sync: {manifest_path}")
        else:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            m_chapters = manifest.get("chapters", [])
            if len(m_chapters) != len(chapters):
                errors.append(
                    f"{manifest_path}: chapter count ({len(m_chapters)}) != {meta_path} ({len(chapters)})"
                )
            else:
                for idx, (mc, mdc) in enumerate(zip(m_chapters, chapters), start=1):
                    if mc.get("timestamp") != mdc["timestamp"] or mc.get("start_seconds") != mdc["start_seconds"]:
                        errors.append(
                            f"{manifest_path}: chapter {idx} timestamp drift "
                            f"({mc.get('timestamp')}/{mc.get('start_seconds')}s) vs "
                            f"{meta_path} ({mdc['timestamp']}/{mdc['start_seconds']}s)"
                        )
                    if mc.get("title_ar") != mdc["title_ar"]:
                        errors.append(
                            f"{manifest_path}: chapter {idx} title_ar drift vs {meta_path}"
                        )
            if srt_end_str is not None:
                cap_sync = manifest.get("captions_sync", {})
                if isinstance(cap_sync, dict) and cap_sync.get("last_timestamp"):
                    if cap_sync["last_timestamp"] != srt_end_str:
                        errors.append(
                            f"{manifest_path}: captions_sync.last_timestamp ({cap_sync['last_timestamp']}) "
                            f"!= {srt_path} end ({srt_end_str})"
                        )

    return errors


def sync_chapters_to_files(
    meta_path: pathlib.Path,
    srt_path: pathlib.Path | None = None,
    manifest_path: pathlib.Path | None = None,
    chapters_txt_path: pathlib.Path | None = None,
    chapters: tuple[tuple[str, str], ...] = CANONICAL_CHAPTERS,
) -> list[dict[str, Any]]:
    """Deterministically sync canonical chapters into metadata_seo.md, localization_manifest.json, and chapters.txt."""
    if srt_path is not None and srt_path.exists():
        srt_end_sec, srt_end_str = parse_srt_end_seconds(srt_path)
        last_sec = parse_timestamp_mmss(chapters[-1][0])
        if last_sec >= srt_end_sec:
            raise ValueError(
                f"Cannot sync chapters: last chapter ({chapters[-1][0]} = {last_sec}s) "
                f">= SRT end ({srt_end_str} = {srt_end_sec:.3f}s)"
            )
    else:
        srt_end_str = None

    block = render_metadata_chapters_block(chapters)
    meta_text = meta_path.read_text(encoding="utf-8")
    pattern = re.compile(
        r"### الفصول الزمنية \(Chapters\).*?(?=\n\n### |\n### |\n---\n|\n## |\Z)",
        re.S,
    )
    if not pattern.search(meta_text):
        raise ValueError(f"Chapters heading not found in {meta_path}")
    updated_meta = pattern.sub(lambda _: block, meta_text, count=1)
    meta_path.write_text(updated_meta, encoding="utf-8")

    structured: list[dict[str, Any]] = [
        {
            "index": idx,
            "timestamp": ts_str,
            "start_seconds": parse_timestamp_mmss(ts_str),
            "title_ar": title_ar,
        }
        for idx, (ts_str, title_ar) in enumerate(chapters, start=1)
    ]

    if manifest_path is not None and manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        existing_en = {
            c.get("index"): c.get("title_en")
            for c in manifest.get("chapters", [])
            if isinstance(c, dict)
        }
        synced_manifest_chapters: list[dict[str, Any]] = []
        for entry in structured:
            item = dict(entry)
            if existing_en.get(entry["index"]):
                item["title_en"] = existing_en[entry["index"]]
            synced_manifest_chapters.append(item)
        manifest["chapters"] = synced_manifest_chapters
        if srt_end_str is not None and isinstance(manifest.get("captions_sync"), dict):
            manifest["captions_sync"]["last_timestamp"] = srt_end_str
        manifest_path.write_text(
            json.dumps(manifest, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    if chapters_txt_path is not None:
        chapters_txt_path.parent.mkdir(parents=True, exist_ok=True)
        chapters_txt_path.write_text(render_chapters_txt(chapters), encoding="utf-8")

    return structured


def cmd_sync_chapters(args: argparse.Namespace) -> int:
    meta_path = pathlib.Path(args.metadata)
    srt_path = pathlib.Path(args.srt) if args.srt else None
    manifest_path = pathlib.Path(args.manifest) if args.manifest else None
    chapters_txt_path = pathlib.Path(args.chapters_txt) if args.chapters_txt else None
    try:
        chapters_to_sync = (
            resolve_chapters_from_srt(srt_path)
            if getattr(args, "from_srt", False) and srt_path is not None
            else CANONICAL_CHAPTERS
        )
        synced = sync_chapters_to_files(
            meta_path=meta_path,
            srt_path=srt_path,
            manifest_path=manifest_path,
            chapters_txt_path=chapters_txt_path,
            chapters=chapters_to_sync,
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
    catalog = json.loads(pathlib.Path(args.catalog).read_text(encoding="utf-8"))
    meta_path = pathlib.Path(args.metadata)
    block = render_metadata_sources_block(catalog)
    text = meta_path.read_text(encoding="utf-8")

    if not VERIFIED_SOURCES_SECTION_RE.search(text):
        print(f"ERROR: Verified sources heading not found in {meta_path}", file=sys.stderr)
        return 1
    updated = VERIFIED_SOURCES_SECTION_RE.sub(lambda _: block, text, count=1)

    ch_pattern = re.compile(
        r"### الفصول الزمنية \(Chapters\).*?(?=\n\n### |\n### |\n---\n|\n## |\Z)",
        re.S,
    )
    if ch_pattern.search(updated):
        ch_block = render_metadata_chapters_block(CANONICAL_CHAPTERS)
        updated = ch_pattern.sub(lambda _: ch_block, updated, count=1)

    meta_path.write_text(updated, encoding="utf-8")
    print(
        f"Synced {len(METADATA_CURATED_SPECS)} verified deep institutional sources "
        f"and {len(CANONICAL_CHAPTERS)} canonical chapters into {meta_path}"
    )
    return 0


def cmd_export_youtube(args: argparse.Namespace) -> int:
    catalog = json.loads(pathlib.Path(args.catalog).read_text(encoding="utf-8"))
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


def cmd_lint(args: argparse.Namespace) -> int:
    schema_path = pathlib.Path(args.schema).resolve()
    catalog_path = pathlib.Path(args.catalog).resolve()
    md_path = pathlib.Path(args.markdown)
    errors: list[str] = []

    # 1. Run check-jsonschema if available
    check_bin = shutil.which("check-jsonschema")
    if check_bin:
        proc = subprocess.run(
            [check_bin, "--schemafile", str(schema_path), "--", str(catalog_path)],
            capture_output=True,
            text=True,
            timeout=DEFAULT_SCHEMA_CHECK_TIMEOUT,
        )
        if proc.returncode != 0:
            errors.append(f"check-jsonschema failed:\n{proc.stdout}\n{proc.stderr}")
    else:
        errors.append("check-jsonschema binary not found in PATH")

    catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    sources = catalog.get("sources", [])

    # 2. Check uniqueness, normalization, www., HTTPS URLs
    seen_domains: set[str] = set()
    all_registered: set[str] = set()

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

        if src.get("status") == "verified":
            purl = src.get("primary_url")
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

        ps_leaks = find_qa_leaks(src.get("proof_summary_ar", ""))
        if ps_leaks:
            errors.append(
                f"sources[{idx}] ({dom}): proof_summary_ar leaks internal QA notes ({', '.join(ps_leaks)}): "
                f"{src.get('proof_summary_ar', '')[:90]}"
            )

        for c_idx, cit in enumerate(src.get("citations", [])):
            curl_any = cit.get("url")
            if isinstance(curl_any, str) and has_tracking_params(curl_any):
                errors.append(
                    f"sources[{idx}].citations[{c_idx}] ({dom}): citation URL contains tracking query param: {curl_any}"
                )
            if isinstance(curl_any, str) and has_unencoded_non_ascii(curl_any):
                errors.append(
                    f"sources[{idx}].citations[{c_idx}] ({dom}): citation URL contains unencoded non-ASCII characters: {curl_any}"
                )
            if cit.get("status") == "verified":
                curl = cit.get("url")
                if not isinstance(curl, str) or not HTTPS_RE.match(curl):
                    errors.append(f"sources[{idx}].citations[{c_idx}] ({dom}): verified citation missing https:// url")
                elif is_bare_homepage_url(curl):
                    errors.append(
                        f"sources[{idx}].citations[{c_idx}] ({dom}): verified citation uses bare domain root URL: {curl}"
                    )
                if not cit.get("claim_ar", "").strip():
                    errors.append(f"sources[{idx}].citations[{c_idx}] ({dom}): verified citation missing claim_ar")
                else:
                    c_leaks = find_qa_leaks(cit["claim_ar"])
                    if c_leaks:
                        errors.append(
                            f"sources[{idx}].citations[{c_idx}] ({dom}): verified citation leaks internal QA notes "
                            f"({', '.join(c_leaks)}): {cit['claim_ar'][:90]}"
                        )
                if is_unresolved_ref(cit.get("verification_ref")):
                    errors.append(
                        f"sources[{idx}].citations[{c_idx}] ({dom}): unresolved Category B/pending ref "
                        f"marked as verified: {cit.get('verification_ref')}"
                    )

    # 3. Check markdown sync and zero leaked QA lines in مصادر.md
    if md_path.exists():
        expected_md = render_markdown(catalog)
        actual_md = md_path.read_text(encoding="utf-8")
        if actual_md != expected_md:
            errors.append(
                f"{md_path} is out of sync with {catalog_path}. Run: python3 plan/sources_tool.py generate-markdown"
            )
        # Check main catalog body (before governance tables) for any QA leaks
        catalog_body = actual_md.split("## البنود غير المحسومة", 1)[0]
        for lineno, line in enumerate(catalog_body.splitlines(), 1):
            leaks = find_qa_leaks(line)
            if leaks:
                errors.append(f"{md_path}:{lineno}: leaked internal QA note ({', '.join(leaks)}): {line[:90]}")
    else:
        errors.append(f"Markdown file not found: {md_path}")

    # 4. Validate dist/metadata_seo.md verified sources (deep URLs, zero QA leaks, zero Category B facts)
    meta_path = pathlib.Path(args.metadata) if getattr(args, "metadata", None) else DEFAULT_METADATA
    if meta_path.exists():
        meta_text = meta_path.read_text(encoding="utf-8")
        m_leaks = find_export_audit_leaks(meta_text)
        if m_leaks:
            errors.append(f"{meta_path}: leaked internal QA note(s): {', '.join(m_leaks)}")
        for label, pat in METADATA_FORBIDDEN_CAT_B_PATTERNS:
            if pat.search(meta_text):
                errors.append(f"{meta_path}: unresolved Category B claim stated as fact ({label})")
        for promise_hit in find_unproduced_date_promises(meta_text):
            errors.append(f"{meta_path}: {promise_hit}")
        engagement_path = meta_path.parent / "engagement_kit.md"
        if engagement_path.exists():
            eng_text = engagement_path.read_text(encoding="utf-8")
            for promise_hit in find_unproduced_date_promises(eng_text):
                errors.append(f"{engagement_path}: {promise_hit}")
        loc_manifest_path = (
            pathlib.Path(getattr(args, "manifest", None))
            if getattr(args, "manifest", None)
            else meta_path.parent / "localization_manifest.json"
        )
        if loc_manifest_path.exists():
            loc_text = loc_manifest_path.read_text(encoding="utf-8")
            for promise_hit in find_unproduced_date_promises(loc_text):
                errors.append(f"{loc_manifest_path}: {promise_hit}")
        m_sec = VERIFIED_SOURCES_SECTION_RE.search(meta_text)
        if not m_sec:
            errors.append(f"{meta_path}: missing verified sources section")
        else:
            sec_urls = URL_RE.findall(m_sec.group(1))
            if not sec_urls:
                errors.append(f"{meta_path}: verified sources section contains no HTTPS URLs")
            for u in sec_urls:
                clean_u = u.rstrip("`.,;:)")
                if is_bare_homepage_url(clean_u):
                    errors.append(f"{meta_path}: bare domain-root URL in verified sources: {clean_u}")
                elif is_generic_index_url(clean_u):
                    errors.append(f"{meta_path}: generic bare index URL in verified sources: {clean_u}")
                if has_tracking_params(clean_u):
                    errors.append(f"{meta_path}: referral tracking parameter in verified sources: {clean_u}")
                if has_unencoded_non_ascii(clean_u):
                    errors.append(f"{meta_path}: unencoded non-ASCII URL in verified sources: {clean_u}")

        # 4b. Validate chapter-timestamp sync with canonical chapters, SRT timeline, and localization manifest
        srt_arg = getattr(args, "srt", None)
        manifest_arg = getattr(args, "manifest", None)
        srt_path = pathlib.Path(srt_arg) if srt_arg else (DEFAULT_AR_SRT if DEFAULT_AR_SRT.exists() else None)
        manifest_path = (
            pathlib.Path(manifest_arg)
            if manifest_arg
            else (DEFAULT_LOCALIZATION_MANIFEST if DEFAULT_LOCALIZATION_MANIFEST.exists() else None)
        )
        errors.extend(
            validate_chapter_sync(
                meta_path=meta_path,
                srt_path=srt_path,
                manifest_path=manifest_path,
            )
        )

    # 4. Scan verification log if provided
    missing_log_domains: list[str] = []
    if args.log:
        log_path = pathlib.Path(args.log)
        if not log_path.exists():
            errors.append(f"Log file not found: {log_path}")
        else:
            log_domains = scan_log_domains(log_path)
            for h in sorted(log_domains):
                if not is_domain_covered(h, all_registered):
                    missing_log_domains.append(h)
            if missing_log_domains:
                errors.append(
                    f"Unregistered domains in {log_path} ({len(missing_log_domains)}): "
                    + ", ".join(missing_log_domains)
                )

    if errors:
        for e in errors:
            print(f"ERROR: {e}", file=sys.stderr)
        return 1

    print(
        f"OK: {len(sources)} unique domains, 0 duplicates, 0 www. prefixes, "
        f"schema valid, markdown in sync"
        + (f", 0 unregistered domains in {args.log}" if args.log else "")
    )
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Shuhra editorial source catalog CLI")
    sub = parser.add_subparsers(dest="command", required=True)

    p_mig = sub.add_parser("migrate", help="One-time migration from legacy مصادر.md and verification log")
    p_mig.add_argument("--input-md", default=str(DEFAULT_MARKDOWN), help="Path to legacy مصادر.md")
    p_mig.add_argument("--log", default=str(DEFAULT_LOG), help="Path to verification-round36.md")
    p_mig.add_argument("--output", default=str(DEFAULT_CATALOG), help="Output path for sources.json")
    p_mig.set_defaults(func=cmd_migrate)

    p_gen = sub.add_parser("generate-markdown", help="Deterministically regenerate plan/مصادر.md")
    p_gen.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to sources.json")
    p_gen.add_argument("--output", default=str(DEFAULT_MARKDOWN), help="Output path for مصادر.md")
    p_gen.set_defaults(func=cmd_generate_markdown)

    p_yt = sub.add_parser("export-youtube", help="Export verified citations only for YouTube descriptions")
    p_yt.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to sources.json")
    p_yt.add_argument("--video", default=None, help="Filter by video slug")
    p_yt.set_defaults(func=cmd_export_youtube)

    p_sync = sub.add_parser(
        "sync-metadata",
        help="Deterministically sync verified deep institutional sources and canonical chapters into dist/metadata_seo.md",
    )
    p_sync.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to sources.json")
    p_sync.add_argument("--metadata", default=str(DEFAULT_METADATA), help="Path to dist/metadata_seo.md")
    p_sync.set_defaults(func=cmd_sync_metadata)

    p_ch = sub.add_parser(
        "sync-chapters",
        help="Deterministically sync canonical 14 chapters into dist/metadata_seo.md, localization_manifest.json, and optional chapters.txt",
    )
    p_ch.add_argument("--metadata", default=str(DEFAULT_METADATA), help="Path to dist/metadata_seo.md")
    p_ch.add_argument("--srt", default=str(DEFAULT_AR_SRT), help="Path to dist/captions.ar.srt for timeline validation")
    p_ch.add_argument("--manifest", default=str(DEFAULT_LOCALIZATION_MANIFEST), help="Path to dist/localization_manifest.json")
    p_ch.add_argument("--chapters-txt", default=None, help="Optional output path for plain-text chapters.txt")
    p_ch.add_argument(
        "--from-srt",
        action="store_true",
        help="Dynamically resolve chapter timestamps from spoken Arabic anchors in --srt",
    )
    p_ch.set_defaults(func=cmd_sync_chapters)

    p_lint = sub.add_parser("lint", help="Validate schema, normalization, sync, chapter timeline, and optional verification log")
    p_lint.add_argument("--schema", default=str(DEFAULT_SCHEMA), help="Path to sources.schema.json")
    p_lint.add_argument("--catalog", default=str(DEFAULT_CATALOG), help="Path to sources.json")
    p_lint.add_argument("--markdown", default=str(DEFAULT_MARKDOWN), help="Path to مصادر.md")
    p_lint.add_argument("--metadata", default=str(DEFAULT_METADATA), help="Path to dist/metadata_seo.md")
    p_lint.add_argument("--srt", default=None, help="Optional SRT path for chapter-vs-caption timeline check")
    p_lint.add_argument("--manifest", default=None, help="Optional localization_manifest.json path for 1:1 chapter sync check")
    p_lint.add_argument("--log", default=None, help="Optional verification log to scan for missed domains")
    p_lint.set_defaults(func=cmd_lint)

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
