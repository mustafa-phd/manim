"""Consolidated domain unit tests for template Arabic RTL, captions, MP4 atoms, audio/QC, and 4K thumbnails."""
from __future__ import annotations

import ast
import importlib.util
import io
import json
import os
import struct
import subprocess
import sys
import time
import types
from pathlib import Path
from types import SimpleNamespace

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
import finalize  # noqa: E402
import layout_lint  # noqa: E402
from pipeline import qc_core as mp4_atoms  # noqa: E402
import qc  # noqa: E402
import theme  # noqa: E402
import thumbnails  # noqa: E402


def _load_fresh(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


canonical_ar = _load_fresh("template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
assert not (SCRIPTS_DIR / "arabic_text.py").exists(), "Duplicate template/scripts/arabic_text.py must stay removed"


# ---------------------------------------------------------------------------
# 1. Arabic RTL Preparation, No WriteRTL & WCAG Single Source of Truth
# ---------------------------------------------------------------------------

def test_no_write_rtl_in_template_code():
    """Buggy WriteRTL / write_rtl must be completely removed from template Python code."""
    for mod in (canonical_ar,):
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

    def copy(self) -> _MutablePoints2D:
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


# ---------------------------------------------------------------------------
# 1. Streaming MP4 Atom Inspection (faststart, elst, 64-bit largesize, O(1) RAM)
# ---------------------------------------------------------------------------

def _box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def _large_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4sQ", 1, box_type, 16 + len(payload)) + payload


def _eof_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 0, box_type) + payload


class _VirtualSparseStream:
    """Seekable binary stream simulating a multi-GB MP4 file while tracking exact bytes read."""

    def __init__(self, segments: list[tuple[int, bytes]], total_size: int):
        self._segments = segments
        self._size = total_size
        self._pos = 0
        self.total_bytes_read = 0
        self.max_single_read = 0

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self._pos = offset
        elif whence == io.SEEK_CUR:
            self._pos += offset
        elif whence == io.SEEK_END:
            self._pos = self._size + offset
        return self._pos

    def tell(self) -> int:
        return self._pos

    def read(self, n: int = -1) -> bytes:
        if n < 0:
            raise AssertionError("Unbounded read() attempted on multi-GB MP4 stream!")
        if self._pos >= self._size:
            return b""
        n = min(n, self._size - self._pos)
        self.total_bytes_read += n
        self.max_single_read = max(self.max_single_read, n)
        out = bytearray(n)
        for seg_start, seg_data in self._segments:
            seg_end = seg_start + len(seg_data)
            ov_start = max(self._pos, seg_start)
            ov_end = min(self._pos + n, seg_end)
            if ov_start < ov_end:
                out[ov_start - self._pos : ov_end - self._pos] = seg_data[ov_start - seg_start : ov_end - seg_start]
        self._pos += n
        return bytes(out)


def test_mp4_moov_before_mdat_faststart(tmp_path):
    ftyp = _box(b"ftyp", b"isom\x00\x00\x02\x00isom")
    moov = _box(b"moov", _box(b"mvhd", b"\x00" * 16))
    mdat = _box(b"mdat", b"video-payload-with-elst-bytes-inside")
    p = tmp_path / "faststart.mp4"
    p.write_bytes(ftyp + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["moov_offset"] < res["mdat_offset"]
    assert qc.mp4_facts(p) == {"edit_list": False, "fast_start": True}


def test_mp4_mdat_before_moov_not_faststart(tmp_path):
    ftyp = _box(b"ftyp", b"isom\x00\x00\x02\x00")
    mdat = _box(b"mdat", b"\x00" * 64)
    moov = _box(b"moov", _box(b"mvhd", b"\x00" * 16))
    p = tmp_path / "slowstart.mp4"
    p.write_bytes(ftyp + mdat + moov)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is False
    assert res["mdat_offset"] < res["moov_offset"]
    assert res["edit_list"] is False


def test_mp4_detects_elst_inside_moov_trak_edts(tmp_path):
    elst = _box(b"elst", b"\x00" * 12)
    edts = _box(b"edts", elst)
    trak = _box(b"trak", edts)
    moov = _box(b"moov", trak)
    mdat = _box(b"mdat", b"\x00" * 32)
    p = tmp_path / "with_elst.mp4"
    p.write_bytes(_box(b"ftyp", b"isom") + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["edit_list"] is True
    assert res["fast_start"] is True


def test_mp4_64bit_largesize_and_eof_box(tmp_path):
    ftyp = _box(b"ftyp", b"isom")
    moov = _large_box(b"moov", _box(b"mvhd", b"\x00" * 16))
    mdat = _eof_box(b"mdat", b"\x01\x02\x03\x04")
    p = tmp_path / "large64.mp4"
    p.write_bytes(ftyp + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["top_level_boxes"] == ["ftyp", "moov", "mdat"]


def test_mp4_streaming_does_not_load_multi_gb_file_into_ram():
    ftyp = _box(b"ftyp", b"isom")
    moov = _box(b"moov", _box(b"trak", _box(b"mdia", b"\x00" * 8)))
    mdat_size = 5 * 1024**3
    mdat_header = struct.pack(">I4sQ", 1, b"mdat", mdat_size)

    moov_pos = len(ftyp)
    mdat_pos = moov_pos + len(moov)
    total_size = mdat_pos + mdat_size

    stream = _VirtualSparseStream(
        segments=[(0, ftyp), (moov_pos, moov), (mdat_pos, mdat_header)],
        total_size=total_size,
    )
    res = mp4_atoms.inspect_mp4_stream(stream)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["mdat_offset"] == mdat_pos
    assert stream.total_bytes_read < 256
    assert stream.max_single_read <= 8


def test_no_read_bytes_in_finalize_or_qc():
    assert "read_bytes(" not in (SCRIPTS_DIR / "finalize.py").read_text(encoding="utf-8")
    assert "read_bytes(" not in (SCRIPTS_DIR / "qc.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Float32 WAV Mastering, Strict True-Peak Ceiling & Template Makefile
# ---------------------------------------------------------------------------

def test_finalize_mix_and_normalise_use_float32_wav():
    mix_cmd = finalize.build_mix_cmd(
        voice="audio/narration.wav",
        sounds=[{"file": "sfx/pop.wav", "t": 1.25, "gain_db": -3}],
        music="audio/bed.wav",
        music_db=-26.0,
        dur=12.5,
        wav="mix.wav",
    )
    cmd_str = [str(x) for x in mix_cmd]
    assert "-c:a" in cmd_str
    assert cmd_str[cmd_str.index("-c:a") + 1] == "pcm_f32le"
    assert any("amix=inputs=3:normalize=0" in x for x in cmd_str)

    norm_cmd = finalize.build_normalise_pass2_cmd(
        src="mix.wav",
        dst="final.wav",
        lufs=-14.0,
        tp=-1.0,
        measured={
            "input_i": "-18.0",
            "input_tp": "-3.0",
            "input_lra": "6.0",
            "input_thresh": "-28.0",
            "target_offset": "0.5",
        },
    )
    norm_str = [str(x) for x in norm_cmd]
    assert "-c:a" in norm_str
    assert norm_str[norm_str.index("-c:a") + 1] == "pcm_f32le"


def test_strict_true_peak_ceiling_in_finalize_and_qc():
    assert finalize.check_true_peak(-1.0, -1.0) is True
    assert finalize.check_true_peak(-1.05, -1.0) is True
    assert finalize.check_true_peak(-0.99, -1.0) is False
    assert finalize.check_true_peak(-0.85, -1.0) is False

    ok_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -1.0}, "youtube")
    assert ok_issues == []

    exceed_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -0.95}, "youtube")
    assert len(exceed_issues) == 1
    assert exceed_issues[0][0] == "FAIL"
    assert "true peak" in exceed_issues[0][1].lower()

    atsc_exceed = qc.evaluate_loudness({"lufs": -24.0, "true_peak": -1.9}, "atsc")
    assert len(atsc_exceed) == 1
    assert atsc_exceed[0][0] == "FAIL"


def test_template_makefile_strict_qc_and_main_video_only():
    mk = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")

    for line in mk.splitlines():
        if "qc.py" in line:
            stripped = line.lstrip("\t ")
            assert not stripped.startswith("-"), f"QC exit code swallowed by leading '-': {line}"
            assert "|| true" not in line, f"QC exit code swallowed by '|| true': {line}"

    assert "FPS      ?= 60" in mk
    assert "final:" in mk
    assert "short:" not in mk
    assert "short-final:" not in mk
    assert "short-captions:" not in mk


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 2.3.1 Streaming RGB General + Saturated Red-Flash Detection
# ---------------------------------------------------------------------------

def _solid_rgb_frame(r: int, g: int, b: int, width: int = 20, height: int = 10) -> bytes:
    return bytes((r, g, b)) * (width * height)


def _patch_rgb_frame(
    bg_rgb: tuple[int, int, int],
    patch_rgb: tuple[int, int, int],
    patch_pixels: int,
    total_pixels: int = 200,
) -> bytes:
    return bytes(patch_rgb) * patch_pixels + bytes(bg_rgb) * (total_pixels - patch_pixels)


def test_flash_screener_safe_sequence():
    frames = (_solid_rgb_frame(18, 0, 43) for _ in range(24))
    res = qc.analyze_rgb_frames(frames, sample_fps=12)
    assert res["pass"] is True
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is True
    assert res["max_transitions_in_1s"] == 0
    assert res["frames_analyzed"] == 24


def test_flash_screener_detects_general_luminance_flash():
    seq = [
        _solid_rgb_frame(0, 0, 0) if i % 2 == 0 else _solid_rgb_frame(255, 255, 255)
        for i in range(12)
    ]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is False
    assert res["general_flash"]["pass"] is False
    assert res["general_flash"]["max_transitions_in_1s"] > 6
    assert res["red_flash"]["pass"] is True


def test_flash_screener_detects_isoluminant_saturated_red_flash():
    red = _solid_rgb_frame(255, 0, 0)
    iso_green = _solid_rgb_frame(0, 146, 0)
    seq = [red if i % 2 == 0 else iso_green for i in range(12)]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is False
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is False
    assert res["red_flash"]["max_transitions_in_1s"] > 6


def test_flash_screener_ignores_tiny_area_below_wcag_threshold():
    f_a = _patch_rgb_frame((18, 0, 43), (255, 0, 0), patch_pixels=2, total_pixels=200)
    f_b = _patch_rgb_frame((18, 0, 43), (0, 146, 0), patch_pixels=2, total_pixels=200)
    seq = [f_a if i % 2 == 0 else f_b for i in range(12)]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is True
    assert res["red_flash"]["pass"] is True


def test_qc_main_fails_hard_on_saturated_red_flash(tmp_path, monkeypatch):
    dummy_mp4 = tmp_path / "strobe_red.mp4"
    dummy_mp4.write_bytes(b"")
    out_json = tmp_path / "qc.json"
    out_md = tmp_path / "QC_REPORT.md"

    monkeypatch.setattr(
        qc,
        "probe",
        lambda _p: (
            {"format_name": "mp4", "duration": "4.0", "size": "500000", "bit_rate": "1000000"},
            {
                "codec_name": "h264",
                "profile": "High",
                "pix_fmt": "yuv420p",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "60/1",
                "duration": "4.0",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
            },
            {"codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": "4.0"},
        ),
    )
    monkeypatch.setattr(qc, "mp4_facts", lambda _p: {"edit_list": False, "fast_start": True})
    monkeypatch.setattr(qc, "loudness", lambda _p: {"lufs": -14.0, "lra": 4.0, "true_peak": -1.5})
    monkeypatch.setattr(qc, "detectors", lambda *_a: ([], [], []))
    monkeypatch.setattr(qc, "opening_frame_uniform", lambda _p: False)
    monkeypatch.setattr(
        qc,
        "flash_screen",
        lambda _p: {
            "max_transitions_in_1s": 10,
            "at": 0.5,
            "limit": 6,
            "pass": False,
            "frames_analyzed": 48,
            "sample_fps": 12,
            "general_flash": {
                "max_transitions_in_1s": 0,
                "max_flashes_in_1s": 0.0,
                "at": 0.0,
                "limit_transitions": 6,
                "limit_flashes": 3.0,
                "pass": True,
            },
            "red_flash": {
                "max_transitions_in_1s": 10,
                "max_flashes_in_1s": 5.0,
                "at": 0.5,
                "limit_transitions": 6,
                "limit_flashes": 3.0,
                "pass": False,
            },
        },
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["qc.py", str(dummy_mp4), "--json", str(out_json), "--report", str(out_md)],
    )

    with pytest.raises(SystemExit) as exc:
        qc.main()
    assert exc.value.code == 1
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["status"] == "FAIL"
    assert any(f["level"] == "FAIL" and "saturated red flash" in f["text"] for f in report["findings"])


# ---------------------------------------------------------------------------
# 4. Streaming subprocess.Popen Deadlines & _drain_stderr Pipe Safety (qc_core)
# ---------------------------------------------------------------------------

def test_qc_stream_rgb24_frames_enforces_wall_clock_deadline_on_stalled_pipe(monkeypatch):
    r_fd, w_fd = os.pipe()
    r_file = os.fdopen(r_fd, "rb", buffering=0)
    killed = {"flag": False, "waited": False}

    class _StalledProc:
        def __init__(self):
            self.stdout = r_file

        def kill(self):
            killed["flag"] = True

        def wait(self, timeout=None):
            killed["waited"] = True
            return -9

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _StalledProc())

    t0 = time.monotonic()
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            list(qc._stream_rgb24_frames("stalled.mp4", width=4, height=4, timeout=0.12))
    finally:
        os.close(w_fd)
    elapsed = time.monotonic() - t0
    assert killed["flag"] is True
    assert killed["waited"] is True
    assert elapsed < 2.0, f"Stalled streaming reader should abort near 0.12s, took {elapsed:.2f}s"


