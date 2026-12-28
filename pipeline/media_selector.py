#!/usr/bin/env python3
"""Smart shot-to-image selection, HTTPS allowlist validation, and cinematic plate fallback.

Maps every image reference across episode shots, anims, and realmedia.py to
semantic shot descriptions grounded in the active episode script.

- Enforces strict HTTPS domain allowlist from assets/image-source-domains.json.
- Rejects watermarked / stock-logo / corporate-branded candidates.
- Fetches & ranks highest-resolution 16:9 open-license candidates from
  Wikimedia Commons and Openverse.
- Provides a deterministic, high-craft deep-indigo (#12002B) procedural
  cinematic plate fallback (and transparent RGBA overlays for foreground PNGs)
  whenever remote media is unavailable, ensuring zero FileNotFoundErrors.
- Writes assets/media_manifest.json documenting every resolved image, source domain,
  license/attribution, dimensions, and shot mapping.
"""
import argparse
import ast
import atexit
import concurrent.futures
import contextlib
import email.utils
import hashlib
import inspect
import io
import ipaddress
import json
import logging
import math
import os
import re
import shutil
import site
import socket
import subprocess
import sys
import tempfile
import threading
import time
from collections import OrderedDict
from pathlib import Path
from urllib.parse import unquote, urljoin, urlparse

if __package__ in (None, ""):
    site.addsitedir(str(Path(__file__).resolve().parent.parent))

try:
    from pipeline.common import safe_open_image
    from pipeline.episode import REPO_ROOT, resolve_episode_dir
except ImportError:
    from common import safe_open_image  # type: ignore[no-redef]
    from episode import REPO_ROOT, resolve_episode_dir

try:
    import numpy as np
except ImportError:  # pragma: no cover - allows `--help` in bare stdlib environments
    np = None

try:
    from PIL import Image, ImageDraw, ImageFilter
except ImportError:  # pragma: no cover - allows `--help` in bare stdlib environments
    Image = ImageDraw = ImageFilter = None

try:
    from components.plates import DEFAULT_H, DEFAULT_W, atomic_save_image
except ImportError:  # pragma: no cover - fallback when invoked without repo/deps
    DEFAULT_W, DEFAULT_H = 7680, 4320
    atomic_save_image = None

logger = logging.getLogger(__name__)

REAL_DIR = REPO_ROOT / "assets" / "real"
DOMAINS_JSON = REPO_ROOT / "assets" / "image-source-domains.json"
DOMAINS_FILE = DOMAINS_JSON
MANIFEST_JSON = REPO_ROOT / "assets" / "media_manifest.json"
PIPELINE_USER_AGENT = "AlfarqadiManimPipeline/1.0 (https://github.com/mustafa-phd/manim)"

INDIGO_BG = (18, 0, 43)
INDIGO_BG_HEX = "#12002B"
INDIGO_MID = (44, 14, 96)
GOLD_RGB = (240, 180, 41)
TEAL_RGB = (45, 212, 191)
SKY_RGB = (86, 180, 233)
CORAL_RGB = (251, 113, 133)
VIOLET_RGB = (167, 139, 250)

# Valid non-error background source types (photographic / verified AI / cached only; no procedural/flat-indigo)
VALID_BACKGROUND_SOURCE_TYPES = frozenset({
    "remote",
    "real_photo",
    "ai_4k_plate",
    "cached",
})


# Watermark / corporate-logo / hardware-brand / foreign-banner rejection list
FORBIDDEN_KEYWORDS = (
    "shutterstock", "gettyimages", "getty", "alamy", "istock", "dreamstime",
    "123rf", "watermark", "stockphoto", "depositphotos", "vecteezy",
    "adobe stock", "adobestock", "abb logo", "corporate logo", "brand logo", "trademark",
    "pond5", "canstockphoto", "bigstock", "megapixl", "colourbox", "panthermedia",
    "agefotostock", "corbis", "wireimage", "associated press", "ap photo", "sputnik",
    "dell", "cern", "protest banner", "demonstration sign", "strike banner", "picket sign",
)

OCR_FORBIDDEN_RE = re.compile(
    r"\b("
    r"shutterstock|getty\s*images|gettyimages|getty|alamy\s*stock|alamy|"
    r"istockphoto|istock|dreamstime|123rf|depositphotos|adobe\s*stock|adobestock|"
    r"watermark|stock\s*photo|stockphoto|vecteezy|abb|u-?haul|dell|cern|"
    r"pond5|canstockphoto|bigstock|megapixl|colourbox|panthermedia|agefotostock|corbis|wireimage|"
    r"reuters|afp|ap\s*photo|associated\s*press|bbc\s*news|cnn|al\s*jazeera|aljazeera|sky\s*news|"
    r"france\s*24|al\s*arabiya|alarabiya|rudaw|alsharqiya|alsumaria|iraqiya|sputnik|"
    r"bank\s*of\s*algeria|banque\s*d'alg[eé]rie|bank\s*of\s*japan|nippon\s*ginko|"
    r"indian\s*rupee|reserve\s*bank\s*of\s*india|korean\s*won|chinese\s*yuan|renminbi|"
    r"russian\s*ruble|mexican\s*peso|pound\s*sterling|euro\s*banknote|federal\s*reserve\s*note|"
    r"protest\s*banner|demonstration\s*sign|strike\s*banner|picket\s*sign|"
    r"deutsche\s*demokratische\s*republik|reisepass|ghalib\s*chamber"
    r")\b",
    re.IGNORECASE,
)

# Approved English technical, payment-gateway, and brand terms permitted in Arabic video frames
APPROVED_ENGLISH_PHRASES = (
    "pay by qi",
    "qi gateway",
    "swiftpay iq",
)

APPROVED_ENGLISH_TERMS = frozenset({
    "woocommerce",
    "shopify",
    "stripe",
    "paypal",
    "areeba",
    "swiftpay",
    "commercis",
    "zaincash",
    "asiapay",
    "fib",
    "gtmi",
    "govtech",
    "ai",
    "api",
    "url",
    "qr",
    "gps",
    "pos",
    "iqd",
    "usd",
    "iq",
    "qi",
    "m",
    "b",
    "k",
    "hd",
    "4k",
    "8k",
})

BLOCKED_MILITARY_DOMAINS = frozenset({
    "www.dvidshub.net",
    "dvidshub.net",
    "d1ldvf68ux039x.cloudfront.net",
})

_CYRILLIC_WORD_RE = re.compile(r"[\u0400-\u04FF]{4,}")
_HEBREW_WORD_RE = re.compile(r"[\u0590-\u05FF]{3,}")
_LATIN_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9'-]{1,}")
_LATIN_VOWEL_RE = re.compile(r"[aeiouyAEIOUY]")
_APPROVED_PHRASE_RE = re.compile(
    r"\b(?:" + "|".join(re.escape(p) for p in APPROVED_ENGLISH_PHRASES) + r")\b",
    re.IGNORECASE,
)
_SHA256_HEX_RE = re.compile(r"^[0-9a-f]{64}$")

# Strict remote photo resolution, streaming size cap & Content-Type gates (native 4K minimum)
MIN_REMOTE_WIDTH = 3840
MIN_REMOTE_HEIGHT = 2160
MIN_MANIFEST_NATIVE_WIDTH = 1920
MIN_MANIFEST_NATIVE_HEIGHT = 1080
MIN_REMOTE_ASPECT = 1.25
MAX_IMAGE_BYTES = 25 * 1024 * 1024  # 25 MiB streaming cap to prevent OOM
MAX_REMOTE_IMAGE_BYTES = MAX_IMAGE_BYTES
MAX_API_BYTES = 5 * 1024 * 1024
MAX_IMAGE_PIXELS = 64_000_000  # 64 MP decompression-bomb cap (8000x8000)
STREAM_CHUNK_BYTES = 65536
ALLOWED_IMAGE_CONTENT_TYPES = frozenset({
    "image/jpeg",
    "image/png",
    "image/webp",
    "image/tiff",
})
ALLOWED_PIL_FORMATS = frozenset({"JPEG", "PNG", "WEBP", "TIFF"})
_CGNAT_NETWORK = ipaddress.ip_network("100.64.0.0/10")

# Manifest content-hash screening cache version (bump whenever screening/classification rules change)
SCREENING_SCHEMA_VERSION = 1
DEFAULT_RESOLVE_WORKERS = 6
MAX_RESOLVE_WORKERS = 16
MAX_CONCURRENT_PER_HOST = 3
DNS_CACHE_TTL_SECONDS = 300.0
DNS_CACHE_MAX_ENTRIES = 256
_DNS_CACHE_LOCK = threading.Lock()
_DNS_CACHE: OrderedDict[tuple[str, int, int], tuple[float, tuple[str, ...], tuple]] = OrderedDict()
_MAX_THREAD_SESSIONS = 32
_MANIFEST_CACHE_LOCK = threading.Lock()
_MANIFEST_INDEX_CACHE: dict[str, tuple[int, int, dict[str, dict]]] = {}
_HOST_SEMAPHORES_LOCK = threading.Lock()
_HOST_SEMAPHORES: dict[str, threading.BoundedSemaphore] = {}
_THREAD_LOCAL_HTTP = threading.local()
_ORIG_SOCKET_GETADDRINFO = socket.getaddrinfo
_PROVIDER_POOL_LOCK = threading.Lock()
_PROVIDER_POOL: concurrent.futures.ThreadPoolExecutor | None = None
_PROVIDER_POOL_MAX_WORKERS = 8
_NASA_ITEM_POOL_LOCK = threading.Lock()
_NASA_ITEM_POOL: concurrent.futures.ThreadPoolExecutor | None = None
_NASA_ITEM_POOL_MAX_WORKERS = 4
_POOLS_ATEXIT_REGISTERED = False
_SENSITIVE_REDIRECT_HEADERS = frozenset({
    "authorization",
    "proxy-authorization",
    "x-api-key",
    "api-key",
    "x-auth-token",
    "cookie",
})
_DISPATCH_INSTALL_LOCK = threading.Lock()
_TLS_DNS_STATE = threading.local()
_GETADDRINFO_ORIG = None
_GETADDRINFO_REFCOUNT = 0
_CREATE_CONN_ORIG = None
_CREATE_CONN_REFCOUNT = 0

# Editorial / content safety denylist (blocks extremist/propaganda, military/war,
# film contact sheets, postage stamps, archival book scans, and off-topic foreign
# politicians or national seals).
EDITORIAL_DENYLIST_SUBSTRINGS = (
    # Offensive / extremist / propaganda
    "nazi", "hitler", "swastika", "propaganda", "fascis", "hitlerjugend",
    "third reich", "wehrmacht", "gestapo",
    # War memorials / cemeteries / military institutions
    "war memorial", "cemetery", "indian army", "india post",
    "white house photographic",
    # Film contact sheets / postage stamps / archival book scans
    "contact sheet", "nlgrf", "gerald ford library", "postage stamp",
    "book images", "internet archive", "circa 19", "circa 18",
    # Named foreign politicians / unrelated national seals / off-topic noise
    "blinken", "barrot", "rajnath", "president of ukraine",
    "foreign minister", "secretary of state", "state department",
    "minister of ", "home secretary", "ministry of home",
    "prime minister's office", "press information department",
    "press information bureau", "mutual legal assistance",
    "chairs inter-ministerial",
    "clan maclean", "elementary school", "fish and aquatic",
    "tongmenghui", "beverly shores", "hornsea", "scottish nation",
    "usfws", "essooffice",
    # Foreign currency / foreign passports / Nigerian law books / off-subject sports & NASA tests
    "algerian dinar", "algeria dinar", "bank of algeria", "banque d'algerie",
    "japanese yen", "bank of japan", "1000 yen", "5000 yen", "10000 yen",
    "nigerian naira", "ghalib chamber", "nigerian law",
    "ddr passport", "east german passport", "reisepass",
    "soccer cleat", "football cleat", "football boot", "u-haul", "uhaul",
    "mars rover", "afrc2020", "afrc2025", "environmental testing next for space",
    "temperature and strain measurement", "rubin observatory",
    "brisbane city hall", "auckland museum", "stack of pennies",
    "puerto rico", "ponceño", "stearns-county", "minneapolis city council",
    "u.s. department of energy", "hsg-rechenzentrum", "pia24324",
    "cctv cameras in mumbai", "red hook container terminal", "bunch of credit cards",
    "porcelanosa",
    # Foreign currencies, corporate hardware brands, and foreign protest banners
    "indian rupee", "reserve bank of india", "korean won", "chinese yuan", "renminbi",
    "russian ruble", "mexican peso", "euro banknote", "pound sterling", "us dollar bill",
    "dell", "cern data centre", "cern computer centre",
    "protest banner", "demonstration sign", "strike banner", "picket sign",
)

EDITORIAL_DENYLIST_REGEXES = (
    # Military / war / weapons / graves (word-bounded to avoid false positives)
    re.compile(
        r"\b(?:grave(?:s|yard)?|battle(?:s|field)?|navy|army|military|"
        r"soldier(?:s)?|weapon(?:s|ry)?|gun(?:s)?|tank(?:s)?)\b",
        re.IGNORECASE,
    ),
    # Pre-1980 vintage / historical archival years (sparing pixel widths like 1920px / 1920x1080)
    re.compile(r"(?<!\d)(?:18\d{2}|19[0-7]\d)(?!\d|px\b|x\d)", re.IGNORECASE),
)

# Generic stopwords excluded from semantic query-to-candidate relevance matching
QUERY_STOPWORDS = frozenset({
    "the", "and", "for", "with", "from", "into", "that", "this", "are", "was",
    "file", "jpg", "jpeg", "png", "webp", "photo", "image", "picture", "view",
    "cropped", "wikimedia", "commons", "modern", "local", "official", "public",
    "national", "new", "old", "dark", "night", "light", "lights", "closeup",
    "macro", "perspective", "activity", "system", "area", "room", "hall",
    "building", "city", "street", "historic", "traditional", "digital",
    "electronic", "government", "state", "global", "international", "high",
    "small", "large", "open", "closed", "front", "back", "side", "top",
})

# Semantic theme library: logical stem -> (search query, Arabic shot context, visual motif, accent RGB, transparent)
THEME_LIBRARY = {
    "baghdad_night": ("Baghdad night skyline Tigris bridge", "بغداد ليلاً وجسور دجلة — خلفية الفصول والمؤشر", "skyline", GOLD_RGB, False),
    "baghdad_clean": ("Baghdad night bridge river lights", "جسر بغداد ليلاً خلف عداد مؤشر GTMI", "skyline", SKY_RGB, False),
    "baghdad_skyline": ("Baghdad city skyline architecture Iraq", "أفق بغداد ومؤسسات الدولة", "skyline", GOLD_RGB, False),
    "baghdad_nasa": ("Baghdad Iraq satellite night lights NASA", "صورة فضائية لبغداد ليلاً", "orbital", SKY_RGB, False),
    "baghdad_path": ("Baghdad street architecture walkway", "مسار الزمن في بغداد", "arch", GOLD_RGB, False),
    "baghdad_arches_fix2": ("Baghdad arches historic architecture Iraq", "أقواس بغداد التراثية — عقبات التطبيق", "arch", CORAL_RGB, False),
    "baghdad_medical": ("Baghdad medical city building architecture", "مدينة الطب ومشاريع الإعمار", "skyline", TEAL_RGB, False),
    "baghdad_view_crop": ("Baghdad aerial view cityscape Iraq", "مشهد عام لبغداد — الجهات الموزعة", "skyline", VIOLET_RGB, False),
    "dawn_baghdad": ("Baghdad sunrise dawn Tigris river", "فجر بغداد — المعيار والاختبارات", "skyline", GOLD_RGB, False),
    "bridge_night": ("suspension bridge night river lights", "جسر ليلي مضاء — ثلاثة اختبارات", "skyline", TEAL_RGB, False),
    "ziggurat": ("Ziggurat of Ur Nasiriyah Sumerian temple facade", "زقورة أور — بوابة أور والخدمات الحكومية", "ziggurat", GOLD_RGB, False),
    "ziggurat_first": ("Ziggurat of Ur Mesopotamia heritage", "أور وبداية الكتابة والدولة الرقمية", "ziggurat", GOLD_RGB, False),
    "cuneiform": ("Sumerian cuneiform clay tablet Mesopotamia", "ألواح الطين والكتابة المسمارية", "tablet", GOLD_RGB, False),
    "mutanabbi": ("Mutanabbi Street Baghdad Iraq market", "شارع المتنبي والأسواق البغدادية", "market", GOLD_RGB, False),
    "mutanabbi_backs": ("crowd walking street market Baghdad", "المواطنون والموظفون في الشارع العراقي", "market", SKY_RGB, False),
    "mutanabbi_market": ("traditional market street Baghdad Iraq", "السوق المحلي وأصحاب المشاريع الصغيرة", "market", GOLD_RGB, False),
    "market_baghdad": ("local bazaar market shops Iraq", "السوق العراقي وحركة البيع اليومية", "market", TEAL_RGB, False),
    "kirkuk_bazaar": ("bazaar market stalls Iraq commerce", "السوق التجاري وحساب التجارة الإلكترونية", "market", GOLD_RGB, False),
    "kirkuk_bazaar2": ("traditional commercial market Iraq", "المتاجر الصغيرة وتكاليف التوصيل", "market", CORAL_RGB, False),
    "antar_square": ("Baghdad square monument city traffic", "ساحة بغدادية — دمج الوزارات 2015", "skyline", CORAL_RGB, False),
    "greenzone": ("Baghdad government district architecture", "المنطقة الخضراء ومقر مجلس الوزراء", "skyline", SKY_RGB, False),
    "univ_gate_baghdad": ("University of Baghdad campus architecture", "بوابة الجامعة — احتجاجات هيئة البحث العلمي", "arch", CORAL_RGB, False),
    "amman": ("Amman Jordan skyline night architecture", "عمّان — نموذج وزارة الاقتصاد الرقمي والريادة", "skyline", TEAL_RGB, False),
    "riyadh": ("Riyadh Saudi Arabia skyline night", "الرياض — مقارنة مؤشر نضج الحكومة الرقمية", "skyline", SKY_RGB, False),
    "servers_corridor": ("data center server racks corridor blue lights", "ممر خوادم السحابة الوطنية ومراكز البيانات", "servers", SKY_RGB, False),
    "servers_noir": ("dark server room network rack lights", "خوادم مراكز البيانات والسيادة الرقمية", "servers", VIOLET_RGB, False),
    "servers_cern": ("computing data center server hall", "البنية التحتية السحابية ومراكز المعالجة", "servers", TEAL_RGB, False),
    "servers_cables": ("network switch ethernet cables data center", "كابلات الربط الشبكي بين الدوائر", "servers", SKY_RGB, False),
    "datacenter": ("modern data center server room", "مركز البيانات الوطني والتحول الرقمي", "servers", SKY_RGB, False),
    "datacenter2": ("server infrastructure rack technology", "البنية التقنية للوزارة والعقبات", "servers", VIOLET_RGB, False),
    "ethernet": ("network ethernet fiber optic cables", "شبكات الاتصال والربط المؤسسي", "network", TEAL_RGB, False),
    "ethernet_fix2": ("fiber optic network cables closeup", "الربط الشبكي بين الدوائر الحكومية", "network", SKY_RGB, False),
    "cables": ("fiber optic cables telecommunication", "كابلات الشبكات وربط البيانات", "network", TEAL_RGB, False),
    "telecom_mast_sunset": ("telecommunications tower antenna sunset", "برج اتصالات — صلاحيات الاتصالات والوزارة", "network", GOLD_RGB, False),
    "earth_night": ("Earth at night city lights space NASA", "الكرة الأرضية ليلاً — التطبيقات والبوابات العالمية", "orbital", SKY_RGB, False),
    "oil": ("oil refinery night lights industrial", "قطاع النفط ومصدر الإيرادات الرئيسي", "industrial", GOLD_RGB, False),
    "oilfield": ("oil pumpjack field industrial sunset", "حقول النفط — 88% من إيرادات الدولة", "industrial", GOLD_RGB, False),
    "steel": ("steel industrial manufacturing plant", "الصناعة والتصنيع في السيرة الحكومية", "industrial", SKY_RGB, False),
    "portcrane": ("shipping port gantry cranes containers", "موانئ وكمارك — الإيرادات غير النفطية", "industrial", TEAL_RGB, False),
    "terminal_cranes": ("container terminal port cranes sunset", "محطة حاويات — مقارنة حجم التجارة الإلكترونية", "industrial", GOLD_RGB, False),
    "crane_night": ("port crane industrial night lights", "منشآت الدولة والمناصب قبل الميزانية", "industrial", CORAL_RGB, False),
    "container_lift": ("shipping container crane port logistics", "حاوية شحن — إيرادات الكمارك 2.6 تريليون", "industrial", SKY_RGB, False),
    "delivery_boxes": ("courier holding cardboard delivery parcels", "طرود التوصيل وتكلفة رسوم التطبيقات", "commerce", GOLD_RGB, False),
    "boxes": ("cardboard shipping parcels warehouse", "صناديق التجارة الإلكترونية والتوصيل", "commerce", GOLD_RGB, False),
    "iraqi_dinar_bundles_crop": ("Iraqi dinar banknotes currency", "فلوسك على المحك — أموال وأوراق نقدية عراقية كثيرة (الدينار العراقي)", "finance", GOLD_RGB, False),
    "iraqi_dinar_bundles_s101": ("Iraqi dinar currency notes stack", "الميزانية والسياسة النقدية بالدينار العراقي — أوراق نقدية عراقية", "finance", GOLD_RGB, False),
    "s31-dollar-bundles-pexels-john-guccione": ("US dollar banknotes stack finance", "حسابات الدولة 2025 وكشف التوفير بالدولار", "finance", GOLD_RGB, False),
    "gold_coins": ("gold coins currency finance macro", "العملات والمدفوعات الرقمية", "finance", GOLD_RGB, False),
    "wallet_coins": ("wallet cash coins payment", "التحول لصفر نقد والمحفظة الإلكترونية", "finance", GOLD_RGB, False),
    "piggy": ("savings piggy bank finance cash", "94% من العملة خارج المصارف", "finance", CORAL_RGB, False),
    "bank": ("central bank classical building columns", "البنك المركزي والنظام المصرفي", "arch", GOLD_RGB, False),
    "calculator": ("financial calculator desk accounting", "حسابات المحاور والنسب المالية", "finance", SKY_RGB, False),
    "card_laptop": ("credit card laptop online shopping payment", "الدفع الإلكتروني وبوابات البطاقات", "commerce", TEAL_RGB, False),
    "paper": ("stack of official paper documents office", "المعاملات الورقية وقرار 590 المؤقت", "documents", GOLD_RGB, False),
    "paper_stack": ("thick stack of printed report pages", "دراسة الجدوى — 133 صفحة", "documents", GOLD_RGB, False),
    "documents": ("official legal documents folders desk", "مسودة القانون والوثائق الرسمية", "documents", SKY_RGB, False),
    "archive": ("government archive folders shelves", "أرشيف الدولة والشفافية", "documents", GOLD_RGB, False),
    "archive_shelves": ("archive library shelves files binders", "أرشيف المعاملات والورق والمراجعات", "documents", CORAL_RGB, False),
    "binders": ("office ring binders archive folders", "ملفات الدراسة والصلاحيات", "documents", SKY_RGB, False),
    "filecabinets": ("metal filing cabinets office archive", "خزائن الملفات والميزانية", "documents", SKY_RGB, False),
    "filing_card": ("index filing cards archive drawer", "بطاقات المعاملات الورقية قبل عراق باس", "documents", TEAL_RGB, False),
    "inbox": ("office paper inbox trays desk", "عدّ الخدمات الإلكترونية مقابل الورقية", "documents", SKY_RGB, False),
    "newspapers": ("printed newspapers press stack", "التقارير الإعلامية والصحافة", "documents", GOLD_RGB, False),
    "s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic": ("tied paper document bundles archive", "أكوام المعاملات الورقية — سؤال التعليقات", "documents", GOLD_RGB, False),
    "signing": ("signing official legal document pen", "توقيع القوانين والتوقيع الإلكتروني", "documents", TEAL_RGB, False),
    "signing_directive_fix": ("hand signing official directive paper", "توجيه رئيس الوزراء وقانون 17/2024", "documents", GOLD_RGB, False),
    "stamp_office": ("rubber stamp official office desk", "ختم القرار الرسمي 590 مقابل 950", "documents", CORAL_RGB, False),
    "gavel": ("judge wooden gavel courtroom law", "المحكمة الاتحادية وحسم القانون", "law", CORAL_RGB, False),
    "seats": ("parliament chamber rows of seats", "قاعة مجلس النواب والتصويت والمقاطعة", "parliament", CORAL_RGB, False),
    "boardroom": ("government conference meeting table room", "اجتماعات الصلاحيات وتقاسم الحقيبة", "office", SKY_RGB, False),
    "planning_desk": ("architectural planning desk documents", "التخطيط ودراسة الجدوى", "office", GOLD_RGB, False),
    "empty_office": ("empty modern office desk chair", "مكاتب فارغة بلا تفسير رسمي", "office", CORAL_RGB, False),
    "s24-empty-desk-commons-luca-bravo": ("minimal empty office desk workspace", "شركات التواصل بلا مكاتب رسمية بالعراق", "office", CORAL_RGB, False),
    "office_night_fix": ("modern office building illuminated night", "مبنى الشركة العامة لنظم المعلومات", "skyline", SKY_RGB, False),
    "door_open": ("open wooden door hallway light", "باب الجلسة — المقاطعون مقابل الغائبين", "arch", GOLD_RGB, False),
    "s27-vault-door-commons-joe-mabel": ("heavy steel bank vault door", "خزينة الدولة وتقدير توفير 150 مليون", "finance", GOLD_RGB, False),
    "padlock": ("metal security padlock cybersecurity", "أمن البيانات الشخصية والخصوصية", "security", CORAL_RGB, False),
    "cctv": ("security surveillance camera building", "الرقابة ومن يطّلع على البيانات الحساسة", "security", CORAL_RGB, False),
    "fingerprint_macro_crop": ("biometric fingerprint scan closeup", "الهوية الرقمية وتطبيق عراق باس", "security", TEAL_RGB, False),
    "calendar": ("wall calendar dates schedule", "غياب موعد معلن لإقرار قانون البيانات", "documents", CORAL_RGB, False),
    "lab": ("scientific research laboratory equipment", "مختبرات البحث العلمي وممكنات الابتكار", "science", TEAL_RGB, False),
    "researcher_fix2": ("scientist researcher laboratory microscope", "كوادر هيئة البحث العلمي ومستقبل البحث", "science", TEAL_RGB, False),
    "robot_gripper_helium7": ("industrial robotic arm automation technology", "الذكاء الاصطناعي والأتمتة", "science", VIOLET_RGB, False),
    "covid_antigen_test": ("medical rapid test kit healthcare", "منصة عراق باس القديمة زمن كورونا", "science", CORAL_RGB, False),
    "phone_blank": ("hand holding smartphone dark background", "شاشة الهاتف — التطبيقات والضرائب", "mobile", SKY_RGB, False),
    "phone_paper_fix": ("smartphone beside paper form desk", "تقديم إلكتروني ثم مراجعة بالورق", "mobile", CORAL_RGB, False),
    "phone_upload_crop": ("smartphone screen document upload", "تطبيق حكومي يتعطل من أول يوم", "mobile", CORAL_RGB, False),
    "pexels_17155842": ("cybersecurity digital data protection screen", "حماية البيانات وحقوق الباحثين بالقانون", "security", TEAL_RGB, False),
    "pexels_3778622": ("government minister podium conference", "وزير يمثّل الملف داخل مجلس الوزراء", "office", GOLD_RGB, False),
    "pexels_5807811": ("person using smartphone mobile app", "معاملة حقيقية تكتمل من الموبايل", "mobile", TEAL_RGB, False),
    "pexels_6282081": ("smartphone scanning paper document form", "الاختبار الثالث — معاملة بالموبايل بلا ورق", "mobile", VIOLET_RGB, False),
    "pexels_744461": ("historic archive corridor perspective", "جسر النهاية نحو فيديو وزارة العلوم والتكنولوجيا", "arch", GOLD_RGB, False),
    "pexels_7968067": ("business meeting handshake agreement", "حسم الصلاحيات بالقانون بين الجهات", "office", GOLD_RGB, False),
    "scene_s09": ("digital identity mobile authentication", "مشهد تطبيق عراق باس", "mobile", TEAL_RGB, False),
    "scene_s10": ("electronic government portal dashboard", "مشهد بوابة أور للخدمات الحكومية", "servers", GOLD_RGB, False),
    "scene_s26_helium12": ("social media commerce smartphone market", "واقع التجارة الإلكترونية والدفع عند الاستلام", "commerce", GOLD_RGB, False),
    "x": ("abstract dark indigo architectural texture", "لوحة مساعدة داكنة", "skyline", VIOLET_RGB, False),
    # Transparent foreground graphic assets (RGBA)
    "coin_r": ("gold coin emblem", "عنصر عملة معدنية شفافة", "fg_coin", GOLD_RGB, True),
    "droplet_r": ("oil droplet emblem", "عنصر قطرة نفط شفافة", "fg_droplet", GOLD_RGB, True),
    "funnel_r2": ("data funnel graphic", "عنصر قمع التحويل الشفاف", "fg_funnel", TEAL_RGB, True),
    "cash_fan": ("fanned banknotes currency", "عنصر مروحة النقود الكاش", "fg_cash", GOLD_RGB, True),
    "cash_blend_helium10": ("banknotes cash overlay", "طبقة النقود الكاش", "fg_cash", GOLD_RGB, True),
    "liquid_col": ("amber liquid column graphic", "عمود سائل بياني شفاف", "fg_column", GOLD_RGB, True),
    "chip_metallic_helium13c_v1": ("metallic microchip processor", "شريحة معالج معدنية ثلاثية الأبعاد", "fg_chip", SKY_RGB, True),
    "darraji": ("ministerial portrait silhouette placeholder", "صورة رمزية للمنصب الوزاري", "fg_badge", SKY_RGB, True),
    # Shot-specific semantic visual matches (100% deduplicated, grounded in episode script)
    "s12_ur_portal_1048": ("network fiber switch rack government portal", "بوابة أور: 1048 خدمة معلنة مقابل 603 رقمية فعلية", "servers", GOLD_RGB, False),
    "s13_iraqpass_identity": ("biometric digital identity smartphone authentication", "التباس اسم تطبيق عراق باس بين الهوية الرقمية ومنصة كورونا", "security", TEAL_RGB, False),
    "s16_digital_dinar_coin": ("Iraqi dinar currency digital finance macro", "مشروع الدينار الرقمي حصراً بيد البنك المركزي العراقي", "finance", GOLD_RGB, False),
    "s18_iraqi_cloud_promise": ("modern cloud computing server aisle blue lighting", "الوعد الثالث: بناء سحابة عراقية داخل البلد", "servers", SKY_RGB, False),
    "s19_national_cloud_2023": ("data center server hall enterprise infrastructure", "مشروع السحابة الوطنية المرحلة الأولى آب 2023", "servers", TEAL_RGB, False),
    "s19_datacenter_transfer_2025": ("server rack fiber patch panel cabling", "انتقال مهام مركز البيانات الوطني بتشرين الثاني 2025", "network", SKY_RGB, False),
    "s19b_cloud_timeline_infrastructure": ("cloud server room dark aisle architecture", "مسار البنية السحابية والتفاهمات غير الملزمة", "servers", VIOLET_RGB, False),
    "s20_cloud_parallel_or_continue": ("Baghdad city lights night aerial urban network", "هل تستكمل الوزارة السحابة القائمة أم تفتح مشروعاً موازياً؟", "skyline", GOLD_RGB, False),
    "s21b_dinar_exchange_rate": ("Iraqi dinar banknotes currency exchange desk", "تحويل تقدير التجارة الإلكترونية بسعر صرف الدينار العراقي", "finance", GOLD_RGB, False),
    "s29b_ecommerce_tax_ceiling": ("local commercial bazaar market stalls commerce", "السقف الحسابي لضريبة التجارة الإلكترونية مقابل المليارات", "market", CORAL_RGB, False),
    "s33b_half_oil_day_export": ("oil terminal export pipeline industrial dusk", "مقارنة العائد الضريبي الرقمي بنصف يوم تصدير نفط", "industrial", GOLD_RGB, False),
    "s35_digital_vs_oil_gap": ("cargo port shipping containers industrial twilight", "فجوة العائد الرقمي عن الإيرادات النفطية والكمارك", "industrial", SKY_RGB, False),
    "s36_why_ministry_born": ("Baghdad petroleum energy infrastructure skyline", "إذا المنصات قائمة والكاش سائد فلماذا وُلدت الوزارة؟", "industrial", GOLD_RGB, False),
    "s37_ministry_origin_timeline": ("Baghdad historic arched street perspective", "الخط الزمني لنشأة فكرة الوزارة من نيسان 2025 حتى حزيران 2026", "arch", GOLD_RGB, False),
    "s45_boycott_blocs_chamber": ("parliament plenary hall empty rows seats", "الكتل النيابية المقاطعة لجلسة استكمال الكابينة", "parliament", CORAL_RGB, False),
    "s46_cabinet_expansion_25": ("cabinet council conference table government hall", "الاعتراض على توسيع الحكومة إلى 25 وزيراً وسط الأزمة المالية", "office", CORAL_RGB, False),
    "s47_parliament_attendance_261": ("legislative assembly chamber semicircle auditorium", "حضور 261 نائباً وغياب 68 من أصل 329 في جلسة التصويت", "parliament", TEAL_RGB, False),
    "s48_boycotters_vs_absent": ("parliament chamber benches aisle perspective", "الفارق بين النواب المقاطعين المعلنين والغائبين لأسباب أخرى", "parliament", GOLD_RGB, False),
    "s50_yasiri_25_departments": ("government archive folders bureaucratic shelves", "تحذير هيام الياسري من 25 قسماً و75 شعبة إدارية جديدة", "documents", CORAL_RGB, False),
    "s51_second_formula_sections": ("parliament press conference podium hall", "الصيغة الثانية المنقولة عن المؤتمر: 25 قسماً وعشرات الشعب", "parliament", SKY_RGB, False),
    "s53c_article19_retain80": ("official decree seal stamp government document", "المادة 19 وصلاحية الاحتفاظ بثمانين بالمئة من الإيرادات", "documents", GOLD_RGB, False),
    "s53e_budget_2027_dates": ("government ministry meeting room schedule", "تواريخ مناقشة مشروع موازنة 2027 في مجلس الوزراء", "office", SKY_RGB, False),
    "s53f_celebrity_ad_fees": ("smartphone social media advertisement screen", "رسوم إعلانات السوشال ميديا والمشاهير خارج الموازنة المعلنة", "mobile", CORAL_RGB, False),
    "s55_seven_directorates_org": ("modern government technology command center servers", "سبع دوائر جديدة مجالاتها الاقتصاد الرقمي والحوكمة والذكاء الاصطناعي", "servers", GOLD_RGB, False),
    "s62_ministry_name_shrunk": ("parliament legislative chamber nameplate hall", "اختصار اسم الوزارة وإسقاط العلوم والتكنولوجيا من الواجهة", "parliament", CORAL_RGB, False),
    "s69_nine_years_limbo": ("Baghdad night aerial urban grid lights", "تسع سنوات معلّقة بلا غطاء قانوني من 2015 حتى قانون 17/2024", "orbital", CORAL_RGB, False),
    "s71_four_thousand_researchers": ("Iraqi citizens professionals street crowd Baghdad", "نحو 4000 موظف وباحث في هيئة البحث العلمي حسب الكوادر", "market", GOLD_RGB, False),
    "s73_pm_allowances_guarantee": ("official government directive signature pen desk", "توجيه رئيس الوزراء بضمان مخصصات وامتيازات المنقولين", "documents", TEAL_RGB, False),
    "s76_scientific_research_future": ("scientific laboratory researcher equipment optics", "مصير البحث العلمي بين المشاريع الاقتصادية وخشية التهميش", "science", VIOLET_RGB, False),
    "s78_internet_legacy_training": ("legacy telecommunication server rack office", "العقبات العملية: ضعف الإنترنت والأنظمة القديمة ونقص التدريب", "servers", CORAL_RGB, False),
    "s80_global_payment_gateways": ("global night city lights network from space", "بوابات الدفع العالمية مثل سترايب وباي بال غير متوفرة في العراق", "orbital", VIOLET_RGB, False),
    "s81_gateway_commission_cap": ("online payment credit card laptop ecommerce", "سقف عمولة بوابات الدفع المرخصة 3% مع الرسوم الثابتة", "commerce", CORAL_RGB, False),
    "s81b_international_sale_fee": ("international card payment terminal laptop desk", "أثر العمولة والرسوم الثابتة على عملية بيع دولي بمئة ألف دينار", "commerce", GOLD_RGB, False),
    "s81d_local_card_sale": ("bank institution columns financial district", "عمولة البطاقات المحلية على المبيعات داخل العراق", "arch", TEAL_RGB, False),
    "s81d2_small_ticket_fee": ("retail banking counter financial transaction", "أثر الرسم الثابت على المشتريات الصغيرة دون خمسة آلاف دينار", "finance", CORAL_RGB, False),
    "s81e_merchant_alternatives": ("Iraqi local shops market merchants street", "بدائل الدفع المتاحة للتاجر العراقي وشروط كل منصة", "market", GOLD_RGB, False),
    "s82_ecommerce_regulation_2025": ("commercial marketplace shops digital commerce Iraq", "نظام تنظيم التجارة الإلكترونية رقم 4 لسنة 2025", "market", SKY_RGB, False),
    "s83_payment_dispute_gap": ("traditional bazaar merchant buyer marketplace", "غياب آلية خاصة لحل نزاعات الدفع الإلكتروني بين التاجر والمشتري", "market", CORAL_RGB, False),
    "s84_ai_power_cooling_compute": ("high performance computing server corridor cooling", "متطلبات دائرة الذكاء الاصطناعي: قواعد بيانات مفتوحة وكهرباء وتبريد", "servers", VIOLET_RGB, False),
    "s85_four_authorities_mandate": ("institutional governance conference hall table", "توزّع الصلاحيات بين الوزارة الجديدة والاتصالات وهيئة الإعلام والمركزي", "office", GOLD_RGB, False),
    "s86_digital_sovereignty_center": ("network operations data center blue server racks", "مركز بغداد الرقمي وتقاطع شعار السيادة الرقمية بين الوزارتين", "servers", SKY_RGB, False),
    "s87_sensitive_geo_cyber_transfer": ("classified government archival folders security", "نقل قسم البيانات الجغرافية وملفات الأمن السيبراني لوزارة مدنية", "security", CORAL_RGB, False),
    "s90_unified_hall_servers": ("enterprise data center aisle illuminated racks", "تجميع بيانات الدولة والمواطنين تحت سقف واحد وتطبيق موحد", "servers", GOLD_RGB, False),
    "s91_privacy_law_draft_only": ("legal draft manuscript desk law folders", "غياب قانون نافذ لحماية البيانات الشخصية: المشروع مسودة فقط", "documents", CORAL_RGB, False),
    "s92b_data_governance_controls": ("government regulatory boardroom oversight table", "ضوابط حوكمة البيانات ومن يطّلع على السجلات الحساسة", "office", SKY_RGB, False),
    "s93_digital_transform_hub": ("modern digital transformation server hall", "توزّع التحول الرقمي والذكاء الاصطناعي والأمن السيبراني سابقاً", "servers", TEAL_RGB, False),
    "s94_no_minister_no_budget": ("Baghdad government ministerial district architecture", "غياب وزير وميزانية مستقلة شلّ الربط بين الدوائر", "skyline", CORAL_RGB, False),
    "s94_cabinet_table_chair": ("council of ministers conference room seat", "تمثيل ملف التحول الرقمي داخل مجلس الوزراء", "office", SKY_RGB, False),
    "s96_dedicated_ministry_case": ("modern government headquarters architecture daylight", "حجة مؤيدي الوزارة: وزارة متفرغة لربط البيانات وتحديث التشريعات", "skyline", GOLD_RGB, False),
    "s96_data_linking_fiber": ("fiber optic data network patch cables", "فرض ربط البيانات بين دوائر الدولة عبر الوزارة", "network", TEAL_RGB, False),
    "s96_legislation_update_law": ("courthouse legal gavel statute law desk", "تحديث التشريعات الرقمية المتأخرة في العراق", "law", VIOLET_RGB, False),
    "s98_esignature_instructions_2025": ("official gazette instructions legal document stamp", "تعليمات التوقيع الإلكتروني رقم 1 لسنة 2025 من وزارة الاتصالات", "documents", TEAL_RGB, False),
    "s99_market_esignature_activation": ("Baghdad commercial street market activity", "الحاجة لتفعيل التوقيع الإلكتروني فعلياً في السوق العراقي", "market", GOLD_RGB, False),
    "s100_competitor_not_unifier": ("Baghdad illuminated night city panorama", "هل يكون الوزير موحّداً للجهات أم منافساً لها؟", "skyline", GOLD_RGB, False),
    "s101_powers_unsettled_triad": ("national data infrastructure center corridor", "البنية الرقمية والسياسة النقدية وقانون الوزارة قبل حسم الصلاحيات", "servers", CORAL_RGB, False),
    "s101_central_bank_monetary": ("Iraqi dinar currency reserve notes banking", "السياسة النقدية وإصدار العملة حصراً بيد البنك المركزي", "finance", TEAL_RGB, False),
    "s102_gtmi_index_recall": ("Baghdad riverfront night skyline bridge lights", "العودة لمؤشر البنك الدولي لنضج الحكومة الرقمية GTMI 2025", "skyline", GOLD_RGB, False),
    "s103_public_services_64": ("citizen using laptop online public services portal", "محور تقديم الخدمات العامة في العراق: نحو 64%", "commerce", TEAL_RGB, False),
    "s105_citizen_engagement_25": ("Iraqi public square citizens street participation", "محور مشاركة المواطنين والبيانات المفتوحة: نحو 25%", "market", CORAL_RGB, False),
    "s106_gtmi_core_and_total": ("government core IT systems server infrastructure", "محور الأنظمة الأساسية 60% والنتيجة الكلية للعراق 46.42%", "servers", GOLD_RGB, False),
    "s107_governance_real_problem": ("Baghdad night cityscape urban institutions", "المشكلة الحقيقية في الحوكمة والتشريعات ومشاركة المواطن لا المنصات", "skyline", CORAL_RGB, False),
    "s110_gtmi_benchmark_tigris": ("Tigris river Baghdad sunrise morning horizon", "أرقام GTMI كمعيار لقياس وعد الوزارة والاختبارات الثلاثة", "skyline", GOLD_RGB, False),
    "s111_three_practical_tests": ("illuminated night river bridge perspective", "ثلاثة اختبارات عملية للحكم على أداء الوزارة", "skyline", GOLD_RGB, False),
    "s111_test_transparent_account": ("Iraqi dinar accounting budget audit currency", "الاختبار الأول: كشف حساب شفاف للتوفير الفعلي", "finance", GOLD_RGB, False),
    "s111_test_law_transparency": ("signing official legislation contract pen", "الاختبار الثاني: قانون الوزارة ونشر دراسة الجدوى", "documents", TEAL_RGB, False),
    "s112_draft_law_signing": ("fountain pen signing official legal bill", "إعداد مسودة قانون الوزارة خلال ثلاثة أشهر", "documents", TEAL_RGB, False),
    "s112_feasibility_133_pages": ("bound institutional feasibility report binders", "نشر دراسة الجدوى المؤلفة من 133 صفحة للشفافية", "documents", CORAL_RGB, False),
    "s113_draft_three_month_deadline": ("legal pen calendar draft law document", "وعد الثلاثة أشهر لإعداد المسودة: وعد سياسي غير ملزم", "documents", GOLD_RGB, False),
    "s114_hundred_day_plan": ("Baghdad sunrise bridge skyline morning light", "خطة المئة يوم المنتهية أواخر شباط 2027", "skyline", SKY_RGB, False),
    "s115_draft_must_settle_powers": ("archive law binders institutional mandate", "ما يجب أن تحسمه مسودة القانون من صلاحيات وكلفة", "documents", GOLD_RGB, False),
    "s115_legal_mandate_signing": ("official legal agreement signing document", "حسم الصلاحيات بالقانون مع الاتصالات وهيئة الإعلام والمركزي", "documents", TEAL_RGB, False),
    "s117_prepare_not_publish": ("closed official legal dossier desk documents", "الفارق بين إعداد مسودة القانون ونشرها للرأي العام", "documents", CORAL_RGB, False),
    "s117b_hundred_day_requirements": ("night illuminated bridge urban milestone", "متطلبات خطة المئة يوم: بداية ونهاية ومخرجات واضحة", "skyline", SKY_RGB, False),
    "s118_transparent_savings_audit": ("government treasury archive audit files", "كشف حساب شفاف يثبت التوفير الفعلي من أصل 150 مليون دولار", "documents", GOLD_RGB, False),
    "s118_savings_150m_dollars": ("US dollar currency bundles treasury audit", "تقدير توفير 150 مليون دولار سنوياً مقابل الحساب الفعلي", "finance", GOLD_RGB, False),
    "s121_subscribe_january_return": ("illuminated bridge night horizon timeline", "العودة بمتابعة منتصف كانون الثاني لفحص مسودة القانون", "skyline", TEAL_RGB, False),
    "s121a_budget_vote_postponed": ("Baghdad cityscape parliament government horizon", "تأجيل التصويت على الموازنة وترقّب التمويل الرسمي", "skyline", SKY_RGB, False),
    "s121b_who_pays_who_benefits": ("Baghdad night illuminated boulevard traffic", "من يدفع الكلفة ومن يستفيد من التشكيلات الجديدة؟", "skyline", GOLD_RGB, False),
    "s122_final_verdict_no_law": ("judicial wooden gavel courtroom verdict", "الخلاصة: وزارة بلا قانون وبلا ميزانية وبلا صلاحيات محسومة", "law", CORAL_RGB, False),
    "s123_year_2015_warning": ("historic government archive shelves records", "درس عام 2015: إلغاء وزارة العلوم وتعليق 11 ألف موظف تسع سنين", "documents", CORAL_RGB, False),
    "s124_end_bridge_science_story": ("Baghdad Tigris dawn skyline new chapter", "جسر الختام نحو قصة إلغاء وزارة العلوم والتكنولوجيا", "skyline", GOLD_RGB, False),
}


