"""Sample vertical Short (9:16) cued to the same ledger: big key phrase, counter, burned-in captions inside the safe box.

Commands: make short   (render + finalize at 1080x1920).  Vertical rules: references/vertical.md
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "brand")]

from manim import *                                                            # noqa: E402,F403
config.pixel_width, config.pixel_height = 1080, 1920                           # master: 2160 x 3840 (make short-final)
config.frame_width = 4.5                                                       # REQUIRED: pixel-only changes letterbox a 16:9 band
from arabic_text import write_rtl                                              # noqa: E402
from captions import build_cues, load_words                                    # noqa: E402
from components import big_number, caption_box, callout, logo_corner           # noqa: E402
from synced_scene import SyncedScene, spans_from_starts                        # noqa: E402
from theme import C, DUR, EASE, safe_bounds, validate_palette                  # noqa: E402

validate_palette()
config.background_color = C.BG
LEDGER = json.loads((ROOT / "data" / "ledger.json").read_text(encoding="utf-8"))
ROWS, AUDIO = LEDGER["sentences"], LEDGER["audio_duration"]
SPANS = spans_from_starts([r["start"] for r in ROWS], AUDIO)
CUES = build_cues(load_words(ROOT / "data" / "words.json"), max_cpl=16)       # Shorts burn-in: the safe box is ~3 units wide, so lines stay short


class Short(SyncedScene):
    audio_duration = AUDIO
    lint_max_active = 7

    def construct(self):
        x0, x1, y0, y1 = safe_bounds()
        logo = logo_corner(VGroup(*[Rectangle(width=0.9 - 0.25 * k, height=0.2, stroke_width=0, fill_color=C.ACCENT, fill_opacity=1)
                                    .shift(UP * 0.2 * k) for k in range(3)]).arrange(UP, buff=0.04), height=0.5)
        self.add(logo)
        # captions: one box per cue, lowest edge of the safe box
        cap = None
        events = [("cue", c["start"], c) for c in CUES] + [("key", r["start"], r) for r in ROWS]
        key_mob = None
        for kind, t, item in sorted(events, key=lambda e: e[1]):
            self.sync_to(max(0, t))
            if kind == "key":
                if key_mob is not None:
                    self.play(FadeOut(key_mob, run_time=DUR.exit))
                label = item.get("key") or item["text"][:20]
                key_mob = callout(label, width=x1 - x0)
                key_mob.move_to([(x0 + x1) / 2, y1 - key_mob.height / 2 - 0.8, 0])     # below the logo corner
                self.play(FadeIn(key_mob[0]), write_rtl(key_mob[1]), run_time=0.6)
            else:
                if cap is not None:
                    self.remove(cap)
                cap = caption_box(item["lines"], text_size=30)
                self.add(cap)
        self.sync_to(AUDIO)
