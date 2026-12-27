"""Comprehensive unit tests for Parallel Task 1 (Template Hardening).

Covers:
  1. Absence of duplicate template/references/references/ directory
  2. template/brand/theme.py: 80% SMPTE safe bounds (SAFE_X, SAFE_Y), all 12 WCAG 2.2 AA
     palette pairs, strict Noto Kufi Arabic (zero fallback), >= 38pt landscape scale
  3. template/scripts/layout_lint.py: no unused numpy, scaled font size >= 38pt, element
     opacity check, alpha-composited contrast against plates/backgrounds, 80% safe bounds
  4. template/scripts/qc.py: layout lint issues promoted to hard FAIL (non-zero exit)
  5. template/brand/components.py: RTL bottom-right lower_third inside SMPTE safe bounds,
     BiDi-immune pct_num & big_number RTL numeric suffix placement, strict Noto Kufi Arabic
  6. template/scripts/finalize.py: path containment validation & audio gain validation
  7. template/scripts/package_delivery.py: filename/reserved collision & missing ffprobe handling
  8. Global repo standards inside template/**: zero IMAGE-SOURCES.md, zero banned Arabic
     disclaimer strings, strict Noto Kufi Arabic across template Python files
"""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import shutil
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = TEMPLATE_ROOT / "brand"
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
for _p in (TEMPLATE_ROOT, BRAND_DIR, SCRIPTS_DIR):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import finalize
import layout_lint
import package_delivery
import qc
import theme
import theme_vertical


# ============================================================================================
# Lightweight geometry stub for testing Manim components & layout_lint without Manim installed
# ============================================================================================
class _FakeMob:
    def __init__(self, width=1.0, height=0.5, cx=0.0, cy=0.0, fill_color="#FFFFFF", fill_opacity=1.0, **kw):
        self._width = float(width)
        self._height = float(height)
        self._cx = float(cx)
        self._cy = float(cy)
        self._fill_color = fill_color
        self._fill_opacity = float(fill_opacity)
        self.submobjects: list[_FakeMob] = []
        self.lint_ignore = False
        self.extra = kw
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def width(self):
        return self._width

    @property
    def height(self):
        return self._height

    def has_points(self):
        return True

    def family_members_with_points(self):
        if self.submobjects:
            out = []
            for s in self.submobjects:
                out.extend(s.family_members_with_points())
            return out
        return [self] if self._width > 0 else []

    def get_left(self):
        return [self._cx - self._width / 2.0, self._cy, 0.0]

    def get_right(self):
        return [self._cx + self._width / 2.0, self._cy, 0.0]

    def get_bottom(self):
        return [self._cx, self._cy - self._height / 2.0, 0.0]

    def get_top(self):
        return [self._cx, self._cy + self._height / 2.0, 0.0]

    def get_fill_color(self):
        return self._fill_color

    def get_fill_opacity(self):
        return self._fill_opacity

    def shift(self, dx, dy=0.0):
        self._cx += dx
        self._cy += dy
        for s in self.submobjects:
            s.shift(dx, dy)
        return self

    def move_to(self, target):
        if isinstance(target, _FakeMob):
            tx, ty = target._cx, target._cy
        else:
            tx, ty = float(target[0]), float(target[1])
        return self.shift(tx - self._cx, ty - self._cy)

    def scale_to_fit_width(self, target_w):
        if self._width > 0:
            factor = float(target_w) / self._width
            self._width *= factor
            self._height *= factor
            for s in self.submobjects:
                s._width *= factor
                s._height *= factor
                s._cx = self._cx + (s._cx - self._cx) * factor
                s._cy = self._cy + (s._cy - self._cy) * factor
        return self

    def scale_to_fit_height(self, target_h):
        if self._height > 0:
            factor = float(target_h) / self._height
            self._width *= factor
            self._height *= factor
        return self

    def align_to(self, point, direction):
        px, py = float(point[0]), float(point[1])
        dx_dir, dy_dir = direction[0], direction[1]
        if dx_dir > 0:  # RIGHT
            self.shift(px - self.get_right()[0], 0.0)
        elif dx_dir < 0:  # LEFT
            self.shift(px - self.get_left()[0], 0.0)
        if dy_dir > 0:  # UP
            self.shift(0.0, py - self.get_top()[1])
        elif dy_dir < 0:  # DOWN
            self.shift(0.0, py - self.get_bottom()[1])
        return self