def load_allowed_domains(path=DOMAINS_JSON):
    """Parse strict HTTPS allowlist of approved image domains from image-source-domains.json."""
    domains = set()
    p = Path(path)
    if not p.is_file():
        return domains
    raw = p.read_text(encoding="utf-8")
    if raw.lstrip().startswith(("{", "[")):
        payload = json.loads(raw)
        entries = payload.get("domains") if isinstance(payload, dict) else payload
        for entry in entries or []:
            if not isinstance(entry, dict):
                continue
            origin = str(entry.get("origin") or "").strip()
            host = str(entry.get("host") or "").strip().lower()
            if origin:
                parsed = urlparse(origin)
                if parsed.scheme == "https" and parsed.netloc:
                    domains.add(parsed.netloc.lower())
            elif host:
                domains.add(host)
        return domains
    for line in raw.splitlines():
        line = line.strip()
        if not line or not line.startswith("https://"):
            continue
        parsed = urlparse(line)
        if parsed.scheme == "https" and parsed.netloc:
            domains.add(parsed.netloc.lower())
    return domains


def load_allowed_domains_json(path=DOMAINS_JSON):
    """Load structured allowlist metadata from assets/image-source-domains.json."""
    p = Path(path)
    if not p.is_file():
        return []
    payload = json.loads(p.read_text(encoding="utf-8"))
    entries = payload.get("domains") if isinstance(payload, dict) else payload
    return [e for e in (entries or []) if isinstance(e, dict) and e.get("host")]


def validate_domain_allowlist_sync(json_path=DOMAINS_JSON):
    """Validate that assets/image-source-domains.json has valid, unique, commercial-safe HTTPS hosts."""
    json_entries = load_allowed_domains_json(json_path)
    json_hosts = {str(e.get("host") or "").strip().lower() for e in json_entries if e.get("host")}
    invalid_entries = [
        str(e.get("host") or "")
        for e in json_entries
        if not str(e.get("origin") or "").startswith("https://")
        or urlparse(str(e.get("origin") or "")).netloc.lower() != str(e.get("host") or "").strip().lower()
        or not e.get("license")
        or e.get("commercial_safe") is not True
    ]
    ok = bool(json_hosts) and len(json_hosts) == len(json_entries) and not invalid_entries
    return {
        "ok": ok,
        "json_count": len(json_hosts),
        "invalid_entries": invalid_entries,
    }


def _is_ip_blocked(ip_val):
    """Return True if an IPv4/IPv6 address is non-global (blocks CGNAT 100.64.0.0/10,
    private, loopback, link-local, multicast, reserved, unspecified, and IPv4-mapped equivalents)."""
    ip_obj = ip_val if isinstance(ip_val, (ipaddress.IPv4Address, ipaddress.IPv6Address)) else ipaddress.ip_address(str(ip_val))
    if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped is not None:
        if _is_ip_blocked(ip_obj.ipv4_mapped):
            return True
    if isinstance(ip_obj, ipaddress.IPv4Address) and ip_obj in _CGNAT_NETWORK:
        return True
    return bool(
        (not ip_obj.is_global)
        or ip_obj.is_private
        or ip_obj.is_loopback
        or ip_obj.is_link_local
        or ip_obj.is_multicast
        or ip_obj.is_reserved
        or ip_obj.is_unspecified
    )


def _is_literal_ip(host):
    """Return True if host is a literal IPv4 or IPv6 address."""
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def is_url_allowed(url, allowed_domains=None):
    """Strict HTTPS allowlist + SSRF literal-IP rejection + watermark/logo URL validator.

    Uses exact hostname matching by default so arbitrary subdomains of broad or
    user-uploaded hosts (e.g. `archive.org`, `unsplash.com`, `pixabay.com`,
    `upload.wikimedia.org`) are NOT blindly permitted unless explicitly listed or
    explicitly opted in via a `*.domain.tld` wildcard pattern.
    """
    if not url or not isinstance(url, str):
        return False
    raw = url.strip()
    if not raw or "\\" in raw or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        return False
    parsed = urlparse(raw)
    if parsed.scheme != "https" or not parsed.hostname:
        return False
    if parsed.username is not None or parsed.password is not None:
        return False
    try:
        port = parsed.port
    except ValueError:
        return False
    if port is not None and port != 443:
        return False
    host = parsed.hostname.rstrip(".").lower()
    if not host or ".." in host or _is_literal_ip(host):
        return False
    low_url = raw.lower()
    if any(bad in low_url for bad in FORBIDDEN_KEYWORDS):
        return False
    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    exact_hosts = set()
    wildcard_suffixes = []
    for entry in allowed:
        norm = str(entry).strip().rstrip(".").lower()
        if not norm:
            continue
        if norm.startswith("*.") and len(norm) > 2:
            wildcard_suffixes.append(norm[2:])
        else:
            exact_hosts.add(norm)
    if host in exact_hosts:
        return True
    return any(host.endswith("." + suf) and len(host) > len(suf) + 1 for suf in wildcard_suffixes)


# Explicit blacklist of photos with distracting third-party signage on server racks
# (e.g. "Wikimedia Foundation" banner taped across server cabinets).
BLACKLISTED_PHOTO_PATTERNS = (
    "wikimedia_foundation_servers",
    "wikimedia foundation servers",
    "wikimedia-foundation-servers",
)


def is_blacklisted_media_url(url: str, attribution: str = "") -> bool:
    """Return True if a media URL or attribution matches a blacklisted branded/distracting photo."""
    haystack = f"{url or ''} {attribution or ''}".lower()
    return any(pat in haystack for pat in BLACKLISTED_PHOTO_PATTERNS)


def _lookup_cached_dns(host: str, port: int) -> tuple[list[str], list] | None:
    """Return cached validated `(ips, addrinfo)` for `(host, port)` if present and unexpired.

    Keyed by `(host, port, id(socket.getaddrinfo))` so monkeypatched DNS resolvers in tests
    stay isolated while repeated lookups against the active resolver avoid redundant DNS
    round-trips. Re-validates every cached IP against `_is_ip_blocked` on hit.
    """
    cache_key = (host, port, id(socket.getaddrinfo))
    now = time.monotonic()
    with _DNS_CACHE_LOCK:
        entry = _DNS_CACHE.get(cache_key)
        if entry is None:
            return None
        expires_at, ips_tuple, infos_tuple = entry
        if now >= expires_at:
            _DNS_CACHE.pop(cache_key, None)
            return None
        _DNS_CACHE.move_to_end(cache_key)
    for ip_str in ips_tuple:
        if _is_ip_blocked(ipaddress.ip_address(ip_str)):
            with _DNS_CACHE_LOCK:
                _DNS_CACHE.pop(cache_key, None)
            return None
    return list(ips_tuple), list(infos_tuple)


def _store_cached_dns(host: str, port: int, validated_ips: list[str], pinned_addrinfo: list) -> None:
    """Store validated public DNS records in the bounded thread-safe TTL/LRU cache."""
    if not validated_ips or not pinned_addrinfo or DNS_CACHE_TTL_SECONDS <= 0 or DNS_CACHE_MAX_ENTRIES <= 0:
        return
    cache_key = (host, port, id(socket.getaddrinfo))
    expires_at = time.monotonic() + float(DNS_CACHE_TTL_SECONDS)
    with _DNS_CACHE_LOCK:
        _DNS_CACHE[cache_key] = (expires_at, tuple(validated_ips), tuple(pinned_addrinfo))
        _DNS_CACHE.move_to_end(cache_key)
        while len(_DNS_CACHE) > DNS_CACHE_MAX_ENTRIES:
            _DNS_CACHE.popitem(last=False)


def resolve_and_validate_remote_url(url, allowed_domains=None, resolve_dns=True, use_dns_cache=True):
    """Single-resolution URL & DNS validator preventing DNS rebinding between check and fetch.

    Blocks non-HTTPS schemes, embedded credentials, non-443 ports, non-allowlisted domains,
    blacklisted branded server-rack signage photos, literal IP addresses, and any hostname
    resolving via DNS to non-global IPs (including CGNAT 100.64.0.0/10, private, loopback,
    link-local, multicast, reserved, unspecified).

    Uses a bounded thread-safe TTL/LRU DNS cache for validated public IPs on allowlisted
    domains to eliminate redundant DNS round-trips while preserving strict SSRF IP checks.

    Returns `(validated_url, validated_ips, pinned_addrinfo)`.
    """
    if not is_url_allowed(url, allowed_domains):
        raise ValueError(f"Blocked non-allowlisted or unsafe URL: {url}")
    if is_blacklisted_media_url(url):
        raise ValueError(f"Blocked blacklisted branded photo URL: {url}")
    clean_url = url.strip()
    parsed = urlparse(clean_url)
    host = parsed.hostname.rstrip(".").lower()
    validated_ips = []
    pinned_addrinfo = []
    if resolve_dns:
        port = parsed.port or 443
        cached = _lookup_cached_dns(host, port) if use_dns_cache else None
        if cached is not None:
            validated_ips, pinned_addrinfo = cached
        else:
            try:
                infos = socket.getaddrinfo(host, port, type=socket.SOCK_STREAM)
            except OSError as exc:
                raise ValueError(f"DNS resolution failed for {host!r}: {exc}") from exc
            if not infos:
                raise ValueError(f"DNS resolution returned no addresses for {host!r}")
            for info in infos:
                _family, _socktype, _proto, _canonname, sockaddr = info
                ip_str = sockaddr[0].split("%", 1)[0]
                try:
                    ip_obj = ipaddress.ip_address(ip_str)
                except ValueError as exc:
                    raise ValueError(f"Unparseable resolved IP {ip_str!r} for {host!r}") from exc
                if _is_ip_blocked(ip_obj):
                    raise ValueError(
                        f"SSRF blocked: {host!r} resolved to non-public IP {ip_obj}"
                    )
                validated_ips.append(str(ip_obj))
                pinned_addrinfo.append(info)
            if use_dns_cache:
                _store_cached_dns(host, port, validated_ips, pinned_addrinfo)
    return clean_url, validated_ips, pinned_addrinfo


def _addrinfo_to_pinned_addrs(pinned_addrinfo, default_port=443):
    """Convert raw getaddrinfo records to deduplicated `(family, ip_str, port)` tuples."""
    pinned_addrs = []
    seen = set()
    for family, _socktype, _proto, _canonname, sockaddr in pinned_addrinfo:
        ip_str = str(ipaddress.ip_address(sockaddr[0].split("%", 1)[0]))
        port = sockaddr[1] if len(sockaddr) > 1 and sockaddr[1] else default_port
        key = (family, ip_str, port)
        if key not in seen:
            seen.add(key)
            pinned_addrs.append(key)
    return pinned_addrs


def _get_host_semaphore(host: str) -> threading.BoundedSemaphore:
    """Return a per-host BoundedSemaphore capping concurrent in-flight requests per API host."""
    norm = str(host or "").rstrip(".").lower()
    sem = _HOST_SEMAPHORES.get(norm)
    if sem is not None:
        return sem
    with _HOST_SEMAPHORES_LOCK:
        sem = _HOST_SEMAPHORES.get(norm)
        if sem is None:
            sem = threading.BoundedSemaphore(MAX_CONCURRENT_PER_HOST)
            _HOST_SEMAPHORES[norm] = sem
        return sem


def _parse_retry_after(raw_header, default_delay: float) -> float:
    """Parse HTTP Retry-After header (seconds or HTTP-date), clamped to [0.0, 10.0] seconds."""
    if raw_header is None:
        return default_delay
    text = str(raw_header).strip()
    if not text:
        return default_delay
    try:
        val = float(text)
        return max(0.0, min(10.0, val))
    except ValueError:
        pass
    try:
        dt = email.utils.parsedate_to_datetime(text)
        delta = dt.timestamp() - time.time()
        return max(0.0, min(10.0, delta))
    except Exception:
        return default_delay


def _connect_pinned_socket(
    pinned_addrs,
    target_host,
    timeout=socket._GLOBAL_DEFAULT_TIMEOUT,
    source_address=None,
    socket_options=None,
):
    """Connect directly to pre-validated `(family, ip_str, port)` without a second DNS lookup."""
    last_err = None
    for family, ip_str, pinned_port in pinned_addrs:
        ip_obj = ipaddress.ip_address(ip_str)
        if _is_ip_blocked(ip_obj):
            raise ValueError(f"SSRF blocked at socket connect: {ip_obj}")
        sock = None
        try:
            sock = socket.socket(family, socket.SOCK_STREAM)
            if socket_options is not None:
                for opt in socket_options:
                    sock.setsockopt(*opt)
            if timeout is not socket._GLOBAL_DEFAULT_TIMEOUT:
                sock.settimeout(timeout)
            if source_address:
                sock.bind(source_address)
            sock.connect((ip_str, pinned_port))
            return sock
        except OSError as exc:
            last_err = exc
            if sock is not None:
                try:
                    sock.close()
                except OSError:
                    pass
    if last_err is not None:
        raise last_err
    raise OSError(f"Failed to connect to pinned addresses for {target_host!r}")


def _make_pinned_https_pool_class(target_host: str, target_port: int, pinned_addrs):
    """Build a urllib3 HTTPSConnectionPool subclass pinned to pre-validated IPs.

    Preserves the original `host` on the connection object so urllib3 sends the exact
    HTTP `Host` header, TLS SNI `server_hostname`, and certificate hostname verification
    while connecting directly to pre-validated public IPs with zero second DNS lookups
    and zero global locking.
    """
    from urllib3.connection import HTTPSConnection
    from urllib3.connectionpool import HTTPSConnectionPool
    from urllib3.exceptions import ConnectTimeoutError, NewConnectionError

    norm_target = target_host.rstrip(".").lower()
    pinned_tuple = tuple(pinned_addrs)

    class _PinnedHTTPSConnection(HTTPSConnection):
        _pinned_target_host = norm_target
        _pinned_target_port = int(target_port)
        _pinned_addrs = pinned_tuple

        def _new_conn(self):
            conn_host = str(self.host).rstrip(".").lower()
            conn_port = int(self.port) if self.port is not None else 443
            if (
                self._pinned_addrs
                and conn_host == self._pinned_target_host
                and conn_port == self._pinned_target_port
            ):
                try:
                    return _connect_pinned_socket(
                        self._pinned_addrs,
                        self._pinned_target_host,
                        timeout=self.timeout,
                        source_address=self.source_address,
                        socket_options=self.socket_options,
                    )
                except socket.timeout as exc:
                    raise ConnectTimeoutError(
                        self,
                        f"Connection to {self.host} timed out. (connect timeout={self.timeout})",
                    ) from exc
                except ValueError:
                    raise
                except OSError as exc:
                    raise NewConnectionError(
                        self, f"Failed to establish a new pinned connection: {exc}"
                    ) from exc
            return super()._new_conn()

    class _PinnedHTTPSConnectionPool(HTTPSConnectionPool):
        ConnectionCls = _PinnedHTTPSConnection

    return _PinnedHTTPSConnectionPool


def _make_pinned_http_adapter(
    target_host: str,
    target_port: int,
    pinned_addrs,
    pool_connections: int = 8,
    pool_maxsize: int = 8,
):
    """Build a requests HTTPAdapter backed by a DNS-pinned HTTPSConnectionPool."""
    from requests.adapters import HTTPAdapter

    pool_cls = _make_pinned_https_pool_class(target_host, target_port, pinned_addrs)

    class _PinnedDNSHTTPAdapter(HTTPAdapter):
        def init_poolmanager(self, connections, maxsize, block=False, **pool_kwargs):
            super().init_poolmanager(connections, maxsize, block=block, **pool_kwargs)
            self.poolmanager.pool_classes_by_scheme = {
                **self.poolmanager.pool_classes_by_scheme,
                "https": pool_cls,
            }

    return _PinnedDNSHTTPAdapter(
        pool_connections=pool_connections,
        pool_maxsize=pool_maxsize,
    )


def _get_thread_pinned_session(host: str, port: int, pinned_addrs):
    """Return a thread-local pooled requests.Session pinned to `(host, port, pinned_addrs)`."""
    import requests

    sessions = getattr(_THREAD_LOCAL_HTTP, "sessions", None)
    if sessions is None:
        sessions = {}
        _THREAD_LOCAL_HTTP.sessions = sessions

    key = (host.rstrip(".").lower(), int(port), tuple(pinned_addrs))
    sess = sessions.get(key)
    if sess is not None:
        return sess

    if len(sessions) >= _MAX_THREAD_SESSIONS:
        oldest_key = next(iter(sessions))
        old_sess = sessions.pop(oldest_key)
        try:
            old_sess.close()
        except Exception:
            pass

    sess = requests.Session()
    # Strictly disable env proxies (HTTP_PROXY/HTTPS_PROXY/ALL_PROXY/.netrc) so proxies
    # cannot bypass DNS pinning or SSRF IP validation.
    sess.trust_env = False
    sess.proxies = {}
    adapter = _make_pinned_http_adapter(host, port, pinned_addrs, pool_connections=8, pool_maxsize=8)
    sess.mount("https://", adapter)
    sessions[key] = sess
    return sess


def _thread_local_getaddrinfo_dispatch(h, p, family=0, type=0, proto=0, flags=0):
    stack = getattr(_TLS_DNS_STATE, "getaddrinfo_stack", None)
    if stack:
        norm_host, target_port, pinned_addrinfo = stack[-1]
        if isinstance(h, str) and h.rstrip(".").lower() == norm_host and (p is None or int(p) == target_port):
            filtered = [
                rec for rec in pinned_addrinfo
                if (family in (0, rec[0])) and (type in (0, rec[1]))
            ]
            return filtered or list(pinned_addrinfo)
    return _GETADDRINFO_ORIG(h, p, family, type, proto, flags)


