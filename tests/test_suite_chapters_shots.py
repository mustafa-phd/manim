"""Consolidated Domain Suite: Chapters 01-14, Canonical HD Clips & Reusable Components."""
from __future__ import annotations

import ast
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
                assert "ThreeDScene" in bases, f"{shot_path.name}:{node.name} must inherit ThreeDScene"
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
        assert prism_count > 0, f"Expected Prism() calls in {rel_path}"

    pytest.importorskip("manim")
    from components.charts import progress_bar_rtl, rtl_timeline_3d, timeline_nodes_rtl
    from components.three_d import bar_chart_3d, building_tower_3d, plaque_3d

    def _assert_level(mob, label: str):
        pts = mob.get_all_points()
        assert len(pts) > 0, f"{label} has no geometry points"
        x_min, x_max = pts[:, 0].min(), pts[:, 0].max()
        left_y = pts[pts[:, 0] <= x_min + 1e-3][:, 1].min()
        right_y = pts[pts[:, 0] >= x_max - 1e-3][:, 1].min()
        assert abs(left_y - right_y) < 1e-2, f"{label} base tilted: left_y={left_y:.4f} vs right_y={right_y:.4f}"

    bc = bar_chart_3d([40, 75], labels=["أ", "ب"], tilt_deg=18)
    _assert_level(bc.base, "bar_chart_3d.base")
    pl = plaque_3d("عنوان", subtitle="تفصيل", tilt_deg=18)
    _assert_level(pl.slab, "plaque_3d.slab")
    tw = building_tower_3d(label="برج", floors=3, tilt_deg=18)
    _assert_level(tw.podium, "building_tower_3d.podium")
    tl = rtl_timeline_3d([("2024", "البداية"), ("2026", "التطبيق")], tilt_deg=18)
    _assert_level(tl.rail, "rtl_timeline_3d.rail")
    pb = progress_bar_rtl("جاهزية", 0.65, value_text="65%", tilt_deg=18)
    _assert_level(pb.track, "progress_bar_rtl.track")
    tl_h = timeline_nodes_rtl([("2024", "البداية"), ("2026", "التطبيق")], orientation="horizontal", tilt_deg=18)
    _assert_level(tl_h.rail, "timeline_nodes_rtl.rail")


