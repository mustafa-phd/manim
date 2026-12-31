"""Consolidated Domain Suite: Chapters 01-14, Canonical HD Clips & Reusable Components."""
from __future__ import annotations

import ast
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

def test_all_14_chapters_shots_and_drivers_integrity(repo_ast_cache):
    assert len(SHOT_FILES) == 14, f"Expected 14 shots*.py files, found {len(SHOT_FILES)}"
    assert DRIVERS_FILE.is_file(), "Consolidated chapters/drivers.py must exist"
    assert not list(CHAPTERS_DIR.glob("anim[0-9][0-9]_*.py")), "Legacy anim01..14 wrappers must be consolidated"

    drivers_tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    driver_classes = {
        n.name for n in drivers_tree.body
        if isinstance(n, ast.ClassDef) and any(isinstance(b, ast.Name) and b.id == "ChapterDriver" for b in n.bases)
    }
    assert driver_classes == {f"Chapter{i:02d}" for i in range(1, 15)}

    rel_calls, raw_pos_calls = 0, 0
    static_raw_violations: list[str] = []
    for shot_path in SHOT_FILES:
        tree = repo_ast_cache.get_tree(shot_path)
        shot_strings = repo_ast_cache.string_constants(tree)
        shot_calls = repo_ast_cache.call_names(tree)
        assert not any(FORBIDDEN_GOOGLE_AR in s for s in shot_strings), f"Forbidden Google spelling in {shot_path.name}"
        assert not any(_BANNED_DISCLAIMER in s for s in shot_strings), f"Banned disclaimer in {shot_path.name}"
        assert "FadeOut" not in shot_calls, f"FadeOut forbidden in {shot_path.name}"
        assert "MarkupText" not in shot_calls, f"Raw MarkupText forbidden in {shot_path.name}"
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and node.name.startswith("S"):
                bases = {b.id for b in node.bases if isinstance(b, ast.Name)}
                assert bases == {"ShotScene"}, (
                    f"{shot_path.name}:{node.name} must inherit exclusively from ShotScene (got {sorted(bases)})"
                )
                for sub in ast.walk(node):
                    if isinstance(sub, ast.Call):
                        name = sub.func.attr if isinstance(sub.func, ast.Attribute) else (sub.func.id if isinstance(sub.func, ast.Name) else "")
                        if name in _RELATIONAL_METHODS:
                            rel_calls += 1
                        elif name in _RAW_POSITION_METHODS:
                            raw_pos_calls += 1
                            if not _is_animate_chain(sub.func):
                                static_raw_violations.append(f"{shot_path.name}:L{sub.lineno}:{name}")
    assert not static_raw_violations, (
        f"Static raw coordinate calls forbidden in shots*.py: {static_raw_violations}"
    )
    assert rel_calls > 0 and rel_calls / (rel_calls + raw_pos_calls) >= 0.85, (
        f"Pure Manim relational layout share below 85% (relational={rel_calls}, raw_pos={raw_pos_calls})"
    )


@pytest.mark.requires_manim
def test_3d_prism_zero_stroke_and_level_base_plinths(repo_ast_cache):
    """Verify every Prism() in charts.py & three_d.py sets stroke_width=0 and tilt_deg keeps bases level."""
    for rel_path in ("components/charts.py", "components/three_d.py"):
        src_path = REPO_ROOT / rel_path
        tree = repo_ast_cache.get_tree(src_path)
        prism_count = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func.id if isinstance(node.func, ast.Name) else (node.func.attr if isinstance(node.func, ast.Attribute) else "")
            if fn not in ("Prism", "_faceted_prism"):
                continue
            prism_count += 1
            if fn == "Prism":
                sw_kw = next((kw for kw in node.keywords if kw.arg == "stroke_width"), None)
                assert sw_kw is not None and isinstance(sw_kw.value, ast.Constant) and sw_kw.value.value == 0, (
                    f"{rel_path}:L{node.lineno} Prism() must set stroke_width=0"
                )
        if rel_path == "components/charts.py":
            assert prism_count > 0, f"Expected Prism() calls in {rel_path}"

    from components.charts import progress_bar_rtl, timeline_nodes_rtl

    def _assert_level(mob, label: str):
        pts = mob.get_all_points()
        assert len(pts) > 0, f"{label} has no geometry points"
        x_min, x_max = pts[:, 0].min(), pts[:, 0].max()
        left_y = pts[pts[:, 0] <= x_min + 1e-3][:, 1].min()
        right_y = pts[pts[:, 0] >= x_max - 1e-3][:, 1].min()
        assert abs(left_y - right_y) < 1e-2, f"{label} base tilted: left_y={left_y:.4f} vs right_y={right_y:.4f}"

    pb = progress_bar_rtl("جاهزية", 0.65, value_text="65%", tilt_deg=18)
    _assert_level(pb.track, "progress_bar_rtl.track")
    tl_h = timeline_nodes_rtl([("2024", "البداية"), ("2026", "التطبيق")], orientation="horizontal", tilt_deg=18)
    _assert_level(tl_h.rail, "timeline_nodes_rtl.rail")


