"""Reusable, lint-clean components. Every one positions itself inside the 80 % SMPTE safe area and uses theme tokens.

    from components import title_card, lower_third, callout, big_number, pct_mark, pct_num, chip, caption_box, logo_corner

All text is built with arabic_text.ar() (never Text()); reveal it with reveal_rtl() or pop_in().
"""
from pathlib import Path
import re

from manim import (
    DOWN,
    LEFT,
    RIGHT,
    UP,
    Circle,
    Line,
    Rectangle,
    RoundedRectangle,
    VGroup,
)

from arabic_text import ar
from theme import AR_FONT, C, SP, ensure_contrast, require_canonical_font, safe_bounds, size

_ARABIC_RE = re.compile(r"[\u0600-\u06FF\u0750-\u077F\u08A0-\u08FF]")
_PERCENT_SUFFIXES = frozenset({"%", "٪"})


def _record_scale(mob, factor):
    """Propagate scale factor onto a mobject and its submobjects for scaled font-size linting."""
    if factor <= 0:
        return
    for item in [mob, *getattr(mob, "submobjects", ())]:
        prev = getattr(item, "scale_factor", 1.0)
        item.scale_factor = float(prev) * float(factor)


def _fit(mob, max_width):
    if mob.width > max_width and mob.width > 0:
        factor = max_width / mob.width
        mob.scale_to_fit_width(max_width)
        _record_scale(mob, factor)
    return mob


def title_card(title, subtitle=None):
    """Centred title (+ optional muted subtitle), scaled to fit the title-safe width."""
    x0, x1, _, _ = safe_bounds()
    parts = [ar(title, size().h1)]
    if subtitle:
        parts.append(ar(subtitle, size().body, color=C.TEXT_MUTED))
    g = VGroup(*parts).arrange(DOWN, buff=SP.md)
    return _fit(g, (x1 - x0) * 0.92).move_to([(x0 + x1) / 2, 0, 0])


def lower_third(name, role=None):
    """Accent bar + name (+ role), anchored RTL bottom-right inside the SMPTE title-safe area."""
    x0, x1, y0, _ = safe_bounds()
    texts = VGroup(
        *([ar(name, size().h2)] + ([ar(role, size().caption, color=C.TEXT_MUTED)] if role else []))
    ).arrange(DOWN, aligned_edge=RIGHT, buff=SP.xs)
    bar = Rectangle(width=0.08, height=texts.height + SP.sm, fill_color=C.ACCENT, fill_opacity=1, stroke_width=0)
    # RTL layout: accent bar sits on the right edge, right-aligned Arabic texts to its left
    g = VGroup(texts, bar).arrange(RIGHT, buff=SP.sm)
    _fit(g, (x1 - x0) * 0.90)
    g.move_to([0, 0, 0]).align_to([x1 - SP.sm, 0, 0], RIGHT).align_to([0, y0 + SP.sm, 0], DOWN)
    return g


def wrap_balanced(text):
    """Split a phrase into two balanced lines at a space (never inside a word)."""
    words = text.split()
    if len(words) < 2:
        return text
    k = min(range(1, len(words)), key=lambda i: abs(len(" ".join(words[:i])) - len(" ".join(words[i:]))))
    return " ".join(words[:k]) + "\n" + " ".join(words[k:])


def callout(text, color=None, width=None):
    """Rounded panel with a WCAG-checked coloured border around one short Arabic phrase (wraps to two lines if wider than `width`)."""
    stroke = ensure_contrast(color or C.ACCENT, C.BG, large=True, fallbacks=(C.ACCENT, C.BORDER, C.TEXT))
    fg = ensure_contrast(C.TEXT, C.SURFACE, large=False)
    t = ar(text, size().body, color=fg)
    if width and t.width > width - SP.lg:
        t = ar(wrap_balanced(text), size().body, color=fg)
        _fit(t, width - SP.lg)
    box = RoundedRectangle(corner_radius=0.2, width=t.width + SP.lg, height=t.height + SP.md,
                           stroke_color=stroke, stroke_width=3, fill_color=C.SURFACE, fill_opacity=0.95)
    return VGroup(box, t.move_to(box))


