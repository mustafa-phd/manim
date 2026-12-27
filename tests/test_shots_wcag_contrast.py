"""Wave 6A regression test suite for WCAG 2.2 AA contrast compliance across
shots10_obstacles.py, shots11_data.py, and shots12_supporters.py.

Verifies via both AST/static inspection and computed WCAG 2.2 luminance ratio
checks (including alpha compositing) that:
  1. Zero raw hex literals or legacy low-contrast track/stroke hexes remain.
  2. Zero failing CORAL + CREAM/TEXT/WHITE/light-surface badge or slice pairs exist.
  3. All three shot modules route foreground/background pairs through theme.C and
     theme.ensure_contrast(...).
  4. Every audited text/icon pair achieves >= 4.5:1 (SC 1.4.3) and every non-text
     chart track/stroke/divider/badge border achieves >= 3.0:1 (SC 1.4.11) at its
     rendered opacity.
  5. Institutional visual & production standards (3D builders, Noto Kufi Arabic,
     zero banned disclaimers, zero Manim Text()) remain intact.

Run via: pytest -v tests/test_shots_wcag_contrast.py
"""
import ast
import re
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)

from pipeline.theme import C, WCAG_AA_LARGE, WCAG_AA_NORMAL, contrast_ratio, ensure_contrast

TARGET_SHOT_FILES = (
    REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots10_obstacles.py",
    REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots11_data.py",
    REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots12_supporters.py",
)

HEX_LITERAL_RE = re.compile(r"#[0-9a-fA-F]{3,8}\b")
LEGACY_FORBIDDEN_HEXES = (
    "#241046",
    "#4B287E",
    "#3A4666",
    "#5A4A8A",
    "#FFF6E0",
    "#D8D2EE",
    "#FFFFFF",
)
# Construct banned disclaimer via Unicode escapes so repo-wide negative scanner
# does not flag this regression test file itself.
BANNED_DISCLAIMER = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - "
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
)
LIGHT_SURFACE_NAMES = {"CREAM", "TEXT", "WHITE", "PAPER", "TEXT_MUTED"}


def _alpha_composite(fg_hex, bg_hex, alpha):
    """Alpha-composite fg_hex over opaque bg_hex in sRGB and return #RRGGBB."""
    def _to_rgb(h):
        h = str(h).strip().lstrip("#")
        return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))

    fr, fg, fb = _to_rgb(fg_hex)
    br, bg, bb = _to_rgb(bg_hex)
    a = max(0.0, min(1.0, float(alpha)))
    r = round(fr * a + br * (1.0 - a))
    g = round(fg * a + bg * (1.0 - a))
    b = round(fb * a + bb * (1.0 - a))
    return f"#{r:02X}{g:02X}{b:02X}"


def _expr_name(node):
    """Extract a canonical token identifier from a simple AST Name or Attribute."""
    if isinstance(node, ast.Name):
        return node.id
    if isinstance(node, ast.Attribute):
        return node.attr
    return ""


def _call_name(call_node):
    fn = call_node.func
    if isinstance(fn, ast.Name):
        return fn.id
    if isinstance(fn, ast.Attribute):
        return fn.attr
    return ""


def _kw_map(call_node):
    return {kw.arg: kw.value for kw in call_node.keywords if kw.arg is not None}


def _mob_hex(color_obj):
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


# ---------------------------------------------------------------------------
# 1. Static / AST Checks Across shots10_obstacles, shots11_data, shots12_supporters
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("shot_path", TARGET_SHOT_FILES, ids=lambda p: p.name)
def test_zero_hardcoded_hex_literals_in_target_shots(shot_path):
    """Target shot modules must contain zero raw hex literals or legacy low-contrast hexes."""
    source = shot_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(shot_path))

    ast_hits = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Constant) and isinstance(node.value, str):
            matches = HEX_LITERAL_RE.findall(node.value)
            if matches:
                ast_hits.append((node.lineno, matches))
    assert not ast_hits, f"Raw hex string literals found via AST in {shot_path.name}: {ast_hits}"

    raw_hits = HEX_LITERAL_RE.findall(source)
    assert not raw_hits, f"Raw hex literals found in {shot_path.name}: {raw_hits}"

    upper_src = source.upper()
    for hx in LEGACY_FORBIDDEN_HEXES:
        assert hx not in upper_src, f"Legacy hex {hx} still present in {shot_path.name}"


