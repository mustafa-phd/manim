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
import builtins
import hashlib
import importlib.util
import json
import math
import os
import shutil
import subprocess
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = TEMPLATE_ROOT.parent
BRAND_DIR = TEMPLATE_ROOT / "brand"
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
SRC_DIR = TEMPLATE_ROOT / "src"
if str(REPO_ROOT) in sys.path:
    sys.path.remove(str(REPO_ROOT))
sys.path.insert(0, str(REPO_ROOT))
for _p in (TEMPLATE_ROOT, SCRIPTS_DIR, BRAND_DIR):
    if str(_p) not in sys.path:
        sys.path.append(str(_p))

import arabic_text  # noqa: E402
import brand  # noqa: E402
import finalize  # noqa: E402
import layout_lint  # noqa: E402
import make_placeholder_voice  # noqa: E402
import new_project  # noqa: E402
import package_delivery  # noqa: E402
import preflight  # noqa: E402
import qc  # noqa: E402
import theme  # noqa: E402

SYNCED_SCENE_PATH = SCRIPTS_DIR / "synced_scene.py"
VIDEO_PATH = SRC_DIR / "video.py"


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


# ============================================================================================
# 9. SyncedScene strict layout lint & lazy ledger loading (zero import-time filesystem I/O)
# ============================================================================================
def _make_stub_manim() -> types.ModuleType:
    stub = types.ModuleType("manim")

    class _StubScene:
        def __init__(self):
            self.time = 0.0
            self.renderer = SimpleNamespace(num_plays=0)
            self.mobjects = []

        def setup(self):
            pass

        def play(self, *args, **kw):
            self.renderer.num_plays += 1

        def wait(self, duration=1.0, **kw):
            self.time += float(duration)

        def next_section(self, name="unnamed", *args, **kw):
            pass

        def tear_down(self):
            pass

    stub.Scene = _StubScene
    stub.config = SimpleNamespace(
        frame_rate=60,
        frame_width=16.0 / 9.0 * 8.0,
        frame_height=8.0,
        background_color="#12002B",
        dry_run=False,
        from_animation_number=0,
        upto_animation_number=math.inf,
    )
    stub.BOLD = "BOLD"
    stub.UP = (0, 1, 0)
    stub.DOWN = (0, -1, 0)
    stub.LEFT = (-1, 0, 0)
    stub.RIGHT = (1, 0, 0)
    stub.ORIGIN = (0, 0, 0)
    stub.linear = lambda t: t
    for name in (
        "VGroup",
        "Rectangle",
        "RoundedRectangle",
        "NumberPlane",
        "FadeOut",
        "Line",
        "Create",
        "ShowPassingFlash",
        "ChangeDecimalToValue",
        "MathTypst",
        "Write",
        "Circle",
        "Dot",
        "MoveAlongPath",
        "Text",
        "DecimalNumber",
    ):
        setattr(stub, name, type(name, (), {}))
    return stub


def _install_fs_io_guards(monkeypatch, calls: list[str]) -> None:
    def _forbidden(op_name):
        def _raiser(*args, **kwargs):
            calls.append(f"{op_name}({args!r})")
            raise AssertionError(f"Unexpected import-time filesystem I/O: {op_name}({args!r})")

        return _raiser

    monkeypatch.setattr(builtins, "open", _forbidden("builtins.open"))
    monkeypatch.setattr(Path, "open", _forbidden("Path.open"))
    monkeypatch.setattr(Path, "read_text", _forbidden("Path.read_text"))
    monkeypatch.setattr(Path, "read_bytes", _forbidden("Path.read_bytes"))
    monkeypatch.setattr(Path, "write_text", _forbidden("Path.write_text"))
    monkeypatch.setattr(Path, "write_bytes", _forbidden("Path.write_bytes"))
    monkeypatch.setattr(Path, "mkdir", _forbidden("Path.mkdir"))
    monkeypatch.setattr(os, "mkdir", _forbidden("os.mkdir"))
    monkeypatch.setattr(os, "makedirs", _forbidden("os.makedirs"))


def _exec_module_under_io_guard(path: Path, monkeypatch) -> tuple[dict, list[str]]:
    source = path.read_text(encoding="utf-8")
    code = compile(source, str(path), "exec")

    stub_manim = _make_stub_manim()
    monkeypatch.setitem(sys.modules, "manim", stub_manim)

    stub_arabic = types.ModuleType("arabic_text")
    stub_arabic.pop_in = lambda *a, **kw: None
    stub_arabic.reveal_rtl = lambda *a, **kw: None
    monkeypatch.setitem(sys.modules, "arabic_text", stub_arabic)

    stub_components = types.ModuleType("components")
    for fn_name in ("big_number", "callout", "chip", "logo_corner", "lower_third", "title_card"):
        setattr(stub_components, fn_name, lambda *a, **kw: None)
    monkeypatch.setitem(sys.modules, "components", stub_components)

    if path == VIDEO_PATH:
        synced_src = SYNCED_SCENE_PATH.read_text(encoding="utf-8")
        synced_mod = types.ModuleType("synced_scene")
        synced_mod.__file__ = str(SYNCED_SCENE_PATH)
        exec(compile(synced_src, str(SYNCED_SCENE_PATH), "exec"), synced_mod.__dict__)
        monkeypatch.setitem(sys.modules, "synced_scene", synced_mod)

    io_calls: list[str] = []
    _install_fs_io_guards(monkeypatch, io_calls)

    ns = {"__name__": f"_test_{path.stem}", "__file__": str(path)}
    exec(code, ns)
    return ns, io_calls


