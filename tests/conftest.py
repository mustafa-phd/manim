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
def make_ffprobe_payload():
    """Return a factory building synthetic ffprobe JSON dicts for export QC tests."""

    def _build(
        w: int, h: int, level: int, bitrate_bps: int, *, hevc: bool = False,
        codec_name: str | None = None, codec_tag_string: str | None = None,
        color_transfer: str = "bt709", color_space: str = "bt709", color_primaries: str = "bt709",
        pix_fmt: str = "yuv420p", profile: str | None = None, color_range: str | None = "tv",
        duration: str = "10.0", fps: str = "60/1", avg_frame_rate: str | None = None,
        sample_aspect_ratio: str | None = "1:1", display_aspect_ratio: str | None = "16:9",
        chroma_location: str | None = "left", audio_channels: int | None = 2,
        audio_bitrate_bps: int | None = None, format_tags: dict | None = None,
        format_bitrate_bps: int | None = None,
    ) -> dict:
        v_stream = {
            "codec_type": "video", "codec_name": codec_name or ("hevc" if hevc else "h264"),
            "codec_tag_string": codec_tag_string or ("hvc1" if hevc else "avc1"),
            "profile": profile or ("Main" if hevc else "High"), "width": w, "height": h,
            "r_frame_rate": fps, "avg_frame_rate": fps if avg_frame_rate is None else avg_frame_rate,
            "level": level, "field_order": "progressive", "pix_fmt": pix_fmt,
            "color_space": color_space, "color_primaries": color_primaries,
            "color_transfer": color_transfer, "duration": duration, "bit_rate": str(bitrate_bps),
        }
        for k, v in (("color_range", color_range), ("sample_aspect_ratio", sample_aspect_ratio),
                     ("display_aspect_ratio", display_aspect_ratio), ("chroma_location", chroma_location)):
            if v is not None:
                v_stream[k] = v
        eff_ab = (384000 if hevc else 256000) if audio_bitrate_bps is None else audio_bitrate_bps
        a_stream = {"codec_type": "audio", "codec_name": "aac", "profile": "LC",
                    "sample_rate": "48000", "duration": duration, "bit_rate": str(eff_ab)}
        if audio_channels is not None:
            a_stream["channels"] = audio_channels
        fmt: dict = {"duration": duration, "bit_rate": str(bitrate_bps if format_bitrate_bps is None else format_bitrate_bps)}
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


@pytest.fixture
def make_fake_http_get():
    """Return a factory building URL-routed `_safe_http_get` stubs with optional call recording."""
    def _factory(routes: dict[str, object] | Iterable[tuple[str, object]], *, default_status: int = 404, record_to: list | None = None):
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
                        return FakeHttpResponse(206, content=raw, bounded_content=raw, headers={"Content-Type": "image/jpeg"})
                    return FakeHttpResponse(200, json_payload=target)
            return FakeHttpResponse(default_status, json_payload={}, content=b"")
        return _get
    return _factory


@pytest.fixture
def make_fake_subprocess_run():
    """Return a factory building `subprocess.run` stubs (including optional ffprobe/ffmpeg shortcuts)."""
    def _factory(
        *, stdout: str = "", stderr: str = "", returncode: int = 0, ffprobe_payload: dict | str | None = None,
        touch_output: bool = False, output_bytes: bytes = b"stub", record_cmds: list | None = None,
        record_env: dict | None = None, on_call=None,
    ):
        def _run(cmd, **kw):
            cmd_list = [str(c) for c in cmd]
            if record_cmds is not None:
                record_cmds.append(cmd_list)
            if record_env is not None and kw.get("env"):
                record_env.update(kw["env"])
            if callable(on_call) and (ret := on_call(cmd_list, **kw)) is not None:
                return ret
            exe = Path(cmd_list[0]).name.lower() if cmd_list else ""
            if ffprobe_payload is not None and "ffprobe" in exe:
                out = ffprobe_payload if isinstance(ffprobe_payload, str) else json.dumps(ffprobe_payload)
                return subprocess.CompletedProcess(cmd, 0, stdout=out, stderr="")
            if touch_output and len(cmd_list) >= 2 and not cmd_list[-1].startswith("-") and cmd_list[-1] != "-":
                out_p = Path(cmd_list[-1])
                if out_p.parent.exists():
                    out_p.write_bytes(output_bytes)
            return subprocess.CompletedProcess(cmd, returncode, stdout=stdout, stderr=stderr)
        return _run
    return _factory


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
    return struct.pack(">I4s", 8 + len(payload), box_type) + payload


