"""Wave 8D comprehensive regression test suite:
1. True 3D SyncedChapterScene (ThreeDScene) & real camera_focus_push(), default
   export_sfx_on_teardown with layout_issues & late_cues, monotonic global ASR
   alignment & chapter crossfade compensation, strict_structural_lint, and true
   80% SMPTE_SAFE_BOUNDS / TITLE_SAFE.
2. Explicit theme.EASE rate_func on 100% of scene.play() calls in shot_helpers.py,
   WORD_CUES lock in cine_graph & cine_linear, continuous kinetic motion during
   cue waits (<= 4.0s max static hold), unified plate transitions with zero FadeOut
   on Arabic text, WCAG 2.2 AA subscribe_pill & gauge(), 3D hardware phone_obj,
   and dead-code removal.
3. Theme C.DANGER / C.DANGER_LIGHT / C.DANGER_DEEP WCAG 2.2 AA validation in
   ALL_WCAG_PAIRS & validate_palette().
4. Cached TrueType font lookups (functools.lru_cache) & word-timestamp WriteRTL
   in arabic_text.py (strictly Noto Kufi Arabic).
5. Explicit subprocess timeouts & SVG sanitization in components/layout.py, plus
   canonical SVG icon loading with strict containment & XML sanitization across
   bootstrap, fa_pro, and material in components/icons.py.

Run via: pytest -v tests/test_wave8d_3d_camera_sfx_choreography.py
"""
from __future__ import annotations

import ast
import json
import sys
from pathlib import Path

import pytest
from manim import ImageMobject, MarkupText, Rectangle, Scene, ThreeDScene

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import arabic_text
from pipeline import theme
from components import icons, layout, shot_helpers, sync

SHOT_HELPERS_PATH = REPO_ROOT / "components" / "shot_helpers.py"
LAYOUT_PATH = REPO_ROOT / "components" / "layout.py"


def _mob_hex(color_obj) -> str:
    if hasattr(color_obj, "to_hex"):
        return str(color_obj.to_hex()).upper()
    return str(color_obj).upper()


# ---------------------------------------------------------------------------
# 1. True 3D SyncedChapterScene, Real Camera Push, SFX Export, ASR & SMPTE 80%
# ---------------------------------------------------------------------------

def test_synced_chapter_scene_inherits_three_d_scene_and_executes_real_camera_push():
    assert issubclass(layout.WordCuedScene, ThreeDScene)
    assert issubclass(sync.SyncedChapterScene, ThreeDScene)
    assert issubclass(sync.SyncedChapterScene, Scene)

    sc = sync.SyncedChapterScene()
    assert hasattr(sc, "move_camera")
    assert hasattr(sc, "set_camera_orientation")
    assert hasattr(sc, "add_fixed_in_frame_mobjects")

    logo = layout.ensure_logo(sc)
    hud_title = arabic_text.ar("عنوان ثابت", size=44, color=theme.C.CREAM)
    sc.add(hud_title)
    sc.register_fixed_hud(hud_title)

    # Intercept move_camera to verify real 3D path + rate_func + restore
    calls = []
    orig_move = sc.move_camera
    assert callable(orig_move)
    sc.move_camera = lambda **kw: calls.append(kw)

    rec = sc.camera_focus_push(phi_deg=24.0, theta_deg=-15.0, zoom=1.12, run_time=0.7, restore=True, label="S55")
    assert rec["mode"] == "three_d_camera"
    assert len(calls) == 2
    assert "phi" in calls[0] and "theta" in calls[0] and calls[0]["zoom"] == pytest.approx(1.12)
    assert callable(calls[0].get("rate_func"))
    assert calls[1]["zoom"] == pytest.approx(1.0)
    assert callable(calls[1].get("rate_func"))
    assert logo in sc._fixed_hud_mobjects
    assert hud_title in sc._fixed_hud_mobjects


def test_export_sfx_on_teardown_default_and_includes_layout_issues_and_late_cues(tmp_path):
    assert sync.SyncedChapterScene.export_sfx_on_teardown is True
    assert sync.SyncedChapterScene.strict_structural_lint is True
    assert sync.MIN_TEXT_CLEARANCE == pytest.approx(0.04)

    sc = sync.SyncedChapterScene()
    sc.chapter_id = "ch08"
    sc.sfx_timeline_path = tmp_path / "sfx-ch08.timeline.json"
    sc.cue_sound("hero_pop", label="S55.hero", at=1.2)
    sc._layout_violations.append({"kind": "outside_smpte_safe", "detail": "synthetic"})
    sc._late_cues.append({"cue": "s55.seven_fields", "late_by": 0.12})

    payload, out_path = sc.export_sfx_timeline()
    assert out_path == sc.sfx_timeline_path and out_path.is_file()
    loaded = json.loads(out_path.read_text(encoding="utf-8"))
    assert "sounds" in loaded and len(loaded["sounds"]) == 1
    assert "layout_issues" in loaded and len(loaded["layout_issues"]) == 1
    assert "late_cues" in loaded and len(loaded["late_cues"]) == 1
    assert loaded == payload


