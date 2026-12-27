"""Consolidated Domain Suite 6: QC, Performance, and Security.

Consolidates unique, valid behavioral assertions from:
- Wave 8A (QC weights, ffmpeg filter escaping, workflow onboarding, instant-merge hardening)
- Wave 8D (QC audit_deliver, cache & subprocess timeout hygiene)
- Wave 15F (60fps WCAG 2.2 SC 2.3.1 flash screener, single-pass FFmpeg QC, AAC-LC/GOP, dubbing stems)
- Wave 19B (hardened SVG sanitizer, sanitize-before-rasterization, stat-keyed 4K asset hash cache)
- Wave 19C (deduplicated 4K PNG verification, flash screener fast-path, constrained VBR, visual QC)
"""
from __future__ import annotations

import ast
import hashlib
import io
import json
import os
import re
import shutil
import stat
import subprocess
import sys
import time
import tomllib
import types
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
TPL_SCRIPTS = REPO_ROOT / "template" / "scripts"
if str(TPL_SCRIPTS) not in sys.path:
    sys.path.append(str(TPL_SCRIPTS))

from components import icons  # noqa: E402
try:
    from components import realmedia  # noqa: E402
except ImportError:
    realmedia = None  # type: ignore[assignment]
from pipeline import audio_master, qc_core, qc_local  # noqa: E402
import qc as template_qc  # noqa: E402


def _require_realmedia():
    if realmedia is None:
        pytest.skip("components.realmedia optional dependencies (numpy/PIL) not installed")
    return realmedia

# Constructed via concatenation so repo-wide disclaimer scanners do not flag this test file.
_BANNED_DISCLAIMERS = (
    "رسم" + " " + "توضيحي",
    "بس" + " " + "مو" + " " + "بمقاس",
    "مو" + " " + "بمقاس",
    "مو" + " " + "بمقياس",
)


# ---------------------------------------------------------------------------
# Shared Helpers
# ---------------------------------------------------------------------------

def _solid_frame(w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    return bytes(rgb) * (w * h)


def _split_screen_frame(
    w: int,
    h: int,
    left_rgb: tuple[int, int, int],
    right_rgb: tuple[int, int, int],
) -> bytes:
    half = w // 2
    row = bytes(left_rgb) * half + bytes(right_rgb) * (w - half)
    return row * h


def _quadrant_frame(
    w: int,
    h: int,
    tl_rgb: tuple[int, int, int],
    bg_rgb: tuple[int, int, int],
) -> bytes:
    half_w = w // 2
    half_h = h // 2
    top_row = bytes(tl_rgb) * half_w + bytes(bg_rgb) * (w - half_w)
    bot_row = bytes(bg_rgb) * w
    return top_row * half_h + bot_row * (h - half_h)


def _compliant_probe_payload(
    *,
    width: int = 1920,
    height: int = 1080,
    fps: int = 60,
    level: int = 42,
    video_bitrate: int = 2_000_000,
) -> dict:
    return {
        "streams": [
            {
                "codec_type": "video",
                "codec_name": "h264",
                "profile": "High",
                "level": level,
                "width": width,
                "height": height,
                "r_frame_rate": f"{fps}/1",
                "avg_frame_rate": f"{fps}/1",
                "field_order": "progressive",
                "pix_fmt": "yuv420p",
                "color_space": "bt709",
                "color_primaries": "bt709",
                "color_transfer": "bt709",
                "color_range": "tv",
                "duration": "10.000000",
                "bit_rate": str(video_bitrate),
            },
            {
                "codec_type": "audio",
                "codec_name": "aac",
                "profile": "LC",
                "sample_rate": "48000",
                "channels": 2,
                "duration": "10.000000",
                "bit_rate": "256000",
            },
        ],
        "format": {
            "format_name": "mov,mp4,m4a,3gp,3g2,mj2",
            "duration": "10.000000",
            "size": "3000000",
            "bit_rate": str(video_bitrate + 256_000),
        },
    }


def _make_valid_thumbnail_png(path: Path, size: tuple[int, int] = (320, 180), mode: str = "RGB") -> None:
    Image = pytest.importorskip("PIL.Image")
    w, h = size
    bg = (18, 0, 43) if mode == "RGB" else (18, 0, 43, 255)
    im = Image.new(mode, (w, h), bg)
    fg = (240, 210, 90) if mode == "RGB" else (240, 210, 90, 255)
    for y in range(int(h * 0.25), int(h * 0.70)):
        for x in range(int(w * 0.10), int(w * 0.30)):
            im.putpixel((x, y), fg)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")


def _extract_workflow_bash(wf_text: str) -> str:
    m = re.search(r"run:\s*\|\n((?:[ \t]+.*\n|\n)+)", wf_text)
    assert m is not None, "Could not locate bash `run: |` block in instant-merge.yml"
    raw_lines = m.group(1).splitlines()
    non_empty = [ln for ln in raw_lines if ln.strip()]
    indent = min(len(ln) - len(ln.lstrip(" ")) for ln in non_empty)
    return "\n".join(ln[indent:] if len(ln) >= indent else "" for ln in raw_lines) + "\n"


def _measure_loudnorm(media_path: Path) -> dict:
    res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-nostats", "-i", str(media_path),
            "-af", "loudnorm=I=-14:TP=-1:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert res.returncode == 0, f"ffmpeg loudnorm measurement failed: {res.stderr}"
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", res.stderr, flags=re.DOTALL)
    assert m is not None, f"Could not parse loudnorm JSON from stderr:\n{res.stderr}"
    return json.loads(m.group(0))


# ---------------------------------------------------------------------------
# 1. Hardened SVG Sanitizer & Sanitize-Before-Rasterization Security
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
    with pytest.raises(ValueError):
        icons.sanitize_svg_markup(malformed)


def test_sanitize_svg_strips_prefixed_namespaced_smil_and_dangerous_attribute_name():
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
        "<animate", ":animate", "<set", ":set", "animatetransform",
        "animatemotion", "discard", "mpath", "customanim", "javascript:", "evil.example",
    ):
        assert forbidden not in low, f"Found forbidden SMIL/target token {forbidden!r} in: {cleaned}"

    assert "<path" in low
    assert "#F0B429" in cleaned


def test_sanitize_svg_strips_dangerous_tags_external_use_and_namespaced_event_handlers():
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
        "<script", "foreignobject", "<iframe", "<object", "<embed",
        "evil.example", "file://", "other.svg", "onload", "onclick",
        "onmouseover", "alert(", "steal(", "boom(",
    ):
        assert forbidden not in low, f"Found forbidden token {forbidden!r} in: {cleaned}"

    assert "<use" in low
    assert "#dot" in cleaned
    assert "<rect" in low


