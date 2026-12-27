"""Wave 9B Comprehensive Real-FFmpeg Mastering, Loudness (-14 LUFS / -1.0 dBTP),
9:16 Vertical Short Geometry/Codec/VP9 Verification, Active OCR + Offline
Watermark/Brand-Logo Screening & Code Hygiene Audit Suite.

Zero mocking of FFmpeg mastering, loudness measurement, or watermark/OCR detectors.
Run via: pytest -v tests/test_wave9b_real_media_qc_ocr.py
"""
from __future__ import annotations

import ast
import json
import math
import re
import shutil
import struct
import subprocess
import sys
import wave
from pathlib import Path

import pytest
from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parent.parent
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import audio_master  # noqa: E402
import media_selector  # noqa: E402
import qc_local  # noqa: E402


# ---------------------------------------------------------------------------
# Helpers: Real Audio / Video / Watermark Fixture Generators (No Mocking)
# ---------------------------------------------------------------------------

def _synthesize_speech_like_wav(
    out_wav: Path,
    *,
    duration_s: float = 4.5,
    sample_rate: int = 48000,
    amplitude: float = 0.22,
) -> Path:
    """Synthesize a realistic multi-harmonic speech-envelope stereo 48 kHz WAV via stdlib wave."""
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    n_frames = int(round(duration_s * sample_rate))
    pcm = bytearray()
    for i in range(n_frames):
        t = i / sample_rate
        # Modulated speech-like cadence (~3.5 Hz syllable envelope) + warm harmonic spectrum
        syllable = 0.55 + 0.45 * math.sin(2.0 * math.pi * 3.5 * t) ** 2
        fade_in = min(1.0, t / 0.05)
        fade_out = min(1.0, max(0.0, (duration_s - t) / 0.05))
        env = syllable * fade_in * fade_out
        sig = (
            0.52 * math.sin(2.0 * math.pi * 165.0 * t)
            + 0.28 * math.sin(2.0 * math.pi * 330.0 * t)
            + 0.14 * math.sin(2.0 * math.pi * 660.0 * t)
            + 0.06 * math.sin(2.0 * math.pi * 1320.0 * t)
        )
        sample = max(-32767, min(32767, int(round(sig * env * amplitude * 32767.0))))
        pcm.extend(struct.pack("<hh", sample, sample))

    with wave.open(str(out_wav), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(pcm))
    return out_wav


def _synthesize_mp4(
    out_mp4: Path,
    *,
    width: int = 1280,
    height: int = 720,
    duration_s: float = 4.5,
    fps: int = 30,
    audio_wav: Path | None = None,
    color: str = "0x12002B",
) -> Path:
    """Create a real H.264 MP4 test clip via FFmpeg."""
    out_mp4.parent.mkdir(parents=True, exist_ok=True)
    cmd = [
        "ffmpeg", "-hide_banner", "-v", "error", "-y",
        "-f", "lavfi",
        "-i", f"color=c={color}:s={width}x{height}:r={fps}:d={duration_s:.2f}",
    ]
    if audio_wav is not None:
        cmd.extend(["-i", str(audio_wav), "-map", "0:v:0", "-map", "1:a:0", "-c:a", "aac", "-b:a", "192k"])
    cmd.extend([
        "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
        "-shortest",
        str(out_mp4),
    ])
    subprocess.run(cmd, check=True, capture_output=True, text=True, timeout=60)
    return out_mp4


def _measure_ebur128(media_path: Path, timeout: float = 60.0) -> tuple[float, float]:
    """Run real `ffmpeg -af ebur128=peak=true` and parse integrated loudness (LUFS) & true peak (dBTP)."""
    proc = subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-y",
            "-i", str(media_path),
            "-af", "ebur128=peak=true",
            "-f", "null", "-",
        ],
        capture_output=True,
        text=True,
        check=True,
        timeout=timeout,
    )
    err = proc.stderr or ""
    # Parse Summary block at the end of ebur128 output
    summary_idx = err.rfind("Summary:")
    summary = err[summary_idx:] if summary_idx != -1 else err
    m_i = re.search(r"I:\s*(-?\d+(?:\.\d+)?)\s*LUFS", summary)
    m_tp = re.search(r"Peak:\s*(-?\d+(?:\.\d+)?)\s*dBFS", summary)
    assert m_i is not None, f"Could not parse ebur128 integrated loudness from:\n{summary}"
    assert m_tp is not None, f"Could not parse ebur128 true peak from:\n{summary}"
    return float(m_i.group(1)), float(m_tp.group(1))


