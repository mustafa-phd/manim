"""Comprehensive AST & runtime regression suite for Wave 8A:
- 14/14 chapter drivers (`anim01_opening.py`..`anim14_tests.py`) macro 3D camera
  focus pushes (`CAMERA_FOCUS_PUSHES` + `self.camera_focus_push(...)`).
- 14/14 chapter drivers intentional institutional SFX cue hooks (`self.cue_sound(...)`)
  with valid `audio_master.SFX_PRESETS` keys anchored to `WORD_CUES`.
- Strict institutional invariants: clean `py_compile`/`ast.parse`/import, zero
  banned scale disclaimers, zero non-Kufi font overrides, zero `IMAGE-SOURCES.md`
  references, and intact `S01Hook` Frame-1 retention hook + `S124EndBridge`
  YouTube end-screen safe-zone bridge.

Run locally via:
    python3 -m pytest -v tests/test_camera3d_and_chapter_sfx.py
"""
from __future__ import annotations

import ast
import importlib
import json
import py_compile
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import audio_master
from pipeline import common
from video.chapters import shots01_opening
from video.chapters import shots14_tests
from components.sync import CAMERA_FOCUS_BOUNDS, SyncedChapterScene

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

VALID_SFX_KEYS = frozenset(audio_master.SFX_PRESETS.keys())
REQUIRED_FONT = "Noto Kufi Arabic"
ALLOWED_FONT_SYMBOLS = frozenset({"AR_FONT", "FONT"})

# Constructed via Unicode escapes so repo-wide disclaimer scanners do not flag this test file.
BANNED_DISCLAIMER = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - "
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
)
BANNED_DISCLAIMER_SHORT = "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a"


def _chapter_path(mod_name: str) -> Path:
    return REPO_ROOT / "video" / "chapters" / f"{mod_name}.py"


def _extract_method_calls(tree: ast.AST, attr_name: str) -> list[ast.Call]:
    calls: list[ast.Call] = []
    for node in ast.walk(tree):
        if (
            isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == attr_name
        ):
            calls.append(node)
    return calls


