#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.align``.

Preserves all forced-alignment CLI flags and helper exports without duplicating code.
"""
from __future__ import annotations

import sys

from pipeline import align as _impl
from pipeline.align import *  # noqa: F401,F403

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
