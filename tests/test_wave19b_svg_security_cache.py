"""Wave 19B unit tests: hardened SVG security, sanitize-before-rasterization, and stat-keyed 4K hash cache."""
from __future__ import annotations

import hashlib
import os
import subprocess
import sys
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest
from PIL import Image

from components import icons, realmedia

# ---------------------------------------------------------------------------
# 1. DTD / XXE / Billion-Laughs & Malformed XML Strict Rejection
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "payload",
    [
        '<!DOCTYPE svg PUBLIC "-//W3C//DTD SVG 1.1//EN" "http://evil.example/svg.dtd"><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]><svg xmlns="http://www.w3.org/2000/svg"><text>&xxe;</text></svg>',
        (
            '<!DOCTYPE lolz ['
            '<!ENTITY lol "lol">'
            '<!ENTITY lol2 "&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;&lol;">'
            ']><svg xmlns="http://www.w3.org/2000/svg"><text>&lol2;</text></svg>'
        ),
        '<!ENTITY foo "bar"><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!ELEMENT svg ANY><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!ATTLIST svg id ID #IMPLIED><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<!NOTATION gif SYSTEM "gif"><svg xmlns="http://www.w3.org/2000/svg"/>',
        '<?xml-stylesheet type="text/xsl" href="https://evil.example/x.xsl"?><svg xmlns="http://www.w3.org/2000/svg"/>',
    ],
)
def test_sanitize_svg_rejects_dtd_entity_and_xml_stylesheet_by_default(payload):
    """sanitize_svg_markup() rejects all DTD/ENTITY/XXE/billion-laughs declarations by default."""
    with pytest.raises(ValueError, match="DTD|ENTITY"):
        icons.sanitize_svg_markup(payload)


@pytest.mark.parametrize(
    "malformed",
    [
        "",
        "   \n\t  ",
        '<svg xmlns="http://www.w3.org/2000/svg"><path d="M0 0"/><script>alert(1)',
        '<svg xmlns="http://www.w3.org/2000/svg"><g><rect width="10" height="10"/></svg>',
        "not xml at all <script>alert(1)</script>",
        '<html><body><script>alert(1)</script></body></html>',
        '<script xmlns="http://www.w3.org/2000/svg">alert(1)</script>',
    ],
)
def test_sanitize_svg_strictly_rejects_malformed_or_non_svg_markup(malformed):
    """Malformed/unparseable XML and non-<svg> roots must raise ValueError (zero regex fallback)."""
    with pytest.raises(ValueError):
        icons.sanitize_svg_markup(malformed)


# ---------------------------------------------------------------------------
# 2. Namespaced SMIL, attributeName, Dangerous Tags, <use>, and Event Handlers
# ---------------------------------------------------------------------------


