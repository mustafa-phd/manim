"""Reusable, parameterized Manim CE 0.22 component library for Arabic RTL explainers.

PEP 562 lazy package initializer: importing `components` or lightweight leaf
submodules (`components.tokens`, `components.icons`, `components.cues`) NEVER
eagerly imports `manim` or `numpy`.
"""
from __future__ import annotations

import importlib

_EXPORT_MAP: dict[str, tuple[str, str]] = {
    # tokens
    "C": ("components.tokens", "C"),
    # layout
    "mark_lint_ignore": ("components.layout", "mark_lint_ignore"),
    "v_divider": ("components.layout", "v_divider"),
    "h_divider": ("components.layout", "h_divider"),
    "accent_rule": ("components.layout", "accent_rule"),
    "editorial_line": ("components.layout", "editorial_line"),
    "bottom_strip": ("components.layout", "bottom_strip"),
    # sync
    "ShotScene": ("components.sync", "ShotScene"),
}

_SUBMODULES = frozenset({
    "arabic",
    "badges",
    "cards",
    "charts",
    "cues",
    "icons",
    "layout",
    "plates",
    "realmedia",
    "shot_helpers",
    "sync",
    "three_d",
    "tokens",
})

__all__ = sorted(_EXPORT_MAP)


def __getattr__(name: str):
    if name in _EXPORT_MAP:
        mod_name, attr_name = _EXPORT_MAP[name]
        mod = importlib.import_module(mod_name)
        val = getattr(mod, attr_name)
        globals()[name] = val
        return val
    if name in _SUBMODULES:
        mod = importlib.import_module(f"components.{name}")
        globals()[name] = mod
        return mod
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted(set(globals()) | set(__all__) | set(_SUBMODULES))