class _FakeVGroup(_FakeMob):
    def __init__(self, *mobs):
        super().__init__(width=0.0, height=0.0)
        self.submobjects = list(mobs)
        self._recompute_bounds()

    def __getitem__(self, idx):
        return self.submobjects[idx]

    def add(self, *mobs):
        self.submobjects.extend(mobs)
        self._recompute_bounds()
        return self

    def _recompute_bounds(self):
        if not self.submobjects:
            self._width = self._height = self._cx = self._cy = 0.0
            return
        x0 = min(m.get_left()[0] for m in self.submobjects)
        x1 = max(m.get_right()[0] for m in self.submobjects)
        y0 = min(m.get_bottom()[1] for m in self.submobjects)
        y1 = max(m.get_top()[1] for m in self.submobjects)
        self._width = x1 - x0
        self._height = y1 - y0
        self._cx = (x0 + x1) / 2.0
        self._cy = (y0 + y1) / 2.0

    def arrange(self, direction, buff=0.25, aligned_edge=None):
        dx_dir, dy_dir = direction[0], direction[1]
        if dx_dir > 0:  # RIGHT (left-to-right placement)
            cursor = 0.0
            for m in self.submobjects:
                m.move_to([cursor + m.width / 2.0, 0.0, 0.0])
                if aligned_edge is not None and aligned_edge[1] < 0:
                    m.align_to([0.0, 0.0, 0.0], (0, -1, 0))
                cursor += m.width + buff
        elif dy_dir < 0:  # DOWN (top-to-bottom placement)
            cursor = 0.0
            for m in self.submobjects:
                m.move_to([0.0, cursor - m.height / 2.0, 0.0])
                if aligned_edge is not None and aligned_edge[0] > 0:
                    m.align_to([0.0, 0.0, 0.0], (1, 0, 0))
                cursor -= m.height + buff
        self._recompute_bounds()
        return self


def _load_components_with_stub(monkeypatch):
    """Import template/brand/components.py using a deterministic Manim stub when Manim is absent."""
    fake_manim = types.ModuleType("manim")
    fake_manim.BOLD = "BOLD"
    fake_manim.DOWN = (0, -1, 0)
    fake_manim.LEFT = (-1, 0, 0)
    fake_manim.ORIGIN = (0, 0, 0)
    fake_manim.RIGHT = (1, 0, 0)
    fake_manim.UP = (0, 1, 0)

    def _make_rect(width=1.0, height=0.5, **kw):
        fc = kw.pop("fill_color", "#241047")
        fo = kw.pop("fill_opacity", 1.0)
        return _FakeMob(width=width, height=height, fill_color=fc, fill_opacity=fo, **kw)

    def _make_line(start, end, **kw):
        w = abs(end[0] - start[0]) or 0.05
        h = abs(end[1] - start[1]) or 0.05
        return _FakeMob(width=w, height=h, cx=(start[0] + end[0]) / 2.0, cy=(start[1] + end[1]) / 2.0, **kw)

    def _make_circle(radius=0.1, **kw):
        return _FakeMob(width=2 * radius, height=2 * radius, **kw)

    def _make_text(text, font=None, weight=None, font_size=48, color="#FFFFFF", **kw):
        return _FakeMob(
            width=max(0.4, len(str(text)) * 0.22),
            height=max(0.35, float(font_size) / 72.0),
            fill_color=color,
            text=str(text),
            font=font,
            weight=weight,
            font_size=font_size,
            _is_text=True,
            _built_with="Text",
            **kw,
        )

    def _make_decimal(value, num_decimal_places=0, mob_class=None, font_size=72, color="#FFFFFF", **kw):
        # Invoke mob_class to verify font=Noto Kufi Arabic is wired properly
        sample = mob_class(str(value)) if mob_class else None
        return _FakeMob(
            width=max(0.6, len(str(value)) * 0.35),
            height=float(font_size) / 72.0,
            fill_color=color,
            text=str(value),
            font=getattr(sample, "font", None),
            font_size=font_size,
            _is_text=True,
            _built_with="DecimalNumber",
            **kw,
        )

    fake_manim.Circle = _make_circle
    fake_manim.DecimalNumber = _make_decimal
    fake_manim.Line = _make_line
    fake_manim.Rectangle = _make_rect
    fake_manim.RoundedRectangle = _make_rect
    fake_manim.Text = _make_text
    fake_manim.VGroup = _FakeVGroup

    fake_ar_mod = types.ModuleType("arabic_text")
    fake_ar_mod.AR_FONT = "Noto Kufi Arabic"

    def _fake_ar(text, size=40, color="#FFFFFF", **kw):
        return _FakeMob(
            width=max(0.8, len(str(text)) * 0.18),
            height=float(size) / 72.0,
            fill_color=color,
            source_text=str(text),
            font="Noto Kufi Arabic",
            font_size=size,
            _is_text=True,
            _built_with="ar",
            **kw,
        )

    fake_ar_mod.ar = _fake_ar

    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    monkeypatch.setitem(sys.modules, "arabic_text", fake_ar_mod)

    spec = importlib.util.spec_from_file_location("_test_components_stubbed", BRAND_DIR / "components.py")
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================================================================================
# 1. Duplicate directory removal
# ============================================================================================
def test_duplicate_references_directory_removed():
    assert not (TEMPLATE_ROOT / "references" / "references").exists()
    assert (TEMPLATE_ROOT / "references" / "standards.md").is_file()
    assert (TEMPLATE_ROOT / "references" / "alignment.md").is_file()


