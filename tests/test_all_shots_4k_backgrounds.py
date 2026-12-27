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

SHOT_FILES = sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters").glob("shots[0-9][0-9]_*.py"))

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
FORBIDDEN_DISCLAIMER = "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - \u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"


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


def _eval_str_expr(node, const_map):
    """Evaluate string literals, module string constants, and string concatenation (+)."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.strip()
    if isinstance(node, ast.Name) and node.id in const_map:
        return const_map[node.id]
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        left = _eval_str_expr(node.left, const_map)
        right = _eval_str_expr(node.right, const_map)
        if left is not None and right is not None:
            return (left + right).strip()
    return None


def _extract_bg_stems_from_ast(node, const_map=None):
    """Return set of background image stems from literals/constants in an AST node."""
    const_map = const_map or {}
    stems = set()
    for sub in ast.walk(node):
        val = None
        if isinstance(sub, ast.Constant) and isinstance(sub.value, str):
            val = sub.value.strip()
        elif isinstance(sub, ast.Name) and sub.id in const_map:
            val = const_map[sub.id]
        elif isinstance(sub, ast.BinOp) and isinstance(sub.op, ast.Add):
            val = _eval_str_expr(sub, const_map)
        if not val:
            continue
        if IMAGE_EXT_RE.match(val) and not val.startswith(("brand/", "assets/brand/")):
            # Exclude foreground transparent PNG overlays (e.g. baghdad_bus.png)
            if val.lower().endswith(".png"):
                continue
            stems.add(Path(val).stem)
    return stems


def _extract_bg_image_stems(class_node):
    """Return set of image stems passed as string literals inside a Scene class."""
    return _extract_bg_stems_from_ast(class_node)


def _collect_module_string_constants(tree):
    """Collect module-level `NAME = "path.jpg"` string constants."""
    consts = {}
    for stmt in tree.body:
        if isinstance(stmt, ast.Assign):
            val = _eval_str_expr(stmt.value, consts)
            if val is not None:
                for tgt in stmt.targets:
                    if isinstance(tgt, ast.Name):
                        consts[tgt.id] = val
    return consts


def _build_bg_helper_stems(tree, external_helpers=None):
    """Map module-level helper functions to the background image stems they resolve."""
    consts = _collect_module_string_constants(tree)
    func_defs = {
        node.name: node
        for node in tree.body
        if isinstance(node, ast.FunctionDef)
    }
    direct = {name: _extract_bg_stems_from_ast(fn, consts) for name, fn in func_defs.items()}
    helper_map = {k: set(v) for k, v in (external_helpers or {}).items()}
    helper_map.update(direct)

    # Fixed-point propagation across helper-calls-helper chains
    changed = True
    while changed:
        changed = False
        for name, fn in func_defs.items():
            for called in _extract_call_names(fn):
                if called in helper_map and helper_map[called]:
                    before = len(helper_map[name])
                    helper_map[name].update(helper_map[called])
                    if len(helper_map[name]) > before:
                        changed = True
    return consts, helper_map


def _find_duplicate_backgrounds(shot_files=SHOT_FILES, realmedia_path=REPO_ROOT / "pipeline" / "realmedia.py"):
    """Detect both direct AND helper-indirected cross-shot background duplicates.

    Resolves:
      1. Direct background image literals / constants passed to `BG_PLATE_CALLS`.
      2. Module-local and `realmedia.py` helper functions called inside a Scene class
         (e.g. `delivery_driver_plate()`, `_s26_plate()`, `_s49_plate()`, custom helpers)
         so helper-indirected background reuse cannot evade duplicate detection.
      3. Excludes foreground overlay helpers (`photo_obj`, `domino`, `_cash_blend`, `.png`).
    """
    external_helpers = {}
    if realmedia_path is not None and Path(realmedia_path).is_file():
        rm_tree = ast.parse(Path(realmedia_path).read_text(encoding="utf-8"), filename=str(realmedia_path))
        _, rm_helpers = _build_bg_helper_stems(rm_tree)
        external_helpers.update(rm_helpers)

    sig_to_shots = defaultdict(list)
    for path in shot_files:
        p = Path(path)
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        consts, helper_map = _build_bg_helper_stems(tree, external_helpers=external_helpers)

        for node in tree.body:
            if not isinstance(node, ast.ClassDef):
                continue
            base_names = [
                b.id if isinstance(b, ast.Name) else b.attr
                for b in node.bases
                if isinstance(b, (ast.Name, ast.Attribute))
            ]
            if not any("Scene" in name for name in base_names):
                continue

            resolved_bg = set()
            for call in ast.walk(node):
                if not isinstance(call, ast.Call):
                    continue
                if isinstance(call.func, ast.Name):
                    fname = call.func.id
                elif isinstance(call.func, ast.Attribute):
                    fname = call.func.attr
                else:
                    continue

                is_bg_call = (fname in BG_PLATE_CALLS) or (
                    fname in helper_map and helper_map[fname] and "cash" not in fname and "domino" not in fname
                )
                if not is_bg_call:
                    continue

                # Direct arguments passed to the background plate call
                for arg in list(call.args) + [kw.value for kw in call.keywords]:
                    val = _eval_str_expr(arg, consts)
                    if val and IMAGE_EXT_RE.match(val) and not val.startswith(("brand/", "assets/brand/")) and not val.lower().endswith(".png"):
                        resolved_bg.add(Path(val).stem)
                # Indirect stems resolved inside the called background helper
                if fname in helper_map and helper_map[fname]:
                    resolved_bg.update(helper_map[fname])

            if resolved_bg:
                sig = tuple(sorted(resolved_bg))
                sig_to_shots[sig].append(f"{p.name}:{node.name}")

    return {sig: users for sig, users in sig_to_shots.items() if len(users) > 1}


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
# 2. Zero Cross-Shot Primary Background Duplication (Direct + Helper-Indirected)
# ---------------------------------------------------------------------------

def test_zero_cross_shot_background_image_duplication():
    # 1. Direct literal check across all 140 shots
    stem_to_shots = defaultdict(list)
    for path, cls in _iter_scene_classes():
        for stem in _extract_bg_image_stems(cls):
            stem_to_shots[stem].append(f"{path.name}:{cls.name}")

    shared_direct = {stem: users for stem, users in stem_to_shots.items() if len(users) > 1}
    assert shared_direct == {}, (
        f"Found {len(shared_direct)} direct background image stem(s) shared across multiple shots: "
        f"{dict(list(shared_direct.items())[:10])}"
    )

    # 2. Helper-indirected background duplicate check across all 140 shots
    shared_indirect = _find_duplicate_backgrounds(SHOT_FILES)
    assert shared_indirect == {}, (
        f"Found {len(shared_indirect)} helper-indirected background duplicate(s) across shots: "
        f"{dict(list(shared_indirect.items())[:10])}"
    )


def test_helper_indirected_background_duplicate_detector_catches_indirect_duplicates(tmp_path):
    """Prove that helper-indirected background reuse (with zero direct string literals
    inside the Scene classes) is deterministically caught as a duplicate."""
    synth_shots = tmp_path / "shots99_synthetic.py"
    synth_shots.write_text(
        'SHARED_IMG = "ch02_04/servers_corridor.jpg"\n'
        "def _custom_bg_helper():\n"
        "    return plate(SHARED_IMG)\n\n"
        "class SAlpha(Scene):\n"
        "    def construct(self):\n"
        "        p = _custom_bg_helper()\n\n"
        "class SBeta(Scene):\n"
        "    def construct(self):\n"
        "        p = _custom_bg_helper()\n",
        encoding="utf-8",
    )
    dupes = _find_duplicate_backgrounds([synth_shots], realmedia_path=None)
    assert ("servers_corridor",) in dupes
    assert set(dupes[("servers_corridor",)]) == {
        "shots99_synthetic.py:SAlpha",
        "shots99_synthetic.py:SBeta",
    }


def test_aesthetic_policy_accepts_deep_indigo_and_procedural_4k_plates(tmp_path):
    """Honor owner aesthetic policy: deep indigo (#12002B) fallback and procedural 4K
    plates are explicitly valid non-error aesthetic tiers."""
    from pipeline import media_selector

    for valid_tier in ("indigo_backdrop", "deep_indigo", "procedural_4k_plate", "ai_4k_plate", "real_photo"):
        assert media_selector.is_valid_background_source_type(valid_tier) is True

    indigo_out = tmp_path / "deep_indigo_4k.jpg"
    indigo_meta = media_selector.generate_indigo_backdrop_plate("paper.jpg", indigo_out)
    assert indigo_out.is_file()
    assert indigo_meta["background_color"] == "#12002B"
    assert indigo_meta["source_type"] == "indigo_backdrop"
    assert indigo_meta["is_error"] is False
    assert indigo_meta["aesthetic_harmonious"] is True
    assert indigo_meta["is_4k"] is True

    proc_out = tmp_path / "procedural_4k.jpg"
    proc_meta = media_selector.generate_ai_4k_plate("paper.jpg", proc_out, provider=None)
    assert proc_out.is_file()
    assert proc_meta["source_type"] == "procedural_4k_plate"
    assert proc_meta["is_error"] is False
    assert proc_meta["is_4k"] is True
    assert (proc_meta["width"], proc_meta["height"]) == (3840, 2160)


# ---------------------------------------------------------------------------
# 3. Root-Level 4K (3840x2160) Plate Engine Contracts
# ---------------------------------------------------------------------------

def test_all_plate_engines_configured_and_render_at_4k(tmp_path):
    import components.plates as plates
    from pipeline import media_selector
    from pipeline import realmedia
    from chapters import shots02_promises
    from chapters import shots05_budget
    from chapters import shots11_data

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
    from pipeline import media_selector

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
                f"Remote URL not in assets/image-source-domains.txt for {rel}: {url}"
            )


# ---------------------------------------------------------------------------
# 5. Institutional Guardrails (PR #12, No IMAGE-SOURCES.md, Zero Disclaimer)
# ---------------------------------------------------------------------------

def test_pr12_preserved_and_institutional_guardrails():
    # PR #12: S01Hook uses oil.jpg and S02NoLaw uses paper.jpg
    s01_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py").read_text(encoding="utf-8")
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


# ---------------------------------------------------------------------------
# 6. Editorial Safety, Landscape & High-Res Gates for Remote Manifest Entries
# ---------------------------------------------------------------------------

def test_all_remote_manifest_entries_pass_editorial_safety_and_resolution_gates():
    from pipeline import media_selector

    manifest_path = REPO_ROOT / "assets" / "media_manifest.json"
    assert manifest_path.exists(), "assets/media_manifest.json is missing"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    allowed = media_selector.load_allowed_domains()

    remote_entries = [e for e in manifest if e.get("source_type") == "remote"]
    assert len(remote_entries) >= 10, (
        f"Expected curated high-res remote entries in media_manifest.json, found {len(remote_entries)}"
    )

    for entry in remote_entries:
        rel = entry["path"]
        w = int(entry.get("width") or 0)
        h = int(entry.get("height") or 0)
        assert w >= 1600, f"Remote entry {rel} width {w} < 1600"
        assert h >= 900, f"Remote entry {rel} height {h} < 900"
        assert w > h, f"Remote entry {rel} is not landscape ({w}x{h})"
        aspect = w / h
        assert aspect >= 1.25, f"Remote entry {rel} aspect {aspect:.2f} < 1.25 ({w}x{h})"

        url = entry.get("source_url", "")
        assert url.startswith("https://"), f"Non-HTTPS remote URL for {rel}: {url}"
        assert media_selector.is_url_allowed(url, allowed), (
            f"Remote URL not in assets/image-source-domains.txt for {rel}: {url}"
        )
        assert media_selector.is_metadata_clean(
            title=entry.get("attribution", ""),
            description=entry.get("query", ""),
            license_name=entry.get("license", ""),
            url=url,
        ), f"Remote entry {rel} failed editorial safety metadata gate: {entry}"
        assert entry.get("screening_passed") is True, f"Screening failed for {rel}: {entry}"
        assert entry.get("screening_flags") == [], f"Screening flags present for {rel}: {entry}"


def test_is_metadata_clean_blocks_pr17_editorial_failure_modes():
    from pipeline import media_selector

    blocked_samples = [
        # Nazi propaganda / Hitler Youth / swastika
        (
            "File:FHM-282358 Hitler Youth (Hitlerjugend) HQ-building Berlin (c 1933-36) swastika flag Nazi propaganda photo.jpg",
            "Press office uniformed boys",
            "https://upload.wikimedia.org/wikipedia/commons/f/f5/FHM-282358_Hitler_Youth.jpg",
        ),
        # Gerald Ford Library / NLGRF film contact sheets
        (
            "File:Ford A4203 NLGRF photo contact sheet (1975-04-24)(Gerald Ford Library).jpg",
            "White House Photographic Office",
            "https://upload.wikimedia.org/wikipedia/commons/f/f1/Ford_A4203_NLGRF_photo_contact_sheet_%281975-04-24%29.jpg",
        ),
        (
            "File:Ford B0605 NLGRF photo contact sheet (1976-06-30)(Gerald Ford Library).jpg",
            "Contact sheet scan",
            "",
        ),
        # Pre-1980 vintage / archival / book scans
        (
            "File:Clan Maclean in The Scottish Nation by William Anderson (1877).png",
            "Historical illustration",
            "",
        ),
        (
            "File:Canadian forest industries 1880-1881 (1881) (20523392795).jpg",
            "Internet Archive Book Images",
            "",
        ),
        (
            "File:100 Dollars (Piastres) - Tongmenghui (1906) 01.jpg",
            "Banknote scan",
            "",
        ),
        (
            "File:Beverly Shores Hotel, circa 1945 - Beverly Shores, Indiana.jpg",
            "Vintage postcard",
            "",
        ),
        (
            "File:EssoOfficeBatonRouge1950.jpg",
            "Gottscho-Schleisner photographer",
            "https://upload.wikimedia.org/wikipedia/commons/6/66/EssoOfficeBatonRouge1950.jpg",
        ),
        # War memorials / military / postage stamps
        (
            "File:Hornsea War Memorial.jpg",
            "Memorial monument",
            "",
        ),
        (
            "File:Navy Elevated Causeway System 2.jpg",
            "US Navy military logistics",
            "",
        ),
        (
            "File:IMA Postage Stamp.jpg",
            "India Post / Indian Army postage stamp",
            "",
        ),
        # Named foreign politicians / unrelated national seals / off-topic institutions
        (
            "File:French Foreign Minister Jean-Noël Barrot and United States Secretary of State Antony Blinken.jpg",
            "Official State Department photo",
            "",
        ),
        (
            "File:Rajnath Singh and the Minister of Commerce and Industry signing agreement.jpg",
            "Ministry of Home Affairs",
            "",
        ),
        (
            "File:Creating Seal of the President of Ukraine.jpg",
            "Presidential seal",
            "",
        ),
        (
            "File:Hallway, Log Cabin Association Elementary School, Barkers Creek, NC.jpg",
            "School hallway",
            "",
        ),
        (
            "File:D.C. Booth Historic NFH National Fish and Aquatic Conservation Archives rolling shelves.png",
            "USFWS archive",
            "",
        ),
        (
            "File:2026-03-03 Afroza Khanam, Minister of Civil Aviation and Tourism, chairs inter-ministerial meeting.jpg",
            "Press Information Department",
            "",
        ),
    ]
    for title, desc, url in blocked_samples:
        assert not media_selector.is_metadata_clean(title=title, description=desc, url=url), (
            f"is_metadata_clean() failed to block unsafe candidate: {title}"
        )

    clean_samples = [
        (
            "Wikimedia Commons (File:Kashima-Oil East-gate Night.jpg, CC BY-SA 4.0)",
            "oil refinery night lights industrial",
            "https://upload.wikimedia.org/wikipedia/commons/thumb/e/e0/Kashima-Oil_East-gate_Night.jpg/1920px-Kashima-Oil_East-gate_Night.jpg",
        ),
        (
            "Wikimedia Commons (File:Sunset in Baghdad, Iraq.jpg, CC BY-SA 4.0)",
            "Baghdad sunset cityscape",
            "https://upload.wikimedia.org/wikipedia/commons/thumb/8/8c/Sunset_in_Baghdad%2C_Iraq.jpg/1920px-Sunset_in_Baghdad%2C_Iraq.jpg",
        ),
        (
            "Dan DeLuca via Wikimedia Commons (File:Container-port in Buenos Aires.jpg)",
            "shipping port gantry cranes containers",
            "https://upload.wikimedia.org/wikipedia/commons/a/af/Container-port_in_Buenos_Aires.jpg",
        ),
        (
            "Wikimedia Commons (File:Ziggarat of Ur 001.jpg, Public domain)",
            "Ziggurat of Ur Nasiriyah Sumerian temple facade",
            "https://upload.wikimedia.org/wikipedia/commons/6/6b/Ziggarat_of_Ur_001.jpg",
        ),
        (
            "Wikimedia Commons (File:CERN Server 03.jpg, CC BY-SA 3.0)",
            "computing data center server hall",
            "https://upload.wikimedia.org/wikipedia/commons/thumb/d/d7/CERN_Server_03.jpg/1920px-CERN_Server_03.jpg",
        ),
    ]
    for title, desc, url in clean_samples:
        assert media_selector.is_metadata_clean(title=title, description=desc, url=url), (
            f"is_metadata_clean() falsely rejected clean candidate: {title}"
        )


def test_remote_candidate_resolution_aspect_and_semantic_gates():
    from pipeline import media_selector

    # Low-res and portrait/square candidates must be rejected
    assert media_selector._score_candidate(400, 325, "CC BY 4.0") < 0
    assert media_selector._score_candidate(720, 525, "Public domain") < 0
    assert media_selector._score_candidate(1280, 720, "CC0") < 0
    assert media_selector._score_candidate(2448, 3264, "CC BY-SA 3.0") < 0
    assert media_selector._score_candidate(3024, 4032, "CC BY 2.0") < 0
    assert media_selector._score_candidate(1663, 1836, "CC BY-SA 4.0") < 0
    assert media_selector._score_candidate(1600, 1500, "CC0") < 0

    # High-res landscape (>= 1600x900, aspect >= 1.25) candidates pass
    assert media_selector._score_candidate(1612, 998, "CC BY-SA 4.0") > 0
    assert media_selector._score_candidate(1920, 1080, "CC0") > 0
    assert media_selector._score_candidate(3840, 2160, "Public domain") > 0

    # Zero-overlap / weak-overlap Wikimedia hits must be rejected
    assert media_selector._semantic_relevance_score(
        "national data infrastructure center corridor",
        title="File:Landsat 2 First Light.png",
        description="Satellite orbital imagery from 1975",
    ) == 0.0
    assert media_selector._semantic_relevance_score(
        "Iraqi local shops market merchants street",
        title="File:Hornsea War Memorial.jpg",
        description="Stone war memorial in Yorkshire",
    ) == 0.0

    # Strong semantic overlap passes
    assert media_selector._semantic_relevance_score(
        "shipping port gantry cranes containers",
        title="File:Container-port in Buenos Aires.jpg",
        description="Cargo shipping containers and gantry cranes at the port",
    ) > 0.0

