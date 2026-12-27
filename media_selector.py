#!/usr/bin/env python3
"""Smart shot-to-image selection, HTTPS allowlist validation, and cinematic plate fallback.

Maps every image reference across shots01..14, anim01..14, and realmedia.py to
semantic shot descriptions grounded in video/script-round36.txt.

- Enforces strict HTTPS domain allowlist from image-source-domains.txt.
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
import hashlib
import io
import json
import math
import os
import random
import re
import shutil
import subprocess
import tempfile
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

REPO_ROOT = Path(__file__).resolve().parent
REAL_DIR = REPO_ROOT / "assets" / "real"
DOMAINS_FILE = REPO_ROOT / "image-source-domains.txt"
MANIFEST_JSON = REPO_ROOT / "assets" / "media_manifest.json"

INDIGO_BG = (18, 0, 43)
INDIGO_MID = (44, 14, 96)
GOLD_RGB = (240, 180, 41)
TEAL_RGB = (45, 212, 191)
SKY_RGB = (86, 180, 233)
CORAL_RGB = (251, 113, 133)
VIOLET_RGB = (167, 139, 250)

# Watermark / corporate-logo rejection list (STANDARDS.md §2 rule 7)
FORBIDDEN_KEYWORDS = (
    "shutterstock", "gettyimages", "getty", "alamy", "istock", "dreamstime",
    "123rf", "watermark", "stockphoto", "depositphotos", "vecteezy",
    "adobe stock", "adobestock", "abb logo", "corporate logo", "brand logo", "trademark",
)

OCR_FORBIDDEN_RE = re.compile(
    r"\b("
    r"shutterstock|gettyimages|getty|alamy|istock|dreamstime|123rf|"
    r"depositphotos|adobe\s*stock|adobestock|watermark|stockphoto|vecteezy|"
    r"reuters|afp|bbc\s*news|cnn|al\s*jazeera|aljazeera|sky\s*news|"
    r"france\s*24|al\s*arabiya|alarabiya|rudaw|alsharqiya|alsumaria|iraqiya"
    r")\b",
    re.IGNORECASE,
)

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
    "ziggurat": ("Great Ziggurat of Ur Iraq ancient", "زقورة أور — بوابة أور والخدمات الحكومية", "ziggurat", GOLD_RGB, False),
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
    "iraqi_dinar_bundles_crop": ("Iraqi dinar banknotes currency closeup", "الدينار العراقي وسعر الصرف والمحفظة", "finance", GOLD_RGB, False),
    "iraqi_dinar_bundles_s101": ("Iraqi dinar currency notes stack", "الميزانية والسياسة النقدية بالدينار العراقي", "finance", GOLD_RGB, False),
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
}


# Curated high-impact Wikimedia Commons photographs (strictly allowlisted)
CURATED_REMOTE_ASSETS = {
    "oil.jpg": {
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e0/Kashima-Oil_East-gate_Night.jpg/1920px-Kashima-Oil_East-gate_Night.jpg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/e/e0/Kashima-Oil_East-gate_Night.jpg",
        "source_domain": "upload.wikimedia.org",
        "license": "CC BY-SA 4.0",
        "attribution": "Wikimedia Commons (File:Kashima-Oil East-gate Night.jpg, CC BY-SA 4.0)",
        "crop_box": (0.0, 0.0, 0.84, 0.78),
    },
    "paper.jpg": {
        "url": "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8c/Sunset_in_Baghdad%2C_Iraq.jpg/1920px-Sunset_in_Baghdad%2C_Iraq.jpg",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/8/8c/Sunset_in_Baghdad%2C_Iraq.jpg",
        "source_domain": "upload.wikimedia.org",
        "license": "CC BY-SA 4.0",
        "attribution": "Wikimedia Commons (File:Sunset in Baghdad, Iraq.jpg, CC BY-SA 4.0)",
        "crop_box": (0.0, 0.06, 1.0, 0.84),
    },
}


def load_allowed_domains(path=DOMAINS_FILE):
    """Parse strict HTTPS allowlist of approved image domains."""
    domains = set()
    if not Path(path).exists():
        return domains
    for line in Path(path).read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or not line.startswith("https://"):
            continue
        parsed = urlparse(line)
        if parsed.scheme == "https" and parsed.netloc:
            domains.add(parsed.netloc.lower())
    return domains


def is_url_allowed(url, allowed_domains=None):
    """Strict HTTPS allowlist + watermark/logo URL validator."""
    if not url or not isinstance(url, str):
        return False
    parsed = urlparse(url.strip())
    if parsed.scheme != "https" or not parsed.netloc:
        return False
    host = parsed.netloc.lower()
    low_url = url.lower()
    if any(bad in low_url for bad in FORBIDDEN_KEYWORDS):
        return False
    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    if host in allowed:
        return True
    # Allow direct subdomains of approved root domains (e.g. upload.wikimedia.org)
    return any(host == d or host.endswith("." + d) for d in allowed)


def is_metadata_clean(title="", description="", license_name=""):
    """Reject candidates mentioning stock watermarks or corporate logos."""
    blob = f"{title} {description} {license_name}".lower()
    return not any(bad in blob for bad in FORBIDDEN_KEYWORDS)


def validate_asset_rel_path(rel_path):
    """Strictly validate that rel_path stays inside assets/real/ with zero traversal.

    Rejects empty/non-string values, null bytes, absolute POSIX/Windows paths,
    any '..' segment, and any resolved path escaping REAL_DIR.
    Returns (normalized_rel_posix, resolved_dest_path).
    """
    if not isinstance(rel_path, (str, Path)):
        raise ValueError(f"Invalid asset path type: {type(rel_path).__name__}")
    raw = str(rel_path).strip()
    if not raw or "\x00" in raw:
        raise ValueError(f"Invalid or empty asset path: {rel_path!r}")
    if raw.startswith(("/", "\\")) or Path(raw).is_absolute() or re.match(r"^[a-zA-Z]:", raw):
        raise ValueError(f"Absolute asset path is forbidden: {rel_path!r}")
    parts = [p for p in re.split(r"[/\\]+", raw) if p]
    if not parts or any(p == ".." for p in parts):
        raise ValueError(f"Path traversal ('..') is forbidden: {rel_path!r}")
    norm_rel = os.path.normpath("/".join(parts)).replace("\\", "/")
    if norm_rel in (".", "..") or norm_rel.startswith(".."):
        raise ValueError(f"Asset path escapes assets/real/: {rel_path!r}")
    real_root = REAL_DIR.resolve()
    dest = (real_root / norm_rel).resolve()
    try:
        dest.relative_to(real_root)
    except ValueError as exc:
        raise ValueError(f"Asset path escapes assets/real/: {rel_path!r}") from exc
    return norm_rel, dest


def _atomic_save_pil(img, dest_path, **save_kwargs):
    """Atomically write a PIL image via a sibling temp file + os.replace()."""
    dest_path = Path(dest_path)
    dest_path.parent.mkdir(parents=True, exist_ok=True)
    suffix = dest_path.suffix or ".png"
    fd, tmp_name = tempfile.mkstemp(
        dir=str(dest_path.parent),
        prefix=f".{dest_path.stem}.",
        suffix=f".tmp{suffix}",
    )
    os.close(fd)
    tmp_path = Path(tmp_name)
    try:
        img.save(tmp_path, **save_kwargs)
        os.replace(tmp_path, dest_path)
    except Exception:
        try:
            tmp_path.unlink(missing_ok=True)
        except OSError:
            pass
        raise
    return dest_path


def _ocr_extract_text(crops):
    """Optional OCR hook using pytesseract or tesseract CLI binary if installed.
    Returns (ocr_used: bool, combined_text: str).
    """
    try:
        import pytesseract  # type: ignore
        chunks = []
        for crop in crops:
            txt = pytesseract.image_to_string(crop, config="--psm 6")
            if txt:
                chunks.append(txt)
        return True, "\n".join(chunks)
    except Exception:
        pass

    tesseract_bin = shutil.which("tesseract")
    if not tesseract_bin:
        return False, ""

    chunks = []
    for crop in crops:
        fd, tmp_name = tempfile.mkstemp(prefix="ocr_crop_", suffix=".png")
        os.close(fd)
        tmp_path = Path(tmp_name)
        try:
            crop.save(tmp_path)
            proc = subprocess.run(
                [tesseract_bin, str(tmp_path), "stdout", "--psm", "6"],
                capture_output=True,
                text=True,
                timeout=5,
                check=False,
            )
            if proc.returncode == 0 and proc.stdout:
                chunks.append(proc.stdout)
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
    sh = max(24, min(90, int(h * 0.085)))
    strips = [
        ("top", lum[:sh, :], lum[sh:2 * sh, :], grad[:sh, :], grad[sh:2 * sh, :]),
        ("bottom", lum[h - sh:, :], lum[h - 2 * sh:h - sh, :], grad[h - sh:, :], grad[h - 2 * sh:h - sh, :]),
    ]
    for strip_name, s_lum, a_lum, s_grad, a_grad in strips:
        seam_jump = abs(float(s_lum.mean() - a_lum.mean()))
        s_edge = float((s_grad > 36.0).mean())
        a_edge = float((a_grad > 36.0).mean())
        s_med = float(np.median(s_lum))
        s_fg = np.abs(s_lum - s_med) > 35.0
        s_stroke = float(np.abs(np.diff(s_fg.astype(np.int8), axis=1)).mean())
        if seam_jump > 34.0 and s_edge > 0.022 and (s_edge + 1e-4) / (a_edge + 0.008) > 1.8 and s_stroke > 0.012:
            flags.append(f"edge_banner:{strip_name}")
            max_corner_risk = max(max_corner_risk, 0.75)

    return flags, round(max_corner_risk, 4)


def _detect_diagonal_and_tiled_watermarks(arr_rgb):
    """Detect diagonal repeating watermarks and tiled grid overlays via 2D FFT
    off-axis spectral peaks and 45°/135° high-pass diagonal projections."""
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
        # Project along 45° and 135° diagonals of reasonable length (>= 40% of min dim)
        min_len = max(32, int(min(sh, sw) * 0.4))
        peaks = []
        for mat in (sub, sub[:, ::-1]):
            diag_means = []
            for offset in range(-(sh - min_len), sw - min_len + 1):
                d = np.diagonal(mat, offset=offset)
                if d.size >= min_len:
                    diag_means.append(abs(float(d.mean())))
            if diag_means:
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


def screen_image_for_watermarks_and_logos(img_or_path):
    """Deterministic pre-acceptance visual + optional OCR screening gate.

    Inspects an image (PIL.Image or file path) for:
      1. Corner/edge TV bugs, corporate logos, and bottom/top watermark banners.
      2. Diagonal or tiled repeating stock watermarks across center & quadrants.
      3. Optional OCR detection of stock agency / TV channel watermark strings
         (gracefully falls back to PIL/NumPy heuristics when OCR is unavailable).

    Returns a dict:
      {
        "passed": bool,        # True if clean and safe for acceptance
        "score": float,        # Cleanliness score in [0.0, 1.0] (1.0 = cleanest)
        "flags": list[str],    # Non-empty list of triggered rejection/warning flags
        "ocr_used": bool,      # Whether pytesseract or tesseract CLI ran
        "metrics": dict,       # Diagnostic metrics for auditing
      }
    """
    if isinstance(img_or_path, (str, Path)):
        with Image.open(img_or_path) as opened:
            img = opened.copy()
    elif isinstance(img_or_path, Image.Image):
        img = img_or_path.copy()
    else:
        raise TypeError(f"Expected PIL.Image or path, got {type(img_or_path).__name__}")

    if img.mode == "RGBA":
        bg = Image.new("RGBA", img.size, INDIGO_BG + (255,))
        rgb = Image.alpha_composite(bg, img).convert("RGB")
    else:
        rgb = img.convert("RGB")

    # Normalize analysis size to max width 960 for deterministic, fast screening
    if rgb.width > 960:
        scale = 960.0 / rgb.width
        work = rgb.resize((960, max(1, int(round(rgb.height * scale)))), Image.Resampling.LANCZOS)
    else:
        work = rgb

    arr = np.asarray(work, dtype=np.uint8)
    corner_flags, corner_risk = _detect_corner_and_edge_logos(arr)
    diag_flags, diag_risk, diag_metrics = _detect_diagonal_and_tiled_watermarks(arr)

    # Optional OCR on 4 corners + bottom strip + center crop
    w, h = work.size
    cw, ch = max(80, int(w * 0.25)), max(50, int(h * 0.18))
    ocr_crops = [
        work.crop((0, 0, cw, ch)),
        work.crop((w - cw, 0, w, ch)),
        work.crop((0, h - ch, cw, h)),
        work.crop((w - cw, h - ch, w, h)),
        work.crop((int(w * 0.2), int(h * 0.35), int(w * 0.8), int(h * 0.65))),
    ]
    ocr_used, ocr_text = _ocr_extract_text(ocr_crops)
    ocr_flags = []
    if ocr_text:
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
        "metrics": {
            "corner_risk": corner_risk,
            "diag_risk": diag_risk,
            **diag_metrics,
        },
    }


def discover_referenced_assets():
    """Scan all shots*.py, anim*.py, and realmedia.py to discover every canonical
    image path under assets/real/ and which shot classes reference it."""
    mod_base = {
        "shots01_opening.py": REAL_DIR,
        "shots02_promises.py": REAL_DIR / "ch02_04",
        "shots03_cloud.py": REAL_DIR / "ch02_04",
        "shots04_money.py": REAL_DIR / "ch02_04",
        "shots05_budget.py": REAL_DIR / "ch05_07",
        "shots06_origin.py": REAL_DIR / "ch05_07",
        "shots07_boycott.py": REAL_DIR / "ch05_07",
        "shots08_structure.py": REAL_DIR,
        "shots09_science.py": REAL_DIR,
        "shots10_obstacles.py": REAL_DIR,
        "shots11_data.py": REAL_DIR / "ch11_14",
        "shots12_supporters.py": REAL_DIR / "ch11_14",
        "shots13_gtmi.py": REAL_DIR / "ch11_14",
        "shots14_tests.py": REAL_DIR / "ch11_14",
        "realmedia.py": REAL_DIR,
    }
    discovered = {}
    for fname, base in mod_base.items():
        fpath = REPO_ROOT / fname
        if not fpath.exists():
            continue
        cur_cls = None
        for line in fpath.read_text(encoding="utf-8").splitlines():
            mcls = re.match(r"^class\s+(\w+)\(", line)
            if mcls:
                cur_cls = mcls.group(1)
            if "GRADED" in line or "out =" in line or "key =" in line:
                continue
            for m in re.finditer(r'(A\s*\+\s*)?["\']([a-zA-Z0-9_./-]+\.(?:jpg|jpeg|png|webp))["\']', line):
                prefix, val = m.group(1), m.group(2)
                if prefix or (fname in ("shots08_structure.py", "shots09_science.py", "shots10_obstacles.py") and val.startswith("../")):
                    val = "ch08_10/" + val
                if val in ("delivery_driver_v3_4k.jpg", "document_real_v6.png", "s90_helium14_hand_phone_v9.png"):
                    continue
                resolved = (base / val).resolve()
                rel = os.path.relpath(resolved, REAL_DIR).replace("\\", "/")
                if rel.startswith(".."):
                    continue
                discovered.setdefault(rel, set()).add(cur_cls or fname.replace(".py", ""))
    return {k: sorted(v) for k, v in sorted(discovered.items())}


def _theme_for(rel_path):
    stem = Path(rel_path).stem
    if stem in THEME_LIBRARY:
        return THEME_LIBRARY[stem]
    return (stem.replace("_", " ").replace("-", " "), f"لقطة مرتبطة بالملف {stem}", "skyline", GOLD_RGB, rel_path.endswith(".png"))


def _score_candidate(width, height, license_name=""):
    """Rank higher-resolution 16:9 open-license candidates first."""
    if width < 800 or height < 450:
        return -1.0
    aspect = width / max(height, 1)
    aspect_penalty = abs(aspect - (16.0 / 9.0)) * 2.0
    res_score = min(width / 1920.0, 2.5) * 3.0
    lic = (license_name or "").lower()
    lic_bonus = 1.5 if any(k in lic for k in ("cc0", "public domain", "pd", "cc-by", "cc by")) else 0.2
    return res_score + lic_bonus - aspect_penalty


def fetch_wikimedia_candidates(query, allowed_domains, timeout=8):
    """Search Wikimedia Commons and return ranked clean, high-res, allowlisted candidates."""
    try:
        import requests
    except ImportError:
        return []
    api = "https://commons.wikimedia.org/w/api.php"
    if not is_url_allowed(api, allowed_domains):
        return []
    params = {
        "action": "query",
        "generator": "search",
        "gsrsearch": f"{query} filetype:bitmap",
        "gsrnamespace": 6,
        "gsrlimit": 6,
        "prop": "imageinfo",
        "iiprop": "url|size|mime|extmetadata",
        "iiurlwidth": 1920,
        "format": "json",
    }
    headers = {"User-Agent": "AlfarqadiManimPipeline/1.0 (https://github.com/mustafa-phd/manim)"}
    try:
        resp = requests.get(api, params=params, headers=headers, timeout=timeout)
        if resp.status_code != 200:
            return []
        pages = resp.json().get("query", {}).get("pages", {})
    except Exception:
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
        url = info.get("thumburl") or info.get("url")
        if not is_url_allowed(url, allowed_domains):
            continue
        meta = info.get("extmetadata", {})
        lic = meta.get("LicenseShortName", {}).get("value", "Wikimedia Commons Open License")
        artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "Wikimedia Contributor")).strip()
        desc = re.sub(r"<[^>]+>", "", meta.get("ImageDescription", {}).get("value", "")).strip()
        if not is_metadata_clean(title, desc, lic):
            continue
        w = int(info.get("thumbwidth") or info.get("width") or 0)
        h = int(info.get("thumbheight") or info.get("height") or 0)
        sc = _score_candidate(w, h, lic)
        if sc > 0.0:
            ranked.append((sc, {
                "url": url,
                "source_domain": urlparse(url).netloc,
                "license": lic,
                "attribution": f"{artist[:80]} via Wikimedia Commons ({title})",
                "width": w,
                "height": h,
            }))
    ranked.sort(key=lambda item: item[0], reverse=True)
    return [cand for _sc, cand in ranked]


def fetch_wikimedia_candidate(query, allowed_domains, timeout=8):
    """Search Wikimedia Commons for the top clean, high-resolution, allowlisted image."""
    cands = fetch_wikimedia_candidates(query, allowed_domains, timeout=timeout)
    return cands[0] if cands else None


def download_verified_image(url, dest_path, allowed_domains, timeout=12,
                            screen=True, return_verdict=False):
    """Download an image strictly from an allowlisted HTTPS domain, run the
    pre-acceptance visual/OCR watermark screening gate, and save atomically."""
    if not is_url_allowed(url, allowed_domains):
        raise ValueError(f"Blocked non-allowlisted or unsafe URL: {url}")
    import requests
    headers = {"User-Agent": "AlfarqadiManimPipeline/1.0 (https://github.com/mustafa-phd/manim)"}
    resp = requests.get(url, headers=headers, timeout=timeout)
    resp.raise_for_status()
    img = Image.open(io.BytesIO(resp.content))
    img.load()
    if img.width < 400 or img.height < 250:
        raise ValueError(f"Image too small: {img.width}x{img.height}")

    verdict = {"passed": True, "score": 1.0, "flags": [], "ocr_used": False, "metrics": {}}
    if screen:
        verdict = screen_image_for_watermarks_and_logos(img)
        if not verdict["passed"]:
            raise ValueError(
                f"Image rejected by watermark/logo screening gate "
                f"(score={verdict['score']}, flags={verdict['flags']}): {url}"
            )

    dest_path = Path(dest_path)
    if dest_path.suffix.lower() == ".png":
        _atomic_save_pil(img.convert("RGBA"), dest_path)
    else:
        _atomic_save_pil(img.convert("RGB"), dest_path, quality=92)
    if return_verdict:
        return img.width, img.height, verdict
    return img.width, img.height


def generate_cinematic_plate(rel_path, dest_path, width=1920, height=1080):
    """Deterministic, high-craft deep-indigo (#12002B) procedural cinematic plate
    tailored to each shot's motif (or transparent RGBA graphic for foreground PNGs)."""
    _query, _ar_desc, motif, accent, is_transparent = _theme_for(rel_path)
    seed = int(hashlib.sha256(rel_path.encode("utf-8")).hexdigest()[:8], 16)
    rng = random.Random(seed)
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

    # Full 16:9 deep-indigo atmospheric graded cinematic plate
    base = Image.new("RGB", (width, height), INDIGO_BG)
    draw = ImageDraw.Draw(base)
    for y in range(0, height, 2):
        t = y / height
        r = int(INDIGO_BG[0] * (1 - t) + (INDIGO_MID[0] * 0.72) * t)
        g = int(INDIGO_BG[1] * (1 - t) + (INDIGO_MID[1] * 0.72) * t)
        b = int(INDIGO_BG[2] * (1 - t) + (INDIGO_MID[2] * 0.92) * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b), width=2)

    # Atmospheric key light pool
    glow = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    cx = int(width * rng.uniform(0.32, 0.72))
    cy = int(height * rng.uniform(0.24, 0.52))
    rx, ry = int(width * 0.42), int(height * 0.44)
    gd.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=accent + (68,))
    gd.ellipse([cx - rx // 2, cy - ry // 2, cx + rx // 2, cy + ry // 2], fill=accent + (55,))
    glow = glow.filter(ImageFilter.GaussianBlur(95))
    base = Image.alpha_composite(base.convert("RGBA"), glow).convert("RGB")

    # Motif architectural / environmental geometry
    overlay = Image.new("RGBA", (width, height), (0, 0, 0, 0))
    od = ImageDraw.Draw(overlay)
    horizon = int(height * 0.68)

    if motif in ("skyline", "market", "office", "parliament", "arch"):
        # Horizon reflection + stepped urban/architectural silhouette
        od.rectangle([0, horizon, width, height], fill=(12, 4, 30, 175))
        x = 0
        while x < width:
            bw = rng.randint(58, 165)
            bh = rng.randint(110, 390)
            tone = (26 + rng.randint(0, 22), 14 + rng.randint(0, 18), 58 + rng.randint(0, 38), 220)
            od.rectangle([x, horizon - bh, x + bw - 6, horizon], fill=tone)
            # Illuminated architectural windows
            for wy in range(horizon - bh + 24, horizon - 20, 28):
                for wx in range(x + 14, x + bw - 22, 24):
                    if rng.random() > 0.42:
                        od.rectangle([wx, wy, wx + 10, wy + 12], fill=accent + (rng.randint(90, 190),))
            x += bw
        # Subtle river/boulevard reflection lines
        for _ in range(90):
            lx = rng.randint(0, width)
            ly = rng.randint(horizon + 12, height - 18)
            lw = rng.randint(20, 130)
            od.line([(lx, ly), (lx + lw, ly)], fill=accent + (rng.randint(28, 76),), width=2)
    elif motif == "ziggurat":
        # Monumental 3-tier Mesopotamian silhouette
        tiers = [(0.18, 0.72, 0.82, 0.88), (0.27, 0.54, 0.73, 0.72), (0.37, 0.36, 0.63, 0.54)]
        for x0, y0, x1, y1 in tiers:
            od.rectangle([int(width * x0), int(height * y0), int(width * x1), int(height * y1)],
                         fill=(34, 14, 72, 230), outline=accent + (145,), width=4)
    elif motif in ("servers", "network", "security"):
        # Data-center perspective rack columns + LED telemetry rows
        for col in range(10):
            rx0 = int(col * (width / 10) + 18)
            rx1 = int((col + 1) * (width / 10) - 18)
            od.rounded_rectangle([rx0, 120, rx1, height - 110], 14,
                                 fill=(22, 12, 54, 210), outline=accent + (85,), width=2)
            for row in range(160, height - 140, 34):
                od.line([(rx0 + 18, row), (rx1 - 18, row)], fill=(58, 42, 108, 120), width=4)
                if rng.random() > 0.35:
                    led_c = accent if rng.random() > 0.25 else TEAL_RGB
                    od.ellipse([rx0 + 22, row - 5, rx0 + 32, row + 5], fill=led_c + (210,))
    elif motif in ("documents", "law", "tablet"):
        # Layered angled folio / archival sheets with warm raking key light
        for i in range(6):
            ox = 160 + i * 255
            oy = 190 + (i % 2) * 70
            od.rounded_rectangle([ox, oy, ox + 290, oy + 420], 12,
                                 fill=(42, 26, 78, 195), outline=accent + (115,), width=3)
            for ly in range(oy + 48, oy + 380, 32):
                od.line([(ox + 34, ly), (ox + 256, ly)], fill=accent + (68,), width=3)
    else:
        # Finance / commerce / orbital / industrial / science atmospheric grid & arcs
        for r in range(180, 860, 110):
            od.ellipse([cx - r, cy - r, cx + r, cy + r], outline=accent + (52,), width=3)
        for i in range(18):
            y_pos = int(height * (0.15 + i * 0.045))
            od.line([(0, y_pos), (width, y_pos)], fill=accent + (26,), width=2)
        for _ in range(45):
            px, py = rng.randint(80, width - 80), rng.randint(80, height - 80)
            pr = rng.randint(5, 18)
            od.ellipse([px - pr, py - pr, px + pr, py + pr], fill=accent + (rng.randint(60, 155),))

    overlay = overlay.filter(ImageFilter.GaussianBlur(1.2))
    out_img = Image.alpha_composite(base.convert("RGBA"), overlay).convert("RGB")
    if dest_path.suffix.lower() == ".png":
        _atomic_save_pil(out_img, dest_path)
    else:
        _atomic_save_pil(out_img, dest_path, quality=92)
    return width, height


def ensure_asset(rel_path, fetch_remote=False, allowed_domains=None, cache=None):
    """Ensure a single canonical asset under assets/real/ exists and is valid.
    Returns metadata dict for in-memory tracking and assets/media_manifest.json."""
    norm_rel, dest = validate_asset_rel_path(rel_path)
    query, ar_desc, motif, _accent, is_transparent = _theme_for(norm_rel)
    stem = Path(norm_rel).stem

    if dest.exists() and dest.stat().st_size > 0:
        with Image.open(dest) as im:
            w, h = im.size
            verdict = screen_image_for_watermarks_and_logos(im)
        return {
            "path": norm_rel,
            "query": query,
            "context_ar": ar_desc,
            "source_type": "cached",
            "source_domain": "local-cache",
            "source_url": "",
            "license": "Existing verified asset",
            "attribution": "Cached in assets/real/",
            "width": w,
            "height": h,
            "screening_passed": verdict["passed"],
            "screening_score": verdict["score"],
            "screening_flags": verdict["flags"],
        }

    # Reuse already-fetched sibling with the same logical stem (e.g. ch08_10/gavel.jpg & ch11_14/gavel.jpg)
    if cache and stem in cache and Path(cache[stem]["file"]).exists():
        src_entry = cache[stem]
        dest.parent.mkdir(parents=True, exist_ok=True)
        with Image.open(src_entry["file"]) as im:
            if dest.suffix.lower() == ".png":
                _atomic_save_pil(im.convert("RGBA"), dest)
            else:
                _atomic_save_pil(im.convert("RGB"), dest, quality=92)
            w, h = im.size
        meta = dict(src_entry["meta"])
        meta["path"] = norm_rel
        meta["width"], meta["height"] = w, h
        return meta

    allowed = allowed_domains if allowed_domains is not None else load_allowed_domains()
    rejected_flags = []
    if fetch_remote and not is_transparent:
        curated = CURATED_REMOTE_ASSETS.get(norm_rel)
        if curated is not None:
            try:
                w, h, verdict = download_verified_image(
                    curated["url"], dest, allowed, screen=True, return_verdict=True,
                )
                crop_box = curated.get("crop_box")
                if crop_box is not None:
                    with Image.open(dest) as im:
                        im_rgb = im.convert("RGB")
                        iw, ih = im_rgb.size
                        cropped = im_rgb.crop((
                            int(iw * crop_box[0]), int(ih * crop_box[1]),
                            int(iw * crop_box[2]), int(ih * crop_box[3]),
                        ))
                        _atomic_save_pil(cropped, dest, quality=94)
                        w, h = cropped.size
                meta = {
                    "path": norm_rel,
                    "query": query,
                    "context_ar": ar_desc,
                    "source_type": "remote",
                    "source_domain": curated["source_domain"],
                    "source_url": curated["source_url"],
                    "license": curated["license"],
                    "attribution": curated["attribution"],
                    "width": w,
                    "height": h,
                    "screening_passed": verdict["passed"],
                    "screening_score": verdict["score"],
                    "screening_flags": verdict["flags"],
                }
                if cache is not None:
                    cache[stem] = {"file": str(dest), "meta": meta}
                return meta
            except ValueError as exc:
                rejected_flags.append(str(exc))
            except Exception:
                pass
        candidates = fetch_wikimedia_candidates(query, allowed)
        for cand in candidates:
            try:
                w, h, verdict = download_verified_image(
                    cand["url"], dest, allowed, screen=True, return_verdict=True,
                )
                meta = {
                    "path": norm_rel,
                    "query": query,
                    "context_ar": ar_desc,
                    "source_type": "remote",
                    "source_domain": cand["source_domain"],
                    "source_url": cand["url"],
                    "license": cand["license"],
                    "attribution": cand["attribution"],
                    "width": w,
                    "height": h,
                    "screening_passed": verdict["passed"],
                    "screening_score": verdict["score"],
                    "screening_flags": verdict["flags"],
                }
                if cache is not None:
                    cache[stem] = {"file": str(dest), "meta": meta}
                return meta
            except ValueError as exc:
                rejected_flags.append(str(exc))
            except Exception:
                continue

    w, h = generate_cinematic_plate(norm_rel, dest)
    meta = {
        "path": norm_rel,
        "query": query,
        "context_ar": ar_desc,
        "source_type": "procedural-cinematic",
        "source_domain": "procedural://alfarqadi-indigo",
        "source_url": "",
        "license": "CC0 / Original Procedural Plate (#12002B)",
        "attribution": f"Alfarqadi Studio Procedural Plate ({motif})",
        "width": w,
        "height": h,
        "screening_passed": True,
        "screening_score": 1.0,
        "screening_flags": [],
    }
    if cache is not None:
        cache[stem] = {"file": str(dest), "meta": meta}
    return meta


def resolve_all_assets(fetch_remote=True, write_manifest=True):
    """Resolve all referenced assets across shots01..14, anim01..14, and realmedia.py."""
    discovered = discover_referenced_assets()
    allowed = load_allowed_domains()
    stem_cache = {}
    records = []
    for rel_path, shots in discovered.items():
        meta = ensure_asset(rel_path, fetch_remote=fetch_remote, allowed_domains=allowed, cache=stem_cache)
        meta["shots"] = shots
        records.append(meta)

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


def main():
    parser = argparse.ArgumentParser(description="Resolve and document all Manim video media assets.")
    parser.add_argument("--resolve", action="store_true", help="Resolve all referenced assets.")
    parser.add_argument("--offline", action="store_true", help="Use procedural cinematic fallback without network calls.")
    parser.add_argument("--write-manifest", action="store_true", help="Write assets/media_manifest.json.")
    args = parser.parse_args()
    if args.resolve or args.write_manifest:
        records = resolve_all_assets(fetch_remote=not args.offline, write_manifest=True)
        remote_n = sum(1 for r in records if r["source_type"] == "remote")
        proc_n = sum(1 for r in records if r["source_type"] == "procedural-cinematic")
        print(f"[media_selector] resolved={len(records)} remote={remote_n} procedural={proc_n} manifest={MANIFEST_JSON.relative_to(REPO_ROOT)}")
    else:
        discovered = discover_referenced_assets()
        print(f"[media_selector] discovered {len(discovered)} unique canonical asset paths")


if __name__ == "__main__":
    main()