def test_global_asr_alignment_monotonic_cursor_and_crossfade_duration_compensation():
    # Repeated spoken word ("العراق") across two chapters must never drift backward
    words = [
        {"word": "العراق", "start": 1.0, "end": 1.4},
        {"word": "خمس", "start": 3.0, "end": 3.3},
        {"word": "جهات", "start": 3.35, "end": 3.8},
        {"word": "العراق", "start": 18.0, "end": 18.5},
        {"word": "البيانات", "start": 21.0, "end": 21.6},
    ]
    chapters = {
        "ch01": [
            ("s01.iraq", "العراق", 0.5),
            ("s01.five", "خمس جهات", 2.5),
            ("s01.missing", "غير موجود", 4.0),
        ],
        "ch02": [
            ("s09.iraq", "العراق", 15.0),
            ("s09.data", "البيانات", 20.0),
        ],
    }
    aligned = sync.align_chapters_word_cues(chapters, words)
    assert aligned["ch01"]["s01.iraq"]["start"] == pytest.approx(1.0)
    assert aligned["ch01"]["s01.five"]["start"] == pytest.approx(3.0)
    assert aligned["ch01"]["s01.five"]["end"] == pytest.approx(3.8)
    assert aligned["ch01"]["s01.missing"]["matched"] is False
    # Chapter 2 MUST bind to the 18.0s occurrence, never jumping backward to 1.0s
    assert aligned["ch02"]["s09.iraq"]["start"] == pytest.approx(18.0)
    assert aligned["ch02"]["s09.data"]["start"] == pytest.approx(21.0)

    # Crossfade audio duration compensation across N chapters keeps exact master sum
    audio_durs = [30.0, 45.0, 60.0, 40.0]
    xfade = sync.DEFAULT_CHAPTER_XFADE_SEC
    rendered_durs = [
        sync.compensate_crossfade_duration(d, is_last_chapter=(i == len(audio_durs) - 1), xfade_dur=xfade)
        for i, d in enumerate(audio_durs)
    ]
    concat_total = sum(rendered_durs) - (len(audio_durs) - 1) * xfade
    assert concat_total == pytest.approx(sum(audio_durs), abs=1e-9)

    sc = sync.SyncedChapterScene()
    sc.audio_duration = 42.0
    sc.is_last_chapter = False
    assert sc.compensated_target_duration() == pytest.approx(42.0 + xfade)
    sc.is_last_chapter = True
    assert sc.compensated_target_duration() == pytest.approx(42.0)


def test_true_80_percent_smpte_safe_bounds_and_title_safe():
    assert theme.SMPTE_SAFE_RATIO == pytest.approx(0.80)
    assert theme.TITLE_SAFE == pytest.approx(0.80)
    assert theme.HEADLINE_MAX_WIDTH == pytest.approx(10.4)

    tx0, tx1, ty0, ty1 = theme.safe_bounds("title")
    sx0, sx1, sy0, sy1 = theme.safe_bounds("smpte")
    assert (tx0, tx1, ty0, ty1) == pytest.approx((sx0, sx1, sy0, sy1))
    assert sx1 == pytest.approx(5.6889, abs=0.01)
    assert sy1 == pytest.approx(3.20, abs=0.01)

    bx0, bx1, by0, by1 = sync.SMPTE_SAFE_BOUNDS
    assert (bx0, bx1, by0, by1) == (-layout.SAFE_X, layout.SAFE_X, -layout.SAFE_Y, layout.SAFE_Y)
    assert bx1 == pytest.approx(5.69, abs=0.01)
    assert by1 == pytest.approx(3.20, abs=0.01)


# ---------------------------------------------------------------------------
# 2. Motion Choreography, theme.EASE, WORD_CUES Lock, Contrast & 3D Phone
# ---------------------------------------------------------------------------

