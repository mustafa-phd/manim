"""Comprehensive unit tests for Wave 2 — Template Parity.

Covers all 4 deliverables inside template/**:
  1. Single clean reference layout (duplicate template/sources.txt removed, canonical references/)
  2. Exhaustive WCAG 2.2 AA contrast parity (0.04045 sRGB, BG/SURFACE/INDIGO/DATA/TRACK/BORDER)
  3. WCAG 2.2 SC 2.3.1 streaming RGB general + saturated red-flash detection in qc.py
  4. Episode scaffolder (new_project.py), environment preflight (preflight.py), and 3D components parity (brand/three_d.py)
"""
from __future__ import annotations

import hashlib
import json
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

import arabic_text
import new_project
import preflight
import qc
import theme


# ============================================================================================
# 1. Single Clean Reference Layout
# ============================================================================================
def test_single_clean_reference_layout():
    assert not (TEMPLATE_ROOT / "sources.txt").exists(), "Duplicate template/sources.txt must be removed"
    canonical_sources = TEMPLATE_ROOT / "references" / "sources.txt"
    assert canonical_sources.is_file(), "Canonical template/references/sources.txt must exist"

    # No duplicate non-empty reference files anywhere in template/
    seen_hashes: dict[str, Path] = {}
    for path in TEMPLATE_ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or "tests" in path.parts:
            continue
        if path.name == ".gitkeep":
            continue
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        assert digest not in seen_hashes, f"Duplicate file detected: {path} duplicates {seen_hashes[digest]}"
        seen_hashes[digest] = path


# ============================================================================================
# 2. WCAG 2.2 AA Exhaustive Contrast Parity
# ============================================================================================
def test_exact_wcag_22_srgb_linearization_threshold():
    # Exact WCAG 2.2 threshold is 0.04045 (c=10 -> 10/255 = 0.0392157 <= 0.04045;
    # c=11 -> 11/255 = 0.043137 > 0.04045). At c=10, 0.0392157/12.92 = 0.00303527.
    # theme.py is the canonical single source of truth; theme_vertical and arabic_text delegate to it.
    theme_src = Path(theme.__file__).read_text(encoding="utf-8")
    assert "0.04045" in theme_src, "theme must use exact WCAG 2.2 0.04045 threshold"
    assert theme._lin(0) == pytest.approx(0.0)
    assert theme._lin(255) == pytest.approx(1.0)
    assert theme._lin(10) == pytest.approx((10 / 255.0) / 12.92)

    canonical_arabic_src = (TEMPLATE_ROOT / "arabic_text.py").read_text(encoding="utf-8")
    assert "0.03928" not in canonical_arabic_src, "template/arabic_text.py still contains legacy 0.03928 threshold"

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
    # Default palette passes exhaustively
    theme.validate_palette()

    # Check all semantic pairs on BG, SURFACE, and INDIGO (>= 4.5:1)
    for bg_name in ("BG", "SURFACE", "INDIGO"):
        bg_hex = getattr(theme.C, bg_name)
        for fg_name in ("TEXT", "TEXT_MUTED", "ACCENT", "WARN", "GOOD", "BAD"):
            ratio = theme.contrast_ratio(getattr(theme.C, fg_name), bg_hex)
            assert ratio >= 4.5, f"{fg_name} on {bg_name} = {ratio:.2f}:1 (< 4.5:1)"

        # Check all DATA series on BG, SURFACE, and INDIGO (>= 4.5:1)
        for idx, col in enumerate(theme.C.DATA):
            ratio = theme.contrast_ratio(col, bg_hex)
            assert ratio >= 4.5, f"DATA[{idx}] ({col}) on {bg_name} = {ratio:.2f}:1 (< 4.5:1)"

        # Check non-text graphical UI tokens (TRACK, BORDER) >= 3.0:1 (SC 1.4.11)
        for ui_name in ("TRACK", "BORDER"):
            ratio = theme.contrast_ratio(getattr(theme.C, ui_name), bg_hex)
            assert ratio >= 3.0, f"{ui_name} on {bg_name} = {ratio:.2f}:1 (< 3.0:1 SC 1.4.11)"

    # Verify zero blind spots: validate_palette() catches every previously failing token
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


