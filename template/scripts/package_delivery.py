#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.package_delivery``.

Preserves all CLI flags, manifest/checksum generation, and exit codes without duplicating code.
"""
from __future__ import annotations

import sys

from pipeline import package_delivery as _impl
from pipeline.package_delivery import *  # noqa: F401,F403

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