def test_qc_stream_rgb24_frames_enforces_deadline_on_non_fd_stream(monkeypatch):
    killed = {"flag": False}

    class _SlowBytesStream:
        def read(self, n):
            time.sleep(0.08)
            return b"\x00" * n

        def close(self):
            pass

    class _SlowProc:
        def __init__(self):
            self.stdout = _SlowBytesStream()

        def kill(self):
            killed["flag"] = True

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _SlowProc())

    with pytest.raises(subprocess.TimeoutExpired):
        list(qc._stream_rgb24_frames("slow.mp4", width=2, height=2, timeout=0.05))
    assert killed["flag"] is True


def test_qc_stream_rgb24_frames_happy_path_via_real_pipe_without_stderr_attr(monkeypatch):
    r_fd, w_fd = os.pipe()
    frame_bytes = 2 * 2 * 3
    payload = (b"\x10\x20\x30" * 4) + (b"\x40\x50\x60" * 4)
    os.write(w_fd, payload)
    os.close(w_fd)
    r_file = os.fdopen(r_fd, "rb", buffering=0)

    class _GoodProcNoStderr:
        def __init__(self):
            self.stdout = r_file

        def kill(self):
            pytest.fail("kill() should not be called on healthy stream")

        def wait(self, timeout=None):
            assert timeout is not None and timeout > 0
            return 0

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _GoodProcNoStderr())

    frames = list(qc._stream_rgb24_frames("ok.mp4", width=2, height=2, timeout=5.0))
    assert len(frames) == 2
    assert all(len(f) == frame_bytes for f in frames)


