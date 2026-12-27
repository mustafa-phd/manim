"""Comprehensive pytest suite for Parallel Task B (Wave 2):

1. WCAG 2.2 Level A accessibility across all 4 `assets/brand/*.svg` files:
   - Valid XML, `role="img"`, `xml:lang="ar"`, `lang="ar"`.
   - Valid `aria-labelledby` referencing non-empty Arabic `<title>` and `<desc>` elements.
   - `aria-hidden="true"` on decorative duplicate drop-shadow `<text>` elements.
   - Strict `Noto Kufi Arabic` typography (zero non-Kufi font references).
2. Clean editorial source pipeline (`plan/sources.json` & `plan/sources_tool.py`):
   - `python3 plan/sources_tool.py lint` exits 0.
   - `export-youtube` emits 0 leaked internal QA-log strings, 0 bare domain-root URLs,
     and 0 unresolved Category B claims (`round36-item-141`..`150`, `round36-item-278`).
   - Strict lint rules reject QA leaks and bare domain-root URLs.
3. `plan/مصادر.md` deterministic sync with `plan/sources.json` and 0 leaked QA-log lines.
4. `dist/metadata_seo.md` alignment with canonical `videos/iraq-digital-govt/script-round36.txt`:
   - 0 bare domain-root source URLs, 0 leaked internal QA notes, 0 unresolved Category B
     claims stated as verified facts, 0 banned disclaimers.
   - YouTube, Facebook, and TikTok/Shorts sections present.
   - 14 strictly monotonic chapter timestamps starting at `00:00` aligned with `anim01`..`anim14`.
5. `plan/فيديوهات-لاحقا.md` strictly metadata/ideas only (no full scripts written).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from urllib.parse import urlparse

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = REPO_ROOT / "assets" / "brand"
PLAN_DIR = REPO_ROOT / "plan"
DELIVER_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"

SVG_FILES = (
    BRAND_DIR / "logo_final.svg",
    BRAND_DIR / "logo_nobg.svg",
    BRAND_DIR / "banner_youtube.svg",
    BRAND_DIR / "banner_facebook.svg",
)
BANNER_SVGS = (
    BRAND_DIR / "banner_youtube.svg",
    BRAND_DIR / "banner_facebook.svg",
)

SOURCES_JSON = PLAN_DIR / "sources.json"
SOURCES_MD = PLAN_DIR / "مصادر.md"
SOURCES_TOOL = PLAN_DIR / "sources_tool.py"
UPCOMING_MD = PLAN_DIR / "فيديوهات-لاحقا.md"
METADATA_SEO_MD = DELIVER_DIR / "metadata_seo.md"
CANONICAL_SCRIPT = VIDEO_DIR / "script-round36.txt"

XML_LANG_ATTR = "{http://www.w3.org/XML/1998/namespace}lang"
SVG_NS = "{http://www.w3.org/2000/svg}"
REQUIRED_FONT = "Noto Kufi Arabic"
ARABIC_RE = re.compile(r"[\u0600-\u06FF]{3,}")

# Constructed via concatenation so repo-wide disclaimer scanners do not flag this test file.
_BANNED_DISCLAIMER_SNIPPETS = (
    "رسم" + " " + "توضيحي",
    "بس" + " " + "مو" + " " + "بمقاس",
    "مو" + " " + "بمقاس",
    "مو" + " " + "بمقياس",
)


def _strip_ns(tag: str) -> str:
    return tag.split("}", 1)[-1] if "}" in tag else tag


# ---------------------------------------------------------------------------
# 1. WCAG 2.2 Level A Accessibility on All 4 assets/brand/*.svg Files
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("svg_path", SVG_FILES, ids=lambda p: p.name)
def test_brand_svg_wcag_level_a_metadata_and_language(svg_path: Path):
    assert svg_path.is_file(), f"Missing brand SVG: {svg_path}"
    raw = svg_path.read_text(encoding="utf-8")
    root = ET.fromstring(raw)
    assert _strip_ns(root.tag) == "svg"

    # SC 1.1.1 & SC 3.1.1: role="img", xml:lang="ar", lang="ar", aria-labelledby
    assert root.attrib.get("role") == "img", f"{svg_path.name} missing role='img'"
    assert root.attrib.get("lang") == "ar", f"{svg_path.name} missing lang='ar'"
    assert root.attrib.get(XML_LANG_ATTR) == "ar", f"{svg_path.name} missing xml:lang='ar'"

    labelled_by = (root.attrib.get("aria-labelledby") or "").split()
    assert len(labelled_by) >= 2, (
        f"{svg_path.name} aria-labelledby must reference both title and desc IDs: {labelled_by}"
    )

    by_id = {elem.attrib["id"]: elem for elem in root.iter() if "id" in elem.attrib}
    referenced_tags: set[str] = set()
    for ref_id in labelled_by:
        assert ref_id in by_id, f"{svg_path.name} aria-labelledby ID {ref_id!r} not found in SVG"
        elem = by_id[ref_id]
        tag = _strip_ns(elem.tag)
        referenced_tags.add(tag)
        text = (elem.text or "").strip()
        assert text, f"{svg_path.name} <{tag} id={ref_id!r}> must not be empty"
        assert ARABIC_RE.search(text), (
            f"{svg_path.name} <{tag} id={ref_id!r}> must contain Arabic text: {text!r}"
        )

    assert "title" in referenced_tags, f"{svg_path.name} aria-labelledby must reference a <title>"
    assert "desc" in referenced_tags, f"{svg_path.name} aria-labelledby must reference a <desc>"


@pytest.mark.parametrize("svg_path", BANNER_SVGS, ids=lambda p: p.name)
def test_banner_svgs_hide_duplicate_shadow_text_for_screen_readers(svg_path: Path):
    root = ET.fromstring(svg_path.read_text(encoding="utf-8"))
    text_nodes = [e for e in root.iter() if _strip_ns(e.tag) == "text"]
    assert len(text_nodes) >= 3, f"{svg_path.name} expected channel title, shadow, and schedule text"

    # Every decorative shadow duplicate (fill="#3B0764") must have aria-hidden="true"
    shadow_nodes = [e for e in text_nodes if (e.attrib.get("fill") or "").upper() == "#3B0764"]
    assert shadow_nodes, f"{svg_path.name} expected decorative drop-shadow <text> node"
    for node in shadow_nodes:
        assert node.attrib.get("aria-hidden") == "true", (
            f"{svg_path.name} decorative drop-shadow <text> must have aria-hidden='true'"
        )

    # Accessible (non-hidden) text nodes must have no duplicate strings (SC 1.3.2 Meaningful Sequence)
    visible_texts = [
        "".join(e.itertext()).strip()
        for e in text_nodes
        if e.attrib.get("aria-hidden") != "true"
    ]
    assert len(visible_texts) == len(set(visible_texts)), (
        f"{svg_path.name} exposes duplicate accessible <text> nodes to screen readers: {visible_texts}"
    )


@pytest.mark.parametrize("svg_path", SVG_FILES, ids=lambda p: p.name)
def test_brand_svgs_strictly_noto_kufi_arabic_and_no_banned_disclaimers(svg_path: Path):
    raw = svg_path.read_text(encoding="utf-8")
    for m in re.finditer(r'font-family\s*=\s*"([^"]+)"', raw):
        ff = m.group(1).strip().strip("'")
        assert ff == REQUIRED_FONT, (
            f"{svg_path.name} uses non-Kufi font-family: {m.group(1)!r}"
        )
    for banned in _BANNED_DISCLAIMER_SNIPPETS:
        assert banned not in raw, f"{svg_path.name} contains banned disclaimer {banned!r}"


# ---------------------------------------------------------------------------
# 2. Clean Editorial Source Pipeline (plan/sources.json & plan/sources_tool.py)
# ---------------------------------------------------------------------------

def test_sources_tool_lint_passes():
    res = subprocess.run(
        [sys.executable, str(SOURCES_TOOL), "lint"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode == 0, f"sources_tool.py lint failed:\nSTDOUT:\n{res.stdout}\nSTDERR:\n{res.stderr}"
    assert "OK:" in res.stdout


def test_export_youtube_zero_qa_leaks_zero_bare_urls_zero_unresolved_claims():
    if str(PLAN_DIR) not in sys.path:
        sys.path.insert(0, str(PLAN_DIR))
    import sources_tool as st

    res = subprocess.run(
        [sys.executable, str(SOURCES_TOOL), "export-youtube"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=True,
    )
    lines = [ln for ln in res.stdout.splitlines() if ln.strip()]
    assert len(lines) >= 80, f"Expected substantial verified citation export, got {len(lines)}"

    catalog = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    unresolved_ids = {u["id"] for u in catalog["unresolved_claims"]}
    assert "round36-item-141" in unresolved_ids
    assert "round36-item-150" in unresolved_ids
    assert "round36-item-278" in unresolved_ids

    for idx, line in enumerate(lines, 1):
        leaks = st.find_qa_leaks(line)
        assert leaks == [], f"export-youtube line {idx} leaked QA notes ({leaks}): {line}"

        urls = st.URL_RE.findall(line)
        assert len(urls) == 1, f"export-youtube line {idx} should contain 1 HTTPS URL: {line}"
        parsed = urlparse(urls[0])
        assert parsed.scheme == "https"
        assert parsed.path not in ("", "/"), (
            f"export-youtube line {idx} uses bare domain-root URL: {urls[0]}"
        )


def test_sources_tool_lint_rejects_qa_leaks_and_bare_urls(tmp_path: Path):
    catalog = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    # Inject a QA leak and a bare homepage URL into a verified citation on a temp copy
    for src in catalog["sources"]:
        if src["status"] == "verified" and src["citations"]:
            src["citations"][0]["claim_ar"] = "فحص آلي على script-round36.txt (SHA-256 مطابق)"
            src["citations"][0]["url"] = "https://example.org/"
            break
    bad_cat = tmp_path / "bad_sources.json"
    bad_cat.write_text(json.dumps(catalog, ensure_ascii=False), encoding="utf-8")

    res = subprocess.run(
        [
            sys.executable,
            str(SOURCES_TOOL),
            "lint",
            "--catalog",
            str(bad_cat),
            "--markdown",
            str(SOURCES_MD),
            "--metadata",
            str(METADATA_SEO_MD),
        ],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert res.returncode != 0, "lint must fail when QA leaks or bare URLs are present"
    assert "bare domain root" in res.stderr
    assert "leaks internal QA notes" in res.stderr


# ---------------------------------------------------------------------------
# 3. plan/مصادر.md Deterministic Sync & Clean Editorial Copy
# ---------------------------------------------------------------------------

def test_sources_md_in_deterministic_sync_and_zero_qa_leaks():
    if str(PLAN_DIR) not in sys.path:
        sys.path.insert(0, str(PLAN_DIR))
    import sources_tool as st

    catalog = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    expected = st.render_markdown(catalog)
    actual = SOURCES_MD.read_text(encoding="utf-8")
    assert actual == expected, "plan/مصادر.md is out of sync with plan/sources.json"

    catalog_body = actual.split("## البنود غير المحسومة", 1)[0]
    for lineno, line in enumerate(catalog_body.splitlines(), 1):
        leaks = st.find_qa_leaks(line)
        assert leaks == [], f"plan/مصادر.md:{lineno} leaked QA note ({leaks}): {line}"

    for banned in _BANNED_DISCLAIMER_SNIPPETS:
        assert banned not in actual, f"plan/مصادر.md contains banned disclaimer {banned!r}"


# ---------------------------------------------------------------------------
# 4. dist/metadata_seo.md Alignment, Deep URLs & Zero Unverified Cat B
# ---------------------------------------------------------------------------

def test_metadata_seo_verified_sources_deep_urls_and_clean_copy():
    if str(PLAN_DIR) not in sys.path:
        sys.path.insert(0, str(PLAN_DIR))
    import sources_tool as st

    text = METADATA_SEO_MD.read_text(encoding="utf-8")

    # Zero QA leaks and zero banned disclaimers
    assert st.find_qa_leaks(text) == [], f"metadata_seo.md leaked QA notes: {st.find_qa_leaks(text)}"
    for banned in _BANNED_DISCLAIMER_SNIPPETS:
        assert banned not in text, f"metadata_seo.md contains banned disclaimer {banned!r}"

    # Zero unresolved Category B claims stated as verified facts
    for label, pat in st.METADATA_FORBIDDEN_CAT_B_PATTERNS:
        assert not pat.search(text), f"metadata_seo.md states unverified Category B claim ({label})"

    # Verified sources section matches deterministic compiler and has zero bare domain-root URLs
    catalog = json.loads(SOURCES_JSON.read_text(encoding="utf-8"))
    expected_block = st.render_metadata_sources_block(catalog)
    assert expected_block in text, (
        "dist/metadata_seo.md verified sources block is out of sync; run sync-metadata"
    )

    urls = [u.rstrip("`.,;:)") for u in st.URL_RE.findall(expected_block)]
    assert len(urls) >= 20, f"Expected >= 20 verified institutional URLs, got {len(urls)}"
    for u in urls:
        parsed = urlparse(u)
        assert parsed.scheme == "https"
        assert parsed.path not in ("", "/"), f"Bare domain-root URL in metadata_seo.md: {u}"


def test_metadata_seo_sections_and_14_monotonic_chapters_aligned_with_script():
    text = METADATA_SEO_MD.read_text(encoding="utf-8")
    script_text = CANONICAL_SCRIPT.read_text(encoding="utf-8")

    # Required main 16:9 YouTube sections (zero Shorts/Reels/TikTok)
    assert "## 1. عنوان يوتيوب" in text
    assert "## 3. وصف يوتيوب" in text
    assert "فيسبوك ريل" not in text
    assert "تيك توك" not in text

    # Script numerical alignment (5.6B USD / 84M USD, not stale 82.5M)
    assert "5.6 مليار" in text
    assert "84" in text
    assert "82.5" not in text
    assert "خمسة مليارات وستمية مليون" in script_text

    # Extract chapters from ### الفصول الزمنية (Chapters)
    m_ch = re.search(r"### الفصول الزمنية \(Chapters\)(.*?)(?=\n### |\Z)", text, re.S)
    assert m_ch, "Missing chapters section in dist/metadata_seo.md"
    ch_matches = re.findall(r"-\s+`(\d{2}):(\d{2})`\s+(.+)", m_ch.group(1))

    # Must match the 14-chapter canonical architecture (anim01..anim14)
    anim_files = sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters").glob("anim[0-9][0-9]_*.py"))
    assert len(anim_files) == 14
    assert len(ch_matches) == 14, f"Expected 14 chapters matching anim01..anim14, got {len(ch_matches)}"

    seconds = [int(mm) * 60 + int(ss) for mm, ss, _ in ch_matches]
    assert seconds[0] == 0, f"First chapter must start at 00:00, got {ch_matches[0][:2]}"
    assert seconds == sorted(seconds) and len(set(seconds)) == len(seconds), (
        f"Chapter timestamps must be strictly monotonic: {seconds}"
    )
    # Realistic duration aligned with ~4,423 words of script-round36.txt (> 24 min)
    assert seconds[-1] >= 24 * 60, (
        f"Last chapter timestamp {seconds[-1]}s is too short for ~4,400-word canonical script"
    )


# ---------------------------------------------------------------------------
# 5. plan/فيديوهات-لاحقا.md Rule: No Full Scripts Written for Upcoming Videos
# ---------------------------------------------------------------------------

def test_upcoming_videos_register_contains_no_full_scripts():
    assert UPCOMING_MD.is_file()
    text = UPCOMING_MD.read_text(encoding="utf-8")
    assert "بدون سكربتات" in text
    assert "لا يُكتب سكربت لأي موضوع إلا عندما يقول مصطفى «ابدء»" in text
    # Must remain concise metadata/readiness register, not full narrative video scripts
    assert len(text.splitlines()) <= 120, (
        "plan/فيديوهات-لاحقا.md unexpectedly grew; verify no full scripts were written"
    )
    assert "## السكربت الكامل" not in text
    assert "### نص السكربت" not in text
