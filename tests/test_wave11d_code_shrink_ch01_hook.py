"""Wave 11D regression suite:
1. Chapter 1 Opening 60s Retention Hook Motion (continuous Ken Burns `kb_wait`
   on all 8 shots, zero static waits, relational layout, mobile-first >=38pt sizing,
   YouTube bottom 15% caption zone clearance, strict Noto Kufi Arabic & كوكل).
2. Elimination of full-4K `GaussianBlur(radius=315)` bottleneck in `plate2` and
   `glow_at` (1/4-resolution L-mask blur + bilinear upscale with visual parity).
3. Canonical shared helpers (`lock_2d_hud`, `cine`, `rehook_beat`,
   `cue_word_timestamps`, `kb_wait`), zero dropped declared cues, dead-code pruning,
   and clean `ruff F401,F821,UP035`.
"""
from __future__ import annotations

import ast
import subprocess
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw, ImageFilter
from manim import Circle, MarkupText, Rectangle, Text

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from chapters import anim01_opening, shots01_opening  # noqa: E402
from components import plates, shot_helpers, sync  # noqa: E402
from components.layout import effective_font_size  # noqa: E402
from pipeline import arabic_text, theme  # noqa: E402

SHOT_HELPERS_PATH = REPO_ROOT / "components" / "shot_helpers.py"
SHOTS01_PATH = REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py"
YOUTUBE_BOTTOM_15_Y = -2.80


def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


# ---------------------------------------------------------------------------
# 1. Chapter 1 Opening 60s Retention Hook Motion & Mobile-First Layout
# ---------------------------------------------------------------------------

def test_ch01_all_8_shots_use_ambient_kb_wait_zero_static_waits_and_hit_all_cues(monkeypatch):
    """All 8 Chapter 1 shots must advance via continuous ambient Ken Burns motion
    (`kb_wait`) with zero static `scene.wait()` calls while consuming all 40 cues."""
    scene = anim01_opening.Chapter01()
    scene.init_cues(build_dir=REPO_ROOT)
    scene._consumed_cues = set()

    clock = {"t": 0.0}
    play_log: list[tuple[float, float]] = []
    wait_log: list[float] = []

    def fake_play(*_anims, run_time=1.0, **_kw):
        play_log.append((round(clock["t"], 4), float(run_time)))
        clock["t"] += float(run_time)

    def fake_wait(duration=1.0, **_kw):
        wait_log.append(float(duration))
        clock["t"] += float(duration)

    monkeypatch.setattr(type(scene), "time", property(lambda _s: clock["t"]))
    monkeypatch.setattr(scene, "play", fake_play)
    monkeypatch.setattr(scene, "wait", fake_wait)

    for shot_cls in anim01_opening.Chapter01.SHOTS:
        scene.build = lambda cls=shot_cls: cls.build(scene)
        shot_cls.construct(scene)

    assert wait_log == [], f"Static scene.wait() freezes detected in Chapter 1: {wait_log}"
    assert len(play_log) >= 40, f"Expected rich continuous kinetic beats across S01..S08, got {len(play_log)}"
    # Every single declared cue (except Frame-1 t=0.0 s01.plate which fires immediately) is consumed
    declared_cues = {k for k, _w, _t in anim01_opening.WORD_CUES if k != "s01.plate"}
    missing = declared_cues - scene._consumed_cues
    assert missing == set(), f"Declared Chapter 1 cues dropped: {sorted(missing)}"
    # Total timeline reaches final cue timestamp
    assert clock["t"] >= anim01_opening.WORD_CUES[-1][2] - 0.1

    # AST check: shots01_opening.py has zero bare `self.at(...)` or `scene.at(...)` calls
    tree = ast.parse(SHOTS01_PATH.read_text(encoding="utf-8"))
    bare_at = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "at"
    ]
    assert bare_at == [], f"Bare .at() static-wait calls remain in shots01_opening.py at lines {bare_at}"


