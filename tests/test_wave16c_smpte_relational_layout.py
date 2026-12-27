"""Wave 16C regression tests: SMPTE 10% safe margins, mobile Arabic floor, relational layout."""

from __future__ import annotations

import inspect
import re
import sys
from pathlib import Path

import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parents[1]
VIDEO_DIR = REPO_ROOT / "videos" / "iraq-digital-govt"
CHAPTERS_DIR = VIDEO_DIR / "chapters"
IMAGES_DIR = VIDEO_DIR / "images"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(VIDEO_DIR) not in sys.path:
    sys.path.insert(0, str(VIDEO_DIR))

CHAPTER_FILES = [
    CHAPTERS_DIR / "shots02_promises.py",
    CHAPTERS_DIR / "shots03_cloud.py",
    CHAPTERS_DIR / "shots04_money.py",
    CHAPTERS_DIR / "shots05_budget.py",
    CHAPTERS_DIR / "shots07_boycott.py",
]

CHAPTER_MODULES = [
    "chapters.shots02_promises",
    "chapters.shots03_cloud",
    "chapters.shots04_money",
    "chapters.shots05_budget",
    "chapters.shots07_boycott",
]

PREVIEW_PNGS = [
    "ch02_S14UnifyOrRepeat.png",
    "ch02_S17Cash94.png",
    "ch03_S19bGoogleCommerce.png",
    "ch04_S29TheMath.png",
    "ch05_S32OilShare.png",
    "ch07_S47Attendance261.png",
    "ch07_S53CArticle19Retain80.png",
]


def _iter_fg_mobjects(mob):
    if getattr(mob, "_is_ambient_glow", False):
        return
    if getattr(mob, "z_index", 0) >= 999:
        return
    sub = getattr(mob, "submobjects", [])
    if sub and any(getattr(c, "_is_ambient_glow", False) for c in sub):
        for c in sub:
            yield from _iter_fg_mobjects(c)
        return
    yield mob


def test_arabic_mobile_floor_and_fit_preservation():
    from components.arabic import ar
    from components.layout import fit
    from components.tokens import MIN_FONT_SIZE

    default_mob = ar("العراق الرقمي")
    assert getattr(default_mob, "_effective_font_size", 0) >= MIN_FONT_SIZE

    tiny_mob = ar("نص عربي تجريبي طويل نسبياً للاختبار", size=24)
    assert getattr(tiny_mob, "_effective_font_size", 0) >= MIN_FONT_SIZE

    # fit() must never shrink Arabic text below the 38pt mobile readability floor
    fitted = fit(tiny_mob, max_width=2.0)
    assert getattr(fitted, "_effective_font_size", 0) >= MIN_FONT_SIZE


def test_place_headline_and_clamp_container_smpte_bounds():
    from manim import Rectangle

    from components.arabic import ar
    from components.layout import SAFE_X, SAFE_Y
    from components.shot_helpers import (
        HEADLINE_MAX_WIDTH,
        SMPTE_SAFE_WIDTH,
        SMPTE_TOP_BUFF,
        clamp_container,
        place_headline,
    )

    assert SMPTE_TOP_BUFF >= 0.80

    head = ar("عنوان تجريبي داخل الهوامش الآمنة", size=68)
    place_headline(head)
    assert head.get_top()[1] <= SAFE_Y + 0.05
    assert head.get_right()[0] <= SAFE_X + 0.05
    assert head.get_left()[0] >= -SAFE_X - 0.05
    assert head.width <= HEADLINE_MAX_WIDTH + 0.05
    assert getattr(head, "_effective_font_size", 0) >= 38.0

    wide_box = Rectangle(width=13.4, height=7.2).shift([2.5, 2.0, 0])
    clamp_container(wide_box)
    assert wide_box.width <= SMPTE_SAFE_WIDTH + 0.05
    assert wide_box.get_left()[0] >= -SAFE_X - 0.05
    assert wide_box.get_right()[0] <= SAFE_X + 0.05
    assert wide_box.get_bottom()[1] >= -SAFE_Y - 0.05
    assert wide_box.get_top()[1] <= SAFE_Y + 0.05


def test_relational_layout_share_and_branding_rules():
    rel_re = re.compile(r"\.(?:next_to|arrange|arrange_in_grid|align_to|to_edge|to_corner)\(")
    abs_re = re.compile(r"\.move_to\(\s*\[")

    total_rel = 0
    total_abs = 0
    for path in CHAPTER_FILES:
        src = path.read_text(encoding="utf-8")
        assert "غوغل" not in src, f"Use كوكل instead of غوغل in {path.name}"
        rel_n = len(rel_re.findall(src))
        abs_n = len(abs_re.findall(src))
        total_rel += rel_n
        total_abs += abs_n
        share = rel_n / max(rel_n + abs_n, 1)
        assert share >= 0.85, (
            f"{path.name} relational layout share {share:.1%} < 85% "
            f"(rel={rel_n}, abs={abs_n})"
        )

    overall_share = total_rel / max(total_rel + total_abs, 1)
    assert overall_share >= 0.85


@pytest.mark.parametrize("module_name", CHAPTER_MODULES)
def test_chapter_scenes_respect_smpte_safe_margins(module_name):
    from manim import Scene, config

    from components.layout import SAFE_X, SAFE_Y

    config.media_dir = "/tmp/manim_test_wave16c"
    config.write_to_movie = False
    config.save_last_frame = False
    config.disable_caching = True
    config.verbosity = "ERROR"

    mod = __import__(module_name, fromlist=["*"])
    scene_classes = [
        cls
        for _, cls in inspect.getmembers(mod, inspect.isclass)
        if issubclass(cls, Scene) and cls.__module__ == mod.__name__
    ]
    assert scene_classes, f"No scenes found in {module_name}"

    tol = 0.05
    breaches = []
    for cls in scene_classes:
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
                l, r = fg.get_left()[0], fg.get_right()[0]
                b, t = fg.get_bottom()[1], fg.get_top()[1]
                if (
                    l < -SAFE_X - tol
                    or r > SAFE_X + tol
                    or b < -SAFE_Y - tol
                    or t > SAFE_Y + tol
                ):
                    breaches.append(
                        f"{cls.__name__}[{idx}] {type(fg).__name__} "
                        f"x=[{l:.2f},{r:.2f}] y=[{b:.2f},{t:.2f}]"
                    )
    assert not breaches, f"SMPTE safe-margin breaches in {module_name}:\n" + "\n".join(breaches)


@pytest.mark.parametrize("filename", PREVIEW_PNGS)
def test_hd_preview_pngs_exact_resolution_and_non_blank(filename):
    path = IMAGES_DIR / filename
    assert path.exists(), f"Missing preview PNG: {path}"
    with Image.open(path) as img:
        assert img.size == (1280, 720), f"{filename} has size {img.size}, expected (1280, 720)"
        extrema = img.convert("RGB").getextrema()
        assert any(hi > lo for lo, hi in extrema), f"{filename} appears blank"
