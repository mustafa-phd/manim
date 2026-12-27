"""Unit tests for canonical `SyncedChapterScene` and all 14 unified chapter drivers.

Run locally via: pytest -v tests/test_chapter_sync.py
"""
import importlib
import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from manim import Dot, Group, ImageMobject, Rectangle, Scene, Text, config

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import common
from components.sync import SMPTE_SAFE_BOUNDS, SyncedChapterScene, load_cue_times


CHAPTER_SPECS = [
    ("anim01_opening", "Chapter01", "ch01", True),
    ("anim02_promises", "Chapter02", "ch02", False),
    ("anim03_cloud", "Chapter03", "ch03", False),
    ("anim04_money", "Chapter04", "ch04", False),
    ("anim05_budget", "Chapter05", "ch05", True),
    ("anim06_origin", "Chapter06", "ch06", True),
    ("anim07_boycott", "Chapter07", "ch07", True),
    ("anim08_structure", "Chapter08", "ch08", False),
    ("anim09_science", "Chapter09", "ch09", False),
    ("anim10_obstacles", "Chapter10", "ch10", False),
    ("anim11_data", "Chapter11", "ch11", False),
    ("anim12_supporters", "Chapter12", "ch12", False),
    ("anim13_gtmi", "Chapter13", "ch13", False),
    ("anim14_tests", "Chapter14", "ch14", False),
]


# ---------------------------------------------------------------------------
# 1. All 14 anim01..anim14 modules import cleanly & subclass SyncedChapterScene
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id,has_word_cues", CHAPTER_SPECS)
def test_all_14_chapters_subclass_synced_chapter_scene(mod_name, cls_name, ch_id, has_word_cues):
    mod = importlib.import_module(mod_name)
    cls = getattr(mod, cls_name)

    assert issubclass(cls, SyncedChapterScene)
    assert issubclass(cls, common.WordCuedScene)
    assert issubclass(cls, Scene)
    assert cls.animate_mode is True
    assert cls.chapter_id == ch_id
    assert len(cls.SHOTS) >= 4

    if cls_name == "Chapter01":
        assert cls.opening_mode is True

    if has_word_cues:
        assert hasattr(mod, "WORD_CUES") and len(mod.WORD_CUES) > 0
        assert callable(getattr(mod, "load_cue_times", None))
        cues, src = mod.load_cue_times()
        assert isinstance(cues, dict) and len(cues) == len(mod.WORD_CUES)
        assert src in ("asr", "provisional")


# ---------------------------------------------------------------------------
# 2. load_cue_times(), at(), dur() frame-rate accuracy (30fps & 60fps)
# ---------------------------------------------------------------------------

def test_load_cue_times_asr_provisional_and_silent_preview(tmp_path):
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

    # 3. Loads ASR JSON from <build_dir>/build/cues-chXX-asr.json when present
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


@pytest.mark.parametrize("fps", [30, 60])
def test_at_and_dur_frame_rate_accuracy_and_zero_drift(fps, monkeypatch):
    monkeypatch.setattr(config, "frame_rate", fps)
    dt = 1.0 / fps

    scene = SyncedChapterScene()
    scene.cue_times = {"c0": 0.0, "c1": 1.0, "c2": 1.05, "c3": 2.5}
    scene._ordered = sorted(scene.cue_times.items(), key=lambda kv: kv[1])

    # Simulated clock (advances exactly by requested wait duration)
    clock = {"t": 0.0, "waits": []}

    def fake_wait(duration=1.0, **_kw):
        clock["waits"].append(duration)
        clock["t"] += duration

    monkeypatch.setattr(SyncedChapterScene, "time", property(lambda self: clock["t"]))
    monkeypatch.setattr(scene, "wait", fake_wait)

    assert scene.frame == pytest.approx(dt)
    assert scene.dt == pytest.approx(dt)

    # Sequential cues never drift beyond half a frame
    for key in ("c0", "c1", "c2", "c3"):
        scene.at(key)
        assert abs(clock["t"] - scene.cue_times[key]) <= dt * 0.5 + 1e-9

    # Every wait is an exact integer multiple of 1 / fps
    for w in clock["waits"]:
        frames = w * fps
        assert frames == pytest.approx(round(frames), abs=1e-9)

    # dur() aligns to exact frame boundaries and enforces >= 1 frame
    d1 = scene.dur("c1")  # 0.05s span -> 2/30 at 30fps, 3/60 (exact 0.05s) at 60fps
    assert (d1 * fps) == pytest.approx(round(d1 * fps), abs=1e-9)
    if fps == 60:
        assert d1 == pytest.approx(0.05, abs=1e-9)
    else:
        assert d1 == pytest.approx(2 / 30, abs=1e-9)

    # Tiny cap still clamps to >= 1 frame
    assert scene.dur("c0", cap=0.001) == pytest.approx(dt, abs=1e-9)
    # Last cue falls back to 1.2s
    assert scene.dur("c3") == pytest.approx(1.2, abs=1e-9)


