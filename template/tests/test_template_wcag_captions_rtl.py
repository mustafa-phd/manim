"""Wave 7A regression suite: WCAG single source of truth, captions, RTL typography, and PEP 585 typing.

Verifies every root-level invariant inside ``template/``:
  1. Single-source-of-truth WCAG helpers imported/re-exported from ``template/brand/theme.py``
     with zero duplicated math in ``template/arabic_text.py`` and ``template/theme_vertical.py``,
     and zero duplicated 24-pair WCAG loop in ``template/theme_vertical.py``.
  2. Exact WCAG 2.2 sRGB linearization threshold ``0.04045`` in ``template/scripts/layout_lint.py``.
  3. WebVTT ``Kind: captions`` / ``Language:`` headers, leading ``%``/``$`` BiDi isolation in
     ``_LTR_RUN_RE``, and ``NO_LINE_END`` enforcement in ``template/scripts/captions.py``.
  4. Shorts burn-in caption box opacity ``>= 0.85`` and ``>= 4.5:1`` WCAG 2.2 AA contrast in
     ``template/scripts/short_captions.py``.
  5. Kaf-hamza nesting in ``template/arabic_text.py`` and zero ``Text()`` / ``DecimalNumber()``
     in ``template/brand/components.py`` and ``template/brand/three_d.py`` (strict Noto Kufi Arabic).
  6. PEP 585 ``collections.abc`` typing in ``template/scripts/mp4_atoms.py`` and
     ``template/scripts/preflight.py``, plus explicit ``timeout=`` on subprocess calls.
"""
from __future__ import annotations

