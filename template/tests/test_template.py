"""Consolidated studio template unit & hardening test suite."""
from __future__ import annotations

import ast
import importlib.util
import json
import math
import struct
import sys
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

import layout_lint  # noqa: E402
import make_placeholder_voice  # noqa: E402
import new_project  # noqa: E402
import preflight  # noqa: E402
import theme  # noqa: E402
import thumbnails  # noqa: E402
from pipeline import captions, finalize, package_delivery  # noqa: E402
from pipeline import qc_core as mp4_atoms  # noqa: E402
from pipeline import qc_core as qc  # noqa: E402


def _load_fresh(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


canonical_ar = _load_fresh("template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")


# ---------------------------------------------------------------------------
# 1. Layout, Standards, Theme & WCAG 2.2 AA
# ---------------------------------------------------------------------------

def test_template_layout_standards_and_no_legacy_artifacts():
    assert not (TEMPLATE_ROOT / "references" / "references").exists()
    assert not (SCRIPTS_DIR / "arabic_text.py").exists()
    assert not list(TEMPLATE_ROOT.rglob("IMAGE-SOURCES.md"))
    banned_disclaimer = "رسم" + " " + "توضيحي"
    for py_file in TEMPLATE_ROOT.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        src = py_file.read_text(encoding="utf-8")
        assert banned_disclaimer not in src, f"Banned disclaimer in {py_file}"
        code_lines = [
            ln for ln in src.splitlines()
            if not ln.lstrip().startswith("#") and "removed" not in ln.lower() and "replaces" not in ln.lower()
        ]
        joined = "\n".join(code_lines)
        assert "class WriteRTL" not in joined and "def write_rtl" not in joined
    for mod_path in (BRAND_DIR / "components.py", BRAND_DIR / "three_d.py"):
        assert "DecimalNumber(" not in mod_path.read_text(encoding="utf-8")
    assert "class SyncedScene(ThreeDScene):" in (SCRIPTS_DIR / "synced_scene.py").read_text(encoding="utf-8")
    pytest.importorskip("manim")
    tpl_comp = _load_fresh("template_brand_components", BRAND_DIR / "components.py")
    with pytest.raises(ValueError):
        tpl_comp._sanitize_template_svg('<!DOCTYPE svg><svg xmlns="http://www.w3.org/2000/svg"/>')
    dirty_svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xhtml="http://www.w3.org/1999/xhtml" '
        'xml:base="https://evil.test/" onload="alert(1)">'
        "<xhtml:script>bad()</xhtml:script>"
        '<a href="https://evil.test/x"><rect width="10" height="10" onclick="x()"/></a>'
        "</svg>"
    )
    cleaned = tpl_comp._sanitize_template_svg_fallback(dirty_svg).lower()
    assert "script" not in cleaned and "bad()" not in cleaned
    assert "base=" not in cleaned and "evil.test" not in cleaned
    assert "onload" not in cleaned and "onclick" not in cleaned
    assert "<rect" in cleaned


def test_theme_smpte_wcag_and_single_source_of_truth():
    assert theme.SAFE_X == pytest.approx(5.68, abs=0.05)
    assert theme.SAFE_Y == pytest.approx(3.2, abs=0.05)
    assert theme.FONT == "Noto Kufi Arabic"
    assert theme.MIN_FONT_SIZE >= 38
    pairs = theme.validate_all_wcag_pairs()
    assert len(pairs) >= 12
    for fg_name, bg_name, ratio, is_large in pairs:
        assert ratio >= (3.0 if is_large else 4.5), f"{fg_name}/{bg_name} contrast {ratio:.2f}"
    for fn_name in ("_lin", "luminance", "contrast_ratio", "wcag_ok", "best_text_color", "ensure_contrast"):
        assert getattr(canonical_ar, fn_name) is getattr(theme, fn_name)
    src_lint = (SCRIPTS_DIR / "layout_lint.py").read_text(encoding="utf-8")
    assert "0.04045" in src_lint and "0.03928" not in src_lint
    assert "import numpy" not in src_lint
    for hx in ("#000000", "#FFFFFF", "#12002B", "#56B4E9", "#E69F00"):
        assert layout_lint._lum(hx) == pytest.approx(theme.luminance(hx), rel=1e-9, abs=1e-12)