def test_qc_stream_rgb24_frames_drains_stderr_and_surfaces_nonzero_exit(monkeypatch):
    """When ffmpeg exits non-zero, _drain_stderr collects stderr and surfaces it in RuntimeError."""
    class _FailingProc:
        def __init__(self):
            self.stdout = io.BytesIO(b"")
            self.stderr = io.BytesIO(b"Invalid data found when processing input\n")
            self.returncode = 1

        def kill(self):
            pass

        def wait(self, timeout=None):
            return self.returncode

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _FailingProc())

    with pytest.raises(RuntimeError, match="Invalid data found when processing input"):
        list(qc._stream_rgb24_frames("corrupt.mp4", width=2, height=2, timeout=5.0))


# ---------------------------------------------------------------------------
# 1. Pure-Python Spec Validation, Terminology & Profile Geometry
# ---------------------------------------------------------------------------

def test_validate_thumbnail_spec_word_budget_terminology_and_no_logo():
    spec = thumbnails.validate_thumbnail_spec(
        "الوزارة الرقمية في العراق",
        subline="بيانات كوكل السحابية",
        profile="youtube-4k",
    )
    assert spec["width"] == 3840
    assert spec["height"] == 2160
    assert spec["aspect_ratio"] == "16:9"
    assert spec["font"] == "Noto Kufi Arabic"
    assert spec["logo_allowed"] is False
    assert spec["headline_contrast"] >= 4.5
    assert spec["accent_contrast"] >= 4.5

    # Empty headline rejected
    with pytest.raises(ValueError, match="empty"):
        thumbnails.validate_thumbnail_spec("   ")

    # > 4 words per line rejected
    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnails.validate_thumbnail_spec("واحد اثنان ثلاثة أربعة خمسة")

    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnails.validate_thumbnail_spec("عنوان قصير", subline="واحد اثنان ثلاثة أربعة خمسة")

    # Forbidden 'غوغل' rejected; 'كوكل' allowed
    with pytest.raises(ValueError, match="كوكل"):
        thumbnails.validate_thumbnail_spec("خدمات غوغل في العراق")

    # Channel logo tokens forbidden
    with pytest.raises(ValueError, match="forbidden"):
        thumbnails.validate_thumbnail_spec("عنوان", subline="logo_nobg")

    # Unknown profile rejected
    with pytest.raises(ValueError, match="Unknown cover profile"):
        thumbnails.validate_thumbnail_spec("عنوان", profile="invalid-profile")


