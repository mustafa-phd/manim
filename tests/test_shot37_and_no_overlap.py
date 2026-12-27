"""Regression tests for Shot 37 (S37Timeline) layout & strict zero-overlap
structural layout lint in SyncedChapterScene.lint_frame.

Run locally via: pytest -v tests/test_shot37_and_no_overlap.py
"""
import ast
import sys
from pathlib import Path

import pytest
from manim import (
    DOWN,
    Group,
    MarkupText,
    Paragraph,
    Prism,
    RoundedRectangle,
    VGroup,
)

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import common
from chapters import shots06_origin
from components.sync import (
    CANONICAL_FONT,
    MIN_FONT_SIZE_LANDSCAPE,
    MIN_TEXT_CLEARANCE,
    SMPTE_SAFE_BOUNDS,
    LayoutLintError,
    SyncedChapterScene,
    _bbox,
    _bbox_gap_and_overlap,
    _walk_mobjects,
    effective_font_size_for_mobject,
)
from components.three_d import institutional_plaque_3d
from pipeline.theme import C


def _base_synced_scene():
    sc = SyncedChapterScene()
    sc.camera.background_color = C.BG
    logo = common.header()
    sc._logo_mob = logo
    sc.add(logo)
    return sc


def _construct_s37_in_synced_scene():
    class _S37Harness(SyncedChapterScene):
        animate_mode = False

        def construct(self):
            shots06_origin.S37Timeline.construct(self)

    sc = _S37Harness()
    sc.construct()
    return sc


# ---------------------------------------------------------------------------
# 1. Shot 37 (S37Timeline): zero overlap, zero sticking, SMPTE safe, >=38pt, 3D
# ---------------------------------------------------------------------------

def test_s37_timeline_passes_strict_layout_lint_with_zero_violations():
    sc = _construct_s37_in_synced_scene()

    # Default strict structural lint passes
    assert sc.lint_frame() == []
    # Full strict lint (bounds, >=38pt, Noto Kufi Arabic, WCAG, logo, overlap, collisions) passes
    assert sc.lint_frame(strict=True) == []


def test_s37_timeline_bounding_boxes_zero_overlap_smpte_safe_and_logo_clear():
    sc = _construct_s37_in_synced_scene()
    x0, x1, y0, y1 = SMPTE_SAFE_BOUNDS

    logo = None
    for m in sc.mobjects:
        if getattr(m, "z_index", 0) >= 1000:
            logo = m
            break
    assert logo is not None, "Persistent top-left logo must be present in S37Timeline"
    ll, lr, lb, lt = _bbox(logo)

    texts = []
    prisms = []
    for top in sc.mobjects:
        if sc._is_lint_excluded(top):
            continue
        tl, tr, tb, tt = _bbox(top)
        assert tl >= x0 - 1e-3 and tr <= x1 + 1e-3, f"{top} exceeds SMPTE X bounds: {[tl, tr]}"
        assert tb >= y0 - 1e-3 and tt <= y1 + 1e-3, f"{top} exceeds SMPTE Y bounds: {[tb, tt]}"

        # Must not collide with persistent top-left logo
        ix, iy, _inter, _gx, _gy = _bbox_gap_and_overlap(tl, tr, tb, tt, ll, lr, lb, lt)
        assert not (ix > 1e-3 and iy > 1e-3), (
            f"Foreground element {[tl, tr, tb, tt]} collides with top-left logo {[ll, lr, lb, lt]}"
        )

        for mob, is_text in _walk_mobjects([top]):
            if is_text:
                texts.append(mob)
            elif isinstance(mob, Prism):
                prisms.append(mob)

    # All 4 plaques (title + subtitle) + attribution pill = 9 text mobjects
    assert len(texts) == 9
    assert len(prisms) >= 8, "S37Timeline must render genuine 3D Prism plaques"

    # Zero overlap and >= MIN_TEXT_CLEARANCE between every pair of text mobjects
    for i in range(len(texts)):
        al, ar_, ab, at = _bbox(texts[i])
        for j in range(i + 1, len(texts)):
            bl, br, bb, bt = _bbox(texts[j])
            ix, iy, _inter, gx, gy = _bbox_gap_and_overlap(al, ar_, ab, at, bl, br, bb, bt)
            assert not (ix > 1e-4 and iy > 1e-4), (
                f"Text overlap between {getattr(texts[i], 'source_text', i)!r} and "
                f"{getattr(texts[j], 'source_text', j)!r}"
            )
            assert max(gx, gy) >= MIN_TEXT_CLEARANCE, (
                f"Sticking text (gap={max(gx, gy):.4f} < {MIN_TEXT_CLEARANCE}) between "
                f"{getattr(texts[i], 'source_text', i)!r} and {getattr(texts[j], 'source_text', j)!r}"
            )


