r"""Wave 4B Isolated Verification Suite: CLI, Security, Subprocess Timeouts,
FFmpeg Filter Escaping, 100/100 QC Gate & Zero Import-Time Filesystem I/O.

Covers all 6 Wave 4B requirements:
  1. Language-aware VTT assertions (.ar.vtt vs .en.vtt) & zero drift
  2. AST verification of explicit timeout= on 100% of subprocess calls across
     arabic_text.py, audio_master.py, build_video.py, qc_local.py,
     thumbnail_gen.py, plan/sources_tool.py (+ template/scripts/qc.py),
     plus FFmpeg subtitle path escaping (\, :, ', ,, ;, [, ])
  3. .gitignore security/credential ignore pattern hygiene
  4. build_video.py --short native 9:16 CLI without --video (+ optional legacy
     --video fallback) and delivery packaging wiring (package_delivery.py +
     scripts/localization_and_publish.py)
  5. qc_local.py deterministic 100/100 Quality Score Gate (passes at 100,
     exits non-zero whenever score < 100)
  6. Import-time filesystem I/O isolation for realmedia, components.realmedia,
     and template/scripts/qc.py (zero mkdir() / filesystem writes on import)

Run via: pytest -v tests/test_cli_security_qc_gate.py
"""
from __future__ import annotations

import ast
import builtins
import importlib
import importlib.util
import json
import os
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_SCRIPTS = REPO_ROOT / "template" / "scripts"