def test_sanitize_svg_strips_prefixed_namespaced_smil_and_dangerous_attribute_name():
    """Prefixed/namespaced SMIL elements and dangerous attributeName targets are completely stripped."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:svg="http://www.w3.org/2000/svg" '
        'xmlns:smil="http://www.w3.org/2001/SMIL20/" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 24 24">'
        '<animate attributeName="xlink:href" to="javascript:alert(1)"/>'
        '<svg:set attributeName="href" to="https://evil.example/x"/>'
        '<smil:animateTransform attributeName="transform" type="rotate" from="0" to="360"/>'
        '<svg:animateMotion path="M0,0 L10,10"><mpath xlink:href="#p1"/></svg:animateMotion>'
        '<svg:discard begin="1s"/>'
        '<customAnim attributeName="xlink:href" to="https://evil.example"/>'
        '<customAnim2 attributeName="onbegin" to="alert(1)"/>'
        '<customAnim3 attributeName="style" to="background:url(https://evil.example/bg)"/>'
        '<path id="p1" d="M2 2 L22 22" fill="#F0B429"/>'
        "</svg>"
    )
    cleaned = icons.sanitize_svg_markup(svg)
    low = cleaned.lower()

    for forbidden in (
        "<animate",
        ":animate",
        "<set",
        ":set",
        "animatetransform",
        "animatemotion",
        "discard",
        "mpath",
        "customanim",
        "javascript:",
        "evil.example",
    ):
        assert forbidden not in low, f"Found forbidden SMIL/target token {forbidden!r} in: {cleaned}"

    assert "<path" in low
    assert "#F0B429" in cleaned


def test_sanitize_svg_strips_dangerous_tags_external_use_and_namespaced_event_handlers():
    """<script>, <foreignObject>, <iframe>, <object>, <embed>, external <use>, and all on* attrs are stripped."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        'xmlns:xlink="http://www.w3.org/1999/xlink" '
        'xmlns:ev="http://www.w3.org/2001/xml-events" '
        'ONLOAD="alert(1)" ev:onClick="evil()" viewBox="0 0 24 24">'
        '<defs><circle id="dot" cx="12" cy="12" r="4"/></defs>'
        "<script>alert('xss')</script>"
        "<foreignObject><body><p>bad</p></body></foreignObject>"
        '<iframe src="https://evil.example"/>'
        '<object data="https://evil.example/a.swf"/>'
        '<embed src="https://evil.example/b.swf"/>'
        '<use href="https://evil.example/sprite.svg#icon"/>'
        '<use xlink:href="file:///etc/passwd"/>'
        '<use href="other.svg#icon"/>'
        '<use href="#dot" xlink:href="#dot" OnMouseOver="steal()"/>'
        '<rect width="10" height="10" onclick="boom()" fill="#FFFFFF"/>'
        "</svg>"
    )
    cleaned = icons.sanitize_svg_markup(svg)
    low = cleaned.lower()

    for forbidden in (
        "<script",
        "foreignobject",
        "<iframe",
        "<object",
        "<embed",
        "evil.example",
        "file://",
        "other.svg",
        "onload",
        "onclick",
        "onmouseover",
        "alert(",
        "steal(",
        "boom(",
    ):
        assert forbidden not in low, f"Found forbidden token {forbidden!r} in: {cleaned}"

    # Internal fragment <use> and benign geometry are preserved
    assert "<use" in low
    assert "#dot" in cleaned
    assert "<rect" in low


# ---------------------------------------------------------------------------
# 3. CSS Escape Sequences, @import, External url(...), expression(), -moz-binding
# ---------------------------------------------------------------------------


def test_sanitize_svg_strips_css_escapes_import_expression_moz_binding_and_external_urls():
    """CSS bypass vectors inside <style> and style='' attributes are neutralized while keeping url(#id)."""
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24">'
        '<defs><linearGradient id="g1"><stop offset="0" stop-color="#F0B429"/></linearGradient></defs>'
        "<style>"
        r"@\69 mport url('https://evil.example/a.css');"
        r".a { background: \75\72\6c(https://evil.example/bg.png); }"
        r".b { background: u/**/rl('http://evil.example/c.png'); }"
        r".c { background: u\72 l('file:///etc/passwd'); }"
        r".d { background: url('data:image/svg+xml;base64,PHN2Zz4='); }"
        r".e { background: url('java\73 cript:alert(1)'); }"
        r".f { width: e\78 pression(alert(2)); }"
        r".g { -moz-\62 inding: url('https://evil.example/xbl.xml#xss'); }"
        r".ok { fill: url(#g1); stroke: #FFFFFF; }"
        "</style>"
        '<path d="M0 0 L10 10" '
        r'style="fill: url(#g1); background: \75\72\6c(https://evil.example/inline.png); '
        r'-moz-binding: url(http://evil.example/x.xml); width: expression(alert(3));"/>'
        "</svg>"
    )
    cleaned = icons.sanitize_svg_markup(svg)
    # Strip the standard SVG xmlns declaration before checking for forbidden URLs
    cleaned_no_xmlns = cleaned.replace('xmlns="http://www.w3.org/2000/svg"', "")
    low = cleaned_no_xmlns.lower()

    for forbidden in (
        "@import",
        "evil.example",
        "http://",
        "https://",
        "file://",
        "data:",
        "javascript:",
        "expression(",
        "-moz-binding",
        "\\",
    ):
        assert forbidden not in low, f"CSS bypass {forbidden!r} survived in: {cleaned}"

    assert "url(#g1)" in cleaned
    assert "#FFFFFF" in cleaned


# ---------------------------------------------------------------------------
# 4. Sanitize-Before-Rasterization Across Backends in components/realmedia.py
# ---------------------------------------------------------------------------