def test_arabic_text_preparation_and_wcag_helpers():
    assert hasattr(canonical_ar, "RevealRTL") and hasattr(canonical_ar, "PopIn")
    assert not hasattr(canonical_ar, "WriteRTL")
    prepared = canonical_ar.prepare_arabic_text("إِنَّ الأَليافَ... هل؟ 50%", allow_latin=True)
    assert "إن" in prepared and "…" in prepared and "؟" in prepared and "٪" in prepared
    assert f"{canonical_ar.LRI}50{canonical_ar.PDI}" in prepared
    assert prepared.startswith(canonical_ar.RLM)
    with pytest.raises(ValueError):
        canonical_ar.prepare_arabic_text("سرعة 4K")
    assert canonical_ar.wcag_ok("#FFFFFF", "#12002B") is True
    assert canonical_ar.wcag_ok("#241047", "#12002B") is False
    assert canonical_ar.wcag_ok(canonical_ar.ensure_contrast("#241047", "#12002B"), "#12002B") is True


def test_arabic_bidi_numerals_nest_marks_middots_and_zero_raw_text_bypasses():
    from components import arabic as comp_ar

    # 1. Static AST audit: 0 raw MarkupText() / Text() calls outside components/arabic.py
    scan_dirs = (
        REPO_ROOT / "components",
        REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters",
        REPO_ROOT / "template",
        REPO_ROOT / "pipeline",
    )
    allowed_file = (REPO_ROOT / "components" / "arabic.py").resolve()
    violations: list[str] = []
    for base in scan_dirs:
        if not base.exists():
            continue
        for py_file in base.rglob("*.py"):
            if "tests" in py_file.parts or py_file.resolve() == allowed_file:
                continue
            tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
            for node in ast.walk(tree):
                if isinstance(node, ast.Call):
                    fn = node.func
                    name = fn.id if isinstance(fn, ast.Name) else (fn.attr if isinstance(fn, ast.Attribute) else None)
                    if name in ("MarkupText", "Text"):
                        violations.append(f"{py_file.relative_to(REPO_ROOT)}:{node.lineno}:{name}")
    assert violations == [], f"Unexpected raw Text/MarkupText bypasses: {violations}"

    # 2. Numeral unification & BiDi auto-isolation (percentage ranges, additive formulas, dates, currency, Latin)
    assert comp_ar.normalize_numerals("٥.٦ و ٥٬٠٠٠ و ۱۲۳") == "5.6 و 5,000 و 123"
    pct_range = comp_ar.prepare_arabic_text("هامش افتراضي ١٠٪ – ٢٠٪")
    assert pct_range == f"هامش افتراضي {comp_ar.LRI}10٪\u00a0–\u00a020٪{comp_ar.PDI}"
    add_expr = comp_ar.prepare_arabic_text("٢.٥٪ + ٢٢٥ دولياً")
    assert add_expr.startswith(f"{comp_ar.LRI}2.5٪\u00a0+\u00a0225{comp_ar.PDI}")
    date_iso = comp_ar.prepare_arabic_text("٢٦/١٢ ← ٢٩/١٢")
    assert date_iso == f"{comp_ar.RLI}{comp_ar.LRI}26/12{comp_ar.PDI}\u00a0←\u00a0{comp_ar.LRI}29/12{comp_ar.PDI}{comp_ar.PDI}"
    assert comp_ar.prepare_arabic_text("26←29/12") == (
        f"{comp_ar.RLI}{comp_ar.LRI}26{comp_ar.PDI}\u00a0←\u00a0{comp_ar.LRI}29/12{comp_ar.PDI}{comp_ar.PDI}"
    )
    currency_iso = comp_ar.prepare_arabic_text("$5.6B مبيعات كوكل", allow_latin=True)
    assert currency_iso == f"{comp_ar.LRI}$5.6B{comp_ar.PDI} مبيعات كوكل"
    assert comp_ar.prepare_arabic_text("v = c / n", allow_latin=True) == f"{comp_ar.LRI}v\u00a0=\u00a0c\u00a0/\u00a0n{comp_ar.PDI}"
    assert comp_ar.prepare_arabic_text("-15%") == f"{comp_ar.LRI}-15٪{comp_ar.PDI}"
    assert comp_ar.prepare_arabic_text("10%%") == f"{comp_ar.LRI}10٪{comp_ar.PDI}"
    for sample, allow_lat in (
        (pct_range, False),
        (add_expr, False),
        (date_iso, False),
        (f"{comp_ar.ar_numeric_expr('٢.٥٪ + ٢٢٥')} دينار", False),
        (comp_ar.ar_date_range("26/12", "29/12"), False),
        (currency_iso, True),
    ):
        assert comp_ar.prepare_arabic_text(sample, allow_latin=allow_lat) == sample

    # 3. _nest_marks() preserves 3-dot ث (e.g. متحدث الوزارة) without collapsing apex dot into bowl
    class _Col:
        def __init__(self, vals):
            self._vals = list(vals)

        def min(self):
            return min(self._vals)

        def max(self):
            return max(self._vals)

    class _Pts:
        def __init__(self, rows):
            self._rows = [list(r) for r in rows]

        def __len__(self):
            return len(self._rows)

        def copy(self):
            return _Pts(self._rows)

        def __getitem__(self, key):
            r, c = key
            if isinstance(r, slice):
                return _Col(row[c] for row in self._rows[r])
            return self._rows[r][c]

        def __setitem__(self, key, val):
            r, c = key
            if isinstance(r, slice):
                for row, v in zip(self._rows[r], val._vals if isinstance(val, _Col) else val):
                    row[c] = v
            else:
                self._rows[r][c] = val

    _Col.__add__ = lambda self, delta: _Col(v + delta for v in self._vals)  # type: ignore[method-assign]

    def _rect_pts(x0, x1, y0, y1):
        return [[x0, y0, 0.0], [x1, y0, 0.0], [x1, y1, 0.0], [x0, y1, 0.0]]

    class _FakeGlyph:
        def __init__(self, sub_rects):
            self._subs = [_Pts(_rect_pts(*r)) for r in sub_rects]
            self.points = _Pts([pt for s in self._subs for pt in s._rows])

        def get_subpaths(self):
            return self._subs

        def set_points(self, pts):
            self.points = pts
            pos = 0
            for idx, s in enumerate(self._subs):
                self._subs[idx] = _Pts(pts._rows[pos : pos + len(s)])
                pos += len(s)

    # Isolated ث in متحدث الوزارة: bowl body + 2 nestled base dots + 1 apex dot at gap=0.12em > 0.09em
    theh_glyph = _FakeGlyph([
        (0.00, 0.90, 0.00, 0.35),  # bowl body
        (0.24, 0.38, 0.24, 0.37),  # lower-left dot (nestled inside bowl vertical span)
        (0.52, 0.66, 0.24, 0.37),  # lower-right dot (nestled inside bowl vertical span)
        (0.38, 0.52, 0.47, 0.60),  # upper apex 3rd dot
    ])
    mob_theh = SimpleNamespace(submobjects=[theh_glyph])
    comp_ar._nest_marks(mob_theh, 72.0)
    assert mob_theh._nested == {}, f"3-dot ث apex dot must not collapse: {mob_theh._nested}"

    # Lone genuinely floating anomalous dot still nests cleanly toward _DOT_GAP_EM
    floating_glyph = _FakeGlyph([
        (0.00, 0.80, 0.00, 0.30),
        (0.32, 0.44, 0.50, 0.62),  # gap = 0.20em > 0.09em, no nestled companions
    ])
    mob_float = SimpleNamespace(submobjects=[floating_glyph])
    comp_ar._nest_marks(mob_float, 72.0)
    assert (0, 1) in mob_float._nested and mob_float._nested[(0, 1)][1] < 0.0

    # 4. split_arabic_lines() never leaves dangling middots or splits NBSP-bound BiDi isolates
    for phrase, n_lines in (
        ("المطلوب نشره: المسودة · الكلفة · دراسة الجدوى", 2),
        ("المطلوب نشره: المسودة · الكلفة · دراسة الجدوى", 3),
        ("دراسة منقولة · 133 صفحة", 1),
        ("دراسة منقولة · 133 صفحة", 2),
        ("· نص أول • نص ثاني ·", 2),
        (comp_ar.prepare_arabic_text("هامش ١٠٪ – ٢٠٪ · ضريبة ١٥٪ · صافي الربح"), 2),
        (comp_ar.prepare_arabic_text("هامش ١٠٪ – ٢٠٪ · ضريبة ١٥٪"), 3),
    ):
        wrapped = comp_ar.split_arabic_lines(phrase, n_lines)
        assert wrapped, f"Empty wrap for {phrase!r}"
        for ln in wrapped:
            assert not ln.startswith(("·", "•")) and not ln.endswith(("·", "•")), f"Dangling middot in {ln!r}"
            assert ln.count(comp_ar.LRI) + ln.count(comp_ar.RLI) + ln.count(comp_ar.FSI) == ln.count(comp_ar.PDI), (
                f"Broken BiDi isolate across line wrap: {ln!r}"
            )