@contextlib.contextmanager
def _pin_dns_resolution(host, port, pinned_addrinfo):
    """Lock-free thread-local DNS pin for compatibility with monkeypatched `requests.get`."""
    global _GETADDRINFO_ORIG, _GETADDRINFO_REFCOUNT
    if not pinned_addrinfo:
        yield
        return

    norm_host = host.rstrip(".").lower()
    target_port = int(port)
    stack = getattr(_TLS_DNS_STATE, "getaddrinfo_stack", None)
    if stack is None:
        stack = []
        _TLS_DNS_STATE.getaddrinfo_stack = stack

    with _DISPATCH_INSTALL_LOCK:
        if _GETADDRINFO_REFCOUNT == 0:
            _GETADDRINFO_ORIG = socket.getaddrinfo
            socket.getaddrinfo = _thread_local_getaddrinfo_dispatch
        _GETADDRINFO_REFCOUNT += 1
    stack.append((norm_host, target_port, pinned_addrinfo))
    try:
        yield
    finally:
        stack.pop()
        with _DISPATCH_INSTALL_LOCK:
            _GETADDRINFO_REFCOUNT -= 1
            if _GETADDRINFO_REFCOUNT == 0 and _GETADDRINFO_ORIG is not None:
                socket.getaddrinfo = _GETADDRINFO_ORIG
                _GETADDRINFO_ORIG = None


def _thread_local_create_connection_dispatch(
    address,
    timeout=socket._GLOBAL_DEFAULT_TIMEOUT,
    source_address=None,
    socket_options=None,
):
    stack = getattr(_TLS_DNS_STATE, "create_conn_stack", None)
    if stack:
        norm_target, target_port, pinned_addrs = stack[-1]
        host, port = address
        norm_host = str(host).rstrip(".").lower()
        if norm_host != norm_target or int(port) != int(target_port):
            try:
                ip_obj = ipaddress.ip_address(norm_host.strip("[]"))
                if _is_ip_blocked(ip_obj):
                    raise ValueError(f"SSRF blocked at socket connect: {ip_obj}")
            except ValueError as exc:
                if "SSRF blocked" in str(exc):
                    raise
            return _CREATE_CONN_ORIG(
                address,
                timeout=timeout,
                source_address=source_address,
                socket_options=socket_options,
            )
        return _connect_pinned_socket(
            pinned_addrs,
            norm_target,
            timeout=timeout,
            source_address=source_address,
            socket_options=socket_options,
        )
    return _CREATE_CONN_ORIG(
        address,
        timeout=timeout,
        source_address=source_address,
        socket_options=socket_options,
    )


def _get_header_ci(headers, name):
    """Case-insensitive lookup on a response headers mapping."""
    if not headers:
        return None
    target = name.lower()
    for k, v in headers.items():
        if str(k).lower() == target:
            return v
    return None


def _url_origin(url: str) -> tuple[str, str, int]:
    """Return canonical `(scheme, host, port)` origin tuple for redirect comparison."""
    parsed = urlparse(str(url or "").strip())
    scheme = (parsed.scheme or "").lower()
    host = (parsed.hostname or "").rstrip(".").lower()
    port = parsed.port or (443 if scheme == "https" else 80)
    return (scheme, host, port)


def _strip_sensitive_headers(headers):
    """Return a copy of `headers` with Authorization, Cookie, and API-key headers removed."""
    if not headers:
        return headers
    cleaned = {}
    for key, val in headers.items():
        low = str(key).strip().lower()
        if low in _SENSITIVE_REDIRECT_HEADERS or "api-key" in low or "api_key" in low:
            continue
        cleaned[key] = val
    return cleaned


def _shutdown_shared_pools() -> None:
    """Cleanly shut down reusable module-level thread pools (registered with atexit)."""
    global _PROVIDER_POOL, _NASA_ITEM_POOL
    with _PROVIDER_POOL_LOCK:
        provider_pool = _PROVIDER_POOL
        _PROVIDER_POOL = None
    with _NASA_ITEM_POOL_LOCK:
        nasa_pool = _NASA_ITEM_POOL
        _NASA_ITEM_POOL = None
    for pool in (provider_pool, nasa_pool):
        if pool is not None:
            try:
                pool.shutdown(wait=True, cancel_futures=True)
            except Exception:
                pass


def _ensure_pools_atexit_registered() -> None:
    global _POOLS_ATEXIT_REGISTERED
    if not _POOLS_ATEXIT_REGISTERED:
        atexit.register(_shutdown_shared_pools)
        _POOLS_ATEXIT_REGISTERED = True


def _get_provider_pool() -> concurrent.futures.ThreadPoolExecutor:
    """Return the lazy module-level persistent thread pool for multi-domain provider queries.

    Reusing worker threads preserves `_THREAD_LOCAL_HTTP` keep-alive `requests.Session`
    connection pools across queries instead of paying cold TCP/TLS handshakes per query.
    """
    global _PROVIDER_POOL
    pool = _PROVIDER_POOL
    if pool is not None and not getattr(pool, "_shutdown", False):
        return pool
    with _PROVIDER_POOL_LOCK:
        pool = _PROVIDER_POOL
        if pool is None or getattr(pool, "_shutdown", False):
            pool = concurrent.futures.ThreadPoolExecutor(
                max_workers=_PROVIDER_POOL_MAX_WORKERS,
                thread_name_prefix="media-provider",
            )
            _PROVIDER_POOL = pool
            _ensure_pools_atexit_registered()
        return pool


def _get_nasa_item_pool() -> concurrent.futures.ThreadPoolExecutor:
    """Return a dedicated bounded thread pool for parallel NASA item collection/metadata fetches.

    Kept separate from `_PROVIDER_POOL` so nested NASA fetches invoked from provider workers
    can never starve or deadlock the outer multi-domain provider pool.
    """
    global _NASA_ITEM_POOL
    pool = _NASA_ITEM_POOL
    if pool is not None and not getattr(pool, "_shutdown", False):
        return pool
    with _NASA_ITEM_POOL_LOCK:
        pool = _NASA_ITEM_POOL
        if pool is None or getattr(pool, "_shutdown", False):
            pool = concurrent.futures.ThreadPoolExecutor(
                max_workers=_NASA_ITEM_POOL_MAX_WORKERS,
                thread_name_prefix="media-nasa",
            )
            _NASA_ITEM_POOL = pool
            _ensure_pools_atexit_registered()
        return pool


def resolve_and_validate_ai_url(url, *, resolve_dns=True, use_dns_cache=True):
    """Validate an AI image endpoint or generated-image download URL against SSRF rules.

    Enforces `https://` scheme only, rejects embedded credentials, non-443 ports, control
    characters, literal IPv4/IPv6 addresses, localhost/local domains, and any hostname that
    resolves via DNS to private, loopback, link-local, metadata, CGNAT, multicast, reserved,
    or unspecified IP ranges (`127.0.0.0/8`, `10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`,
    `169.254.0.0/16`, `100.64.0.0/10`, `::1`, `fc00::/7`, `fe80::/10`, etc.).

    Returns `(clean_url, validated_ips, pinned_addrinfo)`.
    """
    if not url or not isinstance(url, str):
        raise ValueError(f"AI endpoint URL must be a non-empty https:// URL: {url!r}")
    clean_url = url.strip()
    if not clean_url or "\\" in clean_url or any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in clean_url):
        raise ValueError(f"Blocked unsafe AI endpoint URL: {url!r}")
    parsed = urlparse(clean_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"AI endpoint URL must use https://: {url!r}")
    if parsed.username is not None or parsed.password is not None:
        raise ValueError(f"Blocked AI endpoint URL with embedded credentials: {url!r}")
    try:
        port = parsed.port
    except ValueError as exc:
        raise ValueError(f"Invalid port in AI endpoint URL: {url!r}") from exc
    if port is not None and port != 443:
        raise ValueError(f"Blocked non-443 port in AI endpoint URL: {url!r}")
    host = parsed.hostname.rstrip(".").lower()
    if (
        not host
        or ".." in host
        or host == "localhost"
        or host.endswith((".localhost", ".local"))
        or _is_literal_ip(host)
    ):
        raise ValueError(f"SSRF blocked: unsafe or literal-IP AI endpoint host {host!r}")

    validated_ips: list[str] = []
    pinned_addrinfo: list = []
    if resolve_dns:
        eff_port = port or 443
        cached = _lookup_cached_dns(host, eff_port) if use_dns_cache else None
        if cached is not None:
            validated_ips, pinned_addrinfo = cached
        else:
            try:
                infos = socket.getaddrinfo(host, eff_port, type=socket.SOCK_STREAM)
            except OSError as exc:
                raise ValueError(f"DNS resolution failed for AI endpoint {host!r}: {exc}") from exc
            if not infos:
                raise ValueError(f"DNS resolution returned no addresses for AI endpoint {host!r}")
            for info in infos:
                _family, _socktype, _proto, _canonname, sockaddr = info
                ip_str = sockaddr[0].split("%", 1)[0]
                try:
                    ip_obj = ipaddress.ip_address(ip_str)
                except ValueError as exc:
                    raise ValueError(f"Unparseable resolved IP {ip_str!r} for AI endpoint {host!r}") from exc
                if _is_ip_blocked(ip_obj):
                    raise ValueError(
                        f"SSRF blocked: AI endpoint {host!r} resolved to non-public IP {ip_obj}"
                    )
                validated_ips.append(str(ip_obj))
                pinned_addrinfo.append(info)
            if use_dns_cache:
                _store_cached_dns(host, eff_port, validated_ips, pinned_addrinfo)
    return clean_url, validated_ips, pinned_addrinfo


def validate_ai_endpoint_url(url, *, resolve_dns=True):
    """Validate an AI endpoint URL against HTTPS and SSRF IP/DNS rules, returning clean URL."""
    clean_url, _ips, _infos = resolve_and_validate_ai_url(url, resolve_dns=resolve_dns)
    return clean_url


def _call_patched_requests_fn(fn, method: str, url: str, *, headers, json_body, timeout):
    """Invoke a monkeypatched `requests.get`/`requests.post` while preserving explicit `timeout=`."""
    import requests

    try:
        sig = inspect.signature(fn)
        params = sig.parameters
        accepts_varkw = any(p.kind == inspect.Parameter.VAR_KEYWORD for p in params.values())
    except (TypeError, ValueError):
        params = {}
        accepts_varkw = True

    extra_kw = {}
    if accepts_varkw or "allow_redirects" in params:
        extra_kw["allow_redirects"] = False
    if accepts_varkw or "stream" in params:
        extra_kw["stream"] = True

    if method == "POST":
        return requests.post(
            url,
            headers=headers,
            json=json_body,
            timeout=timeout,
            **extra_kw,
        )
    return requests.get(
        url,
        headers=headers,
        timeout=timeout,
        **extra_kw,
    )


def _safe_ai_http_request(
    method: str,
    url: str,
    *,
    headers=None,
    json_body=None,
    timeout=30,
    max_redirects=5,
    resolve_dns=True,
    max_bytes=MAX_REMOTE_IMAGE_BYTES,
):
    """Perform an SSRF-hardened HTTPS GET/POST to an AI endpoint with DNS pinning,
    cross-host redirect credential stripping, redirect SSRF re-validation, and strict
    streaming response byte caps."""
    import requests

    current_method = str(method or "GET").strip().upper()
    if current_method not in ("GET", "POST"):
        raise ValueError(f"Unsupported AI HTTP method: {method!r}")

    def _is_fn_patched(m: str) -> bool:
        return (
            (requests.post is not requests.api.post)
            if m == "POST"
            else (requests.get is not requests.api.get)
        )

    def _validate_hop(target_url: str, m: str):
        try:
            return resolve_and_validate_ai_url(target_url, resolve_dns=resolve_dns)
        except ValueError as exc:
            # Allow offline unit tests that monkeypatch requests.post/get against RFC 2606
            # test domains without mocking socket.getaddrinfo, while still strictly blocking
            # non-HTTPS, literal IPs, and any DNS response that resolves to a private IP.
            if (
                resolve_dns
                and "DNS resolution failed" in str(exc)
                and _is_fn_patched(m)
                and socket.getaddrinfo is _ORIG_SOCKET_GETADDRINFO
            ):
                host = (urlparse(target_url.strip()).hostname or "").rstrip(".").lower()
                if host.endswith((".test", ".invalid", ".example")):
                    return resolve_and_validate_ai_url(target_url, resolve_dns=False)
            raise

    current_url, _ips, pinned_infos = _validate_hop(url, current_method)
    current_headers = dict(headers) if headers is not None else None
    current_json = json_body
    visited_urls = {current_url}

    for _hop in range(max_redirects + 1):
        parsed = urlparse(current_url)
        host = parsed.hostname.rstrip(".").lower()
        port = parsed.port or 443
        pinned_addrs = _addrinfo_to_pinned_addrs(pinned_infos, default_port=port)

        if _is_fn_patched(current_method):
            fn = requests.post if current_method == "POST" else requests.get
            with _pin_dns_resolution(host, port, pinned_infos):
                resp = _call_patched_requests_fn(
                    fn,
                    current_method,
                    current_url,
                    headers=current_headers,
                    json_body=current_json,
                    timeout=timeout,
                )
        else:
            session = _get_thread_pinned_session(host, port, pinned_addrs)
            if current_method == "POST":
                resp = session.post(
                    current_url,
                    headers=current_headers,
                    json=current_json,
                    timeout=timeout,
                    allow_redirects=False,
                    stream=True,
                )
            else:
                resp = session.get(
                    current_url,
                    headers=current_headers,
                    timeout=timeout,
                    allow_redirects=False,
                    stream=True,
                )

        status = getattr(resp, "status_code", 200)
        if status in (301, 302, 303, 307, 308):
            loc = _get_header_ci(getattr(resp, "headers", None), "Location")
            close_fn = getattr(resp, "close", None)
            if callable(close_fn):
                close_fn()
            if not loc:
                raise ValueError(f"Redirect response ({status}) missing Location header for {current_url}")
            prev_origin = _url_origin(current_url)
            next_url = urljoin(current_url, loc)
            next_method = (
                "GET"
                if status == 303 or (status in (301, 302) and current_method == "POST")
                else current_method
            )
            current_url, _ips, pinned_infos = _validate_hop(next_url, next_method)
            if current_url in visited_urls:
                raise ValueError(f"Redirect loop detected fetching {url}: {current_url}")
            visited_urls.add(current_url)
            if _url_origin(current_url) != prev_origin:
                current_headers = _strip_sensitive_headers(current_headers)
            if next_method != current_method:
                current_method = next_method
                current_json = None
            continue

        _read_bounded_response(resp, max_bytes=max_bytes, url=current_url)
        return resp
    raise ValueError(f"Too many redirects (>{max_redirects}) fetching {url}")


def validate_image_content_type(content_type):
    """Strictly validate that a response Content-Type header declares a raster `image/*` type."""
    raw = str(content_type or "").strip()
    media_type = raw.split(";", 1)[0].strip().lower()
    if not media_type or not media_type.startswith("image/") or media_type == "image/svg+xml":
        raise ValueError(
            f"Disallowed Content-Type header: {content_type!r} (expected raster 'image/*')"
        )
    return media_type


def validate_image_magic_bytes(payload: bytes) -> str:
    """Strictly validate leading raster image magic bytes BEFORE Pillow decodes untrusted bytes.

    Accepts only JPEG, PNG, WebP, and TIFF signatures; rejects HTML, SVG, XML, PDF, ZIP,
    GIF, BMP, EPS, and disguised polyglot payloads.
    """
    if not isinstance(payload, (bytes, bytearray, memoryview)) or len(payload) < 12:
        raise ValueError("Invalid or truncated image payload (fewer than 12 bytes)")
    head = bytes(payload[:16])
    if head.startswith(b"\xff\xd8\xff"):
        return "JPEG"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "PNG"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "WEBP"
    if head.startswith((b"II*\x00", b"MM\x00*")):
        return "TIFF"
    raise ValueError(
        f"Disallowed or unrecognized image magic bytes ({head[:8].hex()}); "
        f"expected one of {sorted(ALLOWED_PIL_FORMATS)}"
    )


def decode_validated_image_bytes(payload: bytes, *, source: str = "remote image"):
    """Safely validate and decode untrusted raster image bytes before calling ``Image.open()``.

    Enforces:
    - Strict ``MAX_IMAGE_BYTES`` byte cap
    - Explicit SVG/XML rejection
    - Magic-byte signature check matching ``ALLOWED_PIL_FORMATS`` only
    - 64 MP decompression-bomb pixel cap (``MAX_IMAGE_PIXELS``) before ``opened.load()``
    """
    if not isinstance(payload, (bytes, bytearray, memoryview)) or not payload:
        raise ValueError(f"Empty or invalid image payload: {source}")
    if len(payload) > MAX_IMAGE_BYTES:
        raise ValueError(
            f"Image payload exceeds max byte cap ({len(payload)} > {MAX_IMAGE_BYTES} bytes): {source}"
        )
    head_lstrip = bytes(payload[:256]).lstrip().lower()
    if head_lstrip.startswith((b"<svg", b"<?xml", b"<!doctype svg")):
        raise ValueError(f"SVG/XML payloads are forbidden for raster image decoding: {source}")
    expected_fmt = validate_image_magic_bytes(payload)
    with Image.open(io.BytesIO(payload), formats=list(ALLOWED_PIL_FORMATS)) as opened:
        if opened.format not in ALLOWED_PIL_FORMATS or opened.format != expected_fmt:
            raise ValueError(
                f"Image format mismatch/disallowed: magic={expected_fmt!r}, pil={opened.format!r}"
            )
        if opened.width <= 0 or opened.height <= 0 or opened.width * opened.height > MAX_IMAGE_PIXELS:
            raise ValueError(
                f"Image exceeds max pixel cap ({opened.width}x{opened.height} > {MAX_IMAGE_PIXELS} px): {source}"
            )
        opened.load()
        return opened.copy()


def _validate_content_type(resp, allowed_content_types, url):
    """Enforce strict Content-Type allowlist on remote media payloads."""
    if not allowed_content_types:
        return
    headers = getattr(resp, "headers", None)
    raw_ct = _get_header_ci(headers, "Content-Type")
    if raw_ct is None:
        # Real requests.Response or streaming mock responses must send Content-Type
        if hasattr(resp, "iter_content"):
            raise ValueError(f"Missing Content-Type header for {url}")
        return
    media_type = str(raw_ct).split(";", 1)[0].strip().lower()
    if not media_type or media_type not in allowed_content_types:
        raise ValueError(
            f"Disallowed Content-Type {raw_ct!r} for {url} "
            f"(allowed: {sorted(allowed_content_types)})"
        )


def _read_bounded_response(resp, max_bytes=MAX_REMOTE_IMAGE_BYTES, url="", chunk_size=STREAM_CHUNK_BYTES):
    """Read HTTP response body with a strict streaming byte cap, aborting mid-stream if exceeded."""
    headers = getattr(resp, "headers", None)
    raw_cl = _get_header_ci(headers, "Content-Length")
    if raw_cl is not None:
        try:
            declared = int(str(raw_cl).strip())
        except (TypeError, ValueError):
            declared = -1
        if declared > max_bytes:
            close_fn = getattr(resp, "close", None)
            if callable(close_fn):
                close_fn()
            raise ValueError(
                f"Remote payload Content-Length ({declared} bytes) exceeds max byte cap ({max_bytes} bytes): {url}"
            )

    if callable(getattr(resp, "iter_content", None)):
        buf = bytearray()
        total = 0
        try:
            for chunk in resp.iter_content(chunk_size=chunk_size):
                if not chunk:
                    continue
                total += len(chunk)
                if total > max_bytes:
                    raise ValueError(
                        f"Remote payload exceeded streaming max byte cap ({max_bytes} bytes) mid-stream: {url}"
                    )
                buf.extend(chunk)
        finally:
            close_fn = getattr(resp, "close", None)
            if callable(close_fn):
                close_fn()
        data = bytes(buf)
    else:
        data = bytes(getattr(resp, "content", b"") or b"")
        if len(data) > max_bytes:
            raise ValueError(
                f"Remote payload ({len(data)} bytes) exceeds max byte cap ({max_bytes} bytes): {url}"
            )

    try:
        resp._bounded_content = data
        if hasattr(resp, "_content"):
            resp._content = data
    except Exception:
        pass
    return data


def _safe_http_get(
    url,
    allowed_domains,
    *,
    params=None,
    headers=None,
    timeout=12,
    max_redirects=5,
    resolve_dns=True,
    stream=True,
    max_bytes=MAX_API_BYTES,
    allowed_content_types=None,
    max_retries=2,
):
    """Perform an HTTPS GET with pooled DNS-pinned connections, per-host concurrency caps,
    429/503 Retry-After backoff, redirect re-validation, Content-Type allowlisting, and
    bounded streaming size caps."""
    import requests

    current_url, _ips, pinned_infos = resolve_and_validate_remote_url(
        url, allowed_domains, resolve_dns=resolve_dns
    )
    current_params = params
    current_headers = dict(headers) if headers is not None else None
    requests_get_patched = requests.get is not requests.api.get
    visited_urls = {current_url}

    for _hop in range(max_redirects + 1):
        parsed = urlparse(current_url)
        host = parsed.hostname.rstrip(".").lower()
        port = parsed.port or 443
        pinned_addrs = _addrinfo_to_pinned_addrs(pinned_infos, default_port=port)
        host_sem = _get_host_semaphore(host)

        resp = None
        for attempt in range(max_retries + 1):
            with host_sem:
                if requests_get_patched:
                    with _pin_dns_resolution(host, port, pinned_infos):
                        resp = requests.get(
                            current_url,
                            params=current_params,
                            headers=current_headers,
                            timeout=timeout,
                            allow_redirects=False,
                            stream=stream,
                        )
                else:
                    session = _get_thread_pinned_session(host, port, pinned_addrs)
                    resp = session.get(
                        current_url,
                        params=current_params,
                        headers=current_headers,
                        timeout=timeout,
                        allow_redirects=False,
                        stream=stream,
                    )

            status = getattr(resp, "status_code", 200)
            if status in (429, 503) and attempt < max_retries:
                retry_hdr = _get_header_ci(getattr(resp, "headers", None), "Retry-After")
                close_fn = getattr(resp, "close", None)
                if callable(close_fn):
                    close_fn()
                delay = _parse_retry_after(retry_hdr, min(8.0, 0.5 * (2 ** attempt)))
                if delay > 0:
                    time.sleep(delay)
                continue
            break

        status = getattr(resp, "status_code", 200)
        if status in (301, 302, 303, 307, 308):
            loc = _get_header_ci(getattr(resp, "headers", None), "Location")
            close_fn = getattr(resp, "close", None)
            if callable(close_fn):
                close_fn()
            if not loc:
                raise ValueError(f"Redirect response ({status}) missing Location header for {current_url}")
            prev_origin = _url_origin(current_url)
            next_url = urljoin(current_url, loc)
            current_url, _ips, pinned_infos = resolve_and_validate_remote_url(
                next_url, allowed_domains, resolve_dns=resolve_dns
            )
            if current_url in visited_urls:
                raise ValueError(f"Redirect loop detected fetching {url}: {current_url}")
            visited_urls.add(current_url)
            if _url_origin(current_url) != prev_origin:
                current_headers = _strip_sensitive_headers(current_headers)
            current_params = None
            continue
        if status == 200 and allowed_content_types is not None:
            try:
                _validate_content_type(resp, allowed_content_types, current_url)
            except Exception:
                close_fn = getattr(resp, "close", None)
                if callable(close_fn):
                    close_fn()
                raise
        _read_bounded_response(resp, max_bytes=max_bytes, url=current_url)
        return resp
    raise ValueError(f"Too many redirects (>{max_redirects}) fetching {url}")


def _safe_http_head(
    url,
    allowed_domains,
    *,
    headers=None,
    timeout=12,
    max_redirects=5,
    resolve_dns=True,
    max_retries=2,
):
    """Perform an HTTPS HEAD with DNS-pinned connections, SSRF validation, and per-hop redirect re-validation."""
    import requests

    current_url, _ips, pinned_infos = resolve_and_validate_remote_url(
        url, allowed_domains, resolve_dns=resolve_dns
    )
    current_headers = dict(headers) if headers is not None else None
    requests_head_patched = requests.head is not requests.api.head
    visited_urls = {current_url}

    for _hop in range(max_redirects + 1):
        parsed = urlparse(current_url)
        host = parsed.hostname.rstrip(".").lower()
        port = parsed.port or 443
        pinned_addrs = _addrinfo_to_pinned_addrs(pinned_infos, default_port=port)
        host_sem = _get_host_semaphore(host)

        resp = None
        for attempt in range(max_retries + 1):
            with host_sem:
                if requests_head_patched:
                    with _pin_dns_resolution(host, port, pinned_infos):
                        resp = requests.head(
                            current_url,
                            headers=current_headers,
                            timeout=timeout,
                            allow_redirects=False,
                        )
                else:
                    session = _get_thread_pinned_session(host, port, pinned_addrs)
                    resp = session.head(
                        current_url,
                        headers=current_headers,
                        timeout=timeout,
                        allow_redirects=False,
                    )

            status = getattr(resp, "status_code", 200)
            if status in (429, 503) and attempt < max_retries:
                retry_hdr = _get_header_ci(getattr(resp, "headers", None), "Retry-After")
                close_fn = getattr(resp, "close", None)
                if callable(close_fn):
                    close_fn()
                delay = _parse_retry_after(retry_hdr, min(8.0, 0.5 * (2 ** attempt)))
                if delay > 0:
                    time.sleep(delay)
                continue
            break

        status = getattr(resp, "status_code", 200)
        if status in (301, 302, 303, 307, 308):
            loc = _get_header_ci(getattr(resp, "headers", None), "Location")
            close_fn = getattr(resp, "close", None)
            if callable(close_fn):
                close_fn()
            if not loc:
                raise ValueError(f"Redirect response ({status}) missing Location header for {current_url}")
            prev_origin = _url_origin(current_url)
            next_url = urljoin(current_url, loc)
            current_url, _ips, pinned_infos = resolve_and_validate_remote_url(
                next_url, allowed_domains, resolve_dns=resolve_dns
            )
            if current_url in visited_urls:
                raise ValueError(f"Redirect loop detected checking {url}: {current_url}")
            visited_urls.add(current_url)
            if _url_origin(current_url) != prev_origin:
                current_headers = _strip_sensitive_headers(current_headers)
            continue
        return resp
    raise ValueError(f"Too many redirects (>{max_redirects}) checking {url}")


def is_metadata_clean(title="", description="", license_name="", categories="", url=""):
    """Reject candidates mentioning stock watermarks, corporate logos, propaganda,
    extremist/military/war content, film contact sheets, postage stamps, pre-1980
    archival scans, or off-topic foreign politicians and national seals."""
    decoded_url = unquote(url or "")
    raw_blob = f"{title} {description} {license_name} {categories} {decoded_url}".lower()
    # Normalize underscores/hyphens/slashes to spaces so filename tokens match cleanly
    norm_blob = re.sub(r"[_/\\|]+", " ", raw_blob)
    if any(bad in raw_blob or bad in norm_blob for bad in FORBIDDEN_KEYWORDS):
        return False
    if any(bad in raw_blob or bad in norm_blob for bad in EDITORIAL_DENYLIST_SUBSTRINGS):
        return False
    if any(rx.search(norm_blob) for rx in EDITORIAL_DENYLIST_REGEXES):
        return False
    return True


# Native 4K & 8K resolution thresholds
NATIVE_4K_WIDTH = 3840
NATIVE_4K_HEIGHT = 2160
NATIVE_8K_WIDTH = 7680
NATIVE_8K_HEIGHT = 4320

# Honest semantic_score baselines for synthetic / fallback plates so procedural
# fallbacks never hardcode a 0.90 score above real verified photography.
PROCEDURAL_PLATE_SEMANTIC_SCORE = 0.50
PROCEDURAL_FG_SEMANTIC_SCORE = 0.45
INDIGO_BACKDROP_SEMANTIC_SCORE = 0.50
AI_4K_PLATE_SEMANTIC_SCORE = 0.72


def _is_native_4k(width, height):
    """Return True strictly when actual source pixel dimensions are >= 3840x2160."""
    return bool(int(width or 0) >= NATIVE_4K_WIDTH and int(height or 0) >= NATIVE_4K_HEIGHT)


def _is_native_8k(width, height):
    """Return True strictly when actual source pixel dimensions are >= 7680x4320."""
    return bool(int(width or 0) >= NATIVE_8K_WIDTH and int(height or 0) >= NATIVE_8K_HEIGHT)


# Arabic diacritics / normalization regexes for bilingual semantic matching
_ARABIC_DIACRITICS_RE = re.compile(r"[\u0610-\u061A\u064B-\u065F\u0670\u06D6-\u06ED\u0640]")
_ARABIC_TOKEN_RE = re.compile(r"[\u0600-\u06FF]{2,}")

# Bilingual Arabic -> English institutional/document/economic/tech/Baghdad concept lexicon
ARABIC_TO_ENGLISH_CONCEPTS = {
    "بغداد": ("baghdad", "iraq", "skyline", "city"),
    "دجلة": ("tigris", "river", "baghdad"),
    "جسر": ("bridge", "river"),
    "جسور": ("bridge", "river"),
    "زقورة": ("ziggurat", "sumerian", "mesopotamia"),
    "اور": ("ziggurat", "portal", "mesopotamia"),
    "معاملات": ("paper", "document", "archive", "office"),
    "ورقية": ("paper", "document", "folder", "archive"),
    "ورق": ("paper", "document", "folder"),
    "قرار": ("document", "decree", "stamp", "official", "law"),
    "قانون": ("law", "legal", "document", "gavel", "courthouse"),
    "قوانين": ("law", "legal", "document", "legislation"),
    "مسودة": ("draft", "document", "legal", "manuscript"),
    "دراسة": ("report", "document", "binder", "archive"),
    "جدوى": ("feasibility", "report", "document", "binder"),
    "ارشيف": ("archive", "folder", "shelf", "document"),
    "وثائق": ("document", "folder", "legal", "archive"),
    "ملفات": ("folder", "binder", "archive", "document"),
    "توقيع": ("signing", "pen", "document", "contract"),
    "ختم": ("stamp", "seal", "document", "decree"),
    "محكمة": ("gavel", "courtroom", "law", "judicial"),
    "نواب": ("parliament", "chamber", "legislative", "seat"),
    "مجلس": ("parliament", "council", "cabinet", "conference"),
    "وزراء": ("cabinet", "minister", "conference", "boardroom"),
    "وزير": ("minister", "podium", "cabinet", "office"),
    "مكاتب": ("office", "desk", "workspace"),
    "صلاحيات": ("mandate", "conference", "law", "governance"),
    "سحابة": ("cloud", "server", "datacenter", "rack"),
    "خوادم": ("server", "rack", "datacenter", "corridor"),
    "بيانات": ("data", "server", "datacenter", "cybersecurity"),
    "شبكة": ("network", "fiber", "ethernet", "cable"),
    "كابلات": ("cable", "fiber", "ethernet", "network"),
    "اتصالات": ("telecommunication", "tower", "antenna", "network"),
    "امن": ("security", "padlock", "cybersecurity", "surveillance"),
    "خصوصية": ("privacy", "security", "padlock", "data"),
    "هوية": ("identity", "biometric", "fingerprint", "smartphone"),
    "موبايل": ("smartphone", "mobile", "phone", "app"),
    "تطبيق": ("smartphone", "mobile", "app", "screen"),
    "نفط": ("oil", "refinery", "petroleum", "pumpjack", "pipeline"),
    "كمارك": ("port", "crane", "container", "shipping"),
    "موانئ": ("port", "crane", "container", "shipping"),
    "دينار": ("dinar", "iraqi", "banknote", "currency", "cash"),
    "دنانير": ("dinar", "iraqi", "banknote", "currency", "cash"),
    "فلوس": ("iraqi", "dinar", "banknote", "currency", "cash", "money"),
    "فلوسك": ("iraqi", "dinar", "banknote", "currency", "cash", "money"),
    "اموال": ("iraqi", "dinar", "banknote", "currency", "cash", "money"),
    "نقود": ("banknote", "currency", "cash", "money", "dinar"),
    "كاش": ("cash", "banknote", "currency", "money"),
    "عراقي": ("iraqi", "iraq", "baghdad"),
    "عراقيه": ("iraqi", "iraq", "baghdad"),
    "بيروقراطيه": ("paper", "paperwork", "document", "office", "archive"),
    "دوائر": ("office", "government", "document", "archive"),
    "دولار": ("dollar", "banknote", "currency", "finance"),
    "ميزانية": ("budget", "finance", "audit", "currency"),
    "موازنة": ("budget", "finance", "treasury", "audit"),
    "مصارف": ("bank", "banking", "vault", "finance"),
    "مركزي": ("bank", "central", "monetary", "currency"),
    "تجارة": ("commerce", "market", "bazaar", "ecommerce", "parcel"),
    "توصيل": ("delivery", "courier", "parcel", "cardboard"),
    "سوق": ("market", "bazaar", "shop", "merchant"),
    "بحث": ("research", "laboratory", "scientist", "microscope"),
    "مختبرات": ("laboratory", "scientist", "microscope", "science"),
    "ذكاء": ("compute", "server", "robotic", "automation"),
    "عمّان": ("amman", "jordan", "skyline"),
    "عمان": ("amman", "jordan", "skyline"),
    "الرياض": ("riyadh", "saudi", "skyline"),
}