@pytest.fixture
def make_mp4_box():
    """Return a shared ISO BMFF / MP4 box builder (`(box_type, payload=b'') -> bytes`)."""
    return _pack_mp4_box


@pytest.fixture
def make_panel_box():
    """Return a shared Manim card/panel bounding-box stub factory (lazy-imports Manim)."""
    def _build(w: float, h: float, accent=None, *, is_right: bool = False, content_align: str = "top"):
        from manim import Group, Rectangle
        from components.cards import _build_card_shell
        from components.tokens import C

        acc = C.GOLD if accent is None else accent
        sh = _build_card_shell(w, h, 0.22, C.SURFACE_CARD, 0.90, acc)
        body = Rectangle(width=w - 0.8, height=max(0.4, h - 0.6)).move_to(sh.get_center())
        grp = Group(sh, body)
        grp.shell, grp.content = sh, body
        grp._panel_spec = {
            "width": w, "height": h, "radius": 0.22, "fill": C.SURFACE_CARD, "opacity": 0.90,
            "accent": acc, "accent_bar": True, "content_align": content_align, "is_right": is_right, "right_pad": 0.36,
        }
        return grp
    return _build


class StubScene:
    """Lightweight headless Manim Scene stub recording add/play/wait/fixed calls and optional updater stepping."""

    def __init__(
        self, animate_mode: bool = True, *, step_updaters: bool = False, step_family: bool = False,
        step_count: int = 4, step_dt: float | None = None, on_play=None, on_remove=None, **attrs,
    ):
        self.animate_mode, self._step_updaters_enabled, self._step_family = animate_mode, step_updaters, step_family
        self._step_count, self._step_dt, self._on_play, self._on_remove = step_count, step_dt, on_play, on_remove
        self.added, self.mobjects, self.waited, self.fixed, self._fixed_hud_mobjects, self.played = [], [], [], [], [], []
        self.wait_calls, self.fixed_in_frame, self.play_calls = self.waited, self.fixed, self.played
        self._shot_fixed_hud, self.updater_ticks, self.time = (), 0, 0.0
        self.camera = types.SimpleNamespace(
            background_color=None, get_phi=lambda: 0.0, get_theta=lambda: -math.pi / 2.0,
            get_zoom=lambda: 1.0, get_frame_center=lambda: [0.0, 0.0, 0.0],
        )
        for k, v in attrs.items():
            setattr(self, k, v)

    def setup(self): pass
    def tear_down(self): pass
    def bring_to_front(self, *_mobs): return self
    def bring_to_back(self, *_mobs): return self
    def cue_wait(self, _cue_idx: int): self.wait(0.25)
    def finish(self, plate_mob=None): self.wait(0.2)
    def dur(self, _key, cap=None): return 0.5 if cap is None else min(0.5, cap)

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
                for mob in (root.get_family() if (self._step_family and hasattr(root, "get_family")) else [root]):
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
                if callable(build := getattr(anim, "build", None)):
                    built = build()
                    if active_plate is not None and getattr(built, "mobject", None) is active_plate and hasattr(built, "target_mobject"):
                        active_plate.become(built.target_mobject)
                if self._step_family and (mob := getattr(anim, "mobject", None)) is not None and mob not in self.mobjects:
                    self.mobjects.append(mob)
            self._step_updaters(dt=self._step_dt if self._step_dt is not None else (run_time / max(1, self._step_count)), steps=self._step_count)
        else:
            self.played.append((args, kwargs))
        return self

    def wait(self, duration: float = 0.0):
        self.waited.append(float(duration))
        if self._step_updaters_enabled:
            if self._step_family:
                self._step_updaters(dt=self._step_dt if self._step_dt is not None else 0.05, steps=self._step_count)
            else:
                self.play(run_time=duration)
        return self

    def wait_to(self, _cue):
        if self._step_updaters_enabled:
            self._step_updaters(dt=self._step_dt or 0.05, steps=self._step_count)

    def wait_remaining(self, _shot_id, min_pad: float = 0.0):
        if self._step_updaters_enabled:
            self._step_updaters(dt=self._step_dt or 0.05, steps=self._step_count)