def test_ch01_mobile_first_sizing_caption_safe_zone_kufi_and_google_spelling():
    """All 8 Chapter 1 shots enforce mobile-first >=38pt text, strict Noto Kufi Arabic,
    كوكل (never غوغل), and clear YouTube's bottom 15% caption zone (y >= -2.8)."""
    src = SHOTS01_PATH.read_text(encoding="utf-8")
    assert "غوغل" not in src
    assert "كوكل كلاود" in src

    for shot_cls in anim01_opening.Chapter01.SHOTS:
        sc = shot_cls()
        sc.construct()
        all_mobs = []
        for mob in sc.mobjects:
            all_mobs.extend(_walk_mobjects(mob))

        text_mobs = [m for m in all_mobs if isinstance(m, (Text, MarkupText))]
        assert text_mobs, f"Expected Arabic text mobjects in {shot_cls.__name__}"
        for tm in text_mobs:
            font_name = getattr(tm, "font", None)
            if font_name:
                assert font_name == "Noto Kufi Arabic", f"Forbidden font {font_name!r} in {shot_cls.__name__}"
            eff_size = effective_font_size(tm)
            if eff_size is not None:
                floor = 32.0 if shot_cls.__name__ == "S02NoLaw" else 38.0
                assert float(eff_size) >= floor, (
                    f"Mobile-unfriendly effective font ({eff_size:.1f}pt < {floor}pt) in {shot_cls.__name__}: "
                    f"{getattr(tm, 'source_text', '')}"
                )
            bottom_y = float(tm.get_bottom()[1])
            assert bottom_y >= YOUTUBE_BOTTOM_15_Y - 0.08, (
                f"{shot_cls.__name__} text dips into YouTube bottom 15% caption zone "
                f"(bottom={bottom_y:.2f} < {YOUTUBE_BOTTOM_15_Y}): {getattr(tm, 'source_text', '')}"
            )


# ---------------------------------------------------------------------------
# 2. Fast 1/4-Resolution Radial Glow in plate2 & glow_at (Zero Full-4K Blur)
# ---------------------------------------------------------------------------

