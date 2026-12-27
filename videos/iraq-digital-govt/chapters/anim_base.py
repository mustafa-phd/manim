"""Shared lean base class and helpers for all 14 chapter drivers (`anim01..14`).

Eliminates repeated boilerplate (`Path(__file__)`, `animate_mode`, `build_dir`,
`CAMERA_FOCUS_PUSHES` dict literals, and duplicated `construct()` scaffolding)
while preserving 100% of `SyncedChapterScene` contracts, AST-checked
`cue_sound()` / `camera_focus_push()` hooks, and canonical `load_cues`
alignment loading from `components/sync.py`.
"""
from __future__ import annotations

import sys
from pathlib import Path

EPISODE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EPISODE_DIR.parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(EPISODE_DIR) not in sys.path:
    sys.path.insert(1, str(EPISODE_DIR))

from components.sync import SyncedChapterScene


def focus(
    phi_deg: float = 18.0,
    theta_deg: float = -12.0,
    zoom: float = 1.07,
    run_time: float = 0.65,
    restore: bool = True,
) -> dict[str, float | bool]:
    """Build a declarative `CAMERA_FOCUS_PUSHES` beat specification."""
    return {
        "phi_deg": float(phi_deg),
        "theta_deg": float(theta_deg),
        "zoom": float(zoom),
        "run_time": float(run_time),
        "restore": bool(restore),
    }


class ChapterDriver(SyncedChapterScene):
    """Lean shared base class for `Chapter01`..`Chapter14`."""

    animate_mode = True
    build_dir = REPO_ROOT
    OUTRO_FOCUS: dict[str, float | bool] = {
        "zoom": 1.06,
        "phi_deg": 14.0,
        "theta_deg": -10.0,
        "run_time": 0.60,
        "restore": True,
    }
    # Declarative registry of (word_cue_key, sfx_label, beat_kind) for
    # retention re-hooks and mid-roll subscribe prompts synced to script-round36.txt.
    RETENTION_BEATS: tuple[tuple[str, str, str], ...] = ()

    def cue_at(self, key: str, default: float) -> float:
        """Resolve a cue timestamp from `self.cue_times` with provisional fallback."""
        return float(self.cue_times.get(key, default))

    def outro_focus_kwargs(self, **overrides) -> dict[str, float | bool | str]:
        """Return kwargs for the chapter's closing `camera_focus_push()` call."""
        cfg: dict[str, float | bool | str] = {
            **self.OUTRO_FOCUS,
            "label": f"{self.chapter_id}.outro_focus",
        }
        cfg.update(overrides)
        return cfg

    def run_standard_chapter(self) -> None:
        """Initialize forced-alignment cues, schedule chapter SFX, and run all shots."""
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)