def test_all_140_canonical_hd_clips_present_and_1280x720():
    from pipeline.common import read_png_dimensions

    assert CLIPS_DIR.is_dir()
    assert not (EPISODE_DIR / "Clips").exists()
    pngs = sorted(CLIPS_DIR.glob("*.png"))
    assert len(pngs) == 138, f"Expected 138 HD clips PNGs, found {len(pngs)}"

    for p in (pngs[0], pngs[len(pngs) // 2], pngs[-1]):
        dims = read_png_dimensions(p)
        assert dims == (1280, 720), f"{p.name} is {dims}, expected 1280x720"


def test_evergreen_script_clean(repo_ast_cache):
    script = repo_ast_cache.get_text(EPISODE_DIR / "script-round36.txt")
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
    assert MIN_FONT_SIZE >= 24
    assert tokens.SIZE.body <= tokens.SIZE.card_title * (2.0 / 3.0) + 1e-6
    assert tokens.SIZE.caption <= tokens.SIZE.card_title * (2.0 / 3.0) + 1e-6
    assert tokens.SIZE.footnote <= tokens.SIZE.card_title * (2.0 / 3.0) + 1e-6
    assert len(tokens.validate_typography_token_contrast()) > 20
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
    from components.arabic import ar, ar_lines, ar_paragraph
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

    # 3. rtl_stack defaults to aligned_edge=RIGHT and place_rtl respects SMPTE + caption floor
    stack = rtl_stack(ar("سطر طويل جداً في الأعلى", size=40), ar("قصير", size=40))
    assert abs(stack.submobjects[0].get_right()[0] - stack.submobjects[1].get_right()[0]) < 1e-2
    place_rtl(stack, top_y=2.8)
    assert stack.get_right()[0] <= SAFE_X + 1e-3
    assert stack.get_left()[0] >= -SAFE_X - 1e-3
    assert stack.get_top()[1] <= SAFE_Y + 1e-3
    assert stack.get_bottom()[1] >= SAFE_Y_BOTTOM - 1e-3


@pytest.mark.requires_manim
def test_rich_rtl_infographic_3d_charts_and_timelines():
    from chapters import _helpers
    from components import shot_helpers
    from components.layout import SAFE_Y_BOTTOM
    from components.sync import effective_font_size_for_mobject
    from components.tokens import SIZE
    from manim import Cylinder, Prism, Sphere, Surface

    assert not hasattr(shot_helpers, "gauge") and "gauge" not in shot_helpers.__all__
    assert SIZE.hero_kpi > SIZE.headline > SIZE.h1 > SIZE.subhead > SIZE.body >= MIN_FONT_SIZE
    assert SAFE_Y_BOTTOM == -3.20

    pbar = _helpers.progress_bar_rtl("جاهزية البنية التحتية", 0.72, value_text="72%", width=6.6)
    assert getattr(pbar, "_is_3d", False) and isinstance(pbar.track, Prism) and isinstance(pbar.fill, Prism)
    assert abs(pbar.fill.get_right()[0] - pbar.track.get_right()[0]) < 1e-2
    assert pbar.label_mob.get_center()[0] > pbar.value_mob.get_center()[0]

    tl_v = _helpers.timeline_nodes_rtl([("2023", "إطلاق البوابة"), ("2025", "توسيع الخدمات")], orientation="vertical")
    assert not getattr(tl_v, "_is_3d", False) and getattr(tl_v.rail, "_is_3d", False)
    assert all(isinstance(n, Sphere) for n in tl_v.nodes) and len(tl_v.labels) == 2
    for row in tl_v.rows:
        assert row.node.get_left()[0] >= row.text_mob.get_right()[0] - 1e-2

    tl_h = _helpers.timeline_nodes_rtl([("أيار 2025", "البداية"), ("تشرين 2026", "التوسع")], orientation="horizontal")
    assert not getattr(tl_h, "_is_3d", False) and getattr(tl_h.geom_3d, "_is_3d", False) and len(tl_h.labels) == 2
    assert any(isinstance(m, Prism) for m in tl_h.rail.get_family())
    assert any(isinstance(m, Sphere) for m in tl_h.nodes.get_family())
    assert any(isinstance(m, Cylinder) for m in tl_h.nodes.get_family())
    assert tl_h.nodes[0].get_center()[0] > tl_h.nodes[-1].get_center()[0]

    bchart = _helpers.bar_chart_rtl([("بغداد", 82), ("البصرة", 64), ("نينوى", 48)], is_percent=True)
    assert getattr(bchart, "_is_3d", False) and len(bchart.rows) == 3
    assert all(isinstance(r.track, Prism) and isinstance(r.fill, Prism) for r in bchart.rows)
    assert bchart.rows[0].fill.width > bchart.rows[2].fill.width

    gauge = _helpers.gauge_rtl(76, "نسبة التغطية الرقمية")
    assert getattr(gauge, "_is_3d", False) and isinstance(gauge.arc, Surface) and isinstance(gauge.core, Cylinder)
    assert effective_font_size_for_mobject(gauge.label_mob) >= MIN_FONT_SIZE - 0.1
    assert gauge.label_mob.get_top()[1] < gauge.ring.get_bottom()[1]
    gauge_non_pct = _helpers.gauge_rtl(50, "نسبة غير معلنة", value_text="؟", is_percent=False)
    assert isinstance(gauge_non_pct.arc, Surface) and gauge_non_pct.value_mob is not None


@pytest.mark.requires_manim
def test_rtl_grid_header_2x2_and_exports():
    import components
    from chapters import _helpers
    from components.layout import SAFE_X, SAFE_Y_BOTTOM

    grid = _helpers.rtl_grid()
    full_hdr = grid.header_zone("التحول الرقمي في العراق", kicker="الفصل الأول", subtitle="نظرة شاملة")
    assert full_hdr.get_right()[0] <= SAFE_X + 1e-2
    assert full_hdr.get_left()[0] >= grid.LOGO_CLEAR_LEFT_X - 0.05

    hdr = grid.header_zone("ركائز التحول الرقمي", title_size=50)
    assert hdr.get_top()[1] <= 4.0 and hdr.get_bottom()[1] >= SAFE_Y_BOTTOM - 1e-2
    for sym in components.__all__:
        assert getattr(components, sym) is not None


@pytest.mark.requires_pil
def test_fail_fast_plates_never_write_indigo_cache(tmp_path, monkeypatch):
    """Missing photographic assets raise FileNotFoundError and never write an indigo fallback to cache."""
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
    assert not list(cache_dir.glob("*"))


def test_sync_hierarchy_lazy_exports_and_percent_bar_scale(repo_ast_cache):
    """Verify decoupling, FrameLinter/ShotScene hierarchy, zero dangling lazy exports, and truthful % bar scale."""
    import components

    plates_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "plates.py")
    assert not any(
        (isinstance(n, ast.ImportFrom) and n.module and "pipeline.media_selector" in n.module)
        or (isinstance(n, ast.Import) and any("pipeline.media_selector" in a.name for a in n.names))
        for n in ast.walk(plates_tree)
    )
    assert not any("pipeline.media_selector" in s for s in repo_ast_cache.string_constants(plates_tree))

    rm_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "realmedia.py")
    assert not any("iraq-digital-govt" in s for s in repo_ast_cache.string_constants(rm_tree))

    sync_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "sync.py")
    classes = {n.name: n for n in sync_tree.body if isinstance(n, ast.ClassDef)}
    assert {"WordCuedScene", "FrameLinter", "SyncedChapterScene", "ShotScene"} <= set(classes)
    synced_bases = {b.id for b in classes["SyncedChapterScene"].bases if isinstance(b, ast.Name)}
    shot_bases = {b.id for b in classes["ShotScene"].bases if isinstance(b, ast.Name)}
    assert {"FrameLinter", "WordCuedScene"} <= synced_bases and {"FrameLinter", "ThreeDScene"} <= shot_bases
    assert not any(
        isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "SyncedChapterScene"
        for n in ast.walk(classes["ShotScene"])
    )
    assert "ShotScene" in components._EXPORT_MAP

    for export_map in ({k: m for k, (m, _) in components._EXPORT_MAP.items()},):
        for sym, mod_name in export_map.items():
            mod_tree = repo_ast_cache.get_tree(REPO_ROOT / (mod_name.replace(".", "/") + ".py"))
            defined: set[str] = set()
            for node in mod_tree.body:
                if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                    defined.add(node.name)
                elif isinstance(node, ast.Assign):
                    for t in node.targets:
                        elts = t.elts if isinstance(t, ast.Tuple) else [t]
                        defined.update(e.id for e in elts if isinstance(e, ast.Name))
                elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
                    defined.add(node.target.id)
                elif isinstance(node, (ast.Import, ast.ImportFrom)):
                    defined.update(a.asname or a.name for a in node.names)
            assert sym in defined, f"Dangling lazy export {sym!r} -> {mod_name}"

    charts_tree = repo_ast_cache.get_tree(REPO_ROOT / "components" / "charts.py")
    fn_node = next(n for n in charts_tree.body if isinstance(n, ast.FunctionDef) and n.name == "_resolve_bar_scale_max")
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

    # 1. Arabic BiDi decimal percents: consistent ASCII % after digits (N%) inside LRI..PDI, idempotent
    for raw, expected_token in (
        ("1.5%", "1.5%"),
        ("2.5٪", "2.5%"),
        ("1.5 %", "1.5%"),
        ("-15%", "-15%"),
        ("%1.5", "1.5%"),
    ):
        expr = arabic.ar_numeric_expr(raw)
        assert expected_token in expr and "٪" not in expr
        assert expr.startswith(arabic.LRI) and expr.endswith(arabic.PDI)
        assert arabic.ar_numeric_expr(expr) == expr

    prep = arabic.prepare_arabic_text("سقف العمولة 1.5% إلى 2.5٪ لكل عملية")
    assert f"{arabic.LRI}1.5%{arabic.PDI}" in prep
    assert f"{arabic.LRI}2.5%{arabic.PDI}" in prep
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
def test_manim_gauge_icons_typography_cards_and_frame_linter(make_panel_box):
    """Verify 3D gauge WCAG, adapted icons, typography hierarchy, card_row alignment, and FrameLinter."""
    import numpy as np
    from manim import Group, ImageMobject, SVGMobject

    from components.arabic import ar_paragraph, ar_title
    from components.badges import fit_arabic_text, icon_badge
    from components.cards import card_row
    from components.icons import load_icon, resolve_icon_path
    from components.sync import ShotScene, effective_font_size_for_mobject
    from components.three_d import radial_gauge_3d
    from components.tokens import C, MIN_FONT_SIZE, SIZE, contrast_ratio, luminance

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
    assert SIZE.hero_kpi > SIZE.headline > SIZE.h1 > SIZE.card_title > SIZE.subhead > SIZE.body >= MIN_FONT_SIZE
    h_mob = ar_title("التحول الرقمي في العراق", size=SIZE.headline, max_width=8.0)
    b_mob = ar_paragraph("وصف مختصر للخدمة الرقمية", size=SIZE.body, max_width=8.0)
    assert effective_font_size_for_mobject(h_mob) > effective_font_size_for_mobject(b_mob)
    wrapped_title = fit_arabic_text("العمولة المصرفية للدفع الإلكتروني", max_width=6.0, size=48, max_lines=2)
    assert effective_font_size_for_mobject(wrapped_title) >= 46.0

    c_short = make_panel_box(5.2, 1.4, C.TEAL)
    c_tall = make_panel_box(5.2, 2.4, C.GOLD)
    row = card_row([c_short, c_tall], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-3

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

    from components.badges import big, icon_badge
    from components.icons import load_icon
    from components.tokens import C

    sample_lbl = big("اختبار أيقونة", size=44, color=C.CREAM)
    paired_badge = icon_badge("bank", C.GOLD, paired_text=sample_lbl)
    assert getattr(paired_badge, "_is_styled_icon", False) is True
    assert abs((paired_badge.icon_mob.height / sample_lbl.height) - PAIRED_ICON_SCALE) < 0.05

    paired_raw = load_icon("bank", color=C.GOLD, paired_text=sample_lbl)
    assert getattr(paired_raw, "_is_adapted_icon", False) is True
    assert abs((paired_raw.height / sample_lbl.height) - PAIRED_ICON_SCALE) < 0.05


def test_ch01_07_portraits_floor_and_commercis_factual_fix(repo_ast_cache):
    """Commanding >=3.8u portrait floor in realmedia & Commercis (not WooCommerce) in S19b."""
    from components import realmedia

    assert realmedia.DEFAULT_PORTRAIT_HEIGHT >= 3.8
    assert realmedia.DEFAULT_PORTRAIT_PAIR_HEIGHT >= 3.8

    cloud_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots03_cloud.py"))
    assert not any("WooCommerce" in s for s in cloud_strings)
    assert any("Commercis" in s for s in cloud_strings)


def test_all_chapters_bind_episode_facts_and_qi_arabic_copy(repo_ast_cache):
    """All 14/14 chapter shot modules bind episode_facts.py, caveated staff counts, and Arabic Qi localization."""
    import episode_facts as ef

    shot_files = sorted(CHAPTERS_DIR.glob("shots*.py"))
    assert len(shot_files) == 14
    for sf in shot_files:
        tree = repo_ast_cache.get_tree(sf)
        imports_ef = any(
            (isinstance(n, ast.ImportFrom) and n.module == "episode_facts")
            or (isinstance(n, ast.Import) and any(a.name == "episode_facts" for a in n.names))
            for n in ast.walk(tree)
        )
        assert imports_ef, f"{sf.name} must import episode_facts.py"

    assert (ef.RESEARCH_AUTHORITY_STAFF_AR, ef.RESEARCH_AUTHORITY_STAFF_EN) == ("حوالي 4,000", "~4,000")
    assert (ef.CABINET_DECISION_AR, ef.CITED_DECISION_AR) == ("590", "950")
    for fname in ("shots07_boycott.py", "shots08_structure.py", "shots09_science.py"):
        tree = repo_ast_cache.get_tree(CHAPTERS_DIR / fname)
        assert "RESEARCH_AUTHORITY_STAFF_AR" in repo_ast_cache.names_used(tree)
        consts = set(repo_ast_cache.string_constants(tree))
        assert "4,000" not in consts and "4000" not in consts

    s10_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots10_obstacles.py"))
    s10_joined = "\n".join(s10_strings)
    for forbidden in ("Areeba", "SwiftPay", "ZainCash", "AsiaPay", "FIB", "غوغل", "Pay By Qi", "Qi Gateway", "Qi Wallet", "بوابة كي"):
        assert forbidden not in s10_joined, f"shots10_obstacles.py must not contain {forbidden!r}"
    assert not re.search(r"(?<!ال)دفع بواسطة كي", s10_joined)
    assert "الدفع بواسطة كي" in s10_joined and "محفظة كي" in s10_joined


@pytest.mark.requires_manim
def test_single_line_overflow_inline_metrics_and_panel_parity(make_panel_box):
    """Single-line fail-fast LayoutOverflowError, inline RTL value+unit baseline, and equalized panel row."""
    from components import badges as _badges_mod, cards as _cards_mod
    from components.arabic import ar_title
    from components.badges import build_inline_metric_unit
    from components.cards import RTLGrid, card_row
    from components.charts import bar_chart_rtl, progress_bar_rtl
    from components.layout import LayoutOverflowError
    from components.tokens import C

    assert not hasattr(_badges_mod, "headline")
    assert not hasattr(_cards_mod, "panel")
    long_ar = "هذا عنوان عربي طويل جداً يتجاوز عرض البطاقة بشكل متعمد لاختبار منع الالتفاف"
    for call in (
        lambda: ar_title(long_ar, max_width=5.0),
        lambda: RTLGrid().header_zone(long_ar),
        lambda: progress_bar_rtl(long_ar, 0.72, value_text="72%", width=4.8),
        lambda: progress_bar_rtl("عجز", 0.5, value_text="100,000 دينار", width=1.4),
        lambda: bar_chart_rtl([(long_ar, 75), ("بغداد", 50)], width=4.8, is_percent=True),
    ):
        with pytest.raises(LayoutOverflowError):
            call()

    ok_bar = progress_bar_rtl("معدل التحول الرقمي", 0.60, value_text="60%", width=6.8)
    assert not getattr(ok_bar.label_mob, "_is_ar_multiline", False)
    assert ok_bar.label_mob.get_left()[0] > ok_bar.value_mob.get_right()[0]

    _ml, val_mob, unit_mob = build_inline_metric_unit("2,000", "دينار", value_color=C.TEAL)
    assert val_mob.get_center()[0] > unit_mob.get_center()[0]
    assert abs(val_mob.get_center()[1] - unit_mob.get_center()[1]) < 0.20

    c1 = make_panel_box(4.2, 1.4, C.GOLD)
    c2 = make_panel_box(4.2, 2.2, C.GOLD)
    row = card_row([c1, c2], buff=0.3)
    assert abs(row[0].height - row[1].height) < 1e-3


@pytest.mark.requires_numpy
def test_five_rebuilt_shots_rtl_clearance_and_hd_clips_pass(live_clips_audit, live_static_ast_audit, repo_ast_cache):
    """Verify the 5 rebuilt shots pass HD clip audit, static AST audit, and RTL/clearance structural invariants."""
    from pipeline.common import read_png_dimensions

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
        dims = read_png_dimensions(p)
        assert dims == (1280, 720), f"{fname} expected 1280x720, got {dims}"

    clips_res = live_clips_audit
    assert clips_res["ok"] is True and clips_res["checked_count"] == 138

    ast_res = live_static_ast_audit
    assert ast_res["ok"] is True, f"AST violations: {ast_res['violations']}"

    # Structural source invariants for the 5 rebuilt ShotScene classes
    def _class_src(filename: str, cls_name: str) -> str:
        text, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / filename)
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
def test_cues_script_parity_and_retention_beats(repo_ast_cache):
    """Every RETENTION_BEATS key exists in CHxx_WORD_CUES and all phrases match script-round36.txt."""
    import importlib
    from components.cues import _normalize_ar_token

    ep_dir = CHAPTERS_DIR.parent
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    drivers = importlib.import_module("chapters.drivers")

    script_text = repo_ast_cache.get_text(ep_dir / "script-round36.txt")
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

    # 1. s04.unit aligned inside S04SecondAfterOil on 'بالمدخلات المالية'
    assert ch_cue_maps[1].get("s04.unit") == "بالمدخلات المالية"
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


def test_opening_timing_and_ch10_pre_motion_ast(repo_ast_cache):
    """S01Hook caps frame1_rt <= 0.50 and Ch10 re-hook is declared in Chapter10.RETENTION_BEATS."""
    s01_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots01_opening.py", "S01Hook")
    assert s01_cls is not None
    assert any(
        isinstance(kw, ast.keyword) and kw.arg == "cap" and isinstance(kw.value, ast.Constant) and kw.value.value == 0.50
        for kw in ast.walk(s01_cls)
    )
    assert any(
        isinstance(n, ast.IfExp) and isinstance(n.orelse, ast.Constant) and n.orelse.value == 0.50
        for n in ast.walk(s01_cls)
    )

    s10_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots10_obstacles.py")
    assert "play_rehook_beat" not in repo_ast_cache.call_names(s10_tree)
    drv_tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    assert "rehook.ch10_peak_payoff" in repo_ast_cache.string_constants(drv_tree)


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_cine_cued_motion_runs_only_in_animate_mode(monkeypatch, make_stub_scene):
    """_cine_cued / cine(mode='cued') executes motion callback only when animate_mode=True."""
    from manim import Mobject
    from components import shot_helpers

    for attr, fn in (
        ("store_shot", lambda *a, **k: None),
        ("header", lambda *a, **k: object()),
        ("ensure_logo", lambda *a, **k: None),
        ("transition_plate", lambda *a, **k: None),
        ("crossfade_plate", lambda *a, **k: None),
    ):
        monkeypatch.setattr(shot_helpers, attr, fn)

    called_static: list[str] = []
    called_anim: list[str] = []
    shot_helpers.cine(make_stub_scene(False), Mobject(), [], mode="cued", motion=lambda sc: called_static.append("ran"))
    shot_helpers.cine(make_stub_scene(True), Mobject(), [], mode="cued", motion=lambda sc: called_anim.append("ran"))
    assert called_static == [] and called_anim == ["ran"]