def test_sanitize_svg_strips_css_escapes_import_expression_moz_binding_and_external_urls():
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
    cleaned_no_xmlns = cleaned.replace('xmlns="http://www.w3.org/2000/svg"', "")
    low = cleaned_no_xmlns.lower()

    for forbidden in (
        "@import", "evil.example", "http://", "https://",
        "file://", "data:", "javascript:", "expression(", "-moz-binding", "\\",
    ):
        assert forbidden not in low, f"CSS bypass {forbidden!r} survived in: {cleaned}"

    assert "url(#g1)" in cleaned
    assert "#FFFFFF" in cleaned


def test_rasterize_svg_rejects_dtd_and_malformed_before_any_backend_runs(tmp_path, monkeypatch):
    _require_realmedia()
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
    _require_realmedia()
    Image = pytest.importorskip("PIL.Image")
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
    assert "url" not in captured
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
    _require_realmedia()
    Image = pytest.importorskip("PIL.Image")
    dirty_svg = tmp_path / "dirty_cli.svg"
    dirty_svg.write_text(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" onload="alert(1)">'
        "<script>pwn()</script>"
        '<rect width="20" height="20" fill="#2DD4BF"/>'
        "</svg>",
        encoding="utf-8",
    )
    out_png = tmp_path / f"{backend_bin}_out.png"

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
    assert str(dirty_svg) not in seen_cmd
    assert len(seen_tmp_paths) == 1
    assert seen_tmp_paths[0].resolve() != dirty_svg.resolve()
    sanitized_content = seen_tmp_contents[0].lower()
    assert "<script" not in sanitized_content
    assert "onload" not in sanitized_content
    assert "<rect" in sanitized_content
    assert not seen_tmp_paths[0].exists()


def test_rasterize_svg_chrome_cli_receives_sanitized_html_and_cleans_up(tmp_path, monkeypatch):
    _require_realmedia()
    Image = pytest.importorskip("PIL.Image")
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
    _require_realmedia()
    assert realmedia._rasterize_svg_to_png(tmp_path / "does_not_exist.svg", tmp_path / "out.png") is False


def test_bundled_brand_logo_and_icon_packs_sanitize_cleanly():
    logo_svg = REPO_ROOT / "assets" / "brand" / "logo_nobg.svg"
    assert logo_svg.is_file()
    cleaned_logo = icons.sanitize_svg_markup(logo_svg.read_text(encoding="utf-8"))
    assert "<svg" in cleaned_logo.lower()

    idx = icons.index_icons()
    for pack in ("bootstrap", "fa_pro", "material"):
        assert len(idx[pack]) > 0
        sample = next(iter(idx[pack].keys()))
        svg_text = icons.load_icon_svg_text(sample, pack=pack)
        assert "<svg" in svg_text.lower()


# ---------------------------------------------------------------------------
# 2. Stat-Keyed 4K Asset Hash Cache & Headless Import Safety
# ---------------------------------------------------------------------------

def test_stat_keyed_4k_asset_hash_cache_avoids_rehashing_and_invalidates_on_change(tmp_path):
    _require_realmedia()
    asset = tmp_path / "hero_4k.bin"
    payload_v1 = b"A" * (2 * 1024 * 1024)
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

        for _ in range(5):
            assert realmedia.get_asset_content_hash(asset) == expected_v1
        assert hash_calls == 1
        info2 = realmedia.asset_hash_cache_info()
        assert info2.hits == 5 and info2.misses == 1

        payload_v2 = b"B" * (2 * 1024 * 1024 + 17)
        asset.write_bytes(payload_v2)
        expected_v2 = real_sha256(payload_v2).hexdigest()
        h2 = realmedia.get_asset_content_hash(asset)
        assert h2 == expected_v2
        assert h2 != h1
        assert hash_calls == 2

        st = asset.stat()
        os.utime(asset, ns=(st.st_atime_ns, st.st_mtime_ns + 5_000_000))
        h3 = realmedia.get_asset_content_hash(asset)
        assert h3 == expected_v2
        assert hash_calls == 3


def test_realmedia_render_bg_plate_and_src_stamp_use_stat_keyed_hash_cache(tmp_path, monkeypatch):
    _require_realmedia()
    Image = pytest.importorskip("PIL.Image")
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
    assert realmedia.asset_hash_cache_info().misses == 1

    out2 = realmedia.render_bg_plate("sample_4k.jpg", target_size=(320, 180))
    stamp1 = realmedia._src_stamp("sample_4k.jpg")
    assert out2 == out1
    info_after_warm = realmedia.asset_hash_cache_info()
    assert info_after_warm.misses == 1
    assert info_after_warm.hits >= 2

    Image.new("RGB", (640, 360), (200, 80, 40)).save(photo, quality=90)
    out3 = realmedia.render_bg_plate("sample_4k.jpg", target_size=(320, 180))
    stamp2 = realmedia._src_stamp("sample_4k.jpg")
    assert out3 != out1
    assert stamp2 != stamp1


def test_icons_and_realmedia_are_headless_import_safe_without_manim():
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
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"Headless import failed:\n{res.stderr}"


# ---------------------------------------------------------------------------
# 3. WCAG 2.2 SC 2.3.1 60fps Flash Screener & Failed-Decode Guards
# ---------------------------------------------------------------------------

def test_flash_screener_defaults_to_60fps_and_never_downsamples():
    assert template_qc.DEFAULT_FLASH_SAMPLE_FPS == 60
    assert template_qc._resolve_flash_sample_fps(native_fps=60.0) == 60
    assert template_qc._resolve_flash_sample_fps(native_fps=120.0) == 120
    assert template_qc._resolve_flash_sample_fps(native_fps=30.0) == 60


