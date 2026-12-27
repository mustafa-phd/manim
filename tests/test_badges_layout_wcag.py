"""Comprehensive Wave 5A tests for components/badges.py and components/layout.py:
WCAG 2.2 AA contrast compliance, zero hardcoded hex literals, strict Noto Kufi Arabic
MarkupText enforcement in num(), XML escaping, and readable fit() floor.

Run via: pytest -v tests/test_badges_layout_wcag.py
"""
import ast
import re
import sys
from pathlib import Path

import pytest
from manim import Group, MarkupText, Rectangle, Text, VGroup

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)

from pipeline.arabic_text import AR_FONT
from components import badges, layout
from pipeline.theme import C, MIN_FONT_SIZE, WCAG_AA_LARGE, WCAG_AA_NORMAL, contrast_ratio, wcag_ok

BADGES_PATH = REPO_ROOT / "components" / "badges.py"
LAYOUT_PATH = REPO_ROOT / "components" / "layout.py"
HEX_LITERAL_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
TEXT_CALL_RE = re.compile(r"\bText\s*\(")


def _mob_hex(color_obj):
    """Normalize a Manim color object or string to uppercase #RRGGBB hex."""
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


def _text_mobjects(mob):
    return [m for m in mob.get_family() if isinstance(m, MarkupText)]


# ---------------------------------------------------------------------------
# 1. Zero Raw Hex Literals in components/badges.py & components/layout.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("target_path", [BADGES_PATH, LAYOUT_PATH])
def test_zero_raw_hex_literals_in_badges_and_layout(target_path):
    """Neither components/badges.py nor components/layout.py may contain raw hex literals."""
    source = target_path.read_text(encoding="utf-8")

    tree = ast.parse(source, filename=str(target_path))
    ast_hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            matches = HEX_LITERAL_RE.findall(node.value)
            if matches:
                ast_hits.append((node.lineno, matches))
    assert not ast_hits, f"Raw hex string literals found via AST in {target_path.name}: {ast_hits}"

    raw_hits = HEX_LITERAL_RE.findall(source)
    assert not raw_hits, f"Raw hex color literals found in {target_path.name}: {raw_hits}"


def test_layout_strip_svg_gradients_uses_semantic_theme_fallback():
    """Missing url(#unknown) gradient references must resolve to theme.C.VIOLET."""
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(#missingGrad)"/></svg>'
    flattened = layout._strip_svg_gradients(svg)
    assert C.VIOLET in flattened
    assert "url(" not in flattened


# ---------------------------------------------------------------------------
# 2. Zero Text() Calls in components/badges.py (AST + Regex)
# ---------------------------------------------------------------------------

def test_zero_text_calls_or_imports_in_badges_py():
    """components/badges.py must never import or call Manim's banned Text()."""
    source = BADGES_PATH.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(BADGES_PATH))

    text_imports = []
    text_calls = []
    markup_calls = []

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            for alias in node.names:
                if alias.name == "Text":
                    text_imports.append(node.lineno)
        elif isinstance(node, ast.Call):
            fn = node.func
            fn_name = fn.id if isinstance(fn, ast.Name) else (
                fn.attr if isinstance(fn, ast.Attribute) else ""
            )
            if fn_name == "Text":
                text_calls.append(node.lineno)
            elif fn_name == "MarkupText":
                markup_calls.append(node.lineno)

    assert not text_imports, f"Banned Text import found in badges.py at lines: {text_imports}"
    assert not text_calls, f"Banned Text() call found in badges.py at lines: {text_calls}"
    assert not TEXT_CALL_RE.search(source), "Raw Text( pattern found in badges.py source"
    assert markup_calls, "Expected MarkupText() call in badges.py for num()"


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 AA Contrast Verification Across All Badge Variants & Pairs
# ---------------------------------------------------------------------------

