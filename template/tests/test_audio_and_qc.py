"""Domain unit tests for streaming MP4 atoms, audio mastering, WCAG flash screening, and qc_core pipe handling."""
from __future__ import annotations

import io
import json
import os
import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import finalize  # noqa: E402
import mp4_atoms  # noqa: E402
import qc  # noqa: E402


# ---------------------------------------------------------------------------
# 1. Streaming MP4 Atom Inspection (faststart, elst, 64-bit largesize, O(1) RAM)
# ---------------------------------------------------------------------------

def _box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def _large_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4sQ", 1, box_type, 16 + len(payload)) + payload


def _eof_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 0, box_type) + payload


class _VirtualSparseStream:
    """Seekable binary stream simulating a multi-GB MP4 file while tracking exact bytes read."""

    def __init__(self, segments: list[tuple[int, bytes]], total_size: int):
        self._segments = segments
        self._size = total_size
        self._pos = 0
        self.total_bytes_read = 0
        self.max_single_read = 0

    def seek(self, offset: int, whence: int = io.SEEK_SET) -> int:
        if whence == io.SEEK_SET:
            self._pos = offset
        elif whence == io.SEEK_CUR:
            self._pos += offset
        elif whence == io.SEEK_END:
            self._pos = self._size + offset
        return self._pos

    def tell(self) -> int:
        return self._pos

    def read(self, n: int = -1) -> bytes:
        if n < 0:
            raise AssertionError("Unbounded read() attempted on multi-GB MP4 stream!")
        if self._pos >= self._size:
            return b""
        n = min(n, self._size - self._pos)
        self.total_bytes_read += n
        self.max_single_read = max(self.max_single_read, n)
        out = bytearray(n)
        for seg_start, seg_data in self._segments:
            seg_end = seg_start + len(seg_data)
            ov_start = max(self._pos, seg_start)
            ov_end = min(self._pos + n, seg_end)
            if ov_start < ov_end:
                out[ov_start - self._pos : ov_end - self._pos] = seg_data[ov_start - seg_start : ov_end - seg_start]
        self._pos += n
        return bytes(out)


def test_mp4_moov_before_mdat_faststart(tmp_path):
    ftyp = _box(b"ftyp", b"isom\x00\x00\x02\x00isom")
    moov = _box(b"moov", _box(b"mvhd", b"\x00" * 16))
    mdat = _box(b"mdat", b"video-payload-with-elst-bytes-inside")
    p = tmp_path / "faststart.mp4"
    p.write_bytes(ftyp + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["moov_offset"] < res["mdat_offset"]
    assert qc.mp4_facts(p) == {"edit_list": False, "fast_start": True}


def test_mp4_mdat_before_moov_not_faststart(tmp_path):
    ftyp = _box(b"ftyp", b"isom\x00\x00\x02\x00")
    mdat = _box(b"mdat", b"\x00" * 64)
    moov = _box(b"moov", _box(b"mvhd", b"\x00" * 16))
    p = tmp_path / "slowstart.mp4"
    p.write_bytes(ftyp + mdat + moov)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is False
    assert res["mdat_offset"] < res["moov_offset"]
    assert res["edit_list"] is False


def test_mp4_detects_elst_inside_moov_trak_edts(tmp_path):
    elst = _box(b"elst", b"\x00" * 12)
    edts = _box(b"edts", elst)
    trak = _box(b"trak", edts)
    moov = _box(b"moov", trak)
    mdat = _box(b"mdat", b"\x00" * 32)
    p = tmp_path / "with_elst.mp4"
    p.write_bytes(_box(b"ftyp", b"isom") + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["edit_list"] is True
    assert res["fast_start"] is True


def test_mp4_64bit_largesize_and_eof_box(tmp_path):
    ftyp = _box(b"ftyp", b"isom")
    moov = _large_box(b"moov", _box(b"mvhd", b"\x00" * 16))
    mdat = _eof_box(b"mdat", b"\x01\x02\x03\x04")
    p = tmp_path / "large64.mp4"
    p.write_bytes(ftyp + moov + mdat)

    res = mp4_atoms.inspect_mp4(p)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["top_level_boxes"] == ["ftyp", "moov", "mdat"]


def test_mp4_streaming_does_not_load_multi_gb_file_into_ram():
    ftyp = _box(b"ftyp", b"isom")
    moov = _box(b"moov", _box(b"trak", _box(b"mdia", b"\x00" * 8)))
    mdat_size = 5 * 1024**3
    mdat_header = struct.pack(">I4sQ", 1, b"mdat", mdat_size)

    moov_pos = len(ftyp)
    mdat_pos = moov_pos + len(moov)
    total_size = mdat_pos + mdat_size

    stream = _VirtualSparseStream(
        segments=[(0, ftyp), (moov_pos, moov), (mdat_pos, mdat_header)],
        total_size=total_size,
    )
    res = mp4_atoms.inspect_mp4_stream(stream)
    assert res["fast_start"] is True
    assert res["edit_list"] is False
    assert res["mdat_offset"] == mdat_pos
    assert stream.total_bytes_read < 256
    assert stream.max_single_read <= 8


def test_no_read_bytes_in_finalize_or_qc():
    assert "read_bytes(" not in (SCRIPTS_DIR / "finalize.py").read_text(encoding="utf-8")
    assert "read_bytes(" not in (SCRIPTS_DIR / "qc.py").read_text(encoding="utf-8")


# ---------------------------------------------------------------------------
# 2. Float32 WAV Mastering, Strict True-Peak Ceiling & Template Makefile
# ---------------------------------------------------------------------------

def test_finalize_mix_and_normalise_use_float32_wav():
    mix_cmd = finalize.build_mix_cmd(
        voice="audio/narration.wav",
        sounds=[{"file": "sfx/pop.wav", "t": 1.25, "gain_db": -3}],
        music="audio/bed.wav",
        music_db=-26.0,
        dur=12.5,
        wav="mix.wav",
    )
    cmd_str = [str(x) for x in mix_cmd]
    assert "-c:a" in cmd_str
    assert cmd_str[cmd_str.index("-c:a") + 1] == "pcm_f32le"
    assert any("amix=inputs=3:normalize=0" in x for x in cmd_str)

    norm_cmd = finalize.build_normalise_pass2_cmd(
        src="mix.wav",
        dst="final.wav",
        lufs=-14.0,
        tp=-1.0,
        measured={
            "input_i": "-18.0",
            "input_tp": "-3.0",
            "input_lra": "6.0",
            "input_thresh": "-28.0",
            "target_offset": "0.5",
        },
    )
    norm_str = [str(x) for x in norm_cmd]
    assert "-c:a" in norm_str
    assert norm_str[norm_str.index("-c:a") + 1] == "pcm_f32le"


def test_strict_true_peak_ceiling_in_finalize_and_qc():
    assert finalize.check_true_peak(-1.0, -1.0) is True
    assert finalize.check_true_peak(-1.05, -1.0) is True
    assert finalize.check_true_peak(-0.99, -1.0) is False
    assert finalize.check_true_peak(-0.85, -1.0) is False

    ok_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -1.0}, "youtube")
    assert ok_issues == []

    exceed_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -0.95}, "youtube")
    assert len(exceed_issues) == 1
    assert exceed_issues[0][0] == "FAIL"
    assert "true peak" in exceed_issues[0][1].lower()

    atsc_exceed = qc.evaluate_loudness({"lufs": -24.0, "true_peak": -1.9}, "atsc")
    assert len(atsc_exceed) == 1
    assert atsc_exceed[0][0] == "FAIL"