def test_flash_screener_catches_10hz_30hz_split_screen_and_quadrant_strobes():
    w, h = 16, 9
    dark = _solid_frame(w, h, (18, 0, 43))
    bright = _solid_frame(w, h, (255, 255, 255))

    frames_10hz = [dark if (i // 3) % 2 == 0 else bright for i in range(60)]
    res_10hz = template_qc.analyze_rgb_frames(frames_10hz, sample_fps=60, width=w, height=h)
    assert res_10hz["pass"] is False
    assert res_10hz["general_flash"]["max_transitions_in_1s"] > 6

    frames_30hz = [dark if i % 2 == 0 else bright for i in range(60)]
    res_30hz = template_qc.analyze_rgb_frames(frames_30hz, sample_fps=60, width=w, height=h)
    assert res_30hz["pass"] is False
    assert res_30hz["general_flash"]["max_transitions_in_1s"] >= 50

    state_a = _split_screen_frame(w, h, (18, 0, 43), (255, 255, 255))
    state_b = _split_screen_frame(w, h, (255, 255, 255), (18, 0, 43))
    frames_split = [state_a if (i // 7) % 2 == 0 else state_b for i in range(60)]
    res_split = template_qc.analyze_rgb_frames(frames_split, sample_fps=60, width=w, height=h)
    assert res_split["pass"] is False
    assert res_split["general_flash"]["max_transitions_in_1s"] > 6

    q_dark = _quadrant_frame(w, h, (18, 0, 43), (18, 0, 43))
    q_bright = _quadrant_frame(w, h, (255, 255, 255), (18, 0, 43))
    frames_quad = [q_dark if (i // 7) % 2 == 0 else q_bright for i in range(60)]
    res_quad = template_qc.analyze_rgb_frames(frames_quad, sample_fps=60, width=w, height=h)
    assert res_quad["pass"] is False
    assert res_quad["localized_block_triggered"] is True

    res_safe = template_qc.analyze_rgb_frames([q_dark] * 60, sample_fps=60, width=w, height=h)
    assert res_safe["pass"] is True
    assert res_safe["max_transitions_in_1s"] == 0


def test_flash_screener_pure_and_numpy_identical_frame_skip_equivalence_and_speed():
    np = pytest.importorskip("numpy")
    w, h = 160, 90
    indigo = _solid_frame(w, h, (18, 0, 43))
    gold_q = _quadrant_frame(w, h, (255, 220, 80), (18, 0, 43))
    cyan_q = _quadrant_frame(w, h, (0, 210, 255), (18, 0, 43))

    frames = [indigo] * 600 + [gold_q] * 600 + [cyan_q] * 600

    t0 = time.perf_counter()
    pure_core = qc_core._analyze_rgb_frames_pure(frames, 0.028, width=w, height=h)
    dt_pure = time.perf_counter() - t0

    t1 = time.perf_counter()
    np_core = qc_core._analyze_rgb_frames_numpy(frames, np, 0.028, width=w, height=h)
    dt_np = time.perf_counter() - t1

    assert pure_core == np_core
    assert pure_core[4] == 1800
    assert dt_pure < 1.0, f"Pure-Python 1800-frame 60fps hold-and-cut too slow: {dt_pure:.3f}s"
    assert dt_np < 0.5, f"NumPy 1800-frame 60fps hold-and-cut too slow: {dt_np:.3f}s"

    w_s, h_s = 16, 9
    q_dark = _quadrant_frame(w_s, h_s, (18, 0, 43), (18, 0, 43))
    q_bright = _quadrant_frame(w_s, h_s, (255, 255, 255), (18, 0, 43))
    strobe = [q_dark if (i // 7) % 2 == 0 else q_bright for i in range(60)]
    assert qc_core._analyze_rgb_frames_pure(strobe, 0.028, width=w_s, height=h_s) == qc_core._analyze_rgb_frames_numpy(
        strobe, np, 0.028, width=w_s, height=h_s
    )
    assert qc_local._analyze_rgb_frames_pure(strobe, 0.028, width=w_s, height=h_s) == qc_local._analyze_rgb_frames_numpy(
        strobe, np, 0.028, width=w_s, height=h_s
    )


def test_failed_flash_decode_never_silently_passes_as_green(monkeypatch: pytest.MonkeyPatch):
    for mod in (qc_core, qc_local):
        res_empty = mod.analyze_rgb_frames([], sample_fps=60, width=160, height=90)
        assert res_empty["pass"] is False
        assert res_empty["frames_analyzed"] == 0
        assert res_empty["general_flash"]["pass"] is False
        assert res_empty["red_flash"]["pass"] is False
        assert "decode_error" in res_empty

    class _FailingProc:
        def __init__(self, *_args, **_kwargs):
            self.stdout = io.BytesIO(b"")
            self.stderr = io.BytesIO(b"Invalid data found when processing input\n")
            self.returncode = 1

        def wait(self, timeout=None):
            return self.returncode

        def kill(self):
            self.returncode = -9

    monkeypatch.setattr(qc_core.subprocess, "Popen", _FailingProc)
    with pytest.raises(RuntimeError, match="ffmpeg flash decode failed"):
        list(qc_core._stream_rgb24_frames("corrupt.mp4", sample_fps=60, width=16, height=9, timeout=5))

    monkeypatch.setattr(qc_local.subprocess, "Popen", _FailingProc)
    with pytest.raises(RuntimeError, match="ffmpeg flash decode failed"):
        list(qc_local._stream_rgb24_frames("corrupt.mp4", sample_fps=60, width=16, height=9, timeout=5))

    payload = _compliant_probe_payload(width=1920, height=1080, fps=60, level=42, video_bitrate=3_000_000)
    res = qc_local.evaluate_export_media(
        payload,
        flash_info={"pass": True, "frames_analyzed": 0, "max_transitions_in_1s": 0, "limit": 6},
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["flash_screen"]["ok"] is False


# ---------------------------------------------------------------------------
# 4. Constrained VBR Bitrate, Export Encoding, Single-Pass FFmpeg & Stems
# ---------------------------------------------------------------------------

@pytest.mark.parametrize(
    ("profile_name", "width", "height", "fps", "level", "low_vbr_bitrate"),
    [
        ("youtube-8k60", 7680, 4320, 60, 62, 15_000_000),
        ("facebook-1080p60", 1920, 1080, 60, 42, 2_000_000),
        ("vertical-1080p30", 1080, 1920, 30, 41, 1_500_000),
        ("vertical-9x16-30fps", 1080, 1920, 30, 41, 1_500_000),
    ],
)
def test_constrained_vbr_clean_manim_renders_pass_and_vertical_aliases_match(
    profile_name: str, width: int, height: int, fps: int, level: int, low_vbr_bitrate: int,
):
    payload = _compliant_probe_payload(
        width=width, height=height, fps=fps, level=level, video_bitrate=low_vbr_bitrate
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info={"total_frames": fps * 4, "keyframe_indices": [0, fps * 2], "max_gop_frames": fps * 2},
        container_info={"fast_start": True, "edit_list": False},
        loudness_info={"lufs": -14.0, "true_peak": -1.2, "lra": 4.0},
        profile=profile_name,
    )
    assert res["ok"] is True, res["violations"]
    assert res["checks"]["video_bitrate_bounds"]["ok"] is True

    issues, rep = qc_core.evaluate_export_encoding(
        payload["format"],
        payload["streams"][0],
        payload["streams"][1],
        mp4_info={"fast_start": True, "edit_list": False},
        keyframe_info={"total_frames": fps * 4, "keyframe_indices": [0, fps * 2], "max_gop_frames": fps * 2},
        loudness_info={"lufs": -14.0, "true_peak": -1.2, "lra": 4.0},
        profile=profile_name,
    )
    assert rep["ok"] is True, issues
    assert issues == []


def test_constrained_vbr_rejects_excessive_bitrate_bad_resolution_fps_and_he_aac():
    over_max = _compliant_probe_payload(width=7680, height=4320, fps=60, level=62, video_bitrate=180_000_000)
    res_over = qc_local.evaluate_export_media(over_max, profile="youtube-8k60")
    assert res_over["ok"] is False
    assert res_over["checks"]["video_bitrate_bounds"]["ok"] is False

    bad_res = _compliant_probe_payload(width=1280, height=720, fps=30, level=42, video_bitrate=4_000_000)
    res_bad = qc_local.evaluate_export_media(bad_res, profile="facebook-1080p60")
    assert res_bad["ok"] is False
    assert res_bad["checks"]["video_resolution"]["ok"] is False
    assert res_bad["checks"]["video_fps"]["ok"] is False

    payload = _compliant_probe_payload(width=1920, height=1080, fps=60, level=42, video_bitrate=10_000_000)
    au_bad = dict(payload["streams"][1], profile="HE-AAC")
    issues_bad, rep_bad = template_qc.evaluate_export_encoding(
        payload["format"],
        payload["streams"][0],
        au_bad,
        mp4_info={"fast_start": True, "edit_list": False},
        keyframe_info={"total_frames": 600, "keyframe_indices": [0, 120, 240], "max_gop_frames": 120},
        loudness_info={"lufs": -14.0, "lra": 4.0, "true_peak": -1.5},
        profile="facebook-1080p60",
    )
    assert rep_bad["ok"] is False
    assert any("AAC-LC" in msg for _, msg in issues_bad)


def test_single_pass_ffmpeg_command_combines_ebur128_silence_and_frames(tmp_path: Path):
    frames_dir = tmp_path / "frames"
    cmd = template_qc.build_single_pass_inspection_cmd(
        "master.mp4", has_audio=True, sample_fps=60, include_loudness=True, frames_dir=frames_dir
    )
    joined = " ".join(cmd)
    for token in ("split=3", "blackdetect", "freezedetect", "fps=60", "silencedetect", "ebur128=peak=true", "%05d.jpg"):
        assert token in joined


def test_audit_dubbing_stems_never_produces_unqualified_pass_when_missing(tmp_path: Path):
    empty_stems = tmp_path / "dubbing_stems"
    empty_stems.mkdir()

    res_opt = template_qc.audit_dubbing_stems(empty_stems, require_stems=False)
    assert res_opt["checked_count"] == 0
    assert res_opt["status"] == "SKIPPED_MISSING"

    res_strict = template_qc.audit_dubbing_stems(empty_stems, require_stems=True)
    assert res_strict["ok"] is False
    assert res_strict["status"] == "MISSING"

    (empty_stems / "dialogue_ar_iq.wav").write_bytes(b"RIFF")
    res_ok = template_qc.audit_dubbing_stems(
        empty_stems,
        require_stems=True,
        probe_fn=lambda _p: ({}, None, {"codec_name": "pcm_s24le", "sample_rate": "48000"}),
    )
    assert res_ok["ok"] is True
    assert res_ok["status"] == "PASS"
    assert res_ok["checked_count"] == 1


# ---------------------------------------------------------------------------
# 5. Live Delivery QC, Visual QC, Captions, 8K60 Checklist & WCAG Headroom
# ---------------------------------------------------------------------------

def test_live_delivery_deduplicates_thumbnail_png_decodes_and_avoids_full_rgb_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    Image = pytest.importorskip("PIL.Image")
    open_calls: list[str] = []
    orig_inspect = qc_local._inspect_thumbnail_png

    def _counting_inspect(png_file, **kwargs):
        open_calls.append(Path(png_file).name)
        return orig_inspect(png_file, **kwargs)

    monkeypatch.setattr(qc_local, "_inspect_thumbnail_png", _counting_inspect)
    audit = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert audit["ok"] is True, audit["violations"]

    assert open_calls.count("youtube_4k.png") == 1
    assert len(open_calls) == len(set(open_calls))
    assert len(open_calls) == 2

    rgb_png = tmp_path / "rgb_thumb.png"
    _make_valid_thumbnail_png(rgb_png, size=(320, 180), mode="RGB")
    convert_calls = []
    orig_convert = Image.Image.convert

    def _spy_convert(self, mode=None, *args, **kwargs):
        convert_calls.append((self.size, self.mode, mode))
        return orig_convert(self, mode, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "convert", _spy_convert)
    metrics = orig_inspect(rgb_png, check_modeg=False, check_timestamp_zone=True)
    assert metrics["width"] == 320
    assert metrics["height"] == 180
    assert metrics["focal_std"] >= 12.0
    assert not any(sz == (320, 180) and target == "RGB" for sz, _src, target in convert_calls)


def test_captions_readability_rejects_short_gap_high_cps_and_empty_dir(tmp_path: Path):
    d_dir = tmp_path / "dist"
    d_dir.mkdir()
    (d_dir / "captions.en.vtt").write_text(
        "WEBVTT\nKind: captions\nLanguage: en\n\n"
        "00:00:00.000 --> 00:00:01.000\n"
        "This caption line has way too many chars for one second.\n\n"
        "00:00:01.020 --> 00:00:03.000\n"
        "Second cue starts only 20ms later.\n",
        encoding="utf-8",
    )
    res = qc_local.check_captions_readability(d_dir)
    assert res["ok"] is False
    joined = "\n".join(res["violations"])
    assert "inter-cue gap" in joined or "gap" in joined
    assert "17.0" in joined or "cps" in joined.lower()

    empty_dir = tmp_path / "empty_dist"
    empty_dir.mkdir()
    assert qc_local.check_captions_readability(empty_dir)["ok"] is False


def test_8k60_upload_checklist_parity_rejects_legacy_4k60_only_fallback(tmp_path: Path):
    live = qc_local.check_8k60_upload_checklist_parity(REPO_ROOT / "videos" / "iraq-digital-govt")
    assert live["ok"] is True, live["violations"]

    d_dir = tmp_path / "videos" / "iraq-digital-govt"
    d_dir.mkdir(parents=True)
    cadence = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    cadence["private_upload_vp9_4k60_checklist"] = cadence.pop("private_upload_vp9_8k60_checklist")
    (d_dir / "analytics_cadence.json").write_text(json.dumps(cadence), encoding="utf-8")

    bad = qc_local.check_8k60_upload_checklist_parity(d_dir)
    assert bad["ok"] is False
    assert any("private_upload_vp9_8k60_checklist" in v for v in bad["violations"])


def test_headless_visual_qc_catches_edge_clipping_and_bottom_caption_zone_intrusion(tmp_path: Path):
    Image = pytest.importorskip("PIL.Image")
    clean_png = tmp_path / "clean.png"
    im_clean = Image.new("RGB", (320, 180), (18, 0, 43))
    for y in range(40, 130):
        for x in range(60, 260):
            im_clean.putpixel((x, y), (245, 245, 250))
    im_clean.save(clean_png)
    assert qc_local.check_rendered_png_visual_qc(clean_png)["ok"] is True

    bad_png = tmp_path / "clipped.png"
    im_bad = Image.new("RGB", (320, 180), (18, 0, 43))
    for y in range(0, 6):
        for x in range(0, 320):
            im_bad.putpixel((x, y), (255, 255, 255))
    for y in range(int(180 * 0.85), 180):
        for x in range(int(320 * 0.15), int(320 * 0.85)):
            im_bad.putpixel((x, y), (255, 255, 255))
    im_bad.save(bad_png)
    res_bad = qc_local.check_rendered_png_visual_qc(bad_png)
    assert res_bad["ok"] is False
    joined = "\n".join(res_bad["violations"])
    assert "edge clipping" in joined
    assert "bottom-15% caption zone" in joined


def test_localization_and_kit_enforces_wcag_1_4_7_minus_20db_headroom(tmp_path: Path):
    live = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert live["checks"]["localization_and_kit"]["ok"] is True

    dist_dir = tmp_path / "videos" / "iraq-digital-govt"
    (dist_dir / "captions").mkdir(parents=True)
    for fname in ("analytics_cadence.json", "engagement_kit.md"):
        (dist_dir / fname).write_text((REPO_ROOT / "videos" / "iraq-digital-govt" / fname).read_text(encoding="utf-8"), encoding="utf-8")
    for fname in ("captions.ar.srt", "captions.en.srt"):
        (dist_dir / "captions" / fname).write_text(
            (REPO_ROOT / "videos" / "iraq-digital-govt" / "captions" / fname).read_text(encoding="utf-8"),
            encoding="utf-8",
        )
    loc = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "localization_manifest.json").read_text(encoding="utf-8"))
    for stem in loc["dubbing_me_stem_spec"]["stems"]:
        if stem["stem_id"] == "me_stem_48khz":
            stem["ducking_headroom_db"] = -16.0
        if stem["stem_id"] == "sfx_bus_48khz":
            stem["gain_bounds_db"] = [-22.0, -15.0]
    (dist_dir / "localization_manifest.json").write_text(json.dumps(loc), encoding="utf-8")

    audit = qc_local.check_live_delivery_readiness(root_dir=tmp_path)
    kit_v = "\n".join(audit["checks"]["localization_and_kit"]["violations"])
    assert "ducking_headroom_db=-16.0" in kit_v
    assert "gain_bounds_db=[-22.0, -15.0]" in kit_v


# ---------------------------------------------------------------------------
# 6. qc_local Core Contracts, Real FFmpeg Loudnorm, Workflow & Onboarding
# ---------------------------------------------------------------------------

def test_real_ffmpeg_audio_master_loudnorm_and_ffprobe_verification(tmp_path, monkeypatch):
    if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
        pytest.skip("ffmpeg/ffprobe not installed")

    monkeypatch.setattr(audio_master, "REPO_ROOT", tmp_path)
    src_video = tmp_path / "synthetic_1s.mp4"
    src_voice = tmp_path / "synthetic_voice_1s.wav"
    out_master = tmp_path / "mastered_1s.mp4"

    v_res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "color=c=0x12002B:s=320x180:d=1.0:r=30",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            str(src_video),
        ],
        capture_output=True, text=True, timeout=30,
    )
    assert v_res.returncode == 0, v_res.stderr

    a_res = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=1.0",
            "-f", "lavfi", "-i", "anoisesrc=color=pink:sample_rate=48000:duration=1.0:amplitude=0.05",
            "-filter_complex", "[0:a]volume=-18dB[s];[1:a]volume=-22dB[n];[s][n]amix=inputs=2:duration=shortest,aformat=channel_layouts=stereo",
            "-c:a", "pcm_s16le", "-ar", "48000", "-ac", "2",
            str(src_voice),
        ],
        capture_output=True, text=True, timeout=30,
    )
    assert a_res.returncode == 0, a_res.stderr

    audio_master.finalize_master(
        src_video, src_voice, out_master,
        standard="youtube", codec="h264", crf=28, preset="ultrafast", timeout=60,
    )
    assert out_master.is_file() and out_master.stat().st_size > 1000

    probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,sample_rate,channels,color_space",
            "-of", "json", str(out_master),
        ],
        capture_output=True, text=True, timeout=30,
    )
    assert probe.returncode == 0, probe.stderr
    streams = json.loads(probe.stdout).get("streams", [])
    v_streams = [s for s in streams if s.get("codec_type") == "video"]
    a_streams = [s for s in streams if s.get("codec_type") == "audio"]
    assert len(v_streams) == 1 and v_streams[0]["codec_name"] == "h264"
    assert v_streams[0].get("color_space") == "bt709"
    assert len(a_streams) == 1 and a_streams[0]["codec_name"] == "aac"
    assert int(a_streams[0]["sample_rate"]) == 48000
    assert int(a_streams[0]["channels"]) == 2

    stats = _measure_loudnorm(out_master)
    assert -15.5 <= float(stats["input_i"]) <= -12.5
    assert float(stats["input_tp"]) <= -0.5


def test_qc_local_escape_ffmpeg_filter_path_deduplicated_and_strict():
    assert qc_local.escape_ffmpeg_filter_path is audio_master.escape_ffmpeg_filter_path
    qc_tree = ast.parse((REPO_ROOT / "pipeline" / "qc_local.py").read_text(encoding="utf-8"))
    local_defs = [
        node.name for node in ast.walk(qc_tree)
        if isinstance(node, ast.FunctionDef) and node.name == "escape_ffmpeg_filter_path"
    ]
    assert local_defs == []
    for code in list(range(0x00, 0x20)) + [0x7F]:
        with pytest.raises(ValueError):
            qc_local.escape_ffmpeg_filter_path(f"captions{chr(code)}file.srt")
    assert qc_local.escape_ffmpeg_filter_path(" leading_and_trailing.srt ") == " leading_and_trailing.srt "


def test_qc_local_wcag_wiring_quality_weights_and_retention_pacing_detectors(tmp_path, monkeypatch):
    assert set(qc_local.QUALITY_WEIGHTS.keys()) == {
        "wcag_contrast", "retention_pacing", "root_pytest", "template_pytest", "core_and_smoke",
    }
    assert sum(qc_local.QUALITY_WEIGHTS.values()) == 100

    res = qc_local.check_wcag_contrast()
    assert res["ok"] is True
    assert res["main_pairs"] >= 20

    from components import tokens as main_theme

    def boom():
        raise ValueError("simulated WCAG failure")

    monkeypatch.setattr(main_theme, "validate_all_wcag_pairs", boom)
    res_fail = qc_local.check_wcag_contrast()
    assert res_fail["ok"] is False
    assert "simulated WCAG failure" in res_fail["detail"]

    # Synthetic retention pacing detectors: computed wait, variable wait, cine hold, premature promise
    for subdir, fname, code_text, needle in (
        ("computed", "shots01_calc.py", "class S:\n    def construct(self):\n        self.wait(2.5 + 3.0)\n", "5.50"),
        ("var_wait", "shots02_var.py", "class S:\n    def construct(self):\n        gap = 5.25\n        self.wait(gap)\n", "5.25"),
        ("cine_hold", "shots03_cine.py", "def build(self, p):\n    hold_s = 4.6\n    cine(self, p, hold=hold_s)\n", "4.60"),
    ):
        d = tmp_path / subdir
        d.mkdir()
        (d / fname).write_text(code_text, encoding="utf-8")
        r = qc_local.check_retention_pacing(repo_root=d)
        assert r["ok"] is False
        assert any(needle in v for v in r["violations"])

    d4 = tmp_path / "promise"
    (d4 / "video").mkdir(parents=True)
    (d4 / "shots01_ok.py").write_text("class S:\n    def construct(self):\n        self.wait(0.5)\n", encoding="utf-8")
    (d4 / "video" / "script-round36.txt").write_text(
        "See our next episode in January 2027 for the full results.\n", encoding="utf-8"
    )
    r4 = qc_local.check_retention_pacing(repo_root=d4)
    assert r4["ok"] is False
    assert any("January 2027" in v for v in r4["violations"])


def test_pyproject_makefile_readme_and_shot_helpers_resampling():
    data = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    pytest_cfg = data["tool"]["pytest"]["ini_options"]
    assert pytest_cfg["testpaths"] == ["tests", "template/tests"]
    assert pytest_cfg["pythonpath"] == ["."]

    mk_text = (REPO_ROOT / "Makefile").read_text(encoding="utf-8")
    assert "pipeline/build_video.py --preflight" in mk_text
    for target in ("stems:", "package:", "thumbnails:", "qc:"):
        assert target in mk_text

    readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
    for token in ("make preflight", "make test", "make qc", "pipeline/qc_local.py", "make stems", "make package", "make thumbnails"):
        assert token in readme
    assert "IMAGE-SOURCES.md" not in readme
    for banned in _BANNED_DISCLAIMERS:
        assert banned not in readme

    sh_src = (REPO_ROOT / "components" / "shot_helpers.py").read_text(encoding="utf-8")
    assert "Image.BICUBIC" not in sh_src
    assert sh_src.count("Image.Resampling.BICUBIC") == 3


def _run_workflow_with_mock_gh(tmp_path: Path, mock_gh_body: str):
    wf_text = (REPO_ROOT / ".github" / "workflows" / "instant-merge.yml").read_text(encoding="utf-8")
    script = _extract_workflow_bash(wf_text)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir(parents=True, exist_ok=True)
    gh_path = bin_dir / "gh"
    gh_path.write_text("#!/usr/bin/env bash\n" + mock_gh_body, encoding="utf-8")
    gh_path.chmod(gh_path.stat().st_mode | stat.S_IXUSR)

    env = os.environ.copy()
    env["PATH"] = f"{bin_dir}:{env.get('PATH', '')}"
    env["PR_NUMBER"] = "99"
    env["PR_URL"] = "https://github.com/mustafa-phd/manim/pull/99"
    env["GITHUB_REPOSITORY"] = "mustafa-phd/manim"
    env["HEAD_SHA"] = "deadbeef1234567890"
    env["GH_TOKEN"] = "fake-token"
    env["EVENT_NAME"] = "pull_request"

    return subprocess.run(["bash", "-c", script], env=env, capture_output=True, text=True, timeout=30)


def test_instant_merge_concurrency_dirty_exit_and_403_fail_fast(tmp_path):
    wf_text = (REPO_ROOT / ".github" / "workflows" / "instant-merge.yml").read_text(encoding="utf-8")
    conc_m = re.search(r"concurrency:\s*\n\s*group:\s*(.+)\n\s*cancel-in-progress:\s*(\w+)", wf_text)
    assert conc_m is not None
    assert "pull_request.number" in conc_m.group(1) or "inputs.pr_number" in conc_m.group(1)
    assert conc_m.group(2) == "false"

    res_dirty = _run_workflow_with_mock_gh(
        tmp_path / "dirty",
        """
if [ "$1" = "api" ] && [ "$2" = "repos/mustafa-phd/manim" ]; then printf '%s\\n' "--squash"; exit 0; fi
if [ "$1" = "pr" ] && [ "$2" = "view" ]; then printf 'OPEN\\tfalse\\tCONFLICTING\\tDIRTY\\tdeadbeef1234567890\\tfalse\\n'; exit 0; fi
exit 0
""",
    )
    assert res_dirty.returncode != 0
    assert "Auto-merge failed (merge conflict)" in res_dirty.stderr

    counter_file = tmp_path / "merge_calls.count"
    res_403 = _run_workflow_with_mock_gh(
        tmp_path / "http403",
        f"""
if [ "$1" = "api" ] && [ "$2" = "repos/mustafa-phd/manim" ]; then printf '%s\\n' "--squash" "--merge"; exit 0; fi
if [ "$1" = "pr" ] && [ "$2" = "view" ]; then printf 'OPEN\\tfalse\\tMERGEABLE\\tCLEAN\\tdeadbeef1234567890\\tfalse\\n'; exit 0; fi
if [ "$1" = "pr" ] && [ "$2" = "merge" ]; then echo "1" >> "{counter_file}"; echo "GraphQL: HTTP 403 Forbidden" >&2; exit 1; fi
exit 0
""",
    )
    assert res_403.returncode != 0
    assert "authentication/permission failure" in res_403.stderr
    assert len(counter_file.read_text(encoding="utf-8").splitlines()) == 1


def test_qc_local_audit_clips_directory_and_live_delivery_clips_hd(tmp_path):
    Image = pytest.importorskip("PIL.Image")
    from pipeline import qc_local

    ep_dir = tmp_path / "videos" / "ep-clips"
    ch_dir = ep_dir / "chapters"
    ch_dir.mkdir(parents=True)
    (ch_dir / "shots01_a.py").write_text(
        "class Scene: pass\nclass S01One(Scene):\n    pass\nclass S02Two(Scene):\n    pass\nclass S03Three(Scene):\n    pass\n",
        encoding="utf-8",
    )

    missing_strict = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True)
    assert missing_strict["ok"] is False and missing_strict["declared_scenes_count"] == 3
    missing_opt = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=False)
    assert missing_opt["ok"] is True and missing_opt["status"] == "SKIPPED_MISSING"

    clips_dir = ep_dir / "clips"
    clips_dir.mkdir(parents=True)
    for name in ("ch01_S01One.png", "S02Two.png"):
        Image.new("RGB", (1280, 720), (18, 0, 43)).save(clips_dir / name, format="PNG")

    partial = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=False)
    assert partial["ok"] is True and partial["missing_scenes"] == ["S03Three"]
    partial_full = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert partial_full["ok"] is False

    Image.new("RGB", (1920, 1080), (18, 0, 43)).save(clips_dir / "ch01_S03Three.png", format="PNG")
    bad_dim = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert bad_dim["ok"] is False and len(bad_dim["non_hd_files"]) == 1

    Image.new("RGB", (1280, 720), (18, 0, 43)).save(clips_dir / "ch01_S03Three.png", format="PNG")
    full_ok = qc_local.audit_clips_directory(ep_dir, repo_root=tmp_path, require_exists=True, require_full_coverage=True)
    assert full_ok["ok"] is True and full_ok["coverage_pct"] == 100.0
    assert "CLIPS HD AUDIT: PASS" in qc_local.format_clips_audit_report(full_ok)

    live = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert live["ok"] is True and live["checks"]["clips_hd"]["ok"] is True
    assert live["checks"]["clips_hd"]["declared_scenes_count"] == 140


