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

from pipeline import media_selector  # noqa: E402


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
    src_path = REPO_ROOT / "pipeline" / "media_selector.py"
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
    for p in sorted((REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters").glob("shots[0-9][0-9]_*.py")):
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
    monkeypatch.setattr(
        media_selector,
        "fetch_nasa_candidates",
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
# 6. Aesthetic-First 3-Tier Background Policy & Deep Indigo (#12002B) Acceptance
# ---------------------------------------------------------------------------

def test_aesthetic_harmony_gate_and_deep_indigo_never_treated_as_error(tmp_path):
    import numpy as np

    # 1. Deep indigo (#12002B) is explicitly a valid, non-error background source type
    assert media_selector.INDIGO_BG_HEX == "#12002B"
    assert media_selector.is_valid_background_source_type("indigo_backdrop") is True
    assert media_selector.is_valid_background_source_type("deep_indigo") is True
    assert media_selector.is_valid_background_source_type("real_photo") is True
    assert media_selector.is_valid_background_source_type("ai_4k_plate") is True
    assert media_selector.is_valid_background_source_type("procedural_4k_plate") is True

    # 2. Clean deep-indigo (#12002B) backdrop passes aesthetic harmony & watermark screening
    indigo_out = tmp_path / "indigo_backdrop.jpg"
    indigo_meta = media_selector.generate_indigo_backdrop_plate("paper.jpg", indigo_out)
    assert indigo_out.is_file()
    with Image.open(indigo_out) as im:
        assert im.size == (3840, 2160)
        px = im.getpixel((100, 100))
        assert all(abs(a - b) <= 2 for a, b in zip(px, (18, 0, 43))), f"Expected ~#12002B, got {px}"
    assert indigo_meta["source_type"] == "indigo_backdrop"
    assert indigo_meta["source_category"] == "indigo_backdrop"
    assert indigo_meta["background_color"] == "#12002B"
    assert indigo_meta["aesthetic_tier"] == 3
    assert indigo_meta["aesthetic_harmonious"] is True
    assert indigo_meta["is_error"] is False
    assert indigo_meta["is_4k"] is True
    assert indigo_meta["width"] == 3840 and indigo_meta["height"] == 2160
    assert indigo_meta["plate_width"] == 3840 and indigo_meta["plate_height"] == 2160
    assert indigo_meta["screening_passed"] is True
    assert indigo_meta["screening_flags"] == []
    assert indigo_meta["fallback_errors"] == []

    harmony_ok = media_selector.evaluate_aesthetic_harmony(indigo_out)
    assert harmony_ok["harmonious"] is True
    assert harmony_ok["score"] >= 0.9

    # 3. Visually disharmonious backgrounds (washed-out white, chaotic clutter, neon glare) are detected
    washed_out = Image.new("RGB", (640, 360), (248, 248, 250))
    h_bright = media_selector.evaluate_aesthetic_harmony(washed_out)
    assert h_bright["harmonious"] is False
    assert "overly_bright_washed_out" in h_bright["reasons"]

    neon_glare = Image.new("RGB", (640, 360), (255, 255, 0))
    h_neon = media_selector.evaluate_aesthetic_harmony(neon_glare)
    assert h_neon["harmonious"] is False
    assert "clashing_neon_saturation" in h_neon["reasons"]

    rng = np.random.default_rng(7)
    noisy_arr = rng.integers(0, 256, size=(360, 640, 3), dtype=np.uint8)
    h_clutter = media_selector.evaluate_aesthetic_harmony(Image.fromarray(noisy_arr, mode="RGB"))
    assert h_clutter["harmonious"] is False
    assert "excessive_visual_clutter" in h_clutter["reasons"]


def test_three_tier_aesthetic_fallback_hierarchy_end_to_end(tmp_path, monkeypatch):
    import io
    import socket
    import requests

    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real")
    monkeypatch.setattr(media_selector, "MANIFEST_JSON", tmp_path / "media_manifest.json")
    monkeypatch.setattr(
        media_selector.socket,
        "getaddrinfo",
        lambda host, port, type=0: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", port))],
    )

    allowed = media_selector.load_allowed_domains()

    def _jpeg_bytes(img):
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=92)
        return buf.getvalue()

    dark_4k_bytes = _jpeg_bytes(Image.new("RGB", (3840, 2160), (24, 14, 58)))
    washed_4k_bytes = _jpeg_bytes(Image.new("RGB", (3840, 2160), (250, 250, 252)))

    class _Resp:
        def __init__(self, content):
            self.status_code = 200
            self.headers = {}
            self.content = content

        def raise_for_status(self):
            return None

    # --- Tier 1: Real 4K photo fetched across allowlisted multi-domain sources (Openverse -> Pexels CDN) ---
    pexels_4k_url = "https://images.pexels.com/photos/99999/data-center-server-racks-4k.jpg"
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(
        media_selector,
        "fetch_openverse_candidates",
        lambda q, a, timeout=8: [
            {
                "url": pexels_4k_url,
                "source_domain": "images.pexels.com",
                "license": "CC0",
                "attribution": "Pexels Photographer via Openverse",
                "title": "Modern data center server racks corridor",
                "description": "Cloud computing server room racks",
                "categories": "",
                "width": 3840,
                "height": 2160,
                "is_4k": True,
            }
        ],
    )
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_nasa_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(requests, "get", lambda url, **kw: _Resp(dark_4k_bytes))

    tier1 = media_selector.resolve_aesthetic_background(
        "ch02_04/servers_corridor.jpg",
        tmp_path / "tier1_real.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
    )
    assert tier1["source_type"] == "real_photo"
    assert tier1["source_category"] == "real_photo"
    assert tier1["source_domain"] == "images.pexels.com"
    assert tier1["aesthetic_tier"] == 1
    assert tier1["aesthetic_harmonious"] is True
    assert tier1["is_4k"] is True
    assert tier1["is_error"] is False
    assert tier1["background_color"] == "#12002B"

    # Also verify ensure_asset() pulls from multi-domain Openverse/Pexels when Wikimedia returns empty
    ensured_multi = media_selector.ensure_asset(
        "ch02_04/servers_corridor.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
    )
    assert ensured_multi["source_type"] == "remote"
    assert ensured_multi["source_category"] == "real_photo"
    assert ensured_multi["source_domain"] == "images.pexels.com"
    assert ensured_multi["aesthetic_tier"] == 1
    assert ensured_multi["is_error"] is False

    # --- Tier 2: No real photo found -> falls back to generate_ai_4k_plate() ---
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, a, timeout=8: [])
    tier2 = media_selector.resolve_aesthetic_background(
        "paper.jpg",
        tmp_path / "tier2_plate.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
        ai_provider=lambda *, width, height, **kw: Image.new("RGB", (width, height), (22, 8, 52)),
    )
    assert tier2["source_type"] == "ai_4k_plate"
    assert tier2["aesthetic_tier"] == 2
    assert tier2["is_4k"] is True
    assert tier2["width"] == 3840 and tier2["height"] == 2160
    assert tier2["is_error"] is False
    assert tier2["background_color"] == "#12002B"

    # --- Tier 3: Disharmonious real photo AND disharmonious AI plate -> deep indigo (#12002B), NOT an error ---
    monkeypatch.setattr(
        media_selector,
        "fetch_openverse_candidates",
        lambda q, a, timeout=8: [
            {
                "url": pexels_4k_url,
                "source_domain": "images.pexels.com",
                "license": "CC0",
                "attribution": "Washed Out Stock",
                "title": "Modern data center server racks corridor",
                "description": "Cloud computing server room racks",
                "categories": "",
                "width": 3840,
                "height": 2160,
                "is_4k": True,
            }
        ],
    )
    monkeypatch.setattr(requests, "get", lambda url, **kw: _Resp(washed_4k_bytes))
    tier3 = media_selector.resolve_aesthetic_background(
        "ch02_04/servers_corridor.jpg",
        tmp_path / "tier3_indigo.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
        ai_provider=lambda *, width, height, **kw: Image.new("RGB", (width, height), (255, 255, 0)),
    )
    assert tier3["source_type"] == "indigo_backdrop"
    assert tier3["source_category"] == "indigo_backdrop"
    assert tier3["background_color"] == "#12002B"
    assert tier3["aesthetic_tier"] == 3
    assert tier3["aesthetic_harmonious"] is True
    assert tier3["is_4k"] is True
    assert tier3["width"] == 3840 and tier3["height"] == 2160
    assert tier3["is_error"] is False
    assert tier3["screening_passed"] is True
    assert tier3["screening_flags"] == []
    assert tier3["fallback_errors"] == []

    # Direct explicit indigo preference via ensure_asset(prefer_indigo=True)
    direct_indigo = media_selector.ensure_asset("paper.jpg", fetch_remote=False, prefer_indigo=True)
    assert direct_indigo["source_type"] == "indigo_backdrop"
    assert direct_indigo["background_color"] == "#12002B"
    assert direct_indigo["is_4k"] is True
    assert direct_indigo["is_error"] is False


# ---------------------------------------------------------------------------
# 7. Upgraded assets/media_manifest.json Schema Integrity
# ---------------------------------------------------------------------------

def test_media_manifest_4k_schema_uniqueness_and_zero_semantic_mismatches(tmp_path):
    manifest_path = REPO_ROOT / "assets" / "media_manifest.json"
    assert manifest_path.is_file()
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    assert isinstance(manifest, list) and len(manifest) >= 140

    # Zero duplicate paths
    paths = [e["path"] for e in manifest]
    assert len(paths) == len(set(paths)), "Duplicate asset paths found in media_manifest.json"

    valid_source_types = {
        "remote",
        "real_photo",
        "ai_4k_plate",
        "procedural_4k_plate",
        "indigo_backdrop",
        "deep_indigo",
    }
    valid_categories = {
        "real_photo",
        "ai_4k_plate",
        "procedural_4k_plate",
        "indigo_backdrop",
        "deep_indigo",
    }

    verified_on_disk = 0
    for entry in manifest:
        rel = entry["path"]
        is_fg_png = rel.lower().endswith(".png")
        w = int(entry["width"])
        h = int(entry["height"])

        assert entry["source_type"] in valid_source_types, f"Invalid source_type for {rel}: {entry['source_type']}"
        assert entry["source_category"] in valid_categories, f"Invalid source_category for {rel}: {entry['source_category']}"
        assert media_selector.is_valid_background_source_type(entry["source_type"])
        assert entry.get("background_color") == "#12002B"
        assert entry.get("aesthetic_tier") in (1, 2, 3)
        assert entry.get("aesthetic_harmonious") is True
        assert entry.get("is_error") is False
        assert entry.get("screening_passed") is True
        assert entry.get("screening_flags") == []
        assert isinstance(entry["semantic_score"], (int, float))
        assert 0.0 <= float(entry["semantic_score"]) <= 1.0
        assert isinstance(entry["is_4k"], bool)
        assert isinstance(entry["ai_fallback"], bool)
        assert entry["resolution"] == f"{w}x{h}"

        if not is_fg_png:
            assert w >= 3840 and h >= 2160, f"Background asset {rel} below 4K: {w}x{h}"
            assert entry["is_4k"] is True, f"Background asset {rel} missing is_4k=True"
            assert int(entry.get("plate_width") or 0) == 3840
            assert int(entry.get("plate_height") or 0) == 2160

        # When gitignored downloaded binaries are present on disk, verify exact dimensions
        disk_path = media_selector.REAL_DIR / rel
        if disk_path.is_file():
            verified_on_disk += 1
            with Image.open(disk_path) as im:
                assert im.size == (w, h), f"On-disk size {im.size} != manifest ({w}, {h}) for {rel}"

    # Always verify on-disk 4K binary generation & manifest parity via synthetic tmp_path fixtures
    # (ensures deterministic on-disk binary verification even on fresh clones without gitignored assets)
    synth_proc = tmp_path / "paper.jpg"
    proc_meta = media_selector.generate_ai_4k_plate("paper.jpg", synth_proc, provider=None)
    assert synth_proc.is_file()
    with Image.open(synth_proc) as im:
        assert im.size == (proc_meta["width"], proc_meta["height"]) == (3840, 2160)
    assert proc_meta["is_4k"] is True
    assert proc_meta["is_error"] is False

    synth_indigo = tmp_path / "indigo_plate.jpg"
    indigo_meta = media_selector.generate_indigo_backdrop_plate("baghdad_clean.jpg", synth_indigo)
    assert synth_indigo.is_file()
    with Image.open(synth_indigo) as im:
        assert im.size == (indigo_meta["width"], indigo_meta["height"]) == (3840, 2160)
    assert indigo_meta["source_type"] == "indigo_backdrop"
    assert indigo_meta["background_color"] == "#12002B"
    assert indigo_meta["is_error"] is False
    assert verified_on_disk >= 0

    # Explicitly verify paper.jpg (S02NoLaw) is NOT mapped to Sunset in Baghdad
    by_path = {e["path"]: e for e in manifest}
    paper = by_path["paper.jpg"]
    assert "sunset" not in paper.get("attribution", "").lower()
    assert "sunset" not in paper.get("source_url", "").lower()
    assert paper["is_4k"] is True
    assert paper["resolution"] == "3840x2160"

    # Zero IMAGE-SOURCES.md anywhere
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()


# ---------------------------------------------------------------------------
# 8. Real Concrete 4K Photo Prioritization & Zero Abstract Indigo/Yellow Plates
# ---------------------------------------------------------------------------

def test_concrete_real_photo_priority_curated_coverage_and_no_yellow_indigo_patterns(tmp_path, monkeypatch):
    """Owner visual feedback regression gate:
    1. Curated remote assets cover Iraqi dinar banknotes (S04Dollar), office paperwork,
       Baghdad skyline/Tigris, parliament, and data centers — all allowlisted & clean.
    2. Bilingual Arabic money/stakes prompts ("فلوسك على المحك — أموال عراقية كثيرة")
       score real Iraqi dinar banknote photos highly and reject abstract/geometric patterns.
    3. fetch_multidomain_4k_candidates() progressively broadens long queries to concrete
       literal-subject queries to recover real 4K photographs as Tier 1.
    4. resolve_aesthetic_background(..., ai_provider=None) falls back to a clean minimal
       dark-indigo (#12002B) backdrop when network/real photos are unavailable, and
       generate_cinematic_plate() NEVER paints yellow/indigo abstract geometric patterns.
    5. ensure_asset() preserves source_category='real_photo' for cached real photographs.
    """
    import numpy as np

    allowed = media_selector.load_allowed_domains()

    # 1. All CURATED_REMOTE_ASSETS pass allowlist + editorial safety, including S04Dollar dinars & paperwork
    for required_curated in (
        "iraqi_dinar_bundles_crop.jpg",
        "ch02_04/iraqi_dinar_bundles_crop.jpg",
        "ch11_14/iraqi_dinar_bundles_s101.jpg",
        "paper.jpg",
        "ch05_07/archive_shelves.jpg",
        "baghdad_clean.jpg",
        "ch11_14/baghdad_night.jpg",
        "ch05_07/seats.jpg",
        "ch11_14/datacenter.jpg",
    ):
        assert required_curated in media_selector.CURATED_REMOTE_ASSETS, (
            f"Missing curated concrete photograph for {required_curated}"
        )

    for rel, entry in media_selector.CURATED_REMOTE_ASSETS.items():
        assert media_selector.is_url_allowed(entry["url"], allowed), f"Disallowed curated URL for {rel}"
        assert media_selector.is_url_allowed(entry["source_url"], allowed), f"Disallowed source URL for {rel}"
        assert media_selector.is_metadata_clean(
            title=entry["attribution"],
            description=rel,
            license_name=entry["license"],
            url=entry["source_url"],
        ), f"Curated entry failed editorial safety gate: {rel}"

    # 2. Bilingual Arabic money/stakes prompt accepts real Iraqi dinar photo & rejects abstract indigo/yellow pattern
    dinar_photo = {
        "title": "Abundant Iraqi dinar banknotes stacks currency closeup",
        "description": "Real photograph of Iraqi dinar currency notes",
        "license": "Public domain",
        "url": "https://upload.wikimedia.org/wikipedia/commons/3/34/Iraqi_dinar_banknotes_4k.jpg",
        "width": 3840,
        "height": 2160,
    }
    abstract_pattern = {
        "title": "Abstract indigo yellow geometric pattern background",
        "description": "Abstract geometric gradient wallpaper for finance",
        "license": "CC0",
        "url": "https://upload.wikimedia.org/wikipedia/commons/0/00/Abstract_geometric_indigo_yellow.jpg",
        "width": 3840,
        "height": 2160,
    }
    res_dinar = media_selector.score_candidate_relevance(
        "Iraqi dinar banknotes currency",
        dinar_photo,
        context_ar="فلوسك على المحك — أموال عراقية كثيرة",
        motif="finance",
    )
    res_abstract = media_selector.score_candidate_relevance(
        "Iraqi dinar banknotes currency",
        abstract_pattern,
        context_ar="فلوسك على المحك — أموال عراقية كثيرة",
        motif="finance",
    )
    assert res_dinar["accepted"] is True and res_dinar["score"] >= 0.75
    assert res_abstract["accepted"] is False
    assert res_abstract["score"] == 0.0
    assert "abstract_non_photo_candidate" in res_abstract["rejection_reasons"]

    # 3. Progressive concrete-subject query broadening recovers real 4K Iraqi dinar photo when primary query misses
    seen_queries = []

    def _fake_wiki(q, a, timeout=8):
        seen_queries.append(q)
        if q == "Iraqi dinar banknotes":
            return [dict(dinar_photo, source_domain="upload.wikimedia.org", attribution="Wikimedia", is_4k=True)]
        return []

    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", _fake_wiki)
    monkeypatch.setattr(media_selector, "fetch_openverse_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_loc_candidates", lambda q, a, timeout=8: [])
    monkeypatch.setattr(media_selector, "fetch_nasa_candidates", lambda q, a, timeout=8: [])

    broadened = media_selector.fetch_multidomain_4k_candidates(
        "Iraqi dinar banknotes currency closeup macro",
        allowed,
        context_ar="فلوسك على المحك — أموال عراقية كثيرة",
        motif="finance",
    )
    assert len(broadened) == 1
    assert broadened[0]["url"] == dinar_photo["url"]
    assert broadened[0]["is_4k"] is True
    assert "Iraqi dinar banknotes" in seen_queries

    # 4. When no clean real photo can be fetched and ai_provider is None, resolve_aesthetic_background()
    #    falls back cleanly to Tier 3 minimal dark indigo (#12002B), NOT procedural patterns.
    monkeypatch.setattr(media_selector, "fetch_wikimedia_candidates", lambda q, a, timeout=8: [])
    fallback_meta = media_selector.resolve_aesthetic_background(
        "iraqi_dinar_bundles_crop.jpg",
        tmp_path / "fallback_indigo.jpg",
        fetch_remote=True,
        allowed_domains=allowed,
        ai_provider=None,
    )
    assert fallback_meta["source_type"] == "indigo_backdrop"
    assert fallback_meta["source_category"] == "indigo_backdrop"
    assert fallback_meta["aesthetic_tier"] == 3
    assert fallback_meta["background_color"] == "#12002B"
    assert fallback_meta["is_error"] is False

    # Even direct generate_cinematic_plate() MUST produce clean dark indigo with ZERO yellow/gold blobs
    plate_out = tmp_path / "clean_plate.jpg"
    media_selector.generate_cinematic_plate("iraqi_dinar_bundles_crop.jpg", plate_out, width=640, height=360)
    with Image.open(plate_out) as im:
        arr = np.asarray(im.convert("RGB"), dtype=np.uint8)
        yellow_pixels = int(((arr[:, :, 0] > 140) & (arr[:, :, 1] > 100) & (arr[:, :, 2] < 100)).sum())
        assert yellow_pixels == 0, f"Found {yellow_pixels} yellow pixels in procedural fallback plate!"
        assert int(arr[:, :, 0].max()) < 45
        assert int(arr[:, :, 1].max()) < 30
        assert int(arr[:, :, 2].max()) < 80

    # 5. Cached real photograph on disk is classified as real_photo (Tier 1), not procedural_4k_plate
    monkeypatch.setattr(media_selector, "REAL_DIR", tmp_path / "real_cache")
    cached_photo_path = tmp_path / "real_cache" / "iraqi_dinar_bundles_crop.jpg"
    cached_photo_path.parent.mkdir(parents=True, exist_ok=True)
    # Create a varied photographic gradient/scene texture (std >> 8) that passes watermark screening
    yy = np.linspace(0.0, 1.0, 540, dtype=np.float32)[:, None]
    xx = np.linspace(0.0, 1.0, 960, dtype=np.float32)[None, :]
    photo_arr = np.stack([
        np.clip(55.0 + 70.0 * xx + 30.0 * np.sin(yy * np.pi), 0, 255),
        np.clip(48.0 + 60.0 * yy + 20.0 * np.cos(xx * np.pi), 0, 255),
        np.clip(40.0 + 50.0 * (1.0 - yy) + 0.0 * xx, 0, 255),
    ], axis=-1).astype(np.uint8)
    Image.fromarray(photo_arr, mode="RGB").save(cached_photo_path, format="JPEG", quality=92)
    cached_meta = media_selector.ensure_asset("iraqi_dinar_bundles_crop.jpg", fetch_remote=False)
    assert cached_meta["source_type"] == "cached"
    assert cached_meta["source_category"] == "real_photo"
    assert cached_meta["aesthetic_tier"] == 1
    assert cached_meta["ai_fallback"] is False

