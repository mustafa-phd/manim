"""Shared lean base class and helpers for all 14 chapter drivers (`anim01..14`).

Eliminates repeated boilerplate (`Path(__file__)`, `animate_mode`, `build_dir`,
`CAMERA_FOCUS_PUSHES` dict literals, and duplicated `construct()` scaffolding)
while preserving 100% of `SyncedChapterScene` contracts, AST-checked
`cue_sound()` / `camera_focus_push()` hooks, and canonical `load_cues`
alignment loading from `components/sync.py`.
"""
from __future__ import annotations

import functools
import sys
from pathlib import Path

EPISODE_DIR = Path(__file__).resolve().parent.parent
REPO_ROOT = EPISODE_DIR.parent.parent
for _p in (str(EPISODE_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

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


def _wrap_construct_with_audio_pad(fn):
    """Wrap a chapter `construct()` so `pad_to_audio_duration()` always runs at chapter
    tail whenever `audio_duration` / `compensated_target_duration()` is configured."""
    if getattr(fn, "_audio_pad_wrapped", False):
        return fn

    @functools.wraps(fn)
    def _construct_with_pad(self, *args, **kwargs):
        result = fn(self, *args, **kwargs)
        if self.compensated_target_duration() is not None:
            self.pad_to_audio_duration()
        return result

    _construct_with_pad._audio_pad_wrapped = True
    return _construct_with_pad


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

    def __init_subclass__(cls, **kwargs) -> None:
        super().__init_subclass__(**kwargs)
        custom_construct = cls.__dict__.get("construct")
        if callable(custom_construct):
            cls.construct = _wrap_construct_with_audio_pad(custom_construct)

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
        # Outro runs after the final narration cue; ensure it executes instead of
        # returning budget_skipped (0.0s) when no subsequent narration cue exists.
        if "respect_cue_budget" not in cfg and "max_budget" not in cfg:
            target_dur = self.compensated_target_duration() if hasattr(self, "compensated_target_duration") else None
            if target_dur is not None:
                rem = max(0.0, (float(getattr(self, "t0", 0.0)) + float(target_dur)) - float(getattr(self, "now", 0.0)))
                if rem >= float(cfg.get("run_time", 0.60)):
                    cfg["max_budget"] = rem
                else:
                    cfg["respect_cue_budget"] = False
            else:
                cfg["respect_cue_budget"] = False
        return cfg

    def run_standard_chapter(self) -> None:
        """Initialize forced-alignment cues, schedule chapter SFX, and run all shots."""
        self.init_cues(build_dir=self.build_dir, alignment_path=self.alignment_path)
        self.cue_chapter_sfx()
        self.run_chapter_shots(self.SHOTS)

    def construct(self) -> None:
        """Default chapter construct: run shots and pad tail to compensated audio duration."""
        self.run_standard_chapter()
        if self.compensated_target_duration() is not None:
            self.pad_to_audio_duration()
