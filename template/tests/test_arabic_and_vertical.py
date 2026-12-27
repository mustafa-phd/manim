"""Unit tests for template/arabic_text.py."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(TEMPLATE_ROOT) not in sys.path:
    sys.path.insert(0, str(TEMPLATE_ROOT))
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))


def _load_module(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


canonical_ar = _load_module("template_arabic_text", TEMPLATE_ROOT / "arabic_text.py")
scripts_ar = _load_module("template_scripts_arabic_text", SCRIPTS_DIR / "arabic_text.py")


def test_no_write_rtl_in_template_code():
    """Buggy WriteRTL / write_rtl must be completely removed from template Python code."""
    for mod in (canonical_ar, scripts_ar):
        assert not hasattr(mod, "WriteRTL")
        assert not hasattr(mod, "write_rtl")
        assert hasattr(mod, "RevealRTL")
        assert hasattr(mod, "reveal_rtl")
        assert hasattr(mod, "PopIn")
        assert hasattr(mod, "pop_in")

    for py_file in TEMPLATE_ROOT.rglob("*.py"):
        if "tests" in py_file.parts:
            continue
        src = py_file.read_text(encoding="utf-8")
        # Ignore docstring comments explaining removal; forbid any definition/import/call
        code_lines = [
            ln for ln in src.splitlines()
            if not ln.lstrip().startswith("#") and "removed" not in ln.lower() and "replaces" not in ln.lower()
        ]
        joined = "\n".join(code_lines)
        assert "class WriteRTL" not in joined, f"WriteRTL class found in {py_file}"
        assert "def write_rtl" not in joined, f"write_rtl def found in {py_file}"
        assert "write_rtl(" not in joined, f"write_rtl() call found in {py_file}"


def test_arabic_text_preparation_bidi_and_wcag():
    # Diacritics stripped while preserving hamzas, punctuation normalized
    prepared = canonical_ar.prepare_arabic_text("إِنَّ الأَليافَ... هل؟ 50%", allow_latin=True)
    assert "إن" in prepared
    assert "…" in prepared
    assert "؟" in prepared
    assert "٪" in prepared
    assert f"{canonical_ar.LRI}50{canonical_ar.PDI}" in prepared
    assert prepared.startswith(canonical_ar.RLM)

    # Latin rejected by default
    with pytest.raises(ValueError):
        canonical_ar.prepare_arabic_text("سرعة 4K")

    # WCAG 2.2 AA contrast helpers
    assert canonical_ar.wcag_ok("#FFFFFF", "#12002B") is True
    assert canonical_ar.wcag_ok("#241047", "#12002B") is False
    fixed = canonical_ar.ensure_contrast("#241047", "#12002B")
    assert canonical_ar.wcag_ok(fixed, "#12002B") is True
    assert canonical_ar.best_text_color("#FFFFFF") == "#0B0120"