@pytest.fixture
def make_stub_scene():
    """Return a factory creating lightweight headless StubScene instances."""
    return lambda animate_mode=True, **attrs: StubScene(animate_mode=animate_mode, **attrs)


class FakeVec(list):
    """Lightweight 3D vector stub supporting arithmetic without NumPy."""
    def __init__(self, vals): super().__init__(float(v) for v in vals)
    def copy(self): return FakeVec(self)
    def __neg__(self): return FakeVec(-v for v in self)
    def __add__(self, other): return FakeVec(a + b for a, b in zip(self, other))
    def __sub__(self, other): return FakeVec(a - b for a, b in zip(self, other))
    def __mul__(self, scalar): return FakeVec(v * float(scalar) for v in self)
    def __rmul__(self, scalar): return self.__mul__(scalar)


class FakeAnimBuilder:
    """Lightweight `.animate` builder recording scale/shift transforms for headless camera tests."""
    def __init__(self, mob):
        self.mob, self.ops = mob, []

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


class FakeMobject:
    """Lightweight headless Mobject geometry/style/updater stub (no Manim or NumPy required)."""

    def __init__(
        self, *, name: str = "", width: float = 1.0, height: float = 0.5, x: float = 0.0, y: float = 0.0, z: float = 0.0,
        center: tuple[float, float, float] | None = None, z_index: float = 0.0, text: str = "", source_text: str | None = None,
        font_size: float = 36.0, fill_color: str | None = None, fill_opacity: float = 1.0, stroke_color: str | None = None,
        stroke_opacity: float = 1.0, stroke_width: float = 0.0, opacity: float = 1.0,
        bbox: tuple[float, float, float, float] | None = None, submobjects: list | None = None,
        updaters: list | None = None, on_clear_updaters=None, **attrs,
    ):
        self.name, self._w, self._h = name, float(width), float(height)
        if center is not None:
            self._x, self._y, self._z = float(center[0]), float(center[1]), float(center[2]) if len(center) > 2 else 0.0
        else:
            self._x, self._y, self._z = float(x), float(y), float(z)
        self.z_index, self.text, self.source_text = z_index, text, (name if source_text is None else source_text)
        self.font_size, self.fill_color, self.fill_opacity = float(font_size), fill_color, float(fill_opacity)
        self.stroke_color, self.stroke_opacity, self.stroke_width = stroke_color, float(stroke_opacity), float(stroke_width)
        self.opacity, self._bbox, self._on_clear_updaters = float(opacity), bbox, on_clear_updaters
        self.submobjects: list = list(submobjects) if submobjects is not None else []
        self.updaters: list = list(updaters) if updaters is not None else []
        for k, v in attrs.items():
            setattr(self, k, v)

    width = property(lambda self: self._w)
    height = property(lambda self: self._h)
    animate = property(lambda self: FakeAnimBuilder(self))
    def get_width(self) -> float: return self._w
    def get_height(self) -> float: return self._h
    def get_center(self) -> FakeVec: return FakeVec((self._x, self._y, self._z))
    def get_x(self) -> float: return self._x
    def get_y(self) -> float: return self._y
    def get_left(self) -> FakeVec: return FakeVec((self._x - self._w / 2.0, self._y, self._z))
    def get_right(self) -> FakeVec: return FakeVec((self._x + self._w / 2.0, self._y, self._z))
    def get_top(self) -> FakeVec: return FakeVec((self._x, self._y + self._h / 2.0, self._z))
    def get_bottom(self) -> FakeVec: return FakeVec((self._x, self._y - self._h / 2.0, self._z))
    def get_fill_opacity(self) -> float: return self.fill_opacity
    def get_fill_color(self): return self.fill_color
    def get_stroke_opacity(self) -> float: return self.stroke_opacity
    def get_stroke_color(self): return self.stroke_color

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

    def set_fill(self, color=None, opacity=None, **_kw):
        if color is not None: self.fill_color = color
        if opacity is not None: self.fill_opacity = float(opacity)
        return self

    def set_stroke(self, color=None, opacity=None, width=None, **_kw):
        if color is not None: self.stroke_color = color
        if opacity is not None: self.stroke_opacity = float(opacity)
        if width is not None: self.stroke_width = float(width)
        return self

    def set_opacity(self, opacity: float, **_kw):
        self.opacity = self.fill_opacity = float(opacity)
        return self

    def set_z_index(self, z: float):
        self.z_index = z
        return self

    def move_to(self, point):
        self._x, self._y = float(point[0]), float(point[1])
        if len(point) > 2: self._z = float(point[2])
        return self

    def shift(self, vec):
        self._x += float(vec[0])
        self._y += float(vec[1])
        if len(vec) > 2: self._z += float(vec[2])
        return self

    def scale(self, factor: float, about_point=None):
        f = float(factor)
        if about_point is not None:
            px, py = float(about_point[0]), float(about_point[1])
            pz = float(about_point[2]) if len(about_point) > 2 else self._z
            self._x, self._y, self._z = px + f * (self._x - px), py + f * (self._y - py), pz + f * (self._z - pz)
        self._w, self._h = self._w * f, self._h * f
        return self

    def scale_to_fit_width(self, target_w: float):
        return self.scale(float(target_w) / max(1e-9, self._w))

    def scale_to_fit_height(self, target_h: float):
        return self.scale(float(target_h) / max(1e-9, self._h))

    def stretch_to_fit_width(self, target_w: float):
        self._w = float(target_w)
        return self

    def stretch_to_fit_height(self, target_h: float):
        self._h = float(target_h)
        return self


