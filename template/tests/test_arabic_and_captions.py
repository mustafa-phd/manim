"""Domain unit tests for template Arabic RTL typography, WCAG single-source math, and Netflix Arabic captions."""
from __future__ import annotations

import ast
import importlib.util
import json
import sys
import types
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = TEMPLATE_ROOT.parent
BRAND_DIR = TEMPLATE_ROOT / "brand"
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(REPO_ROOT) in sys.path:
    sys.path.remove(str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT))
for _p in (TEMPLATE_ROOT, SCRIPTS_DIR, BRAND_DIR):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

import captions  # noqa: E402
import layout_lint  # noqa: E402
import theme  # noqa: E402


def _load_fresh(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


canonical_ar = _load_fresh("template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
scripts_ar = _load_fresh("template_scripts_arabic_text", SCRIPTS_DIR / "arabic_text.py")


# ---------------------------------------------------------------------------
# 1. Arabic RTL Preparation, No WriteRTL & WCAG Single Source of Truth
# ---------------------------------------------------------------------------

def test_no_write_rtl_in_template_code():
    """Buggy WriteRTL / write_rtl must be completely removed from template Python code."""
    for mod in (canonical_ar, scripts_ar):
        assert not hasattr(mod, "WriteRTL")
        assert not hasattr(mod, "write_rtl")
        assert hasattr(mod, "RevealRTL")
        assert hasattr(mod, "reveal_rtl")
        assert hasattr(mod, "PopIn")
        assert hasattr(mod, "pop_in")

    for py_file in TEMPLATE_ROOT.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        src = py_file.read_text(encoding="utf-8")
        code_lines = [
            ln for ln in src.splitlines()
            if not ln.lstrip().startswith("#") and "removed" not in ln.lower() and "replaces" not in ln.lower()
        ]
        joined = "\n".join(code_lines)
        assert "class WriteRTL" not in joined, f"WriteRTL class found in {py_file}"
        assert "def write_rtl" not in joined, f"write_rtl def found in {py_file}"
        assert "write_rtl(" not in joined, f"write_rtl() call found in {py_file}"


def test_arabic_text_preparation_bidi_and_wcag():
    prepared = canonical_ar.prepare_arabic_text("إِنَّ الأَليافَ... هل؟ 50%", allow_latin=True)
    assert "إن" in prepared
    assert "…" in prepared
    assert "؟" in prepared
    assert "٪" in prepared
    assert f"{canonical_ar.LRI}50{canonical_ar.PDI}" in prepared
    assert prepared.startswith(canonical_ar.RLM)

    with pytest.raises(ValueError):
        canonical_ar.prepare_arabic_text("سرعة 4K")

    assert canonical_ar.wcag_ok("#FFFFFF", "#12002B") is True
    assert canonical_ar.wcag_ok("#241047", "#12002B") is False
    fixed = canonical_ar.ensure_contrast("#241047", "#12002B")
    assert canonical_ar.wcag_ok(fixed, "#12002B") is True
    assert canonical_ar.best_text_color("#FFFFFF") == "#0B0120"


def test_wcag_helpers_single_source_of_truth_no_duplicate_math():
    wcag_names = ("_lin", "luminance", "contrast_ratio", "wcag_ok", "best_text_color", "ensure_contrast")
    for fn_name in wcag_names:
        assert getattr(canonical_ar, fn_name) is getattr(theme, fn_name), (
            f"{canonical_ar.__name__}.{fn_name} must be re-exported directly from template/brand/theme.py"
        )

    rel_path = TEMPLATE_ROOT / "arabic_text.py"
    tree = ast.parse(rel_path.read_text(encoding="utf-8"), filename=str(rel_path))
    defined = {node.name for node in ast.walk(tree) if isinstance(node, ast.FunctionDef)}
    dupes = defined.intersection(wcag_names)
    assert not dupes, f"{rel_path.name} still defines duplicated WCAG helpers: {sorted(dupes)}"


def test_layout_lint_uses_wcag_22_srgb_threshold_0_04045():
    src = (SCRIPTS_DIR / "layout_lint.py").read_text(encoding="utf-8")
    assert "0.04045" in src
    assert "0.03928" not in src
    assert layout_lint._lum("#000000") == pytest.approx(0.0)
    assert layout_lint._lum("#FFFFFF") == pytest.approx(1.0)
    for hx in ("#0A0A0A", "#0B0B0B", "#12002B", "#241047", "#56B4E9", "#E69F00"):
        assert layout_lint._lum(hx) == pytest.approx(theme.luminance(hx), rel=1e-9, abs=1e-12)


# ---------------------------------------------------------------------------
# 2. Kaf-Hamza Nesting & Zero Text()/DecimalNumber() in Brand Components
# ---------------------------------------------------------------------------

class _ColView:
    def __init__(self, rows: list[list[float]], col: int):
        self._rows = rows
        self._col = col

    def min(self) -> float:
        return min(r[self._col] for r in self._rows)

    def max(self) -> float:
        return max(r[self._col] for r in self._rows)


class _MutableColView(_ColView):
    def __iadd__(self, delta: float):
        for r in self._rows:
            r[self._col] += delta
        return self


class _MutablePoints2D:
    """Minimal pure-Python 2D points container supporting numpy-like slicing used by _nest_kaf_hamza."""

    def __init__(self, rows: list[list[float]]):
        self._rows = [list(r) for r in rows]

    def __len__(self) -> int:
        return len(self._rows)

    def copy(self) -> "_MutablePoints2D":
        return _MutablePoints2D(self._rows)

    def __getitem__(self, key):
        row_sel, col = key
        if isinstance(row_sel, slice):
            return _MutableColView(self._rows[row_sel], col)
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
    assert canonical_ar._KAF_HAMZA_DX_EM == pytest.approx(0.030)
    assert canonical_ar._KAF_HAMZA_DY_EM == pytest.approx(-0.090)

    src = (TEMPLATE_ROOT / "arabic_text.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    ar_fn = next(n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef) and n.name == "ar")
    called = {
        n.func.id
        for n in ast.walk(ar_fn)
        if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
    }
    if "_nest_kaf_hamza" not in called:
        assert "_canonical_ar" in called
        comp_src = (TEMPLATE_ROOT.parent / "components" / "arabic.py").read_text(encoding="utf-8")
        comp_tree = ast.parse(comp_src)
        comp_ar_fn = next(n for n in ast.walk(comp_tree) if isinstance(n, ast.FunctionDef) and n.name == "ar")
        comp_called = {
            n.func.id
            for n in ast.walk(comp_ar_fn)
            if isinstance(n, ast.Call) and isinstance(n.func, ast.Name)
        }
        assert "_nest_kaf_hamza" in comp_called

    kaf_glyph = _MockGlyph([
        (0.00, 0.80, 0.00, 0.76),
        (0.235, 0.445, 0.32, 0.53),
    ])
    counter_glyph = _MockGlyph([
        (0.00, 0.45, 0.00, 0.45),
        (0.12, 0.30, 0.12, 0.30),
    ])
    mob = types.SimpleNamespace(submobjects=[kaf_glyph, counter_glyph], _nested={})

    canonical_ar._nest_kaf_hamza(mob, 72.0)

    assert (0, 1) in mob._nested
    dx, dy = mob._nested[(0, 1)]
    assert dx == pytest.approx(0.030)
    assert dy == pytest.approx(-0.090)
    assert (1, 1) not in mob._nested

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

    comp = _load_fresh("_domain_components", BRAND_DIR / "components.py")
    three_d = _load_fresh("_domain_three_d", BRAND_DIR / "three_d.py")

    pct = comp.pct_num("94%")
    assert pct[1].font == "Noto Kufi Arabic"
    assert pct[1].text == "94"

    _grp, counter = comp.big_number(12.5, "معدل النمو", decimals=1, suffix="x")
    assert counter.font == "Noto Kufi Arabic"
    assert counter.text == "12.5"

    num = three_d._numeric_label("2026", font_size=40, color="#FFFFFF", is_percent=False)
    assert num.font == "Noto Kufi Arabic"

    assert any(txt == "94" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "12.5" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "x" and meta["allow_latin"] is True for txt, meta in calls)
    assert any(txt == "2026" and meta["allow_latin"] is True for txt, meta in calls)


# ---------------------------------------------------------------------------
# 3. Netflix Arabic Captions (RTL marks, CPS/CPL, VTT headers, NO_LINE_END)
# ---------------------------------------------------------------------------

def test_rtl_marks_injection_and_mixed_ltr_isolation():
    line = "سرعة الإنترنت تصل إلى 100Mbps في 2026."
    marked = captions.apply_rtl_marks(line)
    assert marked.startswith(captions.RLM)
    assert f"{captions.LRI}100Mbps{captions.PDI}" in marked
    assert f"{captions.LRI}2026{captions.PDI}" in marked
    assert marked.endswith(captions.RLM)
    assert captions.has_valid_rtl_marks(marked) is True
    assert captions.apply_rtl_marks(marked) == marked
    assert captions.visible_len(marked) == len(line)


def test_validate_rejects_missing_rtl_marks():
    cues = [{"start": 0.0, "end": 2.0, "lines": ["سرعة الإنترنت في العراق"]}]
    problems = captions.validate(cues, require_rtl_marks=True)
    assert any("RTL" in reason for _, reason in problems)


def test_strict_20_cps_validation():
    text_21 = "الكابل الضوئي سريع جدا"
    cues_fast = [{"start": 0.0, "end": 1.0, "lines": [captions.apply_rtl_marks(text_21)]}]
    problems = captions.validate(cues_fast, max_cps=20.0)
    assert any("cps" in reason.lower() for _, reason in problems)

    cues_ok = [{"start": 0.0, "end": 1.2, "lines": [captions.apply_rtl_marks(text_21)]}]
    assert captions.validate(cues_ok, max_cps=20.0) == []


def test_build_cues_splits_fast_and_long_arabic_sentences_cleanly():
    words_raw = [
        ("الكابل", 0.00, 0.18),
        ("الضوئي", 0.19, 0.36),
        ("ينقل", 0.37, 0.50),
        ("البيانات", 0.51, 0.70),
        ("بسرعة", 0.71, 0.90),
        ("فائقة", 0.91, 1.10),
        ("عبر", 1.11, 1.22),
        ("ألياف", 1.23, 1.40),
        ("زجاجية", 1.41, 1.62),
        ("رقيقة", 1.63, 1.82),
        ("جدا.", 1.83, 2.00),
        ("تصل", 4.50, 4.75),
        ("السرعة", 4.76, 5.05),
        ("إلى", 5.06, 5.20),
        ("4K60", 5.21, 5.55),
        ("بثبات.", 5.56, 5.95),
    ]
    words = [{"word": w, "start": s, "end": e} for w, s, e in words_raw]
    cues = captions.build_cues(words, max_cpl=42, max_cps=20.0)

    assert len(cues) >= 2
    problems = captions.validate(cues, max_cpl=42, max_cps=20.0, require_rtl_marks=True)
    assert problems == [], f"Unexpected caption violations: {problems}"

    reconstructed = " ".join(
        captions.strip_bidi_controls(line) for c in cues for line in c["lines"]
    ).split()
    expected = [w for w, _, _ in words_raw]
    assert reconstructed == expected


def test_validate_detects_overlaps_gaps_and_line_limits():
    line = captions.apply_rtl_marks("مرحبا بكم في الحلقة")
    cues = [
        {"start": 0.0, "end": 1.5, "lines": [line, line, line]},
        {"start": 1.4, "end": 3.0, "lines": [line]},
    ]
    problems = captions.validate(cues)
    reasons = [r for _, r in problems]
    assert any("more than 2 lines" in r for r in reasons)
    assert any("overlap" in r for r in reasons)


def test_srt_vtt_roundtrip_and_cli_validate_exit_codes(tmp_path):
    words = [
        {"word": "سرعة", "start": 0.2, "end": 0.6},
        {"word": "الإنترنت", "start": 0.65, "end": 1.1},
        {"word": "في", "start": 1.15, "end": 1.35},
        {"word": "العراق.", "start": 1.4, "end": 1.9},
    ]
    words_file = tmp_path / "words.json"
    srt_file = tmp_path / "out.ar.srt"
    vtt_file = tmp_path / "out.ar.vtt"
    words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    with pytest.raises(SystemExit) as exc_ok:
        captions.main(["--words", str(words_file), "--srt", str(srt_file), "--vtt", str(vtt_file)])
    assert exc_ok.value.code == 0
    assert srt_file.exists() and vtt_file.exists()

    for f in (srt_file, vtt_file):
        with pytest.raises(SystemExit) as exc_val:
            captions.main(["--validate", str(f)])
        assert exc_val.value.code == 0

    bad_srt = tmp_path / "bad.ar.srt"
    bad_srt.write_text(
        "1\n00:00:00,000 --> 00:00:00,500\nهذا السطر سريع جدا ويتجاوز عشرين حرفا في الثانية\n",
        encoding="utf-8",
    )
    with pytest.raises(SystemExit) as exc_bad:
        captions.main(["--validate", str(bad_srt)])
    assert exc_bad.value.code == 1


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
    assert captions.apply_rtl_marks(marked) == marked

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

    bad_vtt = tmp_path / "bad_end.ar.vtt"
    captions.write_vtt(
        [{"start": 0.0, "end": 2.5, "lines": [captions.apply_rtl_marks("هذه الشبكة تعمل في")]}],
        bad_vtt,
    )
    with pytest.raises(SystemExit) as exc:
        captions.main(["--validate", str(bad_vtt)])
    assert exc.value.code == 1
