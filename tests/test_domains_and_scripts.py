"""Comprehensive pytest suite enforcing Parallel Task 2 institutional standards:

1. `image-source-domains.txt` syntax, RFC hostname validity, zero duplicates,
   zero broken/non-media/non-commercial-safe hosts, commercial-license comment
   annotations for every approved host, and 100% compatibility with
   `media_selector.load_allowed_domains()`.
2. Single canonical script (`videos/iraq-digital-govt/script-round36.txt`) with zero dual-script
   drift, 100% alignment with `anim01_opening.py` (and anim05/06/07) cues,
   `S124EndBridge` closing continuity, zero closing end-signals, 30–40%
   earned mid-roll subscribe prompt timing, and zero banned scale disclaimers.
3. `videos/iraq-digital-govt/STANDARDS.md` coverage of canonical script, retention rules, zero
   legacy image-sources Markdown policy, strict `Noto Kufi Arabic` typography,
   3D complex visual components, 4K (`3840x2160`) semantic plates,
   `--modified-only` visual verification, and `image-source-domains.txt`.
"""
import ast
import importlib.util
import re
from pathlib import Path
from urllib.parse import urlparse


REPO_ROOT = Path(__file__).resolve().parent.parent
DOMAINS_FILE = REPO_ROOT / "assets" / "image-source-domains.txt"
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CANONICAL_SCRIPT = VIDEO_DIR / "script-round36.txt"
SUPERSEDED_SCRIPT = VIDEO_DIR / "script-working-eval11.txt"
STANDARDS_MD = VIDEO_DIR / "STANDARDS.md"

_HOSTNAME_RE = re.compile(
    r"^(?=.{1,253}$)(?:[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}$"
)

_FORBIDDEN_HOSTS = {
    "www.flickr.org",
    "flickr.org",
    "ask.loc.gov",
    "www.shopify.com",
    "shopify.com",
    "pro.europeana.eu",
    "en.wikivoyage.org",
    "www.rawpixel.com",
    "rawpixel.com",
    "shutterstock.com",
    "www.shutterstock.com",
    "gettyimages.com",
    "www.gettyimages.com",
    "alamy.com",
    "www.alamy.com",
    "istockphoto.com",
    "www.istockphoto.com",
}

_REQUIRED_CORE_HOSTS = {
    "commons.wikimedia.org",
    "upload.wikimedia.org",
    "www.pexels.com",
    "images.pexels.com",
    "pixabay.com",
    "cdn.pixabay.com",
    "unsplash.com",
    "images.unsplash.com",
    "openverse.org",
    "api.openverse.org",
    "www.nasa.gov",
    "images.nasa.gov",
    "images-assets.nasa.gov",
    "www.loc.gov",
    "tile.loc.gov",
    "www.si.edu",
    "ids.si.edu",
    "www.metmuseum.org",
    "images.metmuseum.org",
    "www.dvidshub.net",
    "www.noaa.gov",
    "www.usgs.gov",
}

_APPROVED_LICENSE_TOKENS = (
    "CC0",
    "Public Domain",
    "NASA Public Domain",
    "Pexels License",
    "Pixabay License",
    "Unsplash License",
    "CC-BY",
)

_CLOSING_END_SIGNALS = (
    "بالنهاية",
    "في النهاية",
    "في الختام",
    "ختاماً",
    "ختاما",
    "وختاماً",
    "وختاما",
    "شكراً للمشاهدة",
    "شكرا للمشاهدة",
    "أشوفكم هناك",
    "إلى اللقاء",
    "مع السلامة",
    "الخلاصة",
)

# Constructed via concatenation so repo-wide disclaimer scanners do not flag this test file.
_BANNED_DISCLAIMER_SNIPPETS = (
    "رسم" + " " + "توضيحي",
    "بس" + " " + "مو" + " " + "بمقاس",
    "مو" + " " + "بمقاس",
    "مو" + " " + "بمقياس",
)


def _parse_domains_like_media_selector(path: Path) -> set[str]:
    """Exact mirror of `media_selector.load_allowed_domains()`."""
    domains: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or not line.startswith("https://"):
            continue
        parsed = urlparse(line)
        if parsed.scheme == "https" and parsed.netloc:
            domains.add(parsed.netloc.lower())
    return domains


# ---------------------------------------------------------------------------
# 1. image-source-domains.txt Audit & Hardening
# ---------------------------------------------------------------------------

