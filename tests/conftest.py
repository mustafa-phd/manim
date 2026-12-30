"""Ensure repository root precedes episode dir on sys.path and centralize dependency guards."""
import ast
import copy
import importlib
import json
import shutil
import struct
import subprocess
import sys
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


def pytest_configure(config):
    """Register centralized dependency markers used across root test suites."""
    config.addinivalue_line("markers", "requires_manim: skip test when manim is unavailable")
    config.addinivalue_line("markers", "requires_pil: skip test when Pillow (PIL) is unavailable")
    config.addinivalue_line("markers", "requires_raqm: skip test when Pillow libraqm shaping is unavailable")
    config.addinivalue_line("markers", "requires_numpy: skip test when NumPy is unavailable")
    config.addinivalue_line("markers", "requires_ffmpeg: skip test when ffmpeg/ffprobe are unavailable")
    config.addinivalue_line("markers", "requires_ffmpeg_libx265: skip test when ffmpeg+libx265 is unavailable")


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
        if avg_frame_rate is not None:
            v_stream["avg_frame_rate"] = avg_frame_rate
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
    """Lightweight HTTP response stub supporting json(), content, bounded bytes, and streaming."""

    def __init__(
        self,
        status_code: int = 200,
        *,
        json_payload=None,
        content: bytes = b"",
        headers: dict | None = None,
        bounded_content: bytes | None = None,
    ):
        self.status_code = status_code
        self._json_payload = json_payload
        self.content = content
        self.headers = dict(headers or {})
        if bounded_content is not None:
            self._bounded_content = bounded_content

    def json(self):
        return self._json_payload

    def iter_content(self, chunk_size: int = 8192):
        yield self.content

    def close(self):
        pass

    def raise_for_status(self):
        if self.status_code >= 400:
            raise RuntimeError(f"HTTP {self.status_code}")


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
    """Lightweight headless Manim Scene stub recording add/play/wait/fixed calls."""

    def __init__(self, animate_mode: bool = True, **attrs):
        self.animate_mode = animate_mode
        self.added: list = []
        self.mobjects: list = []
        self.waited: list[float] = []
        self.fixed: list = []
        self.played: list = []
        self.camera = type("_StubCam", (), {"background_color": None})()
        for k, v in attrs.items():
            setattr(self, k, v)

    def add(self, *mobs):
        self.added.extend(mobs)
        for m in mobs:
            if m not in self.mobjects:
                self.mobjects.append(m)
        return self

    def remove(self, *mobs):
        for m in mobs:
            if m in self.mobjects:
                self.mobjects.remove(m)
        return self

    def add_fixed_in_frame_mobjects(self, *mobs):
        self.fixed.extend(mobs)
        return self

    def play(self, *args, **kwargs):
        self.played.append((args, kwargs))
        return self

    def wait(self, duration: float = 0.0):
        self.waited.append(float(duration))
        return self


@pytest.fixture
def make_stub_scene():
    """Return a factory creating lightweight headless StubScene instances."""

    def _build(animate_mode: bool = True, **attrs) -> StubScene:
        return StubScene(animate_mode=animate_mode, **attrs)

    return _build


class FakeMobject:
    """Lightweight headless Mobject geometry/text stub (no Manim or NumPy required)."""

    def __init__(
        self,
        *,
        width: float = 1.0,
        height: float = 0.5,
        x: float = 0.0,
        y: float = 0.0,
        z: float = 0.0,
        text: str = "",
        font_size: float = 36.0,
        **attrs,
    ):
        self._w = float(width)
        self._h = float(height)
        self._x = float(x)
        self._y = float(y)
        self._z = float(z)
        self.text = text
        self.font_size = float(font_size)
        self.submobjects: list = []
        for k, v in attrs.items():
            setattr(self, k, v)

    @property
    def width(self) -> float:
        return self._w

    @property
    def height(self) -> float:
        return self._h

    def get_width(self) -> float:
        return self._w

    def get_height(self) -> float:
        return self._h

    def get_center(self) -> tuple[float, float, float]:
        return (self._x, self._y, self._z)

    def get_x(self) -> float:
        return self._x

    def get_y(self) -> float:
        return self._y

    def get_left(self) -> tuple[float, float, float]:
        return (self._x - self._w / 2.0, self._y, self._z)

    def get_right(self) -> tuple[float, float, float]:
        return (self._x + self._w / 2.0, self._y, self._z)

    def get_top(self) -> tuple[float, float, float]:
        return (self._x, self._y + self._h / 2.0, self._z)

    def get_bottom(self) -> tuple[float, float, float]:
        return (self._x, self._y - self._h / 2.0, self._z)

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

    def scale(self, factor: float):
        self._w *= float(factor)
        self._h *= float(factor)
        return self

    def set_opacity(self, _opacity: float):
        return self


@pytest.fixture
def make_fake_mobject():
    """Return a factory creating headless FakeMobject geometry stubs."""

    def _build(**kwargs) -> FakeMobject:
        return FakeMobject(**kwargs)

    return _build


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
    """Session-scoped read-only cache of parsed repository Python sources and ASTs."""

    def __init__(self, repo_root: Path):
        self._root = repo_root.resolve()
        self._cache: dict[Path, tuple[str, ast.Module]] = {}

    def _key(self, path: Path | str) -> Path:
        p = Path(path)
        return p.resolve() if p.is_absolute() else (self._root / p).resolve()

    def get_source_and_tree(self, path: Path | str) -> tuple[str, ast.Module]:
        key = self._key(path)
        entry = self._cache.get(key)
        if entry is None:
            src = key.read_text(encoding="utf-8")
            tree = ast.parse(src, filename=str(key))
            entry = (src, tree)
            self._cache[key] = entry
        return entry

    def get_source(self, path: Path | str) -> str:
        return self.get_source_and_tree(path)[0]

    def get_tree(self, path: Path | str) -> ast.Module:
        return self.get_source_and_tree(path)[1]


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



