"""Wave 8F regression tests: template subprocess timeouts, streaming deadlines,
FFmpeg filter escaping, concat quoting, CLI option delimiters, and cross-platform
portable Noto Kufi Arabic font resolution.
"""
from __future__ import annotations

import ast
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
BRAND_DIR = TEMPLATE_ROOT / "brand"

for p in (str(TEMPLATE_ROOT), str(SCRIPTS_DIR), str(BRAND_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import arabic_text  # noqa: E402
import brand  # noqa: E402
import finalize  # noqa: E402
import make_placeholder_voice  # noqa: E402
import package_delivery  # noqa: E402
import preflight  # noqa: E402
import qc  # noqa: E402
import short_captions  # noqa: E402
import theme  # noqa: E402


def _iter_template_py_files():
    for path in sorted(TEMPLATE_ROOT.rglob("*.py")):
        if "__pycache__" in path.parts or "tests" in path.parts:
            continue
        yield path


# ============================================================================
# 1. 100% Subprocess Timeout & No-shell=True AST Audit Across All of template/
# ============================================================================
def test_all_template_subprocess_calls_enforce_explicit_timeout_and_no_shell():
    checked_calls = 0
    for path in _iter_template_py_files():
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if not isinstance(node, ast.Call):
                continue
            func = node.func
            # Disallow os.system anywhere in template/
            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "os"
                and func.attr == "system"
            ):
                pytest.fail(f"{path}:{node.lineno} uses os.system()")

            if (
                isinstance(func, ast.Attribute)
                and isinstance(func.value, ast.Name)
                and func.value.id == "subprocess"
                and func.attr in {"run", "check_output", "check_call", "call", "Popen"}
            ):
                checked_calls += 1
                kw_map = {kw.arg: kw.value for kw in node.keywords if kw.arg is not None}
                # Never allow shell=True
                if "shell" in kw_map and isinstance(kw_map["shell"], ast.Constant):
                    assert kw_map["shell"].value is not True, f"{path}:{node.lineno} uses shell=True"
                if func.attr != "Popen":
                    assert "timeout" in kw_map, f"{path}:{node.lineno} subprocess.{func.attr}() missing explicit timeout="
    assert checked_calls >= 9, f"Expected >= 9 audited subprocess calls across template/, found {checked_calls}"


def test_behavioral_timeouts_propagated_across_scripts(monkeypatch):
    seen_timeouts: list[tuple[str, object]] = []

    def _fake_run(cmd, *args, **kwargs):
        seen_timeouts.append((cmd[0], kwargs.get("timeout")))
        return SimpleNamespace(returncode=0, stdout="1.25\n", stderr="")

    monkeypatch.setattr(make_placeholder_voice.subprocess, "run", _fake_run)
    assert make_placeholder_voice.dur("clip.wav") == pytest.approx(1.25)
    assert seen_timeouts[-1] == ("ffprobe", make_placeholder_voice.DEFAULT_FFPROBE_TIMEOUT)

    monkeypatch.setattr(finalize.subprocess, "run", _fake_run)
    finalize.run(["ffmpeg", "-version"])
    assert seen_timeouts[-1] == ("ffmpeg", finalize.DEFAULT_FFMPEG_TIMEOUT)

    def _fake_lead_run(cmd, *args, **kwargs):
        seen_timeouts.append(("lead_peak", kwargs.get("timeout")))
        return SimpleNamespace(returncode=0, stdout=b"\x00" * 16, stderr=b"")

    monkeypatch.setattr(finalize.subprocess, "run", _fake_lead_run)
    assert finalize.lead_peak("mix.wav", samples=4) == 0.0
    assert seen_timeouts[-1] == ("lead_peak", finalize.DEFAULT_FFPROBE_TIMEOUT)

    # package_delivery wraps TimeoutExpired into RuntimeError
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")

    def _timeout_run(*_a, **kw):
        raise subprocess.TimeoutExpired(cmd=["ffprobe"], timeout=kw.get("timeout", 1.0))

    monkeypatch.setattr(package_delivery.subprocess, "run", _timeout_run)
    with pytest.raises(RuntimeError, match="timed out"):
        package_delivery.media_facts("clip.mp4", timeout=1.5)


# ============================================================================
# 2. Streaming subprocess.Popen Wall-Clock Deadline in template/scripts/qc.py
# ============================================================================
def test_qc_stream_rgb24_frames_enforces_wall_clock_deadline_on_stalled_pipe(monkeypatch):
    r_fd, w_fd = os.pipe()
    r_file = os.fdopen(r_fd, "rb", buffering=0)
    killed = {"flag": False, "waited": False}

    class _StalledProc:
        def __init__(self):
            self.stdout = r_file

        def kill(self):
            killed["flag"] = True

        def wait(self, timeout=None):
            killed["waited"] = True
            return -9

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _StalledProc())

    t0 = time.monotonic()
    try:
        with pytest.raises(subprocess.TimeoutExpired):
            list(qc._stream_rgb24_frames("stalled.mp4", width=4, height=4, timeout=0.12))
    finally:
        os.close(w_fd)
    elapsed = time.monotonic() - t0
    assert killed["flag"] is True
    assert killed["waited"] is True
    assert elapsed < 2.0, f"Stalled streaming reader should abort near 0.12s, took {elapsed:.2f}s"