# ============================================================================================
# 3. WCAG 2.2 SC 2.3.1 Streaming RGB General + Saturated Red-Flash Detection
# ============================================================================================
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
    # Constant dark indigo frames (12 fps, 2 seconds) -> 0 transitions, PASS
    frames = (_solid_rgb_frame(18, 0, 43) for _ in range(24))
    res = qc.analyze_rgb_frames(frames, sample_fps=12)
    assert res["pass"] is True
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is True
    assert res["max_transitions_in_1s"] == 0
    assert res["frames_analyzed"] == 24


def test_flash_screener_detects_general_luminance_flash():
    # Alternating black (0,0,0) and white (255,255,255) at 12 fps -> >6 transitions/s (>3 flashes/s)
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
    # Pure saturated red (255, 0, 0) has L = 0.2126; green (0, 146, 0) has L ~= 0.205.
    # |delta L| < 0.01 (grayscale/luminance-only check misses this!), while saturated red
    # R/(R+G+B) = 1.0 >= 0.8 and |(R - G - B) * 320| = 320 >= 20 catches it!
    red = _solid_rgb_frame(255, 0, 0)
    iso_green = _solid_rgb_frame(0, 146, 0)
    seq = [red if i % 2 == 0 else iso_green for i in range(12)]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is False
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is False
    assert res["red_flash"]["max_transitions_in_1s"] > 6


def test_flash_screener_ignores_tiny_area_below_wcag_threshold():
    # 2 pixels out of 200 = 1.0% < 2.8% area threshold -> must PASS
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


# ============================================================================================
# 4A. Episode Scaffolder (template/scripts/new_project.py)
# ============================================================================================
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
    assert (dest / "thumbnails" / ".gitkeep").is_file()
    assert (dest / "qc" / ".gitkeep").is_file()

    # No duplicate sources.txt or tests/ copied into episode workspace
    assert not (dest / "sources.txt").exists()
    assert not (dest / "tests").exists()

    # Non-empty dir rejected without --force
    with pytest.raises(FileExistsError, match="not empty"):
        new_project.scaffold_project(dest)

    # Path traversal rejected
    with pytest.raises(ValueError, match="traversal"):
        new_project.scaffold_project(tmp_path / ".." / "escaped")

    with pytest.raises(ValueError, match="escapes allowed base directory"):
        new_project.scaffold_project("../escaped", base_dir=tmp_path)

    with pytest.raises(ValueError, match="template source directory"):
        new_project.scaffold_project(TEMPLATE_ROOT / "nested_bad")

    with pytest.raises(ValueError, match="Project name"):
        new_project.scaffold_project(tmp_path / "bad_slug", name="../evil;rm")


# ============================================================================================
# 4B. Environment Preflight Checker (template/scripts/preflight.py)
# ============================================================================================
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

    # Missing exact Bold weight (only SemiBold present) -> FAIL with actionable fix hint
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

    # Missing optional binaries (typst, espeak-ng) -> PASS by default, FAIL under --strict-optional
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

    # CLI --json output mode + exit code
    monkeypatch.setattr(preflight, "run_preflight", lambda strict_optional=False: ok_report)
    assert preflight.main(["--json"]) == 0
    parsed = json.loads(capsys.readouterr().out)
    assert parsed["status"] == "PASS"

    # Makefile wires `preflight` target
    mk_text = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "preflight:" in mk_text
    assert "scripts/preflight.py" in mk_text


