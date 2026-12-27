# Vertical video (Shorts, Reels, TikTok)

## Setup: top of the scene file, before any class

```python
from manim import config
config.pixel_width, config.pixel_height = 2160, 3840   # 9:16 master at 60 fps (`manim -qk`)
config.frame_width = 4.5                                # REQUIRED; frame_height stays 8
```

Changing only the pixel size (also `-r 1080,1920`) keeps the 14.2 x 8 unit frame: the picture shrinks into a letterboxed 16:9 band in the middle of the canvas (verified).
The frame is 4.5 units wide. A 22-character Arabic title at `size=48` is wider than the frame: use `size >= 42` (`theme_vertical.MIN_FONT_SIZE`) for readable text, wrap with `"\n"`, or scale to fit.
The pipeline is unchanged: `SyncedScene`, `ar()`, `reveal_rtl`, `finalize.py`. A complete sample (hook callout, decoupled captions, safe box) is `src/short.py` (`make short` / `make short-final`); `theme_vertical.vertical_safe_bounds()` and `brand/theme.safe_bounds()` return the vertical safe box automatically when the frame is vertical.

## Safe box

Platform UI (title, channel, subscribe, sound, like/comment/share) covers the bottom and right edges. Sources disagree (bottom 15-35 % of the height, right 9-18 % of the width), so the default is the conservative Google vertical-ad safe zone on 1080 x 1920: top 288 px, bottom 672 px, left 48 px, right 192 px. For this frame that is `x` from -2.05 to 1.45 and `y` from -1.2 to 2.8 units. Everything that must be read goes inside it. Relax it only after checking an exported frame inside the real apps on a phone.
Figures come from a third-party summary of Google's sheet (the PDF holds them as images): treat them as conservative defaults.

```python
from manim import *
from arabic_text import ar

config.pixel_width, config.pixel_height = 1080, 1920     # test size; master: 2160, 3840
config.frame_width = 4.5

def safe_box(top=0.15, bottom=0.35, left=0.044, right=0.178):
    """(x0, x1, y0, y1) in scene units."""
    w, h = config.frame_width, config.frame_height
    return (-w / 2 + left * w, w / 2 - right * w, -h / 2 + bottom * h, h / 2 - top * h)

def place_in_safe(mob, box, vertical=UP):
    """Scale `mob` down to fit the box, centre it horizontally, stick it to the top (UP) or bottom (DOWN) edge."""
    x0, x1, y0, y1 = box
    if mob.width > x1 - x0:
        mob.scale_to_fit_width(x1 - x0)
    if mob.height > y1 - y0:
        mob.scale_to_fit_height(y1 - y0)
    mob.move_to([(x0 + x1) / 2, (y1 - mob.height / 2) if vertical is UP else (y0 + mob.height / 2), 0])
    assert x0 - 1e-6 <= mob.get_left()[0] and mob.get_right()[0] <= x1 + 1e-6
    assert y0 - 1e-6 <= mob.get_bottom()[1] and mob.get_top()[1] <= y1 + 1e-6
    return mob

class Vertical(Scene):
    def construct(self):
        box = safe_box()
        x0, x1, y0, y1 = box
        centre = [(x0 + x1) / 2, (y0 + y1) / 2, 0]
        self.add(Rectangle(width=x1 - x0, height=y1 - y0, color=GREY).move_to(centre))     # debug outline: remove in production
        title = place_in_safe(ar("سرعة الإنترنت في العراق", size=40), box, UP)
        caption = place_in_safe(ar("الكابل الضوئي أسرع", size=28), box, DOWN)
        self.add(title, caption, Circle(radius=0.6, color=BLUE).move_to(centre))
```

- Burned-in captions sit at the lower edge of the safe box. Use `captions.py --max-cpl 16` (the box is ~3 units wide; at font size 28 about 16 Arabic characters fit) and `components.caption_box`. `components.callout(text, width=...)` wraps long phrases into two lines instead of shrinking them.
- Check at least one exported frame per scene against the box before the full render.