def test_synced_scene_lint_strict_default_and_override(monkeypatch, tmp_path):
    ns, io_calls = _exec_module_under_io_guard(SYNCED_SCENE_PATH, monkeypatch)
    assert io_calls == []

    SyncedScene = ns["SyncedScene"]
    assert SyncedScene.lint_strict is True

    class DebugScene(SyncedScene):
        lint_strict = False

    assert DebugScene.lint_strict is False
    assert SyncedScene.lint_strict is True

    scene_default = SyncedScene()
    assert scene_default.lint_strict is True

    scene_opt_out = SyncedScene()
    scene_opt_out.lint_strict = False
    assert scene_opt_out.lint_strict is False
    assert SyncedScene.lint_strict is True

    monkeypatch.undo()

    issue = {"kind": "too_small", "time": 1.0, "_id": ("too_small", "title"), "detail": "font_size 24pt < 38pt"}

    strict_scene = SyncedScene()
    strict_scene.setup()
    strict_scene.timeline_path = tmp_path / "strict.timeline.json"
    strict_scene._issues.append(issue)
    with pytest.raises(AssertionError, match=r"SYNC/LAYOUT FAILED: 1 layout issue\(s\)"):
        strict_scene.tear_down()

    debug_scene = DebugScene()
    debug_scene.setup()
    debug_scene.timeline_path = tmp_path / "debug.timeline.json"
    debug_scene._issues.append(issue)
    debug_scene.tear_down()
    report = json.loads((tmp_path / "debug.timeline.json").read_text(encoding="utf-8"))
    assert len(report["layout_issues"]) == 1


def test_synced_scene_no_unused_numpy_and_zero_import_io(monkeypatch):
    src = SYNCED_SCENE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(SYNCED_SCENE_PATH))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "numpy" not in imported

    _ns, io_calls = _exec_module_under_io_guard(SYNCED_SCENE_PATH, monkeypatch)
    assert io_calls == []


def test_video_import_performs_zero_filesystem_io_without_ledger(monkeypatch):
    ns, io_calls = _exec_module_under_io_guard(VIDEO_PATH, monkeypatch)
    assert io_calls == []
    assert "LEDGER" not in ns
    assert callable(ns["load_ledger"])
    assert ns["Video"].audio_duration is None


def test_video_load_ledger_valid_and_missing(monkeypatch, tmp_path):
    ns, _io_calls = _exec_module_under_io_guard(VIDEO_PATH, monkeypatch)
    load_ledger = ns["load_ledger"]

    monkeypatch.undo()

    sample_ledger = {
        "audio_duration": 12.5,
        "sentences": [
            {"start": 0.2, "text": "مرحباً بكم في الحلقة التجريبية", "key": "المقدمة"},
            {"start": 6.0, "text": "البيانات الدقيقة أساس العرض", "key": "البيانات"},
        ],
    }
    ledger_file = tmp_path / "ledger.json"
    ledger_file.write_text(json.dumps(sample_ledger, ensure_ascii=False), encoding="utf-8")

    loaded = load_ledger(ledger_file)
    assert loaded == sample_ledger
    assert loaded["audio_duration"] == 12.5
    assert len(loaded["sentences"]) == 2

    missing_path = tmp_path / "nonexistent" / "ledger.json"
    with pytest.raises(FileNotFoundError) as exc_info:
        load_ledger(missing_path)
    msg = str(exc_info.value)
    assert str(missing_path) in msg
    assert "make new-voice" in msg
    assert "make align" in msg

    ns["DEFAULT_LEDGER_PATH"] = tmp_path / "missing_default_ledger.json"
    with pytest.raises(FileNotFoundError, match=r"data/ledger\.json"):
        load_ledger()


# ============================================================================================
# 10. Reference Layout, Exhaustive WCAG Parity, Scaffolder, Preflight & 3D Parity
# ============================================================================================
def test_single_clean_reference_layout():
    assert not (TEMPLATE_ROOT / "sources.txt").exists(), "Duplicate template/sources.txt must be removed"
    canonical_sources = TEMPLATE_ROOT / "references" / "sources.txt"
    assert canonical_sources.is_file(), "Canonical template/references/sources.txt must exist"

    seen_hashes: dict[str, Path] = {}
    for path in TEMPLATE_ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or "tests" in path.parts:
            continue
        if path.name == ".gitkeep":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest not in seen_hashes, f"Duplicate file detected: {path} duplicates {seen_hashes[digest]}"
        seen_hashes[digest] = path


def test_exact_wcag_22_srgb_linearization_threshold():
    theme_src = Path(theme.__file__).read_text(encoding="utf-8")
    assert "0.04045" in theme_src, "theme must use exact WCAG 2.2 0.04045 threshold"
    assert theme._lin(0) == pytest.approx(0.0)
    assert theme._lin(255) == pytest.approx(1.0)
    assert theme._lin(10) == pytest.approx((10 / 255.0) / 12.92)

    for mod in (theme, arabic_text):
        src = Path(mod.__file__).read_text(encoding="utf-8")
        assert "0.03928" not in src, f"{mod.__name__} still contains legacy 0.03928 threshold"
        assert mod.luminance("#12002B") == pytest.approx(theme.luminance("#12002B"))
        lin_fn = getattr(mod, "_lin", None) or getattr(getattr(mod, "_MOD", None), "_lin", None)
        assert lin_fn is not None, f"{mod.__name__} must expose or delegate _lin"
        assert lin_fn(0) == pytest.approx(0.0)
        assert lin_fn(255) == pytest.approx(1.0)
        assert lin_fn(10) == pytest.approx(theme._lin(10))


