"""Wave 9E regression suite for Chapters 1–7 (`shots01_opening.py`..`shots07_boycott.py`).

Locks in:
- >= 85% relational layout share across shots01..07
- Zero raw `RoundedRectangle` panel bloat, zero raw PIL boilerplate, zero raw hex literals
- Zero division-scaling anti-patterns (`mob.scale(target / mob.width)`)
- Zero `غوغل` (always `كوكل`) and zero banned disclaimers
- Zero `ruff F401,UP035` errors across shots01..07
- Valid 1920x1080 photographic `preview_shots/` renders for S01Hook..S05Gtmi
"""
import ast
import re
import subprocess
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent

CH01_07_FILES = [
    "chapters/shots01_opening.py",
    "chapters/shots02_promises.py",
    "chapters/shots03_cloud.py",
    "chapters/shots04_money.py",
    "chapters/shots05_budget.py",
    "chapters/shots06_origin.py",
    "chapters/shots07_boycott.py",
]

RELATIONAL_METHODS = {
    "next_to",
    "arrange",
    "arrange_in_grid",
    "to_edge",
    "to_corner",
    "align_to",
    "rtl_row",
}

PREVIEW_PNGS = [
    "01_S01Hook.png",
    "02_S02NoLaw.png",
    "03_S03Pocket.png",
    "04_S04Dollar.png",
    "05_S05Gtmi.png",
]


def _read(name: str) -> str:
    return (REPO_ROOT / name).read_text(encoding="utf-8")


def _placement_counts(src: str) -> tuple[int, int]:
    tree = ast.parse(src)
    rel = abs_p = 0
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        fn = node.func
        name = fn.attr if isinstance(fn, ast.Attribute) else (fn.id if isinstance(fn, ast.Name) else "")
        if name in RELATIONAL_METHODS:
            rel += 1
        elif name == "move_to" and node.args:
            if isinstance(node.args[0], (ast.List, ast.Tuple)):
                abs_p += 1
            else:
                rel += 1
        elif name == "shift" and node.args and isinstance(node.args[0], (ast.List, ast.Tuple)):
            abs_p += 1
    return rel, abs_p


def test_relational_layout_share_exceeds_85_percent():
    tot_rel = tot_abs = 0
    for fname in CH01_07_FILES:
        rel, abs_p = _placement_counts(_read(fname))
        share = rel / max(rel + abs_p, 1)
        assert share >= 0.85, f"{fname} relational share {share:.1%} < 85% ({rel}/{rel + abs_p})"
        tot_rel += rel
        tot_abs += abs_p
    overall = tot_rel / max(tot_rel + tot_abs, 1)
    assert overall >= 0.85, f"Overall relational share {overall:.1%} < 85%"


@pytest.mark.parametrize("fname", CH01_07_FILES)
def test_zero_raw_rounded_rectangle_and_pil_boilerplate(fname: str):
    src = _read(fname)
    tree = ast.parse(src)
    rr_calls = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Name)
        and n.func.id == "RoundedRectangle"
    ]
    assert rr_calls == [], f"Raw RoundedRectangle calls in {fname} at lines {rr_calls}"
    pil_hits = re.findall(r"\b(?:Image\.new|ImageDraw|ImageFilter|ImageEnhance)\b", src)
    assert pil_hits == [], f"Raw PIL boilerplate in {fname}: {pil_hits}"


@pytest.mark.parametrize("fname", CH01_07_FILES)
def test_zero_raw_hex_literals_and_division_scaling(fname: str):
    src = _read(fname)
    hex_hits = re.findall(r"#[0-9A-Fa-f]{6}\b", src)
    assert hex_hits == [], f"Raw hex color literals in {fname}: {hex_hits}"

    tree = ast.parse(src)
    div_scales = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.Call)
        and isinstance(n.func, ast.Attribute)
        and n.func.attr == "scale"
        and n.args
        and isinstance(n.args[0], ast.BinOp)
        and isinstance(n.args[0].op, ast.Div)
    ]
    assert div_scales == [], f"Division-scaling calls in {fname} at lines {div_scales}"


@pytest.mark.parametrize("fname", CH01_07_FILES)
def test_editorial_arabic_rules_and_no_banned_disclaimers(fname: str):
    src = _read(fname)
    assert "غوغل" not in src, f"Use 'كوكل' instead of 'غوغل' in {fname}"
    assert "رسم توضيحي - بس مو بمقاس" not in src, f"Banned disclaimer found in {fname}"


def test_ruff_zero_unused_imports_and_modern_typing():
    cmd = ["ruff", "check", "--select", "F401,UP035", *CH01_07_FILES]
    proc = subprocess.run(cmd, cwd=REPO_ROOT, capture_output=True, text=True, check=False)
    assert proc.returncode == 0, f"ruff failed:\n{proc.stdout}\n{proc.stderr}"


@pytest.mark.parametrize("png_name", PREVIEW_PNGS)
def test_preview_shots_are_valid_1080p_photographic_renders(png_name: str):
    path = REPO_ROOT / "preview_shots" / png_name
    assert path.exists(), f"Missing preview shot: {path}"
    assert path.stat().st_size >= 150_000, f"Preview {png_name} suspiciously small ({path.stat().st_size} bytes)"
    with Image.open(path) as im:
        assert im.size == (1920, 1080), f"{png_name} expected 1920x1080, got {im.size}"
        arr = np.asarray(im.convert("RGB"), dtype=np.float32)
        assert float(arr.std()) > 20.0, f"{png_name} looks flat/blank (std={arr.std():.2f})"
