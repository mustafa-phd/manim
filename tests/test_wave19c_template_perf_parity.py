"""Wave 19C unit & performance tests:
1. Newton-Raphson `cubic_bezier` accuracy (<= 1e-6) & speedup in `template/brand/theme.py`
2. `_box()` per-pass caching & post-scale `effective_font_size()` in `template/scripts/layout_lint.py`
3. `template/scripts/finalize.py` & `template/scripts/qc.py` canonical delegation & filter-order parity
4. `Makefile` profile targets (`youtube-8k60`, `facebook-1080p60`) lossless mezzanine / direct `--master` routing
"""
from __future__ import annotations

import ast
import importlib.util
import json
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
TEMPLATE_BRAND_THEME = REPO_ROOT / "template" / "brand" / "theme.py"
TEMPLATE_SCRIPTS_DIR = REPO_ROOT / "template" / "scripts"
MAKEFILE_PATH = REPO_ROOT / "Makefile"


def _load_module_from_path(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    assert spec is not None and spec.loader is not None
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _reference_bisection_bezier(x1: float, y1: float, x2: float, y2: float):
    """Original 40-iteration Python bisection reference implementation."""
    def bez(a, b, s):
        return 3 * a * s * (1 - s) ** 2 + 3 * b * s ** 2 * (1 - s) + s ** 3

    def rate(t):
        if t <= 0:
            return 0.0
        if t >= 1:
            return 1.0
        lo, hi = 0.0, 1.0
        for _ in range(40):
            mid = (lo + hi) / 2
            if bez(x1, x2, mid) < t:
                lo = mid
            else:
                hi = mid
        return bez(y1, y2, (lo + hi) / 2)

    return rate


def _flag_value(cmd: list[str], flag: str) -> str:
    idx = cmd.index(flag)
    return cmd[idx + 1]


# ============================================================================================
# 1. Newton-Raphson `cubic_bezier` Accuracy & Speedup
# ============================================================================================

@pytest.mark.parametrize(
    "curve",
    [
        (0.2, 0.0, 0.38, 0.9),     # EASE.standard
        (0.0, 0.0, 0.38, 0.9),     # EASE.enter
        (0.2, 0.0, 1.0, 0.9),      # EASE.exit
        (0.4, 0.14, 0.3, 1.0),     # EASE.expressive
        (0.0, 0.0, 0.3, 1.0),      # EASE.expressive_enter
        (0.2, 0.0, 0.0, 1.0),      # EASE.emphasized
        (0.0, 0.0, 0.0, 1.0),      # Flat derivative at s=0
        (1.0, 0.0, 1.0, 1.0),      # Flat derivative at s=1
        (0.0, 1.0, 1.0, 0.0),      # Steep S-curve
        (0.34, 1.56, 0.64, 1.0),   # Overshoot (y > 1)
        (0.0, 0.0, 1.0, 1.0),      # Linear identity
        (0.25, 0.25, 0.75, 0.75),  # Linear diagonal
    ],
)
def test_cubic_bezier_newton_raphson_matches_bisection_within_1e6(curve: tuple[float, float, float, float]) -> None:
    theme_mod = _load_module_from_path("_wave19c_theme", TEMPLATE_BRAND_THEME)
    fast = theme_mod.cubic_bezier(*curve)
    ref = _reference_bisection_bezier(*curve)

    # Boundary clamping
    assert fast(-0.5) == 0.0
    assert fast(0.0) == 0.0
    assert fast(1.0) == 1.0
    assert fast(1.5) == 1.0

    # Sample 201 points including near-0 and near-1 edge regimes
    samples = [i / 200.0 for i in range(1, 200)] + [1e-5, 1e-4, 1e-3, 1.0 - 1e-3, 1.0 - 1e-4, 1.0 - 1e-5]
    max_err = 0.0
    for t in samples:
        err = abs(fast(t) - ref(t))
        if err > max_err:
            max_err = err
    assert max_err <= 1e-6, f"Curve {curve} max error {max_err:.3e} > 1e-6"


def test_cubic_bezier_ease_presets_and_speedup() -> None:
    theme_mod = _load_module_from_path("_wave19c_theme_perf", TEMPLATE_BRAND_THEME)
    for preset in ("standard", "enter", "exit", "expressive", "expressive_enter", "emphasized"):
        fn = getattr(theme_mod.EASE, preset)
        assert fn(0.0) == 0.0
        assert fn(1.0) == 1.0
        assert 0.0 < fn(0.5) < 1.0

    curve = (0.2, 0.0, 0.38, 0.9)
    fast = theme_mod.cubic_bezier(*curve)
    ref = _reference_bisection_bezier(*curve)
    ts = [i / 500.0 for i in range(1, 500)]

    # Warm-up
    for t in ts[:20]:
        fast(t)
        ref(t)

    rounds = 6
    t0 = time.perf_counter()
    for _ in range(rounds):
        for t in ts:
            ref(t)
    ref_s = time.perf_counter() - t0

    t1 = time.perf_counter()
    for _ in range(rounds):
        for t in ts:
            fast(t)
    fast_s = time.perf_counter() - t1

    speedup = ref_s / max(fast_s, 1e-9)
    assert speedup >= 5.0, f"Expected significant Newton-Raphson speedup (>=5x), got {speedup:.2f}x"


# ============================================================================================
# 2. `layout_lint.py` `_box()` Caching & Post-Scale Effective Text Sizes
# ============================================================================================

class _StubMob:
    def __init__(
        self,
        *,
        width: float = 1.0,
        height: float = 0.5,
        cx: float = 0.0,
        cy: float = 0.0,
        fill_color: str = "#FFFFFF",
        fill_opacity: float = 1.0,
        font_size: float | None = None,
        _is_text: bool = False,
        **extra,
    ):
        self.width = float(width)
        self.height = float(height)
        self.cx = float(cx)
        self.cy = float(cy)
        self._fill_color = fill_color
        self._fill_opacity = float(fill_opacity)
        self.submobjects = []
        if font_size is not None:
            self.font_size = font_size
        self._is_text = _is_text
        for k, v in extra.items():
            setattr(self, k, v)

    def has_points(self) -> bool:
        return self.width > 0 and self.height > 0

    def family_members_with_points(self):
        return [self] if self.has_points() else []

    def get_left(self):
        return (self.cx - self.width / 2.0, self.cy, 0.0)

    def get_right(self):
        return (self.cx + self.width / 2.0, self.cy, 0.0)

    def get_bottom(self):
        return (self.cx, self.cy - self.height / 2.0, 0.0)

    def get_top(self):
        return (self.cx, self.cy + self.height / 2.0, 0.0)

    def get_fill_color(self) -> str:
        return self._fill_color

    def get_fill_opacity(self) -> float:
        return self._fill_opacity


def test_layout_lint_caches_box_once_per_mobject_per_pass(monkeypatch: pytest.MonkeyPatch) -> None:
    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    import layout_lint  # noqa: E402

    # 10 texts (two intentionally overlapping) + 12 background plates
    texts = [
        _StubMob(
            width=1.4,
            height=0.5,
            cx=-4.0 + (i % 5) * 2.0,
            cy=1.5 if i < 5 else -1.5,
            fill_color="#FFFFFF",
            fill_opacity=1.0,
            font_size=42,
            source_text=f"نص {i}",
            _is_text=True,
        )
        for i in range(9)
    ]
    # Overlapping 10th text right on top of texts[0]
    texts.append(
        _StubMob(
            width=1.4,
            height=0.5,
            cx=texts[0].cx + 0.1,
            cy=texts[0].cy,
            fill_color="#FFFFFF",
            fill_opacity=1.0,
            font_size=42,
            source_text="نص متداخل",
            _is_text=True,
        )
    )
    shapes = [
        _StubMob(
            width=2.2,
            height=1.0,
            cx=-4.0 + (i % 6) * 1.6,
            cy=1.5 if i < 6 else -1.5,
            fill_color="#241047",
            fill_opacity=0.95,
        )
        for i in range(12)
    ]

    scene = SimpleNamespace(
        time=2.5,
        mobjects=shapes + texts,
        camera=SimpleNamespace(background_color="#12002B"),
    )

    orig_box = layout_lint._box
    call_count = 0

    def _counting_box(m):
        nonlocal call_count
        call_count += 1
        return orig_box(m)

    monkeypatch.setattr(layout_lint, "_box", _counting_box)
    issues = layout_lint.lint_scene(scene, max_active=30)

    # Without caching: T + T*S + T*(T-1) = 10 + 120 + 90 = 220 calls.
    # With per-pass caching: at most T + S = 22 calls (1 per mobject).
    assert call_count <= len(texts) + len(shapes), (
        f"Expected <= {len(texts) + len(shapes)} _box() calls, got {call_count}"
    )
    assert any(i["kind"] == "overlap" for i in issues)

    # Standalone _effective_background() still works without box_cache
    bg = layout_lint._effective_background(texts[0].cx, texts[0].cy, "#12002B", shapes, exclude=texts[0])
    assert bg.startswith("#")


def test_layout_lint_post_scale_effective_font_sizes() -> None:
    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    import layout_lint  # noqa: E402

    # 1. Explicit _effective_font_size set by layout.fit()
    m_fit = _StubMob(font_size=52, _effective_font_size=30.0, _is_text=True, source_text="مضغوط")
    assert layout_lint.effective_font_size(m_fit) == pytest.approx(30.0)

    # 2. initial_height scaling (without _orig_height)
    m_init_h = _StubMob(font_size=48, height=0.4, initial_height=0.8, _is_text=True, source_text="ارتفاع")
    assert layout_lint.effective_font_size(m_init_h) == pytest.approx(24.0)

    # 3. _orig_width shrinking via scale_to_fit_width()
    m_orig_w = _StubMob(font_size=44, width=1.0, _orig_width=2.0, _is_text=True, source_text="عرض")
    assert layout_lint.effective_font_size(m_orig_w) == pytest.approx(22.0)

    # 4. Minimum across multiple post-scale signals wins
    m_multi = _StubMob(
        font_size=48,
        _effective_font_size=36.0,
        height=0.5,
        _orig_height=1.0,
        _is_text=True,
        source_text="متعدد",
    )
    assert layout_lint.effective_font_size(m_multi) == pytest.approx(24.0)

    scene = SimpleNamespace(
        time=1.0,
        mobjects=[m_fit, m_init_h, m_orig_w],
        camera=SimpleNamespace(background_color="#12002B"),
    )
    issues = layout_lint.lint_scene(scene, check_contrast=False)
    too_small = [i for i in issues if i["kind"] == "too_small"]
    assert len(too_small) == 3


# ============================================================================================
# 3. `template/scripts/finalize.py` & `template/scripts/qc.py` Canonical Spec Parity
# ============================================================================================

@pytest.mark.parametrize("profile,expected_scale,expected_vbr,expected_maxrate", [
    ("youtube-8k60", "scale=7680:4320:flags=lanczos", "80M", "120M"),
    ("facebook-1080p60", "scale=1920:1080:flags=lanczos", "10M", "12M"),
])
@pytest.mark.parametrize("color_space", ["bt709", "bt601", "unknown"])
def test_template_finalize_never_scales_after_420_and_preserves_canonical_flags(
    profile: str,
    expected_scale: str,
    expected_vbr: str,
    expected_maxrate: str,
    color_space: str,
) -> None:
    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    sys.modules.pop("finalize", None)
    import finalize as tpl_finalize  # noqa: E402
    from pipeline import finalize as canonical_finalize

    assert tpl_finalize is canonical_finalize

    cmd = [
        str(c)
        for c in tpl_finalize.build_encode_cmd(
            "silent.mkv",
            "final.wav",
            f"out_{profile}.mp4",
            codec="h264",
            crf=14,
            preset="slow",
            vdur=10.0,
            video_info={"r_frame_rate": "60/1", "color_space": color_space},
            profile=profile,
        )
    ]

    vf = _flag_value(cmd, "-vf")
    parts = [p.strip() for p in vf.split(",") if p.strip()]

    # Must NEVER scale after 4:2:0 chroma subsampling
    scale_indices = [i for i, p in enumerate(parts) if p.startswith("scale=")]
    yuv420_indices = [i for i, p in enumerate(parts) if p == "format=yuv420p"]
    assert scale_indices, f"Expected scale filter in -vf={vf!r}"
    assert yuv420_indices, f"Expected final format=yuv420p in -vf={vf!r}"
    assert max(scale_indices) < min(yuv420_indices), (
        f"Scaling occurred after 4:2:0 subsampling in -vf={vf!r}"
    )

    # Progressive scan filter + final format=yuv420p
    assert expected_scale in parts
    assert "setparams=field_mode=prog" in parts
    assert parts.index("setparams=field_mode=prog") < parts.index("format=yuv420p")
    assert parts[-1] == "format=yuv420p"

    # Closed GOP, progressive, BT.709, and Constrained VBR flags preserved
    assert _flag_value(cmd, "-g") == "120"
    assert _flag_value(cmd, "-keyint_min") == "120"
    assert _flag_value(cmd, "-sc_threshold") == "0"
    assert _flag_value(cmd, "-flags") == "+cgop-ildct-ilme"
    x264 = _flag_value(cmd, "-x264-params")
    assert "open-gop=0" in x264 and "scenecut=0" in x264 and "interlaced=0" in x264
    assert _flag_value(cmd, "-colorspace") == "bt709"
    assert _flag_value(cmd, "-color_primaries") == "bt709"
    assert _flag_value(cmd, "-color_trc") == "bt709"
    assert _flag_value(cmd, "-color_range") == "tv"
    assert _flag_value(cmd, "-b:v") == expected_vbr
    assert _flag_value(cmd, "-maxrate") == expected_maxrate


def test_template_qc_cleanly_delegates_to_canonical_qc_core_without_sys_path_mutation() -> None:
    qc_src = (TEMPLATE_SCRIPTS_DIR / "qc.py").read_text(encoding="utf-8")
    tree = ast.parse(qc_src)
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == "path":
            if isinstance(node.value, ast.Name) and node.value.id == "sys":
                pytest.fail("template/scripts/qc.py must not reference or mutate sys.path")

    if str(TEMPLATE_SCRIPTS_DIR) not in sys.path:
        sys.path.insert(0, str(TEMPLATE_SCRIPTS_DIR))
    sys.modules.pop("qc", None)
    import qc as tpl_qc  # noqa: E402
    from pipeline import qc_core

    assert tpl_qc is qc_core
    assert "youtube-8k60" in tpl_qc.EXPORT_PROFILES_QC
    assert "facebook-1080p60" in tpl_qc.EXPORT_PROFILES_QC
    assert callable(tpl_qc.main)


# ============================================================================================
# 4. `Makefile` Profile Targets Lossless Mezzanine / Direct `--master` Parity
# ============================================================================================

@pytest.mark.parametrize(
    "target,expected_profile,expected_out",
    [
        ("youtube-8k60", "youtube-8k60", "videos/iraq-digital-govt/ministry_digital_economy_youtube_8k60.mp4"),
        ("facebook-1080p60", "facebook-1080p60", "videos/iraq-digital-govt/ministry_digital_economy_facebook_1080p60.mp4"),
    ],
)
def test_makefile_profile_targets_avoid_lossy_master_mp4_by_default(
    target: str,
    expected_profile: str,
    expected_out: str,
) -> None:
    proc = subprocess.run(
        ["make", "-s", target, "DRY_RUN=1"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc.returncode == 0, f"make {target} DRY_RUN=1 failed:\n{proc.stderr}"
    plan = json.loads(proc.stdout)
    assert plan["profile"] == expected_profile
    assert plan["export_out"].endswith(expected_out)
    # Must NOT fall back to a lossy master MP4 when VIDEO is omitted
    assert not plan["export_source"].endswith("_master.mp4"), (
        f"Makefile target {target} fell back to lossy master MP4: {plan['export_source']}"
    )
    assert "_master_mezzanine." in plan["export_source"]
    assert plan.get("skip_lossy_finalize") is True


def test_makefile_profile_targets_support_prores_mezzanine_and_explicit_video() -> None:
    proc_prores = subprocess.run(
        ["make", "-s", "youtube-8k60", "DRY_RUN=1", "MEZZANINE_CODEC=prores"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc_prores.returncode == 0, proc_prores.stderr
    plan_prores = json.loads(proc_prores.stdout)
    assert plan_prores["export_source"].endswith("_master_mezzanine.mov")
    assert plan_prores["skip_lossy_finalize"] is True

    proc_explicit = subprocess.run(
        ["make", "-s", "facebook-1080p60", "DRY_RUN=1", "VIDEO=build/custom_lossless.mkv"],
        cwd=str(REPO_ROOT),
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )
    assert proc_explicit.returncode == 0, proc_explicit.stderr
    plan_explicit = json.loads(proc_explicit.stdout)
    assert plan_explicit["export_source"].endswith("build/custom_lossless.mkv")
