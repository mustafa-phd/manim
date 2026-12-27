"""Sample video: one section per narration sentence, cued to the ledger.

Replace data/ledger.json (make new-voice for a placeholder voice, or align_sentences.py on real word timestamps)
and edit the scene body. Commands: make smoke | make final | make finalize | make qc   (see README.md)
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "brand")]

from manim import *                                                          # noqa: E402,F403
from arabic_text import pop_in, reveal_rtl                                   # noqa: E402
from components import big_number, callout, chip, logo_corner, lower_third, title_card    # noqa: E402
from synced_scene import SyncedScene, spans_from_starts                      # noqa: E402
from theme import C, DUR, EASE, validate_palette                             # noqa: E402

DEFAULT_LEDGER_PATH = ROOT / "data" / "ledger.json"

validate_palette()
config.background_color = C.BG


def load_ledger(path=None):
    """Lazily load the narration alignment ledger JSON.

    Raises a clear, actionable FileNotFoundError when data/ledger.json has not
    been generated yet.
    """
    ledger_path = Path(path) if path is not None else DEFAULT_LEDGER_PATH
    try:
        raw = ledger_path.read_text(encoding="utf-8")
    except FileNotFoundError as exc:
        raise FileNotFoundError(
            f"Narration ledger not found at '{ledger_path}'. "
            "Generate data/ledger.json first with `make new-voice` "
            "(scripts/make_placeholder_voice.py) or "
            "`make align AUDIO=<seconds>` (scripts/align_sentences.py)."
        ) from exc
    return json.loads(raw)


class Video(SyncedScene):
    audio_duration = None
    ledger_path = None

    def construct(self):
        ledger = load_ledger(self.ledger_path)
        rows, audio = ledger["sentences"], ledger["audio_duration"]
        self.audio_duration = audio
        spans = spans_from_starts([r["start"] for r in rows], audio)

        # placeholder brand mark (replace with SVGMobject("logo_nobg.svg")): visible from frame 0, never an empty opening
        logo = logo_corner(VGroup(*[Rectangle(width=0.9 - 0.25 * k, height=0.2, stroke_width=0, fill_color=C.ACCENT, fill_opacity=1)
                                    .shift(UP * 0.2 * k) for k in range(3)]).arrange(UP, buff=0.04))
        # structure tier (opacity ~0.12): a faint grid keeps the frame alive between sections
        grid = NumberPlane(x_range=[-8, 8, 1], y_range=[-5, 5, 1], faded_line_ratio=0, axis_config={"stroke_opacity": 0},
                           background_line_style={"stroke_color": C.ACCENT, "stroke_opacity": 0.12, "stroke_width": 1})
        grid.lint_ignore = True
        self.add(grid, logo)
        current = None
        for i, (start, end) in enumerate(spans):
            self.next_section(f"s{i:02d}")
            if current is not None:                      # fade fully BEFORE the next write (never both at one position)
                self.sync_to(start - DUR.exit)
                self.play(FadeOut(current, run_time=DUR.exit, rate_func=EASE.exit))
            self.sync_to(0 if i == 0 else start)           # the opening visual starts at frame 0, before the first word
            key = rows[i].get("key") or rows[i]["text"][:30]

            if i == 0:                                   # title + section chip
                card, tag = title_card(key, "حلقة تجريبية بالقالب المؤسسي"), chip("مقدمة")
                current = VGroup(card, tag)
                self.play_until(start + 1.4, reveal_rtl(card[0]), reveal_rtl(card[1]), pop_in(tag))
            elif i == 1:                                 # callout + a light pulse travelling along a fibre
                box = callout(key)
                fibre = Line(LEFT * 3, RIGHT * 3, stroke_width=14, color=C.DATA[1]).set_opacity(0.35).shift(DOWN * 1.5)
                current = VGroup(box, fibre)
                self.play_until(start + 1.0, pop_in(box[0]), reveal_rtl(box[1]), Create(fibre))
                pulse = Line(LEFT * 3, RIGHT * 3, stroke_width=14, color=C.WARN).shift(DOWN * 1.5)
                self.play_until(end - DUR.exit - 0.1, ShowPassingFlash(pulse, time_width=0.5), rate_func=EASE.standard)
            elif i == 2:                                 # counter
                group, counter = big_number(0, key)
                current = group
                self.play_until(start + 0.8, pop_in(group))
                self.play_until(end - DUR.exit - 0.2, ChangeDecimalToValue(counter, 299792), rate_func=EASE.expressive)
            elif i == 3:                                 # formula without LaTeX (Typst)
                formula = MathTypst("v = c / n", font_size=64).set_color(C.TEXT).shift(UP * 0.4)
                box = callout(key).next_to(formula, DOWN, buff=1.0)
                current = VGroup(formula, box)
                self.play_until(start + 1.0, Write(formula))
                self.play_until(start + 1.8, pop_in(box[0]), reveal_rtl(box[1]))
            elif i == 4:                                 # lower third + orbit
                orbit = Circle(radius=1.5, color=C.DATA[0], stroke_width=4).shift(UP * 0.6)
                sat = Dot(orbit.point_from_proportion(0), color=C.WARN, radius=0.12)
                lt = lower_third(key, "الحلقة القادمة")
                current = VGroup(orbit, sat, lt)
                self.play_until(start + 1.0, Create(orbit), pop_in(sat), reveal_rtl(lt[0][0]), reveal_rtl(lt[0][1]), pop_in(lt[1]))
                self.play_until(end - DUR.exit - 0.1, MoveAlongPath(sat, orbit), rate_func=linear)
            else:                                        # closing line: no outro, cut on the last word
                card = title_card(key)
                current = card
                self.play_until(start + 1.0, reveal_rtl(card[0]))
        self.sync_to(audio)