def test_exhaustive_wcag_palette_parity_and_blind_spot_detection():
    theme.validate_palette()

    for bg_name in ("BG", "SURFACE", "INDIGO"):
        bg_hex = getattr(theme.C, bg_name)
        for fg_name in ("TEXT", "TEXT_MUTED", "ACCENT", "WARN", "GOOD", "BAD"):
            ratio = theme.contrast_ratio(getattr(theme.C, fg_name), bg_hex)
            assert ratio >= 4.5, f"{fg_name} on {bg_name} = {ratio:.2f}:1 (< 4.5:1)"

        for idx, col in enumerate(theme.C.DATA):
            ratio = theme.contrast_ratio(col, bg_hex)
            assert ratio >= 4.5, f"DATA[{idx}] ({col}) on {bg_name} = {ratio:.2f}:1 (< 4.5:1)"

        for ui_name in ("TRACK", "BORDER"):
            ratio = theme.contrast_ratio(getattr(theme.C, ui_name), bg_hex)
            assert ratio >= 3.0, f"{ui_name} on {bg_name} = {ratio:.2f}:1 (< 3.0:1 SC 1.4.11)"

    def _clone(**overrides):
        data = dict(vars(theme.C))
        data["DATA"] = list(theme.C.DATA)
        data.update(overrides)
        return SimpleNamespace(**data)

    with pytest.raises(ValueError, match="GOOD on INDIGO"):
        theme.validate_palette(_clone(GOOD="#009E73"))

    with pytest.raises(ValueError, match="BAD on INDIGO"):
        theme.validate_palette(_clone(BAD="#E66B14"))

    bad_data = list(theme.C.DATA)
    bad_data[4] = "#0072B2"
    with pytest.raises(ValueError, match=r"DATA\[4\]"):
        theme.validate_palette(_clone(DATA=bad_data))

    with pytest.raises(ValueError, match="TRACK on SURFACE"):
        theme.validate_palette(_clone(TRACK="#241047"))

    with pytest.raises(ValueError, match="BORDER on BG"):
        theme.validate_palette(_clone(BORDER="#12002B"))


def test_new_project_scaffolder_and_security(tmp_path):
    dest = tmp_path / "ep01_fiber"
    rc = new_project.main([str(dest), "--title", "سرعة الألياف الضوئية", "--name", "ep01_fiber"])
    assert rc == 0

    assert (dest / "Makefile").is_file()
    assert "NAME ?= ep01_fiber" in (dest / "Makefile").read_text(encoding="utf-8")
    assert "سرعة الألياف الضوئية" in (dest / "data" / "script_ar.txt").read_text(encoding="utf-8")
    assert (dest / "brand" / "theme.py").is_file()
    assert (dest / "brand" / "three_d.py").is_file()
    assert (dest / "brand" / "__init__.py").is_file()
    assert (dest / "scripts" / "preflight.py").is_file()
    assert (dest / "scripts" / "qc.py").is_file()
    assert (dest / "references" / "sources.txt").is_file()
    assert (dest / "audio" / ".gitkeep").is_file()
    assert (dest / "clips" / ".gitkeep").is_file()
    assert (dest / "thumbnails" / ".gitkeep").is_file()
    assert (dest / "qc" / ".gitkeep").is_file()
    assert (dest / "chapters" / "shots01_intro.py").is_file()
    assert (dest / "episode_config.py").is_file()
    assert (dest / "episode_facts.py").is_file()

    assert not (dest / "sources.txt").exists()
    assert not (dest / "tests").exists()
    assert not (dest / "scripts" / "arabic_text.py").exists()

    with pytest.raises(FileExistsError, match="not empty"):
        new_project.scaffold_project(dest)

    with pytest.raises(ValueError, match="traversal"):
        new_project.scaffold_project(tmp_path / ".." / "escaped")

    with pytest.raises(ValueError, match="escapes allowed base directory"):
        new_project.scaffold_project("../escaped", base_dir=tmp_path)

    with pytest.raises(ValueError, match="template source directory"):
        new_project.scaffold_project(TEMPLATE_ROOT / "nested_bad")

    with pytest.raises(ValueError, match="Project name"):
        new_project.scaffold_project(tmp_path / "bad_slug", name="../evil;rm")


