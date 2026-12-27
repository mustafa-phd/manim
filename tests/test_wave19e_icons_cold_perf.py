"""Wave 19E tests: cold SVG icon lookup < 50ms, direct-path probing before directory scans,
lazy regex compilation on import, headless import safety, and pack/security parity.
"""
from __future__ import annotations

import json
import statistics
import subprocess
import sys
from pathlib import Path

import pytest

from components import icons

REPO_ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# 1. Cold Subprocess Lookup Latency (< 50 ms budget across all packs)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("name", "pack", "expected_part"),
    [
        ("bank", None, "bootstrap"),
        ("landmark", None, "fa_pro"),
        ("verified", None, "material"),
        ("account_balance", None, "material"),
        ("google", "fa_pro", "brands"),
    ],
)
def test_cold_subprocess_resolve_icon_path_under_50ms(name: str, pack: str | None, expected_part: str):
    """Fresh Python subprocess import + resolve_icon_path stays well under 50 ms median across packs."""
    script = (
        "import json, sys, time; "
        "t0 = time.perf_counter(); "
        "from components.icons import resolve_icon_path; "
        f"p = resolve_icon_path({name!r}, pack={pack!r}); "
        "dt_ms = (time.perf_counter() - t0) * 1000.0; "
        "print(json.dumps({"
        "'dt_ms': dt_ms, "
        "'path': str(p), "
        "'exists': p.is_file(), "
        "'has_manim': 'manim' in sys.modules, "
        "'has_et': 'xml.etree.ElementTree' in sys.modules, "
        "'has_tempfile': 'tempfile' in sys.modules"
        "}))"
    )
    timings_ms: list[float] = []
    for _ in range(5):
        proc = subprocess.run(
            [sys.executable, "-c", script],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=30,
            check=True,
        )
        payload = json.loads(proc.stdout.strip())
        assert payload["exists"] is True
        assert expected_part in payload["path"], (
            f"Expected {expected_part!r} in resolved path {payload['path']!r}"
        )
        assert payload["has_manim"] is False
        assert payload["has_et"] is False
        assert payload["has_tempfile"] is False
        timings_ms.append(float(payload["dt_ms"]))

    median_ms = statistics.median(timings_ms)
    assert median_ms < 50.0, (
        f"Cold resolve_icon_path({name!r}, pack={pack!r}) median {median_ms:.2f}ms "
        f"exceeded 50ms budget: {timings_ms}"
    )


# ---------------------------------------------------------------------------
# 2. Direct-Path Probe Before Any Directory Scan (pack=None cross-pack)
# ---------------------------------------------------------------------------


def test_direct_probe_skips_bootstrap_and_fa_pro_scans_on_cross_pack_lookup(tmp_path, monkeypatch):
    """pack=None lookups for fa_pro and material icons must NEVER trigger _build_pack_index."""
    icons._build_pack_index.cache_clear()
    index_calls: list[str] = []
    orig_build = icons._build_pack_index

    def _spy_build(root_str: str, pack: str):
        index_calls.append(pack)
        return orig_build(root_str, pack)

    monkeypatch.setattr(icons, "_build_pack_index", _spy_build)

    # None of these should invoke _build_pack_index (even for material-only icons with pack=None)
    cases = (
        ("bank", None, "bootstrap"),
        ("landmark", None, "fa_pro"),
        ("verified", None, "material"),
        ("account_balance", None, "material"),
        ("google", "fa_pro", "brands"),
        ("home", "material", "outlined"),
    )
    for name, pack, expected_part in cases:
        resolved = icons.resolve_icon_path(name, pack=pack)
        assert resolved.is_file()
        assert expected_part in resolved.parts
        assert resolved.resolve().is_relative_to(icons.ICONS_ROOT.resolve())

    assert index_calls == [], (
        f"Cross-pack direct probe unexpectedly triggered directory scans: {index_calls}"
    )

    # Fallback to _build_pack_index must still work for non-default custom subdirectories
    fake_root = tmp_path / "icons"
    custom_svg = fake_root / "material" / "custom_variant" / "unique_custom_icon.svg"
    custom_svg.parent.mkdir(parents=True)
    custom_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0h10v10H0z"/></svg>',
        encoding="utf-8",
    )
    found = icons.resolve_icon_path("unique_custom_icon", icons_root=fake_root)
    assert found == custom_svg.resolve()
    assert "material" in index_calls

    # Escaping symlink in a direct-probe location must still raise ValueError
    outside = tmp_path / "secret.svg"
    outside.write_text('<svg xmlns="http://www.w3.org/2000/svg"/>', encoding="utf-8")
    (fake_root / "fa_pro" / "duotone").mkdir(parents=True)
    (fake_root / "fa_pro" / "duotone" / "escape_link.svg").symlink_to(outside)
    with pytest.raises(ValueError, match="escapes"):
        icons.resolve_icon_path("escape_link", icons_root=fake_root)


# ---------------------------------------------------------------------------
# 3. Zero Eager Regex Compilation on Import & Lazy Compilation on First Use
# ---------------------------------------------------------------------------