# ---------------------------------------------------------------------------
# 1. Clean Compilation, AST Parsing & Module Import (14/14 Chapters)
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id", CHAPTER_SPECS)
def test_all_14_chapters_compile_parse_and_import_cleanly(mod_name, cls_name, ch_id, tmp_path):
    path = _chapter_path(mod_name)
    assert path.is_file(), f"Missing chapter driver: {path}"

    # Bytecode compile check (equivalent to python -m py_compile)
    compiled = py_compile.compile(str(path), cfile=str(tmp_path / f"{mod_name}.pyc"), doraise=True)
    assert Path(compiled).is_file()

    # AST parse check
    src = path.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(path))
    assert isinstance(tree, ast.Module)

    # Clean import & SyncedChapterScene contract
    mod = importlib.import_module(mod_name if "." in mod_name else f"video.chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    assert issubclass(cls, SyncedChapterScene)
    assert cls.chapter_id == ch_id
    assert callable(getattr(mod, "load_cue_times", None))


# ---------------------------------------------------------------------------
# 2. 14/14 Chapters Macro Camera Focus Pushes (AST + Declarative Bounds)
# ---------------------------------------------------------------------------

def test_all_14_chapters_invoke_camera_focus_push_zero_missing():
    missing_calls = []
    missing_maps = []
    for mod_name, cls_name, _ch_id in CHAPTER_SPECS:
        path = _chapter_path(mod_name)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        calls = _extract_method_calls(tree, "camera_focus_push")
        if not calls:
            missing_calls.append(mod_name)

        cls = getattr(importlib.import_module(mod_name if "." in mod_name else f"video.chapters.{mod_name}"), cls_name)
        focus_map = getattr(cls, "CAMERA_FOCUS_PUSHES", None)
        if not isinstance(focus_map, dict) or len(focus_map) == 0:
            missing_maps.append(mod_name)

    assert missing_calls == [], f"Chapter driver(s) missing camera_focus_push() calls: {missing_calls}"
    assert missing_maps == [], f"Chapter driver(s) missing CAMERA_FOCUS_PUSHES map: {missing_maps}"


@pytest.mark.parametrize("mod_name,cls_name,_ch_id", CHAPTER_SPECS)
def test_chapter_camera_focus_push_specs_match_shots_and_safe_bounds(mod_name, cls_name, _ch_id):
    mod = importlib.import_module(mod_name if "." in mod_name else f"video.chapters.{mod_name}")
    cls = getattr(mod, cls_name)
    shot_names = {shot_cls.__name__ for shot_cls in cls.SHOTS}
    focus_map = cls.CAMERA_FOCUS_PUSHES

    assert len(focus_map) >= 2, f"{mod_name} should define >=2 macro CAMERA_FOCUS_PUSHES beats"
    for shot_name, spec in focus_map.items():
        assert shot_name in shot_names, (
            f"{mod_name}.CAMERA_FOCUS_PUSHES references unknown shot {shot_name!r} "
            f"(not in SHOTS: {sorted(shot_names)})"
        )
        zoom = float(spec.get("zoom", 1.0))
        phi = spec.get("phi_deg")
        theta = spec.get("theta_deg")
        rt = float(spec.get("run_time", 0.65))
        assert CAMERA_FOCUS_BOUNDS["zoom_min"] <= zoom <= CAMERA_FOCUS_BOUNDS["zoom_max"]
        if phi is not None:
            assert CAMERA_FOCUS_BOUNDS["phi_min"] <= float(phi) <= CAMERA_FOCUS_BOUNDS["phi_max"]
        if theta is not None:
            assert CAMERA_FOCUS_BOUNDS["theta_min"] <= float(theta) <= CAMERA_FOCUS_BOUNDS["theta_max"]
        assert 0.2 <= rt <= 2.0, f"Unexpected camera_focus_push run_time={rt} in {mod_name}.{shot_name}"


# ---------------------------------------------------------------------------
# 3. 14/14 Chapters Institutional SFX Cue Hooks (AST + Valid Presets)
# ---------------------------------------------------------------------------

def test_all_14_chapters_invoke_cue_sound_with_valid_institutional_sfx():
    missing_sfx = []
    invalid_presets = []
    too_few_cues = []

    for mod_name, _cls_name, _ch_id in CHAPTER_SPECS:
        path = _chapter_path(mod_name)
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        calls = _extract_method_calls(tree, "cue_sound")
        if not calls:
            missing_sfx.append(mod_name)
            continue
        if len(calls) < 4:
            too_few_cues.append((mod_name, len(calls)))

        for call in calls:
            assert call.args, f"{mod_name}:{call.lineno}: cue_sound() missing preset argument"
            arg0 = call.args[0]
            if not (isinstance(arg0, ast.Constant) and isinstance(arg0.value, str)):
                invalid_presets.append((mod_name, call.lineno, ast.unparse(arg0)))
            elif arg0.value not in VALID_SFX_KEYS:
                invalid_presets.append((mod_name, call.lineno, arg0.value))

    assert missing_sfx == [], f"Chapter driver(s) missing cue_sound() calls: {missing_sfx}"
    assert too_few_cues == [], f"Chapter driver(s) with <4 SFX cues: {too_few_cues}"
    assert invalid_presets == [], (
        f"Invalid SFX preset(s) outside {sorted(VALID_SFX_KEYS)}: {invalid_presets}"
    )


# ---------------------------------------------------------------------------
# 4. Runtime Execution: SFX Timeline Export + 3D Camera Focus Push + HUD Lock
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("mod_name,cls_name,ch_id", CHAPTER_SPECS)
def test_chapter_runtime_construct_wires_sfx_and_camera_focus_push(
    mod_name, cls_name, ch_id, tmp_path, monkeypatch
):
    mod = importlib.import_module(mod_name if "." in mod_name else f"video.chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    scene = cls()
    logo = common.header()
    scene._logo_mob = logo
    scene.add(logo)

    ran_shots = []
    camera_moves = []
    fixed_hud_calls = []

    monkeypatch.setattr(scene, "run_chapter_shots", lambda shots: ran_shots.extend(shots))
    scene.move_camera = lambda **kw: camera_moves.append(kw)
    scene.add_fixed_in_frame_mobjects = lambda *mobs: fixed_hud_calls.extend(mobs)

    scene.construct()

    # 1. All chapter shots forwarded to run_chapter_shots
    assert tuple(ran_shots) == tuple(cls.SHOTS)

    # 2. Institutional SFX cues recorded with valid presets & broadcast-safe gain bounds
    assert len(scene._sfx_events) >= 4, f"{mod_name} recorded too few SFX events: {scene._sfx_events}"
    min_gain, max_gain = audio_master.DUBBING_SFX_GAIN_BOUNDS_DB
    for ev in scene._sfx_events:
        assert ev["preset"] in VALID_SFX_KEYS, f"Unexpected preset in {mod_name}: {ev}"
        assert min_gain <= ev["gain_db"] <= max_gain, f"Out-of-bounds gain_db in {mod_name}: {ev}"
        assert ev["t"] >= 0.0

    # Export timeline JSON compatible with audio_master / finalize.py
    out_json = tmp_path / f"sfx-{ch_id}.timeline.json"
    payload, written = scene.export_sfx_timeline(out_path=out_json)
    assert written == out_json and out_json.is_file()
    loaded = json.loads(out_json.read_text(encoding="utf-8"))
    assert len(loaded["sounds"]) == len(scene._sfx_events)
    assert [s["t"] for s in loaded["sounds"]] == sorted(s["t"] for s in loaded["sounds"])

    # 3. Macro camera_focus_push invoked with HUD/logo locked in frame and restored cleanly
    assert len(scene._camera_focus_history) >= 1, f"{mod_name} did not record camera_focus_push"
    rec = scene._camera_focus_history[-1]
    assert rec["mode"] == "three_d_camera"
    assert CAMERA_FOCUS_BOUNDS["zoom_min"] <= rec["zoom"] <= CAMERA_FOCUS_BOUNDS["zoom_max"]
    assert len(camera_moves) >= 2, f"{mod_name} expected push + restore move_camera calls"
    assert logo in fixed_hud_calls, f"{mod_name} did not lock persistent top-left logo as fixed HUD"


# ---------------------------------------------------------------------------
# 5. Institutional Compliance: Zero Disclaimers, Noto Kufi Arabic, Zero IMAGE-SOURCES.md
# ---------------------------------------------------------------------------

def test_all_14_chapters_enforce_zero_disclaimers_kufi_font_and_zero_image_sources():
    violations = []
    for mod_name, _cls_name, _ch_id in CHAPTER_SPECS:
        path = _chapter_path(mod_name)
        src = path.read_text(encoding="utf-8")

        if BANNED_DISCLAIMER in src or BANNED_DISCLAIMER_SHORT in src:
            violations.append(f"{mod_name}: contains banned scale disclaimer")
        if "IMAGE-SOURCES.md" in src:
            violations.append(f"{mod_name}: references forbidden IMAGE-SOURCES.md")

        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            for kw in node.keywords:
                if kw.arg == "font":
                    val = kw.value
                    ok = (
                        (isinstance(val, ast.Constant) and val.value == REQUIRED_FONT)
                        or (isinstance(val, ast.Name) and val.id in ALLOWED_FONT_SYMBOLS)
                        or (isinstance(val, ast.Attribute) and val.attr in ALLOWED_FONT_SYMBOLS)
                    )
                    if not ok:
                        violations.append(
                            f"{mod_name}:{node.lineno}: non-Kufi font override {ast.unparse(val)}"
                        )

    assert violations == [], "Institutional compliance violations:\n" + "\n".join(violations)


# ---------------------------------------------------------------------------
# 6. Preservation of S01Hook Frame-1 Hook & S124EndBridge End-Screen Invariants
# ---------------------------------------------------------------------------

def test_chapter01_preserves_s01hook_frame1_immediate_motion_and_sfx(monkeypatch):
    from video.chapters import anim01_opening

    # Chapter01 must keep S01Hook as first shot and never crowd t=0.0 in chapter-level SFX
    assert anim01_opening.Chapter01.SHOTS[0] is shots01_opening.S01Hook
    assert "S01Hook" not in anim01_opening.Chapter01.CAMERA_FOCUS_PUSHES

    ch01 = anim01_opening.Chapter01()
    ch01.init_cues(build_dir=REPO_ROOT)
    ch01.cue_chapter_sfx()
    assert all(ev["t"] > 0.0 for ev in ch01._sfx_events), (
        f"Chapter01 chapter-level SFX should preserve t=0.0 exclusively for S01Hook: {ch01._sfx_events}"
    )

    # Verify S01Hook still fires Frame-1 impact SFX at t=0.0 with zero initial wait()
    scene = anim01_opening.Chapter01()
    scene.init_cues(build_dir=REPO_ROOT)
    events = []
    clock = {"t": 0.0}

    def fake_play(*anims, run_time=1.0, **_kw):
        events.append(("play", round(clock["t"], 4), float(run_time), len(anims)))
        clock["t"] += float(run_time)

    def fake_wait(duration=1.0, **_kw):
        events.append(("wait", round(clock["t"], 4), float(duration), 0))
        clock["t"] += float(duration)

    monkeypatch.setattr(type(scene), "time", property(lambda _self: clock["t"]))
    scene.play = fake_play
    scene.wait = fake_wait
    scene.build = lambda: shots01_opening.S01Hook.build(scene)

    shots01_opening.S01Hook.construct(scene)

    assert events[0][0] == "play" and events[0][1] == pytest.approx(0.0, abs=1e-6)
    assert any(ev["t"] == pytest.approx(0.0, abs=1e-6) for ev in scene._sfx_events)
    assert all(not (ev[0] == "wait" and ev[2] > 4.0) for ev in events)


def test_chapter14_preserves_s124endbridge_youtube_safe_zones_and_window():
    from video.chapters import anim14_tests

    # Chapter14 must keep S124EndBridge as final shot and exclude it from CAMERA_FOCUS_PUSHES
    assert anim14_tests.Chapter14.SHOTS[-1] is shots14_tests.S124EndBridge
    assert "S124EndBridge" not in anim14_tests.Chapter14.CAMERA_FOCUS_PUSHES

    ch14 = anim14_tests.Chapter14()
    ch14.init_cues(build_dir=REPO_ROOT)
    ch14.cue_chapter_sfx()
    s124_start = ch14.cue_times["s124.end_bridge"]
    assert all(ev["t"] < s124_start for ev in ch14._sfx_events), (
        f"Chapter14 chapter-level SFX should not intrude on S124EndBridge window (>={s124_start}s)"
    )

    # End-screen foreground remains 100% clear of YouTube overlay safe zones
    end_scene = shots14_tests.S124EndBridge()
    _plate, foreground = end_scene.build()
    assert shots14_tests.check_endscreen_safe_zones(foreground) == []