@pytest.fixture
def make_fake_mobject():
    """Return a factory creating headless FakeMobject geometry stubs."""
    return lambda **kwargs: FakeMobject(**kwargs)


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
        pixel_width=pixel_w, pixel_height=pixel_h,
        frame_width=_DEFAULT_FRAME_WIDTH, frame_height=_DEFAULT_FRAME_HEIGHT,
    )
    if with_image_loader:
        fake_manim.ImageMobject = _PlateImageMobject
        fake_manim.Rectangle = lambda width=1.0, height=1.0, **_kw: FakeMobject(width=width, height=height)
        fake_manim.RoundedRectangle = fake_manim.Rectangle
        fake_manim.Group = lambda *items: FakeMobject(submobjects=list(items))
    monkeypatch.setitem(sys.modules, "manim", fake_manim)
    return fake_manim


def _make_layout_stub_mob(text: str = "", width: float = 0.5, height: float = 0.5) -> FakeMobject:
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

    m.shift, m.match_y, m.align_to = _shift, _match_y, (lambda other, _edge: _match_y(other))
    return m


def _make_layout_stub_group(*items) -> FakeMobject:
    g = _make_layout_stub_mob("", width=0.0, height=0.0)
    g.submobjects = list(items)

    def _recompute():
        if not g.submobjects:
            g._w = g._h = g._x = g._y = 0.0
            return
        xs = [(m.get_left()[0], m.get_right()[0]) for m in g.submobjects]
        ys = [(m.get_bottom()[1], m.get_top()[1]) for m in g.submobjects]
        left, right = min(a for a, _ in xs), max(b for _, b in xs)
        bottom, top = min(a for a, _ in ys), max(b for _, b in ys)
        g._w, g._h, g._x, g._y = right - left, top - bottom, (left + right) / 2.0, (bottom + top) / 2.0

    def _arrange(direction, buff: float = 0.2, **_kw):
        cursor = 0.0
        vertical = direction == (0.0, -1.0, 0.0)
        for m in g.submobjects:
            delta = ((0.0, (cursor - m.height / 2.0) - m.get_center()[1], 0.0)
                     if vertical else ((cursor + m.width / 2.0) - m.get_center()[0], 0.0, 0.0))
            m.shift(delta)
            cursor = cursor - (m.height + float(buff)) if vertical else cursor + (m.width + float(buff))
        _recompute()
        return g

    g.arrange = _arrange
    _recompute()
    return g