def pct_mark(height, color=None):
    """Drawn geometric % sign immune to BiDi glyph reordering and font-shaping defects."""
    color = color or C.ACCENT
    w, r, sw = height * 0.62, height * 0.16, max(5.5, height * 8.5)
    slash = Line([-w / 2, -height / 2, 0], [w / 2, height / 2, 0], color=color, stroke_width=sw)
    top = Circle(radius=r, color=color, stroke_width=sw).move_to([-w * 0.30, height * 0.30, 0])
    bot = Circle(radius=r, color=color, stroke_width=sw).move_to([w * 0.30, -height * 0.30, 0])
    return VGroup(slash, top, bot)


def pct_num(value, font_size=None, color=None, mark_color=None):
    """BiDi-immune RTL percentage: geometric % mark explicitly placed visually LEFT of its digits."""
    require_canonical_font(AR_FONT)
    fs = font_size or size().display
    num_color = color or C.TEXT
    pct_color = mark_color or C.ACCENT
    clean = str(value).replace("%", "").replace("٪", "").strip()
    digits = ar(clean, fs, color=num_color, allow_latin=True)
    if not hasattr(digits, "text"):
        digits.text = clean
    mark = pct_mark(digits.height * 0.92, color=pct_color)
    return VGroup(mark, digits).arrange(RIGHT, buff=SP.xs)


def _build_suffix_mobject(suffix, counter_height):
    """Build a numeric suffix mobject using geometric pct_mark for %/٪ or strict Noto Kufi Arabic."""
    require_canonical_font(AR_FONT)
    stripped = str(suffix).strip()
    if stripped in _PERCENT_SUFFIXES:
        return pct_mark(counter_height * 0.92, color=C.ACCENT)
    if _ARABIC_RE.search(stripped):
        return ar(stripped, size().h1, color=C.ACCENT)
    return ar(stripped, size().h1, color=C.ACCENT, allow_latin=True)


def big_number(value, label, decimals=0, suffix=""):
    """(group, counter): a large counter with a label under it.
    Digits use ar() (MarkupText in strict Noto Kufi Arabic, zero Text/DecimalNumber/LaTeX);
    RTL numeric suffixes (including geometric %) are placed visually to the LEFT of the digits
    so Arabic reading order is preserved without BiDi defects."""
    require_canonical_font(AR_FONT)
    if int(decimals) > 0:
        formatted = f"{float(value):.{int(decimals)}f}"
    elif isinstance(value, (int, float)):
        formatted = str(int(round(float(value))))
    else:
        formatted = str(value)
    counter = ar(formatted, size().display, color=C.TEXT, allow_latin=True)
    if not hasattr(counter, "text"):
        counter.text = formatted
    if suffix and str(suffix).strip():
        suf_mob = _build_suffix_mobject(suffix, counter.height)
        # RTL reading order (right-to-left): digits on the right, suffix/percentage sign on the left
        row = VGroup(suf_mob, counter).arrange(RIGHT, buff=SP.sm, aligned_edge=DOWN)
    else:
        row = VGroup(counter)
    lab = ar(label, size().body, color=C.TEXT_MUTED)
    return VGroup(row, lab).arrange(DOWN, buff=SP.md), counter


def chip(text, color=None):
    """Small pill label (section name) anchored top-right inside the title-safe area."""
    _, x1, _, y1 = safe_bounds()
    stroke = ensure_contrast(color or C.ACCENT, C.BG, large=True, fallbacks=(C.ACCENT, C.BORDER, C.TEXT))
    fg = ensure_contrast(C.TEXT, C.SURFACE, large=False)
    t = ar(text, size().caption, color=fg)
    pill = RoundedRectangle(corner_radius=0.18, width=t.width + SP.md, height=t.height + SP.sm,
                            stroke_color=stroke, stroke_width=2, fill_color=C.SURFACE, fill_opacity=0.9)
    g = VGroup(pill, t.move_to(pill))
    return g.move_to([0, 0, 0]).align_to([x1 - SP.sm, 0, 0], RIGHT).align_to([0, y1 - SP.sm, 0], UP)


