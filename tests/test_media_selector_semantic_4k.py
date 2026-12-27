"""Wave 6C Verification Suite: Multi-Domain 4K Media Selector, Complete 140-Shot
AST Discovery, Bilingual Arabic/English Semantic Ranking, Pluggable AI 4K Plate
Fallback & Upgraded media_manifest.json Schema Integrity.

Run via: pytest -v tests/test_media_selector_semantic_4k.py
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import media_selector  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Multi-Domain Allowlist, SSRF Validation & Explicit timeout= Enforcement
# ---------------------------------------------------------------------------

def test_multidomain_allowlist_and_ssrf_validation(monkeypatch):
    allowed = media_selector.load_allowed_domains()
    for required_host in (
        "commons.wikimedia.org",
        "upload.wikimedia.org",
        "api.openverse.org",
        "www.loc.gov",
        "images.pexels.com",
        "cdn.pixabay.com",
        "images.unsplash.com",
        "images-assets.nasa.gov",
    ):
        assert required_host in allowed, f"Missing allowlisted host: {required_host}"

    # Reject non-HTTPS, private/loopback/link-local/metadata IPs, and non-allowlisted hosts
    unsafe_urls = [
        "http://upload.wikimedia.org/wikipedia/commons/photo.jpg",
        "https://127.0.0.1/photo.jpg",
        "https://169.254.169.254/latest/meta-data/",
        "https://10.0.0.5/internal.jpg",
        "https://192.168.1.10/private.jpg",
        "https://[::1]/loopback.jpg",
        "https://[fe80::1]/linklocal.jpg",
        "https://untrusted.example.org/photo.jpg",
        "https://upload.wikimedia.org:8443/photo.jpg",
        "https://user:pass@upload.wikimedia.org/photo.jpg",
    ]
    for url in unsafe_urls:
        assert not media_selector.is_url_allowed(url, allowed), f"Unsafe URL allowed: {url}"
        with pytest.raises(ValueError):
            media_selector.validate_remote_url(url, allowed, resolve_dns=False)

    # DNS resolution to private/metadata IP must be rejected
    import socket
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("169.254.169.254", port))],
    )
    with pytest.raises(ValueError, match="SSRF blocked"):
        media_selector.validate_remote_url(
            "https://api.openverse.org/v1/images/",
            allowed,
            resolve_dns=True,
        )


def test_ast_timeout_enforced_on_all_subprocess_and_network_calls_in_media_selector():
    """Every subprocess.run/check_output/check_call and requests/urllib HTTP call
    in media_selector.py MUST specify an explicit `timeout=` keyword argument."""
    src_path = REPO_ROOT / "media_selector.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))

    sub_methods = {"run", "check_output", "check_call", "call"}
    http_methods = {"get", "post", "put", "head", "request", "urlopen"}
    checked_calls = 0
    missing_timeout = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        if not isinstance(fn, ast.Attribute):
            continue
        is_sub = (
            isinstance(fn.value, ast.Name)
            and fn.value.id == "subprocess"
            and fn.attr in sub_methods
        )
        is_http = (
            isinstance(fn.value, ast.Name)
            and fn.value.id in ("requests", "urllib")
            and fn.attr in http_methods
        )
        if not (is_sub or is_http):
            continue
        checked_calls += 1
        kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
        if "timeout" not in kw_names:
            missing_timeout.append((node.lineno, ast.unparse(node)))

    assert checked_calls >= 2, "Expected >= 2 subprocess/network calls audited in media_selector.py"
    assert missing_timeout == [], f"Calls missing explicit timeout=: {missing_timeout}"


# ---------------------------------------------------------------------------
# 2. Complete 140-Shot Discovery Across shots01..shots14 (Zero Missed Shots)
# ---------------------------------------------------------------------------

def test_complete_140_shot_discovery_zero_missed_classes():
    # Ground truth: count all Scene subclasses across shots01..shots14
    expected_scenes = set()
    for p in sorted(REPO_ROOT.glob("shots[0-9][0-9]_*.py")):
        tree = ast.parse(p.read_text(encoding="utf-8"), filename=str(p))
        for node in tree.body:
            if isinstance(node, ast.ClassDef):
                bases = [
                    b.id if isinstance(b, ast.Name) else b.attr
                    for b in node.bases
                    if isinstance(b, (ast.Name, ast.Attribute))
                ]
                if any("Scene" in b for b in bases):
                    expected_scenes.add(node.name)

    assert len(expected_scenes) == 140, f"Expected 140 Scene classes, got {len(expected_scenes)}"

    # 1. discover_shot_classes() must discover all 140 with non-empty resolved assets
    shot_classes = media_selector.discover_shot_classes()
    assert set(shot_classes.keys()) == expected_scenes
    empty_asset_shots = [name for name, info in shot_classes.items() if not info["assets"]]
    assert empty_asset_shots == [], f"Shot classes missing resolved assets: {empty_asset_shots}"

    # 2. Previously missed helper-backed shot classes MUST all be present
    for previously_missed in ("S03Pocket", "S34CustomsAlone", "S49QuotaFear", "S90OneRoofOneApp"):
        assert previously_missed in shot_classes
        assert len(shot_classes[previously_missed]["assets"]) >= 1

    # 3. discover_referenced_assets() must attribute all 140 Scene classes
    refs = media_selector.discover_referenced_assets()
    attributed_shots = {shot for shots in refs.values() for shot in shots}
    missed = sorted(expected_scenes - attributed_shots)
    assert missed == [], f"discover_referenced_assets() missed shot classes: {missed}"

    # 4. Implicit string concatenation in shots14_tests.py resolves to extra-sources/
    assert "extra-sources/s02-s08-paper-bundles-bound-string-pexels-bozo-gunjajevic.jpg" in refs


# ---------------------------------------------------------------------------
# 3. Weighted Semantic Shot-to-Image Scorer (score_candidate_relevance)
# ---------------------------------------------------------------------------

def test_score_candidate_relevance_bilingual_4k_aspect_uniqueness_and_mismatch():
    # 1. Strong Arabic + English domain overlap + native 4K 16:9 passes with high score
    cand_4k = {
        "title": "Modern data center server racks corridor",
        "description": "Cloud computing server hall infrastructure",
        "license": "CC0",
        "url": "https://upload.wikimedia.org/wikipedia/commons/a/aa/Data_center_4k.jpg",
        "width": 3840,
        "height": 2160,
    }
    cand_hd = dict(cand_4k, width=1920, height=1080, url="https://upload.wikimedia.org/wikipedia/commons/a/aa/Data_center_hd.jpg")
    cand_4_3 = dict(cand_4k, width=2048, height=1536, url="https://upload.wikimedia.org/wikipedia/commons/a/aa/Data_center_43.jpg")

    res_4k = media_selector.score_candidate_relevance(
        "data center server racks corridor",
        cand_4k,
        context_ar="ممر خوادم السحابة الوطنية ومراكز البيانات",
        motif="servers",
    )
    res_hd = media_selector.score_candidate_relevance(
        "data center server racks corridor",
        cand_hd,
        context_ar="ممر خوادم السحابة الوطنية ومراكز البيانات",
        motif="servers",
    )
    res_4_3 = media_selector.score_candidate_relevance(
        "data center server racks corridor",
        cand_4_3,
        context_ar="ممر خوادم السحابة الوطنية ومراكز البيانات",
        motif="servers",
    )

    assert res_4k["accepted"] is True
    assert res_4k["is_4k"] is True
    assert 0.70 <= res_4k["score"] <= 1.0
    assert res_hd["accepted"] is True
    assert res_hd["is_4k"] is False
    # Native 4K receives resolution bonus over 1080p, and 16:9 beats 4:3
    assert res_4k["score"] > res_hd["score"]
    assert res_4k["components"]["aspect_fit"] > res_4_3["components"]["aspect_fit"]

    # 2. Arabic-only context still matches English candidate via bilingual concept lexicon
    res_ar_only = media_selector.score_candidate_relevance(
        "",
        {
            "title": "Stack of official paper documents and archive folders",
            "description": "Government contract and decree signing desk",
            "license": "CC BY-SA 4.0",
            "url": "https://upload.wikimedia.org/wikipedia/commons/b/bb/Official_paper_documents.jpg",
            "width": 3840,
            "height": 2160,
        },
        context_ar="المعاملات الورقية وقرار 590 المؤقت",
        motif="documents",
    )
    assert res_ar_only["accepted"] is True
    assert res_ar_only["components"]["keyword_overlap"] > 0.3

    # 3. Cross-shot uniqueness penalty demotes & rejects already-used URLs
    res_dup = media_selector.score_candidate_relevance(
        "data center server racks corridor",
        cand_4k,
        context_ar="ممر خوادم السحابة الوطنية ومراكز البيانات",
        motif="servers",
        used_urls={cand_4k["url"]},
    )
    assert res_dup["accepted"] is False
    assert "duplicate_cross_shot_asset" in res_dup["rejection_reasons"]
    assert res_dup["score"] < res_4k["score"]

    # 4. Editorial cleanliness hard gate blocks unsafe/propaganda/vintage candidates
    res_unsafe = media_selector.score_candidate_relevance(
        "official government archive folders",
        {
            "title": "File:Ford A4203 NLGRF photo contact sheet (1975-04-24)(Gerald Ford Library).jpg",
            "description": "Archive folders",
            "license": "Public Domain",
            "url": "https://upload.wikimedia.org/wikipedia/commons/f/f1/Ford_contact_sheet.jpg",
            "width": 3840,
            "height": 2160,
        },
        motif="documents",
    )
    assert res_unsafe["accepted"] is False
    assert res_unsafe["score"] == 0.0
    assert "editorial_denylist" in res_unsafe["rejection_reasons"]

    # 5. Semantic mismatch rejection: Sunset in Baghdad MUST be rejected for paper/document shots
    res_mismatch = media_selector.score_candidate_relevance(
        "stack of official paper documents office",
        {
            "title": "Wikimedia Commons (File:Sunset in Baghdad, Iraq.jpg, CC BY-SA 4.0)",
            "description": "Baghdad sunset skyline over the city",
            "license": "CC BY-SA 4.0",
            "url": "https://upload.wikimedia.org/wikipedia/commons/8/8c/Sunset_in_Baghdad%2C_Iraq.jpg",
            "width": 3840,
            "height": 2160,
        },
        context_ar="المعاملات الورقية وقرار 590 المؤقت",
        motif="documents",
    )
    assert res_mismatch["accepted"] is False
    assert res_mismatch["score"] == 0.0
    assert res_mismatch["components"]["semantic_mismatch"] is True
    assert "semantic_domain_mismatch" in res_mismatch["rejection_reasons"]


# ---------------------------------------------------------------------------
# 4. Multi-Domain 4K Candidate Fetcher
# ---------------------------------------------------------------------------

def test_fetch_multidomain_4k_candidates_prioritizes_4k_and_filters_unsafe(monkeypatch):
    allowed = media_selector.load_allowed_domains()

    monkeypatch.setattr(
        media_selector,
        "fetch_wikimedia_candidates",
        lambda q, a, timeout=8: [
            {
                "url": "https://upload.wikimedia.org/wikipedia/commons/1/11/Server_rack_1080p.jpg",
                "source_domain": "upload.wikimedia.org",
                "license": "CC BY-SA 4.0",
                "attribution": "Wikimedia (Server rack corridor)",
                "title": "Data center server racks corridor",
                "description": "Modern data center server room",
                "categories": "",
                "width": 1920,
                "height": 1080,
                "is_4k": False,
            },
        ],
    )
    monkeypatch.setattr(
        media_selector,
        "fetch_openverse_candidates",
        lambda q, a, timeout=8: [
            {
                "url": "https://images.pexels.com/photos/12345/data-center-server-racks-4k.jpg",
                "source_domain": "images.pexels.com",
                "license": "CC0",
                "attribution": "Pexels via Openverse",
                "title": "Data center server racks corridor 4K",
                "description": "Cloud infrastructure server racks",
                "categories": "",
                "width": 4096,
                "height": 2304,
                "is_4k": True,
            },
            # Disallowed domain must be dropped
            {
                "url": "https://evil.example.com/server_4k.jpg",
                "source_domain": "evil.example.com",
                "license": "CC0",
                "attribution": "Untrusted",
                "title": "Data center server racks corridor",
                "description": "Server racks",
                "categories": "",
                "width": 3840,
                "height": 2160,
                "is_4k": True,
            },
        ],
    )
    monkeypatch.setattr(
        media_selector,
        "fetch_loc_candidates",
        lambda q, a, timeout=8: [],
    )

    ranked = media_selector.fetch_multidomain_4k_candidates(
        "data center server racks corridor",
        allowed,
        context_ar="ممر خوادم السحابة الوطنية",
        motif="servers",
    )
    assert len(ranked) == 2
    assert ranked[0]["is_4k"] is True
    assert ranked[0]["source_domain"] == "images.pexels.com"
    assert ranked[0]["semantic_score"] > ranked[1]["semantic_score"]
    assert all(media_selector.is_url_allowed(c["url"], allowed) for c in ranked)


# ---------------------------------------------------------------------------
# 5. Pluggable AI 4K (3840x2160) Plate Fallback Interface
# ---------------------------------------------------------------------------

def test_generate_ai_4k_plate_provider_hook_and_deterministic_offline_fallback(tmp_path):
    # 1. Custom AI provider hook returning a clean 4K PIL Image
    provider_calls = []

    def fake_ai_provider(*, prompt, rel_path, dest_path, width, height, timeout):
        provider_calls.append((prompt, rel_path, width, height, timeout))
        assert (width, height) == (3840, 2160)
        assert timeout > 0
        # Return a clean deep-indigo 4K plate
        return Image.new("RGB", (width, height), (18, 0, 43))

    ai_out = tmp_path / "ai_paper.jpg"
    meta_ai = media_selector.generate_ai_4k_plate(
        "paper.jpg",
        ai_out,
        provider=fake_ai_provider,
        timeout=25,
    )
    assert len(provider_calls) == 1
    assert ai_out.is_file()
    with Image.open(ai_out) as im:
        assert im.size == (3840, 2160)
    assert meta_ai["source_type"] == "ai_4k_plate"
    assert meta_ai["width"] == 3840 and meta_ai["height"] == 2160
    assert meta_ai["resolution"] == "3840x2160"
    assert meta_ai["is_4k"] is True
    assert meta_ai["ai_fallback"] is True
    assert meta_ai["provider_used"] is True
    assert 0.0 <= meta_ai["semantic_score"] <= 1.0

    # 2. Offline deterministic 4K plate fallback (provider=None)
    proc_out = tmp_path / "proc_paper.jpg"
    meta_proc = media_selector.generate_ai_4k_plate("paper.jpg", proc_out, provider=None)
    assert proc_out.is_file()
    with Image.open(proc_out) as im:
        assert im.size == (3840, 2160)
    assert meta_proc["source_type"] == "procedural_4k_plate"
    assert meta_proc["width"] == 3840 and meta_proc["height"] == 2160
    assert meta_proc["resolution"] == "3840x2160"
    assert meta_proc["is_4k"] is True
    assert meta_proc["ai_fallback"] is True
    assert meta_proc["provider_used"] is False
    assert 0.0 <= meta_proc["semantic_score"] <= 1.0

    # 3. Failing provider falls back gracefully to deterministic 4K plate and logs error
    def broken_provider(**_kw):
        raise RuntimeError("AI backend timeout")

    fb_out = tmp_path / "fallback_paper.jpg"
    meta_fb = media_selector.generate_ai_4k_plate("paper.jpg", fb_out, provider=broken_provider)
    assert fb_out.is_file()
    assert meta_fb["source_type"] == "procedural_4k_plate"
    assert meta_fb["is_4k"] is True
    assert meta_fb["ai_fallback"] is True
    assert len(meta_fb["fallback_errors"]) == 1
    assert "AI backend timeout" in meta_fb["fallback_errors"][0]["reason"]


# ---------------------------------------------------------------------------
# 6. Upgraded assets/media_manifest.json Schema Integrity
# ---------------------------------------------------------------------------

def test_media_manifest_4k_schema_uniqueness_and_zero_semantic_mismatches():
    manifest_path = REPO_ROOT / "assets" / "media_manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, list) and len(manifest) >= 140

    # Zero duplicate paths
    paths = [e["path"] for e in manifest]
    assert len(paths) == len(set(paths)), "Duplicate asset paths found in media_manifest.json"

    valid_source_types = {"remote", "real_photo", "ai_4k_plate", "procedural_4k_plate"}
    valid_categories = {"real_photo", "ai_4k_plate", "procedural_4k_plate"}

    for entry in manifest:
        rel = entry["path"]
        is_fg_png = rel.lower().endswith(".png")
        w = int(entry["width"])
        h = int(entry["height"])

        assert entry["source_type"] in valid_source_types, f"Invalid source_type for {rel}: {entry['source_type']}"
        assert entry["source_category"] in valid_categories, f"Invalid source_category for {rel}: {entry['source_category']}"
        assert isinstance(entry["semantic_score"], (int, float))
        assert 0.0 <= float(entry["semantic_score"]) <= 1.0
        assert isinstance(entry["is_4k"], bool)
        assert isinstance(entry["ai_fallback"], bool)
        assert entry["resolution"] == f"{w}x{h}"

        if not is_fg_png:
            assert w >= 3840 and h >= 2160, f"Background asset {rel} below 4K: {w}x{h}"
            assert entry["is_4k"] is True, f"Background asset {rel} missing is_4k=True"

        # Every referenced file exists on disk with matching dimensions
        disk_path = media_selector.REAL_DIR / rel
        assert disk_path.is_file(), f"Manifest asset missing on disk: {rel}"
        with Image.open(disk_path) as im:
            assert im.size == (w, h), f"On-disk size {im.size} != manifest ({w}, {h}) for {rel}"

    # Explicitly verify paper.jpg (S02NoLaw) is NOT mapped to Sunset in Baghdad
    by_path = {e["path"]: e for e in manifest}
    paper = by_path["paper.jpg"]
    assert "sunset" not in paper.get("attribution", "").lower()
    assert "sunset" not in paper.get("source_url", "").lower()
    assert paper["is_4k"] is True
    assert paper["resolution"] == "3840x2160"

    # Zero IMAGE-SOURCES.md anywhere
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()
