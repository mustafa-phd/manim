"""Unit tests for Wave 5B: strict SyncedScene layout lint & lazy ledger loading.

Verifies:
  1. SyncedScene.lint_strict defaults to True and remains overrideable on subclasses/instances.
  2. SyncedScene.tear_down() fails loudly on layout issues by default and warns when opted out.
  3. template/scripts/synced_scene.py has no unused numpy import and performs zero filesystem I/O
     at import time.
  4. Importing template/src/video.py performs zero open()/mkdir()/filesystem I/O even when
     data/ledger.json is absent.
  5. load_ledger() loads valid JSON cleanly when present and raises an actionable FileNotFoundError
     when missing.
"""
from __future__ import annotations

import ast
import builtins
import json
import math
import os
import sys
import types
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
BRAND_DIR = TEMPLATE_ROOT / "brand"
SRC_DIR = TEMPLATE_ROOT / "src"

SYNCED_SCENE_PATH = SCRIPTS_DIR / "synced_scene.py"
VIDEO_PATH = SRC_DIR / "video.py"


def _make_stub_manim() -> types.ModuleType:
    """Create a deterministic lightweight Manim stub for headless unit testing."""
    stub = types.ModuleType("manim")

    class _StubScene:
        def __init__(self):
            self.time = 0.0
            self.renderer = SimpleNamespace(num_plays=0)
            self.mobjects = []

        def setup(self):
            pass

        def play(self, *args, **kw):
            self.renderer.num_plays += 1

        def wait(self, duration=1.0, **kw):
            self.time += float(duration)

        def next_section(self, name="unnamed", *args, **kw):
            pass

        def tear_down(self):
            pass

    stub.Scene = _StubScene
    stub.config = SimpleNamespace(
        frame_rate=60,
        frame_width=16.0 / 9.0 * 8.0,
        frame_height=8.0,
        background_color="#12002B",
        dry_run=False,
        from_animation_number=0,
        upto_animation_number=math.inf,
    )
    stub.BOLD = "BOLD"
    stub.UP = (0, 1, 0)
    stub.DOWN = (0, -1, 0)
    stub.LEFT = (-1, 0, 0)
    stub.RIGHT = (1, 0, 0)
    stub.ORIGIN = (0, 0, 0)
    stub.linear = lambda t: t
    for name in (
        "VGroup",
        "Rectangle",
        "RoundedRectangle",
        "NumberPlane",
        "FadeOut",
        "Line",
        "Create",
        "ShowPassingFlash",
        "ChangeDecimalToValue",
        "MathTypst",
        "Write",
        "Circle",
        "Dot",
        "MoveAlongPath",
        "Text",
        "DecimalNumber",
    ):
        setattr(stub, name, type(name, (), {}))
    return stub


def _install_fs_io_guards(monkeypatch, calls: list[str]) -> None:
    """Guard all common filesystem I/O entry points to fail loudly if invoked."""

    def _forbidden(op_name):
        def _raiser(*args, **kwargs):
            calls.append(f"{op_name}({args!r})")
            raise AssertionError(f"Unexpected import-time filesystem I/O: {op_name}({args!r})")

        return _raiser

    monkeypatch.setattr(builtins, "open", _forbidden("builtins.open"))
    monkeypatch.setattr(Path, "open", _forbidden("Path.open"))
    monkeypatch.setattr(Path, "read_text", _forbidden("Path.read_text"))
    monkeypatch.setattr(Path, "read_bytes", _forbidden("Path.read_bytes"))
    monkeypatch.setattr(Path, "write_text", _forbidden("Path.write_text"))
    monkeypatch.setattr(Path, "write_bytes", _forbidden("Path.write_bytes"))
    monkeypatch.setattr(Path, "mkdir", _forbidden("Path.mkdir"))
    monkeypatch.setattr(os, "mkdir", _forbidden("os.mkdir"))
    monkeypatch.setattr(os, "makedirs", _forbidden("os.makedirs"))


def _exec_module_under_io_guard(path: Path, monkeypatch) -> tuple[dict, list[str]]:
    """Compile a Python module before enabling I/O guards, then exec its top-level body."""
    source = path.read_text(encoding="utf-8")
    code = compile(source, str(path), "exec")

    # Pre-load pure-Python template dependencies and stub Manim before guarding I/O
    for p in (str(SCRIPTS_DIR), str(BRAND_DIR)):
        if p not in sys.path:
            sys.path.insert(0, p)

    stub_manim = _make_stub_manim()
    monkeypatch.setitem(sys.modules, "manim", stub_manim)

    # Pre-populate lightweight stubs for modules imported by video.py / synced_scene.py
    # so exec() measures ONLY the target module's own import-time behavior.
    import layout_lint  # noqa: F401
    import theme  # noqa: F401

    stub_arabic = types.ModuleType("arabic_text")
    stub_arabic.pop_in = lambda *a, **kw: None
    stub_arabic.reveal_rtl = lambda *a, **kw: None
    monkeypatch.setitem(sys.modules, "arabic_text", stub_arabic)

    stub_components = types.ModuleType("components")
    for fn_name in ("big_number", "callout", "chip", "logo_corner", "lower_third", "title_card"):
        setattr(stub_components, fn_name, lambda *a, **kw: None)
    monkeypatch.setitem(sys.modules, "components", stub_components)

    if path == VIDEO_PATH:
        # Ensure synced_scene is already loaded so video.py's import does not trigger source read
        synced_src = SYNCED_SCENE_PATH.read_text(encoding="utf-8")
        synced_mod = types.ModuleType("synced_scene")
        synced_mod.__file__ = str(SYNCED_SCENE_PATH)
        exec(compile(synced_src, str(SYNCED_SCENE_PATH), "exec"), synced_mod.__dict__)
        monkeypatch.setitem(sys.modules, "synced_scene", synced_mod)

    io_calls: list[str] = []
    _install_fs_io_guards(monkeypatch, io_calls)

    ns = {"__name__": f"_test_{path.stem}", "__file__": str(path)}
    exec(code, ns)
    return ns, io_calls


