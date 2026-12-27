"""Automated QC & retention tests for Wave 3 Task A:
- 0-20s Extreme Hook & Thumbnail Continuity (`S01Hook` in `shots01_opening.py` + `anim01_opening.py`)
- YouTube End-Screen Overlay Safe Zones & Unbroken Bridge (`S124EndBridge` in `shots14_tests.py` + `anim14_tests.py`)

Run via: pytest -v tests/test_retention_hook_endscreen.py
"""
import ast
import sys
from pathlib import Path

import pytest
from manim import ImageMobject, MarkupText, Prism, SVGMobject, Text

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from chapters import anim01_opening
from chapters import anim14_tests
from chapters import shots01_opening
from chapters import shots14_tests
from pipeline import theme

SCRIPT_TEXT = (REPO_ROOT / "videos" / "iraq-digital-govt" / "script-round36.txt").read_text(encoding="utf-8")
BANNED_DISCLAIMER = (
    "\u0631\u0633\u0645 \u062a\u0648\u0636\u064a\u062d\u064a - "
    "\u0628\u0633 \u0645\u0648 \u0628\u0645\u0642\u0627\u0633"
)
PREMATURE_END_SIGNALS = ("بالنهاية", "الخلاصة", "في الختام", "شكراً للمشاهدة")


def _walk_mobjects(root):
    out = [root]
    for sub in getattr(root, "submobjects", []):
        out.extend(_walk_mobjects(sub))
    return out


# ---------------------------------------------------------------------------
# 1. S01Hook: Frame-1 Immediate Motion, SFX, Thumbnail Continuity, 3D & Icons
# ---------------------------------------------------------------------------

def test_s01_hook_frame1_immediate_motion_and_sfx_zero_initial_stall(monkeypatch):
    """S01Hook must fire an SFX cue at t=0.0 and begin kinetic motion on Frame 1
    with zero preceding wait() stall."""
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

    assert len(events) >= 4, f"Expected multi-beat kinetic choreography in S01Hook, got {events}"
    # First timeline action MUST be play() at t == 0.0 (zero initial static wait stall)
    first_kind, first_t, first_rt, first_n = events[0]
    assert first_kind == "play", f"Frame-1 stall detected: first event was {events[0]}"
    assert first_t == pytest.approx(0.0, abs=1e-6), f"First motion did not start at t=0.0: {events[0]}"
    assert first_rt > 0.0 and first_n >= 2

    # Frame-1 SFX cue must be recorded at t == 0.0
    frame1_sfx = [ev for ev in scene._sfx_events if ev["t"] == pytest.approx(0.0, abs=1e-6)]
    assert len(frame1_sfx) >= 1, f"Missing Frame-1 (t=0.0) SFX cue in S01Hook: {scene._sfx_events}"

    # No single static wait in S01Hook may exceed 4.0s
    long_waits = [ev for ev in events if ev[0] == "wait" and ev[2] > 4.0]
    assert long_waits == [], f"Static wait > 4.0s found in S01Hook: {long_waits}"