def test_rtl_text_kwargs_raqm_and_graceful_fallback():
    raqm_ok = SimpleNamespace(check=lambda feat: feat == "raqm")
    kwargs_ok, mode_ok = thumbnails._rtl_text_kwargs(features_mod=raqm_ok)
    assert kwargs_ok == {"direction": "rtl", "language": "ar"}
    assert mode_ok == "raqm"

    raqm_missing = SimpleNamespace(check=lambda _feat: False)
    kwargs_fb, mode_fb = thumbnails._rtl_text_kwargs(features_mod=raqm_missing)
    assert kwargs_fb == {}
    assert mode_fb == "fallback"

    raqm_err = SimpleNamespace(check=lambda _feat: (_ for _ in ()).throw(RuntimeError("probe failed")))
    kwargs_err, mode_err = thumbnails._rtl_text_kwargs(features_mod=raqm_err)
    assert kwargs_err == {}
    assert mode_err == "fallback"


@pytest.mark.parametrize("profile", tuple(thumbnails.COVER_PROFILES.keys()))
def test_emblem_box_never_overlaps_timestamp_exclusion_zone(profile):
    width, height, safe_box, ts_box = thumbnails._compute_profile_boxes(profile)
    scale = (width / float(thumbnails.THUMB_WIDTH)) if width >= height else (width / 2160.0)
    (ex0, ey0, ex1, ey1), anchor_x, margin = thumbnails._compute_emblem_box(
        width, height, safe_box, ts_box, scale
    )
    # Square card strictly above timestamp exclusion zone with explicit margin
    assert ex1 - ex0 == ey1 - ey0
    assert ex0 >= 0 and ey0 >= safe_box[1]
    assert ex1 <= width
    assert ey1 <= ts_box[1] - margin, f"{profile}: emblem bottom {ey1} overlaps ts_box[1]={ts_box[1]} - {margin}"
    if width >= height:
        assert anchor_x < ex0