# ============================================================================================
# 1. SyncedScene.lint_strict default & opt-out override behavior
# ============================================================================================
def test_synced_scene_lint_strict_default_and_override(monkeypatch, tmp_path):
    ns, io_calls = _exec_module_under_io_guard(SYNCED_SCENE_PATH, monkeypatch)
    assert io_calls == []

    SyncedScene = ns["SyncedScene"]
    assert SyncedScene.lint_strict is True

    # Subclass opt-out override
    class DebugScene(SyncedScene):
        lint_strict = False

    assert DebugScene.lint_strict is False
    assert SyncedScene.lint_strict is True

    # Instance opt-out override
    scene_default = SyncedScene()
    assert scene_default.lint_strict is True

    scene_opt_out = SyncedScene()
    scene_opt_out.lint_strict = False
    assert scene_opt_out.lint_strict is False
    assert SyncedScene.lint_strict is True

    # Restore real I/O to verify tear_down() strict vs opt-out behavior
    monkeypatch.undo()

    issue = {"kind": "too_small", "time": 1.0, "_id": ("too_small", "title"), "detail": "font_size 24pt < 38pt"}

    # Strict default: tear_down() raises AssertionError on layout issues
    strict_scene = SyncedScene()
    strict_scene.setup()
    strict_scene.timeline_path = tmp_path / "strict.timeline.json"
    strict_scene._issues.append(issue)
    with pytest.raises(AssertionError, match=r"SYNC/LAYOUT FAILED: 1 layout issue\(s\)"):
        strict_scene.tear_down()

    # Opt-out subclass: tear_down() records timeline and does NOT raise
    debug_scene = DebugScene()
    debug_scene.setup()
    debug_scene.timeline_path = tmp_path / "debug.timeline.json"
    debug_scene._issues.append(issue)
    debug_scene.tear_down()
    report = json.loads((tmp_path / "debug.timeline.json").read_text(encoding="utf-8"))
    assert len(report["layout_issues"]) == 1


# ============================================================================================
# 2. synced_scene.py: no unused numpy import & zero import-time filesystem I/O
# ============================================================================================
def test_synced_scene_no_unused_numpy_and_zero_import_io(monkeypatch):
    src = SYNCED_SCENE_PATH.read_text(encoding="utf-8")
    tree = ast.parse(src, filename=str(SYNCED_SCENE_PATH))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom) and node.module:
            imported.add(node.module.split(".")[0])
    assert "numpy" not in imported

    _ns, io_calls = _exec_module_under_io_guard(SYNCED_SCENE_PATH, monkeypatch)
    assert io_calls == []


# ============================================================================================
# 3. template/src/video.py: zero import-time filesystem I/O even when ledger.json is absent
# ============================================================================================
def test_video_import_performs_zero_filesystem_io_without_ledger(monkeypatch):
    # Sanity check: on a fresh checkout data/ledger.json is absent (and even if present,
    # guarded I/O proves import never reads or writes anything).
    ns, io_calls = _exec_module_under_io_guard(VIDEO_PATH, monkeypatch)
    assert io_calls == []
    assert "LEDGER" not in ns
    assert callable(ns["load_ledger"])
    assert ns["Video"].audio_duration is None


# ============================================================================================
# 4. load_ledger(): valid JSON loading & actionable FileNotFoundError when missing
# ============================================================================================
def test_video_load_ledger_valid_and_missing(monkeypatch, tmp_path):
    ns, _io_calls = _exec_module_under_io_guard(VIDEO_PATH, monkeypatch)
    load_ledger = ns["load_ledger"]

    # Undo I/O guards so load_ledger() can perform real filesystem reads
    monkeypatch.undo()

    # Valid ledger JSON loads cleanly
    sample_ledger = {
        "audio_duration": 12.5,
        "sentences": [
            {"start": 0.2, "text": "مرحباً بكم في الحلقة التجريبية", "key": "المقدمة"},
            {"start": 6.0, "text": "البيانات الدقيقة أساس العرض", "key": "البيانات"},
        ],
    }
    ledger_file = tmp_path / "ledger.json"
    ledger_file.write_text(json.dumps(sample_ledger, ensure_ascii=False), encoding="utf-8")

    loaded = load_ledger(ledger_file)
    assert loaded == sample_ledger
    assert loaded["audio_duration"] == 12.5
    assert len(loaded["sentences"]) == 2

    # Missing explicit path raises clear, actionable FileNotFoundError
    missing_path = tmp_path / "nonexistent" / "ledger.json"
    with pytest.raises(FileNotFoundError) as exc_info:
        load_ledger(missing_path)
    msg = str(exc_info.value)
    assert str(missing_path) in msg
    assert "make new-voice" in msg
    assert "make align" in msg

    # Missing default path also raises actionable FileNotFoundError
    ns["DEFAULT_LEDGER_PATH"] = tmp_path / "missing_default_ledger.json"
    with pytest.raises(FileNotFoundError, match=r"data/ledger\.json"):
        load_ledger()
