# Code on screen: typed, highlighted

The block below is a complete scene, tested on Manim CE 0.21.0 (Rust shown; swap the `RULES` regexes for another language).

Layout rules:
- One `Text` per code line. `Text` drops leading spaces, so indentation is a numeric x offset: `gutter_x + indent_level * unit`.
- Left line-number gutter. No vertical indent-guide lines (they collide with glyphs).
- Type strictly top to bottom.
- A same-line comment is a separate `Text` (so its colour never fights the code colours). A comment-only line: pass that `Text` itself. An empty `Text` crashes `TypeWithCursor`.
- Use the font the user names for code; `"Monospace"` is the fallback.

Colours: `t2c` with raw tokens raises `ValueError: Ambiguous style for text '3'` when one token sits inside another (`3` inside `i32`). Use slice keys `"[start:end]"` computed from regex matches on the exact string passed to `Text`, with an `occupied` array so a later rule never recolours characters already coloured. Rule priority: strings, macros, booleans, keywords, types, numbers.

```python
import re
from manim import *

CODE_FONT = "Monospace"
RULES = [  # (regex, colour), highest priority first
    (r'b?"(?:\\.|[^"\\])*"|\'(?:\\.|[^\'\\])\'', GREEN),
    (r'\b[A-Za-z_]\w*!', ORANGE),
    (r'\b(?:true|false)\b', ORANGE),
    (r'\b(?:fn|let|mut|pub|struct|impl|for|while|if|else|match|return|use|mod|const|unsafe|loop|break|continue|as|in|ref|self|Self|where|enum|trait|type|static|move)\b', PINK),
    (r'\b(?:u8|u16|u32|u64|u128|usize|i8|i16|i32|i64|i128|isize|f32|f64|bool|char|str|String|Vec|Option|Result|Box)\b', TEAL),
    (r'\b0x[0-9A-Fa-f_]+\b|\b\d[\d_]*(?:\.\d+)?\b', PURPLE),
]

def split_comment(line):
    i = line.find("//")                       # naive: ignores "//" inside strings
    return (line, "") if i < 0 else (line[:i].rstrip(), line[i:])

def code_t2c(code):
    occupied, t2c = [False] * len(code), {}
    for rx, color in RULES:
        for m in re.finditer(rx, code):
            s, e = m.span()
            if any(occupied[s:e]):
                continue
            occupied[s:e] = [True] * (e - s)
            t2c[f"[{s}:{e}]"] = color
    return t2c

def code_line(line, size=26, unit=0.5, gutter_x=-4.5):
    body, comment = split_comment(line)
    stripped = body.lstrip()
    indent = (len(body) - len(stripped)) // 4
    parts = []
    if stripped:
        parts.append(Text(stripped, font=CODE_FONT, font_size=size, t2c=code_t2c(stripped)))
    if comment:
        parts.append(Text(comment, font=CODE_FONT, font_size=size, color=GREY_B))
    row = VGroup(*parts).arrange(RIGHT, buff=0.25, aligned_edge=DOWN)
    row.align_to([gutter_x + 0.9 + indent * unit, 0, 0], LEFT)
    return row, parts

class CodeTyping(Scene):
    def construct(self):
        src = ['let mut hits: u64 = 0x1F; // counter', '', 'for i in 0..100 {',
               '    if i % 3 == 0 { hits += 1; }', '    println!("hit {}", i); // "7" in a comment', '}', '// comment only']
        y, step = 2.5, 0.55
        cursor = Rectangle(width=0.12, height=0.4, fill_opacity=1, color=WHITE)
        for n, line in enumerate(src, 1):
            if line.strip():
                row, parts = code_line(line)
                row.set_y(y)
                self.add(Text(str(n), font=CODE_FONT, font_size=20, color=GREY).move_to([-4.5, y, 0]))
                cursor.set_y(y)               # keep_cursor_y=True keeps the cursor's CURRENT y: set it per line
                for p in parts:
                    self.play(TypeWithCursor(p, cursor, buff=0.05, keep_cursor_y=True,
                                             leave_cursor_on=True, time_per_char=0.02))
            y -= step
        self.play(Blink(cursor))
```

Timing: for narrated typing, derive `time_per_char` from the sentence span (span length / characters typed) instead of a constant, and use `play_until` (SKILL.md, Timing).