# ============================================================================================
# 2. Theme SMPTE 80% safe bounds + 12 WCAG 2.2 AA pairs + strict Noto Kufi Arabic
# ============================================================================================
def test_theme_smpte_80_safe_bounds():
    assert theme.TITLE_SAFE == pytest.approx(0.80)
    assert theme.ACTION_SAFE == pytest.approx(0.90)
    expected_safe_x = round((16.0 / 9.0 * 8.0) * 0.80 / 2.0, 4)
    expected_safe_y = round(8.0 * 0.80 / 2.0, 4)
    assert theme.SAFE_X == pytest.approx(expected_safe_x, abs=1e-4)
    assert theme.SAFE_Y == pytest.approx(expected_safe_y, abs=1e-4)

    x0, x1, y0, y1 = theme.safe_bounds("title")
    assert x0 == pytest.approx(-theme.SAFE_X, abs=1e-3)
    assert x1 == pytest.approx(theme.SAFE_X, abs=1e-3)
    assert y0 == pytest.approx(-theme.SAFE_Y, abs=1e-3)
    assert y1 == pytest.approx(theme.SAFE_Y, abs=1e-3)


def test_theme_all_12_wcag_aa_palette_pairs_and_strict_font():
    assert len(theme.PALETTE_PAIRS) == 12
    # All 12 pairs in default palette pass WCAG 2.2 AA normal text (>= 4.5:1)
    theme.validate_palette()
    for fg, bg, large in theme.PALETTE_PAIRS:
        ratio = theme.contrast_ratio(getattr(theme.C, fg), getattr(theme.C, bg))
        assert ratio >= (3.0 if large else 4.5), f"{fg} on {bg} = {ratio:.2f}:1"

    # Verify validate_palette catches a failing pair (e.g. old #D55E00 on SURFACE = 4.38:1)
    bad_pal = SimpleNamespace(**vars(theme.C))
    bad_pal.BAD = "#D55E00"
    with pytest.raises(ValueError, match="BAD on SURFACE"):
        theme.validate_palette(bad_pal)

    # Strict Noto Kufi Arabic (zero fallback)
    assert theme.FONT == "Noto Kufi Arabic"
    assert theme.AR_FONT == "Noto Kufi Arabic"
    assert theme_vertical.FONT == "Noto Kufi Arabic"
    assert theme_vertical.AR_FONT == "Noto Kufi Arabic"
    assert theme.require_canonical_font("Noto Kufi Arabic") == "Noto Kufi Arabic"
    for bad_font in ("Arial", "Cairo", "Amiri", "DejaVu Sans", "Monospace"):
        with pytest.raises(ValueError, match="Noto Kufi Arabic"):
            theme.require_canonical_font(bad_font)

    # Landscape type scale meets >= 38pt minimum
    for name, val in vars(theme.SIZE).items():
        assert val >= 38, f"SIZE.{name} ({val}) must be >= 38pt"


