"""Ensure repository root precedes template/brand on sys.path and centralize dependency guards."""
import importlib
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import pytest

REPO_ROOT = str(Path(__file__).resolve().parent.parent)
EPISODE_DIR = str(Path(__file__).resolve().parent.parent / "videos" / "iraq-digital-govt")
for _p in (EPISODE_DIR, REPO_ROOT):
    if _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

_DEFAULT_FRAME_WIDTH = 16.0 * 8.0 / 9.0
_DEFAULT_FRAME_HEIGHT = 8.0


@lru_cache(maxsize=16)
def _has_module(mod_name: str) -> bool:
    try:
        importlib.import_module(mod_name)
        return True
    except Exception:
        return False


@lru_cache(maxsize=2)
def _has_raqm() -> bool:
    try:
        from PIL import features

        return bool(features.check("raqm"))
    except Exception:
        return False


@lru_cache(maxsize=2)
def _has_ffmpeg_libx265() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return proc.returncode == 0 and "libx265" in proc.stdout
    except Exception:
        return False


def pytest_configure(config):
    """Register centralized dependency markers used across root test suites."""
    config.addinivalue_line("markers", "requires_manim: skip test when manim is unavailable")
    config.addinivalue_line("markers", "requires_pil: skip test when Pillow (PIL) is unavailable")
    config.addinivalue_line("markers", "requires_raqm: skip test when Pillow libraqm shaping is unavailable")
    config.addinivalue_line("markers", "requires_numpy: skip test when NumPy is unavailable")
    config.addinivalue_line("markers", "requires_ffmpeg_libx265: skip test when ffmpeg+libx265 is unavailable")


def pytest_runtest_setup(item):
    """Enforce centralized dependency markers before running each test."""
    if item.get_closest_marker("requires_manim") and not _has_module("manim"):
        pytest.skip("manim required")
    if item.get_closest_marker("requires_pil") and not _has_module("PIL.Image"):
        pytest.skip("Pillow (PIL.Image) required")
    if item.get_closest_marker("requires_raqm") and not _has_raqm():
        pytest.skip("Pillow RAQM not available")
    if item.get_closest_marker("requires_numpy") and not _has_module("numpy"):
        pytest.skip("NumPy required")
    if item.get_closest_marker("requires_ffmpeg_libx265") and not _has_ffmpeg_libx265():
        pytest.skip("FFmpeg with libx265 required")


@pytest.fixture(scope="session")
def pil_image():
    """Return PIL.Image module or skip cleanly when Pillow is unavailable."""
    return pytest.importorskip("PIL.Image")


@pytest.fixture(scope="session")
def pil_draw():
    """Return PIL.ImageDraw module or skip cleanly when Pillow is unavailable."""
    return pytest.importorskip("PIL.ImageDraw")


@pytest.fixture(scope="session")
def np_mod():
    """Return numpy module or skip cleanly when NumPy is unavailable."""
    return pytest.importorskip("numpy")


@pytest.fixture(scope="session")
def manim_mod():
    """Return manim module or skip cleanly when Manim is unavailable."""
    return pytest.importorskip("manim")


@pytest.fixture(autouse=True)
def _restore_manim_frame_config():
    """Ensure global Manim frame_width/frame_height stay at canonical 16:9 across tests."""
    yield
    manim_module = sys.modules.get("manim")
    if manim_module is not None and hasattr(manim_module, "config"):
        manim_module.config.frame_width = _DEFAULT_FRAME_WIDTH
        manim_module.config.frame_height = _DEFAULT_FRAME_HEIGHT