for _p in (str(REPO_ROOT), str(TEMPLATE_SCRIPTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

from pipeline import audio_master  # noqa: E402
import build_video  # noqa: E402
import captions as cap_mod  # noqa: E402
import qc_local  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Language-Aware VTT Assertions (.ar.vtt vs .en.vtt)
# ---------------------------------------------------------------------------

def test_language_aware_vtt_headers_rtl_and_zero_drift():
    deliver = REPO_ROOT / "deliver"
    ar_vtt = deliver / "captions.ar.vtt"
    ar_short_vtt = deliver / "captions_short.ar.vtt"
    en_vtt = deliver / "captions.en.vtt"

    assert ar_vtt.is_file(), "Missing deliver/captions.ar.vtt"
    assert ar_short_vtt.is_file(), "Missing deliver/captions_short.ar.vtt"
    assert en_vtt.is_file(), "Missing deliver/captions.en.vtt"

    # Arabic VTTs declare WEBVTT + Language: ar and pass strict RTL/BiDi validation
    for path, max_cpl in ((ar_vtt, 42), (ar_short_vtt, 28)):
        head = [ln.strip() for ln in path.read_text(encoding="utf-8").splitlines()[:5]]
        assert head[0] == "WEBVTT"
        assert "Language: ar" in head[:3]
        cues, problems = cap_mod.validate_file(
            path, max_cpl=max_cpl, max_cps=20.0, require_rtl_marks=True,
        )
        assert len(cues) > 0
        assert problems == [], f"{path.name} violations: {problems[:5]}"

    # English VTT declares WEBVTT + Kind: captions + Language: en and aligns 1:1 with Arabic
    en_head = [ln.strip() for ln in en_vtt.read_text(encoding="utf-8").splitlines()[:5]]
    assert en_head[0] == "WEBVTT"
    assert "Kind: captions" in en_head[:3]
    assert "Language: en" in en_head[:3]

    ar_cues, _ = cap_mod.validate_file(ar_vtt, max_cpl=42, max_cps=20.0, require_rtl_marks=True)
    en_cues, _ = cap_mod.validate_file(en_vtt, max_cpl=64, max_cps=25.0, require_rtl_marks=False)
    assert len(en_cues) == len(ar_cues) > 0
    assert abs(en_cues[-1]["end"] - ar_cues[-1]["end"]) <= 0.1
    for i, cue in enumerate(en_cues):
        assert cue["start"] < cue["end"]
        if i > 0:
            assert (cue["start"] - en_cues[i - 1]["end"]) >= 0.082


# ---------------------------------------------------------------------------
# 2. Subprocess Timeouts (AST Audit) & FFmpeg Filter Escaping
# ---------------------------------------------------------------------------

TIMEOUT_AUDIT_FILES = (
    "pipeline/arabic_text.py",
    "pipeline/audio_master.py",
    "build_video.py",
    "qc_local.py",
    "pipeline/thumbnail_gen.py",
    "plan/sources_tool.py",
    "template/scripts/qc.py",
)


@pytest.mark.parametrize("rel_path", TIMEOUT_AUDIT_FILES)
def test_all_subprocess_calls_enforce_explicit_timeout(rel_path):
    """AST static verification: every subprocess.run / check_output / check_call
    call in the audited modules MUST pass an explicit `timeout=` keyword argument."""
    file_path = REPO_ROOT / rel_path
    assert file_path.is_file(), f"Audited file missing: {rel_path}"
    tree = ast.parse(file_path.read_text(encoding="utf-8"), filename=str(file_path))

    watched = {"run", "check_output", "check_call", "call"}
    found_calls = []
    missing_timeout = []

    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        is_sub = (
            isinstance(func, ast.Attribute)
            and isinstance(func.value, ast.Name)
            and func.value.id == "subprocess"
            and func.attr in watched
        )
        if not is_sub:
            continue
        found_calls.append(node.lineno)
        kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
        if "timeout" not in kw_names:
            missing_timeout.append((node.lineno, ast.unparse(node)))

    assert len(found_calls) >= 1, f"Expected >= 1 subprocess call in {rel_path}"
    assert not missing_timeout, f"{rel_path} has subprocess calls without timeout=: {missing_timeout}"


def test_ffmpeg_subtitle_path_escaping_and_vertical_short_cmd():
    tricky = r"C:\dir\sub:name'quote,comma;semi[0]end.srt"
    escaped = audio_master.escape_ffmpeg_filter_path(tricky)

    for seq in (r"\\", r"\:", r"\'", r"\,", r"\;", r"\[", r"\]"):
        assert seq in escaped, f"Missing escaped sequence {seq!r} in {escaped!r}"

    # Verify control characters and empty strings are rejected
    for bad in ("", "a\nb.srt", "a\rb.srt", "a\tb.srt", "a\x00b.srt"):
        with pytest.raises(ValueError):
            audio_master.escape_ffmpeg_filter_path(bad)

    # Verify build_vertical_short_cmd uses escaped subtitle filter & strict Noto Kufi Arabic
    cmd = audio_master.build_vertical_short_cmd(
        "native_short.mp4",
        "out_short.mp4",
        subtitles_srt=tricky,
        width=1080,
        height=1920,
    )
    vf_idx = cmd.index("-vf") + 1
    vf_arg = cmd[vf_idx]
    assert f"subtitles=filename={escaped}:force_style=" in vf_arg
    assert "FontName=Noto Kufi Arabic" in vf_arg


# ---------------------------------------------------------------------------
# 3. Security Hygiene (.gitignore)
# ---------------------------------------------------------------------------

def test_gitignore_contains_required_secret_patterns_and_preserves_existing():
    gitignore = REPO_ROOT / ".gitignore"
    assert gitignore.is_file()
    lines = {ln.strip() for ln in gitignore.read_text(encoding="utf-8").splitlines() if ln.strip()}

    required_security = {
        ".env",
        ".env.*",
        "*.key",
        "*.pem",
        "*.p12",
        "credentials*.json",
        "*secret*",
    }
    missing = required_security - lines
    assert not missing, f".gitignore missing required security patterns: {sorted(missing)}"

    # Existing core ignores remain intact
    for existing in ("media/", "__pycache__/", ".pytest_cache/", "*.mp4"):
        assert existing in lines, f"Existing .gitignore entry lost: {existing}"


# ---------------------------------------------------------------------------
# 4. Native 9:16 Shorts CLI & Delivery Packaging Wiring
# ---------------------------------------------------------------------------

def test_build_video_short_native_9_16_cli_without_video_and_legacy_fallback(tmp_path, monkeypatch):
    # 1. Native 9:16 CLI without --video renders directly from videos/iraq-digital-govt/shorts/scene.py
    recorded_cmds = []
    out_target = tmp_path / "native_short_out.mp4"

    def fake_run(cmd, **kwargs):
        recorded_cmds.append((cmd, kwargs))
        assert "timeout" in kwargs and kwargs["timeout"] > 0
        # Simulate Manim writing rendered MP4 into media/
        produced = tmp_path / "media" / "videos" / "scene" / "1920p30" / "IraqTrillionShortScene.mp4"
        produced.parent.mkdir(parents=True, exist_ok=True)
        produced.write_bytes(b"\x00\x00\x00\x18ftypmp42")
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    # Prepare minimal fake videos/iraq-digital-govt/shorts/scene.py in tmp_path
    (tmp_path / "videos" / "iraq-digital-govt" / "shorts").mkdir(parents=True, exist_ok=True)
    (tmp_path / "videos" / "iraq-digital-govt" / "shorts" / "scene.py").write_text("# stub\n", encoding="utf-8")

    monkeypatch.setattr(build_video.subprocess, "run", fake_run)
    rendered = build_video.render_native_short(
        out_path=out_target,
        resolution="1080,1920",
        fps=30,
        repo_root=tmp_path,
    )
    assert rendered == out_target and out_target.is_file()
    assert len(recorded_cmds) == 1
    cmd0 = recorded_cmds[0][0]
    assert "manim" in cmd0 and "1080,1920" in cmd0
    assert any(str(tok).endswith("videos/iraq-digital-govt/shorts/scene.py") for tok in cmd0)
    assert "IraqTrillionShortScene" in cmd0

    # 2. main(["--short"]) does NOT require --video and calls render_native_short()
    native_calls = []
    monkeypatch.setattr(
        build_video,
        "render_native_short",
        lambda **kw: (native_calls.append(kw), out_target)[1],
    )
    build_video.main(["--short", "--out", str(out_target)])
    assert len(native_calls) == 1
    assert native_calls[0]["resolution"] == "1080,1920"
    assert native_calls[0]["fps"] == 30

    # --short-4k uses native 2160x3840 @ 60fps
    build_video.main(["--short-4k", "--out", str(out_target)])
    assert len(native_calls) == 2
    assert native_calls[1]["resolution"] == "2160,3840"
    assert native_calls[1]["fps"] == 60

    # 3. Optional --video triggers legacy fallback via audio_master.render_vertical_short()
    legacy_calls = []
    monkeypatch.setattr(
        build_video.audio_master,
        "render_vertical_short",
        lambda inp, out, **kw: (legacy_calls.append((inp, out, kw)), Path(out))[1],
    )
    build_video.main(["--short", "--video", "input.mp4", "--out", str(out_target)])
    assert len(legacy_calls) == 1
    assert legacy_calls[0][0] == "input.mp4"
    assert legacy_calls[0][2]["width"] == 1080
    assert legacy_calls[0][2]["height"] == 1920


def test_build_video_delivery_packaging_and_localization_wiring(tmp_path, monkeypatch):
    sub_calls = []
    pkg_calls = []

    def fake_sub_run(cmd, **kwargs):
        sub_calls.append((cmd, kwargs))
        assert "timeout" in kwargs and kwargs["timeout"] > 0
        return SimpleNamespace(returncode=0, stdout="", stderr="")

    def fake_package_release(out_dir, files, qc_json=None, meta=None, timeout=300):
        pkg_calls.append((Path(out_dir), [Path(f) for f in files], qc_json, timeout))
        assert timeout > 0
        return Path(out_dir)

    # Create fake deliverable file
    sample_deliverable = tmp_path / "sample.srt"
    sample_deliverable.write_text("1\n00:00:00,000 --> 00:00:01,000\nhello\n", encoding="utf-8")
    out_pkg = tmp_path / "release_pkg"

    monkeypatch.setattr(build_video.subprocess, "run", fake_sub_run)
    monkeypatch.setattr(build_video.audio_master, "package_release", fake_package_release)

    result = build_video.run_delivery_packaging(
        out_pkg,
        files=[sample_deliverable],
        run_localization=True,
        verify_vp9_video="master.mp4",
        repo_root=REPO_ROOT,
        timeout=120,
    )
    assert result == out_pkg
    # scripts/localization_and_publish.py exists in repo -> invoked with explicit timeout=
    assert len(sub_calls) == 1
    loc_cmd, loc_kw = sub_calls[0]
    assert any(str(tok).endswith("localization_and_publish.py") for tok in loc_cmd)
    assert "--export-en-captions" in loc_cmd
    assert "--validate-kit" in loc_cmd
    assert "--verify-vp9" in loc_cmd and "master.mp4" in loc_cmd
    assert loc_kw["timeout"] == 120

    # package_delivery.py wired via audio_master.package_release with explicit timeout=
    assert len(pkg_calls) == 1
    assert pkg_calls[0][0] == out_pkg
    assert pkg_calls[0][1] == [sample_deliverable]
    assert pkg_calls[0][3] == 120


# ---------------------------------------------------------------------------
# 5. qc_local.py Deterministic 100/100 Quality Score Gate
# ---------------------------------------------------------------------------

def test_qc_local_quality_score_gate_100_pass_and_nonzero_fail(tmp_path, monkeypatch):
    # Weights must sum strictly to 100
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100
    assert "tests/test_cli_security_qc_gate.py" in qc_local.ALL_ROOT_TEST_SUITES

    # 1. All checks passing -> score == 100, passed == True
    ok_checks = [
        {"name": k, "ok": True, "detail": "ok"}
        for k in qc_local.QUALITY_WEIGHTS
    ]
    pass_report = qc_local.compute_quality_score(ok_checks)
    assert pass_report["score"] == 100
    assert pass_report["max_score"] == 100
    assert pass_report["passed"] is True
    formatted = qc_local.format_quality_score_report(pass_report)
    assert "QUALITY GATE SCORE: 100/100 (PASS)" in formatted

    # 2. Any single check failing -> score < 100, passed == False
    degraded = [
        {"name": k, "ok": (k != "retention_pacing"), "detail": "violation"}
        for k in qc_local.QUALITY_WEIGHTS
    ]
    fail_report = qc_local.compute_quality_score(degraded)
    assert fail_report["score"] == 80
    assert fail_report["passed"] is False

    # 3. Retention pacing AST check catches static wait > ceiling
    bad_shot = tmp_path / "shots99_bad.py"
    bad_shot.write_text("class SBad:\n    def construct(self):\n        self.wait(6.5)\n", encoding="utf-8")
    pacing_bad = qc_local.check_retention_pacing(repo_root=tmp_path)
    assert pacing_bad["ok"] is False
    assert any("6.5" in v for v in pacing_bad["violations"])

    good_dir = tmp_path / "good_shots"
    good_dir.mkdir()
    (good_dir / "shots01_ok.py").write_text("class SOk:\n    def construct(self):\n        self.wait(0.8)\n", encoding="utf-8")
    pacing_good = qc_local.check_retention_pacing(repo_root=good_dir)
    assert pacing_good["ok"] is True

    # 4. main() exits 0 at score == 100 and writes --score-json
    score_json = tmp_path / "qc_score.json"
    monkeypatch.setattr(qc_local, "evaluate_quality_gate", lambda **_kw: pass_report)
    qc_local.main(["--score-json", str(score_json)])
    assert score_json.is_file()
    assert json.loads(score_json.read_text(encoding="utf-8"))["score"] == 100

    # 5. main() exits non-zero whenever score < 100
    monkeypatch.setattr(qc_local, "evaluate_quality_gate", lambda **_kw: fail_report)
    with pytest.raises(SystemExit) as exc_info:
        qc_local.main([])
    assert exc_info.value.code != 0


# ---------------------------------------------------------------------------
# 6. Import-Time Filesystem I/O Isolation
# ---------------------------------------------------------------------------

def test_zero_import_time_filesystem_io(monkeypatch):
    """Importing `realmedia`, `components.realmedia`, and `template/scripts/qc.py`
    MUST perform zero mkdir() or filesystem write calls at import time."""
    io_events = []

    def forbidden_mkdir(self, *args, **kwargs):
        io_events.append(("Path.mkdir", str(self)))
        raise AssertionError(f"Import-time Path.mkdir() called on {self}")

    def forbidden_os_mkdir(path, *args, **kwargs):
        io_events.append(("os.mkdir", str(path)))
        raise AssertionError(f"Import-time os.mkdir() called on {path}")

    def forbidden_os_makedirs(name, *args, **kwargs):
        io_events.append(("os.makedirs", str(name)))
        raise AssertionError(f"Import-time os.makedirs() called on {name}")

    orig_open = builtins.open

    def guarded_open(file, mode="r", *args, **kwargs):
        if any(flag in str(mode) for flag in ("w", "a", "x", "+")):
            io_events.append(("open", str(file), str(mode)))
            raise AssertionError(f"Import-time write open() called on {file!r} (mode={mode!r})")
        return orig_open(file, mode, *args, **kwargs)

    # Clear target modules so they are freshly imported under the I/O guard
    saved_modules = {}
    for mod_name in ("realmedia", "components.realmedia", "_wave4b_template_qc"):
        if mod_name in sys.modules:
            saved_modules[mod_name] = sys.modules.pop(mod_name)

    monkeypatch.setattr(Path, "mkdir", forbidden_mkdir)
    monkeypatch.setattr(os, "mkdir", forbidden_os_mkdir)
    monkeypatch.setattr(os, "makedirs", forbidden_os_makedirs)
    monkeypatch.setattr(builtins, "open", guarded_open)

    try:
        rm = importlib.import_module("pipeline.realmedia")
        assert hasattr(rm, "GRADED")

        crm = importlib.import_module("components.realmedia")
        assert crm.GRADED == rm.GRADED

        spec = importlib.util.spec_from_file_location(
            "_wave4b_template_qc", str(TEMPLATE_SCRIPTS / "qc.py")
        )
        assert spec is not None and spec.loader is not None
        qc_mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(qc_mod)
        assert hasattr(qc_mod, "flash_screen")
    finally:
        sys.modules.pop("_wave4b_template_qc", None)
        for mod_name, mod_obj in saved_modules.items():
            sys.modules[mod_name] = mod_obj

    assert io_events == [], f"Unexpected import-time filesystem I/O detected: {io_events}"
