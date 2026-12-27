#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.qc_core`` MP4 container atom inspection."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from pipeline.qc_core import (
    _ELST_CONTAINERS,
    _has_box_in_containers,
    inspect_mp4,
    inspect_mp4_stream,
    iter_boxes,
)

__all__ = [
    "_ELST_CONTAINERS",
    "_has_box_in_containers",
    "inspect_mp4",
    "inspect_mp4_stream",
    "iter_boxes",
]


def main(argv: list[str] | None = None) -> int:
    args = sys.argv[1:] if argv is None else list(argv)
    if not args:
        print("Usage: mp4_atoms.py <file.mp4>", file=sys.stderr)
        return 2
    print(json.dumps(inspect_mp4(Path(args[0])), indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