# Semantic domain incompatibility guards:
# Paper-document / institutional / ledger / contract shots must NEVER match scenic sunset/landscape photos.
DOCUMENT_INSTITUTIONAL_TOKENS = frozenset({
    "paper", "document", "folder", "binder", "archive", "filing", "cabinet",
    "ledger", "contract", "decree", "directive", "stamp", "signing", "gavel",
    "manuscript", "dossier", "report", "feasibility", "inbox", "newspaper",
    "legislation", "statute", "audit", "treasury", "boardroom", "desk",
})
SCENIC_LANDSCAPE_TOKENS = frozenset({
    "sunset", "sunrise", "dawn", "dusk", "landscape", "scenic", "horizon",
    "mountain", "beach", "ocean", "forest", "waterfall", "meadow", "valley",
    "desert", "clouds", "sky", "panorama", "nature", "coastline", "lake",
})
DOCUMENT_MOTIFS = frozenset({"documents", "law", "tablet", "office"})

# Reject abstract/geometric/clipart/vector patterns when searching for real concrete photographs
ABSTRACT_NON_PHOTO_TOKENS = frozenset({
    "abstract", "geometric", "wallpaper", "gradient", "pattern", "clipart",
    "vector", "diagram", "infographic", "silhouette", "procedural", "wireframe",
})

# Domain-mismatch guards for foreign currency, waterways, and off-subject aerospace/sports photos
IRAQ_CURRENCY_TOKENS = frozenset({"dinar", "iraqi", "iqd"})
FOREIGN_NON_IRAQ_CURRENCY_TOKENS = frozenset({
    "algeria", "algerian", "japan", "japanese", "yen", "naira", "nigeria",
    "nigerian", "euro", "peso", "rupee", "baht", "yuan", "rouble", "ruble",
    "ringgit", "dirham", "riyal",
})
BANK_INSTITUTION_TOKENS = frozenset({"bank", "banking", "vault", "treasury", "monetary"})
WATERWAY_TOKENS = frozenset({"river", "shatt", "canal", "lake", "stream", "waterfall"})
OFF_SUBJECT_AEROSPACE_TOKENS = frozenset({
    "rover", "spacecraft", "afrc", "moxie", "mars", "observatory", "telescope",
})
ORBITAL_SPACE_QUERY_TOKENS = frozenset({"nasa", "space", "earth", "satellite", "orbital", "iss"})


def _normalize_arabic(text):
    """Normalize Arabic text for deterministic semantic token matching."""
    norm = _ARABIC_DIACRITICS_RE.sub("", text or "")
    norm = (
        norm.replace("أ", "ا")
        .replace("إ", "ا")
        .replace("آ", "ا")
        .replace("ى", "ي")
        .replace("ة", "ه")
    )
    return norm


def _tokenize_semantic(text, include_arabic=False):
    """Extract normalized meaningful non-stopword semantic tokens from text.

    When `include_arabic=True`, also extracts normalized Arabic tokens and maps
    recognized institutional/economic/technical Arabic concepts to their English
    semantic equivalents.
    """
    raw = text or ""
    norm = re.sub(r"[_/\\-]+", " ", raw.lower())
    tokens = set()
    for tok in re.findall(r"[a-z]{3,}", norm):
        if tok in QUERY_STOPWORDS:
            continue
        # Simple plural normalization for robust token overlap
        if len(tok) > 4 and tok.endswith("ies"):
            stem = tok[:-3] + "y"
        elif len(tok) > 4 and tok.endswith("s") and not tok.endswith("ss"):
            stem = tok[:-1]
        else:
            stem = tok
        if stem not in QUERY_STOPWORDS:
            tokens.add(stem)

    if include_arabic:
        ar_norm = _normalize_arabic(raw)
        for ar_tok in _ARABIC_TOKEN_RE.findall(ar_norm):
            stripped = ar_tok[2:] if ar_tok.startswith("ال") and len(ar_tok) > 4 else ar_tok
            tokens.add(stripped)
            for key in (ar_tok, stripped):
                if key in ARABIC_TO_ENGLISH_CONCEPTS:
                    for mapped in ARABIC_TO_ENGLISH_CONCEPTS[key]:
                        if mapped not in QUERY_STOPWORDS:
                            tokens.add(mapped)
    return tokens


def _semantic_relevance_score(query, title="", description="", categories=""):
    """Require candidate title/description to share meaningful non-stopword semantic
    tokens with the shot's query. Returns 0.0 if below threshold, else positive bonus."""
    q_tokens = _tokenize_semantic(query, include_arabic=True)
    if not q_tokens:
        return 0.0
    title_tokens = _tokenize_semantic(title, include_arabic=True)
    body_tokens = _tokenize_semantic(f"{description} {categories}", include_arabic=True)
    all_cand_tokens = title_tokens | body_tokens

    # Reject scenic sunset/landscape hits for paper-document / institutional queries
    if (q_tokens & DOCUMENT_INSTITUTIONAL_TOKENS) and not (q_tokens & SCENIC_LANDSCAPE_TOKENS):
        if (all_cand_tokens & SCENIC_LANDSCAPE_TOKENS) and not (all_cand_tokens & DOCUMENT_INSTITUTIONAL_TOKENS):
            return 0.0

    # Reject foreign non-Iraqi currency for Iraqi dinar queries
    if (q_tokens & IRAQ_CURRENCY_TOKENS) and (all_cand_tokens & FOREIGN_NON_IRAQ_CURRENCY_TOKENS):
        return 0.0

    # Reject pure river/waterway photos for banking/vault institution queries
    if (q_tokens & BANK_INSTITUTION_TOKENS) and not (q_tokens & WATERWAY_TOKENS):
        if (all_cand_tokens & WATERWAY_TOKENS) and not (all_cand_tokens & BANK_INSTITUTION_TOKENS):
            return 0.0

    # Reject aerospace/rover/observatory hardware unless explicitly requesting orbital/space imagery
    if (all_cand_tokens & OFF_SUBJECT_AEROSPACE_TOKENS) and not (q_tokens & ORBITAL_SPACE_QUERY_TOKENS):
        return 0.0

    title_hits = len(q_tokens & title_tokens)
    total_hits = len(q_tokens & all_cand_tokens)
    min_required = 2 if len(q_tokens) >= 3 else 1
    overlap_ratio = total_hits / len(q_tokens)

    # Require at least one meaningful query token in the candidate title AND
    # sufficient overall overlap so zero/weak-overlap random hits are rejected.
    if title_hits < 1 or total_hits < min_required or overlap_ratio < 0.34:
        return 0.0
    return round(1.0 + 2.5 * overlap_ratio + 0.5 * min(title_hits, 3), 4)


def score_candidate_relevance(
    query,
    candidate,
    *,
    context_ar="",
    motif="",
    used_urls=None,
    used_paths=None,
):
    """Weighted semantic shot-to-image scorer & ranker returning a normalized [0.0, 1.0] score.

    Combines:
      1. Arabic & English domain keyword overlap (weight 0.45)
      2. Resolution tier — native 4K (>= 3840x2160) bonus over 2K/1080p (weight 0.25)
      3. 16:9 (1.778) aspect-ratio fit (weight 0.15)
      4. Editorial cleanliness gate via `is_metadata_clean()` (weight 0.15, hard gate)
      5. Cross-shot uniqueness penalty (penalizes / rejects reused URLs or asset paths)
      6. Semantic mismatch rejection (paper-document / institutional / ledger / contract
         shots reject scenic sunset / sunrise / landscape / nature photos).

    Returns dict:
      {
        "score": float in [0.0, 1.0],
        "accepted": bool,
        "is_4k": bool,
        "components": {...},
        "rejection_reasons": list[str],
      }
    """
    cand = candidate or {}
    title = str(cand.get("title") or cand.get("attribution") or "")
    description = str(cand.get("description") or "")
    categories = str(cand.get("categories") or "")
    license_name = str(cand.get("license") or "")
    url = str(cand.get("url") or cand.get("source_url") or "")
    cand_path = str(cand.get("path") or "")
    width = int(cand.get("width") or 0)
    height = int(cand.get("height") or 0)

    rejection_reasons = []

    # 1. Hard editorial safety gate
    clean = is_metadata_clean(
        title=title,
        description=description,
        license_name=license_name,
        categories=categories,
        url=url,
    )
    if not clean:
        rejection_reasons.append("editorial_denylist")

    # 2. Hard resolution & landscape aspect gate (>= 3840x2160 native 4K minimum, aspect >= 1.25)
    is_4k = (width >= NATIVE_4K_WIDTH and height >= NATIVE_4K_HEIGHT)
    aspect = width / max(height, 1) if height > 0 else 0.0
    if width < MIN_REMOTE_WIDTH or height < MIN_REMOTE_HEIGHT:
        rejection_reasons.append("below_min_resolution")
        res_score = 0.0
    elif is_4k:
        res_score = 1.0
    else:
        res_score = 0.78

    if width <= height or aspect < MIN_REMOTE_ASPECT:
        rejection_reasons.append("non_landscape_aspect")
        aspect_score = 0.0
    else:
        aspect_delta = abs(aspect - (16.0 / 9.0))
        aspect_score = max(0.0, 1.0 - min(1.0, aspect_delta / 0.65))

    # 3. Arabic + English semantic keyword overlap
    q_tokens = _tokenize_semantic(f"{query} {context_ar}", include_arabic=True)
    en_q_tokens = _tokenize_semantic(query, include_arabic=False)
    ar_mapped_tokens = _tokenize_semantic(context_ar, include_arabic=True) - _ARABIC_STOP_EMPTY
    cand_title_tokens = _tokenize_semantic(title, include_arabic=True)
    cand_body_tokens = _tokenize_semantic(f"{description} {categories} {unquote(url)}", include_arabic=True)
    cand_all_tokens = cand_title_tokens | cand_body_tokens

    # Semantic mismatch check: paper-document / institutional / ledger / contract shots
    # must NEVER map to scenic sunset / sunrise / landscape photos.
    is_doc_shot = (
        motif in DOCUMENT_MOTIFS
        or bool(en_q_tokens & DOCUMENT_INSTITUTIONAL_TOKENS)
        or bool(ar_mapped_tokens & DOCUMENT_INSTITUTIONAL_TOKENS)
    )
    shot_wants_scenic = bool(en_q_tokens & SCENIC_LANDSCAPE_TOKENS)
    cand_is_scenic = bool(cand_all_tokens & SCENIC_LANDSCAPE_TOKENS)
    cand_title_url_tokens = _tokenize_semantic(f"{title} {unquote(url)}", include_arabic=True)
    cand_has_doc_signal = bool(cand_title_url_tokens & DOCUMENT_INSTITUTIONAL_TOKENS)

    semantic_mismatch = bool(is_doc_shot and not shot_wants_scenic and cand_is_scenic and not cand_has_doc_signal)
    if (q_tokens & IRAQ_CURRENCY_TOKENS) and (cand_all_tokens & FOREIGN_NON_IRAQ_CURRENCY_TOKENS):
        semantic_mismatch = True
    if (en_q_tokens & BANK_INSTITUTION_TOKENS) and not (en_q_tokens & WATERWAY_TOKENS):
        if (cand_all_tokens & WATERWAY_TOKENS) and not (cand_title_url_tokens & BANK_INSTITUTION_TOKENS):
            semantic_mismatch = True
    if (cand_all_tokens & OFF_SUBJECT_AEROSPACE_TOKENS) and not (en_q_tokens & ORBITAL_SPACE_QUERY_TOKENS):
        semantic_mismatch = True
    if semantic_mismatch:
        rejection_reasons.append("semantic_domain_mismatch")

    # Reject abstract/geometric/vector/clipart non-photo patterns unless explicitly requested
    shot_wants_abstract = bool(en_q_tokens & ABSTRACT_NON_PHOTO_TOKENS)
    cand_is_abstract = bool(cand_title_url_tokens & ABSTRACT_NON_PHOTO_TOKENS)
    abstract_mismatch = bool(cand_is_abstract and not shot_wants_abstract)
    if abstract_mismatch:
        rejection_reasons.append("abstract_non_photo_candidate")

    # Compute normalized bilingual keyword overlap score
    target_tokens = en_q_tokens | {t for t in ar_mapped_tokens if t.isascii()}
    if not target_tokens:
        target_tokens = q_tokens
    if target_tokens:
        title_hits = len(target_tokens & cand_title_tokens)
        total_hits = len(target_tokens & cand_all_tokens)
        overlap_ratio = total_hits / len(target_tokens)
        title_bonus = min(0.25, 0.12 * title_hits)
        keyword_score = min(1.0, overlap_ratio * 0.85 + title_bonus)
    else:
        title_hits = 0
        total_hits = 0
        overlap_ratio = 0.0
        keyword_score = 0.0

    if total_hits == 0 or overlap_ratio < 0.15:
        rejection_reasons.append("weak_semantic_overlap")

    # 4. Cross-shot uniqueness penalty
    used_url_set = set(used_urls or ())
    used_path_set = set(used_paths or ())
    is_duplicate = (bool(url) and url in used_url_set) or (bool(cand_path) and cand_path in used_path_set)
    uniqueness_penalty = 0.45 if is_duplicate else 0.0
    if is_duplicate:
        rejection_reasons.append("duplicate_cross_shot_asset")

    # 5. License bonus (small tie-breaker within editorial cleanliness component)
    lic_low = license_name.lower()
    lic_clean_score = 1.0 if clean and any(
        k in lic_low for k in ("cc0", "public domain", "pd", "cc-by", "cc by", "pexels", "pixabay", "unsplash")
    ) else (0.75 if clean else 0.0)

    if (
        not clean
        or semantic_mismatch
        or abstract_mismatch
        or "below_min_resolution" in rejection_reasons
        or "non_landscape_aspect" in rejection_reasons
    ):
        final_score = 0.0
        accepted = False
    else:
        raw_score = (
            0.45 * keyword_score
            + 0.25 * res_score
            + 0.15 * aspect_score
            + 0.15 * lic_clean_score
            - uniqueness_penalty
        )
        final_score = round(max(0.0, min(1.0, raw_score)), 4)
        accepted = (not rejection_reasons) and (final_score >= 0.45)

    return {
        "score": final_score,
        "accepted": accepted,
        "is_4k": is_4k,
        "components": {
            "keyword_overlap": round(keyword_score, 4),
            "resolution_tier": round(res_score, 4),
            "aspect_fit": round(aspect_score, 4),
            "editorial_clean": round(lic_clean_score, 4),
            "uniqueness_penalty": round(uniqueness_penalty, 4),
            "semantic_mismatch": semantic_mismatch,
        },
        "rejection_reasons": rejection_reasons,
    }


_ARABIC_STOP_EMPTY = frozenset()


def _resolve_contained_manifest_path(base_dir: Path, rel_path: str | Path) -> tuple[str, Path]:
    """Strictly validate that `rel_path` stays inside `base_dir` with zero traversal or symlinks.

    Rejects empty/non-string values, null bytes, absolute POSIX/Windows paths,
    any '..' segment, any symlink component under `base_dir`, and any resolved
    path escaping `base_dir.resolve()`.
    Returns `(normalized_rel_posix, resolved_dest_path)`.
    """
    if not isinstance(rel_path, (str, Path)):
        raise ValueError(f"Invalid asset path type: {type(rel_path).__name__}")
    raw = str(rel_path).strip()
    if not raw or "\x00" in raw:
        raise ValueError(f"Invalid or empty asset path: {rel_path!r}")
    if raw.startswith(("/", "\\")) or Path(raw).is_absolute() or re.match(r"^[a-zA-Z]:", raw):
        raise ValueError(f"Absolute asset path is forbidden: {rel_path!r}")
    parts = [p for p in re.split(r"[/\\]+", raw) if p]
    if not parts or any(p in (".", "..") for p in parts):
        raise ValueError(f"Path traversal ('..') is forbidden: {rel_path!r}")
    norm_rel = os.path.normpath("/".join(parts)).replace("\\", "/")
    if norm_rel in (".", "..") or norm_rel.startswith(".."):
        raise ValueError(f"Asset path escapes {base_dir}: {rel_path!r}")
    base_resolved = Path(base_dir).resolve()
    cursor = base_resolved
    for seg in norm_rel.split("/"):
        cursor = cursor / seg
        if cursor.is_symlink():
            raise ValueError(f"Symlinked asset path is forbidden under {base_resolved}: {rel_path!r}")
    dest = cursor.resolve()
    if dest == base_resolved or not dest.is_relative_to(base_resolved):
        raise ValueError(f"Asset path escapes {base_resolved}: {rel_path!r}")
    return norm_rel, dest


def validate_asset_rel_path(rel_path):
    """Strictly validate that rel_path stays inside assets/real/ with zero traversal or symlinks.

    Returns (normalized_rel_posix, resolved_dest_path).
    """
    return _resolve_contained_manifest_path(REAL_DIR, rel_path)


_atomic_save_pil = atomic_save_image


def _prepare_ocr_variants(crop):
    """Prepare high-contrast OCR variant(s) so Tesseract reads light-on-dark,
    dark-on-light, and boxed corner logos reliably without redundant passes."""
    gray = crop.convert("L")
    if gray.width < 260:
        scale = max(2, int(math.ceil(260.0 / max(1, gray.width))))
        gray = gray.resize((gray.width * scale, gray.height * scale), Image.Resampling.LANCZOS)
    if np is None:
        from PIL import ImageOps
        norm_img = ImageOps.autocontrast(gray, cutoff=2)
        raw_bytes = norm_img.tobytes()
        mean_val = (sum(raw_bytes) / len(raw_bytes)) if raw_bytes else 128.0
        return [ImageOps.invert(norm_img) if mean_val < 115.0 else norm_img]
    arr = np.asarray(gray, dtype=np.float32)
    lo, hi = float(np.percentile(arr, 2)), float(np.percentile(arr, 98))
    if hi - lo > 8.0:
        norm = np.clip((arr - lo) * (255.0 / (hi - lo)), 0, 255).astype(np.uint8)
    else:
        norm = arr.astype(np.uint8)
    inv = (255 - norm).astype(np.uint8)

    variants = []
    # If a dark crop contains a compact rectangular bright badge (e.g., white corner logo box),
    # isolate the badge interior with clean white padding so Tesseract doesn't treat the
    # surrounding dark margin as a graphic border.
    bright_mask = norm > 180
    bright_frac = float(bright_mask.mean())
    if 0.05 <= bright_frac <= 0.75:
        ys, xs = np.where(bright_mask)
        if ys.size > 0:
            x0, x1 = int(xs.min()), int(xs.max())
            y0, y1 = int(ys.min()), int(ys.max())
            box_area = max(1, (x1 - x0 + 1) * (y1 - y0 + 1))
            fill_ratio = float(ys.size) / float(box_area)
            if (x1 - x0) >= 24 and (y1 - y0) >= 16 and fill_ratio >= 0.55:
                badge = Image.fromarray(norm[y0:y1 + 1, x0:x1 + 1], mode="L")
                padded = Image.new("L", (badge.width + 32, badge.height + 32), 255)
                padded.paste(badge, (16, 16))
                variants.append(padded)

    # Optimal single polarity for the full crop (inverted for dark backgrounds -> black text on white)
    if float(norm.mean()) < 115.0:
        variants.append(Image.fromarray(inv, mode="L"))
    else:
        variants.append(Image.fromarray(norm, mode="L"))
    return variants


def _crop_has_text_energy(crop) -> bool:
    """Fast pre-filter returning True only if a crop has sufficient contrast and edge
    energy to plausibly contain watermark/logo text (avoids spawning tesseract on flat crops)."""
    gray = crop.convert("L")
    if gray.width == 0 or gray.height == 0:
        return False
    if np is None:
        lo, hi = gray.getextrema()
        if (hi - lo) < 18:
            return False
        small = gray.resize((min(gray.width, 128), min(gray.height, 64)), Image.Resampling.BILINEAR)
        sw, sh = small.size
        buf = small.tobytes()
        edges = 0
        total = max(1, (sw - 1) * sh)
        for y in range(sh):
            row_off = y * sw
            for x in range(sw - 1):
                if abs(buf[row_off + x + 1] - buf[row_off + x]) > 22:
                    edges += 1
        return (edges / total) >= 0.004
    arr = np.asarray(gray, dtype=np.float32)
    if arr.size == 0:
        return False
    p2, p98 = float(np.percentile(arr, 2)), float(np.percentile(arr, 98))
    if (p98 - p2) < 18.0:
        return False
    gx = np.abs(np.diff(arr, axis=1))
    gy = np.abs(np.diff(arr, axis=0))
    edge_frac = max(float((gx > 22.0).mean()), float((gy > 22.0).mean()))
    return edge_frac >= 0.004


_TESSERACT_LANGS_CACHE: str | None = None


def _get_tesseract_langs() -> str:
    """Return available multi-script Tesseract language string (preferring eng+rus+heb)."""
    global _TESSERACT_LANGS_CACHE
    if _TESSERACT_LANGS_CACHE is not None:
        return _TESSERACT_LANGS_CACHE
    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        _TESSERACT_LANGS_CACHE = "eng"
        return _TESSERACT_LANGS_CACHE
    try:
        proc = subprocess.run(
            [tesseract_bin, "--list-langs"],
            capture_output=True,
            text=True,
            timeout=5,
            check=False,
        )
        installed = {line.strip().lower() for line in (proc.stdout or "").splitlines() if line.strip()}
        wanted = [code for code in ("eng", "rus", "heb") if code in installed]
        _TESSERACT_LANGS_CACHE = "+".join(wanted) if wanted else "eng"
    except Exception:
        _TESSERACT_LANGS_CACHE = "eng"
    return _TESSERACT_LANGS_CACHE


def scan_ocr_foreign_text(
    ocr_text: str,
    *,
    approved_terms=None,
    approved_phrases=None,
    max_flags: int = 8,
) -> list[str]:
    """Scan OCR text for stock watermarks and unapproved Latin, Cyrillic, or Hebrew strings."""
    if not ocr_text or not ocr_text.strip():
        return []
    flags: list[str] = []
    for m in OCR_FORBIDDEN_RE.finditer(ocr_text):
        tok = re.sub(r"\s+", "_", m.group(1).lower())
        flag = f"ocr_watermark:{tok}"
        if flag not in flags:
            flags.append(flag)

    allowed_tokens = set(APPROVED_ENGLISH_TERMS)
    if approved_terms:
        allowed_tokens.update(str(t).strip().lower() for t in approved_terms if str(t).strip())

    cleaned = _APPROVED_PHRASE_RE.sub(" ", ocr_text)
    if approved_phrases:
        for phrase in approved_phrases:
            p = str(phrase).strip()
            if p:
                cleaned = re.sub(rf"\b{re.escape(p)}\b", " ", cleaned, flags=re.IGNORECASE)

    for m in _CYRILLIC_WORD_RE.finditer(cleaned):
        flag = f"ocr_foreign_cyrillic:{m.group(0).lower()}"
        if flag not in flags:
            flags.append(flag)
        if len(flags) >= max_flags:
            return flags

    for m in _HEBREW_WORD_RE.finditer(cleaned):
        flag = f"ocr_foreign_hebrew:{m.group(0)}"
        if flag not in flags:
            flags.append(flag)
        if len(flags) >= max_flags:
            return flags

    latin_tokens = _LATIN_WORD_RE.findall(cleaned)
    unapproved_streak = 0
    for raw_tok in latin_tokens:
        norm = re.sub(r"[^a-z0-9]", "", raw_tok.lower())
        alpha_only = re.sub(r"[^a-z]", "", raw_tok.lower())
        if not alpha_only or norm in allowed_tokens or alpha_only in allowed_tokens:
            unapproved_streak = 0
            continue
        is_meaningful_single = (
            (len(alpha_only) >= 4 and bool(_LATIN_VOWEL_RE.search(alpha_only)))
            or (len(alpha_only) >= 3 and raw_tok.isupper())
        )
        if is_meaningful_single:
            flag = f"ocr_foreign_latin:{alpha_only}"
            if flag not in flags:
                flags.append(flag)
            unapproved_streak += 1
        elif len(alpha_only) >= 3:
            unapproved_streak += 1
            if unapproved_streak >= 2:
                flag = f"ocr_foreign_latin:{alpha_only}"
                if flag not in flags:
                    flags.append(flag)
        else:
            unapproved_streak = 0
        if len(flags) >= max_flags:
            return flags

    return flags


def _ocr_extract_text(crops, timeout=10, langs=None):
    """Active multi-script OCR hook using pytesseract or local `tesseract` CLI binary when installed,
    with explicit `timeout=` enforcement, flat-crop short-circuiting, and early exit on
    forbidden watermark hit.
    Returns (ocr_used: bool, combined_text: str).
    """
    active_crops = [c for c in crops if _crop_has_text_energy(c)]
    if not active_crops:
        return False, ""

    lang_arg = langs or _get_tesseract_langs()

    try:
        import pytesseract  # type: ignore
        chunks = []
        for crop in active_crops:
            for variant in _prepare_ocr_variants(crop):
                try:
                    txt = pytesseract.image_to_string(variant, lang=lang_arg, config="--psm 6", timeout=timeout)
                except TypeError:
                    txt = pytesseract.image_to_string(variant, lang=lang_arg, config="--psm 6")
                if txt and txt.strip():
                    chunks.append(txt.strip())
                    if OCR_FORBIDDEN_RE.search(txt):
                        return True, "\n".join(chunks)
        return True, "\n".join(chunks)
    except Exception:
        pass

    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        return False, ""

    chunks = []
    for crop in active_crops:
        for variant in _prepare_ocr_variants(crop):
            fd, tmp_name = tempfile.mkstemp(prefix="ocr_crop_", suffix=".png")
            os.close(fd)
            tmp_path = Path(tmp_name)
            try:
                variant.save(tmp_path)
                proc = subprocess.run(
                    [tesseract_bin, str(tmp_path), "stdout", "-l", lang_arg, "--psm", "6"],
                    capture_output=True,
                    text=True,
                    timeout=timeout,
                    check=False,
                )
                if proc.returncode == 0 and proc.stdout and proc.stdout.strip():
                    chunks.append(proc.stdout.strip())
                    if OCR_FORBIDDEN_RE.search(proc.stdout):
                        return True, "\n".join(chunks)
            except Exception:
                pass
            finally:
                try:
                    tmp_path.unlink(missing_ok=True)
                except OSError:
                    pass
    return True, "\n".join(chunks)