def _load_bold_font(size: int):
    for candidate in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if Path(candidate).is_file():
            return ImageFont.truetype(candidate, size=size)
    return ImageFont.load_default()


def _base_indigo_scene(width: int = 960, height: int = 540) -> Image.Image:
    """Create a smooth deep-indigo (#12002B) studio backdrop with gentle gradient."""
    img = Image.new("RGB", (width, height), (18, 0, 43))
    draw = ImageDraw.Draw(img)
    for y in range(height):
        t = y / max(1, height - 1)
        r = int(18 + 10 * t)
        g = int(2 + 8 * t)
        b = int(43 + 24 * t)
        draw.line([(0, y), (width, y)], fill=(r, g, b))
    return img


# ---------------------------------------------------------------------------
# 1. Real FFmpeg Mastering & Loudness (-14.0 LUFS +/- 1.0 LU, <= -1.0 dBTP)
# ---------------------------------------------------------------------------

def test_real_ffmpeg_mastering_loudness_ebur128_and_dubbing_stems(tmp_path):
    """Synthesize a real WAV, run audio_master.export_dubbing_stems() with real FFmpeg
    2-pass loudnorm, and verify actual measured loudness (-14.0 LUFS +/- 1.0 LU)
    and true peak (<= -1.0 dBTP) via both loudnorm JSON and ebur128."""
    voice_wav = _synthesize_speech_like_wav(tmp_path / "voice_raw.wav", duration_s=4.5, amplitude=0.18)
    sfx_wav = audio_master.synthesize_sfx_wav("hero_pop", tmp_path / "sfx" / "pop_subtle.wav")

    res = audio_master.export_dubbing_stems(
        voice_wav,
        tmp_path / "stems",
        sounds=[{"t": 1.2, "file": str(sfx_wav), "gain_db": -16.0, "preset": "hero_pop"}],
        duration=4.5,
        standard="youtube",
    )
    dialogue_wav = res["stems"]["dialogue_ar_iq"]
    sfx_bus_wav = res["stems"]["sfx_bus_48khz"]
    me_wav = res["stems"]["me_stem_48khz"]
    assert dialogue_wav.is_file() and sfx_bus_wav.is_file() and me_wav.is_file()

    # 1. Measure via audio_master.measure_loudness (FFmpeg loudnorm pass)
    ln = audio_master.measure_loudness(dialogue_wav, standard="youtube")
    assert ln["within_target"] is True, f"Loudnorm out of spec: {ln}"
    assert -15.0 <= ln["integrated_lufs"] <= -13.0, f"Unexpected LUFS: {ln}"
    assert ln["true_peak_dbtp"] <= -0.9, f"True peak exceeded -1.0 dBTP: {ln}"

    # 2. Cross-check via independent FFmpeg ebur128 measurement pass
    ebur_i, ebur_tp = _measure_ebur128(dialogue_wav)
    assert -15.0 <= ebur_i <= -13.0, f"ebur128 integrated loudness {ebur_i} LUFS out of [-15, -13]"
    assert ebur_tp <= -0.9, f"ebur128 true peak {ebur_tp} dBTP > -1.0 dBTP"

    # 3. Verify 48 kHz 24-bit stereo WAV stem stream specs
    for stem_path in (dialogue_wav, sfx_bus_wav, me_wav):
        info = audio_master.probe_audio_stream(stem_path)
        assert info["codec_name"] == "pcm_s24le"
        assert info["sample_rate"] == 48000
        assert info["channels"] == 2
        assert abs(info["duration"] - 4.5) <= 0.05


# ---------------------------------------------------------------------------
# 2. Real 9:16 Vertical Short Rendering, Geometry, Codec, Audio & VP9 Verification
# ---------------------------------------------------------------------------