def test_resolve_kufi_font_path_env_and_strict(tmp_path):
    env_key = theme.KUFI_FONT_FILE_ENV_VARS[0]
    fake_ttf = tmp_path / "NotoKufiArabic-Bold.ttf"
    fake_ttf.write_bytes(b"TTF")
    resolved = theme.resolve_kufi_font_path(
        "Bold",
        env={env_key: str(fake_ttf)},
        home=tmp_path / "empty_home",
        which_fn=lambda _cmd: None,
    )
    assert Path(resolved) == fake_ttf.resolve()

    with pytest.raises(FileNotFoundError):
        theme.resolve_kufi_font_path(
            "Bold",
            env={env_key: str(tmp_path / "missing.ttf")},
            home=tmp_path / "empty_home",
            platform_name="unknown",
            which_fn=lambda _cmd: None,
        )


# ---------------------------------------------------------------------------
# 2. Subprocess Security, Scaffolder, Preflight & Delivery Packaging
# ---------------------------------------------------------------------------

def test_template_subprocesses_enforce_timeout_and_no_shell():
    for py_file in SCRIPTS_DIR.glob("*.py"):
        tree = ast.parse(py_file.read_text(encoding="utf-8"), filename=str(py_file))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            if isinstance(func, ast.Attribute) and isinstance(func.value, ast.Name) and func.value.id == "subprocess":
                kw = {k.arg: k.value for k in node.keywords if k.arg}
                if "shell" in kw and isinstance(kw["shell"], ast.Constant):
                    assert kw["shell"].value is False, f"shell=True in {py_file}:{node.lineno}"
                if func.attr in {"run", "check_output", "check_call"}:
                    assert "timeout" in kw, f"Missing timeout in {py_file}:{node.lineno}"