def test_qc_stream_rgb24_frames_enforces_deadline_on_non_fd_stream(monkeypatch):
    killed = {"flag": False}

    class _SlowBytesStream:
        def read(self, n):
            time.sleep(0.08)
            return b"\x00" * n

        def close(self):
            pass

    class _SlowProc:
        def __init__(self):
            self.stdout = _SlowBytesStream()

        def kill(self):
            killed["flag"] = True

        def wait(self, timeout=None):
            return 0

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _SlowProc())

    with pytest.raises(subprocess.TimeoutExpired):
        list(qc._stream_rgb24_frames("slow.mp4", width=2, height=2, timeout=0.05))
    assert killed["flag"] is True


def test_qc_stream_rgb24_frames_happy_path_via_real_pipe(monkeypatch):
    r_fd, w_fd = os.pipe()
    frame_bytes = 2 * 2 * 3
    payload = (b"\x10\x20\x30" * 4) + (b"\x40\x50\x60" * 4)
    os.write(w_fd, payload)
    os.close(w_fd)
    r_file = os.fdopen(r_fd, "rb", buffering=0)

    class _GoodProc:
        def __init__(self):
            self.stdout = r_file

        def kill(self):
            pytest.fail("kill() should not be called on healthy stream")

        def wait(self, timeout=None):
            assert timeout is not None and timeout > 0
            return 0

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _GoodProc())

    frames = list(qc._stream_rgb24_frames("ok.mp4", width=2, height=2, timeout=5.0))
    assert len(frames) == 2
    assert all(len(f) == frame_bytes for f in frames)


# ============================================================================
# 3. Strict FFmpeg Filter-Path Escaping in template/scripts/short_captions.py
# ============================================================================
def test_short_captions_ffmpeg_filter_path_escaping_all_metacharacters():
    raw = r"C:\dir:sub\it's[1],clip;final.srt"
    escaped = short_captions._escape_ffmpeg_path(raw)
    assert escaped == r"C\:\\dir\:sub\\it\'s\[1\]\,clip\;final.srt"
    assert short_captions.escape_ffmpeg_filter_path(raw) == escaped


@pytest.mark.parametrize(
    "bad_path",
    [
        "",
        "subs\x00.srt",
        "subs\n.srt",
        "subs\r.srt",
        "subs\t.srt",
        "subs\x1f.srt",
        "subs\x7f.srt",
    ],
)
def test_short_captions_ffmpeg_filter_path_rejects_control_chars_and_empty(bad_path):
    with pytest.raises(ValueError):
        short_captions._escape_ffmpeg_path(bad_path)
    with pytest.raises(ValueError):
        short_captions.build_burn_captions_cmd("in.mp4", bad_path, "out.mp4")