def _build_sync_stub_modules(monkeypatch) -> types.SimpleNamespace:
    if "numpy" not in sys.modules and not _has_module("numpy"):
        stub_np = types.ModuleType("numpy")
        stub_np.array = lambda vals, dtype=float: FakeVec(vals)
        stub_np.linalg = types.SimpleNamespace(norm=lambda v: math.sqrt(sum(float(x) * float(x) for x in v)))
        monkeypatch.setitem(sys.modules, "numpy", stub_np)
    _StubPrism = type("_StubPrism", (FakeMobject,), {})
    _StubImage = type("_StubImage", (FakeMobject,), {})

    class _StubText(FakeMobject):
        def __init__(self, text="نص", **kw):
            super().__init__(width=kw.pop("width", 2.0), height=kw.pop("height", 1.0), source_text=text, **kw)

    class _StubThreeDScene(StubScene):
        def __init__(self, *args, **kwargs):
            super().__init__()
            self._fixed_in_frame = self.fixed

    stub_manim = types.ModuleType("manim")
    stub_manim.config = types.SimpleNamespace(frame_rate=30.0, frame_width=_DEFAULT_FRAME_WIDTH, frame_height=_DEFAULT_FRAME_HEIGHT)
    for name in ("Cube", "Cylinder", "DashedLine", "DecimalNumber", "Line", "Line3D",
                 "MarkupText", "MathTex", "Paragraph", "Sphere", "Surface", "SVGMobject", "Tex", "Torus"):
        setattr(stub_manim, name, type(name, (FakeMobject,), {}))
    stub_manim.Prism, stub_manim.Text, stub_manim.ImageMobject, stub_manim.ThreeDScene = _StubPrism, _StubText, _StubImage, _StubThreeDScene

    stub_arabic = types.ModuleType("components.arabic")
    for fn in ("active_word_timestamps", "resolve_word_timestamps_for_text", "set_active_word_timestamps"):
        setattr(stub_arabic, fn, lambda *a, **k: None)
    stub_layout = types.ModuleType("components.layout")
    stub_layout.REPO_ROOT, stub_layout.SAFE_X = Path(REPO_ROOT), _DEFAULT_FRAME_WIDTH * 0.4
    stub_layout.SAFE_Y, stub_layout.SAFE_Y_BOTTOM = _DEFAULT_FRAME_HEIGHT * 0.4, -_DEFAULT_FRAME_HEIGHT * 0.4

    import components.tokens as real_tokens
    stub_tokens = types.ModuleType("components.tokens")
    for k in ("MAIN_TITLE_DEFAULT_PT", "SCALE_HIERARCHY", "SFX_MAX_GAIN_DB", "SFX_PRESETS",
              "clear_fg_motion_updaters", "clear_scene_fg_motion", "filter_pure_2d_hud_targets",
              "is_text_mobject", "is_world_3d_mob"):
        setattr(stub_tokens, k, getattr(real_tokens, k))
    stub_tokens.__dict__.update(
        APCA_LC_BODY=60.0, APCA_LC_LARGE=45.0, C=types.SimpleNamespace(BG="#0A0E1A"),
        EASE=types.SimpleNamespace(standard=lambda t: t, exit=lambda t: t, enter=lambda t: t),
        FONT="Noto Kufi Arabic", MIN_FONT_SIZE=38, REPO_ROOT=Path(REPO_ROOT),
        _atomic_write_text=lambda *a, **k: None, alpha_composite_hex=lambda fg, bg, a: fg,
        apca_contrast=lambda *a, **k: 80.0, contrast_ratio=lambda *a, **k: 10.0,
        luminance=lambda *a, **k: 0.5, rgb_to_hex=lambda *a, **k: "#FFFFFF", wcag_ok=lambda *a, **k: True,
    )
    for mod_name, mod_obj in (("manim", stub_manim), ("components.arabic", stub_arabic),
                              ("components.layout", stub_layout), ("components.tokens", stub_tokens)):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    return types.SimpleNamespace(Mob=FakeMobject, Prism=_StubPrism, Text=_StubText, Image=_StubImage)