def test_template_makefile_strict_qc_and_main_video_only():
    mk = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")

    for line in mk.splitlines():
        if "qc.py" in line:
            stripped = line.lstrip("\t ")
            assert not stripped.startswith("-"), f"QC exit code swallowed by leading '-': {line}"
            assert "|| true" not in line, f"QC exit code swallowed by '|| true': {line}"

    assert "FPS      ?= 60" in mk
    assert "final:" in mk
    assert "short:" not in mk
    assert "short-final:" not in mk
    assert "short-captions:" not in mk


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 2.3.1 Streaming RGB General + Saturated Red-Flash Detection
# ---------------------------------------------------------------------------

def _solid_rgb_frame(r: int, g: int, b: int, width: int = 20, height: int = 10) -> bytes:
    return bytes((r, g, b)) * (width * height)


def _patch_rgb_frame(
    bg_rgb: tuple[int, int, int],
    patch_rgb: tuple[int, int, int],
    patch_pixels: int,
    total_pixels: int = 200,
) -> bytes:
    return bytes(patch_rgb) * patch_pixels + bytes(bg_rgb) * (total_pixels - patch_pixels)


def test_flash_screener_safe_sequence():
    frames = (_solid_rgb_frame(18, 0, 43) for _ in range(24))
    res = qc.analyze_rgb_frames(frames, sample_fps=12)
    assert res["pass"] is True
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is True
    assert res["max_transitions_in_1s"] == 0
    assert res["frames_analyzed"] == 24


def test_flash_screener_detects_general_luminance_flash():
    seq = [
        _solid_rgb_frame(0, 0, 0) if i % 2 == 0 else _solid_rgb_frame(255, 255, 255)
        for i in range(12)
    ]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is False
    assert res["general_flash"]["pass"] is False
    assert res["general_flash"]["max_transitions_in_1s"] > 6
    assert res["red_flash"]["pass"] is True


def test_flash_screener_detects_isoluminant_saturated_red_flash():
    red = _solid_rgb_frame(255, 0, 0)
    iso_green = _solid_rgb_frame(0, 146, 0)
    seq = [red if i % 2 == 0 else iso_green for i in range(12)]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is False
    assert res["general_flash"]["pass"] is True
    assert res["red_flash"]["pass"] is False
    assert res["red_flash"]["max_transitions_in_1s"] > 6


