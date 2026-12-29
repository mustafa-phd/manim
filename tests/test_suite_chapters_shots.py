"""Consolidated Domain Suite: Chapters 01-14, Canonical HD Clips & Reusable Components."""
from __future__ import annotations

import ast
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
EPISODE_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = EPISODE_DIR / "chapters"
CLIPS_DIR = EPISODE_DIR / "clips"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(EPISODE_DIR) not in sys.path:
    sys.path.insert(0, str(EPISODE_DIR))

from components import arabic, icons, tokens  # noqa: E402
from components.tokens import C, MIN_FONT_SIZE, alpha_composite_hex, contrast_ratio  # noqa: E402

FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"
_BANNED_DISCLAIMER = "رسم" + " " + "توضيحي"
SHOT_FILES = sorted(CHAPTERS_DIR.glob("shots*.py"))
DRIVERS_FILE = CHAPTERS_DIR / "drivers.py"
_RELATIONAL_METHODS = frozenset({
    "next_to", "align_to", "arrange", "arrange_in_grid", "to_edge", "to_corner",
})
_RAW_POSITION_METHODS = frozenset({"move_to", "shift", "set_x", "set_y"})


def _is_animate_chain(node: ast.AST) -> bool:
    """Return True if an ast.Call is invoked on a `.animate...` builder chain."""
    cur = node
    while True:
        if isinstance(cur, ast.Attribute):
            if cur.attr == "animate":
                return True
            cur = cur.value
        elif isinstance(cur, ast.Call):
            cur = cur.func
        else:
            return False


# ---------------------------------------------------------------------------
# 1. Chapters 01-14 Structural Integrity, 3D Parity & Honest Relational Layout
# ---------------------------------------------------------------------------

def test_all_14_chapters_shots_and_drivers_integrity():
    assert len(SHOT_FILES) == 14, f"Expected 14 shots*.py files, found {len(SHOT_FILES)}"
    assert DRIVERS_FILE.is_file(), "Consolidated chapters/drivers.py must exist"
    assert not list(CHAPTERS_DIR.glob("anim[0-9][0-9]_*.py")), "Legacy anim01..14 wrappers must be consolidated"

    drivers_tree = ast.parse(DRIVERS_FILE.read_text(encoding="utf-8"), filename=str(DRIVERS_FILE))
    driver_classes = {
        n.name for n in drivers_tree.body
        if isinstance(n, ast.ClassDef) and any(isinstance(b, ast.Name) and b.id == "ChapterDriver" for b in n.bases)
    }
    assert driver_classes == {f"Chapter{i:02d}" for i in range(1, 15)}

    rel_calls, raw_pos_calls = 0, 0
    static_raw_violations: list[str] = []
    for shot_path in SHOT_FILES:
        src = shot_path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in src, f"Forbidden Google spelling in {shot_path.name}"
        assert _BANNED_DISCLAIMER not in src, f"Banned disclaimer in {shot_path.name}"
        assert "FadeOut(" not in src, f"FadeOut forbidden in {shot_path.name}"
        assert "MarkupText(" not in src, f"Raw MarkupText forbidden in {shot_path.name}"
        tree = ast.parse(src, filename=str(shot_path))
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.startswith("S"):
                bases = {b.id for b in node.bases if isinstance(b, ast.Name)}
                assert bases == {"ShotScene"}, (
                    f"{shot_path.name}:{node.name} must inherit exclusively from ShotScene (got {sorted(bases)})"
                )
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                name = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
                if name in _RELATIONAL_METHODS:
                    rel_calls += 1
                elif name in _RAW_POSITION_METHODS:
                    raw_pos_calls += 1
                    if not _is_animate_chain(node.func):
                        static_raw_violations.append(f"{shot_path.name}:L{node.lineno}:{name}")
    assert not static_raw_violations, (
        f"Static raw coordinate calls forbidden in shots*.py: {static_raw_violations}"
    )
    assert rel_calls > 0 and rel_calls / (rel_calls + raw_pos_calls) >= 0.85, (
        f"Pure Manim relational layout share below 85% (relational={rel_calls}, raw_pos={raw_pos_calls})"
    )


@pytest.mark.requires_manim
def test_3d_prism_zero_stroke_and_level_base_plinths():
    """Verify every Prism() in charts.py & three_d.py sets stroke_width=0 and tilt_deg keeps bases level."""
    for rel_path in ("components/charts.py", "components/three_d.py"):
        src_path = REPO_ROOT / rel_path
        tree = ast.parse(src_path.read_text(encoding="utf-8"), filename=str(src_path))
        prism_count = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
            if fn != "Prism":
                continue
            prism_count += 1
            sw_kw = next((kw for kw in node.keywords if kw.arg == "stroke_width"), None)
            assert sw_kw is not None and isinstance(sw_kw.value, ast.Constant) and sw_kw.value.value == 0, (
                f"{rel_path}:L{node.lineno} Prism() must set stroke_width=0"
            )
        if rel_path == "components/charts.py":
            assert prism_count > 0, f"Expected Prism() calls in {rel_path}"

    from components.charts import progress_bar_rtl, rtl_timeline_3d, timeline_nodes_rtl

    def _assert_level(mob, label: str):
        pts = mob.get_all_points()
        assert len(pts) > 0, f"{label} has no geometry points"
        x_min, x_max = pts[:, 0].min(), pts[:, 0].max()
        left_y = pts[pts[:, 0] <= x_min + 1e-3][:, 1].min()
        right_y = pts[pts[:, 0] >= x_max - 1e-3][:, 1].min()
        assert abs(left_y - right_y) < 1e-2, f"{label} base tilted: left_y={left_y:.4f} vs right_y={right_y:.4f}"

    tl = rtl_timeline_3d([("2024", "البداية"), ("2026", "التطبيق")], tilt_deg=18)
    _assert_level(tl.rail, "rtl_timeline_3d.rail")
    pb = progress_bar_rtl("جاهزية", 0.65, value_text="65%", tilt_deg=18)
    _assert_level(pb.track, "progress_bar_rtl.track")
    tl_h = timeline_nodes_rtl([("2024", "البداية"), ("2026", "التطبيق")], orientation="horizontal", tilt_deg=18)
    _assert_level(tl_h.rail, "timeline_nodes_rtl.rail")