# ============================================================================================
# 4C. 3D Components Parity (template/brand/three_d.py + template/brand/__init__.py)
# ============================================================================================
class _Stub3DMob:
    def __init__(self, width=1.0, height=1.0, depth=0.5, cx=0.0, cy=0.0, cz=0.0, **kw):
        self._width = float(width)
        self._height = float(height)
        self._depth = float(depth)
        self._cx = float(cx)
        self._cy = float(cy)
        self._cz = float(cz)
        self.submobjects = []
        self.kw = kw
        for k, v in kw.items():
            setattr(self, k, v)

    @property
    def width(self):
        return self._width

    @property
    def height(self):
        return self._height

    def get_left(self):
        return [self._cx - self._width / 2.0, self._cy, self._cz]

    def get_right(self):
        return [self._cx + self._width / 2.0, self._cy, self._cz]

    def get_bottom(self):
        return [self._cx, self._cy - self._height / 2.0, self._cz]

    def get_top(self):
        return [self._cx, self._cy + self._height / 2.0, self._cz]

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
        self._rotated = (angle, axis)
        return self

    def align_to(self, point, direction):
        return self

    @property
    def depth(self):
        return self._depth

    def get_x(self):
        return self._cx

    def get_y(self):
        return self._cy

    def get_z(self):
        return self._cz

    def get_center(self):
        return [self._cx, self._cy, self._cz]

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


def test_brand_three_d_headless_import_and_full_api_parity(monkeypatch):
    # 1. Headless import & package re-exports work without Manim installed
    import brand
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

    # 2. Exercise all 3D builders with a deterministic Manim 3D stub
    import numpy as np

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
    fake_manim.Sphere = lambda radius=0.5, **kw: _Stub3DMob(
        width=2 * radius, height=2 * radius, depth=2 * radius, **kw
    )
    fake_manim.Cylinder = lambda radius=0.5, height=0.5, **kw: _Stub3DMob(
        width=2 * radius, height=2 * radius, depth=height, **kw
    )
    fake_manim.Torus = lambda major_radius=1.0, minor_radius=0.1, **kw: _Stub3DMob(
        width=2 * (major_radius + minor_radius), height=2 * (major_radius + minor_radius), **kw
    )
    fake_manim.Surface = lambda func, u_range=(0, 1), v_range=(0, 1), **kw: _Stub3DMob(
        width=2.0, height=2.0, **kw
    )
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
    sys.modules.pop("components.three_d", None)
    sys.modules.pop("brand.components", None)

    # bar_chart_3d with percentages
    chart = three_d.bar_chart_3d([40, 75, 94], labels=["الأول", "الثاني", "الثالث"], is_percent=True)
    assert len(chart.bars) == 3
    assert len(chart.callouts) == 3
    assert len(chart.labels) == 3
    assert chart.width <= 2.0 * theme.SAFE_X + 1e-6
    assert chart.height <= 2.0 * theme.SAFE_Y + 1e-6
    # BiDi-immune pct_num: mark left of digits, strict Noto Kufi Arabic
    first_callout = chart.callouts[0]
    assert first_callout[0].get_right()[0] <= first_callout[1].get_left()[0] + 1e-3
    assert first_callout[1].font == "Noto Kufi Arabic"

    # radial_gauge_3d uses WCAG SC 1.4.11 compliant C.TRACK (not dark C.SURFACE)
    gauge = three_d.radial_gauge_3d(0.72, subtitle="نسبة الإنجاز")
    assert gauge.track.fill_color == theme.C.TRACK
    assert theme.contrast_ratio(gauge.track.fill_color, theme.C.BG) >= 3.0
    assert gauge.readout[1].font == "Noto Kufi Arabic"
    assert gauge.subtitle.font == "Noto Kufi Arabic"

    # orbital_network_3d
    net = three_d.orbital_network_3d("النواة", ["عقدة أ", "عقدة ب", "عقدة ج"])
    assert len(net.nodes) == 3
    assert len(net.connectors) == 3
    assert net.width <= 2.0 * theme.SAFE_X + 1e-6

    # institutional_plaque_3d
    plaque = three_d.institutional_plaque_3d("الأمن السيبراني", subtitle="تقييم سنوي", value_text="98%")
    assert plaque.width <= 2.0 * theme.SAFE_X + 1e-6

    # building_tower_3d
    tower = three_d.building_tower_3d(label="المركز الوطني", floors=4, tilt_deg=(12, -8))
    assert len(tower.tiers) == 4
    assert tower.label_mob.font == "Noto Kufi Arabic"
    assert tower.width <= 2.0 * theme.SAFE_X + 1e-6