def test_default_youtube_upload_path():
    p = thumbnails.default_youtube_upload_path("thumbnails/episode_4k.png")
    assert p == Path("thumbnails/episode_4k_youtube_upload.jpg")


# ---------------------------------------------------------------------------
# 2. Pixel-Level WCAG Contrast & <= 2 MB Progressive JPEG Export (with PIL)
# ---------------------------------------------------------------------------

def test_measure_region_contrast_with_fake_canvas():
    class _FakeCrop:
        def __init__(self, pixels):
            self._pixels = pixels
            self.width = 10
            self.height = 10

        def convert(self, _mode):
            return self

        def thumbnail(self, _size):
            pass

        def getdata(self):
            return self._pixels

    class _FakeCanvas:
        def __init__(self, fill_rgb):
            self.width = 400
            self.height = 200
            self._fill = fill_rgb

        def crop(self, _box):
            return _FakeCrop([self._fill] * 100)

    dark_canvas = _FakeCanvas((18, 0, 43))  # #12002B
    white_ratio = thumbnails.measure_region_contrast(dark_canvas, (10, 10, 100, 50), "#FFFFFF")
    assert white_ratio >= 15.0

    # Dark text on dark canvas fails WCAG 2.2 AA (< 4.5:1)
    bad_ratio = thumbnails.measure_region_contrast(dark_canvas, (10, 10, 100, 50), "#241047")
    assert bad_ratio < 4.5

    # Empty bbox rejected
    with pytest.raises(ValueError, match="Empty bounding box"):
        thumbnails.measure_region_contrast(dark_canvas, (50, 50, 50, 100), "#FFFFFF")


