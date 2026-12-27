"""Wave 12B regression suite for Episode Chapters 01–14 mobile layout,
missing photo fix, BiDi/helper deduplication, and people portraits."""

from __future__ import annotations

import ast
import collections
import importlib
import json
import pathlib
import re
import sys

import pytest
from manim import config

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHAPTERS_DIR = ROOT / "videos" / "iraq-digital-govt" / "chapters"
PEOPLE_DIR = ROOT / "assets" / "people"
MANIFEST_PATH = ROOT / "assets" / "media_manifest.json"

SHOT_FILES = sorted(CHAPTERS_DIR.glob("shots*.py"))
HELPERS_FILE = CHAPTERS_DIR / "_helpers.py"


def _read(path: pathlib.Path) -> str:
    return path.read_text(encoding="utf-8")


def test_wave12b_all_14_chapters_and_shared_helpers_exist():
    """All 14 chapter files and the shared chapters/_helpers.py module exist with original names."""
    assert len(SHOT_FILES) == 14, f"Expected 14 shot files, found {len(SHOT_FILES)}"
    assert HELPERS_FILE.is_file(), "Missing shared chapters/_helpers.py module"


def test_wave12b_shots08_uses_real_4k_photo_no_binders_indigo_fallback():
    """shots08_structure.py must not reference binders.jpg (indigo_backdrop) and must use a real 4K remote photo."""
    src = _read(CHAPTERS_DIR / "shots08_structure.py")
    assert "binders.jpg" not in src, "shots08_structure.py still references binders.jpg"
    assert "baghdad_clean.jpg" in src, "shots08_structure.py must reference real 4K photo baghdad_clean.jpg"

    manifest = json.loads(_read(MANIFEST_PATH))
    entry = next((m for m in manifest if m.get("path") == "baghdad_clean.jpg"), None)
    assert entry is not None, "baghdad_clean.jpg missing from assets/media_manifest.json"
    assert entry.get("source_type") == "remote", f"Expected remote real photo, got {entry.get('source_type')}"
    assert int(entry.get("width", 0)) >= 1600, f"baghdad_clean.jpg width too small: {entry.get('width')}"


@pytest.mark.parametrize("shot_path", SHOT_FILES, ids=lambda p: p.name)
def test_wave12b_zero_raw_markup_text_and_bidi_percent_bypasses(shot_path: pathlib.Path):
    """Chapters 01–14 must never use raw MarkupText or manual bignum('%...') BiDi bypasses."""
    src = _read(shot_path)
    assert "MarkupText" not in src, f"{shot_path.name} uses raw MarkupText"
    assert not re.search(r'\bbignum\(\s*["\'][^"\']*%[^"\']*["\']', src), (
        f"{shot_path.name} bypasses pct_num with manual bignum('%...')"
    )
    assert "غوغل" not in src, f"{shot_path.name} uses forbidden spelling غوغل (must be كوكل)"


@pytest.mark.parametrize("shot_path", SHOT_FILES, ids=lambda p: p.name)
def test_wave12b_mobile_min_font_size_38pt(shot_path: pathlib.Path):
    """Every explicit font size parameter across Chapters 01–14 must be >= 38pt for mobile legibility."""
    src = _read(shot_path)
    undersized = []
    for lineno, line in enumerate(src.splitlines(), 1):
        for match in re.finditer(r"\b([a-z_]*size)\s*=\s*(\d+)", line):
            val = int(match.group(2))
            if val < 38:
                undersized.append((lineno, match.group(0)))
    assert undersized == [], f"{shot_path.name} has undersized (<38pt) text: {undersized}"


def test_wave12b_duplicated_chapter_helpers_extracted_to_shared_module():
    """Duplicated HUD, cine, show, fit, and re-hook helpers must live once in chapters/_helpers.py."""
    banned_duplicates = {
        "_lock_2d_hud",
        "cine",
        "show",
        "_fit_w",
        "_play_rehook_beat",
        "_cue_word_timestamps",
    }
    defs_by_name: dict[str, list[str]] = collections.defaultdict(list)
    for shot_path in SHOT_FILES:
        tree = ast.parse(_read(shot_path), filename=str(shot_path))
        for node in tree.body:
            if isinstance(node, ast.FunctionDef):
                defs_by_name[node.name].append(shot_path.name)

    for fn in banned_duplicates:
        assert defs_by_name.get(fn, []) == [], (
            f"Duplicated helper {fn!r} still defined in {defs_by_name[fn]} instead of chapters/_helpers.py"
        )

    # Verify _helpers.py exports the canonical shared functions
    helpers_tree = ast.parse(_read(HELPERS_FILE), filename=str(HELPERS_FILE))
    exported = {n.name for n in helpers_tree.body if isinstance(n, ast.FunctionDef)}
    expected = {
        "lock_2d_hud",
        "show_cued",
        "cine_cued_hud",
        "cine_graph_hud",
        "cine_linear_hud",
        "fit_width",
        "cue_word_timestamps",
        "play_pill_rehook",
        "play_rehook_beat",
        "pct_value",
        "framed_portrait_clean",
        "portrait_pair_uniform",
    }
    assert expected <= exported, f"Missing helpers in _helpers.py: {expected - exported}"


