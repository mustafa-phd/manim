"""Wave 9F regression suite for shots08..14 refactor (Chapters 8–14).

Verifies:
1. Relational layout share >= 85% across shots08..14 (overall and per-file).
2. Zero raw RoundedRectangle panel bloat across shots08..14.
3. Zero raw PIL Image.new / ImageDraw boilerplate across shots08..14.
4. Zero raw hex color literals (#RGB / #RRGGBB) across shots08..14.
5. Native Manim CE 0.22 idioms: zero division-scaling anti-patterns and zero
   sequential `for ...: play(...)` loops.
6. Strict Arabic branding & copy hygiene: zero غوغل, zero banned disclaimers,
   zero FadeOut( on Arabic text, zero legacy 10.6 width caps.
7. Zero unused imports or deprecated typing ABCs (`ruff check --select F401,UP035`).
8. Zero duplicate photographic background plates across shots08..14.
9. Runtime construction smoke tests for representative refactored shots across
   all seven chapters (shots08..14).
"""

from __future__ import annotations

import ast
import importlib
import pathlib
import re
import subprocess
import sys

import pytest
from manim import config

ROOT = pathlib.Path(__file__).resolve().parent.parent

SHOTS_08_14 = (
    "videos/iraq-digital-govt/chapters/shots08_structure.py",
    "videos/iraq-digital-govt/chapters/shots09_science.py",
    "videos/iraq-digital-govt/chapters/shots10_obstacles.py",
    "videos/iraq-digital-govt/chapters/shots11_data.py",
    "videos/iraq-digital-govt/chapters/shots12_supporters.py",
    "videos/iraq-digital-govt/chapters/shots13_gtmi.py",
    "videos/iraq-digital-govt/chapters/shots14_tests.py",
)

RELATIONAL_PAT = re.compile(
    r"\.(next_to|arrange|arrange_in_grid|to_edge|to_corner|align_to)\s*\(|\brtl_row\s*\("
)
ABSOLUTE_PAT = re.compile(r"\.(move_to|shift)\s*\(")
HEX_PAT = re.compile(r"""['"]#[0-9a-fA-F]{3,8}['"]""")
DIV_SCALE_PAT = re.compile(r"\.scale\([^)]*/[^)]*\.(width|height)")
PLATE_CALL_PAT = re.compile(
    r'\b(?:bg|plate|CH11_PLATES\.plate|CH11_PLATES\.bleed|split)\(\s*'
    r'(?:A\s*\+\s*)?["\']([^"\']+\.(?:jpg|jpeg|png|webp))["\']'
)


def _read(fname: str) -> str:
    return (ROOT / fname).read_text(encoding="utf-8")


def test_wave9f_relational_layout_share_ge_85_overall_and_per_file():
    tot_rel = 0
    tot_abs = 0
    for fname in SHOTS_08_14:
        src = _read(fname)
        rel = len(RELATIONAL_PAT.findall(src))
        ab = len(ABSOLUTE_PAT.findall(src))
        tot_rel += rel
        tot_abs += ab
        pct = 100.0 * rel / (rel + ab) if (rel + ab) else 100.0
        assert pct >= 85.0, (
            f"{fname} relational layout share is {pct:.1f}% "
            f"(rel={rel}, abs={ab}), expected >= 85.0%"
        )
    overall = 100.0 * tot_rel / (tot_rel + tot_abs)
    assert overall >= 85.0, (
        f"Overall shots08..14 relational share is {overall:.1f}% "
        f"(rel={tot_rel}, abs={tot_abs}), expected >= 85.0%"
    )


@pytest.mark.parametrize("fname", SHOTS_08_14)
def test_wave9f_zero_raw_rounded_rectangle_and_pil_boilerplate(fname: str):
    src = _read(fname)
    assert not re.search(r"\bRoundedRectangle\b", src), (
        f"{fname} still uses raw RoundedRectangle instead of canonical components"
    )
    assert not re.search(r"\bImage\.(new|open)\b|\bImageDraw\b", src), (
        f"{fname} still contains raw PIL Image.new/ImageDraw boilerplate"
    )


