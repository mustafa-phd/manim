"""Ensure repository root precedes template/brand on sys.path for root pipeline tests."""
import sys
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


@pytest.fixture(autouse=True)
def _restore_manim_frame_config():
    """Prevent vertical 9:16 Shorts tests from leaking global frame_width/frame_height into 16:9 tests."""
    yield
    manim_mod = sys.modules.get("manim")
    if manim_mod is not None and hasattr(manim_mod, "config"):
        manim_mod.config.frame_width = _DEFAULT_FRAME_WIDTH
        manim_mod.config.frame_height = _DEFAULT_FRAME_HEIGHT