def caption_box(lines, text_size=None):
    """Burned-in caption: 1-2 lines of white text on a dark panel at the lower edge of the safe area."""
    x0, x1, y0, _ = safe_bounds()
    t = VGroup(*[ar(l, text_size or size().body) for l in lines]).arrange(DOWN, buff=SP.xs)
    _fit(t, (x1 - x0) - SP.lg)
    panel = Rectangle(width=t.width + SP.md, height=t.height + SP.sm, stroke_width=0, fill_color=C.SURFACE, fill_opacity=0.88)
    g = VGroup(panel, t.move_to(panel))
    return g.move_to([(x0 + x1) / 2, y0 + g.height / 2 + SP.xs, 0])


def status_chip(text, color=None):
    """Clean 2D institutional status indicator pill with WCAG 2.2 AA contrast."""
    accent = ensure_contrast(color or C.GOOD, C.BG, large=True, fallbacks=(C.GOOD, C.ACCENT, C.TEXT))
    fg = ensure_contrast(C.TEXT, C.SURFACE, large=False)
    dot = Circle(radius=0.07, fill_color=accent, fill_opacity=1.0, stroke_width=0)
    lbl = ar(text, size().caption, color=fg)
    content = VGroup(lbl, dot).arrange(RIGHT, buff=SP.xs)
    pill = RoundedRectangle(
        corner_radius=0.18,
        width=content.width + SP.md,
        height=content.height + SP.sm,
        stroke_color=accent,
        stroke_width=2,
        fill_color=C.SURFACE,
        fill_opacity=0.92,
    )
    return VGroup(pill, content.move_to(pill))


def bottom_note(text, color=None):
    """Clean 2D bottom institutional note anchored inside the SMPTE title-safe lower edge."""
    x0, x1, y0, _ = safe_bounds()
    fg = ensure_contrast(color or C.TEXT_MUTED, C.SURFACE, large=False)
    lbl = ar(text, size().caption, color=fg)
    _fit(lbl, (x1 - x0) - SP.lg)
    panel = RoundedRectangle(
        corner_radius=0.14,
        width=lbl.width + SP.md,
        height=lbl.height + SP.sm,
        stroke_color=C.BORDER,
        stroke_width=1.5,
        fill_color=C.SURFACE,
        fill_opacity=0.90,
    )
    g = VGroup(panel, lbl.move_to(panel))
    return g.move_to([(x0 + x1) / 2, y0 + g.height / 2 + SP.xs, 0])


