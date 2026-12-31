"""Ensure repository root precedes episode dir on sys.path and centralize dependency guards."""
import ast
import copy
import importlib
import json
import math
import shutil
import struct
import subprocess
import sys
import types
import zlib
from collections.abc import Iterable
from contextlib import redirect_stderr, redirect_stdout
from functools import lru_cache
from pathlib import Path
from types import MappingProxyType

import pytest

REPO_ROOT = str(Path(__file__).resolve().parent.parent)
EPISODE_DIR = str(Path(__file__).resolve().parent.parent / "videos" / "iraq-digital-govt")
for _p in (EPISODE_DIR, REPO_ROOT):
    if _p in sys.path:
        sys.path.remove(_p)
    sys.path.insert(0, _p)

_DEFAULT_FRAME_WIDTH = 16.0 * 8.0 / 9.0
_DEFAULT_FRAME_HEIGHT = 8.0


@lru_cache(maxsize=16)
def _has_module(mod_name: str) -> bool:
    try:
        importlib.import_module(mod_name)
        return True
    except Exception:
        return False


@lru_cache(maxsize=2)
def _has_raqm() -> bool:
    try:
        from PIL import features

        return bool(features.check("raqm"))
    except Exception:
        return False


@lru_cache(maxsize=2)
def _has_ffmpeg() -> bool:
    return bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))


@lru_cache(maxsize=2)
def _has_ffmpeg_libx265() -> bool:
    if not shutil.which("ffmpeg"):
        return False
    try:
        proc = subprocess.run(
            ["ffmpeg", "-hide_banner", "-encoders"],
            capture_output=True,
            text=True,
            timeout=15,
            check=False,
        )
        return proc.returncode == 0 and "libx265" in proc.stdout
    except Exception:
        return False


@lru_cache(maxsize=2)
def _has_pyav_libvmaf() -> bool:
    try:
        import av
    except Exception:
        return False
    if "libvmaf" not in getattr(av.filter, "filters_available", set()):
        return False
    return bool(list(Path(av.__file__).resolve().parent.parent.glob("av.libs/libavfilter*")))


def pytest_configure(config):
    """Register centralized dependency markers used across root test suites."""
    config.addinivalue_line("markers", "requires_manim: skip test when manim is unavailable")
    config.addinivalue_line("markers", "requires_pil: skip test when Pillow (PIL) is unavailable")
    config.addinivalue_line("markers", "requires_raqm: skip test when Pillow libraqm shaping is unavailable")
    config.addinivalue_line("markers", "requires_numpy: skip test when NumPy is unavailable")
    config.addinivalue_line("markers", "requires_ffmpeg: skip test when ffmpeg/ffprobe are unavailable")
    config.addinivalue_line("markers", "requires_ffmpeg_libx265: skip test when ffmpeg+libx265 is unavailable")
    config.addinivalue_line("markers", "requires_pyav: skip test when PyAV with bundled libvmaf is unavailable")


def pytest_runtest_setup(item):
    """Enforce centralized dependency markers before running each test."""
    if item.get_closest_marker("requires_manim") and not _has_module("manim"):
        pytest.skip("manim required")
    if item.get_closest_marker("requires_pil") and not _has_module("PIL.Image"):
        pytest.skip("Pillow (PIL.Image) required")
    if item.get_closest_marker("requires_raqm") and not _has_raqm():
        pytest.skip("Pillow RAQM not available")
    if item.get_closest_marker("requires_numpy") and not _has_module("numpy"):
        pytest.skip("NumPy required")
    if item.get_closest_marker("requires_ffmpeg") and not _has_ffmpeg():
        pytest.skip("ffmpeg/ffprobe required")
    if item.get_closest_marker("requires_ffmpeg_libx265") and not _has_ffmpeg_libx265():
        pytest.skip("FFmpeg with libx265 required")
    if item.get_closest_marker("requires_pyav") and not _has_pyav_libvmaf():
        pytest.skip("PyAV (av) with bundled libvmaf required")


@pytest.fixture(scope="session")
def pil_image():
    """Return PIL.Image module or skip cleanly when Pillow is unavailable."""
    return pytest.importorskip("PIL.Image")


@pytest.fixture(scope="session")
def pil_draw():
    """Return PIL.ImageDraw module or skip cleanly when Pillow is unavailable."""
    return pytest.importorskip("PIL.ImageDraw")


@pytest.fixture(scope="session")
def pil_filter():
    """Return PIL.ImageFilter module or skip cleanly when Pillow is unavailable."""
    return pytest.importorskip("PIL.ImageFilter")


@pytest.fixture(scope="session")
def np_mod():
    """Return numpy module or skip cleanly when NumPy is unavailable."""
    return pytest.importorskip("numpy")


@pytest.fixture(autouse=True)
def _restore_manim_frame_config():
    """Ensure global Manim frame_width/frame_height stay at canonical 16:9 across tests."""
    yield
    manim_module = sys.modules.get("manim")
    if manim_module is not None and hasattr(manim_module, "config"):
        manim_module.config.frame_width = _DEFAULT_FRAME_WIDTH
        manim_module.config.frame_height = _DEFAULT_FRAME_HEIGHT


@pytest.fixture
def clean_synthetic_portrait(pil_image, pil_draw):
    """Return a clean 256x384 (2:3) synthetic portrait with sharp face-ROI and natural torso texture."""
    im = pil_image.new("RGB", (256, 384), (70, 75, 85))
    draw = pil_draw.Draw(im)
    for x in range(0, 256, 8):
        shade = 60 + (x * 19) % 45
        draw.line([(x, 0), (x + 12, 60)], fill=(shade, shade + 4, shade + 8), width=3)
    draw.ellipse((74, 58, 182, 198), fill=(190, 150, 130), outline=(40, 30, 25), width=3)
    draw.ellipse((96, 102, 118, 118), fill=(25, 25, 25))
    draw.ellipse((138, 102, 160, 118), fill=(25, 25, 25))
    draw.line([(104, 158), (152, 158)], fill=(60, 30, 30), width=4)
    for y in range(66, 190, 10):
        draw.line([(84, y), (172, y + 3)], fill=(120 + (y % 50), 90, 80), width=2)
    for y in range(240, 384, 6):
        for x in range(0, 256, 10):
            c = 35 + ((x + y * 3) % 30)
            draw.rectangle((x, y, x + 5, y + 3), fill=(c, c + 3, c + 8))
    return im


@pytest.fixture
def audit_single_portrait(tmp_path):
    """Return a helper that writes a single portrait under an isolated repo root and runs qc_local.audit_portraits."""
    import json

    from pipeline import qc_local

    def _run(name: str, im, metadata: dict | None = None, **kwargs) -> dict:
        import hashlib

        root = tmp_path / name
        ep_cfg = root / "videos" / qc_local.DEFAULT_EPISODE_SLUG / "episode_config.py"
        ep_cfg.parent.mkdir(parents=True, exist_ok=True)
        ep_cfg.write_text(f'PORTRAIT_REGISTRY = {{"s": "{name}.png"}}\n', encoding="utf-8")
        p = root / "assets" / "people" / f"{name}.png"
        p.parent.mkdir(parents=True, exist_ok=True)
        im.save(p, "PNG")
        if metadata is None:
            metadata = {
                "portraits": {
                    f"{name}.png": {
                        "sha256": hashlib.sha256(p.read_bytes()).hexdigest(),
                        "capture_type": "formal_headshot",
                        "pose": "composed_non_speaking",
                        "source_url": f"https://upload.wikimedia.org/wikipedia/commons/a/a1/{name}.png",
                    }
                }
            }
        (root / "assets" / "people" / "portraits_metadata.json").write_text(
            json.dumps(metadata), encoding="utf-8"
        )
        return qc_local.audit_portraits(repo_root=root, **kwargs)

    return _run


@pytest.fixture
def make_ffprobe_payload():
    """Return a factory building synthetic ffprobe JSON dicts for export QC tests."""

    def _build(
        w: int,
        h: int,
        level: int,
        bitrate_bps: int,
        *,
        hevc: bool = False,
        codec_name: str | None = None,
        codec_tag_string: str | None = None,
        color_transfer: str = "bt709",
        color_space: str = "bt709",
        color_primaries: str = "bt709",
        pix_fmt: str = "yuv420p",
        profile: str | None = None,
        color_range: str | None = "tv",
        duration: str = "10.0",
        fps: str = "60/1",
        avg_frame_rate: str | None = None,
        sample_aspect_ratio: str | None = "1:1",
        display_aspect_ratio: str | None = "16:9",
        chroma_location: str | None = "left",
        audio_channels: int | None = 2,
        audio_bitrate_bps: int | None = None,
        format_tags: dict | None = None,
        format_bitrate_bps: int | None = None,
    ) -> dict:
        v_stream = {
            "codec_type": "video",
            "codec_name": codec_name or ("hevc" if hevc else "h264"),
            "codec_tag_string": codec_tag_string or ("hvc1" if hevc else "avc1"),
            "profile": profile or ("Main" if hevc else "High"),
            "width": w,
            "height": h,
            "r_frame_rate": fps,
            "avg_frame_rate": fps if avg_frame_rate is None else avg_frame_rate,
            "level": level,
            "field_order": "progressive",
            "pix_fmt": pix_fmt,
            "color_space": color_space,
            "color_primaries": color_primaries,
            "color_transfer": color_transfer,
            "duration": duration,
            "bit_rate": str(bitrate_bps),
        }
        if color_range is not None:
            v_stream["color_range"] = color_range
        if sample_aspect_ratio is not None:
            v_stream["sample_aspect_ratio"] = sample_aspect_ratio
        if display_aspect_ratio is not None:
            v_stream["display_aspect_ratio"] = display_aspect_ratio
        if chroma_location is not None:
            v_stream["chroma_location"] = chroma_location
        eff_audio_bitrate = (384000 if hevc else 256000) if audio_bitrate_bps is None else audio_bitrate_bps
        a_stream = {
            "codec_type": "audio",
            "codec_name": "aac",
            "profile": "LC",
            "sample_rate": "48000",
            "duration": duration,
            "bit_rate": str(eff_audio_bitrate),
        }
        if audio_channels is not None:
            a_stream["channels"] = audio_channels
        fmt: dict = {
            "duration": duration,
            "bit_rate": str(bitrate_bps if format_bitrate_bps is None else format_bitrate_bps),
        }
        if format_tags is not None:
            fmt["tags"] = dict(format_tags)
        return {"format": fmt, "streams": [v_stream, a_stream]}

    return _build