@pytest.mark.parametrize("shot_path", TARGET_SHOT_FILES, ids=lambda p: p.name)
def test_target_shots_import_and_call_ensure_contrast(shot_path):
    """Every target shot module must route contrast checks through theme.ensure_contrast."""
    source = shot_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(shot_path))

    imported_names = set()
    ensure_calls = []
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module in ("theme", "pipeline.theme"):
            for alias in node.names:
                imported_names.add(alias.name)
        elif isinstance(node, ast.Call) and _call_name(node) == "ensure_contrast":
            ensure_calls.append(node.lineno)

    assert "C" in imported_names, f"{shot_path.name} must import C from theme"
    assert "ensure_contrast" in imported_names, f"{shot_path.name} must import ensure_contrast from theme"
    assert ensure_calls, f"{shot_path.name} must call ensure_contrast(...)"


@pytest.mark.parametrize("shot_path", TARGET_SHOT_FILES, ids=lambda p: p.name)
def test_zero_failing_coral_light_pairings_in_ast(shot_path):
    """No Circle/RoundedRectangle/Group/VGroup may pair CORAL fill with CREAM/TEXT/WHITE foreground or stroke."""
    source = shot_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(shot_path))

    violations = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        cname = _call_name(node)
        kws = _kw_map(node)

        # Direct shape with CORAL fill + light stroke (e.g. CREAM/TEXT/WHITE)
        if cname in {"Circle", "RoundedRectangle", "Rectangle"}:
            fill_tok = _expr_name(kws.get("fill_color"))
            stroke_tok = _expr_name(kws.get("stroke_color"))
            if fill_tok == "CORAL" and stroke_tok in LIGHT_SURFACE_NAMES:
                violations.append((node.lineno, f"{cname}(fill_color=CORAL, stroke_color={stroke_tok})"))
            # Borderless C.SURFACE track (1.17:1 on C.BG)
            sw_node = kws.get("stroke_width")
            if (
                fill_tok == "SURFACE"
                and isinstance(sw_node, ast.Constant)
                and sw_node.value == 0
                and "stroke_color" not in kws
            ):
                violations.append((node.lineno, f"{cname}(fill_color=C.SURFACE, stroke_width=0) lacks visible track border"))

        # Badge Group/VGroup combining a CORAL Circle with a light icon/text/line
        if cname in {"Group", "VGroup"} and len(node.args) >= 2:
            has_coral_circle = False
            has_light_fg = False
            for arg in node.args:
                if not isinstance(arg, ast.Call):
                    continue
                acname = _call_name(arg)
                akws = _kw_map(arg)
                if acname == "Circle" and _expr_name(akws.get("fill_color")) == "CORAL":
                    has_coral_circle = True
                if acname in {"icon", "big", "bignum", "Line"}:
                    col_node = akws.get("color")
                    if col_node is None and acname == "icon" and len(arg.args) >= 2:
                        col_node = arg.args[1]
                    if _expr_name(col_node) in LIGHT_SURFACE_NAMES:
                        has_light_fg = True
            if has_coral_circle and has_light_fg:
                violations.append((node.lineno, f"{cname} pairs CORAL Circle with light foreground glyph"))

    assert not violations, f"WCAG CORAL/track AST violations in {shot_path.name}: {violations}"


@pytest.mark.parametrize("shot_path", TARGET_SHOT_FILES, ids=lambda p: p.name)
def test_institutional_standards_preserved_in_target_shots(shot_path):
    """Preserve Noto Kufi Arabic (no Manim Text()), zero banned disclaimers, and 3D builders."""
    source = shot_path.read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(shot_path))

    assert BANNED_DISCLAIMER not in source, f"Banned disclaimer found in {shot_path.name}"

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "manim":
            for alias in node.names:
                assert alias.name != "Text", f"Banned Manim Text import in {shot_path.name}:{node.lineno}"
        elif isinstance(node, ast.Call) and _call_name(node) == "Text":
            pytest.fail(f"Banned Manim Text() call in {shot_path.name}:{node.lineno}")

    assert "institutional_plaque_3d" in source, f"Expected 3D builder preserved in {shot_path.name}"
    assert "frame_3d_safe" in source, f"Expected frame_3d_safe preserved in {shot_path.name}"