def test_all_140_canonical_hd_clips_present_and_1280x720():
    assert CLIPS_DIR.is_dir()
    assert not (EPISODE_DIR / "Clips").exists()
    pngs = sorted(CLIPS_DIR.glob("*.png"))
    assert len(pngs) == 140, f"Expected 140 HD clips PNGs, found {len(pngs)}"

    pil_img = pytest.importorskip("PIL.Image")
    for p in (pngs[0], pngs[len(pngs) // 2], pngs[-1]):
        with pil_img.open(p) as im:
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


def test_components_plates_grading_when_numpy_available():
    pytest.importorskip("numpy")
    pil_img = pytest.importorskip("PIL.Image")
    from components import plates

    img = pil_img.new("RGB", (320, 180), (180, 120, 60))
    graded = plates.grade_image(img)
    assert graded.size == (320, 180)


def test_rtl_arabic_multiline_alignment_and_list_helpers():
    pytest.importorskip("manim")
    from components.arabic import ar, ar_bullets, ar_lines, ar_numbered_list, ar_paragraph
    from components.badges import fit_arabic_text, icon_label_block, secondary_lines
    from components.layout import MOBILE_CAPTION_FLOOR_Y, SAFE_X, SAFE_Y, place_rtl, rtl_stack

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

    # 2. ar_lines, ar_paragraph, fit_arabic_text, secondary_lines all right-align by default
    for mob in (
        ar_lines(["عنوان طويل جداً للتجربة", "قصير"], size=40),
        ar_paragraph("هذا نص عربي متعدد الأسطر يوضح التزام المحاذاة من اليمين إلى اليسار", max_width=5.2, size=38),
        fit_arabic_text("هذا نص عربي متعدد الأسطر يوضح التزام المحاذاة من اليمين", max_width=4.6, size=38),
        secondary_lines(["سطر أول طويل نسبياً", "قصير"], max_width=5.0, size=40),
    ):
        assert len(mob.submobjects) >= 2
        rights = [m.get_right()[0] for m in mob.submobjects]
        assert max(rights) - min(rights) < 1e-2, f"Expected right-aligned stack, got rights={rights}"

    # 3. Bullet list, numbered list, and icon_label_block put markers/icons on the RIGHT
    bullets = ar_bullets(["التحول الرقمي الحكومي", "توحيد الخدمات الإلكترونية"], size=38, max_width=8.0)
    for row in bullets.rows:
        assert row.marker.get_left()[0] >= row.text_mob.get_right()[0] - 1e-2
    marker_rights = [row.marker.get_right()[0] for row in bullets.rows]
    assert max(marker_rights) - min(marker_rights) < 1e-2

    numbered = ar_numbered_list(["الخطوة الأولى", "الخطوة الثانية الأطول"], size=38, max_width=8.0)
    for row in numbered.rows:
        assert row.badge.get_left()[0] >= row.text_mob.get_right()[0] - 1e-2

    ib = icon_label_block("الأمن السيبراني", subtitle="حماية البيانات الحكومية", icon_name="shield-fill")
    assert ib.icon_mob.get_left()[0] >= ib.text_mob.get_right()[0] - 1e-2

    # 4. rtl_stack defaults to aligned_edge=RIGHT and place_rtl respects SMPTE + caption floor
    stack = rtl_stack(ar("سطر طويل جداً في الأعلى", size=40), ar("قصير", size=40))
    assert abs(stack.submobjects[0].get_right()[0] - stack.submobjects[1].get_right()[0]) < 1e-2
    place_rtl(stack, top_y=2.8)
    assert stack.get_right()[0] <= SAFE_X + 1e-3
    assert stack.get_left()[0] >= -SAFE_X - 1e-3
    assert stack.get_top()[1] <= SAFE_Y + 1e-3
    assert stack.get_bottom()[1] >= MOBILE_CAPTION_FLOOR_Y - 1e-3


def test_rich_rtl_infographic_helpers_and_chapter_exports():
    pytest.importorskip("manim")
    from chapters import _helpers
    from components import shot_helpers
    from components.layout import effective_font_size
    from components.three_d import institutional_plaque_3d
    from manim import Cylinder, Prism, Sphere, Surface

    # Legacy unused 2D gauge must be deleted from components.shot_helpers
    assert not hasattr(shot_helpers, "gauge")
    assert "gauge" not in shot_helpers.__all__

    # Verify typography scale tiers & exports on chapters._helpers
    assert _helpers.SIZE.hero_kpi > _helpers.SIZE.headline > _helpers.SIZE.subhead >= _helpers.SIZE.body >= 38
    assert _helpers.MOBILE_CAPTION_FLOOR_Y == -2.55

    # Glass card, comparison columns, KPI badge, progress bar, timeline nodes
    gc = _helpers.glass_card(
        "الخدمات الرقمية",
        bullets=["إصدار البطاقة الموحدة", "الدفع الإلكتروني"],
        icon_name="shield-fill",
    )
    assert effective_font_size(gc) >= MIN_FONT_SIZE - 0.1

    cols = _helpers.comparison_columns(
        "الواقع الحالي",
        "الهدف المنشود",
        right_items=["معاملات ورقية", "انتظار طويل"],
        left_items=["بوابة موحدة", "خدمة فورية"],
    )
    assert cols.right_col.get_center()[0] > cols.left_col.get_center()[0]

    badge = _helpers.kpi_badge("85%", "نسبة الإنجاز الرقمي", icon_name="check-circle-fill")
    assert badge.accent_bar.get_center()[0] > badge.content.get_center()[0]

    pbar = _helpers.progress_bar_rtl("جاهزية البنية التحتية", 0.72, value_text="72%")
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

    plaque = institutional_plaque_3d("عنوان المؤسسة", subtitle="وصف مختصر من اليمين")
    assert effective_font_size(plaque) >= MIN_FONT_SIZE - 0.1

    # Asymmetric comparison_columns must keep matched heights AND top-aligned content
    asym = _helpers.comparison_columns(
        "النظام الورقي",
        "النظام الرقمي",
        right_items=["طابور طويل"],
        left_items=["خدمة فورية", "دفع إلكتروني", "متابعة مباشرة"],
    )
    assert abs(asym.right_col.height - asym.left_col.height) < 0.06
    assert abs(asym.right_col.content.get_top()[1] - asym.left_col.content.get_top()[1]) < 0.06

    # Studio charts, gauges, KPI row, and icon_label_list
    bchart = _helpers.bar_chart_rtl(
        [("بغداد", 82), ("البصرة", 64), ("نينوى", 48)],
        is_percent=True,
    )
    assert getattr(bchart, "_is_3d", False) and len(bchart.rows) == 3
    assert all(isinstance(r.track, Prism) and isinstance(r.fill, Prism) for r in bchart.rows)
    assert bchart.rows[0].fill.width > bchart.rows[2].fill.width

    gauge = _helpers.gauge_rtl(76, "نسبة التغطية الرقمية")
    assert getattr(gauge, "_is_3d", False) and isinstance(gauge.arc, Surface) and isinstance(gauge.core, Cylinder)
    assert effective_font_size(gauge) >= MIN_FONT_SIZE - 0.1
    assert gauge.label_mob.get_top()[1] < gauge.ring.get_bottom()[1]
    gauge_non_pct = _helpers.gauge_rtl(50, "نسبة غير معلنة", value_text="؟", is_percent=False)
    assert isinstance(gauge_non_pct.arc, Surface) and gauge_non_pct.value_mob is not None

    kpis = _helpers.kpi_row_rtl([("85%", "الإنجاز"), ("14", "وزارة"), ("24/7", "توفر")])
    assert kpis.badges[0].get_center()[0] > kpis.badges[-1].get_center()[0]
    assert kpis.width <= 11.4

    ic_list = _helpers.icon_label_list([
        ("shield-fill", "أمن المعلومات", "تشفير كامل للبيانات"),
        ("cloud-check-fill", "السحابة الوطنية"),
    ])
    ic_rights = [r.icon_mob.get_right()[0] for r in ic_list.rows]
    assert max(ic_rights) - min(ic_rights) < 1e-2

    # RTLGrid: header logo clearance, body_bounds, columns, grid_2x2, split
    grid = _helpers.rtl_grid()
    full_hdr = grid.header_zone("التحول الرقمي في العراق", kicker="الفصل الأول", subtitle="نظرة شاملة")
    assert full_hdr.get_right()[0] <= _helpers.SAFE_X + 1e-2
    assert full_hdr.get_left()[0] >= grid.LOGO_CLEAR_LEFT_X - 0.05

    hdr = grid.header_zone("ركائز التحول الرقمي", title_size=50)
    g2 = grid.grid_2x2(
        [
            _helpers.glass_card("أولاً", body="الخدمة الأولى", width=4.8, min_height=1.7, title_size=40),
            _helpers.glass_card("ثانياً", body="الخدمة الثانية", width=4.8, min_height=1.7, title_size=40),
            _helpers.glass_card("ثالثاً", body="الخدمة الثالثة", width=4.8, min_height=1.7, title_size=40),
            _helpers.glass_card("رابعاً", body="الخدمة الرابعة", width=4.8, min_height=1.7, title_size=40),
        ],
        header_mob=hdr,
    )
    assert g2.get_top()[1] < hdr.get_bottom()[1]
    assert g2.get_bottom()[1] >= _helpers.MOBILE_CAPTION_FLOOR_Y - 1e-2
    assert g2.get_right()[0] <= _helpers.SAFE_X + 1e-2
    assert g2.get_left()[0] >= -_helpers.SAFE_X - 1e-2

    # Zero broken exports in components.__all__
    import components

    for sym in components.__all__:
        assert getattr(components, sym) is not None