def _png_chunk(tag: bytes, data: bytes) -> bytes:
    """Build a single PNG chunk with length, 4-byte tag, payload, and CRC32."""
    return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)


def _build_png_bytes(
    width: int = 64,
    height: int = 36,
    *,
    alpha: bool = False,
    pad_bytes: int = 0,
    include_iccp: bool = False,
    cicp: bytes | None = None,
    include_idat: bool = True,
) -> bytes:
    """Build a valid minimal PNG using stdlib only (no Pillow required)."""
    ctype = 6 if alpha else 2
    ihdr = struct.pack(">IIBBBBB", width, height, 8, ctype, 0, 0, 0)
    parts = [b"\x89PNG\r\n\x1a\n", _png_chunk(b"IHDR", ihdr)]
    if include_iccp:
        parts.append(_png_chunk(b"iCCP", b"sRGB\x00\x00" + zlib.compress(b"x" * 16)))
    if cicp is not None:
        parts.append(_png_chunk(b"cICP", bytes(cicp)))
    if pad_bytes > 0:
        parts.append(_png_chunk(b"tEXt", b"pad\x00" + (b"a" * pad_bytes)))
    if include_idat:
        px = b"\x12\x00\x2b\xff" if alpha else b"\x12\x00\x2b"
        raw_scanlines = (b"\x00" + px * width) * height
        parts.append(_png_chunk(b"IDAT", zlib.compress(raw_scanlines)))
    parts.append(_png_chunk(b"IEND", b""))
    return b"".join(parts)


@pytest.fixture
def make_png_bytes():
    """Return a shared stdlib PNG byte builder (`(width, height, ...) -> bytes`)."""
    return _build_png_bytes


class FakeHttpResponse:
    """Lightweight HTTP response stub supporting json(), read(), context-manager, bounded bytes, and streaming."""

    def __init__(
        self,
        status_code: int = 200,
        *,
        json_payload=None,
        content: bytes = b"",
        headers: dict | None = None,
        bounded_content: bytes | None = None,
        url: str = "",
        chunks: Iterable[bytes] | None = None,
        on_close=None,
    ):
        self.status_code = status_code
        self.status = status_code
        self._json_payload = json_payload
        self.content = content
        self.headers = dict(headers or {})
        self._url = url
        self._chunks = list(chunks) if chunks is not None else None
        self._on_close = on_close
        self.closed = False
        self.read_limits: list[int | None] = []
        if bounded_content is not None:
            self._bounded_content = bounded_content

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
        return False

    def read(self, n: int | None = None) -> bytes:
        self.read_limits.append(n)
        if n is None or n < 0:
            return self.content
        return self.content[:n]

    def geturl(self) -> str:
        return self._url

    def json(self):
        return self._json_payload() if callable(self._json_payload) else self._json_payload

    def iter_content(self, chunk_size: int = 8192):
        if self._chunks is not None:
            yield from self._chunks
            return
        if self.content:
            yield self.content

    def close(self):
        self.closed = True
        if callable(self._on_close):
            self._on_close()

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


class FakeUrllib3HTTPSConnection:
    """Minimal urllib3 HTTPSConnection stub for SSRF/pinned-IP tests."""

    def __init__(self, host, port=443, timeout=None, source_address=None, socket_options=None, **kw):
        self.host = host
        self.port = port
        self.timeout = timeout
        self.source_address = source_address
        self.socket_options = socket_options

    def _new_conn(self):
        return ("real", self.host, self.port)


class FakeRGBImage:
    """Minimal RGB image double supporting resize/crop/convert/getextrema/tobytes without Pillow."""

    def __init__(self, rgb: tuple[int, int, int] = (20, 20, 20), size: tuple[int, int] = (128, 72), mode: str = "RGB"):
        self.mode = mode
        self.size = size
        self.width, self.height = size
        self._rgb = rgb

    def resize(self, size, *_a, **_kw):
        return FakeRGBImage(self._rgb, size=size, mode=self.mode)

    def crop(self, *_a, **_kw):
        return self

    def convert(self, mode="RGB", *_a, **_kw):
        return FakeRGBImage(self._rgb, size=self.size, mode=mode)

    def getextrema(self):
        if self.mode == "L":
            return (self._rgb[0], self._rgb[0])
        return tuple((c, c) for c in self._rgb)

    def tobytes(self):
        if self.mode == "L":
            return bytes([self._rgb[0]]) * (self.width * self.height)
        return bytes(self._rgb) * (self.width * self.height)


class FakeBombImage:
    """Minimal decompression-bomb image double for 64MP guard tests."""

    def __init__(self, size: tuple[int, int] = (9000, 9000)):
        self.size = size

    def close(self):
        pass

    def load(self):
        raise AssertionError("load() must not be called on >64MP decompression bomb")

    def convert(self, *_a, **_kw):
        raise AssertionError("convert() must not be called on >64MP decompression bomb")


@pytest.fixture
def make_fake_http_get():
    """Return a factory building URL-routed `_safe_http_get` stubs with optional call recording."""

    def _factory(
        routes: dict[str, object] | Iterable[tuple[str, object]],
        *,
        default_status: int = 404,
        record_to: list | None = None,
    ):
        items = list(routes.items()) if isinstance(routes, dict) else list(routes)

        def _get(url, _allowed, **kw):
            if record_to is not None:
                record_to.append((url, kw.get("headers"), kw.get("max_bytes")))
            for pattern, target in items:
                if pattern in url:
                    if callable(target):
                        target = target(url, **kw)
                    if isinstance(target, FakeHttpResponse):
                        return target
                    if isinstance(target, (bytes, bytearray)):
                        raw = bytes(target)
                        return FakeHttpResponse(
                            206,
                            content=raw,
                            bounded_content=raw,
                            headers={"Content-Type": "image/jpeg"},
                        )
                    return FakeHttpResponse(200, json_payload=target)
            return FakeHttpResponse(default_status, json_payload={}, content=b"")

        return _get

    return _factory


@pytest.fixture
def make_fake_resolve_background():
    """Return a factory building `resolve_aesthetic_background` or DNS-resolve stubs."""

    def _factory(
        *,
        result_builder=None,
        record_dims: list | None = None,
        record_kwargs: dict | None = None,
        write_bytes: bytes | None = None,
        dns_ip: str | None = None,
    ):
        if dns_ip is not None:
            def _dns(url, _allowed, resolve_dns: bool = True):
                return url, (dns_ip,), ()

            return _dns

        def _resolve(norm_rel, dest_path, **kwargs):
            if record_dims is not None:
                record_dims.append((kwargs.get("min_width"), kwargs.get("min_height")))
            if record_kwargs is not None:
                record_kwargs.update(kwargs)
            if write_bytes is not None:
                Path(dest_path).write_bytes(write_bytes)
            if callable(result_builder):
                return result_builder(norm_rel, dest_path, **kwargs)
            return {"path": norm_rel}

        return _resolve

    return _factory


@pytest.fixture
def make_fake_subprocess_run():
    """Return a factory building `subprocess.run` stubs with optional command/env capture and hooks."""

    def _factory(
        *,
        stdout: str = "",
        stderr: str = "",
        returncode: int = 0,
        record_cmds: list | None = None,
        record_env: dict | None = None,
        on_call=None,
    ):
        def _run(cmd, **kw):
            if record_cmds is not None:
                record_cmds.append(list(cmd))
            if record_env is not None and kw.get("env"):
                record_env.update(kw["env"])
            if callable(on_call):
                ret = on_call(cmd, **kw)
                if ret is not None:
                    return ret
            return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr=stderr)

        return _run

    return _factory


