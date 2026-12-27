#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.finalize``.

Preserves all CLI flags (including ``--profile youtube-8k60``, ``--profile facebook-1080p60``,
``--voice-pcm``, and ``--tts-mastering``) and exit codes without duplicating code.
"""
from __future__ import annotations

import sys

from pipeline import finalize as _impl
from pipeline.finalize import *  # noqa: F401,F403

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