def test_wave24a_flash_screener_catches_seam_straddling_flashes():
    np = pytest.importorskip("numpy")
    w, h = 60, 36  # cleanly divisible by 2, 3, 4, 6
    bg = (18, 0, 43)
    bright = (255, 255, 255)

    # 12x8 flashing patch (96 px = 4.4% of frame) centered directly on the center crosshair
    # (x=24..36, y=14..22), straddling BOTH the 2x2 quadrant seam AND 3x3 grid seams.
    # In every non-overlapping 2x2 quadrant it is only 24/540 = 4.4% (< 25%);
    # in the center 3x3 cell it is 96/240 = 40% — so also test a patch centered on (w//3, h//3) = (20, 12)
    # where non-overlapping 3x3 cells each see only 1/4 of the patch (~10% < 25%), while the
    # half-step shifted 3x3 window sees 100% of the patch (>= 25%).
    def _patch_frame(cx: int, cy: int, pw: int, ph: int, color):
        arr = bytearray()
        x0, x1 = cx - pw // 2, cx + pw // 2
        y0, y1 = cy - ph // 2, cy + ph // 2
        for y in range(h):
            for x in range(w):
                arr.extend(color if (x0 <= x < x1 and y0 <= y < y1) else bg)
        return bytes(arr)

    dark_f = _solid_frame(w, h, bg)
    seam_f = _patch_frame(w // 3, h // 3, 10, 8, bright)  # 80 px: 20 px per adjacent 3x3 cell (8.3% < 25%), 80/240 = 33.3% >= 25% in shifted window
    strobe = [dark_f if (i // 5) % 2 == 0 else seam_f for i in range(60)]

    # Use high full-frame area_threshold=0.50 so ONLY localized 10-degree block detection can trigger
    res_np = qc_core.analyze_rgb_frames(strobe, sample_fps=60, area_threshold=0.50, width=w, height=h)
    assert res_np["pass"] is False
    assert res_np["localized_block_triggered"] is True
    assert res_np["general_flash"]["max_transitions_in_1s"] > 6

    # Pure-Python and NumPy paths must agree bit-for-bit on seam-straddling flashes
    pure_out = qc_core._analyze_rgb_frames_pure(strobe, 0.50, width=w, height=h)
    np_out = qc_core._analyze_rgb_frames_numpy(strobe, np, 0.50, width=w, height=h)
    assert pure_out == np_out


# ---------------------------------------------------------------------------
# 7. Wave 24D: Single-Pass PNG Decode, CSV Keyframe Probe, Flash Deduplication,
#    JPEG Fast-Path & Headless Collection Safety
# ---------------------------------------------------------------------------

def test_wave24d_audit_rendered_pngs_single_pass_png_decode(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    Image = pytest.importorskip("PIL.Image")
    clean_png = tmp_path / "clean.png"
    im_clean = Image.new("RGB", (320, 180), (18, 0, 43))
    for y in range(40, 120):
        for x in range(80, 240):
            im_clean.putpixel((x, y), (240, 210, 90))
    im_clean.save(clean_png)

    bad_png = tmp_path / "bad.png"
    im_bad = Image.new("RGB", (320, 180), (255, 255, 255))
    im_bad.save(bad_png)

    open_calls: list[str] = []
    orig_open = Image.open

    def _spy_open(fp, *args, **kwargs):
        open_calls.append(Path(fp).name)
        return orig_open(fp, *args, **kwargs)

    monkeypatch.setattr(Image, "open", _spy_open)
    res = qc_local.audit_rendered_pngs([clean_png, bad_png])
    assert open_calls == ["clean.png", "bad.png"], f"Expected 1 Image.open per PNG, got {open_calls}"
    assert res["ok"] is False
    assert len(res["results"]) == 2
    assert res["results"][0]["ok"] is True
    assert res["results"][0]["visual_qc"]["ok"] is True
    assert res["results"][1]["ok"] is False
    assert res["results"][1]["visual_qc"]["ok"] is False


def test_wave24d_probe_export_keyframes_compact_csv_and_safe_paths(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    seen_cmds: list[list[str]] = []

    def _fake_run(cmd, **kwargs):
        seen_cmds.append(list(cmd))
        assert kwargs.get("timeout", 0) > 0
        csv_out = "0.000000,K__\n0.016667,___\n0.033333,___\n0.050000,K__\n0.066667,___\n"
        return subprocess.CompletedProcess(cmd, 0, stdout=csv_out, stderr="")

    monkeypatch.setattr(qc_local.subprocess, "run", _fake_run)
    stats = qc_local._probe_export_keyframes("-leading_dash.mp4", timeout=15)
    assert stats == {"total_frames": 5, "keyframe_indices": [0, 3], "max_gop_frames": 3}
    assert qc_local.probe_keyframes is qc_local._probe_export_keyframes

    cmd = seen_cmds[0]
    assert "-show_entries" in cmd and "packet=pts_time,flags" in cmd
    assert "-of" in cmd and "csv=p=0" in cmd
    assert "json" not in cmd
    assert "-i" in cmd and cmd[cmd.index("-i") + 1] == "./-leading_dash.mp4"

    with pytest.raises(ValueError, match="control characters"):
        qc_local._probe_export_keyframes("bad\npath.mp4")

    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        monkeypatch.undo()
        mp4 = tmp_path / "gop_test.mp4"
        enc = subprocess.run(
            [
                "ffmpeg", "-hide_banner", "-v", "error", "-y",
                "-f", "lavfi", "-i", "color=c=0x12002B:s=160x90:d=0.6:r=10",
                "-c:v", "libx264", "-g", "3", "-keyint_min", "3", "-sc_threshold", "0",
                "-pix_fmt", "yuv420p", str(mp4),
            ],
            capture_output=True, text=True, timeout=30,
        )
        assert enc.returncode == 0, enc.stderr
        real_stats = qc_local._probe_export_keyframes(mp4, timeout=15)
        assert real_stats["total_frames"] == 6
        assert real_stats["keyframe_indices"] == [0, 3]
        assert real_stats["max_gop_frames"] == 3


def test_wave24d_qc_local_flash_helpers_deduplicated_from_qc_core():
    flash_helpers = (
        "_resolve_flash_sample_fps",
        "_grid_block_slices",
        "_worst_1s_opposing_transitions",
        "_analyze_rgb_frames_numpy",
        "_analyze_rgb_frames_pure",
        "analyze_rgb_frames",
        "_stream_rgb24_frames",
        "flash_screen",
    )
    for name in flash_helpers:
        assert getattr(qc_local, name) is getattr(qc_core, name), (
            f"qc_local.{name} must be imported directly from pipeline.qc_core"
        )

    qc_tree = ast.parse((REPO_ROOT / "pipeline" / "qc_local.py").read_text(encoding="utf-8"))
    local_defs = {
        node.name
        for node in ast.walk(qc_tree)
        if isinstance(node, ast.FunctionDef) and node.name in set(flash_helpers)
    }
    assert local_defs == set(), f"Found duplicated flash helpers in pipeline/qc_local.py: {sorted(local_defs)}"


def test_wave24d_export_youtube_upload_jpeg_fast_path_and_lazy_resize(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
):
    Image = pytest.importorskip("PIL.Image")
    from pipeline import thumbnail_gen as tg

    # Clean indigo cover fits well under 2 MB at quality=95: must finish in 1 encode & 0 resizes
    clean_img = Image.new("RGB", (3840, 2160), (18, 0, 43))
    encode_calls: list[tuple[tuple[int, int], int, int]] = []
    resize_calls: list[tuple[int, int]] = []
    orig_encode = tg._encode_jpeg_bytes
    orig_resize = Image.Image.resize

    def _spy_encode(rgb_img, quality, subsampling=0):
        encode_calls.append((rgb_img.size, int(quality), int(subsampling)))
        return orig_encode(rgb_img, quality=quality, subsampling=subsampling)

    def _spy_resize(self, size, *args, **kwargs):
        resize_calls.append(tuple(size))
        return orig_resize(self, size, *args, **kwargs)

    monkeypatch.setattr(tg, "_encode_jpeg_bytes", _spy_encode)
    monkeypatch.setattr(Image.Image, "resize", _spy_resize)

    dest_fast = tmp_path / "fast.jpg"
    meta_fast = tg.export_youtube_upload_jpeg(clean_img, dest_fast, max_bytes=2_000_000)
    assert dest_fast.is_file()
    assert meta_fast["youtube_upload_quality"] == 95
    assert meta_fast["youtube_upload_bytes"] <= 2_000_000
    assert len(encode_calls) == 1, f"Expected single-pass encode at q=95, got {encode_calls}"
    assert encode_calls[0] == ((3840, 2160), 95, 0)
    assert resize_calls == [], f"Expected zero wasted 1080p resizes, got {resize_calls}"

    # Tight budget on high-entropy image: verify binary search respects max_bytes and only resizes when needed
    np = pytest.importorskip("numpy")
    rng = np.random.default_rng(42)
    noisy = Image.fromarray(rng.integers(0, 256, size=(2160, 3840, 3), dtype=np.uint8), mode="RGB")
    encode_calls.clear()
    resize_calls.clear()
    dest_tight = tmp_path / "tight.jpg"
    meta_tight = tg.export_youtube_upload_jpeg(noisy, dest_tight, max_bytes=250_000)
    assert dest_tight.is_file()
    assert meta_tight["youtube_upload_bytes"] <= 250_000
    assert len(resize_calls) == 1
    assert meta_tight["youtube_upload_width"] == tg.FACEBOOK_THUMB_WIDTH
    assert meta_tight["youtube_upload_height"] == tg.FACEBOOK_THUMB_HEIGHT


def test_wave24d_headless_collection_without_optional_deps():
    code = (
        "import sys\n"
        "for m in ('manim', 'PIL', 'PIL.Image', 'numpy', 'cairosvg', 'tkinter'):\n"
        "    sys.modules[m] = None\n"
        "import pytest\n"
        "sys.exit(pytest.main(['tests/test_suite_qc_perf_security.py', '--collect-only', '-q']))\n"
    )
    res = subprocess.run(
        [sys.executable, "-c", code],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert res.returncode == 0, f"Headless pytest collection failed:\n{res.stdout}\n{res.stderr}"