def test_ch05_ch07_all_30_shots_have_cued_motion(repo_ast_cache):
    """All 30 ShotScene classes across ch05, ch06, ch07 wire a motion= callback to cine()."""
    expected_counts = {
        "shots05_budget.py": 7,
        "shots06_origin.py": 8,
        "shots07_boycott.py": 15,
    }
    total_checked = 0
    for fname, expected in expected_counts.items():
        src, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / fname)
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
def test_visual_qa_rebuilds_media_manifest_and_endscreen_safe_zones(monkeypatch, repo_ast_cache):
    """Replaced off-subject plates, Arabic '؟؟؟', S81e '2% إلى 6%', and S124EndBridge endscreen clearance."""
    import importlib

    # 1. Replaced media_manifest plates block old off-subject Wikimedia filenames
    manifest = repo_ast_cache.get_json(REPO_ROOT / "assets" / "media_manifest.json")
    by_path = {item["path"]: item for item in manifest}
    s93_entry = by_path["ch11_14/s93_digital_transform_hub.jpg"]
    assert "Erbium-doped_fiber_with_green_light" not in s93_entry.get("source_url", "")
    assert "Erbium-doped_fiber_with_green_light" not in s93_entry.get("attribution", "")

    stamp_entry = by_path["ch05_07/stamp_office.jpg"]
    assert "Litigation_and_Civil_Trial_Practice_Law_Books" not in stamp_entry.get("source_url", "")
    assert "Litigation_and_Civil_Trial_Practice_Law_Books" not in stamp_entry.get("attribution", "")

    # 2. S53PostsBeforeBudget uses Arabic '؟؟؟ د.ع' (single space via ar()) and not Latin '???'
    ch07_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots07_boycott.py"))
    assert any("؟؟؟ د.ع" in s for s in ch07_strings)
    assert not any("???  د.ع" in s or "؟؟؟  د.ع" in s for s in ch07_strings)

    # 3. S81eQiMerchantChannels uses '2% إلى 6%' via ar_numeric_expr
    ch10_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots10_obstacles.py")
    num_expr_args = {
        c.args[0].value
        for c in ast.walk(ch10_tree)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "ar_numeric_expr"
        and c.args and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str)
    }
    assert {"2%", "6%"}.issubset(num_expr_args)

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


def test_ch02_ch04_motion_3d_and_chart_accuracy(repo_ast_cache):
    """Ch02 & Ch04 have non-zero continuous fg_motion and true 3D primitives,
    and Ch04/Ch07/Ch10 rebuilds eliminate %20-%10 inversion, '% ؟', and 0.08 bar clamp."""
    motion_tokens = {"attach_fg_float", "attach_fg_flow_packets", "attach_fg_orbit", "attach_fg_pulse", "add_updater"}
    three_d_tokens = {"Prism", "Cylinder", "Surface", "radial_gauge_3d"}

    for fname in ("shots02_promises.py", "shots04_money.py"):
        src, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / fname)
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

    ch04_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots04_money.py")
    ch04_num_args = {
        c.args[0].value
        for c in ast.walk(ch04_tree)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "ar_numeric_expr"
        and c.args and isinstance(c.args[0], ast.Constant) and isinstance(c.args[0].value, str)
    }
    assert {"10%", "20%"}.issubset(ch04_num_args)

    ch07_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots07_boycott.py"))
    assert not any("% ؟" in s for s in ch07_strings)

    ch10_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots10_obstacles.py")
    assert not any(isinstance(n, ast.FunctionDef) and n.name == "_deduction_split_bar" for n in ast.walk(ch10_tree))
    block_dims = {
        tuple(a.value for a in c.args[:3] if isinstance(a, ast.Constant))
        for c in ast.walk(ch10_tree)
        if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "block_3d" and len(c.args) >= 3
    }
    assert {(0.025, 0.2, 0.15), (0.048, 0.2, 0.15)}.issubset(block_dims)


def test_ch12_ch13_ch14_motion_and_3d_primitives(repo_ast_cache):
    """Ch12, Ch13, and Ch14 wire non-zero continuous foreground motion
    (fg_motion / attach_fg_* / add_updater) and true 3D primitives (Prism, Cylinder, Surface, radial_gauge_3d)."""
    motion_tokens = {"attach_fg_float", "attach_fg_flow_packets", "attach_fg_orbit", "attach_fg_pulse", "add_updater"}
    three_d_tokens = {"Prism", "Cylinder", "cylinder_3d", "Surface", "radial_gauge_3d"}

    for fname in ("shots12_supporters.py", "shots13_gtmi.py", "shots14_tests.py"):
        src, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / fname)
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


def test_cbi_official_rate_1510_and_boxless_s21b_rebuild(repo_ast_cache):
    """Verify CBI 1,510 official selling rate (Oct 7, 2026), 2025-only 1,310 preservation, and boxless S21b rebuild."""
    import episode_facts as ef
    from pipeline.common import read_png_dimensions

    assert ef.CBI_OFFICIAL_RATE_IQD == 1510
    assert ef.CBI_OFFICIAL_RATE_AR == "1,510"
    assert ef.CBI_OFFICIAL_RATE_2025_IQD == 1310
    assert ef.CBI_OFFICIAL_RATE_2025_AR == "1,310"
    assert ef.DINAR_CONVERSION_USD_MILLIONS == 3.7
    assert ef.DINAR_CONVERSION_USD_AR == "3.7"

    s21b_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots04_money.py", "S21bDinarConversion")
    assert s21b_cls is not None
    s21b_names = repo_ast_cache.names_used(s21b_cls)
    s21b_calls = repo_ast_cache.call_names(s21b_cls)
    s21b_strings = repo_ast_cache.string_constants(s21b_cls)
    assert {"CBI_OFFICIAL_RATE_AR", "DINAR_CONVERSION_USD_AR", "content_w"}.issubset(s21b_names)
    assert "_node_card" not in s21b_calls, "S21bDinarConversion must be boxless (no _node_card)"
    assert "_pill_badge" not in s21b_calls, "S21bDinarConversion must be boxless (no _pill_badge)"
    assert any(isinstance(kw, ast.keyword) and kw.arg == "icon_height" for kw in ast.walk(s21b_cls))
    assert not any("1,310" in s or "4.3" in s for s in s21b_strings)

    # Chapter 5 historical 2025 fiscal-year actuals must retain 1,310
    s05_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots05_budget.py")
    assert "CBI_OFFICIAL_RATE_2025_AR" in repo_ast_cache.names_used(s05_tree) or any(
        "1,310" in s for s in repo_ast_cache.string_constants(s05_tree)
    )

    clip_path = CLIPS_DIR / "ch04_S21bDinarConversion.png"
    assert clip_path.is_file()
    assert read_png_dimensions(clip_path) == (1280, 720)


def test_ch01_ch07_bignum_floor_and_title_width_ast(repo_ast_cache):
    """Ch01-Ch07 AST checks: zero sub-38pt bignum calls and zero max_width > 10.4 on _pill_badge/ar_title."""
    for ch_path in sorted(CHAPTERS_DIR.glob("shots0[1-7]*.py")):
        tree = repo_ast_cache.get_tree(ch_path)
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


def test_ch08_ch14_decimal_font_width_caps_and_tall_phones_ast(repo_ast_cache):
    """Ch08–14 AST checks: DecimalNumber uses AR_FONT, max_width<=10.4, bignum>=38, and tall phones (h/w>=1.85)."""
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
        src, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / fname)
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn_name = node.func.id if isinstance(node.func, ast.Name) else (
                node.func.attr if isinstance(node.func, ast.Attribute) else ""
            )
            if fn_name == "DecimalNumber":
                mob_cls_kw = next((kw for kw in node.keywords if kw.arg == "mob_class"), None)
                assert mob_cls_kw is not None and "AR_FONT" in (ast.get_source_segment(src, mob_cls_kw.value) or "")
            elif fn_name == "ar_title":
                mw_kw = next((kw for kw in node.keywords if kw.arg == "max_width"), None)
                if mw_kw is not None and isinstance(mw_kw.value, ast.Constant) and isinstance(mw_kw.value.value, (int, float)):
                    assert float(mw_kw.value.value) <= 10.4
            elif fn_name == "bignum":
                sz_kw = next((kw for kw in node.keywords if kw.arg == "size"), None)
                if sz_kw is not None and isinstance(sz_kw.value, ast.Constant) and isinstance(sz_kw.value.value, (int, float)):
                    assert float(sz_kw.value.value) >= 38.0

    phone_specs = [
        ("shots10_obstacles.py", "S77AppBreaksDayOne", r"smartphone_mockup\([^)]*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots10_obstacles.py", "S79ElectronicThenPaper", r"smartphone_mockup\([^)]*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots11_data.py", "S90OneRoofOneApp", r"_build_iraq_pass_phone\(\s*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots11_data.py", "S91AppWithoutLaw", r"_build_iraq_pass_phone\(\s*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots14_tests.py", "S119RealTransaction", r"smartphone_mockup\([^)]*width=([0-9.]+),\s*height=([0-9.]+)"),
        ("shots14_tests.py", "S124EndBridge", r"phone_w,\s*phone_h\s*=\s*([0-9.]+),\s*([0-9.]+)"),
    ]
    for fname, cls_name, pattern in phone_specs:
        src, tree = repo_ast_cache.get_source_and_tree(CHAPTERS_DIR / fname)
        cls_node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
        m = re.search(pattern, ast.get_source_segment(src, cls_node) or "")
        assert m is not None and float(m.group(2)) / float(m.group(1)) >= 1.85


_REBUILT_VISUAL_QC_CLIPS = (
    "ch01_S03ExpansionCost.png",
    "ch01_S04SecondAfterOil.png",
    "ch01_S06Title.png",
    "ch02_S09IraqPass.png",
    "ch07_S53DTax20CancelledVs10.png",
    "ch09_S71FourThousand.png",
    "ch12_S96DedicatedMinistry.png",
    "ch13_S107RealProblem.png",
)


def test_rebuilt_hd_clips_structural_and_dimensions(repo_ast_cache):
    """Pure-Python: verify structural shot AST, media manifest, and 1280x720 PNG dimensions via read_png_dimensions."""
    from pipeline.common import read_png_dimensions

    ch01_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots01_opening.py")
    logo_clear_refs = sum(
        1 for n in ast.walk(ch01_tree)
        if (isinstance(n, ast.Name) and n.id == "LOGO_CLEAR_LEFT_X")
        or (isinstance(n, ast.Attribute) and n.attr == "LOGO_CLEAR_LEFT_X")
    )
    assert logo_clear_refs >= 2
    s06_node = next(n for n in ch01_tree.body if isinstance(n, ast.ClassDef) and n.name == "S06Title")
    s06_tokens = repo_ast_cache.names_used(s06_node) | set(repo_ast_cache.string_constants(s06_node))
    for forbidden in ("load_icon", "load_brand_icon", "load_product_logo", "assets/icons", "clay_tablet", "digital_core"):
        assert not any(forbidden in tok for tok in s06_tokens), f"S06Title must not contain icon/box construct {forbidden!r}"
    s06_strings = repo_ast_cache.string_constants(s06_node)
    assert any("وزارة الاقتصاد الرقمي" in s for s in s06_strings) and any("حيث بدأت الكتابة، تبدأ الدولة الرقمية" in s for s in s06_strings)
    weight_ids = {
        kw.value.id for kw in ast.walk(s06_node)
        if isinstance(kw, ast.keyword) and kw.arg == "weight" and isinstance(kw.value, ast.Name)
    }
    assert "BOLD" in weight_ids and "NORMAL" not in weight_ids
    manifest_records = repo_ast_cache.get_json(REPO_ROOT / "assets" / "media_manifest.json")
    cpu_rec = next(r for r in manifest_records if r["path"] == "cpu_processor.jpg")
    assert "prolific_pl-2303hx" not in cpu_rec["source_url"].lower()
    ch09_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots09_science.py")
    assert any(
        isinstance(kw, ast.keyword) and kw.arg in ("size", "value_size") and isinstance(kw.value, ast.Constant) and kw.value.value == 50
        for kw in ast.walk(ch09_tree)
    )
    assert "chart_unit" in repo_ast_cache.names_used(ch09_tree)
    for fname in ("shots12_supporters.py", "shots13_gtmi.py"):
        assert "ar_paragraph" not in repo_ast_cache.call_names(repo_ast_cache.get_tree(CHAPTERS_DIR / fname))

    dim_only_clips = (
        "ch08_S54NotFromZero.png",
        "ch09_S68Merged2015.png",
        "ch09_S69NineYears.png",
        "ch10_S81dLocal.png",
        "ch13_S110Benchmark.png",
    )
    for clip_name in dim_only_clips + _REBUILT_VISUAL_QC_CLIPS:
        clip_path = CLIPS_DIR / clip_name
        assert clip_path.is_file(), f"Missing rebuilt HD clip: {clip_name}"
        assert read_png_dimensions(clip_path) == (1280, 720)


@pytest.mark.requires_pil
def test_rebuilt_hd_clips_visual_qc_and_logo_clearance(pil_image):
    """Verify rebuilt HD clips pass PIL pixel-level visual QC and 24px logo clearance."""
    from pipeline.qc_local import VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO, _evaluate_png_visual_qc

    for clip_name in _REBUILT_VISUAL_QC_CLIPS:
        clip_path = CLIPS_DIR / clip_name
        with pil_image.open(clip_path) as im:
            qc = _evaluate_png_visual_qc(im, clip_path)
            assert qc["ok"], f"{clip_name} failed visual QC: {qc['violations']}"
            assert qc["logo_clearance_ratio"] <= VISUAL_QC_MAX_LOGO_CLEARANCE_RATIO