def test_new_project_scaffolder_ready_for_build_and_qc(tmp_path):
    """Scaffolded episode must work out-of-the-box with build_video and qc_local."""
    from pipeline import build_video, episode, qc_local, shot_discovery

    slug = "ep02-cloud-demo"
    dest = new_project.scaffold_project(
        slug,
        title="سحابة كوكل الوطنية",
        in_videos=True,
        repo_root=tmp_path,
        template_root=TEMPLATE_ROOT,
    )
    assert dest == (tmp_path / "videos" / slug).resolve()

    shot_file = dest / "chapters" / "shots01_intro.py"
    assert shot_file.is_file()
    shot_src = shot_file.read_text(encoding="utf-8")
    assert "class S01Intro(SyncedScene):" in shot_src
    assert "from components.arabic import" in shot_src
    assert "سحابة كوكل الوطنية" in shot_src

    shot_discovery.clear_shot_ast_cache()
    by_name, by_file = shot_discovery.discover_shot_classes(repo_root=tmp_path, episode=slug)
    assert "S01Intro" in by_name
    assert len(by_file) == 1

    clip_targets = build_video.discover_episode_clip_targets(repo_root=tmp_path, episode=slug)
    assert len(clip_targets) == 1
    assert clip_targets[0][1] == "S01Intro"

    cfg = episode.load_episode_config(slug, repo_root=tmp_path)
    assert cfg is not None
    assert cfg.EPISODE_SLUG == slug
    assert cfg.CANONICAL_PRIMARY_TITLE_AR == "سحابة كوكل الوطنية"
    assert cfg.CANONICAL_SCRIPT_FILENAME == "script.txt"

    facts_path = dest / "episode_facts.py"
    assert facts_path.is_file()
    assert "EPISODE_FACTS" in facts_path.read_text(encoding="utf-8")

    audit = qc_local.audit_clips_directory(episode_dir=dest, repo_root=tmp_path, require_exists=False)
    assert audit["exists"] is True
    assert audit["declared_scenes_count"] == 1
    assert audit["non_hd_files"] == []
    assert audit["violations"] == []

    with pytest.raises(ValueError, match="كوكل"):
        new_project.scaffold_project(tmp_path / "bad_term", title="خدمات غوغل")