# ---------------------------------------------------------------------------
# 2. Strict Noto Kufi Arabic typography enforcement in shots06_origin.py
# ---------------------------------------------------------------------------

def test_shots06_origin_strict_noto_kufi_arabic_typography_ast_and_runtime():
    src_path = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots06_origin.py"
    tree = ast.parse(src_path.read_text(encoding="utf-8"), filename="shots06_origin.py")

    raw_text_calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Name) and node.func.id == "Text":
                raw_text_calls.append(node.lineno)
            elif isinstance(node.func, ast.Attribute) and node.func.attr == "Text":
                raw_text_calls.append(node.lineno)
    assert raw_text_calls == [], f"Forbidden raw Text() call(s) in shots06_origin.py at lines {raw_text_calls}"

    sc = _construct_s37_in_synced_scene()
    texts = [m for top in sc.mobjects if not sc._is_lint_excluded(top) for m, is_t in _walk_mobjects([top]) if is_t]
    assert len(texts) >= 9
    for tm in texts:
        assert isinstance(tm, MarkupText), f"Expected MarkupText, got {type(tm).__name__}"
        assert getattr(tm, "font", None) == CANONICAL_FONT
        eff_fs = effective_font_size_for_mobject(tm)
        assert eff_fs is not None and eff_fs >= MIN_FONT_SIZE_LANDSCAPE - 1e-3, (
            f"Text {getattr(tm, 'source_text', '')!r} effective font size {eff_fs}pt < {MIN_FONT_SIZE_LANDSCAPE}pt"
        )


# ---------------------------------------------------------------------------
# 3. SyncedChapterScene.lint_frame: strict zero-overlap & structural checks
# ---------------------------------------------------------------------------

def test_lint_frame_strict_structural_default_catches_overlapping_words():
    assert SyncedChapterScene.strict_structural_lint is True

    sc = _base_synced_scene()
    t1 = common.big("وزارة الاقتصاد الرقمي", size=42, color=C.CREAM).move_to([0.0, 0.0, 0.0])
    t2 = common.big("الحوكمة والبيانات", size=42, color=C.GOLD).move_to([0.35, 0.05, 0.0])
    sc.add(t1, t2)

    # Default lint_frame() strictly fails on overlapping words without needing strict=True
    with pytest.raises(LayoutLintError) as exc:
        sc.lint_frame()
    assert any(v["kind"] == "text_overlap" for v in exc.value.violations)

    # Paragraph overlap is also caught
    sc_para = _base_synced_scene()
    p1 = Paragraph("سطر أول", font="Noto Kufi Arabic", font_size=40, color=C.CREAM).move_to([0.0, 0.0, 0.0])
    p2 = Paragraph("سطر ثاني", font="Noto Kufi Arabic", font_size=40, color=C.GOLD).move_to([0.05, 0.02, 0.0])
    sc_para.add(p1, p2)
    with pytest.raises(LayoutLintError) as exc_para:
        sc_para.lint_frame()
    assert any(v["kind"] == "text_overlap" for v in exc_para.value.violations)


def test_lint_frame_catches_sticking_words_violating_min_clearance():
    sc = _base_synced_scene()
    t1 = common.big("النص الأول", size=40, color=C.CREAM)
    t2 = common.big("النص الثاني", size=40, color=C.GOLD)
    # Place t2 only 0.01 units below t1 (< MIN_TEXT_CLEARANCE = 0.04)
    VGroup(t1, t2).arrange(DOWN, buff=0.01).move_to([0.0, 0.0, 0.0])
    sc.add(t1, t2)

    with pytest.raises(LayoutLintError) as exc:
        sc.lint_frame()
    assert any(v["kind"] == "text_sticking" for v in exc.value.violations)


def test_lint_frame_catches_text_on_sibling_card_and_border_overflow_while_allowing_valid_nesting():
    # 1. Valid nested card + 3D plaque passes strict lint
    clean_sc = _base_synced_scene()
    card_bg = RoundedRectangle(
        corner_radius=0.16, width=4.6, height=1.6,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
        stroke_color=C.GOLD, stroke_width=3,
    )
    card_lbl = common.big("بطاقة سليمة", size=42, color=C.CREAM).move_to(card_bg.get_center())
    card = Group(card_bg, card_lbl).move_to([3.0, 0.0, 0.0])

    plaque = institutional_plaque_3d(
        title="أيلول 2025",
        subtitle="انتهت المستشارية",
        icon_name=None,
        width=5.66,
        height=2.1,
        depth=0.16,
        accent=C.GOLD,
        body_color=C.BG,
        title_size=40,
        subtitle_size=39,
        tilt_deg=(4, -2),
    ).move_to([-2.70, 0.0, 0.0])
    clean_sc.add(card, plaque)
    assert clean_sc.lint_frame(strict=True) == []

    # 2. Text colliding with an unrelated sibling card/badge fails by default
    sib_sc = _base_synced_scene()
    badge_bg = RoundedRectangle(
        corner_radius=0.18, width=3.2, height=1.2,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
        stroke_color=C.GOLD, stroke_width=3,
    )
    badge_txt = common.big("شارة", size=40, color=C.GOLD).move_to(badge_bg.get_center())
    badge = Group(badge_bg, badge_txt).move_to([2.0, 0.0, 0.0])
    stray_txt = common.big("نص متداخل مع الشارة", size=40, color=C.CREAM).move_to([0.2, 0.3, 0.0])
    sib_sc.add(badge, stray_txt)

    with pytest.raises(LayoutLintError) as exc_sib:
        sib_sc.lint_frame()
    assert any(v["kind"] == "text_element_collision" for v in exc_sib.value.violations)

    # 3. Text overflowing its own card/badge border fails by default
    ovf_sc = _base_synced_scene()
    small_box = RoundedRectangle(
        corner_radius=0.12, width=1.6, height=0.9,
        fill_color=C.SURFACE_DEEP, fill_opacity=0.95,
        stroke_color=C.GOLD, stroke_width=3,
    )
    wide_txt = common.big("برواية السنة ونص", size=42, color=C.GOLD).move_to(small_box.get_center())
    ovf_sc.add(Group(small_box, wide_txt).move_to([0.0, 0.0, 0.0]))

    with pytest.raises(LayoutLintError) as exc_ovf:
        ovf_sc.lint_frame()
    assert any(v["kind"] == "text_element_collision" for v in exc_ovf.value.violations)


def test_lint_frame_catches_out_of_smpte_safe_bounds_with_diagnostic_details():
    sc = _base_synced_scene()
    oob = common.big("عنوان خارج الحدود", size=42, color=C.CREAM).move_to([5.6, 0.0, 0.0])
    sc.add(oob)

    # Default strict structural enforcement raises LayoutLintError
    with pytest.raises(LayoutLintError) as exc:
        sc.lint_frame()
    oob_viols = [v for v in exc.value.violations if v["kind"] == "outside_smpte_safe"]
    assert len(oob_viols) == 1
    assert "عنوان خارج الحدود" in oob_viols[0]["detail"]
    assert oob_viols[0]["bbox"][1] > SMPTE_SAFE_BOUNDS[1]

    # strict=False returns violations without raising
    diag = sc.lint_frame(strict=False)
    assert any(v["kind"] == "outside_smpte_safe" for v in diag)
