#!/usr/bin/env python3
"""Canonical sentence-to-word-timestamp alignment module (re-exporting ``pipeline.align``)."""
from __future__ import annotations

try:
    from pipeline.align import (
        align,
        anchor_chapter_windows,
        load_words,
        main,
        normalize,
        normalize_arabic_token,
    )
except ImportError:
    from align import (
        align,
        anchor_chapter_windows,
        load_words,
        main,
        normalize,
        normalize_arabic_token,
    )

__all__ = [
    "align",
    "anchor_chapter_windows",
    "load_words",
    "main",
    "normalize",
    "normalize_arabic_token",
]


if __name__ == "__main__":
    main()