def test_zero_eager_regex_compilation_on_import_and_resolve():
    """Importing components.icons and calling resolve_icon_path compiles zero regexes in icons.py."""
    script = "\n".join(
        [
            "import json, re, traceback",
            "orig_compile = re.compile",
            "icons_compiles = []",
            "def spy_compile(pattern, *args, **kwargs):",
            "    caller = traceback.extract_stack()[-2]",
            "    if caller.filename.replace('\\\\', '/').endswith('components/icons.py'):",
            "        icons_compiles.append(pattern)",
            "    return orig_compile(pattern, *args, **kwargs)",
            "re.compile = spy_compile",
            "import components.icons as icons",
            "after_import = len(icons_compiles)",
            "svg_cache_before = icons._svg_sanitization_regexes.cache_info().currsize",
            "hex_cache_before = icons._hex_color_re.cache_info().currsize",
            "icons.resolve_icon_path('bank')",
            "icons.resolve_icon_path('landmark')",
            "icons.resolve_icon_path('verified')",
            "after_resolve = len(icons_compiles)",
            'icons.sanitize_svg_markup(\'<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/></svg>\')',
            "after_sanitize = len(icons_compiles)",
            "svg_cache_after = icons._svg_sanitization_regexes.cache_info().currsize",
            'icons.sanitize_svg_markup(\'<svg xmlns="http://www.w3.org/2000/svg"><circle r="4"/></svg>\')',
            "after_second_sanitize = len(icons_compiles)",
            "print(json.dumps({",
            "    'after_import': after_import,",
            "    'after_resolve': after_resolve,",
            "    'after_sanitize': after_sanitize,",
            "    'after_second_sanitize': after_second_sanitize,",
            "    'svg_cache_before': svg_cache_before,",
            "    'hex_cache_before': hex_cache_before,",
            "    'svg_cache_after': svg_cache_after,",
            "}))",
        ]
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=True,
    )
    data = json.loads(proc.stdout.strip())
    assert data["after_import"] == 0, f"Expected 0 eager re.compile calls on import, got {data}"
    assert data["after_resolve"] == 0, f"Expected 0 re.compile calls on resolve_icon_path, got {data}"
    assert data["svg_cache_before"] == 0
    assert data["hex_cache_before"] == 0
    assert data["after_sanitize"] > 0, "Expected lazy compilation on first sanitize_svg_markup"
    assert data["svg_cache_after"] == 1
    assert data["after_second_sanitize"] == data["after_sanitize"], (
        "Expected cached regex bundle to be reused on second sanitize call"
    )


def test_lazy_regex_compilation_triggered_by_sanitize_css_text():
    """Calling _sanitize_css_text() lazily compiles and caches the regex bundle."""
    icons._svg_sanitization_regexes.cache_clear()
    assert icons._svg_sanitization_regexes.cache_info().currsize == 0

    cleaned = icons._sanitize_css_text(
        r"@\69 mport url('https://evil.example/a.css'); fill: url(#grad1); width: expression(alert(1));"
    )
    assert "@import" not in cleaned.lower()
    assert "evil.example" not in cleaned.lower()
    assert "expression(" not in cleaned.lower()
    assert "url(#grad1)" in cleaned
    info = icons._svg_sanitization_regexes.cache_info()
    assert info.currsize == 1
    assert info.misses == 1


# ---------------------------------------------------------------------------
# 4. Headless Import Safety & Pack / Validation Parity
# ---------------------------------------------------------------------------


def test_icons_headless_import_safe_without_manim():
    """components.icons imports and resolves/sanitizes icons with manim explicitly unavailable."""
    script = (
        "import sys; "
        "sys.modules['manim'] = None; "
        "import components.icons as icons; "
        "assert 'manim' not in sys.modules or sys.modules['manim'] is None; "
        "p = icons.resolve_icon_path('verified'); "
        "assert p.is_file() and 'material' in p.parts; "
        "svg = icons.load_icon_svg_text('bank', pack='bootstrap', color='#F0B429'); "
        "assert '<svg' in svg.lower() and '#F0B429' in svg"
    )
    proc = subprocess.run(
        [sys.executable, "-c", script],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"Headless import/use failed:\n{proc.stderr}"


def test_pack_resolution_and_token_validation_parity():
    """Verify full parity across packs, explicit paths, styles, and unsafe-path rejection."""
    # Explicit slash paths
    assert icons.resolve_icon_path("bootstrap/bank").is_file()
    assert icons.resolve_icon_path("fa_pro/duotone/landmark").is_file()
    assert icons.resolve_icon_path("fa_pro/brands/google").is_file()
    assert icons.resolve_icon_path("material/outlined/verified").is_file()
    # .svg suffix stripping
    assert icons.resolve_icon_path("bank.svg", pack="bootstrap") == icons.resolve_icon_path("bank", pack="bootstrap")
    # Explicit pack + style
    assert icons.resolve_icon_path("verified", pack="material", style="rounded").is_file()
    # Unsafe inputs still rejected with ValueError
    for bad in ("", "   ", "../theme", "fa_pro/../../etc/passwd", "/etc/passwd", r"C:\Windows\system.ini", "bank\x00.svg"):
        with pytest.raises(ValueError):
            icons.resolve_icon_path(bad)
    # Missing icon still raises FileNotFoundError
    with pytest.raises(FileNotFoundError):
        icons.resolve_icon_path("nonexistent_icon_wave19e_xyz", pack="material", style="outlined")