def test_real_vertical_short_9_16_render_geometry_loudness_and_vp9_verification(tmp_path):
    """Render a real 9:16 Vertical Short via audio_master.render_vertical_short(),
    verify 1080x1920 H.264/BT.709/AAC/+faststart/-14 LUFS via real ffprobe + ffmpeg,
    and verify real VP9 (libvpx-vp9 WebM) encoding & stream probing."""
    voice_wav = _synthesize_speech_like_wav(tmp_path / "short_voice.wav", duration_s=4.0, amplitude=0.20)
    src_mp4 = _synthesize_mp4(
        tmp_path / "src_16_9.mp4",
        width=1280,
        height=720,
        duration_s=4.0,
        fps=30,
        audio_wav=voice_wav,
    )
    out_short = tmp_path / "short_9_16.mp4"
    rendered = audio_master.render_vertical_short(
        src_mp4,
        out_short,
        start_sec=0.0,
        duration_sec=4.0,
        width=1080,
        height=1920,
    )
    assert rendered == out_short and out_short.is_file()

    # Verify full 9:16 Short contract with real ffprobe + ffmpeg loudnorm
    report = audio_master.verify_vertical_short_stream(
        out_short,
        expected_width=1080,
        expected_height=1920,
        check_loudness=True,
    )
    assert report["ok"] is True, f"9:16 Short verification failed: {report['errors']}"
    assert report["faststart"] is True
    assert report["video"]["width"] == 1080
    assert report["video"]["height"] == 1920
    assert report["video"]["codec_name"] == "h264"
    assert report["video"]["color_space"] == "bt709"
    assert report["audio"]["codec_name"] == "aac"
    assert int(report["audio"]["sample_rate"]) == 48000
    assert report["loudness"]["within_target"] is True
    assert -15.0 <= report["loudness"]["integrated_lufs"] <= -13.0
    assert report["loudness"]["true_peak_dbtp"] <= -0.9

    # Real VP9 WebM transcode & ffprobe stream verification (YouTube VP9 delivery check)
    vp9_webm = tmp_path / "short_vp9.webm"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-i", str(out_short),
            "-t", "1.5",
            "-vf", "scale=360:640",
            "-c:v", "libvpx-vp9", "-crf", "36", "-b:v", "0", "-deadline", "realtime", "-cpu-used", "8",
            "-c:a", "libopus", "-b:a", "96k",
            str(vp9_webm),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    assert vp9_webm.is_file() and vp9_webm.stat().st_size > 1000
    vp9_probe = subprocess.run(
        [
            "ffprobe", "-v", "error",
            "-show_entries", "stream=codec_type,codec_name,width,height",
            "-of", "json",
            str(vp9_webm),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=30,
    )
    vp9_streams = json.loads(vp9_probe.stdout)["streams"]
    vp9_v = next(s for s in vp9_streams if s["codec_type"] == "video")
    vp9_a = next(s for s in vp9_streams if s["codec_type"] == "audio")
    assert vp9_v["codec_name"] == "vp9"
    assert (int(vp9_v["width"]), int(vp9_v["height"])) == (360, 640)
    assert vp9_a["codec_name"] == "opus"


# ---------------------------------------------------------------------------
# 3. Real FFmpeg WCAG 2.2 SC 2.3.1 Flash Screening (Clean vs Strobe)
# ---------------------------------------------------------------------------

def test_real_ffmpeg_wcag_flash_screen_clean_vs_strobe(tmp_path):
    """Run qc_local.flash_screen() on real FFmpeg-generated MP4s (clean indigo vs 6 Hz strobe)."""
    clean_mp4 = _synthesize_mp4(tmp_path / "clean_indigo.mp4", width=320, height=180, duration_s=2.0, fps=12)
    clean_res = qc_local.flash_screen(clean_mp4, sample_fps=12)
    assert clean_res["pass"] is True
    assert clean_res["frames_analyzed"] >= 18

    # Generate a 2-second 12fps alternating black/white strobe (> 3 flashes/s -> MUST FAIL)
    strobe_mp4 = tmp_path / "strobe_fail.mp4"
    subprocess.run(
        [
            "ffmpeg", "-hide_banner", "-v", "error", "-y",
            "-f", "lavfi",
            "-i", "color=c=black:s=320x180:r=12:d=2.0",
            "-vf", "geq=lum='255*mod(N,2)':cb=128:cr=128",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "ultrafast",
            str(strobe_mp4),
        ],
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    strobe_res = qc_local.flash_screen(strobe_mp4, sample_fps=12)
    assert strobe_res["pass"] is False
    assert strobe_res["general_flash"]["pass"] is False
    assert strobe_res["general_flash"]["max_transitions_in_1s"] > 6


# ---------------------------------------------------------------------------
# 4. Active OCR + Offline Pillow/NumPy Watermark & Brand-Logo Screening
# ---------------------------------------------------------------------------

def _make_watermark_fixtures(tmp_path: Path) -> dict[str, Path]:
    """Generate real synthetic watermarked/branded PNG fixtures (no mocking)."""
    fixtures: dict[str, Path] = {}

    # (a) Shutterstock tiled watermark + diagonal grid + repeating brand text
    im_shut = _base_indigo_scene()
    d = ImageDraw.Draw(im_shut)
    for k in range(-540, 960, 64):
        d.line([(k, 0), (k + 540, 540)], fill=(180, 180, 200), width=2)
    font_md = _load_bold_font(34)
    for y in range(40, 500, 110):
        for x in range(20, 920, 260):
            d.text((x, y), "Shutterstock", fill=(235, 235, 245), font=font_md)
    p_shut = tmp_path / "watermarked_shutterstock.png"
    im_shut.save(p_shut)
    fixtures["shutterstock"] = p_shut

    # (b) Getty Images bottom banner bar
    im_getty = _base_indigo_scene()
    d = ImageDraw.Draw(im_getty)
    d.rectangle([0, 470, 960, 540], fill=(245, 245, 248))
    d.text((310, 486), "Getty Images", fill=(18, 18, 22), font=_load_bold_font(38))
    p_getty = tmp_path / "watermarked_getty.png"
    im_getty.save(p_getty)
    fixtures["getty"] = p_getty

    # (c) Alamy repeating diagonal grid + brand label
    im_alamy = _base_indigo_scene()
    d = ImageDraw.Draw(im_alamy)
    for k in range(-540, 960, 48):
        d.line([(k, 0), (k + 540, 540)], fill=(210, 210, 225), width=2)
        d.line([(k, 540), (k + 540, 0)], fill=(210, 210, 225), width=2)
    d.rectangle([0, 472, 960, 540], fill=(242, 242, 246))
    d.text((340, 486), "alamy stock", fill=(16, 16, 20), font=_load_bold_font(36))
    p_alamy = tmp_path / "watermarked_alamy.png"
    im_alamy.save(p_alamy)
    fixtures["alamy"] = p_alamy

    # (d) ABB high-contrast corner corporate logo badge
    im_abb = _base_indigo_scene()
    d = ImageDraw.Draw(im_abb)
    d.rectangle([800, 14, 946, 78], fill=(248, 248, 250))
    d.text((826, 24), "ABB", fill=(215, 20, 20), font=_load_bold_font(42))
    p_abb = tmp_path / "branded_abb.png"
    im_abb.save(p_abb)
    fixtures["abb"] = p_abb

    # (e) Clean deep-indigo (#12002B) studio backdrop (MUST PASS)
    p_clean = tmp_path / "clean_indigo.png"
    _base_indigo_scene().save(p_clean)
    fixtures["clean"] = p_clean

    return fixtures


def test_active_ocr_and_offline_watermark_logo_screening_real_pngs(tmp_path, monkeypatch):
    """Verify real synthetic watermarked/branded PNGs (Shutterstock, Getty, Alamy, ABB)
    are rejected BOTH with active local tesseract OCR AND with offline Pillow/NumPy
    detection alone (when tesseract is unavailable), while clean plates pass."""
    fixtures = _make_watermark_fixtures(tmp_path)

    # 1. With real local tesseract OCR active (no mocking!)
    has_tesseract = bool(shutil.which("tesseract"))
    for label in ("shutterstock", "getty", "alamy", "abb"):
        verdict = media_selector.screen_image_for_watermarks_and_logos(fixtures[label])
        assert verdict["passed"] is False, f"Failed to reject {label} fixture: {verdict}"
        assert len(verdict["flags"]) >= 1, f"Expected rejection flags for {label}: {verdict}"
        if has_tesseract:
            assert verdict["ocr_used"] is True, f"Expected tesseract OCR to run for {label}: {verdict}"
            assert any(f.startswith("ocr_watermark:") for f in verdict["flags"]), (
                f"Expected OCR watermark flag for {label}, got {verdict['flags']}"
            )

    clean_verdict = media_selector.screen_image_for_watermarks_and_logos(fixtures["clean"])
    assert clean_verdict["passed"] is True, f"Clean indigo backdrop falsely rejected: {clean_verdict}"
    assert clean_verdict["flags"] == []

    # 2. Offline Pillow/NumPy detector ONLY (simulating environment without tesseract binary)
    monkeypatch.setattr(media_selector.shutil, "which", lambda _cmd: None)
    for label in ("shutterstock", "getty", "alamy", "abb"):
        offline = media_selector.screen_image_for_watermarks_and_logos(fixtures[label])
        assert offline["ocr_used"] is False
        assert offline["passed"] is False, (
            f"Offline visual detector failed to reject {label} without OCR: {offline}"
        )
        assert len(offline["flags"]) >= 1

    clean_offline = media_selector.screen_image_for_watermarks_and_logos(fixtures["clean"])
    assert clean_offline["passed"] is True
    assert clean_offline["flags"] == []


# ---------------------------------------------------------------------------
# 5. Canonical Utility Reuse, Deprecated typing ABCs, Timeouts & QC Readiness
# ---------------------------------------------------------------------------

_DEPRECATED_TYPING_ABCS = frozenset({
    "AbstractSet",
    "AsyncGenerator",
    "AsyncIterable",
    "AsyncIterator",
    "Awaitable",
    "ByteString",
    "Callable",
    "Collection",
    "Container",
    "Coroutine",
    "Generator",
    "Hashable",
    "ItemsView",
    "Iterable",
    "Iterator",
    "KeysView",
    "Mapping",
    "MappingView",
    "MutableMapping",
    "MutableSequence",
    "MutableSet",
    "Reversible",
    "Sequence",
    "Set",
    "Sized",
    "ValuesView",
})


def test_qc_local_uses_canonical_escape_ffmpeg_filter_path_without_local_clone():
    """Verify qc_local.py imports the canonical hardened escape_ffmpeg_filter_path
    from audio_master.py and contains no drifting local copy."""
    assert qc_local.escape_ffmpeg_filter_path is audio_master.escape_ffmpeg_filter_path

    src = (REPO_ROOT / "qc_local.py").read_text(encoding="utf-8")
    tree = ast.parse(src, filename="qc_local.py")
    local_defs = [
        n.lineno
        for n in ast.walk(tree)
        if isinstance(n, ast.FunctionDef) and n.name == "escape_ffmpeg_filter_path"
    ]
    assert local_defs == [], f"Found duplicate local escape_ffmpeg_filter_path in qc_local.py: {local_defs}"


@pytest.mark.parametrize("rel_path", ("qc_local.py", "media_selector.py", "audio_master.py"))
def test_zero_deprecated_typing_abcs_and_100_percent_subprocess_timeouts(rel_path):
    """AST static verification across Wave 9B core modules:
      1. Zero deprecated typing ABC imports (must use collections.abc).
      2. 100% of subprocess.run / check_output / check_call / call invocations pass explicit timeout=.
    """
    path = REPO_ROOT / rel_path
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))

    bad_typing = []
    missing_timeout = []
    sub_methods = {"run", "check_output", "check_call", "call"}
    sub_calls = 0

    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module == "typing":
            for alias in node.names:
                if alias.name in _DEPRECATED_TYPING_ABCS:
                    bad_typing.append((node.lineno, alias.name))
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            if (
                isinstance(node.func.value, ast.Name)
                and node.func.value.id == "subprocess"
                and node.func.attr in sub_methods
            ):
                sub_calls += 1
                kw_names = {kw.arg for kw in node.keywords if kw.arg is not None}
                if "timeout" not in kw_names:
                    missing_timeout.append((node.lineno, ast.unparse(node)))

    assert bad_typing == [], f"{rel_path} imports deprecated typing ABCs: {bad_typing}"
    assert sub_calls >= 1, f"Expected >= 1 subprocess call in {rel_path}"
    assert missing_timeout == [], f"{rel_path} has subprocess calls without timeout=: {missing_timeout}"


def test_qc_local_preflight_mastering_readiness_and_dynamic_suite_discovery():
    """Verify qc_local.py dynamically discovers semantic 4K + Wave 9B test suites
    and passes real FFmpeg mastering readiness preflight in the local sandbox."""
    discovered = qc_local.discover_root_test_suites(REPO_ROOT)
    assert "tests/test_media_selector_semantic_4k.py" in discovered
    assert "tests/test_wave9b_real_media_qc_ocr.py" in discovered
    assert "tests/test_media_selector_semantic_4k.py" in qc_local.EXTENDED_ROOT_TEST_SUITES
    assert "tests/test_wave9b_real_media_qc_ocr.py" in qc_local.EXTENDED_ROOT_TEST_SUITES

    readiness = qc_local.check_media_mastering_readiness()
    assert readiness["ok"] is True, f"Mastering readiness failed: {readiness}"
    assert "ffmpeg" in readiness["versions"] and "ffprobe" in readiness["versions"]
