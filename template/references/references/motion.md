# Motion: updaters, transforms, timing, camera, 3D

Every ```python block is a complete scene, tested on Manim CE 0.21.0.

## Reactive models

```python
from functools import partial
from manim import *

class Reactive(Scene):
    def construct(self):
        tr = ValueTracker(0)
        num = DecimalNumber(0, num_decimal_places=1, mob_class=partial(Text, font="Noto Kufi Arabic", weight=BOLD))
        num.add_updater(lambda m: m.set_value(tr.get_value()))
        bar = always_redraw(lambda: Line(LEFT * 2, LEFT * 2 + RIGHT * tr.get_value()))
        spin = Square().add_updater(lambda m, dt: m.rotate(dt * PI))   # dt: frame-rate independent
        self.add(num, bar, spin)          # updaters run only while the mobject is in the scene
        self.play(tr.animate.set_value(4), run_time=2, rate_func=linear)
        spin.clear_updaters()             # remove when done
```

- `always_redraw` rebuilds the mobject every frame: keep the lambda cheap; use `add_updater` for simple moves.
- Counters: `DecimalNumber(..., mob_class=...)` + `ChangeDecimalToValue(d, target)`. A default `DecimalNumber` draws digits with `MathTex` (needs LaTeX); the `partial(Text, ...)` above does not. Extra kwargs such as `font=` are not forwarded to `mob_class` (`TypeError`): fix font and weight with `partial`.
- Never morph one `DecimalNumber` into another with `Transform` (digit counts differ).
- Late binding: a lambda inside a loop sees the final loop value. Bind it: `lambda m, i=i: ...`.

## `.animate`

```python
from manim import *
from manim.utils.rate_functions import ease_out_cubic   # ease_* are NOT exported by `from manim import *`

class Animate(Scene):
    def construct(self):
        a, b = Dot(), Dot().shift(DOWN)
        self.add(a, b)
        self.play(a.animate.shift(RIGHT * 2).scale(2))                       # chain methods on one mobject
        self.play(b.animate(rate_func=ease_out_cubic, run_time=1).shift(RIGHT))   # per-animation options
        # WRONG: self.play(a.animate.shift(RIGHT), a.animate.shift(UP)) -> only the last one applies
```

- Two `.animate` on the same mobject in one `play`: only the last applies (verified). Chain instead.
- `Transform(a, b)`: `a` stays in the scene and looks like `b`; `b` is not added. `ReplacementTransform(a, b)`: `a` is removed, `b` is in the scene. Prefer `ReplacementTransform`.
- `TransformFromCopy(a, b)` keeps `a`. `MoveToTarget` after `a.generate_target()`. `path_arc=PI/2` curves the path.
- `TransformMatchingTex` morphs `MathTex` parts with equal TeX strings (split the strings); for `Text` use `TransformMatchingShapes`.

## Rate functions and timing

- Studio projects use the Carbon curves in `brand/theme.py`: `EASE.standard` (elements that stay), `EASE.enter`, `EASE.exit`, `EASE.expressive` (one big moment per scene), with durations `DUR.enter` 0.40 s, `DUR.exit` 0.24 s, `DUR.emphasis` 0.70 s.
- Default `smooth`. `linear` for continuous motion and tracker-driven readouts. `there_and_back` for emphasis. `lag_ratio` (0-1) staggers `AnimationGroup`/`LaggedStart`.
- Exported by `from manim import *`: `smooth`, `linear`, `rush_into`, `rush_from`, `there_and_back`, `there_and_back_with_pause`, `double_smooth`, `lingering`, `wiggle`. Import every `ease_*` from `manim.utils.rate_functions`.
- Every `play`/`wait` duration is rounded to whole frames (minimum 1 frame). For narration sync use `SyncedScene` (SKILL.md, Timing).

## 2D camera

```python
from manim import *

class Zoom(MovingCameraScene):
    def construct(self):
        a, b = Square().shift(LEFT * 3), Triangle().shift(RIGHT * 3)
        self.add(a, b)
        f = self.camera.frame
        f.save_state()
        self.play(f.animate.scale(0.5).move_to(a))              # zoom and pan together
        self.play(self.camera.auto_zoom([a, b], margin=1))       # fit mobjects
        self.play(f.animate.set(width=a.width * 3).move_to(a))   # zoom to a width
        self.play(Restore(f))
```

A plain `Scene` camera is static: use `MovingCameraScene` for zoom/pan. Keep moves slow and smooth.

## 3D

```python
import numpy as np
from manim import *
from arabic_text import ar

class Surf(ThreeDScene):
    def construct(self):
        self.set_camera_orientation(phi=70 * DEGREES, theta=-45 * DEGREES)   # always set it; phi = angle from the z axis
        axes = ThreeDAxes(x_range=[-3, 3], y_range=[-3, 3], z_range=[-2, 2])
        surf = Surface(lambda u, v: axes.c2p(u, v, np.sin(np.sqrt(u**2 + v**2))),
                       u_range=[-3, 3], v_range=[-3, 3], resolution=(24, 24), fill_opacity=0.8)
        surf.set_color_by_gradient(BLUE, GREEN)
        wave = axes.plot_surface(lambda x, y: np.sin(x) * np.cos(y), u_range=[-3, 3], v_range=[-3, 3],
                                 resolution=(16, 16), colorscale=[(BLUE, -1), (GREEN, 0), (RED, 1)])
        helix = ParametricFunction(lambda t: np.array([np.cos(t), np.sin(t), 0.2 * t]), t_range=[-4 * PI, 4 * PI], color=YELLOW)
        helix.set_shade_in_3d(True)                                          # curves/lines depth-sort with surfaces; Surface, Sphere, Cube already do
        title = ar("سطح ثلاثي الأبعاد", size=40).to_corner(UL)
        self.add_fixed_in_frame_mobjects(title)                              # flat overlay: ignores the camera
        self.add(axes, surf, helix)
        self.begin_ambient_camera_rotation(rate=0.2)
        self.wait(2)
        self.stop_ambient_camera_rotation()
        self.move_camera(phi=45 * DEGREES, theta=30 * DEGREES, run_time=2)
```

- Any 2D text, label or title in a `ThreeDScene` must go through `add_fixed_in_frame_mobjects` (or `add_fixed_orientation_mobjects` to follow a 3D point while facing the camera); otherwise it rotates with the world.
- Primitives: `Sphere`, `Cube`, `Prism(dimensions=[3,1,2])`, `Cylinder`, `Cone`, `Torus`, `Arrow3D`, `Line3D`. Higher `resolution` = slower render; match it to the detail needed.
- Use ambient rotation sparingly; it disorients.

## Render speed

`manim ... --max-inflight-encoders 4` encodes partial movie files in parallel (Manim 0.21; the changelog reports 8-11 % faster real renders). For long videos split the narration into chapters, one `SyncedScene` class each with `t0` and `audio_duration` (see SKILL.md, Timing), render the classes in parallel with one `--media_dir` each, and join the clips with `ffmpeg -f concat`.
