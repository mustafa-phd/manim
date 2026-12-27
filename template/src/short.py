"""Sample vertical Short (9:16, 2160x3840 @ 60fps master / 1080x1920 preview) cued to the ledger.

Captions are strictly decoupled from ``SyncedScene``:
  - Production workflow: ``make short-captions`` generates & validates SRT/WebVTT independently,
    and ``short_captions.py --burn-video`` (or platform captions) attaches them post-render.
  - Optional in-scene preview overlay: set ``SHORT_OVERLAY_CAPTIONS=1`` (with ``data/words.json``
    present) to attach a non-blocking ``ShortCaptionTrack`` updater that never blocks ``sync_to()``.

Commands:
  make short         1080x1920 @ 30fps preview + finalize + strict QC
  make short-final   2160x3840 @ 60fps 4K60 master + audio master + strict QC
"""
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "scripts"), str(ROOT / "brand")]

from manim import *                                                            # noqa: E402,F403
from arabic_text import pop_in, reveal_rtl                                     # noqa: E402
from components import callout, caption_box, logo_corner                       # noqa: E402
from short_captions import ShortCaptionTrack, generate_short_captions          # noqa: E402
from synced_scene import SyncedScene, spans_from_starts                        # noqa: E402
from theme import DUR                                                          # noqa: E402
from theme_vertical import (                                                   # noqa: E402
    C_VERTICAL,
    MIN_FONT_SIZE,
    configure_vertical_scene,
    validate_vertical_theme,
    vertical_safe_bounds,
)

validate_vertical_theme()
configure_vertical_scene(config)


def _load_ledger():
    ledger_path = ROOT / "data" / "ledger.json"
    if not ledger_path.exists():
        return [], 0.0
    data = json.loads(ledger_path.read_text(encoding="utf-8"))
    return data["sentences"], data["audio_duration"]


ROWS, AUDIO = _load_ledger()
SPANS = spans_from_starts([r["start"] for r in ROWS], AUDIO) if ROWS else []


class Short(SyncedScene):
    audio_duration = AUDIO
    lint_max_active = 7
    caption_cues = None  # Optional pre-generated cues for non-blocking overlay

    def construct(self):
        x0, x1, y0, y1 = vertical_safe_bounds()
        logo = logo_corner(
            VGroup(
                *[
                    Rectangle(width=0.9 - 0.25 * k, height=0.2, stroke_width=0, fill_color=C_VERTICAL.ACCENT, fill_opacity=1)
                    .shift(UP * 0.2 * k)
                    for k in range(3)
                ]
            ).arrange(UP, buff=0.04),
            height=0.5,
        )
        self.add(logo)

        # Optional non-blocking caption overlay (never calls sync_to or blocks SyncedScene cues)
        cues = self.caption_cues
        if cues is None and os.environ.get("SHORT_OVERLAY_CAPTIONS") == "1":
            words_path = ROOT / "data" / "words.json"
            if words_path.exists():
                cues, _ = generate_short_captions(words_path, max_cpl=16)
        if cues:
            ShortCaptionTrack(cues).attach_non_blocking_overlay(self, caption_box, text_size=MIN_FONT_SIZE)

        key_mob = None
        for row in ROWS:
            self.sync_to(max(0.0, row["start"]))
            if key_mob is not None:
                self.play(FadeOut(key_mob, run_time=DUR.exit))
            label = row.get("key") or row["text"][:20]
            key_mob = callout(label, width=x1 - x0)
            key_mob.move_to([(x0 + x1) / 2, y1 - key_mob.height / 2 - 0.8, 0])  # below the logo corner
            self.play(pop_in(key_mob[0]), reveal_rtl(key_mob[1]), run_time=0.6)
        self.sync_to(AUDIO)
