"""Shared path-safety, subprocess, alignment, and brand-theme helpers for ``template/scripts/``."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
from collections.abc import Sequence
from pathlib import Path
from types import ModuleType

DEFAULT_SUBPROCESS_TIMEOUT = 600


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


def reject_traversal(path: str | Path, label: str = "path") -> Path:
    """Reject explicit parent-directory traversal segments even when no base_dir is supplied."""
    p = Path(path)
    if ".." in p.parts:
        raise ValueError(f"Unsafe {label} {path!r}: parent directory traversal ('..') is forbidden")
    return p


def validate_contained_path(
    path: str | Path,
    base_dir: str | Path,
    label: str = "path",
) -> Path:
    """Resolve ``path`` against ``base_dir`` and reject any traversal or symlink escaping ``base_dir``."""
    base = Path(base_dir).resolve()
    raw = Path(path)
    candidate = (raw if raw.is_absolute() else base / raw).resolve()
    try:
        candidate.relative_to(base)
    except ValueError as exc:
        raise ValueError(
            f"Unsafe {label} {path!r}: resolves to {candidate}, outside allowed base directory {base}"
        ) from exc
    return candidate


def run_subprocess(
    cmd: Sequence[object],
    *,
    check: bool = True,
    timeout: float = DEFAULT_SUBPROCESS_TIMEOUT,
    stderr_tail: int = 1800,
) -> subprocess.CompletedProcess[str]:
    """Run an external command with timeout enforcement and formatted failure diagnostics."""
    proc = subprocess.run(
        [str(c) for c in cmd],
        capture_output=True,
        text=True,
        timeout=timeout,
    )
    if check and proc.returncode:
        tail = (proc.stderr or "")[-stderr_tail:]
        sys.exit(f"FAILED: {' '.join(map(str, cmd))}\n{tail}")
    return proc


def load_words(path: str | Path) -> list[dict[str, object]]:
    """Load timestamped word dicts from a flat JSON array or WhisperX ``segments[].words[]`` payload."""
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(data, dict):
        data = [w for seg in data.get("segments", []) for w in seg.get("words", [])]
    words = [w for w in data if "start" in w and str(w.get("word", "")).strip()]
    return [
        {
            "word": str(w["word"]).strip(),
            "start": float(w["start"]),
            "end": float(w.get("end", w["start"])),
        }
        for w in words
    ]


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