def test_badge_semantic_aliases_route_through_theme_c():
    """Public badge color aliases must map directly to theme.C semantic tokens."""
    assert badges.CREAM == C.CREAM
    assert badges.GOLD == C.GOLD
    assert badges.TEAL == C.TEAL
    assert badges.CORAL == C.CORAL
    assert badges.VIOLET == C.VIOLET
    assert badges.GREEN == C.GREEN
    assert badges.SKY == C.ACCENT
    assert badges.CLAY == C.CLAY


@pytest.mark.parametrize("bg_name", ["BG", "SURFACE", "SHADOW", "CRIMSON_DARK", "INDIGO"])
@pytest.mark.parametrize(
    "fg_name",
    ["CREAM", "GOLD", "TEAL", "CORAL", "VIOLET", "GREEN", "SKY", "CLAY"],
)
def test_all_badge_color_pairs_meet_wcag_aa(fg_name, bg_name):
    """Every badge accent/text token including CORAL must meet WCAG 2.2 AA on all badge fills."""
    fg_hex = getattr(badges, fg_name)
    bg_hex = getattr(C, bg_name)
    ratio = contrast_ratio(fg_hex, bg_hex)
    assert ratio >= WCAG_AA_NORMAL, (
        f"Badge token {fg_name} ({fg_hex}) on C.{bg_name} ({bg_hex}) "
        f"failed SC 1.4.3: {ratio:.2f}:1 < {WCAG_AA_NORMAL}:1"
    )
    assert ratio >= WCAG_AA_LARGE, (
        f"Badge token {fg_name} ({fg_hex}) on C.{bg_name} ({bg_hex}) "
        f"failed SC 1.4.11: {ratio:.2f}:1 < {WCAG_AA_LARGE}:1"
    )