def test_preflight_pass_fail_and_json_mode(capsys, monkeypatch):
    ok_font_proc = SimpleNamespace(
        returncode=0,
        stdout="Noto Kufi Arabic:style=Regular\nNoto Kufi Arabic:style=Bold\n",
    )
    ok_report = preflight.run_preflight(
        which_fn=lambda cmd: f"/usr/bin/{cmd}",
        import_fn=lambda name: SimpleNamespace(__version__="1.0.0"),
        run_fn=lambda _cmd: ok_font_proc,
        version_info=(3, 12, 3),
    )
    assert ok_report["status"] == "PASS"
    assert ok_report["summary"]["required_failures"] == 0

    no_bold_proc = SimpleNamespace(
        returncode=0,
        stdout="Noto Kufi Arabic:style=Regular\nNoto Kufi Arabic:style=SemiBold\n",
    )
    fail_font = preflight.run_preflight(
        which_fn=lambda cmd: f"/usr/bin/{cmd}",
        import_fn=lambda name: SimpleNamespace(__version__="1.0.0"),
        run_fn=lambda _cmd: no_bold_proc,
        version_info=(3, 12, 3),
    )
    assert fail_font["status"] == "FAIL"
    font_chk = next(c for c in fail_font["checks"] if c["name"] == "font:Noto Kufi Arabic")
    assert font_chk["ok"] is False
    assert "Bold" in font_chk["detail"]
    assert "fonts-noto-core" in font_chk["fix"]

    def _which_no_opt(cmd):
        return None if cmd in {"typst", "espeak-ng"} else f"/usr/bin/{cmd}"

    def _import_no_typst(name):
        if name == "typst":
            raise ImportError("no typst")
        return SimpleNamespace(__version__="1.0.0")

    opt_default = preflight.run_preflight(
        strict_optional=False,
        which_fn=_which_no_opt,
        import_fn=_import_no_typst,
        run_fn=lambda _cmd: ok_font_proc,
        version_info=(3, 12, 3),
    )
    assert opt_default["status"] == "PASS"
    assert opt_default["summary"]["optional_warnings"] == 3

    opt_strict = preflight.run_preflight(
        strict_optional=True,
        which_fn=_which_no_opt,
        import_fn=_import_no_typst,
        run_fn=lambda _cmd: ok_font_proc,
        version_info=(3, 12, 3),
    )
    assert opt_strict["status"] == "FAIL"

    monkeypatch.setattr(preflight, "run_preflight", lambda strict_optional=False: ok_report)
    assert preflight.main(["--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["status"] == "PASS"

    mk_text = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "preflight:" in mk_text
    assert "scripts/preflight.py" in mk_text


def test_brand_three_d_headless_exports():
    import brand.three_d as three_d

    expected_exports = (
        "frame_3d_safe",
        "bar_chart_3d",
        "column_chart_3d",
        "radial_gauge_3d",
        "arc_gauge_3d",
        "orbital_network_3d",
        "institutional_plaque_3d",
        "building_tower_3d",
    )
    for name in expected_exports:
        assert hasattr(three_d, name), f"Missing {name} in template/brand/three_d.py"
        assert hasattr(brand, name), f"Missing {name} re-export in template/brand/__init__.py"
    assert three_d.column_chart_3d is three_d.bar_chart_3d
    assert three_d.arc_gauge_3d is three_d.radial_gauge_3d


def test_brand_three_d_builders_api_parity(monkeypatch):
    np = pytest.importorskip("numpy")
    import brand.three_d as three_d

    class _Stub3DMob:
        def __init__(self, width=1.0, height=1.0, depth=0.5, cx=0.0, cy=0.0, cz=0.0, **kw):
            self._width, self._height, self._depth = float(width), float(height), float(depth)
            self._cx, self._cy, self._cz = float(cx), float(cy), float(cz)
            self.submobjects = []
            for k, v in kw.items():
                setattr(self, k, v)

        @property
        def width(self):
            return self._width

        @property
        def height(self):
            return self._height

        @property
        def depth(self):
            return self._depth

        def get_left(self):
            return [self._cx - self._width / 2.0, self._cy, self._cz]

        def get_right(self):
            return [self._cx + self._width / 2.0, self._cy, self._cz]

        def get_bottom(self):
            return [self._cx, self._cy - self._height / 2.0, self._cz]

        def get_top(self):
            return [self._cx, self._cy + self._height / 2.0, self._cz]

        def get_x(self):
            return self._cx

        def get_y(self):
            return self._cy

        def get_z(self):
            return self._cz

        def get_center(self):
            return [self._cx, self._cy, self._cz]

        def shift(self, dx, dy=0.0, dz=0.0):
            if hasattr(dx, "__len__"):
                vec = dx
                dx = float(vec[0])
                dy = float(vec[1]) if len(vec) > 1 else 0.0
                dz = float(vec[2]) if len(vec) > 2 else 0.0
            self._cx += dx
            self._cy += dy
            self._cz += dz
            for s in self.submobjects:
                s.shift(dx, dy, dz)
            return self

        def move_to(self, target):
            tx, ty = float(target[0]), float(target[1])
            tz = float(target[2]) if len(target) > 2 else 0.0
            return self.shift(tx - self._cx, ty - self._cy, tz - self._cz)

        def scale(self, factor):
            f = float(factor)
            self._width *= f
            self._height *= f
            self._depth *= f
            for s in self.submobjects:
                s.scale(f)
            return self

        def rotate(self, angle, axis=None):
            return self

        def align_to(self, point, direction):
            return self

        def scale_to_fit_width(self, w):
            if self._width > 0:
                self.scale(float(w) / self._width)
            return self

        def scale_to_fit_height(self, h):
            if self._height > 0:
                self.scale(float(h) / self._height)
            return self

        def set_x(self, x):
            self._cx = float(x)
            return self

        def set_y(self, y):
            self._cy = float(y)
            return self

        def set_z(self, z):
            self._cz = float(z)
            return self

        def set_z_index(self, _z):
            return self

        def set_color(self, color):
            self.fill_color = color
            return self

        def set_fill(self, color=None, opacity=None):
            if color is not None:
                self.fill_color = color
            return self

        def set_stroke(self, color=None, width=None, opacity=None):
            return self

        def get_family(self):
            return [self]

        def next_to(self, other, direction=(0, -1, 0), buff=0.25, aligned_edge=None):
            dx, dy = direction[0], direction[1]
            ox, oy = other.get_center()[0], other.get_center()[1]
            if dx != 0:
                tx = ox + (1 if dx > 0 else -1) * (other.width / 2.0 + self.width / 2.0 + buff)
                self.move_to([tx, oy, self._cz])
            else:
                ty = oy + (1 if dy > 0 else -1) * (other.height / 2.0 + self.height / 2.0 + buff)
                self.move_to([ox, ty, self._cz])
            return self

    class _Stub3DVGroup(_Stub3DMob):
        def __init__(self, *mobs):
            super().__init__(width=0.0, height=0.0, depth=0.0)
            self.submobjects = list(mobs)
            self._recompute()

        def __getitem__(self, idx):
            return self.submobjects[idx]

        def __len__(self):
            return len(self.submobjects)

        def add(self, *mobs):
            self.submobjects.extend(mobs)
            self._recompute()
            return self

        def get_family(self):
            out = [self]
            for m in self.submobjects:
                out.extend(m.get_family())
            return out

        def _recompute(self):
            if not self.submobjects:
                self._width = self._height = 0.0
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
            dx, dy = direction[0], direction[1]
            cursor = 0.0
            if dx > 0:
                for m in self.submobjects:
                    m.move_to([cursor + m.width / 2.0, 0.0, 0.0])
                    cursor += m.width + buff
            elif dy < 0:
                for m in self.submobjects:
                    m.move_to([0.0, cursor - m.height / 2.0, 0.0])
                    cursor -= m.height + buff
            self._recompute()
            return self

    fake_manim = types.ModuleType("manim")
    fake_manim.BOLD = "BOLD"
    fake_manim.DOWN = np.array([0.0, -1.0, 0.0])
    fake_manim.LEFT = np.array([-1.0, 0.0, 0.0])
    fake_manim.RIGHT = np.array([1.0, 0.0, 0.0])
    fake_manim.UP = np.array([0.0, 1.0, 0.0])
    fake_manim.OUT = np.array([0.0, 0.0, 1.0])
    fake_manim.ORIGIN = np.array([0.0, 0.0, 0.0])
    fake_manim.X_AXIS = np.array([1.0, 0.0, 0.0])
    fake_manim.Y_AXIS = np.array([0.0, 1.0, 0.0])
    fake_manim.VGroup = _Stub3DVGroup
    fake_manim.Group = _Stub3DVGroup
    fake_manim.Prism = lambda dimensions=(1, 1, 1), **kw: _Stub3DMob(
        width=dimensions[0], height=dimensions[1], depth=dimensions[2], **kw
    )
    fake_manim.Sphere = lambda radius=0.5, **kw: _Stub3DMob(width=2 * radius, height=2 * radius, depth=2 * radius, **kw)
    fake_manim.Cylinder = lambda radius=0.5, height=0.5, **kw: _Stub3DMob(
        width=2 * radius, height=2 * radius, depth=height, **kw
    )
    fake_manim.Torus = lambda major_radius=1.0, minor_radius=0.1, **kw: _Stub3DMob(
        width=2 * (major_radius + minor_radius), height=2 * (major_radius + minor_radius), **kw
    )
    fake_manim.Surface = lambda func, u_range=(0, 1), v_range=(0, 1), **kw: _Stub3DMob(width=2.0, height=2.0, **kw)
    fake_manim.Line3D = lambda start=(0, 0, 0), end=(1, 0, 0), **kw: _Stub3DMob(width=1.0, height=0.1, **kw)
    fake_manim.Line = lambda start, end, **kw: _Stub3DMob(
        width=abs(end[0] - start[0]) or 0.05, height=abs(end[1] - start[1]) or 0.05, **kw
    )
    fake_manim.Circle = lambda radius=0.1, **kw: _Stub3DMob(width=2 * radius, height=2 * radius, **kw)
    fake_manim.Rectangle = lambda width=1.0, height=0.5, **kw: _Stub3DMob(width=width, height=height, **kw)
    fake_manim.RoundedRectangle = fake_manim.Rectangle
    fake_manim.DecimalNumber = lambda value, **kw: _Stub3DMob(width=0.8, height=0.5, text=str(value), **kw)
    fake_manim.Text = lambda text, font=None, weight=None, font_size=40, color="#FFFFFF", **kw: _Stub3DMob(
        width=max(0.4, len(str(text)) * 0.2),
        height=float(font_size) / 72.0,
        text=str(text),
        font=font,
        font_size=font_size,
        fill_color=color,
        **kw,
    )
    fake_manim.MarkupText = fake_manim.Text
    fake_manim.Arrow = fake_manim.Line
    fake_manim.FadeIn = lambda mob, **kw: mob
    fake_manim.ImageMobject = lambda *_a, **kw: _Stub3DMob(width=1.0, height=1.0, **kw)
    fake_manim.SVGMobject = lambda *_a, **kw: _Stub3DMob(width=1.0, height=1.0, **kw)
    fake_manim.ThreeDScene = object

    fake_ar = types.ModuleType("arabic_text")
    fake_ar.AR_FONT = "Noto Kufi Arabic"
    fake_ar.pop_in = lambda mob, **kw: mob
    fake_ar.write_rtl = lambda mob, **kw: mob
    fake_ar.ar = lambda text, size=38, color="#FFFFFF", **kw: _Stub3DMob(
        width=max(0.6, len(str(text)) * 0.16),
        height=float(size) / 72.0,
        source_text=str(text),
        font="Noto Kufi Arabic",
        font_size=size,
        fill_color=color,
        **kw,
    )

    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    monkeypatch.setitem(sys.modules, "arabic_text", fake_ar)
    monkeypatch.setitem(sys.modules, "components.arabic", fake_ar)
    monkeypatch.delitem(sys.modules, "components.badges", raising=False)
    monkeypatch.delitem(sys.modules, "components.three_d", raising=False)
    monkeypatch.delitem(sys.modules, "brand.components", raising=False)

    chart = three_d.bar_chart_3d([40, 75, 94], labels=["الأول", "الثاني", "الثالث"], is_percent=True)
    assert len(chart.bars) == 3
    assert chart.width <= 2.0 * theme.SAFE_X + 1e-6
    assert chart.callouts[0][1].font == "Noto Kufi Arabic"

    gauge = three_d.radial_gauge_3d(0.72, subtitle="نسبة الإنجاز")
    assert gauge.track.fill_color == theme.C.TRACK
    assert theme.contrast_ratio(gauge.track.fill_color, theme.C.BG) >= 3.0

    net = three_d.orbital_network_3d("النواة", ["عقدة أ", "عقدة ب", "عقدة ج"])
    assert len(net.nodes) == 3
    plaque = three_d.institutional_plaque_3d("الأمن السيبراني", subtitle="تقييم سنوي", value_text="98%")
    assert plaque.width <= 2.0 * theme.SAFE_X + 1e-6
    tower = three_d.building_tower_3d(label="المركز الوطني", floors=4, tilt_deg=(12, -8))
    assert len(tower.tiers) == 4


# ============================================================================================
# 11. Subprocess Timeouts, Concat Quoting, CLI Delimiters, Portable Font Resolution & PEP 585
# ============================================================================================
def _iter_template_py_files():
    for path in sorted(TEMPLATE_ROOT.rglob("*.py")):
        if "__pycache__" in path.parts or "tests" in path.parts:
            continue
        yield path


def test_all_template_subprocess_calls_enforce_explicit_timeout_and_no_shell():
    checked_calls = 0
    promoted_pipeline_files = [
        TEMPLATE_ROOT.parent / "pipeline" / name
        for name in ("finalize.py", "package_delivery.py", "qc_core.py")
        if (TEMPLATE_ROOT.parent / "pipeline" / name).is_file()
    ]
    for path in (*_iter_template_py_files(), *promoted_pipeline_files):
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "os"
                and func.attr == "system"
            ):
                pytest.fail(f"{path}:{node.lineno} uses os.system()")

            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "subprocess"
                and func.attr in {"run", "check_output", "check_call", "call", "Popen"}
            ):
                checked_calls += 1
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg is not None}
                if "shell" in kw_map and isinstance(kw_map["shell"], ast.Constant):
                    assert kw_map["shell"].value is not True, f"{path}:{node.lineno} uses shell=True"
                if func.attr != "Popen":
                    assert "timeout" in kw_map, f"{path}:{node.lineno} subprocess.{func.attr}() missing explicit timeout="
    assert checked_calls >= 9, f"Expected >= 9 audited subprocess calls across template/, found {checked_calls}"