def test_short_captions_guards_leading_hyphen_io_paths():
    cmd = short_captions.build_burn_captions_cmd("-input.mp4", "dir:1/sub's[0],a;b.srt", "-output.mp4")
    assert cmd[cmd.index("-i") + 1] == "./-input.mp4"
    assert cmd[-1] == "./-output.mp4"
    vf = cmd[cmd.index("-vf") + 1]
    assert r"dir\:1/sub\'s\[0\]\,a\;b.srt" in vf

    with pytest.raises(ValueError):
        short_captions.build_burn_captions_cmd("in\n.mp4", "subs.srt", "out.mp4")
    with pytest.raises(ValueError):
        short_captions.build_burn_captions_cmd("in.mp4", "subs.srt", "out\x7f.mp4")


# ============================================================================
# 4. FFmpeg Concat Demuxer Quoting & CLI -- Delimiters
# ============================================================================
def test_make_placeholder_voice_concat_quoting_and_control_char_rejection():
    assert make_placeholder_voice.format_concat_entry("/tmp/clip0.wav") == "file '/tmp/clip0.wav'\n"
    assert (
        make_placeholder_voice.format_concat_entry("/tmp/o'reilly's_clip.wav")
        == "file '/tmp/o'\\''reilly'\\''s_clip.wav'\n"
    )
    for bad in ("", "clip\nfile '/etc/passwd'", "clip\r.wav", "clip\x00.wav", "clip\x7f.wav"):
        with pytest.raises(ValueError):
            make_placeholder_voice.format_concat_entry(bad)


def test_cli_option_delimiters_and_leading_hyphen_protection(monkeypatch):
    # espeak-ng puts -- right before user narration text and guards leading-hyphen wav path
    cmd = make_placeholder_voice.build_espeak_cmd("-v evil --stdout", "-raw0.wav", speed=140)
    assert cmd[-2:] == ["--", "-v evil --stdout"]
    assert cmd[cmd.index("-w") + 1] == "./-raw0.wav"

    # finalize.py guards leading-hyphen paths in build_mix_cmd and build_normalise_pass2_cmd
    mix_cmd = finalize.build_mix_cmd("-voice.wav", [{"file": "-sfx.wav", "t": 0.5, "gain_db": -6}], "-bed.wav", -20.0, 5.0, "-mix.wav")
    assert "./-voice.wav" in mix_cmd
    assert "./-sfx.wav" in mix_cmd
    assert "./-bed.wav" in mix_cmd
    assert mix_cmd[-1] == "./-mix.wav"

    norm_cmd = finalize.build_normalise_pass2_cmd(
        "-src.wav",
        "-dst.wav",
        -14.0,
        -1.0,
        {"input_i": -16, "input_tp": -2, "input_lra": 5, "input_thresh": -26, "target_offset": 0.1},
    )
    assert norm_cmd[norm_cmd.index("-i") + 1] == "./-src.wav"
    assert norm_cmd[-1] == "./-dst.wav"

    # package_delivery.py passes -i ./-evil.mp4 to ffprobe
    captured = {}
    monkeypatch.setattr(shutil, "which", lambda _cmd: "/usr/bin/ffprobe")

    def _capture_ffprobe(cmd, *a, **kw):
        captured["cmd"] = cmd
        captured["timeout"] = kw.get("timeout")
        return SimpleNamespace(returncode=0, stdout=json.dumps({"streams": [{"codec_type": "video"}], "format": {"duration": "3.0"}}))

    monkeypatch.setattr(package_delivery.subprocess, "run", _capture_ffprobe)
    facts = package_delivery.media_facts("-clip.mp4")
    assert facts is not None
    assert captured["cmd"][-2:] == ["-i", "./-clip.mp4"]
    assert captured["timeout"] == package_delivery.DEFAULT_FFPROBE_TIMEOUT

    with pytest.raises(ValueError):
        package_delivery.media_facts("bad\x00.mp4")
    with pytest.raises(ValueError):
        qc._safe_ffmpeg_io_path("bad\n.mp4")
    with pytest.raises(ValueError):
        finalize._safe_ffmpeg_io_path("bad\x7f.mp4")