def test_badge_builders_enforce_wcag_aa_on_all_variants_and_low_contrast_inputs():
    """All badge builders must enforce >= 4.5:1 text (SC 1.4.3) and >= 3.0:1 UI (SC 1.4.11)."""
    low_contrast = C.SURFACE_DEEP
    assert not wcag_ok(low_contrast, C.BG, large=True)

    # 1. status_chip across standard accents (including CORAL) and low-contrast input
    for accent, fill in (
        (badges.GOLD, C.BG),
        (badges.CORAL, C.BG),
        (badges.CORAL, C.CRIMSON_DARK),
        (badges.TEAL, C.SURFACE),
        (low_contrast, C.BG),
        (badges.CORAL, C.CREAM),
    ):
        chip = badges.status_chip("قرار رسمي", accent=accent, icon_name="shield-fill", fill=fill)
        assert isinstance(chip, Group)
        bg_rect = chip.submobjects[0]
        border_hex = _mob_hex(bg_rect.get_stroke_color())
        assert contrast_ratio(border_hex, fill) >= WCAG_AA_LARGE, (
            f"status_chip border {border_hex} on {fill} failed SC 1.4.11"
        )
        txt_mobs = _text_mobjects(chip)
        assert txt_mobs
        for tm in txt_mobs:
            assert contrast_ratio(_mob_hex(tm.get_color()), fill) >= WCAG_AA_NORMAL, (
                f"status_chip text {_mob_hex(tm.get_color())} on {fill} failed SC 1.4.3"
            )

    # 2. institutional_seal (default CORAL on CRIMSON_DARK + low-contrast input + light fill)
    for accent, fill in (
        (badges.CORAL, C.CRIMSON_DARK),
        (badges.GOLD, C.BG),
        (low_contrast, C.CRIMSON_DARK),
        (badges.CORAL, C.CREAM),
    ):
        seal = badges.institutional_seal("بلا قانون خاص", accent=accent, fill=fill)
        assert isinstance(seal, Group)
        outer, inner = seal.submobjects[0], seal.submobjects[1]
        assert contrast_ratio(_mob_hex(outer.get_stroke_color()), fill) >= WCAG_AA_LARGE
        assert contrast_ratio(_mob_hex(inner.get_stroke_color()), fill) >= WCAG_AA_LARGE
        for tm in _text_mobjects(seal):
            assert contrast_ratio(_mob_hex(tm.get_color()), fill) >= WCAG_AA_NORMAL

    # 3. label_plate, pill, hero_plaque, bottom_note
    sample_lbl = badges.big("العراق", size=44)
    plate = badges.label_plate(sample_lbl, color=low_contrast, fill=C.BG)
    assert contrast_ratio(_mob_hex(plate.submobjects[0].get_stroke_color()), C.BG) >= WCAG_AA_LARGE

    pl = badges.pill(badges.big("البيانات", size=44), color=low_contrast, fill=C.BG)
    assert contrast_ratio(_mob_hex(pl.submobjects[0].get_stroke_color()), C.BG) >= WCAG_AA_LARGE

    hp = badges.hero_plaque(badges.big("الموازنة", size=48), color=low_contrast, fill=C.SHADOW)
    assert contrast_ratio(_mob_hex(hp.submobjects[0].get_stroke_color()), C.SHADOW) >= WCAG_AA_LARGE

    bn = badges.bottom_note("ملاحظة ختامية", y=-2.8, color=low_contrast)
    assert contrast_ratio(_mob_hex(bn.submobjects[0].get_stroke_color()), C.SHADOW) >= WCAG_AA_LARGE
    for tm in _text_mobjects(bn):
        assert contrast_ratio(_mob_hex(tm.get_color()), C.SHADOW) >= WCAG_AA_NORMAL

    # 4. emblem_medallion, divider, icon_divider
    med = badges.emblem_medallion("bank", color=low_contrast, fill=C.SURFACE)
    assert contrast_ratio(_mob_hex(med.submobjects[0].get_stroke_color()), C.SURFACE) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(med.submobjects[1].get_stroke_color()), C.SURFACE) >= WCAG_AA_LARGE

    div = badges.divider(color=low_contrast)
    assert contrast_ratio(_mob_hex(div.get_color()), C.BG) >= WCAG_AA_LARGE

    idiv = badges.icon_divider("shield-fill", color=low_contrast)
    assert contrast_ratio(_mob_hex(idiv.submobjects[0].get_color()), C.BG) >= WCAG_AA_LARGE
    assert contrast_ratio(_mob_hex(idiv.submobjects[2].get_color()), C.BG) >= WCAG_AA_LARGE

    # 5. Text helpers: headline, num, bignum, pct_num, secondary_lines
    hl = badges.headline("عنوان رئيسي", color=low_contrast)
    assert contrast_ratio(_mob_hex(hl.get_color()), C.BG) >= WCAG_AA_NORMAL

    nm = badges.num("2026", color=low_contrast)
    assert contrast_ratio(_mob_hex(nm.get_color()), C.BG) >= WCAG_AA_NORMAL

    bnm = badges.bignum("4,000", color=low_contrast)
    assert contrast_ratio(_mob_hex(bnm.get_color()), C.BG) >= WCAG_AA_NORMAL

    pn = badges.pct_num("94%", color=low_contrast)
    assert contrast_ratio(_mob_hex(pn.submobjects[1].get_color()), C.BG) >= WCAG_AA_NORMAL

    sl = badges.secondary_lines(["السطر الأول", "السطر الثاني"], text_color=low_contrast)
    for tm in _text_mobjects(sl):
        assert contrast_ratio(_mob_hex(tm.get_color()), C.BG) >= WCAG_AA_NORMAL


# ---------------------------------------------------------------------------
# 4. num() MarkupText + AR_FONT + XML Escaping
# ---------------------------------------------------------------------------