def test_behavioral_timeouts_propagated_across_scripts(monkeypatch):
    seen_timeouts: list[tuple[str, object]] = []

    def _fake_run(cmd, *args, **kwargs):
        seen_timeouts.append((cmd[0], kwargs.get("timeout")))
        return SimpleNamespace(returncode=0, stdout="1.25\n", stderr="")

    monkeypatch.setattr(make_placeholder_voice.subprocess, "run", _fake_run)
    assert make_placeholder_voice.dur("clip.wav") == pytest.approx(1.25)
    assert seen_timeouts[-1] == ("ffprobe", make_placeholder_voice.DEFAULT_FFPROBE_TIMEOUT)

    monkeypatch.setattr(finalize.subprocess, "run", _fake_run)
    finalize.run(["ffmpeg", "-version"])
    assert seen_timeouts[-1] == ("ffmpeg", finalize.DEFAULT_FFMPEG_TIMEOUT)

    def _fake_lead_run(cmd, *args, **kwargs):
        seen_timeouts.append(("lead_peak", kwargs.get("timeout")))
        return SimpleNamespace(returncode=0, stdout=b"\x00" * 16, stderr=b"")

    monkeypatch.setattr(finalize.subprocess, "run", _fake_lead_run)
    assert finalize.lead_peak("mix.wav", samples=4) == 0.0
    assert seen_timeouts[-1] == ("lead_peak", finalize.DEFAULT_FFPROBE_TIMEOUT)

    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")

    def _timeout_run(*_a, **kw):
        raise subprocess.TimeoutExpired(cmd=["ffprobe"], timeout=kw.get("timeout", 1.0))

    monkeypatch.setattr(package_delivery.subprocess, "run", _timeout_run)
    with pytest.raises(RuntimeError, match="timed out"):
        package_delivery.media_facts("clip.mp4", timeout=1.5)


