"""Unit tests for streaming MP4 atom parsing, float32 WAV mastering, strict dBTP QC, and template/Makefile."""
from __future__ import annotations

import io
import re
import struct
import sys
from pathlib import Path

import pytest

TEMPLATE_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_DIR = TEMPLATE_ROOT / "scripts"
if str(SCRIPTS_DIR) not in sys.path:
    sys.path.insert(0, str(SCRIPTS_DIR))

import finalize
import mp4_atoms
import qc


def _box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


def _large_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4sQ", 1, box_type, 16 + len(payload)) + payload


def _eof_box(box_type: bytes, payload: bytes) -> bytes:
    return struct.pack(">I4s", 0, box_type) + payload


class _VirtualSparseStream:
    """Seekable binary stream simulating a multi-GB 4K60 MP4 file while tracking exact bytes read."""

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
    # Embed literal b"elst" inside mdat payload — must NOT trigger false-positive edit_list!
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
    """Simulate a 5 GiB 64-bit mdat box and prove inspect_mp4_stream reads only tiny headers."""
    ftyp = _box(b"ftyp", b"isom")
    moov = _box(b"moov", _box(b"trak", _box(b"mdia", b"\x00" * 8)))
    mdat_size = 5 * 1024**3  # 5 GiB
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
    # finalize.check_true_peak: strict <= ceiling (no +0.2 dBTP slack)
    assert finalize.check_true_peak(-1.0, -1.0) is True
    assert finalize.check_true_peak(-1.05, -1.0) is True
    assert finalize.check_true_peak(-0.99, -1.0) is False
    assert finalize.check_true_peak(-0.85, -1.0) is False

    # qc.evaluate_loudness: strict FAIL on any exceedance above ceiling
    ok_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -1.0}, "youtube")
    assert ok_issues == []

    exceed_issues = qc.evaluate_loudness({"lufs": -14.0, "true_peak": -0.95}, "youtube")
    assert len(exceed_issues) == 1
    assert exceed_issues[0][0] == "FAIL"
    assert "true peak" in exceed_issues[0][1].lower()

    atsc_exceed = qc.evaluate_loudness({"lufs": -24.0, "true_peak": -1.9}, "atsc")
    assert len(atsc_exceed) == 1
    assert atsc_exceed[0][0] == "FAIL"


def test_template_makefile_strict_qc_and_short_final_4k60():
    mk = (TEMPLATE_ROOT / "Makefile").read_text(encoding="utf-8")

    # Zero error-swallowing on qc.py (no leading '-' and no '|| true')
    for line in mk.splitlines():
        if "qc.py" in line:
            stripped = line.lstrip("\t ")
            assert not stripped.startswith("-"), f"QC exit code swallowed by leading '-': {line}"
            assert "|| true" not in line, f"QC exit code swallowed by '|| true': {line}"

    # Verify short-final target exists with 2160x3840 @ 60fps, short audio mastering, and strict QC
    assert "short-final:" in mk
    m = re.search(r"^short-final:\n((?:\t.*\n)+)", mk, flags=re.MULTILINE)
    assert m is not None
    recipe = m.group(1)
    assert "2160,3840" in recipe
    assert "--fps $(FPS)" in recipe
    assert "FPS      ?= 60" in mk
    assert "finalize.py" in recipe and "--standard short" in recipe
    assert "qc.py" in recipe and "--standard short" in recipe