def test_num_uses_markup_text_with_noto_kufi_and_xml_escaping():
    """num() must construct MarkupText with AR_FONT and safely XML-escape <, >, &."""
    plain = badges.num("2026", size=48)
    assert isinstance(plain, MarkupText)
    assert not isinstance(plain, Text)
    assert plain.font == AR_FONT
    assert plain.width > 0 and plain.height > 0

    # XML metacharacters must not raise Pango markup parsing errors
    special = badges.num("A < B & C > D", size=44)
    assert isinstance(special, MarkupText)
    assert special.font == AR_FONT
    assert special.width > 0 and special.height > 0

    # Mixed expression with XML metacharacters AND % tokens
    compound = badges.num("< 50% & > 10%", size=44)
    assert isinstance(compound, VGroup)
    assert compound.width > 0 and compound.height > 0
    markup_parts = _text_mobjects(compound)
    assert len(markup_parts) >= 2
    for part in markup_parts:
        assert part.font == AR_FONT
        assert not isinstance(part, Text)

    # bignum comma lifting still works cleanly on MarkupText
    hero_num = badges.bignum("4,000", size=120)
    assert isinstance(hero_num, MarkupText)
    assert hero_num.font == AR_FONT
    assert len(hero_num.submobjects) == 5


# ---------------------------------------------------------------------------
# 5. fit() & uniform_fit() Readable Minimum Floor Enforcement
# ---------------------------------------------------------------------------

def test_fit_enforces_readable_minimum_floor_and_guards_edge_cases():
    """fit() must enforce MIN_FONT_SIZE (38pt) cleanly and never collapse text."""
    # 1. Text near floor (42pt) fit into tiny max_width clamps at >= 38pt
    lbl = badges.big("وزارة الاقتصاد الرقمي والتحول المؤسسي في العراق", size=42)
    layout.fit(lbl, max_width=1.5)
    eff = layout.effective_font_size(lbl)
    assert eff is not None and eff >= MIN_FONT_SIZE - 1e-6
    assert lbl._fit_clamped is True
    clamped_width = lbl.width

    # Repeated fit() calls must never shrink further below the 38pt floor
    layout.fit(lbl, max_width=0.5)
    assert layout.effective_font_size(lbl) >= MIN_FONT_SIZE - 1e-6
    assert lbl.width == pytest.approx(clamped_width, rel=1e-5)

    # 2. Text already below MIN_FONT_SIZE must not be shrunk further
    small_lbl = badges.big("نص صغير اختباري", size=34)
    orig_small_w = small_lbl.width
    layout.fit(small_lbl, max_width=0.8)
    assert small_lbl.width == pytest.approx(orig_small_w, rel=1e-5)
    assert small_lbl._fit_clamped is True

    # 3. Nested VGroup containing MarkupText respects the 38pt floor
    grp = VGroup(
        badges.big("العنوان الأول للتجربة", size=44),
        badges.num("2026", size=40),
    )
    layout.fit(grp, max_width=1.0)
    assert layout.effective_font_size(grp) >= MIN_FONT_SIZE - 1e-6
    assert grp._fit_clamped is True

    # 4. Non-positive max_width is safely ignored without collapsing geometry
    rect = Rectangle(width=6.0, height=2.0)
    layout.fit(rect, max_width=0.0)
    assert rect.width == pytest.approx(6.0, rel=1e-5)
    layout.fit(rect, max_width=-3.0)
    assert rect.width == pytest.approx(6.0, rel=1e-5)

    # 5. Valid non-text geometric mobjects scale proportionally
    layout.fit(rect, max_width=3.0)
    assert rect.width == pytest.approx(3.0, rel=1e-3)
    assert rect._fit_clamped is False

    # 6. uniform_fit enforces the same 38pt floor across sibling labels
    row_a = badges.big("صف اختباري أول طويل نسبياً", size=44)
    row_b = badges.big("صف اختباري ثاني طويل جداً جداً", size=40)
    layout.uniform_fit([row_a, row_b], max_width=1.2)
    assert layout.effective_font_size(row_a) >= MIN_FONT_SIZE - 1e-6
    assert layout.effective_font_size(row_b) >= MIN_FONT_SIZE - 1e-6
    assert row_a._fit_clamped is True and row_b._fit_clamped is True
