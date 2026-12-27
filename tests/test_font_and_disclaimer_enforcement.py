"""Root-level QC & pytest enforcement for:
1. Zero occurrences of the banned scale disclaimer ("رسم توضيحي - بس مو بمقاس" and variants)
   anywhere in the repository source/content.
2. Strict root-level enforcement of "Noto Kufi Arabic" across all Manim Text/MarkupText/Paragraph
   constructors, PIL font loaders, Pango font attributes, theme constants, and brand SVGs.
3. Local fontconfig/Pango and PIL font file verification for "Noto Kufi Arabic".
"""
import ast
import re
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
_repo_root_str = str(REPO_ROOT)
if _repo_root_str in sys.path:
    sys.path.remove(_repo_root_str)
sys.path.insert(0, _repo_root_str)

REQUIRED_FONT = "Noto Kufi Arabic"
ALLOWED_FONT_SYMBOLS = {"AR_FONT", "FONT"}

# Banned scale disclaimer patterns (covers hyphen/en-dash/em-dash/colon/space & بمقاس/بمقياس)
_BANNED_DISCLAIMER_PATTERNS = [
    re.compile(r"رسم\s+توضيحي"),
    re.compile(r"بس\s+مو\s+بمقي?اس"),
    re.compile(r"مو\s+بمقي?اس"),
]

# Non-Kufi font families that must never appear in Python code or brand SVG font-family attributes
_FORBIDDEN_FONT_NAMES = (
    "Noto Sans Arabic",
    "Noto Naskh Arabic",
    "DejaVuSans",
    "DejaVu Sans",
    "Cairo",
    "Tajawal",
    "Amiri",
    "Tahoma",
    "Arial",
    "sans-serif",
)

_PANGO_FONT_ATTR_RE = re.compile(
    r"""\b(?:font_family|face)\s*=\s*['"]([^'"]+)['"]""",
    re.IGNORECASE,
)

_EXCLUDED_DIR_PARTS = {
    ".git",
    "__pycache__",
    ".pytest_cache",
    "media",
    ".venv",
    "venv",
}

_SELF_REL = Path("tests/test_font_and_disclaimer_enforcement.py")
# Negative-assertion test files that intentionally construct forbidden font inputs
# (e.g. font="DejaVu Sans", "Arial") to verify runtime rejection.
_NEGATIVE_FONT_TEST_FILES = {
    Path("tests/test_shorts_thumbnails.py"),
    Path("tests/test_audio_and_workflow.py"),
    Path("template/tests/test_template_hardening.py"),
    Path("template/tests/test_wave8f_template_hardening.py"),
}
# Negative-assertion test files that intentionally list banned disclaimer literals
# to assert they never appear anywhere in template/ or chapter source files.
_NEGATIVE_DISCLAIMER_TEST_FILES = {
    Path("template/tests/test_template_hardening.py"),
    Path("tests/test_wave9e_shots01_07_refactor.py"),
    Path("tests/test_wave9f_shots08_14_refactor.py"),
}


