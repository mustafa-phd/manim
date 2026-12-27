"""Automated QC gate enforcing 4K (3840x2160) semantic image backgrounds across all 140 shots.

Verifies:
1. 100% of Scene shot classes across shots01_opening.py .. shots14_tests.py attach an
   image-backed background plate (zero flat/solid-color `stage()` backgrounds).
2. All root-level plate engines (components/plates.py, realmedia.py, shots02_promises.py,
   shots05_budget.py, shots11_data.py, and media_selector.generate_cinematic_plate)
   produce exact 3840x2160 (4K) plates.
3. Zero cross-shot background image duplication across distinct Scene classes.
4. Every discovered asset has an explicit semantic entry in media_selector.THEME_LIBRARY
   and a verified entry in assets/media_manifest.json (screening_passed=True,
   screening_flags=[], plate_width=3840, plate_height=2160, HTTPS allowlist domain).
5. Institutional guardrails: PR #12 S01Hook/S02NoLaw preserved, no IMAGE-SOURCES.md,
   and zero scale disclaimer text.
"""
import ast
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

SHOT_FILES = sorted(REPO_ROOT.glob("shots[0-9][0-9]_*.py"))

# Helper function names that attach an image-backed background plate to a Scene
BG_PLATE_CALLS = {
    "bg",
    "plate",
    "plate2",
    "plate_crop",
    "ext_plate",
    "split",
    "split_rel",
    "split_plate",
    "bleed",
    "side_plate",
    "strip_plate",
    "delivery_driver_plate",
    "_s26_plate",
    "_s49_plate",
    "_s90_hall_plate",
    "app_phone_plate",
    "iraq_pass_phone_plate",
    "container_plate",
    "bg_photo",
    "build_plate_mob",
}

IMAGE_EXT_RE = re.compile(r"^[\w./-]+\.(?:jpg|jpeg|png)$", re.IGNORECASE)
FORBIDDEN_DISCLAIMER = "رسم توضيحي - بس مو بمقاس"


def _iter_scene_classes():
    """Yield (file_path, class_node) for every Scene subclass in shots01..shots14."""
    for path in SHOT_FILES:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                base_names = []
                for b in node.bases:
                    if isinstance(b, ast.Name):
                        base_names.append(b.id)
                    elif isinstance(b, ast.Attribute):
                        base_names.append(b.attr)
                if any("Scene" in name for name in base_names):
                    yield path, node


def _extract_call_names(class_node):
    """Return set of all function/method names called inside a Scene class."""
    names = set()
    for node in ast.walk(class_node):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name):
                names.add(node.func.id)
            elif isinstance(node.func, ast.Attribute):
                names.add(node.func.attr)
    return names


def _extract_bg_image_stems(class_node):
    """Return set of image stems passed as string literals inside a Scene class."""
    stems = set()
    for node in ast.walk(class_node):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            val = node.value.strip()
            if IMAGE_EXT_RE.match(val) and not val.startswith("brand/"):
                # Exclude foreground transparent PNG overlays (e.g. baghdad_bus.png)
                if val.lower().endswith(".png"):
                    continue
                stems.add(Path(val).stem)
    return stems


# ---------------------------------------------------------------------------
# 1. 100% Shot Background Coverage (All 140 Shots)
# ---------------------------------------------------------------------------

def test_all_140_shots_attach_image_backed_background_plate():
    scenes = list(_iter_scene_classes())
    assert len(scenes) == 140, f"Expected 140 shot Scene classes, found {len(scenes)}"

    flat_stage_shots = []
    missing_bg_shots = []

    for path, cls in scenes:
        calls = _extract_call_names(cls)
        if "stage" in calls:
            flat_stage_shots.append(f"{path.name}:{cls.name}")
        if not (calls & BG_PLATE_CALLS):
            missing_bg_shots.append(f"{path.name}:{cls.name}")

    assert flat_stage_shots == [], (
        f"Shots using flat solid-color stage() instead of 4K image plate: {flat_stage_shots}"
    )
    assert missing_bg_shots == [], (
        f"Shots missing any image-backed background plate call: {missing_bg_shots}"
    )


# ---------------------------------------------------------------------------
# 2. Zero Cross-Shot Primary Background Duplication
# ---------------------------------------------------------------------------

def test_zero_cross_shot_background_image_duplication():
    stem_to_shots = defaultdict(list)
    for path, cls in _iter_scene_classes():
        for stem in _extract_bg_image_stems(cls):
            stem_to_shots[stem].append(f"{path.name}:{cls.name}")

    shared = {stem: users for stem, users in stem_to_shots.items() if len(users) > 1}
    assert shared == {}, (
        f"Found {len(shared)} background image stem(s) shared across multiple shots: "
        f"{dict(list(shared.items())[:10])}"
    )


# ---------------------------------------------------------------------------
# 3. Root-Level 4K (3840x2160) Plate Engine Contracts
# ---------------------------------------------------------------------------