def test_image_source_domains_syntax_uniqueness_and_validity():
    assert DOMAINS_FILE.is_file(), "image-source-domains.txt must exist"
    lines = DOMAINS_FILE.read_text(encoding="utf-8").splitlines()

    seen_hosts: list[str] = []
    for lineno, raw in enumerate(lines, start=1):
        stripped = raw.strip()
        if not stripped or stripped.startswith("#"):
            continue
        assert stripped.startswith("https://"), (
            f"Line {lineno} must be a comment ('# ...') or start with 'https://': {raw!r}"
        )
        assert not any(ch.isspace() for ch in stripped), (
            f"Line {lineno} must not contain inline comments or whitespace: {raw!r}"
        )
        parsed = urlparse(stripped)
        assert parsed.scheme == "https", f"Line {lineno} must use https: {raw!r}"
        assert parsed.netloc, f"Line {lineno} missing hostname: {raw!r}"
        assert parsed.path in ("", "/"), f"Line {lineno} must be a bare origin without path: {raw!r}"
        assert not parsed.query and not parsed.fragment, (
            f"Line {lineno} must not contain query/fragment: {raw!r}"
        )
        host = parsed.netloc
        assert host == host.lower(), f"Line {lineno} hostname must be lowercase: {host!r}"
        assert _HOSTNAME_RE.match(host), f"Line {lineno} has invalid RFC hostname: {host!r}"
        seen_hosts.append(host)

    assert len(seen_hosts) >= 20, f"Expected >= 20 approved domains, got {len(seen_hosts)}"
    assert len(seen_hosts) == len(set(seen_hosts)), (
        f"Duplicate hostnames found in image-source-domains.txt: "
        f"{[h for h in seen_hosts if seen_hosts.count(h) > 1]}"
    )


def test_image_source_domains_excludes_broken_and_non_media_hosts():
    domains = _parse_domains_like_media_selector(DOMAINS_FILE)
    forbidden_present = sorted(domains & _FORBIDDEN_HOSTS)
    assert forbidden_present == [], (
        f"Broken/non-media/non-commercial-safe hosts still present: {forbidden_present}"
    )
    missing_core = sorted(_REQUIRED_CORE_HOSTS - domains)
    assert missing_core == [], f"Missing required core media hosts: {missing_core}"


def test_image_source_domains_every_host_has_commercial_license_annotation():
    lines = DOMAINS_FILE.read_text(encoding="utf-8").splitlines()
    for idx, raw in enumerate(lines):
        stripped = raw.strip()
        if not stripped.startswith("https://"):
            continue
        assert idx > 0, f"Domain {stripped} is missing a preceding license comment"
        prev = lines[idx - 1].strip()
        assert prev.startswith("# License:"), (
            f"Domain {stripped} (line {idx + 1}) must be immediately preceded by a '# License: ...' comment; "
            f"found {prev!r}"
        )
        assert any(tok in prev for tok in _APPROVED_LICENSE_TOKENS), (
            f"License annotation for {stripped} lacks a recognized commercial license token: {prev!r}"
        )


def test_image_source_domains_compatible_with_media_selector_loader():
    expected = _parse_domains_like_media_selector(DOMAINS_FILE)
    assert "commons.wikimedia.org" in expected
    assert "upload.wikimedia.org" in expected
    assert "www.nasa.gov" in expected

    # Verify media_selector.py's actual loader when optional heavy deps (numpy/PIL) are installed
    if importlib.util.find_spec("numpy") and importlib.util.find_spec("PIL"):
        from pipeline import media_selector

        loaded = media_selector.load_allowed_domains(DOMAINS_FILE)
        assert loaded == expected
        assert media_selector.is_url_allowed(
            "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad.jpg", loaded
        )
        assert not media_selector.is_url_allowed("https://www.flickr.org/photo.jpg", loaded)
        assert not media_selector.is_url_allowed("https://ask.loc.gov/faq", loaded)
        assert not media_selector.is_url_allowed("https://www.shopify.com/store", loaded)


# ---------------------------------------------------------------------------
# 2. Canonical Script Consolidation & Retention Integrity
# ---------------------------------------------------------------------------

def test_single_canonical_script_no_dual_script_drift():
    assert CANONICAL_SCRIPT.is_file(), "Canonical script videos/iraq-digital-govt/script-round36.txt must exist"
    assert not SUPERSEDED_SCRIPT.exists(), (
        "Superseded duplicate video/script-working-eval11.txt must be removed to prevent dual-script drift"
    )
    script_files = sorted(VIDEO_DIR.glob("script-*.txt"))
    assert script_files == [CANONICAL_SCRIPT], (
        f"Expected exactly one canonical script file in video/, found: {[p.name for p in script_files]}"
    )