def test_rasterize_svg_rejects_dtd_and_malformed_before_any_backend_runs(tmp_path, monkeypatch):
    """_rasterize_svg_to_png() rejects DTD/XXE and malformed SVGs before calling any backend."""
    out_png = tmp_path / "out.png"
    fake_cairo = types.SimpleNamespace(svg2png=MagicMock())
    monkeypatch.setitem(sys.modules, "cairosvg", fake_cairo)
    mock_subproc = MagicMock()
    monkeypatch.setattr(realmedia.subprocess, "run", mock_subproc)

    dtd_svg = tmp_path / "xxe.svg"
    dtd_svg.write_text(
        '<!DOCTYPE svg [<!ENTITY xxe SYSTEM "file:///etc/passwd">]>'
        '<svg xmlns="http://www.w3.org/2000/svg"><text>&xxe;</text></svg>',
        encoding="utf-8",
    )
    with pytest.raises(ValueError, match="DTD|ENTITY"):
        realmedia._rasterize_svg_to_png(dtd_svg, out_png, size=256)

    bad_svg = tmp_path / "malformed.svg"
    bad_svg.write_text('<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)', encoding="utf-8")
    with pytest.raises(ValueError, match="Malformed"):
        realmedia._rasterize_svg_to_png(bad_svg, out_png, size=256)

    assert fake_cairo.svg2png.call_count == 0
    assert mock_subproc.call_count == 0
    assert not out_png.exists()


def test_rasterize_svg_cairosvg_receives_sanitized_bytestring_never_raw_path(tmp_path, monkeypatch):
    """CairoSVG backend receives sanitized UTF-8 bytes via bytestring=, never url=raw_svg_path."""
    dirty_svg = tmp_path / "dirty.svg"
    dirty_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" onload="evil()">'
        "<script>alert('xss')</script>"
        '<circle cx="12" cy="12" r="8" fill="#F0B429" onclick="boom()"/>'
        "</svg>",
        encoding="utf-8",
    )
    out_png = tmp_path / "cairo_out.png"
    captured: dict[str, object] = {}

    def _fake_svg2png(**kwargs):
        captured.update(kwargs)
        Image.new("RGBA", (64, 64), (240, 180, 41, 255)).save(kwargs["write_to"])

    monkeypatch.setitem(sys.modules, "cairosvg", types.SimpleNamespace(svg2png=_fake_svg2png))

    ok = realmedia._rasterize_svg_to_png(dirty_svg, out_png, size=64)
    assert ok is True
    assert out_png.is_file()
    assert "url" not in captured, "CairoSVG must never be given raw unsanitized file url="
    raw_bytes = captured["bytestring"]
    assert isinstance(raw_bytes, bytes)
    rendered_text = raw_bytes.decode("utf-8").lower()
    assert "<script" not in rendered_text
    assert "onload" not in rendered_text
    assert "onclick" not in rendered_text
    assert "<circle" in rendered_text


@pytest.mark.parametrize("backend_bin", ["rsvg-convert", "resvg", "inkscape", "magick"])
def test_rasterize_svg_cli_backends_receive_sanitized_temp_file_not_raw_path(
    tmp_path, monkeypatch, backend_bin
):
    """CLI rasterizers receive a sanitized temp SVG path (never raw svg_path) and clean up temp files."""
    dirty_svg = tmp_path / "dirty_cli.svg"
    dirty_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" onload="alert(1)">'
        "<script>pwn()</script>"
        '<rect width="20" height="20" fill="#2DD4BF"/>'
        "</svg>",
        encoding="utf-8",
    )
    out_png = tmp_path / f"{backend_bin}_out.png"

    # Disable cairosvg so execution proceeds to CLI backends
    monkeypatch.setitem(sys.modules, "cairosvg", None)
    monkeypatch.setattr(
        realmedia.shutil,
        "which",
        lambda name: f"/usr/bin/{name}" if name == backend_bin else None,
    )

    seen_cmd: list[str] = []
    seen_tmp_paths: list[Path] = []
    seen_tmp_contents: list[str] = []

    def _fake_run(cmd, **kwargs):
        seen_cmd.extend(cmd)
        assert "timeout" in kwargs and kwargs["timeout"] > 0
        for arg in cmd:
            if isinstance(arg, str) and arg.endswith(".svg"):
                p = Path(arg)
                seen_tmp_paths.append(p)
                seen_tmp_contents.append(p.read_text(encoding="utf-8"))
        Image.new("RGBA", (64, 64), (45, 212, 191, 255)).save(out_png)
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(realmedia.subprocess, "run", _fake_run)

    ok = realmedia._rasterize_svg_to_png(dirty_svg, out_png, size=64, timeout=15)
    assert ok is True
    assert out_png.is_file()
    assert str(dirty_svg) not in seen_cmd, f"{backend_bin} received raw unsanitized svg_path!"
    assert len(seen_tmp_paths) == 1
    assert seen_tmp_paths[0].resolve() != dirty_svg.resolve()
    sanitized_content = seen_tmp_contents[0].lower()
    assert "<script" not in sanitized_content
    assert "onload" not in sanitized_content
    assert "<rect" in sanitized_content
    # Temp SVG must be cleaned up after rasterization
    assert not seen_tmp_paths[0].exists()


