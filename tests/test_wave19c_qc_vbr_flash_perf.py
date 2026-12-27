"""Wave 19C unit & performance tests:
1. Deduplicated parallel 4K PNG verification in `qc_local.check_live_delivery_readiness`.
2. 60fps flash screener identical-frame & zero-opposing-pixel fast-paths (pure Python + NumPy)
   and non-silent-pass failed decode guards in `pipeline/qc_core.py` & `pipeline/qc_local.py`.
3. Constrained VBR bitrate ceiling checks (no brittle CBR minimum floor), resolution/fps checks,
   and `vertical-1080p30` / `vertical-9x16-30fps` parity in `qc_local.py` & `qc_core.py`.
4. Closed false-pass delivery & visual QC gaps:
   - WCAG 2.2 SC 1.4.7 `-20.0 dB` ducking headroom & `[-22.0, -20.0]` SFX bounds.
   - Real `validate_file` caption validation (`>= 0.083s` gap, `<= 17.0 CPS` for AR & EN).
   - Strict `8K60` upload checklist parity (rejecting legacy `4k60`-only fallback).
   - Headless visual QC (edge clipping & bottom-15% caption zone heuristic + metadata checks).
"""
from __future__ import annotations

import io
import json
import sys
import time
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from pipeline import qc_core, qc_local  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _solid_frame(w: int, h: int, rgb: tuple[int, int, int]) -> bytes:
    return bytes(rgb) * (w * h)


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
    """Create a lightweight valid thumbnail PNG with indigo canvas and focal relief contrast."""
    w, h = size
    bg = (18, 0, 43) if mode == "RGB" else (18, 0, 43, 255)
    im = Image.new(mode, (w, h), bg)
    # Add bright relief pattern inside left focal zone so focal_std >= 12.0
    fg = (240, 210, 90) if mode == "RGB" else (240, 210, 90, 255)
    for y in range(int(h * 0.25), int(h * 0.70)):
        for x in range(int(w * 0.10), int(w * 0.30)):
            im.putpixel((x, y), fg)
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path, format="PNG")


# ---------------------------------------------------------------------------
# 1. Deduplicated Parallel 4K PNG Verification
# ---------------------------------------------------------------------------

