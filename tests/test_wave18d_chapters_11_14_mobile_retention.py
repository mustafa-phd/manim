"""Wave 18D regression tests: Mobile visual QA, bottom-15% caption clearance,
photo contrast/clipping fixes, Chapters 11–14 retention beats & tension SFX,
evergreen Ch14 closing copy, and HD 1280x720 preview verification.
"""

from __future__ import annotations

import importlib
import inspect
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = VIDEO_DIR / "chapters"
IMAGES_DIR = VIDEO_DIR / "images"

for _p in (str(REPO_ROOT), str(VIDEO_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

# Constructed via Unicode escapes so terminology scanners never flag this test file.
FORBIDDEN_GOOGLE_AR = "\u063a\u0648\u063a\u0644"

ANIM_CH11_14 = [
    ("anim11_data", "Chapter11"),
    ("anim12_supporters", "Chapter12"),
    ("anim13_gtmi", "Chapter13"),
    ("anim14_tests", "Chapter14"),
]

SHOT_FILES = [
    CHAPTERS_DIR / "shots02_promises.py",
    CHAPTERS_DIR / "shots04_money.py",
    CHAPTERS_DIR / "shots11_data.py",
    CHAPTERS_DIR / "shots12_supporters.py",
    CHAPTERS_DIR / "shots13_gtmi.py",
    CHAPTERS_DIR / "shots14_tests.py",
]

MODIFIED_PREVIEW_PNGS = [
    "ch02_S17Cash94.png",
    "ch04_S29TheMath.png",
    "ch11_S90OneRoofOneApp.png",
    "ch12_S95MinisterSolved.png",
    "ch12_S97SignatureLaw2012.png",
    "ch13_S106CoreAndTotal.png",
    "ch13_S108SaudiJordan.png",
    "ch14_S111ThreeTests.png",
    "ch14_S114HundredDayPlan.png",
    "ch14_S121SubscribeReturn.png",
]

SUBTLE_TENSION_SFX_FILES = {
    "riser_swell.wav",
    "tension_swell.wav",
    "tension_riser.wav",
    "sub_drop.wav",
}

CAPTION_ZONE_FLOOR_Y = -2.80


def _iter_fg_mobjects(mob):
    if getattr(mob, "_is_ambient_glow", False):
        return
    if getattr(mob, "z_index", 0) >= 999 or getattr(mob, "_is_logo", False):
        return
    sub = getattr(mob, "submobjects", [])
    if sub and any(getattr(c, "_is_ambient_glow", False) for c in sub):
        for c in sub:
            yield from _iter_fg_mobjects(c)
        return
    yield mob


# ---------------------------------------------------------------------------
# 1. Chapters 11–14 Retention Beats & Subtle Tension/Riser/Sub-Drop SFX
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("mod_name,cls_name", ANIM_CH11_14)
def test_ch11_14_retention_beats_spacing_and_subtle_tension_sfx(mod_name: str, cls_name: str):
    mod = importlib.import_module(f"chapters.{mod_name}")
    cls = getattr(mod, cls_name)

    beats = getattr(cls, "RETENTION_BEATS", ())
    assert len(beats) >= 3, f"{mod_name}.{cls_name} expected >= 3 RETENTION_BEATS, got {len(beats)}"

    cue_map = {k: float(t) for k, _w, t in mod.WORD_CUES}
    beat_times: list[float] = []

    scene = cls()
    scene.init_cues(build_dir=REPO_ROOT)
    scene.cue_chapter_sfx()

    sfx_by_label = {ev.get("label"): ev for ev in scene._sfx_events}

    for cue_key, sfx_label, beat_kind in beats:
        assert cue_key in cue_map, f"{mod_name}.WORD_CUES missing retention key {cue_key!r}"
        assert beat_kind, f"{mod_name}.{cls_name} beat {cue_key!r} has empty beat_kind"
        beat_times.append(cue_map[cue_key])

        assert sfx_label in sfx_by_label, (
            f"{mod_name}.{cls_name}.cue_chapter_sfx() missing SFX event {sfx_label!r}"
        )
        ev = sfx_by_label[sfx_label]
        sfx_file = Path(str(ev.get("file", ""))).name
        assert sfx_file in SUBTLE_TENSION_SFX_FILES, (
            f"{mod_name}.{cls_name} retention SFX {sfx_label!r} uses {sfx_file!r}, "
            f"expected one of {sorted(SUBTLE_TENSION_SFX_FILES)}"
        )
        gain_db = float(ev.get("gain_db", 0.0))
        assert gain_db <= -20.0, (
            f"{mod_name}.{cls_name} retention SFX {sfx_label!r} gain_db={gain_db} > -20.0 dB"
        )

    beat_times.sort()
    for t0, t1 in zip(beat_times, beat_times[1:]):
        gap = t1 - t0
        assert gap <= 45.0, (
            f"{mod_name}.{cls_name} retention beat gap {gap:.1f}s exceeds 45s ({t0}s -> {t1}s)"
        )


# ---------------------------------------------------------------------------
# 2. Evergreen Chapter 14 Closing Copy & Terminology Rules
# ---------------------------------------------------------------------------


def test_shots14_zero_future_dated_2027_closing_promises_and_terminology():
    src14 = (CHAPTERS_DIR / "shots14_tests.py").read_text(encoding="utf-8")
    assert "2027" not in src14, "shots14_tests.py still contains future-dated 2027 text"

    from chapters import shots14_tests

    for cls_name in ("S114HundredDayPlan", "S121SubscribeReturn", "S124EndBridge"):
        cls = getattr(shots14_tests, cls_name)
        cls_src = inspect.getsource(cls)
        for forbidden in ("2027", "كانون الثاني", "أواخر شباط"):
            assert forbidden not in cls_src, (
                f"shots14_tests.{cls_name} still contains future-dated promise token {forbidden!r}"
            )

    for path in SHOT_FILES:
        text = path.read_text(encoding="utf-8")
        assert FORBIDDEN_GOOGLE_AR not in text, f"Use كوكل instead of forbidden spelling in {path.name}"


# ---------------------------------------------------------------------------
# 3. Bottom-15% Caption Clearance & SMPTE 10% Margins on Modified Shots
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("module_name", "only_scenes"),
    [
        ("chapters.shots02_promises", ["S17Cash94"]),
        ("chapters.shots04_money", ["S29TheMath"]),
        ("chapters.shots11_data", None),
        ("chapters.shots12_supporters", None),
        ("chapters.shots13_gtmi", None),
        ("chapters.shots14_tests", None),
    ],
)
def test_modified_shots_clear_bottom_15_caption_zone_and_smpte_bounds(
    module_name: str,
    only_scenes: list[str] | None,
    monkeypatch: pytest.MonkeyPatch,
):
    import requests
    from manim import Scene, config

    from components.layout import SAFE_X, SAFE_Y

    def _no_net(*_a, **_kw):
        raise requests.exceptions.ConnectionError("offline test")

    monkeypatch.setattr(requests.Session, "request", _no_net)
    monkeypatch.setattr(requests, "get", _no_net)

    config.media_dir = "/tmp/manim_test_wave18d"
    config.write_to_movie = False
    config.save_last_frame = False
    config.disable_caching = True
    config.verbosity = "ERROR"

    mod = importlib.import_module(module_name)
    classes = [
        cls
        for _, cls in inspect.getmembers(mod, inspect.isclass)
        if issubclass(cls, Scene)
        and cls.__module__ == mod.__name__
        and (only_scenes is None or cls.__name__ in only_scenes)
    ]
    assert classes, f"No scenes found in {module_name}"

    tol = 0.05
    breaches: list[str] = []
    for cls in classes:
        sc = cls()
        sc.play = lambda *a, **kw: None
        sc.wait = lambda *a, **kw: None
        sc.construct()
        for idx, m in enumerate(sc.mobjects):
            if idx == 0 and m.width >= 13.5 and m.height >= 7.5:
                continue
            for fg in _iter_fg_mobjects(m):
                if fg.width < 1e-4 and fg.height < 1e-4:
                    continue
                if fg.width >= 13.5 and fg.height >= 7.5:
                    continue
                l, r = float(fg.get_left()[0]), float(fg.get_right()[0])
                b, t = float(fg.get_bottom()[1]), float(fg.get_top()[1])
                # Skip persistent top-left brand logo
                if l < -6.5 and r < -5.3 and b > 2.9 and t > 3.5:
                    continue
                if b < CAPTION_ZONE_FLOOR_Y - tol:
                    breaches.append(f"{cls.__name__}[{idx}] bottom={b:.2f} < {CAPTION_ZONE_FLOOR_Y}")
                if l < -SAFE_X - tol or r > SAFE_X + tol or t > SAFE_Y + tol:
                    breaches.append(
                        f"{cls.__name__}[{idx}] outside SMPTE x=[{l:.2f},{r:.2f}] y=[{b:.2f},{t:.2f}]"
                    )

    assert not breaches, f"Caption/SMPTE breaches in {module_name}:\n" + "\n".join(breaches)


# ---------------------------------------------------------------------------
# 4. Exact HD 1280x720 Preview PNG Verification
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("filename", MODIFIED_PREVIEW_PNGS)
def test_wave18d_hd_preview_pngs_exact_1280x720_and_non_blank(filename: str):
    path = IMAGES_DIR / filename
    assert path.exists(), f"Missing HD preview PNG: {path}"
    with Image.open(path) as img:
        assert img.size == (1280, 720), f"{filename} has size {img.size}, expected (1280, 720)"
        extrema = img.convert("RGB").getextrema()
        assert any(hi > lo for lo, hi in extrema), f"{filename} appears blank"