def test_rasterize_svg_chrome_cli_receives_sanitized_html_and_cleans_up(tmp_path, monkeypatch):
    """Headless Chrome CLI backend receives sanitized SVG inside temp HTML and cleans up temp files."""
    dirty_svg = tmp_path / "dirty_chrome.svg"
    dirty_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" onload="evil()">'
        "<script>alert(1)</script>"
        '<circle cx="12" cy="12" r="8" fill="#F0B429"/>'
        "</svg>",
        encoding="utf-8",
    )
    out_png = tmp_path / "chrome_out.png"

    monkeypatch.setitem(sys.modules, "cairosvg", None)
    monkeypatch.setitem(sys.modules, "playwright", None)
    monkeypatch.setitem(sys.modules, "playwright.sync_api", None)
    monkeypatch.setattr(
        realmedia.shutil,
        "which",
        lambda name: "/usr/bin/google-chrome" if name == "google-chrome" else None,
    )

    seen_html: list[str] = []
    seen_html_paths: list[Path] = []

    def _fake_run(cmd, **kwargs):
        assert "timeout" in kwargs and kwargs["timeout"] > 0
        uri = cmd[-1]
        assert uri.startswith("file://")
        html_path = Path(uri.removeprefix("file://"))
        seen_html_paths.append(html_path)
        seen_html.append(html_path.read_text(encoding="utf-8"))
        Image.new("RGBA", (64, 64), (240, 180, 41, 255)).save(out_png)
        return subprocess.CompletedProcess(cmd, 0, b"", b"")

    monkeypatch.setattr(realmedia.subprocess, "run", _fake_run)

    ok = realmedia._rasterize_svg_to_png(dirty_svg, out_png, size=64, timeout=15)
    assert ok is True
    assert out_png.is_file()
    assert len(seen_html) == 1
    low = seen_html[0].lower()
    assert "<script" not in low
    assert "onload" not in low
    assert "<circle" in low
    assert not seen_html_paths[0].exists()


def test_rasterize_svg_missing_file_returns_false(tmp_path):
    assert realmedia._rasterize_svg_to_png(tmp_path / "does_not_exist.svg", tmp_path / "out.png") is False


# ---------------------------------------------------------------------------
# 5. Stat-Keyed 4K Asset Hash Cache in components/realmedia.py
# ---------------------------------------------------------------------------


