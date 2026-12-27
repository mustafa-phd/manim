"""Wave 8A regression tests: 3D camera choreography, EASE motion, Word-Cue A/V lock,
WCAG 2.2 AA contrast (DANGER, subscribe_pill, gauge, gauge_static, paper_sheet),
realistic beveled 3D smartphone hardware, and procedural SFX riser synthesis.
"""
from __future__ import annotations

import ast
import math
import struct
import wave
from pathlib import Path

import numpy as np
import pytest
from manim import Arc, Circle, Rectangle, RoundedRectangle, Text, ThreeDScene
from PIL import Image

from pipeline import audio_master
from pipeline import realmedia
from pipeline import theme
from components import cards, shot_helpers, sync
from components.layout import WordCuedScene

REPO_ROOT = Path(__file__).resolve().parent.parent


def _blend_hex(fg_hex: str, bg_hex: str, alpha: float) -> str:
    a = max(0.0, min(1.0, float(alpha)))
    f = fg_hex.lstrip("#")
    b = bg_hex.lstrip("#")
    fr = [int(f[i:i + 2], 16) for i in (0, 2, 4)]
    br = [int(b[i:i + 2], 16) for i in (0, 2, 4)]
    return "#" + "".join(f"{round(a * x + (1.0 - a) * y):02X}" for x, y in zip(fr, br))


def _hex(color) -> str:
    return color.to_hex() if hasattr(color, "to_hex") else str(color)


# ---------------------------------------------------------------------------
# 1. Real 3D Camera Motion & Default SFX Export in components/sync.py
# ---------------------------------------------------------------------------

def test_synced_chapter_scene_inherits_threedscene_and_defaults():
    assert issubclass(sync.SyncedChapterScene, ThreeDScene)
    assert issubclass(sync.SyncedChapterScene, WordCuedScene)
    assert sync.SyncedChapterScene.export_sfx_on_teardown is True
    assert sync.SyncedChapterScene.strict_structural_lint is True
    assert sync.MIN_TEXT_CLEARANCE == pytest.approx(0.04)

    scene = sync.SyncedChapterScene()
    assert hasattr(scene, "move_camera")
    assert hasattr(scene, "set_camera_orientation")
    assert hasattr(scene, "add_fixed_in_frame_mobjects")


def test_camera_focus_push_uses_real_3d_camera_with_theme_ease(monkeypatch):
    scene = sync.SyncedChapterScene()
    moves = []
    fixed = []
    monkeypatch.setattr(scene, "move_camera", lambda **kw: moves.append(kw))
    monkeypatch.setattr(scene, "add_fixed_in_frame_mobjects", lambda *mobs: fixed.extend(mobs))

    hud = Text("شارة", font=theme.FONT, font_size=40, color=theme.C.TEXT)
    scene.register_fixed_hud(hud)

    rec = scene.camera_focus_push(
        phi_deg=24.0,
        theta_deg=-15.0,
        zoom=1.08,
        run_time=0.70,
        restore=True,
        label="S55SevenDirectorates",
    )
    assert rec["mode"] == "three_d_camera"
    assert len(moves) == 2
    assert moves[0]["rate_func"] is theme.EASE.standard
    assert moves[0]["phi"] == pytest.approx(math.radians(24.0))
    assert moves[0]["theta"] == pytest.approx(math.radians(-15.0))
    assert moves[1]["rate_func"] is theme.EASE.exit
    assert moves[1]["zoom"] == pytest.approx(1.0)
    assert "phi" in moves[1] and "theta" in moves[1]
    assert hud in fixed


def test_tear_down_exports_sfx_timeline_by_default(tmp_path):
    scene = sync.SyncedChapterScene()
    scene.chapter_id = "ch_wave8a_test"
    out_json = tmp_path / "sfx-ch_wave8a_test.timeline.json"
    scene.sfx_timeline_path = out_json
    scene.cue_sound("tension_riser", at=1.25, label="rise")
    scene.cue_sound("sub_drop", at=2.40, label="drop")
    scene.tear_down()
    assert out_json.is_file()
    data = out_json.read_text(encoding="utf-8")
    assert "tension_riser.wav" in data
    assert "sub_drop.wav" in data


# ---------------------------------------------------------------------------
# 2. WCAG 2.2 AA: theme.py C.DANGER / C.DANGER_FILL, subscribe_pill, gauge, paper_sheet
# ---------------------------------------------------------------------------