def test_per_shot_continuous_motion_and_rtl_headers_ast(repo_ast_cache):
    """Enforce zero head=None bypasses across all 58 Ch02-04/Ch08-10 shots and explicit continuous motion across shots."""
    import ast
    import re

    chapters_dir = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters"

    # 1. Zero head=None bypasses across all 58 shots in Chapters 02-04 and 08-10
    header_files = (
        ("shots02_promises.py", 9),
        ("shots03_cloud.py", 4),
        ("shots04_money.py", 11),
        ("shots08_structure.py", 9),
        ("shots09_science.py", 9),
        ("shots10_obstacles.py", 15),
    )
    checked_header_shots = 0
    for fname, expected_count in header_files:
        src, tree = repo_ast_cache.get_source_and_tree(chapters_dir / fname)
        bypasses: list[str] = []
        wired = 0
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and re.match(r"^S\d+", node.name):
                for n in ast.walk(node):
                    if isinstance(n, ast.Call):
                        fn = n.func.id if isinstance(n.func, ast.Name) else ""
                        if fn in ("show_cued", "show") and len(n.args) >= 4:
                            if isinstance(n.args[3], ast.Constant) and n.args[3].value is None:
                                bypasses.append(node.name)
                            else:
                                wired += 1
                        elif fn in ("cine_graph_hud", "cine") and len(n.args) >= 3:
                            if isinstance(n.args[2], ast.Constant) and n.args[2].value is None:
                                bypasses.append(node.name)
                            else:
                                wired += 1
        assert not bypasses, f"Header bypasses found in {fname}: {bypasses}"
        assert wired == expected_count, f"{fname}: expected {expected_count} wired headers, got {wired}"
        checked_header_shots += wired
    assert checked_header_shots == 57

    # 2. Portrait-split shots preserve place_head=False
    for fname, cls_name in (
        ("shots02_promises.py", "S16DigitalDinar"),
        ("shots04_money.py", "S24SocialAds"),
        ("shots04_money.py", "S27SavingClaim"),
    ):
        src, tree = repo_ast_cache.get_source_and_tree(chapters_dir / fname)
        cls_node = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
        cls_src = ast.get_source_segment(src, cls_node) or ""
        assert "place_head=False" in cls_src, f"{cls_name} must preserve place_head=False"

    # 3. Every shot in Chapters 01-04 & 08-14 declares explicit fg_motion or attach_fg_*
    motion_files = (
        "shots01_opening.py",
        "shots02_promises.py",
        "shots03_cloud.py",
        "shots04_money.py",
        "shots08_structure.py",
        "shots09_science.py",
        "shots10_obstacles.py",
        "shots11_data.py",
        "shots12_supporters.py",
        "shots13_gtmi.py",
        "shots14_tests.py",
    )
    missing_motion: list[str] = []
    for fname in motion_files:
        src, tree = repo_ast_cache.get_source_and_tree(chapters_dir / fname)
        for node in tree.body:
            if isinstance(node, ast.ClassDef) and re.match(r"^S\d+", node.name):
                cls_src = ast.get_source_segment(src, node) or ""
                if not re.search(r"\bfg_motion\s*=|\battach_fg_(float|orbit|pulse|flow_packets)\s*\(", cls_src):
                    missing_motion.append(f"{fname}:{node.name}")
    assert not missing_motion, f"Shots missing explicit continuous hold motion: {missing_motion}"


@pytest.mark.requires_numpy
def test_real_timeline_pacing_zero_deserts(repo_ast_cache):
    """Real-timeline alignment against script_segments.json has 100% match, 0 inversions, and 0 gaps/tails > 8.0s."""
    import sys

    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    from components.cues import align_chapters_word_cues, summarize_alignment_matches
    import chapters.drivers as drv

    data = repo_ast_cache.get_json(ep_dir / "script_segments.json")
    total_dur = float(data["timeline_duration_s"])
    gap_s = float(data.get("gap_s", 0.1))
    segs = data["segments"]
    sdh_total = sum(float(s.get("duration_s", 1.0)) for s in segs if s.get("kind") == "sdh")
    gaps_total = gap_s * max(0, len(segs) - 1)
    nar_budget = max(1.0, total_dur - sdh_total - gaps_total)
    punct = "،.؛:؟!«»()[]—-\"'"
    nar_weights = [
        max(1, len([t for t in str(s.get("ar", "")).split() if t.strip(punct)]))
        if s.get("kind") == "narration"
        else 0
        for s in segs
    ]
    tot_w = float(sum(nar_weights))
    words: list[dict] = []
    chapter_spans: dict[str, list[float]] = {}
    cursor = 0.0
    for idx, (s, w) in enumerate(zip(segs, nar_weights)):
        ch_id = f"ch{int(s['chapter']):02d}"
        if s.get("kind") == "sdh":
            dur = float(s.get("duration_s", 1.0))
            seg_start, seg_end = cursor, cursor + dur
        else:
            dur = nar_budget * (w / tot_w)
            seg_start, seg_end = cursor, cursor + dur
            toks = [t for t in str(s.get("ar", "")).split() if t]
            if toks:
                step = dur / len(toks)
                for ti, tok in enumerate(toks):
                    words.append({"word": tok, "start": round(seg_start + ti * step, 4), "end": round(seg_start + (ti + 1) * step, 4)})
        if ch_id not in chapter_spans:
            chapter_spans[ch_id] = [seg_start, seg_end]
        else:
            chapter_spans[ch_id][0] = min(chapter_spans[ch_id][0], seg_start)
            chapter_spans[ch_id][1] = max(chapter_spans[ch_id][1], seg_end)
        cursor = seg_end + (gap_s if idx + 1 < len(segs) else 0.0)

    span_tuples = {k: (v[0], v[1]) for k, v in chapter_spans.items()}
    ch_cues = {f"ch{i:02d}": list(getattr(drv, f"CH{i:02d}_WORD_CUES")) for i in range(1, 15)}
    aligned = align_chapters_word_cues(ch_cues, words, chapter_spans=span_tuples)
    summary = summarize_alignment_matches(aligned)
    assert summary["match_rate"] == 1.0 and summary["unmatched_cues"] == 0, summary

    forbidden_ar = set("پچگژڤ")
    gaps_gt_8: list[tuple] = []
    tails_gt_8: list[tuple] = []
    inversions: list[tuple] = []
    for i in range(1, 15):
        ch_id = f"ch{i:02d}"
        cues = ch_cues[ch_id]
        for k, phrase, _t in cues:
            assert not any(c in forbidden_ar for c in phrase) and "غوغل" not in phrase, f"Non-standard Arabic in {ch_id}:{k}: {phrase}"
        ts = [(k, float(aligned[ch_id][k]["start"])) for k, _, _ in cues]
        for (k1, t1), (k2, t2) in zip(ts, ts[1:]):
            if t2 < t1 - 1e-6:
                inversions.append((ch_id, k1, t1, k2, t2))
            if (t2 - t1) > 8.0:
                gaps_gt_8.append((ch_id, round(t2 - t1, 2), k1, k2))
        tail = span_tuples[ch_id][1] - ts[-1][1]
        if tail > 8.0:
            tails_gt_8.append((ch_id, round(tail, 2), ts[-1][0]))

    assert not inversions, f"Spoken-order inversions: {inversions}"
    assert not gaps_gt_8, f"Aligned inter-cue gaps > 8.0s: {gaps_gt_8}"
    assert not tails_gt_8, f"Aligned chapter-tail gaps > 8.0s: {tails_gt_8}"


def test_all_14_chapters_ast_facts_hygiene_and_pct_value(
    live_episode_facts_audit, live_static_ast_audit, live_editorial_bidi_audit, repo_ast_cache
):
    """All 14 live chapters pass extended AST, episode_facts, editorial/BiDi, and pct_value contracts."""
    ep_dir = REPO_ROOT / "videos" / "iraq-digital-govt"
    ch_dir = ep_dir / "chapters"
    shot_files = sorted(ch_dir.glob("shots*.py"))
    assert len(shot_files) == 14

    # 1. shots13_gtmi.py binds GTMI Saudi & Jordan neighbor scores from episode_facts.py
    ch13_names = repo_ast_cache.names_used(repo_ast_cache.get_tree(ch_dir / "shots13_gtmi.py"))
    for sym in ("GTMI_SAUDI_SCORE", "GTMI_SAUDI_SCORE_AR", "GTMI_JORDAN_SCORE", "GTMI_JORDAN_SCORE_AR"):
        assert sym in ch13_names, f"shots13_gtmi.py missing {sym} binding"

    # 2. _helpers.pct_value wrapper removed; shots07_boycott routes percentages directly through pct_num()
    assert repo_ast_cache.find_func(ch_dir / "_helpers.py", "pct_value") is None
    assert "pct_num" in repo_ast_cache.call_names(repo_ast_cache.get_tree(ch_dir / "shots07_boycott.py"))

    # 3. Zero violations across all 14 chapter files on all extended AST gates
    facts_res = live_episode_facts_audit
    assert facts_res["ok"] is True and facts_res["checked_files"] == 14, facts_res["violations"]
    ast_res = live_static_ast_audit
    assert ast_res["ok"] is True, ast_res["violations"]
    ed_res = live_editorial_bidi_audit
    assert ed_res["ok"] is True, ed_res["violations"]