def test_new_project_scaffolder_and_security(tmp_path):
    assert thumbnails.load_brand_theme is preflight.load_brand_theme
    assert layout_lint.load_brand_theme is preflight.load_brand_theme
    dest = tmp_path / "demo-episode"
    created = new_project.scaffold_project(dest, title="Demo Episode", base_dir=tmp_path)
    assert created == dest.resolve()
    for rel in ("Makefile", "src/video.py", "brand/theme.py", "scripts/preflight.py", "scripts/synced_scene.py"):
        assert (dest / rel).is_file(), f"Missing scaffolded {rel}"
    with pytest.raises(ValueError):
        new_project.scaffold_project(tmp_path / ".." / "escape", base_dir=tmp_path)


def test_preflight_json_mode(capsys, monkeypatch):
    monkeypatch.setattr(
        preflight,
        "run_preflight",
        lambda **_kw: {"status": "PASS", "checks": [{"name": "font", "ok": True, "detail": "ok"}]},
    )
    rc = preflight.main(["--json"])
    assert rc == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["status"] == "PASS"


def test_make_placeholder_voice_concat_quoting_and_control_char_rejection():
    with pytest.raises(ValueError):
        make_placeholder_voice._reject_control_chars("bad\npath.wav", "path")
    entry = make_placeholder_voice.format_concat_entry("a'b.wav")
    assert entry.startswith("file '") and "'\\''" in entry


def test_package_delivery_collision_and_missing_ffprobe(tmp_path, monkeypatch):
    v1 = tmp_path / "ep.mp4"
    v1.write_bytes(b"\x00\x00\x00\x08ftyp")
    with pytest.raises(ValueError):
        package_delivery.validate_package_files([v1, v1])
    monkeypatch.setattr(package_delivery.shutil, "which", lambda _cmd: None)
    with pytest.raises((FileNotFoundError, RuntimeError, SystemExit)):
        package_delivery.ensure_ffprobe()