@pytest.mark.parametrize("fname", SHOTS_08_14)
def test_wave9f_zero_raw_hex_literals_and_arabic_copy_hygiene(fname: str):
    src = _read(fname)
    hexes = HEX_PAT.findall(src)
    assert hexes == [], f"{fname} contains raw hex color literals: {hexes}"
    assert "غوغل" not in src, f"{fname} uses forbidden spelling غوغل (must be كوكل)"
    assert "رسم توضيحي" not in src, f"{fname} contains banned disclaimer copy"
    assert "FadeOut(" not in src, f"{fname} uses FadeOut( instead of safe exit transitions"
    assert "10.6" not in src, f"{fname} contains legacy 10.6 width cap"


@pytest.mark.parametrize("fname", SHOTS_08_14)
def test_wave9f_native_manim_022_idioms(fname: str):
    src = _read(fname)
    assert not DIV_SCALE_PAT.search(src), (
        f"{fname} uses division scaling instead of scale_to_fit_width/height"
    )
    tree = ast.parse(src, filename=fname)
    play_loops = []
    for node in ast.walk(tree):
        if isinstance(node, ast.For):
            for sub in ast.walk(node):
                if (
                    isinstance(sub, ast.Call)
                    and isinstance(sub.func, ast.Attribute)
                    and sub.func.attr == "play"
                ):
                    play_loops.append(node.lineno)
                    break
    assert play_loops == [], (
        f"{fname} has sequential for-play loop(s) at lines {play_loops}; "
        f"use LaggedStart/AnimationGroup/Succession"
    )