# ============================================================================
# 5. Cross-Platform Portable Font Path Resolution (Strict Noto Kufi Arabic)
# ============================================================================
def test_resolve_kufi_font_path_env_overrides_and_strict_enforcement(tmp_path):
    valid_font = tmp_path / "NotoKufiArabic-Bold.ttf"
    valid_font.write_bytes(b"fake-ttf")

    # Explicit MANIM_KUFI_FONT_PATH override
    resolved = theme.resolve_kufi_font_path(
        weight="Bold",
        env={"MANIM_KUFI_FONT_PATH": str(valid_font)},
        which_fn=lambda _c: None,
    )
    assert resolved == str(valid_font)

    # Secondary env var NOTO_KUFI_ARABIC_FONT_PATH
    resolved2 = arabic_text.resolve_kufi_font_path(
        weight="Bold",
        env={"NOTO_KUFI_ARABIC_FONT_PATH": str(valid_font)},
        which_fn=lambda _c: None,
    )
    assert resolved2 == str(valid_font)
    assert brand.resolve_kufi_font_path is brand.theme.resolve_kufi_font_path
    assert Path(brand.resolve_kufi_font_path.__code__.co_filename).resolve() == Path(theme.__file__).resolve()

    # MANIM_FONT_DIR override
    resolved_dir = theme.resolve_kufi_font_path(
        weight="Bold",
        env={"MANIM_FONT_DIR": str(tmp_path)},
        platform_name="linux",
        home=tmp_path / "empty_home",
        which_fn=lambda _c: None,
    )
    assert resolved_dir == str(valid_font)

    # Reject non-Noto-Kufi-Arabic font file in env override (zero fallback)
    bad_font = tmp_path / "DejaVuSans-Bold.ttf"
    bad_font.write_bytes(b"fake-ttf")
    with pytest.raises(ValueError, match="Noto Kufi Arabic"):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": str(bad_font)},
            which_fn=lambda _c: None,
        )

    # Reject missing env override path
    with pytest.raises(FileNotFoundError):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": str(tmp_path / "NotoKufiArabic-Missing.ttf")},
            which_fn=lambda _c: None,
        )

    # Reject control characters in env override and invalid weight names
    with pytest.raises(ValueError):
        theme.resolve_kufi_font_path(
            weight="Bold",
            env={"MANIM_KUFI_FONT_PATH": f"{valid_font}\n"},
            which_fn=lambda _c: None,
        )
    with pytest.raises(ValueError):
        theme.resolve_kufi_font_path(weight="-Bold", env={}, which_fn=lambda _c: None)