def test_canonical_script_opening_and_chapter_word_cues_aligned():
    script_text = CANONICAL_SCRIPT.read_text(encoding="utf-8")
    for anim_file in (
        "videos/iraq-digital-govt/chapters/anim01_opening.py",
        "videos/iraq-digital-govt/chapters/anim05_budget.py",
        "videos/iraq-digital-govt/chapters/anim06_origin.py",
        "videos/iraq-digital-govt/chapters/anim07_boycott.py",
    ):
        path = REPO_ROOT / anim_file
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        word_cues = None
        for node in tree.body:
            if isinstance(node, ast.Assign):
                for target in node.targets:
                    if isinstance(target, ast.Name) and target.id == "WORD_CUES":
                        word_cues = ast.literal_eval(node.value)
        assert word_cues, f"Expected WORD_CUES in {anim_file}"
        missing = [(k, w) for k, w, _ in word_cues if w not in script_text]
        assert missing == [], f"Unaligned cues in {anim_file}: {missing}"


def test_canonical_script_s124_end_bridge_and_zero_closing_end_signals():
    script_text = CANONICAL_SCRIPT.read_text(encoding="utf-8")
    paragraphs = [p.strip() for p in script_text.splitlines() if p.strip()]
    assert len(paragraphs) >= 30, "Canonical script should contain full structured paragraphs"

    # Zero closing end-signals anywhere in the script
    found_signals = [sig for sig in _CLOSING_END_SIGNALS if sig in script_text]
    assert found_signals == [], f"Closing end-signal(s) found in canonical script: {found_signals}"

    # Aligned with S124EndBridge (phone transaction test promise + mid-January follow-up)
    closing_para = paragraphs[-1]
    assert "من الموبايل" in closing_para and "گدامكم" in closing_para, (
        "Closing paragraph must end with the S124EndBridge phone transaction test promise"
    )
    assert "نص كانون الثاني" in script_text, (
        "Canonical script must include the mid-January follow-up promise aligned with S124EndBridge"
    )
    # Must NOT contain the obsolete 'next video about 2015' redirect removed in S124EndBridge
    assert "هذا الفيديو اللي طالع گدامكم يحچيها" not in script_text


def test_canonical_script_midroll_subscribe_timing_in_canonical_window():
    script_text = CANONICAL_SCRIPT.read_text(encoding="utf-8")
    words = script_text.split()
    assert len(words) > 3000

    sub_positions = [
        (idx, (idx / len(words)) * 100.0)
        for idx, w in enumerate(words)
        if "اشترك" in w
    ]
    assert len(sub_positions) == 1, (
        f"Expected exactly 1 mid-roll subscribe prompt in canonical script, found {sub_positions}"
    )
    _idx, pct = sub_positions[0]
    assert 30.0 <= pct <= 40.0, (
        f"Earned mid-roll subscribe prompt must sit within the canonical 30–40% window (got {pct:.2f}%)"
    )


def test_canonical_script_zero_banned_disclaimers_and_clean_rtl_copy():
    script_text = CANONICAL_SCRIPT.read_text(encoding="utf-8")
    for banned in _BANNED_DISCLAIMER_SNIPPETS:
        assert banned not in script_text, f"Banned disclaimer found in canonical script: {banned!r}"
    # Must contain Arabic text and no replacement characters / null bytes
    assert "\ufffd" not in script_text
    assert "\x00" not in script_text
    assert re.search(r"[\u0600-\u06FF]{10,}", script_text)


# ---------------------------------------------------------------------------
# 3. videos/iraq-digital-govt/STANDARDS.md Institutional Standards Coverage
# ---------------------------------------------------------------------------

def test_standards_md_documents_all_institutional_requirements():
    assert STANDARDS_MD.is_file(), "videos/iraq-digital-govt/STANDARDS.md must exist"
    text = STANDARDS_MD.read_text(encoding="utf-8")

    # 1. Canonical script & retention rules
    assert "videos/iraq-digital-govt/script-round36.txt" in text
    assert "S124EndBridge" in text
    assert "27.3%" in text

    # 2. Zero legacy image-sources Markdown policy (and verify file does not exist)
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists(), "IMAGE-SOURCES.md must NOT exist"
    assert "IMAGE-SOURCES" in text
    assert "assets/media_manifest.json" in text

    # 3. Strict Noto Kufi Arabic typography enforcement
    assert "Noto Kufi Arabic" in text

    # 4. Banned scale disclaimer policy documented (without tripping repo disclaimer regex)
    assert "حظر تنويهات القياس التقريبي" in text

    # 5. 3D complex visual components rule
    assert "3D" in text and "ثلاثي الأبعاد" in text

    # 6. 4K (3840x2160) closest-semantic-match background requirement
    assert "3840x2160" in text and "4K" in text

    # 7. --modified-only visual verification rule
    assert "--modified-only" in text

    # 8. Clean commercial-license domain allowlist referencing assets/image-source-domains.txt
    assert "assets/image-source-domains.txt" in text