def test_all_plate_engines_configured_and_render_at_4k(tmp_path):
    import components.plates as plates
    import media_selector
    import realmedia
    import shots02_promises
    import shots05_budget
    import shots11_data

    assert (plates.DEFAULT_W, plates.DEFAULT_H) == (3840, 2160)
    assert (realmedia.DEFAULT_W, realmedia.DEFAULT_H) == (3840, 2160)
    assert (shots02_promises.W, shots02_promises.H) == (3840, 2160)
    assert (shots05_budget.W, shots05_budget.H) == (3840, 2160)
    assert (shots11_data.W, shots11_data.H) == (3840, 2160)

    # Verify procedural plate generator defaults to 3840x2160
    sample_src = tmp_path / "sample_4k_src.jpg"
    w, h = media_selector.generate_cinematic_plate("s47_parliament_attendance_261.jpg", sample_src)
    assert (w, h) == (3840, 2160)
    with Image.open(sample_src) as im:
        assert im.size == (3840, 2160)

    # Verify components.plates cover_crop + finish_plate_image + build_plate_mob produces exact 3840x2160 on disk
    cache_path = tmp_path / "graded" / "test_4k_plate.jpg"
    raw = Image.open(sample_src).convert("RGB")
    cropped = plates.cover_crop(raw, plates.DEFAULT_W, plates.DEFAULT_H)
    finished = plates.finish_plate_image(
        cropped,
        scrims=(("right", 0.72, 0.58),),
    )
    plates.build_plate_mob(finished, cache_path)
    assert cache_path.exists()
    with Image.open(cache_path) as im:
        assert im.size == (3840, 2160), f"build_plate_mob produced {im.size}, expected (3840, 2160)"


# ---------------------------------------------------------------------------
# 4. Semantic Theme Library & Media Manifest Completeness
# ---------------------------------------------------------------------------

def test_all_discovered_assets_have_semantic_themes_and_4k_manifest_entries():
    import media_selector

    refs = media_selector.discover_referenced_assets()
    assert len(refs) >= 140, f"Expected >= 140 unique referenced assets, got {len(refs)}"

    # Every discovered asset must have an explicit semantic THEME_LIBRARY entry
    missing_themes = []
    for rel in refs:
        stem = Path(rel).stem
        if stem not in media_selector.THEME_LIBRARY:
            missing_themes.append(rel)
        else:
            q, ar_desc, _motif, _accent = media_selector.THEME_LIBRARY[stem][:4]
            assert isinstance(q, str) and q.strip(), f"Empty query for {stem}"
            assert isinstance(ar_desc, str) and ar_desc.strip(), f"Empty Arabic context for {stem}"
    assert missing_themes == [], f"Assets missing explicit THEME_LIBRARY entries: {missing_themes}"

    # Verify assets/media_manifest.json covers every discovered asset cleanly
    manifest_path = REPO_ROOT / "assets" / "media_manifest.json"
    assert manifest_path.exists(), "assets/media_manifest.json is missing"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    by_path = {entry["path"]: entry for entry in manifest}
    allowed = media_selector.load_allowed_domains()

    missing_manifest = [rel for rel in refs if rel not in by_path]
    assert missing_manifest == [], f"Assets missing from media_manifest.json: {missing_manifest[:10]}"

    for rel in refs:
        entry = by_path[rel]
        assert entry.get("screening_passed") is True, f"Screening failed for {rel}: {entry}"
        assert entry.get("screening_flags") == [], f"Screening flags present for {rel}: {entry}"
        if not rel.lower().endswith(".png"):
            assert entry.get("plate_width") == 3840, f"plate_width != 3840 for {rel}: {entry}"
            assert entry.get("plate_height") == 2160, f"plate_height != 2160 for {rel}: {entry}"
        if entry.get("source_type") == "remote":
            url = entry.get("source_url", "")
            assert url.startswith("https://"), f"Non-HTTPS remote URL for {rel}: {url}"
            assert media_selector.is_url_allowed(url, allowed), (
                f"Remote URL not in image-source-domains.txt for {rel}: {url}"
            )


# ---------------------------------------------------------------------------
# 5. Institutional Guardrails (PR #12, No IMAGE-SOURCES.md, Zero Disclaimer)
# ---------------------------------------------------------------------------

def test_pr12_preserved_and_institutional_guardrails():
    # PR #12: S01Hook uses oil.jpg and S02NoLaw uses paper.jpg
    s01_src = (REPO_ROOT / "shots01_opening.py").read_text(encoding="utf-8")
    tree = ast.parse(s01_src)
    classes = {n.name: n for n in tree.body if isinstance(n, ast.ClassDef)}
    assert "oil" in _extract_bg_image_stems(classes["S01Hook"])
    assert "paper" in _extract_bg_image_stems(classes["S02NoLaw"])

    # No IMAGE-SOURCES.md anywhere in repository
    found_image_sources = list(REPO_ROOT.rglob("IMAGE-SOURCES.md"))
    assert found_image_sources == [], f"Forbidden IMAGE-SOURCES.md found: {found_image_sources}"

    # Zero scale disclaimer across shot modules
    offenders = []
    for path in SHOT_FILES:
        if FORBIDDEN_DISCLAIMER in path.read_text(encoding="utf-8"):
            offenders.append(path.name)
    assert offenders == [], f"Forbidden scale disclaimer found in: {offenders}"