def test_s01_hook_thumbnail_continuity_3d_components_icons_and_non_oil_plate():
    """S01Hook must replace bg('oil.jpg') with the curated 4K digital-mobile plate,
    deliver thumbnail continuity, use true 3D components and bundled SVG icons,
    and surface the Zeigarnik Open Loop."""
    src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots01_opening.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="videos/iraq-digital-govt/chapters/shots01_opening.py")
    s01_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S01Hook")

    # Verify bg() is NEVER called with oil.jpg inside S01Hook
    for node in ast.walk(s01_cls):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id == "bg":
            if node.args and isinstance(node.args[0], ast.Constant):
                assert "oil" not in str(node.args[0].value).lower(), (
                    "S01Hook must not pass disconnected oil.jpg to bg()"
                )

    assert shots01_opening.S01Hook.PRIMARY_PLATE == "ch02_04/scene_s09.jpg"

    # Build S01Hook in still mode and inspect actual rendered mobjects
    scene = shots01_opening.S01Hook()
    scene.construct()

    all_mobs = []
    for mob in scene.mobjects:
        all_mobs.extend(_walk_mobjects(mob))

    plates = [m for m in all_mobs if isinstance(m, ImageMobject)]
    assert len(plates) >= 2, "Expected 4K background plate + persistent brand logo ImageMobjects"

    prisms = [m for m in all_mobs if isinstance(m, Prism)]
    assert len(prisms) >= 6, (
        f"S01Hook must use true 3D Prism components from components/three_d.py (found {len(prisms)})"
    )

    svgs = [m for m in all_mobs if isinstance(m, SVGMobject)]
    assert len(svgs) >= 4, (
        f"S01Hook must include bundled SVG icons from icons/ (found {len(svgs)})"
    )

    # Thumbnail-continuity copy & Zeigarnik Open Loop present in S01Hook source
    s01_text = ast.get_source_segment(src, s01_cls) or ""
    assert "تخلصك من الورق؟" in s01_text, "S01Hook must echo thumbnail primary promise"
    assert "التوصيل؟" in s01_text, "S01Hook must echo thumbnail secondary delivery-fee stakes"
    assert "منو يدفع" in s01_text and "منو يستفيد" in s01_text, (
        "S01Hook must surface the Zeigarnik Open Loop"
    )
    assert "institutional_plaque_3d" in s01_text
    assert "building_tower_3d" in s01_text


def test_anim01_opening_zeigarnik_loop_within_20s_and_no_static_hold_over_4s():
    """anim01_opening.WORD_CUES must start at 0.0s, surface the Zeigarnik Open Loop
    within the first 20s, align 100% with videos/iraq-digital-govt/script-round36.txt, and have zero
    consecutive cue intervals > 4.0s."""
    cues = anim01_opening.WORD_CUES
    assert cues[0][0] == "s01.plate" and cues[0][2] == pytest.approx(0.0)

    # Zeigarnik Open Loop cue surfaced within first 20.0s
    loop_cues = [(k, w, t) for k, w, t in cues if k == "s01.loop" or "منو يدفع" in w]
    assert any(t <= 20.0 for _, _, t in loop_cues), (
        f"Zeigarnik Open Loop must surface within first 20s, found: {loop_cues}"
    )

    # Script alignment, strict monotonicity, and zero gaps > 4.0s
    for idx, (key, phrase, t) in enumerate(cues):
        assert phrase in SCRIPT_TEXT, f"Cue {key!r} phrase {phrase!r} missing from script-round36.txt"
        if idx > 0:
            prev_key, _, prev_t = cues[idx - 1]
            gap = float(t) - float(prev_t)
            assert gap > 0.0, f"Non-monotonic cue {key} ({t}) after {prev_key} ({prev_t})"
            assert gap <= 4.0, (
                f"Static hold > 4.0s in anim01_opening.py between {prev_key} ({prev_t}s) "
                f"and {key} ({t}s): gap={gap:.2f}s"
            )


# ---------------------------------------------------------------------------
# 2. S124EndBridge: >= 6.0s YouTube End-Screen Window, Safe Zones & Ambient Motion
# ---------------------------------------------------------------------------