def test_wave9f_ruff_zero_unused_imports_and_deprecated_typing():
    proc = subprocess.run(
        [
            "ruff",
            "check",
            "--select",
            "F401,UP035",
            *[str(ROOT / f) for f in SHOTS_08_14],
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert proc.returncode == 0, f"ruff F401/UP035 errors:\n{proc.stdout}\n{proc.stderr}"


def test_wave9f_zero_duplicate_background_plates_across_shots08_14():
    seen: dict[str, str] = {}
    dups: list[tuple[str, str, str]] = []
    for fname in SHOTS_08_14:
        src = _read(fname)
        for match in PLATE_CALL_PAT.finditer(src):
            img = match.group(1)
            if img in seen:
                dups.append((img, seen[img], fname))
            else:
                seen[img] = fname
    assert len(seen) >= 70, f"Expected >= 70 unique background plates, found {len(seen)}"
    assert dups == [], f"Duplicate background plates across shots08..14: {dups}"


@pytest.mark.parametrize(
    ("module_name", "scene_name"),
    [
        ("shots08_structure", "S55SevenDirectorates"),
        ("shots08_structure", "S59WhereFrom"),
        ("shots08_structure", "S65NotCosmetic"),
        ("shots09_science", "S66NoExplanation"),
        ("shots09_science", "S72Protests"),
        ("shots10_obstacles", "S77AppBreaksDayOne"),
        ("shots10_obstacles", "S81CommissionCap"),
        ("shots11_data", "S90OneRoofOneApp"),
        ("shots11_data", "S92NoDate"),
        ("shots12_supporters", "S93bAhmedKazem"),
        ("shots12_supporters", "S94NoMinisterNoBudget"),
        ("shots13_gtmi", "S102GtmiRecall"),
        ("shots13_gtmi", "S109JordanOneEntity"),
        ("shots14_tests", "S111ThreeTests"),
        ("shots14_tests", "S124EndBridge"),
    ],
)
def test_wave9f_representative_refactored_scenes_construct(
    module_name: str, scene_name: str
):
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    mod = importlib.import_module(module_name if "." in module_name else f"chapters.{module_name}")
    cls = getattr(mod, scene_name)
    sc = cls()
    sc.animate_mode = False
    sc.play = lambda *a, **kw: None
    sc.wait = lambda *a, **kw: None
    sc.construct()
    assert len(sc.mobjects) >= 1


# ---------------------------------------------------------------------------
# Retention Requirements (RxFARkJV4cw insights 7a68378f, c273f098, c8f0ef26)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("fname", SHOTS_08_14)
def test_retention_7a68378f_zero_unbudgeted_camera_pushes_and_no_long_holds(fname: str):
    """shots08..14 must never add unbudgeted camera_focus_push waits or static holds > 4.0s."""
    src = _read(fname)
    assert "camera_focus_push(" not in src, (
        f"{fname} must not add unbudgeted post-cue camera_focus_push calls"
    )
    tree = ast.parse(src, filename=fname)
    for node in ast.walk(tree):
        if isinstance(node, ast.Call):
            if isinstance(node.func, ast.Attribute) and node.func.attr == "wait":
                if node.args and isinstance(node.args[0], ast.Constant):
                    val = node.args[0].value
                    if isinstance(val, (int, float)):
                        assert val <= 4.0, f"{fname}:{node.lineno} has wait({val}) > 4.0s"
            for kw in node.keywords:
                if kw.arg == "hold" and isinstance(kw.value, ast.Constant):
                    if isinstance(kw.value.value, (int, float)):
                        assert kw.value.value <= 4.0, (
                            f"{fname}:{node.lineno} has hold={kw.value.value} > 4.0s"
                        )


@pytest.mark.parametrize(
    ("anim_mod", "chap_cls", "shots_mod", "shot_cls"),
    [
        ("anim08_structure", "Chapter08", "shots08_structure", "S54NotFromZero"),
        ("anim09_science", "Chapter09", "shots09_science", "S76ResearchFuture"),
        ("anim10_obstacles", "Chapter10", "shots10_obstacles", "S77AppBreaksDayOne"),
        ("anim11_data", "Chapter11", "shots11_data", "S87SensitiveTransfer"),
        ("anim12_supporters", "Chapter12", "shots12_supporters", "S93ScatteredFields"),
        ("anim13_gtmi", "Chapter13", "shots13_gtmi", "S102GtmiRecall"),
        ("anim14_tests", "Chapter14", "shots14_tests", "S124EndBridge"),
    ],
)
def test_retention_7a68378f_flat_2d_hud_locked_in_frame(
    anim_mod: str, chap_cls: str, shots_mod: str, shot_cls: str
):
    """2D background plates and Arabic HUD text in shots08..14 must be registered
    as fixed-in-frame HUD so 3D camera moves never tilt or skew them."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    ch_mod = importlib.import_module(anim_mod if "." in anim_mod else f"chapters.{anim_mod}")
    sh_mod = importlib.import_module(shots_mod if "." in shots_mod else f"chapters.{shots_mod}")
    scene = getattr(ch_mod, chap_cls)()
    scene.init_cues(build_dir=ROOT)
    scene.play = lambda *a, **kw: None
    scene.wait = lambda *a, **kw: None

    cls = getattr(sh_mod, shot_cls)
    if hasattr(cls, "build"):
        scene.build = lambda _c=cls: _c.build(scene)
    cls.construct(scene)

    locked = getattr(scene, "_shot_fixed_hud", ())
    assert len(locked) >= 1, f"{shots_mod}.{shot_cls} did not lock 2D plate/HUD via _lock_2d_hud"
    fixed_ids = {id(m) for m in getattr(scene, "_fixed_hud_mobjects", [])}
    assert any(id(m) in fixed_ids for m in locked), (
        f"{shots_mod}.{shot_cls} locked mobjects were not registered in scene._fixed_hud_mobjects"
    )


def test_retention_c273f098_real_4k_photos_and_maximum_simplicity():
    """All plates referenced in shots08..14 must be real photographs on disk
    (no Wikimedia signs, no procedural plates, no pyramid stacks)."""
    from PIL import Image

    assets_root = ROOT / "assets" / "real"
    for fname in SHOTS_08_14:
        src = _read(fname)
        assert "wikimedia" not in src.lower(), f"{fname} references Wikimedia media"
        assert "pyramid" not in src.lower(), f"{fname} references pyramid multi-layer stack"
        for match in PLATE_CALL_PAT.finditer(src):
            img_rel = match.group(1)
            found = next(assets_root.rglob(pathlib.Path(img_rel).name), None)
            assert found is not None, f"{fname} references missing photo {img_rel!r}"
            with Image.open(found) as im:
                assert im.width >= 1200, (
                    f"{fname} photo {found.name} width {im.width}px < 1200px"
                )


@pytest.mark.parametrize(
    ("anim_mod", "chap_cls", "shots_mod", "cue_key"),
    [
        ("anim08_structure", "Chapter08", "shots08_structure", "rehook.ch08_turning_point"),
        ("anim09_science", "Chapter09", "shots09_science", "rehook.ch09_practical_wall"),
        ("anim10_obstacles", "Chapter10", "shots10_obstacles", "rehook.ch10_peak_payoff"),
    ],
)
def test_retention_c8f0ef26_midvideo_rehook_beat_handlers_use_word_timestamps(
    anim_mod: str, chap_cls: str, shots_mod: str, cue_key: str
):
    """Mid-video re-hook visual beat handlers (Ch08, Ch09/10 60-70% re-hook) must
    reveal Arabic text via WriteRTL with non-empty word_timestamps and lock HUD flat."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    from pipeline.arabic_text import WriteRTL

    ch_mod = importlib.import_module(anim_mod if "." in anim_mod else f"chapters.{anim_mod}")
    sh_mod = importlib.import_module(shots_mod if "." in shots_mod else f"chapters.{shots_mod}")
    scene = getattr(ch_mod, chap_cls)()
    scene.init_cues(build_dir=ROOT)

    captured_anims = []
    captured_rts = []

    def fake_play(*anims, run_time=1.0, **_kw):
        captured_anims.extend(anims)
        captured_rts.append(float(run_time))

    scene.play = fake_play
    scene.wait = lambda *a, **kw: None

    pill = sh_mod.play_rehook_beat(scene, cue_key=cue_key)
    assert pill is not None, f"{shots_mod}.play_rehook_beat returned None for {cue_key}"
    write_anims = [a for a in captured_anims if isinstance(a, WriteRTL)]
    assert len(write_anims) == 1, f"Expected 1 WriteRTL animation, got {captured_anims}"
    assert write_anims[0]._word_windows is not None and len(write_anims[0]._word_windows) >= 2, (
        f"{shots_mod}.play_rehook_beat did not pass word_timestamps to WriteRTL"
    )
    assert all(0.0 < rt <= 4.0 for rt in captured_rts), f"Invalid re-hook run_time: {captured_rts}"
    assert pill in getattr(scene, "_fixed_hud_mobjects", []), (
        f"{shots_mod}.play_rehook_beat did not lock re-hook HUD flat in frame"
    )


def test_retention_c8f0ef26_ch14_closing_bridge_uses_word_timestamps_and_hud_lock():
    """S124EndBridge closing bridge must pass word_timestamps to WriteRTL and lock 2D HUD."""
    if str(ROOT) not in sys.path:
        sys.path.insert(0, str(ROOT))
    config.dry_run = True
    config.write_to_movie = False
    config.save_last_frame = False
    config.verbosity = "ERROR"

    from chapters import anim14_tests, shots14_tests
    from pipeline.arabic_text import WriteRTL

    scene = anim14_tests.Chapter14()
    scene.init_cues(build_dir=ROOT)
    captured_anims = []

    def fake_play(*anims, **_kw):
        captured_anims.extend(anims)

    scene.play = fake_play
    scene.wait = lambda *a, **kw: None
    scene.build = lambda: shots14_tests.S124EndBridge.build(scene)

    shots14_tests.S124EndBridge.construct(scene)

    write_anims = [a for a in captured_anims if isinstance(a, WriteRTL)]
    assert len(write_anims) >= 1, "S124EndBridge did not use WriteRTL on primary promise"
    assert write_anims[0]._word_windows is not None and len(write_anims[0]._word_windows) >= 3, (
        "S124EndBridge did not pass word_timestamps to WriteRTL"
    )
    assert len(getattr(scene, "_shot_fixed_hud", ())) >= 2, (
        "S124EndBridge did not lock 2D plate + promise HUD flat in frame"
    )