def _sanitize_template_svg_fallback(svg_text: str) -> str:
    """Standalone XML-tree SVG sanitizer when ``components.icons`` is unavailable."""
    import xml.etree.ElementTree as _ET

    if not isinstance(svg_text, str) or not svg_text.strip():
        raise ValueError("Empty SVG markup")
    if re.search(
        r"(?:<!\s*(?:DOCTYPE|ENTITY|ELEMENT|ATTLIST|NOTATION)\b|<\?\s*xml-stylesheet\b)",
        svg_text,
        flags=re.IGNORECASE,
    ):
        raise ValueError("Unsafe XML DTD/ENTITY declaration in SVG")

    _ET.register_namespace("", "http://www.w3.org/2000/svg")
    _ET.register_namespace("xlink", "http://www.w3.org/1999/xlink")
    try:
        root = _ET.fromstring(svg_text)
    except _ET.ParseError as exc:
        raise ValueError(f"Malformed SVG XML: {exc}") from exc

    def _local(name: str) -> str:
        s = str(name or "").strip()
        if "}" in s:
            s = s.split("}", 1)[-1]
        if ":" in s:
            s = s.split(":", 1)[-1]
        return s.strip().lower()

    if _local(root.tag) != "svg":
        raise ValueError(f"Root XML element is not <svg>: <{root.tag}>")

    dangerous_tags = frozenset({
        "script", "foreignobject", "iframe", "object", "embed", "applet",
        "base", "meta", "link", "handler", "listener",
        "set", "animate", "animatemotion", "animatetransform", "animatecolor", "discard", "mpath",
    })
    uri_attrs = frozenset({
        "href", "src", "action", "formaction", "poster", "data",
        "codebase", "cite", "longdesc", "role", "arcrole", "about", "resource", "profile", "ping",
    })
    safe_frag_re = re.compile(r"^#[A-Za-z0-9_.:-]+$")
    unsafe_uri_re = re.compile(r"(?:javascript|vbscript|data|file)\s*:", flags=re.IGNORECASE)
    ctrl_ws_re = re.compile(r"[\x00-\x20]+")
    css_comment_re = re.compile(r"/\*.*?(?:\*/|$)", flags=re.DOTALL)
    css_hex_escape_re = re.compile(r"\\([0-9a-fA-F]{1,6})[ \t\r\n\f]?")
    css_char_escape_re = re.compile(r"\\([^\r\n\f])")
    css_dangerous_re = re.compile(
        r"(?:@import\b[^;{}]*(?:;|$)|@charset\b[^;{}]*(?:;|$)|"
        r"expression\s*\((?:[^()]*|\([^()]*\))*\)|expression\s*\([^;{}]*|"
        r"-moz-binding\s*:[^;{}]*(?:;|$)|behavior\s*:[^;{}]*(?:;|$))",
        flags=re.IGNORECASE | re.DOTALL,
    )
    css_url_re = re.compile(r"""url\s*\(\s*(?:"([^"]*)"|'([^']*)'|([^)]*))\s*\)""", flags=re.IGNORECASE | re.DOTALL)
    css_unclosed_url_re = re.compile(r"url\s*\([^)]*$", flags=re.IGNORECASE | re.DOTALL)

    def _has_unsafe_uri(value: str) -> bool:
        return bool(unsafe_uri_re.search(ctrl_ws_re.sub("", str(value or ""))))

    def _is_safe_frag(value: str) -> bool:
        stripped = str(value or "").strip()
        return bool(safe_frag_re.fullmatch(stripped)) and not _has_unsafe_uri(stripped)

    def _decode_css_escapes(css: str) -> str:
        def _hex_repl(m: re.Match[str]) -> str:
            code = int(m.group(1), 16)
            if code == 0 or code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
                return " "
            return chr(code)

        return css_char_escape_re.sub(r"\1", css_hex_escape_re.sub(_hex_repl, css))

    def _clean_css(css: str) -> str:
        cleaned = str(css or "")
        for _ in range(6):
            prev = cleaned
            cleaned = css_comment_re.sub("", cleaned)
            cleaned = _decode_css_escapes(cleaned)
            cleaned = css_dangerous_re.sub("", cleaned)
            cleaned = css_url_re.sub(
                lambda m: (
                    f"url({inner})"
                    if _is_safe_frag(inner := next((g for g in m.groups() if g is not None), "").strip().strip("'\"").strip())
                    else "none"
                ),
                cleaned,
            )
            cleaned = css_unclosed_url_re.sub("none", cleaned)
            if _has_unsafe_uri(cleaned):
                cleaned = unsafe_uri_re.sub("", cleaned)
            cleaned = cleaned.replace("\\", "")
            if cleaned == prev:
                break
        return cleaned

    for parent in list(root.iter()):
        for child in list(parent):
            ctag = _local(child.tag)
            if ctag in dangerous_tags:
                parent.remove(child)
                continue
            if ctag == "use" and any(
                _local(k) == "href" and not _is_safe_frag(str(v or ""))
                for k, v in child.attrib.items()
            ):
                parent.remove(child)
                continue
        if _local(parent.tag) == "style":
            raw_css = "".join(parent.itertext())
            for sc in list(parent):
                parent.remove(sc)
            parent.text = _clean_css(raw_css) if raw_css else ""
        for attr in list(parent.attrib):
            l_attr = _local(attr)
            val = str(parent.attrib[attr] or "")
            if l_attr.startswith("on") or l_attr == "base":
                del parent.attrib[attr]
            elif l_attr in uri_attrs:
                if not _is_safe_frag(val):
                    del parent.attrib[attr]
            elif l_attr == "style":
                parent.attrib[attr] = _clean_css(val)
            elif _has_unsafe_uri(val):
                del parent.attrib[attr]
            elif "url(" in val.lower() or "\\" in val:
                parent.attrib[attr] = _clean_css(val)

    return _ET.tostring(root, encoding="unicode")