def test_s124_endbridge_explicit_youtube_safe_zones_and_zero_occlusion():
    """shots14_tests.YOUTUBE_ENDSCREEN_SAFE_ZONES must define left/right next-video
    cards + subscribe element, and zero S124EndBridge foreground elements may collide."""
    zones = shots14_tests.YOUTUBE_ENDSCREEN_SAFE_ZONES
    assert {"left_video_card", "right_video_card", "subscribe_element"}.issubset(zones.keys())

    for zname, spec in zones.items():
        sx0, sx1, sy0, sy1 = spec["scene"]
        nx0, ny0, nx1, ny1 = spec["normalized"]
        assert sx0 < sx1 and sy0 < sy1, f"Invalid scene coords for {zname}: {spec}"
        assert 0.0 <= nx0 < nx1 <= 1.0 and 0.0 <= ny0 < ny1 <= 1.0, (
            f"Invalid normalized coords for {zname}: {spec}"
        )

    # Build S124EndBridge and check every foreground mobject against all safe zones
    scene = shots14_tests.S124EndBridge()
    _plate_mob, foreground = scene.build()

    collisions = shots14_tests.check_endscreen_safe_zones(foreground)
    assert collisions == [], (
        f"S124EndBridge foreground mobjects collide with YouTube end-screen zones: {collisions}"
    )

    # Also check every leaf text/SVG/3D mobject individually
    leaf_mobs = []
    for grp in foreground:
        leaf_mobs.extend(_walk_mobjects(grp))
    leaf_collisions = shots14_tests.check_endscreen_safe_zones(leaf_mobs)
    assert leaf_collisions == [], (
        f"S124EndBridge leaf mobjects collide with YouTube end-screen zones: {leaf_collisions}"
    )

    # Verify check_endscreen_safe_zones positively catches an overlapping element
    from pipeline import arabic_text
    bad_mob = arabic_text.ar("تداخل", size=42).move_to([3.8, -2.2, 0])
    caught = shots14_tests.check_endscreen_safe_zones([bad_mob])
    assert any(c["zone"] == "right_video_card" for c in caught), (
        f"Safe-zone checker failed to detect collision in right_video_card: {caught}"
    )

    # Verify true 3D components and bundled SVG icons in S124EndBridge
    prisms = [m for m in leaf_mobs if isinstance(m, Prism)]
    assert len(prisms) >= 6, f"S124EndBridge must include true 3D Prism plaques (found {len(prisms)})"
    svgs = [m for m in leaf_mobs if isinstance(m, SVGMobject)]
    assert len(svgs) >= 3, f"S124EndBridge must include bundled SVG icons (found {len(svgs)})"


def test_s124_endbridge_duration_at_least_6s_with_continuous_ambient_motion():
    """S124EndBridge must run >= 6.0s (YouTube 5-20s window) with continuous ambient
    motion, an SFX cue, and zero static holds > 4.0s."""
    scene = anim14_tests.Chapter14()
    scene.init_cues(build_dir=REPO_ROOT)

    events = []
    clock = {"t": 0.0}

    def fake_play(*anims, run_time=1.0, **_kw):
        events.append(("play", round(clock["t"], 4), float(run_time), len(anims)))
        clock["t"] += float(run_time)

    def fake_wait(duration=1.0, **_kw):
        events.append(("wait", round(clock["t"], 4), float(duration), 0))
        clock["t"] += float(duration)

    scene.play = fake_play
    scene.wait = fake_wait
    scene.build = lambda: shots14_tests.S124EndBridge.build(scene)

    shots14_tests.S124EndBridge.construct(scene)

    total_play_time = sum(ev[2] for ev in events if ev[0] == "play")
    assert total_play_time >= 6.0, (
        f"S124EndBridge active duration {total_play_time:.2f}s < 6.0s target (YouTube 5-20s window)"
    )
    assert getattr(scene, "_endbridge_active_duration", 0.0) >= 6.0

    # Continuous ambient motion: >= 6 play beats, zero static waits > 4.0s
    play_events = [ev for ev in events if ev[0] == "play"]
    assert len(play_events) >= 6, f"Expected continuous ambient motion beats, got {len(play_events)}"
    long_waits = [ev for ev in events if ev[0] == "wait" and ev[2] > 4.0]
    assert long_waits == [], f"Static wait > 4.0s found in S124EndBridge: {long_waits}"
    assert len(scene._sfx_events) >= 1, "S124EndBridge should emit an institutional SFX cue"