def test_all_140_canonical_hd_clips_present_and_1280x720(pil_image):
    assert CLIPS_DIR.is_dir()
    assert not (EPISODE_DIR / "Clips").exists()
    pngs = sorted(CLIPS_DIR.glob("*.png"))
    assert len(pngs) == 140, f"Expected 140 HD clips PNGs, found {len(pngs)}"

    for p in (pngs[0], pngs[len(pngs) // 2], pngs[-1]):
        with pil_image.open(p) as im:
            assert im.size == (1280, 720), f"{p.name} is {im.size}, expected 1280x720"


def test_evergreen_script_round36_clean():
    script = (EPISODE_DIR / "script-round36.txt").read_text(encoding="utf-8")
    assert FORBIDDEN_GOOGLE_AR not in script
    assert _BANNED_DISCLAIMER not in script


# ---------------------------------------------------------------------------
# 2. Reusable Components: Headless Safety, Tokens/WCAG, Arabic & Icons
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("module_name", ["components.tokens", "components.cues", "components.icons", "components.arabic"])
def test_headless_import_safety_never_imports_manim(module_name: str):
    code = f"import sys; sys.modules['manim'] = None; import {module_name}; assert sys.modules.get('manim') is None"
    res = subprocess.run([sys.executable, "-c", code], cwd=str(REPO_ROOT), capture_output=True, text=True, timeout=30)
    assert res.returncode == 0, f"{module_name} failed headless import:\n{res.stderr}"


def test_components_tokens_wcag_aa_and_sc_1_4_11():
    assert MIN_FONT_SIZE >= 38
    pairs = tokens.validate_all_wcag_pairs()
    assert len(pairs) >= 12
    for fg_name, bg_name, ratio, is_large in pairs:
        assert ratio >= (3.0 if is_large else 4.5), f"{fg_name}/{bg_name}: {ratio:.2f}"

    # Alpha-composited track/border contrast meets WCAG 2.2 SC 1.4.11 (>= 3.0:1)
    for bg in (C.BG, C.SURFACE, C.INDIGO):
        comp = alpha_composite_hex(C.BORDER, bg, 1.0)
        assert contrast_ratio(comp, bg) >= 3.0


def test_components_arabic_normalizer_and_icons_containment(tmp_path: Path):
    assert arabic._norm_ar_match_token("إِنَّ") == arabic._norm_ar_match_token("إن")
    assert arabic.AR_FONT == "Noto Kufi Arabic"

    # Direct icon resolution & containment security
    resolved = icons.resolve_icon_path("shield-check", pack="bootstrap")
    assert resolved.is_file() and resolved.suffix == ".svg"
    for unsafe in ("../etc/passwd", "/etc/passwd", "foo\x00bar.svg"):
        with pytest.raises(ValueError):
            icons.resolve_icon_path(unsafe)
    with pytest.raises(FileNotFoundError):
        icons.resolve_icon_path("definitely-nonexistent-icon-xyz-999", icons_root=tmp_path)


@pytest.mark.requires_numpy
@pytest.mark.requires_pil
def test_components_plates_grading_when_numpy_available(pil_image):
    from components import plates

    img = pil_image.new("RGB", (320, 180), (180, 120, 60))
    graded = plates.grade_image(img)
    assert graded.size == (320, 180)


@pytest.mark.requires_manim
def test_rtl_arabic_multiline_alignment_and_list_helpers():
    from components.arabic import ar, ar_bullets, ar_lines, ar_paragraph
    from components.badges import fit_arabic_text
    from components.layout import SAFE_X, SAFE_Y, SAFE_Y_BOTTOM, place_rtl, rtl_stack

    # 1. Multi-line ar() defaults to RIGHT alignment (not Pango LTR left)
    ml = ar("السطر الأول أطول بكثير من الثاني\nقصير", size=40)
    assert getattr(ml, "_is_ar_multiline", False) and len(ml.submobjects) == 2
    r0, r1 = ml.submobjects[0].get_right()[0], ml.submobjects[1].get_right()[0]
    l0, l1 = ml.submobjects[0].get_left()[0], ml.submobjects[1].get_left()[0]
    assert abs(r0 - r1) < 1e-2, f"Expected right-aligned lines, got rights {r0:.3f} vs {r1:.3f}"
    assert abs(l0 - l1) > 0.3, "Unequal-length lines should not share a left edge"

    # Explicit CENTER alignment centers lines
    ml_c = ar("السطر الأول أطول بكثير من الثاني\nقصير", size=40, alignment="CENTER")
    assert abs(ml_c.submobjects[0].get_center()[0] - ml_c.submobjects[1].get_center()[0]) < 1e-2

    # 2. ar_lines, ar_paragraph, fit_arabic_text all right-align by default
    for mob in (
        ar_lines(["عنوان طويل جداً للتجربة", "قصير"], size=40),
        ar_paragraph("هذا نص عربي متعدد الأسطر يوضح التزام المحاذاة من اليمين إلى اليسار", max_width=5.2, size=38),
        fit_arabic_text("هذا نص عربي متعدد الأسطر يوضح التزام المحاذاة من اليمين", max_width=4.6, size=38),
    ):
        assert len(mob.submobjects) >= 2
        rights = [m.get_right()[0] for m in mob.submobjects]
        assert max(rights) - min(rights) < 1e-2, f"Expected right-aligned stack, got rights={rights}"

    # 3. Bullet list puts markers on the RIGHT
    bullets = ar_bullets(["التحول الرقمي الحكومي", "توحيد الخدمات الإلكترونية"], size=38, max_width=8.0)
    for row in bullets.rows:
        assert row.marker.get_left()[0] >= row.text_mob.get_right()[0] - 1e-2
    marker_rights = [row.marker.get_right()[0] for row in bullets.rows]
    assert max(marker_rights) - min(marker_rights) < 1e-2

    # 4. rtl_stack defaults to aligned_edge=RIGHT and place_rtl respects SMPTE + caption floor
    stack = rtl_stack(ar("سطر طويل جداً في الأعلى", size=40), ar("قصير", size=40))
    assert abs(stack.submobjects[0].get_right()[0] - stack.submobjects[1].get_right()[0]) < 1e-2
    place_rtl(stack, top_y=2.8)
    assert stack.get_right()[0] <= SAFE_X + 1e-3
    assert stack.get_left()[0] >= -SAFE_X - 1e-3
    assert stack.get_top()[1] <= SAFE_Y + 1e-3
    assert stack.get_bottom()[1] >= SAFE_Y_BOTTOM - 1e-3


@pytest.mark.requires_manim
def test_rich_rtl_infographic_helpers_and_chapter_exports():
    from chapters import _helpers
    from components import shot_helpers
    from components.arabic import ar_title
    from components.badges import kpi_badge
    from components.cards import panel
    from components.layout import SAFE_X, SAFE_Y_BOTTOM
    from components.sync import effective_font_size_for_mobject
    from components.tokens import SIZE
    from manim import Cylinder, Prism, Sphere, Surface

    # Legacy unused 2D gauge must be deleted from components.shot_helpers
    assert not hasattr(shot_helpers, "gauge")
    assert "gauge" not in shot_helpers.__all__

    # Verify typography scale tiers & safe margin constants
    assert SIZE.hero_kpi > SIZE.headline > SIZE.subhead >= SIZE.body >= 38
    assert SAFE_Y_BOTTOM == -3.20

    # KPI badge, progress bar, timeline nodes
    badge = kpi_badge("85%", "الإنجاز الرقمي", width=5.2, icon_name="check-circle-fill")
    assert badge.accent_bar.get_center()[0] > badge.content.get_center()[0]

    pbar = _helpers.progress_bar_rtl("جاهزية البنية التحتية", 0.72, value_text="72%", width=6.6)
    assert getattr(pbar, "_is_3d", False) and isinstance(pbar.track, Prism) and isinstance(pbar.fill, Prism)
    assert abs(pbar.fill.get_right()[0] - pbar.track.get_right()[0]) < 1e-2
    assert pbar.label_mob.get_center()[0] > pbar.value_mob.get_center()[0]

    tl_v = _helpers.timeline_nodes_rtl([("2023", "إطلاق البوابة"), ("2025", "توسيع الخدمات")], orientation="vertical")
    assert getattr(tl_v, "_is_3d", False) and isinstance(tl_v.rail, Prism)
    assert all(isinstance(n, Sphere) for n in tl_v.nodes) and len(tl_v.labels) == 2
    for row in tl_v.rows:
        assert row.node.get_left()[0] >= row.text_mob.get_right()[0] - 1e-2

    tl_h = _helpers.timeline_nodes_rtl([("أيار 2025", "البداية"), ("تشرين 2026", "التوسع")], orientation="horizontal")
    assert getattr(tl_h, "_is_3d", False)
    assert any(isinstance(m, Prism) for m in tl_h.rail.get_family())
    assert any(isinstance(m, Sphere) for m in tl_h.nodes.get_family())
    assert any(isinstance(m, Cylinder) for m in tl_h.nodes.get_family())
    assert len(tl_h.labels) == 2
    assert tl_h.nodes[0].get_center()[0] > tl_h.nodes[-1].get_center()[0]

    # Studio charts, gauges, KPI row
    bchart = _helpers.bar_chart_rtl(
        [("بغداد", 82), ("البصرة", 64), ("نينوى", 48)],
        is_percent=True,
    )
    assert getattr(bchart, "_is_3d", False) and len(bchart.rows) == 3
    assert all(isinstance(r.track, Prism) and isinstance(r.fill, Prism) for r in bchart.rows)
    assert bchart.rows[0].fill.width > bchart.rows[2].fill.width

    gauge = _helpers.gauge_rtl(76, "نسبة التغطية الرقمية")
    assert getattr(gauge, "_is_3d", False) and isinstance(gauge.arc, Surface) and isinstance(gauge.core, Cylinder)
    assert effective_font_size_for_mobject(gauge.label_mob) >= MIN_FONT_SIZE - 0.1
    assert gauge.label_mob.get_top()[1] < gauge.ring.get_bottom()[1]
    gauge_non_pct = _helpers.gauge_rtl(50, "نسبة غير معلنة", value_text="؟", is_percent=False)
    assert isinstance(gauge_non_pct.arc, Surface) and gauge_non_pct.value_mob is not None

    kpis = _helpers.kpi_row_rtl([("85%", "الإنجاز"), ("14", "وزارة"), ("24/7", "توفر")])
    assert kpis.badges[0].get_center()[0] > kpis.badges[-1].get_center()[0]
    assert kpis.width <= 11.4

    # RTLGrid: header logo clearance, body_bounds, columns, grid_2x2, split
    grid = _helpers.rtl_grid()
    full_hdr = grid.header_zone("التحول الرقمي في العراق", kicker="الفصل الأول", subtitle="نظرة شاملة")
    assert full_hdr.get_right()[0] <= SAFE_X + 1e-2
    assert full_hdr.get_left()[0] >= grid.LOGO_CLEAR_LEFT_X - 0.05

    hdr = grid.header_zone("ركائز التحول الرقمي", title_size=50)
    g2 = grid.grid_2x2(
        [
            panel(ar_title("الخدمة الأولى", size=40, max_width=4.0), width=4.8, min_height=1.7),
            panel(ar_title("الخدمة الثانية", size=40, max_width=4.0), width=4.8, min_height=1.7),
            panel(ar_title("الخدمة الثالثة", size=40, max_width=4.0), width=4.8, min_height=1.7),
            panel(ar_title("الخدمة الرابعة", size=40, max_width=4.0), width=4.8, min_height=1.7),
        ],
        header_mob=hdr,
    )
    assert g2.get_top()[1] < hdr.get_bottom()[1]
    assert g2.get_bottom()[1] >= SAFE_Y_BOTTOM - 1e-2
    assert g2.get_right()[0] <= SAFE_X + 1e-2
    assert g2.get_left()[0] >= -SAFE_X - 1e-2

    # Zero broken exports in components.__all__
    import components

    for sym in components.__all__:
        assert getattr(components, sym) is not None


def test_fail_fast_plates_frame_linter_and_percent_bar_scale(tmp_path, monkeypatch):
    """Verify Wave 29A contracts: fail-fast plates, FrameLinter/ShotScene, decoupling, and truthful % bar scale."""
    import components
    from pipeline import common

    # 1. Fail-fast photographic plate contract: missing assets raise FileNotFoundError & never write indigo cache
    if importlib.util.find_spec("PIL") is not None:
        from components import plates, realmedia

        with pytest.raises(FileNotFoundError, match="missing_photo.jpg"):
            plates.open_asset_rgb(tmp_path, "ch01", "missing_photo.jpg", allow_remote=False)

        engine = plates.ChapterPlateEngine("ch01", real_root=tmp_path, offline=True)
        with pytest.raises(FileNotFoundError, match="nonexistent_plate.jpg"):
            engine.open("nonexistent_plate.jpg")

        cache_dir = tmp_path / "bg_cache"
        monkeypatch.setattr(realmedia, "GRADED", cache_dir)
        monkeypatch.setattr(realmedia, "REAL", tmp_path / "bgs")
        with pytest.raises(FileNotFoundError, match="nonexistent_bg_plate_xyz"):
            realmedia.render_bg_plate("nonexistent_bg_plate_xyz")
        assert not list(cache_dir.glob("*")), "Fail-fast render_bg_plate must never write an indigo fallback to cache"

    # 2. Architectural decoupling & FrameLinter/ShotScene hierarchy (AST verified headlessly)
    plates_src = (REPO_ROOT / "components" / "plates.py").read_text(encoding="utf-8")
    assert "pipeline.media_selector" not in plates_src
    realmedia_src = (REPO_ROOT / "components" / "realmedia.py").read_text(encoding="utf-8")
    assert "iraq-digital-govt" not in realmedia_src

    sync_tree = ast.parse((REPO_ROOT / "components" / "sync.py").read_text(encoding="utf-8"))
    classes = {n.name: n for n in sync_tree.body if isinstance(n, ast.ClassDef)}
    assert {"WordCuedScene", "FrameLinter", "SyncedChapterScene", "ShotScene"} <= set(classes)
    synced_bases = {b.id for b in classes["SyncedChapterScene"].bases if isinstance(b, ast.Name)}
    shot_bases = {b.id for b in classes["ShotScene"].bases if isinstance(b, ast.Name)}
    assert "FrameLinter" in synced_bases and "WordCuedScene" in synced_bases
    assert "FrameLinter" in shot_bases and "ThreeDScene" in shot_bases
    shot_src = ast.get_source_segment((REPO_ROOT / "components" / "sync.py").read_text(encoding="utf-8"), classes["ShotScene"]) or ""
    assert "SyncedChapterScene." not in shot_src
    assert "ShotScene" in components._EXPORT_MAP

    # Zero dangling lazy exports in components/__init__.py and pipeline/common.py
    for export_map in (
        {k: m for k, (m, _) in components._EXPORT_MAP.items()},
        dict(common._LAZY_EXPORTS),
    ):
        for sym, mod_name in export_map.items():
            mod_path = REPO_ROOT / (mod_name.replace(".", "/") + ".py")
            mod_tree = ast.parse(mod_path.read_text(encoding="utf-8"))
            defined = set()
            for node in mod_tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defined.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        if isinstance(t, ast.Name):
                            defined.add(t.id)
                        elif isinstance(t, ast.Tuple):
                            for elt in t.elts:
                                if isinstance(elt, ast.Name):
                                    defined.add(elt.id)
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    defined.add(node.target.id)
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    for alias in node.names:
                        defined.add(alias.asname or alias.name)
            assert sym in defined, f"Dangling lazy export {sym!r} -> {mod_name}"

    # 3. Truthful percentage scale in bar_chart_rtl (_resolve_bar_scale_max)
    charts_tree = ast.parse((REPO_ROOT / "components" / "charts.py").read_text(encoding="utf-8"))
    fn_node = next(
        n for n in charts_tree.body
        if isinstance(n, ast.FunctionDef) and n.name == "_resolve_bar_scale_max"
    )
    ns: dict = {}
    exec(compile(ast.Module(body=[fn_node], type_ignores=[]), "charts.py", "exec"), ns)
    resolve_max = ns["_resolve_bar_scale_max"]
    assert resolve_max([12.0, 25.0], max_value=None, is_percent=True, show_scale_axis=False) == 100.0
    assert resolve_max([12.0, 25.0], max_value=25.0, is_percent=True, show_scale_axis=False) == 100.0
    assert resolve_max([12.0, 25.0], max_value=30.0, is_percent=True, show_scale_axis=True) == 30.0
    assert resolve_max([12.0, 125.0], max_value=None, is_percent=True, show_scale_axis=False) == 125.0
    assert resolve_max([12.0, 25.0], max_value=None, is_percent=False, show_scale_axis=False) == 25.0


@pytest.mark.requires_numpy
def test_bidi_percents_dead_api_removal_and_headless_imports():
    """Verify BiDi decimal percents, dead-API removal, and headless import safety without PIL/numpy."""
    import subprocess

    import components
    from components import arabic, plates, realmedia

    # 1. Arabic BiDi decimal percents: consistent ASCII %, left of digits inside LRI..PDI, idempotent
    for raw, expected_token in (
        ("1.5%", "%1.5"),
        ("2.5٪", "%2.5"),
        ("1.5 %", "%1.5"),
        ("-15%", "-%15"),
        ("%1.5", "%1.5"),
    ):
        expr = arabic.ar_numeric_expr(raw)
        assert expected_token in expr and "٪" not in expr
        assert expr.startswith(arabic.LRI) and expr.endswith(arabic.PDI)
        assert arabic.ar_numeric_expr(expr) == expr

    prep = arabic.prepare_arabic_text("سقف العمولة 1.5% إلى 2.5٪ لكل عملية")
    assert f"{arabic.LRI}%1.5{arabic.PDI}" in prep
    assert f"{arabic.LRI}%2.5{arabic.PDI}" in prep
    assert "٪" not in prep

    # 2. Dead indigo backdrop removed; no private _ exports in realmedia.__all__; 8K plate default
    assert not hasattr(plates, "make_clean_indigo_backdrop")
    assert not hasattr(realmedia, "make_clean_indigo_backdrop")
    assert "make_clean_indigo_backdrop" not in components._EXPORT_MAP
    assert all(not name.startswith("_") for name in realmedia.__all__)
    assert (plates.DEFAULT_W, plates.DEFAULT_H) == (7680, 4320)

    # 3. Headless import safety without PIL / numpy AND standalone components/sync.py execution
    headless_code = (
        "import sys; sys.modules['PIL'] = None; sys.modules['PIL.Image'] = None; "
        "sys.modules['numpy'] = None; "
        "import components.realmedia, pipeline.qc_local; "
        "print('OK')"
    )
    proc = subprocess.run(
        [sys.executable, "-c", headless_code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0 and "OK" in proc.stdout, proc.stderr

    sync_proc = subprocess.run(
        [sys.executable, str(REPO_ROOT / "components" / "sync.py")],
        cwd=str(REPO_ROOT),
        env={k: v for k, v in __import__("os").environ.items() if k != "PYTHONPATH"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert sync_proc.returncode == 0, sync_proc.stderr


@pytest.mark.requires_numpy
def test_emblem_cache_invalidation_caption_orphans_and_cover_qc(tmp_path):
    """Verify emblem cache invalidation on content change, caption orphan checks, and 2 MB YouTube cover gate."""
    try:
        from PIL import Image
    except ImportError:
        Image = None

    from pipeline import qc_local, thumbnail_gen

    # 1. Emblem cache invalidation on content change (requires Pillow)
    if Image is not None:
        emblem_path = tmp_path / "emblem.png"
        Image.new("RGBA", (64, 64), (255, 0, 0, 255)).save(emblem_path)
        img_a = thumbnail_gen._load_clean_official_emblem(emblem_path, 32, 32)
        assert img_a.getpixel((16, 16))[:3] == (255, 0, 0)
        Image.new("RGBA", (64, 64), (0, 255, 0, 255)).save(emblem_path)
        img_b = thumbnail_gen._load_clean_official_emblem(emblem_path, 32, 32)
        assert img_b.getpixel((16, 16))[:3] == (0, 255, 0)

    # 2. Local QC: discover_pytest_command, orphan-word punctuation stripping, 2 MB YouTube cover gate
    cmd = qc_local.discover_pytest_command()
    assert cmd[:3] == [sys.executable, "-m", "pytest"]

    srt_dir = tmp_path / "deliver_srt"
    srt_dir.mkdir()
    (srt_dir / "captions.ar.srt").write_text(
        "1\n00:00:00,000 --> 00:00:03,000\nالتحول الرقمي في،\nالعراق الحديث\n",
        encoding="utf-8",
    )
    cap_bad = qc_local.check_captions_readability(srt_dir)
    assert not cap_bad["ok"] and any("orphan" in v.lower() or "في" in v for v in cap_bad["violations"]), cap_bad
    (srt_dir / "captions.ar.srt").write_text(
        "1\n00:00:00,000 --> 00:00:03,000\n\u202bالتحول الرقمي،\u202c\n\u202bفي العراق الحديث\u202c\n",
        encoding="utf-8",
    )
    cap_good = qc_local.check_captions_readability(srt_dir)
    assert not any("orphan" in v.lower() or "ends with" in v.lower() for v in cap_good["violations"]), cap_good

    thumbs_dir = REPO_ROOT / "videos" / "iraq-digital-govt" / "thumbnails"
    img_files = sorted(p.name for p in thumbs_dir.iterdir() if p.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"})
    assert img_files == ["facebook_1080p.png", "youtube_4k.png"]
    yt_path = thumbs_dir / "youtube_4k.png"
    if Image is not None:
        with Image.open(yt_path) as yt_img:
            assert yt_img.size == (3840, 2160)
    yt_audit = qc_local._audit_youtube_thumb_upload_limit(
        REPO_ROOT, REPO_ROOT / "videos" / "iraq-digital-govt", None
    )
    assert yt_audit["ok"] is True
    assert yt_audit["status"] in ("PASS", "WARN")


@pytest.mark.requires_manim
def test_manim_gauge_icons_typography_cards_and_frame_linter():
    """Verify 3D gauge WCAG, adapted icons, typography hierarchy, card_row alignment, and FrameLinter."""
    import numpy as np
    from manim import Group, ImageMobject, SVGMobject

    from components.arabic import ar_paragraph, ar_title
    from components.badges import fit_arabic_text, icon_badge
    from components.cards import card_row, panel
    from components.icons import load_icon, resolve_icon_path
    from components.sync import ShotScene, effective_font_size_for_mobject
    from components.three_d import radial_gauge_3d
    from components.tokens import C, SIZE, contrast_ratio, luminance

    gauge = radial_gauge_3d(0.72, subtitle="نسبة الإنجاز", color=C.TEAL)
    assert not gauge.core.shade_in_3d
    assert not gauge.readout.shade_in_3d
    assert contrast_ratio(gauge.readout.color.to_hex(), C.BG_DEEP) >= 4.5

    # Adapted icons never render raw black and icon_badge wraps icons cleanly inside dark glass
    adapted_black = load_icon("shield-slash-fill", color="#000000", height=0.6)
    assert getattr(adapted_black, "_is_adapted_icon", False) is True
    assert luminance(adapted_black._icon_color) >= 0.15
    ib = icon_badge("shield-slash-fill", C.CORAL, size=0.80, shape="rounded")
    assert getattr(ib, "_is_styled_icon", False) is True
    assert ib.icon_mob.width <= ib.container.width * 0.75 + 1e-3

    # Typography hierarchy: ar_title/ar_paragraph & fit_arabic_text preserve visual hierarchy on wrap
    assert SIZE.hero_kpi > SIZE.headline > SIZE.subhead >= SIZE.card_title > SIZE.body >= 38
    h_mob = ar_title("التحول الرقمي في العراق", size=SIZE.headline, max_width=8.0)
    b_mob = ar_paragraph("وصف مختصر للخدمة الرقمية", size=SIZE.body, max_width=8.0)
    assert effective_font_size_for_mobject(h_mob) > effective_font_size_for_mobject(b_mob)
    wrapped_title = fit_arabic_text("العمولة المصرفية للدفع الإلكتروني", max_width=6.0, size=48, max_lines=2)
    assert effective_font_size_for_mobject(wrapped_title) >= 46.0

    c_short = panel(ar_title("معدل النمو", size=40, max_width=4.4), width=5.2)
    c_tall = panel(
        ar_paragraph("خفض الكلفة التشغيلية بنسبة -15% مقارنة بالدفع النقدي التقليدي.", max_width=4.4, size=38),
        width=5.2,
    )
    row = card_row([c_short, c_tall], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-3
    assert row[0].get_top()[1] - row[0].content.get_top()[1] >= 0.20
    assert abs(c_short.content.get_top()[1] - c_tall.content.get_top()[1]) < 0.08

    # FrameLinter detects overlapping foreground ImageMobjects across distinct roots
    linter = ShotScene()
    arr = np.full((64, 64, 3), 200, dtype=np.uint8)
    fg1 = ImageMobject(arr).scale_to_fit_width(2.0).move_to([0.0, 0.0, 0.0])
    fg2 = ImageMobject(arr).scale_to_fit_width(2.0).move_to([0.4, 0.0, 0.0])
    linter.mobjects = [Group(fg1), Group(fg2)]
    issues = linter.lint_frame(strict=False)
    assert any("overlap" in str(i).lower() for i in issues), f"Expected overlap issue, got {issues}"

    # FrameLinter catches raw unmodified black SVGMobjects while passing styled icon_badge
    raw_svg = SVGMobject(str(resolve_icon_path("shield-slash-fill", pack="bootstrap")))
    raw_svg.set_fill("#000000", opacity=1.0).scale_to_fit_height(0.8).move_to([0.0, 0.0, 0.0])
    icon_linter = ShotScene()
    icon_linter.mobjects = [raw_svg]
    raw_issues = icon_linter.lint_frame(strict=False, require_logo=False)
    assert any(i.get("kind") == "raw_icon_unadapted" for i in raw_issues), f"Expected raw_icon_unadapted, got {raw_issues}"

    clean_linter = ShotScene()
    clean_linter.mobjects = [ib.move_to([0.0, 0.0, 0.0])]
    clean_issues = clean_linter.lint_frame(strict=False, require_logo=False)
    assert not any(i.get("kind") == "raw_icon_unadapted" for i in clean_issues)


@pytest.mark.requires_manim
def test_paired_icon_sizing_and_styled_badges():
    """Verify paired icons scale to ~1.33x (4/3) of paired text height and use styled icon_badge."""
    from types import SimpleNamespace

    from components.icons import PAIRED_ICON_SCALE, paired_icon_height

    assert abs(PAIRED_ICON_SCALE - (4.0 / 3.0)) < 1e-9

    # Headless-safe sizing & clamping
    fake_single = SimpleNamespace(height=0.60)
    assert abs(paired_icon_height(fake_single) - 0.80) < 1e-6
    fake_multi = SimpleNamespace(height=1.40, _is_multiline_text=True, _line_height=0.45)
    assert abs(paired_icon_height(fake_multi) - 0.60) < 1e-6
    assert abs(paired_icon_height(SimpleNamespace(height=0.10), min_height=0.42) - 0.42) < 1e-6
    assert abs(paired_icon_height(SimpleNamespace(height=1.50), max_height=0.90) - 0.90) < 1e-6
    assert abs(paired_icon_height(None, font_size=48) - ((48.0 / 72.0) * PAIRED_ICON_SCALE)) < 1e-6

    from components.arabic import ar_bullets
    from components.badges import big, icon_badge, kpi_badge
    from components.icons import load_icon
    from components.tokens import C

    kb = kpi_badge("85%", "الإنجاز", accent=C.TEAL, icon_name="graph-up-arrow")
    assert getattr(kb.icon_mob, "_is_styled_icon", False) is True
    assert kb.icon_mob.height >= kb.value_mob.height * 1.05

    bullets = ar_bullets(["تطوير البوابة الوطنية", "توحيد الدفع الإلكتروني"], icon_name="check-circle-fill")
    r0 = bullets.rows[0]
    assert getattr(r0.marker, "_is_styled_icon", False) is True
    r0_ref_h = float(getattr(r0.text_mob, "_line_height", r0.text_mob.height))
    assert 1.25 <= (r0.marker.icon_mob.height / r0_ref_h) <= 1.45

    sample_lbl = big("اختبار أيقونة", size=44, color=C.CREAM)
    paired_badge = icon_badge("bank", C.GOLD, paired_text=sample_lbl)
    assert getattr(paired_badge, "_is_styled_icon", False) is True
    assert abs((paired_badge.icon_mob.height / sample_lbl.height) - PAIRED_ICON_SCALE) < 0.05

    paired_raw = load_icon("bank", color=C.GOLD, paired_text=sample_lbl)
    assert getattr(paired_raw, "_is_adapted_icon", False) is True
    assert abs((paired_raw.height / sample_lbl.height) - PAIRED_ICON_SCALE) < 0.05


def test_ch01_07_portraits_floor_and_commercis_factual_fix():
    """Wave 30K: commanding >=3.8u portrait floor in realmedia & Commercis (not WooCommerce) in S19b."""
    from components import realmedia

    assert realmedia.MIN_PORTRAIT_HEIGHT >= 3.8
    assert realmedia.DEFAULT_PORTRAIT_HEIGHT >= 3.8
    assert realmedia.DEFAULT_PORTRAIT_PAIR_HEIGHT >= 3.8

    cloud_src = (CHAPTERS_DIR / "shots03_cloud.py").read_text(encoding="utf-8")
    assert "WooCommerce" not in cloud_src
    assert "Commercis" in cloud_src


@pytest.mark.requires_manim
def test_single_line_cards_inline_metrics_and_episode_facts():
    """Wave 32B: single-line titles/headers, inline RTL value+unit, aligned sibling dividers, and 14/14 episode_facts."""
    # 1. All 14/14 chapter shot modules import and bind episode_facts.py
    shot_files = sorted(CHAPTERS_DIR.glob("shots*.py"))
    assert len(shot_files) == 14
    for sf in shot_files:
        src = sf.read_text(encoding="utf-8")
        assert "import episode_facts" in src or "from episode_facts import" in src, (
            f"{sf.name} must import episode_facts.py"
        )

    # 2. Caveated staff count (~4,000 -> "حوالي 4,000") across ch07, ch08, ch09
    import episode_facts as ef

    assert ef.RESEARCH_AUTHORITY_STAFF_AR == "حوالي 4,000"
    assert ef.RESEARCH_AUTHORITY_STAFF_EN == "~4,000"
    assert ef.CABINET_DECISION_AR == "590"
    assert ef.CITED_DECISION_AR == "950"
    for fname in ("shots07_boycott.py", "shots08_structure.py", "shots09_science.py"):
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        assert "RESEARCH_AUTHORITY_STAFF_AR" in src, f"{fname} must bind RESEARCH_AUTHORITY_STAFF_AR"
        assert '"4,000"' not in src and "'4,000'" not in src, f"{fname} still has bare '4,000' literal"
        assert '"4000"' not in src and "'4000'" not in src, f"{fname} still has bare '4000' literal"

    # 3. Preserve Wave 31D Qi-only payment gateway copy & Arabic Qi localization in shots10_obstacles.py
    s10_src = (CHAPTERS_DIR / "shots10_obstacles.py").read_text(encoding="utf-8")
    for forbidden in ("Areeba", "SwiftPay", "ZainCash", "AsiaPay", "FIB", "غوغل", "Pay By Qi", "Qi Gateway", "Qi Wallet", "بوابة كي"):
        assert forbidden not in s10_src, f"shots10_obstacles.py must not contain {forbidden!r}"
    assert not re.search(r"(?<!ال)دفع بواسطة كي", s10_src), (
        "shots10_obstacles.py must use 'الدفع بواسطة كي' (with الـ), never bare 'دفع بواسطة كي'"
    )
    assert "الدفع بواسطة كي" in s10_src, "shots10_obstacles.py must use Arabic 'الدفع بواسطة كي'"
    assert "محفظة كي" in s10_src, "shots10_obstacles.py must use Arabic 'محفظة كي'"

    from components.arabic import ar_paragraph, ar_title
    from components.badges import headline, kpi_badge
    from components.cards import card_row, panel
    from components.charts import bar_chart_rtl, kpi_row_rtl, progress_bar_rtl
    from components.layout import LayoutOverflowError, RTLGrid
    from components.tokens import C

    # 4. Single-line fail-fast LayoutOverflowError on overflowing titles/headers/badges/progress bars
    long_ar = "هذا عنوان عربي طويل جداً يتجاوز عرض البطاقة بشكل متعمد لاختبار منع الالتفاف"
    with pytest.raises(LayoutOverflowError):
        ar_title(long_ar, max_width=5.0)
    with pytest.raises(LayoutOverflowError):
        headline(long_ar, max_width=5.0)
    with pytest.raises(LayoutOverflowError):
        RTLGrid().header_zone(long_ar)
    with pytest.raises(LayoutOverflowError):
        kpi_badge("2,000", long_ar, unit="دينار", width=3.2)
    with pytest.raises(LayoutOverflowError):
        progress_bar_rtl(long_ar, 0.72, value_text="72%", width=4.8)
    with pytest.raises(LayoutOverflowError):
        progress_bar_rtl("عجز", 0.5, value_text="100,000 دينار", width=1.4)
    with pytest.raises(LayoutOverflowError):
        bar_chart_rtl([(long_ar, 75), ("بغداد", 50)], width=4.8, is_percent=True)

    # Strict single-line valid progress_bar_rtl stays on 1 line with label strictly right of value
    ok_bar = progress_bar_rtl("معدل التحول الرقمي", 0.60, value_text="60%", width=6.8)
    assert not getattr(ok_bar.label_mob, "_is_ar_multiline", False)
    assert ok_bar.label_mob.get_left()[0] > ok_bar.value_mob.get_right()[0]

    # 5. Inline RTL value + unit lock on one baseline (value on RIGHT, unit on LEFT)
    kb = kpi_badge("2,000", "رسوم محلية", unit="دينار", sublabel="يبقى 98,000", accent=C.TEAL, width=4.8)
    assert kb.value_mob.get_center()[0] > kb.unit_mob.get_center()[0]
    assert abs(kb.value_mob.get_center()[1] - kb.unit_mob.get_center()[1]) < 0.20
    assert kb.label_mob.get_center()[1] < kb.metric_line.get_bottom()[1]
    assert kb.sublabel_mob is not None
    assert kb.sublabel_mob.get_center()[1] < kb.label_mob.get_bottom()[1]

    # 6. kpi_row_rtl equalizes sibling icon dimensions and card heights
    krow = kpi_row_rtl(
        [
            {"value": "1,000", "unit": "دينار", "label": "شريحة أولى", "icon_name": "cash-coin", "accent": C.GOLD, "value_size": 40},
            {"value": "500", "unit": "دينار", "label": "شريحة ثانية", "icon_name": "wallet2", "accent": C.TEAL, "value_size": 40},
        ],
        card_width=5.5,
        max_width=11.3,
    )
    assert abs(krow[0].height - krow[1].height) < 1e-3
    assert abs(krow[0].icon_mob.height - krow[1].icon_mob.height) < 1e-3

    # 7. Equalized sibling heights in card_row with opt-in panel()
    c1 = panel(ar_title("التمويل", size=40, max_width=3.6), width=4.2)
    c2 = panel(ar_paragraph("محتوى أطول يمتد على سطرين لاختبار توحيد الارتفاع", max_width=3.6, size=38), width=4.2)
    row = card_row([c1, c2], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-3


def test_five_rebuilt_shots_rtl_clearance_and_hd_clips_pass(pil_image):
    """Verify the 5 rebuilt shots pass HD clip audit, static AST audit, and RTL/clearance structural invariants."""
    from pipeline import qc_local

    rebuilt_clips = (
        "ch04_S26MarketReality.png",
        "ch06_S39Study133.png",
        "ch08_S62NameShrunk.png",
        "ch11_S89WhoSeesData.png",
        "ch12_S93ScatteredFields.png",
    )
    for fname in rebuilt_clips:
        p = CLIPS_DIR / fname
        assert p.is_file(), f"Missing rebuilt HD clip: {fname}"
        with pil_image.open(p) as im:
            assert im.size == (1280, 720), f"{fname} expected 1280x720, got {im.size}"

    clips_res = qc_local.audit_clips_directory(repo_root=REPO_ROOT)
    assert clips_res["ok"] is True and clips_res["checked_count"] == 140

    ast_res = qc_local.audit_static_scene_and_rtl_ast(repo_root=REPO_ROOT)
    assert ast_res["ok"] is True, f"AST violations: {ast_res['violations']}"

    # Structural source invariants for the 5 rebuilt ShotScene classes
    def _class_src(filename: str, cls_name: str) -> str:
        text = (CHAPTERS_DIR / filename).read_text(encoding="utf-8")
        tree = ast.parse(text)
        lines = text.splitlines()
        for n in tree.body:
            if isinstance(n, ast.ClassDef) and n.name == cls_name:
                return "\n".join(lines[n.lineno - 1 : n.end_lineno])
        raise AssertionError(f"{cls_name} not found in {filename}")

    s26 = _class_src("shots04_money.py", "S26MarketReality")
    assert re.search(r"grid\.split\(\s*dinar_photo\s*,\s*supporting_panel", s26), "S26 must place dinar_photo on RIGHT"

    s39 = _class_src("shots06_origin.py", "S39Study133")
    assert "scan_track" in s39 and "dossier_scan" in s39

    s62 = _class_src("shots08_structure.py", "S62NameShrunk")
    assert "intentional_strikethrough = True" in s62 and ".next_to(l_dropped, DOWN" not in s62

    s89 = _class_src("shots11_data.py", "S89WhoSeesData")
    assert re.search(r"rtl_row\(\s*eye_diagram\s*,\s*divider\s*,\s*q_list", s89), "S89 must place eye_diagram on RIGHT"
    assert "CH11_PLATES.bleed(" not in s89

    s93 = _class_src("shots12_supporters.py", "S93ScatteredFields")
    assert "_mark_lint_ignore" not in s93
    assert "buff=0.24" in s93 and "buff=0.22" in s93


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_cues_script_parity_and_retention_beats():
    """Wave 3B-1: every RETENTION_BEATS key exists in CHxx_WORD_CUES and all phrases match script-round36.txt."""
    import importlib
    from components.cues import _normalize_ar_token

    ep_dir = CHAPTERS_DIR.parent
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    drivers = importlib.import_module("chapters.drivers")

    script_text = (ep_dir / "script-round36.txt").read_text(encoding="utf-8")
    norm_script = " ".join(_normalize_ar_token(w) for w in script_text.split() if _normalize_ar_token(w))

    # Collect all CHxx_WORD_CUES across drivers
    ch_cue_maps: dict[int, dict[str, str]] = {}
    for ch_idx in range(1, 15):
        attr = f"CH{ch_idx:02d}_WORD_CUES"
        cues = getattr(drivers, attr, None)
        assert cues is not None, f"Missing {attr} in chapters/drivers.py"
        cmap: dict[str, str] = {}
        for key, phrase, _fallback in cues:
            cmap[key] = phrase
        ch_cue_maps[ch_idx] = cmap

    # 1. s04.unit fixed from 'المحك' -> 'محور الاختبار'
    assert ch_cue_maps[1].get("s04.unit") == "محور الاختبار"
    assert ch_cue_maps[1].get("s04.unit") != "المحك"

    # 2. ch03 & ch05 re-hook keys present
    assert "rehook.ch03_google_reality" in ch_cue_maps[3]
    assert "rehook.ch05_customs_reality" in ch_cue_maps[5]

    # 3. Every ChapterXX.RETENTION_BEATS key exists in its chapter's CHxx_WORD_CUES
    for ch_num in range(1, 15):
        ch_cls = getattr(drivers, f"Chapter{ch_num:02d}")
        for beat in getattr(ch_cls, "RETENTION_BEATS", ()):
            cue_key = beat[0]
            assert cue_key in ch_cue_maps[ch_num], (
                f"Chapter{ch_num:02d}.RETENTION_BEATS key {cue_key!r} missing from CH{ch_num:02d}_WORD_CUES"
            )

    # 4. Every cue phrase matches normalized script-round36.txt (allowing Arabic clitic prefixes)
    for ch_num, cmap in ch_cue_maps.items():
        for key, phrase in cmap.items():
            toks = [_normalize_ar_token(w) for w in phrase.split() if _normalize_ar_token(w)]
            norm_phrase = " ".join(toks)
            assert norm_phrase, f"Empty normalized phrase for ch{ch_num:02d}:{key}"
            assert norm_phrase in norm_script, (
                f"Cue ch{ch_num:02d}:{key} phrase {phrase!r} (normalized {norm_phrase!r}) not found in script-round36.txt"
            )


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_opening_timing_ch10_pre_motion_and_cued_motion_helper():
    """Wave 3B-1: S01Hook caps frame1_rt <= 0.50, S77 uses pre_motion, and _cine_cued runs motion only in animate_mode."""
    from components import shot_helpers

    # 1. S01Hook caps frame1_rt <= 0.50
    s01_src = (CHAPTERS_DIR / "shots01_opening.py").read_text(encoding="utf-8")
    tree01 = ast.parse(s01_src)
    lines01 = s01_src.splitlines()
    s01_cls = next(n for n in tree01.body if isinstance(n, ast.ClassDef) and n.name == "S01Hook")
    s01_body = "\n".join(lines01[s01_cls.lineno - 1 : s01_cls.end_lineno])
    assert 'cap=0.50' in s01_body and "else 0.50" in s01_body, "S01Hook must cap frame1_rt <= 0.50"

    # 2. S77AppBreaksDayOne invokes play_rehook_beat via pre_motion, not inside motion=go
    s10_src = (CHAPTERS_DIR / "shots10_obstacles.py").read_text(encoding="utf-8")
    tree10 = ast.parse(s10_src)
    lines10 = s10_src.splitlines()
    s77_cls = next(n for n in tree10.body if isinstance(n, ast.ClassDef) and n.name == "S77AppBreaksDayOne")
    s77_body = "\n".join(lines10[s77_cls.lineno - 1 : s77_cls.end_lineno])
    assert "pre_motion=" in s77_body, "S77AppBreaksDayOne must pass pre_motion to cine()"
    assert 'cue_key="rehook.ch10_peak_payoff"' in s77_body
    # Verify play_rehook_beat is defined inside pre_go and NOT inside go()
    pre_idx = s77_body.index("def pre_go")
    go_idx = s77_body.index("def go")
    rehook_idx = s77_body.index("play_rehook_beat")
    assert pre_idx < rehook_idx < go_idx, "S77 play_rehook_beat must live in pre_go, before go()"

    # 3. _cine_cued / cine(mode='cued') supports motion & motion_cue and skips motion in static mode
    class _StubScene:
        def __init__(self, animate_mode: bool):
            self.animate_mode = animate_mode
            self.added = []
            self.mobjects = []
            self.waited = []
            self.fixed = []
            self.camera = type("_Cam", (), {"background_color": None})()

        def add(self, *mobs):
            self.added.extend(mobs)

        def add_fixed_in_frame_mobjects(self, *mobs):
            self.fixed.extend(mobs)

        def play(self, *args, **kwargs):
            pass

        def wait(self, duration=0.0):
            self.waited.append(duration)

    called_static: list[str] = []
    called_anim: list[str] = []
    stub_static = _StubScene(animate_mode=False)
    stub_anim = _StubScene(animate_mode=True)

    # Patch helpers inside shot_helpers so no Manim rendering is required
    orig_store = shot_helpers.store_shot
    orig_hdr = shot_helpers.header
    orig_logo = shot_helpers.ensure_logo
    orig_trans = shot_helpers.transition_plate
    orig_xfade = shot_helpers.crossfade_plate
    try:
        shot_helpers.store_shot = lambda *a, **k: None
        shot_helpers.header = lambda *a, **k: object()
        shot_helpers.ensure_logo = lambda *a, **k: None
        shot_helpers.transition_plate = lambda *a, **k: None
        shot_helpers.crossfade_plate = lambda *a, **k: None

        from manim import Mobject

        shot_helpers.cine(
            stub_static,
            Mobject(),
            [],
            mode="cued",
            motion=lambda sc: called_static.append("ran"),
        )
        shot_helpers.cine(
            stub_anim,
            Mobject(),
            [],
            mode="cued",
            motion=lambda sc: called_anim.append("ran"),
        )
    finally:
        shot_helpers.store_shot = orig_store
        shot_helpers.header = orig_hdr
        shot_helpers.ensure_logo = orig_logo
        shot_helpers.transition_plate = orig_trans
        shot_helpers.crossfade_plate = orig_xfade

    assert called_static == [], "_cine_cued must skip motion callback when animate_mode=False"
    assert called_anim == ["ran"], "_cine_cued must execute motion callback when animate_mode=True"


def test_ch05_ch07_all_30_shots_have_cued_motion():
    """Wave 3B-1: all 30 ShotScene classes across ch05, ch06, ch07 wire a motion= callback to cine()."""
    expected_counts = {
        "shots05_budget.py": 7,
        "shots06_origin.py": 8,
        "shots07_boycott.py": 15,
    }
    total_checked = 0
    for fname, expected in expected_counts.items():
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src)
        lines = src.splitlines()
        shot_classes = [
            n
            for n in tree.body
            if isinstance(n, ast.ClassDef)
            and any((isinstance(b, ast.Name) and b.id == "ShotScene") for b in n.bases)
        ]
        assert len(shot_classes) == expected, f"{fname}: expected {expected} ShotScene classes, got {len(shot_classes)}"
        for cls in shot_classes:
            cls_src = "\n".join(lines[cls.lineno - 1 : cls.end_lineno])
            assert "motion=" in cls_src, f"{fname}:{cls.name} missing motion= callback in cine()"
            assert "scene.play(" in cls_src, f"{fname}:{cls.name} motion callback must call scene.play()"
            total_checked += 1
    assert total_checked == 30


@pytest.mark.requires_manim
def test_visual_qa_rebuilds_media_manifest_and_endscreen_safe_zones(monkeypatch):
    """Wave 3B-1: replaced off-subject plates, Arabic '؟؟؟', S81e '2% إلى 6%', and S124EndBridge endscreen clearance."""
    import importlib
    import json

    # 1. Replaced media_manifest plates block old off-subject Wikimedia filenames
    manifest = json.loads((REPO_ROOT / "assets" / "media_manifest.json").read_text(encoding="utf-8"))
    by_path = {item["path"]: item for item in manifest}
    s93_entry = by_path["ch11_14/s93_digital_transform_hub.jpg"]
    assert "Erbium-doped_fiber_with_green_light" not in s93_entry.get("source_url", "")
    assert "Erbium-doped_fiber_with_green_light" not in s93_entry.get("attribution", "")

    stamp_entry = by_path["ch05_07/stamp_office.jpg"]
    assert "Litigation_and_Civil_Trial_Practice_Law_Books" not in stamp_entry.get("source_url", "")
    assert "Litigation_and_Civil_Trial_Practice_Law_Books" not in stamp_entry.get("attribution", "")

    # 2. S53PostsBeforeBudget uses Arabic '؟؟؟' and not Latin '???'
    ch07_src = (CHAPTERS_DIR / "shots07_boycott.py").read_text(encoding="utf-8")
    assert "؟؟؟  د.ع" in ch07_src
    assert "???  د.ع" not in ch07_src

    # 3. S81eQiMerchantChannels uses '2% إلى 6%'
    ch10_src = (CHAPTERS_DIR / "shots10_obstacles.py").read_text(encoding="utf-8")
    assert "ar_numeric_expr('2%')} إلى {ar_numeric_expr('6%')" in ch10_src

    # 4. S124EndBridge clears all YOUTUBE_ENDSCREEN_SAFE_ZONES and preserves MIN_ACTIVE_DURATION >= 6.0
    ep_dir = CHAPTERS_DIR.parent
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    shots14 = importlib.import_module("chapters.shots14_tests")
    # Gitignored assets/real/ photos are not checked into CI; stub the background plate only.
    monkeypatch.setattr(
        shots14.CH11_PLATES,
        "plate",
        lambda *a, **k: shots14.Rectangle(width=14.22, height=8.0),
    )
    end_scene = shots14.S124EndBridge()
    assert float(end_scene.MIN_ACTIVE_DURATION) >= 6.0
    _plate, foreground = end_scene.build()
    for mob in foreground:
        x0, x1 = float(mob.get_left()[0]), float(mob.get_right()[0])
        y0, y1 = float(mob.get_bottom()[1]), float(mob.get_top()[1])
        for z_name, z_info in shots14.YOUTUBE_ENDSCREEN_SAFE_ZONES.items():
            zx0, zx1, zy0, zy1 = z_info["scene"]
            overlaps_x = x0 < zx1 and x1 > zx0
            overlaps_y = y0 < zy1 and y1 > zy0
            assert not (overlaps_x and overlaps_y), (
                f"S124EndBridge foreground bbox ({x0:.2f},{x1:.2f},{y0:.2f},{y1:.2f}) "
                f"overlaps YOUTUBE_ENDSCREEN_SAFE_ZONES[{z_name!r}]"
            )


def test_ch02_ch04_motion_3d_and_chart_accuracy():
    """Wave 4B-1: Ch02 & Ch04 have non-zero continuous fg_motion and true 3D primitives,
    and Ch04/Ch07/Ch10 rebuilds eliminate %20-%10 inversion, '% ؟', and 0.08 bar clamp."""
    motion_tokens = {"attach_fg_float", "attach_fg_flow_packets", "attach_fg_orbit", "attach_fg_pulse", "add_updater"}
    three_d_tokens = {"Prism", "Cylinder", "Surface", "radial_gauge_3d"}

    for fname in ("shots02_promises.py", "shots04_money.py"):
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=fname)
        motion_hits = 0
        three_d_hits = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = (
                    node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else (node.func.id if isinstance(node.func, ast.Name) else "")
                )
                if fn in motion_tokens:
                    motion_hits += 1
                if fn in three_d_tokens:
                    three_d_hits += 1
                if any(kw.arg == "fg_motion" and not (isinstance(kw.value, ast.Constant) and kw.value.value is None) for kw in node.keywords):
                    motion_hits += 1
        assert motion_hits > 0, f"{fname} must wire non-zero continuous foreground motion (fg_motion / attach_fg_*)"
        assert three_d_hits > 0, f"{fname} must instantiate non-zero true 3D primitives ({sorted(three_d_tokens)})"

    ch04_src = (CHAPTERS_DIR / "shots04_money.py").read_text(encoding="utf-8")
    assert "ar_numeric_expr('10% - 20%')" in ch04_src or 'ar_numeric_expr("10% - 20%")' in ch04_src

    ch07_src = (CHAPTERS_DIR / "shots07_boycott.py").read_text(encoding="utf-8")
    assert "% ؟" not in ch07_src

    ch10_src = (CHAPTERS_DIR / "shots10_obstacles.py").read_text(encoding="utf-8")
    ch10_tree = ast.parse(ch10_src, filename="shots10_obstacles.py")
    deduction_fn = next(
        (n for n in ch10_tree.body if isinstance(n, ast.FunctionDef) and n.name == "_deduction_split_bar"),
        None,
    )
    assert deduction_fn is not None, "_deduction_split_bar helper missing in shots10_obstacles.py"
    deduction_src = ast.get_source_segment(ch10_src, deduction_fn) or ""
    assert "max(0.08," not in deduction_src, "_deduction_split_bar must not clamp fee widths with max(0.08, ...)"


def test_ch12_ch13_ch14_motion_and_3d_primitives():
    """Wave 4C: Ch12, Ch13, and Ch14 wire non-zero continuous foreground motion
    (fg_motion / attach_fg_* / add_updater) and true 3D primitives (Prism, Cylinder, Surface, radial_gauge_3d)."""
    motion_tokens = {"attach_fg_float", "attach_fg_flow_packets", "attach_fg_orbit", "attach_fg_pulse", "add_updater"}
    three_d_tokens = {"Prism", "Cylinder", "Surface", "radial_gauge_3d"}

    for fname in ("shots12_supporters.py", "shots13_gtmi.py", "shots14_tests.py"):
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=fname)
        motion_hits = 0
        three_d_hits = 0
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = (
                    node.func.attr
                    if isinstance(node.func, ast.Attribute)
                    else (node.func.id if isinstance(node.func, ast.Name) else "")
                )
                if fn in motion_tokens:
                    motion_hits += 1
                if fn in three_d_tokens:
                    three_d_hits += 1
                if any(
                    kw.arg == "fg_motion"
                    and not (isinstance(kw.value, ast.Constant) and kw.value.value is None)
                    for kw in node.keywords
                ):
                    motion_hits += 1
        assert motion_hits > 0, f"{fname} must wire non-zero continuous foreground motion (fg_motion / attach_fg_*)"
        assert three_d_hits > 0, f"{fname} must instantiate non-zero true 3D primitives ({sorted(three_d_tokens)})"


def test_cbi_official_rate_1510_and_boxless_s21b_rebuild(pil_image):
    """Verify CBI 1,510 official selling rate (Oct 7, 2026), 2025-only 1,310 preservation, and boxless S21b rebuild."""
    import episode_facts as ef

    assert ef.CBI_OFFICIAL_RATE_IQD == 1510
    assert ef.CBI_OFFICIAL_RATE_AR == "1,510"
    assert ef.CBI_OFFICIAL_RATE_2025_IQD == 1310
    assert ef.CBI_OFFICIAL_RATE_2025_AR == "1,310"
    assert ef.DINAR_CONVERSION_USD_MILLIONS == 3.7
    assert ef.DINAR_CONVERSION_USD_AR == "3.7"

    s04_src = (CHAPTERS_DIR / "shots04_money.py").read_text(encoding="utf-8")
    tree04 = ast.parse(s04_src, filename="shots04_money.py")
    s21b_cls = next(n for n in tree04.body if isinstance(n, ast.ClassDef) and n.name == "S21bDinarConversion")
    s21b_src = ast.get_source_segment(s04_src, s21b_cls) or ""
    assert "CBI_OFFICIAL_RATE_AR" in s21b_src
    assert "DINAR_CONVERSION_USD_AR" in s21b_src
    assert "_node_card(" not in s21b_src, "S21bDinarConversion must be boxless (no _node_card)"
    assert "_pill_badge(" not in s21b_src, "S21bDinarConversion must be boxless (no _pill_badge)"
    assert "content_w" in s21b_src and "icon_height=" in s21b_src
    assert "1,310" not in s21b_src and "4.3" not in s21b_src

    # Chapter 5 historical 2025 fiscal-year actuals must retain 1,310
    s05_src = (CHAPTERS_DIR / "shots05_budget.py").read_text(encoding="utf-8")
    assert '"1,310"' in s05_src

    clip_path = CLIPS_DIR / "ch04_S21bDinarConversion.png"
    assert clip_path.is_file()
    with pil_image.open(clip_path) as im:
        assert im.size == (1280, 720)


@pytest.mark.requires_manim
def test_wave32b1_bidi_primitives_decimal_font_and_manifest_plates():
    """Wave 32B-1: BiDi-immune VGroup ranges/signs, Noto Kufi DecimalNumber, 38pt floor,
    Ch01-Ch07 width/size bounds, and blocked off-subject Wikimedia filenames."""
    import json
    from components.arabic import AR_FONT, MIN_FONT_SIZE, ar_decimal_number, ar_numeric_markup
    from components.badges import bignum
    from components.layout import counter_num

    # 1. BiDi-immune numeric ranges: start strictly on RIGHT, end strictly on LEFT
    for expr in ("2.4–2.6", "2.4-2.6", "4–5", "4-5"):
        rng = bignum(expr, size=48)
        assert hasattr(rng, "start_mob") and hasattr(rng, "sep_mob") and hasattr(rng, "end_mob")
        assert rng.start_mob.get_center()[0] > rng.sep_mob.get_center()[0] > rng.end_mob.get_center()[0], (
            f"RTL range {expr!r} must place start on RIGHT and end on LEFT"
        )

    # 2. BiDi-immune signed numerals: sign strictly on RIGHT of digits, away from Arabic units on LEFT
    for expr in ("+25", "+75", "+1.8", "-10"):
        sgn = bignum(expr, size=48)
        assert hasattr(sgn, "sign_mob") and hasattr(sgn, "value_mob")
        assert sgn.sign_mob.get_center()[0] > sgn.value_mob.get_center()[0], (
            f"RTL signed numeral {expr!r} must place sign on RIGHT of digits"
        )

    # 3. 38pt mobile legibility floor enforced by default
    small_num = ar_numeric_markup("25", size=24)
    assert small_num._effective_font_size >= MIN_FONT_SIZE
    small_big = bignum("25", size=24)
    assert small_big._effective_font_size >= MIN_FONT_SIZE

    # 4. Canonical ar_decimal_number() and counter_num() bind Noto Kufi Arabic across value updates
    dn1 = ar_decimal_number(42, size=48)
    dn2 = counter_num(100, size=48)
    for dn in (dn1, dn2):
        assert len(dn.submobjects) > 0
        assert all(getattr(m, "font", None) == AR_FONT for m in dn.submobjects)
        dn.set_value(88)
        assert all(getattr(m, "font", None) == AR_FONT for m in dn.submobjects)

    # 5. Blocked off-subject / branded / upside-down Wikimedia filenames must never reappear
    manifest_text = (REPO_ROOT / "assets" / "media_manifest.json").read_text(encoding="utf-8")
    for blocked in (
        "Nvidia_Jetson_Orin_NX_on_a_motherboard_Computex_2025.jpg",
        "Tower_Bridge_London_Feb_2006.jpg",
        "Lords_Chamber_(State_Opening_2023).jpg",
        "Centre_de_donnees_MTL8-S_-_2025-04-09_-_01.jpg",
    ):
        assert blocked not in manifest_text, f"Blocked off-subject plate {blocked!r} found in media_manifest.json"
    entries = json.loads(manifest_text)
    assert all(e.get("content_sha256") for e in entries)

    # 6. Ch01-Ch07 AST checks: zero sub-38pt bignum calls and zero max_width > 10.4 on _pill_badge/ar_title
    for ch_path in sorted(CHAPTERS_DIR.glob("shots0[1-7]*.py")):
        tree = ast.parse(ch_path.read_text(encoding="utf-8"), filename=ch_path.name)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else ""
            )
            if fn in ("bignum", "shot_bignum"):
                for kw in node.keywords:
                    if kw.arg == "size" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, (int, float)):
                        assert kw.value.value >= MIN_FONT_SIZE, f"{ch_path.name}:L{node.lineno} {fn} size={kw.value.value} < {MIN_FONT_SIZE}"
            if fn in ("_pill_badge", "ar_title"):
                for kw in node.keywords:
                    if kw.arg == "max_width" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, (int, float)):
                        assert kw.value.value <= 10.4 + 1e-6, f"{ch_path.name}:L{node.lineno} {fn} max_width={kw.value.value} > 10.4"


@pytest.mark.requires_pil
def test_ch08_ch14_decimal_font_width_caps_and_tall_phones(pil_image):
    """Verify Ch08–14 DecimalNumber uses AR_FONT, max_width<=10.4, bignum>=38, tall phones & HD clips."""
    import re

    ch08_14_files = [
        "shots08_structure.py",
        "shots09_science.py",
        "shots10_obstacles.py",
        "shots11_data.py",
        "shots12_supporters.py",
        "shots13_gtmi.py",
        "shots14_tests.py",
    ]
    for fname in ch08_14_files:
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=fname)

        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn_name = (
                node.func.id
                if isinstance(node.func, ast.Name)
                else node.func.attr
                if isinstance(node.func, ast.Attribute)
                else ""
            )
            if fn_name == "DecimalNumber":
                mob_cls_kw = next((kw for kw in node.keywords if kw.arg == "mob_class"), None)
                assert mob_cls_kw is not None, f"{fname}:{node.lineno} DecimalNumber must specify mob_class"
                seg = ast.get_source_segment(src, mob_cls_kw.value) or ""
                assert "AR_FONT" in seg, (
                    f"{fname}:{node.lineno} DecimalNumber must bind AR_FONT (Noto Kufi Arabic), got {seg!r}"
                )
            elif fn_name == "ar_title":
                mw_kw = next((kw for kw in node.keywords if kw.arg == "max_width"), None)
                if mw_kw is not None and isinstance(mw_kw.value, ast.Constant) and isinstance(mw_kw.value.value, (int, float)):
                    assert float(mw_kw.value.value) <= 10.4, (
                        f"{fname}:{node.lineno} ar_title max_width={mw_kw.value.value} exceeds 10.4"
                    )
            elif fn_name == "bignum":
                sz_kw = next((kw for kw in node.keywords if kw.arg == "size"), None)
                if sz_kw is not None and isinstance(sz_kw.value, ast.Constant) and isinstance(sz_kw.value.value, (int, float)):
                    assert float(sz_kw.value.value) >= 38.0, (
                        f"{fname}:{node.lineno} bignum size={sz_kw.value.value} is below 38pt floor"
                    )

    # Verify tall ~9:19.5 smartphone aspect ratios (h/w >= 1.85) across Ch10/11/14 smartphone shots
    phone_specs = [
        ("shots10_obstacles.py", "S77AppBreaksDayOne", r"smartphone_mockup\([^)]*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots10_obstacles.py", "S79ElectronicThenPaper", r"smartphone_mockup\([^)]*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots11_data.py", "S90OneRoofOneApp", r"_build_iraq_pass_phone\(\s*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots11_data.py", "S91AppWithoutLaw", r"_build_iraq_pass_phone\(\s*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots14_tests.py", "S119RealTransaction", r"phone_w,\s*phone_h\s*=\s*([0-9.]+),\s*([0-9.]+)"),
        ("shots14_tests.py", "S124EndBridge", r"phone_w,\s*phone_h\s*=\s*([0-9.]+),\s*([0-9.]+)"),
    ]
    for fname, cls_name, pattern in phone_specs:
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        tree = ast.parse(src, filename=fname)
        cls_node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
        cls_src = ast.get_source_segment(src, cls_node) or ""
        m = re.search(pattern, cls_src)
        assert m is not None, f"{fname}:{cls_name} phone dimensions not found"
        w, h = float(m.group(1)), float(m.group(2))
        assert h / w >= 1.85, f"{fname}:{cls_name} phone ratio h/w={h/w:.2f} is too boxy (expected >= 1.85)"

    # Verify all 5 refreshed HD clips exist at exact 1280x720
    for clip_name in (
        "ch08_S54NotFromZero.png",
        "ch09_S68Merged2015.png",
        "ch09_S69NineYears.png",
        "ch10_S81dLocal.png",
        "ch13_S110Benchmark.png",
    ):
        clip_path = CLIPS_DIR / clip_name
        assert clip_path.is_file(), f"Missing HD clip {clip_name}"
        with pil_image.open(clip_path) as im:
            assert im.size == (1280, 720), f"{clip_name} size {im.size} != (1280, 720)"


@pytest.mark.requires_pil
def test_wave33a2_rebuilt_clips_plates_and_qc_guards(pil_image, tmp_path):
    """Wave 33A-2 regression: 3 clean plates, 8 rebuilt HD clips, ar_paragraph AST guard, and 24px logo clearance guard."""
    import json

    from pipeline.qc_local import (
        VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO,
        _audit_smartphone_and_typography_ast,
        _evaluate_png_visual_qc,
    )

    # 1. Replaced text-bearing plates in assets/media_manifest.json
    manifest_text = (REPO_ROOT / "assets" / "media_manifest.json").read_text(encoding="utf-8")
    for legacy_text_plate in (
        "Grafikplatine-11_hg.jpg",
        "Microchip_24LC512-9701.jpg",
        "European_style_folders_dossiers.jpg",
    ):
        assert legacy_text_plate not in manifest_text, f"Legacy text-bearing plate {legacy_text_plate!r} still in manifest"
    by_path = {e["path"]: e for e in json.loads(manifest_text)}
    for plate_path in ("cpu_processor.jpg", "ch02_04/s09_iraq_pass_microchip.jpg", "ch05_07/documents.jpg"):
        rec = by_path[plate_path]
        assert rec["plate_width"] == 7680 and rec["plate_height"] == 4320
        assert int(rec["source_width"]) >= 3840 and int(rec["source_height"]) >= 2160
        assert rec["content_sha256"] and rec["visual_verified"] is True

    # 2. Structural checks on rebuilt shots
    ch01_src = (CHAPTERS_DIR / "shots01_opening.py").read_text(encoding="utf-8")
    assert ch01_src.count("LOGO_CLEAR_LEFT_X") >= 2, "S03ExpansionCost & S04SecondAfterOil must bound titles via LOGO_CLEAR_LEFT_X"
    ch09_src = (CHAPTERS_DIR / "shots09_science.py").read_text(encoding="utf-8")
    assert "size=SIZE.headline" in ch09_src and "chart_unit" in ch09_src
    for fname in ("shots12_supporters.py", "shots13_gtmi.py"):
        src = (CHAPTERS_DIR / fname).read_text(encoding="utf-8")
        assert "ar_paragraph(" not in src, f"{fname} must not use ar_paragraph() for short subtitles"

    # 3. All 8 re-rendered HD clips pass visual QC including 24px top-left logo clearance
    rebuilt_clips = (
        "ch01_S03ExpansionCost.png",
        "ch01_S04SecondAfterOil.png",
        "ch01_S06Title.png",
        "ch02_S09IraqPass.png",
        "ch07_S53DTax20CancelledVs10.png",
        "ch09_S71FourThousand.png",
        "ch12_S96DedicatedMinistry.png",
        "ch13_S107RealProblem.png",
    )
    for clip_name in rebuilt_clips:
        clip_path = CLIPS_DIR / clip_name
        assert clip_path.is_file(), f"Missing rebuilt HD clip {clip_name}"
        with pil_image.open(clip_path) as im:
            assert im.size == (1280, 720), f"{clip_name} size {im.size} != (1280, 720)"
            qc = _evaluate_png_visual_qc(im, clip_path)
            assert qc["ok"], f"{clip_name} failed visual QC: {qc['violations']}"
            assert qc["logo_clearance_ratio"] <= VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO

    # 4. AST guard catches short ar_paragraph(..., max_lines=2) subtitles and passes single-line fit_arabic_text
    bad_ast = ast.parse(
        'r_body = ar_paragraph("تكامل وتوحيد المنصات", max_width=4.45, size=38, max_lines=2)\n'
    )
    bad_viols = _audit_smartphone_and_typography_ast(bad_ast, "synthetic_ch.py", is_chapter=True)
    assert any("ar_paragraph" in v and "max_lines=2" in v for v in bad_viols), f"Expected AST violation, got {bad_viols}"

    good_ast = ast.parse(
        'r_body = fit_arabic_text("تكامل المنصات", max_width=4.70, size=38, max_lines=1, strict_single_line=True)\n'
    )
    assert _audit_smartphone_and_typography_ast(good_ast, "synthetic_ch.py", is_chapter=True) == []

    # 5. Pixel guard rejects foreground text pixels entering the 24px HD buffer around top-left logo
    frame_bad = pil_image.new("RGB", (1280, 720), (14, 6, 32))
    # Draw normal interior content so frame is not flagged as blank
    for y in range(280, 420):
        for x in range(420, 960):
            frame_bad.putpixel((x, y), (244, 240, 232))
    # Inject bright text pixels inside the 24px clearance buffer right of the top-left logo (x in [144..165], y in [80..124])
    for y in range(80, 124):
        for x in range(144, 165):
            frame_bad.putpixel((x, y), (244, 240, 232))
    bad_png = tmp_path / "logo_breach.png"
    frame_bad.save(bad_png)
    with pil_image.open(bad_png) as im:
        res_bad = _evaluate_png_visual_qc(im, bad_png)
    assert not res_bad["ok"] and any("logo 24px safe-box clearance breach" in v for v in res_bad["violations"])

    frame_ok = pil_image.new("RGB", (1280, 720), (14, 6, 32))
    for y in range(280, 420):
        for x in range(420, 960):
            frame_ok.putpixel((x, y), (244, 240, 232))
    ok_png = tmp_path / "logo_clean.png"
    frame_ok.save(ok_png)
    with pil_image.open(ok_png) as im:
        res_ok = _evaluate_png_visual_qc(im, ok_png)
    assert res_ok["logo_clearance_ratio"] == 0.0
    assert not any("logo 24px safe-box clearance breach" in v for v in res_ok["violations"])

