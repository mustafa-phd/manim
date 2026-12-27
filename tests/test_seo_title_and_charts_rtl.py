"""Wave 7B Regression Suite: Live SEO Metadata QC, RTL Counter Right-Anchoring,
and WCAG 2.2 SC 1.4.11 (>= 3.0:1) Track Contrast in components/three_d.py.

Run via:
    pytest -v tests/test_seo_title_and_charts_rtl.py
"""
from __future__ import annotations

import ast
import json
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pytest
from manim import RIGHT

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)

from pipeline import qc_local  # noqa: E402
from components import charts, shot_helpers, three_d  # noqa: E402
from pipeline.theme import C, WCAG_AA_LARGE, contrast_ratio  # noqa: E402

METADATA_SEO_PATH = REPO_ROOT / "videos" / "iraq-digital-govt" / "metadata_seo.md"
THUMB_MANIFEST_PATH = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails" / "manifest.json"
THREE_D_PATH = REPO_ROOT / "components" / "three_d.py"

HEX_LITERAL_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
URL_RE = re.compile(r"https?://[^\s\)\]>»\"'`]+")


def _mob_hex(color_obj) -> str:
    """Normalize a Manim color object or string to uppercase #RRGGBB hex."""
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


# ---------------------------------------------------------------------------
# 1. dist/metadata_seo.md: Live Delivery QC, Title Length & 0 Variant A Overlap
# ---------------------------------------------------------------------------

def test_live_delivery_metadata_seo_check_passes_with_zero_violations():
    """qc_local.check_live_delivery_readiness() must pass the metadata_seo check with 0 violations."""
    audit = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    meta_check = audit["checks"]["metadata_seo"]
    assert meta_check["ok"] is True, f"metadata_seo violations: {meta_check['violations']}"
    assert meta_check["violations"] == []


def test_primary_youtube_title_length_single_line_and_zero_variant_a_overlap():
    """Primary YouTube title must be <= 70 chars, single-line Arabic, with 0 token overlap vs Variant A."""
    meta_text = METADATA_SEO_PATH.read_text(encoding="utf-8")
    title, _, _ = qc_local._extract_primary_title_and_opening(meta_text)

    assert title, "Primary YouTube title missing in dist/metadata_seo.md section 1"
    assert "\n" not in title, f"Primary title must be single-line: {title!r}"
    assert len(title) <= qc_local.MAX_YT_TITLE_CHARS, (
        f"Primary title length {len(title)} exceeds {qc_local.MAX_YT_TITLE_CHARS} chars: {title!r}"
    )
    assert re.search(r"[\u0600-\u06FF]{3,}", title), f"Primary title must be Arabic: {title!r}"

    # Verify zero diacritic-stripped token overlap with Thumbnail Variant A
    thumb_data = json.loads(THUMB_MANIFEST_PATH.read_text(encoding="utf-8"))
    var_a = thumb_data["variants"][thumb_data.get("primary_variant", "variant_a")]
    thumb_tokens = set()
    for key in ("question_primary", "question_secondary"):
        thumb_tokens.update(qc_local._strip_diacritics_tokens(var_a.get(key, "")))

    title_tokens = qc_local._strip_diacritics_tokens(title)
    overlap = sorted(title_tokens & thumb_tokens)
    assert overlap == [], (
        f"Primary title overlaps Variant A thumbnail tokens: {overlap} "
        f"(title={title!r}, variant_a={[var_a.get('question_primary'), var_a.get('question_secondary')]})"
    )


