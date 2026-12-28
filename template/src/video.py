"""Sample video: one section per narration sentence, cued to the ledger.

Replace data/ledger.json (make new-voice for a placeholder voice, or align_sentences.py on real word timestamps)
and edit the scene body. Commands: make smoke | make final | make finalize | make qc   (see README.md)
"""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

from manim import *                                                          # noqa: E402,F403
from components.arabic import ar as _ar_text                                 # noqa: E402
from components.tokens import C, DUR, EASE, validate_palette                 # noqa: E402
try:
    from arabic_text import pop_in, reveal_rtl                               # noqa: E402
except ImportError:
    from template.arabic_text import pop_in, reveal_rtl                      # noqa: E402
try:
    from components import (                                                 # noqa: E402
        big_number,
        callout,
        chip,
        logo_corner,
        lower_third,
        title_card,
    )
except ImportError:
    from template.brand.components import (                                  # noqa: E402
        big_number,
        callout,
        chip,
        logo_corner,
        lower_third,
        title_card,
    )
try:
    from synced_scene import SyncedScene, spans_from_starts                  # noqa: E402
except ImportError:
    from template.scripts.synced_scene import SyncedScene, spans_from_starts  # noqa: E402

DEFAULT_LEDGER_PATH = ROOT / "data" / "ledger.json"
DEFAULT_BG_PHOTO_CANDIDATES = (
    ROOT / "assets" / "background_4k.jpg",
    ROOT / "assets" / "background_4k.png",
    ROOT / "assets" / "background.jpg",
    ROOT / "assets" / "background.png",
)
PHOTO_SCRIM_OPACITY = 0.46

validate_palette()
config.background_color = C.BG


def build_photo_backdrop(photo_path=None, scrim_opacity: float = PHOTO_SCRIM_OPACITY):
    """Build a real concrete 4K photograph background with a subtle dark scrim for WCAG 2.2 AA contrast.

    Returns a Group(photo, scrim) when a real photo exists on disk, or None so the
    caller can fall back to a minimal clean backdrop without clutter.
    """
    candidates = [Path(photo_path)] if photo_path is not None else list(DEFAULT_BG_PHOTO_CANDIDATES)
    resolved = next((p for p in candidates if p.is_file()), None)
    if resolved is None:
        return None
    photo = ImageMobject(str(resolved))
    photo.scale_to_fit_width(config.frame_width)
    if photo.height < config.frame_height:
        photo.scale_to_fit_height(config.frame_height)
    photo.move_to(ORIGIN)
    photo.lint_ignore = True
    scrim = Rectangle(
        width=config.frame_width + 0.2,
        height=config.frame_height + 0.2,
        fill_color="#050814",
        fill_opacity=max(0.38, min(0.65, float(scrim_opacity))),
        stroke_width=0,
    )
    scrim.lint_ignore = True
    return Group(photo, scrim)


def build_formula_mobject(expression: str = "v = c / n"):
    """Render a math formula using MathTypst when available, or canonical Noto Kufi fallback."""
    try:
        return MathTypst(expression, font_size=64).set_color(C.TEXT)
    except Exception:
        return _ar_text(expression, size=56, color=C.TEXT, allow_latin=True)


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
    background_photo_path = None

    def construct(self):
        ledger = load_ledger(self.ledger_path)
        rows, audio = ledger["sentences"], ledger["audio_duration"]
        self.audio_duration = audio
        spans = spans_from_starts([r["start"] for r in rows], audio)

        # Channel brand mark (auto-loads brand/logo_nobg.png or brand/logo_nobg.svg when present)
        logo = logo_corner(brand_dir=ROOT / "brand")
        backdrop = build_photo_backdrop(self.background_photo_path)
        if backdrop is not None:
            self.add(backdrop, logo)
        else:
            # Minimal fallback structure tier when no real photo is supplied yet
            grid = NumberPlane(
                x_range=[-8, 8, 1],
                y_range=[-5, 5, 1],
                faded_line_ratio=0,
                axis_config={"stroke_opacity": 0},
                background_line_style={"stroke_color": C.ACCENT, "stroke_opacity": 0.08, "stroke_width": 1},
            )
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
            elif i == 3:                                 # formula (Typst with safe fallback)
                formula = build_formula_mobject("v = c / n").shift(UP * 0.4)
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
