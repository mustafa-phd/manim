"""Shared path-safety and brand-theme loader helpers for ``template/scripts/``."""
from __future__ import annotations

import importlib.util
from pathlib import Path
from types import ModuleType


def safe_ffmpeg_io_path(path: str | Path, label: str = "path") -> str:
    """Reject ASCII control characters and guard leading-hyphen relative paths against CLI flag parsing."""
    raw = str(path)
    if not raw:
        raise ValueError(f"{label} must not be empty")
    if any(ord(ch) < 0x20 or ord(ch) == 0x7F for ch in raw):
        raise ValueError(f"Unsafe {label} {raw!r}: ASCII control characters are forbidden")
    if raw.startswith("-") and raw != "-":
        return f"./{raw}"
    return raw


def load_brand_theme(
    template_root: str | Path | None = None,
    *,
    module_name: str = "_template_brand_theme",
) -> ModuleType:
    """Load ``template/brand/theme.py`` directly by file path without colliding with root ``theme.py``."""
    root = Path(template_root) if template_root is not None else Path(__file__).resolve().parent.parent
    brand_theme = root / "brand" / "theme.py"
    spec = importlib.util.spec_from_file_location(module_name, brand_theme)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load template brand theme from {brand_theme}")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod
