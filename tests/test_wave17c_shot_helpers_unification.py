"""Wave 17C regression tests: unified shot choreographers, HUD/timestamp/rehook helpers,
and native Manim CE 0.22 idioms + bundled SVG icons in `components/shot_helpers.py`."""

from __future__ import annotations

import ast
import functools
import inspect
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = VIDEO_DIR / "chapters"
SHOT_HELPERS_FILE = REPO_ROOT / "components" / "shot_helpers.py"
CHAPTER_HELPERS_FILE = CHAPTERS_DIR / "_helpers.py"
SHOTS01_FILE = CHAPTERS_DIR / "shots01_opening.py"
SHOTS08_FILE = CHAPTERS_DIR / "shots08_structure.py"
SHOTS09_FILE = CHAPTERS_DIR / "shots09_science.py"
SHOTS10_FILE = CHAPTERS_DIR / "shots10_obstacles.py"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(VIDEO_DIR) not in sys.path:
    sys.path.insert(0, str(VIDEO_DIR))


def _top_level_defs(path: Path) -> set[str]:
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    return {node.name for node in tree.body if isinstance(node, ast.FunctionDef)}


def test_zero_duplicate_top_level_defs_across_shot_helpers_and_chapters():
    """`lock_2d_hud`, `cue_word_timestamps`, and `play_rehook_beat` must be defined once
    in `components/shot_helpers.py` and never redefined in `chapters/`."""
    canonical_defs = _top_level_defs(SHOT_HELPERS_FILE)
    for fn in ("lock_2d_hud", "cue_word_timestamps", "play_rehook_beat", "cine"):
        assert fn in canonical_defs, f"Canonical def {fn!r} missing from components/shot_helpers.py"

    assert "rehook_beat" not in canonical_defs, "0-caller rehook_beat() must be removed from components/shot_helpers.py"

    # Strategy helpers folded behind cine() (no duplicate public def statements)
    for legacy_runner in ("show_shot", "cine_cued", "cine_graph", "cine_linear"):
        assert legacy_runner not in canonical_defs, (
            f"{legacy_runner} should be an alias to an internal strategy helper behind cine()"
        )

    chapter_files = sorted(CHAPTERS_DIR.glob("*.py"))
    assert chapter_files, "Expected chapter Python files"
    for ch_file in chapter_files:
        defs = _top_level_defs(ch_file)
        for forbidden in (
            "lock_2d_hud",
            "cue_word_timestamps",
            "play_rehook_beat",
            "play_pill_rehook",
            "show_cued",
            "cine_cued_hud",
            "cine_graph_hud",
            "cine_linear_hud",
        ):
            assert forbidden not in defs, (
                f"Duplicate/drifted top-level def {forbidden!r} found in {ch_file.name}"
            )


def test_chapters_helpers_delegates_cleanly_via_imports_and_partial():
    """`chapters/_helpers.py` must re-export/delegate to `components.shot_helpers` via imports or partial."""
    from chapters import _helpers
    from components import shot_helpers

    assert not hasattr(shot_helpers, "rehook_beat")
    assert "rehook_beat" not in shot_helpers.__all__
    assert "play_rehook_beat" in shot_helpers.__all__

    assert _helpers.play_rehook_beat is shot_helpers.play_rehook_beat
    assert isinstance(_helpers.play_pill_rehook, functools.partial)
    assert _helpers.play_pill_rehook.func is shot_helpers.play_rehook_beat
    assert _helpers.play_pill_rehook.keywords.get("style") == "pill"

    assert isinstance(_helpers.lock_2d_hud, functools.partial)
    assert _helpers.lock_2d_hud.func is shot_helpers.lock_2d_hud
    assert _helpers.lock_2d_hud.keywords.get("replace") is True

    assert isinstance(_helpers.cue_word_timestamps, functools.partial)
    assert _helpers.cue_word_timestamps.func is shot_helpers.cue_word_timestamps
    assert _helpers.cue_word_timestamps.keywords.get("relative") is True

    for name in ("cine_cued_hud", "cine_graph_hud", "cine_linear_hud"):
        fn = getattr(_helpers, name)
        assert isinstance(fn, functools.partial)
        assert fn.func is shot_helpers.cine

    assert isinstance(_helpers.show_cued, functools.partial)
    assert _helpers.show_cued.func is shot_helpers.show_shot


def test_cue_word_timestamps_absolute_and_relative_modes():
    """`cue_word_timestamps` must support both absolute (`relative=False`) and 0.0-based (`relative=True`) modes."""
    from components import arabic, shot_helpers

    class _StubScene:
        cue_times = {"c1": 3.5}

    sc = _StubScene()
    text = "عراق باس اليوم"

    # Absolute mode (default relative=False)
    ts_abs = shot_helpers.cue_word_timestamps(sc, text, "c1", 0.9)
    assert ts_abs is not None and len(ts_abs) == 3
    assert ts_abs[0][0] == pytest.approx(3.5)
    assert ts_abs[-1][1] == pytest.approx(4.4)
    assert shot_helpers.cue_word_timestamps(sc, text, "missing", 0.9) is None
    assert shot_helpers.cue_word_timestamps(sc, "كلمة", "c1", 0.9) is None

    # Mobject with .source_text matches string output
    mob = arabic.ar(text, size=42)
    assert shot_helpers.cue_word_timestamps(sc, mob, "c1", 0.9) == ts_abs

    # Relative mode (relative=True): starts at 0.0 and accepts cue_key=None
    ts_rel = shot_helpers.cue_word_timestamps(sc, text, "c1", 0.9, relative=True)
    assert ts_rel is not None and len(ts_rel) == 3
    assert ts_rel[0][0] == pytest.approx(0.0)
    assert ts_rel[-1][1] == pytest.approx(0.9)

    ts_rel_none = shot_helpers.cue_word_timestamps(sc, text, None, 0.9, relative=True)
    assert ts_rel_none == ts_rel
    assert shot_helpers.cue_word_timestamps(sc, text, "missing", 0.9, relative=True) is None


@pytest.mark.parametrize("style", ["plate", "pill"])
def test_play_rehook_beat_plate_and_pill_presets(style: str):
    """Canonical `play_rehook_beat` must support both `plate` and `pill` presets with
    caption-safe clearance, word-aligned WriteRTL, and HUD locking."""
    from components import shot_helpers
    from components.arabic import WriteRTL
    from components.tokens import EASE

    class _StubScene:
        animate_mode = True
        cue_times = {"rehook.test": 12.0}

        def __init__(self):
            self.at_calls: list[str] = []
            self.play_calls: list[tuple] = []
            self.hud: list = []

        def at(self, ck: str):
            self.at_calls.append(ck)

        def dur(self, _ck: str, cap=None):
            return 0.7 if cap is None else min(0.7, cap)

        def play(self, *anims, **kw):
            self.play_calls.append((anims, kw))

        def register_fixed_hud(self, *mobs):
            self.hud.extend(mobs)

    sc = _StubScene()
    badge = shot_helpers.play_rehook_beat(
        sc,
        "rehook.test",
        "السؤال الأهم بعده جاي",
        style=style,
    )
    assert badge is not None
    assert sc.at_calls == ["rehook.test"]
    assert "rehook.test" in getattr(sc, "_consumed_cues", set())
    assert badge in sc.hud
    assert float(badge.get_bottom()[1]) >= -2.80 - 0.05
    assert sc.play_calls and sc.play_calls[-1][1].get("rate_func") is EASE.enter

    write_anims = [a for a in sc.play_calls[-1][0] if isinstance(a, WriteRTL)]
    assert len(write_anims) == 1
    assert write_anims[0]._word_windows is not None and len(write_anims[0]._word_windows) >= 2


def test_pulse_uses_native_lagged_start_map_indicate():
    """`pulse()` must use Manim CE 0.22 `LaggedStartMap(Indicate, ...)` instead of sequential loops."""
    from manim import Circle, Indicate, LaggedStartMap, VGroup

    from components import shot_helpers

    src = inspect.getsource(shot_helpers.pulse)
    assert "LaggedStartMap" in src
    assert "Indicate" in src
    assert ".animate.scale(" not in src

    played = []

    class _StubScene:
        def play(self, *anims, **kw):
            played.append((anims, kw))

    n1 = VGroup(Circle(radius=0.4))
    n2 = VGroup(Circle(radius=0.4))
    shot_helpers.pulse(n1, n2)(_StubScene())

    assert len(played) == 1
    anims = played[0][0]
    assert len(anims) == 1
    assert isinstance(anims[0], LaggedStartMap)
    assert len(anims[0].animations) == 2
    assert all(isinstance(a, Indicate) for a in anims[0].animations)


def test_container_seat_chair_use_bundled_svgs_via_load_icon(monkeypatch):
    """`container()`, `seat()`, and `chair()` must load bundled `assets/icons/` SVGs via `load_icon`."""
    from components import shot_helpers

    calls: list[tuple[str, str | None, str | None]] = []
    real_load_icon = shot_helpers.load_icon

    def _spy_load_icon(name, pack=None, style=None, **kw):
        calls.append((name, pack, style))
        return real_load_icon(name, pack=pack, style=style, **kw)

    monkeypatch.setattr(shot_helpers, "load_icon", _spy_load_icon)

    c_mob = shot_helpers.container(width=2.1, height=0.9, label="كمارك")
    assert c_mob.width <= shot_helpers.SMPTE_SAFE_WIDTH + 0.05
    assert c_mob.height <= shot_helpers.SMPTE_SAFE_HEIGHT + 0.05

    s_full = shot_helpers.seat(width=0.52, empty=False)
    s_empty = shot_helpers.seat(width=0.52, empty=True)
    assert s_full.width == pytest.approx(0.52, abs=0.05)
    assert s_empty.width == pytest.approx(0.52, abs=0.05)

    ch_mob = shot_helpers.chair(width=0.85, plate_text="الوزير", squash=0.92)
    assert ch_mob.width <= shot_helpers.SMPTE_SAFE_WIDTH + 0.05

    assert ("box-seam-fill", "bootstrap", None) in calls
    assert ("chair-office", "fa_pro", "regular") in calls
    assert calls.count(("chair-office", "fa_pro", "regular")) == 3


def test_shots01_opening_removes_chip_emblem_gauge_group_and_local_runners():
    """`shots01_opening.py` must remove `_chip_emblem`, `gauge_group`, and local runners,
    and delegate to `emblem_medallion` and `cine()`."""
    defs = _top_level_defs(SHOTS01_FILE)
    for removed in ("_chip_emblem", "gauge_group", "_head", "_still", "_active_plate", "_begin", "_end"):
        assert removed not in defs, f"Local helper {removed!r} should be removed from shots01_opening.py"

    src = SHOTS01_FILE.read_text(encoding="utf-8")
    assert "emblem_medallion(" in src
    assert "cine(" in src
    assert "غوغل" not in src


def test_chapters_08_09_10_bind_canonical_play_rehook_beat_without_wrapper_defs():
    """Chapters 08, 09, 10 must bind `play_rehook_beat` directly to canonical `shot_helpers.play_rehook_beat`."""
    from chapters import shots08_structure, shots09_science, shots10_obstacles
    from components import shot_helpers

    for mod in (shots08_structure, shots09_science, shots10_obstacles):
        assert isinstance(mod.play_rehook_beat, functools.partial)
        assert mod.play_rehook_beat.func is shot_helpers.play_rehook_beat


def test_no_ghoogle_spelling_in_wave17c_files():
    """Arabic copy must always use `كوكل`, never `غوغل`."""
    for path in (
        SHOT_HELPERS_FILE,
        CHAPTER_HELPERS_FILE,
        SHOTS01_FILE,
        SHOTS08_FILE,
        SHOTS09_FILE,
        SHOTS10_FILE,
    ):
        assert "غوغل" not in path.read_text(encoding="utf-8"), f"Found غوغل in {path.name}"