def test_template_makefile_strict_qc_and_main_video_only():
    mk = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "pipeline.qc_core" in mk and "pipeline.finalize" in mk
    assert "short" not in mk.lower() or "no shorts" in mk.lower()


# ---------------------------------------------------------------------------
# 3. Captions (RTL marks, CPS/CPL, SRT/VTT roundtrip, BiDi isolates)
# ---------------------------------------------------------------------------

def test_captions_rtl_validation_splitting_and_roundtrip(tmp_path):
    line = "سرعة الإنترنت تصل إلى 100Mbps في 2026."
    marked = captions.apply_rtl_marks(line)
    assert marked.startswith(captions.RLM) and marked.endswith(captions.RLM)
    assert f"{captions.LRI}100Mbps{captions.PDI}" in marked
    assert captions.has_valid_rtl_marks(marked) is True
    assert captions.visible_len(marked) == len(line)

    assert any("RTL" in r for _, r in captions.validate([{"start": 0.0, "end": 2.0, "lines": ["سرعة الإنترنت"]}], require_rtl_marks=True))
    fast = captions.apply_rtl_marks("الكابل الضوئي سريع جدا")
    assert any("cps" in r.lower() for _, r in captions.validate([{"start": 0.0, "end": 1.0, "lines": [fast]}], max_cps=20.0))
    assert captions.validate([{"start": 0.0, "end": 1.2, "lines": [fast]}], max_cps=20.0) == []
    bad = [
        {"start": 0.0, "end": 1.5, "lines": [fast, fast, fast]},
        {"start": 1.4, "end": 3.0, "lines": [fast]},
    ]
    reasons = [r for _, r in captions.validate(bad)]
    assert any("more than 2 lines" in r for r in reasons) and any("overlap" in r for r in reasons)

    words = [
        {"word": w, "start": i * 0.35, "end": i * 0.35 + 0.30}
        for i, w in enumerate(["سرعة", "الإنترنت", "في", "العراق", "تصل", "إلى", "4K60", "بثبات."])
    ]
    cues = captions.build_cues(words, max_cpl=42, max_cps=20.0)
    assert captions.validate(cues, max_cpl=42, max_cps=20.0, require_rtl_marks=True) == []

    words_file = tmp_path / "words.json"
    srt_file = tmp_path / "out.ar.srt"
    vtt_file = tmp_path / "out.ar.vtt"
    words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")
    with pytest.raises(SystemExit) as exc:
        captions.main(["--words", str(words_file), "--srt", str(srt_file), "--vtt", str(vtt_file)])
    assert exc.value.code == 0 and srt_file.is_file() and vtt_file.is_file()
    assert "WEBVTT" in vtt_file.read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 4. MP4 Streaming Atoms, Finalize Security & Audio Standards
# ---------------------------------------------------------------------------

def _box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def test_mp4_atoms_faststart_elst_and_streaming(tmp_path):
    elst = _box(b"elst", b"\x00" * 16)
    moov = _box(b"moov", _box(b"trak", _box(b"edts", elst)))
    mdat = _box(b"mdat", b"\x00" * 32)

    fast = tmp_path / "fast.mp4"
    fast.write_bytes(_box(b"ftyp", b"isom") + moov + mdat)
    info = mp4_atoms.inspect_mp4(fast)
    assert info["fast_start"] is True and info["edit_list"] is True

    slow = tmp_path / "slow.mp4"
    slow.write_bytes(_box(b"ftyp", b"isom") + mdat + moov)
    assert mp4_atoms.inspect_mp4(slow)["fast_start"] is False

    assert ".read_bytes(" not in (REPO_ROOT / "pipeline" / "qc_core.py").read_text(encoding="utf-8")
    assert "inspect_mp4(" in (REPO_ROOT / "pipeline" / "finalize.py").read_text(encoding="utf-8")