def test_resolve_kufi_font_path_cross_platform_linux_macos_windows(tmp_path):
    # macOS (darwin): ~/Library/Fonts/NotoKufiArabic-Bold.ttf
    mac_home = tmp_path / "mac_home"
    mac_font = mac_home / "Library" / "Fonts" / "NotoKufiArabic-Bold.ttf"
    mac_font.parent.mkdir(parents=True)
    mac_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="darwin",
            home=mac_home,
            env={},
            which_fn=lambda _c: None,
        )
        == str(mac_font)
    )

    # Windows (win32): %LOCALAPPDATA%/Microsoft/Windows/Fonts/NotoKufiArabic-Bold.ttf
    win_local = tmp_path / "win_local"
    win_font = win_local / "Microsoft" / "Windows" / "Fonts" / "NotoKufiArabic-Bold.ttf"
    win_font.parent.mkdir(parents=True)
    win_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="win32",
            home=tmp_path / "win_home",
            env={"LOCALAPPDATA": str(win_local), "WINDIR": str(tmp_path / "empty_win")},
            which_fn=lambda _c: None,
        )
        == str(win_font)
    )

    # Linux (linux): $XDG_DATA_HOME/fonts/noto/NotoKufiArabic-Regular.otf
    xdg_home = tmp_path / "xdg"
    linux_font = xdg_home / "fonts" / "noto" / "NotoKufiArabic-Regular.otf"
    linux_font.parent.mkdir(parents=True)
    linux_font.write_bytes(b"fake")
    assert (
        theme.resolve_kufi_font_path(
            weight="Regular",
            platform_name="linux",
            home=tmp_path / "linux_home",
            env={"XDG_DATA_HOME": str(xdg_home)},
            which_fn=lambda _c: None,
        )
        == str(linux_font)
    )


def test_resolve_kufi_font_path_fc_match_delimiter_timeout_and_zero_fallback(tmp_path):
    kufi_ttf = tmp_path / "NotoKufiArabic-Bold.ttf"
    kufi_ttf.write_bytes(b"fake")
    dejavu_ttf = tmp_path / "DejaVuSans-Bold.ttf"
    dejavu_ttf.write_bytes(b"fake")

    seen = {}

    def _run_match(cmd, timeout=None):
        seen["cmd"] = cmd
        seen["timeout"] = timeout
        return SimpleNamespace(returncode=0, stdout=f"{kufi_ttf}\nNoto Kufi Arabic\n")

    resolved = theme.resolve_kufi_font_path(
        weight="Bold",
        platform_name="darwin",
        home=tmp_path / "no_fonts",
        env={},
        which_fn=lambda c: "/usr/bin/fc-match" if c == "fc-match" else None,
        run_fn=_run_match,
        timeout=9,
    )
    assert resolved == str(kufi_ttf)
    assert seen["cmd"] == ["fc-match", "-f", "%{file}\n%{family}", "--", "Noto Kufi Arabic:style=Bold"]
    assert seen["timeout"] == 9

    # fc-match returning DejaVu Sans must be strictly rejected (zero fallback!)
    def _run_fallback(cmd, timeout=None):
        return SimpleNamespace(returncode=0, stdout=f"{dejavu_ttf}\nDejaVu Sans\n")

    with pytest.raises(FileNotFoundError, match="Noto Kufi Arabic"):
        theme.resolve_kufi_font_path(
            weight="Bold",
            platform_name="darwin",
            home=tmp_path / "no_fonts",
            env={},
            which_fn=lambda c: "/usr/bin/fc-match" if c == "fc-match" else None,
            run_fn=_run_fallback,
        )


def test_preflight_portable_font_check_when_fc_list_missing(tmp_path, monkeypatch):
    valid_font = tmp_path / "NotoKufiArabic-Bold.ttf"
    valid_font.write_bytes(b"fake")
    monkeypatch.setenv("MANIM_KUFI_FONT_PATH", str(valid_font))

    chk_ok = preflight._check_noto_kufi_font(
        which_fn=lambda _c: None,
        run_fn=lambda _cmd: pytest.fail("fc-list should not run when unavailable"),
    )
    assert chk_ok["ok"] is True
    assert str(valid_font) in chk_ok["detail"]

    monkeypatch.delenv("MANIM_KUFI_FONT_PATH", raising=False)
    monkeypatch.setattr(theme, "resolve_kufi_font_path", lambda **_kw: (_ for _ in ()).throw(FileNotFoundError("not installed")))
    chk_fail = preflight._check_noto_kufi_font(
        which_fn=lambda _c: None,
        run_fn=lambda _cmd: pytest.fail("fc-list should not run when unavailable"),
    )
    assert chk_fail["ok"] is False
    assert "MANIM_KUFI_FONT_PATH" in chk_fail["fix"]