def test_theme_danger_tokens_and_validate_palette():
    assert theme.contrast_ratio(theme.C.TEXT, theme.C.DANGER) >= 4.5
    assert theme.contrast_ratio(theme.C.CREAM, theme.C.DANGER) >= 4.5
    assert theme.contrast_ratio(theme.C.DANGER_LIGHT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.DANGER_LIGHT, theme.C.SURFACE) >= 4.5
    assert theme.contrast_ratio(theme.C.DANGER_LIGHT, theme.C.INDIGO) >= 4.5
    assert theme.contrast_ratio(theme.C.TEXT, theme.C.DANGER_FILL) >= 4.5
    assert theme.contrast_ratio(theme.C.CREAM, theme.C.DANGER_FILL) >= 4.5
    assert theme.contrast_ratio(theme.C.DANGER_FILL, theme.C.BG) >= 3.0
    assert theme.contrast_ratio(theme.C.DANGER_FILL, theme.C.SURFACE) >= 3.0

    all_pairs = set(theme.ALL_WCAG_PAIRS)
    assert ("TEXT", "DANGER", False) in all_pairs
    assert ("CREAM", "DANGER", False) in all_pairs
    assert ("DANGER_LIGHT", "SURFACE", False) in all_pairs
    assert ("TEXT", "DANGER_FILL", False) in all_pairs
    assert ("CREAM", "DANGER_FILL", False) in all_pairs

    # Exhaustive palette validation must pass with zero contrast errors
    results = theme.validate_palette()
    assert len(results) >= 12
    all_res = theme.validate_all_wcag_pairs()
    assert any(fg == "DANGER_LIGHT" and bg == "SURFACE" for fg, bg, _r, _l in all_res)


def test_subscribe_pill_wcag_sc_1_4_3():
    pill = shot_helpers.subscribe_pill("اشتركوا")
    pill_bg = pill[0]
    bg_hex = _hex(pill_bg.get_fill_color())
    # Collect text/icon foreground colors inside the pill
    inner_mobs = [m for m in pill[1].family_members_with_points()]
    assert inner_mobs
    fg_hex = _hex(inner_mobs[0].get_fill_color())
    ratio = theme.contrast_ratio(fg_hex, bg_hex)
    assert ratio >= 4.5, f"subscribe_pill contrast {fg_hex} on {bg_hex} = {ratio:.2f}:1 (< 4.5:1)"


def test_shot_helpers_gauge_and_realmedia_gauge_static_wcag_sc_1_4_11():
    # components/shot_helpers.py:gauge track
    parts, _needle, _needle_final = shot_helpers.gauge(62.0, color=theme.C.GOLD)
    track = parts[0]
    assert isinstance(track, Arc)
    track_hex = _hex(track.get_stroke_color())
    track_op = float(track.get_stroke_opacity())
    for bg_hex in (theme.C.BG, theme.C.SURFACE):
        eff = _blend_hex(track_hex, bg_hex, track_op)
        ratio = theme.contrast_ratio(eff, bg_hex)
        assert ratio >= 3.0, f"gauge track {eff} on {bg_hex} = {ratio:.2f}:1 (< 3.0:1)"

    # realmedia.py:gauge_static track
    g_static = realmedia.gauge_static((0.0, 0.0), 1.8, theme.C.GOLD, theme.C.GOLD_DEEP, theme.C.GOLD_LIGHT)
    rm_track = g_static[2]
    rm_hex = _hex(rm_track.get_stroke_color())
    rm_op = float(rm_track.get_stroke_opacity())
    for bg_hex in (theme.C.BG, theme.C.SURFACE_DEEP):
        eff = _blend_hex(rm_hex, bg_hex, rm_op)
        ratio = theme.contrast_ratio(eff, bg_hex)
        assert ratio >= 3.0, f"gauge_static track {eff} on {bg_hex} = {ratio:.2f}:1 (< 3.0:1)"


def test_paper_sheet_wcag_sc_1_4_11_default_and_override():
    # Default paper_sheet
    mob = cards.paper_sheet()
    sheet, ruled = mob[0], mob[1]
    paper_hex = _hex(sheet.get_fill_color())
    stroke_hex = _hex(sheet.get_stroke_color())
    assert theme.contrast_ratio(stroke_hex, paper_hex) >= 3.0

    for ln in ruled:
        ln_hex = _hex(ln.get_stroke_color())
        ln_op = float(ln.get_stroke_opacity())
        eff = _blend_hex(ln_hex, paper_hex, ln_op)
        assert theme.contrast_ratio(eff, paper_hex) >= 3.0

    # Caller passing legacy low-contrast hexes must be auto-upgraded via ensure_contrast(..., large=True)
    mob_bad = cards.paper_sheet(stroke_color="#C9A86A", rule_color="#B9A888")
    assert theme.contrast_ratio(_hex(mob_bad[0].get_stroke_color()), _hex(mob_bad[0].get_fill_color())) >= 3.0
    ln0 = mob_bad[1][0]
    eff0 = _blend_hex(_hex(ln0.get_stroke_color()), _hex(mob_bad[0].get_fill_color()), float(ln0.get_stroke_opacity()))
    assert theme.contrast_ratio(eff0, _hex(mob_bad[0].get_fill_color())) >= 3.0