def _iter_repo_files(suffixes):
    for path in sorted(REPO_ROOT.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in suffixes:
            continue
        rel = path.relative_to(REPO_ROOT)
        if any(part in _EXCLUDED_DIR_PARTS for part in rel.parts):
            continue
        if rel == _SELF_REL:
            continue
        yield path, rel


def _is_valid_kufi_font_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value == REQUIRED_FONT
    if isinstance(node, ast.Name) and node.id in ALLOWED_FONT_SYMBOLS:
        return True
    if isinstance(node, ast.Attribute) and node.attr in ALLOWED_FONT_SYMBOLS:
        return True
    return False


# ---------------------------------------------------------------------------
# 1. Zero Scale Disclaimer Anywhere in Repository
# ---------------------------------------------------------------------------

def test_no_scale_disclaimer_anywhere_in_repo():
    """Fail if 'رسم توضيحي', 'بس مو بمقاس', 'مو بمقاس', or 'مو بمقياس' appears anywhere."""
    offenders = []
    scan_exts = {".py", ".md", ".txt", ".svg", ".json", ".yml", ".yaml", ".srt", ".vtt"}
    for path, rel in _iter_repo_files(scan_exts):
        if rel in _NEGATIVE_DISCLAIMER_TEST_FILES:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for lineno, line in enumerate(text.splitlines(), start=1):
            for pat in _BANNED_DISCLAIMER_PATTERNS:
                if pat.search(line):
                    offenders.append(f"{rel.as_posix()}:{lineno}: {line.strip()[:120]}")
                    break
    assert offenders == [], (
        "Banned scale disclaimer text found in repository:\n" + "\n".join(offenders)
    )


# ---------------------------------------------------------------------------
# 2. Strict AST Enforcement of Noto Kufi Arabic Across All Python Files
# ---------------------------------------------------------------------------

def test_all_manim_text_calls_enforce_noto_kufi_arabic():
    """Every Text/MarkupText/Paragraph (and partial(...)) call must specify Noto Kufi Arabic."""
    violations = []
    text_ctors = {"Text", "MarkupText", "Paragraph"}

    for path, rel in _iter_repo_files({".py"}):
        if rel in _NEGATIVE_FONT_TEST_FILES:
            continue
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            fn_name = fn.id if isinstance(fn, ast.Name) else (
                fn.attr if isinstance(fn, ast.Attribute) else ""
            )

            target_ctor = None
            if fn_name in text_ctors:
                target_ctor = fn_name
            elif fn_name == "partial" and node.args:
                arg0 = node.args[0]
                a0_name = arg0.id if isinstance(arg0, ast.Name) else (
                    arg0.attr if isinstance(arg0, ast.Attribute) else ""
                )
                if a0_name in text_ctors:
                    target_ctor = f"partial({a0_name})"

            if target_ctor is None:
                continue

            font_kw = next((kw for kw in node.keywords if kw.arg == "font"), None)
            if font_kw is None:
                violations.append(
                    f"{rel.as_posix()}:{node.lineno}: {target_ctor} omits explicit font='Noto Kufi Arabic'"
                )
            elif not _is_valid_kufi_font_expr(font_kw.value):
                violations.append(
                    f"{rel.as_posix()}:{node.lineno}: {target_ctor} uses non-Kufi font="
                    f"{ast.unparse(font_kw.value)}"
                )

    assert violations == [], (
        "Manim text constructor font enforcement violations:\n" + "\n".join(violations)
    )


def test_all_pil_font_loaders_enforce_noto_kufi_arabic():
    """Ban ImageFont.load_default() and any non-NotoKufiArabic ImageFont.truetype() call."""
    violations = []
    for path, rel in _iter_repo_files({".py"}):
        src = path.read_text(encoding="utf-8")
        tree = ast.parse(src, filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            fn = node.func
            fn_name = fn.id if isinstance(fn, ast.Name) else (
                fn.attr if isinstance(fn, ast.Attribute) else ""
            )
            if fn_name == "load_default":
                violations.append(
                    f"{rel.as_posix()}:{node.lineno}: ImageFont.load_default() is banned; use load_kufi_pil_font()"
                )
            elif fn_name == "truetype":
                if rel.as_posix() in {"pipeline/arabic_text.py", "components/arabic.py", "arabic_text.py"}:
                    continue
                if not node.args:
                    violations.append(f"{rel.as_posix()}:{node.lineno}: ImageFont.truetype() missing font path")
                    continue
                arg0_str = ast.unparse(node.args[0])
                if "NotoKufiArabic" not in arg0_str and "resolve_kufi_font_path" not in arg0_str:
                    violations.append(
                        f"{rel.as_posix()}:{node.lineno}: ImageFont.truetype({arg0_str}) must use Noto Kufi Arabic"
                    )

    assert violations == [], (
        "PIL font loader enforcement violations:\n" + "\n".join(violations)
    )


def test_no_forbidden_fonts_or_pango_overrides_in_code_and_svgs():
    """Ensure zero fallback font families in Python font constants/Pango markup or brand SVGs."""
    violations = []

    # 1. Python files: check Pango font_family=/face= and forbidden font literals
    for path, rel in _iter_repo_files({".py"}):
        if rel in _NEGATIVE_FONT_TEST_FILES:
            continue
        src = path.read_text(encoding="utf-8")
        for lineno, line in enumerate(src.splitlines(), start=1):
            for m in _PANGO_FONT_ATTR_RE.finditer(line):
                val = m.group(1).strip()
                if val != REQUIRED_FONT:
                    violations.append(
                        f"{rel.as_posix()}:{lineno}: Pango markup specifies non-Kufi font {val!r}"
                    )
            # Check string literals via AST to avoid false positives in comments/prose
        tree = ast.parse(src, filename=str(path))
        docstring_nodes = set()
        for parent in ast.walk(tree):
            if isinstance(parent, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                if (
                    parent.body
                    and isinstance(parent.body[0], ast.Expr)
                    and isinstance(parent.body[0].value, ast.Constant)
                    and isinstance(parent.body[0].value.value, str)
                ):
                    docstring_nodes.add(parent.body[0].value)

        for node in ast.walk(tree):
            if isinstance(node, ast.Constant) and isinstance(node.value, str):
                val = node.value
                # Skip docstrings unless they embed Pango/ASS font attributes
                if node in docstring_nodes and not _PANGO_FONT_ATTR_RE.search(val) and "FontName=" not in val:
                    continue
                # Skip multi-line explanatory prose if not referencing a font attr
                if "\n" in val and "font" not in val.lower():
                    continue
                for bad in _FORBIDDEN_FONT_NAMES:
                    if bad == "Cairo":
                        # Only flag 'Cairo' when used as a font specification, not Manim's Cairo renderer
                        if re.search(r"(?:font|FontName|font-family|face).{0,25}Cairo", val, re.IGNORECASE):
                            violations.append(
                                f"{rel.as_posix()}:{node.lineno}: forbidden font {bad!r} in string {val!r}"
                            )
                    elif bad in val:
                        violations.append(
                            f"{rel.as_posix()}:{node.lineno}: forbidden font {bad!r} in string {val!r}"
                        )

    # 2. Brand SVGs: font-family must strictly be Noto Kufi Arabic with no fallback list
    for svg_path in sorted((REPO_ROOT / "assets" / "brand").glob("*.svg")):
        rel = svg_path.relative_to(REPO_ROOT)
        content = svg_path.read_text(encoding="utf-8")
        for m in re.finditer(r'font-family\s*=\s*"([^"]+)"', content):
            ff = m.group(1).strip().strip("'")
            if ff != REQUIRED_FONT:
                violations.append(
                    f"{rel.as_posix()}: SVG font-family must be strictly {REQUIRED_FONT!r}, got {m.group(1)!r}"
                )

    assert violations == [], (
        "Forbidden font family / fallback violations:\n" + "\n".join(violations)
    )


# ---------------------------------------------------------------------------
# 3. Runtime Root Constants, Fontconfig & PIL Verification
# ---------------------------------------------------------------------------

def test_root_font_constants_and_runtime_enforcement():
    from pipeline import arabic_text
    import components
    from pipeline import theme

    assert theme.FONT == REQUIRED_FONT
    assert theme.AR_FONT == REQUIRED_FONT
    assert arabic_text.AR_FONT == REQUIRED_FONT

    # ar() must reject any attempt to override font to a non-Kufi family
    with pytest.raises(ValueError, match="Noto Kufi Arabic"):
        arabic_text.ar("اختبار", font="Arial")

    # qmark() must render strictly in Noto Kufi Arabic with non-zero dimensions
    qm = components.qmark(size=120)
    assert qm.width > 0 and qm.height > 0

    # PIL font resolver must resolve an actual NotoKufiArabic .ttf file
    bold_path = arabic_text.resolve_kufi_font_path("Bold")
    assert Path(bold_path).is_file()
    assert "NotoKufiArabic" in Path(bold_path).name

    pil_font = arabic_text.load_kufi_pil_font(48, weight="Bold")
    assert pil_font is not None

    # Local fontconfig must resolve "Noto Kufi Arabic" directly (no fallback to DejaVu/Arial)
    if shutil.which("fc-match"):
        res = subprocess.run(
            ["fc-match", "-f", "%{family}", REQUIRED_FONT],
            capture_output=True, text=True, check=True,
        )
        assert REQUIRED_FONT.lower() in res.stdout.lower(), (
            f"fontconfig resolved {REQUIRED_FONT!r} to {res.stdout!r} instead of {REQUIRED_FONT!r}"
        )
