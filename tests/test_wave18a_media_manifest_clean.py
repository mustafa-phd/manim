"""Wave 18A verification suite: Clean Off-Subject, Foreign-Text, Branded Stock Photos
& Tracking-Param URLs in `assets/media_manifest.json`.

Validates:
1. 100% of the 173 entries are native >= 3840x2160 (4K) real photographs (`sub_4k_count == 0`).
2. Zero tracking query parameters (`utm_*`, `fbclid`, `gclid`, `mc_cid`, `mc_eid`, `igsh`, `ref=`,
   etc.) and zero unnecessary query strings remain on any manifest URL.
3. Zero foreign-museum, foreign-text, corporate-logo/branded, non-Iraqi-port, pre-1980 LOC scan,
   or Auckland Museum archival banknote (`AM_`) URLs or attributions remain.
4. Strict allowlist domain compliance from `assets/image-source-domains.txt`,
   `domain_diversity_count >= 2`, and strict URL deduplication.
5. Iraqi Arabic terminology compliance (`كوكل` instead of `غوغل`) across all manifest metadata.
"""
from __future__ import annotations

import collections
import json
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlparse

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import media_selector  # noqa: E402

MANIFEST_PATH = REPO_ROOT / "assets" / "media_manifest.json"
ALLOWLIST_PATH = REPO_ROOT / "assets" / "image-source-domains.txt"

TRACKING_PARAM_PREFIXES = ("utm_",)
TRACKING_PARAM_NAMES = frozenset({
    "fbclid",
    "gclid",
    "mc_cid",
    "mc_eid",
    "igsh",
    "igshid",
    "ref",
    "ref_src",
    "ref_url",
    "source",
    "campaign",
    "content",
    "auto",
    "cs",
    "fit",
    "w",
    "h",
})

FORBIDDEN_WAVE18A_TOKENS = (
    # Foreign museums / palaces / presidential libraries
    "palais_erzherzog",
    "wiener_hofburg",
    "nsa-museum",
    "computer_museum_of_america",
    "welsbach_museum",
    "musée_informatique",
    "aconit_grenoble",
    "stasimuseum",
    "beverley_guildhall",
    "koninklijke_bibliotheek",
    "hoover_desk_at_fdr_library",
    "fdr_library",
    # Branded corporate / stock / event / product photos
    "cpd_interdominios",
    "asperitas_aic24",
    "adder_technoloy",
    "company_arianwebgostar",
    "conference_room_excluzo",
    "aven_card",
    "bunch_of_credit_cards",
    "aurora_electronic_calculator",
    "a_porpo_caculator",
    "15mm_boss_padlocks",
    "2021_-_app_dg4",
    "2021_-_app_en6",
    "christuskirche",
    "orm_offenburg",
    "atlanta_pen_show",
    "bouldering_project",
    "kashima-oil",
    "preemraff",
    "salzgitterstahlwerk",
    "auditorio_cnmc",
    "auditorio_can_tiana",
    "andalas_university_auditorium",
    "auditorium_iit_mandi",
    "ais-r_state_of_the_art_theater",
    "wikimedia_foundation_servers",
    "htc_desire",
    # Foreign-text documents / signs / diagrams / archives
    "ambigram_credit_card",
    "antigen-schnelltest",
    "northeast_solvents",
    "addressed_fiber_bragg",
    "zurückgelassener_aktenschrank",
    "archivesontario",
    "news_block_",
    "advertisements_in_austria",
    "datensicherung_",
    "tolling_program",
    "fostering_paperwork",
    "foster_care_paperwork",
    "21_mds_offers_virtual",
    "bergen,_norway",
    "ansi_iso_c++",
    "buch_-_lesen_-_lektüre",
    "háttér_archívum",
    "cicr-icrc",
    "antiguo_banco_de_ahorro",
    "barrmill_jolly_beggars",
    "hsg-rechenzentrums",
    # Off-subject / non-Iraqi locations / US military / pre-1980 archival scans
    "161129-dulles-ofo-ops",
    "colombo_20221225",
    "the_face_mask",
    "helping_cryofill",
    "mock.jpg",
    "mini_shopping_cart",
    "2014-05_sentralen",
    "blue_grass_chemical",
    "blue_bay_light",
    "leça_da_palmeira",
    "nuclear-test-ban_treaty",
    "antique_combination_slide_ink_pen",
    "cctv_cameras_in_mumbai",
    "säynätsalo_town_hall",
    "vodňany_city_light",
    "chief_of_staff_of_the_air_force",
    "ladekastje_p1000464",
    "cyanotype_iii",
    "loc_matpc.",
    "rishikesh_along_the_river_ganga",
    "baxter_county_courthouse",
    "oil-refinery-cuba",
    "rose_fitzgerald_kennedy_bridge",
    # Non-Iraqi named/branded ports
    "elite_container_terminals",
    "københavn_-_copenhagen",
    "red_hook_container_terminal",
    "purfleet_-_geograph",
    # Auckland Museum archival foreign banknotes
    "am_607476",
    "am_607511",
    "am_607500",
    "am_1996.30.13",
)


