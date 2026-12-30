"""Ensure repository root precedes template/brand on sys.path and centralize dependency guards."""
import importlib
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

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
        color_transfer: str = "bt709",
        color_space: str = "bt709",
        color_primaries: str = "bt709",
        pix_fmt: str = "yuv420p",
        profile: str | None = None,
        color_range: str = "tv",
        duration: str = "10.0",
        fps: str = "60/1",
    ) -> dict:
        return {
            "format": {"duration": duration, "bit_rate": str(bitrate_bps)},
            "streams": [
                {
                    "codec_type": "video",
                    "codec_name": "hevc" if hevc else "h264",
                    "codec_tag_string": "hvc1" if hevc else "avc1",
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
                    "color_range": color_range,
                    "duration": duration,
                    "bit_rate": str(bitrate_bps),
                },
                {
                    "codec_type": "audio",
                    "codec_name": "aac",
                    "profile": "LC",
                    "sample_rate": "48000",
                    "duration": duration,
                },
            ],
        }

    return _build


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