# ---------------------------------------------------------------------------
# 3. Motion Easing AST Audit & Word-Cue A/V Lock in cine_graph / cine_linear
# ---------------------------------------------------------------------------

def test_shot_helpers_ast_uses_ease_and_zero_static_waits():
    src = (REPO_ROOT / "components" / "shot_helpers.py").read_text(encoding="utf-8")
    tree = ast.parse(src)

    play_calls = 0
    missing_ease = []
    static_waits = []

    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if node.func.attr == "play" and isinstance(node.func.value, ast.Name) and node.func.value.id == "scene":
                play_calls += 1
                kw_names = {kw.arg: kw.value for kw in node.keywords}
                rf = kw_names.get("rate_func")
                if not (
                    isinstance(rf, ast.Attribute)
                    and isinstance(rf.value, ast.Name)
                    and rf.value.id == "EASE"
                ):
                    missing_ease.append(node.lineno)
            elif node.func.attr == "wait" and isinstance(node.func.value, ast.Name) and node.func.value.id == "scene":
                static_waits.append(node.lineno)

    assert play_calls >= 20
    assert missing_ease == [], f"scene.play() calls missing theme.EASE rate_func at lines: {missing_ease}"
    assert static_waits == [], f"Static scene.wait() calls found in shot_helpers.py at lines: {static_waits}"

    # Verify dead helpers were pruned while active exports stay intact
    for dead in ("stamp_mob", "doc_obj", "node_label"):
        assert not hasattr(shot_helpers, dead)


def test_cine_graph_and_cine_linear_honor_word_cues_with_ambient_motion(monkeypatch):
    def _make_mock_scene(shot_name: str, cue_times: dict[str, float]):
        scene = sync.SyncedChapterScene()
        scene.animate_mode = True
        scene._current_shot_name = shot_name
        scene.cue_times = dict(cue_times)
        scene._ordered = sorted(cue_times.items(), key=lambda kv: kv[1])

        clock = {"t": 0.0}
        play_log = []
        wait_log = []

        def fake_play(*anims, **kw):
            rt = float(kw.get("run_time", 1.0))
            play_log.append((round(clock["t"], 3), round(rt, 3), kw.get("rate_func")))
            clock["t"] += rt

        def fake_wait(dur=1.0, *a, **kw):
            wait_log.append(dur)
            clock["t"] += float(dur)

        monkeypatch.setattr(scene, "play", fake_play)
        monkeypatch.setattr(scene, "wait", fake_wait)
        monkeypatch.setattr(type(scene), "now", property(lambda _s: clock["t"]))
        monkeypatch.setattr(shot_helpers, "transition_plate", lambda sc, pm, run_time=0.55: fake_play(run_time=run_time))
        monkeypatch.setattr(shot_helpers, "reveal_text", lambda sc, mob, run_time=0.9: fake_play(run_time=run_time))
        monkeypatch.setattr(shot_helpers, "ensure_logo", lambda sc: None)
        return scene, clock, play_log, wait_log

    # Chapter 8 cine_graph test
    s8, clk8, plays8, waits8 = _make_mock_scene(
        "S55SevenDirectorates",
        {"s55.seven_fields": 2.0, "s55.work_fields": 4.5, "s55.three_groups": 6.5},
    )
    plate8 = Rectangle(width=14.0, height=8.0)
    head8 = Text("مجالات العمل", font=theme.FONT, font_size=48)
    c1, c2 = Circle(radius=0.5), Circle(radius=0.5)
    shot_helpers.cine_graph(s8, plate8, head8, [c1, c2])
    assert waits8 == [], "cine_graph must use ambient plate motion instead of static scene.wait()"
    assert clk8["t"] >= 6.5, f"cine_graph did not advance to declared WORD_CUES (ended at {clk8['t']}s)"
    assert any(rf is theme.EASE.standard for _t, _rt, rf in plays8)
    assert any(rf is theme.EASE.enter for _t, _rt, rf in plays8)

    # Chapter 11 cine_linear test
    s11, clk11, plays11, waits11 = _make_mock_scene(
        "S87SensitiveTransfer",
        {"s87.sensitive": 1.8, "s87.streams": 4.2},
    )
    plate11 = Rectangle(width=14.0, height=8.0)
    head11 = Text("بيانات حساسة", font=theme.FONT, font_size=48)
    m1 = RoundedRectangle(width=2.0, height=1.0)
    shot_helpers.cine_linear(s11, plate11, head11, [(m1, "rise")], hold=0.6)
    assert waits11 == [], "cine_linear must use ambient plate motion instead of static scene.wait()"
    assert clk11["t"] >= 4.2, f"cine_linear did not advance to declared WORD_CUES (ended at {clk11['t']}s)"
    assert any(rf is theme.EASE.enter for _t, _rt, rf in plays11)