import ast
import importlib.util
import re
import sys
import types
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = TEMPLATE_ROOT / "brand"
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
for _p in (TEMPLATE_ROOT, BRAND_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import captions  # noqa: E402
import layout_lint  # noqa: E402
import short_captions  # noqa: E402
import theme  # noqa: E402
import theme_vertical  # noqa: E402


def _load_fresh(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


template_ar = _load_fresh("_wave7a_template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")


# ---------------------------------------------------------------------------
# 1. WCAG Single Source of Truth & Layout Lint 0.04045 Threshold
# ---------------------------------------------------------------------------

def test_wcag_helpers_single_source_of_truth_no_duplicate_math():
    wcag_names = ("_lin", "luminance", "contrast_ratio", "wcag_ok", "best_text_color", "ensure_contrast")
    for mod in (template_ar, theme_vertical):
        for fn_name in wcag_names:
            assert getattr(mod, fn_name) is getattr(theme, fn_name), (
                f"{mod.__name__}.{fn_name} must be re-exported directly from template/brand/theme.py"
            )

    # AST verification: zero duplicate WCAG helper function definitions
    for rel_path in (TEMPLATE_ROOT / "arabic_text.py", TEMPLATE_ROOT / "theme_vertical.py"):
        tree = ast.parse(rel_path.read_text(encoding="utf-8"), filename=str(rel_path))
        defined = {
            node.name
            for node in ast.walk(tree)
            if isinstance(node, ast.FunctionDef)
        }
        dupes = defined.intersection(wcag_names)
        assert not dupes, f"{rel_path.name} still defines duplicated WCAG helpers: {sorted(dupes)}"


def test_theme_vertical_delegates_to_validate_palette_without_duplicate_24_pair_loop(monkeypatch):
    src = (TEMPLATE_ROOT / "theme_vertical.py").read_text(encoding="utf-8")
    assert '("TEXT", "BG", False)' not in src, "Duplicated 24-pair WCAG tuple list must be removed"
    assert "validate_palette" in src

    # Valid vertical theme passes
    theme_vertical.validate_vertical_theme()

    # Failing contrast token is caught via delegated validate_palette()
    monkeypatch.setattr(theme_vertical.C_VERTICAL, "BAD", "#12002B")
    with pytest.raises(ValueError, match="BAD on BG"):
        theme_vertical.validate_vertical_theme()


def test_layout_lint_uses_wcag_22_srgb_threshold_0_04045():
    src = (SCRIPTS_DIR / "layout_lint.py").read_text(encoding="utf-8")
    assert "0.04045" in src
    assert "0.03928" not in src
    assert layout_lint._lum("#000000") == pytest.approx(0.0)
    assert layout_lint._lum("#FFFFFF") == pytest.approx(1.0)
    for hx in ("#0A0A0A", "#0B0B0B", "#12002B", "#241047", "#56B4E9", "#E69F00"):
        assert layout_lint._lum(hx) == pytest.approx(theme.luminance(hx), rel=1e-9, abs=1e-12)


# ---------------------------------------------------------------------------
# 2. Captions: VTT Headers, _LTR_RUN_RE Leading %/$, NO_LINE_END & Shorts Box Opacity
# ---------------------------------------------------------------------------

def test_write_vtt_emits_kind_and_configurable_language_headers(tmp_path):
    cues = [{"start": 0.0, "end": 2.0, "lines": [captions.apply_rtl_marks("مرحباً بكم في الحلقة.")]}]

    ar_vtt = tmp_path / "out.ar.vtt"
    captions.write_vtt(cues, ar_vtt)
    ar_lines = ar_vtt.read_text(encoding="utf-8").splitlines()
    assert ar_lines[0] == "WEBVTT"
    assert ar_lines[1] == "Kind: captions"
    assert ar_lines[2] == "Language: ar"
    assert len(captions.parse_subtitles(ar_vtt.read_text(encoding="utf-8"))) == 1

    en_vtt = tmp_path / "out.en.vtt"
    captions.write_vtt(cues, en_vtt, language="en")
    en_lines = en_vtt.read_text(encoding="utf-8").splitlines()
    assert en_lines[0] == "WEBVTT"
    assert en_lines[1] == "Kind: captions"
    assert en_lines[2] == "Language: en"


@pytest.mark.parametrize(
    ("raw_line", "expected_isolated"),
    [
        ("التكلفة $100 مليون", "$100"),
        ("ارتفعت النسبة %94 هذا العام", "%94"),
        ("ارتفعت النسبة 94% هذا العام", "94%"),
        ("السعر $12.50 في السوق", "$12.50"),
        ("بسرعة 100Mbps ثابتة", "100Mbps"),
    ],
)
def test_ltr_run_re_keeps_leading_percent_and_dollar_inside_bidi_isolates(raw_line, expected_isolated):
    marked = captions.apply_rtl_marks(raw_line)
    assert f"{captions.LRI}{expected_isolated}{captions.PDI}" in marked
    assert captions.has_valid_rtl_marks(marked) is True
    # Idempotent
    assert captions.apply_rtl_marks(marked) == marked

    # Detached leading $ or % outside LRI must be rejected by has_valid_rtl_marks
    unisolated = f"{captions.RLM}{raw_line}"
    assert captions.has_valid_rtl_marks(unisolated) is False


def test_validate_enforces_no_line_end_on_arabic_function_words(tmp_path):
    for banned_word in ("في", "على", "من", "عن", "إلى"):
        bad_line = captions.apply_rtl_marks(f"نسبة النمو في العراق {banned_word}")
        bad_cues = [{"start": 0.0, "end": 2.5, "lines": [bad_line]}]
        problems = captions.validate(bad_cues)
        assert any("function word" in reason for _, reason in problems), (
            f"validate() must reject Arabic line ending on {banned_word!r}"
        )

    good_line = captions.apply_rtl_marks("نسبة النمو في العراق مرتفعة")
    good_cues = [{"start": 0.0, "end": 2.5, "lines": [good_line]}]
    assert captions.validate(good_cues) == []

    # CLI --validate must also exit non-zero on NO_LINE_END violation
    bad_vtt = tmp_path / "bad_end.ar.vtt"
    captions.write_vtt(
        [{"start": 0.0, "end": 2.5, "lines": [captions.apply_rtl_marks("هذه الشبكة تعمل في")]}],
        bad_vtt,
    )
    with pytest.raises(SystemExit) as exc:
        captions.main(["--validate", str(bad_vtt)])
    assert exc.value.code == 1


def _blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    f = [int(fg_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    b = [int(bg_hex.lstrip("#")[i : i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(alpha * x + (1.0 - alpha) * y):02X}" for x, y in zip(f, b))


def test_short_captions_burn_in_box_opacity_and_wcag_aa_contrast():
    cmd = short_captions.build_burn_captions_cmd("in.mp4", "subs.ar.srt", "out.mp4")
    vf = cmd[cmd.index("-vf") + 1]
    assert "FontName=Noto Kufi Arabic" in vf

    m = re.search(r"BackColour=&H([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})([0-9A-Fa-f]{2})", vf)
    assert m is not None, f"BackColour not found in FFmpeg style: {vf}"
    aa, bb, gg, rr = (int(g, 16) for g in m.groups())
    opacity = 1.0 - (aa / 255.0)
    assert opacity >= 0.85, f"Caption box opacity {opacity:.3f} < 0.85"

    box_hex = f"#{rr:02X}{gg:02X}{bb:02X}"
    # Worst-case white video background behind semi-opaque caption box must still pass >= 4.5:1
    worst_case_bg = _blend_hex(box_hex, "#FFFFFF", opacity)
    ratio = theme.contrast_ratio("#FFFFFF", worst_case_bg)
    assert ratio >= 4.5, f"White text on caption box over white video = {ratio:.2f}:1 (< 4.5:1)"

    with pytest.raises(ValueError, match="Noto Kufi Arabic"):
        short_captions.build_burn_captions_cmd("in.mp4", "subs.ar.srt", "out.mp4", font_name="NonCanonicalFont")


# ---------------------------------------------------------------------------
# 3. RTL Typography: Kaf-Hamza Nesting & Zero Text()/DecimalNumber() in Brand Components
# ---------------------------------------------------------------------------

class _ColView:
    def __init__(self, rows: list[list[float]], col: int):
        self._rows = rows
        self._col = col

    def min(self) -> float:
        return min(r[self._col] for r in self._rows)

    def max(self) -> float:
        return max(r[self._col] for r in self._rows)


class _Points2D:
    """Minimal pure-Python 2D points container supporting numpy-like slicing used by _nest_kaf_hamza."""

    def __init__(self, rows: list[list[float]]):
        self._rows = [list(r) for r in rows]

    def __len__(self) -> int:
        return len(self._rows)

    def copy(self) -> "_Points2D":
        return _Points2D(self._rows)

    def __getitem__(self, key):
        row_sel, col = key
        if isinstance(row_sel, slice):
            return _ColView(self._rows[row_sel], col)
        return self._rows[row_sel][col]

    def __setitem__(self, key, value):
        row_sel, col = key
        if isinstance(row_sel, slice):
            if isinstance(value, _ColView):
                return
            for r in self._rows[row_sel]:
                r[col] = value
        else:
            self._rows[row_sel][col] = value

    def add_col(self, sl: slice, col: int, delta: float):
        for r in self._rows[sl]:
            r[col] += delta


class _MutableColView(_ColView):
    def __iadd__(self, delta: float):
        for r in self._rows:
            r[self._col] += delta
        return self


class _MutablePoints2D(_Points2D):
    def copy(self) -> "_MutablePoints2D":
        return _MutablePoints2D(self._rows)

    def __getitem__(self, key):
        row_sel, col = key
        if isinstance(row_sel, slice):
            return _MutableColView(self._rows[row_sel], col)
        return self._rows[row_sel][col]


def _box_points(x0: float, x1: float, y0: float, y1: float) -> list[list[float]]:
    return [[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]


class _MockGlyph:
    def __init__(self, sub_boxes: list[tuple[float, float, float, float]]):
        self._sub_lens = [4] * len(sub_boxes)
        rows = [pt for box in sub_boxes for pt in _box_points(*box)]
        self.points = _MutablePoints2D(rows)

    def get_subpaths(self):
        out = []
        cursor = 0
        for ln in self._sub_lens:
            out.append(_MutablePoints2D(self.points._rows[cursor : cursor + ln]))
            cursor += ln
        return out

    def set_points(self, pts):
        self.points = pts


def test_kaf_hamza_nesting_in_template_arabic_text():
    assert template_ar._KAF_HAMZA_DX_EM == pytest.approx(0.030)
    assert template_ar._KAF_HAMZA_DY_EM == pytest.approx(-0.090)

    # AST check: ar() invokes _nest_kaf_hamza
    src = (TEMPLATE_ROOT / "arabic_text.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    ar_fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "ar")
    called = {
        n.func.id
        for n in ast.walk(ar_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    assert "_nest_kaf_hamza" in called

    # Synthetic connected final kaf at size=72 (1 em = 1.0):
    # body: width 0.80, height 0.76 (x in [0.0, 0.80], y in [0.0, 0.76])
    # inner hamza: width 0.21, height 0.21, top clearance 0.23, bottom clearance 0.32, rel_x = -0.06
    kaf_glyph = _MockGlyph([
        (0.00, 0.80, 0.00, 0.76),
        (0.235, 0.445, 0.32, 0.53),
    ])
    # Non-kaf counter glyph (smaller body: width 0.45, height 0.45) must NOT be shifted
    counter_glyph = _MockGlyph([
        (0.00, 0.45, 0.00, 0.45),
        (0.12, 0.30, 0.12, 0.30),
    ])
    mob = types.SimpleNamespace(submobjects=[kaf_glyph, counter_glyph], _nested={})

    template_ar._nest_kaf_hamza(mob, 72.0)

    assert (0, 1) in mob._nested
    dx, dy = mob._nested[(0, 1)]
    assert dx == pytest.approx(0.030)
    assert dy == pytest.approx(-0.090)
    assert (1, 1) not in mob._nested

    # Verify kaf inner hamza subpath actually moved
    moved_sub = kaf_glyph.get_subpaths()[1]
    assert moved_sub[:, 0].min() == pytest.approx(0.235 + 0.030)
    assert moved_sub[:, 1].min() == pytest.approx(0.32 - 0.090)


def test_zero_text_or_decimal_number_in_template_brand_components_and_three_d():
    banned_ctors = {"Text", "DecimalNumber"}
    for path in (BRAND_DIR / "components.py", BRAND_DIR / "three_d.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "manim":
                imported = {alias.name for alias in node.names}
                assert not (imported & banned_ctors), f"{path.name} still imports {imported & banned_ctors}"
            if isinstance(node, ast.Call):
                fn = node.func
                name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else "")
                assert name not in banned_ctors, f"{path.name}:{node.lineno} calls banned {name}()"


def test_components_and_three_d_numeric_helpers_use_ar_with_strict_kufi(monkeypatch):
    calls: list[tuple[str, dict]] = []

    class _Mob:
        def __init__(self, width=1.0, height=0.5, **kw):
            self._w, self._h = float(width), float(height)
            self._cx = self._cy = 0.0
            self.submobjects = []
            for k, v in kw.items():
                setattr(self, k, v)

        @property
        def width(self):
            return self._w

        @property
        def height(self):
            return self._h

        def get_left(self):
            return [self._cx - self._w / 2.0, self._cy, 0.0]

        def get_right(self):
            return [self._cx + self._w / 2.0, self._cy, 0.0]

        def get_bottom(self):
            return [self._cx, self._cy - self._h / 2.0, 0.0]

        def get_top(self):
            return [self._cx, self._cy + self._h / 2.0, 0.0]

        def move_to(self, pt):
            self._cx, self._cy = float(pt[0]), float(pt[1])
            return self

        def align_to(self, pt, direction):
            return self

    class _VGroup(_Mob):
        def __init__(self, *mobs):
            super().__init__()
            self.submobjects = list(mobs)

        def __getitem__(self, idx):
            return self.submobjects[idx]

        def arrange(self, *_a, **_kw):
            return self

    fake_manim = types.ModuleType("manim")
    fake_manim.DOWN = (0, -1, 0)
    fake_manim.LEFT = (-1, 0, 0)
    fake_manim.RIGHT = (1, 0, 0)
    fake_manim.UP = (0, 1, 0)
    fake_manim.Circle = lambda **_kw: _Mob(0.2, 0.2)
    fake_manim.Line = lambda *_a, **_kw: _Mob(0.4, 0.4)
    fake_manim.Rectangle = lambda **_kw: _Mob(1.0, 0.5)
    fake_manim.RoundedRectangle = lambda **_kw: _Mob(1.0, 0.5)
    fake_manim.VGroup = _VGroup

    fake_ar = types.ModuleType("arabic_text")
    fake_ar.AR_FONT = "Noto Kufi Arabic"

    def _stub_ar(text, size=36, color="#FFFFFF", allow_latin=False, **kw):
        calls.append((str(text), {"size": size, "color": color, "allow_latin": allow_latin, **kw}))
        return _Mob(width=1.0, height=0.5, font="Noto Kufi Arabic", source_text=str(text))

    fake_ar.ar = _stub_ar

    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    monkeypatch.setitem(sys.modules, "arabic_text", fake_ar)

    comp = _load_fresh("_wave7a_components", BRAND_DIR / "components.py")
    three_d = _load_fresh("_wave7a_three_d", BRAND_DIR / "three_d.py")

    pct = comp.pct_num("94%")
    assert pct[1].font == "Noto Kufi Arabic"
    assert pct[1].text == "94"

    _grp, counter = comp.big_number(12.5, "معدل النمو", decimals=1, suffix="x")
    assert counter.font == "Noto Kufi Arabic"
    assert counter.text == "12.5"

    num = three_d._numeric_label("2026", font_size=40, color="#FFFFFF", is_percent=False)
    assert num.font == "Noto Kufi Arabic"

    # Confirm every numeric/suffix call went through ar(..., allow_latin=True)
    assert any(txt == "94" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "12.5" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "x" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "2026" and meta["allow_latin"] is True for txt, meta in calls)


# ---------------------------------------------------------------------------
# 4. PEP 585 collections.abc Typing & Subprocess Timeouts
# ---------------------------------------------------------------------------

def test_pep585_collections_abc_imports_in_mp4_atoms_and_preflight():
    expectations = {
        SCRIPTS_DIR / "mp4_atoms.py": "Iterator",
        SCRIPTS_DIR / "preflight.py": "Callable",
    }
    for path, sym in expectations.items():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        from_abc = set()
        from_typing = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                if node.module == "collections.abc":
                    from_abc.update(a.name for a in node.names)
                elif node.module == "typing":
                    from_typing.update(a.name for a in node.names)
        assert sym in from_abc, f"{path.name} must import {sym} from collections.abc"
        assert sym not in from_typing, f"{path.name} must not import {sym} from typing"


def test_subprocess_calls_in_short_captions_and_preflight_enforce_timeout():
    for path in (SCRIPTS_DIR / "short_captions.py", SCRIPTS_DIR / "preflight.py"):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        found = 0
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "subprocess"
                and func.attr in {"run", "check_output", "check_call", "call"}
            ):
                found += 1
                kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
                assert "timeout" in kw_names, f"{path.name}:{node.lineno} missing explicit timeout="
        assert found >= 1