# ============================================================================================
# 3. layout_lint.py hardening: no numpy, scaled font >= 38pt, opacity & plate contrast
# ============================================================================================
def test_layout_lint_no_unused_numpy_import():
    src = (SCRIPTS_DIR / "layout_lint.py").read_text(encoding="utf-8")
    tree = ast.parse(src)
    imported = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "numpy" not in imported


def test_layout_lint_scaled_font_opacity_and_plate_contrast():
    # 1. Text with raw font_size=48 scaled down by 0.5 -> effective 24pt < 38pt => too_small
    shrunk_text = _FakeMob(
        width=2.0,
        height=0.35,
        cx=0.0,
        cy=0.0,
        fill_color="#FFFFFF",
        fill_opacity=1.0,
        font_size=48,
        scale_factor=0.5,
        source_text="نص مصغر",
        _is_text=True,
    )
    assert layout_lint.effective_font_size(shrunk_text) == pytest.approx(24.0)

    # 2. Text scaled via _orig_height -> effective 26pt < 38pt => too_small
    orig_h_shrunk = _FakeMob(
        width=2.0,
        height=0.5,
        cx=0.0,
        cy=1.5,
        fill_color="#FFFFFF",
        fill_opacity=1.0,
        font_size=52,
        _orig_height=1.0,
        source_text="نص مقاس",
        _is_text=True,
    )
    assert layout_lint.effective_font_size(orig_h_shrunk) == pytest.approx(26.0)

    # 3. Dimmed text (opacity 0.5 < 0.85) => low_opacity
    dim_text = _FakeMob(
        width=2.0,
        height=0.6,
        cx=0.0,
        cy=-1.5,
        fill_color="#FFFFFF",
        fill_opacity=0.5,
        font_size=44,
        source_text="نص باهت",
        _is_text=True,
    )

    scene = SimpleNamespace(
        time=1.0,
        mobjects=[shrunk_text, orig_h_shrunk, dim_text],
        camera=SimpleNamespace(background_color="#12002B"),
    )
    issues = layout_lint.lint_scene(scene)
    kinds = [i["kind"] for i in issues]
    assert kinds.count("too_small") == 2
    assert "low_opacity" in kinds

    # 4. Semi-transparent dark plate over white background fails contrast when under-opaque,
    #    passes when sufficiently opaque.
    text_on_plate = _FakeMob(
        width=2.0,
        height=0.6,
        cx=0.0,
        cy=0.0,
        fill_color="#FFFFFF",
        fill_opacity=1.0,
        font_size=40,
        source_text="عنوان على لوحة",
        _is_text=True,
    )
    weak_plate = _FakeMob(width=4.0, height=1.5, cx=0.0, cy=0.0, fill_color="#12002B", fill_opacity=0.35)
    scene_weak = SimpleNamespace(
        time=2.0,
        mobjects=[weak_plate, text_on_plate],
        camera=SimpleNamespace(background_color="#FFFFFF"),
    )
    weak_issues = layout_lint.lint_scene(scene_weak)
    assert any(i["kind"] == "contrast" for i in weak_issues)

    strong_plate = _FakeMob(width=4.0, height=1.5, cx=0.0, cy=0.0, fill_color="#12002B", fill_opacity=0.95)
    scene_strong = SimpleNamespace(
        time=2.0,
        mobjects=[strong_plate, text_on_plate],
        camera=SimpleNamespace(background_color="#FFFFFF"),
    )
    strong_issues = layout_lint.lint_scene(scene_strong)
    assert not any(i["kind"] == "contrast" for i in strong_issues)
    assert strong_issues == []

    # 5. Default 80% SMPTE safe bounds catches text placed at x=6.0 (outside 5.6889)
    edge_text = _FakeMob(
        width=0.6,
        height=0.6,
        cx=6.0,
        cy=0.0,
        fill_color="#FFFFFF",
        fill_opacity=1.0,
        font_size=44,
        source_text="خارج الإطار",
        _is_text=True,
    )
    scene_edge = SimpleNamespace(
        time=3.0,
        mobjects=[edge_text],
        camera=SimpleNamespace(background_color="#12002B"),
    )
    edge_issues = layout_lint.lint_scene(scene_edge)
    assert any(i["kind"] == "outside" for i in edge_issues)