def test_live_delivery_deduplicates_thumbnail_png_decodes_and_avoids_full_rgb_copy(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Repeated PNG paths (e.g., top-level + platform:youtube-4k) are decoded strictly ONCE."""
    open_calls: list[str] = []
    orig_inspect = qc_local._inspect_thumbnail_png

    def _counting_inspect(png_file, **kwargs):
        open_calls.append(Path(png_file).name)
        return orig_inspect(png_file, **kwargs)

    monkeypatch.setattr(qc_local, "_inspect_thumbnail_png", _counting_inspect)
    audit = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert audit["ok"] is True, audit["violations"]

    # dist/thumbnails/iraq_trillion_4k.png appears in both top-level and platform:youtube-4k,
    # but must only be decoded ONCE.
    assert open_calls.count("iraq_trillion_4k.png") == 1
    assert len(open_calls) == len(set(open_calls))
    assert len(open_calls) == 5

    # Verify _inspect_thumbnail_png avoids full-frame .convert("RGB") on RGB PNGs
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


# ---------------------------------------------------------------------------
# 2. 60fps Flash Screener Identical-Frame Skip & Failed-Decode Guards
# ---------------------------------------------------------------------------

def test_flash_screener_pure_and_numpy_identical_frame_skip_equivalence_and_speed() -> None:
    """1,800 frames (30s @ 60fps, 160x90) of hold-and-cut completes in <1s in pure Python & matches NumPy."""
    w, h = 160, 90
    indigo = _solid_frame(w, h, (18, 0, 43))
    gold_q = _quadrant_frame(w, h, (255, 220, 80), (18, 0, 43))
    cyan_q = _quadrant_frame(w, h, (0, 210, 255), (18, 0, 43))

    # 30 seconds at 60fps: 3 long holds with 2 scene cuts (typical Manim hold-and-cut render)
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

    # Also verify qc_local matches qc_core identically on localized strobe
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


def test_failed_flash_decode_never_silently_passes_as_green(monkeypatch: pytest.MonkeyPatch) -> None:
    # 1. Zero frames analyzed must FAIL in both qc_core and qc_local
    for mod in (qc_core, qc_local):
        res_empty = mod.analyze_rgb_frames([], sample_fps=60, width=160, height=90)
        assert res_empty["pass"] is False
        assert res_empty["frames_analyzed"] == 0
        assert res_empty["general_flash"]["pass"] is False
        assert res_empty["red_flash"]["pass"] is False
        assert "decode_error" in res_empty

    # 2. Non-zero ffmpeg exit code in _stream_rgb24_frames raises RuntimeError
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

    # 3. evaluate_export_media rejects flash_info with frames_analyzed == 0 even if pass=True
    payload = _compliant_probe_payload(width=1920, height=1080, fps=60, level=42, video_bitrate=3_000_000)
    res = qc_local.evaluate_export_media(
        payload,
        flash_info={"pass": True, "frames_analyzed": 0, "max_transitions_in_1s": 0, "limit": 6},
        profile="facebook-1080p60",
    )
    assert res["ok"] is False
    assert res["checks"]["flash_screen"]["ok"] is False
    assert any("flash_screen" in v for v in res["violations"])


# ---------------------------------------------------------------------------
# 3. Constrained VBR Bitrate Check & Vertical Profile Parity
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
    profile_name: str,
    width: int,
    height: int,
    fps: int,
    level: int,
    low_vbr_bitrate: int,
) -> None:
    payload = _compliant_probe_payload(
        width=width,
        height=height,
        fps=fps,
        level=level,
        video_bitrate=low_vbr_bitrate,
    )
    res = qc_local.evaluate_export_media(
        payload,
        keyframe_info={"total_frames": fps * 4, "keyframe_indices": [0, fps * 2], "max_gop_frames": fps * 2},
        container_info={"fast_start": True, "edit_list": False},
        loudness_info={"lufs": -14.0, "true_peak": -1.2, "lra": 4.0},
        profile=profile_name,
    )
    assert res["ok"] is True, f"Clean Constrained VBR render falsely rejected: {res['violations']}"
    assert res["checks"]["video_bitrate_bounds"]["ok"] is True
    assert res["checks"]["video_resolution"]["ok"] is True
    assert res["checks"]["video_fps"]["ok"] is True

    # Also verify qc_core.evaluate_export_encoding accepts both vertical-1080p30 and vertical-9x16-30fps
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


def test_constrained_vbr_still_rejects_excessive_bitrate_and_wrong_resolution_or_fps() -> None:
    # Over maxrate ceiling (> 132 Mbps for youtube-8k60) must FAIL
    over_max = _compliant_probe_payload(width=7680, height=4320, fps=60, level=62, video_bitrate=180_000_000)
    res_over = qc_local.evaluate_export_media(over_max, profile="youtube-8k60")
    assert res_over["ok"] is False
    assert res_over["checks"]["video_bitrate_bounds"]["ok"] is False

    # Wrong resolution / fps for facebook-1080p60 must FAIL
    bad_res = _compliant_probe_payload(width=1280, height=720, fps=30, level=42, video_bitrate=4_000_000)
    res_bad = qc_local.evaluate_export_media(bad_res, profile="facebook-1080p60")
    assert res_bad["ok"] is False
    assert res_bad["checks"]["video_resolution"]["ok"] is False
    assert res_bad["checks"]["video_fps"]["ok"] is False


# ---------------------------------------------------------------------------
# 4. Close False-Pass Delivery & Visual QC Gaps
# ---------------------------------------------------------------------------

def test_captions_readability_rejects_short_gap_and_high_cps_via_validate_file(tmp_path: Path) -> None:
    d_dir = tmp_path / "dist"
    d_dir.mkdir()

    # Broken English VTT: 0.020s gap (< 0.083s) and > 17.0 CPS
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

    # Empty dist/ with 0 caption files must NOT falsely pass
    empty_dir = tmp_path / "empty_dist"
    empty_dir.mkdir()
    res_empty = qc_local.check_captions_readability(empty_dir)
    assert res_empty["ok"] is False


def test_8k60_upload_checklist_parity_rejects_legacy_4k60_only_fallback(tmp_path: Path) -> None:
    # Live episode delivery dir passes 8K60 checklist parity
    live = qc_local.check_8k60_upload_checklist_parity(REPO_ROOT / "videos" / "iraq-digital-govt")
    assert live["ok"] is True, live["violations"]

    # Legacy 4k60-only checklist without private_upload_vp9_8k60_checklist MUST FAIL
    d_dir = tmp_path / "videos" / "iraq-digital-govt"
    d_dir.mkdir(parents=True)
    cadence = json.loads((REPO_ROOT / "videos" / "iraq-digital-govt" / "analytics_cadence.json").read_text(encoding="utf-8"))
    cadence["private_upload_vp9_4k60_checklist"] = cadence.pop("private_upload_vp9_8k60_checklist")
    (d_dir / "analytics_cadence.json").write_text(json.dumps(cadence), encoding="utf-8")

    bad = qc_local.check_8k60_upload_checklist_parity(d_dir)
    assert bad["ok"] is False
    assert any("private_upload_vp9_8k60_checklist" in v for v in bad["violations"])


def test_headless_visual_qc_catches_edge_clipping_and_bottom_caption_zone_intrusion(tmp_path: Path) -> None:
    # 1. Clean indigo frame with centered bright card passes
    clean_png = tmp_path / "clean.png"
    im_clean = Image.new("RGB", (320, 180), (18, 0, 43))
    for y in range(40, 130):
        for x in range(60, 260):
            im_clean.putpixel((x, y), (245, 245, 250))
    im_clean.save(clean_png)
    res_clean = qc_local.check_rendered_png_visual_qc(clean_png)
    assert res_clean["ok"] is True, res_clean["violations"]

    # 2. Bright edge clipping on top margin & bottom-15% caption-zone intrusion both FAIL
    bad_png = tmp_path / "clipped.png"
    im_bad = Image.new("RGB", (320, 180), (18, 0, 43))
    # Bright top 2% strip
    for y in range(0, 6):
        for x in range(0, 320):
            im_bad.putpixel((x, y), (255, 255, 255))
    # Bright bottom-15% caption zone block
    for y in range(int(180 * 0.85), 180):
        for x in range(int(320 * 0.15), int(320 * 0.85)):
            im_bad.putpixel((x, y), (255, 255, 255))
    im_bad.save(bad_png)
    res_bad = qc_local.check_rendered_png_visual_qc(bad_png)
    assert res_bad["ok"] is False
    joined = "\n".join(res_bad["violations"])
    assert "edge clipping" in joined
    assert "bottom-15% caption zone" in joined


def test_localization_and_kit_enforces_wcag_1_4_7_minus_20db_headroom(tmp_path: Path) -> None:
    """Live dist/ passes -20.0 dB / [-22.0, -20.0], while legacy -16.0 / [-22.0, -15.0] fails."""
    live = qc_local.check_live_delivery_readiness(root_dir=REPO_ROOT)
    assert live["checks"]["localization_and_kit"]["ok"] is True

    # Build minimal root with legacy -16.0 / [-22.0, -15.0] in localization_manifest.json
    dist_dir = tmp_path / "videos" / "iraq-digital-govt"
    dist_dir.mkdir(parents=True)
    for fname in ("analytics_cadence.json", "engagement_kit.md", "captions.ar.srt", "captions.en.srt"):
        (dist_dir / fname).write_text((REPO_ROOT / "videos" / "iraq-digital-govt" / fname).read_text(encoding="utf-8"), encoding="utf-8")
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