def test_late_cue_threshold_respects_fps_30_vs_60(monkeypatch):
    # A 0.025s overrun is within 1 frame at 30fps (0.033s) -> NOT late,
    # but exceeds 1 frame at 60fps (0.0167s) -> flagged LATE.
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
    # Out-of-order explicit timestamp to verify sorting on export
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
    # Must be sorted ascending by timestamp for finalize.py
    times = [s["t"] for s in loaded["sounds"]]
    assert times == sorted(times)
    # Every sound entry must have the keys finalize.py consumes: file, t, gain_db
    for s in loaded["sounds"]:
        assert isinstance(s["file"], str) and len(s["file"]) > 0
        assert isinstance(s["t"], (int, float))
        assert isinstance(s["gain_db"], (int, float))


# ---------------------------------------------------------------------------
# 4. Non-intrusive SMPTE safe-bounds layout lint
# ---------------------------------------------------------------------------

def test_lint_frame_bounds_flags_oob_text_ignores_plate_and_logo(tmp_path):
    assert SMPTE_SAFE_BOUNDS == (-6.4, 6.4, -3.6, 3.6)

    scene = SyncedChapterScene()

    # 1. Full-bleed background plate (ImageMobject spanning 14.22 x 8.0) -> ignored
    plate_img = tmp_path / "plate.png"
    Image.new("RGB", (160, 90), (18, 0, 43)).save(plate_img)
    full_plate = ImageMobject(str(plate_img))
    full_plate.scale_to_fit_width(14.22)
    scene.add(full_plate)

    # 2. Persistent top-left logo (z_index=1000, outside 80% safe bounds) -> ignored
    logo = common.header()
    scene._logo_mob = logo
    scene.add(logo)

    # 3. Invisible placeholder dot -> ignored
    placeholder = Dot(radius=0.01).set_opacity(0).move_to([7.0, 3.9, 0])
    scene.add(placeholder)

    # 4. Explicitly ignored overlay -> ignored
    ignored_box = Rectangle(width=14.0, height=7.8)
    ignored_box.lint_ignore = True
    scene.add(ignored_box)

    # 5. In-bounds text -> no violation
    good_text = Text("Safe Title", font="Noto Kufi Arabic", font_size=36).move_to([0.0, 0.0, 0.0])
    scene.add(good_text)

    assert scene.lint_frame_bounds() == []

    # 6. Out-of-bounds text exceeding [-6.4, 6.4] -> flagged without raising
    oob_text = Text("Clipped Title", font="Noto Kufi Arabic", font_size=36).move_to([6.8, 0.0, 0.0])
    scene.add(oob_text)

    violations = scene.lint_frame_bounds()
    assert len(violations) == 1
    assert violations[0]["kind"] == "outside_smpte_safe"
    assert violations[0]["bbox"][1] > 6.4
    assert len(scene._layout_violations) == 1


# ---------------------------------------------------------------------------
# 5. Shared run_chapter_shots() runner: sequence, transition SFX, zero leaks
# ---------------------------------------------------------------------------

def test_run_chapter_shots_sequence_sfx_and_zero_mobject_leaks():
    order = []

    class ShotOne(Scene):
        def build(self):
            return Text("Shot 1", font="Noto Kufi Arabic", font_size=32)

        def construct(self):
            order.append("ShotOne")
            mob = self.build()
            self.add(mob)

    class ShotTwo(Scene):
        def construct(self):
            order.append("ShotTwo")
            # Verify ShotOne's mobject was swept before ShotTwo ran
            assert len([m for m in self.mobjects if m is not getattr(self, "_logo_mob", None)]) == 0
            self.add(Text("Shot 2", font="Noto Kufi Arabic", font_size=32))

    class ShotThree(Scene):
        def construct(self):
            order.append("ShotThree")
            assert len([m for m in self.mobjects if m is not getattr(self, "_logo_mob", None)]) == 0
            self.add(Text("Shot 3", font="Noto Kufi Arabic", font_size=32))

    scene = SyncedChapterScene()
    logo = common.header()
    scene._logo_mob = logo
    scene.add(logo)

    scene.run_chapter_shots((ShotOne, ShotTwo, ShotThree))

    assert order == ["ShotOne", "ShotTwo", "ShotThree"]
    # 2 transitions between 3 shots
    transitions = [ev for ev in scene._sfx_events if ev["preset"] == "transition"]
    assert len(transitions) == 2
    assert transitions[0]["label"] == "ShotOne->ShotTwo"
    assert transitions[1]["label"] == "ShotTwo->ShotThree"
    # Persistent logo remains intact, only ShotThree's mobject remains
    assert logo in scene.mobjects
    non_logo = [m for m in scene.mobjects if m is not logo]
    assert len(non_logo) == 1
    # Temporary build binding cleaned up
    assert not hasattr(scene, "build")