def test_stat_keyed_4k_asset_hash_cache_avoids_rehashing_and_invalidates_on_change(tmp_path):
    """get_asset_content_hash() caches by (resolved_path, st_size, st_mtime_ns) and invalidates on edits."""
    asset = tmp_path / "hero_4k.bin"
    payload_v1 = b"A" * (2 * 1024 * 1024)  # 2 MiB simulated 4K asset
    asset.write_bytes(payload_v1)
    expected_v1 = hashlib.sha256(payload_v1).hexdigest()

    realmedia.clear_asset_hash_cache()
    real_sha256 = hashlib.sha256
    hash_calls = 0

    def _counting_sha256(*args, **kwargs):
        nonlocal hash_calls
        hash_calls += 1
        return real_sha256(*args, **kwargs)

    with patch("components.realmedia.hashlib.sha256", side_effect=_counting_sha256):
        h1 = realmedia.get_asset_content_hash(asset)
        assert h1 == expected_v1
        assert hash_calls == 1
        info1 = realmedia.asset_hash_cache_info()
        assert info1.misses == 1 and info1.hits == 0

        # Repeated lookups of unchanged file are O(1) cache hits with ZERO extra SHA-256 calls
        for _ in range(5):
            assert realmedia.get_asset_content_hash(asset) == expected_v1
        assert hash_calls == 1
        info2 = realmedia.asset_hash_cache_info()
        assert info2.hits == 5 and info2.misses == 1

        # Modifying file content immediately invalidates the cache
        payload_v2 = b"B" * (2 * 1024 * 1024 + 17)
        asset.write_bytes(payload_v2)
        expected_v2 = real_sha256(payload_v2).hexdigest()
        h2 = realmedia.get_asset_content_hash(asset)
        assert h2 == expected_v2
        assert h2 != h1
        assert hash_calls == 2

        # Touching mtime_ns invalidates stat key and re-hashes, returning identical digest
        st = asset.stat()
        os.utime(asset, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
        h3 = realmedia.get_asset_content_hash(asset)
        assert h3 == expected_v2
        assert hash_calls == 3


def test_realmedia_render_bg_plate_and_src_stamp_use_stat_keyed_hash_cache(tmp_path, monkeypatch):
    """render_bg_plate() and _src_stamp() reuse the stat-keyed hash cache on warm hits."""
    real_dir = tmp_path / "real"
    graded_dir = tmp_path / "graded"
    real_dir.mkdir()
    photo = real_dir / "sample_4k.jpg"
    Image.new("RGB", (640, 360), (30, 60, 120)).save(photo, quality=90)

    monkeypatch.setattr(realmedia, "REAL", real_dir)
    monkeypatch.setattr(realmedia, "GRADED", graded_dir)
    realmedia.clear_asset_hash_cache()

    out1 = realmedia.render_bg_plate("sample_4k.jpg", target_size=(320, 180))
    assert out1.is_file()
    info_after_first = realmedia.asset_hash_cache_info()
    assert info_after_first.misses == 1

    # Second render + _src_stamp hit the stat-keyed cache without re-hashing
    out2 = realmedia.render_bg_plate("sample_4k.jpg", target_size=(320, 180))
    stamp1 = realmedia._src_stamp("sample_4k.jpg")
    assert out2 == out1
    info_after_warm = realmedia.asset_hash_cache_info()
    assert info_after_warm.misses == 1
    assert info_after_warm.hits >= 2

    # Modifying the image invalidates both hash cache and graded plate cache key
    Image.new("RGB", (640, 360), (200, 80, 40)).save(photo, quality=90)
    out3 = realmedia.render_bg_plate("sample_4k.jpg", target_size=(320, 180))
    stamp2 = realmedia._src_stamp("sample_4k.jpg")
    assert out3 != out1
    assert stamp2 != stamp1


# ---------------------------------------------------------------------------
# 6. Headless Import Safety & Bundled Assets Preservation
# ---------------------------------------------------------------------------


def test_icons_and_realmedia_are_headless_import_safe_without_manim():
    """Importing components.icons and components.realmedia must not import manim at module load."""
    repo_root = Path(__file__).resolve().parent.parent
    code = (
        "import sys; "
        "sys.modules['manim'] = None; "
        "import components.icons as icons; "
        "import components.realmedia as realmedia; "
        "assert callable(icons.sanitize_svg_markup); "
        "assert callable(realmedia._rasterize_svg_to_png); "
        "assert callable(realmedia.get_asset_content_hash)"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"Headless import failed:\n{res.stderr}"


def test_bundled_brand_logo_and_icon_packs_sanitize_cleanly():
    """Bundled logo_nobg.svg and icons across bootstrap, fa_pro, and material sanitize cleanly."""
    repo_root = Path(__file__).resolve().parent.parent
    logo_svg = repo_root / "assets" / "brand" / "logo_nobg.svg"
    assert logo_svg.is_file()
    cleaned_logo = icons.sanitize_svg_markup(logo_svg.read_text(encoding="utf-8"))
    assert "<svg" in cleaned_logo.lower()

    idx = icons.index_icons()
    for pack in ("bootstrap", "fa_pro", "material"):
        assert len(idx[pack]) > 0
        sample = next(iter(idx[pack].keys()))
        svg_text = icons.load_icon_svg_text(sample, pack=pack)
        assert "<svg" in svg_text.lower()
