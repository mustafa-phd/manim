"""Wave 9C comprehensive parity & scaffolder verification suite.

Verifies root-level fixes for:
  - Episode template/ parity with root production pipeline (f31f6f93)
  - Design token unification across template/brand/theme.py & template/theme_vertical.py (f7e28613)
  - Zero deprecated typing ABCs, explicit subprocess timeouts, and terminology hygiene (cf8a4b19)
"""
from __future__ import annotations

import ast
import importlib.util
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_ROOT = REPO_ROOT / "template"
ROOT_BRAND_DIR = REPO_ROOT / "assets" / "brand"

_DEPRECATED_TYPING_ABCS = frozenset({
    "AbstractSet",
    "AsyncGenerator",
    "AsyncIterable",
    "AsyncIterator",
    "Awaitable",
    "ByteString",
    "Callable",
    "ChainMap",
    "Collection",
    "Container",
    "Coroutine",
    "Counter",
    "DefaultDict",
    "Deque",
    "Dict",
    "FrozenSet",
    "Generator",
    "Hashable",
    "ItemsView",
    "Iterable",
    "Iterator",
    "KeysView",
    "List",
    "Mapping",
    "MappingView",
    "MutableMapping",
    "MutableSequence",
    "MutableSet",
    "OrderedDict",
    "Reversible",
    "Sequence",
    "Set",
    "Sized",
    "Tuple",
    "Type",
    "ValuesView",
})
_RAW_HEX_RE = re.compile(r'["\']#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6})["\']')