def test_flash_screener_ignores_tiny_area_below_wcag_threshold():
    f_a = _patch_rgb_frame((18, 0, 43), (255, 0, 0), patch_pixels=2, total_pixels=200)
    f_b = _patch_rgb_frame((18, 0, 43), (0, 146, 0), patch_pixels=2, total_pixels=200)
    seq = [f_a if i % 2 == 0 else f_b for i in range(12)]
    res = qc.analyze_rgb_frames(iter(seq), sample_fps=12)
    assert res["pass"] is True
    assert res["red_flash"]["pass"] is True


def test_qc_main_fails_hard_on_saturated_red_flash(tmp_path, monkeypatch):
    dummy_mp4 = tmp_path / "strobe_red.mp4"
    dummy_mp4.write_bytes(b"")
    out_json = tmp_path / "qc.json"
    out_md = tmp_path / "QC_REPORT.md"

    monkeypatch.setattr(
        qc,
        "probe",
        lambda _p: (
            {"format_name": "mp4", "duration": "4.0", "size": "500000", "bit_rate": "1000000"},
            {
                "codec_name": "h264",
                "profile": "High",
                "pix_fmt": "yuv420p",
                "width": 1920,
                "height": 1080,
                "r_frame_rate": "60/1",
                "duration": "4.0",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
            },
            {"codec_name": "aac", "sample_rate": "48000", "channels": 2, "duration": "4.0"},
        ),
    )
    monkeypatch.setattr(qc, "mp4_facts", lambda _p: {"edit_list": False, "fast_start": True})
    monkeypatch.setattr(qc, "loudness", lambda _p: {"lufs": -14.0, "lra": 4.0, "true_peak": -1.5})
    monkeypatch.setattr(qc, "detectors", lambda *_a: ([], [], []))
    monkeypatch.setattr(qc, "opening_frame_uniform", lambda _p: False)
    monkeypatch.setattr(
        qc,
        "flash_screen",
        lambda _p: {
            "max_transitions_in_1s": 10,
            "at": 0.5,
            "limit": 6,
            "pass": False,
            "frames_analyzed": 48,
            "sample_fps": 12,
            "general_flash": {
                "max_transitions_in_1s": 0,
                "max_flashes_in_1s": 0.0,
                "at": 0.0,
                "limit_transitions": 6,
                "limit_flashes": 3.0,
                "pass": True,
            },
            "red_flash": {
                "max_transitions_in_1s": 10,
                "max_flashes_in_1s": 5.0,
                "at": 0.5,
                "limit_transitions": 6,
                "limit_flashes": 3.0,
                "pass": False,
            },
        },
    )
    monkeypatch.setattr(
        sys,
        "argv",
        ["qc.py", str(dummy_mp4), "--json", str(out_json), "--report", str(out_md)],
    )

    with pytest.raises(SystemExit) as exc:
        qc.main()
    assert exc.value.code == 1
    report = json.loads(out_json.read_text(encoding="utf-8"))
    assert report["status"] == "FAIL"
    assert any(f["level"] == "FAIL" and "saturated red flash" in f["text"] for f in report["findings"])


# ---------------------------------------------------------------------------
# 4. Streaming subprocess.Popen Deadlines & _drain_stderr Pipe Safety (qc_core)
# ---------------------------------------------------------------------------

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


def test_qc_stream_rgb24_frames_happy_path_via_real_pipe_without_stderr_attr(monkeypatch):
    r_fd, w_fd = os.pipe()
    frame_bytes = 2 * 2 * 3
    payload = (b"\x10\x20\x30" * 4) + (b"\x40\x50\x60" * 4)
    os.write(w_fd, payload)
    os.close(w_fd)
    r_file = os.fdopen(r_fd, "rb", buffering=0)

    class _GoodProcNoStderr:
        def __init__(self):
            self.stdout = r_file

        def kill(self):
            pytest.fail("kill() should not be called on healthy stream")

        def wait(self, timeout=None):
            assert timeout is not None and timeout > 0
            return 0

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _GoodProcNoStderr())

    frames = list(qc._stream_rgb24_frames("ok.mp4", width=2, height=2, timeout=5.0))
    assert len(frames) == 2
    assert all(len(f) == frame_bytes for f in frames)


def test_qc_stream_rgb24_frames_drains_stderr_and_surfaces_nonzero_exit(monkeypatch):
    """When ffmpeg exits non-zero, _drain_stderr collects stderr and surfaces it in RuntimeError."""
    class _FailingProc:
        def __init__(self):
            self.stdout = io.BytesIO(b"")
            self.stderr = io.BytesIO(b"Invalid data found when processing input\n")
            self.returncode = 1

        def kill(self):
            pass

        def wait(self, timeout=None):
            return self.returncode

    monkeypatch.setattr(qc.subprocess, "Popen", lambda *a, **kw: _FailingProc())

    with pytest.raises(RuntimeError, match="Invalid data found when processing input"):
        list(qc._stream_rgb24_frames("corrupt.mp4", width=2, height=2, timeout=5.0))