def test_make_placeholder_voice_concat_quoting_and_control_char_rejection():
    assert make_placeholder_voice.format_concat_entry("/tmp/clip0.wav") == "file '/tmp/clip0.wav'\n"
    assert (
        make_placeholder_voice.format_concat_entry("/tmp/o'reilly's_clip.wav")
        == "file '/tmp/o'\\''reilly'\\''s_clip.wav'\n"
    )
    for bad in ("", "clip\nfile '/etc/passwd'", "clip\r.wav", "clip\x00.wav", "clip\x7f.wav"):
        with pytest.raises(ValueError):
            make_placeholder_voice.format_concat_entry(bad)


def test_cli_option_delimiters_and_leading_hyphen_protection(monkeypatch):
    cmd = make_placeholder_voice.build_espeak_cmd("-v evil --stdout", "-raw0.wav", speed=140)
    assert cmd[-2:] == ["--", "-v evil --stdout"]
    assert cmd[cmd.index("-w") + 1] == "./-raw0.wav"

    mix_cmd = finalize.build_mix_cmd("-voice.wav", [{"file": "-sfx.wav", "t": 0.5, "gain_db": -6}], "-bed.wav", -20.0, 5.0, "-mix.wav")
    assert "./-voice.wav" in mix_cmd
    assert "./-sfx.wav" in mix_cmd
    assert "./-bed.wav" in mix_cmd
    assert mix_cmd[-1] == "./-mix.wav"

    norm_cmd = finalize.build_normalise_pass2_cmd(
        "-src.wav",
        "-dst.wav",
        -14.0,
        -1.0,
        {"input_i": -16, "input_tp": -2, "input_lra": 5, "input_thresh": -26, "target_offset": 0.1},
    )
    assert norm_cmd[norm_cmd.index("-i") + 1] == "./-src.wav"
    assert norm_cmd[-1] == "./-dst.wav"

    captured = {}
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")

    def _capture_ffprobe(cmd, *a, **kw):
        captured["cmd"] = cmd
        captured["timeout"] = kw.get("timeout")
        return SimpleNamespace(returncode=0, stdout=json.dumps({"streams": [{"codec_type": "video"}], "format": {"duration": "3.0"}}))

    monkeypatch.setattr(package_delivery.subprocess, "run", _capture_ffprobe)
    facts = package_delivery.media_facts("-clip.mp4")
    assert facts is not None
    assert captured["cmd"][-2:] == ["-i", "./-clip.mp4"]
    assert captured["timeout"] == package_delivery.DEFAULT_FFPROBE_TIMEOUT

    with pytest.raises(ValueError):
        package_delivery.media_facts("bad\x00.mp4")
    with pytest.raises(ValueError):
        qc._safe_ffmpeg_io_path("bad\n.mp4")
    with pytest.raises(ValueError):
        finalize._safe_ffmpeg_io_path("bad\x7f.mp4")