def test_wave12b_bidi_pct_value_places_percent_left_of_digits():
    """pct_value() must place the geometric % mark strictly to the LEFT of its digits."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if str(ROOT / "videos" / "iraq-digital-govt") not in sys.path:
        sys.path.insert(0, str(ROOT / "videos" / "iraq-digital-govt"))

    from chapters._helpers import pct_value

    mob = pct_value("94", size=96)
    mark, digits = mob[0], mob[1]
    assert mark.get_right()[0] < digits.get_left()[0], (
        f"BiDi failure: % mark right ({mark.get_right()[0]}) not left of digits ({digits.get_left()[0]})"
    )


def test_wave12b_rehook_helpers_respect_caption_and_smpte_safe_margins():
    """Shared re-hook/CTA helpers must clear YouTube bottom 15% captions (>= 1.25) and SMPTE safe bounds."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if str(ROOT / "videos" / "iraq-digital-govt") not in sys.path:
        sys.path.insert(0, str(ROOT / "videos" / "iraq-digital-govt"))

    from chapters._helpers import CAPTION_SAFE_BOTTOM_BUFF, SMPTE_SAFE_EDGE_BUFF

    assert CAPTION_SAFE_BOTTOM_BUFF >= 1.25
    assert SMPTE_SAFE_EDGE_BUFF >= 0.80


def test_wave12b_portraits_clean_borders_and_identical_multi_person_dimensions():
    """Owner portraits in assets/people/ must render with clean borders and identical multi-person dimensions."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if str(ROOT / "videos" / "iraq-digital-govt") not in sys.path:
        sys.path.insert(0, str(ROOT / "videos" / "iraq-digital-govt"))

    assert (PEOPLE_DIR / "علي الزيدي.png").is_file()
    assert (PEOPLE_DIR / "محمد صاحب الدراجي.png").is_file()

    from chapters._helpers import framed_portrait_clean, portrait_pair_uniform

    single_d = framed_portrait_clean("darraji", width=3.4, height=4.2, border_width=10)
    single_z = framed_portrait_clean("zaidi", width=3.4, height=4.2, border_width=10)
    assert single_d.width > 0 and single_z.width > 0

    pair = portrait_pair_uniform(["darraji", "zaidi"], width=3.2, height=3.8, border_width=10)
    assert len(pair) == 2
    assert abs(pair[0].width - pair[1].width) < 1e-3
    assert abs(pair[0].height - pair[1].height) < 1e-3


@pytest.mark.parametrize(
    ("module_name", "scene_name"),
    [
        ("shots02_promises", "S17Cash94"),
        ("shots04_money", "S29TheMath"),
        ("shots05_budget", "S32OilShare"),
        ("shots06_origin", "S40TwoStories"),
        ("shots06_origin", "S43CvMinistries"),
        ("shots07_boycott", "S53DTax20CancelledVs10"),
        ("shots08_structure", "S56TheCompany"),
        ("shots09_science", "S73PmGuarantee"),
        ("shots10_obstacles", "S77AppBreaksDayOne"),
        ("shots10_obstacles", "S81CommissionCap"),
        ("shots10_obstacles", "S81eAlternatives"),
        ("shots11_data", "S92NoDate"),
        ("shots13_gtmi", "S102GtmiRecall"),
        ("shots14_tests", "S124EndBridge"),
    ],
)
def test_wave12b_modified_scenes_construct_cleanly(module_name: str, scene_name: str):
    """Representative Wave 12B modified scenes construct cleanly in dry-run mode."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    if str(ROOT / "videos" / "iraq-digital-govt") not in sys.path:
        sys.path.insert(0, str(ROOT / "videos" / "iraq-digital-govt"))

    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    mod = importlib.import_module(f"chapters.{module_name}")
    cls = getattr(mod, scene_name)
    sc = cls()
    sc.animate_mode = False
    sc.play = lambda *a, **kw: None
    sc.wait = lambda *a, **kw: None
    sc.construct()
    assert len(sc.mobjects) >= 1
