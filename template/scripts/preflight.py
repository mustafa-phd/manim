#!/usr/bin/env python3
"""One-command environment preflight checker for the Manim studio template.

Usage:
    python template/scripts/preflight.py [--json] [--strict-optional]
    make preflight

Verifies:
  - Python >= 3.10
  - Required Python packages: manim, PIL (Pillow), numpy, pytest (optional: typst)
  - System binaries: ffmpeg, ffprobe, fc-list (optional: typst, espeak-ng)
  - Canonical font installation: Noto Kufi Arabic (Regular + Bold weight)
  - Template WCAG 2.2 AA palette integrity (brand/theme.py validate_palette())

Exit codes:
  0  All required checks passed
  1  One or more required checks failed (with actionable fix hints)
"""
from __future__ import annotations

import argparse
import importlib
import importlib.util
import json
import re
import shutil
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from types import ModuleType
from typing import Any

if __name__ == "__main__" and __package__ in (None, ""):
    _repo_root = str(Path(__file__).resolve().parent.parent.parent)
    if _repo_root not in sys.path:
        sys.path.insert(0, _repo_root)

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
BRAND_DIR = TEMPLATE_ROOT / "brand"


def load_brand_theme(
    template_root: str | Path | None = None,
    *,
    module_name: str = "_template_brand_theme",
) -> ModuleType:
    """Load ``template/brand/theme.py`` directly by file path without mutating ``sys.path``."""
    root = Path(template_root) if template_root is not None else TEMPLATE_ROOT
    brand_theme = root / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location(module_name, brand_theme)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load template brand theme from {brand_theme}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
CANONICAL_FONT = "Noto Kufi Arabic"
MIN_PYTHON = (3, 10)

REQUIRED_PACKAGES = (
    ("manim", 'pip install "manim[typst]"'),
    ("PIL", "pip install Pillow"),
    ("numpy", "pip install numpy"),
    ("pytest", "pip install pytest"),
)
OPTIONAL_PACKAGES = (
    ("typst", 'pip install "manim[typst]"  # or: pip install typst (enables MathTypst formulas)'),
)
REQUIRED_BINARIES = (
    ("ffmpeg", "sudo apt-get install -y ffmpeg"),
    ("ffprobe", "sudo apt-get install -y ffmpeg"),
    ("fc-list", "sudo apt-get install -y fontconfig"),
)
OPTIONAL_BINARIES = (
    (
        "typst",
        'pip install "manim[typst]"  # or install typst CLI: cargo install typst-cli / brew install typst',
    ),
    (
        "espeak-ng",
        "sudo apt-get install -y espeak-ng  # macOS: brew install espeak-ng (required for make demo placeholder voice)",
    ),
)


def _default_import(name: str) -> Any:
    mod = importlib.import_module(name)
    # Guard against accidental namespace package shadowing when cwd contains a folder named 'manim'
    if name == "manim" and getattr(mod, "__file__", None) is None and not hasattr(mod, "Scene"):
        raise ImportError("manim package is not installed (only a namespace directory was found)")
    return mod