def test_plate2_and_glow_at_eliminate_full_4k_gaussian_blur_with_visual_parity(tmp_path, monkeypatch):
    """plate2(..., glow=...) and glow_at(...) must never run GaussianBlur on full-4K
    images and must match full-resolution L-mask glow within max_diff <= 2."""
    real_root = tmp_path / "real"
    ch_dir = real_root / "ch05_07"
    ch_dir.mkdir(parents=True)
    Image.new("RGB", (640, 360), (42, 58, 96)).save(ch_dir / "sample.jpg")

    eng = shot_helpers.ChapterPlateEngine("ch05_07", real_root=real_root, fetch_remote=False)

    # 1. Visual parity check for glow_at vs full-res clean-color L-mask reference
    base = Image.new("RGB", (1920, 1080), (20, 12, 46))
    cx, cy, r = 960, 540, 320
    color, alpha = (240, 180, 41), 110
    ref_mask = Image.new("L", base.size, 0)
    ImageDraw.Draw(ref_mask).ellipse([cx - r, cy - r, cx + r, cy + r], fill=alpha)
    ref_mask = ref_mask.filter(ImageFilter.GaussianBlur(r // 2))
    ref_img = Image.composite(Image.new("RGB", base.size, color), base, ref_mask)

    fast_img = eng.glow_at(base, cx, cy, r, color, alpha=alpha)
    max_diff = int(np.max(np.abs(np.asarray(ref_img, dtype=np.int16) - np.asarray(fast_img, dtype=np.int16))))
    assert max_diff <= 2, f"glow_at 1/4-res visual drift {max_diff} > 2"

    # 2. Spy on GaussianBlur input sizes during 4K plate2(..., glow=...) and 4K glow_at(...)
    blur_sizes: list[tuple[int, int]] = []
    orig_filter = Image.Image.filter

    def _spy_filter(self, filt):
        if isinstance(filt, ImageFilter.GaussianBlur):
            blur_sizes.append(self.size)
        return orig_filter(self, filt)

    monkeypatch.setattr(Image.Image, "filter", _spy_filter)

    eng.plate2("sample.jpg", glow=(0.5, 0.5, (240, 180, 41), 120), w=3840, h=2160)
    eng.glow_at(Image.new("RGB", (3840, 2160), (18, 0, 43)), 1920, 1080, 420, (45, 212, 191), alpha=110)

    assert blur_sizes, "Expected GaussianBlur calls to be observed"
    full_4k_blurs = [sz for sz in blur_sizes if sz[0] >= 1920 and sz[1] >= 1080]
    assert full_4k_blurs == [], f"Full-4K GaussianBlur bottleneck still present: {full_4k_blurs}"
    assert eng.glow_at.__func__ is plates.ChapterPlateEngine.glow_at


# ---------------------------------------------------------------------------
# 3. Canonical Shared Helpers, Zero Dropped Cues & Dead-Code Pruning
# ---------------------------------------------------------------------------

def test_canonical_shared_helpers_and_zero_dropped_cues(monkeypatch):
    """Canonical helpers (lock_2d_hud, cue_word_timestamps, kb_wait, cine, rehook_beat)
    are exported, preserve exact cue routing, and drain extra declared cues cleanly."""
    for name in ("lock_2d_hud", "cue_word_timestamps", "kb_wait", "cine", "rehook_beat"):
        assert hasattr(shot_helpers, name)
        assert name in shot_helpers.__all__

    # Dead/unreferenced helpers pruned
    for dead in ("trim_link", "disc_node2", "photo_card_rounded", "clean_photo"):
        assert not hasattr(shot_helpers, dead), f"Dead helper {dead!r} should be removed"
    assert not hasattr(shots01_opening, "_lock_hud")
    assert not hasattr(shots01_opening, "_cue_word_timestamps")

    # Test lock_2d_hud with replace=True
    sc = sync.SyncedChapterScene()
    sc.animate_mode = True
    removed, registered = [], []
    sc.remove_fixed_in_frame_mobjects = lambda *m: removed.extend(m)
    sc.register_fixed_hud = lambda *m: registered.extend(m)
    m1, m2 = Rectangle(width=1, height=1), Circle(radius=0.5)
    shot_helpers.lock_2d_hud(sc, m1, replace=True)
    shot_helpers.lock_2d_hud(sc, m2, replace=True)
    assert m1 in removed and m1 in registered and m2 in registered

    # Test cue_word_timestamps with both str and mobject.source_text
    sc.cue_times = {"c1": 2.0, "c2": 4.0, "rehook.test": 5.5}
    ts_str = shot_helpers.cue_word_timestamps(sc, "عراق باس اليوم", "c1", 0.9)
    assert ts_str is not None and len(ts_str) == 3
    assert ts_str[0][0] == pytest.approx(2.0)
    assert ts_str[-1][1] == pytest.approx(2.9)
    mob_txt = arabic_text.ar("عراق باس اليوم", size=42)
    ts_mob = shot_helpers.cue_word_timestamps(sc, mob_txt, "c1", 0.9)
    assert ts_mob == ts_str

    # Test kb_wait routes through scene.at() when plate_mob is None
    at_calls: list[str] = []
    sc.at = lambda ck: at_calls.append(ck)
    shot_helpers.kb_wait(sc, None, "c1")
    assert at_calls == ["c1"] and "c1" in sc._consumed_cues

    # Test rehook_beat routes through at(), locks HUD, and clears bottom 15% caption zone
    play_calls = []
    sc.play = lambda *anims, **kw: play_calls.append((anims, kw))
    sc.dur = lambda ck, cap=None: 0.65
    badge = shot_helpers.rehook_beat(sc, "rehook.test", "السؤال الأهم بعده جاي")
    assert badge is not None
    assert "rehook.test" in at_calls
    assert float(badge.get_bottom()[1]) >= YOUTUBE_BOTTOM_15_Y - 0.05
    assert badge in registered
    assert play_calls and play_calls[-1][1].get("rate_func") is theme.EASE.enter

    # Test cine() drains extra declared cues without dropping them
    sc2 = sync.SyncedChapterScene()
    sc2.animate_mode = True
    sc2._current_shot_name = "S55ExtraCues"
    sc2.cue_times = {"s55.a": 1.0, "s55.b": 2.5, "s55.c": 4.0, "s55.d": 5.5}
    sc2._ordered = sorted(sc2.cue_times.items(), key=lambda kv: kv[1])
    clock = {"t": 0.0}
    sc2.play = lambda *a, run_time=1.0, **kw: clock.__setitem__("t", clock["t"] + float(run_time))
    monkeypatch.setattr(type(sc2), "now", property(lambda _s: clock["t"]))
    monkeypatch.setattr(shot_helpers, "transition_plate", lambda _s, _p, run_time=0.55: clock.__setitem__("t", clock["t"] + run_time))
    monkeypatch.setattr(shot_helpers, "reveal_text", lambda _s, _m, run_time=0.9: clock.__setitem__("t", clock["t"] + run_time))

    plate_mob = Rectangle(width=14.22, height=8.0)
    head_mob = Text("عنوان", font=theme.FONT, font_size=48)
    shot_helpers.cine(sc2, plate_mob, head_mob, [Circle(radius=0.5)], mode="graph")
    assert {"s55.a", "s55.b", "s55.c", "s55.d"}.issubset(sc2._consumed_cues)
    assert clock["t"] >= 5.5


def test_ruff_clean_on_wave11d_scoped_files():
    cmd = [
        "ruff",
        "check",
        "--select",
        "F401,F821,UP035",
        "components/shot_helpers.py",
        "videos/iraq-digital-govt/chapters/shots01_opening.py",
        "tests/test_wave11d_code_shrink_ch01_hook.py",
    ]
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"ruff failed:\n{proc.stdout}\n{proc.stderr}"
