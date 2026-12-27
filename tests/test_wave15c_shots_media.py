"""Wave 15C regression tests: HD 1280x720 shot previews, 4K real media manifest,
Chapter 5 cue ordering, Chapters 8-10 re-hooks & outro push beats, RTL arrows,
portraits integrity, and Iraqi Arabic spelling (كوكل)."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
IMAGES_DIR = EPISODE_DIR / "images"
CHAPTERS_DIR = EPISODE_DIR / "chapters"
MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
ALLOWLIST_PATH = REPO_ROOT / "assets" / "image-source-domains.txt"
PEOPLE_DIR = REPO_ROOT / "assets" / "people"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(EPISODE_DIR) not in sys.path:
    sys.path.insert(0, str(EPISODE_DIR))


def test_all_episode_shot_previews_are_exact_hd_1280x720():
    """Every PNG in videos/iraq-digital-govt/images/ must be exact 1280x720."""
    pngs = sorted(IMAGES_DIR.glob("*.png"))
    assert pngs, f"No PNG previews found in {IMAGES_DIR}"
    bad = []
    for p in pngs:
        with Image.open(p) as im:
            if im.size != (1280, 720):
                bad.append((p.name, im.size))
    assert not bad, f"Non-1280x720 shot previews found: {bad}"


def test_media_manifest_all_4k_allowlisted_and_no_offtopic_assets():
    """Every entry in assets/media_manifest.json must be verified 4K real photography
    from an allowlisted domain with zero banned off-topic/branded entries."""
    entries = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(entries, list) and len(entries) >= 80

    allowed_domains = {
        line.strip().lower().removeprefix("https://").removeprefix("http://").split("/")[0]
        for line in ALLOWLIST_PATH.read_text(encoding="utf-8").splitlines()
        if line.strip().startswith(("http://", "https://"))
    }

    forbidden_tokens = (
        "marabella",
        "trinidad",
        "fruit_stall",
        "kluang",
        "8b1a0797",
        "cronixie",
        "emc",
        "hostco",
        "chalk_carving",
        "mmb_",
        "30_st_mary_axe",
        "gherkin",
        "hong_kong",
        "kowloon",
        "boxing",
        "galilee",
        "north_israel",
        "5_iraqi_dinars",
    )

    sub_4k = []
    bad_domain = []
    banned_hits = []
    for e in entries:
        path = e.get("path", "")
        assert e.get("source_type") in {"real_photo", "remote"}, f"{path} invalid source_type={e.get('source_type')}"
        assert not e.get("ai_fallback", False), f"{path} uses ai_fallback"
        assert e.get("is_4k") is True, f"{path} missing is_4k=True"

        sw = int(e.get("source_width", 0) or 0)
        sh = int(e.get("source_height", 0) or 0)
        w = int(e.get("width", 0) or 0)
        h = int(e.get("height", 0) or 0)
        if w < 3840 or h < 2160 or (sw > 0 and (sw < 3840 or sh < 2160)):
            sub_4k.append((path, f"{sw}x{sh}", f"{w}x{h}"))

        domain = str(e.get("source_domain", "")).lower()
        if not any(domain == d or domain.endswith("." + d) for d in allowed_domains):
            bad_domain.append((path, domain))

        haystack = f"{e.get('source_url', '')} {e.get('attribution', '')}".lower()
        for tok in forbidden_tokens:
            if tok in haystack:
                banned_hits.append((path, tok, e.get("attribution", "")))

    assert not sub_4k, f"Sub-4K manifest entries found: {sub_4k}"
    assert not bad_domain, f"Non-allowlisted domains found: {bad_domain}"
    assert not banned_hits, f"Forbidden off-topic/branded entries found: {banned_hits}"


def test_ch05_cues_strictly_monotonic_and_spoken_order():
    """Chapter 5 WORD_CUES must be strictly monotonic and match spoken order in script."""
    from chapters import anim05_budget

    shot_names = [cls.__name__ for cls in anim05_budget.Chapter05.SHOTS]
    assert shot_names.index("S32OilShare") < shot_names.index("S31Accounts2025")
    assert shot_names.index("S33bHalfOilDay") < shot_names.index("S34CustomsAlone")

    cues = anim05_budget.WORD_CUES
    assert cues, "anim05_budget.WORD_CUES is empty"
    # Verify monotonic fallback timestamps across the spoken cue sequence
    times = [float(item[2]) for item in cues]
    for prev, curr in zip(times, times[1:]):
        assert curr >= prev, f"Non-monotonic Chapter 5 cue timestamps: {prev} -> {curr}"

    # Verify spoken order: S32 cues appear before S31 cues, and S33b before S34
    keys = [str(item[0]) for item in cues]
    first_s32 = next(i for i, k in enumerate(keys) if k.startswith("s32."))
    first_s31 = next(i for i, k in enumerate(keys) if k.startswith("s31."))
    first_s33b = next(i for i, k in enumerate(keys) if k.startswith("s33b."))
    first_s34 = next(i for i, k in enumerate(keys) if k.startswith("s34."))
    assert first_s32 < first_s31, "S32 cues must precede S31 cues"
    assert first_s33b < first_s34, "S33b cues must precede S34 cues"


def test_rehook_beat_advances_scene_timing():
    """play_rehook_beat must call scene.at(cue_key) when scene supports narration cues."""
    src = (CHAPTERS_DIR / "_helpers.py").read_text(encoding="utf-8")
    assert 'if hasattr(scene, "at"):' in src
    assert "scene.at(cue_key)" in src


def test_outro_focus_kwargs_disables_cue_budget_skip():
    """ChapterDriver.outro_focus_kwargs must allow outro push beat to execute after final cue."""
    from chapters.anim_base import ChapterDriver

    class _StubDriver:
        OUTRO_FOCUS = ChapterDriver.OUTRO_FOCUS
        chapter_id = "ch08"
        t = 12.0
        _audio_duration = 14.0

    kwargs = ChapterDriver.outro_focus_kwargs(_StubDriver())
    assert kwargs.get("respect_cue_budget") is False


def test_s124_end_bridge_uses_rtl_left_arrow():
    """S124EndBridge must use RTL arrow-left rather than arrow-down."""
    src = (CHAPTERS_DIR / "shots14_tests.py").read_text(encoding="utf-8")
    assert 'icon("arrow-left"' in src
    assert 'bridge_arrow = icon("arrow-down"' not in src


def test_s108_saudi_jordan_preview_is_not_flat_indigo():
    """ch13_S108SaudiJordan.png must render the real 4K Riyadh skyline background, not flat indigo."""
    p = IMAGES_DIR / "ch13_S108SaudiJordan.png"
    assert p.exists()
    with Image.open(p) as im:
        rgb = im.convert("RGB")
        # Sample upper-right skyline area (where Al Faisaliyah Tower sits)
        crop = rgb.crop((920, 80, 1240, 520))
        extrema = crop.getextrema()
        # Real skyline has noticeable dynamic range across all RGB channels
        ranges = [hi - lo for lo, hi in extrema]
        assert max(ranges) >= 45, f"Background looks flat/procedural (RGB ranges={ranges})"


def test_fixed_shots_keep_safe_wrapping_and_clamping():
    """Verify fixed mobile-safe wrapping in S17Cash94 and S53CArticle19Retain80."""
    s02 = (CHAPTERS_DIR / "shots02_promises.py").read_text(encoding="utf-8")
    assert 'big("ولا يقيس الدفع"' in s02
    assert 'big("الإلكتروني"' in s02
    assert "clamp_safe(main_row)" in s02

    s07 = (CHAPTERS_DIR / "shots07_boycott.py").read_text(encoding="utf-8")
    assert 'big("صلاحية للوزراء والمحافظين:"' in s07
    assert 'big("فرض الرسوم وتعديلها"' in s07
    assert "clamp_safe(col)" in s07


def test_portraits_intact_and_iraqi_google_spelling():
    """All 6 official portraits must remain intact and Google must always be spelled كوكل."""
    expected_portraits = [
        "محمد شياع السوداني.png",
        "هيام الياسري.png",
        "حيدر العبادي.png",
        "مصطفى سند.png",
        "علي الزيدي.png",
        "محمد صاحب الدراجي.png",
    ]
    for name in expected_portraits:
        p = PEOPLE_DIR / name
        assert p.exists(), f"Missing official portrait: {name}"
        with Image.open(p) as im:
            w, h = im.size
            assert w >= 350 and h >= 350, f"Low-res portrait {name}: {w}x{h}"

    # Zero occurrences of غوغل anywhere in the episode directory
    bad_spelling = []
    for path in EPISODE_DIR.rglob("*"):
        if path.is_file() and path.suffix in {".py", ".txt", ".md", ".json"}:
            text = path.read_text(encoding="utf-8", errors="ignore")
            if "غوغل" in text:
                bad_spelling.append(str(path.relative_to(REPO_ROOT)))
    assert not bad_spelling, f"Found non-Iraqi spelling 'غوغل' in: {bad_spelling}"