def test_render_thumbnail_end_to_end_rtl_contrast_emblem_and_2mb_jpeg(tmp_path):
    PIL_Image = pytest.importorskip("PIL.Image")

    emblem = tmp_path / "official_emblem.png"
    PIL_Image.new("RGB", (256, 256), (20, 90, 160)).save(emblem, format="PNG")

    try:
        font_path = thumbnails.resolve_kufi_font_path(weight="Bold")
    except FileNotFoundError:
        pytest.skip("Noto Kufi Arabic Bold font not installed in this sandbox")
    assert font_path

    out_png = tmp_path / "episode_4k.png"
    spec = thumbnails.render_thumbnail(
        out_png,
        "الوزارة الرقمية في العراق",
        subline="بيانات كوكل السحابية",
        profile="youtube-4k",
        emblem_path=emblem,
    )

    assert out_png.is_file()
    assert spec["rtl_shaping"] in {"raqm", "fallback"}
    assert spec["emblem_clears_timestamp_box"] is True
    assert spec["emblem_box"][3] < spec["timestamp_exclusion_box"][1]
    assert spec["pixel_contrast"]["headline"] >= 4.5
    assert spec["pixel_contrast"]["subline"] >= 4.5
    assert spec["pixel_contrast"]["emblem_card"] >= 3.0

    # Verify <= 2 MB progressive JPEG YouTube upload export
    jpg_path = Path(spec["youtube_upload_path"])
    assert jpg_path.is_file()
    assert jpg_path.name == "episode_4k_youtube_upload.jpg"
    assert 0 < spec["youtube_upload_bytes"] <= thumbnails.YOUTUBE_MAX_UPLOAD_BYTES
    assert spec["youtube_upload_progressive"] is True
    with PIL_Image.open(jpg_path) as jpg_img:
        assert jpg_img.format == "JPEG"
        assert jpg_img.info.get("progressive") or jpg_img.info.get("progression")
        assert jpg_img.size[0] >= 1920


def test_export_youtube_upload_jpeg_enforces_tight_byte_budget(tmp_path):
    PIL_Image = pytest.importorskip("PIL.Image")

    img = PIL_Image.new("RGB", (3840, 2160), (18, 0, 43))
    dest = tmp_path / "tight_youtube_upload.jpg"
    meta = thumbnails.export_youtube_upload_jpeg(img, dest, max_bytes=200_000)
    assert dest.is_file()
    assert meta["youtube_upload_bytes"] <= 200_000
    assert meta["youtube_upload_progressive"] is True
    assert meta["youtube_upload_format"] == "JPEG"

    with pytest.raises(ValueError, match="positive"):
        thumbnails.export_youtube_upload_jpeg(img, dest, max_bytes=0)