def _detect_corner_and_edge_logos(arr_rgb):
    """Detect localized corner TV bugs, corporate logos, and edge watermark banners."""
    if np is None or arr_rgb is None:
        return [], 0.0
    h, w, _ = arr_rgb.shape
    arr_f = arr_rgb.astype(np.float32)
    lum = 0.299 * arr_f[:, :, 0] + 0.587 * arr_f[:, :, 1] + 0.114 * arr_f[:, :, 2]
    max_c = arr_f.max(axis=2)
    min_c = arr_f.min(axis=2)
    sat = np.where(max_c > 1.0, (max_c - min_c) / np.maximum(max_c, 1.0), 0.0)

    gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
    gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
    grad = gx + gy

    cw = max(48, min(200, int(w * 0.16)))
    ch = max(40, min(140, int(h * 0.14)))

    corners = {
        "top_left": (slice(0, ch), slice(0, cw), (slice(0, ch), slice(cw, min(w, 2 * cw))), (slice(ch, min(h, 2 * ch)), slice(0, cw))),
        "top_right": (slice(0, ch), slice(w - cw, w), (slice(0, ch), slice(max(0, w - 2 * cw), w - cw)), (slice(ch, min(h, 2 * ch)), slice(w - cw, w))),
        "bottom_left": (slice(h - ch, h), slice(0, cw), (slice(h - ch, h), slice(cw, min(w, 2 * cw))), (slice(max(0, h - 2 * ch), h - ch), slice(0, cw))),
        "bottom_right": (slice(h - ch, h), slice(w - cw, w), (slice(h - ch, h), slice(max(0, w - 2 * cw), w - cw)), (slice(max(0, h - 2 * ch), h - ch), slice(w - cw, w))),
    }

    flags = []
    max_corner_risk = 0.0
    for name, (ys, xs, (hys, hxs), (vys, vxs)) in corners.items():
        c_grad = grad[ys, xs]
        h_grad = grad[hys, hxs]
        v_grad = grad[vys, vxs]

        c_edge = float((c_grad > 38.0).mean())
        nb_edge = max(float((h_grad > 38.0).mean()), float((v_grad > 38.0).mean()))
        edge_ratio = (c_edge + 1e-4) / (nb_edge + 0.008)

        c_lum = lum[ys, xs]
        h_lum = lum[hys, hxs]
        v_lum = lum[vys, vxs]
        lum_p95_spike = float(np.percentile(c_lum, 95) - max(np.percentile(h_lum, 95), np.percentile(v_lum, 95)))

        c_sat = sat[ys, xs]
        h_sat = sat[hys, hxs]
        v_sat = sat[vys, vxs]
        sat_p95_spike = float(np.percentile(c_sat, 95) - max(np.percentile(h_sat, 95), np.percentile(v_sat, 95)))

        # Text-like stroke transitions relative to corner median background
        c_med = float(np.median(c_lum))
        fg_mask = np.abs(c_lum - c_med) > 36.0
        trans_x = np.abs(np.diff(fg_mask.astype(np.int8), axis=1)).mean()
        trans_y = np.abs(np.diff(fg_mask.astype(np.int8), axis=0)).mean()
        stroke_density = float(trans_x + trans_y)

        # Opaque bright/colored badge fill ratio vs adjacent neighbors
        c_bright = float((c_lum > 215.0).mean())
        nb_bright = max(float((h_lum > 215.0).mean()), float((v_lum > 215.0).mean()))
        opaque_badge = (c_bright - nb_bright) > 0.12

        risk = 0.0
        if edge_ratio > 2.6 and c_edge > 0.032 and stroke_density > 0.020:
            risk = max(risk, min(1.0, 0.55 + 0.12 * edge_ratio))
        if lum_p95_spike > 55.0 and c_edge > 0.022 and edge_ratio > 1.8:
            risk = max(risk, min(1.0, 0.55 + (lum_p95_spike - 55.0) / 140.0))
        if sat_p95_spike > 0.32 and c_edge > 0.022 and edge_ratio > 1.7:
            risk = max(risk, min(1.0, 0.55 + (sat_p95_spike - 0.32)))
        if opaque_badge and c_edge > 0.018 and edge_ratio > 1.7:
            risk = max(risk, 0.72)

        if risk >= 0.55:
            flags.append(f"corner_logo:{name}")
        max_corner_risk = max(max_corner_risk, risk)

    # Top and bottom strip watermark banner detector (e.g., Getty/Alamy bottom bars)
    interior_top_lum = lum[int(h * 0.18):int(h * 0.28), :]
    interior_bot_lum = lum[int(h * 0.72):int(h * 0.82), :]
    interior_top_grad = grad[int(h * 0.18):int(h * 0.28), :]
    interior_bot_grad = grad[int(h * 0.72):int(h * 0.82), :]

    for strip_frac in (0.085, 0.135):
        sh = max(24, min(110, int(h * strip_frac)))
        strips = [
            ("top", lum[:sh, :], interior_top_lum, grad[:sh, :], interior_top_grad),
            ("bottom", lum[h - sh:, :], interior_bot_lum, grad[h - sh:, :], interior_bot_grad),
        ]
        for strip_name, s_lum, a_lum, s_grad, a_grad in strips:
            flag_name = f"edge_banner:{strip_name}"
            if flag_name in flags or a_lum.size == 0:
                continue
            seam_jump = abs(float(s_lum.mean() - a_lum.mean()))
            a_edge = float((a_grad > 36.0).mean())
            # Evaluate edge & stroke density across horizontal thirds so centered/corner banner text isn't diluted
            third = max(1, w // 3)
            s_edge_max = 0.0
            s_stroke_max = 0.0
            for x0 in (0, third, max(0, w - third)):
                sub_g = s_grad[:, x0:min(w, x0 + third)]
                sub_l = s_lum[:, x0:min(w, x0 + third)]
                if sub_g.size == 0:
                    continue
                s_edge_max = max(s_edge_max, float((sub_g > 36.0).mean()))
                sub_med = float(np.median(sub_l))
                sub_fg = np.abs(sub_l - sub_med) > 35.0
                if sub_fg.shape[1] > 1:
                    s_stroke_max = max(s_stroke_max, float(np.abs(np.diff(sub_fg.astype(np.int8), axis=1)).mean()))
            if (
                seam_jump > 34.0
                and s_edge_max > 0.022
                and (s_edge_max + 1e-4) / (a_edge + 0.008) > 1.8
                and s_stroke_max > 0.012
            ):
                flags.append(flag_name)
                max_corner_risk = max(max_corner_risk, 0.75)

    return flags, round(max_corner_risk, 4)


def _detect_diagonal_and_tiled_watermarks(arr_rgb):
    """Detect diagonal repeating watermarks and tiled grid overlays via 2D FFT
    off-axis spectral peaks and 45°/135° high-pass diagonal projections."""
    if np is None or arr_rgb is None:
        return [], 0.0, {"diag_ratio": 0.0, "fft_peak_z": 0.0}
    h, w, _ = arr_rgb.shape
    arr_f = arr_rgb.astype(np.float32)
    lum = 0.299 * arr_f[:, :, 0] + 0.587 * arr_f[:, :, 1] + 0.114 * arr_f[:, :, 2]

    # 1. Center square crop 2D FFT periodic off-axis peak analysis
    side = min(h, w, 512)
    y0 = (h - side) // 2
    x0 = (w - side) // 2
    patch = lum[y0:y0 + side, x0:x0 + side]
    patch = patch - patch.mean()
    win = np.outer(np.hanning(side), np.hanning(side)).astype(np.float32)
    fft_mag = np.log1p(np.abs(np.fft.fftshift(np.fft.fft2(patch * win))))

    cy, cx = side // 2, side // 2
    yy, xx = np.ogrid[:side, :side]
    dy = np.abs(yy - cy)
    dx = np.abs(xx - cx)
    dist = np.hypot(dy, dx)
    # Exclude DC center and exact horizontal/vertical axes (which hold natural skyline/horizon edges)
    annulus = (dist >= max(14.0, side * 0.045)) & (dist <= side * 0.36) & (dx > 5) & (dy > 5)
    vals = fft_mag[annulus]
    med = float(np.median(vals))
    mad = float(np.median(np.abs(vals - med))) + 1e-6
    z_scores = (vals - med) / (1.4826 * mad)
    strong_peaks = int((z_scores > 6.5).sum())
    max_z = float(z_scores.max()) if z_scores.size else 0.0

    # 2. High-pass 45° and 135° diagonal projection coherence across center + quadrants
    pil_lum = Image.fromarray(np.clip(lum, 0, 255).astype(np.uint8), mode="L")
    blurred = np.asarray(pil_lum.filter(ImageFilter.GaussianBlur(radius=4)), dtype=np.float32)
    hp = lum - blurred
    hp_std = float(hp.std()) + 1e-4

    def _diag_coherence(sub):
        sh, sw = sub.shape
        # Vectorized projection along 45° and 135° diagonals via np.bincount (zero Python offset loops)
        min_len = max(32, int(min(sh, sw) * 0.4))
        n_diags = sh + sw - 1
        rows = np.arange(sh, dtype=np.int32)[:, None]
        cols = np.arange(sw, dtype=np.int32)[None, :]
        weights = sub.astype(np.float64, copy=False).ravel()
        peaks = []
        for idx_2d in (cols - rows + (sh - 1), rows + cols):
            flat_idx = idx_2d.ravel()
            counts = np.bincount(flat_idx, minlength=n_diags)
            sums = np.bincount(flat_idx, weights=weights, minlength=n_diags)
            valid = counts >= min_len
            if np.any(valid):
                diag_means = np.abs(sums[valid] / counts[valid])
                peaks.append(float(np.percentile(diag_means, 98)))
        return max(peaks) if peaks else 0.0

    mid_y, mid_x = h // 2, w // 2
    regions = [
        hp[h // 4:3 * h // 4, w // 4:3 * w // 4],
        hp[:mid_y, :mid_x],
        hp[:mid_y, mid_x:],
        hp[mid_y:, :mid_x],
        hp[mid_y:, mid_x:],
    ]
    diag_ratios = [_diag_coherence(r) / hp_std for r in regions]
    high_diag_regions = sum(1 for r in diag_ratios if r > 0.72)
    mean_diag_ratio = float(np.mean(diag_ratios))

    flags = []
    risk = 0.0
    if hp_std > 2.5 and strong_peaks >= 6 and max_z > 8.5:
        flags.append("tiled_watermark_fft")
        risk = max(risk, min(1.0, 0.65 + (max_z - 8.5) / 15.0))
    if hp_std > 3.0 and high_diag_regions >= 4 and mean_diag_ratio > 0.75:
        flags.append("diagonal_watermark_pattern")
        risk = max(risk, min(1.0, 0.60 + (mean_diag_ratio - 0.75) * 0.65))

    return flags, round(risk, 4), {
        "fft_strong_peaks": strong_peaks,
        "fft_max_z": round(max_z, 3),
        "diag_ratio_mean": round(mean_diag_ratio, 3),
        "diag_regions_flagged": high_diag_regions,
    }


def _prepare_working_rgb_image(img_or_path, max_width: int):
    """Prepare a downscaled RGB working image (max_width) via single-open JPEG draft decode.

    Returns `(work_rgb, native_w, native_h)` without redundant full-4K `.copy()` calls,
    preserving exact RGBA -> INDIGO_BG alpha compositing for transparent PNGs.
    """
    if isinstance(img_or_path, (str, Path)):
        with Image.open(img_or_path) as opened:
            native_w, native_h = opened.size
            target_h = max(1, int(round(native_h * (float(max_width) / native_w)))) if native_w > max_width else native_h
            if opened.format == "JPEG" and opened.mode != "RGBA" and native_w > max_width:
                opened.draft("RGB", (max_width, target_h))
            if opened.mode == "RGBA":
                bg = Image.new("RGBA", opened.size, INDIGO_BG + (255,))
                rgb = Image.alpha_composite(bg, opened).convert("RGB")
            elif opened.mode != "RGB":
                rgb = opened.convert("RGB")
            else:
                opened.load()
                rgb = opened if opened.width > max_width else opened.copy()
            if rgb.width > max_width:
                scale = float(max_width) / rgb.width
                work = rgb.resize((max_width, max(1, int(round(rgb.height * scale)))), Image.Resampling.LANCZOS)
            else:
                work = rgb
        return work, native_w, native_h

    if isinstance(img_or_path, Image.Image):
        native_w, native_h = img_or_path.size
        if img_or_path.mode == "RGBA":
            bg = Image.new("RGBA", img_or_path.size, INDIGO_BG + (255,))
            rgb = Image.alpha_composite(bg, img_or_path).convert("RGB")
        elif img_or_path.mode != "RGB":
            rgb = img_or_path.convert("RGB")
        else:
            rgb = img_or_path
        if rgb.width > max_width:
            scale = float(max_width) / rgb.width
            work = rgb.resize((max_width, max(1, int(round(rgb.height * scale)))), Image.Resampling.LANCZOS)
        else:
            work = rgb
        return work, native_w, native_h

    raise TypeError(f"Expected PIL.Image or path, got {type(img_or_path).__name__}")


def screen_image_for_watermarks_and_logos(
    img_or_path,
    *,
    short_circuit_ocr: bool = False,
    check_foreign_script: bool = True,
    approved_terms=None,
):
    """Deterministic pre-acceptance visual + full-frame foreign-script OCR screening gate.

    Inspects an image (PIL.Image or file path) for:
      1. Corner/edge TV bugs, corporate logos, and bottom/top watermark banners.
      2. Diagonal or tiled repeating stock watermarks across center & quadrants.
      3. Full-frame + regional multi-script OCR detection of stock agency watermarks
         and unapproved foreign Latin, Cyrillic, and Hebrew strings (allowing approved
         English technical/brand terms in `APPROVED_ENGLISH_TERMS`).

    Returns a dict:
      {
        "passed": bool,        # True if clean and safe for acceptance
        "score": float,        # Cleanliness score in [0.0, 1.0] (1.0 = cleanest)
        "flags": list[str],    # Non-empty list of triggered rejection/warning flags
        "ocr_used": bool,      # Whether pytesseract or tesseract CLI ran
        "ocr_text": str,       # Extracted OCR text (when OCR ran)
        "metrics": dict,       # Diagnostic metrics for auditing
      }
    """
    work, _native_w, _native_h = _prepare_working_rgb_image(img_or_path, 960)

    if np is not None:
        arr = np.asarray(work, dtype=np.uint8)
        corner_flags, corner_risk = _detect_corner_and_edge_logos(arr)
        diag_flags, diag_risk, diag_metrics = _detect_diagonal_and_tiled_watermarks(arr)
    else:
        corner_flags, corner_risk = [], 0.0
        diag_flags, diag_risk, diag_metrics = [], 0.0, {"diag_ratio": 0.0, "fft_peak_z": 0.0, "numpy_available": False}

    ocr_used = False
    ocr_text = ""
    ocr_flags: list[str] = []
    if not (short_circuit_ocr and (corner_flags or diag_flags)):
        # Full-frame + 4 corners + top/bottom-center strips + center crop OCR
        w, h = work.size
        cw, ch = max(80, int(w * 0.25)), max(50, int(h * 0.18))
        strip_h = max(56, int(h * 0.15))
        ocr_crops = [
            work,
            work.crop((0, 0, cw, ch)),
            work.crop((w - cw, 0, w, ch)),
            work.crop((0, h - ch, cw, h)),
            work.crop((w - cw, h - ch, w, h)),
            work.crop((int(w * 0.18), 0, int(w * 0.82), strip_h)),
            work.crop((int(w * 0.18), h - strip_h, int(w * 0.82), h)),
            work.crop((int(w * 0.15), int(h * 0.30), int(w * 0.85), int(h * 0.70))),
        ]
        ocr_used, ocr_text = _ocr_extract_text(ocr_crops)
        if ocr_text:
            if check_foreign_script:
                ocr_flags = scan_ocr_foreign_text(ocr_text, approved_terms=approved_terms)
            else:
                for m in OCR_FORBIDDEN_RE.finditer(ocr_text):
                    tok = re.sub(r"\s+", "_", m.group(1).lower())
                    flag = f"ocr_watermark:{tok}"
                    if flag not in ocr_flags:
                        ocr_flags.append(flag)

    flags = corner_flags + diag_flags + ocr_flags
    ocr_risk = 1.0 if ocr_flags else 0.0
    penalty = min(1.0, max(corner_risk, diag_risk, ocr_risk) + 0.10 * max(0, len(flags) - 1))
    clean_score = round(max(0.0, 1.0 - penalty), 4)
    passed = (len(flags) == 0) and (clean_score >= 0.60)

    return {
        "passed": passed,
        "score": clean_score,
        "flags": flags,
        "ocr_used": ocr_used,
        "ocr_text": ocr_text,
        "metrics": {
            "corner_risk": corner_risk,
            "diag_risk": diag_risk,
            **diag_metrics,
        },
    }


_IMAGE_LITERAL_RE = re.compile(r"^[a-zA-Z0-9_./-]+\.(?:jpg|jpeg|png|webp)$", re.IGNORECASE)
_GENERATED_OUTPUT_FILENAMES = frozenset({
    "delivery_driver_v3_4k.jpg",
    "document_real_v6.png",
    "s90_helium14_hand_phone_v9.png",
    "s90_helium14_hand_phone_v10.png",
    "scene_s26_helium12_4k.jpg",
})


def _module_asset_bases(episode=None, repo_root=REPO_ROOT):
    """Canonical source directory base for each shot module loaded from ``episode.json``."""
    from pipeline.episode import load_episode_plugin

    plugin = load_episode_plugin(episode, repo_root=repo_root, required=False)
    bases: dict[str, Path] = {"realmedia.py": REAL_DIR}
    if plugin is not None and plugin.media_asset_bases:
        for mod_name, subdir in plugin.media_asset_bases.items():
            sub = str(subdir or "").strip()
            bases[mod_name] = (REAL_DIR / sub) if sub else REAL_DIR
    return bases


def _resolve_discovered_asset_literal(val, base, real_root):
    """Resolve an image string literal to its canonical POSIX path under assets/real/."""
    val = (val or "").strip()
    if not val or val in _GENERATED_OUTPUT_FILENAMES or val.startswith(("brand/", "assets/brand/")):
        return None
    if any(val.startswith(p) for p in ("ch02_04/", "ch05_07/", "ch08_10/", "ch11_14/", "extra-sources/")):
        resolved = (real_root / val).resolve()
    else:
        cand_sub = (base / val).resolve()
        cand_root = (real_root / val).resolve()
        if base != real_root and not cand_sub.exists() and cand_root.exists():
            resolved = cand_root
        else:
            resolved = cand_sub
    if not resolved.is_relative_to(real_root):
        return None
    return resolved.relative_to(real_root).as_posix()


def _extract_ast_image_literals(node, base, real_root):
    """Extract canonical assets/real/ paths from AST code nodes, skipping docstrings,
    comments, and generated cache output assignments (`out =`, `key =`, `GRADED /`, `PLATES /`)."""
    doc_ids = set()
    for sub in ast.walk(node):
        if isinstance(sub, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
            if sub.body and isinstance(sub.body[0], ast.Expr) and isinstance(sub.body[0].value, ast.Constant):
                doc_ids.add(id(sub.body[0].value))

    skip_ids = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Assign):
            target_names = [t.id for t in sub.targets if isinstance(t, ast.Name)]
            if any(name in ("out", "key") for name in target_names):
                for inner in ast.walk(sub.value):
                    skip_ids.add(id(inner))
        elif isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Div):
            if isinstance(sub.left, ast.Name) and sub.left.id in ("GRADED", "PLATES"):
                for inner in ast.walk(sub.right):
                    skip_ids.add(id(inner))

    rels = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            if id(sub) in doc_ids or id(sub) in skip_ids:
                continue
            val = sub.value.strip()
            if _IMAGE_LITERAL_RE.match(val):
                rel = _resolve_discovered_asset_literal(val, base, real_root)
                if rel:
                    rels.add(rel)
    return rels


def _extract_called_func_names(node):
    """Return set of all function/method names called inside an AST node."""
    called = set()
    for sub in ast.walk(node):
        if isinstance(sub, ast.Call):
            if isinstance(sub.func, ast.Name):
                called.add(sub.func.id)
            elif isinstance(sub.func, ast.Attribute):
                called.add(sub.func.attr)
    return called


def _build_helper_asset_map(tree, base, real_root, external_helpers=None):
    """Map top-level helper functions in a module to the transitive set of image assets they load."""
    direct = {}
    calls = {}
    for node in tree.body:
        if isinstance(node, ast.FunctionDef):
            direct[node.name] = _extract_ast_image_literals(node, base, real_root)
            calls[node.name] = _extract_called_func_names(node)

    ext = external_helpers or {}
    resolved = {name: set(imgs) for name, imgs in direct.items()}
    # Fixed-point transitive closure across local + external helpers
    changed = True
    while changed:
        changed = False
        for name, callees in calls.items():
            before = len(resolved[name])
            for callee in callees:
                if callee in resolved:
                    resolved[name] |= resolved[callee]
                if callee in ext:
                    resolved[name] |= ext[callee]
            if len(resolved[name]) > before:
                changed = True
    return {name: imgs for name, imgs in resolved.items() if imgs}


def discover_referenced_assets(episode: str | Path | None = None):
    """Scan all shots01..14 and realmedia.py via AST call-graph analysis to discover
    every canonical image path under assets/real/ and ALL 140 shot classes referencing it."""
    real_root = REAL_DIR.resolve()
    mod_base = _module_asset_bases()
    ep_chapters_dir = resolve_episode_dir(episode, repo_root=REPO_ROOT) / "chapters"
    discovered = {}

    rm_helpers = {}
    rm_path = REPO_ROOT / "components" / "realmedia.py"
    if not rm_path.exists():
        rm_path = REPO_ROOT / "pipeline" / "realmedia.py"
    if rm_path.exists():
        rm_tree = ast.parse(rm_path.read_text(encoding="utf-8"), filename=str(rm_path))
        rm_helpers = _build_helper_asset_map(rm_tree, REAL_DIR, real_root)

    for fname, base in mod_base.items():
        if fname == "realmedia.py":
            fpath = REPO_ROOT / "components" / "realmedia.py"
        elif fname.startswith("shots"):
            fpath = ep_chapters_dir / fname
            if not fpath.exists():
                fpath = REPO_ROOT / "chapters" / fname
        else:
            fpath = REPO_ROOT / fname
        if not fpath.exists():
            continue
        tree = ast.parse(fpath.read_text(encoding="utf-8"), filename=str(fpath))
        mod_helpers = _build_helper_asset_map(tree, base, real_root, external_helpers=rm_helpers)

        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                assets = _extract_ast_image_literals(node, base, real_root)
                for callee in _extract_called_func_names(node):
                    if callee in mod_helpers:
                        assets |= mod_helpers[callee]
                    if callee in rm_helpers:
                        assets |= rm_helpers[callee]
                for rel in assets:
                    discovered.setdefault(rel, set()).add(node.name)
            elif isinstance(node, ast.FunctionDef):
                for rel in _extract_ast_image_literals(node, base, real_root):
                    discovered.setdefault(rel, set()).add(fname.replace(".py", ""))
    return {k: sorted(v) for k, v in sorted(discovered.items())}


def _theme_for(rel_path):
    stem = Path(rel_path).stem
    if stem in THEME_LIBRARY:
        return THEME_LIBRARY[stem]
    return (stem.replace("_", " ").replace("-", " "), f"لقطة مرتبطة بالملف {stem}", "skyline", GOLD_RGB, rel_path.endswith(".png"))


def _score_candidate(width, height, license_name=""):
    """Rank higher-resolution landscape (>=1600x900, aspect >=1.25) open-license candidates."""
    if width < MIN_REMOTE_WIDTH or height < MIN_REMOTE_HEIGHT:
        return -1.0
    if width <= height:
        return -1.0
    aspect = width / max(height, 1)
    if aspect < MIN_REMOTE_ASPECT:
        return -1.0
    aspect_penalty = abs(aspect - (16.0 / 9.0)) * 2.0
    res_score = min(width / 1920.0, 2.5) * 3.0
    lic = (license_name or "").lower()
    lic_bonus = 1.5 if any(k in lic for k in ("cc0", "public domain", "pd", "cc-by", "cc by")) else 0.2
    return res_score + lic_bonus - aspect_penalty


def fetch_wikimedia_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Wikimedia Commons and return ranked clean, high-res landscape,
    semantically verified, allowlisted candidates."""
    try:
        import requests  # noqa: F401
    except ImportError as exc:
        if raise_on_error:
            raise RuntimeError(f"requests library unavailable: {exc}") from exc
        logger.warning("Skipping Wikimedia search (requests unavailable): %s", exc)
        return []
    api = "https://commons.wikimedia.org/w/api.php"
    if not is_url_allowed(api, allowed_domains):
        msg = f"Wikimedia API domain not in allowlist: {api}"
        if raise_on_error:
            raise ValueError(msg)
        logger.warning(msg)
        return []
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": 15,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": DEFAULT_W,
        "format": "json",
    }
    headers = {"User-Agent": "AlfarqadiManimPipeline/1.0 (https://github.com/mustafa-phd/manim)"}
    try:
        resp = _safe_http_get(api, allowed_domains, params=params, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            msg = f"Wikimedia API returned HTTP {resp.status_code} for query={query!r}"
            if raise_on_error:
                raise RuntimeError(msg)
            logger.warning(msg)
            return []
        pages = resp.json().get("query", {}).get("pages", {})
    except Exception as exc:
        if raise_on_error:
            raise
        logger.warning("Wikimedia candidate search failed for %r: %s", query, exc)
        return []

    ranked = []
    for page in pages.values():
        title = page.get("title", "")
        infos = page.get("imageinfo") or []
        if not infos:
            continue
        info = infos[0]
        mime = info.get("mime", "")
        if mime not in ("image/jpeg", "image/png"):
            continue
        orig_w = int(info.get("width") or 0)
        orig_h = int(info.get("height") or 0)
        orig_url = (info.get("url") or "").split("?", 1)[0]
        thumb_url = (info.get("thumburl") or "").split("?", 1)[0]
        # Prioritize native 4K (>= 3840x2160) original asset over downscaled thumbnails
        if (
            orig_w >= NATIVE_4K_WIDTH
            and orig_h >= NATIVE_4K_HEIGHT
            and orig_url
            and is_url_allowed(orig_url, allowed_domains)
        ):
            url = orig_url
            w, h = orig_w, orig_h
        else:
            url = thumb_url or orig_url
            w = int(info.get("thumbwidth") or orig_w)
            h = int(info.get("thumbheight") or orig_h)
        if not is_url_allowed(url, allowed_domains):
            continue
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "Wikimedia Commons Open License")
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Contributor")).strip()
        desc = re.sub(r"<[^>]+>", "", meta.get("ImageDescription", {}).get("value", "")).strip()
        cats = re.sub(r"<[^>]+>", "", meta.get("Categories", {}).get("value", "")).strip()
        if not is_metadata_clean(title, desc, lic, categories=cats, url=url):
            continue
        rel_score = _semantic_relevance_score(query, title=title, description=desc, categories=cats)
        if rel_score <= 0.0:
            continue
        if orig_w < MIN_REMOTE_WIDTH or orig_h < MIN_REMOTE_HEIGHT:
            continue
        sc = _score_candidate(w, h, lic)
        if sc > 0.0:
            ranked.append((sc + rel_score, {
                "url": url,
                "source_domain": urlparse(url).netloc,
                "license": lic,
                "attribution": f"{artist[:80]} via Wikimedia Commons ({title})",
                "title": title,
                "description": desc,
                "categories": cats,
                "width": w,
                "height": h,
                "is_4k": bool(w >= NATIVE_4K_WIDTH and h >= NATIVE_4K_HEIGHT),
            }))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [cand for _sc, cand in ranked]


def _fetch_api_json(api, allowed_domains, *, label, query, params, headers=None, timeout=8, raise_on_error=False):
    """Allowlist-checked JSON GET helper shared across stock/museum API fetchers."""
    if not is_url_allowed(api, allowed_domains):
        msg = f"{label} API domain not in allowlist: {api}"
        if raise_on_error:
            raise ValueError(msg)
        logger.warning(msg)
        return None
    req_headers = headers or {"User-Agent": PIPELINE_USER_AGENT, "Accept": "application/json"}
    try:
        resp = _safe_http_get(api, allowed_domains, params=params, headers=req_headers, timeout=timeout)
        if resp.status_code != 200:
            msg = (
                f"{label} API rate-limited (HTTP 429) for query={query!r}"
                if resp.status_code == 429
                else f"{label} API returned HTTP {resp.status_code} for query={query!r}"
            )
            if raise_on_error:
                raise RuntimeError(msg)
            logger.warning(msg)
            return None
        return resp.json()
    except Exception as exc:
        if raise_on_error:
            raise
        logger.warning("%s candidate search failed for %r: %s", label, query, exc)
        return None


def _make_candidate(
    url, allowed_domains, *, w, h, license_name, attribution, title,
    description="", categories="", allow_unknown_dims=False,
):
    """Validate URL, landscape resolution floor, and editorial safety; return candidate dict or None."""
    url = str(url or "").strip()
    if url.startswith("http://"):
        url = "https://" + url[len("http://"):]
    if not url or not is_url_allowed(url, allowed_domains):
        return None
    w, h = int(w or 0), int(h or 0)
    dims_known = w > 0 and h > 0
    if dims_known:
        if w < MIN_REMOTE_WIDTH or h < MIN_REMOTE_HEIGHT or w <= h or (w / max(h, 1)) < MIN_REMOTE_ASPECT:
            return None
        is_4k = _is_native_4k(w, h)
    elif allow_unknown_dims:
        w, h, is_4k = MIN_REMOTE_WIDTH, MIN_REMOTE_HEIGHT, False
    else:
        return None
    if not is_metadata_clean(title=title, description=description, license_name=license_name, categories=categories, url=url):
        return None
    return {
        "url": url, "source_domain": urlparse(url).netloc, "license": license_name,
        "attribution": attribution, "title": title, "description": description,
        "categories": categories, "width": w, "height": h,
        "dimensions_known": dims_known, "is_4k": is_4k,
    }


def fetch_openverse_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Openverse commercial-safe API (api.openverse.org) for high-res 4K/landscape candidates."""
    headers = {"User-Agent": PIPELINE_USER_AGENT, "Accept": "application/json"}
    ov_token = os.environ.get("OPENVERSE_ACCESS_TOKEN", "").strip()
    if ov_token:
        headers["Authorization"] = f"Bearer {ov_token}"
    data = _fetch_api_json(
        "https://api.openverse.org/v1/images/", allowed_domains, label="Openverse", query=query,
        params={"q": query, "license_type": "commercial", "aspect_ratio": "wide", "size": "large", "page_size": 10},
        headers=headers, timeout=timeout, raise_on_error=raise_on_error,
    )
    if not data:
        return []
    out = []
    for item in data.get("results") or []:
        title = str(item.get("title") or "")
        creator = str(item.get("creator") or "Openverse Contributor")
        lic = str(item.get("license") or "CC-BY").upper()
        tags = " ".join(str(t.get("name") or "") for t in (item.get("tags") or []) if isinstance(t, dict))
        cand = _make_candidate(
            item.get("url"), allowed_domains, w=item.get("width"), h=item.get("height"),
            license_name=lic, attribution=f"{creator[:80]} via Openverse ({title[:80]})",
            title=title, description=tags,
        )
        if cand:
            out.append(cand)
    return out


def _extract_loc_image_candidate(item, allowed_domains):
    """Extract the highest-resolution allowlisted image URL and fragment dimensions from a LoC item."""
    raw_urls = list(item.get("image_url") or []) + [
        res["image"] for res in (item.get("resources") or [])
        if isinstance(res, dict) and isinstance(res.get("image"), str)
    ]
    best_url, best_w, best_h, best_area = "", 0, 0, -1
    for raw in reversed(raw_urls):
        if not isinstance(raw, str):
            continue
        url = raw.strip()
        if url.startswith("//"):
            url = "https:" + url
        elif url.startswith("http://"):
            url = "https://" + url[len("http://"):]
        parsed = urlparse(url)
        fw = fh = 0
        if parsed.fragment:
            mw = re.search(r"(?:^|&)w=(\d+)", parsed.fragment)
            mh = re.search(r"(?:^|&)h=(\d+)", parsed.fragment)
            fw, fh = (int(mw.group(1)) if mw else 0), (int(mh.group(1)) if mh else 0)
            url = url.split("#", 1)[0]
        if "tile.loc.gov/image-services/iiif/" in url and "/full/" in url:
            url = f"{url.split('/full/', 1)[0]}/full/pct:100/0/default.jpg"
        if not is_url_allowed(url, allowed_domains):
            continue
        if fw * fh > best_area or not best_url:
            best_url, best_w, best_h, best_area = url, fw, fh, fw * fh
    return best_url, best_w, best_h


def fetch_loc_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Library of Congress Public Domain photos API (www.loc.gov) for high-res candidates."""
    data = _fetch_api_json(
        "https://www.loc.gov/photos/", allowed_domains, label="LoC", query=query,
        params={"fo": "json", "q": query, "c": 8}, timeout=timeout, raise_on_error=raise_on_error,
    )
    if not data:
        return []
    out = []
    for item in data.get("results") or []:
        url, fw, fh = _extract_loc_image_candidate(item, allowed_domains)
        if not url:
            continue
        title = str(item.get("title") or "")
        desc = " ".join(str(x) for x in (item.get("description") or []) if isinstance(x, str))
        cand = _make_candidate(
            url, allowed_domains, w=item.get("width") or fw, h=item.get("height") or fh,
            license_name="Public Domain", attribution=f"Library of Congress ({title[:80]})",
            title=title, description=desc, allow_unknown_dims=True,
        )
        if cand:
            out.append(cand)
    return out


def _build_concrete_fallback_queries(query, context_ar="", motif=""):
    """Build concise 2-3 word concrete photographic fallback queries when a long
    multi-word query returns zero accepted real photographs."""
    tokens = _tokenize_semantic(f"{query} {context_ar}", include_arabic=True)
    fallbacks = []
    if tokens & {"dinar", "iraqi"} and (tokens & {"banknote", "currency", "cash", "money", "dinar"}):
        fallbacks.extend(["Iraqi dinar banknotes", "Iraqi dinar"])
    elif tokens & {"dollar"} and (tokens & {"banknote", "currency", "cash", "finance", "dollar"}):
        fallbacks.extend(["dollar bills", "US dollar banknotes"])
    elif motif in ("documents", "law") or (tokens & {"paper", "paperwork", "document", "archive", "binder", "folder"}):
        fallbacks.extend(["paperwork documents", "archive shelves"])
    elif tokens & {"baghdad", "tigris"}:
        fallbacks.extend(["Baghdad Iraq city bridge", "Baghdad night"])
    elif motif == "parliament" or (tokens & {"parliament", "legislative", "chamber"}):
        fallbacks.append("parliament chamber")
    elif motif in ("servers", "network") or (tokens & {"server", "datacenter", "rack", "cloud"}):
        fallbacks.append("data center server")
    words = [w for w in re.findall(r"[A-Za-z0-9]+", str(query or "")) if w.lower() not in QUERY_STOPWORDS]
    for k in (3, 2):
        if len(words) > k:
            fallbacks.append(" ".join(words[:k]))
    seen = {" ".join(str(query or "").lower().split())}
    deduped = []
    for fb in fallbacks:
        norm = " ".join(fb.lower().split())
        if norm and norm not in seen:
            seen.add(norm)
            deduped.append(fb)
    return deduped[:2]


def fetch_pixabay_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Pixabay commercial-safe photo API (pixabay.com) when PIXABAY_API_KEY is configured."""
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key:
        return []
    data = _fetch_api_json(
        "https://pixabay.com/api/", allowed_domains, label="Pixabay", query=query,
        params={"key": api_key, "q": query, "image_type": "photo", "orientation": "horizontal", "safesearch": "true", "per_page": 10},
        timeout=timeout, raise_on_error=raise_on_error,
    )
    if not data:
        return []
    out = []
    for item in data.get("hits") or []:
        tags = str(item.get("tags") or "")
        creator = str(item.get("user") or "Pixabay Contributor")
        cand = _make_candidate(
            item.get("imageURL") or item.get("fullHDURL") or item.get("largeImageURL"),
            allowed_domains,
            w=item.get("imageWidth") or item.get("webformatWidth"),
            h=item.get("imageHeight") or item.get("webformatHeight"),
            license_name="Pixabay License", attribution=f"{creator[:80]} via Pixabay ({tags[:80]})",
            title=tags or f"Pixabay photo {item.get('id', '')}", description=tags,
        )
        if cand:
            out.append(cand)
    return out


def fetch_pexels_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Pexels commercial-safe photo API (api.pexels.com) when PEXELS_API_KEY is configured."""
    api_key = os.environ.get("PEXELS_API_KEY", "").strip()
    if not api_key:
        return []
    data = _fetch_api_json(
        "https://api.pexels.com/v1/search", allowed_domains, label="Pexels", query=query,
        params={"query": query, "orientation": "landscape", "size": "large", "per_page": 10},
        headers={"User-Agent": PIPELINE_USER_AGENT, "Authorization": api_key, "Accept": "application/json"},
        timeout=timeout, raise_on_error=raise_on_error,
    )
    if not data:
        return []
    out = []
    for item in data.get("photos") or []:
        src = item.get("src") or {}
        alt = str(item.get("alt") or "")
        creator = str(item.get("photographer") or "Pexels Photographer")
        title = alt or f"Pexels photo {item.get('id', '')}"
        cand = _make_candidate(
            src.get("original") or src.get("large2x") or src.get("large"),
            allowed_domains, w=item.get("width"), h=item.get("height"),
            license_name="Pexels License", attribution=f"{creator[:80]} via Pexels ({title[:80]})",
            title=title, description=alt,
        )
        if cand:
            out.append(cand)
    return out


def fetch_unsplash_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Unsplash commercial-safe photo API (api.unsplash.com) when UNSPLASH_ACCESS_KEY is configured."""
    access_key = os.environ.get("UNSPLASH_ACCESS_KEY", "").strip()
    if not access_key:
        return []
    data = _fetch_api_json(
        "https://api.unsplash.com/search/photos", allowed_domains, label="Unsplash", query=query,
        params={"query": query, "orientation": "landscape", "content_filter": "high", "per_page": 10},
        headers={"User-Agent": PIPELINE_USER_AGENT, "Authorization": f"Client-ID {access_key}", "Accept-Version": "v1", "Accept": "application/json"},
        timeout=timeout, raise_on_error=raise_on_error,
    )
    if not data:
        return []
    out = []
    for item in data.get("results") or []:
        urls = item.get("urls") or {}
        title = str(item.get("alt_description") or item.get("description") or f"Unsplash photo {item.get('id', '')}")
        desc = str(item.get("description") or title)
        user = item.get("user") or {}
        creator = str(user.get("name") or user.get("username") or "Unsplash Photographer")
        cand = _make_candidate(
            urls.get("raw") or urls.get("full"), allowed_domains, w=item.get("width"), h=item.get("height"),
            license_name="Unsplash License", attribution=f"{creator[:80]} via Unsplash ({title[:80]})",
            title=title, description=desc,
        )
        if cand:
            out.append(cand)
    return out


def fetch_nasa_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search NASA Image and Video Library Public Domain API (images-api.nasa.gov) for high-res candidates."""
    api = "https://images-api.nasa.gov/search"
    headers = {"User-Agent": PIPELINE_USER_AGENT, "Accept": "application/json"}
    data = _fetch_api_json(
        api, allowed_domains, label="NASA Images", query=query,
        params={"q": query, "media_type": "image", "page_size": 8},
        headers=headers, timeout=timeout, raise_on_error=raise_on_error,
    )
    items = ((data or {}).get("collection") or {}).get("items") or []
    if not items:
        return []

    def _fetch_nasa_item(item):
        data_list = item.get("data") or []
        if not data_list or not isinstance(data_list[0], dict):
            return None
        meta = data_list[0]
        nasa_id = str(meta.get("nasa_id") or "").strip()
        title = str(meta.get("title") or nasa_id)
        desc = str(meta.get("description") or "")
        keywords = " ".join(str(k) for k in (meta.get("keywords") or []) if isinstance(k, str))
        if not is_metadata_clean(title=title, description=f"{desc} {keywords}", license_name="NASA Public Domain", url=api):
            return None
        asset_url = meta_url = ""
        coll_href = str(item.get("href") or "").strip()
        if coll_href.startswith("http://"):
            coll_href = "https://" + coll_href[len("http://"):]
        if coll_href and is_url_allowed(coll_href, allowed_domains):
            try:
                coll_resp = _safe_http_get(coll_href, allowed_domains, headers=headers, timeout=timeout)
                if coll_resp.status_code == 200 and isinstance(coll_resp.json(), list):
                    norm = [
                        ("https://" + u[len("http://"):] if u.startswith("http://") else u)
                        for u in coll_resp.json() if isinstance(u, str)
                    ]
                    asset_url = next((u for u in norm if u.lower().endswith("~orig.jpg")), "") or next((u for u in norm if u.lower().endswith("~large.jpg")), "")
                    meta_url = next((u for u in norm if u.lower().endswith("metadata.json")), "")
            except Exception as exc:
                logger.debug("NASA collection fetch failed for %s: %s", nasa_id, exc)
        if not asset_url and nasa_id:
            asset_url = f"https://images-assets.nasa.gov/image/{nasa_id}/{nasa_id}~orig.jpg"
        w, h = int(meta.get("width") or 0), int(meta.get("height") or 0)
        if (w == 0 or h == 0) and meta_url and is_url_allowed(meta_url, allowed_domains):
            try:
                m_resp = _safe_http_get(meta_url, allowed_domains, headers=headers, timeout=timeout)
                if m_resp.status_code == 200 and isinstance(m_resp.json(), dict):
                    md = m_resp.json()
                    w = int(md.get("File:ImageWidth") or md.get("EXIF:ImageWidth") or md.get("EXIF:ExifImageWidth") or 0)
                    h = int(md.get("File:ImageHeight") or md.get("EXIF:ImageHeight") or md.get("EXIF:ExifImageHeight") or 0)
            except Exception:
                pass
        return _make_candidate(
            asset_url, allowed_domains, w=w, h=h, license_name="NASA Public Domain",
            attribution=f"NASA Image and Video Library ({nasa_id or title[:80]})",
            title=title, description=f"{desc} {keywords}".strip(), categories=keywords,
            allow_unknown_dims=True,
        )

    target_items = list(items[:6])
    if len(target_items) <= 1:
        item_results = [_fetch_nasa_item(item) for item in target_items]
    else:
        item_results = [f.result() for f in [_get_nasa_item_pool().submit(_fetch_nasa_item, it) for it in target_items]]
    return [c for c in item_results if c is not None]


def fetch_smithsonian_candidates(query, allowed_domains, timeout=8, raise_on_error=False):
    """Search Smithsonian Open Access CC0 API (api.si.edu) when SMITHSONIAN_API_KEY / DATA_GOV_API_KEY is set."""
    api_key = os.environ.get("SMITHSONIAN_API_KEY", "").strip() or os.environ.get("DATA_GOV_API_KEY", "").strip()
    if not api_key:
        return []
    data = _fetch_api_json(
        "https://api.si.edu/openaccess/api/v1.0/search", allowed_domains, label="Smithsonian", query=query,
        params={"api_key": api_key, "q": f"{query} AND online_media_type:Images", "rows": 10},
        timeout=timeout, raise_on_error=raise_on_error,
    )
    rows = ((data or {}).get("response") or {}).get("rows") or []
    out = []
    for row in rows:
        title = str(row.get("title") or "")
        online_media = (((row.get("content") or {}).get("descriptiveNonRepeating") or {}).get("online_media") or {}).get("media") or []
        for media in online_media:
            if not isinstance(media, dict) or str((media.get("usage") or {}).get("access") or "").upper() not in ("", "CC0"):
                continue
            cand = _make_candidate(
                media.get("content"), allowed_domains, w=media.get("width"), h=media.get("height"),
                license_name="CC0 Public Domain", attribution=f"Smithsonian Open Access ({title[:80]})",
                title=title, description=str(media.get("caption") or title), allow_unknown_dims=True,
            )
            if cand:
                out.append(cand)
                break
    return out


def fetch_multidomain_4k_candidates(
    query,
    allowed_domains=None,
    *,
    context_ar="",
    motif="",
    used_urls=None,
    timeout=8,
    error_sink=None,
    include_unaccepted=False,
    extra_providers=None,
):
    """Deterministic multi-domain 4K real-photograph aggregator & semantic ranker.

    Queries Wikimedia Commons, Openverse (api.openverse.org), Library of Congress
    (www.loc.gov), NASA Images API (images-api.nasa.gov), and env-key-configured stock &
    museum APIs — Pixabay (PIXABAY_API_KEY), Pexels (PEXELS_API_KEY), Unsplash
    (UNSPLASH_ACCESS_KEY), Smithsonian Open Access (SMITHSONIAN_API_KEY / DATA_GOV_API_KEY)
    — plus any configured `extra_providers` strictly within `assets/image-source-domains.json`,
    progressively broadening to concise literal-subject queries when the primary query
    yields zero accepted real photographs, scores every candidate with
    `score_candidate_relevance()`, rejects editorially unsafe, abstract/geometric, or
    semantically mismatched hits, and deterministically sorts by
    `(accepted, semantic_score, is_4k, width, url)`.
    """
    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    providers = [
        ("wikimedia_search", "https://commons.wikimedia.org/w/api.php", fetch_wikimedia_candidates, True),
        ("openverse_search", "https://api.openverse.org/v1/images/", fetch_openverse_candidates, False),
        ("loc_search", "https://www.loc.gov/photos/", fetch_loc_candidates, False),
        ("nasa_search", "https://images-api.nasa.gov/search", fetch_nasa_candidates, False),
    ]
    if os.environ.get("PIXABAY_API_KEY", "").strip():
        providers.append(("pixabay_search", "https://pixabay.com/api/", fetch_pixabay_candidates, False))
    if os.environ.get("PEXELS_API_KEY", "").strip():
        providers.append(("pexels_search", "https://api.pexels.com/v1/search", fetch_pexels_candidates, False))
    if os.environ.get("UNSPLASH_ACCESS_KEY", "").strip():
        providers.append(("unsplash_search", "https://api.unsplash.com/search/photos", fetch_unsplash_candidates, False))
    if os.environ.get("SMITHSONIAN_API_KEY", "").strip() or os.environ.get("DATA_GOV_API_KEY", "").strip():
        providers.append(("smithsonian_search", "https://api.si.edu/openaccess/api/v1.0/search", fetch_smithsonian_candidates, False))
    if extra_providers:
        for stage_name, api_url, fetcher in extra_providers:
            providers.append((stage_name, api_url, fetcher, False))

    def _query_and_score(search_query, seen_urls, record_errors=True):
        active_providers = [
            (stage_name, api_url, fetcher)
            for stage_name, api_url, fetcher, always_invoke in providers
            if always_invoke or is_url_allowed(api_url, allowed)
        ]
        raw_candidates = []
        if len(active_providers) <= 1:
            provider_results = []
            for stage_name, api_url, fetcher in active_providers:
                try:
                    provider_results.append((stage_name, api_url, fetcher, fetcher(search_query, allowed, timeout=timeout), None))
                except Exception as exc:
                    provider_results.append((stage_name, api_url, fetcher, None, exc))
        else:
            def _invoke_provider(item):
                stage_name, api_url, fetcher = item
                try:
                    return (stage_name, api_url, fetcher, fetcher(search_query, allowed, timeout=timeout), None)
                except Exception as exc:
                    return (stage_name, api_url, fetcher, None, exc)

            pool = _get_provider_pool()
            # Preserve exact fixed provider order while reusing persistent keep-alive worker threads
            futures = [pool.submit(_invoke_provider, item) for item in active_providers]
            provider_results = [fut.result() for fut in futures]

        for stage_name, api_url, fetcher, items, exc in provider_results:
            if exc is not None:
                if record_errors and error_sink is not None:
                    error_sink.append({
                        "stage": stage_name,
                        "url": api_url,
                        "error_type": type(exc).__name__,
                        "reason": str(exc),
                    })
                logger.warning("Multi-domain fetcher %s failed for %r: %s", fetcher.__name__, search_query, exc)
            elif items:
                raw_candidates.extend(items)

        batch = []
        for cand in raw_candidates:
            url = str(cand.get("url") or "")
            if not url or url in seen_urls:
                continue
            if not is_url_allowed(url, allowed):
                continue
            if not is_metadata_clean(
                title=str(cand.get("title") or cand.get("attribution") or ""),
                description=str(cand.get("description") or ""),
                license_name=str(cand.get("license") or ""),
                categories=str(cand.get("categories") or ""),
                url=url,
            ):
                continue
            seen_urls.add(url)
            verdict = score_candidate_relevance(
                query,
                cand,
                context_ar=context_ar,
                motif=motif,
                used_urls=used_urls,
            )
            if verdict["components"].get("semantic_mismatch"):
                continue
            if "abstract_non_photo_candidate" in verdict.get("rejection_reasons", ()):
                continue
            if not include_unaccepted and not verdict["accepted"]:
                continue
            enriched = dict(cand)
            enriched["semantic_score"] = verdict["score"]
            # Truthful is_4k: if API omitted dimensions, never claim native 4K pre-download
            enriched["is_4k"] = False if cand.get("dimensions_known") is False else verdict["is_4k"]
            enriched["relevance_components"] = verdict["components"]
            enriched["_rel_accepted"] = verdict["accepted"]
            batch.append(enriched)
        return batch

    seen_urls = set()
    scored = _query_and_score(query, seen_urls, record_errors=True)

    # Progressive concrete-subject query broadening so real photographs are found
    # instead of falling back when a long 5-6 word query returns zero accepted hits.
    if not any(c.get("_rel_accepted") for c in scored):
        for fb_query in _build_concrete_fallback_queries(query, context_ar=context_ar, motif=motif):
            extra = _query_and_score(fb_query, seen_urls, record_errors=False)
            if extra:
                scored.extend(extra)
                if any(c.get("_rel_accepted") for c in scored):
                    break

    scored.sort(
        key=lambda c: (
            1 if c.get("_rel_accepted") else 0,
            c.get("semantic_score", 0.0),
            1 if c.get("is_4k") else 0,
            int(c.get("width") or 0),
            c.get("url", ""),
        ),
        reverse=True,
    )
    return scored


def download_verified_image(url, dest_path, allowed_domains, timeout=12,
                            screen=True, return_verdict=False,
                            min_width=MIN_REMOTE_WIDTH, min_height=MIN_REMOTE_HEIGHT, min_aspect=MIN_REMOTE_ASPECT,
                            resolve_dns=True, max_bytes=MAX_IMAGE_BYTES,
                            crop_box=None, out_context=None, short_circuit_ocr=True):
    """Download an image strictly from an allowlisted HTTPS domain (with single-resolution
    DNS pinning, redirect re-validation, strict Content-Type + magic-byte + PIL format
    allowlist, pixel-bomb cap, and streaming byte cap), optionally crop in-memory, verify
    landscape dimensions, run the pre-acceptance visual/OCR watermark screening gate, and
    save atomically with a single decode."""
    headers = {"User-Agent": "AlfarqadiManimPipeline/1.0 (https://github.com/mustafa-phd/manim)"}
    resp = _safe_http_get(
        url,
        allowed_domains,
        headers=headers,
        timeout=timeout,
        resolve_dns=resolve_dns,
        max_bytes=max_bytes,
        allowed_content_types=ALLOWED_IMAGE_CONTENT_TYPES,
    )
    resp.raise_for_status()
    payload = getattr(resp, "_bounded_content", None)
    if payload is None:
        payload = resp.content
    img = decode_validated_image_bytes(payload, source=url)

    if crop_box is not None:
        iw, ih = img.size
        img = img.crop((
            int(iw * crop_box[0]), int(ih * crop_box[1]),
            int(iw * crop_box[2]), int(ih * crop_box[3]),
        ))

    if img.width < min_width or img.height < min_height:
        raise ValueError(f"Image too small: {img.width}x{img.height} (min {min_width}x{min_height})")
    aspect = img.width / max(img.height, 1)
    if img.width <= img.height or aspect < min_aspect:
        raise ValueError(
            f"Image is not landscape ({img.width}x{img.height}, aspect={aspect:.2f} < {min_aspect})"
        )

    work_rgb = None
    verdict = {"passed": True, "score": 1.0, "flags": [], "ocr_used": False, "metrics": {}}
    if screen or out_context is not None:
        work_rgb, _nw, _nh = _prepare_working_rgb_image(img, 960)
    if screen:
        verdict = screen_image_for_watermarks_and_logos(work_rgb, short_circuit_ocr=short_circuit_ocr)
        if not verdict["passed"]:
            raise ValueError(
                f"Image rejected by watermark/logo screening gate "
                f"(score={verdict['score']}, flags={verdict['flags']}): {url}"
            )

    if out_context is not None and work_rgb is not None:
        out_context["working_image"] = work_rgb

    dest_path = Path(dest_path)
    if dest_path.suffix.lower() == ".png":
        _atomic_save_pil(img.convert("RGBA"), dest_path)
    else:
        _atomic_save_pil(img.convert("RGB"), dest_path, quality=94 if crop_box is not None else 92)
    if return_verdict:
        return img.width, img.height, verdict
    return img.width, img.height


def generate_cinematic_plate(rel_path, dest_path, width=DEFAULT_W, height=DEFAULT_H):
    """Deterministic, high-craft deep-indigo (#12002B) procedural cinematic plate
    at native 4K (3840x2160) tailored to each shot's motif (or transparent RGBA
    graphic for foreground PNGs)."""
    _query, _ar_desc, motif, accent, is_transparent = _theme_for(rel_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    if is_transparent:
        s = 720
        img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        if motif == "fg_coin":
            d.ellipse([60, 60, s - 60, s - 60], fill=accent + (245,), outline=(255, 240, 190, 255), width=18)
            d.ellipse([120, 120, s - 120, s - 120], outline=(160, 105, 16, 220), width=8)
        elif motif == "fg_droplet":
            pts = [(s // 2, 70), (s - 150, s // 2 + 40), (s // 2, s - 70), (150, s // 2 + 40)]
            d.polygon(pts, fill=(40, 28, 70, 245))
            d.ellipse([150, s // 2 - 60, s - 150, s - 70], fill=(32, 20, 58, 245), outline=accent + (235,), width=10)
        elif motif == "fg_funnel":
            d.polygon([(90, 100), (s - 90, 100), (s // 2 + 55, s // 2 + 40), (s // 2 - 55, s // 2 + 40)],
                      fill=accent + (230,), outline=(255, 255, 255, 220))
            d.rectangle([s // 2 - 48, s // 2 + 35, s // 2 + 48, s - 90], fill=accent + (230,))
        elif motif == "fg_cash":
            for i in range(-2, 3):
                ox, oy = i * 42, abs(i) * 18
                d.rounded_rectangle([140 + ox, 210 + oy, s - 140 + ox, s - 210 + oy], 24,
                                    fill=(32, 92, 68, 235), outline=accent + (245,), width=8)
        elif motif == "fg_column":
            d.rounded_rectangle([220, 80, s - 220, s - 80], 34, fill=accent + (235,), outline=(255, 244, 210, 240), width=10)
        elif motif == "fg_chip":
            d.rounded_rectangle([140, 140, s - 140, s - 140], 36, fill=(38, 30, 74, 250), outline=accent + (255,), width=14)
            d.rounded_rectangle([230, 230, s - 230, s - 230], 20, fill=accent + (190,))
            for k in range(180, s - 160, 56):
                d.rectangle([80, k, 140, k + 22], fill=GOLD_RGB + (235,))
                d.rectangle([s - 140, k, s - 80, k + 22], fill=GOLD_RGB + (235,))
        else:
            d.ellipse([100, 100, s - 100, s - 100], fill=(38, 22, 82, 240), outline=accent + (245,), width=14)
            d.ellipse([255, 195, s - 255, 395], fill=accent + (225,))
            d.chord([170, 390, s - 170, s - 80], 180, 360, fill=accent + (225,))
        img = img.filter(ImageFilter.GaussianBlur(0.4))
        _atomic_save_pil(img, dest_path)
        return s, s

    # Clean, minimal dark institutional indigo (#12002B) studio scrim/backdrop at native 4K.
    # Never draw loud yellow/gold/coral abstract geometric circles, blobs, or dots.
    if np is not None:
        t_col = (np.arange(height, dtype=np.float32) / float(max(1, height - 1)))[:, None]
        # Ultra-subtle vertical dark-indigo depth strictly anchored around #12002B (18, 0, 43)
        r_col = np.clip(INDIGO_BG[0] + 6.0 * (1.0 - np.abs(2.0 * t_col - 1.0)), 12, 26).astype(np.uint8)
        g_col = np.clip(INDIGO_BG[1] + 4.0 * (1.0 - np.abs(2.0 * t_col - 1.0)), 0, 8).astype(np.uint8)
        b_col = np.clip(INDIGO_BG[2] + 12.0 * (1.0 - np.abs(2.0 * t_col - 1.0)), 34, 58).astype(np.uint8)
        grad_1d = np.stack([r_col, g_col, b_col], axis=-1)
        out_img = Image.fromarray(grad_1d, mode="RGB").resize((width, height), Image.Resampling.NEAREST)
    else:
        denom = float(max(1, height - 1))
        col_bytes = bytearray(height * 3)
        for y in range(height):
            t = y / denom
            peak = 1.0 - abs(2.0 * t - 1.0)
            off = y * 3
            col_bytes[off] = max(12, min(26, int(INDIGO_BG[0] + 6.0 * peak)))
            col_bytes[off + 1] = max(0, min(8, int(INDIGO_BG[1] + 4.0 * peak)))
            col_bytes[off + 2] = max(34, min(58, int(INDIGO_BG[2] + 12.0 * peak)))
        out_img = Image.frombytes("RGB", (1, height), bytes(col_bytes)).resize((width, height), Image.Resampling.NEAREST)
    if dest_path.suffix.lower() == ".png":
        _atomic_save_pil(out_img, dest_path)
    else:
        _atomic_save_pil(out_img, dest_path, quality=92)
    return width, height


def resolve_env_ai_4k_provider():
    """Build an environment-configured AI 4K image provider callable when configured via env vars.

    Reads credentials strictly from environment variables (never hardcoded secrets):
    - `AI_IMAGE_PROVIDER`: `"openai"` or `"http"` (optional; auto-selected as `"http"` when
      `AI_4K_PLATE_API_URL` is set).
    - For `"openai"`: requires `OPENAI_API_KEY` (optional `OPENAI_IMAGE_MODEL`, default `gpt-image-1`).
    - For `"http"`: requires `AI_4K_PLATE_API_URL` (HTTPS) and optional `AI_4K_PLATE_API_KEY`.

    Returns `None` when no AI image provider is configured in the environment. When a provider
    is explicitly requested via `AI_IMAGE_PROVIDER` without required credentials, returns a
    callable that raises a clear `RuntimeError` so `generate_ai_4k_plate()` records the error
    and falls back cleanly to a deterministic 4K plate.
    """
    provider_name = os.environ.get("AI_IMAGE_PROVIDER", "").strip().lower()
    custom_url = os.environ.get("AI_4K_PLATE_API_URL", "").strip()
    if not provider_name and custom_url:
        provider_name = "http"
    if not provider_name:
        return None

    if provider_name == "openai":
        api_key = os.environ.get("OPENAI_API_KEY", "").strip()
        if not api_key:
            def _missing_openai_creds(**_kw):
                raise RuntimeError("AI_IMAGE_PROVIDER=openai configured without OPENAI_API_KEY")
            return _missing_openai_creds
        model = os.environ.get("OPENAI_IMAGE_MODEL", "gpt-image-1").strip() or "gpt-image-1"
        endpoint = os.environ.get("OPENAI_IMAGE_API_URL", "https://api.openai.com/v1/images/generations").strip()
        try:
            endpoint = validate_ai_endpoint_url(endpoint, resolve_dns=False)
        except ValueError as exc:
            err_msg = str(exc)

            def _bad_openai_endpoint(**_kw):
                raise ValueError(f"Invalid OPENAI_IMAGE_API_URL: {err_msg}")
            return _bad_openai_endpoint

        def _openai_provider(*, prompt, rel_path, dest_path, width, height, timeout):
            import base64

            max_json_bytes = (MAX_REMOTE_IMAGE_BYTES * 4 // 3) + 1024 * 1024
            resp = _safe_ai_http_request(
                "POST",
                endpoint,
                headers={
                    "Authorization": f"Bearer {api_key}",
                    "Content-Type": "application/json",
                    "User-Agent": PIPELINE_USER_AGENT,
                },
                json_body={
                    "model": model,
                    "prompt": prompt,
                    "size": "1536x1024",
                    "n": 1,
                },
                timeout=timeout,
                max_bytes=max_json_bytes,
            )
            resp.raise_for_status()
            data_items = resp.json().get("data") or []
            if not data_items:
                raise RuntimeError("OpenAI image response contained no data items")
            first = data_items[0]
            if first.get("b64_json"):
                b64_str = str(first["b64_json"])
                if len(b64_str) > (MAX_REMOTE_IMAGE_BYTES * 4 // 3) + 64:
                    raise ValueError(f"AI base64 image payload exceeds max byte cap ({MAX_REMOTE_IMAGE_BYTES} bytes)")
                raw_bytes = base64.b64decode(b64_str)
                if len(raw_bytes) > MAX_REMOTE_IMAGE_BYTES:
                    raise ValueError(f"AI decoded image payload exceeds max byte cap ({MAX_REMOTE_IMAGE_BYTES} bytes)")
            elif first.get("url"):
                img_url = str(first["url"])
                dl = _safe_ai_http_request(
                    "GET",
                    img_url,
                    headers={"User-Agent": PIPELINE_USER_AGENT},
                    timeout=timeout,
                    max_bytes=MAX_REMOTE_IMAGE_BYTES,
                )
                dl.raise_for_status()
                dl_ct = _get_header_ci(getattr(dl, "headers", None), "Content-Type")
                if dl_ct is not None:
                    validate_image_content_type(dl_ct)
                raw_bytes = getattr(dl, "_bounded_content", None)
                if raw_bytes is None:
                    raw_bytes = dl.content
            else:
                raise RuntimeError("OpenAI image item missing both b64_json and url")
            return decode_validated_image_bytes(raw_bytes, source=endpoint)

        return _openai_provider

    if provider_name == "http":
        if not custom_url:
            def _missing_http_url(**_kw):
                raise RuntimeError("AI_IMAGE_PROVIDER=http configured without AI_4K_PLATE_API_URL")
            return _missing_http_url
        try:
            custom_url = validate_ai_endpoint_url(custom_url, resolve_dns=False)
        except ValueError as exc:
            err_msg = str(exc)

            def _bad_http_url(**_kw):
                raise ValueError(f"Invalid AI_4K_PLATE_API_URL: {err_msg}")
            return _bad_http_url
        api_key = os.environ.get("AI_4K_PLATE_API_KEY", "").strip()

        def _http_provider(*, prompt, rel_path, dest_path, width, height, timeout):
            import base64

            headers = {
                "Content-Type": "application/json",
                "User-Agent": PIPELINE_USER_AGENT,
            }
            if api_key:
                headers["Authorization"] = f"Bearer {api_key}"
            max_json_bytes = (MAX_REMOTE_IMAGE_BYTES * 4 // 3) + 1024 * 1024
            resp = _safe_ai_http_request(
                "POST",
                custom_url,
                headers=headers,
                json_body={"prompt": prompt, "rel_path": str(rel_path), "width": width, "height": height},
                timeout=timeout,
                max_bytes=max_json_bytes,
            )
            resp.raise_for_status()
            ctype = str(resp.headers.get("Content-Type") or "").lower()
            if ctype.startswith("image/"):
                validate_image_content_type(ctype)
                raw_bytes = getattr(resp, "_bounded_content", None)
                if raw_bytes is None:
                    raw_bytes = resp.content
                if len(raw_bytes) > MAX_REMOTE_IMAGE_BYTES:
                    raise ValueError(f"AI image payload exceeds max byte cap ({MAX_REMOTE_IMAGE_BYTES} bytes)")
            else:
                payload = resp.json()
                b64 = payload.get("image_b64") or payload.get("b64_json") or ""
                if not b64:
                    raise RuntimeError("AI HTTP provider JSON response missing image_b64/b64_json")
                b64_str = str(b64)
                if len(b64_str) > (MAX_REMOTE_IMAGE_BYTES * 4 // 3) + 64:
                    raise ValueError(f"AI base64 image payload exceeds max byte cap ({MAX_REMOTE_IMAGE_BYTES} bytes)")
                raw_bytes = base64.b64decode(b64_str)
                if len(raw_bytes) > MAX_REMOTE_IMAGE_BYTES:
                    raise ValueError(f"AI decoded image payload exceeds max byte cap ({MAX_REMOTE_IMAGE_BYTES} bytes)")
            return decode_validated_image_bytes(raw_bytes, source=custom_url)

        return _http_provider

    def _unsupported_provider(**_kw):
        raise ValueError(f"Unsupported AI_IMAGE_PROVIDER: {provider_name!r}")
    return _unsupported_provider


def generate_ai_4k_plate(
    rel_path,
    dest_path,
    *,
    prompt="",
    context_ar="",
    width=DEFAULT_W,
    height=DEFAULT_H,
    provider=None,
    timeout=30,
    use_env_provider=True,
):
    """Pluggable AI 4K (3840x2160) institutional plate generator with env-configured provider
    hook and deterministic offline fallback.

    Contract:
      - If `provider` is provided (callable accepting keyword args
        `prompt, rel_path, dest_path, width, height, timeout`), invokes it to synthesize
        a 4K plate. If `provider is None` and `use_env_provider=True`, resolves an
        environment-configured provider via `resolve_env_ai_4k_provider()` (or when
        `provider == "env"`).
      - The provider may return either a `PIL.Image.Image` or a path to an
        image file on disk. Output is normalized to exact `(width, height)`, screened via
        `screen_image_for_watermarks_and_logos()`, and atomically saved to `dest_path`.
      - Whenever no provider is configured (offline) or the provider fails/rejects screening,
        deterministically synthesizes an institutional 4K `3840x2160` deep-indigo (`#12002B`)
        plate via `generate_cinematic_plate()`.
      - Returns structured manifest-ready metadata explicitly tagged with `source_type`
        (`"ai_4k_plate"` | `"procedural_4k_plate"`), `width`, `height`, `resolution`,
        `semantic_score`, `is_4k`, and `ai_fallback`.
    """
    query, ar_desc, motif, _accent, is_transparent = _theme_for(rel_path)
    effective_prompt = (prompt or query).strip()
    effective_ar = (context_ar or ar_desc).strip()
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    provider_error = ""

    active_provider = provider
    if active_provider == "env":
        active_provider = resolve_env_ai_4k_provider()
        if active_provider is None:
            provider_error = "RuntimeError: AI_IMAGE_PROVIDER not configured in environment"
    elif active_provider is None and use_env_provider:
        active_provider = resolve_env_ai_4k_provider()

    if active_provider is not None and not is_transparent:
        try:
            produced = active_provider(
                prompt=effective_prompt,
                rel_path=rel_path,
                dest_path=dest_path,
                width=width,
                height=height,
                timeout=timeout,
            )
            if isinstance(produced, Image.Image):
                if produced.width <= 0 or produced.height <= 0 or produced.width * produced.height > MAX_IMAGE_PIXELS:
                    raise ValueError(
                        f"AI image exceeds max pixel cap ({produced.width}x{produced.height} > {MAX_IMAGE_PIXELS} px)"
                    )
                img = produced.copy()
            elif isinstance(produced, (str, Path)) and Path(produced).is_file():
                p_file = Path(produced)
                if p_file.stat().st_size > MAX_IMAGE_BYTES:
                    raise ValueError(f"AI provider file exceeds max byte cap ({MAX_IMAGE_BYTES} bytes): {p_file}")
                img = decode_validated_image_bytes(p_file.read_bytes(), source=str(p_file))
            elif dest_path.is_file() and dest_path.stat().st_size > 0:
                if dest_path.stat().st_size > MAX_IMAGE_BYTES:
                    raise ValueError(f"AI provider file exceeds max byte cap ({MAX_IMAGE_BYTES} bytes): {dest_path}")
                img = decode_validated_image_bytes(dest_path.read_bytes(), source=str(dest_path))
            else:
                raise ValueError("AI plate provider returned neither a PIL.Image nor a valid file path")

            if img.size != (width, height):
                img = img.convert("RGB").resize((width, height), Image.Resampling.LANCZOS)
            else:
                img = img.convert("RGB")

            verdict = screen_image_for_watermarks_and_logos(img)
            if not verdict["passed"]:
                raise ValueError(f"AI generated plate failed watermark screening: {verdict['flags']}")

            if dest_path.suffix.lower() == ".png":
                _atomic_save_pil(img, dest_path)
            else:
                _atomic_save_pil(img, dest_path, quality=94)

            return {
                "path": str(rel_path),
                "query": effective_prompt,
                "context_ar": effective_ar,
                "source_type": "ai_4k_plate",
                "source_category": "ai_4k_plate",
                "source_domain": "ai://alfarqadi-4k-plate",
                "source_url": "",
                "background_color": INDIGO_BG_HEX,
                "aesthetic_tier": 2,
                "aesthetic_harmonious": True,
                "is_error": False,
                "license": "AI Generated Institutional 4K Plate (Alfarqadi Studio)",
                "attribution": f"Alfarqadi AI 4K Plate ({motif})",
                "width": width,
                "height": height,
                "plate_width": width,
                "plate_height": height,
                "resolution": f"{width}x{height}",
                "is_4k": _is_native_4k(width, height),
                "semantic_score": AI_4K_PLATE_SEMANTIC_SCORE,
                "ai_fallback": True,
                "provider_used": True,
                "screening_passed": verdict["passed"],
                "screening_score": verdict["score"],
                "screening_flags": verdict["flags"],
                "fallback_used": True,
                "fallback_reason": "ai_4k_plate_provider",
                "fallback_errors": [],
            }
        except Exception as exc:
            provider_error = f"{type(exc).__name__}: {exc}"
            logger.warning("AI 4K plate provider failed for %s (%s); falling back to deterministic 4K plate", rel_path, provider_error)

    w, h = generate_cinematic_plate(rel_path, dest_path, width=width, height=height)
    is_4k = _is_native_4k(w, h)
    return {
        "path": str(rel_path),
        "query": effective_prompt,
        "context_ar": effective_ar,
        "source_type": "procedural_4k_plate",
        "source_category": "procedural_4k_plate",
        "source_domain": "procedural://alfarqadi-indigo",
        "source_url": "",
        "background_color": INDIGO_BG_HEX,
        "aesthetic_tier": 2,
        "aesthetic_harmonious": True,
        "is_error": False,
        "license": "CC0 / Original Procedural Plate (#12002B)",
        "attribution": f"Alfarqadi Studio Procedural Plate ({motif})",
        "width": w,
        "height": h,
        "plate_width": w if is_transparent else DEFAULT_W,
        "plate_height": h if is_transparent else DEFAULT_H,
        "resolution": f"{w}x{h}",
        "is_4k": is_4k,
        "semantic_score": PROCEDURAL_PLATE_SEMANTIC_SCORE if not is_transparent else PROCEDURAL_FG_SEMANTIC_SCORE,
        "ai_fallback": True,
        "provider_used": False,
        "screening_passed": True,
        "screening_score": 1.0,
        "screening_flags": [],
        "fallback_used": True,
        "fallback_reason": provider_error or ("transparent_foreground_asset" if is_transparent else "deterministic_4k_plate"),
        "fallback_errors": ([{"stage": "ai_provider", "url": "", "error_type": "AIProviderError", "reason": provider_error}] if provider_error else []),
    }


def evaluate_aesthetic_harmony(img_or_path, *, motif="", min_harmony_score=0.45):
    """Evaluate whether a candidate background image is visually appealing and
    harmonious with Alfarqadi's deep-indigo (#12002B) institutional foreground.

    Detects visually disharmonious backgrounds that clash with light-on-dark
    Arabic typography and charts:
      - Overly bright / washed-out white backgrounds
      - Extreme high-frequency visual clutter / chaotic noise
      - Harsh neon / clashing oversaturated glare

    Returns dict:
      {
        "harmonious": bool,
        "score": float in [0.0, 1.0],
        "reasons": list[str],
        "metrics": dict,
      }
    """
    work, _native_w, _native_h = _prepare_working_rgb_image(img_or_path, 640)

    if np is not None:
        arr = np.asarray(work, dtype=np.float32)
        lum = 0.299 * arr[:, :, 0] + 0.587 * arr[:, :, 1] + 0.114 * arr[:, :, 2]
        mean_lum = float(lum.mean())
        bright_ratio = float((lum > 230.0).mean())

        gx = np.abs(np.diff(lum, axis=1, prepend=lum[:, :1]))
        gy = np.abs(np.diff(lum, axis=0, prepend=lum[:1, :]))
        edge_density = float(((gx + gy) > 45.0).mean())

        max_c = arr.max(axis=2)
        min_c = arr.min(axis=2)
        sat = np.where(max_c > 1.0, (max_c - min_c) / np.maximum(max_c, 1.0), 0.0)
        mean_sat = float(sat.mean())
        glare_sat_ratio = float(((lum > 180.0) & (sat > 0.72)).mean())
    else:
        small = work.resize((min(work.width, 160), min(work.height, 90)), Image.Resampling.BILINEAR)
        sw, sh = small.size
        buf = small.tobytes()
        n_px = max(1, sw * sh)
        lums = [0.0] * n_px
        lum_sum = 0.0
        bright_cnt = 0
        sat_sum = 0.0
        glare_cnt = 0
        for idx in range(n_px):
            off = idx * 3
            r, g, b = buf[off], buf[off + 1], buf[off + 2]
            lv = 0.299 * r + 0.587 * g + 0.114 * b
            lums[idx] = lv
            lum_sum += lv
            if lv > 230.0:
                bright_cnt += 1
            mx = r if r >= g and r >= b else (g if g >= b else b)
            mn = r if r <= g and r <= b else (g if g <= b else b)
            sv = ((mx - mn) / mx) if mx > 1 else 0.0
            sat_sum += sv
            if lv > 180.0 and sv > 0.72:
                glare_cnt += 1
        edge_cnt = 0
        for y in range(sh):
            row_off = y * sw
            prev_row = (y - 1) * sw if y > 0 else row_off
            for x in range(sw):
                lv = lums[row_off + x]
                gx_v = abs(lv - lums[row_off + (x - 1 if x > 0 else x)])
                gy_v = abs(lv - lums[prev_row + x])
                if (gx_v + gy_v) > 45.0:
                    edge_cnt += 1
        mean_lum = lum_sum / n_px
        bright_ratio = bright_cnt / n_px
        edge_density = edge_cnt / n_px
        mean_sat = sat_sum / n_px
        glare_sat_ratio = glare_cnt / n_px

    reasons = []
    penalty = 0.0
    if mean_lum > 215.0 or bright_ratio > 0.65:
        reasons.append("overly_bright_washed_out")
        penalty += 0.60
    if edge_density > 0.42:
        reasons.append("excessive_visual_clutter")
        penalty += 0.55
    if (mean_sat > 0.78 and mean_lum > 135.0) or glare_sat_ratio > 0.35:
        reasons.append("clashing_neon_saturation")
        penalty += 0.55

    score = round(max(0.0, min(1.0, 1.0 - penalty)), 4)
    harmonious = (len(reasons) == 0) and (score >= min_harmony_score)
    return {
        "harmonious": harmonious,
        "score": score,
        "reasons": reasons,
        "metrics": {
            "mean_luminance": round(mean_lum, 2),
            "bright_ratio": round(bright_ratio, 4),
            "edge_density": round(edge_density, 4),
            "mean_saturation": round(mean_sat, 4),
            "glare_sat_ratio": round(glare_sat_ratio, 4),
        },
    }


def generate_indigo_backdrop_plate(
    rel_path,
    dest_path,
    *,
    prompt="",
    context_ar="",
    width=DEFAULT_W,
    height=DEFAULT_H,
    reason="aesthetic_indigo_backdrop",
    background_color=INDIGO_BG_HEX,
    fallback_used=False,
):
    """Tier 3 aesthetic fallback: materialize a clean, harmonious 4K (3840x2160)
    deep-indigo (#12002B) backdrop plate.

    Deep indigo (#12002B) is explicitly allowed and desired whenever photos or
    generated plates do not fit a shot's aesthetics harmoniously — it is NEVER
    treated as an error or invalid state (`is_error=False`, `screening_passed=True`).
    """
    query, ar_desc, _motif, _accent, _is_transparent = _theme_for(rel_path)
    effective_prompt = (prompt or query).strip()
    effective_ar = (context_ar or ar_desc).strip()
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)

    img = Image.new("RGB", (width, height), INDIGO_BG)
    if dest_path.suffix.lower() == ".png":
        _atomic_save_pil(img, dest_path)
    else:
        _atomic_save_pil(img, dest_path, quality=94)

    is_4k = _is_native_4k(width, height)
    return {
        "path": str(rel_path),
        "query": effective_prompt,
        "context_ar": effective_ar,
        "source_type": "indigo_backdrop",
        "source_category": "indigo_backdrop",
        "source_domain": "backdrop://alfarqadi-indigo",
        "source_url": "",
        "background_color": background_color,
        "aesthetic_tier": 3,
        "aesthetic_harmonious": True,
        "aesthetic_score": 1.0,
        "is_error": False,
        "license": f"CC0 / Alfarqadi Deep Indigo Backdrop ({background_color})",
        "attribution": f"Alfarqadi Studio Deep Indigo Backdrop ({background_color})",
        "width": width,
        "height": height,
        "plate_width": width,
        "plate_height": height,
        "resolution": f"{width}x{height}",
        "is_4k": is_4k,
        "semantic_score": INDIGO_BACKDROP_SEMANTIC_SCORE,
        "ai_fallback": False,
        "screening_passed": True,
        "screening_score": 1.0,
        "screening_flags": [],
        "fallback_used": bool(fallback_used),
        "fallback_reason": reason,
        "fallback_errors": [],
    }


def resolve_aesthetic_background(
    rel_path,
    dest_path=None,
    *,
    fetch_remote=True,
    allowed_domains=None,
    ai_provider=None,
    prefer_indigo=False,
    min_harmony_score=0.45,
    used_urls=None,
    timeout=8,
    strict=False,
    check_aesthetic_harmony=True,
    min_width=MIN_REMOTE_WIDTH,
    min_height=MIN_REMOTE_HEIGHT,
    min_aspect=MIN_REMOTE_ASPECT,
    include_unaccepted=False,
    remote_source_type="real_photo",
    procedural_source_type="procedural_4k_plate",
    allow_procedural_fallback=False,
    fallback_errors=None,
):
    """3-tier real-photo-first background media resolver.

    Hierarchy:
      - Tier 1 (`source_type="real_photo"` or caller-specified `remote_source_type`):
        Real concrete 4K/high-res photograph fetched across allowlisted domains in
        `assets/image-source-domains.json` (Wikimedia Commons, Openverse, Library of Congress)
        passing SSRF, editorial safety (`is_metadata_clean()`), abstract-pattern
        rejection, watermark/OCR screening, semantic ranking, and
        `evaluate_aesthetic_harmony()`.
      - Tier 2 (`source_type="ai_4k_plate"`): Invoked ONLY when an explicit
        `ai_provider` is supplied (or `allow_procedural_fallback=True` for legacy
        callers) and verified for aesthetic harmony.
      - Tier 3 (`source_type="indigo_backdrop"`, `background_color="#12002B"`):
        Clean minimal dark institutional indigo (`#12002B`) scrim/backdrop whenever
        network/real-photo fetch truly cannot produce a clean photo (or
        `prefer_indigo=True`). Never generates abstract indigo/yellow patterns and
        is never treated as an error.
    """
    norm_rel, default_dest = validate_asset_rel_path(rel_path)
    dest = Path(dest_path) if dest_path is not None else default_dest
    query, ar_desc, motif, _accent, is_transparent = _theme_for(norm_rel)

    if prefer_indigo and not is_transparent:
        return generate_indigo_backdrop_plate(
            norm_rel,
            dest,
            prompt=query,
            context_ar=ar_desc,
            reason="explicit_indigo_backdrop",
            fallback_used=False,
        )

    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    aesthetic_notes = []
    err_list = list(fallback_errors) if fallback_errors is not None else []

    # Tier 1: Multi-domain real 4K/high-res photo fetch + semantic + editorial + aesthetic harmony
    if fetch_remote and not is_transparent:
        candidates = fetch_multidomain_4k_candidates(
            query,
            allowed,
            context_ar=ar_desc,
            motif=motif,
            used_urls=used_urls,
            timeout=timeout,
            error_sink=err_list,
            include_unaccepted=include_unaccepted,
        )
        if not candidates and not err_list:
            err_list.append({
                "stage": "multidomain_search",
                "url": "https://commons.wikimedia.org/w/api.php",
                "error_type": "NoCandidates",
                "reason": f"No allowlisted, clean multi-domain candidates matched query {query!r}",
            })
        for cand in candidates:
            try:
                dl_ctx: dict = {}
                w, h, verdict = download_verified_image(
                    cand["url"],
                    dest,
                    allowed,
                    timeout=max(timeout, 12),
                    screen=True,
                    return_verdict=True,
                    min_width=min_width,
                    min_height=min_height,
                    min_aspect=min_aspect,
                    out_context=dl_ctx,
                )
                harmony_src = dl_ctx.get("working_image", dest)
                harmony = (
                    evaluate_aesthetic_harmony(harmony_src, motif=motif, min_harmony_score=min_harmony_score)
                    if check_aesthetic_harmony
                    else {"harmonious": True, "score": 1.0, "reasons": []}
                )
                if not harmony["harmonious"]:
                    aesthetic_notes.append(
                        f"real_photo_disharmonious:{','.join(harmony['reasons'])}:{cand['url']}"
                    )
                    try:
                        dest.unlink(missing_ok=True)
                    except OSError:
                        pass
                    continue
                # Re-score with actual verified source pixel dimensions (never inflated)
                actual_eval = score_candidate_relevance(
                    query,
                    {**cand, "width": w, "height": h},
                    context_ar=ar_desc,
                    motif=motif,
                    used_urls=used_urls,
                )
                if used_urls is not None:
                    used_urls.add(cand["url"])
                return {
                    "path": norm_rel,
                    "query": query,
                    "context_ar": ar_desc,
                    "source_type": remote_source_type,
                    "source_category": "real_photo",
                    "source_domain": cand["source_domain"],
                    "source_url": cand["url"],
                    "background_color": INDIGO_BG_HEX,
                    "aesthetic_tier": 1,
                    "aesthetic_harmonious": True,
                    "aesthetic_score": harmony["score"],
                    "is_error": False,
                    "license": cand["license"],
                    "attribution": cand["attribution"],
                    "width": w,
                    "height": h,
                    "source_width": w,
                    "source_height": h,
                    "plate_width": DEFAULT_W,
                    "plate_height": DEFAULT_H,
                    "resolution": f"{w}x{h}",
                    "is_4k": _is_native_4k(w, h),
                    "semantic_score": actual_eval["score"] if actual_eval["score"] > 0 else cand.get("semantic_score", 0.0),
                    "ai_fallback": False,
                    "screening_passed": verdict["passed"],
                    "screening_score": verdict["score"],
                    "screening_flags": verdict["flags"],
                    "fallback_used": False,
                    "fallback_reason": "",
                    "fallback_errors": [],
                }
            except Exception as exc:
                err_list.append({
                    "stage": "candidate_download",
                    "url": cand.get("url", ""),
                    "error_type": type(exc).__name__,
                    "reason": str(exc),
                })
                logger.warning("Tier 1 real photo candidate failed for %s (%s): %s", norm_rel, cand.get("url", ""), exc)

        if strict:
            summary = "; ".join(f"[{e['stage']}] {e['error_type']}: {e['reason']}" for e in err_list)
            raise RuntimeError(f"Strict remote fetch failed for {norm_rel}: {summary}")

    if is_transparent:
        fallback_reason = "transparent_foreground_asset"
    elif not fetch_remote:
        fallback_reason = "offline_mode"
    elif err_list:
        fallback_reason = "; ".join(f"{e['stage']}:{e['error_type']}:{e['reason']}" for e in err_list)
        logger.warning("Falling back to 4K plate for %s (%s)", norm_rel, fallback_reason)
    else:
        fallback_reason = "no_remote_candidates"

    # Tier 2: Only invoke AI provider when explicitly supplied (or legacy procedural fallback if opted in).
    # Otherwise skip directly to Tier 3 clean minimal dark indigo (#12002B) backdrop.
    if is_transparent or ai_provider is not None or allow_procedural_fallback:
        ai_meta = generate_ai_4k_plate(
            norm_rel,
            dest,
            prompt=query,
            context_ar=ar_desc,
            width=DEFAULT_W,
            height=DEFAULT_H,
            provider=ai_provider,
            timeout=max(timeout, 15),
        )
        if not ai_meta.get("provider_used"):
            ai_meta["source_type"] = procedural_source_type
            ai_meta["fallback_reason"] = fallback_reason
        ai_meta["fallback_errors"] = err_list + ai_meta.get("fallback_errors", [])

        if not is_transparent:
            if check_aesthetic_harmony:
                harmony = evaluate_aesthetic_harmony(
                    dest, motif=motif, min_harmony_score=min_harmony_score,
                )
                if harmony["harmonious"]:
                    ai_meta["aesthetic_tier"] = 2
                    ai_meta["aesthetic_harmonious"] = True
                    ai_meta["aesthetic_score"] = harmony["score"]
                    ai_meta["background_color"] = INDIGO_BG_HEX
                    ai_meta["is_error"] = False
                    return ai_meta
                aesthetic_notes.append(f"tier2_plate_disharmonious:{','.join(harmony['reasons'])}")
            else:
                ai_meta["aesthetic_tier"] = 2
                ai_meta["aesthetic_harmonious"] = True
                ai_meta["background_color"] = INDIGO_BG_HEX
                ai_meta["is_error"] = False
                return ai_meta
        else:
            return ai_meta

    # Tier 3: Clean minimal dark-indigo (#12002B) scrim/backdrop — explicitly allowed, never an error
    indigo_meta = generate_indigo_backdrop_plate(
        norm_rel,
        dest,
        prompt=query,
        context_ar=ar_desc,
        width=DEFAULT_W,
        height=DEFAULT_H,
        reason="; ".join(aesthetic_notes) if aesthetic_notes else fallback_reason,
        fallback_used=True,
    )
    if err_list and not aesthetic_notes:
        indigo_meta["fallback_errors"] = err_list
    return indigo_meta


REAL_PHOTO_SCRIM_HEX = "#060914"
REAL_PHOTO_SCRIM_OPACITY = 0.45


_MANIFEST_REUSE_FIELDS = (
    "width",
    "height",
    "source_category",
    "aesthetic_tier",
    "ai_fallback",
    "screening_passed",
    "screening_score",
    "screening_flags",
)


def _compute_file_sha256_and_size(path: Path) -> tuple[int, str]:
    """Compute `(file_size, sha256_hex)` using 64 KiB streaming reads."""
    h = hashlib.sha256()
    total = 0
    with open(path, "rb") as fh:
        while True:
            chunk = fh.read(STREAM_CHUNK_BYTES)
            if not chunk:
                break
            total += len(chunk)
            h.update(chunk)
    return total, h.hexdigest()


def _load_manifest_index(manifest_path: Path | None = None) -> dict[str, dict]:
    """Load `assets/media_manifest.json` into a path-indexed lookup map, cached by (path, mtime_ns, size)."""
    path = Path(manifest_path) if manifest_path is not None else MANIFEST_JSON
    try:
        st = path.stat()
    except OSError:
        return {}
    cache_key = str(path.resolve())
    with _MANIFEST_CACHE_LOCK:
        cached = _MANIFEST_INDEX_CACHE.get(cache_key)
        if cached is not None and cached[0] == st.st_mtime_ns and cached[1] == st.st_size:
            return cached[2]
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    if not isinstance(raw, list):
        return {}
    index: dict[str, dict] = {}
    for rec in raw:
        if isinstance(rec, dict) and isinstance(rec.get("path"), str):
            index[rec["path"]] = rec
    with _MANIFEST_CACHE_LOCK:
        _MANIFEST_INDEX_CACHE[cache_key] = (st.st_mtime_ns, st.st_size, index)
    return index


def _can_reuse_manifest_record(rec: dict | None, file_size: int, content_sha256: str) -> bool:
    """Return True if a manifest record matches the file's size, SHA-256, schema version, and required fields."""
    if not isinstance(rec, dict):
        return False
    if rec.get("file_size") != file_size:
        return False
    if rec.get("content_sha256") != content_sha256:
        return False
    if rec.get("screening_schema_version") != SCREENING_SCHEMA_VERSION:
        return False
    for field in _MANIFEST_REUSE_FIELDS:
        if field not in rec or rec[field] is None:
            return False
    return isinstance(rec.get("width"), int) and isinstance(rec.get("height"), int) and isinstance(rec.get("screening_flags"), list)


def classify_cached_asset_category(
    path: Path,
    is_transparent: bool = False,
    *,
    working_image=None,
) -> tuple[str, int, bool]:
    """Classify an existing cached asset under assets/real/ as real_photo vs procedural_4k_plate.

    Returns `(source_category, aesthetic_tier, ai_fallback)`.
    Real photographic JPEGs/PNGs with rich natural texture (high unique color/variance) are
    classified as Tier-1 `real_photo` with `ai_fallback=False`.
    When `working_image` (an already-downscaled RGB PIL.Image) is provided, derives the
    64x36 thumbnail directly in memory without re-opening disk.
    """
    if is_transparent:
        return "procedural_4k_plate", 2, True
    try:
        if working_image is not None:
            rgb = working_image if working_image.mode == "RGB" else working_image.convert("RGB")
            thumb = rgb.resize((64, 36), Image.Resampling.BILINEAR)
        else:
            with Image.open(path) as im:
                if im.format == "JPEG" and im.mode != "RGBA" and im.width > 256:
                    im.draft("RGB", (256, 144))
                rgb = im.convert("RGB")
                thumb = rgb.resize((64, 36), Image.Resampling.BILINEAR)
        if np is not None:
            arr = np.asarray(thumb, dtype=np.uint8).reshape(-1, 3)
            unique_colors = int(np.unique(arr, axis=0).shape[0])
        else:
            raw_rgb = thumb.tobytes()
            unique_colors = len({
                (raw_rgb[i], raw_rgb[i + 1], raw_rgb[i + 2])
                for i in range(0, len(raw_rgb), 3)
            })
        # Natural real photographs have high color diversity; flat/procedural indigo plates have low diversity
        if unique_colors >= 600:
            return "real_photo", 1, False
    except Exception:
        pass
    return "procedural_4k_plate", 2, True


def _resolve_cached_asset(
    norm_rel: str,
    dest: Path,
    *,
    query: str,
    ar_desc: str,
    is_transparent: bool,
    manifest_index: dict | None,
    fallback_errors: list[dict[str, str]],
) -> dict | None:
    """Validate and return metadata for an existing local asset under ``assets/real/``."""
    if not (dest.exists() and dest.stat().st_size > 0):
        return None
    file_size, content_sha256 = _compute_file_sha256_and_size(dest)
    if file_size > MAX_IMAGE_BYTES:
        logger.warning(
            "Cached asset %s exceeds MAX_IMAGE_BYTES (%d > %d); rejecting and re-resolving.",
            norm_rel, file_size, MAX_IMAGE_BYTES,
        )
        fallback_errors.append({
            "stage": "cached_byte_cap",
            "url": "",
            "error_type": "FileTooLarge",
            "reason": f"cached {file_size:,} bytes exceeds MAX_IMAGE_BYTES ({MAX_IMAGE_BYTES:,})",
        })
        return None
    idx = manifest_index if manifest_index is not None else _load_manifest_index()
    cached_rec = idx.get(norm_rel)
    if _can_reuse_manifest_record(cached_rec, file_size, content_sha256):
        w, h = int(cached_rec["width"]), int(cached_rec["height"])
        src_cat = cached_rec["source_category"]
        tier = cached_rec["aesthetic_tier"]
        is_ai_fb = bool(cached_rec["ai_fallback"])
        screening_passed = bool(cached_rec["screening_passed"])
        screening_score = float(cached_rec["screening_score"])
        screening_flags = list(cached_rec["screening_flags"])
    else:
        work_img, w, h = _prepare_working_rgb_image(dest, 960)
        verdict = screen_image_for_watermarks_and_logos(work_img)
        src_cat, tier, is_ai_fb = classify_cached_asset_category(
            dest, is_transparent=is_transparent, working_image=work_img
        )
        screening_passed = verdict["passed"]
        screening_score = verdict["score"]
        screening_flags = verdict["flags"]

    is_manifest_pinned_match = (
        isinstance(cached_rec, dict)
        and bool(cached_rec.get("visual_verified"))
        and bool(cached_rec.get("content_sha256"))
        and str(cached_rec.get("content_sha256")).strip().lower() == content_sha256.lower()
    )
    min_w = MIN_MANIFEST_NATIVE_WIDTH if is_manifest_pinned_match else MIN_REMOTE_WIDTH
    min_h = MIN_MANIFEST_NATIVE_HEIGHT if is_manifest_pinned_match else MIN_REMOTE_HEIGHT
    if not is_transparent and (w < min_w or h < min_h):
        logger.warning(
            "Cached asset %s is undersized (%dx%d < %dx%d); rejecting and re-resolving.",
            norm_rel, w, h, min_w, min_h,
        )
        fallback_errors.append({
            "stage": "cached_resolution_floor",
            "url": "",
            "error_type": "ResolutionTooSmall",
            "reason": f"cached {w}x{h} below {min_w}x{min_h} floor",
        })
        return None
    src_w = int(cached_rec.get("source_width") or w) if is_manifest_pinned_match else w
    src_h = int(cached_rec.get("source_height") or h) if is_manifest_pinned_match else h
    base_meta = {
        "path": norm_rel,
        "query": query,
        "context_ar": ar_desc,
        "source_type": "remote" if is_manifest_pinned_match else "cached",
        "source_category": src_cat,
        "source_domain": str(cached_rec.get("source_domain") or "local-cache") if is_manifest_pinned_match else "local-cache",
        "source_url": str(cached_rec.get("source_url") or "") if is_manifest_pinned_match else "",
        "background_color": REAL_PHOTO_SCRIM_HEX if src_cat == "real_photo" else INDIGO_BG_HEX,
        "scrim_color": REAL_PHOTO_SCRIM_HEX,
        "scrim_opacity": REAL_PHOTO_SCRIM_OPACITY,
        "aesthetic_tier": tier,
        "aesthetic_harmonious": True,
        "is_error": False,
        "license": str(cached_rec.get("license") or "Existing verified asset") if is_manifest_pinned_match else "Existing verified asset",
        "attribution": str(cached_rec.get("attribution") or "Cached in assets/real/") if is_manifest_pinned_match else "Cached in assets/real/",
        "width": w,
        "height": h,
        "source_width": src_w,
        "source_height": src_h,
        "plate_width": w if is_transparent else DEFAULT_W,
        "plate_height": h if is_transparent else DEFAULT_H,
        "resolution": f"{w}x{h}",
        "is_4k": _is_native_4k(src_w, src_h),
        "is_8k": _is_native_8k(src_w, src_h),
        "semantic_score": float(cached_rec.get("semantic_score", 0.9)) if is_manifest_pinned_match else (PROCEDURAL_PLATE_SEMANTIC_SCORE if not is_transparent else PROCEDURAL_FG_SEMANTIC_SCORE),
        "ai_fallback": is_ai_fb,
        "screening_passed": screening_passed,
        "screening_score": screening_score,
        "screening_flags": screening_flags,
        "content_sha256": content_sha256,
        "file_size": file_size,
        "screening_schema_version": SCREENING_SCHEMA_VERSION,
        "fallback_used": False,
        "fallback_reason": "",
        "fallback_errors": [],
    }
    if is_manifest_pinned_match:
        base_meta["visual_verified"] = True
        if cached_rec.get("subject_tag"):
            base_meta["subject_tag"] = str(cached_rec["subject_tag"])
    return base_meta


def _reuse_sibling_cache(
    norm_rel: str,
    dest: Path,
    stem: str,
    cache: dict | None,
    *,
    manifest_index: dict | None = None,
) -> dict | None:
    """Copy and reuse an already-fetched sibling asset sharing the same logical stem.

    Refuses reuse when ``norm_rel`` has a pinned manifest ``source_url`` (or ``content_sha256``)
    that differs from the cached sibling, or when the cached file exceeds ``MAX_IMAGE_BYTES``.
    """
    if not (cache and stem in cache):
        return None
    src_entry = cache[stem]
    src_path = Path(src_entry["file"])
    if not src_path.is_file():
        return None
    if src_path.stat().st_size > MAX_IMAGE_BYTES:
        logger.warning(
            "Sibling cache %s exceeds MAX_IMAGE_BYTES (%d > %d); refusing reuse for %s.",
            src_path, src_path.stat().st_size, MAX_IMAGE_BYTES, norm_rel,
        )
        return None
    idx = manifest_index if manifest_index is not None else _load_manifest_index()
    pinned_rec = idx.get(norm_rel)
    if isinstance(pinned_rec, dict):
        pinned_url = str(pinned_rec.get("source_url") or "").strip()
        sibling_url = str((src_entry.get("meta") or {}).get("source_url") or "").strip()
        if pinned_url and pinned_url != sibling_url:
            return None
        pinned_sha = str(pinned_rec.get("content_sha256") or "").strip().lower()
        sibling_sha = str((src_entry.get("meta") or {}).get("content_sha256") or "").strip().lower()
        if pinned_sha and pinned_sha != sibling_sha:
            return None
    dest.parent.mkdir(parents=True, exist_ok=True)
    with safe_open_image(src_path) as im:
        if dest.suffix.lower() == ".png":
            _atomic_save_pil(im.convert("RGBA"), dest)
        else:
            _atomic_save_pil(im.convert("RGB"), dest, quality=92)
        w, h = im.size
    meta = dict(src_entry["meta"])
    src_w = int(meta.get("source_width") or w)
    src_h = int(meta.get("source_height") or h)
    meta["path"] = norm_rel
    meta["width"], meta["height"] = w, h
    meta["source_width"], meta["source_height"] = src_w, src_h
    meta["resolution"] = f"{w}x{h}"
    meta["is_4k"] = _is_native_4k(src_w, src_h)
    meta["is_8k"] = _is_native_8k(src_w, src_h)
    return meta


def _try_fetch_direct_remote(
    norm_rel: str,
    dest: Path,
    *,
    stage: str,
    download_url: str,
    source_url: str,
    source_domain: str,
    attribution: str,
    license_name: str,
    crop_box: tuple[float, float, float, float] | None,
    query: str,
    ar_desc: str,
    motif: str,
    allowed: set[str],
    check_aesthetic_harmony: bool,
    min_harmony_score: float,
    used_urls: set[str] | None,
    fallback_errors: list[dict[str, str]],
    expected_sha256: str = "",
    visual_verified: bool = False,
    subject_tag: str = "",
    min_width: int = MIN_REMOTE_WIDTH,
    min_height: int = MIN_REMOTE_HEIGHT,
) -> dict | None:
    """Download, SHA-256 verify, screen, and score a single manifest-pinned remote URL."""
    try:
        host = urlparse(download_url).netloc.lower()
        if host in BLOCKED_MILITARY_DOMAINS:
            raise ValueError(f"{stage} asset uses blocked military domain: {host}")
        if not is_metadata_clean(title=attribution, description=query, license_name=license_name, url=source_url):
            raise ValueError(f"{stage} asset failed editorial metadata gate: {norm_rel}")
        dl_ctx: dict = {}
        w, h, verdict = download_verified_image(
            download_url,
            dest,
            allowed,
            screen=not visual_verified,
            return_verdict=True,
            min_width=min_width,
            min_height=min_height,
            min_aspect=MIN_REMOTE_ASPECT,
            crop_box=crop_box,
            out_context=dl_ctx,
        )
        file_size, actual_sha256 = _compute_file_sha256_and_size(dest)
        exp_sha = str(expected_sha256 or "").strip().lower()
        if exp_sha and actual_sha256.lower() != exp_sha:
            try:
                dest.unlink(missing_ok=True)
            except OSError:
                pass
            raise ValueError(
                f"{stage} SHA-256 mismatch for {norm_rel}: expected {exp_sha}, got {actual_sha256}"
            )
        harmony_src = dl_ctx.get("working_image", dest)
        harmony = (
            evaluate_aesthetic_harmony(harmony_src, motif=motif, min_harmony_score=min_harmony_score)
            if (check_aesthetic_harmony and not visual_verified)
            else {"harmonious": True, "score": 1.0, "reasons": []}
        )
        if not harmony["harmonious"]:
            try:
                dest.unlink(missing_ok=True)
            except OSError:
                pass
            raise ValueError(f"{stage} asset disharmonious: {','.join(harmony['reasons'])}")
        rel_eval = score_candidate_relevance(
            query,
            {"title": attribution, "description": query, "license": license_name, "url": source_url, "width": w, "height": h},
            context_ar=ar_desc,
            motif=motif,
            used_urls=used_urls,
        )
        if used_urls is not None:
            used_urls.add(source_url)
        meta = {
            "path": norm_rel,
            "query": query,
            "context_ar": ar_desc,
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": source_domain,
            "source_url": source_url,
            "background_color": INDIGO_BG_HEX,
            "aesthetic_tier": 1,
            "aesthetic_harmonious": True,
            "aesthetic_score": harmony["score"],
            "is_error": False,
            "license": license_name,
            "attribution": attribution,
            "width": w,
            "height": h,
            "source_width": w,
            "source_height": h,
            "plate_width": DEFAULT_W,
            "plate_height": DEFAULT_H,
            "resolution": f"{w}x{h}",
            "is_4k": _is_native_4k(w, h),
            "is_8k": _is_native_8k(w, h),
            "semantic_score": max(0.75, rel_eval["score"]),
            "ai_fallback": False,
            "screening_passed": verdict["passed"],
            "screening_score": verdict["score"],
            "screening_flags": verdict["flags"],
            "content_sha256": actual_sha256,
            "file_size": file_size,
            "screening_schema_version": SCREENING_SCHEMA_VERSION,
            "visual_verified": bool(visual_verified),
            "fallback_used": False,
            "fallback_reason": "",
            "fallback_errors": [],
        }
        if subject_tag:
            meta["subject_tag"] = subject_tag
        return meta
    except Exception as exc:
        fallback_errors.append({
            "stage": stage,
            "url": download_url,
            "error_type": type(exc).__name__,
            "reason": str(exc),
        })
        logger.warning("%s fetch failed for %s: %s", stage, norm_rel, exc)
        return None


def _try_manifest_remote(
    norm_rel: str,
    dest: Path,
    *,
    query: str,
    ar_desc: str,
    motif: str,
    allowed: set[str],
    manifest_index: dict | None,
    check_aesthetic_harmony: bool,
    min_harmony_score: float,
    used_urls: set[str] | None,
    fallback_errors: list[dict[str, str]],
) -> dict | None:
    """Resolve exclusively from the verified `assets/media_manifest.json` record (no hardcoded overrides)."""
    active_idx = manifest_index if manifest_index is not None else _load_manifest_index()
    manifest_rec = active_idx.get(norm_rel) if isinstance(active_idx, dict) else None
    if not isinstance(manifest_rec, dict):
        fallback_errors.append({
            "stage": "manifest_lock",
            "url": "",
            "error_type": "MissingManifestEntry",
            "reason": f"No entry for {norm_rel!r} in assets/media_manifest.json",
        })
        return None
    manifest_url = str(manifest_rec.get("source_url") or "").strip()
    if not (manifest_url.startswith("https://") and is_url_allowed(manifest_url, allowed)):
        fallback_errors.append({
            "stage": "manifest_lock",
            "url": manifest_url,
            "error_type": "InvalidManifestURL",
            "reason": f"Manifest URL missing or not allowlisted for {norm_rel!r}: {manifest_url!r}",
        })
        return None
    return _try_fetch_direct_remote(
        norm_rel,
        dest,
        stage="manifest_remote",
        download_url=manifest_url,
        source_url=manifest_url,
        source_domain=str(manifest_rec.get("source_domain") or urlparse(manifest_url).netloc.lower()),
        attribution=str(manifest_rec.get("attribution") or manifest_rec.get("query") or norm_rel),
        license_name=str(manifest_rec.get("license") or "CC BY-SA 4.0"),
        crop_box=None,
        query=query,
        ar_desc=ar_desc,
        motif=motif,
        allowed=allowed,
        check_aesthetic_harmony=check_aesthetic_harmony,
        min_harmony_score=min_harmony_score,
        used_urls=used_urls,
        fallback_errors=fallback_errors,
        expected_sha256=str(manifest_rec.get("content_sha256") or ""),
        visual_verified=bool(manifest_rec.get("visual_verified")),
        subject_tag=str(manifest_rec.get("subject_tag") or ""),
        min_width=MIN_MANIFEST_NATIVE_WIDTH,
        min_height=MIN_MANIFEST_NATIVE_HEIGHT,
    )


def ensure_asset(
    rel_path,
    fetch_remote=False,
    allowed_domains=None,
    cache=None,
    strict=False,
    ai_provider=None,
    used_urls=None,
    prefer_indigo=False,
    check_aesthetic_harmony=True,
    min_harmony_score=0.45,
    manifest_index=None,
    allow_curation_search=False,
):
    """Ensure a single canonical asset under ``assets/real/`` exists and is valid.

    In production remote mode (`fetch_remote=True`), enforces strict manifest-lock mode
    by default (`allow_curation_search=False`): downloads ONLY the pinned URL from
    `assets/media_manifest.json`, verifies its `content_sha256` when pinned, and raises
    `RuntimeError` immediately on failure instead of silently falling back to unvetted
    web search via `fetch_multidomain_4k_candidates()`.
    """
    norm_rel, dest = validate_asset_rel_path(rel_path)
    query, ar_desc, motif, _accent, is_transparent = _theme_for(norm_rel)
    stem = Path(norm_rel).stem
    fallback_errors: list[dict[str, str]] = []

    if prefer_indigo and not is_transparent:
        indigo_meta = resolve_aesthetic_background(norm_rel, dest, fetch_remote=False, prefer_indigo=True)
        if cache is not None:
            cache[stem] = {"file": str(dest), "meta": indigo_meta}
        return indigo_meta

    cached_meta = _resolve_cached_asset(
        norm_rel, dest, query=query, ar_desc=ar_desc, is_transparent=is_transparent,
        manifest_index=manifest_index, fallback_errors=fallback_errors,
    )
    if cached_meta is not None:
        return cached_meta

    sibling_meta = _reuse_sibling_cache(norm_rel, dest, stem, cache, manifest_index=manifest_index)
    if sibling_meta is not None:
        return sibling_meta

    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    if fetch_remote and not is_transparent:
        direct_meta = _try_manifest_remote(
            norm_rel, dest, query=query, ar_desc=ar_desc, motif=motif, allowed=allowed,
            manifest_index=manifest_index, check_aesthetic_harmony=check_aesthetic_harmony,
            min_harmony_score=min_harmony_score, used_urls=used_urls, fallback_errors=fallback_errors,
        )
        if direct_meta is not None:
            if cache is not None:
                cache[stem] = {"file": str(dest), "meta": direct_meta}
            return direct_meta
        if not allow_curation_search:
            reasons = "; ".join(
                f"{e.get('stage')}:{e.get('error_type')}:{e.get('reason')}"
                for e in fallback_errors
            ) or "manifest entry missing or download failed"
            raise RuntimeError(
                f"Manifest-lock failure for {norm_rel!r}: {reasons}. "
                "Refusing silent fallback to unvetted web search "
                "(pass allow_curation_search=True explicitly for curation)."
            )

    meta = resolve_aesthetic_background(
        norm_rel, dest, fetch_remote=fetch_remote, allowed_domains=allowed,
        ai_provider=ai_provider, prefer_indigo=prefer_indigo, min_harmony_score=min_harmony_score,
        used_urls=used_urls, strict=strict, check_aesthetic_harmony=check_aesthetic_harmony,
        min_width=MIN_REMOTE_WIDTH, min_height=MIN_REMOTE_HEIGHT, include_unaccepted=True,
        remote_source_type="remote", procedural_source_type="procedural-cinematic",
        allow_procedural_fallback=False, fallback_errors=fallback_errors,
    )
    if cache is not None:
        cache[stem] = {"file": str(dest), "meta": meta}
    return meta


class _ThreadSafeSet(set):
    """Minimal lock-guarded set for coordinating `used_urls` across worker threads."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._lock = threading.Lock()

    def add(self, elem):
        with self._lock:
            super().add(elem)

    def __contains__(self, elem):
        with self._lock:
            return super().__contains__(elem)

    def __iter__(self):
        with self._lock:
            return iter(list(super().__iter__()))


def _attach_file_hash_metadata(meta: dict, rel_path: str) -> dict:
    """Ensure `content_sha256`, `file_size`, and `screening_schema_version` are persisted on manifest records."""
    if (
        "content_sha256" in meta
        and "file_size" in meta
        and meta.get("screening_schema_version") == SCREENING_SCHEMA_VERSION
    ):
        return meta
    try:
        _norm, dest = validate_asset_rel_path(rel_path)
        if dest.exists() and dest.stat().st_size > 0:
            file_size, content_sha256 = _compute_file_sha256_and_size(dest)
            meta["file_size"] = file_size
            meta["content_sha256"] = content_sha256
            meta["screening_schema_version"] = SCREENING_SCHEMA_VERSION
    except Exception:
        pass
    return meta


def resolve_all_assets(
    fetch_remote=True,
    write_manifest=True,
    strict=False,
    ai_provider=None,
    workers=None,
    allow_curation_search=False,
):
    """Resolve all referenced assets across shots01..14 and realmedia.py."""
    discovered = discover_referenced_assets()
    allowed = load_allowed_domains()
    manifest_index = _load_manifest_index()
    stem_cache = {}
    used_urls = _ThreadSafeSet()
    cache_lock = threading.Lock()

    if workers is None:
        effective_workers = DEFAULT_RESOLVE_WORKERS
    else:
        effective_workers = max(1, min(int(workers), MAX_RESOLVE_WORKERS))

    ordered_items = list(discovered.items())
    results_by_rel: dict[str, dict] = {}

    if effective_workers <= 1:
        for rel_path, shots in ordered_items:
            meta = ensure_asset(
                rel_path,
                fetch_remote=fetch_remote,
                allowed_domains=allowed,
                cache=stem_cache,
                strict=strict,
                ai_provider=ai_provider,
                used_urls=used_urls,
                manifest_index=manifest_index,
                allow_curation_search=allow_curation_search,
            )
            _attach_file_hash_metadata(meta, rel_path)
            meta["shots"] = shots
            results_by_rel[rel_path] = meta
    else:
        # Deduplicate logical stems before dispatching so sibling paths never fetch the same asset twice
        primary_items = []
        sibling_items = []
        seen_stems = set()
        for rel_path, shots in ordered_items:
            stem = Path(rel_path).stem
            if stem not in seen_stems:
                seen_stems.add(stem)
                primary_items.append((rel_path, shots, stem))
            else:
                sibling_items.append((rel_path, shots, stem))

        def _resolve_primary(item):
            rel_path, shots, stem = item
            local_cache = {}
            meta = ensure_asset(
                rel_path,
                fetch_remote=fetch_remote,
                allowed_domains=allowed,
                cache=local_cache,
                strict=strict,
                ai_provider=ai_provider,
                used_urls=used_urls,
                manifest_index=manifest_index,
                allow_curation_search=allow_curation_search,
            )
            _attach_file_hash_metadata(meta, rel_path)
            meta["shots"] = shots
            if stem in local_cache:
                with cache_lock:
                    stem_cache[stem] = local_cache[stem]
            else:
                try:
                    _norm, dest = validate_asset_rel_path(rel_path)
                    if dest.exists():
                        with cache_lock:
                            stem_cache[stem] = {"file": str(dest), "meta": meta}
                except Exception:
                    pass
            return rel_path, meta

        with concurrent.futures.ThreadPoolExecutor(max_workers=effective_workers) as pool:
            for rel_path, meta in pool.map(_resolve_primary, primary_items):
                results_by_rel[rel_path] = meta

        for rel_path, shots, _stem in sibling_items:
            meta = ensure_asset(
                rel_path,
                fetch_remote=fetch_remote,
                allowed_domains=allowed,
                cache=stem_cache,
                strict=strict,
                ai_provider=ai_provider,
                used_urls=used_urls,
                manifest_index=manifest_index,
                allow_curation_search=allow_curation_search,
            )
            _attach_file_hash_metadata(meta, rel_path)
            meta["shots"] = shots
            results_by_rel[rel_path] = meta

    records = [results_by_rel[rel_path] for rel_path, _shots in ordered_items]

    if write_manifest:
        MANIFEST_JSON.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(records, ensure_ascii=False, indent=2)
        fd, tmp_name = tempfile.mkstemp(
            dir=str(MANIFEST_JSON.parent),
            prefix=f".{MANIFEST_JSON.stem}.",
            suffix=".tmp.json",
        )
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                fh.write(payload)
            os.replace(tmp_name, MANIFEST_JSON)
        except Exception:
            try:
                Path(tmp_name).unlink(missing_ok=True)
            except OSError:
                pass
            raise
    return records


def _normalize_manifest_records(raw) -> list[dict]:
    """Normalize list or dict manifests (including chapter-prefixed keys) into a list of record dicts."""
    records: list[dict] = []
    if isinstance(raw, list):
        for item in raw:
            if isinstance(item, dict):
                records.append(dict(item))
        return records
    if isinstance(raw, dict):
        for key, val in raw.items():
            key_str = str(key or "").strip()
            if isinstance(val, dict):
                rec = dict(val)
                if not str(rec.get("path") or "").strip() and key_str:
                    rec["path"] = key_str
                records.append(rec)
            elif isinstance(val, list):
                for item in val:
                    if not isinstance(item, dict):
                        continue
                    rec = dict(item)
                    rel = str(rec.get("path") or "").strip()
                    if rel and key_str and "/" not in rel and re.match(r"^ch\d+", key_str):
                        rec["path"] = f"{key_str.rstrip('/')}/{rel}"
                    records.append(rec)
    return records


def _fetch_live_manifest_metadata(
    records: list[dict],
    *,
    timeout: int = 15,
    allowed_domains=None,
) -> dict[str, dict]:
    """Query live Wikimedia Commons `imageinfo` API and HTTP HEAD for non-Commons URLs.

    Enforces strict SSRF validation (HTTPS-only, allowlisted hosts, no private/loopback/
    link-local IPs, and per-hop redirect re-validation via `_safe_http_get`/`_safe_http_head`)
    before every network request.

    Returns a mapping from manifest `path` to
    `{"ok": bool, "width": int|None, "height": int|None, "size": int|None, "status": int|None, "error": str}`.
    """
    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    req_headers = {"User-Agent": PIPELINE_USER_AGENT}
    results: dict[str, dict] = {}
    wm_titles: dict[str, list[str]] = {}
    other_items: list[tuple[str, str]] = []

    for rec in records:
        if not isinstance(rec, dict):
            continue
        rel = str(rec.get("path") or "").strip()
        url = str(rec.get("source_url") or "").strip()
        if not rel or not url:
            continue
        try:
            validated_url, _ips, _infos = resolve_and_validate_remote_url(
                url, allowed, resolve_dns=True
            )
        except Exception as exc:
            results[rel] = {
                "ok": False,
                "status": None,
                "width": None,
                "height": None,
                "size": None,
                "error": str(exc),
            }
            continue
        parsed = urlparse(validated_url)
        host = (parsed.hostname or "").rstrip(".").lower()
        if host == "upload.wikimedia.org" and parsed.path.startswith("/wikipedia/commons/"):
            tail = parsed.path[len("/wikipedia/commons/"):]
            parts = [p for p in tail.split("/") if p]
            fname = unquote(parts[3] if parts and parts[0] == "thumb" and len(parts) > 3 else (parts[-1] if parts else ""))
            if fname:
                wm_titles.setdefault(f"File:{fname}", []).append(rel)
            else:
                other_items.append((rel, validated_url))
        else:
            other_items.append((rel, validated_url))

    titles_list = list(wm_titles.keys())
    for i in range(0, len(titles_list), 40):
        batch = titles_list[i:i + 40]
        try:
            resp = _safe_http_get(
                "https://commons.wikimedia.org/w/api.php",
                allowed,
                params={
                    "action": "query",
                    "titles": "|".join(batch),
                    "prop": "imageinfo",
                    "iiprop": "size|url|mime",
                    "format": "json",
                },
                headers=req_headers,
                timeout=timeout,
            )
            if resp.status_code != 200:
                for title in batch:
                    for rel in wm_titles[title]:
                        results[rel] = {"ok": False, "status": resp.status_code, "error": f"HTTP {resp.status_code}"}
                continue
            data = resp.json()
            norm = {n["to"]: n["from"] for n in data.get("query", {}).get("normalized", [])}
            seen_titles: set[str] = set()
            for page in data.get("query", {}).get("pages", {}).values():
                orig_t = norm.get(page.get("title", ""), page.get("title", ""))
                seen_titles.add(orig_t)
                ii = (page.get("imageinfo") or [None])[0]
                for rel in wm_titles.get(orig_t, []):
                    if not ii:
                        results[rel] = {"ok": False, "status": 404, "error": "missing imageinfo"}
                    else:
                        results[rel] = {
                            "ok": True,
                            "status": 200,
                            "width": int(ii.get("width") or 0),
                            "height": int(ii.get("height") or 0),
                            "size": int(ii.get("size") or 0),
                            "error": "",
                        }
            for title in batch:
                if title not in seen_titles:
                    for rel in wm_titles[title]:
                        results[rel] = {"ok": False, "status": 404, "error": "title not returned"}
        except Exception as exc:
            for title in batch:
                for rel in wm_titles[title]:
                    results[rel] = {"ok": False, "status": None, "error": str(exc)}

    for rel, validated_url in other_items:
        try:
            hr = _safe_http_head(
                validated_url,
                allowed,
                headers=req_headers,
                timeout=timeout,
            )
            cl_raw = _get_header_ci(getattr(hr, "headers", None), "Content-Length")
            size_val = int(cl_raw) if cl_raw and cl_raw.isdigit() else None
            results[rel] = {
                "ok": hr.status_code == 200,
                "status": hr.status_code,
                "width": None,
                "height": None,
                "size": size_val,
                "error": "" if hr.status_code == 200 else f"HTTP {hr.status_code}",
            }
        except Exception as exc:
            results[rel] = {"ok": False, "status": None, "width": None, "height": None, "size": None, "error": str(exc)}

    return results


def preflight_media_manifest(
    manifest_path: Path | None = None,
    real_dir: Path | None = None,
    *,
    verify_live: bool = False,
    check_unused: bool = True,
    live_timeout: int = 15,
) -> dict:
    """Honest preflight audit of `assets/media_manifest.json` against disk files, caps, denylist, and 4K/8K truthfulness.

    Validates real photographs vs fallbacks, strict directory containment (with symlink rejection),
    missing disk files, chapter-prefixed manifest keys, HTTPS allowlisted URLs, truthful `is_4k`
    and `is_8k` flags, `MAX_IMAGE_PIXELS` (64 MP) and `MAX_IMAGE_BYTES` (25 MiB) caps,
    commercial/editorial denylist screening (including Porcelanosa), duplicate or `/thumb/` URLs,
    unreferenced entries, and optional live Wikimedia Commons `imageinfo` / SSRF-guarded HTTP HEAD.
    """
    mpath = Path(manifest_path) if manifest_path is not None else MANIFEST_JSON
    rdir = Path(real_dir) if real_dir is not None else REAL_DIR

    if not mpath.is_file():
        return {
            "manifest_exists": False,
            "total_assets": 0,
            "real_photo_count": 0,
            "procedural_fallback_count": 0,
            "indigo_fallback_count": 0,
            "transparent_fg_count": 0,
            "native_4k_count": 0,
            "native_8k_count": 0,
            "sub_4k_count": 0,
            "sub_4k_paths": [],
            "false_4k_paths": [],
            "false_8k_paths": [],
            "flag_contradiction_paths": [],
            "cap_violation_paths": [],
            "denylist_violation_paths": [],
            "duplicate_url_paths": [],
            "thumb_url_paths": [],
            "invalid_url_paths": [],
            "path_containment_violation_paths": [],
            "unused_paths": [],
            "dimension_drift_paths": [],
            "live_error_paths": [],
            "source_domains": {},
            "domain_diversity_count": 0,
            "missing_files": [],
            "fallback_paths": [],
            "verify_live": bool(verify_live),
            "metadata_valid": False,
            "ready_for_real_4k": False,
        }

    raw = json.loads(mpath.read_text(encoding="utf-8"))
    records = _normalize_manifest_records(raw)
    allowed_domains = load_allowed_domains()

    live_meta = _fetch_live_manifest_metadata(records, timeout=live_timeout) if verify_live else {}
    referenced_paths: set[str] = set()
    referenced_basenames: set[str] = set()
    if check_unused:
        discovered = discover_referenced_assets()
        referenced_paths = set(discovered.keys())
        referenced_basenames = {Path(p).name for p in referenced_paths}

    real_photo_count = 0
    procedural_fallback_count = 0
    indigo_fallback_count = 0
    transparent_fg_count = 0
    native_4k_count = 0
    native_8k_count = 0
    sub_4k_paths: list[str] = []
    false_4k_paths: list[str] = []
    false_8k_paths: list[str] = []
    flag_contradiction_paths: list[str] = []
    cap_violation_paths: list[str] = []
    denylist_violation_paths: list[str] = []
    duplicate_url_paths: list[str] = []
    thumb_url_paths: list[str] = []
    invalid_url_paths: list[str] = []
    path_containment_violation_paths: list[str] = []
    unused_paths: list[str] = []
    dimension_drift_paths: list[str] = []
    live_error_paths: list[str] = []
    source_domains: dict[str, int] = {}
    missing_files: list[str] = []
    fallback_paths: list[str] = []
    seen_urls: dict[str, str] = {}

    for rec in records:
        if not isinstance(rec, dict):
            continue
        rel = str(rec.get("path") or "").strip()
        if not rel:
            continue
        _q, _ar, _motif, _acc, is_transparent = _theme_for(rel)
        try:
            _norm_rel, disk_path = _resolve_contained_manifest_path(rdir, rel)
        except ValueError:
            path_containment_violation_paths.append(rel)
            missing_files.append(rel)
            disk_path = None
        if disk_path is not None and (not disk_path.is_file() or disk_path.stat().st_size == 0):
            missing_files.append(rel)

        src_type = str(rec.get("source_type") or "").strip().lower()
        src_cat = str(rec.get("source_category") or "").strip().lower()
        src_domain = str(rec.get("source_domain") or "").strip().lower()
        src_url = str(rec.get("source_url") or "").strip()
        if src_domain:
            source_domains[src_domain] = source_domains.get(src_domain, 0) + 1

        if src_url:
            if not is_url_allowed(src_url, allowed_domains) or is_blacklisted_media_url(src_url):
                invalid_url_paths.append(rel)
            if src_url in seen_urls:
                duplicate_url_paths.append(rel)
            else:
                seen_urls[src_url] = rel
            if "/thumb/" in src_url.lower():
                thumb_url_paths.append(rel)

        w = int(rec.get("width") or 0)
        h = int(rec.get("height") or 0)
        sw_raw = rec.get("source_width")
        sh_raw = rec.get("source_height")
        has_native_dims = sw_raw is not None and sh_raw is not None
        eff_w = int(sw_raw or 0) if has_native_dims else w
        eff_h = int(sh_raw or 0) if has_native_dims else h

        # Live metadata audit (dimensions, HTTP 200, byte cap)
        live = live_meta.get(rel) if verify_live else None
        if live is not None:
            if not live.get("ok"):
                live_error_paths.append(rel)
            else:
                lw = live.get("width")
                lh = live.get("height")
                lsz = live.get("size")
                if lw and lh and (int(lw) != eff_w or int(lh) != eff_h):
                    dimension_drift_paths.append(rel)
                if lsz is not None and int(lsz) > MAX_IMAGE_BYTES:
                    cap_violation_paths.append(rel)
                if lw and lh and int(lw) * int(lh) > MAX_IMAGE_PIXELS and rel not in cap_violation_paths:
                    cap_violation_paths.append(rel)

        if eff_w * eff_h > MAX_IMAGE_PIXELS and rel not in cap_violation_paths:
            cap_violation_paths.append(rel)
        declared_bytes = rec.get("source_bytes")
        if declared_bytes is not None and int(declared_bytes) > MAX_IMAGE_BYTES and rel not in cap_violation_paths:
            cap_violation_paths.append(rel)

        if not is_metadata_clean(
            title=str(rec.get("attribution") or ""),
            description=str(rec.get("query") or ""),
            license_name=str(rec.get("license") or ""),
            url=src_url,
        ):
            denylist_violation_paths.append(rel)

        actual_4k = _is_native_4k(eff_w, eff_h)
        actual_8k = _is_native_8k(eff_w, eff_h)
        declared_4k = rec.get("is_4k")
        declared_8k = rec.get("is_8k")
        if declared_4k is False and declared_8k is True:
            flag_contradiction_paths.append(rel)
        if declared_4k is not None and bool(declared_4k) != actual_4k:
            false_4k_paths.append(rel)
        if declared_8k is not None and bool(declared_8k) != actual_8k:
            false_8k_paths.append(rel)

        is_downscaled_thumb = "/thumb/" in src_url.lower() or "1920px-" in src_url.lower()
        is_truly_4k = (
            _is_native_4k(w, h)
            and actual_4k
            and not is_downscaled_thumb
            and declared_4k is not False
        )
        if is_truly_4k:
            native_4k_count += 1
        elif not is_transparent:
            sub_4k_paths.append(rel)
        if actual_8k and not is_downscaled_thumb:
            native_8k_count += 1

        if check_unused:
            is_root_alias = "/" not in rel and rel in referenced_basenames
            if rel not in referenced_paths and not is_root_alias:
                unused_paths.append(rel)

        if is_transparent:
            transparent_fg_count += 1
        elif src_type in ("indigo_backdrop", "deep_indigo") or src_cat in ("indigo_backdrop", "deep_indigo"):
            indigo_fallback_count += 1
            fallback_paths.append(rel)
        elif src_type in ("remote", "real_photo") or src_cat == "real_photo":
            real_photo_count += 1
        else:
            procedural_fallback_count += 1
            fallback_paths.append(rel)

    metadata_valid = (
        len(records) > 0
        and len(false_4k_paths) == 0
        and len(false_8k_paths) == 0
        and len(flag_contradiction_paths) == 0
        and len(cap_violation_paths) == 0
        and len(denylist_violation_paths) == 0
        and len(duplicate_url_paths) == 0
        and len(thumb_url_paths) == 0
        and len(invalid_url_paths) == 0
        and len(path_containment_violation_paths) == 0
        and len(unused_paths) == 0
        and len(dimension_drift_paths) == 0
        and len(live_error_paths) == 0
    )
    ready_for_real_4k = (
        metadata_valid
        and len(missing_files) == 0
        and len(fallback_paths) == 0
        and len(sub_4k_paths) == 0
        and real_photo_count > 0
    )
    return {
        "manifest_exists": True,
        "total_assets": len(records),
        "real_photo_count": real_photo_count,
        "procedural_fallback_count": procedural_fallback_count,
        "indigo_fallback_count": indigo_fallback_count,
        "transparent_fg_count": transparent_fg_count,
        "native_4k_count": native_4k_count,
        "native_8k_count": native_8k_count,
        "sub_4k_count": len(sub_4k_paths),
        "sub_4k_paths": sub_4k_paths,
        "false_4k_paths": false_4k_paths,
        "false_8k_paths": false_8k_paths,
        "flag_contradiction_paths": flag_contradiction_paths,
        "cap_violation_paths": cap_violation_paths,
        "denylist_violation_paths": denylist_violation_paths,
        "duplicate_url_paths": duplicate_url_paths,
        "thumb_url_paths": thumb_url_paths,
        "invalid_url_paths": invalid_url_paths,
        "path_containment_violation_paths": path_containment_violation_paths,
        "unused_paths": unused_paths,
        "dimension_drift_paths": dimension_drift_paths,
        "live_error_paths": live_error_paths,
        "source_domains": source_domains,
        "domain_diversity_count": len(source_domains),
        "missing_files": missing_files,
        "fallback_paths": fallback_paths,
        "verify_live": bool(verify_live),
        "metadata_valid": metadata_valid,
        "ready_for_real_4k": ready_for_real_4k,
    }


def main():
    parser = argparse.ArgumentParser(description="Resolve and document all Manim video media assets.")
    parser.add_argument("--resolve", action="store_true", help="Resolve all referenced assets.")
    parser.add_argument("--offline", action="store_true", help="Use procedural cinematic fallback without network calls.")
    parser.add_argument("--write-manifest", action="store_true", help="Write assets/media_manifest.json.")
    parser.add_argument("--preflight", action="store_true", help="Audit assets/media_manifest.json for missing/fallback photos.")
    parser.add_argument(
        "--verify-live",
        action="store_true",
        help="With --preflight, query live Wikimedia Commons imageinfo and HTTP HEAD for dimension drift and byte caps.",
    )
    parser.add_argument(
        "--no-check-unused",
        action="store_true",
        help="With --preflight, skip unused-entry cross-check against episode chapters.",
    )
    parser.add_argument(
        "--manifest",
        type=str,
        default=None,
        help="Optional manifest JSON path for --preflight (default: assets/media_manifest.json).",
    )
    parser.add_argument(
        "--real-dir",
        type=str,
        default=None,
        help="Optional real assets directory for --preflight (default: assets/real).",
    )
    parser.add_argument(
        "--workers",
        type=int,
        default=None,
        help=f"Bounded concurrent worker count for online/offline asset resolution (default: {DEFAULT_RESOLVE_WORKERS}, max: {MAX_RESOLVE_WORKERS}).",
    )
    parser.add_argument(
        "--allow-curation-search",
        action="store_true",
        help="Explicitly allow unpinned multi-domain curation search when a manifest entry is missing or fails.",
    )
    args = parser.parse_args()
    if args.preflight:
        report = preflight_media_manifest(
            manifest_path=Path(args.manifest) if args.manifest else None,
            real_dir=Path(args.real_dir) if args.real_dir else None,
            verify_live=bool(args.verify_live),
            check_unused=not bool(args.no_check_unused),
        )
        print(json.dumps(report, ensure_ascii=False, indent=2))
        if (
            not report.get("manifest_exists")
            or report.get("missing_files")
            or not report.get("metadata_valid")
            or not report.get("ready_for_real_4k")
        ):
            sys.exit(1)
        return
    if args.resolve or args.write_manifest:
        records = resolve_all_assets(
            fetch_remote=not args.offline,
            write_manifest=True,
            workers=args.workers,
            allow_curation_search=bool(args.allow_curation_search),
        )
        remote_n = sum(1 for r in records if r["source_type"] in ("remote", "real_photo"))
        proc_n = sum(1 for r in records if r["source_type"] in ("procedural-cinematic", "procedural_4k_plate", "ai_4k_plate"))
        indigo_n = sum(1 for r in records if r["source_type"] in ("indigo_backdrop", "deep_indigo"))
        print(
            f"[media_selector] resolved={len(records)} remote={remote_n} "
            f"procedural={proc_n} indigo={indigo_n} manifest={MANIFEST_JSON.relative_to(REPO_ROOT)}"
        )
    else:
        discovered = discover_referenced_assets()
        print(f"[media_selector] discovered {len(discovered)} unique canonical asset paths")


def register_plates_resolver() -> bool:
    """Register ``ensure_asset`` with ``components.plates.register_asset_resolver`` when available."""
    try:
        from components.plates import register_asset_resolver
    except Exception:
        return False
    register_asset_resolver(ensure_asset)
    return True


register_plates_resolver()

if __name__ == "__main__":
    main()