def _load_isolated(mod_name: str, path: Path):
    """Load a module under an isolated name so sys.modules['theme'] is never polluted."""
    spec = importlib.util.spec_from_file_location(mod_name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# ============================================================================
# 1. End-to-End Episode Scaffolding (template/scripts/new_project.py)
# ============================================================================
def test_end_to_end_new_project_scaffolding_logos_workflows_and_smoke(tmp_path):
    new_project = _load_isolated("_wave9c_new_project", TEMPLATE_ROOT / "scripts" / "new_project.py")

    dest = tmp_path / "ep02_cloud_iraq"
    rc = new_project.main([
        str(dest),
        "--name",
        "ep02_cloud_iraq",
        "--title",
        "الحوسبة السحابية مع كوكل في العراق",
    ])
    assert rc == 0

    # Channel logos copied from repo root assets/brand/
    assert (dest / "brand" / "logo_nobg.png").is_file()
    expected_svgs = sorted(p.name for p in ROOT_BRAND_DIR.glob("*.svg"))
    assert expected_svgs, "Repo assets/brand/ must contain approved SVG assets"
    for svg_name in expected_svgs:
        assert (dest / "brand" / svg_name).is_file(), f"Missing scaffolded brand/{svg_name}"

    # Core production scripts & modules wired
    for rel in (
        "Makefile",
        "README.md",
        "arabic_text.py",
        "theme_vertical.py",
        "brand/__init__.py",
        "brand/theme.py",
        "brand/components.py",
        "brand/three_d.py",
        "scripts/preflight.py",
        "scripts/captions.py",
        "scripts/short_captions.py",
        "scripts/thumbnails.py",
        "scripts/finalize.py",
        "scripts/qc.py",
        "scripts/layout_lint.py",
        "scripts/package_delivery.py",
        "scripts/synced_scene.py",
        "src/video.py",
        "src/short.py",
        "data/script_ar.txt",
        "references/sources.txt",
    ):
        assert (dest / rel).is_file(), f"Scaffolded episode missing {rel}"

    # Customizations applied cleanly
    mk_text = (dest / "Makefile").read_text(encoding="utf-8")
    assert "NAME ?= ep02_cloud_iraq" in mk_text
    assert "validate-captions:" in mk_text
    assert "thumbnails:" in mk_text
    assert "short-final:" in mk_text
    assert "package:" in mk_text
    assert "finalize:" in mk_text

    script_text = (dest / "data" / "script_ar.txt").read_text(encoding="utf-8")
    assert "كوكل" in script_text
    assert "غوغل" not in script_text

    # Banned terminology rejected at scaffold time
    with pytest.raises(ValueError, match="كوكل"):
        new_project.scaffold_project(tmp_path / "bad_term", title="مشاريع غوغل السحابية")

    # Smoke check: scaffolded brand/theme.py runs cleanly and passes WCAG 2.2 AA
    theme_proc = subprocess.run(
        [sys.executable, str(dest / "brand" / "theme.py")],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert theme_proc.returncode == 0, theme_proc.stderr

    # Smoke check: scaffolded thumbnails.py --validate-only passes WCAG + no-logo checks
    thumb_proc = subprocess.run(
        [
            sys.executable,
            str(dest / "scripts" / "thumbnails.py"),
            "--headline",
            "الحوسبة السحابية في العراق",
            "--subline",
            "فرصة رقمية حقيقية",
            "--validate-only",
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert thumb_proc.returncode == 0, thumb_proc.stderr
    thumb_meta = json.loads(thumb_proc.stdout)
    assert thumb_meta["width"] == 3840
    assert thumb_meta["height"] == 2160
    assert thumb_meta["font"] == "Noto Kufi Arabic"
    assert thumb_meta["logo_allowed"] is False
    assert thumb_meta["headline_contrast"] >= 4.5
    assert thumb_meta["accent_contrast"] >= 4.5

    # Smoke check: scaffolded captions.py generates & validates RTL Arabic SRT/VTT
    words_file = dest / "data" / "words.json"
    words_file.write_text(
        json.dumps(
            [
                {"word": "الحوسبة", "start": 0.2, "end": 0.7},
                {"word": "السحابية", "start": 0.75, "end": 1.3},
                {"word": "في", "start": 1.35, "end": 1.6},
                {"word": "العراق.", "start": 1.65, "end": 2.3},
            ],
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    cap_srt = dest / "deliver" / "smoke.ar.srt"
    cap_vtt = dest / "deliver" / "smoke.ar.vtt"
    cap_proc = subprocess.run(
        [
            sys.executable,
            str(dest / "scripts" / "captions.py"),
            "--words",
            str(words_file),
            "--srt",
            str(cap_srt),
            "--vtt",
            str(cap_vtt),
        ],
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert cap_proc.returncode == 0, cap_proc.stdout + cap_proc.stderr
    assert cap_srt.is_file() and cap_vtt.is_file()


# ============================================================================
# 2. 1:1 Design Token Parity Between Root theme.py and Template Themes
# ============================================================================
def test_design_token_parity_between_root_and_template_themes():
    root_theme = _load_isolated("_wave9c_root_theme", REPO_ROOT / "pipeline" / "theme.py")
    tpl_theme = _load_isolated("_wave9c_tpl_theme", TEMPLATE_ROOT / "brand" / "theme.py")
    tpl_vert = _load_isolated("_wave9c_tpl_vert", TEMPLATE_ROOT / "theme_vertical.py")

    # Typography constants
    assert tpl_theme.FONT == root_theme.FONT == "Noto Kufi Arabic"
    assert tpl_theme.AR_FONT == root_theme.AR_FONT == "Noto Kufi Arabic"
    assert tpl_vert.FONT == tpl_vert.AR_FONT == "Noto Kufi Arabic"
    assert tpl_theme.MIN_FONT_SIZE == root_theme.MIN_FONT_SIZE == 38
    assert tpl_vert.MIN_FONT_SIZE >= 42

    # 1:1 palette parity: every color token in root theme.C exists with identical value in template C & C_VERTICAL
    for key, root_val in vars(root_theme.C).items():
        assert hasattr(tpl_theme.C, key), f"template/brand/theme.py C missing token {key}"
        assert getattr(tpl_theme.C, key) == root_val, (
            f"template/brand/theme.py C.{key} ({getattr(tpl_theme.C, key)!r}) != root ({root_val!r})"
        )
        assert hasattr(tpl_vert.C_VERTICAL, key), f"template/theme_vertical.py C_VERTICAL missing token {key}"
        assert getattr(tpl_vert.C_VERTICAL, key) == root_val, (
            f"template/theme_vertical.py C_VERTICAL.{key} != root ({root_val!r})"
        )

    # RED_ACCENT and all accent/danger colors pass WCAG 2.2 AA (>= 4.5:1 text) on dark surfaces
    assert hasattr(tpl_theme.C, "RED_ACCENT")
    assert hasattr(tpl_vert.C_VERTICAL, "RED_ACCENT")
    for bg_name in ("BG", "SURFACE", "INDIGO"):
        bg_hex = getattr(tpl_theme.C, bg_name)
        for fg_name in ("RED_ACCENT", "DANGER_LIGHT", "ACCENT", "WARN", "GOOD", "BAD", "GOLD", "TEAL", "CORAL"):
            ratio = tpl_theme.contrast_ratio(getattr(tpl_theme.C, fg_name), bg_hex)
            assert ratio >= 4.5, f"{fg_name} on {bg_name} = {ratio:.2f}:1 (< 4.5:1)"

    # Exhaustive WCAG validation passes
    results = tpl_theme.validate_all_wcag_pairs()
    assert len(results) >= 35
    tpl_theme.validate_palette()
    tpl_vert.validate_vertical_theme()

    # Landscape type scale, spacing, motion durations, and SMPTE title-safe bounds 1:1 parity
    assert vars(tpl_theme.SIZE) == vars(root_theme.SIZE)
    assert vars(tpl_theme.SP) == vars(root_theme.SP)
    assert vars(tpl_theme.DUR) == vars(root_theme.DUR)
    assert tpl_theme.TITLE_SAFE == pytest.approx(root_theme.TITLE_SAFE)
    assert tpl_theme.SMPTE_SAFE_RATIO == pytest.approx(root_theme.SMPTE_SAFE_RATIO)
    assert tpl_theme.safe_bounds("title", 14.2222, 8.0) == pytest.approx(
        root_theme.safe_bounds("title", 14.2222, 8.0)
    )
    assert tpl_theme.safe_bounds("smpte", 14.2222, 8.0) == pytest.approx(
        root_theme.safe_bounds("smpte", 14.2222, 8.0)
    )
    assert tpl_theme.safe_bounds("title", 4.5, 8.0) == pytest.approx(
        root_theme.safe_bounds("title", 4.5, 8.0)
    )


def test_zero_raw_hex_literals_in_template_brand_scripts_and_vertical():
    checked_files: list[Path] = []
    for path in sorted((TEMPLATE_ROOT / "brand").glob("*.py")):
        if path.name == "theme.py":
            continue
        checked_files.append(path)
    for path in sorted((TEMPLATE_ROOT / "scripts").glob("*.py")):
        checked_files.append(path)
    checked_files.append(TEMPLATE_ROOT / "theme_vertical.py")

    offenders: list[str] = []
    for path in checked_files:
        for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
            if _RAW_HEX_RE.search(line):
                offenders.append(f"{path.relative_to(REPO_ROOT)}:{lineno}: {line.strip()}")
    assert not offenders, "Raw hex literals found outside template/brand/theme.py:\n" + "\n".join(offenders)


# ============================================================================
# 3. Root Makefile & README.md Exposure and Hygiene
# ============================================================================
def test_root_makefile_and_readme_expose_scaffolder_and_have_zero_jargon():
    root_makefile = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "new-episode:" in root_makefile
    assert "template/scripts/new_project.py" in root_makefile

    help_proc = subprocess.run(
        ["make", "-s", "help"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        check=False,
        timeout=15,
    )
    assert help_proc.returncode == 0
    assert "new-episode" in help_proc.stdout

    root_readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    assert "make new-episode" in root_readme
    assert "template/scripts/new_project.py" in root_readme
    for forbidden in ("7th Loop", "shuhra", "IMAGE-SOURCES.md"):
        assert forbidden.lower() not in root_readme.lower(), (
            f"Forbidden internal/legacy reference {forbidden!r} found in root README.md"
        )


# ============================================================================
# 4. Zero Deprecated typing ABCs, Explicit Subprocess Timeouts, Zero غوغل
# ============================================================================
def test_zero_deprecated_typing_abcs_and_explicit_timeouts_across_template():
    typing_violations: list[str] = []
    timeout_violations: list[str] = []

    for path in sorted(TEMPLATE_ROOT.rglob("*.py")):
        if "__pycache__" in path.parts:
            continue
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module == "typing":
                bad = [a.name for a in node.names if a.name in _DEPRECATED_TYPING_ABCS]
                if bad:
                    typing_violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: {bad}")
            elif (
                isinstance(node, ast.Attribute)
                and isinstance(node.value, ast.Name)
                and node.value.id == "typing"
                and node.attr in _DEPRECATED_TYPING_ABCS
            ):
                typing_violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}: typing.{node.attr}")
            elif isinstance(node, ast.Call):
                fn = node.func
                if (
                    isinstance(fn, ast.Attribute)
                    and isinstance(fn.value, ast.Name)
                    and fn.value.id == "subprocess"
                    and fn.attr == "run"
                ):
                    kw_names = {k.arg for k in node.keywords}
                    if "timeout" not in kw_names:
                        timeout_violations.append(f"{path.relative_to(REPO_ROOT)}:{node.lineno}")

    assert not typing_violations, "Deprecated typing ABC imports found:\n" + "\n".join(typing_violations)
    assert not timeout_violations, "subprocess.run calls missing timeout=:\n" + "\n".join(timeout_violations)


def test_zero_banned_google_spelling_across_template():
    offenders: list[str] = []
    for path in sorted(TEMPLATE_ROOT.rglob("*")):
        if not path.is_file() or "__pycache__" in path.parts:
            continue
        if path.suffix in {".png", ".jpg", ".jpeg", ".mp4", ".wav", ".pyc"}:
            continue
        # Allow explicit validation guards in new_project.py / preflight.py / thumbnails.py
        if path.name in {"new_project.py", "preflight.py", "thumbnails.py"}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        if "غوغل" in text:
            offenders.append(str(path.relative_to(REPO_ROOT)))
    assert not offenders, f"Banned spelling 'غوغل' found in template/: {offenders}"


def test_template_arabic_text_reveal_rtl_word_timestamps_parity():
    tpl_ar = _load_isolated("_wave9c_tpl_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
    windows = tpl_ar._normalize_word_timestamps(
        [{"start": 0.0, "end": 0.5}, {"start": 0.5, "end": 1.0}],
        total_duration=1.0,
    )
    assert windows == [(0.0, 0.5), (0.5, 1.0)]