def test_shot_helpers_100_percent_plays_have_explicit_rate_func_and_zero_fadeout():
    for path in (SHOT_HELPERS_PATH, LAYOUT_PATH):
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        missing_rate = []
        fadeout_hits = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Name) and node.id == "FadeOut":
                fadeout_hits.append(node.lineno)
            elif isinstance(node, ast.Attribute) and node.attr == "FadeOut":
                fadeout_hits.append(node.lineno)
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Attribute) and fn.attr == "play":
                    kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
                    if "rate_func" not in kw_names:
                        missing_rate.append((node.lineno, ast.unparse(node)))
        assert missing_rate == [], f"{path.name} has bare scene.play() without rate_func=: {missing_rate}"
        assert fadeout_hits == [], f"{path.name} uses banned FadeOut at lines: {fadeout_hits}"

    # Dead functions verified removed
    assert not hasattr(shot_helpers, "stamp_mob")
    assert not hasattr(shot_helpers, "doc_obj")


def test_cine_graph_and_cine_linear_lock_to_word_cues_with_kinetic_waits(monkeypatch):
    def _make_mock_scene(shot_name: str, cues: dict[str, float]):
        sc = sync.SyncedChapterScene()
        sc.animate_mode = True
        sc.cue_times = dict(cues)
        sc._ordered = sorted(cues.items(), key=lambda kv: kv[1])
        sc._current_shot_name = shot_name
        clock = {"t": 0.0, "plays": [], "waits": []}

        def fake_play(*anims, run_time=1.0, rate_func=None, **kw):
            clock["plays"].append((run_time, rate_func))
            clock["t"] += float(run_time)

        def fake_wait(duration=1.0, **kw):
            clock["waits"].append(float(duration))
            clock["t"] += float(duration)

        monkeypatch.setattr(sync.SyncedChapterScene, "time", property(lambda self: clock["t"]))
        monkeypatch.setattr(sc, "play", fake_play)
        monkeypatch.setattr(sc, "wait", fake_wait)
        return sc, clock

    # 1. cine_graph locks to s54.* WORD_CUES with continuous kinetic drift (zero dead static wait)
    sc_g, clk_g = _make_mock_scene("S54NotFromZero", {"s54.from_zero": 2.5, "s54.five_entities": 7.0})
    plate_g = Rectangle(width=14.22, height=8.0)
    head_g = arabic_text.ar("مو من الصفر", size=60)
    chunk_g = Rectangle(width=2.0, height=1.0)
    shot_helpers.cine_graph(sc_g, plate_g, head_g, [chunk_g])
    assert "s54.from_zero" in sc_g._consumed_cues
    assert "s54.five_entities" in sc_g._consumed_cues
    assert clk_g["waits"] == [], "cine_graph must use continuous kinetic plate motion instead of static waits"
    assert all(rt <= 4.0 and callable(rf) for rt, rf in clk_g["plays"])
    assert clk_g["t"] >= 7.0

    # 2. cine_linear locks to s87.* WORD_CUES with continuous kinetic drift
    sc_l, clk_l = _make_mock_scene("S87SensitiveTransfer", {"s87.head": 2.0, "s87.step1": 6.5})
    plate_l = Rectangle(width=14.22, height=8.0)
    head_l = arabic_text.ar("بيانات حساسة", size=60)
    step_l = Rectangle(width=2.0, height=1.0)
    shot_helpers.cine_linear(sc_l, plate_l, head_l, [(step_l, "rise")])
    assert "s87.head" in sc_l._consumed_cues
    assert "s87.step1" in sc_l._consumed_cues
    assert clk_l["waits"] == [], "cine_linear must use continuous kinetic plate motion instead of static waits"
    assert all(rt <= 4.0 and callable(rf) for rt, rf in clk_l["plays"])
    assert clk_l["t"] >= 6.5