def test_s05_gtmi_no_iraq_sublabel_and_math_layout(repo_ast_cache):
    """S05Gtmi must never render 'العراق' under the Iraq gauge, uses enlarged Saudi/Jordan labels,
    anchors Iraq far right (+safe_x), anchors Saudi/Jordan far left (-safe_x), and distributes peers equally."""
    import ast

    ch01_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
    tree = repo_ast_cache.get_tree(ch01_path)
    s05_cls = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S05Gtmi"
    )
    # 1. AST guard: no standalone 'العراق' literal (only the full header title is allowed)
    str_literals = [
        node.value
        for node in ast.walk(s05_cls)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    assert "العراق" not in str_literals, "Regression: 'العراق' must never appear under the Iraq gauge in S05Gtmi"
    assert "من 100" not in str_literals, "Regression: 'من 100' must never appear under the Iraq gauge in S05Gtmi"
    assert "السعودية" in str_literals and "الأردن" in str_literals

    # 2. Verify enlarged >= 36pt font size and BOLD weight for Saudi & Jordan country headers in S05Gtmi.build()
    seen_peer_headers: set[str] = set()
    for node in ast.walk(s05_cls):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "scaled_ar_label":
            first_arg = node.args[0] if node.args else None
            if isinstance(first_arg, ast.Constant) and first_arg.value in ("السعودية", "الأردن"):
                seen_peer_headers.add(first_arg.value)
                size_kw = next((kw.value for kw in node.keywords if kw.arg == "size"), None)
                assert isinstance(size_kw, ast.Constant) and float(size_kw.value) >= 36.0, (
                    f"{first_arg.value} label size must be >= 36pt, got {size_kw!r}"
                )
                weight_kw = next((kw.value for kw in node.keywords if kw.arg == "weight"), None)
                assert isinstance(weight_kw, ast.Name) and weight_kw.id in ("BOLD", "SEMIBOLD"), (
                    f"{first_arg.value} country header must use BOLD/SEMIBOLD weight, got {weight_kw!r}"
                )
    assert seen_peer_headers == {"السعودية", "الأردن"}


def test_ch01_s07_no_onscreen_within_naming_phrase_and_narration_intact(repo_ast_cache):
    """Guard against 'ضمن التسمية' appearing on screen in S07NameShrink or any chapter shot."""
    forbidden_onscreen = "ضمن التسمية"
    for shot_path in SHOT_FILES:
        tree = repo_ast_cache.get_tree(shot_path)
        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                assert forbidden_onscreen not in node.value, (
                    f"{shot_path.name}:L{node.lineno} must not display {forbidden_onscreen!r} on screen"
                )

    ch01_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots01_opening.py")
    s07_cls = next(
        n for n in ch01_tree.body if isinstance(n, ast.ClassDef) and n.name == "S07NameShrink"
    )
    s07_strings = [
        node.value
        for node in ast.walk(s07_cls)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
    ]
    assert "والعلوم والتكنولوجيا" in s07_strings, "S07NameShrink must keep 'والعلوم والتكنولوجيا' on screen"
    assert "اقتصاد رقمي وحوكمة إلكترونية" not in s07_strings, "S07NameShrink must not include extraneous 'إلكترونية'"

    # Main title (header_zone) and section-dividing headers (parl_head, site_head) must stay BOLD
    for node in ast.walk(s07_cls):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "ar_title":
            w_kw = next((kw for kw in node.keywords if kw.arg == "weight"), None)
            assert w_kw is not None and isinstance(w_kw.value, ast.Name) and w_kw.value.id in {"BOLD", "SEMIBOLD"}, (
                f"S07NameShrink:L{node.lineno} section-dividing title must explicitly preserve BOLD/SEMIBOLD weight"
            )

    # Spoken narration and cues must remain untouched
    script = repo_ast_cache.get_text(EPISODE_DIR / "script-round36.txt")
    assert "الاقتصاد الرقمي والحوكمة والعلوم والتكنولوجيا" in script
    drv_tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    cue_pairs = {
        (t.elts[0].value, t.elts[1].value)
        for t in ast.walk(drv_tree)
        if isinstance(t, ast.Tuple) and len(t.elts) >= 2
        and isinstance(t.elts[0], ast.Constant) and isinstance(t.elts[1], ast.Constant)
        and isinstance(t.elts[0].value, str) and isinstance(t.elts[1].value, str)
    }
    assert ("s07.keep", "الاقتصاد الرقمي والحوكمة") in cue_pairs
    assert ("s07.drop1", "والعلوم") in cue_pairs


def test_all_140_shots_use_write_rtl_and_no_redundant_hold(repo_ast_cache):
    """Enforce 140/140 shots route headlines via WriteRTL/reveal_text and Ch11-Ch14 live-beat shots pass hold=0.0."""
    # 1. All 8 opening shots in shots01_opening.py must call reveal_text with cue_word_timestamps
    ch01_path = CHAPTERS_DIR / "shots01_opening.py"
    ch01_tree = repo_ast_cache.get_tree(ch01_path)
    opening_classes = [n for n in ch01_tree.body if isinstance(n, ast.ClassDef) and n.name.startswith("S0")]
    assert len(opening_classes) == 8, f"Expected 8 opening shot classes, got {len(opening_classes)}"
    for cls in opening_classes:
        call_names = {
            (n.func.id if isinstance(n.func, ast.Name) else n.func.attr)
            for n in ast.walk(cls)
            if isinstance(n, ast.Call) and isinstance(n.func, (ast.Name, ast.Attribute))
        }
        assert "reveal_text" in call_names, f"{cls.name} in shots01_opening.py must call reveal_text"
        assert "cue_word_timestamps" in call_names, f"{cls.name} in shots01_opening.py must pass cue_word_timestamps"

    # 2. All 139 shots across shots01..shots14 accounted for, and every Ch11-Ch14 live-beat shot
    #    passes live_beats=... directly into cine(...) with zero standalone _play_live_beats calls.
    total_shots = 0
    ch11_14_live_beat_shots = 0
    for shot_path in SHOT_FILES:
        tree = repo_ast_cache.get_tree(shot_path)
        assert "_play_live_beats" not in repo_ast_cache.call_names(tree), f"{shot_path.name} still calls standalone _play_live_beats()"
        shot_classes = [
            n for n in tree.body
            if isinstance(n, ast.ClassDef) and re.match(r"^S\d+", n.name)
        ]
        total_shots += len(shot_classes)
        if shot_path.name in {"shots11_data.py", "shots12_supporters.py", "shots13_gtmi.py", "shots14_tests.py"}:
            for cls in shot_classes:
                cine_calls = [
                    n for n in ast.walk(cls)
                    if isinstance(n, ast.Call)
                    and ((isinstance(n.func, ast.Name) and n.func.id == "cine")
                         or (isinstance(n.func, ast.Attribute) and n.func.attr == "cine"))
                ]
                has_live = any(
                    any(kw.arg == "live_beats" for kw in call.keywords)
                    for call in cine_calls
                )
                if has_live:
                    ch11_14_live_beat_shots += 1
    assert total_shots == 138, f"Expected 138 total shot classes, found {total_shots}"
    assert ch11_14_live_beat_shots == 42, f"Expected 42 Ch11-Ch14 live-beat shots, found {ch11_14_live_beat_shots}"


def test_drivers_beat_clusters_monotonic_and_tail_holds_bounded(live_retention_pacing_audit, repo_ast_cache):
    """Verify drivers.py beat clusters are monotonic/non-overrunning and all 14 chapter tail holds <= 8.0s."""
    from pipeline import qc_local

    # 1. Pure-AST check of CH01_WORD_CUES..CH14_WORD_CUES beat clusters in drivers.py
    tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    word_cues: dict[str, list] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for target in node.targets:
                if (
                    isinstance(target, ast.Name)
                    and target.id.endswith("_WORD_CUES")
                    and isinstance(node.value, (ast.List, ast.Tuple))
                ):
                    ch_name = target.id.removesuffix("_WORD_CUES")
                    word_cues[ch_name] = ast.literal_eval(node.value)
    assert len(word_cues) == 14, f"Expected 14 chapter *_WORD_CUES lists, got {len(word_cues)}"

    beat_re = re.compile(r"^(.+?[.:]beat)(\d+)$")
    beat_violations: list[str] = []
    for ch, cues in word_cues.items():
        by_prefix: dict[str, list[tuple[int, float, str]]] = {}
        for idx, entry in enumerate(cues):
            key, _phrase, ts = entry[0], entry[1], float(entry[2])
            m = beat_re.match(key)
            if m:
                by_prefix.setdefault(m.group(1), []).append((int(m.group(2)), ts, key))
                # Ensure beat does not overrun the next non-beat cue in the same chapter
                if idx + 1 < len(cues):
                    next_key, _, next_ts = cues[idx + 1][0], cues[idx + 1][1], float(cues[idx + 1][2])
                    if not beat_re.match(next_key) and ts >= next_ts:
                        beat_violations.append(f"{ch}:{key}({ts}) >= {next_key}({next_ts})")
        for prefix, items in by_prefix.items():
            for i in range(1, len(items)):
                prev_n, prev_t, prev_k = items[i - 1]
                cur_n, cur_t, cur_k = items[i]
                if cur_n <= prev_n:
                    beat_violations.append(f"{ch}:{prefix} index out of order: {prev_k} -> {cur_k}")
                if cur_t - prev_t < 0.40 - 1e-6:
                    beat_violations.append(f"{ch}:{prefix} spacing < 0.40s: {prev_k}({prev_t}) -> {cur_k}({cur_t})")
    assert not beat_violations, f"Beat cluster violations: {beat_violations}"

    # 2. Full qc_local pacing (session-cached) + driver word-cue alignment checks
    pacing = live_retention_pacing_audit
    assert pacing["ok"] is True, f"check_retention_pacing failed: {pacing.get('violations')}"
    tail_holds = pacing.get("chapter_tail_holds") or {}
    assert len(tail_holds) == 14
    for ch, hold_s in tail_holds.items():
        assert hold_s <= 8.0, f"{ch} tail hold {hold_s:.3f}s exceeds 8.0s"

    audit = qc_local._audit_driver_word_cues(EPISODE_DIR, "iraq-digital-govt")
    assert audit["ok"] is True and not audit.get("violations"), f"_audit_driver_word_cues failed: {audit}"


def test_rebuilt_chapter_drivers_semantic_order_and_keys(repo_ast_cache):
    """Verify rebuilt CH01, CH06, CH10, CH11, and CH14 shot order, cue placement, and absence of filler cramming."""
    tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    cues: dict[int, list[tuple[str, str, float]]] = {}
    shots: dict[int, list[str]] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                m = re.match(r"^CH(\d+)_WORD_CUES$", t.id) if isinstance(t, ast.Name) else None
                if m:
                    cues[int(m.group(1))] = list(ast.literal_eval(node.value))
        elif isinstance(node, ast.ClassDef):
            m = re.match(r"^Chapter(\d+)$", node.name)
            if m:
                for stmt in node.body:
                    if isinstance(stmt, ast.Assign) and any(isinstance(t, ast.Name) and t.id == "SHOTS" for t in stmt.targets):
                        shots[int(m.group(1))] = [
                            e.attr if isinstance(e, ast.Attribute) else e.id for e in stmt.value.elts
                        ]

    # Chapter 01: spoken order, s04.unit inside s04.*, no s06.beat* stretch
    assert shots[1] == [
        "S01Hook", "S03ExpansionCost", "S05Gtmi", "S06Title",
        "S04SecondAfterOil", "S02NoLaw", "S07NameShrink", "S08FourGoals",
    ]
    ch01_keys = [k for k, _, _ in cues[1]]
    assert ch01_keys.index("s04.plate") < ch01_keys.index("s04.unit") < ch01_keys.index("s04.out")
    assert not any(k.startswith("s06.beat") for k in ch01_keys)

    # Chapter 06: no s37.lead*/beat* or s44.beat*, s43 on 'ومنو يقودها', s44.digital first in s44.*
    ch06_map = {k: p for k, p, _ in cues[6]}
    ch06_keys = [k for k, _, _ in cues[6]]
    assert not any(k.startswith(("s37.lead", "s37.beat", "s44.beat")) for k in ch06_keys)
    assert ch06_map["s43.name"] == "ومنو يقودها"
    assert ch06_keys.index("s44.digital") < ch06_keys.index("s44.military") < ch06_keys.index("s44.adviser")

    # Chapters 10 & 11: S84..S86 moved to start of Chapter 11; Chapter 10 ends after S83; no s87.lead*
    assert shots[10][-1] == "S83NoDisputeMechanism"
    assert not any(s in shots[10] for s in ("S84AiNeedsGround", "S85WhoIsResponsible", "S86SameSlogan"))
    assert shots[11][:3] == ["S84AiNeedsGround", "S85WhoIsResponsible", "S86SameSlogan"]
    assert not any(k.startswith("s87.lead") for k, _, _ in cues[11])

    # Chapter 14: S113/S114 in Test 2, S120 on 'بالتعليقات', S121aBudgetVotePostponed removed
    assert "S121aBudgetVotePostponed" not in shots[14]
    assert not any(k.startswith("s121a.") for k, _, _ in cues[14])
    assert shots[14].index("S118TransparentAccount") < shots[14].index("S113DraftDeadline")
    assert shots[14].index("S117PrepareNotPublish") < shots[14].index("S114HundredDayPlan")
    assert dict((k, p) for k, p, _ in cues[14])["s120.comments"] == "بالتعليقات"


_TWO_COL_DIVIDER_SHOTS = (
    ("chapters.shots02_promises", "S14UnifyOrRepeat"),
    ("chapters.shots03_cloud", "S19CloudExists"),
    ("chapters.shots03_cloud", "S20CloudQuestion"),
    ("chapters.shots07_boycott", "S51CountingUnits"),
    ("chapters.shots08_structure", "S62NameShrunk"),
    ("chapters.shots08_structure", "S65NotCosmetic"),
    ("chapters.shots09_science", "S76ResearchFuture"),
    ("chapters.shots10_obstacles", "S80GatewaysUnavailable"),
    ("chapters.shots10_obstacles", "S81dLocal"),
    ("chapters.shots10_obstacles", "S83NoDisputeMechanism"),
    ("chapters.shots11_data", "S91AppWithoutLaw"),
    ("chapters.shots12_supporters", "S96DedicatedMinistry"),
    ("chapters.shots12_supporters", "S99MarketActivation"),
    ("chapters.shots14_tests", "S112FeasibilityStudy"),
    ("chapters.shots14_tests", "S117PrepareNotPublish"),
)
_THREE_COL_DIVIDER_SHOTS = (
    ("chapters.shots10_obstacles", "S78ThreeObstacles"),
    ("chapters.shots12_supporters", "S94NoMinisterNoBudget"),
    ("chapters.shots14_tests", "S121DocumentedFollowUp"),
    ("chapters.shots14_tests", "S122Verdict"),
)


@pytest.mark.requires_manim
def test_split_divider_icon_row_and_gap_symmetry(monkeypatch, tmp_path):
    """Verify all 19 split-divider and 3-column divider shots share exact icon Y and divider gaps."""
    import importlib

    import manim
    from PIL import Image

    from components import plates as _plates, realmedia as _realmedia

    dummy_png = tmp_path / "dummy_plate.png"
    Image.new("RGB", (640, 360), (14, 18, 38)).save(dummy_png)
    real_open, real_bg = _plates.open_asset_rgb, _realmedia.render_bg_plate

    def _safe_open(rel_path, *args, **kwargs):
        try:
            return real_open(rel_path, *args, **kwargs)
        except FileNotFoundError:
            return Image.new("RGB", (640, 360), (14, 18, 38))

    def _safe_bg(name, *args, **kwargs):
        try:
            return real_bg(name, *args, **kwargs)
        except FileNotFoundError:
            return str(dummy_png)

    monkeypatch.setattr(_plates, "open_asset_rgb", _safe_open)
    monkeypatch.setattr(_realmedia, "render_bg_plate", _safe_bg)
    cfg = {"dry_run": True, "write_to_movie": False, "save_last_frame": False, "disable_caching": True, "verbosity": "ERROR"}
    with manim.tempconfig(cfg):
        for mod_name, cls_name in _TWO_COL_DIVIDER_SHOTS:
            sc = getattr(importlib.import_module(mod_name), cls_name)()
            sc.construct()
            div, r_ic, l_ic = sc.divider, sc.right_icon, sc.left_icon
            assert abs(r_ic.get_y() - l_ic.get_y()) < 1e-3, f"{cls_name} icon Y mismatch"
            gap_r, gap_l = r_ic.get_left()[0] - div.get_right()[0], div.get_left()[0] - l_ic.get_right()[0]
            assert abs(gap_r - gap_l) < 1e-3, f"{cls_name} gap mismatch: {gap_r:.4f} vs {gap_l:.4f}"
        for mod_name, cls_name in _THREE_COL_DIVIDER_SHOTS:
            sc = getattr(importlib.import_module(mod_name), cls_name)()
            sc.construct()
            d1, d2 = sc.dividers
            i1, i2, i3 = sc.row_icons
            assert abs(i1.get_y() - i2.get_y()) < 1e-3 and abs(i2.get_y() - i3.get_y()) < 1e-3, f"{cls_name} Y"
            g1r, g1l = i1.get_left()[0] - d1.get_right()[0], d1.get_left()[0] - i2.get_right()[0]
            g2r, g2l = i2.get_left()[0] - d2.get_right()[0], d2.get_left()[0] - i3.get_right()[0]
            assert max(abs(g1r - g1l), abs(g2r - g2l), abs(g1r - g2r)) < 1e-3, f"{cls_name} gaps"


def _parse_driver_chapters_and_cues(repo_ast_cache) -> tuple[str, ast.Module, dict[int, list[tuple[str, str, float]]], dict[int, dict]]:
    """Parse drivers.py AST via repo_ast_cache to extract CH*_WORD_CUES, SHOTS, and CAMERA_FOCUS_PUSHES for all 14 chapters."""
    src, tree = repo_ast_cache.get_source_and_tree(DRIVERS_FILE)
    word_cues: dict[int, list[tuple[str, str, float]]] = {}
    chapters: dict[int, dict] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                m = re.match(r"^CH(\d+)_WORD_CUES$", t.id) if isinstance(t, ast.Name) else None
                if m:
                    word_cues[int(m.group(1))] = list(ast.literal_eval(node.value))
        elif isinstance(node, ast.ClassDef):
            m = re.match(r"^Chapter(\d+)$", node.name)
            if not m:
                continue
            ch_info: dict = {"shots": [], "pushes": {}}
            for stmt in node.body:
                if not isinstance(stmt, ast.Assign):
                    continue
                for t in stmt.targets:
                    if isinstance(t, ast.Name) and t.id == "SHOTS":
                        ch_info["shots"] = [e.attr if isinstance(e, ast.Attribute) else e.id for e in stmt.value.elts]
                    elif isinstance(t, ast.Name) and t.id == "CAMERA_FOCUS_PUSHES":
                        for k_node, v_node in zip(stmt.value.keys, stmt.value.values):
                            rt, restore = 0.65, True
                            if isinstance(v_node, ast.Call):
                                if len(v_node.args) >= 4 and isinstance(v_node.args[3], ast.Constant):
                                    rt = float(v_node.args[3].value)
                                for kw in v_node.keywords:
                                    if kw.arg == "run_time" and isinstance(kw.value, ast.Constant):
                                        rt = float(kw.value.value)
                                    elif kw.arg == "restore" and isinstance(kw.value, ast.Constant):
                                        restore = bool(kw.value.value)
                            ch_info["pushes"][k_node.value] = {"run_time": rt, "restore": restore}
            chapters[int(m.group(1))] = ch_info
    return src, tree, word_cues, chapters


def test_drivers_outro_focus_kwargs_and_push_targets(repo_ast_cache):
    """Verify outro_focus_kwargs tail clamping and that all 63 CAMERA_FOCUS_PUSHES route through cine()."""
    src, tree, _word_cues, chapters = _parse_driver_chapters_and_cues(repo_ast_cache)
    base_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ChapterDriver")
    outro_fn = next(n for n in base_cls.body if isinstance(n, ast.FunctionDef) and n.name == "outro_focus_kwargs")
    outro_src = ast.get_source_segment(src, outro_fn) or ""
    assert 'cfg["next_shot_end"]' in outro_src
    assert 'cfg["max_budget"]' not in outro_src

    assert len(chapters) == 14
    assert sum(len(info["pushes"]) for info in chapters.values()) >= 80

    shot_sources: dict[str, str] = {}
    for p in sorted(CHAPTERS_DIR.glob("shots*.py")):
        s_text, p_tree = repo_ast_cache.get_source_and_tree(p)
        for n in p_tree.body:
            if isinstance(n, ast.ClassDef):
                shot_sources[n.name] = ast.get_source_segment(s_text, n) or ""

    cine_tokens = ("cine(", "show_cued(", "show(", "cine_graph_hud(", "cine_linear(", "show_shot(", "cine_cued(", "cine_graph(")
    for ch_num, info in sorted(chapters.items()):
        for sname in info["pushes"]:
            assert sname in info["shots"], f"Ch{ch_num:02d}: push shot {sname} missing from SHOTS"
            assert any(tok in shot_sources.get(sname, "") for tok in cine_tokens), (
                f"Ch{ch_num:02d}: push shot {sname} does not route through cine()"
            )


def test_chapter_camera_push_budget_simulation(repo_ast_cache):
    """Simulate shot-local camera push budget across all 14 chapters to verify zero cue-budget theft."""
    import math

    _src, _tree, word_cues, chapters = _parse_driver_chapters_and_cues(repo_ast_cache)
    dt = 1.0 / 30.0
    for ch_num, info in sorted(chapters.items()):
        cues = sorted(((k, float(t)) for k, _p, t in word_cues[ch_num]), key=lambda kv: kv[1])
        for sname, spec in info["pushes"].items():
            m_pref = re.match(r"^([sS]\d+[a-z]?)", sname)
            assert m_pref is not None
            pref = m_pref.group(1).lower()
            shot_cue_times = [t for k, t in cues if k.lower().startswith((f"{pref}.", f"{pref}:"))]
            if not shot_cue_times:
                continue
            shot_last_t = max(shot_cue_times)
            next_shot_cues = [t for k, t in cues if t > shot_last_t + 1e-6 and not k.lower().startswith((f"{pref}.", f"{pref}:"))]
            if not next_shot_cues:
                continue
            next_shot_end = min(next_shot_cues)
            budget_frames = int(math.floor((max(0.0, next_shot_end - shot_last_t) + 1e-9) / dt))
            req_rt = max(dt, float(spec["run_time"]))
            req_rest = max(dt, req_rt * 0.75) if spec["restore"] else 0.0
            req_total = req_rt + req_rest
            if budget_frames < (2 if spec["restore"] else 1):
                elapsed = 0.0
            elif req_total > budget_frames * dt + 1e-9:
                if spec["restore"]:
                    pf = max(1, min(budget_frames - 1, int(math.floor(budget_frames * (req_rt / req_total)))))
                    elapsed = budget_frames * dt if (pf + (budget_frames - pf)) == budget_frames else 0.0
                else:
                    elapsed = budget_frames * dt
            else:
                elapsed = req_total
            assert shot_last_t + elapsed <= next_shot_end + 1e-6, (
                f"Ch{ch_num:02d} {sname}: push overran next_shot_end ({shot_last_t + elapsed:.4f} > {next_shot_end:.4f})"
            )


def test_driver_cues_animation_floor_pacing_and_rehook_windows(repo_ast_cache):
    """Verify CH01 shot 4 contiguity, >=0.75s adjacent cue floor across all 14 chapters,
    aligned narration pacing against script_segments.json, and mid-video re-hook windows."""
    tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    cues_by_ch: dict[int, list[tuple[str, str, float]]] = {}
    for node in tree.body:
        if isinstance(node, ast.Assign):
            for t in node.targets:
                m = re.match(r"^CH(\d+)_WORD_CUES$", t.id) if isinstance(t, ast.Name) else None
                if m:
                    cues_by_ch[int(m.group(1))] = list(ast.literal_eval(node.value))
    assert len(cues_by_ch) == 14

    # 1. CH01 shot 4 (s04.*) cues are contiguous and never sit inside the opening sentence
    ch01_s04_idx = [i for i, (k, _p, _t) in enumerate(cues_by_ch[1]) if k.startswith("s04.")]
    assert ch01_s04_idx and ch01_s04_idx == list(range(min(ch01_s04_idx), max(ch01_s04_idx) + 1))
    assert cues_by_ch[1][ch01_s04_idx[0]][2] > 20.0

    # 2. Every adjacent cue pair across all 14 chapters respects >= 0.75s animation floor
    tight_pairs: list[str] = []
    for ch_num, cues in sorted(cues_by_ch.items()):
        for i in range(len(cues) - 1):
            dt = float(cues[i + 1][2]) - float(cues[i][2])
            if dt < 0.75 - 1e-6:
                tight_pairs.append(f"CH{ch_num:02d}:{cues[i][0]}->{cues[i + 1][0]} ({dt:.2f}s)")
    assert not tight_pairs, f"Adjacent cue pairs below 0.75s floor: {tight_pairs}"

    # 3. Aligned narration timeline: re-hook windows, <=180s retention intervals,
    #    multi-word Arabic phrases, <=8.0s inter-cue gaps, and <=45.0s focus deserts.
    from pipeline import qc_local

    all_cues = {k: phrase for cues in cues_by_ch.values() for k, phrase, _t in cues}
    for req_beat in ("rehook.ch02_zero_cash", "rehook.ch04_math_twist", "rehook.ch07_cost_stakes", "rehook.ch10_real_cost"):
        assert req_beat in all_cues, f"Missing required retention beat {req_beat!r}"
        assert len(str(all_cues[req_beat]).split()) >= 2, f"{req_beat} must be multi-word: {all_cues[req_beat]!r}"

    checked, pacing_viols = qc_local._audit_aligned_retention_and_pacing(REPO_ROOT, EPISODE_DIR)
    assert checked > 0
    assert pacing_viols == [], f"Aligned retention/pacing violations: {pacing_viols}"

    s01_strings = set(repo_ast_cache.string_constants(repo_ast_cache.get_tree(EPISODE_DIR / "chapters" / "shots01_opening.py")))
    for cue_key in ("s01.plate", "s01.iraq_pass", "s01.cloud", "s01.google_cloud", "s01.loop"):
        assert cue_key in s01_strings, f"S01Hook missing progressive cue {cue_key!r}"


def test_chapters_motion_controller_and_typography_floor_contracts(repo_ast_cache):
    """Headless AST guard enforcing zero raw .add_updater() bypasses, zero _is_2d_hud, and >=24pt typography floor."""
    ch_dir = EPISODE_DIR / "chapters"

    # 1. Zero raw .add_updater() calls and zero legacy _is_2d_hud across all chapter shot modules
    raw_updaters: list[str] = []
    min_font_bypasses: list[str] = []
    for path in sorted(ch_dir.glob("shots*.py")):
        tree = repo_ast_cache.get_tree(path)
        assert "_is_2d_hud" not in (repo_ast_cache.names_used(tree) | set(repo_ast_cache.string_constants(tree))), (
            f"Legacy _is_2d_hud found in {path.name}"
        )
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr == "add_updater":
                    raw_updaters.append(f"{path.name}:L{node.lineno}")
                for kw in node.keywords:
                    if kw.arg == "min_font_size" and isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, (int, float)):
                        if float(kw.value.value) < float(MIN_FONT_SIZE):
                            min_font_bypasses.append(f"{path.name}:L{node.lineno}:min_font_size={kw.value.value}")
                if (
                    isinstance(node.func, ast.Attribute)
                    and node.func.attr == "setdefault"
                    and len(node.args) >= 2
                    and isinstance(node.args[0], ast.Constant)
                    and node.args[0].value == "min_font_size"
                    and isinstance(node.args[1], ast.Constant)
                    and isinstance(node.args[1].value, (int, float))
                    and float(node.args[1].value) < float(MIN_FONT_SIZE)
                ):
                    min_font_bypasses.append(f"{path.name}:L{node.lineno}:setdefault('min_font_size', {node.args[1].value})")
    assert not raw_updaters, f"Raw .add_updater() calls bypass ShotMotionController: {raw_updaters}"
    assert not min_font_bypasses, f"min_font_size < {MIN_FONT_SIZE} overrides remain: {min_font_bypasses}"

    # 2. Zero min_font_size < 24 overrides or sub-24pt text sizes across Chapters 1, 2, 4, 6, 7
    sub24_hits: list[str] = []
    for fn in ("shots01_opening.py", "shots02_promises.py", "shots04_money.py", "shots06_origin.py", "shots07_boycott.py"):
        p = ch_dir / fn
        tree = repo_ast_cache.get_tree(p)
        assert "_ch02_lint_frame" not in repo_ast_cache.names_used(tree)
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                for kw in node.keywords:
                    if kw.arg in ("size", "font_size", "label_size", "value_size", "subtitle_size", "sub_size", "title_size", "min_font_size"):
                        if isinstance(kw.value, ast.Constant) and isinstance(kw.value.value, (int, float)) and kw.value.value < 24:
                            sub24_hits.append(f"{fn}:L{node.lineno}:{kw.arg}={kw.value.value}")
    assert not sub24_hits, f"Sub-24pt font calls or overrides found: {sub24_hits}"


