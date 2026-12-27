"""Comprehensive unit tests for canonical `SyncedChapterScene`, all 14 unified
chapter drivers (`anim01..anim14`), construct-time layout lint, 3D camera focus
pushes, audio alignment handoff, and `build_video.py` preflight/parallel/resumable builds.

Run locally via: pytest -v tests/test_chapter_sync.py
"""
import ast
import importlib
import json
import sys
import types
from pathlib import Path

import pytest
from PIL import Image
from manim import Dot, ImageMobject, Rectangle, Scene, Text, config

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import build_video
from pipeline import common
import components
from components.sync import (
    ALIGNMENT_ENV_VAR,
    CAMERA_FOCUS_BOUNDS,
    SMPTE_SAFE_BOUNDS,
    LayoutLintError,
    SyncedChapterScene,
    clamp_camera_focus,
    load_cue_times,
)

SCRIPT_TEXT = (REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt").read_text(encoding="utf-8")

CHAPTER_SPECS = [
    ("anim01_opening", "Chapter01", "ch01"),
    ("anim02_promises", "Chapter02", "ch02"),
    ("anim03_cloud", "Chapter03", "ch03"),
    ("anim04_money", "Chapter04", "ch04"),
    ("anim05_budget", "Chapter05", "ch05"),
    ("anim06_origin", "Chapter06", "ch06"),
    ("anim07_boycott", "Chapter07", "ch07"),
    ("anim08_structure", "Chapter08", "ch08"),
    ("anim09_science", "Chapter09", "ch09"),
    ("anim10_obstacles", "Chapter10", "ch10"),
    ("anim11_data", "Chapter11", "ch11"),
    ("anim12_supporters", "Chapter12", "ch12"),
    ("anim13_gtmi", "Chapter13", "ch13"),
    ("anim14_tests", "Chapter14", "ch14"),
]


# ---------------------------------------------------------------------------
# 1. All 14 anim01..anim14 modules: SyncedChapterScene, WORD_CUES & script sync
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id", CHAPTER_SPECS)
def test_all_14_chapters_subclass_synced_chapter_scene_and_have_script_grounded_word_cues(
    mod_name, cls_name, ch_id
):
    mod = importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    assert issubclass(cls, SyncedChapterScene)
    assert issubclass(cls, common.WordCuedScene)
    assert issubclass(cls, Scene)
    assert cls.animate_mode is True
    assert cls.chapter_id == ch_id
    assert len(cls.SHOTS) >= 4

    if cls_name == "Chapter01":
        assert cls.opening_mode is True

    # Every chapter defines non-empty, strictly monotonic WORD_CUES grounded in script-round36.txt
    assert hasattr(mod, "WORD_CUES") and len(mod.WORD_CUES) >= 10
    assert cls.word_cues == mod.WORD_CUES

    seen_keys = set()
    prev_t = -1.0
    for key, word, t in mod.WORD_CUES:
        assert isinstance(key, str) and key.strip(), f"Empty cue key in {mod_name}"
        assert key not in seen_keys, f"Duplicate cue key {key!r} in {mod_name}"
        seen_keys.add(key)
        assert isinstance(word, str) and word.strip(), f"Empty cue word for {key} in {mod_name}"
        assert word in SCRIPT_TEXT, f"Cue word {word!r} ({key}) in {mod_name} not found in videos/iraq-digital-govt/script-round36.txt"
        assert isinstance(t, (int, float)) and t >= 0.0
        assert t > prev_t, f"Non-monotonic cue timestamp at {key} ({t} <= {prev_t}) in {mod_name}"
        prev_t = float(t)

    # Canonical cue loader callable on every chapter
    assert callable(getattr(mod, "load_cue_times", None))
    cues, src = mod.load_cue_times()
    assert isinstance(cues, dict) and len(cues) == len(mod.WORD_CUES)
    assert src in ("asr", "provisional")


def test_single_canonical_load_cue_times_no_duplicates():
    # components and common re-export the exact same canonical function from components.sync
    assert components.load_cue_times is load_cue_times
    assert common.load_cue_times is load_cue_times

    # AST check: zero duplicate `def load_cue_times` outside components/sync.py
    checked_files = list((REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters").glob("anim*.py")) + list((REPO_ROOT / "components").glob("*.py"))
    defs = []
    for pf in checked_files:
        tree = ast.parse(pf.read_text(encoding="utf-8"), filename=str(pf))
        for node in ast.walk(tree):
            if isinstance(node, ast.FunctionDef) and node.name == "load_cue_times":
                defs.append(pf.relative_to(REPO_ROOT).as_posix())
    assert defs == ["components/sync.py"], f"Duplicate load_cue_times definitions found: {defs}"


# ---------------------------------------------------------------------------
# 2. Unified load_cue_times(), malformed/strict checks, at()/dur() frame accuracy
# ---------------------------------------------------------------------------

def test_load_cue_times_asr_provisional_manifest_and_strict_validation(tmp_path):
    word_cues = [
        ("s01.a", "الأول", 0.0),
        ("s01.b", "الثاني", 1.5),
        ("s01.c", "الثالث", 3.25),
    ]

    # 1. Falls back to provisional when ASR JSON is absent
    cues, source = load_cue_times("cues-ch99-asr.json", word_cues, build_dir=tmp_path)
    assert source == "provisional"
    assert cues == {"s01.a": 0.0, "s01.b": 1.5, "s01.c": 3.25}

    # 2. Falls back to silent_preview when both ASR JSON and word_cues are absent
    empty_cues, empty_src = load_cue_times("cues-ch99-asr.json", (), build_dir=tmp_path)
    assert empty_src == "silent_preview"
    assert empty_cues == {}

    # 3. strict=True rejects silent fallback when no ASR file exists
    with pytest.raises(FileNotFoundError):
        load_cue_times("cues-ch99-asr.json", word_cues, build_dir=tmp_path, strict=True)

    # 4. Loads flat ASR JSON from <build_dir>/build/cues-chXX-asr.json when present
    build_dir = tmp_path / "build"
    build_dir.mkdir(parents=True)
    asr_file = build_dir / "cues-ch99-asr.json"
    asr_payload = {
        "s01.a": {"word": "الأول", "start": 0.12, "end": 0.6},
        "s01.b": {"word": "الثاني", "start": 1.80, "end": 2.3},
        "S09:عراق": {"word": "عراق", "start": 4.25, "end": 4.7},
    }
    asr_file.write_text(json.dumps(asr_payload, ensure_ascii=False), encoding="utf-8")

    asr_cues, asr_src = load_cue_times("cues-ch99-asr.json", word_cues, build_dir=tmp_path)
    assert asr_src == "asr"
    assert asr_cues["s01.a"] == pytest.approx(0.12)
    assert asr_cues["s01.b"] == pytest.approx(1.80)
    assert asr_cues["S09:عراق"] == pytest.approx(4.25)

    # 5. Loads chapter-scoped unified alignment manifest deterministically
    manifest_file = tmp_path / "alignment-manifest.json"
    manifest_file.write_text(
        json.dumps({
            "chapters": {
                "ch02": {"S09:عراق": {"start": 2.25}},
            }
        }, ensure_ascii=False),
        encoding="utf-8",
    )
    m_cues, m_src = load_cue_times(
        chapter_id="ch02", alignment_path=manifest_file, strict=True,
    )
    assert m_src == "asr"
    assert m_cues["S09:عراق"] == pytest.approx(2.25)

    # 6. Malformed JSON & negative timestamps raise ValueError
    bad_json = tmp_path / "bad.json"
    bad_json.write_text("{not valid json", encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed JSON"):
        load_cue_times(alignment_path=bad_json)

    neg_json = tmp_path / "neg.json"
    neg_json.write_text(json.dumps({"s01.a": {"start": -1.5}}), encoding="utf-8")
    with pytest.raises(ValueError, match="Invalid timestamp"):
        load_cue_times(alignment_path=neg_json)


def test_audio_alignment_handoff_build_video_to_synced_scene(tmp_path, monkeypatch):
    # Create synthetic ASR forced-alignment words grounded in script-round36.txt
    words = [
        {"word": "معاملتك", "start": 0.20, "end": 0.55},
        {"word": "الثانية", "start": 1.35, "end": 1.75},
        {"word": "التطبيقات", "start": 3.10, "end": 3.60},
        {"word": "توطين", "start": 12.00, "end": 12.40},
        {"word": "البيانات", "start": 12.45, "end": 12.90},
    ]
    words_file = tmp_path / "words.json"
    words_file.write_text(json.dumps(words, ensure_ascii=False), encoding="utf-8")

    sample_script = tmp_path / "script.txt"
    sample_script.write_text("معاملتك الثانية التطبيقات\nتوطين البيانات\n", encoding="utf-8")

    manifest, manifest_path, ledger_path = build_video.build_chapter_alignment_manifest(
        words_file, out_dir=tmp_path / "build", script_path=sample_script, audio_duration=15.0,
    )
    assert ledger_path.exists()
    assert manifest_path.exists()
    assert len(manifest["chapters"]) == 14
    for ch_num in range(1, 15):
        assert (tmp_path / "build" / f"cues-ch{ch_num:02d}-asr.json").is_file()

    # Verify deterministic MANIM_ALIGNMENT_JSON env handoff into SyncedChapterScene
    monkeypatch.setenv(ALIGNMENT_ENV_VAR, str(manifest_path))
    from chapters import anim01_opening
    scene = anim01_opening.Chapter01()
    cues, src = scene.init_cues(strict=True)
    assert src == "asr"
    assert cues["s01.plate"] == pytest.approx(0.20)
    assert cues["s01.q"] == pytest.approx(1.35)
    assert cues["s01.sub"] == pytest.approx(3.10)

    # Verify build_video.render_chapter forwards MANIM_ALIGNMENT_JSON into subprocess env
    captured_env = {}

    def fake_run(cmd, cwd=None, env=None, check=True, timeout=None):
        assert timeout is not None and timeout > 0
        captured_env.update(env or {})
        out_mp4 = tmp_path / "media" / "videos" / "anim01_opening" / "720p30" / "Chapter01.mp4"
        out_mp4.parent.mkdir(parents=True, exist_ok=True)
        out_mp4.write_bytes(b"fake-mp4-bytes")

    monkeypatch.setattr(build_video.subprocess, "run", fake_run)
    rendered = build_video.render_chapter(
        1, mode="preview", alignment_path=manifest_path, repo_root=tmp_path,
    )
    assert rendered.exists()
    assert captured_env[ALIGNMENT_ENV_VAR] == str(manifest_path.resolve())


@pytest.mark.parametrize("fps", [30, 60])
def test_at_and_dur_frame_rate_accuracy_and_zero_drift(fps, monkeypatch):
    monkeypatch.setattr(config, "frame_rate", fps)
    dt = 1.0 / fps

    scene = SyncedChapterScene()
    scene.cue_times = {"c0": 0.0, "c1": 1.0, "c2": 1.05, "c3": 2.5}
    scene._ordered = sorted(scene.cue_times.items(), key=lambda kv: kv[1])

    clock = {"t": 0.0, "waits": []}

    def fake_wait(duration=1.0, **_kw):
        clock["waits"].append(duration)
        clock["t"] += duration

    monkeypatch.setattr(SyncedChapterScene, "time", property(lambda self: clock["t"]))
    monkeypatch.setattr(scene, "wait", fake_wait)

    assert scene.frame == pytest.approx(dt)
    assert scene.dt == pytest.approx(dt)

    for key in ("c0", "c1", "c2", "c3"):
        scene.at(key)
        assert abs(clock["t"] - scene.cue_times[key]) <= dt * 0.5 + 1e-9

    for w in clock["waits"]:
        frames = w * fps
        assert frames == pytest.approx(round(frames), abs=1e-9)

    d1 = scene.dur("c1")
    assert (d1 * fps) == pytest.approx(round(d1 * fps), abs=1e-9)
    if fps == 60:
        assert d1 == pytest.approx(0.05, abs=1e-9)
    else:
        assert d1 == pytest.approx(2 / 30, abs=1e-9)

    assert scene.dur("c0", cap=0.001) == pytest.approx(dt, abs=1e-9)
    assert scene.dur("c3") == pytest.approx(1.2, abs=1e-9)


def test_late_cue_threshold_respects_fps_30_vs_60(monkeypatch):
    for fps, expect_late in ((30, False), (60, True)):
        monkeypatch.setattr(config, "frame_rate", fps)
        scene = SyncedChapterScene()
        scene.cue_times = {"c1": 1.0}
        scene._ordered = [("c1", 1.0)]
        monkeypatch.setattr(SyncedChapterScene, "time", property(lambda self: 1.025))
        scene.at("c1")
        assert (len(scene._late_cues) > 0) is expect_late


def test_synced_scene_protocol_sync_to_and_play_until(monkeypatch):
    monkeypatch.setattr(config, "frame_rate", 60)
    scene = SyncedChapterScene()
    scene.t0 = 10.0

    clock = {"t": 0.0, "plays": []}

    def fake_wait(duration=1.0, **_kw):
        clock["t"] += duration

    def fake_play(*anims, run_time=1.0, **_kw):
        clock["plays"].append((anims, run_time))
        clock["t"] += run_time

    monkeypatch.setattr(SyncedChapterScene, "time", property(lambda self: clock["t"]))
    monkeypatch.setattr(scene, "wait", fake_wait)
    monkeypatch.setattr(scene, "play", fake_play)

    assert scene.now == pytest.approx(10.0)
    scene.sync_to(11.5)
    assert scene.now == pytest.approx(11.5, abs=1e-9)

    scene.play_until(12.25, "dummy_anim")
    assert scene.now == pytest.approx(12.25, abs=1e-9)
    assert clock["plays"][0][1] == pytest.approx(0.75, abs=1e-9)


# ---------------------------------------------------------------------------
# 3. cue_sound() & export_sfx_timeline() finalize.py compatibility
# ---------------------------------------------------------------------------

def test_cue_sound_and_finalize_compatible_export(tmp_path, monkeypatch):
    scene = SyncedChapterScene()
    scene.chapter_id = "ch02"

    clock = {"t": 0.5}
    monkeypatch.setattr(SyncedChapterScene, "time", property(lambda self: clock["t"]))

    ev1 = scene.cue_sound("hero_pop", label="S09.hero")
    clock["t"] = 2.25
    ev2 = scene.cue_sound("transition")
    clock["t"] = 3.75
    ev3 = scene.cue_sound("counter_tick", gain_db=-20.0)
    clock["t"] = 5.0
    ev4 = scene.cue_sound("alert")
    ev0 = scene.cue_sound("custom_hit.wav", gain_db=-12.0, label="intro", at=0.1)

    assert len(scene._sfx_events) == 5
    assert ev1["t"] == pytest.approx(0.5)
    assert ev1["preset"] == "hero_pop"
    assert ev1["gain_db"] == pytest.approx(-16.0)
    assert ev2["preset"] == "transition"
    assert ev3["gain_db"] == pytest.approx(-20.0)
    assert ev4["preset"] == "alert"
    assert ev0["t"] == pytest.approx(0.1)

    out_json = tmp_path / "build" / "sfx-ch02.timeline.json"
    payload, written = scene.export_sfx_timeline(out_path=out_json)
    assert written == out_json and out_json.exists()

    loaded = json.loads(out_json.read_text(encoding="utf-8"))
    assert "sounds" in loaded and isinstance(loaded["sounds"], list)
    assert len(loaded["sounds"]) == 5
    times = [s["t"] for s in loaded["sounds"]]
    assert times == sorted(times)
    for s in loaded["sounds"]:
        assert isinstance(s["file"], str) and len(s["file"]) > 0
        assert isinstance(s["t"], (int, float))
        assert isinstance(s["gain_db"], (int, float))


# ---------------------------------------------------------------------------
# 4. Construct-time layout lint (SMPTE, >=38pt, Noto Kufi Arabic, WCAG, logo, overlap)
# ---------------------------------------------------------------------------

def test_lint_frame_bounds_flags_oob_text_ignores_plate_and_logo(tmp_path):
    assert SMPTE_SAFE_BOUNDS == (-5.69, 5.69, -3.2, 3.2)

    scene = SyncedChapterScene()

    plate_img = tmp_path / "plate.png"
    Image.new("RGB", (160, 90), (18, 0, 43)).save(plate_img)
    full_plate = ImageMobject(str(plate_img))
    full_plate.scale_to_fit_width(14.22)
    scene.add(full_plate)

    logo = common.header()
    scene._logo_mob = logo
    scene.add(logo)

    placeholder = Dot(radius=0.01).set_opacity(0).move_to([7.0, 3.9, 0])
    scene.add(placeholder)

    ignored_box = Rectangle(width=14.0, height=7.8)
    ignored_box.lint_ignore = True
    scene.add(ignored_box)

    good_text = Text("Safe Title", font="Noto Kufi Arabic", font_size=42).move_to([0.0, 0.0, 0.0])
    scene.add(good_text)

    assert scene.lint_frame_bounds() == []
    assert scene.lint_frame(strict=True) == []

    oob_text = Text("Clipped Title", font="Noto Kufi Arabic", font_size=42).move_to([6.8, 0.0, 0.0])
    scene.add(oob_text)

    violations = scene.lint_frame_bounds()
    assert len(violations) == 1
    assert violations[0]["kind"] == "outside_smpte_safe"
    assert violations[0]["bbox"][1] > 5.69


def test_construct_time_layout_lint_catches_all_6_defects_and_raises_in_strict_mode():
    def _base_scene():
        sc = SyncedChapterScene()
        sc.camera.background_color = "#12002B"
        logo = common.header()
        sc._logo_mob = logo
        sc.add(logo)
        return sc

    # 1. Valid frame passes strict lint
    ok_sc = _base_scene()
    ok_sc.add(Text("عنوان سليم", font="Noto Kufi Arabic", font_size=44, color="#FFFFFF").move_to([0.0, 1.0, 0.0]))
    ok_sc.add(Text("سطر فرعي", font="Noto Kufi Arabic", font_size=40, color="#FFF7E6").move_to([0.0, -1.0, 0.0]))
    assert ok_sc.lint_frame(strict=True) == []

    # 2. Sub-38pt font (raw and scaled down via _effective_font_size) -> font_too_small
    small_sc = _base_scene()
    small_sc.add(Text("نص صغير", font="Noto Kufi Arabic", font_size=28, color="#FFFFFF").move_to([0.0, 0.0, 0.0]))
    with pytest.raises(LayoutLintError) as exc_small:
        small_sc.lint_frame(strict=True)
    assert any(v["kind"] == "font_too_small" for v in exc_small.value.violations)

    scaled_sc = _base_scene()
    shrunk = Text("نص مقلص", font="Noto Kufi Arabic", font_size=48, color="#FFFFFF").move_to([0.0, 0.0, 0.0])
    shrunk._effective_font_size = 30.0
    scaled_sc.add(shrunk)
    assert any(v["kind"] == "font_too_small" for v in scaled_sc.lint_frame())

    # 3. Forbidden fallback font -> forbidden_font
    font_sc = _base_scene()
    bad_font = Text("Fallback", font="Noto Kufi Arabic", font_size=42, color="#FFFFFF").move_to([0.0, 0.0, 0.0])
    bad_font.font = "NonKufiTestFont"
    font_sc.add(bad_font)
    with pytest.raises(LayoutLintError) as exc_font:
        font_sc.lint_frame(strict=True)
    assert any(v["kind"] == "forbidden_font" for v in exc_font.value.violations)

    # 4. Low opacity -> low_opacity
    op_sc = _base_scene()
    dim_txt = Text("نص باهت", font="Noto Kufi Arabic", font_size=42, color="#FFFFFF").set_fill(opacity=0.35).move_to([0.0, 0.0, 0.0])
    op_sc.add(dim_txt)
    assert any(v["kind"] == "low_opacity" for v in op_sc.lint_frame())

    # 5. Low WCAG 2.2 AA contrast -> low_contrast
    con_sc = _base_scene()
    dark_txt = Text("تباين ضعيف", font="Noto Kufi Arabic", font_size=42, color="#241047").move_to([0.0, 0.0, 0.0])
    con_sc.add(dark_txt)
    with pytest.raises(LayoutLintError) as exc_con:
        con_sc.lint_frame(strict=True)
    assert any(v["kind"] == "low_contrast" for v in exc_con.value.violations)

    # 6. Missing persistent top-left logo -> missing_logo
    nologo_sc = SyncedChapterScene()
    nologo_sc.camera.background_color = "#12002B"
    nologo_sc.add(Text("بلا شعار", font="Noto Kufi Arabic", font_size=44, color="#FFFFFF").move_to([0.0, 0.0, 0.0]))
    with pytest.raises(LayoutLintError) as exc_logo:
        nologo_sc.lint_frame(strict=True)
    assert any(v["kind"] == "missing_logo" for v in exc_logo.value.violations)

    # 7. Overlapping foreground text -> text_overlap
    ov_sc = _base_scene()
    t1 = Text("النص الأول", font="Noto Kufi Arabic", font_size=44, color="#FFFFFF").move_to([0.0, 0.0, 0.0])
    t2 = Text("النص الثاني", font="Noto Kufi Arabic", font_size=44, color="#FFF7E6").move_to([0.05, 0.02, 0.0])
    ov_sc.add(t1, t2)
    with pytest.raises(LayoutLintError) as exc_ov:
        ov_sc.lint_frame(strict=True)
    assert any(v["kind"] == "text_overlap" for v in exc_ov.value.violations)


# ---------------------------------------------------------------------------
# 5. 3D camera focus push helpers & fixed-in-frame HUD safety
# ---------------------------------------------------------------------------

def test_3d_camera_focus_push_clamping_and_fixed_hud_safety():
    clamped = clamp_camera_focus(
        phi_deg=120.0,
        theta_deg=-250.0,
        zoom=2.5,
        frame_center=[3.0, -2.5, 1.0],
    )
    assert clamped["phi_deg"] == pytest.approx(CAMERA_FOCUS_BOUNDS["phi_max"])
    assert clamped["theta_deg"] == pytest.approx(CAMERA_FOCUS_BOUNDS["theta_min"])
    assert clamped["zoom"] == pytest.approx(CAMERA_FOCUS_BOUNDS["zoom_max"])
    assert clamped["frame_center"] == [
        CAMERA_FOCUS_BOUNDS["max_shift"],
        -CAMERA_FOCUS_BOUNDS["max_shift"],
        CAMERA_FOCUS_BOUNDS["max_shift"],
    ]

    # Simulate ThreeDScene interface (move_camera + add_fixed_in_frame_mobjects)
    scene = SyncedChapterScene()
    logo = common.header()
    hud_badge = Text("شارة", font="Noto Kufi Arabic", font_size=40, color="#FFFFFF")
    scene._logo_mob = logo
    scene.add(logo, hud_badge)

    fixed_calls = []
    camera_moves = []
    scene.add_fixed_in_frame_mobjects = lambda *mobs: fixed_calls.extend(mobs)
    scene.move_camera = lambda **kw: camera_moves.append(kw)

    scene.register_fixed_hud(hud_badge)
    rec = scene.camera_focus_push(phi_deg=22.0, theta_deg=-15.0, zoom=1.10, run_time=0.7, restore=True, label="S108")
    assert rec["mode"] == "three_d_camera"
    assert rec["zoom"] == pytest.approx(1.10)
    assert len(camera_moves) == 2
    assert logo in fixed_calls and hud_badge in fixed_calls
    assert len(scene._camera_focus_history) == 1

    # Verify all 5 Step-2 3D-upgraded chapters wire declarative CAMERA_FOCUS_PUSHES
    for mod_name, cls_name, expected_shot in (
        ("anim05_budget", "Chapter05", "S32OilShare"),
        ("anim08_structure", "Chapter08", "S55SevenDirectorates"),
        ("anim11_data", "Chapter11", "S87SensitiveTransfer"),
        ("anim13_gtmi", "Chapter13", "S108SaudiJordan"),
        ("anim14_tests", "Chapter14", "S111ThreeTests"),
    ):
        cls = getattr(importlib.import_module(mod_name if "." in mod_name else f"chapters.{mod_name}"), cls_name)
        assert expected_shot in cls.CAMERA_FOCUS_PUSHES


# ---------------------------------------------------------------------------
# 6. Shared run_chapter_shots() runner: sequence, transition SFX, zero leaks
# ---------------------------------------------------------------------------

def test_run_chapter_shots_sequence_sfx_and_zero_mobject_leaks():
    order = []

    class ShotOne(Scene):
        def build(self):
            return Text("Shot 1", font="Noto Kufi Arabic", font_size=40)

        def construct(self):
            order.append("ShotOne")
            mob = self.build()
            self.add(mob)

    class ShotTwo(Scene):
        def construct(self):
            order.append("ShotTwo")
            assert len([m for m in self.mobjects if m is not getattr(self, "_logo_mob", None)]) == 0
            self.add(Text("Shot 2", font="Noto Kufi Arabic", font_size=40))

    class ShotThree(Scene):
        def construct(self):
            order.append("ShotThree")
            assert len([m for m in self.mobjects if m is not getattr(self, "_logo_mob", None)]) == 0
            self.add(Text("Shot 3", font="Noto Kufi Arabic", font_size=40))

    scene = SyncedChapterScene()
    logo = common.header()
    scene._logo_mob = logo
    scene.add(logo)

    scene.run_chapter_shots((ShotOne, ShotTwo, ShotThree))

    assert order == ["ShotOne", "ShotTwo", "ShotThree"]
    transitions = [ev for ev in scene._sfx_events if ev["preset"] == "transition"]
    assert len(transitions) == 2
    assert transitions[0]["label"] == "ShotOne->ShotTwo"
    assert transitions[1]["label"] == "ShotTwo->ShotThree"
    assert logo in scene.mobjects
    non_logo = [m for m in scene.mobjects if m is not logo]
    assert len(non_logo) == 1
    assert not hasattr(scene, "build")


# ---------------------------------------------------------------------------
# 7. build_video.py: preflight, --workers parallel, --resume incremental & AST timeouts
# ---------------------------------------------------------------------------

def test_build_video_preflight_pass_and_actionable_failures(tmp_path):
    # Real repo environment should pass preflight cleanly
    live_report = build_video.run_preflight(repo_root=REPO_ROOT)
    assert live_report["status"] == "PASS", build_video.format_preflight_report(live_report)

    # Simulated broken environment triggers actionable failures
    fake_proc = types.SimpleNamespace(stdout="DejaVu Sans:style=Regular\n")
    bad_report = build_video.run_preflight(
        repo_root=tmp_path,
        which_fn=lambda b: "/usr/bin/fc-list" if b == "fc-list" else None,
        import_fn=lambda name: (_ for _ in ()).throw(ImportError(f"no {name}")),
        run_fn=lambda cmd: fake_proc,
        version_info=(3, 9, 18),
    )
    assert bad_report["status"] == "FAIL"
    failed_names = {c["name"] for c in bad_report["checks"] if not c["ok"]}
    assert {
        "python_version",
        "package:manim",
        "binary:ffmpeg",
        "binary:ffprobe",
        "font:Noto Kufi Arabic",
        "theme:wcag_palette",
        "script:canonical",
        "manifest:assets",
        "brand:logo",
    }.issubset(failed_names)
    for chk in bad_report["checks"]:
        if not chk["ok"]:
            assert chk["fix"], f"Missing actionable fix hint for {chk['name']}"


def test_build_video_parallel_workers_and_resumable_incremental_builds(tmp_path):
    state_path = tmp_path / "chapter_build_state.json"
    out_dir = tmp_path / "videos" / "iraq-digital-govt" / "chapters"
    out_dir.mkdir(parents=True)
    rendered_calls = []

    def fake_render(chapter_num, mode="preview"):
        rendered_calls.append(chapter_num)
        mp4 = out_dir / f"Chapter{chapter_num:02d}.mp4"
        mp4.write_bytes(f"video-{chapter_num}-{mode}".encode("utf-8"))
        return mp4

    # 1. Parallel execution with --workers 3 returns paths in canonical chapter order
    vids = build_video.render_chapters_parallel(
        [1, 2, 3, 4],
        mode="preview",
        workers=3,
        resume=True,
        state_path=state_path,
        output_dir=out_dir,
        render_fn=fake_render,
    )
    assert [v.name for v in vids] == ["Chapter01.mp4", "Chapter02.mp4", "Chapter03.mp4", "Chapter04.mp4"]
    assert sorted(rendered_calls) == [1, 2, 3, 4]
    assert state_path.is_file()

    # 2. Second run with --resume skips all 4 valid up-to-date chapters (0 renders)
    rendered_calls.clear()
    vids_resumed = build_video.render_chapters_parallel(
        [1, 2, 3, 4],
        mode="preview",
        workers=3,
        resume=True,
        state_path=state_path,
        output_dir=out_dir,
        render_fn=fake_render,
    )
    assert vids_resumed == vids
    assert rendered_calls == []

    # 3. Corrupt/deleted output or stale hash triggers rebuild ONLY for affected chapter(s)
    (out_dir / "Chapter02.mp4").unlink()
    state = build_video.load_build_state(state_path)
    state["chapters"]["ch04:preview"]["hash"] = "stale-hash"
    build_video.save_build_state(state, state_path)

    build_video.render_chapters_parallel(
        [1, 2, 3, 4],
        mode="preview",
        workers=2,
        resume=True,
        state_path=state_path,
        output_dir=out_dir,
        render_fn=fake_render,
    )
    assert sorted(rendered_calls) == [2, 4]

    # 4. Failure aggregation raises ChapterBuildError and marks failed chapter in state
    def failing_render(chapter_num, mode="preview"):
        if chapter_num == 3:
            raise RuntimeError("simulated manim crash")
        return fake_render(chapter_num, mode=mode)

    (out_dir / "Chapter03.mp4").unlink()
    with pytest.raises(build_video.ChapterBuildError) as exc_err:
        build_video.render_chapters_parallel(
            [1, 2, 3, 4],
            mode="preview",
            workers=2,
            resume=True,
            state_path=state_path,
            output_dir=out_dir,
            render_fn=failing_render,
        )
    assert 3 in exc_err.value.failures
    assert build_video.load_build_state(state_path)["chapters"]["ch03:preview"]["status"] == "failed"


def test_build_video_100_percent_subprocess_calls_have_explicit_timeout():
    src = (REPO_ROOT / "build_video.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="build_video.py")

    checked = 0
    missing_timeout = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_subproc_run = (
            isinstance(func, ast.Attribute)
            and func.attr in ("run", "check_call", "check_output")
            and isinstance(func.value, ast.Name)
            and func.value.id == "subprocess"
        )
        is_popen_wait = (
            isinstance(func, ast.Attribute)
            and func.attr in ("wait", "communicate")
        )
        if is_subproc_run or is_popen_wait:
            checked += 1
            kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
            if "timeout" not in kw_names:
                missing_timeout.append((node.lineno, ast.unparse(node)))

    assert checked >= 6, f"Expected >= 6 subprocess calls in build_video.py, found {checked}"
    assert missing_timeout == [], f"Subprocess call(s) missing explicit timeout=: {missing_timeout}"