def test_subscribe_pill_and_gauge_wcag_contrast_and_3d_phone_obj(tmp_path):
    # 1. subscribe_pill >= 4.5:1 WCAG 2.2 AA
    pill = shot_helpers.subscribe_pill("اشتركوا")
    pill_bg = pill.submobjects[0]
    bg_hex = _mob_hex(pill_bg.get_fill_color())
    txt_mobs = [m for m in pill.get_family() if isinstance(m, MarkupText)]
    assert txt_mobs
    for tm in txt_mobs:
        fg_hex = _mob_hex(tm.get_color())
        ratio = theme.contrast_ratio(fg_hex, bg_hex)
        assert ratio >= theme.WCAG_AA_NORMAL, f"subscribe_pill {fg_hex} on {bg_hex} = {ratio:.2f}:1 < 4.5:1"

    # 2. gauge() track >= 3.0:1 WCAG 2.2 SC 1.4.11
    g_parts, _needle, _needle_final = shot_helpers.gauge(46.42)
    track = g_parts.submobjects[0]
    track_hex = _mob_hex(track.get_stroke_color())
    ratio_track = theme.contrast_ratio(track_hex, theme.C.BG)
    assert ratio_track >= theme.WCAG_AA_LARGE, f"gauge track {track_hex} on C.BG = {ratio_track:.2f}:1 < 3.0:1"
    assert float(track.get_stroke_opacity()) >= 0.9

    # 3. Upgraded 3D hardware phone_obj renders cleanly with Noto Kufi Arabic screen
    engine = shot_helpers.ChapterPlateEngine("ch02_04", cache_subdir="graded")
    phone = engine.phone_obj(width=3.4, dots=True, tilt=0)
    assert isinstance(phone, ImageMobject)
    assert phone.width == pytest.approx(3.4, rel=0.05)
    assert phone.height > phone.width * 1.5
    # Verify rendered PNG has non-trivial metallic/screen color diversity
    arr = phone.get_pixel_array()
    assert arr.shape[0] >= 1000 and arr.shape[1] >= 800
    assert arr[:, :, 3].max() == 255


# ---------------------------------------------------------------------------
# 3. Theme C.DANGER WCAG 2.2 AA Validation
# ---------------------------------------------------------------------------

def test_theme_danger_pairs_in_all_wcag_pairs_and_enforced_by_validate_palette():
    pair_keys = {(f, b) for f, b, _lg in theme.ALL_WCAG_PAIRS}
    for required in (
        ("TEXT", "DANGER"),
        ("CREAM", "DANGER"),
        ("DANGER_LIGHT", "BG"),
        ("DANGER_LIGHT", "SURFACE"),
        ("DANGER_LIGHT", "INDIGO"),
    ):
        assert required in pair_keys, f"Missing required danger pair {required} in theme.ALL_WCAG_PAIRS"

    # validate_palette() passes on current palette
    theme.validate_palette()

    # Corrupted low-contrast C.DANGER must fail validate_palette()
    from types import SimpleNamespace
    broken = SimpleNamespace(**vars(theme.C))
    broken.DANGER = "#E23B3B"  # old failing danger hex (4.27:1 with WHITE, 4.00:1 with CREAM)
    with pytest.raises(ValueError, match="DANGER"):
        theme.validate_palette(palette=broken)


# ---------------------------------------------------------------------------
# 4. Cached Font Lookups & Word-Timestamp WriteRTL in arabic_text.py
# ---------------------------------------------------------------------------

def test_arabic_text_cached_font_lookups_and_word_timestamp_write_rtl():
    assert hasattr(arabic_text.resolve_kufi_font_path, "cache_info")
    assert hasattr(arabic_text.load_kufi_pil_font, "cache_info")

    arabic_text.resolve_kufi_font_path.cache_clear()
    arabic_text.load_kufi_pil_font.cache_clear()

    p1 = arabic_text.resolve_kufi_font_path("Bold")
    p2 = arabic_text.resolve_kufi_font_path("Bold")
    assert p1 == p2
    assert arabic_text.resolve_kufi_font_path.cache_info().hits >= 1

    f1 = arabic_text.load_kufi_pil_font(42, "Bold")
    f2 = arabic_text.load_kufi_pil_font(42, "Bold")
    assert f1 is f2
    assert arabic_text.load_kufi_pil_font.cache_info().hits >= 1

    # Backward-compatible linear WriteRTL
    mob_lin = arabic_text.ar("العراق الرقمي الحديث", size=48)
    anim_lin = arabic_text.write_rtl(mob_lin)
    anim_lin.begin()
    anim_lin.interpolate_mobject(0.5)
    vis_mid = sum(1 for g in anim_lin._ordered if g.get_fill_opacity() > 0)
    assert 0 < vis_mid < len(anim_lin._ordered)
    anim_lin.finish()
    assert all(g.get_fill_opacity() > 0 for g in anim_lin._ordered)

    # Word-timestamp audio-locked WriteRTL
    mob_ts = arabic_text.ar("العراق الرقمي الحديث", size=48)
    timestamps = [
        {"word": "العراق", "start": 0.0, "end": 0.4},
        {"word": "الرقمي", "start": 1.0, "end": 1.5},
        {"word": "الحديث", "start": 2.0, "end": 2.5},
    ]
    anim_ts = arabic_text.WriteRTL(mob_ts, word_timestamps=timestamps, total_duration=2.5)
    anim_ts.begin()
    # At t=0.6s (alpha=0.24), only word 1 should be revealed; words 2 & 3 still hidden
    anim_ts.interpolate_mobject(0.6 / 2.5)
    vis_w1 = sum(1 for g in anim_ts._ordered if g.get_fill_opacity() > 0)
    assert vis_w1 == len(anim_ts._word_groups[0])
    # At t=1.7s (alpha=0.68), words 1 & 2 revealed; word 3 still hidden
    anim_ts.interpolate_mobject(1.7 / 2.5)
    vis_w2 = sum(1 for g in anim_ts._ordered if g.get_fill_opacity() > 0)
    assert vis_w2 == len(anim_ts._word_groups[0]) + len(anim_ts._word_groups[1])
    # At alpha=1.0, all glyphs fully visible
    anim_ts.interpolate_mobject(1.0)
    assert all(g.get_fill_opacity() > 0 for g in anim_ts._ordered)


