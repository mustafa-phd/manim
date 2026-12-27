#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.captions``.

Preserves all Arabic SRT/WebVTT caption generation and Netflix Arabic validation CLI flags.
"""
from __future__ import annotations

import sys

from pipeline import captions as _impl
from pipeline.captions import *  # noqa: F401,F403

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