@pytest.fixture
def patch_reveal_text_stubs(monkeypatch):
    """Patch `write_rtl` and `pop_in` on `components.layout` and `components.arabic`, returning recorded events."""

    def _patch(*, include_duration: bool = False):
        from components import arabic as ar_mod
        from components import layout as layout_mod

        events: list[tuple] = []

        def _fake_write_rtl(mob, run_time=0.9, word_timestamps=None, total_duration=None, **_kw):
            dur = float(total_duration if total_duration is not None else run_time)
            if include_duration:
                events.append(("write_rtl", word_timestamps, dur))
                return ("WRITE", mob)
            events.append(("write_rtl", word_timestamps))
            return ("WRITE", mob, dur)

        def _fake_pop_in(mob, run_time=0.35, **_kw):
            if include_duration:
                events.append(("pop_in", None, float(run_time)))
                return ("POP", mob)
            events.append(("pop_in", None))
            return ("POP", mob, run_time)

        for mod in (layout_mod, ar_mod):
            monkeypatch.setattr(mod, "write_rtl", _fake_write_rtl)
            monkeypatch.setattr(mod, "pop_in", _fake_pop_in)
        return events

    return _patch


@pytest.fixture
def make_fake_svg_rasterizer(pil_image):
    """Return a factory building `_rasterize_svg_to_png` stubs writing synthetic RGBA PNGs."""

    def _factory(*, fixed_size: int | None = None, fill=(240, 180, 41, 255), center_pixel=None, counter: dict | None = None):
        def _rast(_src, dst, size=600):
            if counter is not None:
                counter["n"] = counter.get("n", 0) + 1
            dim = fixed_size if fixed_size is not None else size
            img = pil_image.new("RGBA", (dim, dim), fill)
            if center_pixel is not None:
                img.putpixel((dim // 2, dim // 2), center_pixel)
            img.save(dst)
            return True

        return _rast

    return _factory


def _pack_mp4_box(box_type: bytes, payload: bytes = b"") -> bytes:
    """Build a minimal ISO BMFF / MP4 box (`size + 4cc + payload`) for streaming atom tests."""
    import struct

    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


@pytest.fixture
def make_mp4_box():
    """Return a shared ISO BMFF / MP4 box builder (`(box_type, payload=b'') -> bytes`)."""
    return _pack_mp4_box


@pytest.fixture
def make_bt709_mp4():
    """Return a factory building minimal BT.709 nclx ISO-BMFF MP4 bytes with optional trailing boxes."""

    def _build(codec_tag: bytes = b"avc1", extra_boxes: bytes = b"") -> bytes:
        colr = _pack_mp4_box(b"colr", b"nclx" + struct.pack(">HHHB", 1, 1, 1, 0))
        stsd = _pack_mp4_box(b"stsd", struct.pack(">4sI", b"\x00\x00\x00\x00", 1) + _pack_mp4_box(codec_tag, b"\x00" * 78 + colr))
        mdia = _pack_mp4_box(b"hdlr", b"\x00" * 8 + b"vide" + b"\x00" * 12) + _pack_mp4_box(b"minf", _pack_mp4_box(b"stbl", stsd))
        moov = _pack_mp4_box(b"moov", _pack_mp4_box(b"trak", _pack_mp4_box(b"mdia", mdia)))
        return _pack_mp4_box(b"ftyp") + moov + _pack_mp4_box(b"mdat") + extra_boxes

    return _build


@pytest.fixture
def make_panel_box():
    """Return a shared Manim card/panel bounding-box stub factory (lazy-imports Manim)."""

    def _build(
        w: float,
        h: float,
        accent=None,
        *,
        is_right: bool = False,
        content_align: str = "top",
    ):
        from manim import Group, Rectangle

        from components.cards import _build_card_shell
        from components.tokens import C

        acc = C.GOLD if accent is None else accent
        sh = _build_card_shell(w, h, 0.22, C.SURFACE_CARD, 0.90, acc)
        body = Rectangle(width=w - 0.8, height=max(0.4, h - 0.6)).move_to(sh.get_center())
        grp = Group(sh, body)
        grp.shell, grp.content = sh, body
        grp._panel_spec = {
            "width": w,
            "height": h,
            "radius": 0.22,
            "fill": C.SURFACE_CARD,
            "opacity": 0.90,
            "accent": acc,
            "accent_bar": True,
            "content_align": content_align,
            "is_right": is_right,
            "right_pad": 0.36,
        }
        return grp

    return _build


class StubScene:
    """Lightweight headless Manim Scene stub recording add/play/wait/fixed calls and optional updater stepping."""

    def __init__(
        self,
        animate_mode: bool = True,
        *,
        step_updaters: bool = False,
        step_family: bool = False,
        step_count: int = 4,
        step_dt: float | None = None,
        on_play=None,
        on_remove=None,
        **attrs,
    ):
        self.animate_mode = animate_mode
        self._step_updaters_enabled = step_updaters
        self._step_family = step_family
        self._step_count = step_count
        self._step_dt = step_dt
        self._on_play = on_play
        self._on_remove = on_remove
        self.added: list = []
        self.mobjects: list = []
        self.waited: list[float] = []
        self.wait_calls: list[float] = self.waited
        self.fixed: list = []
        self.fixed_in_frame: list = self.fixed
        self._fixed_hud_mobjects: list = []
        self._shot_fixed_hud: tuple = ()
        self.played: list = []
        self.play_calls: list = self.played
        self.updater_ticks: int = 0
        self.time: float = 0.0
        self.camera = types.SimpleNamespace(
            background_color=None,
            get_phi=lambda: 0.0,
            get_theta=lambda: -math.pi / 2.0,
            get_zoom=lambda: 1.0,
            get_frame_center=lambda: [0.0, 0.0, 0.0],
        )
        for k, v in attrs.items():
            setattr(self, k, v)

    def setup(self):
        pass

    def tear_down(self):
        pass

    def add(self, *mobs):
        self.added.extend(mobs)
        for m in mobs:
            if m not in self.mobjects:
                self.mobjects.append(m)
        return self

    def remove(self, *mobs):
        for m in mobs:
            if callable(self._on_remove):
                self._on_remove(m)
            if m in self.mobjects:
                self.mobjects.remove(m)
        return self

    def bring_to_front(self, *_mobs):
        return self

    def bring_to_back(self, *_mobs):
        return self

    def add_fixed_in_frame_mobjects(self, *mobs):
        for m in mobs:
            if m not in self.fixed:
                self.fixed.append(m)
        return self

    def remove_fixed_in_frame_mobjects(self, *mobs):
        rem = {id(m) for m in mobs}
        self.fixed[:] = [m for m in self.fixed if id(m) not in rem]
        return self

    def register_fixed_hud(self, *mobs):
        for m in mobs:
            if m is not None and m not in self._fixed_hud_mobjects:
                self._fixed_hud_mobjects.append(m)
        self.add_fixed_in_frame_mobjects(*mobs)

    def _step_updaters(self, dt: float = 0.05, steps: int = 3):
        for _ in range(steps):
            seen: set[int] = set()
            for root in list(self.mobjects):
                targets = root.get_family() if (self._step_family and hasattr(root, "get_family")) else [root]
                for mob in targets:
                    if id(mob) in seen:
                        continue
                    seen.add(id(mob))
                    for upd in list(getattr(mob, "updaters", [])):
                        try:
                            upd(mob, dt)
                        except TypeError:
                            upd(mob)
                        self.updater_ticks += 1

    def play(self, *args, **kwargs):
        if callable(self._on_play):
            self._on_play(*args, **kwargs)
        run_time = float(kwargs.get("run_time", 0.5))
        if self._step_updaters_enabled:
            self.played.append((args, run_time))
            active_plate = getattr(self, "_active_plate", None)
            for anim in args:
                build = getattr(anim, "build", None)
                if callable(build):
                    built = build()
                    if active_plate is not None and getattr(built, "mobject", None) is active_plate and hasattr(built, "target_mobject"):
                        active_plate.become(built.target_mobject)
                if self._step_family:
                    mob = getattr(anim, "mobject", None)
                    if mob is not None and mob not in self.mobjects:
                        self.mobjects.append(mob)
            dt = self._step_dt if self._step_dt is not None else (run_time / max(1, self._step_count))
            self._step_updaters(dt=dt, steps=self._step_count)
        else:
            self.played.append((args, kwargs))
        return self

    def wait(self, duration: float = 0.0):
        self.waited.append(float(duration))
        if self._step_updaters_enabled:
            if self._step_family:
                dt = self._step_dt if self._step_dt is not None else 0.05
                self._step_updaters(dt=dt, steps=self._step_count)
            else:
                self.play(run_time=duration)
        return self

    def wait_to(self, _cue):
        if self._step_updaters_enabled:
            self._step_updaters(dt=self._step_dt or 0.05, steps=self._step_count)

    def wait_remaining(self, _shot_id, min_pad: float = 0.0):
        if self._step_updaters_enabled:
            self._step_updaters(dt=self._step_dt or 0.05, steps=self._step_count)

    def cue_wait(self, _cue_idx: int):
        self.wait(0.25)

    def finish(self, plate_mob=None):
        self.wait(0.2)

    def dur(self, _key, cap=None):
        return 0.5 if cap is None else min(0.5, cap)


@pytest.fixture
def make_stub_scene():
    """Return a factory creating lightweight headless StubScene instances."""

    def _build(animate_mode: bool = True, **attrs) -> StubScene:
        return StubScene(animate_mode=animate_mode, **attrs)

    return _build


class FakeVec(list):
    """Lightweight 3D vector stub supporting arithmetic without NumPy."""

    def __init__(self, vals):
        super().__init__(float(v) for v in vals)

    def copy(self):
        return FakeVec(self)

    def __neg__(self):
        return FakeVec(-v for v in self)

    def __add__(self, other):
        return FakeVec(a + b for a, b in zip(self, other))

    def __sub__(self, other):
        return FakeVec(a - b for a, b in zip(self, other))

    def __mul__(self, scalar):
        return FakeVec(v * float(scalar) for v in self)

    def __rmul__(self, scalar):
        return self.__mul__(scalar)


class FakeAnimBuilder:
    """Lightweight `.animate` builder recording scale/shift transforms for headless camera tests."""

    def __init__(self, mob):
        self.mob = mob
        self.ops: list[tuple] = []

    def scale(self, factor, about_point=None):
        self.ops.append(("scale", float(factor), FakeVec(about_point if about_point is not None else [0.0, 0.0, 0.0])))
        return self

    def shift(self, vec):
        self.ops.append(("shift", FakeVec(vec)))
        return self

    def apply(self):
        for op in self.ops:
            if op[0] == "scale":
                self.mob.scale(op[1], about_point=op[2])
            elif op[0] == "shift":
                self.mob.shift(op[1])


class FakeMotionController:
    """Lightweight ShotMotionController stub for headless scene/dissolve tests."""

    def __init__(self, *, on_clear_scope=None, suspended=(), events: list | None = None):
        self._on_clear_scope = on_clear_scope
        self._suspended = list(suspended)
        self._events = events
        self.cleared_scopes: list[tuple] = []

    def suspended_targets(self, mobs=(), *_a, **_kw):
        from contextlib import contextmanager

        mobs_list = list(mobs)

        @contextmanager
        def _cm():
            if self._events is not None:
                self._events.append(("enter", len(mobs_list)))
            try:
                yield self._suspended
            finally:
                if self._events is not None:
                    self._events.append(("exit", len(mobs_list)))

        return _cm()

    def clear_scope(self, scope_id=None, *extra_mobs):
        if self._events is not None:
            self._events.append("ctrl.clear_scope")
        if callable(self._on_clear_scope):
            self._on_clear_scope(scope_id, *extra_mobs)
        self.cleared_scopes.append((scope_id, len(extra_mobs)))
        for m in extra_mobs:
            if m is not None and not getattr(m, "_is_brand_logo", False) and getattr(m, "updaters", None):
                m.clear_updaters()


class FakeImageMobject:
    """Minimal ImageMobject opacity double (has pixel_array/set_opacity without VMobject fill/stroke methods)."""

    def __init__(self, opacity: float = 1.0):
        self.opacity = float(opacity)
        self.pixel_array = [255, 255, 255, int(round(255 * self.opacity))]
        self.submobjects: list = []

    def get_family(self):
        return [self]

    def set_opacity(self, alpha: float):
        self.opacity = float(alpha)
        self.pixel_array = [255, 255, 255, int(round(255 * self.opacity))]
        return self


class FakeMobject:
    """Lightweight headless Mobject geometry/style/updater stub (no Manim or NumPy required)."""

    def __init__(
        self,
        *,
        name: str = "",
        width: float = 1.0,
        height: float = 0.5,
        x: float = 0.0,
        y: float = 0.0,
        z: float = 0.0,
        center: tuple[float, float, float] | None = None,
        z_index: float = 0.0,
        text: str = "",
        source_text: str | None = None,
        font_size: float = 36.0,
        fill_color: str | None = None,
        fill_opacity: float = 1.0,
        stroke_color: str | None = None,
        stroke_opacity: float = 1.0,
        stroke_width: float = 0.0,
        opacity: float = 1.0,
        bbox: tuple[float, float, float, float] | None = None,
        submobjects: list | None = None,
        updaters: list | None = None,
        on_clear_updaters=None,
        **attrs,
    ):
        self.name = name
        self._w = float(width)
        self._h = float(height)
        if center is not None:
            self._x, self._y = float(center[0]), float(center[1])
            self._z = float(center[2]) if len(center) > 2 else 0.0
        else:
            self._x, self._y, self._z = float(x), float(y), float(z)
        self.z_index = z_index
        self.text = text
        self.source_text = name if source_text is None else source_text
        self.font_size = float(font_size)
        self.fill_color = fill_color
        self.fill_opacity = float(fill_opacity)
        self.stroke_color = stroke_color
        self.stroke_opacity = float(stroke_opacity)
        self.stroke_width = float(stroke_width)
        self.opacity = float(opacity)
        self._bbox = bbox
        self.submobjects: list = list(submobjects) if submobjects is not None else []
        self.updaters: list = list(updaters) if updaters is not None else []
        self._on_clear_updaters = on_clear_updaters
        for k, v in attrs.items():
            setattr(self, k, v)

    @property
    def width(self) -> float:
        return self._w

    @property
    def height(self) -> float:
        return self._h

    @property
    def animate(self) -> FakeAnimBuilder:
        return FakeAnimBuilder(self)

    def get_width(self) -> float:
        return self._w

    def get_height(self) -> float:
        return self._h

    def get_center(self) -> FakeVec:
        return FakeVec((self._x, self._y, self._z))

    def get_x(self) -> float:
        return self._x

    def get_y(self) -> float:
        return self._y

    def get_left(self) -> FakeVec:
        return FakeVec((self._x - self._w / 2.0, self._y, self._z))

    def get_right(self) -> FakeVec:
        return FakeVec((self._x + self._w / 2.0, self._y, self._z))

    def get_top(self) -> FakeVec:
        return FakeVec((self._x, self._y + self._h / 2.0, self._z))

    def get_bottom(self) -> FakeVec:
        return FakeVec((self._x, self._y - self._h / 2.0, self._z))

    def get_family(self) -> list:
        out = [self]
        for child in self.submobjects:
            out.extend(child.get_family() if hasattr(child, "get_family") else [child])
        return out

    def add_updater(self, fn):
        self.updaters.append(fn)
        return self

    def remove_updater(self, fn):
        if fn in self.updaters:
            self.updaters.remove(fn)
        return self

    def clear_updaters(self):
        if callable(self._on_clear_updaters):
            self._on_clear_updaters(self)
        self.updaters.clear()
        return self

    def get_fill_opacity(self) -> float:
        return self.fill_opacity

    def get_fill_color(self):
        return self.fill_color

    def get_stroke_opacity(self) -> float:
        return self.stroke_opacity

    def get_stroke_color(self):
        return self.stroke_color

    def set_fill(self, color=None, opacity=None, **_kw):
        if color is not None:
            self.fill_color = color
        if opacity is not None:
            self.fill_opacity = float(opacity)
        return self

    def set_stroke(self, color=None, opacity=None, width=None, **_kw):
        if color is not None:
            self.stroke_color = color
        if opacity is not None:
            self.stroke_opacity = float(opacity)
        if width is not None:
            self.stroke_width = float(width)
        return self

    def set_opacity(self, opacity: float, **_kw):
        self.opacity = float(opacity)
        self.fill_opacity = float(opacity)
        return self

    def set_z_index(self, z: float):
        self.z_index = z
        return self

    def move_to(self, point):
        self._x, self._y = float(point[0]), float(point[1])
        if len(point) > 2:
            self._z = float(point[2])
        return self

    def shift(self, vec):
        self._x += float(vec[0])
        self._y += float(vec[1])
        if len(vec) > 2:
            self._z += float(vec[2])
        return self

    def scale(self, factor: float, about_point=None):
        f = float(factor)
        if about_point is not None:
            px, py = float(about_point[0]), float(about_point[1])
            pz = float(about_point[2]) if len(about_point) > 2 else self._z
            self._x = px + f * (self._x - px)
            self._y = py + f * (self._y - py)
            self._z = pz + f * (self._z - pz)
        self._w *= f
        self._h *= f
        return self

    def scale_to_fit_width(self, target_w: float):
        ratio = float(target_w) / max(1e-9, self._w)
        self._w *= ratio
        self._h *= ratio
        return self

    def scale_to_fit_height(self, target_h: float):
        ratio = float(target_h) / max(1e-9, self._h)
        self._w *= ratio
        self._h *= ratio
        return self

    def stretch_to_fit_width(self, target_w: float):
        self._w = float(target_w)
        return self

    def stretch_to_fit_height(self, target_h: float):
        self._h = float(target_h)
        return self


@pytest.fixture
def make_fake_mobject():
    """Return a factory creating headless FakeMobject geometry stubs."""

    def _build(**kwargs) -> FakeMobject:
        return FakeMobject(**kwargs)

    return _build


class _PlateImageMobject(FakeMobject):
    """Aspect-preserving ImageMobject stub reading real PNG dimensions via Pillow."""

    def __init__(self, path):
        from PIL import Image

        with Image.open(path) as im:
            pw, ph = im.size
        super().__init__(width=float(pw) / 100.0, height=float(ph) / 100.0, z_index=0)
        self.path = str(path)
        self._px_w, self._px_h = pw, ph


def install_fake_manim_plate(monkeypatch, *, pixel_w: int = 1280, pixel_h: int = 720, with_image_loader: bool = True):
    """Install a lightweight headless Manim stub for plate/resolution tests."""
    fake_manim = types.ModuleType("manim")
    fake_manim.config = types.SimpleNamespace(
        pixel_width=pixel_w,
        pixel_height=pixel_h,
        frame_width=_DEFAULT_FRAME_WIDTH,
        frame_height=_DEFAULT_FRAME_HEIGHT,
    )
    if with_image_loader:
        fake_manim.ImageMobject = _PlateImageMobject
        fake_manim.Rectangle = lambda width=1.0, height=1.0, **_kw: FakeMobject(width=width, height=height)
        fake_manim.RoundedRectangle = fake_manim.Rectangle
        fake_manim.Group = lambda *items: FakeMobject(submobjects=list(items))
    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    return fake_manim


def load_sync_module_with_stub_manim(monkeypatch):
    """Import `components.sync` directly if Manim is installed, or with a geometry-accurate stub."""
    if "manim" in sys.modules:
        return importlib.import_module("components.sync"), None
    try:
        importlib.import_module("manim")
        return importlib.import_module("components.sync"), None
    except Exception:
        pass

    if "numpy" not in sys.modules:
        try:
            importlib.import_module("numpy")
        except Exception:
            stub_np = types.ModuleType("numpy")
            stub_np.array = lambda vals, dtype=float: FakeVec(vals)
            stub_np.linalg = types.SimpleNamespace(
                norm=lambda v: math.sqrt(sum(float(x) * float(x) for x in v))
            )
            monkeypatch.setitem(sys.modules, "numpy", stub_np)

    class _StubPrism(FakeMobject):
        pass

    class _StubText(FakeMobject):
        def __init__(self, text="نص", **kw):
            super().__init__(width=kw.pop("width", 2.0), height=kw.pop("height", 1.0), source_text=text, **kw)

    class _StubImage(FakeMobject):
        pass

    class _StubThreeDScene(StubScene):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self._fixed_in_frame = self.fixed

    stub_manim = types.ModuleType("manim")
    stub_manim.config = types.SimpleNamespace(
        frame_rate=30.0,
        frame_width=_DEFAULT_FRAME_WIDTH,
        frame_height=_DEFAULT_FRAME_HEIGHT,
    )
    for name in (
        "Cube", "Cylinder", "DashedLine", "DecimalNumber", "Line", "Line3D",
        "MarkupText", "MathTex", "Paragraph", "Sphere", "Surface", "SVGMobject", "Tex", "Torus",
    ):
        setattr(stub_manim, name, type(name, (FakeMobject,), {}))
    stub_manim.Prism = _StubPrism
    stub_manim.Text = _StubText
    stub_manim.ImageMobject = _StubImage
    stub_manim.ThreeDScene = _StubThreeDScene

    stub_arabic = types.ModuleType("components.arabic")
    stub_arabic.active_word_timestamps = lambda *a, **k: None
    stub_arabic.resolve_word_timestamps_for_text = lambda *a, **k: None
    stub_arabic.set_active_word_timestamps = lambda *a, **k: None

    stub_layout = types.ModuleType("components.layout")
    stub_layout.REPO_ROOT = Path(REPO_ROOT)
    stub_layout.SAFE_X = _DEFAULT_FRAME_WIDTH * 0.4
    stub_layout.SAFE_Y = _DEFAULT_FRAME_HEIGHT * 0.4
    stub_layout.SAFE_Y_BOTTOM = -_DEFAULT_FRAME_HEIGHT * 0.4

    from components.tokens import (
        MAIN_TITLE_DEFAULT_PT,
        SCALE_HIERARCHY,
        SFX_MAX_GAIN_DB,
        SFX_PRESETS,
        clear_fg_motion_updaters,
        clear_scene_fg_motion,
        filter_pure_2d_hud_targets,
        is_text_mobject,
        is_world_3d_mob,
    )

    stub_tokens = types.ModuleType("components.tokens")
    stub_tokens.APCA_LC_BODY = 60.0
    stub_tokens.APCA_LC_LARGE = 45.0
    stub_tokens.C = types.SimpleNamespace(BG="#0A0E1A")
    stub_tokens.EASE = types.SimpleNamespace(standard=lambda t: t, exit=lambda t: t, enter=lambda t: t)
    stub_tokens.FONT = "Noto Kufi Arabic"
    stub_tokens.MAIN_TITLE_DEFAULT_PT = MAIN_TITLE_DEFAULT_PT
    stub_tokens.MIN_FONT_SIZE = 38
    stub_tokens.REPO_ROOT = Path(REPO_ROOT)
    stub_tokens.SCALE_HIERARCHY = SCALE_HIERARCHY
    stub_tokens.SFX_MAX_GAIN_DB = SFX_MAX_GAIN_DB
    stub_tokens.SFX_PRESETS = SFX_PRESETS
    stub_tokens._atomic_write_text = lambda *a, **k: None
    stub_tokens.alpha_composite_hex = lambda fg, bg, a: fg
    stub_tokens.apca_contrast = lambda *a, **k: 80.0
    stub_tokens.clear_fg_motion_updaters = clear_fg_motion_updaters
    stub_tokens.clear_scene_fg_motion = clear_scene_fg_motion
    stub_tokens.contrast_ratio = lambda *a, **k: 10.0
    stub_tokens.filter_pure_2d_hud_targets = filter_pure_2d_hud_targets
    stub_tokens.is_text_mobject = is_text_mobject
    stub_tokens.is_world_3d_mob = is_world_3d_mob
    stub_tokens.luminance = lambda *a, **k: 0.5
    stub_tokens.rgb_to_hex = lambda *a, **k: "#FFFFFF"
    stub_tokens.wcag_ok = lambda *a, **k: True

    for mod_name, mod_obj in (
        ("manim", stub_manim),
        ("components.arabic", stub_arabic),
        ("components.layout", stub_layout),
        ("components.tokens", stub_tokens),
    ):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    monkeypatch.delitem(sys.modules, "components.sync", raising=False)
    sync_mod = importlib.import_module("components.sync")
    monkeypatch.setitem(sys.modules, "components.sync", sync_mod)
    return sync_mod, types.SimpleNamespace(Mob=FakeMobject, Prism=_StubPrism, Text=_StubText, Image=_StubImage)


def build_camera_focus_harness(monkeypatch):
    """Build a SyncedChapterScene harness and mobject factory for camera focus push tests."""
    sync_mod, stubs = load_sync_module_with_stub_manim(monkeypatch)
    SyncedChapterScene = sync_mod.SyncedChapterScene

    class _HarnessScene(SyncedChapterScene):
        def __init__(self):
            super().__init__()
            self._harness_time = 0.0
            self.played: list[tuple[list, float]] = []
            self.move_calls: list[dict] = []
            self.orient_calls: list[dict] = []

        @property
        def time(self) -> float:
            return self._harness_time

        @time.setter
        def time(self, val: float) -> None:
            self._harness_time = float(val)

        def play(self, *anims, **kw):
            rt = float(kw.get("run_time", 0.0))
            for anim in anims:
                if hasattr(anim, "apply"):
                    anim.apply()
                elif hasattr(anim, "mobject") and hasattr(anim, "target_mobject"):
                    anim.mobject.become(anim.target_mobject)
            self.time += rt
            self.played.append((list(anims), rt))

        def move_camera(self, **kw):
            self.time += float(kw.get("run_time", 0.0))
            self.move_calls.append(dict(kw))

        def set_camera_orientation(self, **kw):
            self.orient_calls.append(dict(kw))

    def _make_mob(w, h, center=(0.0, 0.0, 0.0), z_index=0, kind="rect"):
        if stubs is not None:
            if kind == "prism":
                m = stubs.Prism(width=w, height=h, center=center, z_index=z_index)
                m._is_3d = True
            elif kind == "text":
                m = stubs.Text("عنوان تجريبي", width=w, height=h, center=center, z_index=z_index)
            elif kind == "image":
                m = stubs.Image(width=w, height=h, center=center, z_index=z_index)
            else:
                m = stubs.Mob(width=w, height=h, center=center, z_index=z_index)
            return m
        import numpy as np
        from manim import ImageMobject, Prism, Rectangle, Text

        if kind == "prism":
            m = Prism(dimensions=[w, h, 1.0]).move_to(center)
            m._is_3d = True
        elif kind == "text":
            m = Text("Test", font_size=38).move_to(center)
            m.source_text = "عنوان تجريبي"
        elif kind == "image":
            m = ImageMobject(np.zeros((16, 16, 3), dtype=np.uint8)).stretch_to_fit_width(w).stretch_to_fit_height(h).move_to(center)
        else:
            m = Rectangle(width=w, height=h).move_to(center)
        m.set_z_index(z_index)
        return m

    return sync_mod, _HarnessScene, _make_mob


def load_badges_with_stub_manim(monkeypatch, *, prefer_real_manim: bool = False):
    """Import `components.badges` with real Manim (when requested & available) or lightweight headless stubs."""
    if prefer_real_manim:
        try:
            import manim  # noqa: F401
            return importlib.import_module("components.badges")
        except ImportError:
            pass

    def _mk(text: str = "", width: float = 0.5, height: float = 0.5) -> FakeMobject:
        m = FakeMobject(width=width, height=height, text=text, label=text, source_text=text)

        def _shift(vec):
            m._x += float(vec[0])
            m._y += float(vec[1])
            for s in m.submobjects:
                s.shift(vec)
            return m

        def _match_y(other):
            dy = other.get_center()[1] - m._y
            m._y += dy
            for s in m.submobjects:
                s.shift((0.0, dy, 0.0))
            return m

        m.shift = _shift
        m.match_y = _match_y
        m.align_to = lambda other, _edge: _match_y(other)
        return m

    def _grp(*items):
        g = _mk("", width=0.0, height=0.0)
        g.submobjects = list(items)

        def _recompute():
            if not g.submobjects:
                g._w = g._h = g._x = g._y = 0.0
                return
            left = min(m.get_left()[0] for m in g.submobjects)
            right = max(m.get_right()[0] for m in g.submobjects)
            bottom = min(m.get_bottom()[1] for m in g.submobjects)
            top = max(m.get_top()[1] for m in g.submobjects)
            g._w, g._h = right - left, top - bottom
            g._x, g._y = (left + right) / 2.0, (bottom + top) / 2.0

        def _arrange(direction, buff: float = 0.2, **_kw):
            if direction == (0.0, -1.0, 0.0):
                cursor = 0.0
                for m in g.submobjects:
                    m.shift((0.0, (cursor - m.height / 2.0) - m.get_center()[1], 0.0))
                    cursor -= m.height + float(buff)
            else:
                cursor = 0.0
                for m in g.submobjects:
                    m.shift(((cursor + m.width / 2.0) - m.get_center()[0], 0.0, 0.0))
                    cursor += m.width + float(buff)
            _recompute()
            return g

        g.arrange = _arrange
        _recompute()
        return g

    fake_manim = types.ModuleType("manim")
    fake_manim.UP, fake_manim.DOWN = (0.0, 1.0, 0.0), (0.0, -1.0, 0.0)
    fake_manim.LEFT, fake_manim.RIGHT, fake_manim.ORIGIN = (-1.0, 0.0, 0.0), (1.0, 0.0, 0.0), (0.0, 0.0, 0.0)
    fake_manim.VGroup = fake_manim.Group = _grp
    fake_manim.Circle = lambda radius=0.1, **_kw: _mk("%o", width=radius * 2, height=radius * 2)
    fake_manim.Line = lambda start, end, **_kw: _mk("/", width=abs(end[0] - start[0]), height=abs(end[1] - start[1]))
    fake_manim.RoundedRectangle = lambda width=1.0, height=1.0, **_kw: _mk("rect", width=width, height=height)
    fake_manim.BOLD = "BOLD"
    fake_manim.MarkupText = lambda text, **_kw: _mk(text, width=max(0.25, 0.22 * len(str(text))), height=0.5)
    monkeypatch.setitem(sys.modules, "manim", fake_manim)

    fake_icons = types.ModuleType("components.icons")
    fake_icons.DEFAULT_ICON_SECONDARY_FALLBACKS = {}
    fake_icons.ICONS_ROOT = Path(".")
    fake_icons._harmonious_secondary_color = lambda c, bg: c
    fake_icons.flatten_icon_layers = lambda m: m
    fake_icons.load_icon = lambda *a, **kw: _mk("icon")
    fake_icons.paired_icon_height = lambda *a, **kw: 0.5
    fake_icons.resolve_icon_path = lambda *a, **kw: Path(".")
    monkeypatch.setitem(sys.modules, "components.icons", fake_icons)

    fake_layout = types.ModuleType("components.layout")
    fake_layout.LayoutOverflowError = RuntimeError
    fake_layout.divider = lambda *a, **kw: _mk("divider")
    fake_layout.fit = lambda m, **_kw: m
    fake_layout.centered_stack = lambda *items, buff=0.22, **_kw: _grp(*items).arrange(fake_manim.DOWN, buff=buff)
    monkeypatch.setitem(sys.modules, "components.layout", fake_layout)
    monkeypatch.delitem(sys.modules, "components.badges", raising=False)

    badges = importlib.import_module("components.badges")
    monkeypatch.setattr(
        badges,
        "ar_numeric_markup",
        lambda text, size=24, color=None, **_kw: _mk(str(text), width=max(0.25, 0.22 * len(str(text))), height=0.5),
    )
    return badges


def make_headless_frame_linter(mobjects, bg_color: str | None = None):
    """Build a headless FrameLinter instance over the provided mobjects."""
    from components.sync import FrameLinter
    from components.tokens import C

    class _HeadlessLinter(FrameLinter):
        def __init__(self, mobs, bg):
            self.mobjects = list(mobs)
            self.camera = types.SimpleNamespace(background_color=bg)
            self._layout_violations = []
            self._current_shot_name = "test_apca"

        @property
        def now(self) -> float:
            return 0.0

        def _ensure_sync_state(self):
            if not hasattr(self, "_layout_violations"):
                self._layout_violations = []

    return _HeadlessLinter(mobjects, C.BG if bg_color is None else bg_color)


@pytest.fixture
def framelinter_helpers(repo_ast_cache):
    """Extract FrameLinter contrast/background helpers from components/sync.py without importing Manim."""
    from components.tokens import (
        APCA_LC_BODY,
        APCA_LC_LARGE,
        WCAG_AA_LARGE,
        WCAG_AA_NORMAL,
        WCAG_AAA_LARGE,
        WCAG_AAA_NORMAL,
        alpha_composite_hex,
        apca_contrast,
        contrast_ratio,
        wcag_ok,
    )

    _, sync_tree = repo_ast_cache.get_source_and_tree(Path(REPO_ROOT) / "components" / "sync.py")
    top_fns = {n.name: n for n in sync_tree.body if isinstance(n, ast.FunctionDef)}
    fl_cls = next(n for n in sync_tree.body if isinstance(n, ast.ClassDef) and n.name == "FrameLinter")
    fl_methods = {n.name: n for n in fl_cls.body if isinstance(n, ast.FunctionDef)}
    ns = {
        "_bbox": lambda m: m._bbox,
        "_to_hex": lambda v: str(v).upper() if v else None,
        "_blend_hex": alpha_composite_hex,
        "_describe_mobject": lambda m: m.source_text,
        "_sample_photo_bg_hex": lambda *a, **k: None,
        "contrast_ratio": contrast_ratio,
        "apca_contrast": apca_contrast,
        "wcag_ok": wcag_ok,
        "LARGE_TEXT_FONT_SIZE": 52,
        "APCA_LARGE_MIN_LC": APCA_LC_LARGE,
        "APCA_BODY_MIN_LC": APCA_LC_BODY,
        "APCA_NON_TEXT_MIN_LC": 20.0,
        "WCAG_NON_TEXT_MIN_RATIO": WCAG_AA_LARGE,
        "WCAG_AA_LARGE": WCAG_AA_LARGE,
        "WCAG_AA_NORMAL": WCAG_AA_NORMAL,
        "WCAG_AAA_LARGE": WCAG_AAA_LARGE,
        "WCAG_AAA_NORMAL": WCAG_AAA_NORMAL,
        "THREE_D_PRIMITIVE_TYPES": (),
    }
    exec(
        compile(
            ast.Module(
                body=[
                    top_fns["_precompute_shape_cache"],
                    top_fns["_effective_bg_from_cache"],
                    fl_methods["_extract_ui_element_colors"],
                    fl_methods["_lint_text_contrast"],
                    fl_methods["_lint_non_text_ui_contrast"],
                ],
                type_ignores=[],
            ),
            "<sync_framelinter>",
            "exec",
        ),
        ns,
    )
    return ns


@pytest.fixture(scope="session")
def live_wcag_contrast_audit():
    """Session-scoped live-repo WCAG 2.2 + APCA contrast audit."""
    from pipeline import qc_local

    return qc_local.check_wcag_contrast()


@pytest.fixture(scope="session")
def live_wcag_30_audit():
    """Session-scoped live-repo WCAG 3.0 APCA compliance audit."""
    from pipeline import qc_local

    return qc_local.check_wcag_30_compliance()


@pytest.fixture(scope="session")
def live_channel_branding_audit():
    """Session-scoped live-repo channel branding QC audit."""
    from pipeline import qc_local

    return qc_local.check_channel_branding(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_static_ast_audit():
    """Session-scoped live-repo static AST & RTL audit (avoids repeating full AST walks)."""
    from pipeline import qc_local

    return qc_local.audit_static_scene_and_rtl_ast(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_editorial_bidi_audit():
    """Session-scoped live-repo editorial & BiDi hygiene audit."""
    from pipeline import qc_local

    return qc_local.audit_episode_editorial_and_bidi_hygiene(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_episode_facts_audit():
    """Session-scoped live-repo episode facts & caveats audit."""
    from pipeline import qc_local

    return qc_local.check_episode_facts_caveats(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_clips_audit():
    """Session-scoped live-repo HD clips + visual QC audit."""
    from pipeline import qc_local

    return qc_local.audit_clips_directory(
        repo_root=Path(REPO_ROOT),
        require_exists=True,
        include_visual_qc=True,
    )


@pytest.fixture(scope="session")
def live_portraits_audit():
    """Session-scoped live-repo portraits provenance & visual quality audit."""
    from pipeline import qc_local

    return qc_local.audit_portraits(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_retention_pacing_audit():
    """Session-scoped live-repo retention pacing audit."""
    from pipeline import qc_local

    return qc_local.check_retention_pacing(repo_root=Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_delivery_audit(
    live_clips_audit,
    live_editorial_bidi_audit,
    live_static_ast_audit,
    live_portraits_audit,
    live_episode_facts_audit,
):
    """Session-scoped live-repo delivery readiness audit reusing precomputed session audits."""
    from pipeline import qc_local

    return qc_local.check_live_delivery_readiness(
        root_dir=Path(REPO_ROOT),
        precomputed_clips_audit=live_clips_audit,
        precomputed_editorial_bidi_hygiene=live_editorial_bidi_audit,
        precomputed_static_ast=live_static_ast_audit,
        precomputed_portraits_audit=live_portraits_audit,
        precomputed_episode_facts_audit=live_episode_facts_audit,
    )


def _freeze_json(obj):
    """Recursively freeze parsed JSON structures into read-only MappingProxyType / tuple views."""
    if isinstance(obj, dict):
        return MappingProxyType({k: _freeze_json(v) for k, v in obj.items()})
    if isinstance(obj, list):
        return tuple(_freeze_json(v) for v in obj)
    return obj


class RepoAstCache:
    """Session-scoped read-only cache of repository text files, parsed JSON, and Python ASTs."""

    def __init__(self, repo_root: Path):
        self._root = repo_root.resolve()
        self._text_cache: dict[Path, str] = {}
        self._cache: dict[Path, tuple[str, ast.Module]] = {}

    def _key(self, path: Path | str) -> Path:
        p = Path(path)
        return p.resolve() if p.is_absolute() else (self._root / p).resolve()

    def get_text(self, path: Path | str) -> str:
        key = self._key(path)
        txt = self._text_cache.get(key)
        if txt is None:
            txt = key.read_text(encoding="utf-8")
            self._text_cache[key] = txt
        return txt

    def get_json(self, path: Path | str):
        return json.loads(self.get_text(path))

    def get_source_and_tree(self, path: Path | str) -> tuple[str, ast.Module]:
        key = self._key(path)
        entry = self._cache.get(key)
        if entry is None:
            src = self.get_text(key)
            tree = ast.parse(src, filename=str(key))
            entry = (src, tree)
            self._cache[key] = entry
        return entry

    def get_source(self, path: Path | str) -> str:
        return self.get_source_and_tree(path)[0]

    def get_tree(self, path: Path | str) -> ast.Module:
        return self.get_source_and_tree(path)[1]

    def find_class(self, path: Path | str, name: str) -> ast.ClassDef | None:
        tree = self.get_tree(path)
        return next((n for n in ast.walk(tree) if isinstance(n, ast.ClassDef) and n.name == name), None)

    def find_func(self, path: Path | str, name: str, *, class_name: str | None = None) -> ast.FunctionDef | ast.AsyncFunctionDef | None:
        root_node: ast.AST | None = self.find_class(path, class_name) if class_name else self.get_tree(path)
        if root_node is None:
            return None
        return next(
            (n for n in ast.walk(root_node) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef)) and n.name == name),
            None,
        )

    @staticmethod
    def call_names(node: ast.AST) -> set[str]:
        names: set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Call):
                if isinstance(sub.func, ast.Name):
                    names.add(sub.func.id)
                elif isinstance(sub.func, ast.Attribute):
                    names.add(sub.func.attr)
        return names

    @staticmethod
    def string_constants(node: ast.AST) -> list[str]:
        return [
            sub.value
            for sub in ast.walk(node)
            if isinstance(sub, ast.Constant) and isinstance(sub.value, str)
        ]

    @staticmethod
    def names_used(node: ast.AST) -> set[str]:
        names: set[str] = set()
        for sub in ast.walk(node):
            if isinstance(sub, ast.Name):
                names.add(sub.id)
            elif isinstance(sub, ast.Attribute):
                names.add(sub.attr)
        return names


class LiveSourcesPayloads:
    """Session-scoped read-only cache of live sources.json, sources_config.json, and metadata_seo.md."""

    def __init__(self, repo_root: Path):
        ep_dir = repo_root / "videos" / "iraq-digital-govt"
        self._catalog_raw = json.loads((repo_root / "plan" / "sources.json").read_text(encoding="utf-8"))
        self._config_raw = json.loads((ep_dir / "sources_config.json").read_text(encoding="utf-8"))
        self.catalog = _freeze_json(self._catalog_raw)
        self.config = _freeze_json(self._config_raw)
        self.metadata_seo_text = (ep_dir / "metadata_seo.md").read_text(encoding="utf-8")

    def catalog_copy(self) -> dict:
        return copy.deepcopy(self._catalog_raw)

    def config_copy(self) -> dict:
        return copy.deepcopy(self._config_raw)


@pytest.fixture(scope="session")
def repo_ast_cache() -> RepoAstCache:
    """Session-scoped read-only AST cache shared across live-repository static tests."""
    return RepoAstCache(Path(REPO_ROOT))


@pytest.fixture(scope="session")
def live_sources_payloads() -> LiveSourcesPayloads:
    """Session-scoped read-only cache of live sources.json, sources_config.json, and metadata_seo.md."""
    return LiveSourcesPayloads(Path(REPO_ROOT))


@pytest.fixture
def run_sources_lint(tmp_path: Path, live_sources_payloads: LiveSourcesPayloads):
    """Run `pipeline.sources_tool.cmd_lint` against isolated catalog/markdown/metadata/config copies."""
    import argparse
    import io
    from contextlib import redirect_stderr, redirect_stdout

    import pipeline.sources_tool as st

    ep_dir = Path(REPO_ROOT) / "videos" / "iraq-digital-govt"

    def _run(
        case_name: str,
        cat_obj: dict,
        *,
        md_text: str | None = None,
        meta_text: str | None = None,
        cfg_obj: dict | None = None,
        write_default_cfg: bool = False,
    ) -> tuple[int, str]:
        case_dir = tmp_path / case_name
        case_dir.mkdir(parents=True, exist_ok=True)
        cat_p = case_dir / "sources.json"
        md_p = case_dir / "مصادر.md"
        meta_p = case_dir / "metadata_seo.md"
        cat_p.write_text(json.dumps(cat_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        md_p.write_text(st.render_markdown(cat_obj) if md_text is None else md_text, encoding="utf-8")
        meta_p.write_text(
            live_sources_payloads.metadata_seo_text if meta_text is None else meta_text,
            encoding="utf-8",
        )
        if cfg_obj is not None or write_default_cfg:
            cfg_data = live_sources_payloads.config_copy() if cfg_obj is None else cfg_obj
            (case_dir / "sources_config.json").write_text(
                json.dumps(cfg_data, ensure_ascii=False, indent=2),
                encoding="utf-8",
            )
        args = argparse.Namespace(
            schema=str(st.DEFAULT_SCHEMA),
            catalog=str(cat_p),
            markdown=str(md_p),
            metadata=str(meta_p),
            episode="iraq-digital-govt",
            srt=str(ep_dir / "captions" / "captions.ar.srt"),
            manifest=str(ep_dir / "localization_manifest.json"),
            log=None,
        )
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = st.cmd_lint(args)
        return rc, buf.getvalue()

    return _run


@pytest.fixture(scope="session")
def live_sources_lint_result() -> tuple[int, str]:
    """Session-scoped baseline `pipeline.sources_tool.cmd_lint` result on the live repository."""
    import argparse
    import io

    import pipeline.sources_tool as st

    ep_dir = Path(REPO_ROOT) / "videos" / "iraq-digital-govt"
    args = argparse.Namespace(
        schema=str(st.DEFAULT_SCHEMA),
        catalog=str(st.DEFAULT_CATALOG),
        markdown=str(st.DEFAULT_MARKDOWN),
        metadata=str(ep_dir / "metadata_seo.md"),
        episode="iraq-digital-govt",
        srt=str(ep_dir / "captions" / "captions.ar.srt"),
        manifest=str(ep_dir / "localization_manifest.json"),
        log=None,
    )
    buf = io.StringIO()
    with redirect_stdout(buf), redirect_stderr(buf):
        rc = st.cmd_lint(args)
    return rc, buf.getvalue()


@pytest.fixture(scope="session")
def _cached_live_media_manifest_preflight() -> dict:
    """Session-scoped live `assets/media_manifest.json` preflight audit (manifest-only)."""
    from pipeline import media_selector

    return media_selector.preflight_media_manifest(verify_live=False, check_unused=True, manifest_only=True)


@pytest.fixture
def live_media_manifest_preflight(_cached_live_media_manifest_preflight: dict) -> dict:
    """Isolated copy of the session-cached manifest-only preflight audit."""
    return copy.deepcopy(_cached_live_media_manifest_preflight)


@pytest.fixture(scope="session")
def _cached_live_media_manifest_preflight_disk() -> dict:
    """Session-scoped live `assets/media_manifest.json` preflight audit (including local disk status)."""
    from pipeline import media_selector

    return media_selector.preflight_media_manifest(verify_live=False, check_unused=True, manifest_only=False)


@pytest.fixture
def live_media_manifest_preflight_disk(_cached_live_media_manifest_preflight_disk: dict) -> dict:
    """Isolated copy of the session-cached disk+manifest preflight audit."""
    return copy.deepcopy(_cached_live_media_manifest_preflight_disk)


@pytest.fixture(scope="session")
def _cached_live_media_manifest_qc() -> dict:
    """Session-scoped live `assets/media_manifest.json` qc_local native-resolution & provenance audit."""
    from pipeline import qc_local

    return qc_local.check_media_manifest_native_resolution(require_provenance=True, check_disk_ocr=False)


@pytest.fixture
def live_media_manifest_qc(_cached_live_media_manifest_qc: dict) -> dict:
    """Isolated copy of the session-cached qc_local manifest audit."""
    return copy.deepcopy(_cached_live_media_manifest_qc)


def make_manifest_entry(
    path: str = "baghdad_clean.jpg",
    *,
    canonical: bool = False,
    **overrides,
) -> dict:
    """Unified media manifest entry factory for both lightweight QC entries and canonical normalized entries."""
    if canonical:
        from pipeline import media_selector

        source_width = int(overrides.pop("source_width", 7680))
        source_height = int(overrides.pop("source_height", 4320))
        raw = {
            "path": path,
            "query": "baghdad skyline sunset",
            "context_ar": "بغداد",
            "source_type": "remote",
            "source_category": "real_photo",
            "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad_clean.jpg",
            "license": "CC BY-SA 4.0",
            "attribution": "Wikimedia Commons (Baghdad.jpg)",
            "plate_width": 7680,
            "plate_height": 4320,
            "source_width": source_width,
            "source_height": source_height,
            "file_size": 1024,
            "content_sha256": "",
            "visual_verified": True,
            "screening_method": "vision_ocr_verified_v6",
            "screening_notes": f"Vision+OCR verified test plate ({source_width}x{source_height})",
            "screening_schema_version": media_selector.SCREENING_SCHEMA_VERSION,
            "vision_semantic_score": 0.90,
            "ocr_summary": "clean (0 flags, text_density=0.02)",
            "subject_tag": "baghdad",
        }
        raw.update(overrides)
        if "semantic_score" not in overrides:
            rel_ev = media_selector._audit_manifest_entry_relevance(raw)
            if rel_ev["evaluated"] and rel_ev["computed_score"] is not None:
                raw["semantic_score"] = round(float(rel_ev["computed_score"]), 4)
        return media_selector.normalize_manifest_entry(raw)

    entry = {
        "path": path,
        "query": "Baghdad night skyline Tigris bridge",
        "context_ar": "خدمات كوكل وبغداد ليلاً",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad_clean.jpg",
        "attribution": "Wikimedia Commons (CC BY-SA 4.0)",
        "source_width": 7680,
        "source_height": 4320,
        "width": 7680,
        "height": 4320,
        "is_4k": True,
        "is_8k": True,
    }
    entry.update(overrides)
    return entry


def make_preflight_manifest_entries() -> list[dict]:
    """Build standard preflight test manifest entries exercising caps, contradictions, denylist, duplicates, and unused."""
    base = {
        "source_type": "remote",
        "source_category": "real_photo",
        "source_domain": "upload.wikimedia.org",
        "width": 3840,
        "height": 2160,
    }
    return [
        make_manifest_entry(
            "cap.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Cap.jpg",
            source_width=12288, source_height=8192, is_4k=True, is_8k=True,
            attribution="Wikimedia Commons (Cap.jpg)",
        ),
        make_manifest_entry(
            "contradict.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/thumb/a/a2/Sub.jpg/1920px-Sub.jpg",
            source_width=2880, source_height=1515, is_4k=False, is_8k=True,
            attribution="Wikimedia Commons (Sub.jpg)",
        ),
        make_manifest_entry(
            "porc.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            source_width=4608, source_height=3456, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (File:Porcelanosa Bank Doors.jpg)",
        ),
        make_manifest_entry(
            "dup.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a3/Porc.jpg",
            source_width=5184, source_height=3456, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (Clean.jpg)",
        ),
        make_manifest_entry(
            "unused.jpg", **base,
            source_url="https://upload.wikimedia.org/wikipedia/commons/a/a4/Unused.jpg",
            source_width=4000, source_height=2667, is_4k=True, is_8k=False,
            attribution="Wikimedia Commons (Unused.jpg)",
        ),
    ]


def setup_ai_8k_manifest_fixture(tmp_path: Path, monkeypatch):
    """Prepare isolated real-media dir, sub-8K canonical manifest, and stub AI plate resolver."""
    from pipeline import media_selector

    real_dir = tmp_path / "real"
    (real_dir / "ch02_04").mkdir(parents=True)
    manifest_path = tmp_path / "media_manifest.json"
    initial_entry = make_manifest_entry(
        "ch02_04/ai_upgrade_demo.jpg",
        canonical=True,
        source_url="https://upload.wikimedia.org/wikipedia/commons/a/a1/Baghdad_sub8k.jpg",
        source_width=3840,
        source_height=2160,
        content_sha256="b" * 64,
    )
    manifest_path.write_text(json.dumps([initial_entry], indent=2), encoding="utf-8")
    calls = {"n": 0}

    def _fake_resolve_ai(norm_rel, tmp_dest, **kwargs):
        calls["n"] += 1
        Path(tmp_dest).write_bytes(b"\xff\xd8\xff\xe0" + b"\x11" * 256 + b"\xff\xd9")
        return {
            "path": norm_rel, "query": "Baghdad skyline", "context_ar": "بغداد",
            "source_type": "ai_4k_plate", "source_category": "ai_4k_plate",
            "source_domain": "ai://alfarqadi-4k-plate", "source_url": "",
            "license": media_selector.INTERNAL_AI_PLATE_LICENSE,
            "attribution": "Alfarqadi AI 4K Plate (skyline)",
            "source_width": 1536, "source_height": 1024, "plate_width": 7680, "plate_height": 4320,
            "is_8k": False, "provider_used": True, "screening_passed": True,
            "screening_score": 1.0, "screening_flags": [], "screening_method": "", "screening_notes": "",
        }

    monkeypatch.setattr(media_selector, "resolve_aesthetic_background", _fake_resolve_ai)
    return real_dir, manifest_path, calls


@pytest.fixture
def write_files(tmp_path: Path):
    """Write a mapping of relative paths -> str|bytes under tmp_path (or custom root), creating parent dirs."""

    def _write(files: dict[str, str | bytes], root: Path | None = None) -> Path:
        base = root or tmp_path
        for rel, content in files.items():
            dest = base / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                dest.write_bytes(content)
            else:
                dest.write_text(content, encoding="utf-8")
        return base

    return _write


@pytest.fixture
def write_json(tmp_path: Path):
    """Write a JSON payload to a relative or absolute path with UTF-8 encoding."""

    def _write(target: str | Path, payload) -> Path:
        dest = Path(target) if isinstance(target, Path) and target.is_absolute() else tmp_path / target
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        return dest

    return _write


@pytest.fixture
def scaffold_episode(tmp_path: Path):
    """Build a minimal episode tree under tmp_path with optional chapters, drivers, manifest, and files."""

    def _build(
        slug: str = "ep-demo",
        *,
        files: dict[str, str | bytes] | None = None,
        manifest: list[dict] | None = None,
        drivers_src: str | None = None,
    ) -> Path:
        ep = tmp_path / "videos" / slug
        (ep / "chapters").mkdir(parents=True, exist_ok=True)
        if drivers_src is not None:
            (ep / "chapters" / "drivers.py").write_text(drivers_src, encoding="utf-8")
        if manifest is not None:
            (ep / "media_manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        for rel, content in (files or {}).items():
            dest = ep / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            if isinstance(content, bytes):
                dest.write_bytes(content)
            else:
                dest.write_text(content, encoding="utf-8")
        return ep

    return _build


@pytest.fixture
def make_ffprobe_ffmpeg_runner():
    """Return a factory building a subprocess.run stub handling ffprobe JSON payloads and ffmpeg stub outputs."""

    def _factory(
        *,
        ffprobe_payload: dict | str | None = None,
        ffmpeg_stderr: str = "",
        ffmpeg_stdout: str = "",
        touch_output: bool = True,
        output_bytes: bytes = b"stub",
        record_cmds: list | None = None,
        on_call=None,
    ):
        def _run(cmd, **kw):
            cmd_list = [str(c) for c in cmd]
            if record_cmds is not None:
                record_cmds.append(cmd_list)
            if callable(on_call):
                res = on_call(cmd_list, **kw)
                if res is not None:
                    return res
            exe = Path(cmd_list[0]).name.lower() if cmd_list else ""
            if "ffprobe" in exe:
                out = ffprobe_payload if isinstance(ffprobe_payload, str) else json.dumps(ffprobe_payload or {})
                return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
            if touch_output and len(cmd_list) >= 2 and not cmd_list[-1].startswith("-") and cmd_list[-1] != "-":
                out_p = Path(cmd_list[-1])
                if out_p.parent.exists():
                    out_p.write_bytes(output_bytes)
            return subprocess.CompletedProcess(cmd, 0, stdout=ffmpeg_stdout, stderr=ffmpeg_stderr)

        return _run

    return _factory


def assert_audit_violations(
    report: dict,
    *expected_tokens,
    ok: bool = False,
    case_sensitive: bool = False,
):
    """Assert an audit report's `ok` flag and that each expected token appears in `violations`."""
    assert report["ok"] is ok, f"Expected ok={ok}, got {report}"
    violations = report.get("violations", [])
    tokens = expected_tokens[0] if len(expected_tokens) == 1 and not isinstance(expected_tokens[0], str) else expected_tokens
    for tok in tokens:
        if case_sensitive:
            assert any(tok in v for v in violations), f"Missing {tok!r} in {violations}"
        else:
            assert any(tok.lower() in v.lower() for v in violations), f"Missing {tok!r} in {violations}"