def test_anim14_tests_endbridge_window_and_zero_static_holds_over_4s():
    """anim14_tests.WORD_CUES must span >= 6.0s for S124EndBridge, align 100% with
    videos/iraq-digital-govt/script-round36.txt, and have zero cue gaps > 4.0s."""
    cues = anim14_tests.WORD_CUES
    for idx, (key, phrase, t) in enumerate(cues):
        assert phrase in SCRIPT_TEXT, f"Cue {key!r} phrase {phrase!r} missing from script-round36.txt"
        if idx > 0:
            prev_key, _, prev_t = cues[idx - 1]
            gap = float(t) - float(prev_t)
            assert gap > 0.0, f"Non-monotonic cue {key} ({t}) after {prev_key} ({prev_t})"
            assert gap <= 4.0, (
                f"Static hold > 4.0s in anim14_tests.py between {prev_key} ({prev_t}s) "
                f"and {key} ({t}s): gap={gap:.2f}s"
            )

    s124_times = [float(t) for k, _w, t in cues if k.startswith("s124.")]
    assert len(s124_times) >= 3, f"Expected multi-cue S124EndBridge window, got {s124_times}"
    span = max(s124_times) - min(s124_times)
    assert span >= 6.0, f"S124EndBridge cue span {span:.2f}s < 6.0s in anim14_tests.py"


# ---------------------------------------------------------------------------
# 3. Institutional Standards: Strict Noto Kufi Arabic, Logo, WCAG, Zero End-Signals
# ---------------------------------------------------------------------------

def test_institutional_standards_font_contrast_zero_end_signals_and_zero_disclaimers():
    """Enforce strict Noto Kufi Arabic, zero premature end-signals, zero banned
    disclaimers, persistent top-left logo, and WCAG 2.2 AA contrast across both shots."""
    for rel_file in ("videos/iraq-digital-govt/chapters/shots01_opening.py", "videos/iraq-digital-govt/chapters/anim01_opening.py", "videos/iraq-digital-govt/chapters/shots14_tests.py", "videos/iraq-digital-govt/chapters/anim14_tests.py"):
        content = (REPO_ROOT / rel_file).read_text(encoding="utf-8")
        assert BANNED_DISCLAIMER not in content, f"Banned disclaimer found in {rel_file}"

    # Zero premature end-signals in S124EndBridge and anim14_tests.py
    s14_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "shots14_tests.py").read_text(encoding="utf-8")
    tree = ast.parse(s14_src, filename="videos/iraq-digital-govt/chapters/shots14_tests.py")
    s124_cls = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "S124EndBridge")
    s124_src = ast.get_source_segment(s14_src, s124_cls) or ""
    anim14_src = (REPO_ROOT / "videos" / "iraq-digital-govt" / "chapters" / "anim14_tests.py").read_text(encoding="utf-8")
    for sig in PREMATURE_END_SIGNALS:
        assert sig not in s124_src, f"Premature end-signal {sig!r} found in S124EndBridge"
        assert sig not in anim14_src, f"Premature end-signal {sig!r} found in anim14_tests.py"

    # Verify strict Noto Kufi Arabic font on all rendered text mobjects + top-left logo
    for scene_cls in (shots01_opening.S01Hook, shots14_tests.S124EndBridge):
        sc = scene_cls()
        sc.construct()
        all_mobs = []
        for m in sc.mobjects:
            all_mobs.extend(_walk_mobjects(m))

        text_mobs = [m for m in all_mobs if isinstance(m, (Text, MarkupText))]
        assert len(text_mobs) >= 3, f"Expected Arabic text mobjects in {scene_cls.__name__}"
        for tm in text_mobs:
            font_name = getattr(tm, "font", None)
            if font_name:
                assert font_name == "Noto Kufi Arabic", (
                    f"Forbidden font {font_name!r} in {scene_cls.__name__} (must be 'Noto Kufi Arabic')"
                )

        # Persistent top-left logo present (z_index >= 1000 or top-left ImageMobject)
        top_left_logos = [
            m for m in sc.mobjects
            if isinstance(m, ImageMobject)
            and float(m.get_left()[0]) < -4.0
            and float(m.get_top()[1]) > 2.0
        ]
        assert len(top_left_logos) >= 1, f"Persistent top-left logo missing in {scene_cls.__name__}"

    # WCAG 2.2 AA contrast verification on primary hook & end-bridge pairs
    assert theme.contrast_ratio(theme.C.CREAM, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.GOLD, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.TEAL_LIGHT, theme.C.BG) >= 4.5
    assert theme.contrast_ratio(theme.C.CREAM, theme.C.SURFACE) >= 4.5
