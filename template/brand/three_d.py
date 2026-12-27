"""Thin headless-safe delegation wrapper for 3D Manim components.

Delegates all 3D visual builders lazily to ``components.three_d`` so importing
this module in headless test environments never eagerly imports Manim.
"""
from __future__ import annotations

import importlib.util
import math
from pathlib import Path

from components.tokens import C, SIZE

MIN_FONT_SIZE = SIZE.minimum
_DEFAULT_3D_PALETTE = tuple(C.DATA[:5])
_REPO_COMPONENTS_THREE_D = Path(__file__).resolve().parent.parent.parent / "components" / "three_d.py"


def _numeric_label(value: str, font_size: int, color: str, is_percent: bool = False):
    """Build a BiDi-immune percentage or numeric readout in strict Noto Kufi Arabic."""
    safe_pt = max(MIN_FONT_SIZE, int(font_size))
    if is_percent:
        try:
            from .components import pct_num
        except ImportError:
            from components import pct_num
        return pct_num(str(value), font_size=safe_pt, color=color, mark_color=color)
    from arabic_text import ar

    return ar(str(value), size=safe_pt, color=color, allow_latin=True)


def _canonical_three_d():
    try:
        import components.three_d as _c3d

        return _c3d
    except ModuleNotFoundError:
        spec = importlib.util.spec_from_file_location("components.three_d", _REPO_COMPONENTS_THREE_D)
        assert spec is not None and spec.loader is not None
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        return mod


def frame_3d_safe(*args, **kwargs):
    return _canonical_three_d().frame_3d_safe(*args, **kwargs)


def bar_chart_3d(*args, **kwargs):
    return _canonical_three_d().bar_chart_3d(*args, **kwargs)


column_chart_3d = bar_chart_3d


def radial_gauge_3d(*args, **kwargs):
    return _canonical_three_d().radial_gauge_3d(*args, **kwargs)


arc_gauge_3d = radial_gauge_3d


def orbital_network_3d(*args, **kwargs):
    return _canonical_three_d().orbital_network_3d(*args, **kwargs)


def institutional_plaque_3d(*args, **kwargs):
    return _canonical_three_d().institutional_plaque_3d(*args, **kwargs)


def building_tower_3d(*args, **kwargs):
    return _canonical_three_d().building_tower_3d(*args, **kwargs)


def configure_3d_camera(scene, phi_deg: float = 65.0, theta_deg: float = -45.0, zoom: float = 1.0):
    """Configure a Manim ``ThreeDScene`` camera orientation using clean institutional framing."""
    if hasattr(scene, "set_camera_orientation"):
        scene.set_camera_orientation(
            phi=math.radians(float(phi_deg)),
            theta=math.radians(float(theta_deg)),
            zoom=float(zoom),
        )
    return scene


__all__ = [
    "configure_3d_camera",
    "frame_3d_safe",
    "bar_chart_3d",
    "column_chart_3d",
    "radial_gauge_3d",
    "arc_gauge_3d",
    "orbital_network_3d",
    "institutional_plaque_3d",
    "building_tower_3d",
]