# ============================================================================================
# 4. qc.py promotes layout lint failures to hard FAIL
# ============================================================================================
def test_qc_promotes_layout_lint_to_hard_fail(tmp_path, monkeypatch):
    tl = {
        "layout_issues": [
            {"kind": "too_small", "time": 2.5, "detail": "'عنوان' scaled font_size 24.0pt < 38pt"},
        ],
        "late_cues": [],
    }
    findings = qc.evaluate_timeline(tl)
    assert len(findings) == 1
    assert findings[0][0] == "FAIL"
    assert "too_small" in findings[0][1]

    # End-to-end qc.main() exits with code 1 and writes status=FAIL when timeline has layout issues
    dummy_mp4 = tmp_path / "video.mp4"
    dummy_mp4.write_bytes(b"")
    tl_file = tmp_path / "Scene.timeline.json"
    tl_file.write_text(json.dumps(tl, ensure_ascii=False), encoding="utf-8")
    out_json = tmp_path / "qc.json"
    out_md = tmp_path / "QC_REPORT.md"

    monkeypatch.setattr(
        qc,
        "probe",
        lambda _p: (
            {"format_name": "mp4", "duration": "10.0", "size": "1000000", "bit_rate": "800000"},
            {
                "codec_name": "h264",
                "profile": "High",
                "pix_fmt": "yuv420p",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "60/1",
                "duration": "10.0",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
            },
            {"codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": "10.0"},
        ),
    )
    monkeypatch.setattr(qc, "mp4_facts", lambda _p: {"edit_list": False, "fast_start": True})
    monkeypatch.setattr(qc, "loudness", lambda _p: {"lufs": -14.0, "lra": 5.0, "true_peak": -1.5})
    monkeypatch.setattr(qc, "detectors", lambda *_a: ([], [], []))
    monkeypatch.setattr(qc, "opening_frame_uniform", lambda _p: False)
    monkeypatch.setattr(qc, "flash_screen", lambda _p: {"max_transitions_in_1s": 0, "at": 0.0, "limit": 6, "pass": True})
    monkeypatch.setattr(
        sys,
        "argv",
        ["qc.py", str(dummy_mp4), "--timeline", str(tl_file), "--json", str(out_json), "--report", str(out_md)],
    )

    with pytest.raises(SystemExit) as exc:
        qc.main()
    assert exc.value.code == 1
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["status"] == "FAIL"
    assert any(f["level"] == "FAIL" and "layout lint" in f["text"] for f in report["findings"])