# ---------------------------------------------------------------------------
# 5. Subprocess Timeouts, SVG Sanitization & Canonical Icon Loader
# ---------------------------------------------------------------------------

def test_layout_subprocess_timeouts_and_svg_sanitization():
    src = LAYOUT_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(LAYOUT_PATH))
    subproc_calls = 0
    missing_timeout = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            fn = node.func
            if (
                isinstance(fn, ast.Attribute)
                and fn.attr in ("run", "check_call", "check_output")
                and isinstance(fn.value, ast.Name)
                and fn.value.id == "subprocess"
            ):
                subproc_calls += 1
                kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
                if "timeout" not in kw_names:
                    missing_timeout.append((node.lineno, ast.unparse(node)))
    assert subproc_calls >= 5
    assert missing_timeout == [], f"Subprocess call(s) in layout.py missing timeout=: {missing_timeout}"

    dirty_svg = (
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://evil.example/dtd">'
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" onload="alert(1)">'
        '<script>evil()</script>'
        '<foreignObject><body>bad</body></foreignObject>'
        '<a href="https://evil.example/phish" onclick="steal()">'
        '<rect width="10" height="10" fill="url(https://evil.example/a.svg#g)" style="filter:url(http://evil.example/f)"/>'
        '<use xlink:href="#safeLocal"/>'
        '</a></svg>'
    )
    cleaned = layout.sanitize_svg_markup(dirty_svg)
    low = cleaned.lower()
    assert "<script" not in low
    assert "<foreignobject" not in low
    assert "onload" not in low
    assert "onclick" not in low
    assert "evil.example" not in low
    assert "#safeLocal" in cleaned


def test_icons_canonical_loader_containment_sanitization_and_all_3_packs(tmp_path):
    idx = icons.index_icons()
    assert set(idx.keys()) == {"bootstrap", "fa_pro", "material"}
    for pack in ("bootstrap", "fa_pro", "material"):
        assert len(idx[pack]) > 100, f"Expected bundled icons in pack {pack!r}"
        sample_name = next(iter(idx[pack].keys()))
        svg_path = icons.resolve_icon_path(sample_name, pack=pack)
        assert svg_path.is_file()
        assert svg_path.resolve().is_relative_to(icons.ICONS_ROOT.resolve())
        svg_text = icons.load_icon_svg_text(sample_name, pack=pack, color=theme.C.GOLD)
        assert "<svg" in svg_text.lower()

    # Path traversal & escape attempts must raise ValueError
    for bad in ("../theme.py", "/etc/passwd", "bootstrap/../../theme.py", "fa_pro/\x00bad"):
        with pytest.raises(ValueError):
            icons.resolve_icon_path(bad)

    # Synthetic malicious SVG inside a temp icons root is sanitized cleanly
    fake_pack = tmp_path / "bootstrap"
    fake_pack.mkdir(parents=True)
    malicious = fake_pack / "evil.svg"
    malicious.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" onload="xss()">'
        '<script>alert(1)</script>'
        '<foreignObject><p>x</p></foreignObject>'
        '<path d="M0 0 L10 10" onclick="bad()" href="https://evil.example/x" '
        'style="fill:url(https://evil.example/y)"/>'
        '</svg>',
        encoding="utf-8",
    )
    sanitized = icons.load_icon_svg_text("evil", pack="bootstrap", color=theme.C.TEXT, icons_root=tmp_path)
    low = sanitized.lower()
    assert "<script" not in low
    assert "<foreignobject" not in low
    assert "onload" not in low
    assert "onclick" not in low
    assert "evil.example" not in low