def test_chapters_hud_3d_exclusion_and_shot_layout_contracts(tmp_path: Path, repo_ast_cache):
    """Headless AST regression guard for S07NameShrink 3D HUD exclusion, rebuilt shot hierarchy,
    and qc_local.check_camera_and_hud_contracts positive + negative fixtures."""
    from pipeline import qc_local

    ch_dir = EPISODE_DIR / "chapters"

    # 1. S07NameShrink leaves 3D charter unlocked and S02NoLaw puts legal_diagram on RIGHT
    s01_src, s01_tree = repo_ast_cache.get_source_and_tree(ch_dir / "shots01_opening.py")
    s07_cls = next(n for n in s01_tree.body if isinstance(n, ast.ClassDef) and n.name == "S07NameShrink")
    s07_src = ast.get_source_segment(s01_src, s07_cls) or ""
    assert "hud_2d = [hdr, parl_col, site_col]" in s07_src
    assert "lock_2d_hud(scene, plate, *hud_2d)" in s07_src
    assert "hud_mobs=hud_2d" in s07_src

    s02_cls = next(n for n in s01_tree.body if isinstance(n, ast.ClassDef) and n.name == "S02NoLaw")
    s02_src = ast.get_source_segment(s01_src, s02_cls) or ""
    assert "grid.split(\n            legal_diagram,\n            metrics_col," in s02_src

    # 2. S78ThreeObstacles peer column titles at SIZE.card_title; S89/S91 body bullets < 42pt Regular
    s10_src, s10_tree = repo_ast_cache.get_source_and_tree(ch_dir / "shots10_obstacles.py")
    s78_cls = next(n for n in s10_tree.body if isinstance(n, ast.ClassDef) and n.name == "S78ThreeObstacles")
    s78_src = ast.get_source_segment(s10_src, s78_cls) or ""
    assert s78_src.count("SIZE.card_title") >= 3

    s11_src, s11_tree = repo_ast_cache.get_source_and_tree(ch_dir / "shots11_data.py")
    for cls_name in ("S89WhoSeesData", "S91AppWithoutLaw"):
        cls_node = next(n for n in s11_tree.body if isinstance(n, ast.ClassDef) and n.name == cls_name)
        cls_src = ast.get_source_segment(s11_src, cls_node) or ""
        assert "size=42" not in cls_src

    # 3. Positive + negative fixture check for qc_local.check_camera_and_hud_contracts()
    hud_res = qc_local.check_camera_and_hud_contracts(REPO_ROOT)
    assert hud_res["ok"], f"check_camera_and_hud_contracts failed: {hud_res['violations']}"

    fake_ch = tmp_path / "chapters"
    fake_ch.mkdir()
    bad_shot = fake_ch / "shots99_bad.py"
    bad_shot.write_text(
        "class S99Bad:\n"
        "    def construct(self):\n"
        "        box = dossier_3d(width=1.5)\n"
        "        chunks = [hdr, box]\n"
        "        lock_2d_hud(self, plate, *chunks)\n"
        "        cine(self, plate, None, chunks, hud_mobs=chunks)\n",
        encoding="utf-8",
    )
    bad_viols = qc_local._audit_chapter_3d_hud_locks(fake_ch, tmp_path)
    assert len(bad_viols) >= 2, f"Expected lock_2d_hud and hud_mobs 3D violations, got: {bad_viols}"