def _sanitize_template_svg(svg_text: str) -> str:
    """Sanitize SVG markup before passing to Manim SVGMobject (DTD/XXE, script, handler, gradient safety)."""
    try:
        from components.icons import sanitize_svg_markup as _canonical_sanitize

        cleaned = _canonical_sanitize(svg_text, reject_dtd=True)
    except ImportError:
        cleaned = _sanitize_template_svg_fallback(svg_text)

    cleaned = re.sub(r"""url\(\s*['"]?#[^)'"]+['"]?\s*\)""", C.ACCENT, cleaned)
    cleaned = re.sub(r"<defs\b[^>]*>.*?</defs>", "", cleaned, flags=re.I | re.S)
    return cleaned


def brand_logo(height=0.7, brand_dir=None):
    """Load the approved transparent channel logo from ``brand/logo_nobg.png`` or ``brand/logo_nobg.svg``,
    falling back to a clean geometric ziggurat mark when no logo file is present."""
    search_dir = Path(brand_dir) if brand_dir is not None else Path(__file__).resolve().parent
    png_path = search_dir / "logo_nobg.png"
    svg_path = search_dir / "logo_nobg.svg"
    if png_path.is_file():
        from manim import ImageMobject

        mob = ImageMobject(str(png_path))
    elif svg_path.is_file():
        import tempfile
        from manim import SVGMobject

        cleaned = _sanitize_template_svg(svg_path.read_text(encoding="utf-8"))
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w", suffix=".svg", encoding="utf-8", delete=False
            ) as fh:
                fh.write(cleaned)
                tmp_path = Path(fh.name)
            mob = SVGMobject(str(tmp_path))
        finally:
            if tmp_path is not None:
                tmp_path.unlink(missing_ok=True)
    else:
        mob = VGroup(
            *[
                Rectangle(
                    width=0.9 - 0.25 * k,
                    height=0.2,
                    stroke_width=0,
                    fill_color=C.ACCENT,
                    fill_opacity=1,
                ).shift(UP * 0.2 * k)
                for k in range(3)
            ]
        ).arrange(UP, buff=0.04)
    mob.scale_to_fit_height(height)
    mob.lint_ignore = True
    return mob


def logo_corner(logo=None, height=0.7, brand_dir=None):
    """Persistent logo, top-left inside the title-safe area.

    Pass a transparent SVGMobject/ImageMobject, or omit ``logo`` to auto-load
    ``brand/logo_nobg.png`` / ``brand/logo_nobg.svg``.
    """
    x0, _, _, y1 = safe_bounds()
    if logo is None:
        logo = brand_logo(height=height, brand_dir=brand_dir)
    else:
        logo.scale_to_fit_height(height)
    logo.lint_ignore = True     # brand mark: exempt from overlap/count checks
    return logo.move_to([0, 0, 0]).align_to([x0 + SP.sm, 0, 0], LEFT).align_to([0, y1 - SP.sm, 0], UP)
