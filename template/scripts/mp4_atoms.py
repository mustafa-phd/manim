"""Streaming, seekable ISO BMFF / MP4 / QuickTime box (atom) inspector.

Traverses box headers with O(1) memory using file seeks and 8/16-byte header reads,
supporting 32-bit sizes, 64-bit ``largesize`` (size == 1), and EOF boxes (size == 0).
Never loads ``mdat`` media payloads into RAM, making it safe for multi-GB 4K60 renders.
"""
from __future__ import annotations

import os
import struct
from collections.abc import Iterator
from pathlib import Path
from typing import BinaryIO

_HEADER_STRUCT = struct.Struct(">I4s")
_LARGE_SIZE_STRUCT = struct.Struct(">Q")

# Container boxes that must be descended into to find edit-list (`elst`) atoms.
_ELST_CONTAINERS = frozenset({b"moov", b"trak", b"edts"})


def iter_boxes(fh: BinaryIO, start: int = 0, end: int | None = None) -> Iterator[tuple[bytes, int, int, int]]:
    """Yield ``(box_type, box_start, data_start, box_end)`` for sibling boxes in ``[start, end)``.

    Uses bounded header reads (8 or 16 bytes) and seeks directly over box payloads.
    """
    if end is None:
        fh.seek(0, os.SEEK_END)
        end = fh.tell()

    pos = start
    while pos + 8 <= end:
        fh.seek(pos)
        hdr = fh.read(8)
        if len(hdr) < 8:
            break
        size, box_type = _HEADER_STRUCT.unpack(hdr)
        header_size = 8

        if size == 1:
            if pos + 16 > end:
                break
            ext = fh.read(8)
            if len(ext) < 8:
                break
            (size,) = _LARGE_SIZE_STRUCT.unpack(ext)
            header_size = 16
        elif size == 0:
            size = end - pos

        if size < header_size:
            break

        box_end = min(pos + size, end)
        yield box_type, pos, pos + header_size, box_end

        if box_end <= pos:
            break
        pos = box_end


def _has_box_in_containers(
    fh: BinaryIO,
    target: bytes,
    containers: frozenset[bytes],
    start: int,
    end: int,
    max_depth: int = 8,
) -> bool:
    if max_depth <= 0:
        return False
    for box_type, _box_start, data_start, box_end in iter_boxes(fh, start, end):
        if box_type == target:
            return True
        if box_type in containers:
            if _has_box_in_containers(fh, target, containers, data_start, box_end, max_depth - 1):
                return True
    return False


def inspect_mp4_stream(fh: BinaryIO) -> dict:
    """Inspect an open seekable binary stream for ``moov``/``mdat`` ordering and ``elst`` atoms."""
    fh.seek(0, os.SEEK_END)
    file_size = fh.tell()

    moov_offset: int | None = None
    mdat_offset: int | None = None
    edit_list = False
    top_level_boxes: list[str] = []

    for box_type, box_start, data_start, box_end in iter_boxes(fh, 0, file_size):
        top_level_boxes.append(box_type.decode("latin-1", errors="replace"))
        if box_type == b"moov":
            if moov_offset is None:
                moov_offset = box_start
            if not edit_list:
                edit_list = _has_box_in_containers(fh, b"elst", _ELST_CONTAINERS, data_start, box_end)
        elif box_type == b"mdat":
            if mdat_offset is None:
                mdat_offset = box_start

    fast_start = moov_offset is not None and mdat_offset is not None and moov_offset < mdat_offset
    return {
        "edit_list": edit_list,
        "fast_start": fast_start,
        "moov_offset": moov_offset,
        "mdat_offset": mdat_offset,
        "top_level_boxes": top_level_boxes,
    }


def inspect_mp4(path: str | Path) -> dict:
    """Inspect an MP4/MOV file on disk using streaming seeks without reading ``mdat`` into RAM."""
    with open(path, "rb") as fh:
        return inspect_mp4_stream(fh)
