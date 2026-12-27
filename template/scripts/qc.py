#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.qc_core``.

Preserves all single-pass QC inspection, WCAG 2.2 flash screening, and CLI flags/exit codes.
"""
from __future__ import annotations

import sys

from pipeline import qc_core as _impl
from pipeline.qc_core import *  # noqa: F401,F403

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