def test_resolve_kufi_font_path_env_overrides_and_strict_enforcement(tmp_path):
    valid_font = tmp_path / "NotoKufiArabic-Bold.ttf"
    valid_font.write_bytes(b"fake-ttf")

    resolved = theme.resolve_kufi_font_path(
        weight="Bold",
        env={"MANIM_KUFI_FONT_PATH": str(valid_font)},
        which_fn=lambda _c: None,
    )
    assert resolved == str(valid_font)

    resolved2 = arabic_text.resolve_kufi_font_path(
        weight="Bold",
        env={"NOTO_KUFI_ARABIC_FONT_PATH": str(valid_font)},
        which_fn=lambda _c: None,
    )
    assert resolved2 == str(valid_font)
    assert brand.resolve_kufi_font_path is brand.theme.resolve_kufi_font_path
    assert Path(brand.resolve_kufi_font_path.__code__.co_filename).resolve() == Path(theme.__file__).resolve()

    resolved_dir = theme.resolve_kufi_font_path(
        weight="Bold",
        env={"MANIM_FONT_DIR": str(tmp_path)},
        platform_name="linux",
        home=tmp_path / "empty_home",
        which_fn=lambda _c: None,
    )
    assert resolved_dir == str(valid_font)

    bad_font = tmp_path / "DejaVuSans-Bold.ttf"
    bad_font.write_bytes(b"fake-ttf")
    with pytest.raises(ValueError, match="Noto Kufi Arabic"):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": str(bad_font)},
            which_fn=lambda _c: None,
        )

    with pytest.raises(FileNotFoundError):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": str(tmp_path / "NotoKufiArabic-Missing.ttf")},
            which_fn=lambda _c: None,
        )

    with pytest.raises(ValueError):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": f"{valid_font}\n"},
            which_fn=lambda _c: None,
        )
    with pytest.raises(ValueError):
        theme.resolve_kufi_font_path(weight="-Bold", env={}, which_fn=lambda _c: None)


def test_resolve_kufi_font_path_cross_platform_linux_macos_windows(tmp_path):
    mac_home = tmp_path / "mac_home"
    mac_font = mac_home / "Library" / "Fonts" / "NotoKufiArabic-Bold.ttf"
    mac_font.parent.mkdir(parents=True)
    mac_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="darwin",
            home=mac_home,
            env={},
            which_fn=lambda _c: None,
        )
        == str(mac_font)
    )

    win_local = tmp_path / "win_local"
    win_font = win_local / "Microsoft" / "Windows" / "Fonts" / "NotoKufiArabic-Bold.ttf"
    win_font.parent.mkdir(parents=True)
    win_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="win32",
            home=tmp_path / "win_home",
            env={"LOCALAPPDATA": str(win_local), "WINDIR": str(tmp_path / "empty_win")},
            which_fn=lambda _c: None,
        )
        == str(win_font)
    )

    xdg_home = tmp_path / "xdg"
    linux_font = xdg_home / "fonts" / "noto" / "NotoKufiArabic-Regular.otf"
    linux_font.parent.mkdir(parents=True)
    linux_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Regular",
            platform_name="linux",
            home=tmp_path / "linux_home",
            env={"XDG_DATA_HOME": str(xdg_home)},
            which_fn=lambda _c: None,
        )
        == str(linux_font)
    )


def test_resolve_kufi_font_path_fc_match_delimiter_timeout_and_zero_fallback(tmp_path):
    kufi_ttf = tmp_path / "NotoKufiArabic-Bold.ttf"
    kufi_ttf.write_bytes(b"fake")
    dejavu_ttf = tmp_path / "DejaVuSans-Bold.ttf"
    dejavu_ttf.write_bytes(b"fake")

    seen = {}

    def _run_match(cmd, timeout=None):
        seen["cmd"] = cmd
        seen["timeout"] = timeout
        return SimpleNamespace(returncode=0, stdout=f"{kufi_ttf}\nNoto Kufi Arabic\n")

    resolved = theme.resolve_kufi_font_path(
        weight="Bold",
        platform_name="darwin",
        home=tmp_path / "no_fonts",
        env={},
        which_fn=lambda c: "/usr/bin/fc-match" if c == "fc-match" else None,
        run_fn=_run_match,
        timeout=9,
    )
    assert resolved == str(kufi_ttf)
    assert seen["cmd"] == ["fc-match", "-f", "%{file}\n%{family}", "--", "Noto Kufi Arabic:style=Bold"]
    assert seen["timeout"] == 9

    def _run_fallback(cmd, timeout=None):
        return SimpleNamespace(returncode=0, stdout=f"{dejavu_ttf}\nDejaVu Sans\n")

    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="darwin",
            home=tmp_path / "no_fonts",
            env={},
            which_fn=lambda c: "/usr/bin/fc-match" if c == "fc-match" else None,
            run_fn=_run_fallback,
        )


def test_preflight_portable_font_check_when_fc_list_missing(tmp_path, monkeypatch):
    valid_font = tmp_path / "NotoKufiArabic-Bold.ttf"
    valid_font.write_bytes(b"fake")
    monkeypatch.setenv("MANIM_KUFI_FONT_PATH", str(valid_font))

    chk_ok = preflight._check_noto_kufi_font(
        which_fn=lambda _c: None,
        run_fn=lambda _cmd: pytest.fail("fc-list should not run when unavailable"),
    )
    assert chk_ok["ok"] is True
    assert str(valid_font) in chk_ok["detail"]

    monkeypatch.delenv("MANIM_KUFI_FONT_PATH", raising=False)
    monkeypatch.setattr(
        preflight,
        "load_brand_theme",
        lambda *_a, **_kw: SimpleNamespace(
            resolve_kufi_font_path=lambda **_fkw: (_ for _ in ()).throw(FileNotFoundError("not installed"))
        ),
    )
    chk_fail = preflight._check_noto_kufi_font(
        which_fn=lambda _c: None,
        run_fn=lambda _cmd: pytest.fail("fc-list should not run when unavailable"),
    )
    assert chk_fail["ok"] is False
    assert "MANIM_KUFI_FONT_PATH" in chk_fail["fix"]


def test_pep585_collections_abc_imports_in_mp4_atoms_and_preflight():
    expectations = {
        TEMPLATE_ROOT.parent / "pipeline" / "qc_core.py": "Iterator",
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