def test_youtube_description_above_the_fold_two_lines_chapters_and_24_deep_urls():
    """Section 3 must have 2 tight above-the-fold lines (<= 160 chars each),
    all 14 canonical chapters (00:00..28:03), and all 24 verified deep HTTPS URLs."""
    meta_text = METADATA_SEO_PATH.read_text(encoding="utf-8")
    _, opening_lines, chapters = qc_local._extract_primary_title_and_opening(meta_text)

    # Above-the-fold 2-line search-intent structure
    assert len(opening_lines) == 2, (
        f"Expected exactly 2 tight above-the-fold opening lines, got {len(opening_lines)}: {opening_lines}"
    )
    for idx, line in enumerate(opening_lines, 1):
        assert 40 <= len(line) <= 160, (
            f"Opening line {idx} length {len(line)} outside 40..160 chars: {line!r}"
        )

    # All 14 canonical chapters preserved (00:00 -> 28:03, strictly monotonic & concise <= 4 words / <= 30 chars)
    assert len(chapters) == 14, f"Expected 14 canonical chapters, got {len(chapters)}"
    assert chapters[0][0] == "00:00"
    assert chapters[0][2] == "المقدمة"
    assert chapters[-1][0] == "28:03"
    assert chapters[-1][2] == "الخاتمة"
    secs = [c[1] for c in chapters]
    assert secs == sorted(secs) and len(set(secs)) == 14
    for ts_str, _, ch_label in chapters:
        assert len(ch_label.split()) <= qc_local.MAX_CHAPTER_TITLE_WORDS, (
            f"Chapter {ts_str} title exceeds {qc_local.MAX_CHAPTER_TITLE_WORDS} words: {ch_label!r}"
        )
        assert len(ch_label) <= qc_local.MAX_CHAPTER_TITLE_CHARS, (
            f"Chapter {ts_str} title exceeds {qc_local.MAX_CHAPTER_TITLE_CHARS} chars: {ch_label!r}"
        )

    # All 24 verified deep HTTPS institutional URLs preserved
    m_src = re.search(r"### المصادر الموثّقة.*?(?=\n---|\Z)", meta_text, flags=re.S)
    assert m_src, "Missing verified sources section in dist/metadata_seo.md"
    urls = [u.rstrip("`.,;:)") for u in URL_RE.findall(m_src.group(0))]
    assert len(urls) == 24, f"Expected 24 verified deep HTTPS URLs, got {len(urls)}"
    for u in urls:
        parsed = urlparse(u)
        assert parsed.scheme == "https", f"Non-HTTPS URL in metadata_seo.md: {u}"
        assert parsed.path not in ("", "/"), f"Bare domain-root URL in metadata_seo.md: {u}"


# ---------------------------------------------------------------------------
# 2. components/charts.py: rtl_counter Right-Anchoring in Both Modes
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("use_font_size", [False, True], ids=["height_mode", "font_size_mode"])
def test_rtl_counter_right_anchored_in_both_modes(use_font_size: bool):
    """rtl_counter must set edge_to_fix == RIGHT and keep the right edge fixed as digits grow."""
    cnt = charts.rtl_counter(
        125000,
        size=120,
        color=C.GOLD,
        decimal_places=0,
        group_with_commas=True,
        use_font_size=use_font_size,
        initial_value=0,
    )
    assert np.array_equal(cnt.edge_to_fix, RIGHT), (
        f"rtl_counter(use_font_size={use_font_size}) edge_to_fix={cnt.edge_to_fix!r} != RIGHT"
    )

    cnt.move_to([2.0, 0.5, 0.0])
    right_at_0 = float(cnt.get_right()[0])

    for val in (7, 42, 1250, 125000):
        cnt.set_value(val)
        right_now = float(cnt.get_right()[0])
        assert right_now == pytest.approx(right_at_0, abs=1e-3), (
            f"rtl_counter(use_font_size={use_font_size}) right edge drifted at value={val}: "
            f"{right_now:.4f} != {right_at_0:.4f}"
        )


def test_shot_counter_wrapper_preserves_right_anchoring():
    """shot_helpers.shot_counter (used across all 12 chapters) must stay right-anchored."""
    cnt = shot_helpers.shot_counter(94, size=140, color=C.GOLD)
    assert np.array_equal(cnt.edge_to_fix, RIGHT)
    cnt.set_value(0)
    right_0 = float(cnt.get_right()[0])
    cnt.set_value(94)
    assert float(cnt.get_right()[0]) == pytest.approx(right_0, abs=1e-3)


# ---------------------------------------------------------------------------
# 3. components/three_d.py: WCAG 2.2 SC 1.4.11 (>= 3.0:1) Track Contrast & Zero Hex
# ---------------------------------------------------------------------------

def test_three_d_zero_raw_hex_literals():
    """components/three_d.py must contain zero raw #RGB/#RRGGBB hex literals."""
    source = THREE_D_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(THREE_D_PATH))
    ast_hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            matches = HEX_LITERAL_RE.findall(node.value)
            if matches:
                ast_hits.append((node.lineno, matches))
    assert not ast_hits, f"Raw hex string literals in three_d.py: {ast_hits}"
    assert not HEX_LITERAL_RE.findall(source), "Raw hex literals found in components/three_d.py source"