def _default_run(cmd: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(cmd, capture_output=True, text=True, check=False, timeout=15)


def _check_noto_kufi_font(
    which_fn: Callable[[str], str | None],
    run_fn: Callable[[list[str]], Any],
) -> dict[str, Any]:
    """Verify Noto Kufi Arabic (including exact Bold weight) is installed via fontconfig or portable discovery."""
    fix = (
        "Install Noto Kufi Arabic (Regular + Bold): "
        "Linux: sudo apt-get install -y fonts-noto-core && fc-cache -fv; "
        "macOS/Windows: install NotoKufiArabic-Bold.ttf or set MANIM_KUFI_FONT_PATH"
    )
    if not which_fn("fc-list"):
        try:
            tpl_theme = load_brand_theme(TEMPLATE_ROOT)

            resolved = tpl_theme.resolve_kufi_font_path(weight="Bold", which_fn=which_fn)
            return {
                "name": "font:Noto Kufi Arabic",
                "category": "font",
                "required": True,
                "ok": True,
                "detail": f"{CANONICAL_FONT} Bold resolved at {resolved}",
                "fix": "",
            }
        except Exception as exc:
            return {
                "name": "font:Noto Kufi Arabic",
                "category": "font",
                "required": True,
                "ok": False,
                "detail": f"fc-list not available and portable font lookup failed ({exc})",
                "fix": fix,
            }
    proc = run_fn(["fc-list", ":", "family", "style"])
    stdout = getattr(proc, "stdout", "") or ""
    matching_lines = [line for line in stdout.splitlines() if CANONICAL_FONT.lower() in line.lower()]
    if not matching_lines:
        return {
            "name": "font:Noto Kufi Arabic",
            "category": "font",
            "required": True,
            "ok": False,
            "detail": f"{CANONICAL_FONT!r} not found in fc-list output",
            "fix": fix,
        }
    has_bold = any(re.search(r"style=.*\bBold\b", line) for line in matching_lines)
    if not has_bold:
        return {
            "name": "font:Noto Kufi Arabic",
            "category": "font",
            "required": True,
            "ok": False,
            "detail": f"{CANONICAL_FONT!r} found, but exact Bold weight is missing",
            "fix": fix,
        }
    return {
        "name": "font:Noto Kufi Arabic",
        "category": "font",
        "required": True,
        "ok": True,
        "detail": f"{CANONICAL_FONT} installed with Bold weight ({len(matching_lines)} faces)",
        "fix": "",
    }


def _check_palette() -> dict[str, Any]:
    """Verify template/brand/theme.py passes exhaustive WCAG 2.2 AA validation."""
    try:
        tpl_theme = load_brand_theme(TEMPLATE_ROOT)

        tpl_theme.validate_palette()
        return {
            "name": "theme:wcag_palette",
            "category": "theme",
            "required": True,
            "ok": True,
            "detail": f"All {len(tpl_theme.ALL_WCAG_PAIRS)} UI/text pairs + DATA series pass WCAG 2.2 AA",
            "fix": "",
        }
    except Exception as exc:
        return {
            "name": "theme:wcag_palette",
            "category": "theme",
            "required": True,
            "ok": False,
            "detail": str(exc),
            "fix": "Run `python template/brand/theme.py` and tune failing tokens to WCAG 2.2 AA",
        }


def _check_terminology() -> dict[str, Any]:
    """Verify data/script_ar.txt (when present) uses approved terminology ('كوكل', never 'غوغل')."""
    script_path = TEMPLATE_ROOT / "data" / "script_ar.txt"
    if not script_path.is_file():
        return {
            "name": "terminology:script_ar",
            "category": "content",
            "required": False,
            "ok": True,
            "detail": "data/script_ar.txt not present yet (skipped)",
            "fix": "",
        }
    text = script_path.read_text(encoding="utf-8", errors="ignore")
    if "غوغل" in text:
        return {
            "name": "terminology:script_ar",
            "category": "content",
            "required": True,
            "ok": False,
            "detail": "Found banned spelling 'غوغل' in data/script_ar.txt",
            "fix": "Replace 'غوغل' with 'كوكل' across data/script_ar.txt",
        }
    return {
        "name": "terminology:script_ar",
        "category": "content",
        "required": True,
        "ok": True,
        "detail": "Approved Arabic terminology verified (zero 'غوغل')",
        "fix": "",
    }


def run_preflight(
    *,
    strict_optional: bool = False,
    which_fn: Callable[[str], str | None] = shutil.which,
    import_fn: Callable[[str], Any] = _default_import,
    run_fn: Callable[[list[str]], Any] = _default_run,
    version_info: tuple[int, ...] | None = None,
) -> dict[str, Any]:
    """Run all environment preflight checks and return a structured report dict."""
    vinfo = tuple(version_info if version_info is not None else sys.version_info[:3])
    py_ver_str = ".".join(str(x) for x in vinfo[:3])
    checks: list[dict[str, Any]] = []

    py_ok = vinfo[:2] >= MIN_PYTHON
    checks.append({
        "name": "python_version",
        "category": "runtime",
        "required": True,
        "ok": py_ok,
        "detail": f"Python {py_ver_str} (minimum {MIN_PYTHON[0]}.{MIN_PYTHON[1]})",
        "fix": "" if py_ok else f"Install Python {MIN_PYTHON[0]}.{MIN_PYTHON[1]}+ and recreate your venv",
    })

    for pkg, hint in REQUIRED_PACKAGES:
        try:
            mod = import_fn(pkg)
            ver = getattr(mod, "__version__", "installed")
            checks.append({
                "name": f"package:{pkg}",
                "category": "python_package",
                "required": True,
                "ok": True,
                "detail": f"{pkg} ({ver})",
                "fix": "",
            })
        except Exception as exc:
            checks.append({
                "name": f"package:{pkg}",
                "category": "python_package",
                "required": True,
                "ok": False,
                "detail": f"missing ({exc})",
                "fix": hint,
            })

    for pkg, hint in OPTIONAL_PACKAGES:
        req = bool(strict_optional)
        try:
            mod = import_fn(pkg)
            ver = getattr(mod, "__version__", "installed")
            checks.append({
                "name": f"package:{pkg}",
                "category": "python_package",
                "required": req,
                "ok": True,
                "detail": f"{pkg} ({ver})",
                "fix": "",
            })
        except Exception as exc:
            checks.append({
                "name": f"package:{pkg}",
                "category": "python_package",
                "required": req,
                "ok": False,
                "detail": f"missing ({exc})",
                "fix": hint,
            })

    for binary, hint in REQUIRED_BINARIES:
        found = which_fn(binary)
        checks.append({
            "name": f"binary:{binary}",
            "category": "system_binary",
            "required": True,
            "ok": bool(found),
            "detail": found if found else f"{binary} not found on PATH",
            "fix": "" if found else hint,
        })

    for binary, hint in OPTIONAL_BINARIES:
        req = bool(strict_optional)
        found = which_fn(binary)
        checks.append({
            "name": f"binary:{binary}",
            "category": "system_binary",
            "required": req,
            "ok": bool(found),
            "detail": found if found else f"{binary} not found on PATH (optional)",
            "fix": "" if found else hint,
        })

    checks.append(_check_noto_kufi_font(which_fn=which_fn, run_fn=run_fn))
    checks.append(_check_palette())
    checks.append(_check_terminology())

    required_failures = [c for c in checks if c["required"] and not c["ok"]]
    optional_warnings = [c for c in checks if not c["required"] and not c["ok"]]
    status = "PASS" if not required_failures else "FAIL"

    return {
        "status": status,
        "python": py_ver_str,
        "summary": {
            "total": len(checks),
            "passed": sum(1 for c in checks if c["ok"]),
            "required_failures": len(required_failures),
            "optional_warnings": len(optional_warnings),
        },
        "checks": checks,
    }


def _format_human(report: dict[str, Any]) -> str:
    lines = [f"Manim Studio Preflight: {report['status']} (Python {report['python']})"]
    for chk in report["checks"]:
        tag = "PASS" if chk["ok"] else ("FAIL" if chk["required"] else "WARN")
        lines.append(f"  [{tag:4s}] {chk['name']:24s} {chk['detail']}")
        if not chk["ok"] and chk["fix"]:
            lines.append(f"         -> Fix: {chk['fix']}")
    s = report["summary"]
    lines.append(
        f"Summary: {s['passed']}/{s['total']} passed, "
        f"{s['required_failures']} required failures, {s['optional_warnings']} optional warnings."
    )
    return "\n".join(lines)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check Manim studio environment prerequisites.")
    parser.add_argument("--json", action="store_true", dest="as_json", help="Emit structured JSON report.")
    parser.add_argument(
        "--strict-optional",
        action="store_true",
        help="Treat optional dependencies (typst, espeak-ng) as required.",
    )
    args = parser.parse_args(argv)

    report = run_preflight(strict_optional=args.strict_optional)
    if args.as_json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        print(_format_human(report))
    return 0 if report["status"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