def test_finalize_path_containment_gain_and_float32(tmp_path):
    base = tmp_path / "project"
    (base / "audio").mkdir(parents=True)
    voice = base / "audio" / "voice.wav"
    voice.write_bytes(b"RIFF")
    assert finalize.validate_contained_path("audio/voice.wav", base, label="voice") == voice.resolve()

    for bad in ("../outside.wav", "/etc/passwd"):
        with pytest.raises(ValueError, match="outside allowed base directory"):
            finalize.validate_contained_path(bad, base, label="voice")

    assert finalize.validate_gain_db(-26.0) == -26.0
    for bad_gain in (True, "0;aevalsrc=0", math.nan, math.inf, -60.1, 24.1):
        with pytest.raises(ValueError):
            finalize.validate_gain_db(bad_gain)

    cmd = finalize.build_mix_cmd("audio/voice.wav", [], None, -26.0, 5.0, "mix.wav")
    assert "pcm_f32le" in cmd


# ---------------------------------------------------------------------------
# 5. Flash Screener (WCAG 2.2 SC 2.3.1) & Streaming Safety
# ---------------------------------------------------------------------------

def test_flash_screener_safe_luminance_and_red_flash():
    w, h = 16, 16
    black = bytes([0, 0, 0] * (w * h))
    white = bytes([255, 255, 255] * (w * h))
    red = bytes([255, 0, 0] * (w * h))
    gray = bytes([54, 54, 54] * (w * h))

    safe_res = qc.analyze_rgb_frames([black] * 30, sample_fps=30, width=w, height=h)
    assert safe_res["pass"] is True

    lum_frames = [black if i % 2 == 0 else white for i in range(30)]
    lum_res = qc.analyze_rgb_frames(lum_frames, sample_fps=30, width=w, height=h)
    assert lum_res["pass"] is False and lum_res["general_flash"]["pass"] is False

    red_frames = [gray if i % 2 == 0 else red for i in range(30)]
    red_res = qc.analyze_rgb_frames(red_frames, sample_fps=30, width=w, height=h)
    assert red_res["pass"] is False and red_res["red_flash"]["pass"] is False


# ---------------------------------------------------------------------------
# 6. Thumbnails (Spec, Terminology, No Logo, Geometry & <=2MB JPEG)
# ---------------------------------------------------------------------------

def test_thumbnails_spec_rtl_emblem_and_export(tmp_path):
    spec = thumbnails.validate_thumbnail_spec("الوزارة الرقمية في العراق", subline="بيانات كوكل السحابية", profile="youtube-4k")
    assert spec["width"] == 3840 and spec["height"] == 2160 and spec["logo_allowed"] is False
    assert spec["headline_contrast"] >= 4.5 and spec["accent_contrast"] >= 4.5

    with pytest.raises(ValueError):
        thumbnails.validate_thumbnail_spec("   ")
    with pytest.raises(ValueError, match="exceeds 4 words"):
        thumbnails.validate_thumbnail_spec("واحد اثنان ثلاثة أربعة خمسة")
    with pytest.raises(ValueError, match="كوكل"):
        thumbnails.validate_thumbnail_spec("خدمات \u063a\u0648\u063a\u0644 في العراق")
    with pytest.raises(ValueError, match="forbidden"):
        thumbnails.validate_thumbnail_spec("عنوان", subline="logo_nobg")

    kwargs_ok, mode_ok = thumbnails._rtl_text_kwargs(features_mod=SimpleNamespace(check=lambda f: f == "raqm"))
    assert kwargs_ok == {"direction": "rtl", "language": "ar"} and mode_ok == "raqm"
    assert thumbnails.default_youtube_upload_path("thumbnails/ep_4k.png") == Path("thumbnails/ep_4k_youtube_upload.jpg")

    for profile in thumbnails.COVER_PROFILES:
        width, height, safe_box, ts_box = thumbnails._compute_profile_boxes(profile)
        scale = (width / float(thumbnails.THUMB_WIDTH)) if width >= height else (width / 2160.0)
        (ex0, ey0, ex1, ey1), _ax, margin = thumbnails._compute_emblem_box(width, height, safe_box, ts_box, scale)
        assert ex1 - ex0 == ey1 - ey0 and ey1 <= ts_box[1] - margin

    pil = pytest.importorskip("PIL.Image")
    img = pil.new("RGB", (640, 360), (18, 0, 43))
    out_jpg = tmp_path / "upload.jpg"
    res = thumbnails.export_youtube_upload_jpeg(img, out_jpg, max_bytes=120_000)
    assert out_jpg.is_file() and out_jpg.stat().st_size <= 120_000 and res["youtube_upload_bytes"] <= 120_000