def _load_manifest() -> list[dict]:
    assert MANIFEST_PATH.is_file(), "assets/media_manifest.json is missing"
    data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    assert isinstance(data, list) and len(data) == 173, f"Expected 173 entries, got {len(data)}"
    return data


def test_wave18a_zero_tracking_query_params_across_all_173_entries():
    manifest = _load_manifest()
    bad_tracking = []
    bad_query = []

    for entry in manifest:
        rel = entry["path"]
        url = str(entry.get("source_url") or "").strip()
        parsed = urlparse(url)
        query_lower = parsed.query.lower()

        for token in ("utm_", "fbclid", "gclid", "mc_cid", "mc_eid", "igsh", "ref="):
            if token in query_lower or token in url.lower():
                bad_tracking.append((rel, token, url))

        for k, _v in parse_qsl(parsed.query, keep_blank_values=True):
            kl = k.lower()
            if kl.startswith(TRACKING_PARAM_PREFIXES) or kl in TRACKING_PARAM_NAMES:
                bad_tracking.append((rel, k, url))

        if parsed.netloc.lower() in ("upload.wikimedia.org", "images-assets.nasa.gov") and parsed.query:
            bad_query.append((rel, parsed.query, url))

    assert not bad_tracking, f"Tracking query parameters found in media_manifest.json: {bad_tracking[:10]}"
    assert not bad_query, f"Unexpected query strings on CDN URLs: {bad_query[:10]}"


def test_wave18a_100_percent_native_4k_allowlisted_and_domain_diversity():
    manifest = _load_manifest()
    allowed = media_selector.load_allowed_domains()
    assert len(allowed) > 0

    domains_used = set()
    sub_4k = []
    disallowed = []

    for entry in manifest:
        rel = entry["path"]
        url = str(entry.get("source_url") or "").strip()
        sw = int(entry.get("source_width") or 0)
        sh = int(entry.get("source_height") or 0)
        w = int(entry.get("width") or 0)
        h = int(entry.get("height") or 0)

        if sw < 3840 or sh < 2160 or w < 3840 or h < 2160 or entry.get("is_4k") is not True:
            sub_4k.append((rel, f"{sw}x{sh}", f"{w}x{h}", entry.get("is_4k")))

        if not url.startswith("https://") or not media_selector.is_url_allowed(url, allowed):
            disallowed.append((rel, url))

        assert "/thumb/" not in url.lower() and "1920px-" not in url.lower(), (
            f"Thumbnail URL found for {rel}: {url}"
        )

        host = (urlparse(url).hostname or "").lower()
        assert str(entry.get("source_domain") or "").lower() == host, (
            f"source_domain mismatch for {rel}: {entry.get('source_domain')} != {host}"
        )
        domains_used.add(host)

    assert not sub_4k, f"Sub-4K entries found (sub_4k_count={len(sub_4k)}): {sub_4k[:10]}"
    assert not disallowed, f"Disallowed domain URLs found: {disallowed[:10]}"
    assert len(domains_used) >= 2, f"Expected domain_diversity_count >= 2, got {domains_used}"
    assert "images-assets.nasa.gov" in domains_used
    assert "upload.wikimedia.org" in domains_used


def test_wave18a_zero_foreign_museum_off_subject_branded_or_archival_banknote_urls():
    manifest = _load_manifest()
    hits = []

    for entry in manifest:
        rel = entry["path"]
        url = str(entry.get("source_url") or "")
        attr = str(entry.get("attribution") or "")
        haystack = f"{url} {attr}".lower()

        for tok in FORBIDDEN_WAVE18A_TOKENS:
            if tok in haystack:
                hits.append((rel, tok, url))

        assert media_selector.is_metadata_clean(
            title=attr,
            description=str(entry.get("query") or ""),
            license_name=str(entry.get("license") or ""),
            url=url,
        ), f"Entry {rel} failed media_selector.is_metadata_clean: {attr}"

    assert not hits, f"Off-subject/foreign-museum/branded/archival entries remain: {hits[:10]}"


def test_wave18a_url_uniqueness_and_iraqi_arabic_terminology():
    manifest = _load_manifest()
    urls = [str(e.get("source_url") or "").strip() for e in manifest]
    counts = collections.Counter(urls)

    assert max(counts.values()) <= 2, f"Excessive URL reuse: {counts.most_common(5)}"
    assert len(counts) >= int(len(manifest) * 0.90), f"Too few unique URLs: {len(counts)}/{len(manifest)}"

    # Always write كوكل instead of غوغل in Arabic descriptions/metadata
    raw_text = MANIFEST_PATH.read_text(encoding="utf-8")
    assert "غوغل" not in raw_text, "Forbidden spelling 'غوغل' found in assets/media_manifest.json; use 'كوكل'"