# ---------------------------------------------------------------------------
# 4. Realistic Beveled/3D-Styled Smartphone Hardware Visuals
# ---------------------------------------------------------------------------

def test_realistic_smartphone_hardware_and_cutout_support(tmp_path):
    # Standard hardware render via realmedia.render_phone_plate
    p_path = realmedia.render_phone_plate(tilt=3)
    assert p_path.is_file()
    img = Image.open(p_path).convert("RGBA")
    arr = np.asarray(img)
    assert img.width >= 600 and img.height >= 1200
    # Transparent margins around hardware chassis
    assert int(arr[0, 0, 3]) == 0
    # Rich color & luminance variance (metallic specular bevel + OLED + Dynamic Island)
    opaque_rgb = arr[arr[:, :, 3] > 200][:, :3]
    assert float(opaque_rgb.std()) > 35.0

    # ChapterPlateEngine.phone_obj & phone_black delegate cleanly to realistic hardware
    mob_phone = shot_helpers.CH02_PLATES.phone_black(width=3.2, tilt=0)
    assert mob_phone.width == pytest.approx(3.2, rel=0.05)

    # Clean cutout photo_path support
    cutout_src = tmp_path / "custom_phone_cutout.png"
    cut = Image.new("RGBA", (300, 600), (0, 0, 0, 0))
    cut.paste((80, 140, 210, 255), (30, 30, 270, 570))
    cut.save(cutout_src)
    cut_out = realmedia.render_phone_plate(tilt=0, photo_path=cutout_src)
    assert cut_out.is_file()
    assert Image.open(cut_out).mode == "RGBA"


# ---------------------------------------------------------------------------
# 5. Procedural SFX Riser Presets in audio_master.py
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    "preset_name,alias_or_stem",
    [
        ("loop_bridge_riser", "loop_bridge_riser.wav"),
        ("loop_seamless_return", "loop_seamless_return.wav"),
        ("tension_riser", "tension_riser.wav"),
        ("sub_drop", "sub_drop.wav"),
    ],
)
def test_procedural_sfx_riser_presets_never_downgrade(tmp_path, preset_name, alias_or_stem):
    assert preset_name in audio_master.SFX_PRESETS
    cfg = audio_master.SFX_PRESETS[preset_name]
    lo, hi = audio_master.DUBBING_SFX_GAIN_BOUNDS_DB
    assert lo <= cfg["gain_db"] <= hi

    # Must normalize to exact preset, never silently downgrade to "transition"
    assert audio_master._normalize_preset_key(preset_name) == preset_name
    assert audio_master._normalize_preset_key("custom", file_hint=alias_or_stem) == preset_name

    out_wav = tmp_path / cfg["file"]
    audio_master.synthesize_sfx_wav(preset_name, out_wav, sample_rate=48000, channels=2)
    assert out_wav.is_file() and out_wav.stat().st_size > 4096

    with wave.open(str(out_wav), "rb") as wf:
        assert wf.getframerate() == 48000
        assert wf.getnchannels() == 2
        assert wf.getsampwidth() == 2
        frames = wf.readframes(wf.getnframes())
    samples = struct.unpack(f"<{len(frames) // 2}h", frames)
    peak = max(abs(s) for s in samples)
    assert peak > 10000, f"{preset_name} synthesized too quietly (peak={peak})"


def test_riser_waveforms_are_distinct_from_generic_whoosh():
    whoosh = audio_master._synthesize_mono_samples("transition", sample_rate=8000)
    for preset in ("loop_bridge_riser", "loop_seamless_return", "tension_riser", "sub_drop"):
        sig = audio_master._synthesize_mono_samples(preset, sample_rate=8000)
        assert sig != whoosh, f"{preset} must not match generic transition whoosh"


# ---------------------------------------------------------------------------
# 6. Institutional Constraints (Noto Kufi Arabic, Zero Forbidden Disclaimers)
# ---------------------------------------------------------------------------

def test_wave8a_institutional_constraints():
    forbidden = "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - \u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
    for rel in (
        "pipeline/theme.py",
        "components/sync.py",
        "components/shot_helpers.py",
        "components/cards.py",
        "pipeline/realmedia.py",
        "pipeline/audio_master.py",
    ):
        txt = (REPO_ROOT / rel).read_text(encoding="utf-8")
        assert forbidden not in txt, f"Forbidden disclaimer found in {rel}"
    assert theme.FONT == "Noto Kufi Arabic"
    assert not (REPO_ROOT / "IMAGE-SOURCES.md").exists()