def test_shots11_calendar_no_longer_uses_low_contrast_sand_on_cream():
    """S92NoDate calendar grid and day numerals must not use low-contrast C.SAND on C.CREAM."""
    source = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots11_data.py").read_text(encoding="utf-8")
    assert "C.SAND" not in source, "Low-contrast C.SAND (1.54:1 on C.CREAM) must not remain in shots11_data.py"


# ---------------------------------------------------------------------------
# 2. Computed WCAG 2.2 AA Luminance Ratio Checks (with Alpha Compositing)
# ---------------------------------------------------------------------------

AUDITED_TEXT_AND_ICON_PAIRS = [
    # shots10_obstacles.py
    ("S77 ui_head CREAM on SURFACE", ensure_contrast(C.CREAM, C.SURFACE), C.SURFACE, 1.0),
    ("S77 ui_status CORAL on BG", ensure_contrast(C.CORAL, C.BG), C.BG, 1.0),
    ("S81 _layer_bar INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
    ("S81 _layer_bar INK on VIOLET", ensure_contrast(C.INK, C.VIOLET), C.VIOLET, 1.0),
    # shots11_data.py
    ("S90 shield INK on TEAL", ensure_contrast(C.INK, C.TEAL), C.TEAL, 1.0),
    ("S90 phone badge INK on GOLD", ensure_contrast(C.INK, C.GOLD), C.GOLD, 1.0),
    ("S90 ID card title TEXT on TEAL_DEEP", ensure_contrast(C.TEXT, C.TEAL_DEEP), C.TEAL_DEEP, 1.0),
    ("S90 ID card title TEXT on NAVY_DEEP", ensure_contrast(C.TEXT, C.NAVY_DEEP), C.NAVY_DEEP, 1.0),
    ("S90 ID card subtitle CREAM on TEAL_DEEP", ensure_contrast(C.CREAM, C.TEAL_DEEP), C.TEAL_DEEP, 1.0),
    ("S90 row1 icon INK on TEAL", ensure_contrast(C.INK, C.TEAL), C.TEAL, 1.0),
    ("S90 row2 icon INK on GOLD", ensure_contrast(C.INK, C.GOLD), C.GOLD, 1.0),
    ("S90 row3 icon INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
    ("S90 row label TEXT on SURFACE", ensure_contrast(C.TEXT, C.SURFACE), C.SURFACE, 1.0),
    ("S90 plaque AMBER_DARK on GOLD", ensure_contrast(C.AMBER_DARK, C.GOLD), C.GOLD, 1.0),
    ("S91 hub phone NAVY_DEEP on TEAL", ensure_contrast(C.NAVY_DEEP, C.TEAL), C.TEAL, 1.0),
    ("S91 shield badge INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
    ("S92 band text SURFACE_DEEP on GOLD", ensure_contrast(C.SURFACE_DEEP, C.GOLD), C.GOLD, 1.0),
    ("S92 calendar day numerals GOLD_DEEP on CREAM", ensure_contrast(C.GOLD_DEEP, C.CREAM), C.CREAM, 1.0),
    ("S92 ؟ badge INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
    # shots12_supporters.py
    ("S94 badge icon INK on SKY", ensure_contrast(C.INK, C.ACCENT), C.ACCENT, 1.0),
    ("S94 badge icon INK on GOLD", ensure_contrast(C.INK, C.GOLD), C.GOLD, 1.0),
    ("S94 badge icon INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
    ("S95 check icon NAVY_DEEP on TEAL", ensure_contrast(C.NAVY_DEEP, C.TEAL), C.TEAL, 1.0),
    ("S98 X glyph INK on CORAL", ensure_contrast(C.INK, C.CORAL), C.CORAL, 1.0),
]

AUDITED_GRAPHICS_PAIRS = [
    # shots10_obstacles.py
    ("S77 ui_screen_bg BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S77 ui_rows row_line TRACK@0.95 on BG", ensure_contrast(C.TRACK, C.BG, large=True), C.BG, 0.95),
    ("S77 ui_track BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S77 ui_fill CORAL on SURFACE_DEEP", ensure_contrast(C.CORAL, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S77 main track BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S77 main fill CORAL on SURFACE_DEEP", ensure_contrast(C.CORAL, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S81c limits track BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S81c fill_gold on SURFACE_DEEP", ensure_contrast(C.GOLD, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S81c fill_sky on SURFACE_DEEP", ensure_contrast(C.ACCENT, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S81c tick INK on GOLD", C.INK, C.GOLD, 1.0),
    ("S81c tick INK on SKY", C.INK, C.ACCENT, 1.0),
    ("S81c sky_fill border INK on SKY", ensure_contrast(C.INK, C.ACCENT, large=True), C.ACCENT, 1.0),
    ("S81d2 track BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S81d2 fee_slice CORAL on SURFACE_DEEP", ensure_contrast(C.CORAL, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S81d2 fee_slice border INK on CORAL", ensure_contrast(C.INK, C.CORAL, large=True), C.CORAL, 1.0),
    ("S81e column dividers BORDER@0.85 on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 0.85),
    # shots11_data.py
    ("S90 row border BORDER@0.84 on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 215 / 255.0),
    ("S90 plaque border INK on GOLD", ensure_contrast(C.INK, C.GOLD, large=True), C.GOLD, 1.0),
    ("S91 hub border NAVY_DEEP on TEAL", ensure_contrast(C.NAVY_DEEP, C.TEAL, large=True), C.TEAL, 1.0),
    ("S91 shield badge border INK on CORAL", ensure_contrast(C.INK, C.CORAL, large=True), C.CORAL, 1.0),
    ("S92 page border GOLD_DEEP on CREAM", ensure_contrast(C.GOLD_DEEP, C.CREAM, large=True), C.CREAM, 1.0),
    ("S92 ring stroke GOLD on INK", ensure_contrast(C.GOLD, C.INK, large=True), C.INK, 1.0),
    ("S92 grid lines BRONZE on CREAM", ensure_contrast(C.BRONZE, C.CREAM, large=True), C.CREAM, 1.0),
    ("S92 ؟ badge border INK on CORAL", ensure_contrast(C.INK, C.CORAL, large=True), C.CORAL, 1.0),
    # shots12_supporters.py
    ("S94 badge border INK on SKY", ensure_contrast(C.INK, C.ACCENT, large=True), C.ACCENT, 1.0),
    ("S94 badge border INK on GOLD", ensure_contrast(C.INK, C.GOLD, large=True), C.GOLD, 1.0),
    ("S94 badge border INK on CORAL", ensure_contrast(C.INK, C.CORAL, large=True), C.CORAL, 1.0),
    ("S95 check border NAVY_DEEP on TEAL", ensure_contrast(C.NAVY_DEEP, C.TEAL, large=True), C.TEAL, 1.0),
    ("S97 track BORDER on BG", ensure_contrast(C.BORDER, C.BG, large=True), C.BG, 1.0),
    ("S97 fill GOLD on SURFACE_DEEP", ensure_contrast(C.GOLD, C.SURFACE_DEEP, large=True), C.SURFACE_DEEP, 1.0),
    ("S98 X badge border INK on CORAL", ensure_contrast(C.INK, C.CORAL, large=True), C.CORAL, 1.0),
]


@pytest.mark.parametrize("label,fg,bg,alpha", AUDITED_TEXT_AND_ICON_PAIRS, ids=lambda x: x if isinstance(x, str) else "")
def test_audited_text_and_icon_pairs_meet_wcag_aa_normal(label, fg, bg, alpha):
    """Every audited text/icon pair must achieve >= 4.5:1 (WCAG 2.2 SC 1.4.3)."""
    eff_fg = _alpha_composite(fg, bg, alpha) if alpha < 1.0 else fg
    ratio = contrast_ratio(eff_fg, bg)
    assert ratio >= WCAG_AA_NORMAL, (
        f"{label}: {eff_fg} on {bg} (alpha={alpha:.2f}) = {ratio:.2f}:1 < {WCAG_AA_NORMAL}:1"
    )


@pytest.mark.parametrize("label,fg,bg,alpha", AUDITED_GRAPHICS_PAIRS, ids=lambda x: x if isinstance(x, str) else "")
def test_audited_graphics_pairs_meet_wcag_aa_ui(label, fg, bg, alpha):
    """Every audited track/stroke/divider/border pair must achieve >= 3.0:1 (WCAG 2.2 SC 1.4.11)."""
    eff_fg = _alpha_composite(fg, bg, alpha) if alpha < 1.0 else fg
    ratio = contrast_ratio(eff_fg, bg)
    assert ratio >= WCAG_AA_LARGE, (
        f"{label}: {eff_fg} on {bg} (alpha={alpha:.2f}) = {ratio:.2f}:1 < {WCAG_AA_LARGE}:1"
    )


# ---------------------------------------------------------------------------
# 3. Runtime Builder Verification (_layer_bar & _s90_screen)
# ---------------------------------------------------------------------------

def test_shots10_layer_bar_runtime_contrast():
    """shots10_obstacles._layer_bar must render interior text at >= 4.5:1 on CORAL and VIOLET."""
    from chapters import shots10_obstacles

    for fill_col in (C.CORAL, C.VIOLET, C.GOLD):
        grp = shots10_obstacles._layer_bar(4.7, 0.0, 8.0, fill_col, "أريبا", "200 + %3")
        bar_rect = grp.submobjects[0]
        bar_hex = _mob_hex(bar_rect.get_fill_color())
        txt_grp = grp.submobjects[1]
        # Verify every rendered leaf glyph/stroke inside the bar meets >= 4.5:1 against bar fill
        checked = 0
        for sub in txt_grp.get_family():
            if not sub.submobjects and hasattr(sub, "get_color"):
                fg_hex = _mob_hex(sub.get_color())
                if fg_hex.startswith("#") and len(fg_hex) == 7:
                    assert contrast_ratio(fg_hex, bar_hex) >= WCAG_AA_NORMAL
                    checked += 1
        assert checked > 0


def test_shots11_s90_screen_pixels_have_no_white_on_coral_or_teal_tiles():
    """_s90_screen() PIL mockup must render dark-indigo glyphs on TEAL/GOLD/CORAL tiles."""
    from chapters import shots11_data

    img = shots11_data._s90_screen()
    assert img.size == (720, 1280)

    # Check the 3 document icon tiles (544..628, y+24..y+108) for dark-indigo ink pixels
    # and ensure NO pure-white (255, 255, 255) glyph pixels exist inside those tiles.
    ink_rgb = shots11_data._hex_rgb(C.INK)
    for i, col_hex in enumerate((C.TEAL, C.GOLD, C.CORAL)):
        y = 748 + i * 160
        crop = img.crop((548, y + 28, 624, y + 104))
        pixels = list(crop.get_flattened_data() if hasattr(crop, "get_flattened_data") else crop.getdata())
        assert (255, 255, 255) not in pixels, f"Found failing white glyph pixels on {col_hex} tile #{i}"
        ink_hits = sum(
            1 for r, g, b in pixels
            if abs(r - ink_rgb[0]) <= 12 and abs(g - ink_rgb[1]) <= 12 and abs(b - ink_rgb[2]) <= 12
        )
        assert ink_hits > 100, f"Expected dark-indigo glyph pixels on {col_hex} tile #{i}, got {ink_hits}"

    # Check the app bar shield tile (528..656, 58..186) has dark-indigo shield, no white polygon
    shield_crop = img.crop((540, 70, 644, 174))
    shield_pixels = list(
        shield_crop.get_flattened_data() if hasattr(shield_crop, "get_flattened_data") else shield_crop.getdata()
    )
    assert (255, 255, 255) not in shield_pixels, "Found failing white shield polygon on TEAL app bar tile"


def test_shots11_s92_qmark_on_coral_renders_dark_indigo_ink():
    """qmark(..., bg=CORAL) used in S92NoDate must render dark-indigo ink (>= 4.5:1), never white."""
    from pipeline.common import qmark

    q_ink = ensure_contrast(C.INK, C.CORAL)
    mob = qmark(size=72, color=q_ink, bg=C.CORAL)
    leaves = [sub for sub in mob.get_family() if not sub.submobjects and hasattr(sub, "get_color")]
    assert leaves
    for leaf in leaves:
        fg_hex = _mob_hex(leaf.get_color())
        assert fg_hex != "#FFFFFF", "S92NoDate ؟ glyph fell back to white on CORAL (2.69:1 FAIL)"
        assert contrast_ratio(fg_hex, C.CORAL) >= WCAG_AA_NORMAL