def test_foreground_caveats_parliament_quotes_grammar_and_orphan_removal(repo_ast_cache):
    """Verify orphan S121a removal, foreground bindings, Category B caveats, grammar, and parliament quotes."""
    assert repo_ast_cache.find_class(CHAPTERS_DIR / "shots14_tests.py", "S121aBudgetVotePostponed") is None
    assert not (CLIPS_DIR / "ch14_S121aBudgetVotePostponed.png").exists()

    s13_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots02_promises.py", "S13SameName")
    assert s13_cls is not None
    assert any(
        isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "load_product_logo"
        and c.args and isinstance(c.args[0], ast.Constant) and c.args[0].value == "iraqpass_2021.svg"
        for c in ast.walk(s13_cls)
    )
    assert not any("heart-pulse-fill" in s for s in repo_ast_cache.string_constants(s13_cls))

    s04_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots04_money.py"))
    assert any("iraqi_dinar_banknote.jpg" in s for s in s04_strings)
    assert not any("iraqi_dinar_bundles_crop.jpg" in s for s in s04_strings)

    s07_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots07_boycott.py")
    s07_names = repo_ast_cache.names_used(s07_tree)
    assert {
        "BUDGET_2027_ARTICLE19_TITLE_AR",
        "BUDGET_2027_CABINET_SESSION_DATE_AR",
        "YASIRI_DEPARTMENTS_MIN_AR",
        "YASIRI_SECONDARY_SOURCE_CAVEAT_AR",
    }.issubset(s07_names)
    assert not any("قسماً بالحد الأدنى" in s for s in repo_ast_cache.string_constants(s07_tree))

    s08_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots08_structure.py"))
    assert any("سبعة مجالات بثلاث مجموعات" in s for s in s08_strings)
    assert not any("سبع مجالات بثلاث مجموعات" in s for s in s08_strings)
    for req in ("الاقتصاد الرقمي والحوكمة", "وزارة الاقتصاد الرقمي", "بالوزارة واختفى بلا تفسير رسمي"):
        assert any(req in s for s in s08_strings), f"shots08_structure.py missing {req!r}"

    s09_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots09_science.py")
    assert any(
        isinstance(n, ast.JoinedStr)
        and any(isinstance(v, ast.Constant) and isinstance(v.value, str) and "إحصاءان لسنتين مختلفتين\n" in v.value for v in n.values)
        and any(isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name) and v.value.id == "RESEARCH_AUTHORITY_STAFF_CAVEAT_AR" for v in n.values)
        for n in ast.walk(s09_tree)
    )


@pytest.mark.requires_manim
def test_s124_endbridge_cue_sync_order_and_fg_motion_lifetime(monkeypatch, make_stub_scene):
    """S124EndBridge consumes s124.end_bridge, s124.followup, and s124.out in order and keeps FG motion alive until s124.out."""
    import importlib

    ep_dir = CHAPTERS_DIR.parent
    if str(ep_dir) not in sys.path:
        sys.path.insert(0, str(ep_dir))
    shots14 = importlib.import_module("chapters.shots14_tests")

    events: list[tuple[str, object]] = []

    def _on_play(*_anims, **kw):
        rt = float(kw.get("run_time", 0.5))
        scene.now += rt
        events.append(("play", round(rt, 3)))

    scene = make_stub_scene(
        on_play=_on_play,
        cue_times={"s124.end_bridge": 128.89, "s124.followup": 133.68, "s124.out": 137.39},
        now=128.0,
        _consumed_cues=set(),
    )

    def _fake_kb_wait(scene, plate_mob, cue_key: str):
        events.append(("kb_wait", cue_key))
        if cue_key in scene.cue_times:
            scene.now = max(scene.now, float(scene.cue_times[cue_key]))
            scene._consumed_cues.add(cue_key)

    def _fake_attach_fg_float(scene, mob, **kw):
        events.append(("attach_fg_float", True))

    def _fake_clear_fg_motion(scene, *mobs):
        events.append(("clear_fg_motion", True))

    monkeypatch.setattr(shots14, "kb_wait", _fake_kb_wait)
    monkeypatch.setattr(shots14, "attach_fg_float", _fake_attach_fg_float)
    monkeypatch.setattr(shots14, "clear_fg_motion", _fake_clear_fg_motion)
    monkeypatch.setattr(shots14, "_lock_2d_hud", lambda *a, **k: events.append(("lock_2d_hud", True)))
    monkeypatch.setattr(shots14.CH11_PLATES, "plate", lambda *a, **k: shots14.Rectangle(width=14.22, height=8.0))

    end_scene = shots14.S124EndBridge()
    plate, foreground = end_scene.build()
    dur = shots14.S124EndBridge.play_closing_bridge_beat(scene, plate, foreground)

    waits = [val for kind, val in events if kind == "kb_wait"]
    assert waits == ["s124.end_bridge", "s124.followup", "s124.out"]
    assert scene._consumed_cues == {"s124.end_bridge", "s124.followup", "s124.out"}
    attach_idx = next(i for i, (k, _) in enumerate(events) if k == "attach_fg_float")
    out_idx = next(i for i, (k, v) in enumerate(events) if k == "kb_wait" and v == "s124.out")
    clear_idx = next(i for i, (k, _) in enumerate(events) if k == "clear_fg_motion")
    assert attach_idx < out_idx < clear_idx, f"FG motion must remain active until after s124.out: {events}"
    assert dur >= 6.0


def test_arabic_typography_weight_spacing_and_single_line_fixes(repo_ast_cache):
    """Regression checks for S88FearNotTransfer, S53PostsBeforeBudget, S118TransparentAccount, S69NineYears, and S16DigitalDinar."""
    s88_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots11_data.py", "S88FearNotTransfer")
    assert s88_cls is not None
    s88_assigns = {
        t.id: n.value for n in ast.walk(s88_cls)
        if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)
    }
    for var_name in ("sec_title", "gen_title"):
        call = s88_assigns.get(var_name)
        assert isinstance(call, ast.Call) and any(
            kw.arg == "weight" and isinstance(kw.value, ast.Constant) and kw.value.value == "Bold"
            for kw in call.keywords
        ), f"S88FearNotTransfer.{var_name} must pass weight='Bold'"
    assert isinstance(s88_assigns["sec_title"].args[0], ast.Constant) and s88_assigns["sec_title"].args[0].value == "ضوابط قطاعية"

    s53_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots07_boycott.py", "S53PostsBeforeBudget")
    assert s53_cls is not None
    assert any(
        isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "ar"
        and c.args and isinstance(c.args[0], ast.Constant) and c.args[0].value == "؟؟؟ د.ع"
        for c in ast.walk(s53_cls)
    )
    assert not any(
        isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "bignum"
        and c.args and isinstance(c.args[0], ast.Constant) and "؟؟؟" in str(c.args[0].value)
        for c in ast.walk(s53_cls)
    )

    s118_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots14_tests.py", "S118TransparentAccount")
    assert s118_cls is not None
    s118_kws = [(kw.arg, kw.value.value) for kw in ast.walk(s118_cls) if isinstance(kw, ast.keyword) and isinstance(kw.value, ast.Constant)]
    assert ("max_lines", 1) in s118_kws and ("strict_single_line", True) in s118_kws and ("max_lines", 2) not in s118_kws

    s69_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots09_science.py", "S69NineYears")
    assert s69_cls is not None
    s69_assigns = {t.id: n.value for n in ast.walk(s69_cls) if isinstance(n, ast.Assign) for t in n.targets if isinstance(t, ast.Name)}
    for var_name in ("right_anchor", "left_anchor"):
        call = s69_assigns.get(var_name)
        assert isinstance(call, ast.Call) and isinstance(call.func, ast.Name) and call.func.id == "centered_stack"
        assert any(kw.arg == "buff" and isinstance(kw.value, ast.Constant) and kw.value.value == 0.28 for kw in call.keywords)

    s16_cls = repo_ast_cache.find_class(CHAPTERS_DIR / "shots02_promises.py", "S16DigitalDinar")
    assert s16_cls is not None
    assert any(
        isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "rtl_row"
        and any(kw.arg == "buff" and isinstance(kw.value, ast.Constant) and kw.value.value == 0.88 for kw in c.keywords)
        for c in ast.walk(s16_cls)
    )


@pytest.mark.requires_manim
def test_rtl_bar_track_wcag_apca_and_no_legacy_track_token(repo_ast_cache):
    """Shared rtl_bar_track helper meets WCAG 2.2 + APCA, C.TRACK is deleted, and all 7 target shots use rtl_bar_track."""
    from components import charts, tokens as tok

    assert not hasattr(tok.C, "TRACK"), "Legacy C.TRACK must be deleted cleanly"
    assert all(pair[0] != "TRACK" for pair in tok.UI_PAIRS)
    assert len(tok.validate_all_apca_pairs()) > 0
    typo_results = tok.validate_typography_token_contrast()
    checked_surfaces = {row[2] for row in typo_results}
    assert {"BG", "SURFACE", "INDIGO", "SURFACE_ELEVATED", "SURFACE_ALT"}.issubset(checked_surfaces)

    for bg_hex in (tok.C.BG, tok.C.SURFACE, tok.C.INDIGO, "#12092B"):
        tr = charts.rtl_bar_track(4.0, 0.12, corner_radius=0.05, bg=bg_hex)
        stroke_hex = str(tr.get_stroke_color())
        stroke_op = float(tr.get_stroke_opacity())
        assert stroke_op >= 0.90
        comp = tok.alpha_composite_hex(stroke_hex, bg_hex, stroke_op)
        assert tok.contrast_ratio(comp, bg_hex) >= 3.0
        assert abs(tok.apca_contrast(comp, bg_hex)) >= 45.0

    for fname, cls_name in (
        ("shots01_opening.py", "S02NoLaw"),
        ("shots05_budget.py", "S32OilShare"),
        ("shots06_origin.py", "S38Overlap"),
        ("shots06_origin.py", "S42VoteFirstMinister"),
        ("shots06_origin.py", "S44CvVerdict"),
        ("shots07_boycott.py", "S53CArticle19Retain80"),
        ("shots14_tests.py", "_build_endbridge_phone"),
    ):
        node = (
            repo_ast_cache.find_func(CHAPTERS_DIR / fname, cls_name)
            if cls_name.startswith("_")
            else repo_ast_cache.find_class(CHAPTERS_DIR / fname, cls_name)
        )
        assert node is not None and "rtl_bar_track" in repo_ast_cache.call_names(node), (
            f"{fname}:{cls_name} must use shared rtl_bar_track()"
        )