def load_component_with_stub_manim(monkeypatch, target: str, *, prefer_real_manim: bool = False):
    """Unified parameterized loader for `components.sync` or `components.badges` under stubbed or real Manim."""
    if target == "sync":
        if "manim" in sys.modules or _has_module("manim"):
            return importlib.import_module("components.sync"), None
        stubs = _build_sync_stub_modules(monkeypatch)
        monkeypatch.delitem(sys.modules, "components.sync", raising=False)
        sync_mod = importlib.import_module("components.sync")
        monkeypatch.setitem(sys.modules, "components.sync", sync_mod)
        return sync_mod, stubs
    if target != "badges":
        raise ValueError(f"Unsupported stub Manim target: {target!r}")
    if prefer_real_manim and _has_module("manim"):
        return importlib.import_module("components.badges")
    fake_manim = types.ModuleType("manim")
    fake_manim.__dict__.update(
        UP=(0.0, 1.0, 0.0), DOWN=(0.0, -1.0, 0.0), LEFT=(-1.0, 0.0, 0.0), RIGHT=(1.0, 0.0, 0.0),
        ORIGIN=(0.0, 0.0, 0.0), VGroup=_make_layout_stub_group, Group=_make_layout_stub_group, BOLD="BOLD",
        Circle=lambda radius=0.1, **_kw: _make_layout_stub_mob("%o", width=radius * 2, height=radius * 2),
        Line=lambda start, end, **_kw: _make_layout_stub_mob("/", width=abs(end[0] - start[0]), height=abs(end[1] - start[1])),
        RoundedRectangle=lambda width=1.0, height=1.0, **_kw: _make_layout_stub_mob("rect", width=width, height=height),
        MarkupText=lambda text, **_kw: _make_layout_stub_mob(text, width=max(0.25, 0.22 * len(str(text))), height=0.5),
    )
    fake_icons = types.ModuleType("components.icons")
    fake_icons.__dict__.update(
        DEFAULT_ICON_SECONDARY_FALLBACKS={}, ICONS_ROOT=Path("."),
        _harmonious_secondary_color=lambda c, bg: c, flatten_icon_layers=lambda m: m,
        load_icon=lambda *a, **kw: _make_layout_stub_mob("icon"), paired_icon_height=lambda *a, **kw: 0.5,
        resolve_icon_path=lambda *a, **kw: Path("."),
    )
    fake_layout = types.ModuleType("components.layout")
    fake_layout.__dict__.update(
        LayoutOverflowError=RuntimeError, divider=lambda *a, **kw: _make_layout_stub_mob("divider"),
        fit=lambda m, **_kw: m,
        centered_stack=lambda *items, buff=0.22, **_kw: _make_layout_stub_group(*items).arrange(fake_manim.DOWN, buff=buff),
    )
    for mod_name, mod_obj in (("manim", fake_manim), ("components.icons", fake_icons), ("components.layout", fake_layout)):
        monkeypatch.setitem(sys.modules, mod_name, mod_obj)
    monkeypatch.delitem(sys.modules, "components.badges", raising=False)
    badges = importlib.import_module("components.badges")
    monkeypatch.setattr(
        badges, "ar_numeric_markup",
        lambda text, size=24, color=None, **_kw: _make_layout_stub_mob(str(text), width=max(0.25, 0.22 * len(str(text))), height=0.5),
    )
    return badges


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
def live_retention_pacing_audit():
    """Session-scoped live-repo retention pacing audit."""
    from pipeline import qc_local

    return qc_local.check_retention_pacing(repo_root=Path(REPO_ROOT))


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
        case_name: str, cat_obj: dict, *, md_text: str | None = None,
        meta_text: str | None = None, cfg_obj: dict | None = None, write_default_cfg: bool = False,
    ) -> tuple[int, str]:
        case_dir = tmp_path / case_name
        case_dir.mkdir(parents=True, exist_ok=True)
        cat_p, md_p, meta_p = case_dir / "sources.json", case_dir / "مصادر.md", case_dir / "metadata_seo.md"
        cat_p.write_text(json.dumps(cat_obj, ensure_ascii=False, indent=2), encoding="utf-8")
        md_p.write_text(st.render_markdown(cat_obj) if md_text is None else md_text, encoding="utf-8")
        meta_p.write_text(live_sources_payloads.metadata_seo_text if meta_text is None else meta_text, encoding="utf-8")
        if cfg_obj is not None or write_default_cfg:
            cfg_data = live_sources_payloads.config_copy() if cfg_obj is None else cfg_obj
            (case_dir / "sources_config.json").write_text(json.dumps(cfg_data, ensure_ascii=False, indent=2), encoding="utf-8")
        args = argparse.Namespace(
            schema=str(st.DEFAULT_SCHEMA), catalog=str(cat_p), markdown=str(md_p), metadata=str(meta_p),
            episode="iraq-digital-govt", srt=str(ep_dir / "captions" / "captions.ar.srt"),
            manifest=str(ep_dir / "localization_manifest.json"), log=None,
        )
        buf = io.StringIO()
        with redirect_stdout(buf), redirect_stderr(buf):
            rc = st.cmd_lint(args)
        return rc, buf.getvalue()
    return _run


