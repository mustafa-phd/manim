"""Shared building blocks & canonical subprocess/ffprobe/IO helpers for the Arabic Manim pipeline.

Pure-stdlib helpers (`run_subprocess`, `run`, `probe_media`, `probe`, `_safe_ffmpeg_io_path`,
`_atomic_write_text`, `_atomic_copy_file`) load with zero eager `manim` imports so headless
QC/tooling stays fast; Manim-backed `components.*` symbols are resolved lazily via PEP 562.
"""
from __future__ import annotations

import importlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from collections.abc import Sequence
from pathlib import Path

DEFAULT_FFPROBE_TIMEOUT = 30.0
DEFAULT_FFMPEG_TIMEOUT = 300.0


def _safe_ffmpeg_io_path(path: str | Path, label: str = "path") -> str:
    """Reject ASCII control characters and guard leading-hyphen paths against FFmpeg flag injection."""
    raw = str(path)
    if not raw or not raw.strip():
        raise ValueError(f"Empty {label}: {path!r}")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe {label} {raw!r}: ASCII control characters are forbidden")
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def run_subprocess(
    cmd: Sequence[object],
    *,
    check: bool = True,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    stderr_tail: int = 1800,
) -> subprocess.CompletedProcess[str]:
    """Run an external command with mandatory timeout enforcement and formatted failure diagnostics."""
    proc = subprocess.run(
        [str(c) for c in cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and proc.returncode:
        tail = (proc.stderr or "")[-stderr_tail:]
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{tail}")
    return proc


def run(
    cmd: Sequence[object],
    check: bool = True,
    timeout: float = DEFAULT_FFMPEG_TIMEOUT,
    stderr_tail: int = 1800,
) -> subprocess.CompletedProcess[str]:
    """Canonical bounded subprocess runner shared across `pipeline.finalize` and `pipeline.qc_core`."""
    return run_subprocess(cmd, check=check, timeout=timeout, stderr_tail=stderr_tail)


def probe_media(path: str | Path, timeout: float = DEFAULT_FFPROBE_TIMEOUT) -> dict[str, object]:
    """Run a SINGLE consolidated `ffprobe` call returning format and video/audio stream metadata."""
    out = run(
        [
            "ffprobe", "-v", "error",
            "-show_format", "-show_streams",
            "-of", "json",
            "-i", _safe_ffmpeg_io_path(path, label="probe path"),
        ],
        timeout=timeout,
    ).stdout
    payload = json.loads(out or "{}")
    streams = payload.get("streams") or []
    fmt = payload.get("format") or {}
    video_stream = next((s for s in streams if s.get("codec_type") == "video"), None)
    audio_stream = next((s for s in streams if s.get("codec_type") == "audio"), None)
    dur_raw = fmt.get("duration") or (video_stream or {}).get("duration") or (audio_stream or {}).get("duration")
    return {
        "format": fmt,
        "streams": streams,
        "video": video_stream,
        "audio": audio_stream,
        "duration": float(dur_raw) if dur_raw is not None else 0.0,
    }


def probe(
    path: str | Path,
    stream: str | None = None,
    fields: str | None = None,
    timeout: float = DEFAULT_FFPROBE_TIMEOUT,
):
    """Canonical ffprobe helper supporting both `(fmt, video, audio)` (when `stream is None`)
    and single-stream dict lookup (when `stream` is `'v:0'`, `'a:0'`, etc.)."""
    info = probe_media(path, timeout=timeout)
    if stream is None:
        return info["format"], info["video"] or {}, info["audio"] or {}
    if stream.startswith("v"):
        st = info["video"]
    elif stream.startswith("a"):
        st = info["audio"]
    else:
        st = (info["streams"] or [None])[0]  # type: ignore[index]
    if not isinstance(st, dict):
        raise RuntimeError(f"Stream {stream!r} not found in {path}")
    return st


def _atomic_write_text(path: str | Path, content: str, encoding: str = "utf-8") -> Path:
    """Atomically write text via same-directory temp file + `os.replace`."""
    dest = Path(path)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", encoding=encoding, dir=str(dest.parent),
            prefix=f".{dest.name}.", suffix=".tmp", delete=False,
        ) as fh:
            fh.write(content)
            fh.flush()
            os.fsync(fh.fileno())
            tmp_path = Path(fh.name)
        os.replace(tmp_path, dest)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dest


def _atomic_copy_file(src: str | Path, dst: str | Path) -> Path:
    """Atomically copy `src` to `dst` via same-directory temp file + `os.replace`."""
    src_p, dst_p = Path(src), Path(dst)
    if src_p.resolve() == dst_p.resolve():
        return dst_p
    dst_p.parent.mkdir(parents=True, exist_ok=True)
    tmp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="wb", dir=str(dst_p.parent),
            prefix=f".{dst_p.name}.", suffix=".tmp", delete=False,
        ) as fh:
            tmp_path = Path(fh.name)
        shutil.copy2(src_p, tmp_path)
        os.replace(tmp_path, dst_p)
        tmp_path = None
    finally:
        if tmp_path is not None:
            tmp_path.unlink(missing_ok=True)
    return dst_p


_LAZY_EXPORTS: dict[str, str] = {
    **{
        k: "components.badges"
        for k in (
            "CORAL", "FA", "GOLD", "GREEN", "SKY", "TEAL", "VIOLET",
            "_flatten", "arabic_question", "badge_clear", "big", "bignum",
            "bottom_note", "deep_icon", "divider", "headline", "icon",
            "icon_divider", "label_plate", "num", "pct_mark", "pct_num",
            "pill", "qmark", "secondary_lines", "status_chip",
        )
    },
    "decree_card": "components.cards",
    **{
        k: "components.charts"
        for k in ("rtl_column_sweep", "rtl_counter", "rtl_hbar_sweep", "rtl_ring_sweep", "rtl_waffle_grid")
    },
    "load_cue_times": "components.sync",
    "load_icon": "components.icons",
    **{
        k: "components.layout"
        for k in (
            "HEADLINE_MAX_WIDTH", "LOGO_SVG", "WordCuedScene", "_rasterize_logo_png",
            "clamp_safe", "clear_of", "converge_arrow", "crossfade_plate", "ensure_logo",
            "fit", "header", "reveal_text", "rtl_row", "store_shot", "transition_plate",
        )
    },
    "INDIGO_RGB": "components.plates",
    "make_photo_card": "components.plates",
    **{
        k: "components.three_d"
        for k in (
            "bar_chart_3d", "building_tower_3d", "frame_3d_safe",
            "institutional_plaque_3d", "orbital_network_3d", "radial_gauge_3d",
        )
    },
}


def __getattr__(name: str):
    mod_name = _LAZY_EXPORTS.get(name)
    if mod_name is not None:
        val = getattr(importlib.import_module(mod_name), name)
        globals()[name] = val
        return val
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = sorted({
    "DEFAULT_FFMPEG_TIMEOUT",
    "DEFAULT_FFPROBE_TIMEOUT",
    "_atomic_copy_file",
    "_atomic_write_text",
    "_safe_ffmpeg_io_path",
    "probe",
    "probe_media",
    "run",
    "run_subprocess",
    *_LAZY_EXPORTS,
})
