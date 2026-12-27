"""Backwards-compatible shim re-exporting canonical episode facts from `videos/iraq-digital-govt/episode_facts.py`."""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

_EPISODE_FACTS_PATH = (
    Path(__file__).resolve().parent.parent
    / "videos"
    / "iraq-digital-govt"
    / "episode_facts.py"
)

_spec = importlib.util.spec_from_file_location("_iraq_digital_govt_episode_facts", _EPISODE_FACTS_PATH)
if _spec is None or _spec.loader is None:  # pragma: no cover
    raise ImportError(f"Could not load episode_facts module from {_EPISODE_FACTS_PATH}")
_mod = importlib.util.module_from_spec(_spec)
sys.modules[_spec.name] = _mod
_spec.loader.exec_module(_mod)

__all__ = list(getattr(_mod, "__all__", ()))
for _name in __all__:
    globals()[_name] = getattr(_mod, _name)