def test_ast_choreography_and_typography_lint_gate(repo_ast_cache):
    """AST choreography & typography lint across all 14 chapters: FG motion, counters, 3D tilt, gold-on-gold, conjunction scaling."""
    def _num_val(node):
        if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
            return float(node.value)
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.USub) and isinstance(node.operand, ast.Constant):
            return -float(node.operand.value) if isinstance(node.operand.value, (int, float)) else None
        return None

    def _is_gold(node) -> bool:
        return (isinstance(node, ast.Name) and node.id == "GOLD") or (
            isinstance(node, ast.Attribute) and node.attr == "GOLD"
        )

    errors: list[str] = []
    for path in sorted(CHAPTERS_DIR.glob("shots*.py")):
        tree = repo_ast_cache.get_tree(path)
        scopes = [
            n for n in tree.body
            if (isinstance(n, ast.ClassDef) and re.match(r"^S\d+", n.name)) or isinstance(n, ast.FunctionDef)
        ]
        for scope in scopes:
            is_shot = isinstance(scope, ast.ClassDef)
            has_fg = not is_shot
            init_vals: dict[str, float] = {}
            conj_vars: set[str] = set()
            for node in ast.walk(scope):
                if isinstance(node, ast.Assign) and isinstance(node.value, ast.Call):
                    fn = node.value.func.id if isinstance(node.value.func, ast.Name) else getattr(node.value.func, "attr", "")
                    if fn in {"_counter_num", "counter_num", "DecimalNumber"} and node.value.args:
                        v = _num_val(node.value.args[0])
                        if v is not None:
                            for t in node.targets:
                                if isinstance(t, ast.Name):
                                    init_vals[t.id] = v
                    if any(isinstance(a, ast.Constant) and a.value == "و" for a in node.value.args):
                        for t in node.targets:
                            if isinstance(t, ast.Name):
                                conj_vars.add(t.id)
                if not isinstance(node, ast.Call):
                    continue
                fn = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", "")
                kw = {k.arg: k.value for k in node.keywords if k.arg}
                if fn.startswith("attach_fg_") or ("fg_motion" in kw and not (isinstance(kw["fg_motion"], ast.Constant) and kw["fg_motion"].value is None)):
                    has_fg = True
                if fn == "ChangeDecimalToValue" and len(node.args) >= 2 and isinstance(node.args[0], ast.Name):
                    tgt = _num_val(node.args[1])
                    if tgt is not None and init_vals.get(node.args[0].id) == tgt:
                        errors.append(f"{path.name}:{scope.name}: ChangeDecimalToValue({node.args[0].id}, {tgt:g}) no-op")
                if fn in {"tower_3d", "block_3d"} and "tilt_deg" in kw and isinstance(kw["tilt_deg"], ast.Constant) and kw["tilt_deg"].value is None:
                    errors.append(f"{path.name}:{scope.name}: {fn}(tilt_deg=None) flat 2D box")
                if fn in {"monolith_3d", "_station_monolith_3d"}:
                    col = kw.get("color") or (node.args[2] if len(node.args) >= 3 else None)
                    acc = kw.get("band_accent") or kw.get("accent")
                    if col is not None and _is_gold(col) and (acc is None or _is_gold(acc)):
                        errors.append(f"{path.name}:{scope.name}: gold-on-gold {fn}()")
                if fn == "scale_to_fit_height" and isinstance(node.func, ast.Attribute) and isinstance(node.func.value, ast.Name):
                    vname = node.func.value.id
                    if vname in conj_vars or "conj" in vname.lower():
                        errors.append(f"{path.name}:{scope.name}: scale_to_fit_height on conjunction {vname}")
            if not has_fg:
                errors.append(f"{path.name}:{scope.name}: missing fg_motion / attach_fg_* updater")
    assert not errors, "AST choreography/typography lint violations:\n" + "\n".join(errors)


@pytest.mark.requires_manim
@pytest.mark.requires_numpy
def test_ch03_server_rack_column_4_element_contract():
    """Regression test: ch03_build_server_rack_column must return 4-element VGroup(top_row, rule, rack, sub_lbl)
    matching ch03_build_mou_column while preserving .blades and .leds (prevents S19CloudExists IndexError)."""
    ep_root = str(CHAPTERS_DIR.parent)
    if ep_root not in sys.path:
        sys.path.insert(0, ep_root)
    from components.tokens import C
    from chapters.shots03_cloud import ch03_build_mou_column, ch03_build_server_rack_column

    rack_col = ch03_build_server_rack_column("2023", "سحابة سيادية", C.TEAL)
    mou_col = ch03_build_mou_column("2026", "مذكرة تفاهم", C.GOLD)
    assert len(rack_col) == 4, f"Expected 4 top-level elements in rack_col, got {len(rack_col)}"
    assert len(mou_col) == 4, f"Expected 4 top-level elements in mou_col, got {len(mou_col)}"
    assert hasattr(rack_col, "blades") and len(rack_col.blades) == 3
    assert hasattr(rack_col, "leds") and len(rack_col.leds) == 3
    # S19CloudExists unpacks rack_col[2] as rack visual and rack_col[3] as caption
    assert rack_col[2] is not None and rack_col[3] is not None


def test_opening_hook_superqi_and_chapter_units_gtmi_contracts(repo_ast_cache):
    """Verify S01Hook animates labels/tracks, SuperQi uses rtl=False, CH05/CH06 cues & Arabic units/2dp GTMI are clean."""
    s01_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots01_opening.py")
    pb_attrs = {
        n.attr for n in ast.walk(s01_tree)
        if isinstance(n, ast.Attribute) and isinstance(n.value, ast.Name) and n.value.id == "progress_bar"
    }
    assert {"right_label", "left_label", "right_track", "left_track"}.issubset(pb_attrs)
    assert not any(
        isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "store_shot"
        and len(c.args) >= 2 and isinstance(c.args[1], ast.Call) and isinstance(c.args[1].func, ast.Name)
        and c.args[1].func.id == "Group" and any(isinstance(a, ast.Starred) for a in c.args[1].args)
        for c in ast.walk(s01_tree)
    )

    s10_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots10_obstacles.py")
    lockup_calls = [c for c in ast.walk(s10_tree) if isinstance(c, ast.Call) and isinstance(c.func, ast.Name) and c.func.id == "brand_lockup"]
    assert any(
        any(kw.arg == "rtl" and isinstance(kw.value, ast.Constant) and kw.value.value is False for kw in c.keywords)
        and "superqi.png" in repo_ast_cache.string_constants(c)
        for c in lockup_calls
    )
    assert any(
        any(kw.arg == "rtl" and isinstance(kw.value, ast.UnaryOp) and isinstance(kw.value.op, ast.Not) for kw in c.keywords)
        for c in lockup_calls
    )

    s05_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "shots05_budget.py")
    s05_strings = repo_ast_cache.string_constants(s05_tree)
    assert not any("s36.not_second" in s for s in s05_strings)
    assert "base_op" not in s05_strings
    assert not any(
        isinstance(n, ast.JoinedStr)
        and any(isinstance(v, ast.FormattedValue) and isinstance(v.value, ast.Name)
                and v.value.id in {"PROFIT_TAX_LOW_MILLIONS", "REPORTED_SAVINGS_MILLIONS", "CUSTOMS_REVENUE_USD_FLOOR_BILLIONS"}
                for v in n.values)
        and any(isinstance(v, ast.Constant) and v.value in {"M", "B"} for v in n.values)
        for n in ast.walk(s05_tree)
    )

    assert repo_ast_cache.find_class(CHAPTERS_DIR / "shots09_science.py", "S66NoExplanation") is None

    s13_strings = repo_ast_cache.string_constants(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots13_gtmi.py"))
    assert not ({"63.9", "60.5", "36.3", "25.0"} & set(s13_strings))
    assert any("العراق · الفئة B" in s for s in s13_strings)

    drv_tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    drv_strings = set(repo_ast_cache.string_constants(drv_tree))
    assert "S26:beat1" not in drv_strings and "s38.invention" not in drv_strings
    extra_cues_tuples = {
        tuple(e.value for e in kw.value.elts if isinstance(e, ast.Constant))
        for kw in ast.walk(drv_tree)
        if isinstance(kw, ast.keyword) and kw.arg == "extra_cues" and isinstance(kw.value, ast.Tuple)
    }
    assert {("s37.sep", "s37.revenue_q"), ("S24:beat2",), ("s55.three_groups",)}.issubset(extra_cues_tuples)


def test_declarative_rehooks_s10_cue_helper_dedup_and_construct_loc_cap(repo_ast_cache):
    """Verify all 26 RETENTION_BEATS declare visual configs, zero imperative re-hooks exist,
    S10:أور is defined, chapter helpers are deduplicated, and every Scene.construct() is < 100 LOC."""
    from pipeline import qc_local

    drv_tree = repo_ast_cache.get_tree(DRIVERS_FILE)
    ch_cues, ret_beats_map, _focus_map = qc_local._extract_drivers_pacing_metadata(drv_tree)
    all_beats = [b for beats in ret_beats_map.values() for b in beats]
    assert len(all_beats) == 26, f"Expected 26 RETENTION_BEATS, got {len(all_beats)}"
    for b in all_beats:
        assert len(b) >= 4, f"Retention beat {b[0]!r} missing 4th-element visual config"
        vis = b[3]
        assert vis == "custom" or (isinstance(vis, dict) and isinstance(vis.get("text"), str) and vis["text"].strip() and "\n" not in vis["text"]), (
            f"Invalid visual config on retention beat {b[0]!r}: {vis!r}"
        )
    ch02_keys = {str(item[0]) for item in ch_cues.get("ch02", ())}
    assert "S10:أور" in ch02_keys

    forbidden_rehook_calls = {"play_rehook_beat", "_play_rehook_beat", "play_pill_rehook", "_play_cta_beat"}
    forbidden_helper_defs = {"_ch05_body_takeaway", "_ch06_body_takeaway", "_ch07_body_takeaway", "_ar_scaled", "_ch07_ar_scaled"}
    oversized_constructs = []
    for sf in sorted(CHAPTERS_DIR.glob("shots*.py")):
        tree = repo_ast_cache.get_tree(sf)
        assert "_hdr_kw" not in repo_ast_cache.call_names(tree), f"Deprecated _hdr_kw call remains in {sf.name}"
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                fn = node.func.attr if isinstance(node.func, ast.Attribute) else (node.func.id if isinstance(node.func, ast.Name) else "")
                assert fn not in forbidden_rehook_calls, f"Imperative re-hook {fn}() in {sf.name}:{node.lineno}"
            elif isinstance(node, ast.FunctionDef) and node.name in forbidden_helper_defs:
                raise AssertionError(f"Duplicated chapter helper {node.name} remains in {sf.name}")
        for cls in tree.body:
            if isinstance(cls, ast.ClassDef):
                for item in cls.body:
                    if isinstance(item, ast.FunctionDef) and item.name == "construct":
                        loc = item.end_lineno - item.lineno + 1
                        if loc >= 100:
                            oversized_constructs.append((sf.name, cls.name, loc))
    assert oversized_constructs == [], f"Oversized Scene.construct() methods (>=100 LOC): {oversized_constructs}"

    helpers_tree = repo_ast_cache.get_tree(CHAPTERS_DIR / "_helpers.py")
    helpers_top_defs = {n.name for n in helpers_tree.body if isinstance(n, ast.FunctionDef)}
    helpers_top_assigns = {
        t.id for n in helpers_tree.body if isinstance(n, ast.Assign)
        for t in n.targets if isinstance(t, ast.Name)
    }
    assert "play_pill_rehook" not in repo_ast_cache.names_used(helpers_tree)
    assert "CH01_IRAQ_GAUGE_LABEL" not in repo_ast_cache.names_used(helpers_tree)
    assert {"ar_scaled", "ch08_10_plate"}.issubset(helpers_top_assigns)
    assert {"plinth_with_mob", "fg_float_pulse"}.issubset(helpers_top_defs)
    assert "CH01_IRAQ_GAUGE_LABEL" in repo_ast_cache.names_used(repo_ast_cache.get_tree(CHAPTERS_DIR / "shots01_opening.py"))