def make_manifest_entry(path: str = "baghdad_clean.jpg", *, canonical: bool = False, **overrides) -> dict:
    """Unified media manifest entry factory for both lightweight QC entries and canonical normalized entries."""
    if canonical:
        from pipeline import media_selector
        sw, sh = int(overrides.pop("source_width", 7680)), int(overrides.pop("source_height", 4320))
        raw = {
            "path": path, "query": "baghdad skyline sunset", "context_ar": "بغداد",
            "source_type": "remote", "source_category": "real_photo", "source_domain": "upload.wikimedia.org",
            "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad_clean.jpg",
            "license": "CC BY-SA 4.0", "attribution": "Wikimedia Commons (Baghdad.jpg)",
            "plate_width": 7680, "plate_height": 4320, "source_width": sw, "source_height": sh,
            "file_size": 1024, "content_sha256": "", "visual_verified": True,
            "screening_method": "vision_ocr_verified_v6", "screening_notes": f"Vision+OCR verified test plate ({sw}x{sh})",
            "screening_schema_version": media_selector.SCREENING_SCHEMA_VERSION,
            "vision_semantic_score": 0.90, "ocr_summary": "clean (0 flags, text_density=0.02)", "subject_tag": "baghdad",
            **overrides,
        }
        if "semantic_score" not in overrides:
            rel_ev = media_selector._audit_manifest_entry_relevance(raw)
            if rel_ev["evaluated"] and rel_ev["computed_score"] is not None:
                raw["semantic_score"] = round(float(rel_ev["computed_score"]), 4)
        return media_selector.normalize_manifest_entry(raw)
    return {
        "path": path, "query": "Baghdad night skyline Tigris bridge", "context_ar": "خدمات كوكل وبغداد ليلاً",
        "source_url": "https://upload.wikimedia.org/wikipedia/commons/a/ab/Baghdad_clean.jpg",
        "attribution": "Wikimedia Commons (CC BY-SA 4.0)", "source_width": 7680, "source_height": 4320,
        "width": 7680, "height": 4320, "is_4k": True, "is_8k": True, **overrides,
    }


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


