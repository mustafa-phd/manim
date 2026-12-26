# Math and formulas

Formulas are always typeset (real fractions, roots, subscripts); never plain text such as `a/b`. Arabic never goes inside a formula object.
Study and lecture videos: derive step by step; show the general formula, then the same formula with the numbers substituted, then the result.

## Pick the engine once per machine

1. **Typst (no TeX distribution; tested on Manim 0.21.0).** `pip install "manim[typst]"`, then `MathTypst("...")`. A single wheel, nothing else to install.
2. **LaTeX.** `command -v latex dvisvgm` must print two paths, then `MathTex(r"...")`. A missing `dvisvgm` raises `FileNotFoundError: 'dvisvgm'`.

Use Typst when LaTeX is missing or when the user asks for no TeX; use LaTeX when the user supplies TeX formulas.

### Typst syntax (differs from LaTeX)

`a / b` is a fraction, `sqrt(x)`, `x^2`, `x_(1,2)`, `plus.minus`, `dot`, `quad`, `alpha`, `sum_(n=1)^oo`, Greek by name. Fractions and grouping use parentheses.

```python
from manim import *

class TypstMath(Scene):
    def construct(self):
        general = MathTypst("x_(1,2) = (-b plus.minus sqrt(b^2 - 4 a c)) / (2 a)", font_size=56)
        numbers = MathTypst("x_(1,2) = (-3 plus.minus sqrt(3^2 - 4 dot 1 dot 2)) / (2 dot 1)", font_size=56)
        result = MathTypst("x_1 = -1, quad x_2 = -2", font_size=56)
        self.play(Write(general))
        self.play(TransformMatchingShapes(general, numbers))      # morphs matching glyphs
        self.play(ReplacementTransform(numbers, result))
```

Typst also shapes Arabic correctly (tested on the strings where `Text()` returns nothing: لا، الله، جلال، مثلا). If `ar()` ever fails, this renders the same words:
`Typst(word, typst_preamble='#set text(font: "Noto Kufi Arabic", weight: "bold", lang: "ar", dir: rtl)\n#set page(width: auto, height: auto, margin: 0pt)\n', font_size=48)`. Its size scale differs from `Text`: calibrate by width.

## LaTeX install (only if LaTeX is the chosen engine)

Ubuntu/Debian (verified on Ubuntu 24.04, Manim 0.21.0):

```bash
sudo apt-get install -y --no-install-recommends dvisvgm texlive-latex-base texlive-latex-extra \
  texlive-science texlive-fonts-recommended texlive-fonts-extra cm-super
```

TinyTeX alternative (package list used by the `manim-latex` distribution):

```bash
tlmgr install amsmath babel-english cbfonts-fd cm-super count1to ctex doublestroke dvisvgm everysel \
  fontspec frcursive fundus-calligra gnu-freefont jknapltx latex-bin mathastext microtype multitoc \
  physics preview prelim2e ragged2e relsize rsfs setspace standalone tipa wasy wasysym xcolor xetex xkeyval
```

Smoke test: `python -c "from manim import *; MathTex(r'\frac{a}{b}')"` finishes without an error.

### LaTeX rules

- Raw strings (`r"..."`). `MathTex` for pure math (wrapped in `align*`); `Tex` for text mixed with `$...$`.
- Split a formula into parts (`MathTex("a", "^2", "+", ...)`) or use `substrings_to_isolate=["x"]` before colouring or morphing; `TransformMatchingTex` morphs parts with equal TeX strings. `eq[i]` is part i; on a single-string formula `eq[0][k]` is glyph k (debug: `self.add(index_labels(eq[0]))`). Colour a token: `eq.set_color_by_tex("x", YELLOW)`.

```python
from manim import *

class Derivation(Scene):
    def construct(self):
        general = MathTex(r"x_{1,2} = \frac{-b \pm \sqrt{b^2 - 4ac}}{2a}", font_size=56)
        numbers = MathTex(r"x_{1,2} = \frac{-3 \pm \sqrt{3^2 - 4 \cdot 1 \cdot 2}}{2 \cdot 1}", font_size=56)
        self.play(Write(general))
        self.play(TransformMatchingTex(general, numbers))
        a = MathTex("a", "^2", "+", "b", "^2", "=", "c", "^2")
        b = MathTex("c", "^2", "=", "a", "^2", "+", "b", "^2")
        a[0].set_color(RED)
        a[3].set_color(BLUE)
        self.play(FadeOut(numbers), Write(a))
        self.play(TransformMatchingTex(a, b))
```

## Counters need no engine

`DecimalNumber(v, mob_class=partial(Text, font="Noto Kufi Arabic", weight=BOLD))` + `ChangeDecimalToValue`: see `motion.md` and `brand/components.big_number`.
