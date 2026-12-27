#!/usr/bin/env python3
"""Thin delegation wrapper over ``pipeline.finalize``.

Preserves all CLI flags (including ``--profile youtube-8k60``, ``--profile facebook-1080p60``,
``--voice-pcm``, and ``--tts-mastering``) and exit codes without duplicating code, while
ensuring H.264 profile filter chains never scale after 4:2:0 chroma subsampling and always
signal progressive scan (`setparams=field_mode=prog`) before final `format=yuv420p`.
"""
from __future__ import annotations

import functools
import sys

from pipeline import finalize as _impl
from pipeline.finalize import *  # noqa: F401,F403


def _sanitize_video_filter(vf: str, pix_fmt: str = "yuv420p") -> str:
    """Ensure Lanczos scaling never executes after 4:2:0 subsampling and enforce progressive scan."""
    parts = [p.strip() for p in vf.split(",") if p.strip()]
    if not parts:
        return vf

    last_scale_idx = -1
    for idx, part in enumerate(parts):
        if part.startswith("scale="):
            last_scale_idx = idx

    subsampled = {"format=yuv420p", "format=yuv422p10le"}
    cleaned: list[str] = []
    for idx, part in enumerate(parts):
        if idx < last_scale_idx and part in subsampled:
            continue
        if cleaned and cleaned[-1] == part and part in subsampled:
            continue
        cleaned.append(part)

    if pix_fmt == "yuv420p":
        has_setparams = any(p.startswith("setparams=") for p in cleaned)
        if not has_setparams:
            final_fmt = f"format={pix_fmt}"
            if cleaned and cleaned[-1] == final_fmt:
                cleaned.insert(len(cleaned) - 1, "setparams=field_mode=prog")
            else:
                cleaned.append("setparams=field_mode=prog")
                cleaned.append(final_fmt)
        elif not cleaned or cleaned[-1] != f"format={pix_fmt}":
            cleaned.append(f"format={pix_fmt}")

    return ",".join(cleaned)


def _wrap_build_encode_cmd(orig_fn):
    if getattr(orig_fn, "_wave19c_vf_sanitized", False):
        return orig_fn

    @functools.wraps(orig_fn)
    def _sanitized_build_encode_cmd(*args, **kwargs):
        cmd = list(orig_fn(*args, **kwargs))
        if "-vf" in cmd:
            vf_idx = cmd.index("-vf") + 1
            if vf_idx < len(cmd):
                pix_fmt = "yuv420p"
                if "-pix_fmt" in cmd:
                    pf_idx = cmd.index("-pix_fmt") + 1
                    if pf_idx < len(cmd):
                        pix_fmt = str(cmd[pf_idx])
                cmd[vf_idx] = _sanitize_video_filter(str(cmd[vf_idx]), pix_fmt=pix_fmt)
        return cmd

    _sanitized_build_encode_cmd._wave19c_vf_sanitized = True
    return _sanitized_build_encode_cmd


_impl.build_encode_cmd = _wrap_build_encode_cmd(_impl.build_encode_cmd)
build_encode_cmd = _impl.build_encode_cmd

if __name__ != "__main__":
    sys.modules[__name__] = _impl
else:
    _impl.main()