# ============================================================================================
# 5. components.py: RTL bottom-right lower_third & numeric suffix / pct_num placement
# ============================================================================================
def test_components_rtl_lower_third_and_pct_num_suffix_placement(monkeypatch):
    comp = _load_components_with_stub(monkeypatch)
    x0, x1, y0, y1 = theme.safe_bounds("title")

    # 1. lower_third anchored RTL bottom-right inside 80% SMPTE safe bounds
    lt = comp.lower_third("أحمد العراقي", "مهندس شبكات")
    texts, bar = lt[0], lt[1]
    assert lt.get_right()[0] == pytest.approx(x1 - theme.SP.sm, abs=1e-3)
    assert lt.get_bottom()[1] == pytest.approx(y0 + theme.SP.sm, abs=1e-3)
    assert lt.get_left()[0] >= x0 - 1e-3
    assert lt.get_top()[1] <= y1 + 1e-3
    # Accent bar sits on the RIGHT edge of the RTL texts
    assert bar.get_left()[0] >= texts.get_right()[0] - 1e-3

    # 2. pct_num places geometric % mark visually LEFT of digits in Noto Kufi Arabic
    pct = comp.pct_num("94%")
    mark, digits = pct[0], pct[1]
    assert mark.get_right()[0] <= digits.get_left()[0] + 1e-3
    assert digits.text == "94"
    assert digits.font == "Noto Kufi Arabic"

    # 3. big_number with "%" places geometric % mark visually LEFT of counter
    grp, counter = comp.big_number(94, "نسبة التغطية", suffix="%")
    row = grp[0]
    suf_mob, cnt_mob = row[0], row[1]
    assert cnt_mob is counter
    assert suf_mob.get_right()[0] <= cnt_mob.get_left()[0] + 1e-3
    assert counter.font == "Noto Kufi Arabic"
    # Geometric pct_mark is a VGroup of 3 shapes (slash + 2 circles), not a Text glyph
    assert len(suf_mob.submobjects) == 3

    # 4. big_number with Arabic suffix uses ar() (not Text()) and sits visually LEFT of counter
    grp_ar, counter_ar = comp.big_number(10, "حجم السوق", suffix="مليار")
    suf_ar = grp_ar[0][0]
    assert getattr(suf_ar, "_built_with", None) == "ar"
    assert suf_ar.get_right()[0] <= counter_ar.get_left()[0] + 1e-3


# ============================================================================================
# 6. finalize.py: path containment & audio gain validation
# ============================================================================================
def test_finalize_path_containment_and_gain_validation(tmp_path):
    base = tmp_path / "project"
    base.mkdir()
    (base / "audio").mkdir()
    voice = base / "audio" / "voice.wav"
    voice.write_bytes(b"RIFF")

    # Contained path passes
    resolved = finalize.validate_contained_path("audio/voice.wav", base, label="voice")
    assert resolved == voice.resolve()

    # Traversal with '..' rejected
    with pytest.raises(ValueError, match="outside allowed base directory"):
        finalize.validate_contained_path("../outside.wav", base, label="voice")

    # Absolute escape rejected
    with pytest.raises(ValueError, match="outside allowed base directory"):
        finalize.validate_contained_path("/etc/passwd", base, label="sounds[0].file")

    # Symlink escaping base_dir rejected
    outside_file = tmp_path / "secret.wav"
    outside_file.write_bytes(b"SECRET")
    escape_link = base / "audio" / "escape.wav"
    escape_link.symlink_to(outside_file)
    with pytest.raises(ValueError, match="outside allowed base directory"):
        finalize.validate_contained_path("audio/escape.wav", base, label="sounds[0].file")

    # build_mix_cmd rejects '..' even without base_dir
    with pytest.raises(ValueError, match="traversal"):
        finalize.build_mix_cmd("audio/voice.wav", [{"file": "../bad.wav", "t": 1.0}], None, -26.0, 5.0, "mix.wav")

    # Audio gain validation
    assert finalize.validate_gain_db(-26.0) == -26.0
    assert finalize.validate_gain_db(0) == 0.0
    assert finalize.validate_gain_db(finalize.MIN_GAIN_DB) == finalize.MIN_GAIN_DB
    assert finalize.validate_gain_db(finalize.MAX_GAIN_DB) == finalize.MAX_GAIN_DB

    for bad_gain in (True, False, "0;aevalsrc=0", float("nan"), float("inf"), float("-inf"), -60.1, 24.1):
        with pytest.raises(ValueError):
            finalize.validate_gain_db(bad_gain)

    with pytest.raises(ValueError, match="gain_db"):
        finalize.build_mix_cmd(
            "audio/voice.wav",
            [{"file": "sfx/pop.wav", "t": 1.0, "gain_db": 40.0}],
            None,
            -26.0,
            5.0,
            "mix.wav",
        )

    with pytest.raises(ValueError, match="music_db"):
        finalize.build_mix_cmd("audio/voice.wav", [], "audio/bed.wav", -90.0, 5.0, "mix.wav")

    # CLI exits cleanly on path escape or invalid gain
    with pytest.raises(SystemExit) as exc_path:
        finalize.main([
            "--base-dir", str(base),
            "--video", "video.mp4",
            "--voice", "audio/voice.wav",
            "--out", "../escaped.mp4",
        ])
    assert "outside allowed base directory" in str(exc_path.value)

    with pytest.raises(SystemExit) as exc_gain:
        finalize.main([
            "--base-dir", str(base),
            "--video", "video.mp4",
            "--voice", "audio/voice.wav",
            "--out", "out.mp4",
            "--music-db", "99",
        ])
    assert "music_db" in str(exc_gain.value)