def test_three_d_radial_gauge_track_and_arc_meet_wcag_1411():
    """radial_gauge_3d default track & auto-corrected low-contrast tracks must meet >= 3.0:1."""
    gauge = three_d.radial_gauge_3d(0.4642, center_label="46.4%", subtitle="مؤشر النضج")
    track_hex = _mob_hex(gauge.track.get_fill_color())
    arc_hex = _mob_hex(gauge.arc.get_fill_color())

    # Default track (C.TRACK) must pass >= 3.0:1 against #12002B (C.BG) AND card surfaces
    for surface_name, bg_hex in (
        ("BG (#12002B)", C.BG),
        ("SURFACE", C.SURFACE),
        ("SURFACE_DEEP", C.SURFACE_DEEP),
        ("INDIGO", C.INDIGO),
        ("CREAM", C.CREAM),
    ):
        ratio = contrast_ratio(track_hex, bg_hex)
        assert ratio >= WCAG_AA_LARGE, (
            f"radial_gauge_3d track {track_hex} on {surface_name} ({bg_hex}) "
            f"failed SC 1.4.11: {ratio:.2f}:1 < {WCAG_AA_LARGE}:1"
        )

    assert contrast_ratio(arc_hex, C.BG) >= WCAG_AA_LARGE

    # Passing a low-contrast track or arc color must auto-upgrade via ensure_contrast
    gauge_low = three_d.radial_gauge_3d(0.55, color=C.SURFACE_DEEP, track_color=C.SURFACE)
    upgraded_track = _mob_hex(gauge_low.track.get_fill_color())
    upgraded_arc = _mob_hex(gauge_low.arc.get_fill_color())
    assert contrast_ratio(upgraded_track, C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(upgraded_track, C.SURFACE) >= WCAG_AA_LARGE
    assert contrast_ratio(upgraded_arc, C.BG) >= WCAG_AA_LARGE


def test_three_d_bar_orbital_plaque_and_tower_tracks_meet_wcag_1411():
    """bar_chart_3d, orbital_network_3d, institutional_plaque_3d, and building_tower_3d
    rails/borders/tracks must all satisfy WCAG 2.2 SC 1.4.11 (>= 3.0:1)."""
    # 1. bar_chart_3d plinth stroke, trim, and bar fills (including low-contrast input)
    chart = three_d.bar_chart_3d(
        [46.4, 91.4, 99.6],
        labels=["العراق", "الأردن", "السعودية"],
        colors=[C.SURFACE_DEEP, C.INDIGO, C.GOLD],
        is_percent=True,
    )
    plinth = chart.base.submobjects[0]
    plinth_trim = chart.base.submobjects[1]
    assert contrast_ratio(_mob_hex(plinth.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(plinth.get_stroke_color()), C.SURFACE) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(plinth_trim.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(plinth_trim.get_fill_color()), C.SURFACE) >= WCAG_AA_LARGE
    for bar_grp in chart.bars.submobjects:
        col_prism = bar_grp.submobjects[0]
        assert contrast_ratio(_mob_hex(col_prism.get_fill_color()), C.BG) >= WCAG_AA_LARGE
        assert contrast_ratio(_mob_hex(col_prism.get_stroke_color()), C.BG) >= WCAG_AA_LARGE

    # 2. orbital_network_3d hub, orbit ring, satellites, and connectors
    net = three_d.orbital_network_3d(
        "الوزارة",
        ["البيانات", "الخدمات", "الأمن"],
        center_color=C.SURFACE_DEEP,
        node_colors=[C.SURFACE, C.INDIGO, C.TEAL],
    )
    assert contrast_ratio(_mob_hex(net.hub.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(net.orbit_ring.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    for sat in net.nodes.submobjects:
        assert contrast_ratio(_mob_hex(sat.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    for conn in net.connectors.submobjects:
        assert contrast_ratio(_mob_hex(conn.get_color()), C.BG) >= WCAG_AA_LARGE

    # 3. institutional_plaque_3d on dark surface (C.SURFACE) and light card surface (C.CREAM)
    for card_bg in (C.SURFACE, C.CREAM):
        plaque = three_d.institutional_plaque_3d(
            "مؤشر النضج",
            value_text="46.4%",
            body_color=card_bg,
            accent=card_bg,  # deliberately zero-contrast accent must auto-upgrade
        )
        top_trim = plaque.trim.submobjects[0]
        main_slab = plaque.slab.submobjects[1]
        assert contrast_ratio(_mob_hex(top_trim.get_fill_color()), card_bg) >= WCAG_AA_LARGE
        assert contrast_ratio(_mob_hex(main_slab.get_stroke_color()), card_bg) >= WCAG_AA_LARGE

    # 4. building_tower_3d podium stroke, tier borders, and crown
    tower = three_d.building_tower_3d(label="المركز الوطني", floors=3, accent=C.SURFACE_DEEP)
    assert contrast_ratio(_mob_hex(tower.podium.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(tower.crown.get_fill_color()), C.BG) >= WCAG_AA_LARGE
    for tier in tower.tiers.submobjects:
        block = tier.submobjects[0]
        band = tier.submobjects[1]
        assert contrast_ratio(_mob_hex(block.get_stroke_color()), C.BG) >= WCAG_AA_LARGE
        assert contrast_ratio(_mob_hex(band.get_fill_color()), C.BG) >= WCAG_AA_LARGE