# ============================================================================================
# 7. package_delivery.py: collision & missing-ffprobe handling
# ============================================================================================
def test_package_delivery_collision_and_missing_ffprobe(tmp_path, monkeypatch):
    dir_a = tmp_path / "a"
    dir_b = tmp_path / "b"
    dir_a.mkdir()
    dir_b.mkdir()
    f1 = dir_a / "clip.mp4"
    f2 = dir_b / "clip.mp4"
    f1.write_bytes(b"one")
    f2.write_bytes(b"two")

    # Duplicate basename collision rejected before creating output dir
    with pytest.raises(ValueError, match="Duplicate deliverable filename collision"):
        package_delivery.validate_package_files([f1, f2])

    out_collision = tmp_path / "pkg_collision"
    with pytest.raises(SystemExit) as exc_col:
        package_delivery.main(["--out", str(out_collision), "--files", str(f1), str(f2)])
    assert "collision" in str(exc_col.value).lower()
    assert not out_collision.exists()

    # Reserved filename collision (manifest.json / checksums.sha256) rejected
    reserved = dir_a / "manifest.json"
    reserved.write_text("{}", encoding="utf-8")
    with pytest.raises(ValueError, match="reserved"):
        package_delivery.validate_package_files([reserved])

    # Missing ffprobe produces clear error and does not leave partial output dir
    monkeypatch.setattr(shutil, "which", lambda _cmd: None)
    with pytest.raises(RuntimeError, match="ffprobe not found on PATH"):
        package_delivery.ensure_ffprobe()
    with pytest.raises(RuntimeError, match="ffprobe not found on PATH"):
        package_delivery.media_facts(f1)

    out_no_ffprobe = tmp_path / "pkg_no_ffprobe"
    with pytest.raises(SystemExit) as exc_ff:
        package_delivery.main(["--out", str(out_no_ffprobe), "--files", str(f1)])
    assert "ffprobe not found" in str(exc_ff.value)
    assert not out_no_ffprobe.exists()

    # Happy path with mocked ffprobe
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")
    monkeypatch.setattr(
        package_delivery.subprocess,
        "run",
        lambda *_a, **_kw: SimpleNamespace(
            returncode=0,
            stdout=json.dumps({"streams": [{"codec_name": "h264", "codec_type": "video"}], "format": {"duration": "5.0"}}),
        ),
    )
    out_ok = tmp_path / "pkg_ok"
    package_delivery.main(["--out", str(out_ok), "--files", str(f1), "--meta", "language=ar"])
    assert (out_ok / "clip.mp4").is_file()
    assert (out_ok / "checksums.sha256").is_file()
    manifest = json.loads((out_ok / "manifest.json").read_text(encoding="utf-8"))
    assert len(manifest["files"]) == 1
    assert manifest["files"][0]["name"] == "clip.mp4"
    assert manifest["meta"] == {"language": "ar"}


# ============================================================================================
# 8. Global repo standards inside template/**
# ============================================================================================
def test_global_repo_standards_inside_template():
    banned_strings = (
        "IMAGE-SOURCES.md",
        "رسم توضيحي - بس مو بمقاس",
        "رسم توضيحي",
    )
    banned_fonts = (
        "Arial",
        "Cairo",
        "Amiri",
        "Tajawal",
        "DejaVu Sans",
        "Noto Sans Arabic",
        "Noto Naskh Arabic",
        "Times New Roman",
    )

    for path in TEMPLATE_ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or path.suffix in {".pyc", ".png", ".jpg", ".mp4", ".wav"}:
            continue
        if "tests" in path.parts:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for banned in banned_strings:
            assert banned not in text, f"Banned string {banned!r} found in {path}"
        if path.suffix == ".py":
            for font in banned_fonts:
                assert font not in text, f"Banned font {font!r} found in {path}"
